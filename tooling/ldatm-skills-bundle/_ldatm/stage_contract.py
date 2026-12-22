#!/usr/bin/env python3
"""stage_contract — check a stage in and out against the stage contract table (ADR 0029).

Usage:
  python3 -B tooling/ldatm-skills-bundle/_ldatm/stage_contract.py check <stage> <entry|exit> --run-dir <dir>
      [--mode start|resume] [--claimed done|paused|failed] [--ledger <path>]
  python3 -B tooling/ldatm-skills-bundle/_ldatm/stage_contract.py example <fresh|authored|paused|failed|replayed|reported>
      --run-dir <empty dir> [--ledger <path>]
  python3 -B tooling/ldatm-skills-bundle/_ldatm/stage_contract.py selftest

`check` prints one JSON object, {stage, side, state, blocked, warned, not_checked}, and reads only (AC-AP6.6).
A rule of the table may narrow itself (spec ldatm-stage-runner, DR-SR3): `mode` (start or resume), `claimed` (the
outcome it speaks of), `any_of` (a group in which one rule passing is enough), `passes` (the provision statuses
`provision_ready` lets pass) and `except` (the files `no_author_output` doesn't count).
Exit codes: 0, it ran and no blocking rule failed; 2, it ran and a blocking rule failed; 3, the stage has no
applied rule or the arguments are wrong (AC-AP6.14). Anything else means the checker could not run.

`example` writes the selftest's good example of a state into an empty folder, so the app's tests use the same
example as this file. For `authored` it seals the folder with the helpers' own seal and ledger; `replayed` adds one
replay row to that, and `reported` adds the verdict pair.
Stdlib only.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

from intake_form import GLANCE_TOKEN_NAME, INTAKE_APPROVED_NAME, approved_intake_sha256, served_token_sha
from replay_runtime import CAUSE_CLASSES, SEAL_MANIFEST, ledger_append, seal_manifest, verify_seal
from schema_check import sample_intake, sample_verdict, validate_payload

TABLE_PATH = Path(__file__).resolve().parent / "schemas" / "stage-contract.json"
HERE = Path(__file__).resolve().parent
SIDES = ("entry", "exit")
CLAIMS = {"done": "authored", "paused": "paused", "failed": "failed"}
EXIT_OK, EXIT_BLOCKED, EXIT_USAGE = 0, 2, 3
# Spec ldatm-stage-runner, DR-SR3: the eleven checks the rules of intake, replay and report name. Resolve's one check
# is not written: the runner doesn't run resolve (the owner's answer E3), and its rules stay `applied: false`.
RUNNER_CHECKS = ("file_absent", "file_present", "approved_by_person", "provision_ready", "author_state_is_authored",
                 "author_state_is_failed", "rows_for_profile", "rows_have_outcome", "failures_have_cause", "log_unchanged",
                 "replay_complete")
UNWRITTEN_CHECKS = ("run_id_is_intakes",)


def load_table(path: Path = TABLE_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- #
# Reading the run folder. Every reader returns None for a file that is missing or isn't what it should be.
# --------------------------------------------------------------------------- #
def _json(path: Path) -> object | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def _object(path: Path) -> dict | None:
    loaded = _json(path)
    return loaded if isinstance(loaded, dict) else None


def _pause_open(run_dir: Path) -> tuple[bool, bool]:
    """(the pause state is there, it names one open ask). The helper writes `open: {kind, id}` (`pause`)."""
    path = run_dir / "pause-state.json"
    if not path.exists():
        return False, False
    state = _object(path)
    opened = state.get("open") if state is not None else None
    good = isinstance(opened, dict) and opened.get("kind") == "ask" and isinstance(opened.get("id"), str) and opened["id"] != ""
    return True, good


def run_state(run_dir: Path) -> str:
    """AC-AP6.8: the state the files show. A pause state, or a meta that awaits review, is a pause."""
    if (run_dir / "pause-state.json").exists():
        return "paused"
    meta = _object(run_dir / "author-meta.json")
    status = meta.get("status") if meta is not None else None
    return {"awaiting_review": "paused", "authored": "authored", "attempted_and_failed": "failed"}.get(status, "none")


def derive_code(reason: object, table: dict) -> str:
    """The code a stored failure_reason derives by the table's map: the longest prefix wins, else `unmapped`."""
    if not isinstance(reason, str):
        return "unmapped"
    best = ("", "unmapped")
    for entry in table["reasons"]:
        for prefix in entry["prefixes"]:
            if reason.startswith(prefix) and len(prefix) > len(best[0]):
                best = (prefix, entry["code"])
    return best[1]


def _script_ok(run_dir: Path, meta: dict) -> bool:
    name = meta.get("script_path")
    if not isinstance(name, str) or name == "" or name != Path(name).name or not name.endswith(".py"):
        return False
    if name.casefold() == "replay_runtime.py":
        return False
    return (run_dir / name).is_file()


class Context:
    def __init__(self, run_dir: Path, table: dict, mode: str, claimed: str | None, ledger: str | None):
        self.run_dir, self.table, self.mode, self.claimed, self.ledger = run_dir, table, mode, claimed, ledger
        self.state = run_state(run_dir)

    def meta(self) -> dict | None:
        return _object(self.run_dir / "author-meta.json")

    def meta_not_yet(self) -> bool:
        """A pause on an ask can come before any author-meta.json: the pause state alone shows that state (the
        brainstorm's first cut of the author's exit), so the rules on the meta file don't apply to it."""
        return self.state == "paused" and not (self.run_dir / "author-meta.json").exists()


# --------------------------------------------------------------------------- #
# The rule functions, named by each rule's `check`. True passes, False fails, None is "not checked": the caller
# didn't name a file the rule needs (AC-AP6.6).
# --------------------------------------------------------------------------- #
def _kind_valid(ctx: Context, rule: dict) -> bool | None:
    if rule["file"] == "author-meta.json" and ctx.meta_not_yet():
        return True
    data = _json(ctx.run_dir / rule["file"])
    return data is not None and validate_payload(rule["kind"], data) == []


def _platform_supported(ctx: Context, rule: dict) -> bool | None:
    intake = _object(ctx.run_dir / rule["file"])
    target = intake.get("target") if intake is not None else None
    return isinstance(target, dict) and target.get("platform") in ctx.table["device_adapters"]


