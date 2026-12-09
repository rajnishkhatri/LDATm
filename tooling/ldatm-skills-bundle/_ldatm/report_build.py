#!/usr/bin/env python3
"""report_build — deterministic read-only verdict & stage-duration report builder (P05).

Reads intake.json, optional navigation-trace.json, optional author-meta.json,
and replay-log.jsonl inside a run directory. Verifies replay-log.jsonl sha256
is never mutated (AC-5.1), enforces the Amber rule (AC-4.1), computes exact
stage durations + pass/amber/fail rates (AC-5.2), and writes verdict.json,
verdict.md, and verdict.html.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import hashlib
import html
import json
import statistics
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from schema_check import validate_payload

DEFAULT_SUBJECTS = Path.home() / "Documents" / "LDATm-subjects"
RUNG_RANK = {"id": 5, "text": 4, "structural": 3, "offset+under-tap": 2, "vision_crop": 1}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str | None:
    if not p.is_file():
        return None
    return hashlib.sha256(p.read_bytes()).hexdigest()


# AC-IB6.1: author statuses that are not ``authored``. A verdict over such a run is never a pass.
NOT_AUTHORED = ("awaiting_review", "attempted_and_failed")


def _run_provenance(intake: dict, author: dict, run_dir: Path) -> dict:
    """AC-MB2.5 / AC-MB5.2. Uncomputable values stay null; nothing here reclassifies the run."""
    script_name = None
    script_sha = None
    portable = None
    script_path = author.get("script_path")
    if isinstance(script_path, str) and Path(script_path).name:
        script_name = Path(script_path).name
        script_file = run_dir / script_name
        if script_file.is_file():
            script_sha = sha256_file(script_file)
            text = script_file.read_text(encoding="utf-8", errors="replace")
            run_id = intake.get("run_id")
            target = intake.get("target") if isinstance(intake.get("target"), dict) else {}
            app_path = target.get("app_path")
            contains_run = isinstance(run_id, str) and run_id != "" and run_id in text
            contains_app = isinstance(app_path, str) and app_path != "" and app_path in text
            portable = not (contains_run or contains_app)
    runtime_sha = sha256_file(run_dir / "replay_runtime.py")
    author_runtime = author.get("runtime_sha256")
    if isinstance(runtime_sha, str) and isinstance(author_runtime, str):
        matches = runtime_sha == author_runtime
    else:
        matches = None
    provision = intake.get("provision") if isinstance(intake.get("provision"), dict) else {}
    skill = provision.get("skill_tree") if isinstance(provision.get("skill_tree"), dict) else None
    if skill is None:
        skill_head = None
        skill_dirty = None
    else:
        skill_head = skill.get("head") if isinstance(skill.get("head"), str) else None
        skill_dirty = skill.get("dirty") if isinstance(skill.get("dirty"), bool) else None
    target = intake.get("target") if isinstance(intake.get("target"), dict) else {}
    build_src = target.get("build") if isinstance(target.get("build"), dict) else None
    build = {}
    for key in ("bundle_id", "version", "build_number", "tree_sha256"):
        if build_src is None:
            build[key] = None
        else:
            value = build_src.get(key)
            build[key] = value if isinstance(value, str) else None
    return {
        "agent": str(author.get("agent") or "unknown"),
        "model": str(author.get("model") or "unknown"),
        "skill_commit": str(author.get("skill_commit") or "uncommitted"),
        "script_name": script_name,
        "script_sha256": script_sha,
        "runtime_sha256": runtime_sha,
        "runtime_matches_author": matches,
        "skill_head": skill_head,
        "skill_tree_dirty": skill_dirty,
        "script_portable": portable,
        "build": build,
    }


def _review_present(row: dict) -> bool:
    """Structural presence check for a reviewer approval. Full token verification
    happened at replay time (rt.outcome_of); the report only guards against a
    claimed pass_with_deviation with no review object (AC-H3.3)."""
    review = row.get("review")
    if not isinstance(review, dict):
        return False
    return bool(review.get("reviewed")) and bool((review.get("justification") or "").strip()) and bool(review.get("token"))


def _has_deviation(row: dict) -> bool:
    # AC-H3.1: the deviation scan MUST iterate setup_steps + steps, never steps alone.
    for s in (row.get("setup_steps") or []) + (row.get("steps") or []):
        if s.get("amber"):
            return True
        ar = s.get("authored_rung")
        rr = s.get("resolving_rung")
        if ar in RUNG_RANK and rr in RUNG_RANK and RUNG_RANK[rr] < RUNG_RANK[ar]:
            return True
    return False


def _pass_claim_gaps(row: dict) -> list[str]:
    """AC-MB1.5 codes that override a pass or pass_with_deviation claim.

    A row that already says fail or amber returns no codes, so its own cause
    stays and it does not contribute to ``verdict.evidence_gaps``.
    """
    raw = str(row.get("result") or "fail").lower()
    if raw not in ("pass", "pass_with_deviation"):
        return []
    gaps: list[str] = []
    if row.get("terminal_signal_defined") is not True:
        gaps.append("no_terminal_signal")
    if row.get("success_signal_observed") is not True:
        gaps.append("signal_not_observed")
    steps = row.get("steps")
    step_recs = steps if isinstance(steps, list) else []
    if not step_recs:
        gaps.append("no_step_records")
    setup = row.get("setup_steps")
    setup_recs = setup if isinstance(setup, list) else []
    missing_amber = False
    unknown = False
    for rec in setup_recs + step_recs:
        if not isinstance(rec, dict):
            missing_amber = True
            unknown = True
            continue
        if rec.get("skipped") is True:
            continue
        if not isinstance(rec.get("amber"), bool):
            missing_amber = True
        if rec.get("authored_rung") not in RUNG_RANK or rec.get("resolving_rung") not in RUNG_RANK:
            unknown = True
    if missing_amber:
        gaps.append("step_missing_amber")
    if unknown:
        gaps.append("unknown_rung")
    # AC-OA6.4. Pass claims only; amber and fail already returned above.
    # authoring_window does not read these fields.
    if row.get("completion_claim") is True and row.get("in_progress_negation") is not True:
        gaps.append("no_in_progress_negation")
    return gaps


def effective_run_result(row: dict) -> str:
    raw = str(row.get("result") or "fail").lower()
    if raw not in ("pass", "pass_with_deviation", "amber", "fail"):
        return "fail"
    # A pass claim with a gap is fail. Amber and fail claims are not re-derived.
    if raw in ("pass", "pass_with_deviation") and _pass_claim_gaps(row):
        return "fail"
    deviation = _has_deviation(row)
    # AC-4.1: a clean 'pass' with any amber step / weaker rung can NEVER stay a pass.
    if raw == "pass":
        return "amber" if deviation else "pass"
    # AC-H3.3: pass_with_deviation is honoured only with a real deviation AND a
    # reviewer approval present; otherwise it collapses to the honest state.
    if raw == "pass_with_deviation":
        if deviation and _review_present(row):
            return "pass_with_deviation"
        return "amber" if deviation else "pass"
    return raw


def row_duration_s(row: dict) -> float:
    if isinstance(row.get("duration_s"), (int, float)):
        return float(row["duration_s"])
    total = 0.0
    for k in ("reset_s", "install_s", "session_start_s"):
        if isinstance(row.get(k), (int, float)):
            total += float(row[k])
    for s in (row.get("setup_steps") or []) + (row.get("steps") or []):
        if isinstance(s.get("latency_s"), (int, float)):
            total += float(s["latency_s"])
    return round(total, 3)


def _seal_projection(rows: list[dict]) -> dict:
    """AC-IB7.1, AC-IB7.4, AC-IB7.5: the seal state replay recorded, projected onto the verdict.

    A mismatch on any replay row wins. ``sealed`` needs every row sealed under one manifest hash. Anything
    else (legacy rows with no seal record, or no rows) is ``unsealed``. The seal is a record, not a signature.
    """
    sealed_hashes = set()
    all_sealed = bool(rows)
    for row in rows:
        record = row.get("provenance") if isinstance(row.get("provenance"), dict) else {}
        refused = row.get("refused")
        if record.get("seal") == "mismatch" or (isinstance(refused, str) and refused.startswith("provenance_mismatch")):
            digest = record.get("manifest_sha256")
            return {"seal": "mismatch", "manifest_sha256": digest if isinstance(digest, str) else None}
        if record.get("seal") == "sealed" and isinstance(record.get("manifest_sha256"), str):
            sealed_hashes.add(record["manifest_sha256"])
        else:
            all_sealed = False
    if all_sealed and len(sealed_hashes) == 1:
        return {"seal": "sealed", "manifest_sha256": next(iter(sealed_hashes))}
    return {"seal": "unsealed", "manifest_sha256": None}


WAIT_TIMEOUT_CODES = ("arrival_timeout", "finished_timeout")


def _wait_timeouts(rows: list[dict]) -> dict:
    """AC-IB1.4: how many replay runs ended a wait at its bound, by code."""
    counts = {code: 0 for code in WAIT_TIMEOUT_CODES}
    for row in rows:
        gaps = row.get("evidence_gaps") if isinstance(row.get("evidence_gaps"), list) else []
        for code in WAIT_TIMEOUT_CODES:
            if code in gaps:
                counts[code] += 1
    return counts


def _assists(run_dir: Path, rows: list[dict]) -> tuple[int, list[dict]]:
    """AC-IB9.4 (CQ-IB1): firings across the replay runs, and each approved assist that fired in none of them.

    The assists are the IR's ``kind: assist`` steps and any the replay rows logged. With no replay run there
    is nothing to report as never fired.
    """
    seen: dict = {}
    ir_path = run_dir / "author-ir.json"
    try:
        ir = json.loads(ir_path.read_text(encoding="utf-8")) if ir_path.is_file() else {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        ir = {}
    steps = ir.get("steps") if isinstance(ir, dict) and isinstance(ir.get("steps"), list) else []
    for step in steps:
        if isinstance(step, dict) and step.get("kind") == "assist":
            seen.setdefault(step.get("step_index"), {"before_step": step.get("before_step"), "fired": 0})
    fired = 0
    for row in rows:
        for event in row.get("assists") if isinstance(row.get("assists"), list) else []:
            if not isinstance(event, dict):
                continue
            entry = seen.setdefault(event.get("step_index"), {"before_step": event.get("before_step"), "fired": 0})
            if event.get("event") == "assist_fired":
                entry["fired"] += 1
                fired += 1
    never = [{"step_index": index, "before_step": entry["before_step"], "replays": len(rows)}
             for index, entry in seen.items() if entry["fired"] == 0] if rows else []
    return fired, never


def build_verdict(run_dir: Path) -> tuple[dict, str, str]:
    t0 = time.perf_counter()
    started_at = utc_now()

    intake = json.loads((run_dir / "intake.json").read_text(encoding="utf-8"))
    trace_path = run_dir / "navigation-trace.json"
    author_path = run_dir / "author-meta.json"
    replay_path = run_dir / "replay-log.jsonl"

    before_sha = sha256_file(replay_path)

    trace = json.loads(trace_path.read_text(encoding="utf-8")) if trace_path.is_file() else None
    author_present = author_path.is_file()
    author = json.loads(author_path.read_text(encoding="utf-8")) if author_present else {}

    rows: list[dict] = []
    if replay_path.is_file():
        for line in replay_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            if obj.get("replay", True):
                rows.append(obj)

    pass_count = 0
    pass_with_deviation_count = 0
    amber_count = 0
    fail_count = 0
    consec = 0
    max_consec = 0
    # AC-H2.0: seven-way cause taxonomy (environment vs infra split; session_crash added).
    causes = {"runner": 0, "test": 0, "data": 0, "environment": 0, "infra": 0, "app": 0, "session_crash": 0}
    rungs = {"id": 0, "text": 0, "structural": 0, "offset+under-tap": 0, "vision_crop": 0}
    review_obj: dict | None = None

    sess_starts: list[float] = []
    page_sources: list[float] = []
    screenshots: list[float] = []
    stalls_total = 0
    replay_durations: list[float] = []

    for row in rows:
        eff = effective_run_result(row)
        if eff == "pass":
            pass_count += 1
            consec += 1
            max_consec = max(max_consec, consec)
        elif eff == "pass_with_deviation":
            # A human-approved deviation is not a clean green: it does not extend
            # the three-consecutive-green streak.
            pass_with_deviation_count += 1
            consec = 0
            if isinstance(row.get("review"), dict):
                review_obj = row["review"]
        elif eff == "amber":
            amber_count += 1
            consec = 0
        else:
            fail_count += 1
            consec = 0
            # An overridden pass claim is test. A row that already says fail keeps its cause.
            if _pass_claim_gaps(row):
                causes["test"] += 1
            else:
                cc = str(row.get("cause_class") or "app")
                if cc in causes:
                    causes[cc] += 1

        replay_durations.append(row_duration_s(row))
        if isinstance(row.get("session_start_s"), (int, float)):
            sess_starts.append(float(row["session_start_s"]))
        stalls_total += int(row.get("stall_count") or 0)

        for s in row.get("steps") or []:
            if isinstance(s.get("page_source_s"), (int, float)) and s["page_source_s"] > 0:
                page_sources.append(float(s["page_source_s"]))
            if isinstance(s.get("screenshot_s"), (int, float)) and s["screenshot_s"] > 0:
                screenshots.append(float(s["screenshot_s"]))

    # Rung breakdown uses the longest step list, so a short early failure
    # does not replace a later completed run. author-meta is the fallback.
    longest_steps: list[dict] = []
    for row in rows:
        steps = row.get("steps") or []
        if len(steps) > len(longest_steps):
            longest_steps = steps
    if longest_steps:
        for s in longest_steps:
            ar = s.get("authored_rung")
            if ar in rungs:
                rungs[ar] += 1
    elif isinstance(author.get("rung_counts"), dict):
        for k in rungs:
            rungs[k] = int(author["rung_counts"].get(k, 0))

    overridden_gaps: list[str] = []
    for row in rows:
        for code in _pass_claim_gaps(row):
            if code not in overridden_gaps:
                overridden_gaps.append(code)

    runs_executed = len(rows)
    pass_rate = round((pass_count / runs_executed) * 100.0, 1) if runs_executed else 0.0
    amber_rate = round((amber_count / runs_executed) * 100.0, 1) if runs_executed else 0.0
    not_authored = author.get("status") if author.get("status") in NOT_AUTHORED else None
    fail_rate = round((fail_count / runs_executed) * 100.0, 1) if runs_executed else (100.0 if not_authored else 0.0)
    pass_with_deviation_rate = round((pass_with_deviation_count / runs_executed) * 100.0, 1) if runs_executed else 0.0
    three_green = max_consec >= 3

    profile = intake["run_profile"]
    if runs_executed == 0:
        verdict_str = "FAIL"
    elif profile == "single":
        # AC-4.3: single is exactly one clean-reset run. PASS is 1/1.
        if runs_executed == 1 and pass_count == 1 and amber_count == 0 and fail_count == 0 and pass_with_deviation_count == 0:
            verdict_str = "PASS"
        elif runs_executed == 1 and pass_with_deviation_count == 1 and fail_count == 0 and amber_count == 0:
            verdict_str = "PASS_WITH_DEVIATION"
        elif runs_executed == 1 and amber_count == 1 and pass_count == 0 and fail_count == 0 and pass_with_deviation_count == 0:
            verdict_str = "AMBER"
        else:
            verdict_str = "FAIL"
    else:
        if three_green:
            verdict_str = "PASS"
        elif fail_count == 0 and amber_count == 0 and pass_with_deviation_count > 0:
            verdict_str = "PASS_WITH_DEVIATION"
        elif fail_count == 0 and (amber_count > 0 or pass_with_deviation_count > 0):
            verdict_str = "AMBER"
        else:
            verdict_str = "FAIL"
    seal = _seal_projection(rows)
    assists_fired, assists_never_fired = _assists(run_dir, rows)
    # AC-IB7.1: a run whose seal does not verify is never a pass.
    if seal["seal"] == "mismatch":
        verdict_str = "FAIL"
    # AC-IB6.1: a run awaiting review (or failed) is not authored, whatever its replay rows say.
    if not_authored:
        verdict_str = "FAIL"

    intake_dur = round(float(intake.get("duration_s", 0.0)), 3)
    resolve_dur = round(float(trace["duration_s"]), 3) if trace and "duration_s" in trace else None
    author_dur = round(float(author["duration_s"]), 3) if "duration_s" in author else None
    replay_tot = round(sum(replay_durations), 3) if replay_durations else None
    replay_avg = round(replay_tot / runs_executed, 3) if (replay_tot is not None and runs_executed > 0) else None
    report_dur = round(max(0.001, time.perf_counter() - t0), 3)
    finished_at = utc_now()

    pipeline_total = round(
        sum(x for x in (intake_dur, resolve_dur, author_dur, replay_tot, report_dur) if x is not None),
        3,
    )

    test_id = Path(intake["test_source"]["path"]).name
    verdict_obj = {
        "schema_version": "1.0",
        "run_id": intake["run_id"],
        "test_id": test_id,
        "run_profile": profile,
        "started_at": started_at,
        "finished_at": finished_at,
        "duration_s": report_dur,
        "verdict": verdict_str,
        "runs_executed": runs_executed,
        "pass_count": pass_count,
        "pass_with_deviation_count": pass_with_deviation_count,
        "amber_count": amber_count,
        "fail_count": fail_count,
        "pass_rate_pct": pass_rate,
        "amber_rate_pct": amber_rate,
        "fail_rate_pct": fail_rate,
        "pass_with_deviation_rate_pct": pass_with_deviation_rate,
        "three_consecutive_green": three_green,
        "cause_breakdown": causes,
        "evidence_gaps": sorted(overridden_gaps),
        "wait_timeouts": _wait_timeouts(rows),
        "assists_fired": assists_fired,
        "assists_never_fired": assists_never_fired,
        "rung_breakdown": rungs,
        "stage_durations_s": {
            "intake": intake_dur,
            "resolve": resolve_dur,
            "author": author_dur,
            "replay_total": replay_tot,
            "replay_avg_per_run": replay_avg,
            "report": report_dur,
            "pipeline_total": pipeline_total,
        },
        "latency_medians_s": {
            "session_start_s": round(statistics.median(sess_starts), 3) if sess_starts else None,
            "page_source_s": round(statistics.median(page_sources), 3) if page_sources else None,
            "screenshot_s": round(statistics.median(screenshots), 3) if screenshots else None,
            "stalls_total": stalls_total,
        },
        "provenance": {**_run_provenance(intake, author, run_dir), **seal},
        "authoring_window": authoring_window(run_dir, intake, author, rows, trace, author_present),
    }

    # AC-H3.3: surface the reviewer approval that earned a PASS_WITH_DEVIATION.
    if verdict_str == "PASS_WITH_DEVIATION" and isinstance(review_obj, dict):
        verdict_obj["review"] = {
            "reviewed": bool(review_obj.get("reviewed")),
            "reviewer": str(review_obj.get("reviewer") or "unknown"),
            "justification": str(review_obj.get("justification") or ""),
            "token": str(review_obj.get("token") or ""),
        }

    errs = validate_payload("verdict", verdict_obj)
    if errs:
        raise ValueError(f"Generated verdict failed schema validation: {errs}")

    # AC-5.1: verify replay-log.jsonl was never touched
    after_sha = sha256_file(replay_path)
    if before_sha != after_sha:
        raise RuntimeError("AC-5.1 violation: replay-log.jsonl sha256 changed during report generation")

    md = render_markdown(verdict_obj, intake, not_authored=not_authored)
    html_doc = render_html(verdict_obj, intake, not_authored=not_authored)
    (run_dir / "verdict.json").write_text(json.dumps(verdict_obj, indent=2) + "\n", encoding="utf-8")
    (run_dir / "verdict.md").write_text(md, encoding="utf-8")
    (run_dir / "verdict.html").write_text(html_doc, encoding="utf-8")
    return verdict_obj, md, html_doc


def _fmt_s(val: float | None) -> str:
    return f"{val:.3f} s" if isinstance(val, (int, float)) else "skipped / n/a"


def _parse_offset_utc(value):
    """Aware UTC datetime, or None when the text is missing, unparseable, or has no offset.

    A naive timestamp is not interpreted as local time.
    """
    if not isinstance(value, str) or value.strip() == "":
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    elif not (len(text) >= 6 and text[-6] in "+-" and text[-3] == ":"):
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def _fmt_utc(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_seconds(trace) -> int | float | None:
    if not isinstance(trace, dict):
        return None
    value = trace.get("duration_s")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def _window_invalid(reason: str, resolve_s) -> dict:
    return {
        "status": "invalid",
        "start": None,
        "end": None,
        "end_source": None,
        "seconds": None,
        "reason": reason,
        "resolve_s": resolve_s,
        "script_modified_after_end": None,
    }


def _script_in_run(run_dir: Path, author: dict) -> Path | None:
    script_path = author.get("script_path")
    if not isinstance(script_path, str) or not Path(script_path).name:
        return None
    candidate = run_dir / Path(script_path).name
    if candidate.is_file():
        return candidate
    return None


def _modified_after(script: Path | None, end: datetime):
    if script is None:
        return None
    moment = datetime.fromtimestamp(round(script.stat().st_mtime), timezone.utc)
    return moment > end


def authoring_window(run_dir: Path, intake: dict, author: dict, rows: list, trace, author_present: bool) -> dict:
    """AC-MB4. Start is intake finished_at. End is the earlier of author-meta's mtime
    and the earliest replay started_at. Does not read author-meta started_at,
    finished_at, or duration_s.
    """
    resolve_s = _resolve_seconds(trace)
    if not author_present:
        return _window_invalid("author-meta.json is missing", resolve_s)
    if author.get("carried_from") not in (None, ""):
        return {
            "status": "carried",
            "start": None,
            "end": None,
            "end_source": None,
            "seconds": None,
            "reason": None,
            "resolve_s": resolve_s,
            "script_modified_after_end": None,
        }
    provision = intake.get("provision") if isinstance(intake.get("provision"), dict) else {}
    if provision.get("status") != "ready":
        return _window_invalid("provision status is not ready", resolve_s)
    script_path = author.get("script_path")
    if isinstance(script_path, str) and Path(script_path).is_absolute():
        try:
            Path(script_path).resolve().relative_to(run_dir.resolve())
        except ValueError:
            return _window_invalid("script_path is an absolute path outside the run folder", resolve_s)
    raw_start = intake.get("finished_at")
    start = _parse_offset_utc(raw_start)
    if start is None:
        if not isinstance(raw_start, str) or raw_start.strip() == "":
            reason = "window start is missing"
        else:
            reason = "window start lacks a UTC offset or is unparseable"
        return _window_invalid(reason, resolve_s)
    for row in rows:
        if "started_at" not in row:
            continue
        if _parse_offset_utc(row.get("started_at")) is None:
            return _window_invalid("replay started_at lacks a UTC offset or is unparseable", resolve_s)
    author_path = run_dir / "author-meta.json"
    mtime = datetime.fromtimestamp(round(author_path.stat().st_mtime), timezone.utc)
    end = mtime
    end_source = "author_meta_mtime"
    replay_times = [_parse_offset_utc(row["started_at"]) for row in rows if "started_at" in row]
    if replay_times:
        earliest = min(replay_times)
        if earliest < mtime:
            end = earliest
            end_source = "replay_start"
    if end <= start:
        return _window_invalid("window end is not later than the start", resolve_s)
    delta = (end - start).total_seconds()
    seconds = int(delta) if delta == int(delta) else delta
    return {
        "status": "ok",
        "start": _fmt_utc(start),
        "end": _fmt_utc(end),
        "end_source": end_source,
        "seconds": seconds,
        "reason": None,
        "resolve_s": resolve_s,
        "script_modified_after_end": _modified_after(_script_in_run(run_dir, author), end),
    }


def _fmt_window(v: dict) -> str:
    window = v.get("authoring_window") if isinstance(v.get("authoring_window"), dict) else {}
    seconds = window.get("seconds")
    seconds_s = "null" if seconds is None else str(seconds)
    return (
        f"{window.get('status')} · {seconds_s} s · {window.get('start')} → {window.get('end')} "
        f"({window.get('end_source')})"
    )


def _fmt_flag(val) -> str:
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    return str(val)


def _provenance_line(v: dict) -> str:
    p = v["provenance"]
    b = p.get("build") if isinstance(p.get("build"), dict) else {}
    script = p.get("script_name") if p.get("script_name") else "null"
    return (
        f"agent `{p['agent']}` · model `{p['model']}` · skill `{p['skill_commit']}` · "
        f"script `{script}` · script_portable {_fmt_flag(p.get('script_portable'))} · "
        f"skill_head `{p.get('skill_head')}` · skill_tree_dirty {_fmt_flag(p.get('skill_tree_dirty'))} · "
        f"seal `{p.get('seal')}` (manifest `{p.get('manifest_sha256')}`) · "
        f"build `{b.get('version')}` (`{b.get('bundle_id')}` / `{b.get('build_number')}` / `{b.get('tree_sha256')}`)"
    )


def _wait_line(v: dict) -> str:
    w = v.get("wait_timeouts") if isinstance(v.get("wait_timeouts"), dict) else {}
    return f"arrival_timeout {w.get('arrival_timeout')} · finished_timeout {w.get('finished_timeout')}"


def _assist_line(v: dict) -> str:
    never = v.get("assists_never_fired") if isinstance(v.get("assists_never_fired"), list) else []
    unfired = "; ".join(f"never fired in {item.get('replays')} replays: step {item.get('step_index')} "
                        f"(before step {item.get('before_step')})" for item in never if isinstance(item, dict))
    return f"assists_fired {v.get('assists_fired')} · {unfired or 'no approved assist went unfired'}"


def _review_md(v: dict) -> str:
    r = v.get("review")
    if not isinstance(r, dict):
        return ""
    return (f"\n- **Reviewed deviation:** reviewer `{r.get('reviewer')}` — "
            f"{r.get('justification')}")


def _not_authored_line(status) -> str:
    return f"not authored ({status}): this verdict is not a pass" if status else ""


def render_markdown(v: dict, intake: dict, not_authored=None) -> str:
    sd = v["stage_durations_s"]
    authored_md = f"\n- **Authoring:** `{_not_authored_line(not_authored)}`" if not_authored else ""
    cb = v["cause_breakdown"]
    rb = v["rung_breakdown"]
    lm = v["latency_medians_s"]
    return f"""# LDATm Verdict Report — `{v['test_id']}`

