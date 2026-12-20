#!/usr/bin/env python3
"""LDATm stage tally: how far each run folder got, grouped by agent, model and platform. Read only.

Spec ldatm-author-port, F3 (AC-AP3.1 to AC-AP3.8). It writes nothing: not into a run folder and not into this
repository. It prints to standard output.

    stage_tally.py --runs-root <dir> [--json] [--ledger <path>]
    stage_tally.py selftest

Stdlib only; run it with -B so no bytecode is written beside it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

from stage_contract import check as contract_check, derive_code, load_table

# The stage contract table (ADR 0029): the author's files (DR-AP6), the reason map and its classes (DR-AP3).
TABLE = load_table()
AUTHOR_FILES = tuple(TABLE["stages"]["author"]["files"])
REASON_CLASS = {entry["code"]: entry["class"] for entry in TABLE["reasons"]}

STAGES = ("none", "intake", "resolve", "author", "replay", "report")

# The ten row types of the events file (spec §6.1). `src/wire/events.ts` holds the same list; a test keeps them equal.
EVENT_TYPES = ("run_card", "stage_started", "stage_ended", "paused", "resumed", "model_turn", "thinking", "tool_call", "tool_result", "tool_refused")

UNKNOWN = "unknown"


def _read_json(path: Path, unreadable: list[str]):
    """The parsed file, None when it is missing, or None with its name noted when it can't be read or parsed."""
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        unreadable.append(path.name)
        return None


def _rows(path: Path, unreadable: list[str]) -> list[dict]:
    """The rows of a JSON-lines file that parse as objects. A line that doesn't parse is skipped."""
    if not path.is_file():
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        unreadable.append(path.name)
        return []
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _events(path: Path, unreadable: list[str]) -> tuple[list[dict], int, int]:
    """AC-AP5.11: the events file's rows, and the counts of lines that don't parse and rows of an unknown type.
    Both are skipped and counted; neither stops the tally."""
    if not path.is_file():
        return [], 0, 0
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        unreadable.append(path.name)
        return [], 0, 0
    rows, torn, unknown = [], 0, 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            torn += 1
            continue
        if not isinstance(row, dict) or row.get("type") not in EVENT_TYPES:
            unknown += 1
            continue
        rows.append(row)
    return rows, torn, unknown


def _text(value) -> str | None:
    return value if isinstance(value, str) and value.strip() and value != UNKNOWN else None


def _obj(value) -> dict:
    return value if isinstance(value, dict) else {}


def furthest_stage(run: Path) -> str:
    """DR-AP6: read from which files exist, latest first."""
    if (run / "verdict.json").exists():
        return "report"
    if (run / "replay-log.jsonl").exists():
        return "replay"
    if any((run / name).exists() for name in AUTHOR_FILES):
        return "author"
    if (run / "navigation-trace.json").exists():
        return "resolve"
    if (run / "intake.json").exists():
        return "intake"
    return "none"


