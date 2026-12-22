#!/usr/bin/env python3
"""Tests for build_viewer.py. Stdlib only, no real run is read: python3 -B test_build_viewer.py"""
from __future__ import annotations

import contextlib
import http.client
import io
import json
import os
import pathlib
import random
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_viewer as bv

SID = "11111111-2222-3333-4444-555555555555"
USAGE = {"input_tokens": 2, "cache_creation_input_tokens": 10, "cache_read_input_tokens": 100, "output_tokens": 7}


def at(seconds: int) -> str:
    return f"2026-12-13T14:{seconds // 60:02d}:{seconds % 60:02d}.000Z"


def user_text(s: int, text: str) -> dict:
    return {"type": "user", "uuid": f"u{s}", "timestamp": at(s), "message": {"content": [{"type": "text", "text": text}]}}


def use(s: int, msg: str, call: str, name: str, given: dict) -> dict:
    return {"type": "assistant", "uuid": f"a{s}{call}", "timestamp": at(s), "message": {"id": msg, "model": "m", "usage": USAGE, "content": [{"type": "tool_use", "id": call, "name": f"mcp__ldatm__{name}", "input": given}]}}


def result(s: int, call: str, text: str, error: bool = False, **more: object) -> dict:
    return {"type": "user", "uuid": f"r{s}{call}", "timestamp": at(s), "message": {"content": [{"type": "tool_result", "tool_use_id": call, "is_error": error, "content": [{"type": "text", "text": text}]}]}, **more}


def attach(s: int, **attachment: object) -> dict:
    return {"type": "attachment", "uuid": f"t{s}{attachment['type']}", "timestamp": at(s), "attachment": attachment}


OBSERVE = json.dumps({"exit_code": 0, "stdout": "", "record": {"phase": "observe", "screenshot": "../../outside.png", "candidates": [
    {"candidate_id": "c1", "type": "XCUIElementTypeButton", "text": "</script><b>Continue", "visible": True, "bounds": {"x": 1, "y": 2, "width": 30, "height": 40}, "strongest_unique": "id"}]}})
ROWS = [
    attach(0, type="session_context", context={"userEmail": "person@example.com"}),
    user_text(0, "Author the test"),
    {"type": "api-request", "timestamp": at(1)},
    use(3, "m1", "t1", "observe", {"step_index": 0}),
    result(5, "t1", OBSERVE),
    attach(5, type="budget_usd", used=0.25),
    use(8, "m2", "t2", "act", {"step_index": 0, "candidate_id": "c1", "rung": "id", "gesture": "tap"}),
    result(9, "t2", 'act failed: the helper exited 2. {"exit_code":2,"stdout":"{\\"refused\\": \\"stale_observe\\"}\\n","record":null} Try again.', True),
    use(10, "m3", "t3", "ask", {"step_index": 0}),
    attach(10, type="hook_deferred_tool", toolUseID="t3"),
    {"type": "cost-state", "totalCostUSD": 0.5},
    result(600, "t3", "[Tool call interrupted: the session ended", True),
    {"type": "assistant", "uuid": "filler", "timestamp": at(600), "message": {"id": "y", "model": "<synthetic>", "content": [{"type": "text", "text": "No response requested."}]}},
    user_text(600, "A person has answered"),
    use(604, "m4", "t4", "finalize", {}),
    result(605, "t4", "The tool call was interrupted before a result", True, toolDenialKind="interrupted"),
    attach(605, type="budget_usd", used=0.1),
    {"type": "assistant", "uuid": "err", "timestamp": at(606), "error": "billing_error", "message": {"id": "x", "model": "<synthetic>", "content": [{"type": "text", "text": "Credit balance is too low"}]}},
]


