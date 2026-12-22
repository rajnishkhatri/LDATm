"""A stage's state, from its rows or from the run's files (spec ldatm-console, DR-CN3 and AC-CN1.16, 1.19, 1.20; ADR 0032).

Standard library and the console's own modules only. `stages` is a pure function of what one read of a run folder
found: five stages in order, each in one state of DR-CN3. A stage that has rows of its own in the events file is read
from them; a stage with none is read from the files, by the stage runner's routing table (spec ldatm-stage-runner,
DR-SR1), which DR-CN3 names as its source. The Resolve stage never has rows.
"""
from __future__ import annotations

import functools
import json
import pathlib

import words

STAGES = ("intake", "resolve", "author", "replay", "report")
CONTRACT_TABLE = pathlib.Path(__file__).resolve().parent.parent.parent / "ldatm-skills-bundle" / "_ldatm" / "schemas" / "stage-contract.json"
# What the intake helper leaves when a run can go past intake: `ready`, or what it writes for the platform whose
# provisioning it defers today. The stage runner reads the same two (its `isProvisioned`).
PROVISIONED = ("ready", "deferred_android")
# How many lines of the replay log a run profile asks for: the helpers' own table (stage_contract.py), which a test compares.
PROFILE_RUNS = {"single": 1, "rehearsal": 20}
AUTHOR_FILES = ("author-meta.json", "author-steps.jsonl", "pause-state.json")
MS = 1000

APPROVED_FACT = "approved by a person"
NO_WALKTHROUGH = "no walkthrough was asked for"
AUTHOR_FAILED = "the Author stage failed"


def count_of(number: int, one: str, many: str) -> str:
    return f"{number} {one if number == 1 else many}"


