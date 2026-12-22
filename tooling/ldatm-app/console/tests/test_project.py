#!/usr/bin/env python3
"""The projection: a run folder to console rows (spec ldatm-console, AC-CN1.1 to 1.7, DR-CN4; FF-32.9 of ADR 0032).

Standard library only: python3 -B test_project.py. Every test works on a copy of a fixture run folder in a temporary
folder, with its pictures made there. No test reads a real run folder, and none calls an address but 127.0.0.1.
"""
from __future__ import annotations

import json
import os
import pathlib
import socket
import sys
import tempfile
import unittest

import bench
import project

T0 = 1797757200.0  # 2026-12-20T09:00:00Z, the fixtures' first second


def yes(address: str) -> bool:
    return True


def no(address: str) -> bool:
    return False


def by_key(rows: list[dict]) -> dict[str, dict]:
    return {row["key"]: row for row in rows}


def of_kind(rows: list[dict], kind: str) -> list[dict]:
    return [row for row in rows if row["kind"] == kind]


class Readers(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.copies = bench.Copies()
        cls.runs = cls.copies.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.copies.__exit__(None, None, None)

    def rows(self, name: str, answers=yes) -> list[dict]:
        return project.project(self.runs / name, answers)

    def test_the_damaged_folder_gives_rows_and_one_note(self) -> None:
        """AC-CN1.1 (ADR 0032): a cut line, an unknown type and a schema of 2 are skipped and counted in one note row."""
        rows = self.rows("damaged")
        notes = [row for row in of_kind(rows, "note") if row["what"] == "unread"]
        self.assertEqual(len(notes), 1)
        self.assertEqual({key: notes[0]["counts"][key] for key in ("type", "schema", "parse")}, {"type": 1, "schema": 1, "parse": 1})
        self.assertIn("3 rows of the events file", notes[0]["text"])
        self.assertEqual(by_key(rows)["run"]["agent"], "ldatm-app/example")

    def test_the_same_folder_gives_the_same_rows(self) -> None:
        """AC-CN1.5 (ADR 0032): a folder projected twice gives equal rows, and so does a second copy in another place."""
        with tempfile.TemporaryDirectory() as other:
            for name in bench.FOLDERS:
                first = self.rows(name)
                self.assertEqual(first, self.rows(name), name)
                self.assertEqual(first, project.project(bench.copy_of(name, pathlib.Path(other)), yes), name)
                self.assertEqual(json.loads(json.dumps(first)), first, name)

    def test_no_events_file(self) -> None:
        """AC-CN1.3 (ADR 0032): a run with no events file is still drawn, with one note that its agent wrote no model rows."""
        for name in ("skill-path-authored", "skill-path-ask-open", "intake-waiting", "walkthrough-needed", "retry-waiting"):
            notes = [row for row in of_kind(self.rows(name), "note") if row["what"] == "no_events"]
            self.assertEqual([row["text"] for row in notes], ["This run's agent wrote no model rows, so its model turns can't be shown."], name)
            self.assertEqual(notes[0]["src"], "files")
        self.assertEqual([row for row in of_kind(self.rows("app-pass"), "note")], [])

    def test_a_missing_file_leaves_rows_out(self) -> None:
        """AC-CN1.2 (ADR 0032): an empty folder, and a folder with only an events file, give rows and no error."""
        with tempfile.TemporaryDirectory() as temp:
            empty = pathlib.Path(temp) / "empty-run"
            empty.mkdir()
            rows = project.project(empty, yes)
            self.assertEqual(by_key(rows)["run"]["run_id"], "empty-run")
            self.assertEqual(by_key(rows)["run"]["app"], None)
            only = pathlib.Path(temp) / "only-events"
            only.mkdir()
            (only / "run-events.jsonl").write_bytes((self.runs / "app-author-running" / "run-events.jsonl").read_bytes())
            self.assertEqual(by_key(project.project(only, yes))["run"]["model"], "model-x")
            self.assertEqual(project.project(pathlib.Path(temp) / "no-such-folder", yes)[0]["key"], "run")

    def test_the_run_row(self) -> None:
        """AC-CN1.7 (ADR 0032): the run row comes from the run card and the intake, or from the intake and the meta file."""
        row = by_key(self.rows("app-author-running"))["run"]
        self.assertEqual(row, {
            "key": "run", "order": [T0, 0, 0], "kind": "run", "at": "2026-12-20T09:00:00Z", "stage": None, "src": "events",
            "run_id": "app-author-running", "app": "Notes.app", "platform": "ios", "device": "iPhone 16", "version": "18.0",
            "agent": "ldatm-app/example", "loop": "example", "model": "model-x", "fixture": False, "started_at": "2026-12-20T09:00:00Z"})
        skill = by_key(self.rows("skill-path-authored"))["run"]
        self.assertEqual((skill["src"], skill["agent"], skill["loop"], skill["model"], skill["fixture"]), ("files", "coding-agent", None, "model-y", None))
        tablet = by_key(self.rows("android-author-running"))["run"]
        self.assertEqual((tablet["app"], tablet["platform"], tablet["device"], tablet["version"]), ("notes.apk", "android", "Pixel Tablet", "15"))

    def test_the_run_card_is_found_wherever_it_is(self) -> None:
        """AC-CN1.6 (ADR 0032): in a runner-made run the intake's rows come before the card, and the run row still reads it."""
        row = by_key(self.rows("runner-made"))["run"]
        self.assertEqual((row["src"], row["loop"], row["started_at"], row["order"]), ("events", "example", "2026-12-20T09:00:00Z", [T0, 0, 0]))

    def test_rows_are_in_order_with_one_key_each(self) -> None:
        """AC-CN1.5 (ADR 0032): rows come sorted by their order key, each key once, the order a time, a rank and a line."""
        for name in bench.FOLDERS:
            rows = self.rows(name)
            self.assertEqual(rows[0]["key"], "run", name)
            self.assertEqual(len({row["key"] for row in rows}), len(rows), name)
            self.assertEqual([row["order"] for row in rows], sorted(row["order"] for row in rows), name)
            for row in rows:
                self.assertEqual([type(part) for part in row["order"]], [float, int, int], row["key"])
                self.assertEqual(list(row)[:6], ["key", "order", "kind", "at", "stage", "src"], row["key"])
                self.assertIn(row["src"], ("events", "files"), row["key"])


def common(key: str, time: float, rank: int, line: int, kind: str, at: str | None, stage: str | None, src: str) -> dict:
    return {"key": key, "order": [time, rank, line], "kind": kind, "at": at, "stage": stage, "src": src}


def change_lines(path: pathlib.Path, change) -> None:
    """Rewrite a .jsonl file of a copy, each line's object passed through `change`."""
    rows = [change(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines()]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


class Rows(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.copies = bench.Copies()
        cls.runs = cls.copies.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.copies.__exit__(None, None, None)

    def rows(self, name: str, answers=yes) -> dict[str, dict]:
        return by_key(project.project(self.runs / name, answers))

    def test_the_stage_rows(self) -> None:
        """AC-CN1.19 (ADR 0032): every run has five stage rows, one for each stage, with DR-CN3's state and where it was read from."""
        for name in bench.FOLDERS:
            rows = self.rows(name)
            self.assertEqual([key for key in rows if key.startswith("stage:")].__len__(), 5, name)
        rows = self.rows("app-author-running")
        self.assertEqual(rows["stage:intake"], {
            **common("stage:intake", T0, 1, 1, "stage", "2026-12-20T09:00:00Z", "intake", "files"), "state": "done", "fact": "approved by a person",
            "reason": None, "class": None, "rules": [], "ms": 20000, "ended_at": "2026-12-20T09:00:20Z"})
        self.assertEqual(rows["stage:author"], {
            **common("stage:author", T0 + 60.1, 1, 3, "stage", "2026-12-20T09:01:00.100Z", "author", "events"), "state": "running", "fact": None,
            "reason": None, "class": None, "rules": [], "ms": None, "ended_at": None})
        self.assertEqual((rows["stage:resolve"]["order"], rows["stage:replay"]["order"]), ([T0, 31, 2], [T0 + 76.7, 51, 4]))
        self.assertEqual(list(rows)[-3:], ["step:4", "stage:replay", "stage:report"], "a stage with no time sorts after what led to it")

    def test_the_rows_of_a_running_author_stage(self) -> None:
        """AC-CN1.22, AC-CN5.30 (ADR 0032): a model turn with its part and number, thinking with its sentence count, and each device step joined to its call."""
        rows = self.rows("app-author-running")
        self.assertEqual([key for key in rows if key.split(":")[0] in ("turn", "thinking", "step", "refusal")],
                         ["thinking:3", "turn:4", "step:1", "turn:7", "refusal:8", "step:2", "step:3", "turn:13", "step:4"])
        self.assertEqual(rows["thinking:3"], {
            **common("thinking:3", T0 + 63.0, 2, 3, "thinking", "2026-12-20T09:01:03.000Z", "author", "events"), "part": "author", "turn": 1,
            "segment": 1, "text": "The test starts on the notes list. I should look at the screen before I tap anything.", "cut": False, "sentences": 2})
        self.assertEqual(rows["turn:4"], {
            **common("turn:4", T0 + 63.2, 2, 4, "turn", "2026-12-20T09:01:03.200Z", "author", "events"), "part": "author", "turn": 1, "segment": 1,
            "text": "I look at the screen first.", "cut": False, "stop_reason": "tool_use"})
        self.assertEqual(rows["step:1"], {
            **common("step:1", T0 + 64.0, 3, 1, "step", "2026-12-20T09:01:04+00:00", "author", "files"), "n": 1, "verb": "observe",
            "detail": "2 elements seen", "result": None, "settle_s": None, "before": "sources/observe-0001.png", "after": None, "missing": [],
            "target": None, "box": None, "call_id": "call-0001", "turn": 1})
        self.assertEqual(rows["step:2"], {
            **common("step:2", T0 + 69.5, 3, 2, "step", "2026-12-20T09:01:09.500000+00:00", "author", "files"), "n": 2, "verb": "act",
            "detail": 'tap "New note"', "result": "done, the screen changed", "settle_s": 0.8, "before": "sources/observe-0001.png",
            "after": "sources/observe-0003.png", "missing": [], "target": {"id": "c2", "text": "New note"}, "box": None, "call_id": "call-0003", "turn": 2})
        self.assertEqual({k: rows["step:4"][k] for k in ("n", "verb", "detail", "result", "settle_s", "before", "after", "target", "call_id", "turn")}, {
            "n": 4, "verb": "act", "detail": 'type [typed] into "Title"', "result": "done, the screen stayed", "settle_s": 0.4,
            "before": "sources/observe-0003.png", "after": None, "target": {"id": "c1", "text": "Title"}, "call_id": "call-0005", "turn": 3})
        self.assertEqual((rows["step:3"]["before"], rows["step:3"]["after"], rows["step:3"]["call_id"]), ("sources/observe-0003.png", None, "call-0004"))

    def test_a_refused_call_shows_field_names_and_no_value(self) -> None:
        """AC-CN1.22 (ADR 0032): a refused tool call's row holds the refusal and the names of the input's fields, never a value, and later rows follow it."""
        rows = self.rows("app-author-running")
        self.assertEqual(rows["refusal:8"], {
            **common("refusal:8", T0 + 68.2, 2, 8, "refusal", "2026-12-20T09:01:08.200Z", "author", "events"), "part": "author", "turn": 2,
            "segment": 1, "tool": "act", "refusal": "act refused: the plan has no step 3", "fields": ["step_index", "candidate_id", "gesture", "text"]})
        self.assertLess(list(rows).index("refusal:8"), list(rows).index("step:2"))
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-author-running", pathlib.Path(temp))
            change_lines(run_dir / "run-events.jsonl", lambda r: dict(r, fields=["text", {"text": "a planted value"}, 7]) if r["type"] == "tool_refused" else r)
            rows = project.project(run_dir, yes)
            self.assertEqual(by_key(rows)["refusal:8"]["fields"], ["text"])
            self.assertNotIn("a planted value", json.dumps(rows))
        for name in bench.FOLDERS:
            self.assertNotIn('"input"', json.dumps(list(self.rows(name).values())), name)

    def test_a_step_is_joined_by_the_results_reference(self) -> None:
        """AC-CN1.22 (ADR 0032): a step is joined to its call by the result row's reference to the step file's line, else by the call's time; with neither it has no call."""
        self.assertEqual([self.rows("app-pass")[key]["call_id"] for key in ("step:1", "step:2")], ["call-0001", "call-0002"])
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-pass", pathlib.Path(temp))
            change_lines(run_dir / "author-steps.jsonl", lambda line: dict(line, started_at="2026-12-20T08:00:00+00:00"))
            rows = by_key(project.project(run_dir, yes))
            self.assertEqual([(rows[key]["call_id"], rows[key]["turn"]) for key in ("step:1", "step:2")], [("call-0001", 1), ("call-0002", 2)])
            change_lines(run_dir / "run-events.jsonl", lambda r: {k: v for k, v in r.items() if k != "ref"})
            rows = by_key(project.project(run_dir, yes))
            self.assertEqual([(rows[key]["call_id"], rows[key]["turn"]) for key in ("step:1", "step:2")], [(None, None), (None, None)])
        skill = self.rows("skill-path-authored")
        self.assertEqual([(skill[key]["call_id"], skill[key]["verb"]) for key in ("step:1", "step:2", "step:3")], [(None, "observe"), (None, "act"), (None, "observe")])

    def test_a_missing_screen_is_said(self) -> None:
        """AC-CN1.27 (ADR 0032): a step whose saved screen is not in the folder says so, the note counts it, and a name that leaves the folder is not named."""
        rows = self.rows("damaged")
        self.assertEqual((rows["step:1"]["before"], rows["step:1"]["missing"]), ("sources/observe-0001.png", ["before"]))
        self.assertEqual(rows["note:unread"]["counts"], {"type": 1, "schema": 1, "parse": 1, "screens": 1})
        self.assertEqual(rows["note:unread"]["text"], "3 rows of the events file couldn't be shown: 1 of a type this page doesn't know, "
                         "1 of a schema it doesn't know, 1 that can't be read as a row. 1 saved screen is missing.")
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-pass", pathlib.Path(temp))
            for name in ("../app-pass/sources/observe-0001.png", "/etc/hosts.png", "sources/observe-0001.xml", 7):
                change_lines(run_dir / "author-steps.jsonl", lambda line: dict(line, screenshot=name) if line["phase"] == "observe" else line)
                step = by_key(project.project(run_dir, yes))["step:1"]
                self.assertEqual((step["before"], step["missing"]), (None, []), name)

    def test_the_file_row(self) -> None:
        """AC-CN1.7 (ADR 0032): a stamped script is one row with its name and its number of steps; a draft has none."""
        self.assertEqual(self.rows("app-review-open")["file"], {
            **common("file", T0 + 79.0, 6, 0, "file", "2026-12-20T09:01:19Z", "author", "files"), "name": "add_note.py", "steps": 2})
        self.assertEqual(self.rows("app-pass")["file"]["steps"], 6)
        self.assertNotIn("file", self.rows("app-author-running"))

    def test_a_long_text_is_cut(self) -> None:
        """AC-CN1.7 (ADR 0032): a model turn longer than a row's largest value is cut and marked, so no row holds a value over 64 KB."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-author-running", pathlib.Path(temp))
            change_lines(run_dir / "run-events.jsonl", lambda r: dict(r, text="é" * 70000) if r["type"] == "model_turn" and r["turn"] == 1 else r)
            row = by_key(project.project(run_dir, yes))["turn:4"]
            self.assertTrue(row["cut"])
            self.assertLessEqual(len(row["text"].encode("utf-8")), 65536)
            self.assertTrue(row["text"].endswith(" […]"))

    def test_no_value_of_a_file_makes_a_row_too_big(self) -> None:
        """AC-CN1.7 (ADR 0032): a text of any length in any file the projection reads is cut in its row, so no row holds a value over 64 KB."""
        long = "é" * 70000
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-ask-answered", pathlib.Path(temp))
            for path in sorted(p for p in run_dir.rglob("*") if p.suffix in (".json", ".jsonl")):
                lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.suffix == ".jsonl" else [json.loads(path.read_text(encoding="utf-8"))]
                grown = [{key: long if isinstance(value, str) and key not in ("type", "stage", "phase", "kind", "ask_id", "open_id") else value
                          for key, value in line.items()} for line in lines]
                path.write_text("\n".join(json.dumps(line) for line in grown) + "\n", encoding="utf-8")
            rows = project.project(run_dir, yes)
            texts = [value for row in rows for value in json.dumps(row, ensure_ascii=False).split('"')]
            self.assertGreater(len([text for text in texts if "é" in text]), 5)
            self.assertLessEqual(max(len(text.encode("utf-8")) for text in texts), 65536)


OPENED: list[str] = []
WATCHING = [False]


def watch(event: str, args: tuple) -> None:
    """An audit hook: while a test watches, every file opened and every folder listed is written down."""
    if WATCHING[0] and event in ("open", "os.scandir", "os.listdir") and args and isinstance(args[0], (str, bytes, os.PathLike)):
        OPENED.append(os.fsdecode(args[0]))


sys.addaudithook(watch)


def wait_row(key: str, time: float, at: str | None, stage: str, src: str, **own: object) -> dict:
    kind, wait_id, turn = key.split(":")[1:]
    return {**common(key, time, 4, int(turn), "wait", at, stage, src), "wait": kind, "id": wait_id, "turn": int(turn), "form": None, "opened_at": at,
            "address": None, "served": False, "state": "open", "answered_at": None, **own}


class Waits(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.copies = bench.Copies()
        cls.runs = cls.copies.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.copies.__exit__(None, None, None)

    def rows(self, name: str, answers=yes) -> dict[str, dict]:
        return by_key(project.project(self.runs / name, answers))

    def waits(self, name: str, answers=yes) -> list[str]:
        return [key for key in self.rows(name, answers) if key.split(":")[0] in ("wait", "answer")]

    def test_an_answered_ask(self) -> None:
        """AC-CN1.39 (ADR 0032): an ask answered over three turns gives a wait and an answer for each turn, from the forms' files, and says where the person was asked again."""
        rows = self.rows("app-ask-answered")
        self.assertEqual(self.waits("app-ask-answered"), ["wait:ask:ask-0001:1", "answer:ask:ask-0001:1", "wait:ask:ask-0001:2", "answer:ask:ask-0001:2",
                                                          "wait:ask:ask-0001:3", "answer:ask:ask-0001:3"])
        self.assertEqual(rows["wait:ask:ask-0001:1"], wait_row(
            "wait:ask:ask-0001:1", T0 + 69.6, "2026-12-20T09:01:09.600Z", "author", "events", form="decision", asked='The agent asks about "New note".',
            state="answered", answered_at="2026-12-20T09:03:00Z"))
        self.assertEqual(rows["answer:ask:ask-0001:1"], {
            **common("answer:ask:ask-0001:1", T0 + 180.0, 5, 1, "answer", "2026-12-20T09:03:00Z", "author", "files"), "wait": "ask", "id": "ask-0001",
            "turn": 1, "answer": "text", "words": "the plus button at the bottom", "asked_again": True})
        self.assertEqual(rows["wait:ask:ask-0001:2"], wait_row(
            "wait:ask:ask-0001:2", T0 + 200.0, "2026-12-20T09:03:20+00:00", "author", "files", form="ask_back",
            asked="Do you mean the round button in the bottom corner?", state="answered", answered_at="2026-12-20T09:04:10Z"))
        self.assertEqual({k: rows["answer:ask:ask-0001:2"][k] for k in ("answer", "words", "asked_again")},
                         {"answer": "text", "words": "yes, the round one", "asked_again": False})
        self.assertEqual(rows["wait:ask:ask-0001:3"], wait_row(
            "wait:ask:ask-0001:3", T0 + 270.0, "2026-12-20T09:04:30+00:00", "author", "files", form="confirm",
            asked="You mean the New note button, item 1.", state="answered", answered_at="2026-12-20T09:05:30Z"))
        self.assertEqual({k: rows["answer:ask:ask-0001:3"][k] for k in ("at", "answer", "words", "asked_again")},
                         {"at": "2026-12-20T09:05:30Z", "answer": "confirm", "words": None, "asked_again": False})

    def test_an_open_ask(self) -> None:
        """AC-CN1.38 (ADR 0032): an open ask is one wait with what is asked and its page's address, and says whether anything answers there."""
        expected = wait_row("wait:ask:ask-0001:1", T0 + 69.6, "2026-12-20T09:01:09.600Z", "author", "events", form="decision",
                            asked='The agent asks about "New note" and "Welcome".', address="http://127.0.0.1:49301/", served=True)
        self.assertEqual(self.rows("app-ask-open")["wait:ask:ask-0001:1"], expected)
        self.assertEqual(self.rows("app-ask-open", no)["wait:ask:ask-0001:1"], {**expected, "served": False})
        self.assertEqual(self.waits("app-ask-open"), ["wait:ask:ask-0001:1"])
        self.assertEqual(self.rows("skill-path-ask-open")["wait:ask:ask-0001:1"], wait_row(
            "wait:ask:ask-0001:1", T0 + 69.0, "2026-12-20T09:01:09+00:00", "author", "files", form="signed",
            asked='The agent asks about "the editor": The screen with the Title field is the editor.', address="http://127.0.0.1:49302/", served=True))

    def test_a_review(self) -> None:
        """AC-CN1.39 (ADR 0032): an open review is one wait with the number of things to review; a decided one is answered and has the decision as its answer."""
        expected = wait_row("wait:review:review:1", T0 + 79.6, "2026-12-20T09:01:19.600Z", "author", "events",
                            asked="3 things to review before the script is used.", address="http://127.0.0.1:49310/", served=True)
        self.assertEqual(self.rows("app-review-open")["wait:review:review:1"], expected)
        self.assertEqual(self.waits("app-review-open"), ["wait:review:review:1"])
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-review-open", pathlib.Path(temp))
            (run_dir / "review-decision.json").write_text(json.dumps({
                "decision": "reject", "reviewer": "a reviewer", "decisions": [], "reason": "the tip is not part of the test",
                "token_sha256": "c" * 64, "answered_at": "2026-12-20T09:10:00Z"}), encoding="utf-8")
            rows = by_key(project.project(run_dir, yes))
            self.assertEqual(rows["wait:review:review:1"], {**expected, "address": None, "served": False, "state": "answered", "answered_at": "2026-12-20T09:10:00Z"})
            self.assertEqual(rows["answer:review:review:1"], {
                **common("answer:review:review:1", T0 + 600.0, 5, 1, "answer", "2026-12-20T09:10:00Z", "author", "files"), "wait": "review", "id": "review",
                "turn": 1, "answer": "reject", "words": "the tip is not part of the test", "asked_again": False})
            self.assertNotIn("a reviewer", json.dumps(list(rows.values())))

    def test_an_approval(self) -> None:
        """AC-CN1.39 (ADR 0032): the intake's approval is a wait: from the files while the form is served and no intake is there, and from the rows of a runner-made run."""
        self.assertEqual(self.rows("intake-waiting")["wait:approval:glance:1"], {**wait_row(
            "wait:approval:glance:1", 0.0, None, "intake", "files", asked="The intake is ready to check and approve.",
            address="http://127.0.0.1:49200/", served=True), "order": [0.0, 24, 1]})
        self.assertEqual(self.rows("runner-made")["wait:approval:glance:1"], wait_row(
            "wait:approval:glance:1", T0 + 0.5, "2026-12-20T09:00:00.500Z", "intake", "events", asked="The intake is ready to check and approve.",
            state="answered", answered_at="2026-12-20T09:00:06.100Z"))
        self.assertEqual(self.waits("runner-made"), ["wait:approval:glance:1"])
        self.assertEqual(self.waits("app-pass"), [])

    def test_the_two_waits_read_from_the_files_alone(self) -> None:
        """AC-CN1.39 (ADR 0032): a needed walkthrough and the retry page are waits read from the files alone; the retry wait is there only while its page answers."""
        sentence = "A walkthrough is needed before the Author stage. It is done by the skill path."
        self.assertEqual(self.rows("walkthrough-needed")["wait:walkthrough_needed:walkthrough:1"], wait_row(
            "wait:walkthrough_needed:walkthrough:1", T0 + 20.0, "2026-12-20T09:00:20Z", "resolve", "files", asked=sentence,
            address="http://127.0.0.1:49400/", served=True))
        self.assertEqual(self.waits("walkthrough-needed"), ["wait:walkthrough_needed:walkthrough:1"])
        self.assertEqual(self.rows("skill-path-authored")["wait:walkthrough_needed:walkthrough:1"], wait_row(
            "wait:walkthrough_needed:walkthrough:1", T0 + 20.0, "2026-12-20T09:00:20Z", "resolve", "files", asked=sentence,
            state="answered", answered_at="2026-12-20T09:00:55Z"))
        rows = self.rows("retry-waiting")
        self.assertEqual(rows["wait:retry_choice:retry:1"], wait_row(
            "wait:retry_choice:retry:1", T0 + 6.0, "2026-12-20T09:00:06Z", "intake", "files",
            asked="The device couldn't be reached. Choose retry or stop on the intake's page.", address="http://127.0.0.1:49500/", served=True))
        self.assertEqual(rows["stage:intake"]["state"], "needs_you")
        self.assertEqual(self.waits("retry-waiting", no), [])
        self.assertEqual(self.rows("retry-waiting", no)["stage:intake"]["state"], "running")

    def test_an_address_is_checked_against_the_loopback_pattern(self) -> None:
        """AC-CN1.37 (ADR 0032): a page's address that is not this Mac's own, with a port and nothing after it, is left out of the row and is never asked."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-ask-open", pathlib.Path(temp))
            asked: list[str] = []
            for address, kept in (("http://127.0.0.1:49301/", True), ("http://localhost:49301/", True), ("http://127.0.0.1:49301/form?token=abc", False),
                                  ("http://example.test:49301/", False), ("https://127.0.0.1:49301/", False), ("http://127.0.0.1:99999/", False),
                                  ("http://127.0.0.1:0/", False), ("http://127.0.0.1:49301", False), ("http://127.0.0.1:4930１/", False),
                                  ("http://127.0.0.1:49301/\n", False), ("http://127.0.0.1.example.test:49301/", False), (7, False)):
                (run_dir / "asks" / "ask-0001.server.json").write_text(json.dumps({"url": address, "port": 49301, "pid": 1}), encoding="utf-8")
                del asked[:]
                wait = by_key(project.project(run_dir, lambda a: asked.append(a) or True))["wait:ask:ask-0001:1"]
                self.assertEqual((wait["address"], wait["served"], asked), (address, True, [address]) if kept else (None, False, []), address)

    def test_the_real_probe_asks_this_mac_only(self) -> None:
        """AC-CN1.38 (ADR 0032): the server's own probe says a page answers while something listens at its port on this Mac, and asks nothing for another address."""
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]
            self.assertTrue(project.page_answers(f"http://127.0.0.1:{port}/"))
            self.assertTrue(project.page_answers(f"http://localhost:{port}/"))
        self.assertFalse(project.page_answers(f"http://127.0.0.1:{port}/"))
        self.assertFalse(project.page_answers(f"http://example.test:{port}/"))

    def test_no_token_file_is_read(self) -> None:
        """AC-CN1.6 (ADR 0032): the projection opens no token file, nothing under runner-checkpoint, no .env file and nothing under a secrets folder."""
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            for name in bench.FOLDERS:
                run_dir = bench.copy_of(name, root)
                (run_dir / ".env").write_text("PLANTED=made-up\n", encoding="utf-8")
                (run_dir / "secrets").mkdir()
                (run_dir / "secrets" / "planted.json").write_text("{}", encoding="utf-8")
            del OPENED[:]
            WATCHING[0] = True
            try:
                for name in bench.FOLDERS:
                    project.project(root / name, yes)
            finally:
                WATCHING[0] = False
            seen = [path for path in OPENED if path.startswith(str(root))]
            self.assertTrue(any(path.endswith("run-events.jsonl") for path in seen), "the hook saw nothing")
            for path in seen:
                parts = pathlib.Path(path).relative_to(root).parts
                self.assertFalse(path.endswith(".token") or ".env" in parts or "secrets" in parts or "runner-checkpoint" in parts, path)
            self.assertFalse([path for path in seen if "runner-stop" in path])


def ending_row(time: float, at: str, stage: str, src: str, **own: object) -> dict:
    return {**common("ending", time, 9, 0, "ending", at, stage, src), "reason": None, "class": None, "rules": [], **own}


class Endings(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.copies = bench.Copies()
        cls.runs = cls.copies.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.copies.__exit__(None, None, None)

    def rows(self, name: str) -> dict[str, dict]:
        return by_key(project.project(self.runs / name, yes))

    def test_each_ending_fixture(self) -> None:
        """AC-CN5.9, AC-CN5.10 (ADR 0032): each fixture that ended gives one ending row with DR-CN5's kind, word and sentence, last of its rows; a run still going gives none."""
        self.assertEqual(self.rows("app-failed-cap")["ending"], ending_row(
            T0 + 1860.0, "2026-12-20T09:31:00.000Z", "author", "events", ending="failed", word="FAILED", reason="max_turns", **{"class": "cap"},
            words="the model reached its limit of turns", sentence="Failed in Author: the model reached its limit of turns."))
        self.assertEqual(self.rows("app-infra")["ending"], ending_row(
            T0 + 120.0, "2026-12-20T09:02:00.000Z", "author", "events", ending="infra", word="STOPPED", reason="device_lost", **{"class": "infra"},
            words="the device stopped answering",
            sentence="Stopped in Author: the device stopped answering. Not the test's fault. Don't start more runs until it's fixed."))
        self.assertEqual(self.rows("app-crashed")["ending"], ending_row(
            T0 + 90.0, "2026-12-20T09:01:30.000Z", "author", "events", ending="crashed", word="CRASHED", reason="runner_error", **{"class": "runner"},
            words="the runner stopped on an error", sentence="Crashed in Author: the runner stopped on an error. See the log."))
        self.assertEqual(self.rows("app-refused")["ending"], ending_row(
            T0 + 60.14, "2026-12-20T09:01:00.140Z", "author", "events", ending="refused", word="NOT STARTED", reason="entry_check_failed",
            **{"class": "contract"}, rules=["author.entry.fresh"], words="the run folder isn't ready for this stage (author.entry.fresh)",
            sentence="Not started: the run folder isn't ready for this stage (author.entry.fresh). No model call was made. Fix it and start again."))
        self.assertEqual(self.rows("app-pass")["ending"], ending_row(
            T0 + 181.0, "2026-12-20T09:03:01Z", "report", "files", ending="pass", word="PASS", words="PASS", sentence="Run finished: PASS."))
        self.assertEqual(self.rows("app-replay-failed")["ending"], ending_row(
            T0 + 181.0, "2026-12-20T09:03:01Z", "replay", "files", ending="failed", word="FAILED", words="step 3 of 6 failed",
            sentence="Failed in Replay: step 3 of 6 failed."))
        made = self.rows("runner-made")["ending"]
        self.assertEqual((made["ending"], made["at"], made["src"], made["sentence"]), ("pass", "2026-12-20T09:01:53.000Z", "events", "Run finished: PASS."))
        for name in bench.FOLDERS:
            rows = self.rows(name)
            ended = name in ("app-pass", "app-failed-cap", "app-infra", "app-crashed", "app-refused", "app-replay-failed", "runner-made")
            self.assertEqual("ending" in rows, ended, name)
            self.assertEqual(list(rows)[-1] == "ending", ended, name)

    def test_a_code_outside_the_map(self) -> None:
        """AC-CN1.18 (ADR 0032): a stage that ended with a reason code outside the map is a failed ending that shows the code itself, never the word "unknown"."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-failed-cap", pathlib.Path(temp))
            change_lines(run_dir / "run-events.jsonl", lambda r: dict(r, reason="a_new_code") if r["type"] == "stage_ended" else r)
            rows = by_key(project.project(run_dir, yes))
            self.assertEqual((rows["ending"]["ending"], rows["ending"]["reason"], rows["ending"]["sentence"]),
                             ("failed", "a_new_code", "Failed in Author: reason code `a_new_code`."))
            self.assertEqual((rows["stage:author"]["state"], rows["stage:author"]["reason"]), ("failed", "a_new_code"))
            self.assertNotIn("unknown", json.dumps(rows["ending"]))
            change_lines(run_dir / "run-events.jsonl", lambda r: dict(r, reason="run_stopped") if r["type"] == "stage_ended" else r)
            ending = by_key(project.project(run_dir, yes))["ending"]
            self.assertEqual((ending["ending"], ending["word"], ending["sentence"]), ("stopped", "STOPPED BY YOU", "You stopped the run in Author."))

    def test_an_ending_read_from_the_files(self) -> None:
        """AC-CN5.9 (ADR 0032): with no events file, a failed Author stage's ending comes from its meta file, with the class the contract table gives its code."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-infra", pathlib.Path(temp))
            (run_dir / "run-events.jsonl").unlink()
            ending = by_key(project.project(run_dir, yes))["ending"]
            self.assertEqual({k: ending[k] for k in ("src", "stage", "ending", "reason", "class", "sentence")}, {
                "src": "files", "stage": "author", "ending": "infra", "reason": "device_lost", "class": "infra",
                "sentence": "Stopped in Author: the device stopped answering. Not the test's fault. Don't start more runs until it's fixed."})

    def test_a_verdict_that_is_neither_pass_nor_fail(self) -> None:
        """AC-CN5.9 (ADR 0032): a pass with a deviation is a pass under its own word, and any other verdict is shown as failed with the verdict's word."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-pass", pathlib.Path(temp))
            verdict = json.loads((run_dir / "verdict.json").read_text(encoding="utf-8"))
            for word, kind, sentence in (("PASS_WITH_DEVIATION", "pass", "Run finished: PASS_WITH_DEVIATION."),
                                         ("AMBER", "failed", "Failed in Replay: the verdict is AMBER."), ("FAIL", "failed", "Failed in Replay: the replay failed.")):
                (run_dir / "verdict.json").write_text(json.dumps(dict(verdict, verdict=word)), encoding="utf-8")
                ending = by_key(project.project(run_dir, yes))["ending"]
                self.assertEqual((ending["ending"], ending["sentence"]), (kind, sentence), word)

    def test_the_replay_rows(self) -> None:
        """AC-CN5.11 (ADR 0032): each step of a replay run is one row with its number of how many and pass or fail; a failed step has the cause the log gives."""
        rows = self.rows("app-replay-failed")
        self.assertEqual([key for key in rows if key.startswith("replay:")], [f"replay:1:{n}" for n in range(1, 7)])
        self.assertEqual(rows["replay:1:3"], {**common("replay:1:3", T0 + 100.0, 57, 3, "replay", None, "replay", "files"), "run": 1, "n": 3, "of": 6,
                                             "words": None, "result": "fail", "cause": "app", "screen": None})
        self.assertEqual(rows["replay:1:4"], {**common("replay:1:4", T0 + 100.0, 57, 4, "replay", None, "replay", "files"), "run": 1, "n": 4, "of": 6,
                                             "words": None, "result": "pass", "cause": None, "screen": None})
        self.assertEqual([rows[f"replay:1:{n}"]["result"] for n in range(1, 7)], ["pass", "pass", "fail", "pass", "pass", "pass"])
        self.assertEqual(len([key for key in self.rows("app-pass") if key.startswith("replay:")]), 6)
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("app-replay-failed", pathlib.Path(temp))
            line = json.loads((run_dir / "replay-log.jsonl").read_text(encoding="utf-8"))
            line["steps"][0]["amber"] = True
            (run_dir / "replay-log.jsonl").write_text(json.dumps(line) + "\n" + json.dumps(dict(line, run=2)) + "\n" + json.dumps({"run": 3, "refused": "no seal", "steps": []}) + "\n",
                                                      encoding="utf-8")
            rows = by_key(project.project(run_dir, yes))
            keys = [key for key in rows if key.startswith("replay:")]
            self.assertEqual(keys, [f"replay:{run}:{n}" for run in (1, 2) for n in range(1, 7)])
            self.assertEqual((rows["replay:1:1"]["result"], rows["replay:2:1"]["order"][2], rows["replay:2:3"]["cause"]), ("amber", 7, "app"))


ODD = (None, 7, "x", [1, "x", {}], {"a": [1]})


def odd_shapes(value: object):
    """A JSON value with one part at a time replaced by a value of another shape, two levels deep."""
    for odd in ODD:
        yield odd
    if isinstance(value, dict):
        for key in value:
            for odd in ODD:
                yield {**value, key: odd}
            if isinstance(value[key], dict):
                for inner in value[key]:
                    for odd in ODD:
                        yield {**value, key: {**value[key], inner: odd}}
            if isinstance(value[key], list) and value[key]:
                for odd in ODD:
                    yield {**value, key: [odd] + value[key][1:]}


class Damage(unittest.TestCase):
    def test_a_file_of_another_shape_raises_nothing(self) -> None:
        """AC-CN1.2 (ADR 0032): a file whose content has another shape than the projection expects leaves rows out, and no error reaches the caller."""
        tried, seen = 0, set()
        with tempfile.TemporaryDirectory() as temp:
            for name in ("app-ask-answered", "app-review-open", "runner-made", "skill-path-authored", "skill-path-ask-open", "retry-waiting"):
                run_dir = bench.copy_of(name, pathlib.Path(temp))
                for path in sorted(p for p in run_dir.rglob("*") if p.suffix in (".json", ".jsonl") and "runner-checkpoint" not in p.parts):
                    kept = path.read_text(encoding="utf-8")
                    lines = kept.splitlines() if path.suffix == ".jsonl" else [kept]
                    for index, line in enumerate(lines):
                        if (path.name, line) in seen:
                            continue  # the same line of the same file was tried in another folder
                        seen.add((path.name, line))
                        for shape in odd_shapes(json.loads(line)):
                            changed = lines[:index] + [json.dumps(shape)] + lines[index + 1:]
                            path.write_text("\n".join(changed) + "\n", encoding="utf-8")
                            rows = project.project(run_dir, yes)
                            json.dumps(rows)
                            self.assertEqual(rows[0]["key"], "run", f"{name}/{path.name}")
                            tried += 1
                    path.write_text(kept, encoding="utf-8")
                    for junk in ("", "{", "\x00\x01", "[1, 2", "nul"):
                        path.write_text(junk, encoding="utf-8")
                        project.project(run_dir, yes)
                    path.write_text(kept, encoding="utf-8")
        self.assertGreater(tried, 3000)


if __name__ == "__main__":
    unittest.main()
