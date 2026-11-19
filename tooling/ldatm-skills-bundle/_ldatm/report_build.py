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


def effective_run_result(row: dict) -> str:
    raw = str(row.get("result") or "fail").lower()
    if raw not in ("pass", "pass_with_deviation", "amber", "fail"):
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


def build_verdict(run_dir: Path) -> tuple[dict, str, str]:
    t0 = time.perf_counter()
    started_at = utc_now()

    intake = json.loads((run_dir / "intake.json").read_text(encoding="utf-8"))
    trace_path = run_dir / "navigation-trace.json"
    author_path = run_dir / "author-meta.json"
    replay_path = run_dir / "replay-log.jsonl"

    before_sha = sha256_file(replay_path)

    trace = json.loads(trace_path.read_text(encoding="utf-8")) if trace_path.is_file() else None
    author = json.loads(author_path.read_text(encoding="utf-8")) if author_path.is_file() else {}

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

    runs_executed = len(rows)
    pass_rate = round((pass_count / runs_executed) * 100.0, 1) if runs_executed else 0.0
    amber_rate = round((amber_count / runs_executed) * 100.0, 1) if runs_executed else 0.0
    fail_rate = round((fail_count / runs_executed) * 100.0, 1) if runs_executed else (100.0 if author.get("status") == "attempted_and_failed" else 0.0)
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
        "provenance": {
            "agent": str(author.get("agent") or "unknown"),
            "model": str(author.get("model") or "unknown"),
            "skill_commit": str(author.get("skill_commit") or "uncommitted"),
        },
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

    md = render_markdown(verdict_obj, intake)
    html_doc = render_html(verdict_obj, intake)
    (run_dir / "verdict.json").write_text(json.dumps(verdict_obj, indent=2) + "\n", encoding="utf-8")
    (run_dir / "verdict.md").write_text(md, encoding="utf-8")
    (run_dir / "verdict.html").write_text(html_doc, encoding="utf-8")
    return verdict_obj, md, html_doc


def _fmt_s(val: float | None) -> str:
    return f"{val:.3f} s" if isinstance(val, (int, float)) else "skipped / n/a"


def _review_md(v: dict) -> str:
    r = v.get("review")
    if not isinstance(r, dict):
        return ""
    return (f"\n- **Reviewed deviation:** reviewer `{r.get('reviewer')}` — "
            f"{r.get('justification')}")


def render_markdown(v: dict, intake: dict) -> str:
    sd = v["stage_durations_s"]
    cb = v["cause_breakdown"]
    rb = v["rung_breakdown"]
    lm = v["latency_medians_s"]
    return f"""# LDATm Verdict Report — `{v['test_id']}`

> Indicative measurement on OSS subject (`{Path(intake['target']['app_path']).name}`) — never ADR 0018 gate-2 evidence.

- **Verdict:** **{v['verdict']}** (`run_profile = {v['run_profile']}`)
- **Run ID:** `{v['run_id']}`
- **Runs Executed:** `{v['runs_executed']}` — Pass `{v['pass_count']}` (`{v['pass_rate_pct']}%`) · Pass+Deviation `{v.get('pass_with_deviation_count', 0)}` · Amber `{v['amber_count']}` (`{v['amber_rate_pct']}%`) · Fail `{v['fail_count']}` (`{v['fail_rate_pct']}%`)
- **Three Consecutive Green:** `{v['three_consecutive_green']}`{_review_md(v)}
- **Provenance:** agent `{v['provenance']['agent']}` · model `{v['provenance']['model']}` · skill `{v['provenance']['skill_commit']}`

## Stage Durations

| Stage | Duration |
|---|---|
| 1. Intake (preflight + Glance + provision) | {_fmt_s(sd['intake'])} |
| 2. Resolve (interactive walkthrough) | {_fmt_s(sd['resolve'])} |
| 3. Author (script generation) | {_fmt_s(sd['author'])} |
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


def render_html(v: dict, intake: dict) -> str:
    sd = v["stage_durations_s"]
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
  </div>
  <div class="card">
    <h2 style="margin:0 0 6px;font-size:15px;">Stage Durations</h2>
    <table>
      <tr><th>Intake</th><td>{html.escape(_fmt_s(sd['intake']))}</td></tr>
      <tr><th>Resolve</th><td>{html.escape(_fmt_s(sd['resolve']))}</td></tr>
      <tr><th>Author</th><td>{html.escape(_fmt_s(sd['author']))}</td></tr>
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
                "steps": [{"name": "only", "authored_rung": "text", "resolving_rung": "text", "amber": False}],
            }
        )
        two += "\n" + json.dumps(
            {
                "run": 2,
                "replay": True,
                "duration_s": 12.0,
                "result": "pass",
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
