#!/usr/bin/env python3
"""The guard, row by row (spec ldatm-console, DR-CN2; FF-32.2 of ADR 0032). Standard library only: python3 -B test_guard.py

Each row of DR-CN2 has one check, written as a function of the `admit` it is given. A check is run twice: on the
guard, where it must pass, and on the bad example that admits everything, where it must fail. No server is started
here; `test_server.py` asks the same refusals of a running one.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import pathlib
import tempfile
import unittest

import bench

import guard
import limits

TOKEN = "fixture-session-token-not-a-secret"
PORT = 54714
ROUTES = (
    guard.Route("page", "GET", "/"),
    guard.Route("runs", "GET", "/api/runs"),
    guard.Route("start", "POST", "/api/runs"),
    guard.Route("rows", "GET", "/api/runs/<run>/rows"),
    guard.Route("stream", "GET", "/api/runs/<run>/stream", stream=True),
    guard.Route("answer", "POST", "/api/runs/<run>/answer"),
)


def bad_admit():
    spec = importlib.util.spec_from_file_location("admit_all", bench.BAD / "admit_all.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.admit


class Bench:
    """A runs root with one run folder, the rules over it, and requests that break one thing at a time."""

    def __init__(self, root: pathlib.Path):
        self.root = root
        (root / "run-a").mkdir()
        (root / "a-file").write_text("not a folder", encoding="utf-8")
        (root / "elsewhere").mkdir()
        os.symlink(root / "elsewhere", root / "a-link")
        self.open = 0
        self.reads = 0
        self.rules = guard.Rules(routes=ROUTES, origins=frozenset({f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"}), token=TOKEN,
                                 runs_root=root, open_streams=lambda: self.open)

    def request(self, method: str = "GET", path: str = "/", host: str | None = f"127.0.0.1:{PORT}", body: bytes | None = None,
                declared: str | None = None, **headers: str) -> guard.Request:
        given = {key.replace("_", "-"): value for key, value in headers.items()}
        if host is not None:
            given["Host"] = host
        if body is not None or declared is not None:
            given["Content-Length"] = declared if declared is not None else str(len(body or b""))

        def read(count: int) -> bytes:
            self.reads += 1
            return (body or b"")[:count]

        return guard.Request(method, path, given, read)

    def command(self, path: str = "/api/runs/run-a/answer", body: bytes = b'{"choice": "a"}', **changes: str | None) -> guard.Request:
        headers: dict[str, str] = {"Content_Type": "application/json", "X_LDATm_Console": TOKEN, "Origin": f"http://127.0.0.1:{PORT}", "Sec_Fetch_Site": "same-origin"}
        host = changes.pop("host", f"127.0.0.1:{PORT}")
        declared = changes.pop("declared", None)
        for key, value in changes.items():
            if value is None:
                headers.pop(key, None)
            else:
                headers[key] = value
        return self.request("POST", path, host=host, body=body, declared=declared, **headers)


def expect(got: object, status: int | None, error: str | None, what: str) -> None:
    want = None if status is None else guard.Refusal(status, error)
    if got != want:
        raise AssertionError(f"{what}: wanted {want}, got {got}")


def row_1(admit, b: Bench) -> None:
    for host in ("evil.example", "evil.example:54714", "127.0.0.1.evil.example", "localhost.evil.example:80", "[::1]:54714", "192.168.1.20:54714", "", None):
        expect(admit(b.request(host=host), b.rules), 403, "host_refused", f"Host {host!r}")
    for host in ("127.0.0.1:54714", "localhost:54714", "localhost", "127.0.0.1", "LOCALHOST:9"):
        expect(admit(b.request(host=host), b.rules), None, None, f"Host {host!r}")


def row_2(admit, b: Bench) -> None:
    for origin in ("http://evil.example", "null", "http://localhost:3000", "https://127.0.0.1:54714", "http://127.0.0.1:54714.evil.example"):
        expect(admit(b.request(Origin=origin), b.rules), 403, "origin_refused", f"Origin {origin!r}")
    for site in ("cross-site", "same-site", "", "SAME-SITE"):
        expect(admit(b.request(Sec_Fetch_Site=site), b.rules), 403, "origin_refused", f"Sec-Fetch-Site {site!r}")
    expect(admit(b.request(Origin="http://127.0.0.1:54714", Sec_Fetch_Site="cross-site"), b.rules), 403, "origin_refused", "its own origin, cross-site")
    for origin, site in (("http://127.0.0.1:54714", "same-origin"), ("http://localhost:54714", "same-origin"), (None, "none"), (None, None)):
        headers = {key: value for key, value in (("Origin", origin), ("Sec_Fetch_Site", site)) if value is not None}
        expect(admit(b.request(**headers), b.rules), None, None, f"Origin {origin!r}, Sec-Fetch-Site {site!r}")


def row_3(admit, b: Bench) -> None:
    for path in ("/nope", "/api", "/api/runs/", "/api/runs//rows", "/api/runs/run-a", "/api/runs/run-a/rows/more", "//", "/index.html", "http://127.0.0.1:54714/"):
        expect(admit(b.request(path=path), b.rules), 404, "not_found", f"path {path!r}")
    expect(admit(b.request(path="/?selfcheck=1"), b.rules), None, None, "the page with a query")
    expect(admit(b.request(path="/api/runs/run-a/rows?after=x.1"), b.rules), None, None, "a route with a query")


def row_4(admit, b: Bench) -> None:
    for method, path in (("POST", "/"), ("OPTIONS", "/"), ("HEAD", "/"), ("PUT", "/api/runs"), ("DELETE", "/api/runs/run-a/rows"),
                         ("GET", "/api/runs/run-a/answer"), ("OPTIONS", "/api/runs/run-a/answer"), ("get", "/")):
        expect(admit(b.request(method, path), b.rules), 405, "method_refused", f"{method} {path}")
    expect(admit(b.request("GET", "/api/runs"), b.rules), None, None, "GET on a path that also takes POST")


def row_5(admit, b: Bench) -> None:
    long = "r" * (limits.RUN_ID_MAX_CHARS + 1)
    for run in ("no-such-run", "..", ".", "a%2Fb", "a b", "run-a%00", "a-file", "a-link", "RUN-A", long, "run-a\n"):
        expect(admit(b.request(path=f"/api/runs/{run}/rows"), b.rules), 404, "run_unknown", f"run id {run[:20]!r}")
    expect(admit(b.request(path="/api/runs/run-a/rows"), b.rules), None, None, "a run folder")
    gone = guard.Rules(routes=b.rules.routes, origins=b.rules.origins, token=TOKEN, runs_root=b.root / "no-runs-root", open_streams=lambda: 0)
    expect(admit(b.request(path="/api/runs/run-a/rows"), gone), 404, "run_unknown", "a runs root that is not there")


def row_6(admit, b: Bench) -> None:
    for kind in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data", "application/jsonx", "text/json", "", None):
        expect(admit(b.command(Content_Type=kind), b.rules), 415, "content_type", f"content type {kind!r}")
    for kind in ("application/json", "application/json; charset=utf-8", "Application/JSON"):
        expect(admit(b.command(Content_Type=kind), b.rules), None, None, f"content type {kind!r}")


def row_7(admit, b: Bench) -> None:
    before = b.reads
    over = limits.COMMAND_BODY_BYTES + 1
    expect(admit(b.command(body=b"{}", declared=str(over)), b.rules), 413, "too_large", "a body one byte over")
    if b.reads != before:
        raise AssertionError("a body over the limit was read")
    padded = b'{"text": "' + b"x" * (limits.COMMAND_BODY_BYTES - len(b'{"text": ""}')) + b'"}'
    expect(admit(b.command(body=padded), b.rules), None, None, "a body of exactly the limit")


def row_8(admit, b: Bench) -> None:
    before = b.reads
    for token in (None, "", "wrong", TOKEN + "x", TOKEN[:-1], TOKEN.upper(), "t\u00f8ken"):
        expect(admit(b.command(X_LDATm_Console=token), b.rules), 403, "token_refused", f"token {token!r}")
    if b.reads != before:
        raise AssertionError("a command without the token had its body read")
    expect(admit(b.command(), b.rules), None, None, "the session token")
    unset = guard.Rules(routes=b.rules.routes, origins=b.rules.origins, token="", runs_root=b.root, open_streams=lambda: 0)
    for token in (None, ""):
        expect(admit(b.command(X_LDATm_Console=token), unset), 403, "token_refused", f"token {token!r} where the rules hold none")


def row_9(admit, b: Bench) -> None:
    deep = b"[" * (limits.COMMAND_BODY_BYTES // len(b"[]")) + b"]" * (limits.COMMAND_BODY_BYTES // len(b"[]"))
    for body in (b"", b"[1]", b'"text"', b"7", b"null", b"{", b'{"a": 1} trailing', b"\xff\xfe{}", deep):
        expect(admit(b.command(body=body), b.rules), 400, "invalid_json", f"body {body[:12]!r}")
    expect(admit(b.command(body=b"{}", declared="many"), b.rules), 400, "invalid_json", "a length that is not a number")
    expect(admit(b.command(body=b"{}", declared="-1"), b.rules), 400, "invalid_json", "a length below zero")
    expect(admit(b.command(body=json.dumps({"choice": "a"}).encode()), b.rules), None, None, "a JSON object")


def row_10(admit, b: Bench) -> None:
    b.open = limits.OPEN_STREAMS
    try:
        expect(admit(b.request(path="/api/runs/run-a/stream"), b.rules), 429, "too_many_streams", "one stream past the cap")
        expect(admit(b.request(path="/api/runs/run-a/rows"), b.rules), None, None, "a plain request at the cap")
        b.open = limits.OPEN_STREAMS - 1
        expect(admit(b.request(path="/api/runs/run-a/stream"), b.rules), None, None, "the last stream under the cap")
    finally:
        b.open = 0


ROWS = (row_1, row_2, row_3, row_4, row_5, row_6, row_7, row_8, row_9, row_10)
ERRORS = ("host_refused", "origin_refused", "not_found", "method_refused", "run_unknown", "content_type", "too_large", "token_refused", "invalid_json", "too_many_streams")


class GuardRows(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bench = Bench(pathlib.Path(tmp.name).resolve())

    def test_order(self) -> None:
        """FF-32.2 (ADR 0032): a request that breaks several rows of DR-CN2 is refused by the first of them."""
        b = self.bench
        breaks = {  # each breaks one row of a command that is otherwise admitted
            1: {"host": "evil.example"}, 2: {"Origin": "http://evil.example"}, 5: {"path": "/api/runs/no-such-run/answer"},
            6: {"Content_Type": "text/plain"}, 7: {"declared": str(limits.COMMAND_BODY_BYTES + 1)}, 8: {"X_LDATm_Console": "wrong"}, 9: {"body": b"[]"},
        }
        for first in breaks:
            for second in breaks:
                if first < second:
                    got = guard.admit(b.command(**{**breaks[second], **breaks[first]}), b.rules)
                    self.assertEqual(got and got.error, ERRORS[first - 1], f"rows {first} and {second}")
        self.assertEqual(guard.admit(b.request("PUT", "/nope", host="evil.example"), b.rules).error, "host_refused")
        self.assertEqual(guard.admit(b.request("PUT", "/nope", Origin="null"), b.rules).error, "origin_refused")
        self.assertEqual(guard.admit(b.request("PUT", "/nope"), b.rules).error, "not_found")
        self.assertEqual(guard.admit(b.request("PUT", "/api/runs/no-such-run/rows"), b.rules).error, "method_refused")
        b.open = limits.OPEN_STREAMS
        self.assertEqual(guard.admit(b.request(path="/api/runs/no-such-run/stream"), b.rules).error, "run_unknown")
        self.assertEqual(guard.admit(b.request("POST", "/api/runs/run-a/stream"), b.rules).error, "method_refused")

    def test_the_route_admitted(self) -> None:
        """FF-32.2 (ADR 0032): an admitted request is handed the route of its method and the names in its path."""
        b = self.bench
        route, names = guard.route_of(b.request(path="/api/runs/run-a/rows?after=1"), b.rules)
        self.assertEqual((route.name, names), ("rows", {"run": "run-a"}))
        self.assertEqual(guard.route_of(b.command(path="/api/runs"), b.rules)[0].name, "start")
        self.assertEqual(guard.route_of(b.request(path="/api/runs"), b.rules)[0].name, "runs")

    def test_token_compared_in_constant_time(self) -> None:
        """FF-32.2 (ADR 0032): the guard compares the session token by a constant-time call and by no equality test."""
        tree = ast.parse((bench.CONSOLE / "guard.py").read_text(encoding="utf-8"))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "compare_digest"]
        self.assertEqual(len(calls), 1)
        for node in ast.walk(tree):
            if isinstance(node, ast.Compare):
                names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)}
                self.assertFalse(names & {"token", "given", "TOKEN_HEADER"}, f"guard.py:{node.lineno} compares a token with an operator")

    def test_headers_are_dr_cn2s(self) -> None:
        """FF-32.3 (ADR 0032): the guard's header list is DR-CN2's, word for word, with no cross-origin header."""
        self.assertEqual(dict(guard.HEADERS), {
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
            "Cache-Control": "no-store",
        })
        self.assertEqual(len(guard.HEADERS), len(dict(guard.HEADERS)))


def _add_rows() -> None:
    for number, row in enumerate(ROWS, 1):
        def on_guard(self, row=row) -> None:
            row(guard.admit, self.bench)

        def on_bad_example(self, row=row) -> None:
            with self.assertRaises(AssertionError):
                row(bad_admit(), self.bench)

        on_guard.__doc__ = f"FF-32.2 (ADR 0032): row {number} of DR-CN2 refuses with {ERRORS[number - 1]}, and admits what is near it."
        on_bad_example.__doc__ = f"FF-32.2 (ADR 0032): the check of row {number} fails on its bad example, an admit that admits everything."
        setattr(GuardRows, f"test_row_{number:02d}", on_guard)
        setattr(GuardRows, f"test_row_{number:02d}_bad_example", on_bad_example)


_add_rows()

if __name__ == "__main__":
    unittest.main()