def run_facts(run: Path, ledger: str | None = None) -> dict:
    """AC-AP3.3: one run's facts. Reads only."""
    unreadable: list[str] = []
    intake = _read_json(run / "intake.json", unreadable)
    meta = _read_json(run / "author-meta.json", unreadable)
    verdict = _read_json(run / "verdict.json", unreadable)
    session = _read_json(run / "agent-session.json", unreadable)
    events, torn, unknown_types = _events(run / "run-events.jsonl", unreadable)
    card = next((row for row in events if row.get("type") == "run_card"), {})
    starts = sum(1 for row in events if row.get("type") == "stage_started")
    ends = [row for row in events if row.get("type") == "stage_ended"]
    provenance = _obj(_obj(verdict).get("provenance"))
    meta_d = _obj(meta)

    agent = _text(provenance.get("agent")) or _text(meta_d.get("agent")) or _text(card.get("agent")) or UNKNOWN
    model = _text(provenance.get("model")) or _text(meta_d.get("model")) or _text(card.get("model_requested")) or UNKNOWN
    platform = _text(_obj(_obj(intake).get("target")).get("platform")) or UNKNOWN
    stage = furthest_stage(run)
    reached_author = STAGES.index(stage) >= STAGES.index("author")

    app = (run / "agent-session.json").exists() or agent.startswith("ldatm-app")
    path = "app" if app else ("skill" if reached_author else "none")
    fixture = (
        (isinstance(session, dict) and "fixture_acts" in session)
        or card.get("fixture") is True
        or agent.endswith("/scripted")
        or model == "scripted"
    )

    status = meta_d.get("status") if isinstance(meta_d.get("status"), str) else None
    if not reached_author:
        author = None
    elif status is not None:
        author = status
    elif "author-meta.json" in unreadable:
        author = "meta_unreadable"
    elif (run / "pause-state.json").is_file():
        author = "paused"
    else:
        author = "no_meta"
    if verdict is not None:
        replay = _text(_obj(verdict).get("verdict")) or UNKNOWN
    elif "verdict.json" in unreadable:
        replay = "verdict_unreadable"
    elif (run / "replay-log.jsonl").exists():
        replay = "log_no_verdict"
    else:
        replay = None

    reason = meta_d.get("failure_reason") if isinstance(meta_d.get("failure_reason"), str) else ""
    failed = status == "attempted_and_failed"
    code = derive_code(reason, TABLE) if failed else None
    infra = failed and REASON_CLASS.get(code) == "infra"
    # ADR 0029 FF-29.M1: the author's exit check over the folder as it is. No claim is known for an old run, so the
    # outcome rule isn't checked; the seal is checked only against a ledger the caller names.
    checked = contract_check(TABLE, "author", "exit", run, ledger=ledger) if reached_author else None
    # AC-AP3.6, T9-d: no verdict, and the report stage's entry holds (the brainstorm's first cut): the replay left
    # rows, or the author's exit is failed. The report reads intake.json, so it must parse.
    replay_rows = _rows(run / "replay-log.jsonl", []) if verdict is None else []
    report_ready = (
        not (run / "verdict.json").exists()
        and isinstance(intake, dict)
        and (len(replay_rows) > 0 or failed)
    )
    return {
        "name": run.name,
        "stage": stage,
        "finished": (run / "verdict.json").exists(),
        "agent": agent,
        "model": model,
        "platform": platform,
        "path": path,
        "fixture": bool(fixture),
        "author": author,
        "replay": replay,
        "failed": failed,
        "infra": bool(infra),
        "code": code,
        "report_ready": bool(report_ready),
        "events": {
            "with_card": int(bool(card)),
            "start_without_end": int(starts > len(ends)),
            "dropped_rows": sum(row["dropped_rows"] for row in ends if isinstance(row.get("dropped_rows"), int)),
            "torn_lines": torn,
            "unknown_types": unknown_types,
        },
        "exit_check": None if checked is None else {"blocked": checked["blocked"], "warned": checked["warned"]},
        "unreadable": sorted(set(unreadable)),
    }


def _is_batch_folder(path: Path) -> bool:
    return (path / "batch.json").is_file() and not (path / "intake.json").exists()


def _count(counter: dict, key) -> None:
    if key is not None:
        counter[key] = counter.get(key, 0) + 1


def tally(runs_root: Path, ledger: str | None = None) -> dict:
    """Every run folder under the root, its facts, and counts by group. Never pooled into one rate (AC-AP3.4)."""
    runs: list[dict] = []
    not_runs: list[str] = []
    for child in sorted(runs_root.iterdir()):
        if not child.is_dir() or child.name.startswith((".", "_")):
            continue
        if _is_batch_folder(child):
            not_runs.append(child.name)
            continue
        runs.append(run_facts(child, ledger))
    groups: dict[tuple, dict] = {}
    for run in runs:
        key = ("fixture" if run["fixture"] else "real", run["agent"], run["model"], run["platform"])
        group = groups.setdefault(key, {
            "key": list(key), "runs": 0, "stages": {}, "finished": 0, "paths": {}, "author": {}, "replay": {},
            "failed": 0, "infra": 0, "report_ready": 0, "unreadable": {}, "codes": {}, "checked": 0, "exit_checks": {},
            "authored_but_blocked": 0,
            "events": {"with_card": 0, "start_without_end": 0, "dropped_rows": 0, "torn_lines": 0, "unknown_types": 0},
        })
        group["runs"] += 1
        _count(group["stages"], run["stage"])
        group["finished"] += int(run["finished"])
        _count(group["paths"], run["path"])
        _count(group["author"], run["author"])
        _count(group["replay"], run["replay"])
        group["failed"] += int(run["failed"])
        group["infra"] += int(run["infra"])
        group["report_ready"] += int(run["report_ready"])
        _count(group["codes"], run["code"])
        for name, value in run["events"].items():
            group["events"][name] += value
        if run["exit_check"] is not None:
            group["checked"] += 1
            for level, ids in (("block", run["exit_check"]["blocked"]), ("warn", run["exit_check"]["warned"])):
                for rule_id in ids:
                    _count(group["exit_checks"].setdefault(rule_id, {}), level)
            if run["author"] == "authored" and run["exit_check"]["blocked"]:
                group["authored_but_blocked"] += 1
        for name in run["unreadable"]:
            _count(group["unreadable"], name)
    ordered = sorted(groups.values(), key=lambda g: (-g["runs"], g["key"]))
    return {
        "runs_root": str(runs_root),
        "run_count": len(runs),
        "not_runs": not_runs,
        "report_ready": sum(int(run["report_ready"]) for run in runs),
        "unreadable_runs": sum(1 for run in runs if run["unreadable"]),
        "groups": ordered,
        "runs": runs,
    }


