#!/usr/bin/env python3
"""Saved screens by name, kept inside their run folder, and marker boxes in percent (spec ldatm-console, AC-CN0.7, AC-CN1.30; ADR 0032).

Standard library only: python3 -B test_screens.py. Every test works on a copy of a fixture folder. A file a test
puts outside a run folder is in the same temporary folder, and an audit hook writes down every file the server
opens, so a test can show that a refused file was never opened.
"""
from __future__ import annotations

import os
import pathlib
import sys
import tempfile
import unittest

import bench
import pictures

import project
import screens
import server as srv

C1 = srv.C0_ROUTES + srv.C1_ROUTES
RUNNING = "app-author-running"
FIRST = "observe-0001.png"
REFUSED = (404, {"error": "file_refused"})
OPENED: list[str] = []
WATCHING = [False]


def watch(event: str, args: tuple) -> None:
    """An audit hook: while a test watches, every file opened is written down."""
    if WATCHING[0] and event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
        OPENED.append(os.path.realpath(os.fsdecode(args[0])))


sys.addaudithook(watch)


class Watch:
    """`with Watch() as opened:` gives the real path of every file opened inside the block."""

    def __enter__(self) -> list[str]:
        OPENED.clear()
        WATCHING[0] = True
        return OPENED

    def __exit__(self, *exc: object) -> None:
        WATCHING[0] = False


def yes(address: str) -> bool:
    return True


def by_key(rows: list[dict]) -> dict[str, dict]:
    return {row["key"]: row for row in rows}


