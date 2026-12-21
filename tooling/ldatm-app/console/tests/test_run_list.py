#!/usr/bin/env python3
"""The run list and the run to open (spec ldatm-console, AC-CN0.6, AC-CN1.42, 1.44 to 1.46; ADR 0032).

Standard library only: python3 -B test_run_list.py. Every runs root is a temporary folder of copies of the fixture
folders and of small stand-in folders made here. The clock is handed in and stepped by hand.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys
import tempfile
import unittest

import bench

import limits
import project
import run_list
import server as srv
from test_publish import Clock, Counted, Probe

C1 = srv.C0_ROUTES + srv.C1_ROUTES
OPENED: list[str] = []
WATCHING = [False]


def watch(event: str, args: tuple) -> None:
    """An audit hook: while a test watches, every file opened and every folder listed is written down."""
    if WATCHING[0] and event in ("open", "os.scandir", "os.listdir") and args and isinstance(args[0], (str, bytes, os.PathLike)):
        OPENED.append(os.fsdecode(args[0]))


sys.addaudithook(watch)


def minute(n: int) -> str:
    """A start time: `n` minutes after the start of 2026-12-10, so a higher `n` is a newer run."""
    return f"2026-12-{10 + n // 1440:02d}T{n % 1440 // 60:02d}:{n % 60:02d}:00Z"


def stand_in(runs: pathlib.Path, name: str, n: int) -> pathlib.Path:
    """A run folder with an intake and nothing else: a run that is going, started at minute `n`."""
    run_dir = runs / name
    run_dir.mkdir()
    intake = {"run_id": name, "started_at": minute(n), "target": {"platform": "ios", "app_path": "/subjects/apps/Notes.app", "device_name": "iPhone 16", "platform_version": "18.0"}}
    (run_dir / "intake.json").write_text(json.dumps(intake), encoding="utf-8")
    return run_dir


def copy_as(runs: pathlib.Path, fixture: str, name: str, n: int | None) -> pathlib.Path:
    """A fixture folder copied under another name, started at minute `n` where it has an intake."""
    with tempfile.TemporaryDirectory() as temp:
        made = bench.copy_of(fixture, pathlib.Path(temp))
        os.rename(made, runs / name)
    intake = runs / name / "intake.json"
    if n is not None and intake.exists():
        held = json.loads(intake.read_text(encoding="utf-8"))
        intake.write_text(json.dumps({**held, "started_at": minute(n)}), encoding="utf-8")
    return runs / name


class Bench(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.runs = pathlib.Path(self.temp.name).resolve() / "runs"
        self.runs.mkdir()
        self.clock, self.probe, self.counted = Clock(), Probe(), Counted()
        self.list = run_list.RunList(self.runs, self.clock, self.probe, self.counted)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def again(self) -> dict:
        """The list as it is read after the five seconds have passed."""
        self.clock.step(limits.RUN_LIST_POLL_S)
        return self.list.listing()

    def ids(self, reply: dict, group: str | None = None) -> list[str]:
        return [entry["run_id"] for entry in reply["runs"] if group in (None, entry["group"])]


class Lines(Bench):
    def test_a_runs_line(self) -> None:
        """AC-CN1.44 (ADR 0032): a run's line holds its id, the app, the platform and device as its files name them, the stage and state, when it started, and whether it needs a person."""
        for name in ("app-ask-open", "app-pass", "app-author-running", "android-author-running", "skill-path-authored", "intake-waiting", "app-infra"):
            bench.copy_of(name, self.runs)
        lines = {entry["run_id"]: entry for entry in self.list.listing()["runs"]}
        self.assertEqual(lines["app-ask-open"], {
            "run_id": "app-ask-open", "app": "Notes.app", "platform": "ios", "device": "iPhone 16", "version": "18.0", "started_at": "2026-12-20T09:00:00Z",
            "stage": "author", "state": "needs_you", "group": "needs_you", "needs_you": True,
            "waits": [{"key": "wait:ask:ask-0001:1", "kind": "ask", "since": "2026-12-20T09:01:09.600Z"}], "waiting_since": "2026-12-20T09:01:09.600Z",
            "ending": None, "sentence": None, "unreadable": False})
        self.assertEqual(lines["app-pass"], {
            "run_id": "app-pass", "app": "Notes.app", "platform": "ios", "device": "iPhone 16", "version": "18.0", "started_at": "2026-12-20T09:00:00Z",
            "stage": "report", "state": "pass", "group": "ended", "needs_you": False, "waits": [], "waiting_since": None,
            "ending": "pass", "sentence": "Run finished: PASS.", "unreadable": False})
        self.assertEqual([lines["app-author-running"][key] for key in ("stage", "state", "group", "needs_you")], ["author", "running", "going", False])
        android = lines["android-author-running"]
        self.assertEqual((android["platform"], android["app"], android["stage"], android["state"]), ("android", "notes.apk", "author", "running"))
        self.assertEqual([lines["skill-path-authored"][key] for key in ("stage", "state", "group")], ["report", "waiting", "going"])
        self.assertEqual([lines["intake-waiting"][key] for key in ("app", "started_at", "stage", "state", "group", "waiting_since")],
                         [None, None, "intake", "needs_you", "needs_you", None])
        self.assertEqual(lines["intake-waiting"]["waits"], [{"key": "wait:approval:glance:1", "kind": "approval", "since": None}])
        infra = lines["app-infra"]
        self.assertEqual((infra["stage"], infra["state"], infra["group"], infra["ending"]), ("author", "infra", "ended", "infra"))
        self.assertEqual(infra["sentence"], "Stopped in Author: the device stopped answering. Not the test's fault. Don't start more runs until it's fixed.")
        for line in lines.values():
            self.assertEqual(sorted(line), sorted(run_list.BLANK))

    def test_an_ended_runs_sentence(self) -> None:
        """AC-CN5.9 (ADR 0032; CNR2): every ended fixture folder's line carries its ending's kind and sentence as the golden ending row gives them, unchanged; view-ending.test.mjs draws that line."""
        ended = {}
        for name in bench.FOLDERS:
            ending = next((row for row in json.loads((bench.GOLDEN / f"{name}.json").read_text(encoding="utf-8")) if row.get("kind") == "ending"), None)
            if ending is not None:
                ended[name] = ending
                bench.copy_of(name, self.runs)
        self.assertEqual(sorted(ended), ["app-crashed", "app-failed-cap", "app-infra", "app-pass", "app-refused", "app-replay-failed", "runner-made"])
        lines = {entry["run_id"]: entry for entry in self.list.listing()["runs"]}
        for name, ending in ended.items():
            line = lines[name]
            self.assertEqual((line["group"], line["stage"], line["ending"], line["sentence"]), ("ended", ending["stage"], ending["ending"], ending["sentence"]), name)

    def test_the_order(self) -> None:
        """AC-CN1.45 (ADR 0032): runs that need a person are first, then runs that are going, then ended runs, the newest first inside each."""
        for n, name in enumerate(bench.FOLDERS):
            copy_as(self.runs, name, name, n)
        reply = self.list.listing()
        self.assertEqual(reply["total"], len(bench.FOLDERS))
        self.assertEqual([entry["group"] for entry in reply["runs"]], ["needs_you"] * 6 + ["going"] * 5 + ["ended"] * 7)
        # The intake-waiting folder has no start time in any file: it is placed by when its files last changed, which is now.
        self.assertEqual(self.ids(reply, "needs_you"), ["intake-waiting", "retry-waiting", "walkthrough-needed", "skill-path-ask-open", "app-review-open", "app-ask-open"])
        self.assertEqual(self.ids(reply, "going"), ["damaged", "android-author-running", "skill-path-authored", "app-ask-answered", "app-author-running"])
        self.assertEqual(self.ids(reply, "ended"), ["runner-made", "app-replay-failed", "app-refused", "app-crashed", "app-infra", "app-failed-cap", "app-pass"])

    def test_one_hundred_and_every_run_that_waits(self) -> None:
        """AC-CN1.45 (ADR 0032): of 120 runs the list holds the newest 100 and the two older ones that need a person, those two first."""
        copy_as(self.runs, "app-ask-open", "old-ask", 1)
        copy_as(self.runs, "app-review-open", "old-review", 0)
        for n in range(2, 120):
            stand_in(self.runs, f"run-{n:03d}", n)
        reply = self.list.listing()
        self.assertEqual((reply["total"], len(reply["runs"])), (120, limits.RUNS_LISTED + 2))
        self.assertEqual(self.ids(reply)[:2], ["old-ask", "old-review"])
        self.assertEqual(self.ids(reply)[2:], [f"run-{n:03d}" for n in range(119, 19, -1)])
        # Both wait since the same time of day in their own files; the review's wait opened ten seconds after the ask's,
        # so it is the wait that opened most recently (AC-CN1.46 as decided 2026-12-21, CNR5).
        self.assertEqual(reply["open"], "old-review")

    def test_the_run_to_open(self) -> None:
        """AC-CN1.46 (ADR 0032; CNR5, decided 2026-12-21): the run to open is the one whose wait opened most recently; else the newest run that is going; else the newest run."""
        self.assertEqual(self.list.listing(), {"runs": [], "open": None, "total": 0})
        copy_as(self.runs, "app-pass", "ended-old", 1)
        copy_as(self.runs, "app-infra", "ended-new", 2)
        self.assertEqual(self.again()["open"], "ended-new")
        stand_in(self.runs, "going-old", 3)
        stand_in(self.runs, "going-new", 4)
        copy_as(self.runs, "app-crashed", "ended-newest", 5)
        self.assertEqual(self.again()["open"], "going-new")
        copy_as(self.runs, "app-review-open", "waits-since-0901-19", 0)
        self.assertEqual(self.again()["open"], "waits-since-0901-19")
        copy_as(self.runs, "walkthrough-needed", "waits-since-0900-20", 9)
        copy_as(self.runs, "intake-waiting", "waits-since-no-known-time", None)
        reply = self.again()
        self.assertEqual(reply["open"], "waits-since-0901-19", "the wait that opened most recently, not the longest wait, not the newest run and not one whose time is not known")
        self.assertEqual(self.ids(reply, "needs_you"), ["waits-since-no-known-time", "waits-since-0900-20", "waits-since-0901-19"])
        # A wait whose opening time no file gives is opened only when no wait's time is known.
        for name in ("waits-since-0900-20", "waits-since-0901-19"):
            os.rename(self.runs / name, self.runs.parent / name)
        self.assertEqual(self.again()["open"], "waits-since-no-known-time")

    def test_a_folder_that_cant_be_read(self) -> None:
        """AC-CN1.42 (ADR 0032): a run folder that can't be read is listed by its id as one that can't be read, and the list goes on."""
        copy_as(self.runs, "app-pass", "readable", 1)
        locked = copy_as(self.runs, "app-ask-open", "locked", 2)
        os.chmod(locked, 0)
        try:
            reply = self.list.listing()
        finally:
            os.chmod(locked, 0o700)  # so the temporary folder can be removed whatever the list did
        self.assertEqual(self.ids(reply), ["readable", "locked"])
        self.assertEqual(reply["runs"][1], {**run_list.BLANK, "run_id": "locked", "state": "unreadable", "group": "unreadable", "unreadable": True})
        self.assertEqual(reply["open"], "readable")
        reply = self.again()
        self.assertEqual([(entry["run_id"], entry["group"]) for entry in reply["runs"]], [("locked", "needs_you"), ("readable", "ended")])

    def test_a_folder_the_projection_cant_take(self) -> None:
        """AC-CN1.42 (ADR 0032): a run folder whose files make the projection fail is listed as one that can't be read, and the list goes on."""
        def failing(run_dir: pathlib.Path, answers) -> list[dict]:
            if run_dir.name == "odd":
                raise ValueError("text from a run: fixture-private-line")
            return project.project(run_dir, answers)

        copy_as(self.runs, "app-pass", "fine", 1)
        stand_in(self.runs, "odd", 2)
        reply = run_list.RunList(self.runs, self.clock, self.probe, failing).listing()
        self.assertEqual([(entry["run_id"], entry["state"]) for entry in reply["runs"]], [("fine", "pass"), ("odd", "unreadable")])
        self.assertNotIn("fixture-private-line", json.dumps(reply))

    def test_what_is_not_a_run(self) -> None:
        """AC-CN0.6 (ADR 0032): a file in the runs root, a link, and a folder whose name no run id may have are not runs: none is listed and none is opened."""
        made = copy_as(self.runs, "runner-made", "runner-made", 1)
        (self.runs / "runner.lock").write_text('{"pid": 1}', encoding="utf-8")
        (self.runs / "runner.lock.0a1b2c.stale").write_text("{}", encoding="utf-8")
        (self.runs / ".DS_Store").write_bytes(b"\x00")
        (self.runs / "has space").mkdir()
        (self.runs / "has$dollar").mkdir()
        (self.runs / ("long" * 60)).mkdir()
        os.symlink(made, self.runs / "a-link-to-a-run")
        outside = pathlib.Path(self.temp.name).resolve() / "outside-run"
        bench.copy_of("app-ask-open", outside)
        os.symlink(outside / "app-ask-open", self.runs / "a-link-outside")
        OPENED.clear()
        WATCHING[0] = True
        try:
            reply = self.list.listing()
        finally:
            WATCHING[0] = False
        self.assertEqual((self.ids(reply), reply["total"], reply["open"]), (["runner-made"], 1, "runner-made"))
        self.assertIn(str(made / "intake.json"), OPENED, "the watch itself works")
        for path in OPENED:
            inside = pathlib.Path(path)
            self.assertTrue(inside == self.runs or made in (inside, *inside.parents), path)
            self.assertNotIn("runner-checkpoint", inside.parts, path)
            self.assertNotEqual(inside.name, "runner-stop.json", path)
            self.assertFalse(inside.name.endswith(".token"), path)

    def test_the_list_is_read_every_five_seconds(self) -> None:
        """DR-CN13 (ADR 0032): the runs root is looked at again when five seconds have passed, and a run whose files did not change is not read again."""
        copy_as(self.runs, "app-pass", "first", 1)
        run_dir = stand_in(self.runs, "second", 2)
        self.assertEqual(self.ids(self.list.listing()), ["second", "first"])
        self.assertEqual(self.counted.calls, 2)
        stand_in(self.runs, "third", 3)
        self.clock.step(limits.RUN_LIST_POLL_S - 1)
        self.assertEqual(self.ids(self.list.listing()), ["second", "first"], "not looked at again yet")
        self.clock.step(1)
        self.assertEqual(self.ids(self.list.listing()), ["third", "second", "first"])
        self.assertEqual(self.counted.calls, 3, "only the new folder was read")
        (run_dir / "intake-approved.sha256").write_text("0" * 64, encoding="utf-8")
        self.assertEqual(self.again()["total"], 3)
        self.assertEqual(self.counted.calls, 4, "only the changed folder was read")
        os.rename(self.runs / "first", pathlib.Path(self.temp.name) / "moved-away")
        self.assertEqual(self.ids(self.again()), ["third", "second"])
        self.assertEqual(sorted(self.list.seen), ["second", "third"])

    def test_a_wait_whose_page_stops_answering(self) -> None:
        """AC-CN1.38 (ADR 0032): a run that needs a person only while its page answers leaves that group when the page stops, with no file changed."""
        copy_as(self.runs, "retry-waiting", "retry-waiting", 1)
        self.assertEqual([(e["group"], e["state"]) for e in self.list.listing()["runs"]], [("needs_you", "needs_you")])
        self.probe.says = False
        self.assertEqual([(e["group"], e["stage"], e["state"]) for e in self.again()["runs"]], [("going", "intake", "running")])
        self.probe.says = True
        self.assertEqual([(e["group"], e["waits"]) for e in self.again()["runs"]],
                         [("needs_you", [{"key": "wait:retry_choice:retry:1", "kind": "retry_choice", "since": "2026-12-20T09:00:06Z"}])])


