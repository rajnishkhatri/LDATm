#!/usr/bin/env python3
"""The console server: one local page for watching an LDATm run (spec ldatm-console; ADR 0032).

Standard library only, no model call, and no address but this Mac. Run with python3 -I -B:

    python3 -I -B server.py --subjects-root <subjects workspace> --serve

It listens on 127.0.0.1 only. Every request passes `guard.admit` before any route runs, and every reply carries the
guard's headers. A log line holds a time, a route name and a status, and nothing of a request or of a run.

The server keeps no state on disk and writes no file. It holds the one listening socket of the console's code.
A run's rows are worked out from its folder each time they are asked for, and kept in memory only (`publish.py`).
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import http
import http.server
import json
import os
import pathlib
import re
import secrets
import select
import sys
import threading
import time
import urllib.parse
from typing import Callable, Iterator

HERE = pathlib.Path(__file__).resolve().parent
# Isolated mode (-I) leaves the script's folder off the import path, so the server adds its own and the viewer's.
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(HERE.parent / "viewer") not in sys.path:
    sys.path.append(str(HERE.parent / "viewer"))

import device_view  # noqa: E402
import guard  # noqa: E402
import limits  # noqa: E402
import ports_notice  # noqa: E402
import project  # noqa: E402
import publish  # noqa: E402
import run_list  # noqa: E402
import screens  # noqa: E402

STATIC = HERE / "static"
JSON = "application/json; charset=utf-8"
PAGE = "index.html"
PAGE_TYPE = "text/html; charset=utf-8"
EVENTS = "text/event-stream; charset=utf-8"
PICTURE = "image/png"
LIVE = f"multipart/x-mixed-replace; boundary={device_view.BOUNDARY}"
# What the live route answers when the run has no live screen to show (AC-CN1.28): the device view says why.
NO_LIVE_SCREEN = guard.Refusal(http.HTTPStatus.NOT_FOUND, "no_live_screen")
# AC-CN0.7: what the screen route answers for any name it does not serve, whatever the reason.
FILE_REFUSED = guard.Refusal(http.HTTPStatus.NOT_FOUND, "file_refused")
# The page file holds this tag with nothing in it. The server puts the session token in as it serves the page.
TOKEN_TAG = '<meta name="ldatm-console-token" content="">'
STATIC_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
STATIC_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".json": JSON,
}


Pause = Callable[[float], bool]


@dataclasses.dataclass(frozen=True)
class Reply:
    """What a route answers. A stream has `frames` in place of a body: given a pause, it gives the frames one by one.

    `done` is called once the reply is over, however it ended: the live route gives its viewer's place back there.
    """

    status: int
    kind: str
    body: bytes
    frames: Callable[[Pause], Iterator[bytes]] | None = None
    done: Callable[[], None] | None = None


def as_json(value: object, status: int = http.HTTPStatus.OK) -> Reply:
    return Reply(int(status), JSON, json.dumps(value, ensure_ascii=False).encode("utf-8"))


def refused(refusal: guard.Refusal) -> Reply:
    return as_json({"error": refusal.error}, refusal.status)


def static_list(folder: pathlib.Path) -> dict[str, pathlib.Path]:
    """The files `GET /static/<name>` may give: plain files directly in the static folder, of a type the page loads.

    Made once, at start. A link, a folder, a hidden file and the page file itself are not in it.
    """
    listed = {}
    for path in sorted(folder.iterdir()):
        plain = path.is_file() and not path.is_symlink()
        if plain and path.name != PAGE and STATIC_NAME.fullmatch(path.name) and path.suffix in STATIC_TYPES:
            listed[path.name] = path
    return listed


def page_text(folder: pathlib.Path) -> str:
    """The page file, which must hold the token's tag exactly once."""
    text = (folder / PAGE).read_text(encoding="utf-8")
    if text.count(TOKEN_TAG) != 1:
        raise ValueError(f"{PAGE} must hold {TOKEN_TAG} exactly once")
    return text


def page(server: "ConsoleServer", request: guard.Request | None, names: dict[str, str]) -> Reply:
    """DR-CN1: the page, with the session token in a `meta` tag (AC-CN0.12). The token is in no other reply."""
    text = page_text(server.static_dir).replace(TOKEN_TAG, TOKEN_TAG.replace('content=""', f'content="{server.token}"'))
    return Reply(http.HTTPStatus.OK, PAGE_TYPE, text.encode("utf-8"))


