#!/usr/bin/env python3
"""The device view and the live pass-through (spec ldatm-console, AC-CN1.28, AC-CN1.33, AC-CN1.34, AC-CN5.26; DR-CN6; ADR 0032, FF-32.16).

Standard library only: python3 -B test_device_view.py. The device's stream is a stand-in server on 127.0.0.1,
written in `stand_in_stream.py`. No device, no driver and no real stream is started, and no test asks the port a
real stream uses: each hands in the port of its own stand-in, or one where nothing listens.
"""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import socket
import sys
import unittest

import bench

import device_view
import guard
import limits
import project
import server as srv
from stand_in_stream import BOUND_S, NAME, Stream, part, picture
from test_server import header_problems
from test_stream import Page, wait_for_streams

RUNNING = "app-author-running"
OTHER_KIND = "android-author-running"
CHECK_S = 0.02  # how often a viewer with no new picture is looked at, in these tests
QUIET_S = 0.2  # how long these tests let a look at a device's stream wait for its head
FOREIGN = "http://192.0.2.7:4723"  # an address kept for documents: nothing is ever sent to it
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
WRITE_EVENTS = {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "os.utime", "os.truncate", "os.link", "os.symlink", "shutil.copyfile",
                "tempfile.mkstemp", "tempfile.mkdtemp"}
WATCHING: list[bool] = []
WRITTEN: list[str] = []
CONNECTED: list[str] = []


def watch(event: str, args: tuple) -> None:
    """An audit hook: while a test watches, every file opened for writing and every address a socket connects to is written down."""
    if not WATCHING:
        return
    if event == "open" and len(args) > 2 and isinstance(args[2], int) and args[2] & WRITE_FLAGS:
        WRITTEN.append(f"open for writing {args[0]}")
    elif event in WRITE_EVENTS:
        WRITTEN.append(f"{event} {args[0] if args else ''}")
    elif event == "socket.connect" and len(args) > 1 and isinstance(args[1], tuple):
        CONNECTED.append(str(args[1][0]))


sys.addaudithook(watch)


def served(device: Stream | None = None, **parts) -> bench.Served:
    """A console server whose device port is the stand-in's, or one where nothing listens."""
    return bench.Served(srv, **{"device_port": device.port if device else 0, "device_wait_s": QUIET_S, "live_check_s": CHECK_S, **parts})


def parts_in(data: bytes) -> list[bytes]:
    """The pictures in what a viewer was sent, each checked to be one whole part in the console's own form."""
    found = []
    while data:
        head, sep, data = data.partition(b"\r\n\r\n")
        assert sep, f"a part with no end to its head: {head[:60]!r}"
        lines = head.split(b"\r\n")
        assert lines[0] == b"--" + device_view.BOUNDARY.encode("ascii") and lines[1] == b"Content-Type: image/jpeg" and len(lines) == 3, lines
        length = int(lines[2].removeprefix(b"Content-Length: "))
        assert len(data) >= length + 2 and data[length:length + 2] == b"\r\n", "a part that is shorter than it says"
        found.append(data[:length])
        data = data[length + 2:]
    return found


class Viewer(Page):
    """A page's end of the live route: the reply's head, then pictures as they come."""

    def __init__(self, s: bench.Served, run: str = RUNNING):
        super().__init__(s.port, f"/api/runs/{run}/live", bound_s=BOUND_S)

    def pictures(self, count: int) -> list[bytes]:
        while True:
            try:
                found = parts_in(self.buffer)
            except (AssertionError, ValueError):
                found = []  # a part is still on its way
            if len(found) >= count:
                return found
            self.more()


def closed_port() -> int:
    """A port of this Mac where nothing listens: one the system gave a socket that is closed again."""
    with socket.socket() as held:
        held.bind(("127.0.0.1", 0))
        return held.getsockname()[1]