@functools.lru_cache(maxsize=1)
def contract_reasons() -> tuple[tuple[tuple[str, str], ...], dict[str, str]]:
    """From the helpers' contract table: each stored-reason prefix with the code it gives, and each code's class.
    Both are empty when the table can't be read."""
    try:
        table = json.loads(CONTRACT_TABLE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        # The helpers' folder is not beside the console, or its table is damaged: every stored reason reads `unmapped`.
        table = {}
    reasons = table.get("reasons") if isinstance(table, dict) else None
    pairs, classes = [], {}
    for item in reasons if isinstance(reasons, list) else []:
        if isinstance(item, dict) and isinstance(item.get("code"), str):
            pairs += [(prefix, item["code"]) for prefix in item.get("prefixes") or [] if isinstance(prefix, str)]
            if isinstance(item.get("class"), str):
                classes[item["code"]] = item["class"]
    return tuple(pairs), classes


def failure_code(meta: dict) -> str:
    """DR-CN3: a failed Author stage's code: its `failure_code`, else the code the contract table maps its stored reason to."""
    code = meta.get("failure_code")
    if isinstance(code, str) and code:
        return code
    stored = meta.get("failure_reason")
    stored = stored if isinstance(stored, str) else ""
    matches = [(len(prefix), code) for prefix, code in contract_reasons()[0] if stored.startswith(prefix)]
    return max(matches)[1] if matches else "unmapped"


def ask_ids(facts) -> set[str]:
    """The questions a run asked: the asks its rows, its step file and its asks folder name."""
    ids = [row.get("open_id") for row in facts.events if row.get("type") == "paused" and row.get("kind") in ("ask", "unavailable")]
    ids += [line.get("ask_id") for line in facts.steps if line.get("phase") == "ask"]
    return {item for item in ids if isinstance(item, str)} | set(facts.asks)


def replay_fact(facts) -> str | None:
    """DR-CN3: "N of M steps passed", from the newest line of the replay log."""
    if not facts.replay:
        return None
    steps = facts.replay[-1].get("steps")
    steps = [step for step in steps if isinstance(step, dict)] if isinstance(steps, list) else []
    passed = sum(1 for step in steps if step.get("missed") is not True and step.get("amber") is not True)
    return f"{passed} of {count_of(len(steps), 'step', 'steps')} passed"


def fact_of(stage: str, facts) -> str | None:
    """DR-CN3: the one fact of a finished stage."""
    if stage == "intake":
        return APPROVED_FACT
    if stage == "resolve":
        steps = facts.trace.get("steps")
        return count_of(len(steps), "step", "steps") if isinstance(steps, list) else None
    if stage == "author":
        ends = [row for row in facts.stage_rows("author") if row.get("type") == "stage_ended"]
        turns = [row["usage"].get("turns") for row in ends if isinstance(row.get("usage"), dict)]
        said = [count_of(sum(t for t in turns if isinstance(t, int)), "model turn", "model turns")] if ends else []
        said.append(count_of(len(facts.device_lines()), "device step", "device steps"))
        said.append(count_of(len(ask_ids(facts)), "question", "questions"))
        return ", ".join(said)
    if stage == "replay":
        return replay_fact(facts)
    verdict = facts.verdict.get("verdict")
    return verdict if isinstance(verdict, str) else None


def blank(stage: str, state: str, src: str) -> dict:
    return {"stage": stage, "state": state, "fact": None, "reason": None, "class": None, "rules": [], "ms": None, "at": None, "ended_at": None, "src": src}


def refused_on_entry(stage: str, end: dict, facts) -> bool:
    """Whether a segment ended before it began: the Author stage, with no row between its start and its end."""
    inside = [row for row in facts.events if row.get("stage") == stage and row.get("segment") == end.get("segment")
              and row.get("type") not in ("stage_started", "stage_ended", "run_card")]
    return stage == "author" and not inside


def from_rows(stage: str, rows: list[dict], facts) -> dict:
    """DR-CN3, the rows' column. The last stage row decides; a pause is the `paused` row or the end row that follows it."""
    last = rows[-1]
    kind, outcome = last.get("type"), last.get("outcome")
    out = blank(stage, "running", "events")
    out["at"] = rows[0].get("at") if isinstance(rows[0].get("at"), str) else None
    took = [row.get("ms") for row in rows if row.get("type") == "stage_ended"]
    out["ms"] = sum(ms for ms in took if isinstance(ms, int) and not isinstance(ms, bool)) if took else None
    if kind == "paused" or (kind == "stage_ended" and outcome == "paused"):
        out["state"] = "needs_you"
    elif kind == "stage_ended" and outcome == "done":
        out.update(state="done", fact=fact_of(stage, facts), ended_at=last.get("at"))
    elif kind == "stage_ended":
        reason = last.get("reason") if isinstance(last.get("reason"), str) else "unmapped"
        blocked = last["exit"].get("blocked") if isinstance(last.get("exit"), dict) else None
        out.update(state=words.kind_of(reason, refused_on_entry(stage, last, facts)), reason=reason,
                   rules=[rule for rule in blocked if isinstance(rule, str)] if isinstance(blocked, list) else [], ended_at=last.get("at"))
        out["class"] = last.get("class") if isinstance(last.get("class"), str) else None
    return out


def timed(out: dict, source: dict) -> dict:
    """A stage read from files takes its times from the file the stage itself wrote, where that file has them."""
    for key, field in (("at", "started_at"), ("ended_at", "finished_at")):
        out[key] = source.get(field) if isinstance(source.get(field), str) else None
    seconds = source.get("duration_s")
    out["ms"] = round(seconds * MS) if isinstance(seconds, (int, float)) and not isinstance(seconds, bool) else None
    return out


def author_start(facts) -> str | None:
    """When an Author stage with no rows began: its meta file's start; else the first time in its step file."""
    if isinstance(facts.meta.get("started_at"), str):
        return facts.meta["started_at"]
    return next((line["started_at"] for line in facts.steps if isinstance(line.get("started_at"), str)), None)


def replay_complete(facts) -> bool:
    profile = facts.intake.get("run_profile")
    wanted = PROFILE_RUNS.get(profile) if isinstance(profile, str) else None
    return wanted is not None and len(facts.replay) >= wanted


def from_files(stage: str, facts, before: dict[str, str], retry_open: bool) -> dict:
    """DR-CN3, the files' column, in the order the stage runner's routing table reads a folder (DR-SR1)."""
    out = blank(stage, "waiting", "files")
    reported = facts.has("verdict.json") and facts.has("verdict.html")
    if stage == "intake":
        if not facts.has("intake.json"):
            out["state"] = "needs_you" if facts.has("server-state.json") else "waiting"
        elif facts.approved:
            status = facts.intake["provision"].get("status") if isinstance(facts.intake.get("provision"), dict) else None
            if status in PROVISIONED:
                timed(out, facts.intake).update(state="done", fact=APPROVED_FACT)
            else:
                out["state"] = "needs_you" if retry_open else "running"
                out["at"] = facts.intake.get("started_at") if isinstance(facts.intake.get("started_at"), str) else None
    elif stage == "resolve":
        if before["intake"] == "done":
            if facts.has("navigation-trace.json"):
                timed(out, facts.trace).update(state="done", fact=fact_of("resolve", facts))
            elif facts.intake.get("want_resolve_walkthrough") is True:
                out["state"] = "needs_you"
            else:
                out.update(state="skipped", fact=NO_WALKTHROUGH)
    elif stage == "author":
        status = facts.meta.get("status")
        if before["intake"] != "done" or before["resolve"] not in ("done", "skipped"):
            pass
        elif facts.has("pause-state.json") or status == "awaiting_review":
            out["state"] = "needs_you"
            out["at"] = author_start(facts)
        elif status == "authored":
            timed(out, facts.meta).update(state="done", fact=fact_of("author", facts))
        elif status == "attempted_and_failed":
            code = failure_code(facts.meta)
            timed(out, facts.meta).update(state=words.kind_of(code), reason=code, **{"class": contract_reasons()[1].get(code)})
        elif any(facts.has(name) for name in AUTHOR_FILES):
            out["state"] = "running"
            out["at"] = author_start(facts)
    elif stage == "replay":
        if before["author"] in words.ENDING_KINDS:
            if facts.has("verdict.json"):
                out.update(state="skipped", fact=AUTHOR_FAILED)
        elif before["author"] == "done" and facts.replay:
            out["state"] = "done" if replay_complete(facts) or reported else "running"
            out["fact"] = replay_fact(facts) if out["state"] == "done" else None
    elif reported:
        timed(out, facts.verdict).update(state="done", fact=fact_of("report", facts))
    return out


def stages(facts, retry_open: bool) -> list[dict]:
    """The five stages in order, each with its state of DR-CN3. `retry_open` says the retry-or-stop page answers."""
    out: list[dict] = []
    before: dict[str, str] = {}
    for stage in STAGES:
        rows = facts.stage_rows(stage)
        found = from_rows(stage, rows, facts) if rows else from_files(stage, facts, before, retry_open)
        before[stage] = found["state"]
        out.append(found)
    ended = next((n for n, found in enumerate(out) if found["state"] in words.ENDING_KINDS), None)
    for found in out[ended + 1:] if ended is not None else []:
        if found["state"] == "waiting":
            found["state"] = "not_reached"
    return out