class Viewer(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.run_dir = self.root / "runs" / "run-1"
        self.run_dir.mkdir(parents=True)
        (self.run_dir / "agent-session.json").write_text(json.dumps({"session_id": SID, "model_id": "m", "turn_count": 4, "spend_usd": 0}))
        self.config = self.root / "config"
        (self.config / "projects" / "p").mkdir(parents=True)
        self.transcript = self.config / "projects" / "p" / f"{SID}.jsonl"
        self.transcript.write_text("\n".join(json.dumps(r) for r in [*ROWS, ROWS[3]]) + "\nnot json\n")

    def build(self) -> dict:
        return bv.build_run(self.run_dir, [self.config], bv.Images(True), {})

    def test_a_pause_is_not_active_time(self) -> None:
        run = self.build()
        self.assertEqual([s["seconds"] for s in run["segments"]], [10, 6])
        self.assertEqual(run["segments"][1]["pause"], 590)
        self.assertEqual(run["active_s"], 16)

    def test_cost_carries_across_segments(self) -> None:
        run = self.build()
        self.assertAlmostEqual(run["usd"], 0.6)
        costs = [e["cost"] for e in run["events"]]
        self.assertEqual(costs, sorted(costs))

    def test_each_call_gets_its_outcome(self) -> None:
        calls = {e["name"]: e for e in self.build()["events"] if e["kind"] == "tool"}
        self.assertEqual({n: c["status"] for n, c in calls.items()}, {"observe": "ok", "act": "refused", "ask": "paused", "finalize": "cut"})
        self.assertEqual(calls["act"]["why"], "stale_observe")
        self.assertEqual(calls["act"]["target"], "c1")
        self.assertEqual(calls["ask"]["d"], 0)

    def test_a_refusal_reads_as_one_plain_reason(self) -> None:
        def why(text: str) -> str:
            return bv.outcome_of("act", text, True, None, False)[1]
        self.assertEqual(why('act failed: the helper exited 2. {"exit_code":2,"stdout":"","record":null} Try again.'), "the helper exited 2 and gave no reason")
        self.assertEqual(why("act failed: act refused: text_env needs an observe first."), "text_env needs an observe first")

    def test_model_turns_are_counted_once_and_start_at_the_request(self) -> None:
        run = self.build()
        self.assertEqual(run["turns"], 4)
        self.assertEqual(run["tokens"]["out"], 28)
        first = next(e for e in run["events"] if e["kind"] == "model")
        self.assertEqual((first["t"], first["d"]), (1, 2))

    def trace(self, *calls: tuple) -> None:
        lines = [{"started_at": at(s), "duration_s": d, "script": "author_observe_act.py", "command": c, "args": ["--run-dir", "<run>"], "exit_code": code, "stdout_bytes": 2, "stderr_bytes": 0, **more} for s, d, c, code, more in calls]
        (self.run_dir / "helper-calls.jsonl").write_text("\n".join(json.dumps(v) for v in lines) + "\ncut off {")

    def helpers(self, run: dict) -> list[tuple]:
        return [(h["name"], run["events"][h["parent"]]["name"] if "parent" in h else h["side"], h["seg"], h["from"]) for h in run["events"] if h["kind"] == "helper"]

    def test_each_logged_helper_sits_under_the_call_that_started_it(self) -> None:
        self.trace((0, 0.1, "start-record", 0, {}), (3, 1.5, "observe", 0, {}), (8, 0.5, "act", 2, {"error": "argument --rung: invalid choice"}), (10, 0, "ask-status", 0, {}),
                   (12, 2, "ask-open", 0, {}), (595, 3, "resume", 0, {}), (604, 1, "finalize", None, {"error": "stopped: the run ended"}))
        run = self.build()
        self.assertEqual(self.helpers(run), [("start-record", "before", 0, "trace"), ("observe", "observe", 0, "trace"), ("act", "act", 0, "trace"), ("ask-status", "ask", 0, "trace"),
                                             ("ask-open", "after", 0, "trace"), ("resume", "before", 1, "trace"), ("finalize", "finalize", 1, "trace")])
        self.assertEqual([e["i"] for e in run["events"]], list(range(len(run["events"]))))
        act = next(e for e in run["events"] if e["kind"] == "tool" and e["name"] == "act")
        self.assertEqual(run["events"][act["screen"]]["name"], "observe")
        self.assertEqual(run["active_s"], 16, "a helper between segments is not active time")
        self.assertTrue(run["traced"])

    def test_an_older_run_shows_only_helpers_that_left_a_result(self) -> None:
        (self.run_dir / "author-steps.jsonl").write_text(json.dumps({"phase": "ask", "opened_at": at(12)}) + "\n" + json.dumps({"phase": "resume", "resumed_at": at(595)}) + "\n")
        run = self.build()
        self.assertEqual(self.helpers(run), [("observe", "observe", 0, "result"), ("act", "act", 0, "result"), ("ask-open", "after", 0, "steps"), ("resume", "before", 1, "steps")])
        self.assertFalse(run["traced"])

    def test_a_refusal_by_the_app_shows_no_helper(self) -> None:
        refused = result(9, "t2", 'act failed: act refused: rung is not one of the five rungs. {"exit_code":2,"stdout":"","record":null}', True)
        self.transcript.write_text("\n".join(json.dumps(refused if r is ROWS[7] else r) for r in ROWS))
        self.assertEqual([h[0] for h in self.helpers(self.build())], ["observe"])

    def test_a_silent_failure_gets_the_reason_the_app_logged(self) -> None:
        silent = result(9, "t2", 'act failed: the helper exited 2. {"exit_code":2,"stdout":"","record":null}', True)
        self.transcript.write_text("\n".join(json.dumps(silent if r is ROWS[7] else r) for r in ROWS))
        self.trace((8, 0.5, "act", 2, {"error": "argument --rung: invalid choice"}))
        act = next(e for e in self.build()["events"] if e["kind"] == "tool" and e["name"] == "act")
        self.assertEqual(act["why"], "the helper exited 2: argument --rung: invalid choice")

    def test_an_api_error_is_shown_and_a_bad_line_is_counted(self) -> None:
        run = self.build()
        self.assertEqual([e["code"] for e in run["events"] if e["kind"] == "error"], ["billing_error"])
        self.assertIn("not shown: 1.", run["note"])

    def test_a_screenshot_outside_the_run_folder_is_not_read(self) -> None:
        (self.root / "outside.png").write_bytes(b"x")
        images = bv.Images(True)
        self.assertIsNone(images.add(self.run_dir, "../../outside.png"))

    def test_two_transcripts_or_a_bad_id_give_none(self) -> None:
        other = self.config / "projects" / "q"
        other.mkdir()
        (other / f"{SID}.jsonl").write_text("")
        self.assertIsNone(bv.find_transcript(SID, [self.config]))
        self.assertIsNone(bv.find_transcript("../x", [self.config]))
        self.assertEqual(self.build()["events"], [])

    def test_words_pick_the_newest_run_that_holds_them_all(self) -> None:
        ids = ["run-3-aa60-attempt8", "run-2-aa61", "run-1-aa60-attempt7"]
        self.assertEqual([bv.pick_run(ids, w) for w in ("", "AA60", "attempt7 aa60", "aa61 attempt7")], [ids[0], ids[0], ids[2], None])

    def test_thinking_text_is_kept_with_its_model_turn(self) -> None:
        thought = use(3, "m1", "t1", "observe", {"step_index": 0})
        thought["message"]["content"].insert(0, {"type": "thinking", "thinking": "Look at the screen first.", "signature": "x"})
        thought["thinkingDurationMs"] = 900
        self.transcript.write_text("\n".join(json.dumps(thought if r is ROWS[3] else r) for r in ROWS) + "\n")
        turns = [e for e in self.build()["events"] if e["kind"] == "model"]
        self.assertEqual((turns[0]["thinking"], turns[0]["thinking_ms"], turns[0]["text"]), ("Look at the screen first.", 900, ""))
        self.assertNotIn("thinking", turns[1])

    def first_segment(self, rows: int, tail: str = "") -> pathlib.Path:
        """A run that has only started: no agent-session.json, and a transcript in the folder named after the run."""
        (self.run_dir / "agent-session.json").unlink(missing_ok=True)
        folder = self.config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.run_dir))
        folder.mkdir(exist_ok=True)
        path = folder / f"{SID}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in ROWS[:rows]) + tail)
        return path

    def test_a_run_that_is_still_going_is_found_and_says_what_it_does(self) -> None:
        self.first_segment(4, '{"type": "user", "uuid": "half a li')
        self.assertEqual(bv.find_runs(self.root, [self.config]), [self.run_dir])
        run = self.build()
        self.assertEqual((run["status"], run["live"]["name"], run["model"], run["session_id"], run["note"]), ("running", "observe", "m", SID, ""))
        self.assertEqual([e["status"] for e in run["events"] if e["kind"] == "tool"], ["running"])
        self.first_segment(3)
        self.assertEqual(self.build()["live"], {"name": "model", "since": bv.parse_time(at(1))})

    def test_a_run_is_not_running_after_it_closes_or_goes_quiet(self) -> None:
        self.assertIsNotNone(self.build()["live"], "its last segment never closed and its files are new")
        path = self.first_segment(11)
        self.assertIsNone(self.build()["live"], "Claude Code wrote its last cost line")
        path = self.first_segment(4)
        os.utime(path, (1, 1))
        run = self.build()
        self.assertIsNone(run["live"])
        self.assertEqual([e["status"] for e in run["events"] if e["kind"] == "tool"], ["cut"])

    def test_an_open_page_gets_only_the_runs_that_changed(self) -> None:
        other = self.root / "runs" / "run-0"
        other.mkdir()
        (other / "agent-session.json").write_text(json.dumps({"session_id": "none"}))
        self.first_segment(3)
        live = bv.Live(self.root, [self.config], bv.Images(False))
        self.assertIn('"live":"', live.page())
        since = live.since()
        self.assertEqual(live.changes(since)["runs"], [])
        self.first_segment(5)
        got = live.changes(since)
        self.assertEqual([(r["id"], r["live"]["name"]) for r in got["runs"]], [("run-1", "model")])
        self.assertEqual(live.changes(got["since"])["runs"], [])
        self.assertEqual(live.changes("another-start:3"), {"reload": True})
        shutil.rmtree(other)
        self.assertEqual(live.changes(got["since"]), {"reload": True}, "a removed run needs a new page")

    def test_the_server_answers_this_mac_only_and_only_its_own_pages(self) -> None:
        folder = self.root / "viewer"
        folder.mkdir()
        (folder / "intake-runs.html").write_text("intake")
        (self.root / "secret.html").write_text("secret")
        server = bv.make_server(bv.Live(self.root, [self.config], bv.Images(False)), folder, 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.assertEqual(server.server_address[0], "127.0.0.1")

        def get(path: str, host: str = "localhost") -> tuple[int, str]:
            link = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=10)
            link.request("GET", path, headers={"Host": host})
            answer = link.getresponse()
            return answer.status, answer.read().decode()

        self.assertEqual(get("/author-runs.html?built=1")[0], 200)
        self.assertEqual(get("/intake-runs.html"), (200, "intake"))
        self.assertEqual(json.loads(get("/changes?since=x")[1]), {"reload": True})
        for path in ("/../secret.html", "/%2e%2e/secret.html", "/viewer/../../secret.html", "/runs", "/nothing.html"):
            self.assertEqual(get(path)[0], 404, path)
        self.assertEqual(get("/author-runs.html", "evil.example")[0], 403)

    def test_the_page_is_private_and_holds_no_account_row_or_live_markup(self) -> None:
        out = self.root / "out" / "page.html"
        with contextlib.redirect_stdout(io.StringIO()):
            code = bv.main(["--subjects-root", str(self.root), "--config-dir", str(self.config), "--out", str(out)])
        text = out.read_text()
        self.assertEqual(code, 0)
        self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
        self.assertNotIn("person@example.com", text)
        self.assertNotIn("</script><b>", text)