def with_host(run_dir: pathlib.Path, address: str | None) -> None:
    """Change where a copied run's own intake says its device's driver is."""
    path = run_dir / "intake.json"
    intake = json.loads(path.read_text(encoding="utf-8"))
    if address is None:
        del intake["target"]["appium_url"]
    else:
        intake["target"]["appium_url"] = address
    path.write_text(json.dumps(intake), encoding="utf-8")


class Port(unittest.TestCase):
    """DR-CN6: the port and its adapters, from a run's own files."""

    def view(self, name: str, address: str | None = "keep", **parts) -> dict:
        with bench.Copies((name,)) as runs:
            if address != "keep":
                with_host(runs / name, address)
            return device_view.device_view(project.read(runs / name), **{"port": 0, "wait_s": QUIET_S, **parts})

    def test_nothing_listening_is_none_with_a_reason(self) -> None:
        """AC-CN1.28 (ADR 0032): with nothing listening for the device's screen, the device view is "none" with a reason in plain words, never an error."""
        for port in (0, closed_port()):
            view = self.view(RUNNING, port=port)
            self.assertEqual(view, {"mode": "none", "reason": device_view.NOT_LISTENING}, port)
        for reason in (device_view.NOT_LISTENING, device_view.NOT_THE_STREAM, device_view.NO_ADAPTER, device_view.NOT_THIS_MAC, device_view.NO_DEVICE):
            self.assertRegex(reason, r"^[A-Z][^<>{}\[\]:/]+\.$")

    def test_a_stream_on_this_mac(self) -> None:
        """DR-CN6 (ADR 0032): a run whose files name this Mac, with the driver's stream listening, gets the stream on 127.0.0.1 and the port it was handed."""
        with Stream() as device:
            self.assertEqual(self.view(RUNNING, port=device.port), {"mode": "stream", "host": "127.0.0.1", "port": device.port})
            self.assertTrue(device.wait_for(0, accepted=1), "the look closes its connection")
            self.assertEqual(bytes(device.received[0]), device_view.REQUEST)
            self.assertEqual(self.view(RUNNING, "http://localhost:4723", port=device.port)["mode"], "stream")

    def test_another_program_on_the_port(self) -> None:
        """DR-CN6 (ADR 0032): the stream is known by its `Server` reply header; any other program on the port gives "none"."""
        for device in (Stream(name="nginx"), Stream(head="HTTP/1.0 404 Not Found\r\nServer: " + NAME + "\r\n\r\n"), Stream(head="hello\r\n\r\n"), Stream(silent=True),
                       Stream(head="HTTP/1.0 200 OK\r\nServer: " + NAME + "\r\nContent-Type: text/html\r\n\r\n")):
            with device:
                view = self.view(RUNNING, port=device.port)
                self.assertEqual(view, {"mode": "none", "reason": device_view.NOT_THE_STREAM})
                self.assertTrue(device.wait_for(0, accepted=1), "the look closes its connection")

    def test_the_other_platform_gets_the_none_adapter(self) -> None:
        """AC-CN5.26 (ADR 0032): the platform stays behind the port: a run on a kind of device with no adapter gets "none" with its reason, and nothing is asked."""
        with Stream() as device:
            view = self.view(OTHER_KIND, port=device.port)
            self.assertEqual(view, {"mode": "none", "reason": device_view.NO_ADAPTER})
            self.assertEqual(device.accepted, 0)
        self.assertEqual(sorted(device_view.ADAPTERS), ["ios"])

    def test_a_run_that_names_another_host(self) -> None:
        """DR-CN6 (ADR 0032): an adapter may connect to 127.0.0.1 only: a run file that names another host gets "none", and no connection is made at all."""
        with Stream() as device:
            for address in (FOREIGN, "http://127.0.0.1.example.test:4723", "http://127.0.0.1@example.test:4723", "http://example.test:4723/127.0.0.1", "http://[::1]:4723",
                            "http://0.0.0.0:4723", "//127.0.0.1:4723", "127.0.0.1:4723", "", 4723, None):
                CONNECTED.clear(), WATCHING.append(True)
                try:
                    view = self.view(RUNNING, address, port=device.port)
                finally:
                    WATCHING.clear()
                self.assertEqual(view, {"mode": "none", "reason": device_view.NOT_THIS_MAC}, address)
                self.assertEqual(CONNECTED, [], address)
            self.assertEqual(device.accepted, 0)

    def test_a_run_with_no_device_named(self) -> None:
        """AC-CN1.2 (ADR 0032): a run whose files name no device yet gets "none" with a reason, and nothing is asked."""
        with Stream() as device, bench.Copies(("intake-waiting",)) as runs:
            view = device_view.device_view(project.read(runs / "intake-waiting"), port=device.port, wait_s=QUIET_S)
            self.assertEqual(view, {"mode": "none", "reason": device_view.NO_DEVICE})
            self.assertEqual(device.accepted, 0)

    def test_every_fixture_gets_one_shape(self) -> None:
        """DR-CN6 (ADR 0032): every adapter answers with the one shape, for every fixture folder, with a stream there and with none."""
        with Stream() as device, bench.Copies() as runs:
            for name in bench.FOLDERS:
                facts = project.read(runs / name)
                with_stream, without = device_view.device_view(facts, port=device.port, wait_s=QUIET_S), device_view.device_view(facts, port=0, wait_s=QUIET_S)
                self.assertEqual(without["mode"], "none", name)
                self.assertIn(with_stream["mode"], ("stream", "none"), name)
                for view in (with_stream, without):
                    self.assertEqual(sorted(view), ["host", "mode", "port"] if view["mode"] == "stream" else ["mode", "reason"], name)
            streams = [name for name in bench.FOLDERS if device_view.device_view(project.read(runs / name), port=device.port, wait_s=QUIET_S)["mode"] == "stream"]
            self.assertIn(RUNNING, streams)
            self.assertNotIn(OTHER_KIND, streams)
            self.assertNotIn("intake-waiting", streams)

    def test_a_run_that_isnt_running(self) -> None:
        """DR-CN6 (ADR 0032; CNR3, decided 2026-12-21): a run with an ending, or with no stage running or needing a person, gets "none" with its reason, though a stream is there, and nothing is asked."""
        not_running = ["app-crashed", "app-failed-cap", "app-infra", "app-pass", "app-refused", "app-replay-failed", "runner-made", "skill-path-authored"]
        self.assertEqual(device_view.NOT_RUNNING, "This run isn't running, so there is no live screen.")
        with Stream() as device, bench.Copies() as runs:
            for name in bench.FOLDERS:
                view = device_view.device_view(project.read(runs / name), port=device.port, wait_s=QUIET_S)
                if name in not_running:
                    self.assertEqual(view, {"mode": "none", "reason": device_view.NOT_RUNNING}, name)
                else:
                    self.assertNotEqual(view.get("reason"), device_view.NOT_RUNNING, name)
            self.assertEqual(device.accepted, len([name for name in bench.FOLDERS if name not in not_running and name not in (OTHER_KIND, "intake-waiting")]))
            self.assertEqual(device_view.device_view(project.read(runs / RUNNING), port=device.port, wait_s=QUIET_S)["mode"], "stream")

    def test_the_request_is_fixed(self) -> None:
        """AC-CN1.33 (ADR 0032): what the console sends the device's stream is one fixed request, written out in the module."""
        self.assertEqual(device_view.REQUEST, b"GET / HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n")
        self.assertEqual(device_view.SERVER_NAME, NAME)


