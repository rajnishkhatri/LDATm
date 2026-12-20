#!/usr/bin/env python3
"""Build one local page that shows the Author app's runs as timelines.

Stdlib only, no model call, no network. Run with python3 -I -B:

    python3 -I -B build_viewer.py --subjects-root <subjects workspace>

It reads, for each runs/*/ folder with an agent-session.json or a run-events.jsonl:
  - agent-session.json and author-meta.json: what the app recorded about the run;
  - the SDK session transcript, <session_id>.jsonl, under projects/ in each --config-dir
    (default: <subjects>/runner/claude-config, then ~/.claude). Exactly one match is required;
  - helper-calls.jsonl, the app's line for each Python helper process it started (src/helper-trace.ts), and,
    for runs older than that file, the ask and resume lines of author-steps.jsonl;
  - sources/*.png named by an observe record, shrunk with macOS `sips` (--no-images skips them);
  - run-events.jsonl, the app's events file (ADR 0027). A run with one and no transcript is read from it alone, and
    the page says once what that file doesn't hold. A run with both takes a turn's words and a call's input from it,
    and results, tokens and costs from the transcript, joined by call id and by stage segment, part and turn. A call
    the two sources hold under two ids is then paired by stage segment, part, name and input, and shown once
    (spec ldatm-author-lean-loop, AC-LL10.1). A row with no partner by either rule is shown and counted under
    `unmatched`. A run whose events file has no model rows keeps the transcript-only page (spec
    ldatm-author-claude-adapter, AC-CA10 and DR-CA4).
It writes <subjects>/viewer/author-runs.html (or --out), readable by its owner only, and nothing else.

With --serve it writes nothing: it serves the same page on this Mac only (127.0.0.1) and reads a run again when
its files change, so an open page follows a run while it goes. A run that is still in its first segment has no
agent-session.json yet. It is found by its transcript's folder, which Claude Code names after the run folder.

The page holds screen text and prompts from the runs, so the default output stays in the subjects
workspace, outside this repository. Only the transcript rows named in `read_rows` are used: the
account, organization and user-context rows are never copied into the page.

The transcript's line shapes are not documented by the SDK. They were read from runs recorded with
SDK 0.3.337, so a row that doesn't fit is skipped and counted, and the page shows the count.
"""
from __future__ import annotations

import argparse
import base64
import concurrent.futures
import datetime as dt
import hashlib
import http.server
import json
import os
import pathlib
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = HERE / "viewer.src.html"
MARKER = "<!--DATA-->"
SESSION_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
TOOL_PREFIX = "mcp__ldatm__"
TRACE = "helper-calls.jsonl"
SYNTHETIC = "<synthetic>"
RESULT_LIMIT = 20_000
IMAGE_WIDTH = 360
# The helper script and command behind each tool (src/tools.ts). write_plan has none: the app checks the plan itself.
HELPER = "author_observe_act.py"
BEHIND = {
    "observe": (HELPER, "observe"), "act": (HELPER, "act"), "finalize": (HELPER, "finalize"), "ask": (HELPER, "ask-status"),
    "read_answer": (HELPER, "read-answer"), "stamp": ("author_stamp.py", "stamp"), "lint": ("author_stamp.py", "lint"),
}
# What the app starts as a segment ends. Everything else it starts on its own comes before a segment.
AFTER_SEGMENT = ("ask-open", "pause")
# A run counts as running while its segment is open and one of its files changed in the last QUIET_S seconds.
QUIET_S = 600
NO_RESULT = "no result is in the transcript"
INNER = ("duration_s", "page_source_s", "settle_wait_s", "judge_wait_s", "polls_completed")
# The run's own events file (ADR 0027). Schema 1 and its ten row types (src/wire/events.ts); a reader skips and counts the rest.
EVENTS = "run-events.jsonl"
EVENTS_SCHEMA = 1
EVENT_TYPES = ("run_card", "stage_started", "stage_ended", "paused", "resumed", "model_turn", "thinking", "tool_call", "tool_result", "tool_refused")
MODEL_ROWS = ("model_turn", "thinking")
NO_RESULT_ROW = "no result row is in the events file"
# DR-CA4: what the events file never holds, said once for a run read from it alone.
NOT_IN_EVENTS = ("Read from run-events.jsonl alone. That file doesn't hold a tool's result or the screen it names, tokens, "
                 "the model the API served, the cost of each turn, the prompt sent, or Claude Code's reminders, so this page can't show them.")