> Indicative measurement on OSS subject (`{Path(intake['target']['app_path']).name}`) — never ADR 0018 gate-2 evidence.

- **Verdict:** **{v['verdict']}** (`run_profile = {v['run_profile']}`){authored_md}
- **Run ID:** `{v['run_id']}`
- **Runs Executed:** `{v['runs_executed']}` — Pass `{v['pass_count']}` (`{v['pass_rate_pct']}%`) · Pass+Deviation `{v.get('pass_with_deviation_count', 0)}` · Amber `{v['amber_count']}` (`{v['amber_rate_pct']}%`) · Fail `{v['fail_count']}` (`{v['fail_rate_pct']}%`)
- **Three Consecutive Green:** `{v['three_consecutive_green']}`{_review_md(v)}
- **Provenance:** {_provenance_line(v)}
- **Runs that hit a wait bound:** {_wait_line(v)}
- **Approved assists:** {_assist_line(v)}
- **Observed authoring window:** {_fmt_window(v)}

## Stage Durations

| Stage | Duration |
|---|---|
| 1. Intake (preflight + Glance + provision) | {_fmt_s(sd['intake'])} |
| 2. Resolve (interactive walkthrough) | {_fmt_s(sd['resolve'])} |
| 3. Author (script generation, self-reported) | {_fmt_s(sd['author'])} |
| 4. Replay (total / avg per run) | {_fmt_s(sd['replay_total'])} / {_fmt_s(sd['replay_avg_per_run'])} |
| 5. Report | {_fmt_s(sd['report'])} |
| **Pipeline Total** | **{_fmt_s(sd['pipeline_total'])}** |