def _names_one_open(ctx: Context, rule: dict) -> bool | None:
    # On exit the rule speaks of a paused run only; on entry it runs in resume mode, where the run must be paused.
    if rule["id"].startswith("author.exit.") and ctx.state != "paused":
        return True
    present, good = _pause_open(ctx.run_dir)
    meta = ctx.meta()
    review = meta is not None and meta.get("status") == "awaiting_review"
    if present and not good:
        return False
    return int(good) + int(review) == 1


def _approved_hash_matches(ctx: Context, rule: dict) -> bool | None:
    intake = _object(ctx.run_dir / "intake.json")
    try:
        approved = (ctx.run_dir / INTAKE_APPROVED_NAME).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return False
    return intake is not None and approved == approved_intake_sha256(intake)


def _no_author_output(ctx: Context, rule: dict) -> bool | None:
    # The rule's `except` names the files of the list that more than the Author stage writes: the events file and
    # helper-calls.jsonl, which hold the runner's rows of the stages before the Author's (spec ldatm-stage-runner, DR-SR3).
    files = set(ctx.table["stages"]["author"]["files"]) - set(rule.get("except", []))
    try:
        names = [entry.name for entry in ctx.run_dir.iterdir()]
    except OSError:
        return False
    return not any(name in files or name.endswith(".py") for name in names)


def _file_is_object(ctx: Context, rule: dict) -> bool | None:
    if ctx.meta_not_yet():
        return True
    return _object(ctx.run_dir / rule["file"]) is not None


def _status_known(ctx: Context, rule: dict) -> bool | None:
    if ctx.meta_not_yet():
        return True
    meta = ctx.meta()
    return meta is not None and meta.get("status") in ctx.table["statuses"]


def _state_matches_claim(ctx: Context, rule: dict) -> bool | None:
    if ctx.claimed is None:
        return None
    return CLAIMS[ctx.claimed] == ctx.state


def _authored_has_script(ctx: Context, rule: dict) -> bool | None:
    if ctx.state != "authored":
        return True
    meta = ctx.meta()
    return meta is not None and _script_ok(ctx.run_dir, meta)


def _seal_verifies(ctx: Context, rule: dict) -> bool | None:
    if ctx.state != "authored":
        return True
    if ctx.ledger is None:
        return None
    return verify_seal(ctx.run_dir, ctx.ledger).get("seal") == "sealed"


def _agent_model_present(ctx: Context, rule: dict) -> bool | None:
    if ctx.meta_not_yet():
        return True
    meta = ctx.meta()
    return meta is not None and all(isinstance(meta.get(key), str) and meta[key] != "" for key in ("agent", "model"))


def _reason_mapped(ctx: Context, rule: dict) -> bool | None:
    if ctx.state != "failed":
        return True
    meta = ctx.meta() or {}
    return derive_code(meta.get("failure_reason"), ctx.table) != "unmapped"


# --------------------------------------------------------------------------- #
# The eleven rule functions of intake, replay and report (spec ldatm-stage-runner, DR-SR3; tasks SR20 and SR70).
# --------------------------------------------------------------------------- #
RESULTS = ("pass", "pass_with_deviation", "amber", "fail")
# How many replay rows a run profile leaves: `single` is one clean run, `rehearsal` is twenty (ldatm-replay).
PROFILE_RUNS = {"single": 1, "rehearsal": 20}


def _replay_rows(run_dir: Path) -> list[dict] | None:
    """The replay rows of replay-log.jsonl, read as report_build.py reads them: one JSON object a line, a row marked
    `replay: false` left out. None when the file is missing or unreadable, or a line is not a JSON object."""
    try:
        lines = (run_dir / "replay-log.jsonl").read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    rows = []
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            return None
        if not isinstance(row, dict):
            return None
        if row.get("replay", True):
            rows.append(row)
    return rows


def _file_absent(ctx: Context, rule: dict) -> bool | None:
    return not (ctx.run_dir / rule["file"]).exists()


def _file_present(ctx: Context, rule: dict) -> bool | None:
    return (ctx.run_dir / rule["file"]).is_file()


def _approved_by_person(ctx: Context, rule: dict) -> bool | None:
    """The approval names the person's gate, and is bound to the Glance token this run's form served. The intake
    helper refuses provisioning on the same binding (intake_form.py, AC-H4.1)."""
    intake = _object(ctx.run_dir / rule["file"])
    approval = intake.get("approval") if intake is not None else None
    if not isinstance(approval, dict) or approval.get("approved_by") != "hitl":
        return False
    bound, served = approval.get("gate_token_sha256"), served_token_sha(ctx.run_dir)
    return isinstance(bound, str) and bound != "" and bound == served


def _provision_ready(ctx: Context, rule: dict) -> bool | None:
    """The intake's provision status is one the rule lets pass: `ready`, unless the rule lists its own."""
    intake = _object(ctx.run_dir / rule["file"])
    provision = intake.get("provision") if intake is not None else None
    return isinstance(provision, dict) and provision.get("status") in rule.get("passes", ["ready"])


def _author_state_is_authored(ctx: Context, rule: dict) -> bool | None:
    return ctx.state == "authored"


def _author_state_is_failed(ctx: Context, rule: dict) -> bool | None:
    return ctx.state == "failed"


def _rows_for_profile(ctx: Context, rule: dict) -> bool | None:
    intake = _object(ctx.run_dir / "intake.json")
    wanted = PROFILE_RUNS.get(intake.get("run_profile")) if intake is not None else None
    rows = _replay_rows(ctx.run_dir)
    return wanted is not None and rows is not None and len(rows) == wanted


def _rows_have_outcome(ctx: Context, rule: dict) -> bool | None:
    rows = _replay_rows(ctx.run_dir)
    return rows is not None and len(rows) > 0 and all(row.get("result") in RESULTS for row in rows)


def _replay_complete(ctx: Context, rule: dict) -> bool | None:
    """The replay ended whole (DR-SR3's seventh change, task SR70): every row has a result, and the log holds as many
    rows as the intake's run profile names. A replay that was stopped, passed its cap or was killed leaves a short log,
    and a verdict over it would not say that runs are missing."""
    return _rows_have_outcome(ctx, rule) is True and _rows_for_profile(ctx, rule) is True


