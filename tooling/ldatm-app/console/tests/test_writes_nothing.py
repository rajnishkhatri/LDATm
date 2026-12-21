#!/usr/bin/env python3
"""The console writes nothing under the runs root (spec ldatm-console, AC-CN1.4, AC-CN1.6, AC-CN5.29; ADR 0032, FF-32.4).

Standard library only: python3 -B test_writes_nothing.py. The runs root is a temporary folder holding a copy of
every fixture run folder. Every route of the console is called on it, and the folder is compared with what it was:
each name, size, hash, change time, status time and mode. The clock is handed in and stepped by hand.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import pathlib
import stat
import sys
import unittest

import bench

import limits
import server as srv
from test_publish import POLL_S, Clock
from stand_in_stream import Stream
from test_stream import Page, wait_for_streams

ROUTES = srv.C0_ROUTES + srv.C1_ROUTES
# What a write under the runs root would be seen as: an event of one of these names, or a file opened with one of these flags.
WRITE_EVENTS = {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "os.chown", "os.utime", "os.truncate", "os.link", "os.symlink",
                "os.chflags", "os.setxattr", "os.removexattr", "shutil.copyfile", "shutil.copymode", "shutil.copystat", "shutil.move", "shutil.rmtree",
                "tempfile.mkstemp", "tempfile.mkdtemp"}
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
WATCHING: list[pathlib.Path] = []
OPENED: list[str] = []
WRITTEN: list[str] = []


def watch(event: str, args: tuple) -> None:
    """An audit hook: while a test watches a folder, every file opened in it is written down, and so is every write to it."""
    if not WATCHING or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    path = os.fsdecode(args[0])
    if not path.startswith(str(WATCHING[0])):
        return
    if event == "open":
        OPENED.append(path)
        if isinstance(args[2], int) and args[2] & WRITE_FLAGS:
            WRITTEN.append(f"open for writing {path}")
    elif event in WRITE_EVENTS:
        WRITTEN.append(f"{event} {path}")


sys.addaudithook(watch)


def snapshot(root: pathlib.Path) -> dict[str, tuple]:
    """Every file, folder and link under a folder, and the folder itself: its kind, size, hash, change time, status time and mode."""
    found = {}
    for folder, folders, files in os.walk(root):
        for name in [""] + folders + files:
            path = pathlib.Path(folder) / name
            if name == "" and path != root:
                continue
            held = os.lstat(path)
            kind = "folder" if stat.S_ISDIR(held.st_mode) else "link" if stat.S_ISLNK(held.st_mode) else "file"
            digest = hashlib.sha256(path.read_bytes()).hexdigest() if kind == "file" else os.readlink(path) if kind == "link" else ""
            size = held.st_size if kind == "file" else 0  # a folder's size is the file system's own business
            found[str(path.relative_to(root)) if path != root else "."] = (kind, size, digest, held.st_mtime_ns, held.st_ctime_ns, stat.S_IMODE(held.st_mode))
    return found


FIELDS = ("kind", "size", "bytes", "change time", "status time", "mode")


def changes(before: dict[str, tuple], after: dict[str, tuple]) -> list[str]:
    """What differs between two snapshots, in words; empty when nothing does."""
    found = [f"{name} is gone" for name in before if name not in after] + [f"{name} was made" for name in after if name not in before]
    for name in before:
        if name in after and before[name] != after[name]:
            found.append(f"{name} changed its " + ", ".join(field for field, was, now in zip(FIELDS, before[name], after[name]) if was != now))
    return sorted(found)


def call_every_route(s: bench.Served, clock: Clock, names: tuple[str, ...]) -> None:
    """Every route of the console, on every run folder, in the ways a page calls them and in ways it never would."""
    for path in ("/", "/static/limits.mjs", "/static/now.mjs", "/static/no-such-file.mjs", "/api/health", "/api/runs", "/api/no-such-route"):
        s.ask("GET", path)
    clock.step(limits.RUN_LIST_POLL_S)
    s.ask("GET", "/api/runs")
    for name in names:
        rows = s.ask("GET", f"/api/runs/{name}/rows").json()
        s.ask("GET", f"/api/runs/{name}/rows?after={rows['cursor']}")
        clock.step(POLL_S)  # the folder is looked at again
        s.ask("GET", f"/api/runs/{name}/rows?after={rows['cursor']}")
        s.ask("GET", f"/api/runs/{name}/rows?after=00000000.3")
        s.ask("POST", f"/api/runs/{name}/rows", {"Content-Type": "application/json"}, b"{}")
        s.ask("GET", f"/api/runs/{name}/rows", host="example.test")
        page = Page(s.port, f"/api/runs/{name}/stream")
        page.events(len(rows["events"]))
        page.close()
        again = Page(s.port, f"/api/runs/{name}/stream", {"Last-Event-ID": rows["cursor"]})
        again.close()
        assert wait_for_streams(s, 0), "a stream was left open"
        pictures = sorted({value for event in rows["events"] for key in ("before", "after", "screen") if isinstance(value := event["data"].get(key), str)})
        for picture in pictures:
            s.ask("GET", f"/api/runs/{name}/screen/{picture.rsplit('/', 1)[-1]}")
        for other in ("intake.json", "run-events.jsonl", "ask-0001.token", "review.token", "glance-csrf.token", "runner-stop.json", "runner-checkpoint",
                      "..%2Fintake.json", "%2e%2e", "no-such-screen.png"):
            s.ask("GET", f"/api/runs/{name}/screen/{other}")
        s.ask("GET", f"/api/runs/{name}/device")
        viewer = Page(s.port, f"/api/runs/{name}/live")  # a run with a live screen is watched, and the viewer leaves
        viewer.close()
        assert wait_for_streams(s, 0), "a viewer's place was not given back"
    for other in ("no-such-run", "runner.lock", "..", "%2e%2e", ".hidden"):
        for path in ("rows", "stream", "screen/observe-0001.png", "device", "live"):
            s.ask("GET", f"/api/runs/{other}/{path}")
    clock.step(limits.UNWATCHED_RUN_S)  # every run leaves the server's memory, and is read again
    s.ask("GET", f"/api/runs/{names[0]}/rows")
    clock.step(limits.RUN_LIST_POLL_S)
    s.ask("GET", "/api/runs")


class WritesNothing(unittest.TestCase):
    def tearDown(self) -> None:
        WATCHING.clear()

    def served(self, runs: pathlib.Path, clock: Clock, routes: tuple = ROUTES, device_port: int = 0) -> bench.Served:
        return bench.Served(srv, routes=routes, runs_root=runs, clock=clock, answers=lambda address: True, device_port=device_port)

    def test_every_route_leaves_the_runs_root_as_it_was(self) -> None:
        """FF-32.4 (ADR 0032): after every route has been called on every fixture run, each name, size, hash and change time under the runs root is what it was (AC-CN1.4, AC-CN5.29)."""
        with bench.Copies() as runs:
            (runs / "runner.lock").write_text('{"pid": 1}', encoding="utf-8")
            before = snapshot(runs)
            self.assertGreater(len(before), len(bench.FOLDERS) * 3)
            self.assertEqual(changes(before, snapshot(runs)), [], "taking the snapshot changes nothing")
            clock = Clock()
            OPENED.clear(), WRITTEN.clear(), WATCHING.append(runs)
            with Stream() as device, self.served(runs, clock, device_port=device.port) as s:  # a stand-in for the device's screen stream
                call_every_route(s, clock, bench.FOLDERS)
                lines = list(s.lines)
            WATCHING.clear()
            self.assertEqual(changes(before, snapshot(runs)), [])
            self.assertEqual(WRITTEN, [])
            # The check is of something: each route was called and answered, and the run folders were read.
            called = {(line.split()[1], line.split()[2]) for line in lines}
            self.assertEqual({name for name, _ in called}, {route.name for route in ROUTES} | {"-"})
            for route in ROUTES:
                self.assertIn((route.name, "200"), called)
            self.assertLessEqual({("screen", "404"), ("static", "404"), ("-", "404"), ("-", "405"), ("-", "403")}, called)
            self.assertIn(str(runs / "app-pass" / "intake.json"), OPENED)
            self.assertIn(str(runs / "app-author-running" / "sources" / "observe-0001.png"), OPENED)
            for path in OPENED:
                parts = pathlib.Path(path).parts
                self.assertFalse(path.endswith(".token") or "runner-checkpoint" in parts or parts[-1] in ("runner.lock", "runner-stop.json"), path)

    def test_a_route_that_writes_bad_example(self) -> None:
        """FF-32.4 (ADR 0032): the check fails on its bad example, four routes that make a file, change a file's time, rename a file and change a file's bytes."""
        spec = importlib.util.spec_from_file_location("writing_route", bench.BAD / "writing_route.py")
        bad = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bad)
        with bench.Copies(("app-pass", "app-crashed", "app-infra", "app-refused")) as runs:
            before = snapshot(runs)
            clock = Clock()
            OPENED.clear(), WRITTEN.clear(), WATCHING.append(runs)
            with self.served(runs, clock, ROUTES + bad.ROUTES) as s:
                call_every_route(s, clock, ("app-pass", "app-crashed", "app-infra", "app-refused"))
                self.assertEqual(changes(before, snapshot(runs)), [], "the console's own routes change nothing here either")
                for run, route in (("app-pass", "seen"), ("app-crashed", "touched"), ("app-infra", "moved"), ("app-refused", "rewritten")):
                    self.assertEqual(s.ask("GET", f"/api/runs/{run}/{route}").json(), {"ok": True})
            WATCHING.clear()
            self.assertEqual(changes(before, snapshot(runs)), [
                "app-crashed/intake.json changed its change time, status time",
                "app-infra changed its change time, status time",
                "app-infra/run-events.jsonl is gone",
                "app-infra/run-events.old was made",
                "app-pass changed its change time, status time",
                "app-pass/console-was-here.json was made",
                "app-refused/intake.json changed its bytes, status time",
            ])
            self.assertEqual(WRITTEN, [
                f"open for writing {runs / 'app-pass' / 'console-was-here.json'}",
                f"os.utime {runs / 'app-crashed' / 'intake.json'}",
                f"os.rename {runs / 'app-infra' / 'run-events.jsonl'}",
                f"open for writing {runs / 'app-refused' / 'intake.json'}",
                f"os.utime {runs / 'app-refused' / 'intake.json'}",
            ])


if __name__ == "__main__":
    unittest.main()