class DeviceRoute(unittest.TestCase):
    """DR-CN1: `GET /api/runs/<run>/device`."""

    def test_nothing_listening(self) -> None:
        """AC-CN1.28 (ADR 0032): with nothing listening, GET …/device answers 200 with "none" and a reason, never an error."""
        with served() as s:
            bench.copy_of(RUNNING, s.root / "runs")
            reply = s.ask("GET", f"/api/runs/{RUNNING}/device")
            self.assertEqual((reply.status, reply.json()), (200, {"mode": "none", "reason": device_view.NOT_LISTENING}))
            self.assertEqual(header_problems(reply.headers), [])
            self.assertEqual(s.lines[-1].split()[1:], ["device", "200"])

    def test_the_reply_holds_no_host_and_no_port(self) -> None:
        """DR-CN6 (ADR 0032): the page gets `mode` and `reason` only: the reply holds no host and no port, with a stream and without."""
        with Stream() as device, served(device) as s, served() as none:
            for one in (s, none):
                bench.copy_of(RUNNING, one.root / "runs")
                bench.copy_of(OTHER_KIND, one.root / "runs")
            replies = [s.ask("GET", f"/api/runs/{RUNNING}/device"), none.ask("GET", f"/api/runs/{RUNNING}/device"), s.ask("GET", f"/api/runs/{OTHER_KIND}/device")]
            self.assertEqual(replies[0].json(), {"mode": "stream", "reason": None})
            self.assertEqual(replies[2].json(), {"mode": "none", "reason": device_view.NO_ADAPTER})
            for reply in replies:
                self.assertEqual(sorted(reply.json()), ["mode", "reason"])
                text = reply.text() + " ".join(f"{key}: {value}" for key, value in reply.headers)
                for word in ("127.0.0.1", "localhost", "host", "port", str(device.port), str(limits.DEVICE_SCREEN_PORT)):
                    self.assertNotIn(word, text.replace("Cross-Origin-Resource-Policy", ""))

    def test_a_run_that_names_another_host(self) -> None:
        """DR-CN6 (ADR 0032): for a run file that names another host, both routes refuse and the server connects to nothing."""
        with Stream() as device, served(device) as s:
            with_host(bench.copy_of(RUNNING, s.root / "runs"), FOREIGN)
            CONNECTED.clear(), WATCHING.append(True)
            try:
                view, live = s.ask("GET", f"/api/runs/{RUNNING}/device"), s.ask("GET", f"/api/runs/{RUNNING}/live")
            finally:
                WATCHING.clear()
            self.assertEqual((view.status, view.json()), (200, {"mode": "none", "reason": device_view.NOT_THIS_MAC}))
            self.assertEqual((live.status, live.json()), (404, {"error": "no_live_screen"}))
            self.assertEqual(device.accepted, 0)
            self.assertEqual(set(CONNECTED), {"127.0.0.1"}, "the test's own requests to the console, and nothing else")
            self.assertTrue(wait_for_streams(s, 0))

    def test_a_run_that_isnt_running(self) -> None:
        """DR-CN6 (ADR 0032; CNR3, decided 2026-12-21): an ended run, and one with no stage running or needing a person, get "none" from the device route and no stream from the live route, while the device's stream is there and watched."""
        with Stream() as device, served(device) as s:
            for name in (RUNNING, "app-pass", "skill-path-authored"):
                bench.copy_of(name, s.root / "runs")
            viewer = Viewer(s)
            self.assertTrue(device.wait_for(1))
            for run in ("app-pass", "skill-path-authored"):
                view, live = s.ask("GET", f"/api/runs/{run}/device"), s.ask("GET", f"/api/runs/{run}/live")
                self.assertEqual((view.status, view.json()), (200, {"mode": "none", "reason": device_view.NOT_RUNNING}), run)
                self.assertEqual((live.status, live.json()), (404, {"error": "no_live_screen"}), run)
            self.assertEqual(s.server.live.viewers, 1, "the running run's viewer only")
            self.assertEqual(s.ask("GET", f"/api/runs/{RUNNING}/device").json(), {"mode": "stream", "reason": None})
            viewer.close()
            self.assertTrue(device.wait_for(0))

    def test_a_run_that_is_not_there(self) -> None:
        """AC-CN0.6 (ADR 0032): both routes are behind the guard's run rule, and take GET only."""
        with Stream() as device, served(device) as s:
            bench.copy_of(RUNNING, s.root / "runs")
            for path in ("device", "live"):
                self.assertEqual(s.ask("GET", f"/api/runs/no-such-run/{path}").json(), {"error": "run_unknown"})
                self.assertEqual(s.ask("GET", f"/api/runs/{RUNNING}/{path}", host="console.evil.example").json(), {"error": "host_refused"})
                self.assertEqual(s.ask("POST", f"/api/runs/{RUNNING}/{path}", {"Content-Type": "application/json", "X-LDATm-Console": s.server.token}, b"{}").status, 405)
            self.assertEqual(device.accepted, 0)
            self.assertEqual([(route.method, route.stream) for route in srv.ROUTES if route.name in ("device", "live")], [("GET", False), ("GET", True)])