def _failures_have_cause(ctx: Context, rule: dict) -> bool | None:
    """Every failed row names one of the seven causes. The authored script writes it as `cause` and the replay
    skill's record names it `cause_class`, so either key counts."""
    rows = _replay_rows(ctx.run_dir)
    if rows is None:
        return False
    return all((row.get("cause_class") or row.get("cause")) in CAUSE_CLASSES for row in rows if row.get("result") == "fail")


def _log_unchanged(ctx: Context, rule: dict) -> bool | None:
    """The verdict still counts the rows the log holds. A check reads only, so it can't compare the log with a copy
    from before the report; the report builder itself compares the log's hash before and after (AC-5.1). A run whose
    Author stage failed has no log, and its verdict counts no run."""
    verdict = _object(ctx.run_dir / "verdict.json")
    counted = verdict.get("runs_executed") if verdict is not None else None
    if not isinstance(counted, int) or isinstance(counted, bool):
        return False
    if not (ctx.run_dir / rule["file"]).exists():
        return counted == 0
    rows = _replay_rows(ctx.run_dir)
    return rows is not None and len(rows) == counted


CHECKS = {
    "kind_valid": _kind_valid,
    "platform_supported": _platform_supported,
    "names_one_open": _names_one_open,
    "approved_hash_matches": _approved_hash_matches,
    "no_author_output": _no_author_output,
    "file_is_object": _file_is_object,
    "status_known": _status_known,
    "state_matches_claim": _state_matches_claim,
    "authored_has_script": _authored_has_script,
    "seal_verifies": _seal_verifies,
    "agent_model_present": _agent_model_present,
    "reason_mapped": _reason_mapped,
    "file_absent": _file_absent,
    "file_present": _file_present,
    "approved_by_person": _approved_by_person,
    "provision_ready": _provision_ready,
    "author_state_is_authored": _author_state_is_authored,
    "author_state_is_failed": _author_state_is_failed,
    "rows_for_profile": _rows_for_profile,
    "rows_have_outcome": _rows_have_outcome,
    "failures_have_cause": _failures_have_cause,
    "log_unchanged": _log_unchanged,
    "replay_complete": _replay_complete,
}


def applied_rules(table: dict, stage: str, side: str, mode: str) -> list[dict]:
    rules = table["stages"].get(stage, {}).get(side, [])
    return [rule for rule in rules if rule["applied"] and rule.get("mode", mode) == mode]


def check(table: dict, stage: str, side: str, run_dir: Path, *, mode: str = "start", claimed: str | None = None,
          ledger: str | None = None) -> dict | None:
    """The answer of plan §3.2, or None when the stage has no applied rule (AC-AP6.14)."""
    every = [rule for part in SIDES for rule in table["stages"].get(stage, {}).get(part, []) if rule["applied"]]
    if not every:
        return None
    ctx = Context(run_dir, table, mode, claimed, ledger)
    answer = {"stage": stage, "side": side, "state": ctx.state, "blocked": [], "warned": [], "not_checked": []}
    results: list[tuple[dict, bool | None]] = []
    for rule in applied_rules(table, stage, side, mode):
        # A rule with `claimed` speaks of that outcome only (DR-SR3): with another claim it doesn't apply, and with no
        # claim named it is not checked.
        if "claimed" in rule and claimed is None:
            results.append((rule, None))
        elif rule.get("claimed", claimed) == claimed:
            results.append((rule, CHECKS[rule["check"]](ctx, rule)))
    # Rules that share an `any_of` name are one either-or (DR-SR3): one of them passing is enough. When none passes,
    # each one that failed is named.
    met = {rule["any_of"] for rule, passed in results if passed and "any_of" in rule}
    for rule, passed in results:
        if passed is None:
            answer["not_checked"].append(rule["id"])
        elif not passed and rule.get("any_of") not in met:
            answer["blocked" if rule["level"] == "block" else "warned"].append(rule["id"])
    return answer


# --------------------------------------------------------------------------- #
# Examples: one good folder for each state. Every value in them is made up.
# --------------------------------------------------------------------------- #
EXAMPLE_STATES = ("fresh", "authored", "paused", "failed", "replayed", "reported")
# The states that start from the authored example: `replayed` adds one replay row, `reported` adds the verdict pair.
AFTER_AUTHORED = ("authored", "replayed", "reported")