class RunsRoute(unittest.TestCase):
    def test_the_runs_route(self) -> None:
        """DR-CN1 (ADR 0032): GET /api/runs gives the run list, how many runs there are, and the run to open."""
        with bench.Served(srv, routes=C1, answers=lambda address: False) as s:
            empty = s.ask("GET", "/api/runs")
            self.assertEqual((empty.status, empty.header("Content-Type"), empty.json()), (200, "application/json; charset=utf-8", {"runs": [], "open": None, "total": 0}))
        with bench.Served(srv, routes=C1, answers=lambda address: False) as s:
            copy_as(s.root / "runs", "app-pass", "app-pass", 1)
            copy_as(s.root / "runs", "app-ask-open", "app-ask-open", 2)
            (s.root / "runs" / "runner.lock").write_text("{}", encoding="utf-8")
            reply = s.ask("GET", "/api/runs").json()
            self.assertEqual(sorted(reply), ["open", "runs", "total"])
            self.assertEqual(([entry["run_id"] for entry in reply["runs"]], reply["open"], reply["total"]), (["app-ask-open", "app-pass"], "app-ask-open", 2))
            self.assertEqual([line.split(" ", 1)[1] for line in s.lines], ["runs 200"])
            self.assertEqual(s.ask("GET", "/api/runs/").json(), {"error": "not_found"})
            self.assertEqual(s.ask("POST", "/api/runs", {"Content-Type": "application/json"}, b"{}").json(), {"error": "method_refused"})

    def test_a_runs_root_that_is_not_there(self) -> None:
        """AC-CN1.42 (ADR 0032): with no runs root at all the list is empty, and no error reaches the page."""
        with bench.Served(srv, routes=C1) as s:
            os.rmdir(s.root / "runs")
            self.assertEqual(s.ask("GET", "/api/runs").json(), {"runs": [], "open": None, "total": 0})


if __name__ == "__main__":
    unittest.main()
