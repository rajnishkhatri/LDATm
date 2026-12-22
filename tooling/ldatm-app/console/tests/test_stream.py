#!/usr/bin/env python3
"""The stream: ids, a page that comes back, the comment line and the cap (spec ldatm-console, AC-CN0.8, AC-CN1.10, 1.13, 1.14; ADR 0032).

Standard library only: python3 -B test_stream.py. The frames are stepped by hand with a handed-in clock. Over the
wire a test reads what is already there and closes. One test, and only one, waits on the real clock: AC-CN1.13's
row within a second, with a cap of two seconds.
"""
from __future__ import annotations

import dataclasses
import json
import select
import socket
import threading
import time
import unittest

import bench

import guard
import limits
import project
import publish
import server as srv
from test_publish import A_NEW_TURN, MARK, POLL_S, RUNNING, Bench, Clock, append_line, rows_of
from test_server import header_problems

C1 = srv.C0_ROUTES + srv.C1_ROUTES
BOUND_S = 5  # how long a test lets a read or a wait hang before it fails; nothing waits this long when the code is right
REAL_TIME_CAP_S = 2  # AC-CN1.13's one real-time test


def events_in(data: bytes) -> list[dict]:
    """The frames of a stream's bytes: each an event with its id, name and data, or a comment."""
    found = []
    for block in data.decode("utf-8").split("\n\n"):
        if not block:
            continue
        if block.startswith(":"):
            found.append({"comment": block[1:].strip()})
            continue
        fields = dict(line.split(": ", 1) for line in block.split("\n"))
        event = {"event": fields["event"], "data": json.loads(fields["data"])}
        found.append({"id": fields["id"], **event} if "id" in fields else event)
    return found


class Page:
    """A page's end of a stream, over a socket of its own: the request, the reply's head, then frames as they come."""

    def __init__(self, port: int, path: str, headers: dict[str, str] | None = None, bound_s: float = BOUND_S):
        self.conn = socket.create_connection(("127.0.0.1", port), timeout=bound_s)
        lines = [f"GET {path} HTTP/1.1", f"Host: 127.0.0.1:{port}"] + [f"{key}: {value}" for key, value in (headers or {}).items()]
        self.conn.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("ascii"))
        self.buffer = b""
        while b"\r\n\r\n" not in self.buffer:
            self.more()
        head, _, self.buffer = self.buffer.partition(b"\r\n\r\n")
        first, *rest = head.decode("latin-1").split("\r\n")
        self.status = int(first.split()[1])
        self.headers = [tuple(part.strip() for part in line.split(":", 1)) for line in rest]

    def more(self) -> None:
        chunk = self.conn.recv(65536)
        if not chunk:
            raise EOFError("the stream ended")
        self.buffer += chunk

    def header(self, name: str) -> str | None:
        return next((value for key, value in self.headers if key.lower() == name.lower()), None)

    def events(self, count: int) -> list[dict]:
        """The next `count` frames, read as they come."""
        while self.buffer.count(b"\n\n") < count:
            self.more()
        blocks = self.buffer.split(b"\n\n")
        self.buffer = b"\n\n".join(blocks[count:])
        return events_in(b"\n\n".join(blocks[:count]) + b"\n\n")

    def rest(self) -> bytes:
        """Everything up to the end of the reply, for a reply that is not a stream."""
        while True:
            try:
                self.more()
            except EOFError:
                return self.buffer

    def close(self) -> None:
        self.conn.close()


def served(**parts) -> bench.Served:
    return bench.Served(srv, **{"routes": C1, **parts})


def wait_for_streams(s: bench.Served, count: int) -> bool:
    """Wait until the server holds `count` streams. The server says so itself when a place is given back: nothing here sleeps."""
    with s.server.streams:
        return s.server.streams.wait_for(lambda: s.server.open_streams == count, timeout=BOUND_S)