def _counts(counter: dict, order: tuple = ()) -> str:
    if not counter:
        return "none"
    keys = [k for k in order if k in counter] + sorted(k for k in counter if k not in order)
    return ", ".join(f"{k} {counter[k]}" for k in keys)


def render(result: dict) -> str:
    lines = [
        f"LDATm stage tally: {result['runs_root']}",
        f"Run folders: {result['run_count']}; not a run: {len(result['not_runs'])} (batch folders); runs with an unreadable file: {result['unreadable_runs']}",
        f"The report could take: {result['report_ready']} (no verdict.json, and the replay left rows or the author's exit is failed)",
        "Counts are by group and are never pooled into one rate. The author's outcomes and the replay's are separate columns.",
    ]
    for group in result["groups"]:
        kind, agent, model, platform = group["key"]
        lines += [
            "",
            f"Group: {kind} · agent {agent} · model {model} · platform {platform}: {group['runs']} runs",
            f"  furthest stage: {_counts(group['stages'], STAGES)}",
            f"  finished (verdict.json): {group['finished']}",
            f"  path: {_counts(group['paths'], ('app', 'skill', 'none'))}",
            f"  author outcomes: {_counts(group['author'])}",
            f"  replay outcomes: {_counts(group['replay'])}",
            f"  infrastructure: {group['infra']} of {group['failed']} failed author ends",
            f"  reason codes: {_counts(group['codes'])}",
            f"  the report could take: {group['report_ready']}",
            "  events: card {with_card}, start without end {start_without_end}, dropped rows {dropped_rows}, "
            "torn lines {torn_lines}, unknown types {unknown_types}".format(**group["events"]),
            f"  authored while the exit check blocks: {group['authored_but_blocked']}",
        ]
        for rule_id in sorted(group["exit_checks"]):
            for level, count in sorted(group["exit_checks"][rule_id].items()):
                lines.append(f"  exit check: {rule_id} {level} {count} of {group['checked']}")
        if group["unreadable"]:
            lines.append(f"  unreadable files: {_counts(group['unreadable'])}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------------------------------
# selftest: run folders built in a temporary directory (AC-AP3.8)


def _write(run: Path, files: dict) -> None:
    run.mkdir(parents=True, exist_ok=True)
    for name, body in files.items():
        target = run / name
        if body is None:
            target.mkdir(parents=True, exist_ok=True)
        elif isinstance(body, str):
            target.write_text(body, encoding="utf-8")
        elif isinstance(body, list):
            target.write_text("".join(json.dumps(row) + "\n" for row in body), encoding="utf-8")
        else:
            target.write_text(json.dumps(body), encoding="utf-8")


def _intake(platform: str = "ios") -> dict:
    return {"run_id": "r", "target": {"platform": platform}, "test_source": {"path": "/s/prose/case.md"}}


def _hashes(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}


def _built_set(root: Path) -> None:
    """One folder for each stage reached and each group. Every value here is made up by hand."""
    ios = _intake()
    _write(root / "r01-intake", {"intake.json": ios})
    _write(root / "r02-resolve", {"intake.json": ios, "navigation-trace.json": {"run_id": "r"}})
    _write(root / "r03-skill-failed-infra", {
        "intake.json": ios,
        "author-steps.jsonl": [{"phase": "observe"}],
        "author-meta.json": {"status": "attempted_and_failed", "failure_reason": "no_progress: device_lost", "agent": "cursor", "model": "model-a"},
    })
    _write(root / "r04-skill-failed-agent", {
        "intake.json": ios,
        "author-meta.json": {"status": "attempted_and_failed", "failure_reason": "no_progress: loop ended without finalize", "agent": "cursor", "model": "model-a"},
    })
    _write(root / "r05-app-usage-limit", {
        "intake.json": ios,
        "agent-session.json": {"session_id": "s", "ended_by": "api_usage_limit"},
        "author-meta.json": {"status": "attempted_and_failed", "failure_reason": "api_usage_limit: unknown: API Error: 400"},
        "run-events.jsonl": [{"schema": 1, "run_id": "r", "seq": 1, "at": "t", "type": "run_card", "stage": "author", "segment": 1,
                              "agent": "ldatm-app", "model_requested": "model-b", "loop": "claude-sdk", "fixture": False}],
    })
    _write(root / "r06-replay-no-verdict", {
        "intake.json": ios,
        "author-meta.json": {"status": "authored", "agent": "cursor", "model": "model-a", "script_path": "case.py"},
        "case.py": "print('flow')\n",
        "replay-log.jsonl": [{"run_index": 1, "outcome": "fail", "cause": "app"}],
    })
    _write(root / "r07-report", {
        "intake.json": ios,
        "author-meta.json": {"status": "authored", "agent": "cursor", "model": "model-a"},
        "replay-log.jsonl": [{"run_index": 1, "outcome": "pass"}],
        "verdict.json": {"verdict": "PASS", "provenance": {"agent": "claude", "model": "model-c"}},
    })
    _write(root / "r08-fixture", {
        "intake.json": ios,
        "agent-session.json": {"session_id": "s", "fixture_acts": []},
        "author-meta.json": {"status": "attempted_and_failed", "failure_reason": "no_progress: loop ended without finalize"},
    })
    _write(root / "r09-meta-unreadable", {"intake.json": ios, "author-meta.json": "{not json"})
    _write(root / "r10-empty", {})
    _write(root / "r11-android", {"intake.json": _intake("android")})
    _write(root / "r12-intake-unreadable", {"intake.json": "[", "author-steps.jsonl": ""})
    _write(root / "batch-20261201-000000", {"batch.json": {"runs": []}, "batch-summary.md": "# batch\n"})
    (root / ".DS_Store").write_text("", encoding="utf-8")


def run_selftest() -> int:
    failures: list[str] = []

    def expect(cond: bool, msg: str) -> None:
        if not cond:
            failures.append(msg)

    with tempfile.TemporaryDirectory(prefix="ldatm-tally-") as tmp:
        root = Path(tmp)
        _built_set(root)
        before = _hashes(root)
        try:
            result = tally(root)
            text = render(result)
        except Exception as exc:  # the selftest reports every case as failed rather than stopping
            failures.append(f"AC-AP3.1: the tally raised {type(exc).__name__}: {exc}")
            result, text = {}, ""
        after = _hashes(root)
        expect(before == after, "AC-AP3.1: a file in the built run folders changed during the tally")

        runs = {r["name"]: r for r in result.get("runs", [])}
        expect(result.get("not_runs") == ["batch-20261201-000000"], f"a batch folder is not a run: {result.get('not_runs')!r}")
        expect(len(runs) == 12, f"AC-AP3.3: twelve run folders, got {len(runs)}")

        stage = {name: r.get("stage") for name, r in runs.items()}
        expect(stage == {
            "r01-intake": "intake", "r02-resolve": "resolve", "r03-skill-failed-infra": "author", "r04-skill-failed-agent": "author",
            "r05-app-usage-limit": "author", "r06-replay-no-verdict": "replay", "r07-report": "report", "r08-fixture": "author",
            "r09-meta-unreadable": "author", "r10-empty": "none", "r11-android": "intake", "r12-intake-unreadable": "author",
        }, f"DR-AP6: the furthest stage of each run: {stage!r}")
        expect([n for n, r in runs.items() if r.get("finished")] == ["r07-report"], "AC-AP3.3: only a run with verdict.json is finished")

        def who(name: str) -> tuple:
            r = runs.get(name, {})
            return (r.get("agent"), r.get("model"), r.get("platform"), r.get("path"), r.get("fixture"))

        expect(who("r07-report") == ("claude", "model-c", "ios", "skill", False), f"the verdict's agent and model come first: {who('r07-report')!r}")
        expect(who("r03-skill-failed-infra") == ("cursor", "model-a", "ios", "skill", False), f"author-meta.json next: {who('r03-skill-failed-infra')!r}")
        expect(who("r05-app-usage-limit") == ("ldatm-app", "model-b", "ios", "app", False), f"the run card last: {who('r05-app-usage-limit')!r}")
        expect(who("r08-fixture") == ("unknown", "unknown", "ios", "app", True), f"a fixture run: {who('r08-fixture')!r}")
        expect(who("r11-android") == ("unknown", "unknown", "android", "none", False), f"the platform from intake.json: {who('r11-android')!r}")
        expect(who("r12-intake-unreadable")[2] == "unknown", "AC-AP3.3: no readable intake, platform unknown")

        unreadable = {name: r.get("unreadable") for name, r in runs.items() if r.get("unreadable")}
        expect(unreadable == {"r09-meta-unreadable": ["author-meta.json"], "r12-intake-unreadable": ["intake.json"]},
               f"AC-AP3.2: an unparseable file is counted for its run and the tally goes on: {unreadable!r}")

        groups = {tuple(g["key"]): g for g in result.get("groups", [])}
        expect(set(groups) == {
            ("real", "cursor", "model-a", "ios"), ("real", "claude", "model-c", "ios"), ("real", "ldatm-app", "model-b", "ios"),
            ("real", "unknown", "unknown", "ios"), ("real", "unknown", "unknown", "android"), ("real", "unknown", "unknown", "unknown"),
            ("fixture", "unknown", "unknown", "ios"),
        }, f"AC-AP3.4: groups by agent, model and platform, unknown and fixture apart: {sorted(groups)!r}")
        cursor = groups.get(("real", "cursor", "model-a", "ios"), {})
        expect(cursor.get("runs") == 3, f"cursor group runs: {cursor.get('runs')!r}")
        expect(cursor.get("author") == {"attempted_and_failed": 2, "authored": 1}, f"AC-AP3.5: the author's outcomes: {cursor.get('author')!r}")
        expect(cursor.get("replay") == {"log_no_verdict": 1}, f"AC-AP3.5: the replay's outcomes, apart: {cursor.get('replay')!r}")
        expect(cursor.get("failed") == 2 and cursor.get("infra") == 1, f"AC-AP3.5: one of two failed ends is infrastructure: {cursor!r}")
        app = groups.get(("real", "ldatm-app", "model-b", "ios"), {})
        expect(app.get("infra") == 1 and app.get("failed") == 1, f"api_usage_limit is infrastructure: {app!r}")
        expect(groups.get(("real", "claude", "model-c", "ios"), {}).get("replay") == {"PASS": 1}, "the verdict's outcome")

        # AC-AP3.6: no verdict, and the report's entry holds: the replay left rows, or the author's exit is failed.
        t9d = sorted(n for n, r in runs.items() if r.get("report_ready"))
        expect(t9d == ["r03-skill-failed-infra", "r04-skill-failed-agent", "r05-app-usage-limit", "r06-replay-no-verdict", "r08-fixture"],
               f"AC-AP3.6: the runs the report could take: {t9d!r}")
        expect(result.get("report_ready") == 5, f"AC-AP3.6: the count: {result.get('report_ready')!r}")
        for needle in ("cursor", "model-a", "fixture", "unknown", "not a run: 1", "report could take: 5"):
            expect(needle in text, f"the printed tally names {needle!r}")

    # ADR 0027 FF-27.M1 and ADR 0029 FF-29.M1: the events file's rows, and the exit check over each run.
    with tempfile.TemporaryDirectory(prefix="ldatm-tally-") as tmp:
        root = Path(tmp)
        common = {"schema": 1, "run_id": "r", "at": "t", "stage": "author", "segment": 1}
        card = {**common, "seq": 1, "type": "run_card", "agent": "ldatm-app", "model_requested": "model-e", "loop": "claude-sdk", "fixture": False}
        started = {**common, "seq": 2, "type": "stage_started", "mode": "start", "entry": {"blocked": [], "warned": []}}
        ended = {**common, "seq": 3, "type": "stage_ended", "outcome": "failed", "reason": "max_turns", "class": "cap", "ms": 1,
                 "usage": {"turns": 1, "usd": 0, "tool_calls": 0}, "exit": {"blocked": [], "warned": []}, "dropped_rows": 2, "damaged_rows": 0}
        failed_meta = {"status": "attempted_and_failed", "failure_reason": "max_turns: 150", "agent": "ldatm-app", "model": "model-e"}
        _write(root / "e1-ended", {"intake.json": _intake(), "author-meta.json": failed_meta, "run-events.jsonl": [card, started, ended]})
        # A start row and no end row, a row of a type nobody knows, and a torn last line.
        _write(root / "e2-torn", {"intake.json": _intake(), "author-meta.json": {**failed_meta, "failure_reason": "unlocated"},
                                   "run-events.jsonl": "".join(json.dumps(row) + "\n" for row in [card, started, {**common, "seq": 3, "type": "chat"}])
                                   + '{"schema":1,"run_id":"r","se'})
        _write(root / "e3-authored-no-script", {"intake.json": _intake(), "author-meta.json": {"status": "authored", "agent": "ldatm-app", "model": "model-e"},
                                                 "run-events.jsonl": [card]})
        try:
            got = tally(root)
            group = next((g for g in got["groups"] if g["key"] == ["real", "ldatm-app", "model-e", "ios"]), {})
            text = render(got)
        except Exception as exc:
            failures.append(f"ADR 0027 FF-27.M1: the tally raised {type(exc).__name__}: {exc}")
            group, text = {}, ""
        expect(group.get("runs") == 3, f"the events group: {group!r}")
        expect(group.get("events") == {"with_card": 3, "start_without_end": 1, "dropped_rows": 2, "torn_lines": 1, "unknown_types": 1},
               f"ADR 0027 FF-27.M1: the events columns: {group.get('events')!r}")
        expect(group.get("codes") == {"max_turns": 1, "unmapped": 1}, f"ADR 0029 FF-29.M1: the codes by the table's map: {group.get('codes')!r}")
        expect(group.get("exit_checks") == {"author.exit.reason_mapped": {"warn": 1}, "author.exit.authored_has_script": {"block": 1}},
               f"ADR 0029 FF-29.M1: each check's warns and blocks: {group.get('exit_checks')!r}")
        expect(group.get("authored_but_blocked") == 1, f"ADR 0029 FF-29.M1: a run that says authored while the exit check blocks: {group!r}")
        expect(group.get("checked") == 3, f"ADR 0029 FF-29.M1: the runs the exit check read: {group!r}")
        for needle in ("events: card 3, start without end 1, dropped rows 2, torn lines 1, unknown types 1",
                       "reason codes: max_turns 1, unmapped 1", "authored while the exit check blocks: 1",
                       "author.exit.authored_has_script block 1 of 3", "author.exit.reason_mapped warn 1 of 3"):
            expect(needle in text, f"the printed tally names {needle!r}")

    with tempfile.TemporaryDirectory(prefix="ldatm-tally-") as tmp:
        root = Path(tmp)
        _write(root / "a", {"intake.json": _intake(), "replay-log.jsonl": [{"outcome": "pass"}]})
        _write(root / "b", {"intake.json": _intake(), "author-meta.json": {"status": "attempted_and_failed", "failure_reason": "max_turns: 150"}})
        _write(root / "c", {"intake.json": _intake(), "author-meta.json": {"status": "authored"}})
        _write(root / "d", {"intake.json": _intake(), "replay-log.jsonl": "", "verdict.json": {"verdict": "FAIL"}})
        try:
            two = tally(root)
            expect(two.get("report_ready") == 2 and "report could take: 2" in render(two), f"AP32: a built set with two such runs prints 2: {two.get('report_ready')!r}")
        except Exception as exc:
            failures.append(f"AP32: the tally raised {type(exc).__name__}: {exc}")

    if failures:
        for failure in failures:
            print(f"[FAIL] {failure}")
        return 2
    print("selftest: PASS (stage_tally read only, stages, groups, columns, unreadable files, the report's count)")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["selftest"]:
        return run_selftest()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs-root", required=True, help="the folder that holds the run folders")
    ap.add_argument("--json", action="store_true", help="print the tally as JSON")
    ap.add_argument("--ledger", help="the seal ledger the exit check verifies authored runs against; without it the seal isn't checked")
    ns = ap.parse_args(args)
    root = Path(ns.runs_root)
    if not root.is_dir():
        print(f"not a folder: {root}", file=sys.stderr)
        return 2
    result = tally(root, ns.ledger)
    print(json.dumps(result, indent=2, sort_keys=True) if ns.json else render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