# A stand-in for the page's el(): an element is [tag, its attributes, its children], so a test can see exactly what would be made.
FAKE_PAGE = """
function el(tag, props = {}, ...kids) { const n = [tag, props, []]; n.append = (...more) => { n[2].push(...more); }; n.append(...kids); return n; }
"""
PLAIN_TAGS = {"div", "p", "h4", "h5", "h6", "ul", "ol", "li", "code", "strong", "em", "span", "pre", "blockquote", "hr", "table", "thead", "tbody", "tr", "th", "td"}


@unittest.skipUnless(shutil.which("node"), "needs node, which the app itself needs")
class FormattedText(unittest.TestCase):
    """The page's own formatted(), cut out of viewer.src.html and run in Node."""

    def show(self, *texts: str) -> list:
        page = bv.TEMPLATE.read_text(encoding="utf-8")
        code = page.split("// formatted:start", 1)[1].split("\n", 1)[1].split("// formatted:end", 1)[0]
        run = FAKE_PAGE + code + "\nconst texts = JSON.parse(require('fs').readFileSync(0, 'utf8')); console.log(JSON.stringify(texts.map(formatted)));"
        done = subprocess.run(["node", "-e", run], input=json.dumps(texts), capture_output=True, text=True, timeout=20, check=True)
        return json.loads(done.stdout)

    def blocks(self, text: str) -> list:
        return self.show(text)[0][2]

    def walk(self, node: object) -> list:
        return [node] + [n for kid in node[2] for n in self.walk(kid)] if isinstance(node, list) else []

    def words(self, node: object) -> str:
        return node if isinstance(node, str) else "".join(self.words(kid) for kid in node[2])

    def test_headings_bold_and_code(self) -> None:
        self.assertEqual(self.blocks("# One\n## Two\nUse **id `a*b`** and `` x[`y`] ``, *maybe*."), [
            ["h4", {}, ["One"]], ["h5", {}, ["Two"]],
            ["p", {}, ["Use ", ["strong", {}, ["id ", ["code", {}, ["a*b"]]]], " and ", ["code", {}, ["x[`y`]"]], ", ", ["em", {}, ["maybe"]], "."]]])

    def test_lists_nest_and_keep_their_numbers(self) -> None:
        self.assertEqual(self.blocks("3. c\n   - inner\n4. d\n   more"), [["ol", {}, [
            ["li", {"value": 3}, ["c", ["ul", {}, [["li", {}, ["inner"]]]]]], ["li", {"value": 4}, ["d", "\n", "more"]]]]])

    def test_a_table_keeps_a_bar_inside_code_in_its_cell(self) -> None:
        table = self.blocks("| Step | Try |\n|---|---|\n| 1 | `a|b` or c\\|d |")[0]
        self.assertEqual([self.words(n) for n in self.walk(table) if n[0] in ("th", "td")], ["Step", "Try", "1", "a|b or c|d"])

    def test_a_code_block_is_left_as_written(self) -> None:
        self.assertEqual(self.blocks("```json\n{\"a\": \"**b**\"}\n# not a heading\n```\nafter"), [["pre", {}, ['{"a": "**b**"}\n# not a heading']], ["p", {}, ["after"]]])
        self.assertEqual(self.blocks("```\nnever closed"), [["pre", {}, ["never closed"]]])

    def test_text_from_a_run_never_becomes_markup_or_a_live_link(self) -> None:
        nasty = "<img src=x onerror=alert(1)> **<script>alert(2)</script>** [tap](javascript:alert(3)) [site](https://example.com/a)\n\n| <b>a</b> |\n|---|\n| [x](data:text/html,hi) |"
        tree = self.show(nasty)[0]
        self.assertLessEqual({n[0] for n in self.walk(tree)}, PLAIN_TAGS)
        self.assertLessEqual({k for n in self.walk(tree) for k in n[1]}, {"class", "value"})
        for piece in ("<img src=x onerror=alert(1)>", "<script>alert(2)</script>", "[tap](javascript:alert(3))", "site (https://example.com/a)", "x (data:text/html,hi)"):
            self.assertIn(piece, self.words(tree))

    def test_plain_text_and_names_with_symbols_are_unchanged(self) -> None:
        for text in ("Tapped add-block-button.", "snake_case_name and 2 * 3 * 4", "**/XCUIElementTypeImage[1]", "one `open tick", "line one\nline two"):
            self.assertEqual(self.blocks(text), [["p", {}, [text]]])

    def test_odd_input_ends_and_loses_no_word(self) -> None:
        bits = ["- ", "  - ", "1. ", "\n", "\n\n", "**", "*", "`", "``", "|", "|---|\n", "> ", "# ", "[w](u)", " ", "word", "---\n", "    "]
        pick = random.Random(7)
        texts = ["".join(pick.choice(bits) for _ in range(60)) for _ in range(400)] + [">" * 20_000, "-" * 20_000 + "x", "*" * 20_000, "`a" * 10_000, "| " * 10_000]
        for text, tree in zip(texts, self.show(*texts)):
            labels = len(re.findall(r"(?m)^\s*`{3,}\s*word[\w+#.-]*\s*$", text))  # a code block's language name isn't shown
            self.assertIn(text.count("word") - self.words(tree).count("word"), range(labels + 1), text[:200])


