#!/usr/bin/env python3
"""The console server: one local page for watching an LDATm run (spec ldatm-console; ADR 0032).

Standard library only, no model call, and no address but this Mac. Run with python3 -I -B:

    python3 -I -B server.py --subjects-root <subjects workspace> --serve

It listens on 127.0.0.1 only. Every request passes `guard.admit` before any route runs, and every reply carries the
guard's headers. A log line holds a time, a route name and a status, and nothing of a request or of a run.

The server keeps no state on disk and writes no file. It holds the one listening socket of the console's code.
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
import sys
from typing import Callable

HERE = pathlib.Path(__file__).resolve().parent
# Isolated mode (-I) leaves the script's folder off the import path, so the server adds its own and the viewer's.
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(HERE.parent / "viewer") not in sys.path:
    sys.path.append(str(HERE.parent / "viewer"))

import guard  # noqa: E402
import limits  # noqa: E402
import ports_notice  # noqa: E402

STATIC = HERE / "static"
JSON = "application/json; charset=utf-8"
PAGE = "index.html"
PAGE_TYPE = "text/html; charset=utf-8"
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


@dataclasses.dataclass(frozen=True)
class Reply:
    status: int
    kind: str
    body: bytes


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
    """DR-CN1: the server's start mark, and the ports line of AC-CN0.14 as it was last read."""
    return as_json({"start": server.start_mark, "ports": server.notice.as_json()})


# DR-CN1, the rows of the steps built so far. A path outside this table answers 404 (AC-CN0.10).
ROUTES: tuple[guard.Route, ...] = (
    guard.Route("page", "GET", "/", page),
    guard.Route("static", "GET", "/static/<name>", static_file),
    guard.Route("health", "GET", "/api/health", health),
)


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_stderr(line: str) -> None:
    sys.stderr.write(line + "\n")
    sys.stderr.flush()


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
            try:
                reply = route.handler(self.server, request, names)
            except Exception:  # a route that fails answers 500; what failed is told to no reply and no log line (AC-CN0.13)
                reply = as_json({"error": "server_error"}, http.HTTPStatus.INTERNAL_SERVER_ERROR)
            self._send(route.name, reply)
        finally:
            # A refused command's body is still on its way. It is read and dropped, so the reply isn't lost to a reset.
            request.discard(limits.COMMAND_BODY_BYTES)

    def _send(self, route_name: str, reply: Reply) -> None:
        if self.request_version == "HTTP/0.9":  # the oldest form has no headers; every reply of this server has them
            self.request_version = "HTTP/1.0"
        status = int(reply.status)
        self.send_response(status)
        self.send_header("Content-Type", reply.kind)
        self.send_header("Content-Length", str(len(reply.body)))
        for key, value in guard.HEADERS:
            self.send_header(key, value)
        self.server.log_line(route_name, status)  # before the reply leaves, so a line is there when its reply is read
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(reply.body)

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        """What the standard library answers by itself, to a request it can't parse: the same shape as a refusal."""
        self._send("-", as_json({"error": "bad_request"}, code))

    def log_message(self, *_: object) -> None:
        pass  # the standard library's line holds the request's path; the server writes its own


class ConsoleServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int], handler: type, *, runs_root: pathlib.Path, run: ports_notice.Runner,
                 log: Callable[[str], None], routes: tuple[guard.Route, ...], static_dir: pathlib.Path):
        super().__init__(address, handler)
        try:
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
            port = self.server_address[1]
            self.rules = guard.Rules(routes=routes, origins=frozenset({f"http://127.0.0.1:{port}", f"http://localhost:{port}"}), token=self.token,
                                     runs_root=runs_root, open_streams=lambda: self.open_streams)
        except BaseException:
            self.server_close()
            raise

    def read_ports(self) -> None:
        """AC-CN0.14: read how the device's ports listen and the firewall's state. Done at start, and when Live is turned on."""
        self.notice = ports_notice.read(self._run)

    def log_line(self, route_name: str, status: int) -> None:
        self._log(f"{now()} {route_name} {status}")

    def handle_error(self, request: object, client_address: object) -> None:
        self._log(f"{now()} - dropped")  # a connection that broke: no traceback, which could hold text of a request


def make_server(*, runs_root: pathlib.Path, port: int, run: ports_notice.Runner, log: Callable[[str], None] = to_stderr,
                routes: tuple[guard.Route, ...] = ROUTES, static_dir: pathlib.Path = STATIC) -> ConsoleServer:
    """The console server on this Mac only (AC-CN0.9). Port 0 asks the system for a free one.

    `run` starts the two port-reading commands. It has no default: only `main` hands in the one that starts real commands.
    """
    return ConsoleServer(("127.0.0.1", port), Handler, runs_root=runs_root, run=run, log=log, routes=routes, static_dir=static_dir)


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
