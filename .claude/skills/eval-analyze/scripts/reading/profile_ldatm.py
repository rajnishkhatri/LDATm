"""Host profile `ldatm`: the reading page for the LDATm pilot's run folders.

LDATm is the wave-1 pilot host: a coding agent turns a prose WordPress iOS test into an
Appium script. Its run folders hold intake.json, preflight.json, navigation-trace.json,
author-meta.json (with script_path), the script, replay-log.jsonl and verdict.json/.md.
This profile knows those shapes: who wrote each file, a table per stage, the replay's
screenshot, and a plain-English walkthrough of the test and the script's steps.

Every value it shows comes from the run's own files or the host's test file. It writes no
statement about a trace: no outcome per step, no story, no cause. A field the run does not
record is left out, never filled from a default.
"""
from __future__ import annotations

import ast
import base64
import json
import pathlib
import re
import shutil
import subprocess
from pathlib import Path

from . import core
from .core import fmt, flatten, load_json

NAME = "ldatm"

WHO = {
    "query": ("host", "The host's test: the prose the agent was given to turn into a script. Read from intake.json:test_source.path. It lives in corpora/, outside the trace folder, and no hash of it was recorded, so this is the file's text today."),
    "intake.json": ("host", "Written by the host's intake helper: the target, the policies, the Glance approval and provisioning."),
    "preflight.json": ("host", "Written by intake's preflight discovery (host)."),
    "navigation-trace.json": ("host + person", "Written by the resolve studio from a person's taps on the mirrored screen (no model calls)."),
    "author-meta.json": ("agent: self-reported", "Written by the authoring agent itself. Every value in it is what the agent claimed."),
    "script": ("agent", "Written by the authoring agent: the author stage's main output, the script that replay runs."),
    "replay-log.jsonl": ("agent's code", "Written by the authored script while it replays, through the host's replay_runtime.py (one JSON line per replay run)."),
    "verdict.json": ("host", "Written by the host's report_build.py from replay-log.jsonl. Its provenance.agent, provenance.model, provenance.skill_commit and stage_durations_s.author are copied from author-meta.json, so they are self-reported."),
    "verdict.md": ("host", "Written by the host's report_build.py: the human-readable report."),
}
LEFT_OUT_KEYS = {
    "credentials": "[left out by the presenter: this block names an excluded path (credentials.env_path); not shown, not followed]",
    "gate_token_sha256": "[left out by the presenter: the Glance gate token's hash]",
}
STAGE_NAME = {"intake": "Set-up", "resolve": "Walkthrough", "author": "Write the script", "replay": "Run the script", "report": "Result file"}
GETS = {
    "intake": "Gets: the test file, the app and the simulator. Should produce: the right test and app recorded, approved and set up.",
    "resolve": "Gets: a person's taps in the app. Should produce: a usable record of them for the steps the test needs.",
    "author": "Gets: the test and the running app. Should produce: a script that does what the test says.",
    "replay": "Gets: the script, and a clean app and site. Should produce: every step and the final check met, if the script is sound.",
    "report": "Gets: the replay log. Should produce: a verdict that matches the log.",
}
TABLE_KEYS = {"setup_steps", "steps", "stalls", "frame"}