def static_file(server: "ConsoleServer", request: guard.Request | None, names: dict[str, str]) -> Reply:
    """DR-CN1: a file of the list made at start. Any other name answers 404."""
    path = server.static.get(names["name"])
    if path is None:
        return refused(guard.NOT_FOUND)
    try:
        body = path.read_bytes()
    except OSError:  # a listed file that has since gone
        return refused(guard.NOT_FOUND)
    return Reply(http.HTTPStatus.OK, STATIC_TYPES[path.suffix], body)


def health(server: "ConsoleServer", request: guard.Request | None, names: dict[str, str]) -> Reply:
    """DR-CN1: the server's start mark, and the ports line of AC-CN0.14 as it was last read.

    A page that turns Live on asks with `?ports=read`, and the ports are read again first (AC-CN0.14), at most once
    in PORTS_READ_EVERY_S. No other route starts the two commands (the access rule's row 2).
    """
    if request is not None and urllib.parse.parse_qsl(request.query, keep_blank_values=True) == [("ports", "read")]:
        server.read_ports_again()
    return as_json({"start": server.start_mark, "ports": server.notice.as_json()})


def runs(server: "ConsoleServer", request: guard.Request, names: dict[str, str]) -> Reply:
    """DR-CN1: the run list, with the run a page opens when it names none (AC-CN1.44 to 1.46)."""
    return as_json(server.run_list.listing())


def after_in(query: str) -> str | None:
    """The cursor a request's query names under `after`, when it names exactly one."""
    found = [value for key, value in urllib.parse.parse_qsl(query, keep_blank_values=True) if key == "after"]
    return found[0] if len(found) == 1 else None


def rows(server: "ConsoleServer", request: guard.Request, names: dict[str, str]) -> Reply:
    """DR-CN1: console rows after a cursor, at most 2,000, and the new cursor. Another start's cursor gets `reset` first (AC-CN1.8)."""
    return as_json(server.publisher.reply(names["run"], after_in(request.query)))


def stream(server: "ConsoleServer", request: guard.Request, names: dict[str, str]) -> Reply:
    """DR-CN1: the same rows as server-sent events. A page that comes back names the last id it saw, and gets what came after (AC-CN1.10)."""
    cursor = request.header("Last-Event-ID") or after_in(request.query)

    def frames(pause: Pause) -> Iterator[bytes]:
        return publish.frames(server.publisher, names["run"], cursor, server.clock, pause)

    return Reply(http.HTTPStatus.OK, EVENTS, b"", frames)


def screen(server: "ConsoleServer", request: guard.Request, names: dict[str, str]) -> Reply:
    """DR-CN1: one saved screen a row of the run names, from inside the run's folder (AC-CN0.7). The name is taken as written."""
    body = screens.picture(server.rules.runs_root / names["run"], names["name"], server.publisher.rows(names["run"]))
    return refused(FILE_REFUSED) if body is None else Reply(http.HTTPStatus.OK, PICTURE, body)


def device(server: "ConsoleServer", request: guard.Request, names: dict[str, str]) -> Reply:
    """DR-CN1: the run's device view, as the page gets it: its mode and reason, never a host or a port (DR-CN6)."""
    return as_json(device_view.for_page(server.view_of(names["run"])))


def live(server: "ConsoleServer", request: guard.Request, names: dict[str, str]) -> Reply:
    """DR-CN1: the device's live screen, passed through to at most two viewers. View only: nothing a viewer sends goes on."""
    if device_view.on_this_mac(project.read(server.rules.runs_root / names["run"])) is not None:
        return refused(NO_LIVE_SCREEN)
    feed = server.live.join(server.device_port)
    if feed == device_view.FULL:
        return refused(guard.TOO_MANY_STREAMS)
    if isinstance(feed, str):
        return refused(NO_LIVE_SCREEN)

    def frames(pause: Pause) -> Iterator[bytes]:
        return device_view.frames(feed, server.live_check_s, pause)

    return Reply(http.HTTPStatus.OK, LIVE, b"", frames, lambda: server.live.leave(feed))


# DR-CN1, the rows of step C0.
C0_ROUTES: tuple[guard.Route, ...] = (
    guard.Route("page", "GET", "/", page),
    guard.Route("static", "GET", "/static/<name>", static_file),
    guard.Route("health", "GET", "/api/health", health),
)

# DR-CN1, the rows of step C1 that are built.
C1_ROUTES: tuple[guard.Route, ...] = (
    guard.Route("runs", "GET", "/api/runs", runs),
    guard.Route("rows", "GET", "/api/runs/<run>/rows", rows),
    guard.Route("stream", "GET", "/api/runs/<run>/stream", stream, stream=True),
    guard.Route("screen", "GET", "/api/runs/<run>/screen/<name>", screen),
    guard.Route("device", "GET", "/api/runs/<run>/device", device),
    guard.Route("live", "GET", "/api/runs/<run>/live", live, stream=True),
)