def parse_time(value: object) -> float | None:
    """Epoch seconds of an ISO timestamp, or None."""
    if not isinstance(value, str):
        return None
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def read_json(path: pathlib.Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def find_transcript(session_id: str, config_dirs: list[pathlib.Path]) -> pathlib.Path | None:
    """The one transcript of a session. None when there is none, or more than one."""
    if not SESSION_ID.match(session_id):
        return None
    found = [p for d in config_dirs for p in sorted((d / "projects").glob(f"*/{session_id}.jsonl"))]
    return found[0] if len(found) == 1 else None


def folder_name(run_dir: pathlib.Path) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", str(run_dir))


def transcript_by_folder(run_dir: pathlib.Path, config_dirs: list[pathlib.Path]) -> pathlib.Path | None:
    """The one transcript of a run that has not recorded its session yet: the app's cwd is the run folder."""
    found = [p for d in config_dirs for p in (d / "projects" / folder_name(run_dir)).glob("*.jsonl")]
    return found[0] if len(found) == 1 else None


def transcript_of(run_dir: pathlib.Path, config_dirs: list[pathlib.Path]) -> pathlib.Path | None:
    session_id = str(read_json(run_dir / "agent-session.json").get("session_id", ""))
    return find_transcript(session_id, config_dirs) if session_id else transcript_by_folder(run_dir, config_dirs)


def find_runs(root: pathlib.Path, config_dirs: list[pathlib.Path]) -> list[pathlib.Path]:
    """The run folders the page shows, newest first: those with a recorded session or a transcript of their own."""
    own = {f.name for d in config_dirs if (d / "projects").is_dir() for f in os.scandir(d / "projects")}
    runs = [pathlib.Path(f.path) for f in os.scandir(root / "runs") if f.is_dir()] if (root / "runs").is_dir() else []
    return sorted((d for d in runs if (d / "agent-session.json").is_file() or (d / EVENTS).is_file()
                   or (folder_name(d) in own and transcript_by_folder(d, config_dirs))), reverse=True)


def read_rows(path: pathlib.Path) -> tuple[list[dict], int]:
    """The rows the page uses, in file order, and how many lines could not be read."""
    rows: list[dict] = []
    seen: set[str] = set()
    bad = 0
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            # A last line with no line end is still being written: the next read gets it whole.
            bad += line is not lines[-1] or line.endswith("\n")
            continue
        if not isinstance(row, dict):
            bad += 1
            continue
        kind = row.get("type")
        if kind == "attachment":
            attachment = row.get("attachment")
            if not isinstance(attachment, dict) or attachment.get("type") not in (
                "budget_usd", "hook_deferred_tool", "silent_turn_reminder", "prompt_snapshot",
            ):
                continue
        elif kind not in ("assistant", "user", "api-request", "cost-state"):
            continue
        uid = row.get("uuid")
        if isinstance(uid, str):
            if uid in seen:
                continue
            seen.add(uid)
        rows.append(row)
    return rows, bad


def read_events(path: pathlib.Path) -> tuple[list[dict], dict[str, int]]:
    """The rows of a run's events file this page knows, in file order, and how many it skipped, by why (ADR 0027, rule 13).
    A torn last line is skipped and counted like any line that doesn't parse: the next read gets it whole."""
    skipped = {"type": 0, "schema": 0, "parse": 0}
    rows: list[dict] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return rows, skipped
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except ValueError:
            skipped["parse"] += 1
            continue
        if not isinstance(value, dict) or (value.get("schema") == EVENTS_SCHEMA and value.get("type") in EVENT_TYPES
                                           and (parse_time(value.get("at")) is None or not isinstance(value.get("segment"), int))):
            skipped["parse"] += 1
        elif value.get("schema") != EVENTS_SCHEMA:
            skipped["schema"] += 1
        elif value.get("type") not in EVENT_TYPES:
            skipped["type"] += 1
        else:
            rows.append(value)
    return rows, skipped


def skipped_note(skipped: dict[str, int]) -> str:
    total = sum(skipped.values())
    if not total:
        return ""
    why = [f"{skipped['type']} of a type this page doesn't know" if skipped["type"] else "",
           f"{skipped['schema']} of a schema it doesn't know" if skipped["schema"] else "",
           f"{skipped['parse']} that {'doesn' if skipped['parse'] == 1 else 'don'}'t parse or {'has' if skipped['parse'] == 1 else 'have'} no time" if skipped["parse"] else ""]
    return f"Rows of run-events.jsonl that could not be read, so are not shown: {total} ({', '.join(w for w in why if w)})."


def read_lines(path: pathlib.Path) -> list[dict]:
    """The JSON objects of a .jsonl file, or none when it is missing. A line that doesn't parse is skipped."""
    out = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    for line in text.splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            out.append(value)
    return out


def result_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(b.get("text", "") for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


def embedded_json(text: str) -> dict | None:
    """The first JSON object in a tool result: the whole text, or the part after "... exited 2. "."""
    start = text.find("{")
    if start < 0:
        return None
    try:
        value, _ = json.JSONDecoder().raw_decode(text[start:])
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def helper_stdout(body: dict | None) -> dict | None:
    """The helper's own JSON line, inside the result's `stdout`."""
    if not body or not isinstance(body.get("stdout"), str):
        return None
    return embedded_json(body["stdout"])


def clip(text: str) -> str:
    if len(text) <= RESULT_LIMIT:
        return text
    return f"{text[:RESULT_LIMIT]}\n[cut here: {len(text) - RESULT_LIMIT} more characters are in the transcript]"


def compact_candidates(candidates: object) -> list[list]:
    """Each row as [id, type, text, node_id, x, y, width, height, visible, strongest_unique]."""
    out: list[list] = []
    for c in candidates if isinstance(candidates, list) else []:
        if not isinstance(c, dict):
            continue
        bounds = c.get("bounds") if isinstance(c.get("bounds"), dict) else {}
        box = [bounds.get(k) if isinstance(bounds.get(k), (int, float)) else 0 for k in ("x", "y", "width", "height")]
        out.append([
            str(c.get("candidate_id", "")), str(c.get("type", "")).replace("XCUIElementType", ""),
            str(c.get("text") or ""), str(c.get("node_id") or ""), *[round(v) for v in box],
            1 if c.get("visible") else 0, c.get("strongest_unique"),
        ])
    return out


def outcome_of(name: str, text: str, is_error: bool, denial: object, deferred: bool) -> tuple[str, str]:
    """(status, short reason) of a tool result. status: ok, paused, refused, cut."""
    if deferred:
        return "paused", "the run paused for a person"
    if not is_error:
        return "ok", ""
    if denial in ("interrupted", "cancelled") or text.startswith(("[Tool call interrupted", "The tool call was interrupted")):
        return "cut", "the call was cut off before its result came back"
    said = helper_stdout(embedded_json(text)) or {}
    for key in ("refused", "reason", "detail", "missing"):
        value = said.get(key)
        if isinstance(value, str) and value:
            return "refused", value
        if key == "missing" and value:
            return "refused", f"missing {json.dumps(value)}"
    first = text.split("{", 1)[0].strip() or text[:160]
    for lead in (f"PreToolUse:{TOOL_PREFIX}{name} hook error: ", f"{name} failed: ", f"{name} refused: "):
        first = first.removeprefix(lead)
    first = first[:200].rstrip(" .:[")
    return "refused", f"{first} and gave no reason" if re.fullmatch(r"the helper exited \d+", first) else first


def model_key(row: dict) -> tuple:
    return (row["segment"], row.get("part"), row.get("turn"))


def model_turns(rows: list[dict]) -> dict[tuple, dict]:
    """The model turns of an events file, by stage segment, part and turn: their first and last time and the page's fields."""
    turns: dict[tuple, dict] = {}
    for row in rows:
        if row["type"] not in MODEL_ROWS:
            continue
        at = parse_time(row["at"])
        turn = turns.setdefault(model_key(row), {"at": at, "end": at, "fields": {"text": "", "model": "", "tokens": None, "part": str(row.get("part", "")), "src": "events"}})
        turn["end"] = at
        field = "thinking" if row["type"] == "thinking" else "text"
        turn["fields"][field] = f"{turn['fields'].get(field, '')}\n\n{row.get('text', '')}".strip()
        if row["type"] == "model_turn" and row.get("stop_reason"):
            turn["fields"]["stop_reason"] = str(row["stop_reason"])
    return turns


def row_event(row: dict, results: dict[str, dict]) -> tuple[str, dict] | None:
    """The page event of an events row that isn't a model row, as (kind, fields), or None for the run card and a result."""
    kind, stage = row["type"], row.get("stage")
    if kind == "stage_started":
        return "stage", {"text": f"The {stage} stage {'resumes' if row.get('mode') == 'resume' else 'starts'}"}
    if kind == "stage_ended":
        return "stage", {"text": f"The {stage} stage ends: {row.get('outcome')}, {row.get('reason')}"}
    if kind == "paused":
        return "pause", {"text": f"Paused for a person: {row.get('kind')} {row.get('open_id')}" + (f", step {row['step_index']}" if "step_index" in row else "")}
    if kind == "resumed":
        return "resume", {"text": f"Resumed {row.get('kind')} {row.get('open_id')} with {row.get('agent')}, {row.get('loop')} loop, {row.get('model_requested')} asked for"}
    name = str(row.get("name", ""))
    if kind == "tool_refused":
        return "tool", {"name": name, "input": {}, "fields": [str(f) for f in row.get("fields") or []], "status": "refused", "why": str(row.get("reason", "")), "result": "", "src": "events"}
    if kind != "tool_call":
        return None
    call = {"name": name, "input": row.get("input") if isinstance(row.get("input"), dict) else {}, "status": "cut", "why": NO_RESULT_ROW, "result": "", "src": "events"}
    done = results.get(str(row.get("call_id")))
    if done is not None:
        ok = done.get("ok") is True
        call.update(end=parse_time(done["at"]), status="ok" if ok else "refused", why="" if ok else "it did not succeed, and the events file keeps no result text")
    return "tool", call


def as_recorded(name: str, given: dict) -> dict:
    """A tool input as the events file records it (src/stages/dispatcher.ts, DR-AP5): an act's `text` is `[typed]` and its
    `text_env` is `[key]`; every other field is kept."""
    if name != "act":
        return given
    return {**given, **({"text": "[typed]"} if "text" in given else {}), **({"text_env": "[key]"} if "text_env" in given else {})}


class RunBuilder:
    """One run's events, in the order the transcript holds them."""

    def __init__(self, run_dir: pathlib.Path, images: "Images", prompts: dict[str, str]):
        self.run_dir = run_dir
        self.images = images
        self.prompts = prompts
        self.events: list[dict] = []
        self.segments: list[dict] = []
        self.calls: dict[str, dict] = {}
        self.turns: dict[str, dict] = {}
        self.deferred: set[str] = set()
        self.base_cost = 0.0
        self.cost = 0.0
        self.last_screen: int | None = None
        self.last_time: float | None = None
        self.request_at: float | None = None
        self.prompt_sha: str | None = None
        self.skipped = 0
        # A segment closes when its run pauses or exits. On a resume, Claude Code writes the paused call's result
        # and a filler reply before the new prompt: they must not stretch the closed segment over the pause.
        self.closed = False
        self.traced = False

    def add(self, kind: str, start: float, end: float | None = None, **fields: object) -> dict:
        event = {"i": len(self.events), "kind": kind, "seg": len(self.segments) - 1, "start": start, "end": end if end is not None else start, **fields}
        self.events.append(event)
        return event

    def feed(self, row: dict) -> None:
        kind = row["type"]
        if kind == "cost-state":  # written as Claude Code exits
            self.closed = True
            total = row.get("totalCostUSD")
            if isinstance(total, (int, float)):
                self.base_cost = self.cost = max(self.cost, float(total))
                if self.segments:
                    self.segments[-1]["cost_end"] = self.cost
            return
        at = parse_time(row.get("timestamp"))
        if at is None:
            self.skipped += 1
            return
        if kind == "api-request":
            self.request_at = at
            return
        if kind == "attachment":
            self.attachment(row["attachment"], at)
        elif kind == "user":
            self.user(row, at)
        else:
            self.assistant(row, at)
        if self.segments and not self.closed:
            self.last_time = at
            self.segments[-1]["end"] = max(self.segments[-1]["end"], at)

    def attachment(self, att: dict, at: float) -> None:
        kind = att["type"]
        if kind == "prompt_snapshot":
            parts = att.get("systemPrompt")
            if isinstance(parts, list) and self.prompt_sha is None:
                text = "\n\n".join(p for p in parts if isinstance(p, str))
                self.prompt_sha = hashlib.sha256(text.encode()).hexdigest()[:12]
                self.prompts[self.prompt_sha] = text
        elif kind == "budget_usd":
            used = att.get("used")
            if isinstance(used, (int, float)):
                # `used` starts again at 0 in each segment; the transcript's own total carries the rest.
                self.cost = max(self.cost, self.base_cost + float(used))
                if self.events:
                    self.events[-1]["cost"] = self.cost
        elif kind == "hook_deferred_tool":
            call_id = att.get("toolUseID")
            self.closed = True
            if isinstance(call_id, str):
                self.deferred.add(call_id)
                if call_id in self.calls:
                    self.calls[call_id].update(status="paused", why="the run paused for a person", end=at)
        elif kind == "silent_turn_reminder" and self.segments:
            self.add("reminder", at, text=str(att.get("text", "")))

    def user(self, row: dict, at: float) -> None:
        content = (row.get("message") or {}).get("content")
        blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
        for block in blocks if isinstance(blocks, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text":
                self.segments.append({"start": at, "end": at, "cost_start": self.cost, "cost_end": self.cost})
                self.last_time = at
                self.request_at = None
                self.closed = False
                self.add("prompt", at, text=str(block.get("text", "")))
            elif block.get("type") == "tool_result":
                self.result(block, row.get("toolDenialKind"), at)

    def result(self, block: dict, denial: object, at: float) -> None:
        call = self.calls.get(str(block.get("tool_use_id")))
        if call is None:
            self.skipped += 1
            return
        text = result_text(block.get("content"))
        deferred = str(block.get("tool_use_id")) in self.deferred
        call["status"], call["why"] = outcome_of(call["name"], text, bool(block.get("is_error")), denial, deferred)
        if not self.closed:
            call["end"] = max(call["start"], at)
        body = embedded_json(text)
        record = body.get("record") if body else None
        code = body.get("exit_code") if body else None
        # "<tool> refused" is the app's own refusal: it started no helper.
        if call["name"] in BEHIND and isinstance(code, int) and not text.startswith(f"{call['name']} failed: {call['name']} refused"):
            call["ran"] = {"exit": code, "record": record if isinstance(record, dict) else {}}
        if call["name"] == "observe" and isinstance(record, dict):
            rows = compact_candidates(record.get("candidates"))
            call["rows"] = rows
            call["image"] = self.images.add(self.run_dir, record.get("screenshot"))
            record = {k: v for k, v in record.items() if k != "candidates"}
            call["result"] = clip(json.dumps({**body, "record": record}, indent=1, ensure_ascii=False))
            self.last_screen = call["i"]
        elif body is not None and text.lstrip().startswith("{"):
            said = helper_stdout(body)
            call["result"] = clip(json.dumps({**body, "stdout": said} if said else body, indent=1, ensure_ascii=False))
        else:
            call["result"] = clip(text)

    def assistant(self, row: dict, at: float) -> None:
        message = row.get("message") or {}
        blocks = [b for b in message.get("content") or [] if isinstance(b, dict)]
        if not self.segments:
            self.skipped += 1
            return
        if message.get("model") == SYNTHETIC:
            # Claude Code's own line, not the model's: an API error, or a filler reply.
            if row.get("error"):
                self.add("error", at, text=result_text(blocks), code=str(row["error"]))
            return
        turn = self.turn(message, at)
        turn["end"] = at
        if isinstance(row.get("thinkingDurationMs"), (int, float)):
            turn["thinking_ms"] = turn.get("thinking_ms", 0) + row["thinkingDurationMs"]
        for block in blocks:
            if block.get("type") == "thinking" and str(block.get("thinking") or "").strip():
                turn["thinking"] = f"{turn.get('thinking', '')}\n\n{block['thinking']}".strip()
            elif block.get("type") == "text" and str(block.get("text", "")).strip():
                turn["text"] = f"{turn['text']}\n\n{block['text']}".strip()
            elif block.get("type") == "tool_use":
                self.call(block, at)

    def turn(self, message: dict, at: float) -> dict:
        """The model request this block belongs to. Its blocks repeat one usage record, so it is read once."""
        key = str(message.get("id"))
        if key in self.turns:
            return self.turns[key]
        start = self.request_at if self.request_at is not None else self.last_time
        usage = message.get("usage") if isinstance(message.get("usage"), dict) else {}
        turn = self.add("model", min(start if start is not None else at, at), at, text="", model=str(message.get("model", "")), tokens={
            "in": usage.get("input_tokens") or 0,
            "cache_write": usage.get("cache_creation_input_tokens") or 0,
            "cache_read": usage.get("cache_read_input_tokens") or 0,
            "out": usage.get("output_tokens") or 0,
        })
        self.turns[key] = turn
        self.request_at = None
        return turn

    def call(self, block: dict, at: float) -> None:
        name = str(block.get("name", "")).removeprefix(TOOL_PREFIX)
        given = block.get("input") if isinstance(block.get("input"), dict) else {}
        event = self.add("tool", at, name=name, input=given, status="cut", why=NO_RESULT, result="")
        if name in ("act", "ask") and self.last_screen is not None:
            event["screen"] = self.last_screen
            rows = {r[0]: r for r in self.events[self.last_screen].get("rows", [])}
            target = rows.get(str(given.get("candidate_id")))
            if target is not None:
                event["target"] = target[0]
                event["label"] = target[2] or target[3] or target[1]
        self.calls[str(block.get("id"))] = event

    def feed_events(self, rows: list[dict]) -> None:
        """A run read from its events file alone (AC-CA10.1): a page segment per stage segment, a model turn per part and
        turn, a tool call per call row, and the stage, pause and resume rows. Results and tokens aren't in the file (DR-CA4)."""
        results = {str(r.get("call_id")): r for r in rows if r["type"] == "tool_result"}
        turns = model_turns(rows)
        for row in rows:
            at, kind = parse_time(row["at"]), row["type"]
            if kind == "stage_started":
                self.segments.append({"start": at, "end": at, "cost_start": self.cost, "cost_end": self.cost})
                self.closed = False
            elif not self.segments:  # the run card: what the run is, not something it did
                continue
            seg = self.segments[-1]
            seg["end"] = max(seg["end"], at)
            self.last_time = at
            if kind == "stage_ended":
                usage = row.get("usage") if isinstance(row.get("usage"), dict) else {}
                self.cost += float(usage["usd"]) if isinstance(usage.get("usd"), (int, float)) else 0.0
                seg["cost_end"] = self.cost
                self.closed = True
            if kind in MODEL_ROWS:
                turn = turns[model_key(row)]
                if not turn.get("shown"):
                    turn["shown"] = True
                    self.add("model", turn["at"], turn["end"], **turn["fields"])
            elif (made := row_event(row, results)) is not None:
                self.add(made[0], at, **made[1], **({"cost": self.cost} if kind == "stage_ended" else {}))

    def join_events(self, rows: list[dict]) -> int:
        """A run with both sources (DR-CA4, plan §3.5): a model turn is joined by its stage segment, part and turn, a tool
        call by its call id, and then by `pair_lone_calls`. The events file gives a turn's words and a call's input; the
        transcript gives results, tokens and costs. A row with no partner is shown from its own source and counted; the
        count is returned."""
        results = {str(r.get("call_id")): r for r in rows if r["type"] == "tool_result"}
        started: dict[int, float] = {}
        parts: dict[int, list] = {}
        for r in rows:
            if r["type"] == "stage_started":
                started.setdefault(r["segment"], parse_time(r["at"]))
            if "part" in r and r.get("part") not in parts.setdefault(r["segment"], []):
                parts[r["segment"]].append(r.get("part"))
        # A transcript segment belongs to the stage segment that started last before its prompt. A stage segment can
        # hold two queries (a read, then the author), each a transcript segment of its own: they take its parts in order.
        where: list[tuple] = []
        taken: dict[int, int] = {}
        for n, seg in enumerate(self.segments):
            stage = max((s for s, t in started.items() if t <= seg["start"]), default=None)
            j = taken[stage] = taken.get(stage, -1) + 1
            where.append((stage, parts[stage][j]) if stage in parts and j < len(parts[stage]) else ("transcript", n))
        # The adapter numbers a segment's turns 1, 2, ... by assistant message id, as RunBuilder.turn counts them.
        mine: dict[tuple, dict] = {}
        counted: dict[int, int] = {}
        for turn in self.turns.values():
            counted[turn["seg"]] = counted.get(turn["seg"], 0) + 1
            mine[(*where[turn["seg"]], counted[turn["seg"]])] = turn
        unmatched = 0
        for key, theirs in model_turns(rows).items():
            turn = mine.pop(key, None)
            if turn is None:
                unmatched += 1
                self.insert(theirs["at"], "model", **theirs["fields"])
                continue
            turn["text"] = theirs["fields"]["text"]
            turn.pop("thinking", None)
            turn.update({k: v for k, v in theirs["fields"].items() if k in ("thinking", "stop_reason")})
        for turn in mine.values():  # a transcript turn with words that the events file has no row for
            if turn["text"] or turn.get("thinking"):
                unmatched += 1
                turn["only"] = "transcript"
        paired = self.pair_lone_calls(rows, where)
        joined: set[str] = set()
        for r in rows:
            call_id = str(r.get("call_id"))
            if r["type"] == "tool_call":
                call_id = paired.get(call_id, call_id)
            if r["type"] in ("tool_call", "tool_refused") and call_id in self.calls:
                joined.add(call_id)
                if r["type"] == "tool_call" and isinstance(r.get("input"), dict):
                    self.calls[call_id]["input"] = r["input"]
            elif r["type"] not in MODEL_ROWS and (made := row_event(r, results)) is not None:
                unmatched += made[0] == "tool"
                self.insert(parse_time(r["at"]), made[0], **made[1])
        for call_id, call in self.calls.items():
            if call_id not in joined:
                unmatched += 1
                call["only"] = "transcript"
        return unmatched

    def pair_lone_calls(self, rows: list[dict], where: list[tuple]) -> dict[str, str]:
        """The second pass (spec ldatm-author-lean-loop, AC-LL10.1; plan §3.7), for a call the two sources hold under two
        ids: the SDK's in the transcript, the adapter's own in the events file. A `tool_call` row and a transcript call
        that have no partner by id are one call when they are in the same stage segment and part, have the same name
        once `mcp__ldatm__` is taken off, and the same input once the transcript's is redacted as the events file's is.
        Each row takes the first transcript call still free, so pairs are made in order. Gives the transcript's call id
        for each row's. A `tool_refused` row holds no input to compare, so it is never paired."""
        theirs = {str(r.get("call_id")) for r in rows if r["type"] in ("tool_call", "tool_refused")}
        free: dict[tuple, list[tuple[str, dict]]] = {}
        for call_id, call in self.calls.items():
            if call_id not in theirs:
                free.setdefault((*where[call["seg"]], call["name"]), []).append((call_id, as_recorded(call["name"], call["input"])))
        paired: dict[str, str] = {}
        for r in rows:
            call_id = str(r.get("call_id"))
            if r["type"] != "tool_call" or call_id in self.calls or call_id in paired:
                continue
            name = str(r.get("name", "")).removeprefix(TOOL_PREFIX)
            given = r.get("input") if isinstance(r.get("input"), dict) else {}
            waiting = free.get((r["segment"], r.get("part"), name), [])
            partner = next((n for n, (_, recorded) in enumerate(waiting) if recorded == given), None)
            if partner is not None:
                paired[call_id] = waiting.pop(partner)[0]
        return paired

    def insert(self, at: float, kind: str, end: float | None = None, **fields: object) -> dict:
        """An event from the events file, put in the transcript segment and the place its time gives. One from before the
        segment's prompt, such as its stage's start row, opens the segment."""
        seg = max((n for n, s in enumerate(self.segments) if s["start"] <= at), default=0)
        first = at < self.segments[seg]["start"]
        at = min(max(at, self.segments[seg]["start"]), self.segments[seg]["end"])
        end = min(max(at, end if end is not None else at), self.segments[seg]["end"])
        event = {"i": len(self.events) + 1_000_000, "kind": kind, "seg": seg, "start": at, "end": end, **fields}
        opening = next((k for k, e in enumerate(self.events) if e["seg"] >= seg), len(self.events))
        spot = opening if first else max((k + 1 for k, e in enumerate(self.events) if e["seg"] == seg and e["start"] <= at), default=opening)
        self.events.insert(spot, event)
        return event

    def working_on(self) -> dict:
        """What a running run is doing: {name, since}. Calls that wait for their result read as running, not cut off."""
        waiting = [e for e in self.events if e["kind"] == "tool" and e["seg"] == len(self.segments) - 1 and e["why"] in (NO_RESULT, NO_RESULT_ROW)]
        for event in waiting:
            event.update(status="running", why="")
        if waiting:
            return {"name": waiting[-1]["name"], "since": waiting[-1]["start"]}
        return {"name": "model", "since": self.request_at or self.last_time}

    def finish(self) -> dict:
        """Times become seconds of the run: `t` runs through the segments with the pauses taken out."""
        offset = 0.0
        for seg in self.segments:
            seg["t"] = offset
            seg["seconds"] = seg["end"] - seg["start"]
            offset += seg["seconds"]
        cost = 0.0
        for event in self.events:
            seg = self.segments[event["seg"]]
            event["at"] = event["start"]
            event["t"] = round(seg["t"] + event["start"] - seg["start"], 2)
            event["d"] = round(max(0.0, event["end"] - event["start"]), 2)
            cost = max(cost, event.get("cost", cost), seg["cost_start"])
            event["cost"] = round(cost, 4)
        self.add_helpers()
        for event in self.events:
            for key in ("start", "end", "ran"):
                event.pop(key, None)
        for before, seg in zip([None, *self.segments], self.segments):
            seg["pause"] = round(seg["start"] - before["end"], 1) if before else 0
        return {"segments": [{k: round(v, 3) for k, v in s.items()} for s in self.segments], "events": self.events, "active_s": round(offset, 1)}


    def add_helpers(self) -> None:
        """Put each Python helper process after the tool call that started it, or at the edge of a segment."""
        tools = [e for e in self.events if e["kind"] == "tool"]
        traced = [(parse_time(line.get("started_at")), line) for line in read_lines(self.run_dir / TRACE)]
        traced = sorted(((at, line) for at, line in traced if at is not None), key=lambda pair: pair[0])
        self.traced = bool(traced)
        since = traced[0][0] if traced else float("inf")
        under: dict[int, list[dict]] = {}
        edge: dict[tuple[int, str], list[dict]] = {}

        def place(helper: dict, parent: dict | None) -> None:
            if parent is not None:
                seg = self.segments[parent["seg"]]
                helper.update(seg=parent["seg"], parent=parent["i"], cost=parent["cost"], t=round(seg["t"] + helper["at"] - seg["start"], 2))
                under.setdefault(parent["i"], []).append(helper)
                return
            later = [n for n, s in enumerate(self.segments) if s["start"] >= helper["at"]]
            earlier = [n for n, s in enumerate(self.segments) if s["start"] < helper["at"]]
            side = "after" if not later or (earlier and helper["name"] in AFTER_SEGMENT) else "before"
            n = earlier[-1] if side == "after" else later[0]
            seg = self.segments[n]
            helper.update(seg=n, side=side, t=round(seg["t"] + (seg["seconds"] if side == "after" else 0), 2), cost=round(seg["cost_end" if side == "after" else "cost_start"], 4))
            edge.setdefault((n, side), []).append(helper)

        for at, line in traced:
            command, code = str(line.get("command", "")), line.get("exit_code")
            seconds = line.get("duration_s") if isinstance(line.get("duration_s"), (int, float)) else 0
            # A call cut off has no end in the transcript, so any later helper of its kind can be its own.
            fits = [e for e in tools if BEHIND.get(e["name"], ("", ""))[1] == command and e["start"] - 0.5 <= at
                    and (at <= e["end"] + 0.5 or e["status"] == "cut") and (command == "ask-status" or e["i"] not in under)]
            parent = fits[-1] if fits else None
            error = str(line.get("error") or "")
            if parent is not None and error and parent.get("why", "").endswith(" and gave no reason"):
                parent["why"] = f"{parent['why'].removesuffix(' and gave no reason')}: {error}"
            record = parent.get("ran", {}).get("record", {}) if parent is not None else {}
            place({"kind": "helper", "name": command, "script": str(line.get("script", "")), "args": [str(a) for a in line.get("args") or []],
                   "exit": code if isinstance(code, int) else None, "why": error, "from": "trace", "at": at, "d": round(seconds, 2),
                   "out": line.get("stdout_bytes"), "err": line.get("stderr_bytes"), "inner": {k: record[k] for k in INNER if k in record}}, parent)
        for tool in tools:
            if "ran" not in tool or tool["i"] in under or tool["start"] >= since:
                continue
            script, command = BEHIND[tool["name"]]
            record = tool["ran"]["record"]
            at, seconds = parse_time(record.get("started_at")), record.get("duration_s")
            timed = at is not None and isinstance(seconds, (int, float))
            place({"kind": "helper", "name": command, "script": script, "exit": tool["ran"]["exit"], "why": "", "from": "record" if timed else "result",
                   "at": at if timed else tool["start"], "d": round(seconds, 2) if timed else tool["d"], "inner": {k: record[k] for k in INNER if k in record}}, tool)
        for line in read_lines(self.run_dir / "author-steps.jsonl"):
            command, key = {"ask": ("ask-open", "opened_at"), "resume": ("resume", "resumed_at")}.get(str(line.get("phase")), ("", ""))
            at = parse_time(line.get(key))
            if command and at is not None and at < since:
                place({"kind": "helper", "name": command, "script": HELPER, "exit": None, "why": "", "from": "steps", "at": at, "d": 0, "inner": {}}, None)

        merged: list[dict] = []
        for n in range(len(self.segments)):
            merged += edge.get((n, "before"), [])
            for event in (e for e in self.events if e["seg"] == n):
                merged += [event, *under.get(event["i"], [])]
            merged += edge.get((n, "after"), [])
        moved = {event["i"]: n for n, event in enumerate(merged) if event["kind"] != "helper"}
        for n, event in enumerate(merged):
            event["i"] = n
            for key in ("screen", "parent"):
                if key in event:
                    event[key] = moved[event[key]]
        self.events = merged


class Images:
    """Screenshots, shrunk to JPEG data URIs with `sips`. Off when `sips` is missing or --no-images is set."""

    def __init__(self, on: bool):
        self.on = on and pathlib.Path("/usr/bin/sips").exists()
        self.failed = 0
        self.made: dict[tuple, str] = {}

    def add(self, run_dir: pathlib.Path, name: object) -> str | None:
        if not self.on or not isinstance(name, str):
            return None
        source = (run_dir / name).resolve()
        # The name comes from a tool result: only a .png inside this run's own folder is read.
        if source.suffix != ".png" or run_dir.resolve() not in source.parents or not source.is_file():
            self.failed += 1
            return None
        key = (str(source), source.stat().st_mtime_ns)
        if key in self.made:
            return self.made[key]
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "screen.jpg"
            done = subprocess.run(
                ["/usr/bin/sips", "-s", "format", "jpeg", "-s", "formatOptions", "55", "--resampleWidth", str(IMAGE_WIDTH), str(source), "--out", str(out)],
                capture_output=True, check=False,
            )
            if done.returncode != 0 or not out.is_file():
                self.failed += 1
                return None
            self.made[key] = "data:image/jpeg;base64," + base64.b64encode(out.read_bytes()).decode()
            return self.made[key]


def files_of(run_dir: pathlib.Path, transcript: pathlib.Path | None) -> list[pathlib.Path]:
    """The files a run's part of the page is read from."""
    return [p for p in (transcript, *(run_dir / n for n in ("agent-session.json", "author-meta.json", TRACE, "author-steps.jsonl", EVENTS))) if p]


def quiet_for(paths: list[pathlib.Path]) -> float:
    """Seconds since one of the files last changed."""
    return time.time() - max((p.stat().st_mtime for p in paths if p.is_file()), default=0)


def build_run(run_dir: pathlib.Path, config_dirs: list[pathlib.Path], images: Images, prompts: dict[str, str]) -> dict:
    session = read_json(run_dir / "agent-session.json")
    meta = read_json(run_dir / "author-meta.json")
    transcript = transcript_of(run_dir, config_dirs)
    session_id = str(session.get("session_id", "")) or (transcript.stem if transcript else "")
    run = {
        "id": run_dir.name,
        "session_id": session_id,
        "model": str(session.get("model_id", "")),
        "fixture": "fixture_acts" in session,
        "ended_by": str(session.get("ended_by", "")),
        "status": str(meta.get("status") or "no author-meta.json"),
        "failure": str(meta.get("failure_reason") or ""),
        "recorded": {"turns": session.get("turn_count"), "usd": session.get("spend_usd"), "missing": session.get("spend_missing") is True},
        "segments": [], "events": [], "active_s": 0, "note": "", "live": None,
    }
    if transcript is None and (run_dir / EVENTS).is_file():
        return events_run(run, run_dir, images, prompts)
    if transcript is None:
        run["note"] = "No single transcript was found for this session, so there is no timeline."
        return run
    rows, bad = read_rows(transcript)
    builder = RunBuilder(run_dir, images, prompts)
    for row in rows:
        builder.feed(row)
    # AC-CA10.3: a run whose events file has no model rows (every run before track A) keeps today's page.
    events, skipped = read_events(run_dir / EVENTS) if (run_dir / EVENTS).is_file() else ([], {})
    joined = builder.segments and any(r["type"] in MODEL_ROWS for r in events)
    unmatched = builder.join_events(events) if joined else 0
    # A segment is open from its prompt until Claude Code writes its last cost line.
    if builder.segments and not builder.closed and quiet_for(files_of(run_dir, transcript)) < QUIET_S:
        # What the files say about the ending belongs to an earlier segment.
        run.update(live=builder.working_on(), status="running", failure="", ended_by="", recorded={"turns": None, "usd": None, "missing": False})
    run.update(builder.finish())
    run["model"] = run["model"] or next((t["model"] for t in builder.turns.values()), "")
    run["usd"] = round(builder.cost, 4)
    run["turns"] = len(builder.turns)
    run["traced"] = builder.traced
    run["prompt"] = builder.prompt_sha
    run["tokens"] = {k: sum(t["tokens"][k] for t in builder.turns.values()) for k in ("in", "cache_write", "cache_read", "out")}
    if bad or builder.skipped:
        run["note"] = f"Transcript lines that could not be read, so are not shown: {bad + builder.skipped}."
    if joined:
        run["unmatched"] = unmatched
        shown = f"Model turns and tool calls in only one of the two sources, so shown from the one that has it: {unmatched}." if unmatched else ""
        run["note"] = " ".join(n for n in (run["note"], shown, skipped_note(skipped)) if n)
    return run


def events_run(run: dict, run_dir: pathlib.Path, images: Images, prompts: dict[str, str]) -> dict:
    """A run with an events file and no transcript (AC-CA10.1, AC-CA10.4)."""
    rows, skipped = read_events(run_dir / EVENTS)
    builder = RunBuilder(run_dir, images, prompts)
    builder.feed_events(rows)
    if builder.segments and not builder.closed and quiet_for(files_of(run_dir, None)) < QUIET_S:
        run.update(live=builder.working_on(), status="running", failure="", ended_by="", recorded={"turns": None, "usd": None, "missing": False})
    run.update(builder.finish())
    card = next((r for r in rows if r["type"] == "run_card"), {})
    run["model"] = run["model"] or str(card.get("model_requested", ""))
    run["usd"] = round(builder.cost, 4)
    run["turns"] = sum(1 for e in run["events"] if e["kind"] == "model")
    run["traced"] = builder.traced
    run["prompt"] = None
    run["tokens"] = None
    run["note"] = " ".join(n for n in (NOT_IN_EVENTS, skipped_note(skipped)) if n)
    return run


def build_runs(run_dirs: list[pathlib.Path], config_dirs: list[pathlib.Path], images: Images, prompts: dict[str, str]) -> list[dict]:
    """Several runs at once: most of the time goes on shrinking screenshots, which runs in other processes."""
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        return list(pool.map(lambda d: build_run(d, config_dirs, images, prompts), run_dirs))


def pick_run(ids: list[str], words: str) -> str | None:
    """The newest run whose id holds every word. `ids` is newest first; with no words, the newest run."""
    wanted = words.lower().split()
    return next((run_id for run_id in ids if all(word in run_id.lower() for word in wanted)), None)


def page(data: dict) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count(MARKER) != 1:
        raise SystemExit(f"{TEMPLATE.name} needs exactly one {MARKER}")
    # "<" is escaped so that text from a run can't close the script block.
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace(MARKER, f'<script type="application/json" id="data">{text}</script>')


class Live:
    """The page's data, kept current. A run is read again only when one of its files changed."""

    def __init__(self, root: pathlib.Path, config_dirs: list[pathlib.Path], images: Images):
        self.root, self.config_dirs, self.images = root, config_dirs, images
        self.lock = threading.Lock()
        self.start_over()

    def start_over(self) -> None:
        self.token, self.version = secrets.token_hex(8), 0
        self.runs: dict[str, dict] = {}
        self.prompts: dict[str, str] = {}
        self.stamps: dict[str, tuple] = {}
        self.transcripts: dict[str, pathlib.Path] = {}
        self.changed: dict[str, int] = {}

    def refresh(self) -> None:
        found = {d.name: d for d in find_runs(self.root, self.config_dirs)}
        if set(self.runs) - set(found):  # a run folder was removed: an open page has to load again
            self.start_over()
        stamps = {}
        for name, run_dir in found.items():
            # A run keeps its transcript, so it is looked up once.
            if name not in self.transcripts and (path := transcript_of(run_dir, self.config_dirs)):
                self.transcripts[name] = path
            files = files_of(run_dir, self.transcripts.get(name))
            stamps[name] = (*((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in files if p.is_file()), quiet_for(files) < QUIET_S)
        stale = [name for name in found if self.stamps.get(name) != stamps[name]]
        for name, run in zip(stale, build_runs([found[name] for name in stale], self.config_dirs, self.images, self.prompts)):
            self.stamps[name] = stamps[name]
            if run != self.runs.get(name):
                self.version += 1
                self.runs[name], self.changed[name] = run, self.version

    def since(self) -> str:
        return f"{self.token}:{self.version}"

    def page(self) -> str:
        with self.lock:
            self.refresh()
            runs = [self.runs[name] for name in sorted(self.runs, reverse=True)]
            return page({"built_at": time.time(), "runs": runs, "prompts": self.prompts, "live": self.since()})

    def changes(self, since: str) -> dict:
        """The runs that changed after `since`, or {"reload": true} when that page is from another start of the server."""
        with self.lock:
            self.refresh()
            token, _, version = since.partition(":")
            if token != self.token or not version.isdigit():
                return {"reload": True}
            runs = [self.runs[name] for name, changed in self.changed.items() if changed > int(version)]
            used = {r.get("prompt") for r in runs}
            return {"since": self.since(), "runs": runs, "prompts": {k: v for k, v in self.prompts.items() if k in used}}


def make_server(live: Live, folder: pathlib.Path, port: int) -> http.server.ThreadingHTTPServer:
    """Serves the live page, its changes and the other saved pages in the viewer folder. This Mac only."""

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            path, _, query = self.path.partition("?")
            # The page holds screens and prompts. A web page can point its own name at 127.0.0.1, so the name is checked.
            if self.headers.get("Host", "").rsplit(":", 1)[0] not in ("localhost", "127.0.0.1"):
                self.send_error(403)
            elif path in ("/", "/author-runs.html"):
                self.reply("text/html", live.page())
            elif path == "/changes":
                self.reply("application/json", json.dumps(live.changes(urllib.parse.parse_qs(query).get("since", [""])[0]), ensure_ascii=False))
            elif re.fullmatch(r"/[A-Za-z0-9_-]+\.html", path) and (folder / path[1:]).is_file():
                self.reply("text/html", (folder / path[1:]).read_text(encoding="utf-8"))
            else:
                self.send_error(404)

        def reply(self, kind: str, text: str) -> None:
            body = text.encode()
            self.send_response(200)
            for key, value in (("Content-Type", f"{kind}; charset=utf-8"), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                               ("X-Content-Type-Options", "nosniff"), ("Cross-Origin-Resource-Policy", "same-origin")):
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            pass

    return http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)


def write_private(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".author-runs-")  # mkstemp makes the file 0600
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(tmp, path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the local page of Author app runs")
    ap.add_argument("--subjects-root", required=True, type=pathlib.Path)
    ap.add_argument("--config-dir", action="append", type=pathlib.Path, help="a Claude config folder that holds projects/ (repeatable)")
    ap.add_argument("--out", type=pathlib.Path)
    ap.add_argument("--run", default="", help="words from a run id: print the address that opens the newest match (default: the newest run)")
    ap.add_argument("--no-images", action="store_true", help="leave the screenshots out")
    ap.add_argument("--serve", action="store_true", help="serve the page on this Mac and keep it current, instead of writing it")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT") or 54712), help="port for --serve (default: PORT, then 54712)")
    args = ap.parse_args(argv)
    root = args.subjects_root.expanduser().resolve()
    config_dirs = [d.expanduser() for d in args.config_dir or [root / "runner" / "claude-config", pathlib.Path.home() / ".claude"]]
    images, prompts = Images(not args.no_images), {}
    if args.serve:
        live = Live(root, config_dirs, images)
        server = make_server(live, root / "viewer", args.port)
        threading.Thread(target=live.page, daemon=True).start()  # the first read takes seconds: start it before the page asks
        print(json.dumps({"serving": f"http://localhost:{server.server_address[1]}/author-runs.html"}), flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    run_dirs = find_runs(root, config_dirs)
    if not run_dirs:
        print(f"no Author app run under {root / 'runs'}", file=sys.stderr)
        return 2
    runs = build_runs(run_dirs, config_dirs, images, prompts)
    out = (args.out or root / "viewer" / "author-runs.html").expanduser()
    built_at = dt.datetime.now(dt.timezone.utc).timestamp()
    write_private(out, page({"built_at": built_at, "runs": runs, "prompts": prompts}))
    run_id = pick_run([r["id"] for r in runs], args.run)
    print(json.dumps({
        "out": str(out), "run": run_id, "page": f"{out.name}?built={int(built_at)}" + (f"#run={run_id}" if run_id else ""), "runs": len(runs), "without_transcript": sum(1 for r in runs if not r["events"]), "unmatched": sum(r.get("unmatched", 0) for r in runs),
        "events": sum(len(r["events"]) for r in runs), "screenshots_failed": images.failed, "kb": out.stat().st_size // 1024,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
