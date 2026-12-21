#!/usr/bin/env python3
"""A stage's state, from rows or from files (spec ldatm-console, AC-CN1.16, 1.19, 1.20 and DR-CN3; ADR 0032).

Standard library only: python3 -B test_stage_state.py. The table holds every fixture run folder: five states each,
and the one fact of a finished stage or the reason of a skipped one.
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import tempfile
import unittest

import bench
import project
import stage_state

APPROVED = ("done", "approved by a person")
NO_WALK = ("skipped", "no walkthrough was asked for")
W, N = ("waiting", None), ("not_reached", None)

# Folder -> (intake, resolve, author, replay, report), each a state and its fact; then which stages were read from rows.
TABLE = {
    "app-author-running": ((APPROVED, NO_WALK, ("running", None), W, W), "author"),
    "app-ask-open": ((APPROVED, NO_WALK, ("needs_you", None), W, W), "author"),
    "app-ask-answered": ((APPROVED, NO_WALK, ("running", None), W, W), "author"),
    "app-review-open": ((APPROVED, NO_WALK, ("needs_you", None), W, W), "author"),
    "app-pass": ((APPROVED, NO_WALK, ("done", "6 model turns, 2 device steps, 0 questions"), ("done", "6 of 6 steps passed"), ("done", "PASS")), "author"),
    "app-failed-cap": ((APPROVED, NO_WALK, ("failed", None), N, N), "author"),
    "app-infra": ((APPROVED, NO_WALK, ("infra", None), N, N), "author"),
    "app-crashed": ((APPROVED, NO_WALK, ("crashed", None), N, N), "author"),
    "app-refused": ((APPROVED, NO_WALK, ("refused", None), N, N), "author"),
    "app-replay-failed": ((APPROVED, NO_WALK, ("done", "5 model turns, 1 device step, 0 questions"), ("done", "5 of 6 steps passed"), ("done", "FAIL")), "author"),
    "skill-path-authored": ((APPROVED, ("done", "2 steps"), ("done", "3 device steps, 0 questions"), ("done", "3 of 3 steps passed"), W), ""),
    "skill-path-ask-open": ((APPROVED, NO_WALK, ("needs_you", None), W, W), ""),
    "android-author-running": ((APPROVED, NO_WALK, ("running", None), W, W), "author"),
    "intake-waiting": ((("needs_you", None), W, W, W, W), ""),
    "damaged": ((APPROVED, NO_WALK, ("running", None), W, W), "author"),
    "runner-made": ((APPROVED, NO_WALK, ("done", "2 model turns, 2 device steps, 0 questions"), ("done", "2 of 2 steps passed"), ("done", "PASS")),
                    "intake author replay report"),
    "walkthrough-needed": ((APPROVED, ("needs_you", None), W, W, W), ""),
    "retry-waiting": ((("needs_you", None), W, W, W, W), ""),
}


def states(run_dir: pathlib.Path, retry_open: bool = False) -> list[dict]:
    return stage_state.stages(project.read(run_dir), retry_open)


class StageTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.copies = bench.Copies()
        cls.runs = cls.copies.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.copies.__exit__(None, None, None)

    def test_the_table(self) -> None:
        """AC-CN1.19 (ADR 0032): every fixture folder gives DR-CN3's state for each of the five stages, the skill-path folders included."""
        self.assertEqual(sorted(TABLE), sorted(bench.FOLDERS))
        for name, (expected, from_rows) in TABLE.items():
            got = states(self.runs / name, retry_open=name == "retry-waiting")
            self.assertEqual([s["stage"] for s in got], ["intake", "resolve", "author", "replay", "report"], name)
            self.assertEqual(tuple((s["state"], s["fact"]) for s in got), expected, name)
            self.assertEqual(" ".join(s["stage"] for s in got if s["src"] == "events"), from_rows, name)

    def test_a_later_stage_is_not_reached(self) -> None:
        """AC-CN1.16 (ADR 0032): a stage the run ended in keeps its ending state with its reason, and every later stage reads not reached."""
        for name, kind, reason, cls in (("app-failed-cap", "failed", "max_turns", "cap"), ("app-infra", "infra", "device_lost", "infra"),
                                        ("app-crashed", "crashed", "runner_error", "runner"), ("app-refused", "refused", "entry_check_failed", "contract")):
            author, replay, report = states(self.runs / name)[2:]
            self.assertEqual((author["state"], author["reason"], author["class"]), (kind, reason, cls), name)
            self.assertEqual((replay["state"], report["state"], replay["reason"]), ("not_reached", "not_reached", None), name)
        self.assertEqual(states(self.runs / "app-refused")[2]["rules"], ["author.entry.fresh"])

    def test_a_skill_path_failure_is_read_from_the_meta_file(self) -> None:
        """AC-CN1.19 (ADR 0032): with no rows, a failed Author stage's kind comes from its failure code, else from the contract table's prefix for its stored reason."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-infra", pathlib.Path(temp))
            (run_dir / "run-events.jsonl").unlink()
            author = states(run_dir)[2]
            self.assertEqual((author["state"], author["reason"], author["src"]), ("infra", "device_lost", "files"))
            for stored, kind, code in (("max_turns: 150", "failed", "max_turns"), ("no_progress: runner_error TypeError", "crashed", "runner_error"),
                                       ("ask_stopped: 2", "stopped", "ask_stopped"), ("a reason no prefix knows", "crashed", "unmapped")):
                (run_dir / "author-meta.json").write_text(json.dumps({"status": "attempted_and_failed", "failure_reason": stored}), encoding="utf-8")
                author = states(run_dir)[2]
                self.assertEqual((author["state"], author["reason"]), (kind, code), stored)

    def test_replay_is_skipped_when_the_report_was_made(self) -> None:
        """AC-CN1.20 (ADR 0032): after a failed Author stage, Replay reads skipped with its reason once a verdict exists, and not reached before."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-failed-cap", pathlib.Path(temp))
            self.assertEqual([s["state"] for s in states(run_dir)[3:]], ["not_reached", "not_reached"])
            for name in ("verdict.json", "verdict.html"):
                shutil.copy(self.runs / "app-replay-failed" / name, run_dir / name)
            replay, report = states(run_dir)[3:]
            self.assertEqual((replay["state"], replay["fact"], report["state"], report["fact"]), ("skipped", "the Author stage failed", "done", "FAIL"))

    def test_the_intake_from_files(self) -> None:
        """AC-CN1.19 (ADR 0032): the intake's state from files: served and unapproved, approved and not provisioned, provisioned, and a platform whose provisioning is deferred."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("retry-waiting", pathlib.Path(temp))
            self.assertEqual([s["state"] for s in states(run_dir, retry_open=True)][:2], ["needs_you", "waiting"])
            self.assertEqual([s["state"] for s in states(run_dir, retry_open=False)][:2], ["running", "waiting"])
            intake = json.loads((run_dir / "intake.json").read_text(encoding="utf-8"))
            for status, state in (("pending", "running"), ("failed", "running"), ("ready", "done"), ("deferred_android", "done"), ("a new word", "running")):
                intake["provision"]["status"] = status
                (run_dir / "intake.json").write_text(json.dumps(intake), encoding="utf-8")
                self.assertEqual(states(run_dir)[0]["state"], state, status)
            (run_dir / "intake-approved.sha256").unlink()
            self.assertEqual([s["state"] for s in states(run_dir)], ["waiting"] * 5)
        self.assertEqual(states(self.runs / "android-author-running")[0]["state"], "done")

    def test_replay_from_files(self) -> None:
        """AC-CN1.19 (ADR 0032): Replay is running while its log has fewer lines than the profile asks and there is no verdict, and done when the log is complete."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("skill-path-authored", pathlib.Path(temp))
            intake = json.loads((run_dir / "intake.json").read_text(encoding="utf-8"))
            intake["run_profile"] = "rehearsal"
            (run_dir / "intake.json").write_text(json.dumps(intake), encoding="utf-8")
            self.assertEqual([s["state"] for s in states(run_dir)[3:]], ["running", "waiting"])
            line = (run_dir / "replay-log.jsonl").read_text(encoding="utf-8")
            (run_dir / "replay-log.jsonl").write_text(line * 19 + json.dumps(dict(json.loads(line), replay=False)) + "\n", encoding="utf-8")
            self.assertEqual(states(run_dir)[3]["state"], "running", "a line marked as no replay is not counted, as the report doesn't count it")
            (run_dir / "replay-log.jsonl").write_text(line * 20, encoding="utf-8")
            self.assertEqual(states(run_dir)[3]["state"], "done")
            (run_dir / "replay-log.jsonl").unlink()
            self.assertEqual(states(run_dir)[3]["state"], "waiting")

    def test_the_stage_rows_decide_where_a_stage_has_them(self) -> None:
        """AC-CN1.19 (ADR 0032): from rows, a stage is running after a start or a resume, needs you after a pause and its end row, and keeps the time its rows took."""
        made = {s["stage"]: s for s in states(self.runs / "runner-made")}
        self.assertEqual((made["intake"]["ms"], made["intake"]["at"], made["intake"]["ended_at"]), (14600, "2026-12-20T09:00:00.000Z", "2026-12-20T09:00:20.000Z"))
        self.assertEqual((made["resolve"]["src"], made["resolve"]["at"], made["resolve"]["ms"]), ("files", None, None))
        open_ask = states(self.runs / "app-ask-open")[2]
        self.assertEqual((open_ask["state"], open_ask["ms"], open_ask["ended_at"]), ("needs_you", 9700, None))
        self.assertEqual(states(self.runs / "app-ask-answered")[2]["state"], "running")

    def test_the_profile_counts_are_the_helpers(self) -> None:
        """AC-CN1.19 (ADR 0032): how many replay lines a profile asks is what the helpers' contract checker holds."""
        source = (bench.CONSOLE.parent.parent / "ldatm-skills-bundle" / "_ldatm" / "stage_contract.py").read_text(encoding="utf-8")
        found = re.search(r"^PROFILE_RUNS = (\{.*\})$", source, re.M)
        self.assertEqual(json.loads(found.group(1)), stage_state.PROFILE_RUNS)


if __name__ == "__main__":
    unittest.main()