class Frames(Bench):
    def frames(self, cursor: str | None, goes_on=lambda: True):
        def pause(seconds: float) -> bool:
            self.clock.step(seconds)
            return goes_on()

        return publish.frames(self.publisher, RUNNING, cursor, self.clock, pause)

    def test_the_frames_of_a_run(self) -> None:
        """DR-CN1 (ADR 0032): a stream sends `reset`, then each row as an event whose id is the cursor after it."""
        run_dir = self.copy(RUNNING)
        expected = project.project(run_dir, lambda address: True)
        stream = self.frames(None)
        first = next(stream)
        self.assertEqual(first, b"event: reset\ndata: {}\n\n")
        got = [next(stream) for _ in expected]
        self.assertTrue(got[0].startswith(f"id: {MARK}.1\nevent: row\ndata: {{\"key\":\"run\",".encode()), got[0][:80])
        events = events_in(b"".join(got))
        self.assertEqual([event["id"] for event in events], [f"{MARK}.{n}" for n in range(1, len(expected) + 1)])
        self.assertEqual(rows_of(events), expected)
        self.assertEqual([first] + got, [publish.frame(event) for event in self.publisher.after(RUNNING, None).events])

    def test_a_page_that_comes_back(self) -> None:
        """AC-CN1.10 (ADR 0032): a page that reconnects with the id of the last event it saw gets only the rows published after it."""
        run_dir = self.copy(RUNNING)
        whole = self.publisher.after(RUNNING, None)
        append_line(run_dir / project.EVENTS_FILE, A_NEW_TURN)
        self.clock.step(POLL_S)
        stream = self.frames(f"{MARK}.12")
        later = events_in(b"".join(next(stream) for _ in range(6)))
        self.assertEqual([event["id"] for event in later], [f"{MARK}.{n}" for n in range(13, 19)])
        self.assertEqual([event["data"]["key"] for event in later], [e["data"]["key"] for e in whole.events[13:]] + ["turn:16", "stage:replay", "stage:report"])
        self.assertEqual(next(stream), publish.KEEP_ALIVE, "nothing more is sent but the comment line")

    def test_a_row_while_the_stream_is_open(self) -> None:
        """AC-CN1.13 (ADR 0032): a line that lands while a stream is open is sent at the next step of the poll, by a handed-in clock."""
        run_dir = self.copy(RUNNING)
        stream = self.frames(None)
        count = len(self.publisher.after(RUNNING, None).events)
        for _ in range(count):
            next(stream)
        landed = self.clock()
        append_line(run_dir / project.EVENTS_FILE, A_NEW_TURN)
        event = events_in(next(stream))[0]
        self.assertEqual((event["data"]["key"], event["id"]), ("turn:16", f"{MARK}.{count}"))
        self.assertLessEqual(self.clock() - landed, POLL_S)

    def test_the_comment_line(self) -> None:
        """AC-CN1.14 (ADR 0032): while it has nothing else to send, a stream sends a comment line every 15 seconds, and no sooner."""
        run_dir = self.copy(RUNNING)
        stream = self.frames(None)
        for _ in self.publisher.after(RUNNING, None).events:
            next(stream)
        said = self.clock()
        self.assertEqual(next(stream), b": keep-alive\n\n")
        self.assertEqual(self.clock() - said, limits.STREAM_COMMENT_S)
        self.assertEqual(next(stream), b": keep-alive\n\n")
        self.assertEqual(self.clock() - said, 2 * limits.STREAM_COMMENT_S)
        # A row is something else to send: the 15 seconds are counted from it.
        self.clock.step(limits.STREAM_COMMENT_S - 2 * POLL_S)
        append_line(run_dir / project.EVENTS_FILE, A_NEW_TURN)
        self.assertEqual(events_in(next(stream))[0]["event"], "row")
        for _ in range(2):
            next(stream)
        sent = self.clock()
        self.assertEqual(next(stream), b": keep-alive\n\n")
        self.assertEqual(self.clock() - sent, limits.STREAM_COMMENT_S)

    def test_the_stream_ends_when_the_page_goes(self) -> None:
        """AC-CN1.14 (ADR 0032): a stream ends at the first step where its pause says the page has gone."""
        self.copy(RUNNING)
        there = [True]
        stream = self.frames(None, lambda: there[0])
        for _ in self.publisher.after(RUNNING, None).events:
            next(stream)
        there[0] = False
        self.assertEqual(list(stream), [])

    def test_a_frame_is_one_event(self) -> None:
        """DR-CN4 (ADR 0032): text from a run with line ends in it stays inside one `data` line, so it can't start an event of its own."""
        text = "one\n\nevent: reset\ndata: {}\n\ntwo\r\nthree\u2028four"
        frame = publish.frame({"id": f"{MARK}.1", "event": "row", "data": {"key": "turn:1", "text": text}})
        self.assertEqual(frame.count(b"\n"), 4)
        self.assertNotIn(b"\r", frame)
        self.assertEqual(events_in(frame), [{"id": f"{MARK}.1", "event": "row", "data": {"key": "turn:1", "text": text}}])