def pass_through_problems(live_of=None) -> list[str]:
    """FF-32.16's check: two viewers watch a stand-in stream through the console and leave, one after the other.

    Gives what is wrong: a file written, a second connection to the device, a connection kept after the last
    viewer left. `live_of` makes the pass-through a server uses; the console's own when it is None.
    """
    problems = []
    parts = {} if live_of is None else {"live": live_of(QUIET_S)}
    with Stream() as device, served(device, **parts) as s:
        bench.copy_of(RUNNING, s.root / "runs")
        WRITTEN.clear(), WATCHING.append(True)
        try:
            one, two = Viewer(s), Viewer(s)
            if (one.status, two.status) != (200, 200):
                return [f"the two viewers got {one.status} and {two.status}"]
            if not device.wait_for(1, accepted=1) or device.accepted != 1:
                problems.append(f"the console holds {len(device.open)} connections to the device for two viewers, of {device.accepted} made")
            shown = device.show(1)
            if one.pictures(1) != [shown] or two.pictures(1) != [shown]:
                problems.append("a viewer did not get the picture the device sent")
            one.close()
            again = device.show(2)
            if two.pictures(2) != [shown, again]:
                problems.append("the viewer that stayed did not get the next picture")
            if not wait_for_streams(s, 1) or not device.wait_for(1):
                problems.append("the device's connection did not stay while a viewer was left")
            two.close()
            if not wait_for_streams(s, 0):
                problems.append("a viewer's place was not given back")
            if not device.wait_for(0):
                problems.append("the stand-in still has a connection after the last viewer left")
        finally:
            WATCHING.clear()
        problems += [f"a file was written: {line}" for line in WRITTEN]
        if any(bytes(sent) != device_view.REQUEST for sent in device.received):
            problems.append("the device was sent something that is not the console's one request")
    return problems