# For the events-file tests below; the lines above them are as they were before task CA60.
import ast  # noqa: E402
import hashlib  # noqa: E402


def row(s: int, row_type: str, segment: int = 1, **fields: object) -> dict:
    """One run-events.jsonl row (ADR 0027), written by hand: no row comes from a real run."""
    return {"schema": 1, "run_id": "run-2", "seq": 0, "at": at(s), "type": row_type, "stage": "author", "segment": segment, **fields}


def said(s: int, kind: str, turn: int, text: str, segment: int = 1, part: str = "author") -> dict:
    more = {"stop_reason": "end_turn"} if kind == "model_turn" else {}
    return row(s, kind, segment, part=part, turn=turn, text=text, cut=False, **more)


def called(s: int, call: str, name: str, given: dict, segment: int = 1, part: str = "author") -> dict:
    return row(s, "tool_call", segment, part=part, turn=1, call_id=call, name=name, input=given)


def answered(s: int, call: str, name: str, ok: bool, segment: int = 1) -> dict:
    return row(s, "tool_result", segment, part="author", turn=1, call_id=call, name=name, ok=ok, bytes=10)


def ended(s: int, segment: int, outcome: str, reason: str, usd: float) -> dict:
    return row(s, "stage_ended", segment, outcome=outcome, reason=reason, ms=1000, usage={"turns": 2, "usd": usd, "tool_calls": 2},
               exit={"blocked": [], "warned": []}, dropped_rows=0, damaged_rows=0)


CARD = row(0, "run_card", agent="ldatm-app", loop="claude", model_requested="model-asked", platform="ios", fixture=False, skill_tree={"head": None, "dirty": None},
           packages={}, tools_allowed=["observe", "act"], caps={"turns": 150, "usd": 25, "minutes": 60}, intake={"approved_sha256": None, "run_profile": None, "policies": {}})
EVENTS = [
    CARD,
    row(1, "stage_started", mode="start", entry={"blocked": [], "warned": []}),
    said(3, "thinking", 1, "Look at the screen first."),
    said(3, "model_turn", 1, "I read the screen."),
    called(4, "ldatm-app-call-1", "observe", {"step_index": 0}),
    answered(5, "ldatm-app-call-1", "observe", True),
    row(6, "tool_refused", part="author", turn=2, call_id="ldatm-app-call-2", name="stamp", reason="not one of the tools this segment may call", fields=["plan"]),
    called(7, "ldatm-app-call-3", "act", {"step_index": 0, "candidate_id": "c1", "rung": "id", "gesture": "type", "text": "[typed]"}),
    answered(8, "ldatm-app-call-3", "act", False),
    row(9, "paused", kind="ask", open_id="ask-0001", step_index=0),
    ended(10, 1, "paused", "ask_open", 0.25),
    row(600, "stage_started", 2, mode="resume", entry={"blocked": [], "warned": []}),
    row(600, "resumed", 2, kind="ask", open_id="ask-0001", agent="ldatm-app", loop="claude", model_requested="model-asked"),
    row(601, "a_row_type_from_a_later_schema", 2),
    {**said(602, "model_turn", 1, "From schema 2.", 2), "schema": 2},
    said(603, "model_turn", 1, "The person answered. I finish.", 2),
    ended(605, 2, "done", "authored", 0.1),
]


