#!/usr/bin/env python3
"""Tests for build_viewer.py. Stdlib only, no real run is read: python3 -B test_build_viewer.py"""
from __future__ import annotations

import contextlib
import io
import json
import pathlib
import stat
import sys
import tempfile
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

    def test_the_page_is_private_and_holds_no_account_row_or_live_markup(self) -> None:
        out = self.root / "out" / "page.html"
        with contextlib.redirect_stdout(io.StringIO()):
            code = bv.main(["--subjects-root", str(self.root), "--config-dir", str(self.config), "--out", str(out)])
        text = out.read_text()
        self.assertEqual(code, 0)
        self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
        self.assertNotIn("person@example.com", text)
        self.assertNotIn("</script><b>", text)


if __name__ == "__main__":
    unittest.main()