class LiveRoute(unittest.TestCase):
    """DR-CN1: `GET /api/runs/<run>/live`."""

    def test_the_pass_through(self) -> None:
        """FF-32.16 (ADR 0032): the live pass-through writes no file, serves two viewers from one connection, and ends its connection to the device's port when the last viewer leaves (AC-CN1.34)."""
        self.assertEqual(pass_through_problems(), [])

    def test_the_pass_through_bad_example(self) -> None:
        """FF-32.16 (ADR 0032): the check fails on its bad example, a pass-through that saves each picture and keeps the device's connection."""
        spec = importlib.util.spec_from_file_location("leaky_pass", bench.BAD / "leaky_pass.py")
        bad = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bad)
        problems = pass_through_problems(bad.Live)
        self.assertEqual([line.split(":")[0] for line in problems], ["the stand-in still has a connection after the last viewer left", "a file was written", "a file was written"])

    def test_what_a_viewer_gets(self) -> None:
        """AC-CN1.34 (ADR 0032): a viewer gets the guard's headers, then picture bytes only, each as a part the console wrote itself."""
        with Stream() as device, served(device) as s:
            bench.copy_of(RUNNING, s.root / "runs")
            viewer = Viewer(s)
            self.assertEqual((viewer.status, viewer.header("Content-Type")), (200, f"multipart/x-mixed-replace; boundary={device_view.BOUNDARY}"))
            self.assertEqual(header_problems(viewer.headers), [])
            self.assertIsNone(viewer.header("Content-Length"))
            self.assertIsNone(viewer.header("Server-Timing"))
            self.assertTrue(device.wait_for(1))
            shown = []
            for number in (1, 2, 3):
                shown.append(device.show(number))
                self.assertEqual(viewer.pictures(number), shown)
            viewer.close()
            self.assertTrue(wait_for_streams(s, 0))
            got = viewer.buffer
            for word in (b"BoundaryString", b"Max-Age", b"Pragma", NAME.encode("ascii"), b"Content-type"):
                self.assertNotIn(word, got)
            self.assertEqual(s.lines[-1].split()[1:], ["live", "200"])

    def test_a_viewer_who_joins_late(self) -> None:
        """AC-CN1.34 (ADR 0032): a second viewer joins the one connection, and sees the picture that is on the screen now."""
        with Stream() as device, served(device) as s:
            bench.copy_of(RUNNING, s.root / "runs")
            one = Viewer(s)
            self.assertTrue(device.wait_for(1))
            first = device.show(1)
            self.assertEqual(one.pictures(1), [first])
            two = Viewer(s)
            self.assertEqual(two.pictures(1), [first])
            second = device.show(2)
            self.assertEqual((one.pictures(2), two.pictures(2)), ([first, second], [first, second]))
            self.assertEqual(device.accepted, 1)
            one.close(), two.close()
            self.assertTrue(device.wait_for(0))

    def test_a_third_viewer_is_refused(self) -> None:
        """AC-CN1.34 (ADR 0032): at most two viewers: a third is refused, whichever run it asks for, and is admitted once a place is given back."""
        with Stream() as device, served(device) as s:
            bench.copy_of(RUNNING, s.root / "runs")
            # A second run that is going (a person is asked): an ended run gets no live screen (CNR3, decided 2026-12-21).
            bench.copy_of("app-ask-open", s.root / "runs")
            one, two = Viewer(s), Viewer(s, "app-ask-open")
            self.assertEqual(s.server.live.viewers, limits.LIVE_VIEWERS)
            for run in (RUNNING, "app-ask-open"):
                third = s.ask("GET", f"/api/runs/{run}/live")
                self.assertEqual((third.status, third.json()), (429, {"error": "too_many_streams"}))
                self.assertEqual(header_problems(third.headers), [])
            self.assertEqual((s.server.live.viewers, device.accepted), (limits.LIVE_VIEWERS, 1))
            self.assertTrue(wait_for_streams(s, limits.LIVE_VIEWERS), "a refused viewer holds no stream's place either")
            one.close()
            self.assertTrue(wait_for_streams(s, 1))
            third = Viewer(s)
            self.assertEqual(third.status, 200)
            shown = device.show(1)
            self.assertEqual((two.pictures(1), third.pictures(1)), ([shown], [shown]))
            two.close(), third.close()
            self.assertTrue(device.wait_for(0))
            self.assertEqual(s.server.live.viewers, 0)

    def test_nothing_a_viewer_sends_reaches_the_device(self) -> None:
        """AC-CN1.33 (ADR 0032): view only: what a viewer sends, in its request or after it, never reaches the device's stream, and ends its own view."""
        with Stream() as device, served(device) as s:
            bench.copy_of(RUNNING, s.root / "runs")
            viewer = Page(s.port, f"/api/runs/{RUNNING}/live?tap=10,20", {"X-Tap": "10,20", "Cookie": "tap=1"}, bound_s=BOUND_S)
            self.assertEqual(viewer.status, 200)
            self.assertTrue(device.wait_for(1))
            viewer.conn.sendall(b"POST /tap HTTP/1.1\r\nHost: device\r\n\r\n{\"x\": 10}")
            try:
                rest = viewer.rest()
            except ConnectionResetError:
                rest = b""  # the server closed with the viewer's bytes unread: the system ends such a connection with a reset
            self.assertEqual(rest, b"", "a viewer that sends something is no viewer: its view ends")
            viewer.close()
            self.assertTrue(wait_for_streams(s, 0))
            self.assertTrue(device.wait_for(0))
            self.assertEqual([bytes(sent) for sent in device.received], [device_view.REQUEST])
            for word in (b"tap", b"POST", b"Cookie", b"10,20"):
                self.assertNotIn(word, bytes(device.received[0]))

    def test_a_place_is_given_back_however_a_viewer_ends(self) -> None:
        """AC-CN1.34 (ADR 0032): a viewer's place is given back when it leaves, when the device hangs up, and when the server closes."""
        with Stream() as device, served(device) as s:
            bench.copy_of(RUNNING, s.root / "runs")

            def nobody(why: str) -> None:
                self.assertTrue(wait_for_streams(s, 0), why)
                self.assertTrue(device.wait_for(0), why)
                self.assertEqual((s.server.live.viewers, s.server.live.feeds), (0, {}), why)

            viewer = Viewer(s)
            self.assertEqual(s.server.live.viewers, 1)
            viewer.close()
            nobody("the viewer left")

            viewer = Viewer(s)
            self.assertTrue(device.wait_for(1))
            shown = device.show(1)
            device.hang_up()
            self.assertEqual(parts_in(viewer.rest()), [shown], "the device hung up: the view ends after the last picture")
            viewer.close()
            nobody("the device hung up")

            viewer = Viewer(s)
            self.assertTrue(device.wait_for(1))
            s.server.closing = True
            self.assertEqual(viewer.rest(), b"", "the server closes")
            viewer.close()
            nobody("the server closed")
            s.server.closing = False

    def test_no_stream_to_show(self) -> None:
        """AC-CN1.28 (ADR 0032): with nothing listening, another program on the port, or a kind of device with no adapter, GET …/live answers 404 and holds no place."""
        with Stream(name="nginx") as other, served() as none, served(other) as wrong:
            for s in (none, wrong):
                bench.copy_of(RUNNING, s.root / "runs")
                bench.copy_of(OTHER_KIND, s.root / "runs")
                for run in (RUNNING, OTHER_KIND, RUNNING):
                    reply = s.ask("GET", f"/api/runs/{run}/live")
                    self.assertEqual((reply.status, reply.json()), (404, {"error": "no_live_screen"}), run)
                    self.assertEqual(header_problems(reply.headers), [])
                self.assertTrue(wait_for_streams(s, 0))
                self.assertEqual((s.server.live.viewers, s.server.live.feeds), (0, {}))
            self.assertTrue(other.wait_for(0, accepted=2))

    def test_what_is_not_a_picture_is_not_passed_on(self) -> None:
        """AC-CN1.34 (ADR 0032): picture bytes only: a part that is not a picture, or is longer than it may be, ends the view and no byte of it is passed on."""
        good = picture(1)
        bad_parts = (
            part(b"<html>private</html>", kind="text/html"),
            part(b"private bytes that start as no picture"),
            part(good, length="lots"),
            part(good, length=str(limits.LIVE_FRAME_BYTES + 1)),
            part(good, length="0"),
            b"--BoundaryString\r\nContent-type: image/jpeg\r\n\r\n" + good + b"\r\n\r\n",
            b"private: no part at all\r\n\r\n",
            b"--BoundaryString\r\n" + b"X-Private: 1\r\n" * 64 + b"\r\n",
            b"--BoundaryString\r\nContent-type: image/jpeg\r\nX-Private: " + b"p" * 5000 + b"\r\n\r\n",
        )
        with Stream() as device, served(device) as s:
            bench.copy_of(RUNNING, s.root / "runs")
            for number, sent in enumerate(bad_parts):
                viewer = Viewer(s)
                self.assertTrue(device.wait_for(1), number)
                device.send(part(good) + sent + part(picture(2)))
                got = viewer.rest()
                self.assertEqual(parts_in(got), [good], number)
                self.assertNotIn(b"rivate", got, number)
                viewer.close()
                self.assertTrue(wait_for_streams(s, 0), number)
                self.assertTrue(device.wait_for(0), number)

    def test_a_long_picture_in_small_pieces(self) -> None:
        """AC-CN1.34 (ADR 0032): a picture that comes in pieces is passed on whole, byte for byte."""
        body = picture(7, size=200_000)
        with Stream() as device, served(device) as s:
            bench.copy_of(RUNNING, s.root / "runs")
            viewer = Viewer(s)
            self.assertTrue(device.wait_for(1))
            whole = part(body)
            for at in range(0, len(whole), 30_000):
                device.send(whole[at:at + 30_000])
            self.assertEqual(viewer.pictures(1), [body])
            viewer.close()
            self.assertTrue(device.wait_for(0))

    def test_the_device_view_while_someone_watches(self) -> None:
        """DR-CN6 (ADR 0032): while the pass-through holds the stream, the device view answers from it and opens no second connection."""
        with Stream() as device, served(device) as s:
            bench.copy_of(RUNNING, s.root / "runs")
            viewer = Viewer(s)
            self.assertTrue(device.wait_for(1))
            self.assertEqual(s.ask("GET", f"/api/runs/{RUNNING}/device").json(), {"mode": "stream", "reason": None})
            self.assertEqual(device.accepted, 1)
            viewer.close()
            self.assertTrue(device.wait_for(0))
            self.assertEqual(s.ask("GET", f"/api/runs/{RUNNING}/device").json(), {"mode": "stream", "reason": None})
            self.assertTrue(device.wait_for(0, accepted=2))

    def test_the_servers_own_port_is_the_limits(self) -> None:
        """DR-CN6 (ADR 0032): a server that is handed no port uses the driver's own, 9100 on this Mac, and the two limits of the pass-through."""
        with bench.Served(srv, live=device_view.Live(QUIET_S)) as s:
            self.assertEqual(s.server.device_port, 0, "the tests' bench hands in a port where nothing listens")
        self.assertEqual((limits.DEVICE_SCREEN_PORT, limits.LIVE_VIEWERS), (9100, 2))
        defaults = srv.ConsoleServer.__init__.__kwdefaults__
        self.assertEqual((defaults["device_port"], defaults["device_wait_s"], defaults["live_check_s"]),
                         (limits.DEVICE_SCREEN_PORT, limits.DEVICE_PROBE_TIMEOUT_S, limits.RUN_POLL_MS / 1000))