class EventsFile(unittest.TestCase):
    """Runs read from run-events.jsonl (task list CA60 to CA64; spec AC-CA10)."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.run_dir = self.root / "runs" / "run-2"
        self.run_dir.mkdir(parents=True)
        self.config = self.root / "config"
        (self.config / "projects").mkdir(parents=True)
        self.write(EVENTS, tail='{"schema": 1, "type": "model_tu')

    def write(self, rows: list[dict], tail: str = "") -> None:
        numbered = [{**r, "seq": n} for n, r in enumerate(rows, 1)]
        (self.run_dir / "run-events.jsonl").write_text("".join(json.dumps(r) + "\n" for r in numbered) + tail)

    def build(self) -> dict:
        return bv.build_run(self.run_dir, [self.config], bv.Images(False), {})

    def test_ca60_a_run_with_only_an_events_file_is_listed_and_shown_from_it(self) -> None:
        self.assertEqual(bv.find_runs(self.root, [self.config]), [self.run_dir])
        run = self.build()
        kinds = [e["kind"] for e in run["events"]]
        self.assertEqual(kinds, ["stage", "model", "tool", "tool", "tool", "pause", "stage", "stage", "resume", "model", "stage"])
        turns = [e for e in run["events"] if e["kind"] == "model"]
        self.assertEqual([(t["text"], t.get("thinking")) for t in turns], [("I read the screen.", "Look at the screen first."), ("The person answered. I finish.", None)])
        calls = [(e["name"], e["status"], e["why"]) for e in run["events"] if e["kind"] == "tool"]
        self.assertEqual(calls[0][:2], ("observe", "ok"))
        self.assertEqual(calls[1][:3], ("stamp", "refused", "not one of the tools this segment may call"))
        self.assertEqual(calls[2][:2], ("act", "refused"))
        self.assertEqual(next(e for e in run["events"] if e["kind"] == "tool" and e["name"] == "act")["input"]["text"], "[typed]")
        self.assertEqual([s["seconds"] for s in run["segments"]], [9, 5])
        self.assertEqual(run["segments"][1]["pause"], 590)
        self.assertAlmostEqual(run["usd"], 0.35)
        self.assertEqual((run["turns"], run["model"], run["tokens"]), (2, "model-asked", None))

    def test_ca60_rows_it_cannot_read_are_skipped_and_counted_and_what_it_cannot_show_is_said_once(self) -> None:
        run = self.build()
        self.assertIn("could not be read, so are not shown: 3", run["note"])
        self.assertIn("1 of a type", run["note"])
        self.assertIn("1 of a schema", run["note"])
        self.assertIn("1 that doesn't parse", run["note"])
        self.assertEqual(run["note"].count("doesn't hold"), 1)
        for field in ("result", "tokens", "the model the API served", "cost of each turn", "prompt"):
            self.assertIn(field, run["note"])
        self.assertNotIn("From schema 2.", json.dumps(run))

    def both(self, same_act: bool = False) -> dict:
        """A run with both sources: one turn and one call in each, an act call under two ids, and a turn the transcript lacks.
        The act call's two inputs are equal with `same_act`; else the events row names another rung, so they stay two calls."""
        (self.run_dir / "agent-session.json").write_text(json.dumps({"session_id": SID, "model_id": "m"}))
        (self.config / "projects" / "p").mkdir()
        spoke = {"type": "assistant", "uuid": "a3", "timestamp": at(3), "message": {"id": "m1", "model": "m", "usage": USAGE, "content": [
            {"type": "text", "text": "I type hello."}, {"type": "tool_use", "id": "toolu_1", "name": "mcp__ldatm__observe", "input": {"step_index": 0}}]}}
        tap = {"step_index": 0, "candidate_id": "c1", "rung": "id", "gesture": "tap"}
        transcript = [user_text(2, "Author the test"), {"type": "api-request", "timestamp": at(2)}, spoke, result(4, "toolu_1", OBSERVE),
                      use(6, "m2", "toolu_9", "act", tap), result(7, "toolu_9", '{"exit_code": 0, "stdout": "", "record": {}}'), {"type": "cost-state", "totalCostUSD": 0.3}]
        (self.config / "projects" / "p" / f"{SID}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in transcript))
        self.write([CARD, row(1, "stage_started", mode="start", entry={"blocked": [], "warned": []}),
                    called(4, "toolu_1", "observe", {"step_index": 0, "from": "the events file"}), answered(4, "toolu_1", "observe", True),
                    said(5, "model_turn", 1, "I type [typed]."), called(6, "ldatm-app-call-2", "act", tap if same_act else {**tap, "rung": "label"}), answered(7, "ldatm-app-call-2", "act", True),
                    said(7, "model_turn", 3, "Words with no partner."), ended(8, 1, "done", "authored", 0.3)])
        return self.build()

    def test_ca61_with_both_sources_each_turn_and_call_appears_once_and_rows_with_no_partner_are_shown_and_counted(self) -> None:
        run = self.both(same_act=True)
        turns = [e for e in run["events"] if e["kind"] == "model"]
        self.assertEqual([t["text"] for t in turns], ["I type [typed].", "", "Words with no partner."])
        self.assertEqual(turns[0]["tokens"]["out"], 7, "a matched turn keeps the transcript's tokens")
        self.assertIsNone(turns[2]["tokens"])
        self.assertNotIn("I type hello.", json.dumps(run), "the turn's text comes from the events file (DR-CA4)")
        observe = [e for e in run["events"] if e["kind"] == "tool" and e["name"] == "observe"]
        self.assertEqual(len(observe), 1)
        self.assertEqual((observe[0]["input"]["from"], observe[0]["status"]), ("the events file", "ok"))
        self.assertIn("Continue", observe[0]["rows"][0][2], "the result and its screen come from the transcript")
        acts = [(e.get("src"), e.get("only")) for e in run["events"] if e["kind"] == "tool" and e["name"] == "act"]
        self.assertEqual(sorted(acts, key=str), [(None, None)])
        self.assertEqual(run["unmatched"], 1)
        self.assertIn("in only one of the two sources, so shown from the one that has it: 1", run["note"])
        self.assertEqual([e["text"] for e in run["events"] if e["kind"] == "stage"], ["The author stage starts", "The author stage ends: done, authored"])
        self.assertEqual(run["turns"], 2)

    # --- Reading 1 of step 1 (spec ldatm-author-lean-loop, AC-LL10.1 to AC-LL10.3; task list LL11): a call the two
    # sources hold under two ids is paired by stage segment, part, name and input, and shown once. ---

    def acts(self, run: dict) -> list[dict]:
        return [e for e in run["events"] if e["kind"] == "tool" and e["name"] == "act"]

    def two_sources(self, transcript: list[dict], events: list[dict]) -> dict:
        """A run with both sources, from the rows given: the transcript's after its first prompt, the events file's after
        its card, its stage's start and the words of the first turn (a file with no model rows isn't joined, CA62)."""
        (self.run_dir / "agent-session.json").write_text(json.dumps({"session_id": SID, "model_id": "m"}))
        (self.config / "projects" / "p").mkdir()
        rows = [user_text(2, "Author the test"), {"type": "api-request", "timestamp": at(2)}, *transcript]
        (self.config / "projects" / "p" / f"{SID}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        self.write([CARD, row(1, "stage_started", mode="start", entry={"blocked": [], "warned": []}), said(3, "model_turn", 1, "The first turn's words."), *events])
        return self.build()

    def test_ll11_a_a_lone_events_call_and_a_lone_transcript_call_with_one_input_show_as_one_call(self) -> None:
        run = self.both(same_act=True)
        acts = self.acts(run)
        self.assertEqual([(e.get("src"), e.get("only")) for e in acts], [(None, None)], "one call, marked as from neither source alone")
        self.assertEqual((acts[0]["status"], acts[0]["input"]["gesture"]), ("ok", "tap"), "the transcript's result, the events row's input")
        self.assertEqual(run["unmatched"], 1, "two fewer than the three counted before the pairing: only the turn with no partner is left")

    def test_ll11_b_calls_whose_inputs_differ_both_show(self) -> None:
        run = self.both()
        self.assertEqual(sorted(((e.get("src"), e.get("only"), e["input"]["rung"]) for e in self.acts(run)), key=str), [("events", None, "label"), (None, "transcript", "id")])
        self.assertEqual(run["unmatched"], 3)

    def test_ll11_c_two_pairs_of_one_name_are_made_in_order(self) -> None:
        tap = {"step_index": 0, "candidate_id": "c1", "rung": "id", "gesture": "tap"}
        done = '{"exit_code": 0, "stdout": "", "record": {}}'
        run = self.two_sources(
            [use(3, "m1", "toolu_1", "act", tap), result(4, "toolu_1", done), use(5, "m2", "toolu_2", "act", tap), result(6, "toolu_2", "act failed: the helper exited 2.", True),
             use(7, "m3", "toolu_3", "act", tap), result(8, "toolu_3", done)],
            [called(3, "ldatm-app-call-1", "act", tap), answered(4, "ldatm-app-call-1", "act", True), called(5, "ldatm-app-call-2", "act", tap), answered(6, "ldatm-app-call-2", "act", False),
             ended(9, 1, "done", "authored", 0.3)])
        self.assertEqual([(e.get("src"), e.get("only"), e["status"]) for e in self.acts(run)], [(None, None, "ok"), (None, None, "refused"), (None, "transcript", "ok")],
                         "the first two transcript calls take the two events calls, in order; the third has no partner")
        self.assertEqual(run["unmatched"], 1)

    def test_ll11_d_typed_text_and_a_key_name_pair_with_their_redacted_row(self) -> None:
        typed = {"step_index": 0, "candidate_id": "c1", "rung": "id", "gesture": "type", "text": "a-typed-value"}
        keyed = {"step_index": 1, "candidate_id": "c2", "rung": "id", "gesture": "type", "text_env": "A_KEY_NAME"}
        done = '{"exit_code": 0, "stdout": "", "record": {}}'
        run = self.two_sources(
            [use(3, "m1", "toolu_1", "act", typed), result(4, "toolu_1", done), use(5, "m2", "toolu_2", "act", keyed), result(6, "toolu_2", done)],
            [called(3, "ldatm-app-call-1", "act", {**typed, "text": "[typed]"}), answered(4, "ldatm-app-call-1", "act", True),
             called(5, "ldatm-app-call-2", "act", {**keyed, "text_env": "[key]"}), answered(6, "ldatm-app-call-2", "act", True), ended(9, 1, "done", "authored", 0.3)])
        acts = self.acts(run)
        self.assertEqual([(e.get("src"), e.get("only"), e["status"]) for e in acts], [(None, None, "ok"), (None, None, "ok")])
        self.assertEqual((acts[0]["input"]["text"], acts[1]["input"]["text_env"]), ("[typed]", "[key]"), "a pair shows the events row's input")
        self.assertNotIn("a-typed-value", json.dumps(run))
        self.assertEqual(run["unmatched"], 0)

    def test_ll11_e_calls_in_different_segments_both_show(self) -> None:
        tap = {"step_index": 0, "candidate_id": "c1", "rung": "id", "gesture": "tap"}
        run = self.two_sources(
            [use(3, "m1", "toolu_1", "act", tap), result(4, "toolu_1", '{"exit_code": 0, "stdout": "", "record": {}}'), {"type": "cost-state", "totalCostUSD": 0.1},
             user_text(600, "A person has answered"), use(603, "m2", "toolu_2", "finalize", {}), result(604, "toolu_2", '{"exit_code": 0, "stdout": ""}')],
            [ended(9, 1, "paused", "ask_open", 0.1), row(600, "stage_started", 2, mode="resume", entry={"blocked": [], "warned": []}),
             called(602, "ldatm-app-call-1", "act", tap, 2), answered(602, "ldatm-app-call-1", "act", True, 2), ended(605, 2, "done", "authored", 0.1)])
        self.assertEqual([(e["seg"], e.get("src"), e.get("only")) for e in self.acts(run)], [(0, None, "transcript"), (1, "events", None)])
        self.assertEqual(run["unmatched"], 3, "the two act calls, and the finalize the events file has no row for")

    def test_ll11_f_a_call_joined_by_id_is_as_today(self) -> None:
        for same_act in (False, True):
            with self.subTest(same_act=same_act):
                shutil.rmtree(self.config / "projects" / "p", ignore_errors=True)
                run = self.both(same_act)
                observe = [e for e in run["events"] if e["kind"] == "tool" and e["name"] == "observe"]
                self.assertEqual(len(observe), 1)
                self.assertEqual((observe[0]["input"]["from"], observe[0]["status"], observe[0].get("src"), observe[0].get("only")), ("the events file", "ok", None, None))
                self.assertIn("Continue", observe[0]["rows"][0][2])

    def test_ca62_a_run_whose_events_file_has_no_model_rows_keeps_todays_page(self) -> None:
        (self.run_dir / "run-events.jsonl").unlink()
        (self.run_dir / "agent-session.json").write_text(json.dumps({"session_id": SID, "model_id": "m", "turn_count": 4, "spend_usd": 0}))
        (self.config / "projects" / "p").mkdir()
        (self.config / "projects" / "p" / f"{SID}.jsonl").write_text("\n".join(json.dumps(r) for r in ROWS) + "\n")
        today = self.build()
        self.write([CARD, row(1, "stage_started", mode="start", entry={"blocked": [], "warned": []}), ended(10, 1, "paused", "ask_open", 0.25)], tail="torn")
        self.assertEqual(self.build(), today)

    def test_ca63_a_served_page_follows_the_events_file_as_it_grows(self) -> None:
        going = EVENTS[:5]
        self.write(going)
        live = bv.Live(self.root, [self.config], bv.Images(False))
        self.assertIn('"live":"', live.page())
        since = live.since()
        self.assertEqual(live.changes(since)["runs"], [])
        self.write([*going, said(5, "model_turn", 2, "A row written after the first read.")])
        got = live.changes(since)["runs"]
        self.assertEqual([r["id"] for r in got], ["run-2"])
        self.assertIn("A row written after the first read.", [e.get("text") for e in got[0]["events"]])
        self.assertEqual((got[0]["status"], got[0]["live"]["name"]), ("running", "observe"), "a stage segment with no end row, in a file that just changed")

    def folder_hash(self) -> str:
        """Every path under the run folder with its mode and bytes."""
        digest = hashlib.sha256()
        for path in sorted(self.run_dir.rglob("*")):
            digest.update(f"{path.relative_to(self.run_dir)} {path.stat().st_mode}".encode())
            digest.update(path.read_bytes() if path.is_file() else b"")
        return digest.hexdigest()

    def test_ca64_a_build_writes_nothing_into_a_run_folder(self) -> None:
        before = self.folder_hash()
        (self.run_dir / "x").write_text("")
        self.assertNotEqual(self.folder_hash(), before, "the bad example: a file written into the folder is seen")
        (self.run_dir / "x").unlink()
        self.both()
        before = self.folder_hash()
        out = self.root / "out" / "page.html"
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(bv.main(["--subjects-root", str(self.root), "--config-dir", str(self.config), "--out", str(out), "--no-images"]), 0)
        self.assertEqual(json.loads(printed.getvalue())["unmatched"], 3)
        live = bv.Live(self.root, [self.config], bv.Images(False))
        live.page()
        self.assertEqual(self.folder_hash(), before)

    def test_ca64_the_viewer_imports_only_the_standard_library(self) -> None:
        def outside(source: str) -> list[str]:
            names = [a.name for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Import) for a in n.names]
            names += [n.module for n in ast.walk(ast.parse(source)) if isinstance(n, ast.ImportFrom) and n.module and not n.level]
            return sorted({n.split(".")[0] for n in names} - set(sys.stdlib_module_names) - {"__future__"})
        self.assertEqual(outside("import requests\nfrom yaml import load\nimport os.path"), ["requests", "yaml"], "the bad example")
        self.assertEqual(outside(pathlib.Path(bv.__file__).read_text(encoding="utf-8")), [])


import importlib.util  # noqa: E402

APP_DIR = pathlib.Path(__file__).resolve().parent.parent
RUN_MAKER = APP_DIR / "dist" / "test" / "support" / "runner-made-run.js"
STAGE_TALLY = APP_DIR.parent / "ldatm-skills-bundle" / "_ldatm" / "stage_tally.py"


class RunnerMadeRun(unittest.TestCase):
    """A run folder the stage runner made, read by the two readers with no change to either (spec ldatm-stage-runner,
    AC-SR9.6; task SR64). The folder is made once, at test time, in a temporary folder, by the app's own `run` command
    over stand-in helpers and the scripted Author: `test/support/runner-made-run.ts` says what runs. It needs the app
    built first, as the test gate builds it. No device, no model and no network address."""

    @classmethod
    def setUpClass(cls) -> None:
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = pathlib.Path(tmp.name).resolve()
        if not RUN_MAKER.is_file():
            raise AssertionError(f"{RUN_MAKER} is not there: build the app first, with `npm --prefix tooling/ldatm-app run build`")
        # What the maker's own processes inherit: enough to find node and python3, and no key.
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL")}
        made = subprocess.run(["node", str(RUN_MAKER), str(cls.root)], capture_output=True, text=True, timeout=120, env=env)
        if made.returncode != 0:
            raise AssertionError(f"the run maker ended {made.returncode}: {made.stderr}")
        cls.made = json.loads(made.stdout)
        cls.run_dir = cls.root / "runs" / cls.made["run_id"]
        cls.config = cls.root / "config"
        (cls.config / "projects").mkdir(parents=True)

    def folder_hash(self) -> str:
        files = sorted(p for p in self.run_dir.rglob("*") if p.is_file())
        return hashlib.sha256(b"".join(str(p.relative_to(self.run_dir)).encode() + b"\0" + p.read_bytes() for p in files)).hexdigest()

    def test_sr64_the_viewer_lists_a_runner_made_run_and_shows_every_row_of_its_events_file(self) -> None:
        # What the runner left: its rows and the default engine's checkpoint folder, beside the stages' own files.
        self.assertTrue((self.run_dir / "run-events.jsonl").is_file())
        self.assertTrue((self.run_dir / "runner-checkpoint").is_dir())
        self.assertEqual(self.made["by_type"], {"run_card": 1, "stage_started": 6, "stage_ended": 6, "paused": 2, "resumed": 2,
                                                "model_turn": 2, "thinking": 1, "tool_call": 4, "tool_result": 4})
        before = self.folder_hash()
        self.assertEqual(bv.find_runs(self.root, [self.config]), [self.run_dir])
        # Every row is one the viewer knows: none is skipped for its type, its schema, or a line it can't parse.
        rows, skipped = bv.read_events(self.run_dir / "run-events.jsonl")
        self.assertEqual(skipped, {"type": 0, "schema": 0, "parse": 0})
        self.assertEqual(len(rows), self.made["rows"])
        self.assertEqual([r["seq"] for r in rows], list(range(1, len(rows) + 1)))

        run = bv.build_run(self.run_dir, [self.config], bv.Images(False), {})
        said = [e["text"] for e in run["events"] if e["kind"] in ("stage", "pause", "resume")]
        self.assertEqual(said, [
            "The intake stage starts", "Paused for a person: approval glance", "The intake stage ends: paused, awaiting_approval",
            "The intake stage resumes", "Resumed approval glance with ldatm-app/runner, none loop, none asked for", "The intake stage ends: done, stage_done",
            "The author stage starts", "Paused for a person: ask ask-0001, step 1", "The author stage ends: paused, ask_open",
            "The author stage resumes", "Resumed ask ask-0001 with ldatm-app/scripted, scripted loop, scripted asked for", "The author stage ends: done, authored",
            "The replay stage starts", "The replay stage ends: done, stage_done",
            "The report stage starts", "The report stage ends: done, stage_done",
        ])
        # A page segment for each stage segment of the runner's six, the Author's turns and calls among them.
        self.assertEqual(len(run["segments"]), 6)
        self.assertEqual([(e["name"], e["status"]) for e in run["events"] if e["kind"] == "tool"], [("observe", "ok"), ("ask", "refused"), ("stamp", "ok"), ("finalize", "ok")])
        self.assertEqual((run["id"], run["turns"], run["usd"], run["live"]), (self.made["run_id"], 3, 0.0, None))
        self.assertIn("Read from run-events.jsonl alone.", run["note"])
        self.assertNotIn("skipped", run["note"])
        # The whole page builds, and the build writes nothing into the run folder, the checkpoint folder included.
        out = self.root / "out" / "page.html"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(bv.main(["--subjects-root", str(self.root), "--config-dir", str(self.config), "--out", str(out), "--no-images"]), 0)
        self.assertIn(self.made["run_id"], out.read_text(encoding="utf-8"))
        self.assertEqual(self.folder_hash(), before)

    def test_sr64_the_stage_tally_counts_a_runner_made_run_and_finds_nothing_wrong_in_its_rows(self) -> None:
        # The tally's own test is the selftest inside `stage_tally.py`, which this unit doesn't change, so its case on
        # a runner-made run is here, beside the viewer's, on the same folder. The module is loaded from its file and
        # only reads files.
        # It imports its neighbour `stage_contract`, so its folder is on the path while it loads.
        sys.path.insert(0, str(STAGE_TALLY.parent))
        self.addCleanup(sys.path.remove, str(STAGE_TALLY.parent))
        spec = importlib.util.spec_from_file_location("stage_tally", STAGE_TALLY)
        tally = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tally)
        before = self.folder_hash()
        self.assertEqual(tally.furthest_stage(self.run_dir), "report")
        result = tally.tally(self.root / "runs")
        self.assertEqual((result["run_count"], result["not_runs"], result["unreadable_runs"]), (1, [], 0))
        run = result["runs"][0]
        self.assertEqual((run["name"], run["stage"], run["finished"], run["failed"], run["unreadable"]), (self.made["run_id"], "report", True, False, []))
        self.assertEqual((run["path"], run["agent"], run["author"], run["replay"]), ("app", "ldatm-app", "authored", "PASS"))
        # The runner's rows, as the tally reads them: the card is found, every start row has its end row, and no row
        # is of a type the tally doesn't know, is torn, or was dropped.
        self.assertEqual(run["events"], {"with_card": 1, "start_without_end": 0, "dropped_rows": 0, "torn_lines": 0, "unknown_types": 0})
        # The command itself, as a person runs it.
        done = subprocess.run([sys.executable, "-B", str(STAGE_TALLY), "--runs-root", str(self.root / "runs"), "--json"], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["runs"][0]["events"], run["events"])
        self.assertEqual(self.folder_hash(), before)


if __name__ == "__main__":
    unittest.main()