## Rung Breakdown

| Authored Rung | Steps |
|---|---|
| `id` | {rb['id']} |
| `text` | {rb['text']} |
| `structural` | {rb['structural']} |
| `offset+under-tap` | {rb['offset+under-tap']} |
| `vision_crop` | {rb['vision_crop']} |

## Failure Cause Breakdown (seven-way)

| Cause Class | Runs |
|---|---|
| `runner` | {cb['runner']} |
| `session_crash` | {cb['session_crash']} |
| `test` | {cb['test']} |
| `data` | {cb['data']} |
| `environment` | {cb['environment']} |
| `infra` | {cb['infra']} |
| `app` | {cb['app']} |

## Replay Telemetry Medians

- **Session start median:** {_fmt_s(lm.get('session_start_s'))}
- **Page-source median:** {_fmt_s(lm.get('page_source_s'))}
- **Screenshot median:** {_fmt_s(lm.get('screenshot_s'))}
- **WebDriverAgent stalls (≥15 s):** `{lm.get('stalls_total', 0)}`
"""


def render_html(v: dict, intake: dict, not_authored=None) -> str:
    sd = v["stage_durations_s"]
    authored_html = (f'\n    <p style="margin:8px 0 0;">Authoring: <strong>{html.escape(_not_authored_line(not_authored))}</strong></p>'
                     if not_authored else "")
    badge_color = {"PASS": "#15803d", "PASS_WITH_DEVIATION": "#4d7c0f",
                   "AMBER": "#b45309", "FAIL": "#b91c1c"}.get(v["verdict"], "#64748b")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>LDATm Verdict — {html.escape(v['test_id'])}</title>
<style>
  :root {{ color-scheme: light dark; --bg:#f8fafc; --fg:#0f172a; --card:#fff; --border:#cbd5e1; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --bg:#0f172a; --fg:#f1f5f9; --card:#1e293b; --border:#334155; }} }}
  body {{ margin:0; padding:20px; font:14px/1.5 -apple-system, sans-serif; background:var(--bg); color:var(--fg); }}
  .wrap {{ max-width:780px; margin:0 auto; }}
  .card {{ border:1px solid var(--border); background:var(--card); border-radius:8px; padding:16px; margin-bottom:12px; }}
  .badge {{ display:inline-block; padding:4px 10px; border-radius:5px; color:#fff; font-weight:600; background:{badge_color}; }}
  table {{ width:100%; border-collapse:collapse; margin-top:8px; }}
  th, td {{ text-align:left; padding:7px; border-bottom:1px solid var(--border); }}
</style></head><body><div class="wrap">
  <div class="card">
    <span class="badge">{html.escape(v['verdict'])}</span>
    <h1 style="margin:8px 0 4px;font-size:18px;">{html.escape(v['test_id'])} ({html.escape(v['run_profile'])})</h1>
    <p style="margin:0;">Runs: <strong>{v['runs_executed']}</strong> · Pass: <strong>{v['pass_count']} ({v['pass_rate_pct']}%)</strong> · Pass+Deviation: <strong>{v.get('pass_with_deviation_count', 0)}</strong> · Amber: <strong>{v['amber_count']} ({v['amber_rate_pct']}%)</strong> · Fail: <strong>{v['fail_count']} ({v['fail_rate_pct']}%)</strong></p>
    <p style="margin:8px 0 0;">Provenance: {html.escape(_provenance_line(v))}</p>{authored_html}
    <p style="margin:8px 0 0;">Runs that hit a wait bound: {html.escape(_wait_line(v))}</p>
    <p style="margin:8px 0 0;">Approved assists: {html.escape(_assist_line(v))}</p>
    <p style="margin:8px 0 0;">Observed authoring window: {html.escape(_fmt_window(v))}</p>
  </div>
  <div class="card">
    <h2 style="margin:0 0 6px;font-size:15px;">Stage Durations</h2>
    <table>
      <tr><th>Intake</th><td>{html.escape(_fmt_s(sd['intake']))}</td></tr>
      <tr><th>Resolve</th><td>{html.escape(_fmt_s(sd['resolve']))}</td></tr>
      <tr><th>Author (self-reported)</th><td>{html.escape(_fmt_s(sd['author']))}</td></tr>
      <tr><th>Replay (total / avg)</th><td>{html.escape(_fmt_s(sd['replay_total']))} / {html.escape(_fmt_s(sd['replay_avg_per_run']))}</td></tr>
      <tr><th>Report</th><td>{html.escape(_fmt_s(sd['report']))}</td></tr>
      <tr><th>Pipeline Total</th><td><strong>{html.escape(_fmt_s(sd['pipeline_total']))}</strong></td></tr>
    </table>
  </div>
</div></body></html>"""


