#!/usr/bin/env python3
"""The console's words for an ending (spec ldatm-console, AC-CN1.18, AC-CN5.9, 5.10 and DR-CN5; the plan's section 4; ADR 0032).

Standard library only: python3 -B test_words.py.
"""
from __future__ import annotations

import json
import re
import unittest

import bench
import words

APP = bench.CONSOLE.parent
HELPERS = APP.parent / "ldatm-skills-bundle" / "_ldatm"


def app_codes() -> dict[str, str]:
    """Each reason code of the app's list with its outcome, read from the source's text."""
    source = (APP / "src" / "wire" / "reasons.ts").read_text(encoding="utf-8")
    listed = source.split("export const REASONS = {", 1)[1].split("} as const", 1)[0]
    return dict(re.findall(r'^\s*([a-z_]+): \{ outcome: "([a-z]+)"', listed, re.M))


class Words(unittest.TestCase):
    def test_a_code_outside_the_map_gives_the_code(self) -> None:
        """AC-CN1.18 (ADR 0032): a reason code outside DR-CN5's map is shown as the code itself, in a failed ending, and never as the word "unknown"."""
        self.assertEqual(words.plain("a_new_code"), "reason code `a_new_code`")
        self.assertEqual(words.kind_of("a_new_code"), "failed")
        self.assertEqual(words.sentence("failed", "author", words.plain("a_new_code")), "Failed in Author: reason code `a_new_code`.")
        self.assertNotIn("unknown", words.sentence("failed", "author", words.plain("a_new_code")))

    def test_every_failed_code_has_its_words(self) -> None:
        """AC-CN5.9 (ADR 0032): every failed reason code of the app's list and of the helpers' contract table has an ending kind and plain words."""
        codes = app_codes()
        table = json.loads((HELPERS / "schemas" / "stage-contract.json").read_text(encoding="utf-8"))
        self.assertEqual({item["code"]: item["outcome"] for item in table["reasons"]}, codes)
        failed = sorted(code for code, outcome in codes.items() if outcome == "failed")
        self.assertEqual(len(failed), 25)
        self.assertEqual([code for code in failed if code not in words.KINDS], [])
        self.assertEqual([code for code in failed if code not in words.WORDS and code != "run_stopped"], [])
        self.assertEqual(sorted(words.KINDS), failed)

    def test_the_kinds(self) -> None:
        """AC-CN5.9 (ADR 0032): each reason code gives DR-CN5's ending kind, and a check that couldn't run is a refusal on entry and an infrastructure stop on exit."""
        table = {
            "refused": "gate_refused entry_check_failed",
            "failed": "max_turns stop_loss_usd stop_loss_minutes no_progress ended_without_finalize resolve_studio review_rejected review_returned "
                      "prose_changed login_profile_miss exit_check_failed",
            "infra": "api_usage_limit api_auth device_lost start_record_unavailable provision_failed helper_unavailable check_unavailable",
            "crashed": "runner_error model_refusal unmapped",
            "stopped": "run_stopped ask_stopped",
        }
        self.assertEqual({code: kind for kind, codes in table.items() for code in codes.split()}, words.KINDS)
        self.assertEqual((words.kind_of("check_unavailable", on_entry=True), words.kind_of("check_unavailable")), ("refused", "infra"))
        self.assertEqual(words.KIND_WORDS, {"pass": "PASS", "refused": "NOT STARTED", "failed": "FAILED", "infra": "STOPPED", "crashed": "CRASHED",
                                            "stopped": "STOPPED BY YOU"})

    def test_the_sentences(self) -> None:
        """AC-CN5.10 (ADR 0032): an ending's sentence says the stage and the reason in plain words; an infrastructure stop says it is not the test's fault and that no more runs should start."""
        self.assertEqual(words.sentence("pass", "report", "PASS"), "Run finished: PASS.")
        self.assertEqual(words.sentence("refused", "author", words.plain("entry_check_failed", ["author.entry.fresh"])),
                         "Not started: the run folder isn't ready for this stage (author.entry.fresh). No model call was made. Fix it and start again.")
        self.assertEqual(words.sentence("failed", "author", words.plain("max_turns")), "Failed in Author: the model reached its limit of turns.")
        self.assertEqual(words.sentence("infra", "intake", words.plain("provision_failed")),
                         "Stopped in Intake: the device couldn't be made ready. Not the test's fault. Don't start more runs until it's fixed.")
        self.assertEqual(words.sentence("crashed", "replay", words.plain("runner_error")), "Crashed in Replay: the runner stopped on an error. See the log.")
        self.assertEqual(words.sentence("stopped", "author", words.plain("run_stopped")), "You stopped the run in Author.")
        self.assertEqual(words.plain("exit_check_failed", ["a.b", "c.d"]), "the stage finished but its files don't pass the check (a.b, c.d)")
        self.assertEqual(words.plain("exit_check_failed"), "the stage finished but its files don't pass the check")


if __name__ == "__main__":
    unittest.main()