class PortsAgain(unittest.TestCase):
    """AC-CN0.14's second reading: WHEN a person turns Live on, the server reads the ports again."""

    def test_turning_live_on_reads_the_ports(self) -> None:
        """AC-CN0.14 (ADR 0032): the page that turns Live on asks GET /api/health?ports=read, and the two commands run again; at most once in a few seconds."""
        from test_ports_notice import Runner
        from test_publish import Clock
        runner, clock = Runner("lsof-both-every-interface", "firewall-off"), Clock()
        with served(run=runner, clock=clock) as s:
            self.assertEqual(len(runner.asked), 2)
            self.assertEqual(s.ask("GET", "/api/health").json()["ports"]["state"], "open")
            self.assertEqual(len(runner.asked), 2, "a plain health request reads nothing again")
            runner.lsof = "lsof-both-this-mac"
            s.ask("GET", "/api/health?ports=read")
            self.assertEqual(len(runner.asked), 2, "the reading made at the start is less than a few seconds old, and stands")
            clock.step(limits.PORTS_READ_EVERY_S)
            again = s.ask("GET", "/api/health?ports=read")
            self.assertEqual((again.status, again.json()["ports"]["state"], len(runner.asked)), (200, "closed", 4))
            s.ask("GET", "/api/health?ports=read")
            self.assertEqual(len(runner.asked), 4, "asked again at once: the reading of a moment ago stands")
            clock.step(limits.PORTS_READ_EVERY_S)
            s.ask("GET", "/api/health?ports=read")
            self.assertEqual(len(runner.asked), 6)
            for query in ("?ports=again", "?ports=read&ports=read", "?other=read"):
                clock.step(limits.PORTS_READ_EVERY_S)
                self.assertEqual(s.ask("GET", "/api/health" + query).status, 200)
                self.assertEqual(len(runner.asked), 6, query)


if __name__ == "__main__":
    unittest.main()