def resolve_run_dir(run_dir_arg: str | None, subjects_root_arg: str | None) -> Path:
    if run_dir_arg:
        return Path(run_dir_arg).expanduser().resolve()
    subjects_root = Path(subjects_root_arg).expanduser().resolve() if subjects_root_arg else DEFAULT_SUBJECTS
    pointer = subjects_root / "runs" / ".active-run"
    if pointer.is_file():
        return Path(pointer.read_text(encoding="utf-8").strip()).resolve()
    raise FileNotFoundError("No --run-dir provided and no runs/.active-run pointer found.")


def _selftest_seal_projection(expect) -> None:
    """AC-IB7.1, AC-IB7.4, AC-IB7.5, AC-IB1.4: the verdict projects the replay rows' seal and wait timeouts."""
    from schema_check import sample_intake

    def green(run: int, seal: dict | None) -> dict:
        row = {
            "run": run, "replay": True, "duration_s": 10.0, "result": "pass", "cause_class": None,
            "terminal_signal_defined": True, "success_signal_observed": True,
            "steps": [{"name": "s1", "authored_rung": "id", "resolving_rung": "id", "amber": False}],
        }
        if seal is not None:
            row["provenance"] = seal
            row["evidence_gaps"] = []
        return row

    sealed = {"seal": "sealed", "manifest_sha256": "e" * 64, "reason": None}
    refused = {
        "run": 4, "replay": True, "result": "fail", "cause": "test",
        "refused": "provenance_mismatch: author-ir.json",
        "provenance": {"seal": "mismatch", "manifest_sha256": "e" * 64, "reason": "provenance_mismatch: author-ir.json"},
        "setup_steps": [], "steps": [], "failure_source_path": None,
    }
    timed_out = dict(green(5, sealed), result="fail", evidence_gaps=["arrival_timeout"])
    both = dict(green(6, sealed), result="fail", evidence_gaps=["finished_timeout", "arrival_timeout"])
    cases = {
        "one sealed green run": ("single", [green(1, sealed)], "sealed", "e" * 64, "PASS", (0, 0)),
        "a legacy row with no seal record": ("single", [green(1, None)], "unsealed", None, "PASS", (0, 0)),
        "a refused mismatch row": ("single", [refused], "mismatch", "e" * 64, "FAIL", (0, 0)),
        "three greens then a mismatch": (
            "rehearsal", [green(1, sealed), green(2, sealed), green(3, sealed), refused], "mismatch", "e" * 64, "FAIL", (0, 0)),
        "wait timeouts are counted": (
            "rehearsal", [green(1, sealed), timed_out, both], "sealed", "e" * 64, "FAIL", (2, 1)),
        "no replay rows": ("single", [], "unsealed", None, "FAIL", (0, 0)),
    }
    with tempfile.TemporaryDirectory() as td:
        for number, (label, (profile, rows, seal, manifest, verdict, timeouts)) in enumerate(cases.items()):
            run_dir = Path(td) / f"seal-{number}"
            run_dir.mkdir()
            intake = sample_intake()
            intake["run_profile"] = profile
            (run_dir / "intake.json").write_text(json.dumps(intake), encoding="utf-8")
            (run_dir / "author-meta.json").write_text(json.dumps({"status": "authored", "duration_s": 1.0}), encoding="utf-8")
            (run_dir / "replay-log.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            try:
                v, md, html_doc = build_verdict(run_dir)
            except (ValueError, KeyError) as exc:
                expect(False, f"{label}: build_verdict raised {exc!r}")
                continue
            p = v.get("provenance") or {}
            got = (p.get("seal"), p.get("manifest_sha256"), v.get("verdict"),
                   ((v.get("wait_timeouts") or {}).get("arrival_timeout"), (v.get("wait_timeouts") or {}).get("finished_timeout")))
            expect(got == (seal, manifest, verdict, timeouts),
                   f"AC-IB7: {label}: want seal/manifest/verdict/timeouts {(seal, manifest, verdict, timeouts)!r}, got {got!r}")
            for name, doc in (("verdict.md", md), ("verdict.html", html_doc)):
                expect(f"seal {seal}" in doc.replace("`", "").replace("<code>", "").replace("</code>", ""),
                       f"AC-IB7.4: {label}: {name} must show the seal")
                expect("signed" not in doc.lower() and "signature" not in doc.lower(),
                       f"AC-IB7.6: {label}: {name} must not claim a signature")
                expect(f"arrival_timeout {timeouts[0]} · finished_timeout {timeouts[1]}" in doc,
                       f"AC-IB1.4: {label}: {name} must show the wait timeouts")


def _selftest_assists(expect) -> None:
    """AC-IB9.4 (CQ-IB1): a firing is counted and the run can still pass; an approved assist that fired in
    none of k replays is reported."""
    from schema_check import sample_intake, validate_payload

    def green(run: int, assists: list | None) -> dict:
        row = {
            "run": run, "replay": True, "duration_s": 10.0, "result": "pass", "cause_class": None,
            "terminal_signal_defined": True, "success_signal_observed": True, "evidence_gaps": [],
            "provenance": {"seal": "sealed", "manifest_sha256": "e" * 64, "reason": None},
            "steps": [{"name": "s1", "authored_rung": "id", "resolving_rung": "id", "amber": False}],
        }
        if assists is not None:
            row["assists"] = assists
        return row

    fired = {"step_index": 1, "before_step": 2, "assist": "dismiss", "event": "assist_fired"}
    skipped = dict(fired, event="assist_skipped", reason="trigger_absent")
    ir = {"setup_steps": [], "steps": [{"step_index": 1, "kind": "assist", "before_step": 2}, {"step_index": 2}]}
    never = [{"step_index": 1, "before_step": 2, "replays": 3}]
    cases = {
        "a run whose only event is a firing": ("single", [green(1, [fired])], ir, "PASS", 1, []),
        "skipped in each of three replays": ("rehearsal", [green(n, [skipped]) for n in (1, 2, 3)], ir, "PASS", 0, never),
        "never reached in three replays": ("rehearsal", [green(n, []) for n in (1, 2, 3)], ir, "PASS", 0, never),
        "fired once in three replays": (
            "rehearsal", [green(1, [skipped]), green(2, [fired]), green(3, [skipped])], ir, "PASS", 1, []),
        "no assist, a legacy row": ("single", [green(1, None)], None, "PASS", 0, []),
    }
    with tempfile.TemporaryDirectory() as td:
        for number, (label, (profile, rows, ir_doc, verdict, count, unfired)) in enumerate(cases.items()):
            run_dir = Path(td) / f"assist-{number}"
            run_dir.mkdir()
            intake = sample_intake()
            intake["run_profile"] = profile
            (run_dir / "intake.json").write_text(json.dumps(intake), encoding="utf-8")
            (run_dir / "author-meta.json").write_text(json.dumps({"status": "authored", "duration_s": 1.0}), encoding="utf-8")
            (run_dir / "replay-log.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            if ir_doc is not None:
                (run_dir / "author-ir.json").write_text(json.dumps(ir_doc), encoding="utf-8")
            try:
                v, md, html_doc = build_verdict(run_dir)
            except (ValueError, KeyError) as exc:
                expect(False, f"AC-IB9.4: {label}: build_verdict raised {exc!r}")
                continue
            got = (v.get("verdict"), v.get("assists_fired"), v.get("assists_never_fired"))
            expect(got == (verdict, count, unfired),
                   f"AC-IB9.4: {label}: want verdict/assists_fired/never_fired {(verdict, count, unfired)!r}, got {got!r}")
            expect(validate_payload("verdict", v) == [], f"AC-IB9.4: {label}: {validate_payload('verdict', v)}")
            for name, doc in (("verdict.md", md), ("verdict.html", html_doc)):
                expect(f"assists_fired {count}" in doc, f"AC-IB9.4: {label}: {name} must show assists_fired {count}")
                expect(("never fired in 3 replays: step 1 (before step 2)" in doc) == bool(unfired),
                       f"AC-IB9.4: {label}: {name} must {'' if unfired else 'not '}report a never-fired assist")


def _selftest_not_authored(expect) -> None:
    """AC-IB6.1: a run awaiting review is not authored. Its verdict is never a pass, with or without replay rows."""
    from schema_check import sample_intake

    green = {
        "run": 1, "replay": True, "duration_s": 10.0, "result": "pass", "cause_class": None,
        "terminal_signal_defined": True, "success_signal_observed": True, "evidence_gaps": [],
        "provenance": {"seal": "unsealed", "manifest_sha256": None, "reason": None},
        "steps": [{"name": "s1", "authored_rung": "id", "resolving_rung": "id", "amber": False}],
    }
    cases = {
        "awaiting_review, no replay rows": ("awaiting_review", [], "FAIL", 100.0, True),
        "awaiting_review with a green row": ("awaiting_review", [green], "FAIL", 0.0, True),
        "attempted_and_failed, no replay rows": ("attempted_and_failed", [], "FAIL", 100.0, True),
        "authored with a green row": ("authored", [green], "PASS", 0.0, False),
    }
    with tempfile.TemporaryDirectory() as td:
        for number, (label, (status, rows, verdict, fail_rate, flagged)) in enumerate(cases.items()):
            run_dir = Path(td) / f"status-{number}"
            run_dir.mkdir()
            (run_dir / "intake.json").write_text(json.dumps(sample_intake()), encoding="utf-8")
            (run_dir / "author-meta.json").write_text(json.dumps({"status": status, "duration_s": 1.0}), encoding="utf-8")
            (run_dir / "replay-log.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            try:
                v, md, html_doc = build_verdict(run_dir)
            except (ValueError, KeyError) as exc:
                expect(False, f"AC-IB6.1: {label}: build_verdict raised {exc!r}")
                continue
            expect((v.get("verdict"), v.get("fail_rate_pct")) == (verdict, fail_rate),
                   f"AC-IB6.1: {label}: want verdict/fail_rate {(verdict, fail_rate)!r}, "
                   f"got {(v.get('verdict'), v.get('fail_rate_pct'))!r}")
            for name, doc in (("verdict.md", md), ("verdict.html", html_doc)):
                shown = f"not authored ({status})" in doc.replace("`", "").replace("<code>", "").replace("</code>", "")
                expect(shown == flagged, f"AC-IB6.1: {label}: {name} must {'' if flagged else 'not '}say not authored")



def run_selftest() -> int:
    failures: list[str] = []

    def expect(cond: bool, msg: str) -> None:
        if not cond:
            failures.append(msg)

    from schema_check import sample_intake

    with tempfile.TemporaryDirectory() as td:
        run_dir = Path(td)
        intake = sample_intake()
        (run_dir / "intake.json").write_text(json.dumps(intake), encoding="utf-8")
        (run_dir / "author-meta.json").write_text(
            json.dumps(
                {
                    "run_id": intake["run_id"],
                    "started_at": "2026-11-17T18:01:00Z",
                    "finished_at": "2026-11-17T18:01:30Z",
                    "duration_s": 30.0,
                    "status": "authored",
                    "agent": "cursor",
                    "model": "gemini-4-carbon",
                    "skill_commit": "abc1234",
                }
            ),
            encoding="utf-8",
        )
        # Case 1: step has amber=True even though row says pass -> verdict MUST be AMBER, never PASS (AC-4.1)
        replay_file = run_dir / "replay-log.jsonl"
        replay_file.write_text(
            json.dumps(
                {
                    "run": 1,
                    "replay": True,
                    "duration_s": 50.0,
                    "session_start_s": 7.0,
                    "stall_count": 1,
                    "result": "pass",
                    "cause_class": None,
                    "terminal_signal_defined": True,
                    "success_signal_observed": True,
                    "steps": [
                        {
                            "name": "pick-photos",
                            "authored_rung": "structural",
                            "resolving_rung": "offset+under-tap",
                            "amber": True,
                            "page_source_s": 2.1,
                            "screenshot_s": 0.08,
                        }
                    ],
                }
            )
            + "\n",
            encoding="utf-8",
        )
        sha_before = sha256_file(replay_file)
        v1, _, _ = build_verdict(run_dir)
        expect(v1["verdict"] == "AMBER", f"AC-4.1 violated: expected AMBER on weaker rung, got {v1['verdict']}")
        expect(sha256_file(replay_file) == sha_before, "AC-5.1 violated: replay-log.jsonl was mutated")
        expect(v1["stage_durations_s"]["intake"] == 12.0 and v1["stage_durations_s"]["author"] == 30.0, "stage durations wrong")

        # AC-H3.1: an amber SETUP step (clean main steps) must still yield AMBER, not a clean PASS.
        replay_file.write_text(
            json.dumps(
                {
                    "run": 1,
                    "replay": True,
                    "duration_s": 55.0,
                    "session_start_s": 7.0,
                    "stall_count": 0,
                    "result": "pass",
                    "cause_class": None,
                    "terminal_signal_defined": True,
                    "success_signal_observed": True,
                    "setup_steps": [
                        {
                            "name": "login-my-site",
                            "authored_rung": "id",
                            "resolving_rung": "offset+under-tap",
                            "amber": True,
                        }
                    ],
                    "steps": [
                        {"name": "ok", "authored_rung": "id", "resolving_rung": "id", "amber": False},
                    ],
                }
            )
            + "\n",
            encoding="utf-8",
        )
        v_setup, _, _ = build_verdict(run_dir)
        expect(v_setup["verdict"] == "AMBER", f"AC-H3.1: amber setup_step must yield AMBER, got {v_setup['verdict']}")
        expect(v_setup["amber_rate_pct"] == 100.0, f"AC-H3.2: amber_rate_pct wrong, got {v_setup.get('amber_rate_pct')}")
        expect(set(v_setup["cause_breakdown"].keys()) ==
               {"runner", "test", "data", "environment", "infra", "app", "session_crash"},
               f"AC-H2.0: cause_breakdown must have 7 keys, got {sorted(v_setup['cause_breakdown'])}")

        # AC-H3.3: an amber run carrying a token-bound review projects PASS_WITH_DEVIATION.
        replay_file.write_text(
            json.dumps(
                {
                    "run": 1,
                    "replay": True,
                    "duration_s": 55.0,
                    "result": "pass_with_deviation",
                    "cause_class": None,
                    "terminal_signal_defined": True,
                    "success_signal_observed": True,
                    "review": {"reviewed": True, "reviewer": "rajnish",
                               "justification": "picker fell to offset; cells verified correct", "token": "T-1"},
                    "steps": [
                        {"name": "pick", "authored_rung": "id", "resolving_rung": "offset+under-tap", "amber": True},
                    ],
                }
            )
            + "\n",
            encoding="utf-8",
        )
        v_pwd, _, _ = build_verdict(run_dir)
        expect(v_pwd["verdict"] == "PASS_WITH_DEVIATION", f"AC-H3.3: expected PASS_WITH_DEVIATION, got {v_pwd['verdict']}")
        expect(v_pwd.get("review", {}).get("reviewer") == "rajnish", f"AC-H3.3: review not projected, got {v_pwd.get('review')}")

        # Case 2: clean pass on single profile -> PASS
        replay_file.write_text(
            json.dumps(
                {
                    "run": 1,
                    "replay": True,
                    "duration_s": 60.0,
                    "session_start_s": 6.8,
                    "stall_count": 0,
                    "result": "pass",
                    "cause_class": None,
                    "terminal_signal_defined": True,
                    "success_signal_observed": True,
                    "steps": [
                        {
                            "name": "my-site",
                            "authored_rung": "id",
                            "resolving_rung": "id",
                            "amber": False,
                            "page_source_s": 1.9,
                            "screenshot_s": 0.08,
                        }
                    ],
                }
            )
            + "\n",
            encoding="utf-8",
        )
        v2, md2, _ = build_verdict(run_dir)
        expect(v2["verdict"] == "PASS" and v2["pass_rate_pct"] == 100.0, f"expected clean PASS, got {v2}")
        expect("Pipeline Total" in md2, "verdict.md missing Stage Durations table")

        # AC-4.3: single is 1/1. Two green runs are not a PASS.
        two = json.dumps(
            {
                "run": 1,
                "replay": True,
                "duration_s": 10.0,
                "result": "pass",
                "terminal_signal_defined": True,
                "success_signal_observed": True,
                "steps": [{"name": "only", "authored_rung": "text", "resolving_rung": "text", "amber": False}],
            }
        )
        two += "\n" + json.dumps(
            {
                "run": 2,
                "replay": True,
                "duration_s": 12.0,
                "result": "pass",
                "terminal_signal_defined": True,
                "success_signal_observed": True,
                "steps": [
                    {"name": "open", "authored_rung": "id", "resolving_rung": "id", "amber": False},
                    {"name": "type", "authored_rung": "structural", "resolving_rung": "structural", "amber": False},
                ],
            }
        )
        replay_file.write_text(two + "\n", encoding="utf-8")
        v3, _, _ = build_verdict(run_dir)
        expect(v3["verdict"] == "FAIL", f"AC-4.3: single profile with 2 green runs must not PASS, got {v3['verdict']}")
        expect(
            v3["rung_breakdown"]["id"] == 1 and v3["rung_breakdown"]["structural"] == 1 and v3["rung_breakdown"]["text"] == 0,
            f"rung totals followed the short early row: {v3['rung_breakdown']}",
        )

        # AC-MB1.5 — re-derive gaps for a pass or pass_with_deviation claim.
        from schema_check import sample_verdict

        def project(row: dict) -> tuple[dict, bool]:
            replay_file.write_text(json.dumps(row) + "\n", encoding="utf-8")
            sha_before = sha256_file(replay_file)
            verdict, _, _ = build_verdict(run_dir)
            return verdict, sha256_file(replay_file) == sha_before

        def claim_row(result: str, **overrides) -> dict:
            row = {
                "run": 1,
                "replay": True,
                "duration_s": 10.0,
                "result": result,
                "cause_class": "app",
                "terminal_signal_defined": True,
                "success_signal_observed": True,
                "steps": [
                    {"name": "only", "authored_rung": "id", "resolving_rung": "id", "amber": False},
                ],
            }
            pops = overrides.pop("_pop", [])
            row.update(overrides)
            for key in pops:
                row.pop(key, None)
            return row

        gap_cases = [
            ("signal key false", {"terminal_signal_defined": False}, ["no_terminal_signal"]),
            ("signal key absent", {"_pop": ["terminal_signal_defined"]}, ["no_terminal_signal"]),
            ("success not observed", {"success_signal_observed": False}, ["signal_not_observed"]),
            ("success key absent", {"_pop": ["success_signal_observed"]}, ["signal_not_observed"]),
            ("no step records", {"steps": []}, ["no_step_records"]),
            (
                "step lacking amber",
                {"steps": [{"name": "s", "authored_rung": "id", "resolving_rung": "id"}]},
                ["step_missing_amber"],
            ),
            (
                "unknown rung",
                {"steps": [{"name": "s", "authored_rung": "ocr", "resolving_rung": "id", "amber": False}]},
                ["unknown_rung"],
            ),
            (
                "absent rung",
                {"steps": [{"name": "s", "resolving_rung": "id", "amber": False}]},
                ["unknown_rung"],
            ),
            (
                "gap only in setup_steps",
                {
                    "setup_steps": [{"name": "setup", "authored_rung": "id", "resolving_rung": "id"}],
                    "steps": [{"name": "s", "authored_rung": "id", "resolving_rung": "id", "amber": False}],
                },
                ["step_missing_amber"],
            ),
        ]
        for claim in ("pass", "pass_with_deviation"):
            for label, overrides, codes in gap_cases:
                projected, sha_same = project(claim_row(claim, **overrides))
                expect(
                    projected["verdict"] == "FAIL"
                    and projected["cause_breakdown"]["test"] == 1
                    and projected["cause_breakdown"]["app"] == 0
                    and projected.get("evidence_gaps") == codes
                    and sha_same,
                    f"AC-MB1.5: {claim} claim / {label} must be FAIL/test gaps {codes}, "
                    f"got verdict={projected['verdict']!r} causes={projected['cause_breakdown']} "
                    f"evidence_gaps={projected.get('evidence_gaps')!r} sha_same={sha_same}",
                )

        clean, sha_same = project(claim_row("pass"))
        expect(
            clean["verdict"] == "PASS" and clean.get("evidence_gaps") == [] and sha_same,
            f"AC-MB1.5: complete pass must be PASS with evidence_gaps [], "
            f"got {clean['verdict']!r} {clean.get('evidence_gaps')!r} sha_same={sha_same}",
        )

        # AC-OA6.4 — pass claim with completion_claim and no in-progress negation.
        claimed, sha_same = project(
            claim_row("pass", completion_claim=True, in_progress_negation=False)
        )
        expect(
            claimed["verdict"] == "FAIL"
            and claimed["cause_breakdown"]["test"] == 1
            and "no_in_progress_negation" in (claimed.get("evidence_gaps") or [])
            and sha_same,
            "AC-OA6.4: pass claim without in-progress negation must be FAIL/test "
            f"with the code, got {claimed['verdict']!r} {claimed['cause_breakdown']} "
            f"{claimed.get('evidence_gaps')!r}",
        )
        held, sha_same = project(
            claim_row("pass", completion_claim=True, in_progress_negation=True)
        )
        expect(
            held["verdict"] == "PASS"
            and "no_in_progress_negation" not in (held.get("evidence_gaps") or [])
            and sha_same,
            "AC-OA6.4: negation true must stay PASS without the code, "
            f"got {held['verdict']!r} {held.get('evidence_gaps')!r}",
        )
        claim_off, sha_same = project(claim_row("pass", completion_claim=False))
        expect(
            claim_off["verdict"] == "PASS"
            and "no_in_progress_negation" not in (claim_off.get("evidence_gaps") or [])
            and sha_same,
            "AC-OA6.4: completion_claim false must not add the code, "
            f"got {claim_off['verdict']!r} {claim_off.get('evidence_gaps')!r}",
        )

        already_fail, sha_same = project(
            claim_row(
                "fail",
                cause_class="data",
                steps=[],
                terminal_signal_defined=False,
                success_signal_observed=False,
            )
        )
        expect(
            already_fail["verdict"] == "FAIL"
            and already_fail["cause_breakdown"]["data"] == 1
            and already_fail["cause_breakdown"]["test"] == 0
            and already_fail["cause_breakdown"]["app"] == 0
            and already_fail.get("evidence_gaps") == []
            and sha_same,
            f"AC-MB1.5: a row that already says fail must keep cause data and evidence_gaps [], "
            f"got {already_fail['verdict']!r} {already_fail['cause_breakdown']} "
            f"{already_fail.get('evidence_gaps')!r} sha_same={sha_same}",
        )
        fail_claim, sha_same = project(
            claim_row(
                "fail",
                cause_class="environment",
                completion_claim=True,
                in_progress_negation=False,
            )
        )
        expect(
            fail_claim["verdict"] == "FAIL"
            and fail_claim["cause_breakdown"]["environment"] == 1
            and fail_claim["cause_breakdown"]["test"] == 0
            and "no_in_progress_negation" not in (fail_claim.get("evidence_gaps") or [])
            and sha_same,
            "AC-OA6.4: a row that already says fail must keep its cause, "
            f"got {fail_claim['verdict']!r} {fail_claim['cause_breakdown']} "
            f"{fail_claim.get('evidence_gaps')!r}",
        )

        skipped_ok, sha_same = project(
            claim_row(
                "pass",
                steps=[
                    {"name": "skip", "skipped": True, "authored_rung": "ocr"},
                    {"name": "ok", "authored_rung": "id", "resolving_rung": "id", "amber": False},
                ],
            )
        )
        expect(
            skipped_ok["verdict"] == "PASS" and skipped_ok.get("evidence_gaps") == [] and sha_same,
            f"AC-MB1.5: a skipped record must not open a gap, got {skipped_ok['verdict']!r} "
            f"{skipped_ok.get('evidence_gaps')!r}",
        )

        lacking = sample_verdict()
        lacking.pop("evidence_gaps", None)
        expect(
            bool(validate_payload("verdict", lacking)),
            "AC-MB1.5: a verdict lacking evidence_gaps was accepted by schema_check",
        )

        # AC-MB2.5 / AC-MB5.2 — provenance of the files in the run folder.
        def write_author(extra: dict) -> None:
            body = {
                "run_id": intake["run_id"],
                "started_at": "2026-11-17T18:01:00Z",
                "finished_at": "2026-11-17T18:01:30Z",
                "duration_s": 30.0,
                "status": "authored",
                "agent": "cursor",
                "model": "gemini-4-carbon",
                "skill_commit": "abc1234",
            }
            body.update(extra)
            (run_dir / "author-meta.json").write_text(json.dumps(body), encoding="utf-8")

        def project_pass() -> tuple[dict, str, str]:
            replay_file.write_text(
                json.dumps(claim_row("pass")) + "\n",
                encoding="utf-8",
            )
            return build_verdict(run_dir)

        script_body = "print('portable-script')\n"
        script_file = run_dir / "flow.py"
        script_file.write_text(script_body, encoding="utf-8")
        runtime_file = run_dir / "replay_runtime.py"
        runtime_file.write_bytes(b"runtime-bytes-v1\n")
        script_sha = hashlib.sha256(script_file.read_bytes()).hexdigest()
        runtime_sha = hashlib.sha256(runtime_file.read_bytes()).hexdigest()
        write_author({"script_path": "flow.py", "runtime_sha256": runtime_sha})
        proven, md_p, html_p = project_pass()
        prov = proven.get("provenance") or {}
        expect(
            prov.get("script_name") == "flow.py"
            and prov.get("script_sha256") == script_sha
            and prov.get("runtime_sha256") == runtime_sha
            and prov.get("runtime_matches_author") is True,
            f"AC-MB2.5: hashes must equal hashlib over the fixture files, got {prov!r}",
        )
        outside = Path(td) / "outside-run" / "flow.py"
        outside.parent.mkdir(parents=True, exist_ok=True)
        outside.write_text("print('outside-different')\n", encoding="utf-8")
        outside_sha = hashlib.sha256(outside.read_bytes()).hexdigest()
        write_author({"script_path": str(outside), "runtime_sha256": runtime_sha})
        outside_verdict, _, _ = project_pass()
        outside_prov = outside_verdict.get("provenance") or {}
        expect(
            outside_prov.get("script_sha256") == script_sha
            and outside_prov.get("script_sha256") != outside_sha
            and outside_prov.get("script_name") == "flow.py",
            f"AC-MB2.5: script_path outside the folder must still hash the in-folder file, got {outside_prov!r}",
        )
        write_author({"script_path": "missing.py", "runtime_sha256": runtime_sha})
        missing_script, _, _ = project_pass()
        runtime_file.unlink()
        write_author({"script_path": "flow.py", "runtime_sha256": runtime_sha})
        missing_runtime, _, _ = project_pass()
        runtime_file.write_bytes(b"runtime-bytes-v1\n")
        expect(
            (missing_script.get("provenance") or {}).get("script_sha256") is None
            and (missing_runtime.get("provenance") or {}).get("runtime_sha256") is None
            and (missing_runtime.get("provenance") or {}).get("runtime_matches_author") is None,
            f"AC-MB2.5: a missing script or runtime file must be null, "
            f"script={missing_script.get('provenance')!r} runtime={missing_runtime.get('provenance')!r}",
        )
        write_author({"script_path": "flow.py", "runtime_sha256": "0" * 64})
        mismatch, _, _ = project_pass()
        expect(
            (mismatch.get("provenance") or {}).get("runtime_matches_author") is False,
            f"AC-MB2.5: a different author runtime hash must be false, got {mismatch.get('provenance')!r}",
        )
        write_author({"script_path": "flow.py"})
        no_author_runtime, _, _ = project_pass()
        expect(
            (no_author_runtime.get("provenance") or {}).get("runtime_matches_author") is None,
            f"AC-MB2.5: runtime_matches_author must be null when author-meta has no runtime hash, "
            f"got {no_author_runtime.get('provenance')!r}",
        )
        copied = proven.get("provenance") or {}
        expect(
            copied.get("skill_head") == intake["provision"]["skill_tree"]["head"]
            and copied.get("skill_tree_dirty") == intake["provision"]["skill_tree"]["dirty"]
            and copied.get("build") == {
                "bundle_id": intake["target"]["build"]["bundle_id"],
                "version": intake["target"]["build"]["version"],
                "build_number": intake["target"]["build"]["build_number"],
                "tree_sha256": intake["target"]["build"]["tree_sha256"],
            },
            f"AC-MB2.5: skill_head, skill_tree_dirty and build must copy the intake, got {copied!r}",
        )
        bare = sample_intake()
        bare["target"].pop("build", None)
        bare["provision"].pop("skill_tree", None)
        bare["provision"].pop("reset_script_sha256", None)
        (run_dir / "intake.json").write_text(json.dumps(bare), encoding="utf-8")
        write_author({"script_path": "flow.py", "runtime_sha256": runtime_sha})
        bare_verdict, _, _ = project_pass()
        bare_prov = bare_verdict.get("provenance") or {}
        expect(
            bare_prov.get("skill_head") is None
            and bare_prov.get("skill_tree_dirty") is None
            and bare_prov.get("build") == {
                "bundle_id": None,
                "version": None,
                "build_number": None,
                "tree_sha256": None,
            },
            f"AC-MB2.5: missing intake identity must be null, not a default, got {bare_prov!r}",
        )
        (run_dir / "intake.json").write_text(json.dumps(intake), encoding="utf-8")
        run_id = intake["run_id"]
        app_path = intake["target"]["app_path"]
        script_file.write_text(f"print({run_id!r})\n", encoding="utf-8")
        write_author({"script_path": "flow.py", "runtime_sha256": runtime_sha})
        by_run, _, _ = project_pass()
        script_file.write_text(f"print({app_path!r})\n", encoding="utf-8")
        by_app, _, _ = project_pass()
        script_file.write_text("print('neither-marker')\n", encoding="utf-8")
        by_clean, md_clean, html_clean = project_pass()
        script_file.unlink()
        by_none, _, _ = project_pass()
        expect(
            (by_run.get("provenance") or {}).get("script_portable") is False
            and (by_app.get("provenance") or {}).get("script_portable") is False
            and (by_clean.get("provenance") or {}).get("script_portable") is True
            and (by_none.get("provenance") or {}).get("script_portable") is None,
            "AC-MB5.2: script_portable must be false for the run id, false for the app path, "
            f"true for neither, null when there is no script; got "
            f"run={(by_run.get('provenance') or {}).get('script_portable')!r} "
            f"app={(by_app.get('provenance') or {}).get('script_portable')!r} "
            f"clean={(by_clean.get('provenance') or {}).get('script_portable')!r} "
            f"none={(by_none.get('provenance') or {}).get('script_portable')!r}",
        )
        for doc, label in ((md_clean, "verdict.md"), (html_clean, "verdict.html")):
            expect(
                "flow.py" in doc
                and "script_portable" in doc
                and "true" in doc
                and intake["provision"]["skill_tree"]["head"] in doc
                and intake["target"]["build"]["version"] in doc
                and intake["target"]["build"]["bundle_id"] in doc,
                f"AC-MB2.5: {label} must render the provenance fields, got a document without them",
            )
        for key in (
            "script_name",
            "script_sha256",
            "runtime_sha256",
            "runtime_matches_author",
            "skill_head",
            "skill_tree_dirty",
            "script_portable",
            "build",
        ):
            lacking_key = sample_verdict()
            lacking_key["provenance"].pop(key, None)
            expect(
                bool(validate_payload("verdict", lacking_key)),
                f"AC-MB2.5: a verdict lacking provenance.{key} was accepted by schema_check",
            )

        # AC-MB4 — observed authoring window. Bounds are a provision stamp, a file
        # mtime, and a replay clock. The three author-meta time fields are not read.
        import os

        def touch(path: Path, iso: str) -> None:
            moment = datetime.fromisoformat(iso.replace("Z", "+00:00"))
            os.utime(path, (moment.timestamp(), moment.timestamp()))

        def save_intake() -> None:
            (run_dir / "intake.json").write_text(json.dumps(intake), encoding="utf-8")

        def save_author(extra: dict | None = None) -> None:
            body = {
                "run_id": intake["run_id"],
                "started_at": "2026-11-17T18:01:00Z",
                "finished_at": "2026-11-17T18:01:30Z",
                "duration_s": 30.0,
                "status": "authored",
                "agent": "cursor",
                "model": "gemini-4-carbon",
                "skill_commit": "abc1234",
                "script_path": "flow.py",
            }
            if extra:
                body.update(extra)
            (run_dir / "author-meta.json").write_text(json.dumps(body), encoding="utf-8")

        intake["finished_at"] = "2026-11-17T18:00:00Z"
        intake["provision"]["status"] = "ready"
        save_intake()
        save_author()
        touch(run_dir / "author-meta.json", "2026-11-17T18:09:50Z")
        replay_file.write_text(
            json.dumps(claim_row("pass", started_at="2026-11-17T18:10:00Z")) + "\n",
            encoding="utf-8",
        )
        trace_path = run_dir / "navigation-trace.json"
        if trace_path.exists():
            trace_path.unlink()
        script_path = run_dir / "flow.py"
        if script_path.exists():
            script_path.unlink()
        observed, md_obs, html_obs = build_verdict(run_dir)
        window = observed.get("authoring_window") or {}
        expect(
            window.get("status") == "ok"
            and window.get("start") == "2026-11-17T18:00:00Z"
            and window.get("end") == "2026-11-17T18:09:50Z"
            and window.get("end_source") == "author_meta_mtime"
            and window.get("seconds") == 590
            and window.get("reason") is None
            and window.get("resolve_s") is None
            and window.get("script_modified_after_end") is None,
            f"AC-MB4.3: intake 18:00:00Z, author-meta mtime 18:09:50Z, replay 18:10:00Z "
            f"must be ok/590s/author_meta_mtime, got {window!r}",
        )
        touch(run_dir / "author-meta.json", "2026-11-17T18:15:00Z")
        later = (build_verdict(run_dir)[0].get("authoring_window") or {})
        expect(
            later.get("status") == "ok"
            and later.get("end") == "2026-11-17T18:10:00Z"
            and later.get("end_source") == "replay_start"
            and later.get("seconds") == 600,
            f"AC-MB4.3: author-meta mtime 18:15:00Z must end at the replay start, 600s, got {later!r}",
        )
        touch(run_dir / "author-meta.json", "2026-11-17T18:09:50Z")
        replay_file.write_text(json.dumps(claim_row("pass")) + "\n", encoding="utf-8")
        no_started = (build_verdict(run_dir)[0].get("authoring_window") or {})
        expect(
            no_started.get("end_source") == "author_meta_mtime" and no_started.get("seconds") == 590,
            f"AC-MB4.3: rows without started_at must use author_meta_mtime, got {no_started!r}",
        )
        replay_file.unlink()
        no_log = (build_verdict(run_dir)[0].get("authoring_window") or {})
        expect(
            no_log.get("end_source") == "author_meta_mtime"
            and no_log.get("seconds") == 590
            and no_log.get("status") == "ok",
            f"AC-MB4.3: a missing replay log must use author_meta_mtime, got {no_log!r}",
        )
        replay_file.write_text(
            json.dumps(claim_row("pass", started_at="2026-11-17T18:10:00Z")) + "\n",
            encoding="utf-8",
        )

        def invalid_case(setup, marker: str) -> None:
            setup()
            got = (build_verdict(run_dir)[0].get("authoring_window") or {})
            expect(
                got.get("status") == "invalid"
                and got.get("seconds") is None
                and got.get("seconds") != 0
                and got.get("seconds") != 30
                and isinstance(got.get("reason"), str)
                and marker in got.get("reason"),
                f"AC-MB4.2: {marker} must be invalid with a reason and seconds null, got {got!r}",
            )

        def ready_times() -> None:
            intake["finished_at"] = "2026-11-17T18:00:00Z"
            intake["provision"]["status"] = "ready"
            save_intake()
            save_author()
            touch(run_dir / "author-meta.json", "2026-11-17T18:09:50Z")

        ready_times()
        intake["provision"]["status"] = "failed"
        save_intake()
        invalid_case(lambda: None, "not ready")
        ready_times()
        touch(run_dir / "author-meta.json", "2026-11-17T18:00:00Z")
        invalid_case(lambda: None, "not later")
        ready_times()
        touch(run_dir / "author-meta.json", "2026-11-17T17:59:00Z")
        invalid_case(lambda: None, "not later")
        intake["finished_at"] = "2026-11-17T18:00:00"
        save_intake()
        touch(run_dir / "author-meta.json", "2026-11-17T18:09:50Z")
        invalid_case(lambda: None, "offset")
        ready_times()
        (run_dir / "author-meta.json").unlink()
        invalid_case(lambda: None, "author-meta")
        ready_times()
        save_author({"script_path": "/outside/ldatm-window/flow.py"})
        touch(run_dir / "author-meta.json", "2026-11-17T18:09:50Z")
        invalid_case(lambda: None, "outside")

        ready_times()
        save_author({"carried_from": "run-source-001"})
        touch(run_dir / "author-meta.json", "2026-11-17T18:09:50Z")
        carried = (build_verdict(run_dir)[0].get("authoring_window") or {})
        expect(
            carried.get("status") == "carried"
            and carried.get("start") is None
            and carried.get("end") is None
            and carried.get("seconds") is None
            and carried.get("end_source") is None,
            f"AC-MB4.1: carried_from must be carried with null bounds and seconds, got {carried!r}",
        )

        ready_times()
        trace_path.write_text(json.dumps({"duration_s": 444}), encoding="utf-8")
        with_trace = (build_verdict(run_dir)[0].get("authoring_window") or {})
        expect(
            with_trace.get("resolve_s") == 444 and with_trace.get("status") == "ok",
            f"AC-MB4.4: a trace duration_s of 444 must be resolve_s 444, got {with_trace!r}",
        )
        trace_path.unlink()
        without_trace = (build_verdict(run_dir)[0].get("authoring_window") or {})
        expect(
            without_trace.get("resolve_s") is None and without_trace.get("status") == "ok",
            f"AC-MB4.4: no navigation trace must leave resolve_s null, got {without_trace!r}",
        )
        save_author()
        touch(run_dir / "author-meta.json", "2026-11-17T18:09:50Z")
        script_path.write_text("print('window')\n", encoding="utf-8")
        touch(script_path, "2026-11-17T18:20:00Z")
        touched_script = (build_verdict(run_dir)[0].get("authoring_window") or {})
        expect(
            touched_script.get("script_modified_after_end") is True and touched_script.get("status") == "ok",
            f"AC-MB4.4: a script modified after the end must set the flag true, got {touched_script!r}",
        )
        touch(script_path, "2026-11-17T18:05:00Z")
        early_script = (build_verdict(run_dir)[0].get("authoring_window") or {})
        expect(
            early_script.get("script_modified_after_end") is False,
            f"AC-MB4.4: a script modified before the end must set the flag false, got {early_script!r}",
        )
        script_path.unlink()
        no_script_flag = (build_verdict(run_dir)[0].get("authoring_window") or {})
        expect(
            no_script_flag.get("script_modified_after_end") is None,
            f"AC-MB4.4: no script must leave script_modified_after_end null, got {no_script_flag!r}",
        )

        save_author()
        touch(run_dir / "author-meta.json", "2026-11-17T18:09:50Z")
        baseline_window = build_verdict(run_dir)[0].get("authoring_window")
        save_author({
            "started_at": "1999-01-01T00:00:00Z",
            "finished_at": "1999-01-01T01:00:00Z",
            "duration_s": 99999,
        })
        touch(run_dir / "author-meta.json", "2026-11-17T18:09:50Z")
        retimed = build_verdict(run_dir)[0].get("authoring_window")
        expect(
            baseline_window == retimed
            and (retimed or {}).get("seconds") == 590
            and (retimed or {}).get("seconds") != 99999,
            f"AC-MB4.5: author-meta time fields must not move the window, "
            f"baseline={baseline_window!r} retimed={retimed!r}",
        )
        again = build_verdict(run_dir)[0].get("authoring_window")
        expect(
            again == retimed,
            f"AC-MB4.7: rebuilding an unchanged folder must produce an identical window, "
            f"first={retimed!r} second={again!r}",
        )
        shown, shown_md, shown_html = build_verdict(run_dir)
        for label, doc in (("verdict.md", shown_md), ("verdict.html", shown_html)):
            expect(
                "self-reported" in doc and "590" in doc,
                f"AC-MB4.6: {label} must print the observed window and label the author "
                f"stage duration self-reported",
            )
        lacking_window = sample_verdict()
        lacking_window.pop("authoring_window", None)
        expect(
            bool(validate_payload("verdict", lacking_window)),
            "AC-MB4: a verdict lacking authoring_window was accepted by schema_check",
        )

    _selftest_seal_projection(expect)
    _selftest_not_authored(expect)
    _selftest_assists(expect)

    if failures:
        for f in failures:
            print(f"[FAIL] {f}")
        return 2
    print("selftest: PASS (report_build Amber rule, immutability sha256, & stage durations green)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_b = sub.add_parser("build")
    p_b.add_argument("--run-dir", default=None)
    p_b.add_argument("--subjects-root", default=str(DEFAULT_SUBJECTS))

    sub.add_parser("selftest")

    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return run_selftest()
    if args.cmd == "build":
        run_dir = resolve_run_dir(args.run_dir, args.subjects_root)
        v, _, _ = build_verdict(run_dir)
        print(
            json.dumps(
                {
                    "status": "report_built",
                    "run_id": v["run_id"],
                    "verdict": v["verdict"],
                    "pass_rate_pct": v["pass_rate_pct"],
                    "fail_rate_pct": v["fail_rate_pct"],
                    "stage_durations_s": v["stage_durations_s"],
                    "verdict_json": str(run_dir / "verdict.json"),
                    "verdict_md": str(run_dir / "verdict.md"),
                    "verdict_html": str(run_dir / "verdict.html"),
                }
            )
        )
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