# The table the server serves. A path outside it answers 404 (AC-CN0.10).
ROUTES: tuple[guard.Route, ...] = C0_ROUTES + C1_ROUTES


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_stderr(line: str) -> None:
    sys.stderr.write(line + "\n")
    sys.stderr.flush()


def still_there(connection: object, seconds: float) -> bool:
    """Wait at most `seconds`, and say whether a stream's page is still at the other end.

    A stream's page sends nothing after its request. So a connection with something to read has closed, or is not
    a stream's page.
    """
    try:
        readable, _, _ = select.select([connection], [], [], seconds)
    except (OSError, ValueError):  # the connection is already closed on this side
        return False
    return not readable


class Handler(http.server.BaseHTTPRequestHandler):
    """One request: the guard, then the route. No method of this class answers before `guard.admit` is asked."""

    server_version = "ldatm-console"
    sys_version = ""

    def __getattr__(self, name: str):
        # The standard library looks up `do_<METHOD>`. Every method, known or not, gets the one function below.
        if name.startswith("do_"):
            return self._serve
        raise AttributeError(name)

    def _serve(self) -> None:
        request = guard.Request(self.command, self.path, self.headers, self.rfile.read)
        try:
            refusal = guard.admit(request, self.server.rules)
            if refusal is not None:
                self._send("-", refused(refusal))
                return
            route, names = guard.route_of(request, self.server.rules)
            if route.stream and not self.server.take_stream():
                # DR-CN2's row 10 once more, as one step with taking the place: the guard read the count, and
                # another request may have taken the last place since (AC-CN0.8).
                self._send("-", refused(guard.TOO_MANY_STREAMS))
                return
            reply = None
            try:
                try:
                    reply = route.handler(self.server, request, names)
                except Exception:  # a route that fails answers 500; what failed is told to no reply and no log line (AC-CN0.13)
                    reply = as_json({"error": "server_error"}, http.HTTPStatus.INTERNAL_SERVER_ERROR)
                self._send(route.name, reply)
            finally:
                if reply is not None and reply.done is not None:
                    reply.done()  # however the reply ended, its head unsent included
                if route.stream:
                    self.server.give_stream()  # however the stream ended
        finally:
            # A refused command's body is still on its way. It is read and dropped, so the reply isn't lost to a reset.
            request.discard(limits.COMMAND_BODY_BYTES)

    def _send(self, route_name: str, reply: Reply) -> None:
        if self.request_version == "HTTP/0.9":  # the oldest form has no headers; every reply of this server has them
            self.request_version = "HTTP/1.0"
        status = int(reply.status)
        self.send_response(status)
        self.send_header("Content-Type", reply.kind)
        if reply.frames is None:
            self.send_header("Content-Length", str(len(reply.body)))
        for key, value in guard.HEADERS:
            self.send_header(key, value)
        self.server.log_line(route_name, status)  # before the reply leaves, so a line is there when its reply is read
        self.end_headers()
        if reply.frames is not None:
            self._stream(reply.frames)
        elif self.command != "HEAD":
            self.wfile.write(reply.body)

    def _stream(self, frames: Callable[[Pause], Iterator[bytes]]) -> None:
        """A stream's body, after `_send` wrote its status and the guard's headers: each frame as it is made.

        It ends when the page goes, or at the first step after the server closes.
        """
        def pause(seconds: float) -> bool:
            return self.server.pause(self.connection, seconds) and not self.server.closing

        try:
            for frame in frames(pause):
                self.wfile.write(frame)
        except OSError:
            return  # the page went away while a frame was being written: the stream is over

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        """What the standard library answers by itself, to a request it can't parse: the same shape as a refusal."""
        self._send("-", as_json({"error": "bad_request"}, code))

    def log_message(self, *_: object) -> None:
        pass  # the standard library's line holds the request's path; the server writes its own


class ConsoleServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    closing = False

    def __init__(self, address: tuple[str, int], handler: type, *, runs_root: pathlib.Path, run: ports_notice.Runner,
                 log: Callable[[str], None], routes: tuple[guard.Route, ...], static_dir: pathlib.Path,
                 clock: publish.Clock = time.monotonic, answers: project.Answers = project.page_answers,
                 pause: Callable[[object, float], bool] = still_there, device_port: int = limits.DEVICE_SCREEN_PORT,
                 device_wait_s: float = limits.DEVICE_PROBE_TIMEOUT_S, live_check_s: float = limits.RUN_POLL_MS / 1000,
                 live: device_view.Live | None = None):
        super().__init__(address, handler)
        try:
            self.clock, self.pause = clock, pause
            # DR-CN6: the device's screen port on this Mac; a test hands in its stand-in's.
            self.device_port, self.device_wait_s, self.live_check_s = device_port, device_wait_s, live_check_s
            self.live = live if live is not None else device_view.Live(device_wait_s)
            self._log = log
            self._run = run
            self.read_ports()
            # AC-CN0.12: new at each start, from the system's random source. It is kept in memory only.
            self.token = secrets.token_urlsafe(limits.SESSION_TOKEN_BYTES)
            self.start_mark = secrets.token_hex(limits.START_MARK_BYTES)
            self.static_dir = static_dir
            self.static = static_list(static_dir)
            page_text(static_dir)  # a page with no place for the token is found now, not at the first request
            self.open_streams = 0
            self.streams = threading.Condition()
            self.publisher = publish.Publisher(runs_root, self.start_mark, clock, answers)
            self.run_list = run_list.RunList(runs_root, clock, answers)
            port = self.server_address[1]
            self.rules = guard.Rules(routes=routes, origins=frozenset({f"http://127.0.0.1:{port}", f"http://localhost:{port}"}), token=self.token,
                                     runs_root=runs_root, open_streams=lambda: self.open_streams)
        except BaseException:
            self.server_close()
            raise

    def take_stream(self) -> bool:
        """AC-CN0.8: the cap is checked and a place taken in one step, so two requests can't both take the last place."""
        with self.streams:
            if self.open_streams >= limits.OPEN_STREAMS:
                return False
            self.open_streams += 1
            return True

    def give_stream(self) -> None:
        with self.streams:
            self.open_streams -= 1
            self.streams.notify_all()

    def server_close(self) -> None:
        self.closing = True  # each open stream ends at its next step
        if hasattr(self, "live"):  # a server that failed to start has none
            self.live.close()
        super().server_close()

    def view_of(self, run: str) -> dict:
        """DR-CN6: a run's device view. While the pass-through holds the device's stream, it answers from that, with no second connection."""
        facts = project.read(self.rules.runs_root / run)
        if device_view.on_this_mac(facts) is None and self.live.watching(self.device_port):
            return {"mode": "stream", "host": "127.0.0.1", "port": self.device_port}
        return device_view.device_view(facts, port=self.device_port, wait_s=self.device_wait_s)

    def read_ports(self) -> None:
        """AC-CN0.14: read how the device's ports listen and the firewall's state. Done at start, and when Live is turned on."""
        self.ports_read_at = self.clock()
        self.notice = ports_notice.read(self._run)

    def read_ports_again(self) -> None:
        """AC-CN0.14: Live was turned on. A reading of less than PORTS_READ_EVERY_S ago stands."""
        if self.clock() - self.ports_read_at >= limits.PORTS_READ_EVERY_S:
            self.read_ports()

    def log_line(self, route_name: str, status: int) -> None:
        self._log(f"{now()} {route_name} {status}")

    def handle_error(self, request: object, client_address: object) -> None:
        self._log(f"{now()} - dropped")  # a connection that broke: no traceback, which could hold text of a request


def make_server(*, runs_root: pathlib.Path, port: int, run: ports_notice.Runner, log: Callable[[str], None] = to_stderr,
                routes: tuple[guard.Route, ...] = ROUTES, static_dir: pathlib.Path = STATIC, **parts: object) -> ConsoleServer:
    """The console server on this Mac only (AC-CN0.9). Port 0 asks the system for a free one.

    `run` starts the two port-reading commands. It has no default: only `main` hands in the one that starts real commands.
    `parts` may hand in a clock, a page probe and a stream's pause, for a test that steps them by hand.
    """
    return ConsoleServer(("127.0.0.1", port), Handler, runs_root=runs_root, run=run, log=log, routes=routes, static_dir=static_dir, **parts)


def serve_until_stopped(server: ConsoleServer) -> None:
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def main(argv: list[str] | None = None, run: ports_notice.Runner = ports_notice.system_runner,
         serve: Callable[[ConsoleServer], None] = serve_until_stopped) -> int:
    ap = argparse.ArgumentParser(description="Serve the LDATm console on this Mac")
    ap.add_argument("--subjects-root", required=True, type=pathlib.Path)
    ap.add_argument("--serve", action="store_true", help="serve the console; the command does nothing else")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT") or limits.CONSOLE_PORT), help="default: PORT, then the console's own")
    args = ap.parse_args(argv)
    if not args.serve:
        print("the console only serves: pass --serve", file=sys.stderr)
        return 2
    server = make_server(runs_root=args.subjects_root.expanduser().resolve() / "runs", port=args.port, run=run)
    try:
        print(json.dumps({"serving": f"http://localhost:{server.server_address[1]}/"}), flush=True)
        serve(server)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