class Profile:
    name = NAME

    def __init__(self, ctx: core.Context):
        need = {"intake", "author", "replay"}
        if not need <= set(ctx.stages):
            raise core.SetupError(f"profile {NAME} reads LDATm's run folders, whose [chain] has the stages "
                                  f"intake, resolve, author, replay and report; this binding has {', '.join(ctx.stages)}. Use --profile generic")
        self.ctx = ctx
        self.scrub = core.Scrubber(ctx, LEFT_OUT_KEYS)

    def who(self, key):
        return WHO.get(key, ("trace file", "One of this stage's outputs, as the binding's [chain.outputs] names it."))

    def recording_notes(self, ctx, folder):
        return [] if (folder / "preflight.json").is_file() else ["This folder has no preflight.json."]

    # ------------------------------------------------------------ stage views
    def intake_views(self, folder):
        v = []
        for name, note in (("intake.json", "Every field of intake.json, nested keys joined with dots. Left out by the presenter: "),
                           ("preflight.json", f"Lists longer than {core.LIST_LIMIT} items are shown as a count; the raw file below has them. Left out by the presenter: ")):
            p = folder / name
            if p.is_file() and not self.ctx.excluded_file(p):
                left = []
                d = self.scrub(load_json(p), "", left)
                v.append({"type": "kv", "title": f"{name}, as a table", "who": "host", "rows": flatten(d),
                          "note": note + (", ".join(left) or "nothing")})
        return v

    def resolve_views(self, folder):
        p = folder / "navigation-trace.json"
        if not p.is_file() or self.ctx.excluded_file(p):
            return []
        d = load_json(p)
        steps = d.get("steps", [])
        rows, i = [], 0

        def loc(s):
            l = s.get("locator") or {}
            if not isinstance(l, dict):
                return fmt(l)
            return "\n".join(f"{k}: {fmt(x)}" for k, x in l.items() if x is not None)

        while i < len(steps):
            s = steps[i]
            l = s.get("locator") if isinstance(s.get("locator"), dict) else {}
            if s.get("action") == "tap" and l.get("type") == "XCUIElementTypeKey":
                j = i
                while j + 1 < len(steps) and steps[j + 1].get("action") == "tap" and isinstance(steps[j + 1].get("locator"), dict) \
                        and steps[j + 1]["locator"].get("type") == "XCUIElementTypeKey":
                    j += 1
                keys = [fmt(steps[k]["locator"].get("id")) for k in range(i, j + 1)]
                typed = "".join(" " if k == "space" else (k if len(k) == 1 else f"[{k}]") for k in keys)
                rungs = sorted({fmt(steps[k].get("resolved_rung")) for k in range(i, j + 1)})
                rows.append([f"{steps[i].get('index')}–{steps[j].get('index')}" if j > i else fmt(steps[i].get("index")),
                             f"tap × {j - i + 1} keyboard keys", ", ".join(rungs),
                             f"keys, in order: {' '.join(keys)}\nas text: \"{typed}\"", "", ""])
                i = j + 1
                continue
            rows.append([fmt(s.get("index")), fmt(s.get("action")), fmt(s.get("resolved_rung")), loc(s),
                         fmt(s.get("text_input_redacted")) if s.get("text_input_redacted") is not None else "", s.get("intent_note") or ""])
            i += 1
        return [{"type": "table", "title": "The walkthrough steps (navigation-trace.json:steps)", "who": "host + person",
                 "note": "One row per recorded step. Consecutive taps on keyboard keys (locator type XCUIElementTypeKey) are merged into one row that lists every key in order, then the same keys as text (space shown as a space, other named keys in [ ]). Paths to the step screenshots are in the raw file.",
                 "cols": ["step", "action", "resolved rung", "locator", "text input (redacted)", "intent note"], "rows": rows}]

    def author_views(self, folder, script_path, fp_counts, name_counts, n):
        v, script_lines = [], None
        p = folder / "author-meta.json"
        meta = load_json(p) if p.is_file() and not self.ctx.excluded_file(p) else {}
        if meta:
            left = []
            v.append({"type": "kv", "title": "author-meta.json, as a table (self-reported)", "who": "agent: self-reported",
                      "rows": flatten(self.scrub(meta, "", left)), "note": "Every value here is what the agent claimed about its own work."})
        if script_path is not None and script_path.is_file() and not self.ctx.excluded_file(script_path):
            tree = ast.parse(script_path.read_text(encoding="utf-8"))
            st = core.steps_table(tree)
            if st:
                v.append(st)
            cv, script_lines = core.script_view(script_path, fp_counts, name_counts, f"code-{n}")
            v.append(cv)
        return v, script_lines

    def replay_views(self, folder, script_lines, n, frames_dir):
        p = folder / "replay-log.jsonl"
        if not p.is_file() or self.ctx.excluded_file(p):
            return []
        v = []
        recs = [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
        for ri, rec in enumerate(recs, 1):
            left = []
            rec = self.scrub(rec, f"line{ri}", left)
            head = f"replay run {ri} of {len(recs)}"
            srows = []
            for key in ("setup_steps", "steps"):
                for i, s in enumerate(rec.get(key) or [], 1):
                    srows.append([key.replace("_", " "), str(i), fmt(s.get("phase")), fmt(s.get("name")),
                                  f"{fmt(s.get('authored_rung'))} → {fmt(s.get('resolving_rung'))}",
                                  fmt(s.get("amber")), fmt(s.get("skipped")), fmt(s.get("under_tap")), fmt(s.get("latency_s"))])
            if srows:
                v.append({"type": "table", "title": f"{head}: each step as it ran (setup_steps, then steps)", "who": "agent's code",
                          "note": "Values copied from the step records. Other per-step fields (page-source and screenshot costs) are in the raw file.",
                          "cols": ["list", "#", "phase", "name", "authored → resolving rung", "amber", "skipped", "under tap", "latency s"], "rows": srows})
            elif "steps" in rec or "setup_steps" in rec:
                v.append({"type": "text", "title": f"{head}: each step as it ran", "who": "agent's code",
                          "text": f"setup_steps holds {len(rec.get('setup_steps') or [])} records and steps holds {len(rec.get('steps') or [])}."})
            frows = []
            for k, x in rec.items():
                if k in TABLE_KEYS:
                    continue
                frows.append([k, fmt(x), core.field_lines(script_lines, k)])
            v.append({"type": "fields", "title": f"{head}: every other field, in the log's order", "who": "agent's code", "code": f"code-{n}" if script_lines else None,
                      "note": "Values copied from the log. The last column links to the lines of the authored script where the field's name appears in quotes, so you can see the code that sets or reads it." + (" Left out by the presenter: " + ", ".join(left) if left else ""),
                      "rows": frows})
            if rec.get("stalls"):
                v.append({"type": "table", "title": f"{head}: stalls", "who": "agent's code", "cols": list(rec["stalls"][0].keys()),
                          "rows": [[fmt(s.get(c)) for c in rec["stalls"][0].keys()] for s in rec["stalls"]]})
            fr = rec.get("frame")
            if isinstance(fr, dict) and fr.get("path") and frames_dir is not None:
                fp = Path(fr["path"])
                if fp.is_file() and not self.ctx.excluded_file(fp) and folder.resolve() in fp.resolve().parents:
                    frames_dir.mkdir(parents=True, exist_ok=True)
                    small = frames_dir / f"{folder.name}-{ri}.jpg"
                    if shutil.which("sips"):
                        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "70", "-Z", "1000", str(fp), "--out", str(small)],
                                       check=True, capture_output=True)
                        data, mime = small.read_bytes(), "image/jpeg"
                    else:
                        data, mime = fp.read_bytes(), "image/png"
                    v.append({"type": "image", "title": f"{head}: the screenshot named by frame.path", "who": "agent's code",
                              "src": f"data:{mime};base64," + base64.b64encode(data).decode(),
                              "note": f"frame.path: {fr['path']} ({fmt(fr.get('bytes'))} bytes, size {fmt(fr.get('size'))}). Shown as a copy scaled to 1000 px tall. The image is not itself a [chain] output; the replay log names it."})
        return v

    def stage_views(self, ctx, folder, script_path, fp_counts, name_counts, n, frames_dir, script_output):
        a_views, script_lines = self.author_views(folder, script_path, fp_counts, name_counts, n)
        return {"intake": self.intake_views(folder), "resolve": self.resolve_views(folder), "author": a_views,
                "replay": self.replay_views(folder, script_lines, n, frames_dir), "report": []}

    # ------------------------------------------------------------ the walkthrough layer
    def walkthrough(self, data):
        traces = data["traces"]
        return cut({t["trace_id"]: self._trace_walk(t, traces) for t in traces}, data)

    def _read_json(self, p: Path):
        if not p.is_file() or self.ctx.excluded_file(p):
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _read_jsonl(self, p: Path):
        if not p.is_file() or self.ctx.excluded_file(p):
            return []
        out = []
        try:
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    out.append(json.loads(line))
        except Exception:
            pass
        return out

    def _trace_walk(self, t, all_traces):
        folder = pathlib.Path(t["folder"])
        intake = self._read_json(folder / "intake.json") or {}
        am = self._read_json(folder / "author-meta.json") or {}
        lw = self._read_json(folder / "locator-walk.json") or {}
        replays = self._read_jsonl(folder / "replay-log.jsonl")
        r0 = replays[0] if replays else {}
        q_label = t["query"]["label"]
        md = parse_markdown_test(t["query"].get("text", ""), q_label)
        twins = [{"n": x["n"], "order": x["order"], "trace_id": x["trace_id"]}
                 for x in all_traces if x["query"]["label"] == q_label and x["n"] != t["n"]]

        target = intake.get("target") or {}
        policies = intake.get("policies") or {}
        app_path, udid = target.get("app_path") or "", target.get("udid") or ""
        device_name, platform_ver = target.get("device_name") or "", target.get("platform_version") or ""
        device = " · ".join(x for x in (device_name, f"iOS {platform_ver}" if platform_ver else "") if x)
        site_host = ""
        tunnel_file = folder / "tunnel-host.txt"
        if tunnel_file.is_file() and not self.ctx.excluded_file(tunnel_file):
            site_host = tunnel_file.read_text(encoding="utf-8", errors="ignore").strip()
        unloc = policies.get("on_unlocated_step", "abort")
        unloc_plain = (
            "If a required button or menu is missing on screen: stop immediately and report it (do not guess or substitute another test)."
            if unloc == "abort"
            else "If a required button or menu is missing: escalate to interactive walkthrough.")
        weaker = policies.get("on_weaker_rung", "amber_continue")
        weaker_plain = (
            "If a button is found only via a backup coordinate/fallback selector: mark a yellow warning (amber) and keep going."
            if "amber" in str(weaker)
            else f"Fallback selector rule: {weaker}")
        rules_plain = [unloc_plain, weaker_plain,
                       f"Run profile: {intake.get('run_profile', 'single')} clean run · Time/cost cap: {int(policies.get('stop_loss_minutes', 60))} min / ${int(policies.get('stop_loss_usd', 25))}."]
        sim_cmd = (f'xcrun simctl boot {udid} 2>/dev/null || true; open -a Simulator; '
                   f'xcrun simctl install {udid} "{app_path}" && xcrun simctl launch {udid} org.wordpress') if udid and app_path else ""

        setup_steps = []
        for i, s in enumerate(r0.get("setup_steps") or [], 1):
            sname = s.get("name", f"setup-{i}")
            lat = s.get("latency_s")
            setup_steps.append({"num": i, "name": sname,
                                "plain": f"Login setup `{sname}` ({s.get('authored_rung')} -> {s.get('resolving_rung')})",
                                "time": fmt_dur(lat) if lat is not None else ""})

        declared_rows = []
        for v in t["stages"]["author"]["views"]:
            if v["type"] == "table" and "STEPS" in v.get("title", ""):
                declared_rows = v["rows"]
                break
        has_script = any(v["type"] == "code" for v in t["stages"]["author"]["views"])
        replay_ran = bool(replays)
        missed_step_name = r0.get("missed_step")
        try_steps = []
        if declared_rows:
            for row in declared_rows:
                s_num, s_name, s_phase, s_kind, s_rung, s_how, s_other, s_to = (row + [""] * 8)[:8]
                plain_action, selector_hint = humanize_locator(s_how, s_other, s_kind, s_name)
                failed_here = replay_ran and s_name == missed_step_name
                try_steps.append({"num": s_num, "name": s_name, "action": plain_action, "selector": selector_hint,
                                  "stage": "replay" if failed_here else "author", "cite": f"[step {s_num}: {s_name}]"})
        else:
            # No STEPS list: the test's own prose steps. W55 problem 2: a script may still have been
            # saved (STEP_DEFS, or steps built inside a function), so say which, from the files.
            selector = SCRIPT_NO_STEPS if has_script else "Checked live in the app. No script was saved."
            for idx_s, g_step in enumerate(md["goal_steps"], 1):
                try_steps.append({"num": str(idx_s), "name": f"test-step-{idx_s}", "action": g_step, "selector": selector,
                                  "stage": "author", "cite": f"[test step {idx_s}]"})

        screen_menus = []
        if isinstance(lw, dict):
            if lw.get("actions"):
                for act in lw["actions"]:
                    if isinstance(act, dict) and act.get("labels"):
                        clean = []
                        for lb in act["labels"]:
                            if lb and "scroll bar" not in lb.lower() and lb not in clean and not lb.endswith("Row") and "Cell" not in lb:
                                clean.append(lb)
                        searched = [c.get("label") for c in (act.get("choices") or []) if isinstance(c, dict) and c.get("label")]
                        screen_menus.append({"kind": "screen", "searched_missing": searched, "visible_items": clean})
                        break
            if lw.get("rest_categories"):
                # Only the file's own values. (The pilot's builder also added a fixed line,
                # "Inside iOS CategoriesList table: 0 rows shown", that no file records.)
                screen_menus.append({"kind": "rest", "searched_missing": [lw.get("category_name") or ""],
                                     "visible_items": [f"On server REST API: {', '.join(lw['rest_categories'])}"]})

        return {
            "input": {"test_title": md["title"], "app_name": "WordPress.app (iOS Simulator build)", "device": device,
                      "site_host": site_host, "prereqs": md["prereqs"], "goal_steps": md["goal_steps"], "expected": md["expected"],
                      "rules": rules_plain, "twins": twins, "app_path": app_path, "sim_cmd": sim_cmd},
            "steps": {"setup_steps": setup_steps, "try_steps": try_steps, "screen_menus": screen_menus},
        }

    def page_profile(self, data):
        return {"profile": NAME, "stage_names": STAGE_NAME, "gets": GETS, "simulator": True,
                "simulator_note": f"on the simulator all {len(data['traces'])} runs used"}