class Boxes(unittest.TestCase):
    def test_a_box_worked_by_hand(self) -> None:
        """AC-CN1.30 (ADR 0032): a marker's box is four percentages of the picture, worked from the element's box and the screen's."""
        # A button 60 by 44 points at (310, 760), on a screen 390 by 844: 310/390, 760/844, 60/390, 44/844.
        self.assertEqual(screens.percent({"x": 310.0, "y": 760.0, "width": 60.0, "height": 44.0}, (0.0, 0.0, 390.0, 844.0)),
                         {"left": 79.487, "top": 90.047, "width": 15.385, "height": 5.213})
        # A screen that doesn't start at zero: the element's place is taken from the screen's own corner.
        self.assertEqual(screens.percent({"x": 150, "y": 300, "width": 100, "height": 50}, (100.0, 200.0, 400.0, 800.0)),
                         {"left": 12.5, "top": 12.5, "width": 25.0, "height": 6.25})
        # The whole screen.
        self.assertEqual(screens.percent({"x": 0, "y": 0, "width": 390, "height": 844}, (0.0, 0.0, 390.0, 844.0)),
                         {"left": 0.0, "top": 0.0, "width": 100.0, "height": 100.0})

    def test_no_box_where_none_can_be_worked_out(self) -> None:
        """AC-CN1.30 (ADR 0032): an element with no box, an empty one, or one that is not wholly on the screen gets no marker, and no value is made up."""
        screen = (0.0, 0.0, 390.0, 844.0)
        for bounds in (None, {}, [], "310,760,60,44", 7, {"x": 310, "y": 760, "width": 60}, {"x": 310, "y": 760, "width": 0, "height": 44},
                       {"x": 310, "y": 760, "width": 60, "height": -1}, {"x": -1, "y": 760, "width": 60, "height": 44},
                       {"x": 350, "y": 760, "width": 60, "height": 44}, {"x": 310, "y": 820, "width": 60, "height": 44},
                       {"x": "wide", "y": 760, "width": 60, "height": 44}, {"x": [310], "y": 760, "width": 60, "height": 44},
                       {"x": float("nan"), "y": 760, "width": 60, "height": 44}, {"x": 310, "y": 760, "width": float("inf"), "height": 44}):
            self.assertIsNone(screens.percent(bounds, screen), bounds)
        self.assertIsNone(screens.percent({"x": 310, "y": 760, "width": 60, "height": 44}, None))

    def test_the_screens_size_from_a_page_source(self) -> None:
        """AC-CN1.30 (ADR 0032): the screen's size is the box of the first element of the page source that has one, however the source writes a box."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of(RUNNING, pathlib.Path(temp).resolve())
            pictures.page_source("phone", run_dir, "sources/observe-0001.xml")
            pictures.page_source("tablet", run_dir, "sources/observe-0003.xml")
            self.assertEqual(screens.screen_box(run_dir, "observe-0001.xml"), (0.0, 0.0, 390.0, 844.0))
            self.assertEqual(screens.screen_box(run_dir, "observe-0003.xml"), (0.0, 0.0, 1600.0, 2560.0))
            for text in ("", "not a page source", "<a><b/></a>", '<a x="0" y="0" width="0" height="844"/>', '<a x="0" y="0" width="wide" height="844"/>',
                         '<a bounds="[0,0][0,2560]"/>', '<a bounds="0,0,1600,2560"/>', '<?xml version="1.0" encoding="no-such"?><a x="0" y="0" width="390" height="844"/>',
                         '<a x="0" y="0" width="nan" height="844"/>',
                         '<!DOCTYPE a [<!ENTITY big "390">]><a x="0" y="0" width="&big;" height="844"/>'):
                (run_dir / "sources" / "observe-0009.xml").write_text(text, encoding="utf-8")
                self.assertIsNone(screens.screen_box(run_dir, "observe-0009.xml"), text)
            self.assertIsNone(screens.screen_box(run_dir, "no-such.xml"))
            self.assertIsNone(screens.screen_box(run_dir, "../intake.json"))

    def test_a_steps_box(self) -> None:
        """DR-CN4 (ADR 0032): an act's row holds its target's box in percent, from the step file's box and the page source of the screen it was seen on."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of(RUNNING, pathlib.Path(temp).resolve())
            before = by_key(project.project(run_dir, yes))
            self.assertEqual([before[key]["box"] for key in ("step:1", "step:2", "step:3", "step:4")], [None] * 4, "no page source, no box")
            pictures.page_source("phone", run_dir, "sources/observe-0001.xml")
            rows = by_key(project.project(run_dir, yes))
            self.assertEqual(rows["step:2"]["target"], {"id": "c2", "text": "New note"})
            self.assertEqual(rows["step:2"]["box"], {"left": 79.487, "top": 90.047, "width": 15.385, "height": 5.213})
            self.assertEqual([rows[key]["box"] for key in ("step:1", "step:3", "step:4")], [None] * 3, "an observe has no target; step 4's screen has no page source")
            self.assertEqual({k: v for k, v in rows["step:2"].items() if k != "box"}, {k: v for k, v in before["step:2"].items() if k != "box"})
            self.assertNotIn("XCUIElementType", str(rows), "a row never holds a page source")

    def test_a_steps_box_on_a_screen_in_pixels(self) -> None:
        """AC-CN5.26 (ADR 0032): the same box rule gives a tablet's marker from a page source that writes a box as two corners."""
        with tempfile.TemporaryDirectory() as temp:
            run_dir = bench.copy_of("android-author-running", pathlib.Path(temp).resolve())
            pictures.page_source("tablet", run_dir)
            act = [row for row in project.project(run_dir, yes) if row["kind"] == "step" and row["verb"] == "act"][0]
            # A button 160 by 120 pixels at (1380, 2360), on a screen 1600 by 2560: 86.25, 92.1875, 10 and 4.6875 percent.
            self.assertEqual(act["box"], {"left": 86.25, "top": 92.188, "width": 10.0, "height": 4.688})

    def test_a_page_source_that_leads_outside_is_not_opened(self) -> None:
        """AC-CN0.7 (ADR 0032): a page source that is a link to a file outside the run's `sources` folder gives no box, and is not opened."""
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp).resolve()
            run_dir = bench.copy_of(RUNNING, root / "runs")
            outside = pictures.page_source("phone", root / "outside", "elsewhere.xml")
            os.symlink(outside, run_dir / "sources" / "observe-0001.xml")
            with Watch() as opened:
                rows = by_key(project.project(run_dir, yes))
            self.assertIsNone(rows["step:2"]["box"])
            self.assertNotIn(str(outside), opened)
            self.assertIn(str(run_dir / "author-steps.jsonl"), opened, "the watch itself works")


def served(**parts) -> bench.Served:
    return bench.Served(srv, **{"routes": C1, **parts})