class OverTheWire(unittest.TestCase):
    def test_the_stream_route(self) -> None:
        """DR-CN1 (ADR 0032): GET /api/runs/<run>/stream answers 200 as server-sent events, with DR-CN2's headers and no length."""
        with served() as s:
            run_dir = bench.copy_of(RUNNING, s.root / "runs")
            expected = project.project(run_dir, lambda address: True)
            page = Page(s.port, f"/api/runs/{RUNNING}/stream")
            try:
                self.assertEqual((page.status, page.header("Content-Type"), page.header("Content-Length")), (200, "text/event-stream; charset=utf-8", None))
                self.assertEqual(header_problems(page.headers), [])
                events = page.events(1 + len(expected))
            finally:
                page.close()
            self.assertEqual(events[0], {"event": "reset", "data": {}})
            self.assertEqual(rows_of(events), expected)
            self.assertEqual([event["id"] for event in events[1:]], [f"{s.server.start_mark}.{n}" for n in range(1, len(expected) + 1)])
            self.assertTrue(wait_for_streams(s, 0))
            self.assertEqual([line.split(" ", 1)[1] for line in s.lines], ["stream 200"])

    def test_a_page_that_comes_back_over_the_wire(self) -> None:
        """AC-CN1.10 (ADR 0032): over the wire, `Last-Event-ID` gets only the later rows; another start's id gets `reset` and every row."""
        with served() as s:
            bench.copy_of(RUNNING, s.root / "runs")
            mark, path = s.server.start_mark, f"/api/runs/{RUNNING}/stream"
            whole = s.ask("GET", f"/api/runs/{RUNNING}/rows").json()["events"]
            for headers, query, expected in (
                ({"Last-Event-ID": f"{mark}.12"}, "", whole[13:]),
                ({}, f"?after={mark}.12", whole[13:]),
                ({"Last-Event-ID": f"{mark}.14"}, f"?after={mark}.2", whole[15:]),
                ({"Last-Event-ID": "deadbeef.12"}, "", whole),
                ({"Last-Event-ID": "12"}, "", whole),
            ):
                page = Page(s.port, path + query, headers)
                try:
                    self.assertEqual(page.events(len(expected)), expected, (headers, query))
                finally:
                    page.close()
            self.assertTrue(wait_for_streams(s, 0))

    def test_the_ninth_stream_is_refused(self) -> None:
        """AC-CN0.8 (ADR 0032): with eight streams open the next one answers 429 too_many_streams, and a stream that ends gives its place back."""
        with served() as s:
            bench.copy_of(RUNNING, s.root / "runs")
            path = f"/api/runs/{RUNNING}/stream"
            pages = [Page(s.port, path) for _ in range(limits.OPEN_STREAMS)]
            try:
                self.assertEqual([page.status for page in pages], [200] * limits.OPEN_STREAMS)
                self.assertEqual(s.server.open_streams, limits.OPEN_STREAMS)
                ninth = s.ask("GET", path)
                self.assertEqual((ninth.status, ninth.json(), header_problems(ninth.headers)), (429, {"error": "too_many_streams"}, []))
                self.assertEqual(s.server.open_streams, limits.OPEN_STREAMS, "a refused stream takes no place")
                self.assertEqual(s.ask("GET", f"/api/runs/{RUNNING}/rows").status, 200, "the cap is on streams only")
                pages.pop().close()
                self.assertTrue(wait_for_streams(s, limits.OPEN_STREAMS - 1))
                pages.append(Page(s.port, path))
                self.assertEqual((pages[-1].status, s.server.open_streams), (200, limits.OPEN_STREAMS))
            finally:
                for page in pages:
                    page.close()
            self.assertTrue(wait_for_streams(s, 0))

    def test_a_place_is_given_back_however_a_stream_ends(self) -> None:
        """AC-CN0.8 (ADR 0032): a stream's place is given back when the page goes, when its frames fail, when its route fails and when the server closes."""
        def failing_frames(server, request, names) -> srv.Reply:
            def frames(pause):
                yield b": one\n\n"
                raise RuntimeError("text from a run: fixture-private-line")

            return srv.Reply(200, srv.EVENTS, b"", frames)

        def failing_route(server, request, names) -> srv.Reply:
            raise RuntimeError("text from a run: fixture-private-line")

        extra = (guard.Route("failing_frames", "GET", "/api/runs/<run>/failing-frames", failing_frames, stream=True),
                 guard.Route("failing_route", "GET", "/api/runs/<run>/failing-route", failing_route, stream=True))
        def pause(connection, seconds: float) -> bool:
            return not select.select([connection], [], [], 0)[0]  # no wait at all, so the server's close is seen at once

        with served(routes=C1 + extra, pause=pause) as s:
            run_dir = bench.copy_of(RUNNING, s.root / "runs")
            page = Page(s.port, f"/api/runs/{RUNNING}/stream")
            self.assertEqual(s.server.open_streams, 1)
            page.close()
            self.assertTrue(wait_for_streams(s, 0), "the page went")

            page = Page(s.port, f"/api/runs/{RUNNING}/failing-frames")
            self.assertEqual((page.status, page.rest()), (200, b": one\n\n"))
            page.close()
            self.assertTrue(wait_for_streams(s, 0), "the frames failed")

            reply = s.ask("GET", f"/api/runs/{RUNNING}/failing-route")
            self.assertEqual((reply.status, reply.json()), (500, {"error": "server_error"}))
            self.assertTrue(wait_for_streams(s, 0), "the route failed")
            self.assertNotIn("fixture-private-line", " ".join(s.lines))

            page = Page(s.port, f"/api/runs/{RUNNING}/stream")
            page.events(1 + len(project.project(run_dir, lambda address: True)))
            self.assertEqual(s.server.open_streams, 1)
            s.server.closing = True
            self.assertEqual(page.rest(), b"", "the server closes: the stream ends at its next step")
            page.close()
            self.assertTrue(wait_for_streams(s, 0), "the server closed")

    def test_two_requests_cannot_take_the_last_place(self) -> None:
        """AC-CN0.8 (ADR 0032): two streams asked for at once, both past the guard's count with one place left: one is served and one is refused."""
        with served() as s:
            bench.copy_of(RUNNING, s.root / "runs")
            both_read = threading.Barrier(2, timeout=BOUND_S)

            def count_read_by_both() -> int:
                count = s.server.open_streams
                both_read.wait()  # each request has read the count before either takes a place
                return count

            s.server.open_streams = limits.OPEN_STREAMS - 1
            s.server.rules = dataclasses.replace(s.server.rules, open_streams=count_read_by_both)
            pages: list[Page] = []
            threads = [threading.Thread(target=lambda: pages.append(Page(s.port, f"/api/runs/{RUNNING}/stream"))) for _ in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            try:
                self.assertEqual(sorted(page.status for page in pages), [200, 429])
                self.assertEqual(s.server.open_streams, limits.OPEN_STREAMS)
                refused = next(page for page in pages if page.status == 429)
                self.assertEqual(json.loads(refused.rest()), {"error": "too_many_streams"})
            finally:
                for page in pages:
                    page.close()
            self.assertTrue(wait_for_streams(s, limits.OPEN_STREAMS - 1))

    def test_the_comment_line_over_the_wire(self) -> None:
        """AC-CN1.14 (ADR 0032): over the wire, a stream with nothing to send gets a comment line when the handed-in clock has moved 15 seconds."""
        clock = Clock()
        steps: list[float] = []

        def pause(connection, seconds: float) -> bool:
            steps.append(seconds)
            clock.step(seconds)
            return not select.select([connection], [], [], 0)[0]

        with served(clock=clock, pause=pause) as s:
            run_dir = bench.copy_of(RUNNING, s.root / "runs")
            page = Page(s.port, f"/api/runs/{RUNNING}/stream")
            try:
                count = 1 + len(project.project(run_dir, lambda address: True))
                page.events(count)
                self.assertEqual(page.events(1), [{"comment": "keep-alive"}])
            finally:
                page.close()
            self.assertTrue(wait_for_streams(s, 0))
            self.assertEqual(set(steps), {POLL_S})

    def test_a_row_reaches_an_open_stream_within_a_second(self) -> None:
        """AC-CN1.13 (ADR 0032): on the real clock, a row reaches an open stream within one second of landing in its file. The one real-time test."""
        with served() as s:
            run_dir = bench.copy_of(RUNNING, s.root / "runs")
            page = Page(s.port, f"/api/runs/{RUNNING}/stream", bound_s=REAL_TIME_CAP_S)
            try:
                page.events(1 + len(project.project(run_dir, lambda address: True)))
                landed = time.monotonic()
                append_line(run_dir / project.EVENTS_FILE, A_NEW_TURN)
                event = page.events(1)[0]
                took = time.monotonic() - landed
            finally:
                page.close()
            self.assertEqual(event["data"]["key"], "turn:16")
            self.assertLess(took, 1.0)


if __name__ == "__main__":
    unittest.main()