def write_example(state: str, run_dir: Path, ledger: Path | None) -> str | None:
    """Lay down the good example of ``state`` in an empty folder. Returns a refusal, or None."""
    if run_dir.exists() and any(run_dir.iterdir()):
        return "the folder is not empty"
    if state in AFTER_AUTHORED and ledger is None:
        return f"{'an authored' if state == 'authored' else 'a ' + state} example needs --ledger"
    run_dir.mkdir(parents=True, exist_ok=True)
    prose = run_dir / "test.md"
    prose.write_text("1. Tap Create.\n", encoding="utf-8")
    intake = sample_intake()
    intake["run_id"] = run_dir.name
    intake["test_source"]["path"] = str(prose.resolve())
    (run_dir / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
    (run_dir / INTAKE_APPROVED_NAME).write_text(approved_intake_sha256(intake) + "\n", encoding="utf-8")
    meta: dict = {"agent": "ldatm-app", "model": "model-x"}
    if state == "fresh":
        return None
    if state == "paused":
        meta["status"] = "draft"
        state_file = {"open": {"kind": "ask", "id": "ask-1"}, "arm": "C", "session_id": "session-1",
                      "committed_steps": 1, "paused_at": "2026-12-19T12:00:00Z", "spend_usd": 0.5, "turns": 4}
        (run_dir / "pause-state.json").write_text(json.dumps(state_file) + "\n", encoding="utf-8")
    elif state == "failed":
        meta.update(status="attempted_and_failed", failure_reason="no_progress: device_lost", failure_code="device_lost")
    elif state in AFTER_AUTHORED:
        meta.update(status="draft", script_path="flow.py", steps_authored=1)
        (run_dir / "flow.py").write_text("import replay_runtime as rt\n", encoding="utf-8")
        (run_dir / "author-ir.json").write_text('{"setup_steps":[],"steps":[]}\n', encoding="utf-8")
        shutil.copyfile(HERE / "replay_runtime.py", run_dir / "replay_runtime.py")
        (run_dir / "author-meta.json").write_text(json.dumps(meta) + "\n", encoding="utf-8")
        sealed, reason = seal_manifest(run_dir, "none", sealed_at="2026-12-19T12:00:00Z")
        if reason:
            return reason
        line, reason = ledger_append(ledger, sealed)
        if reason:
            return reason
        meta.update(status="authored", seal={"manifest_sha256": line["manifest_sha256"], "sealed_at": line["sealed_at"],
                                             "ledger_prev_sha256": line["prev_sha256"], "review": "none"})
        if state != "authored":
            # One replay row of the `single` profile, with the fields the authored script writes (author_stamp.py).
            row = {"run": 1, "result": "pass", "cause": None, "setup_steps": [], "steps": [], "failure_source_path": None,
                   "evidence_gaps": [], "assists": [], "replay": True}
            (run_dir / "replay-log.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
        if state == "reported":
            verdict = sample_verdict()
            verdict["run_id"] = run_dir.name
            verdict["provenance"].update(agent=meta["agent"], model=meta["model"])
            (run_dir / "verdict.json").write_text(json.dumps(verdict) + "\n", encoding="utf-8")
            (run_dir / "verdict.html").write_text("<!doctype html><title>verdict</title>\n", encoding="utf-8")
    else:
        return f"no example for {state}"
    (run_dir / "author-meta.json").write_text(json.dumps(meta) + "\n", encoding="utf-8")
    return None


# --------------------------------------------------------------------------- #
# The command line.
# --------------------------------------------------------------------------- #
class _Parser(argparse.ArgumentParser):
    def error(self, message: str):  # noqa: D401 - argparse's hook
        self.print_usage(sys.stderr)
        sys.stderr.write(f"stage_contract: {message}\n")
        raise SystemExit(EXIT_USAGE)


def main(argv: list[str] | None = None, out=None) -> int:
    out = out or sys.stdout
    parser = _Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True, parser_class=_Parser)
    c = sub.add_parser("check")
    c.add_argument("stage")
    c.add_argument("side", choices=SIDES)
    c.add_argument("--run-dir", required=True)
    c.add_argument("--mode", choices=("start", "resume"), default="start")
    c.add_argument("--claimed", choices=tuple(CLAIMS))
    c.add_argument("--ledger")
    e = sub.add_parser("example")
    e.add_argument("state", choices=EXAMPLE_STATES)
    e.add_argument("--run-dir", required=True)
    e.add_argument("--ledger")
    sub.add_parser("selftest")
    args = parser.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    if args.cmd == "example":
        refused = write_example(args.state, Path(args.run_dir), Path(args.ledger) if args.ledger else None)
        if refused:
            sys.stderr.write(f"stage_contract example: {refused}\n")
            return EXIT_USAGE
        return EXIT_OK
    run_dir = Path(args.run_dir)
    if not run_dir.is_dir():
        sys.stderr.write(f"stage_contract check: no folder {run_dir}\n")
        return EXIT_USAGE
    answer = check(load_table(), args.stage, args.side, run_dir, mode=args.mode, claimed=args.claimed, ledger=args.ledger)
    if answer is None:
        sys.stderr.write(f"stage_contract check: the stage {args.stage} has no applied rule\n")
        return EXIT_USAGE
    out.write(json.dumps(answer) + "\n")
    return EXIT_BLOCKED if answer["blocked"] else EXIT_OK


# --------------------------------------------------------------------------- #
# The selftest.
# --------------------------------------------------------------------------- #
def _edit_meta(run: Path, **changes) -> None:
    meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
    for key, value in changes.items():
        if value is _DROP:
            meta.pop(key, None)
        else:
            meta[key] = value
    (run / "author-meta.json").write_text(json.dumps(meta) + "\n", encoding="utf-8")


_DROP = object()


def _edit_intake(run: Path, edit) -> None:
    intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
    edit(intake)
    (run / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")


def _set_platform(intake: dict) -> None:
    intake["target"]["platform"] = "android"


def _edit_log(run: Path, rows: list) -> None:
    (run / "replay-log.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def _row(**changes) -> dict:
    row = {"run": 1, "replay": True, "result": "pass", "cause": None, "setup_steps": [], "steps": []}
    row.update(changes)
    return {key: value for key, value in row.items() if value is not _DROP}


def _bind_token(run: Path) -> None:
    """Bind the example intake's approval to a served Glance token, as the form does (intake_form.py, AC-H4.1)."""
    (run / GLANCE_TOKEN_NAME).write_text("made-up-token\n", encoding="utf-8")
    _edit_intake(run, lambda i: i["approval"].update(gate_token_sha256=hashlib.sha256(b"made-up-token").hexdigest()))
    intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
    (run / INTAKE_APPROVED_NAME).write_text(approved_intake_sha256(intake) + "\n", encoding="utf-8")


def _set_provision(status: str):
    return lambda run: _edit_intake(run, lambda i: i["provision"].update(status=status))


# Each applied rule's good and bad example (ADR 0029, FF-29.1): (example state, side, mode, claimed, edit or None).
# A good example passes the rule; a bad example makes the rule block or warn. They are matched by rule id.
EXAMPLES = {
    "author.entry.intake_valid": (
        ("fresh", "entry", "start", None, None),
        ("fresh", "entry", "start", None, lambda run: _edit_intake(run, lambda i: i.pop("run_id")))),
    "author.entry.platform_supported": (
        ("fresh", "entry", "start", None, None),
        ("fresh", "entry", "start", None, lambda run: _edit_intake(run, _set_platform))),
    "author.entry.pause_state_valid": (
        ("paused", "entry", "resume", None, None),
        ("authored", "entry", "resume", None, None)),
    "author.entry.intake_approved": (
        ("fresh", "entry", "start", None, None),
        ("fresh", "entry", "start", None, lambda run: (run / INTAKE_APPROVED_NAME).write_text("0" * 64 + "\n"))),
    "author.entry.fresh": (
        ("fresh", "entry", "start", None, None),
        ("authored", "entry", "start", None, None)),
    "author.exit.meta_present": (
        ("authored", "exit", "start", "done", None),
        ("authored", "exit", "start", "done", lambda run: (run / "author-meta.json").unlink())),
    "author.exit.status_known": (
        ("authored", "exit", "start", "done", None),
        ("authored", "exit", "start", "done", lambda run: _edit_meta(run, status="finished"))),
    "author.exit.outcome_matches": (
        ("authored", "exit", "start", "done", None),
        ("authored", "exit", "start", "failed", None)),
    "author.exit.authored_has_script": (
        ("authored", "exit", "start", "done", None),
        ("authored", "exit", "start", "done", lambda run: (run / "flow.py").unlink())),
    "author.exit.authored_sealed": (
        ("authored", "exit", "start", "done", None),
        ("authored", "exit", "start", "done", lambda run: (run / "flow.py").write_text("import os\n"))),
    "author.exit.paused_has_open": (
        ("paused", "exit", "start", "paused", None),
        ("paused", "exit", "start", "paused", lambda run: _edit_meta(run, status="awaiting_review"))),
    "author.exit.meta_shape": (
        ("authored", "exit", "start", "done", None),
        ("authored", "exit", "start", "done", lambda run: _edit_meta(run, secret_note="x"))),
    "author.exit.agent_model_present": (
        ("failed", "exit", "start", "failed", None),
        ("failed", "exit", "start", "failed", lambda run: _edit_meta(run, agent=_DROP))),
    "author.exit.reason_mapped": (
        ("failed", "exit", "start", "failed", None),
        ("failed", "exit", "start", "failed", lambda run: _edit_meta(run, failure_reason="a reason nobody coded"))),
}


def _edit_verdict(run: Path, edit) -> None:
    verdict = json.loads((run / "verdict.json").read_text(encoding="utf-8"))
    edit(verdict)
    (run / "verdict.json").write_text(json.dumps(verdict) + "\n", encoding="utf-8")


def _unbound(run: Path) -> None:
    _bind_token(run)
    (run / GLANCE_TOKEN_NAME).write_text("another-token\n", encoding="utf-8")


def _then(*edits):
    return lambda run: [edit(run) for edit in edits] and None


# The rules of intake, replay and report, applied by the stage runner (spec ldatm-stage-runner, DR-SR3; task SR21).
# An intake's good example is the fresh folder with its approval bound to a served token, as the Glance form leaves it.
EXAMPLES.update({
    "intake.entry.not_approved": (
        ("fresh", "entry", "start", None, lambda run: (run / INTAKE_APPROVED_NAME).unlink()),
        ("fresh", "entry", "start", None, None)),
    "intake.exit.intake_valid": (
        ("fresh", "exit", "resume", "done", _bind_token),
        ("fresh", "exit", "resume", "done", _then(_bind_token, lambda run: _edit_intake(run, lambda i: i.pop("run_profile"))))),
    "intake.exit.person_approved": (
        ("fresh", "exit", "resume", "done", _bind_token),
        ("fresh", "exit", "resume", "done", _unbound)),
    "intake.exit.device_ready": (
        ("fresh", "exit", "resume", "done", _bind_token),
        ("fresh", "exit", "resume", "done", _then(_bind_token, _set_provision("failed")))),
    "intake.exit.approved_hash": (
        ("fresh", "exit", "resume", "done", _bind_token),
        ("fresh", "exit", "resume", "done", _then(_bind_token, lambda run: (run / INTAKE_APPROVED_NAME).write_text("0" * 64 + "\n")))),
    "replay.entry.authored": (
        ("authored", "entry", "start", None, None),
        ("failed", "entry", "start", None, None)),
    "replay.entry.sealed": (
        ("authored", "entry", "start", None, None),
        ("authored", "entry", "start", None, lambda run: (run / "flow.py").write_text("import os\n"))),
    "replay.exit.rows_for_profile": (
        ("replayed", "exit", "start", "done", None),
        ("replayed", "exit", "start", "done", lambda run: _edit_intake(run, lambda i: i.update(run_profile="rehearsal")))),
    "replay.exit.every_row_has_outcome": (
        ("replayed", "exit", "start", "done", None),
        ("replayed", "exit", "start", "done", lambda run: _edit_log(run, [_row(result="green")]))),
    "replay.exit.failures_have_cause": (
        ("replayed", "exit", "start", "done", lambda run: _edit_log(run, [_row(result="fail", cause_class="data")])),
        ("replayed", "exit", "start", "done", lambda run: _edit_log(run, [_row(result="fail", cause="a cause nobody listed")]))),
    "report.entry.replay_ended": (
        ("replayed", "entry", "start", None, None),
        ("authored", "entry", "start", None, None)),
    "report.entry.or_author_failed": (
        ("failed", "entry", "start", None, None),
        ("authored", "entry", "start", None, None)),
    "report.exit.verdict_valid": (
        ("reported", "exit", "start", "done", None),
        ("reported", "exit", "start", "done", lambda run: _edit_verdict(run, lambda v: v.pop("verdict")))),
    "report.exit.log_unchanged": (
        ("reported", "exit", "start", "done", None),
        ("reported", "exit", "start", "done", lambda run: (run / "replay-log.jsonl").unlink())),
    "report.exit.page_present": (
        ("reported", "exit", "start", "done", None),
        ("reported", "exit", "start", "done", lambda run: (run / "verdict.html").unlink())),
})


# Tasks SR20 and SR70: the eleven checks the rules of intake, replay and report name (spec ldatm-stage-runner, DR-SR3). For each, a
# good case and a bad case: (example state, edit or None). The check is called as a rule function, with the first
# rule of the table that names it.
CHECK_CASES = {
    "file_absent": (("fresh", lambda run: (run / INTAKE_APPROVED_NAME).unlink()), ("fresh", None)),
    "file_present": (("reported", None), ("reported", lambda run: (run / "verdict.html").unlink())),
    "approved_by_person": (("fresh", _bind_token), ("fresh", None)),
    "provision_ready": (("fresh", None), ("fresh", _set_provision("pending"))),
    "author_state_is_authored": (("authored", None), ("failed", None)),
    "author_state_is_failed": (("failed", None), ("authored", None)),
    "rows_for_profile": (("replayed", None), ("replayed", lambda run: _edit_log(run, [_row(), _row(run=2)]))),
    "rows_have_outcome": (("replayed", None), ("replayed", lambda run: _edit_log(run, [_row(result=_DROP)]))),
    "failures_have_cause": (("replayed", lambda run: _edit_log(run, [_row(result="fail", cause="app")])),
                            ("replayed", lambda run: _edit_log(run, [_row(result="fail")]))),
    "log_unchanged": (("reported", None), ("reported", lambda run: _edit_log(run, [_row(), _row(run=2)]))),
    "replay_complete": (("replayed", None), ("replayed", lambda run: _edit_intake(run, lambda i: i.update(run_profile="rehearsal")))),
}


def missing_checks(table: dict) -> list[str]:
    """The checks a rule of the table names that this file doesn't have, each once, in the table's order."""
    named = [rule["check"] for stage in table["stages"].values() for side in SIDES for rule in stage.get(side, [])]
    return [name for at, name in enumerate(named) if name not in CHECKS and name not in named[:at]]


def _rule_naming(table: dict, check_name: str) -> dict:
    """The table's first rule that names a check, applied or not."""
    return next(rule for stage in table["stages"].values() for side in SIDES for rule in stage.get(side, [])
                if rule["check"] == check_name)


def missing_examples(table: dict, examples: dict) -> list[str]:
    """FF-29.1's meta-check: each applied rule id with no good and bad example."""
    ids = [rule["id"] for stage in table["stages"].values() for side in SIDES for rule in stage.get(side, []) if rule["applied"]]
    return [rule_id for rule_id in ids if rule_id not in examples]


def boundary_gaps(table: dict) -> list[str]:
    """FF-29.2: a stage with no entry or exit list, or an entry rule that reads a file and kind its source stage's
    exit doesn't leave."""
    gaps = []
    for name, stage in table["stages"].items():
        for side in SIDES:
            if not stage.get(side):
                gaps.append(f"{name} has no {side} list")
        for rule in stage.get("entry", []):
            source = rule.get("from")
            if source is None:
                continue
            left = {(other["file"], other["kind"]) for other in table["stages"].get(source, {}).get("exit", [])}
            if (rule["file"], rule["kind"]) not in left:
                gaps.append(f"{rule['id']} reads {rule['file']} as {rule['kind']}, which {source}'s exit doesn't leave")
    return gaps


def _tree_hash(run: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(run.rglob("*")):
        digest.update(str(path.relative_to(run)).encode())
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def _run_main(argv: list[str]) -> tuple[int, dict | None]:
    import contextlib
    import io

    buffer = io.StringIO()
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            code = main(argv, out=buffer)
    except SystemExit as stop:
        code = stop.code if isinstance(stop.code, int) else 1
    text = buffer.getvalue().strip()
    return code, (json.loads(text) if text else None)


def selftest() -> int:
    failures: list[str] = []

    def expect(cond: bool, msg: str) -> None:
        if not cond:
            failures.append(msg)

    table = load_table()
    expect(all(set(rule) >= {"id", "layer", "level", "file", "kind", "applied"}
               for stage in table["stages"].values() for side in SIDES for rule in stage.get(side, [])),
           "AC-AP6.5: a rule lacks one of its six fields")
    expect(set(table["stages"]) == {"intake", "resolve", "author", "replay", "report"}, "AC-AP6.5: the table lacks a stage")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        count = [0]

        def lay(state: str, edit) -> tuple[Path, Path]:
            count[0] += 1
            run = root / f"run-{count[0]}"
            ledger = root / f"ledger-{count[0]}.jsonl"
            refused = write_example(state, run, ledger)
            expect(refused is None, f"example {state} refused: {refused}")
            if edit is not None:
                edit(run)
            return run, ledger

        # ADR 0029 FF-29.1: every applied rule has a good example that passes and a bad example it refuses.
        expect(missing_examples(table, EXAMPLES) == [],
               f"ADR 0029 FF-29.1: applied rules with no example: {missing_examples(table, EXAMPLES)}")
        made_up = copy.deepcopy(table)
        made_up["stages"]["author"]["exit"].append({"id": "author.exit.made_up", "layer": "rule", "level": "block",
                                                     "file": "x.json", "kind": None, "check": "file_is_object", "applied": True})
        expect(missing_examples(made_up, EXAMPLES) == ["author.exit.made_up"],
               "ADR 0029 FF-29.1: an applied rule with no example was not caught")
        for rule_id, (good, bad) in EXAMPLES.items():
            for label, (state, side, mode, claimed, edit) in (("good", good), ("bad", bad)):
                run, ledger = lay(state, edit)
                answer = check(table, rule_id.split(".")[0], side, run, mode=mode, claimed=claimed, ledger=str(ledger))
                caught = answer is not None and rule_id in answer["blocked"] + answer["warned"]
                expect(caught == (label == "bad"),
                       f"ADR 0029 FF-29.1: {rule_id}'s {label} example {'was refused' if caught else 'passed'}: {answer}")

        # Spec ldatm-stage-runner DR-SR3, task SR20: every check a rule names is written, apart from resolve's one, and
        # each of the eleven new checks passes its good folder and fails its bad one, called as a rule function.
        expect(missing_checks(table) == list(UNWRITTEN_CHECKS),
               f"DR-SR3: rules name checks this file lacks: {missing_checks(table)}")
        expect(sorted(CHECK_CASES) == sorted(RUNNER_CHECKS), f"DR-SR3: the eleven checks and their cases differ: {sorted(CHECK_CASES)}")
        for name, (good, bad) in CHECK_CASES.items():
            for label, (state, edit) in (("good", good), ("bad", bad)):
                run, ledger = lay(state, edit)
                function = CHECKS.get(name)
                passed = function(Context(run, table, "start", None, str(ledger)), _rule_naming(table, name)) if function else None
                expect(passed is (label == "good"), f"DR-SR3: {name}'s {label} case gave {passed}")

        # Spec ldatm-stage-runner DR-SR3, task SR21: the five changes to the first cut, each on a folder.
        applied = {name: sorted({rule["applied"] for side in SIDES for rule in stage.get(side, [])}) for name, stage in table["stages"].items()}
        expect(applied == {"intake": [True], "resolve": [False], "author": [True], "replay": [True], "report": [True]},
               f"DR-SR3: the rules of intake, replay and report are applied, and resolve's are not: {applied}")
        run, ledger = lay("fresh", None)
        expect(check(table, "resolve", "entry", run) is None, "DR-SR3: resolve has an applied rule")
        # 1. The mode: an approved intake is refused a start, and taken on a resume.
        answer = check(table, "intake", "entry", run, mode="start")
        expect(answer is not None and answer["blocked"] == ["intake.entry.not_approved"], f"DR-SR3 (mode): a start on an approved intake gave {answer}")
        answer = check(table, "intake", "entry", run, mode="resume")
        expect(answer is not None and answer["blocked"] == [], f"DR-SR3 (mode): a resumed intake was refused: {answer}")
        # 2. The claimed-outcome filter: a paused intake has no intake.json yet, and only a claimed `done` is held to the exit rules.
        intake_exit = ["intake.exit.intake_valid", "intake.exit.person_approved", "intake.exit.device_ready", "intake.exit.approved_hash"]
        run, ledger = lay("fresh", lambda r: [(r / name).unlink() for name in ("intake.json", INTAKE_APPROVED_NAME)] and None)
        for claim, blocked, skipped in (("paused", [], []), ("failed", [], []), ("done", intake_exit, []), (None, [], intake_exit)):
            answer = check(table, "intake", "exit", run, mode="resume", claimed=claim)
            expect(answer is not None and answer["blocked"] == blocked and answer["not_checked"] == skipped,
                   f"DR-SR3 (claimed): an intake with no intake.json that claims {claim} gave {answer}")
        # 3. The Android pass: the helper defers Android provisioning, and that is a device the stage is done with.
        for status, blocked in (("deferred_android", []), ("ready", []), ("pending", ["intake.exit.device_ready"]), ("failed", ["intake.exit.device_ready"])):
            run, ledger = lay("fresh", _then(_bind_token, _set_provision(status)))
            answer = check(table, "intake", "exit", run, mode="resume", claimed="done")
            expect(answer is not None and answer["blocked"] == blocked, f"DR-SR3 (Android): provision {status} gave {answer}")
        # 4. The rule group: one of the two passing is enough, and when neither does, both are named.
        both = ["report.entry.replay_ended", "report.entry.or_author_failed"]
        for state, blocked in (("replayed", []), ("failed", []), ("authored", both), ("fresh", both)):
            run, ledger = lay(state, None)
            answer = check(table, "report", "entry", run)
            expect(answer is not None and answer["blocked"] == blocked, f"DR-SR3 (any_of): a report entry on the {state} example gave {answer}")
        # 7. The seventh change (review finding SRR4, accepted 2026-12-21): a replay log cut short is refused at the
        # report's entry. A rehearsal log of 3 whole rows of 20 is refused, naming the group; a whole one of 20 is taken.
        rehearsal = lambda rows: _then(lambda r: _edit_intake(r, lambda i: i.update(run_profile="rehearsal")),
                                       lambda r: _edit_log(r, [_row(run=at + 1) for at in range(rows)]))
        for rows, blocked in ((3, both), (19, both), (20, []), (21, both)):
            run, ledger = lay("replayed", rehearsal(rows))
            answer = check(table, "report", "entry", run)
            expect(answer is not None and answer["blocked"] == blocked, f"DR-SR3 (replay_complete): a report entry on a rehearsal log of {rows} rows gave {answer}")
        run, ledger = lay("replayed", lambda r: _edit_log(r, [_row(result=_DROP)]))
        answer = check(table, "report", "entry", run)
        expect(answer is not None and answer["blocked"] == both, f"DR-SR3 (replay_complete): a single log whose one row has no result gave {answer}")
        expect(any(rule["id"] == "report.entry.replay_ended" and rule["check"] == "replay_complete" and rule.get("any_of") == "replay_ended_or_author_failed"
                   for rule in table["stages"]["report"]["entry"]),
               "DR-SR3 (replay_complete): report.entry.replay_ended does not ask replay_complete in its any_of group")
        # 5. The fresh-folder check: the events file and helper-calls.jsonl are not Author output; any other file of the list is.
        run, ledger = lay("fresh", lambda r: [(r / name).write_text("{}\n") for name in ("run-events.jsonl", "helper-calls.jsonl")] and None)
        answer = check(table, "author", "entry", run, mode="start")
        expect(answer is not None and answer["warned"] == [], f"DR-SR3 (fresh): a folder with only the runner's rows warned: {answer}")
        (run / "author-steps.jsonl").write_text("{}\n")
        answer = check(table, "author", "entry", run, mode="start")
        expect(answer is not None and answer["warned"] == ["author.entry.fresh"], f"DR-SR3 (fresh): a folder with step rows did not warn: {answer}")
        expect({"run-events.jsonl", "helper-calls.jsonl"} <= set(table["stages"]["author"]["files"]),
               "DR-SR1: the table's list of Author files still holds the events file and helper-calls.jsonl")
        # 6. The claimed-outcome filter for replay and report (the sixth change, accepted 2026-12-20): a replay or report
        # that failed on a helper fault, or was stopped, has no full log or verdict, and its own reason must stand. Only
        # a claimed `done` is held to the exit rules, and it is held to all of them.
        replay_exit = ["replay.exit.rows_for_profile", "replay.exit.every_row_has_outcome", "replay.exit.failures_have_cause"]
        report_exit = ["report.exit.verdict_valid", "report.exit.log_unchanged", "report.exit.page_present"]
        for stage, bare, full, rules in (("replay", "authored", "replayed", replay_exit), ("report", "replayed", "reported", report_exit)):
            # The bare folder: the stage before has ended, and this stage has left nothing.
            run, ledger = lay(bare, None)
            for claim, blocked, skipped in (("failed", [], []), ("paused", [], []), ("done", rules, []), (None, [], rules)):
                answer = check(table, stage, "exit", run, claimed=claim, ledger=str(ledger))
                expect(answer is not None and answer["blocked"] == blocked and answer["not_checked"] == skipped,
                       f"DR-SR3 (claimed): a {stage} that left nothing and claims {claim} gave {answer}")
            run, ledger = lay(full, None)
            answer = check(table, stage, "exit", run, claimed="done", ledger=str(ledger))
            expect(answer is not None and answer["blocked"] == [] and answer["not_checked"] == [],
                   f"DR-SR3 (claimed): a {stage} that left its files and claims done gave {answer}")
        claimed_done = sorted(rule["id"] for name in ("replay", "report") for rule in table["stages"][name]["exit"] if rule.get("claimed") == "done")
        expect(claimed_done == sorted(replay_exit + report_exit), f"DR-SR3 (claimed): the replay and report exit rules that speak of done only: {claimed_done}")
        expect(not any("claimed" in rule for name in ("replay", "report") for rule in table["stages"][name]["entry"]),
               "DR-SR3 (claimed): an entry rule of replay or report names a claimed outcome")

        # ADR 0029 FF-29.2: all five stages have both lists, and each boundary's two sides name the same file and kind.
        expect(boundary_gaps(table) == [], f"ADR 0029 FF-29.2: {boundary_gaps(table)}")
        broken = copy.deepcopy(table)
        broken["stages"]["replay"]["entry"].append({"id": "replay.entry.made_up", "layer": "schema", "level": "block",
                                                     "file": "author-meta.json", "kind": "verdict", "check": "kind_valid",
                                                     "applied": False, "from": "author"})
        expect(len(boundary_gaps(broken)) == 1, "ADR 0029 FF-29.2: a replay entry reading a kind the author doesn't leave was not caught")
        no_exit = copy.deepcopy(table)
        no_exit["stages"]["resolve"]["exit"] = []
        expect(boundary_gaps(no_exit) == ["resolve has no exit list"], "ADR 0029 FF-29.2: a stage with no exit list was not caught")

        # ADR 0029 FF-29.8: resume mode takes a valid pause state, refuses author output with no pause state, and a
        # fresh start on a used folder warns.
        run, ledger = lay("paused", None)
        answer = check(table, "author", "entry", run, mode="resume")
        expect(answer is not None and answer["blocked"] == [] and "author.entry.pause_state_valid" not in answer["warned"],
               f"ADR 0029 FF-29.8: a valid pause state was refused on resume: {answer}")
        run, ledger = lay("authored", None)
        answer = check(table, "author", "entry", run, mode="resume")
        expect(answer is not None and answer["blocked"] == ["author.entry.pause_state_valid"],
               f"ADR 0029 FF-29.8: author output with no pause state was not refused on resume: {answer}")
        answer = check(table, "author", "entry", run, mode="start")
        expect(answer is not None and answer["blocked"] == [] and "author.entry.fresh" in answer["warned"],
               f"ADR 0029 FF-29.8: a fresh start on a used folder did not warn: {answer}")
        run, ledger = lay("paused", lambda r: _edit_meta(r, status="awaiting_review"))
        answer = check(table, "author", "entry", run, mode="resume")
        expect(answer is not None and answer["blocked"] == ["author.entry.pause_state_valid"],
               f"ADR 0029 FF-29.8: an ask and a review both open was not refused on resume: {answer}")
        run, ledger = lay("fresh", lambda r: (r / "author-meta.json").write_text('{"status": "awaiting_review"}\n'))
        answer = check(table, "author", "entry", run, mode="resume")
        expect(answer is not None and answer["blocked"] == [], f"ADR 0029 FF-29.8: an open review was refused on resume: {answer}")

        # A pause on an ask can come before any author-meta.json (seen in three app runs of 2026-12-12 and -13): the
        # pause state alone shows the state (the brainstorm's first cut), and no meta rule refuses or warns.
        run, ledger = lay("paused", lambda r: (r / "author-meta.json").unlink())
        answer = check(table, "author", "exit", run, claimed="paused", ledger=str(ledger))
        expect(answer is not None and answer["state"] == "paused" and answer["blocked"] == [] and answer["warned"] == [],
               f"AC-AP6.8: a pause with no author-meta.json yet was refused or warned: {answer}")
        answer = check(table, "author", "exit", run, claimed="done", ledger=str(ledger))
        expect(answer is not None and answer["blocked"] == ["author.exit.outcome_matches"],
               f"AC-AP6.8: a run with only a pause state that claims done was not refused: {answer}")

        # AC-AP6.8: the state the files show.
        for state, shown in (("fresh", "none"), ("authored", "authored"), ("paused", "paused"), ("failed", "failed")):
            run, _ledger = lay(state, None)
            expect(run_state(run) == shown, f"AC-AP6.8: the {state} example shows {run_state(run)}, not {shown}")

        # AC-AP6.6, AC-AP6.14, plan §3.2: the answer, the exit codes, and a check that writes nothing.
        run, ledger = lay("authored", None)
        before = _tree_hash(run)
        ledger_before = ledger.read_bytes()
        code, answer = _run_main(["check", "author", "exit", "--run-dir", str(run), "--claimed", "done", "--ledger", str(ledger)])
        expect(code == 0 and answer is not None and set(answer) == {"stage", "side", "state", "blocked", "warned", "not_checked"}
               and answer["state"] == "authored" and answer["blocked"] == [] and answer["not_checked"] == [],
               f"AC-AP6.6: a good authored exit gave {code} {answer}")
        expect(_tree_hash(run) == before and ledger.read_bytes() == ledger_before, "AC-AP6.6: a check changed the run folder or the ledger")
        code, answer = _run_main(["check", "author", "exit", "--run-dir", str(run), "--claimed", "failed", "--ledger", str(ledger)])
        expect(code == 2 and answer is not None and answer["blocked"] == ["author.exit.outcome_matches"],
               f"AC-AP6.6: a blocked exit gave {code} {answer}")
        code, answer = _run_main(["check", "author", "exit", "--run-dir", str(run)])
        expect(code == 0 and answer is not None and answer["not_checked"] == ["author.exit.outcome_matches", "author.exit.authored_sealed"],
               f"AC-AP6.6: a rule whose file wasn't named was not reported as not checked: {code} {answer}")
        code, answer = _run_main(["check", "resolve", "entry", "--run-dir", str(run)])
        expect(code == 3 and answer is None, f"AC-AP6.14: a stage with no applied rule gave {code}")
        code, answer = _run_main(["check", "author", "sideways", "--run-dir", str(run)])
        expect(code == 3, f"plan §3.2: a wrong argument gave {code}")
        code, _answer = _run_main(["example", "fresh", "--run-dir", str(run)])
        expect(code == 3 and _tree_hash(run) == before, f"plan §3.2: example wrote into a folder that isn't empty ({code})")

    # The reason map: the longest prefix wins, and an unknown prefix is unmapped.
    expect(derive_code("no_progress: device_lost now", table) == "device_lost", "DR-AP3: device_lost does not win over no_progress")
    expect(derive_code("no_progress: 3 failed acts", table) == "no_progress", "DR-AP3: no_progress did not derive")
    expect(derive_code("unlocated", table) == "unmapped", "DR-AP3: an unknown prefix did not derive unmapped")

    for failure in failures:
        print(f"[FAIL] {failure}")
    if failures:
        print(f"selftest: FAIL ({len(failures)} failures)")
        return 2
    print("selftest: PASS (stage contract: examples, boundaries, resume mode, answer and exit codes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