# The wording set-02's correction used (W55 problem 2), for a script saved without a STEPS list.
SCRIPT_NO_STEPS = ("The script was saved, but it declares no top-level STEPS list, so this row is the host test's own step, "
                   "not one of the script's. The script's steps are in the script below, and what ran is in the replay stage's table.")
LOG_NO_STEPS = "not matched to the replay log: the script has no STEPS list"
INPUT_KEEP = ("test_title", "app_name", "device", "site_host", "prereqs", "goal_steps",
              "expected", "rules", "twins", "app_path", "sim_cmd")
STEP_KEEP = ("num", "name", "action", "selector", "cite", "stage")
STEP_TABLE = "each step as it ran"


def fmt_dur(sec) -> str:
    if sec is None:
        return "did not run"
    try:
        n = float(sec)
    except Exception:
        return "not recorded"
    if n < 1:
        return f"{n:.2f}s"
    if n < 60:
        return f"{n:.1f}s"
    if n < 3600:
        m = int(n // 60)
        s = int(round(n % 60))
        return f"{m}m {s}s ({int(round(n)):,}s)"
    h = int(n // 3600)
    m = int(round((n % 3600) / 60))
    return f"{h}h {m}m ({int(round(n)):,}s)"


def parse_markdown_test(md_text: str, fallback_label: str) -> dict:
    title = fallback_label
    prereqs, steps, expected = [], [], []
    section = ""
    for raw in md_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            title = line[2:].strip()
            continue
        if line.startswith("## "):
            h = line[3:].strip().lower()
            if "prereq" in h:
                section = "prereqs"
            elif "step" in h:
                section = "steps"
            elif "expect" in h or "outcome" in h:
                section = "expected"
            else:
                section = "other"
            continue
        cleaned = re.sub(r"^(\d+\.\s+|[-*]\s+)", "", line).strip()
        if section == "prereqs":
            prereqs.append(cleaned)
        elif section == "steps":
            steps.append(cleaned)
        elif section == "expected":
            expected.append(cleaned)
    return {"title": title, "prereqs": prereqs, "goal_steps": steps, "expected": expected}


def humanize_locator(how: str, other: str, kind: str, name: str) -> tuple[str, str]:
    """A STEPS row's columns, restated as a plain sentence and a selector hint. Values only, no judgment."""
    id_val, text_val = "", ""
    for ln in (how or "").splitlines():
        if ln.startswith("id:"):
            id_val = ln[3:].strip()
        elif ln.startswith("text:"):
            text_val = ln[5:].strip()
    typed_val = ""
    extras = []
    for ln in (other or "").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        if "text_value:" in ln:
            typed_val = ln.split("=", 1)[-1].strip() if "=" in ln else ln.split("text_value:", 1)[-1].strip()
        elif ln.startswith("skip_if_present"):
            extras.append("skip if editor already open")
        elif ln == "optional: true":
            extras.append("optional step")
        elif ln.startswith("expect_"):
            extras.append(ln.replace("_", " "))
        elif ln == "terminal: true":
            extras.append("final pass/fail check")
    target_label = f'"{text_val}"' if text_val else (f'`{id_val}`' if id_val else f'step `{name}`')
    if text_val and id_val and text_val != id_val:
        target_label = f'"{text_val}" (`{id_val}`)'
    k = (kind or "action").lower()
    if k == "tap":
        plain = f"Tap {target_label}"
    elif k == "type":
        plain = f'Type "{typed_val}" into {target_label}' if typed_val else f"Type text into {target_label}"
    elif k == "assert":
        plain = f"Check that {target_label} is on screen"
    elif "undo" in k:
        plain = f"Tap {target_label} repeatedly until text is undone"
    elif "redo" in k:
        plain = f"Tap {target_label} repeatedly until text is restored"
    elif "scroll" in k:
        plain = f"Scroll screen to find {target_label}"
    else:
        plain = f"{kind.replace('_', ' ').capitalize()} on {target_label}"
    if extras:
        plain += f" ({', '.join(extras)})"
    selector_hint = " · ".join([x for x in [f"id={id_val}" if id_val else "", f"text={text_val}" if text_val else ""] if x])
    return plain, selector_hint or (how.splitlines()[0][:80] if how else "")


# ---------------------------------------------------------------- the cut: rows say only what the log records

def replay_facts(trace: dict):
    by_name, has_log, missed = {}, False, ""
    for v in trace["stages"]["replay"]["views"]:
        title = v.get("title") or ""
        if v["type"] == "table" and STEP_TABLE in title:
            has_log = True
            cols = v["cols"]
            for row in v["rows"]:
                cell = dict(zip(cols, row))
                if cell.get("list") != "steps":
                    continue
                by_name[cell.get("name", "")] = cell
        elif v["type"] == "fields":
            for row in v["rows"]:
                key, value = (list(row) + ["", ""])[:2]
                if key == "missed_step" and value not in ("", "null", None):
                    missed = str(value)
    return by_name, has_log, missed


def step_log_line(cell: dict):
    """(record class, the line shown on the row). Only the log's own values."""
    rung = cell.get("authored → resolving rung") or ""
    secs = cell.get("latency s") or ""
    tail = f" · {secs}s" if secs not in ("", "null") else ""
    if cell.get("skipped") == "true":
        return "skip", f"recorded as skipped{tail}"
    if cell.get("amber") == "true":
        under = cell.get("under tap") or ""
        under = "" if under in ("", "null") else f", under tap {under}"
        return "rec", f"recorded · rung {rung}{under}{tail}"
    return "rec", f"recorded · rung {rung}{tail}"


def cut(walk: dict, data: dict) -> dict:
    by_id = {t["trace_id"]: t for t in data["traces"]}
    out = {}
    for tid, w in walk.items():
        trace = by_id[tid]
        facts, has_log, missed = replay_facts(trace)
        views = trace["stages"]["author"]["views"]
        scripted = any(v["type"] == "table" and "STEPS" in (v.get("title") or "") for v in views)
        has_script = any(v["type"] == "code" for v in views)
        steps = []
        for s in w["steps"].get("try_steps") or []:
            row = {k: s.get(k, "") for k in STEP_KEEP}
            if not scripted and not has_script:
                row["rec"], row["log"] = "noscript", "no script was saved"
            elif not scripted:
                row["rec"], row["log"] = "none", LOG_NO_STEPS
            elif not has_log:
                row["rec"], row["log"] = "none", "no replay log in this run"
            elif s.get("name") in facts:
                row["rec"], row["log"] = step_log_line(facts[s["name"]])
            else:
                row["rec"], row["log"] = "none", "no record in the replay log"
            if missed and s.get("name") == missed:
                row["pipe"] = "the log's missed_step field names this step"
            row["stage"] = "author" if row["rec"] == "noscript" else row["stage"] or "author"
            steps.append(row)
        menus = []
        for i, m in enumerate(w["steps"].get("screen_menus") or [], 1):
            title = (f"Labels on screen in attempt {i}, from locator-walk.json" if m.get("kind") != "rest"
                     else "Categories on the site's REST API, from locator-walk.json")
            menus.append({"title": title, "searched_missing": m.get("searched_missing") or [],
                          "visible_items": m.get("visible_items") or []})
        out[tid] = {
            "input": {k: w["input"].get(k, "") for k in INPUT_KEEP},
            "steps": {
                "setup_steps": [{"num": s.get("num"), "name": s.get("name"), "plain": s.get("plain", ""), "time": s.get("time", "")}
                                for s in w["steps"].get("setup_steps") or []],
                "try_steps": steps,
                "screen_menus": menus,
            },
        }
    return out