class ScreenRoute(unittest.TestCase):
    def ask(self, s: bench.Served, name: str, run: str = RUNNING) -> tuple[int, object]:
        reply = s.ask("GET", f"/api/runs/{run}/screen/{name}")
        return reply.status, reply.json() if reply.header("Content-Type").startswith("application/json") else reply.body

    def test_a_screen_a_row_names(self) -> None:
        """DR-CN1 (ADR 0032): GET /api/runs/<run>/screen/<name> gives a saved screen a row of the run names, as a picture."""
        with served() as s:
            run_dir = bench.copy_of(RUNNING, s.root / "runs")
            for name in (FIRST, "observe-0003.png"):
                reply = s.ask("GET", f"/api/runs/{RUNNING}/screen/{name}")
                self.assertEqual((reply.status, reply.header("Content-Type"), reply.header("X-Content-Type-Options")), (200, "image/png", "nosniff"))
                self.assertEqual(reply.body, (run_dir / "sources" / name).read_bytes())
                self.assertEqual(reply.header("Content-Length"), str(len(reply.body)))
            self.assertEqual({line.split(" ", 1)[1] for line in s.lines}, {"screen 200"})

    def test_the_ways_around(self) -> None:
        """AC-CN0.7 (ADR 0032): `..`, an absolute name, an encoded separator, a name that differs only by case and a file no row names are each refused, and none is opened."""
        with served() as s:
            run_dir = bench.copy_of(RUNNING, s.root / "runs")
            bench.copy_of("app-pass", s.root / "runs")
            (run_dir / "sources" / "extra.png").write_bytes((run_dir / "sources" / FIRST).read_bytes())
            pictures.page_source("phone", run_dir)
            secret = s.root / "outside.png"
            secret.write_bytes((run_dir / "sources" / FIRST).read_bytes())
            refused_by_the_route = (
                "..", "%2e%2e", "..%2F..%2Fintake.json", "..%2Fsources%2Fobserve-0001.png", "%2E%2E%2Fintake.json", "..%5Cintake.json",  # `..`
                "%2Fetc%2Fhosts", f"%2F{str(secret).lstrip('/').replace('/', '%2F')}", "%2F%2Fetc%2Fhosts",  # an absolute name
                "sources%2Fobserve-0001.png", "sources%252Fobserve-0001.png", "observe-0001.png%2F", "observe-0001.png%00", "observe-0001.png%00.png",  # an encoded separator, and an end
                "%6fbserve-0001.png", "observe-0001%2Epng", "observe-0001.png%20", "observe-0001.png;x", "observe-0001.png.", "observe-0001.png:Zone",  # the name written another way
                "OBSERVE-0001.PNG", "Observe-0001.png", "observe-0001.PNG",  # a name that differs only by case
                "extra.png", "observe-0001.xml", "intake.json", "author-steps.jsonl", "observe-0002.png", ".png", "a.png",  # a file no row names
            )
            with Watch() as opened:
                for name in refused_by_the_route:
                    self.assertEqual(self.ask(s, name), REFUSED, name)
                # A name with a real separator is not this route's path at all: the guard answers before any route runs.
                for name in ("../../intake.json", "/etc/hosts", "sources/observe-0001.png", "a/../observe-0001.png", ""):
                    self.assertEqual(self.ask(s, name), (404, {"error": "not_found"}), name)
                # A screen of another run, by that run's name or by this one's.
                self.assertEqual(self.ask(s, "observe-0003.png", run="app-pass"), REFUSED)
                self.assertEqual(self.ask(s, FIRST, run="no-such-run"), (404, {"error": "run_unknown"}))
                self.assertEqual(self.ask(s, FIRST, run=".."), (404, {"error": "run_unknown"}))
            self.assertEqual([path for path in opened if path.lower().endswith(".png") or path == str(secret) or path.endswith("/hosts")], [], "no refused file was opened")
            self.assertIn(str(run_dir / "author-steps.jsonl"), opened, "the watch itself works")
            self.assertEqual(self.ask(s, FIRST)[0], 200, "the name itself is served")

    def test_a_link_that_leads_outside(self) -> None:
        """AC-CN0.7 (ADR 0032): a screen a row names that is a link to a file outside the run folder answers 404 file_refused, and no byte of the file is read."""
        with served() as s:
            run_dir = bench.copy_of(RUNNING, s.root / "runs")
            other = bench.copy_of("app-pass", s.root / "runs")
            good = (run_dir / "sources" / FIRST).read_bytes()
            outside = s.root / "outside.png"
            outside.write_bytes(good)
            (s.root / "outside-sources").mkdir()
            (s.root / "outside-sources" / FIRST).write_bytes(good)
            (run_dir / "kept.png").write_bytes(good)
            leads_to = {
                "a file outside the runs root": outside,
                "another run's screen": other / "sources" / FIRST,
                "a file of the run that is not a screen": run_dir / "intake.json",
                "a picture of the run that is not in its sources folder": run_dir / "kept.png",
                "a token file": s.root / "runs" / "app-ask-open-token",
                "nothing": s.root / "no-such-file.png",
                "itself": run_dir / "sources" / FIRST,
            }
            (s.root / "runs" / "app-ask-open-token").write_text("made-up-form-token-not-a-secret", encoding="utf-8")
            for what, target in leads_to.items():
                os.remove(run_dir / "sources" / FIRST)
                os.symlink(target, run_dir / "sources" / FIRST)
                with Watch() as opened:
                    self.assertEqual(self.ask(s, FIRST), REFUSED, what)
                self.assertNotIn(str(target), opened, what)
            # A link in a link, and a link by a relative name.
            os.remove(run_dir / "sources" / FIRST)
            os.symlink(outside, run_dir / "sources" / "hop.png")
            os.symlink("hop.png", run_dir / "sources" / FIRST)
            self.assertEqual(self.ask(s, FIRST), REFUSED)
            os.remove(run_dir / "sources" / FIRST)
            os.symlink("../../../outside.png", run_dir / "sources" / FIRST)
            with Watch() as opened:
                self.assertEqual(self.ask(s, FIRST), REFUSED)
            self.assertNotIn(str(outside), opened)
            # A second name for a file outside, which is no link and can't be followed: refused by its count of names.
            os.remove(run_dir / "sources" / FIRST)
            os.link(outside, run_dir / "sources" / FIRST)
            with Watch() as opened:
                self.assertEqual(self.ask(s, FIRST), REFUSED)
            self.assertEqual([path for path in opened if path.endswith(".png")], [])
            # The whole `sources` folder as a link to a folder outside.
            os.remove(run_dir / "sources" / FIRST)
            os.rename(run_dir / "sources", run_dir / "sources-kept")
            os.symlink(s.root / "outside-sources", run_dir / "sources")
            with Watch() as opened:
                self.assertEqual(self.ask(s, FIRST), REFUSED)
            self.assertEqual([path for path in opened if path.endswith(".png")], [])
            # A link that stays inside the run's own sources folder is a screen of the run, and is served.
            os.remove(run_dir / "sources")
            os.rename(run_dir / "sources-kept", run_dir / "sources")
            (run_dir / "sources" / "real.png").write_bytes(good)
            os.symlink("real.png", run_dir / "sources" / FIRST)
            self.assertEqual(self.ask(s, FIRST), (200, good))

    def test_a_named_screen_that_is_not_a_picture(self) -> None:
        """AC-CN1.27 (ADR 0032): a screen a row names that is missing, is a folder, or does not start as a picture answers 404 file_refused."""
        with served() as s:
            run_dir = bench.copy_of(RUNNING, s.root / "runs")
            bench.copy_of("damaged", s.root / "runs")
            self.assertEqual(self.ask(s, FIRST, run="damaged"), REFUSED, "the damaged folder names a screen it doesn't have")
            path = run_dir / "sources" / FIRST
            for content in (b"", b"<html><script>alert(1)</script></html>", b"\x89PNG", b"GIF89a" + b"\x00" * 32):
                path.write_bytes(content)
                self.assertEqual(self.ask(s, FIRST), REFUSED, content)
            os.remove(path)
            self.assertEqual(self.ask(s, FIRST), REFUSED, "missing")
            path.mkdir()
            self.assertEqual(self.ask(s, FIRST), REFUSED, "a folder")


if __name__ == "__main__":
    unittest.main()
