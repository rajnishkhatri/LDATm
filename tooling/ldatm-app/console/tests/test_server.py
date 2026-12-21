#!/usr/bin/env python3
"""The console server, asked over 127.0.0.1 on a free port (spec ldatm-console, AC-CN0, DR-CN1, DR-CN2; ADR 0032).

Standard library only: python3 -B test_server.py. No test reads a real run folder, and none runs a real command:
the port readings come from a handed-in runner that answers from hand-written text.
"""
from __future__ import annotations

import base64
import contextlib
import importlib.util
import io
import json
import pathlib
import re
import socket
import tempfile
import unittest

import bench

import guard
import limits
import server as srv

FOREIGN = "console.evil.example"
STREAM_CAP_ERROR = "too_many_streams"


def stand_in(server, request, names) -> srv.Reply:
    """A route that only answers. It stands in for the routes of later steps, so the guard's rows for them can be asked."""
    return srv.as_json({"ok": True, "names": names})


def stand_in_command(server, request, names) -> srv.Reply:
    """A command that leaves a mark beside the runs root, so a test can see whether it ran."""
    (server.rules.runs_root.parent / "stand-in-command.json").write_text(json.dumps(request.json()), encoding="utf-8")
    return srv.as_json({"ok": True})


def stand_in_broken(server, request, names) -> srv.Reply:
    raise RuntimeError("text from a run: fixture-private-line")


STAND_INS = (
    guard.Route("stand_in_rows", "GET", "/api/runs/<run>/rows", stand_in),
    guard.Route("stand_in_stream", "GET", "/api/runs/<run>/stream", stand_in, stream=True),
    guard.Route("stand_in_answer", "POST", "/api/runs/<run>/answer", stand_in_command),
    guard.Route("stand_in_broken", "GET", "/api/broken", stand_in_broken),
)


def served(**parts) -> bench.Served:
    return bench.Served(srv, **parts)


def with_stand_ins() -> bench.Served:
    return served(routes=STAND_INS + srv.ROUTES)  # a stand-in comes first, so it answers for a path a real route has too


def listing(root: pathlib.Path) -> list[tuple[str, int]]:
    return sorted((str(p.relative_to(root)), p.stat().st_size if p.is_file() else -1) for p in root.rglob("*"))


def path_for(route: guard.Route, s: bench.Served) -> str:
    return route.template.replace("<run>", "run-a").replace("<name>", sorted(s.server.static)[0])


def foreign_host_problems(s: bench.Served) -> list[str]:
    """FF-32.1's check: every route of the server's table, asked with a foreign Host name, answers 403 host_refused."""
    problems = []
    for route in s.server.rules.routes:
        headers = {"Content-Type": "application/json", "X-LDATm-Console": s.server.token} if route.method == "POST" else {}
        reply = s.ask(route.method, path_for(route, s), headers, b"{}" if route.method == "POST" else None, host=FOREIGN)
        if reply.status != 403 or reply.body != b'{"error": "host_refused"}':
            problems.append(f"{route.method} {route.template} answered {reply.status} to a foreign Host name")
    return problems


def header_problems(headers: list[tuple[str, str]]) -> list[str]:
    """FF-32.3's check: DR-CN2's headers, each once and word for word, and no cross-origin header."""
    problems = []
    for name, value in guard.HEADERS:
        found = [v for k, v in headers if k.lower() == name.lower()]
        if found != [value]:
            problems.append(f"{name} is {found}")
    problems += [f"{k} is a cross-origin header" for k, _ in headers if k.lower().startswith("access-control-")]
    return problems


def raw(s: bench.Served, text: bytes) -> bytes:
    """Bytes sent as they are, for requests no client library would write."""
    with socket.create_connection(("127.0.0.1", s.port), timeout=10) as conn:
        conn.sendall(text)
        conn.shutdown(socket.SHUT_WR)
        chunks = []
        while chunk := conn.recv(65536):
            chunks.append(chunk)
    return b"".join(chunks)


def load_bad(name: str):
    spec = importlib.util.spec_from_file_location(name, bench.BAD / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Shell(unittest.TestCase):
    def test_listens_on_this_mac_only(self) -> None:
        """FF-32.1 (ADR 0032): the server's one socket is bound to 127.0.0.1 (AC-CN0.9)."""
        with served() as s:
            self.assertEqual(s.server.server_address[0], "127.0.0.1")
            self.assertEqual(s.server.socket.getsockname()[0], "127.0.0.1")

    def test_the_route_table_is_c0s(self) -> None:
        """FF-32.1 (ADR 0032): the route table holds DR-CN1's rows for the steps built so far, and no other."""
        self.assertEqual([(r.method, r.template) for r in srv.ROUTES], [
            ("GET", "/"), ("GET", "/static/<name>"), ("GET", "/api/health"),
            ("GET", "/api/runs"), ("GET", "/api/runs/<run>/rows"), ("GET", "/api/runs/<run>/stream"), ("GET", "/api/runs/<run>/screen/<name>"),
            ("GET", "/api/runs/<run>/device"), ("GET", "/api/runs/<run>/live"),
        ])
        self.assertEqual(len({r.name for r in srv.ROUTES}), len(srv.ROUTES))

    def test_every_route_is_behind_the_guard(self) -> None:
        """FF-32.1 (ADR 0032): each route, asked with a foreign Host name, answers 403 before it runs (AC-CN0.10)."""
        with with_stand_ins() as s:
            (s.root / "runs" / "run-a").mkdir()
            self.assertEqual(len(s.server.rules.routes), len(srv.ROUTES) + len(STAND_INS))
            self.assertEqual(foreign_host_problems(s), [])
            self.assertFalse((s.root / "stand-in-command.json").exists())

    def test_every_route_bad_example(self) -> None:
        """FF-32.1 (ADR 0032): the every-route check fails on its bad example, a route answered before the guard."""
        with served(make=load_bad("bypass_server").make_server) as s:
            self.assertEqual(foreign_host_problems(s), ["GET /api/health answered 200 to a foreign Host name"])

    def test_a_path_outside_the_table_is_not_found(self) -> None:
        """FF-32.2 (ADR 0032): a path that is not a row of DR-CN1 as built answers 404 not_found (AC-CN0.10)."""
        with served() as s:
            # The first is a row of DR-CN1 that a later step builds; the next two are near-misses of rows that are built.
            for path in ("/api/runs/run-a/form", "/api/runs/", "/api/runs/run-a/ROWS", "/favicon.ico", "/static/", "/static/a/b.css", "/index.html", "/api/health/", "/API/health"):
                reply = s.ask("GET", path)
                self.assertEqual((reply.status, reply.json()), (404, {"error": "not_found"}), path)

    def test_health_gives_the_start_mark(self) -> None:
        """DR-CN1 (ADR 0032): GET /api/health is admitted and gives the server's start mark, new at each start."""
        with served() as one, served() as two:
            first, again, other = one.ask("GET", "/api/health"), one.ask("GET", "/api/health"), two.ask("GET", "/api/health")
            self.assertEqual((first.status, first.header("Content-Type")), (200, "application/json; charset=utf-8"))
            self.assertRegex(first.json()["start"], r"^[0-9a-f]{%d}$" % (limits.START_MARK_BYTES * len("ff")))
            self.assertEqual(first.json()["start"], again.json()["start"])
            self.assertNotEqual(first.json()["start"], other.json()["start"])

    def test_each_refusal_over_the_wire(self) -> None:
        """FF-32.2 (ADR 0032): each row of DR-CN2 is seen from a client as its status and its `error`."""
        with with_stand_ins() as s:
            (s.root / "runs" / "run-a").mkdir()
            answer = "/api/runs/run-a/answer"
            too_long = {"Content-Type": "application/json", "X-LDATm-Console": s.server.token, "Content-Length": str(limits.COMMAND_BODY_BYTES + 1)}
            asked = [
                (403, "host_refused", s.ask("GET", "/", host=FOREIGN)),
                (403, "origin_refused", s.ask("GET", "/", {"Origin": "http://evil.example"})),
                (403, "origin_refused", s.ask("GET", "/api/health", {"Sec-Fetch-Site": "cross-site"})),
                (404, "not_found", s.ask("GET", "/nope")),
                (405, "method_refused", s.ask("POST", "/", {"Content-Type": "application/json"}, b"{}")),
                (404, "run_unknown", s.ask("GET", "/api/runs/no-such-run/rows")),
                (404, "run_unknown", s.ask("GET", "/api/runs/../rows")),
                (415, "content_type", s.command(answer, {}, Content_Type="text/plain")),
                (413, "too_large", s.ask("POST", answer, too_long, b"{}")),
                (403, "token_refused", s.command(answer, {}, X_LDATm_Console=None)),
                (403, "token_refused", s.command(answer, {}, X_LDATm_Console="wrong")),
                (400, "invalid_json", s.command(answer, b"[]")),
            ]
            s.server.open_streams = limits.OPEN_STREAMS
            asked.append((429, STREAM_CAP_ERROR, s.ask("GET", "/api/runs/run-a/stream")))
            s.server.open_streams = limits.OPEN_STREAMS - 1
            self.assertEqual(s.ask("GET", "/api/runs/run-a/stream").status, 200)
            for status, error, reply in asked:
                self.assertEqual((reply.status, reply.json(), reply.header("Content-Type")), (status, {"error": error}, "application/json; charset=utf-8"), error)
            self.assertEqual({error for _, error, _ in asked}, set(r.error for r in (
                guard.HOST_REFUSED, guard.ORIGIN_REFUSED, guard.NOT_FOUND, guard.METHOD_REFUSED, guard.RUN_UNKNOWN, guard.CONTENT_TYPE,
                guard.TOO_LARGE, guard.TOKEN_REFUSED, guard.INVALID_JSON, guard.TOO_MANY_STREAMS)))

    def test_a_refused_command_changes_no_file(self) -> None:
        """FF-32.2 (ADR 0032): a refused command leaves every file as it was, and the same command admitted does run."""
        with with_stand_ins() as s:
            (s.root / "runs" / "run-a").mkdir()
            answer, before = "/api/runs/run-a/answer", listing(s.root)
            refused = [
                s.ask("POST", answer, {"Content-Type": "application/json", "X-LDATm-Console": s.server.token}, b"{}", host=FOREIGN),
                s.command(answer, {"choice": "a"}, Origin="http://evil.example"),
                s.command(answer, {"choice": "a"}, Sec_Fetch_Site="cross-site"),
                s.command("/api/runs/no-such-run/answer", {"choice": "a"}),
                s.command(answer, {"choice": "a"}, Content_Type="application/x-www-form-urlencoded"),
                s.ask("POST", answer, {"Content-Type": "application/json", "X-LDATm-Console": s.server.token, "Content-Length": str(limits.COMMAND_BODY_BYTES + 1)}, b'{"choice": "a"}'),
                s.command(answer, {"choice": "a"}, X_LDATm_Console=None),
                s.command(answer, {"choice": "a"}, X_LDATm_Console=s.server.token[:-1]),
                s.command(answer, b"not json"),
                s.ask("PUT", answer, {"Content-Type": "application/json", "X-LDATm-Console": s.server.token}, b"{}"),
            ]
            self.assertEqual([r.status for r in refused], [403, 403, 403, 404, 415, 413, 403, 403, 400, 405])
            self.assertEqual(listing(s.root), before)
            admitted = s.command(answer, {"choice": "a"}, Origin=s.origin, Sec_Fetch_Site="same-origin")
            self.assertEqual((admitted.status, admitted.json()), (200, {"ok": True}))
            self.assertEqual(json.loads((s.root / "stand-in-command.json").read_text(encoding="utf-8")), {"choice": "a"})

    def test_the_headers_on_every_reply(self) -> None:
        """FF-32.3 (ADR 0032): every reply carries DR-CN2's headers and none carries an Access-Control header (AC-CN0.5, 0.11)."""
        with with_stand_ins() as s:
            (s.root / "runs" / "run-a").mkdir()
            replies = [
                s.ask("GET", "/"), s.ask("GET", path_for(srv.ROUTES[1], s)), s.ask("GET", "/api/health"), s.ask("GET", "/static/no-such-file.css"),
                s.ask("GET", "/", host=FOREIGN), s.ask("GET", "/", {"Origin": "http://evil.example"}), s.ask("GET", "/nope"),
                s.ask("GET", "/api/runs/no-such-run/rows"), s.ask("GET", "/api/broken"), s.command("/api/runs/run-a/answer", {}, Content_Type="text/plain"),
                s.command("/api/runs/run-a/answer", {}, X_LDATm_Console="wrong"), s.command("/api/runs/run-a/answer", b"[]"), s.command("/api/runs/run-a/answer", {}),
                s.ask("OPTIONS", "/api/runs/run-a/answer", {"Origin": s.origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-ldatm-console"}),
            ]
            self.assertEqual([r.status for r in replies], [200, 200, 200, 404, 403, 403, 404, 404, 500, 415, 403, 400, 200, 405])
            for reply in replies:
                self.assertEqual(header_problems(reply.headers), [], reply.status)

    def test_the_headers_bad_examples(self) -> None:
        """FF-32.3 (ADR 0032): the header check fails on its bad examples: one header dropped, one loosened, one cross-origin header added."""
        good = list(guard.HEADERS)
        self.assertEqual(header_problems(good), [])
        bad = json.loads((bench.BAD / "reply_headers.json").read_text(encoding="utf-8"))
        self.assertEqual(header_problems([tuple(pair) for pair in bad["one_dropped"]]), ["X-Frame-Options is []"])
        self.assertEqual(len(header_problems([tuple(pair) for pair in bad["policy_loosened"]])), 1)
        self.assertEqual(header_problems([tuple(pair) for pair in bad["cross_origin_added"]]), ["Access-Control-Allow-Origin is a cross-origin header"])

    def test_a_method_no_route_takes(self) -> None:
        """FF-32.2 (ADR 0032): OPTIONS, HEAD and a method the server never heard of answer 405, through the guard (AC-CN0.5)."""
        with served() as s:
            for method in ("OPTIONS", "PUT", "DELETE", "PATCH", "BREW", "TRACE", "CONNECT"):
                reply = s.ask(method, "/")
                self.assertEqual((reply.status, reply.json()), (405, {"error": "method_refused"}), method)
                self.assertEqual(header_problems(reply.headers), [], method)
            head = s.ask("HEAD", "/")
            self.assertEqual((head.status, head.body, header_problems(head.headers)), (405, b"", []))
            self.assertEqual(s.ask("BREW", "/", host=FOREIGN).json(), {"error": "host_refused"})

    def test_a_request_that_is_not_http(self) -> None:
        """FF-32.3 (ADR 0032): a request the server can't parse, and one in the oldest form, still get a status line and the headers."""
        with served() as s:
            for sent in (b"GARBAGE\r\n\r\n", b"GET /\r\n\r\n", b"GET / HTTP/9.9\r\n\r\n", b"GET /" + b"a" * 70000 + b" HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n"):
                got = raw(s, sent)
                head, _, _body = got.partition(b"\r\n\r\n")
                lines = head.decode("latin-1").split("\r\n")
                self.assertRegex(lines[0], r"^HTTP/1\.[01] \d{3} ", sent[:20])
                self.assertNotEqual(lines[0].split()[1], "200", sent[:20])
                headers = [tuple(part.strip() for part in line.split(":", 1)) for line in lines[1:]]
                self.assertEqual(header_problems(headers), [], sent[:20])

    def test_a_route_that_fails(self) -> None:
        """AC-CN0.13 (ADR 0032): a route that raises answers 500 server_error, and the reason reaches no reply and no log line."""
        with with_stand_ins() as s:
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                reply = s.ask("GET", "/api/broken")
            self.assertEqual((reply.status, reply.json()), (500, {"error": "server_error"}))
            self.assertNotIn("fixture-private-line", reply.text() + " ".join(s.lines) + err.getvalue())

    def test_the_log_lines(self) -> None:
        """AC-CN0.13 (ADR 0032): a log line holds a time, a route name and a status, and no body, token, path or run text."""
        with with_stand_ins() as s:
            (s.root / "runs" / "run-a").mkdir()
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                s.ask("GET", "/")
                s.ask("GET", "/static/no-such-private-name.css?private-query=1")
                s.ask("GET", "/api/health", {"User-Agent": "private-agent"})
                s.command("/api/runs/run-a/answer", {"text": "private-body-text"})
                s.command("/api/runs/run-a/answer", {"text": "private-body-text"}, X_LDATm_Console="private-wrong-token")
                s.ask("GET", "/", host="private-host.example")
                raw(s, b"PRIVATE-GARBAGE\r\n\r\n")
            names = "|".join(sorted({r.name for r in s.server.rules.routes} | {"-"}))
            for line in s.lines:
                self.assertRegex(line, rf"^\d{{4}}-\d\d-\d\dT\d\d:\d\d:\d\dZ ({names}) \d{{3}}$")
            self.assertEqual([line.split(" ", 1)[1] for line in s.lines], ["page 200", "static 404", "health 200", "stand_in_answer 200", "- 403", "- 403", "- 400"])
            written = " ".join(s.lines) + err.getvalue()
            for private in ("private", "PRIVATE", s.server.token, "run-a"):
                self.assertNotIn(private, written)
            self.assertEqual(err.getvalue(), "")


class TokenPageAndStatic(unittest.TestCase):
    def test_the_token_is_in_the_page(self) -> None:
        """AC-CN0.12 (ADR 0032): GET / gives the page with the session token in its meta tag, once."""
        with served() as s:
            reply = s.ask("GET", "/")
            self.assertEqual((reply.status, reply.header("Content-Type")), (200, "text/html; charset=utf-8"))
            found = re.findall(r'<meta name="ldatm-console-token" content="([^"]*)">', reply.text())
            self.assertEqual(found, [s.server.token])
            self.assertEqual(reply.text().count(s.server.token), 1)
            self.assertEqual(s.ask("GET", "/?selfcheck=1").text(), reply.text())

    def test_the_token_is_new_and_long_enough(self) -> None:
        """AC-CN0.12 (ADR 0032): the session token is made at each start from at least 32 random bytes."""
        with served() as one, served() as two:
            self.assertNotEqual(one.server.token, two.server.token)
            for s in (one, two):
                self.assertRegex(s.server.token, r"^[A-Za-z0-9_-]+$")
                padded = s.server.token + "=" * (-len(s.server.token) % len("abcd"))
                self.assertGreaterEqual(len(base64.urlsafe_b64decode(padded)), limits.SESSION_TOKEN_BYTES)
        self.assertGreaterEqual(limits.SESSION_TOKEN_BYTES, 32)

    def test_the_token_is_nowhere_else(self) -> None:
        """AC-CN0.12 (ADR 0032): the session token is in no other reply, no file and no log line."""
        with with_stand_ins() as s:
            (s.root / "runs" / "run-a").mkdir()
            before = listing(s.root)
            token = s.server.token
            static_before = {p.name: p.read_bytes() for p in bench.STATIC.iterdir() if p.is_file()}
            bodies = [s.ask("GET", "/api/health").text(), s.command("/api/runs/run-a/answer", {}, X_LDATm_Console="wrong").text(), s.ask("GET", "/nope").text()]
            bodies += [s.ask("GET", f"/static/{name}").text() for name in s.server.static]
            bodies += [value for reply in (s.ask("GET", "/"), s.ask("GET", "/api/health")) for _, value in reply.headers]
            self.assertTrue(all(token not in text for text in bodies + s.lines))
            (s.root / "stand-in-command.json").unlink(missing_ok=True)
            self.assertEqual(listing(s.root), before)
            self.assertEqual({p.name: p.read_bytes() for p in bench.STATIC.iterdir() if p.is_file()}, static_before)
            self.assertTrue(all(token.encode() not in data for data in static_before.values()))

    def test_a_command_needs_the_servers_token(self) -> None:
        """FF-32.2 (ADR 0032): a command with a wrong token is refused 403 and one with the page's token is admitted (AC-CN0.3)."""
        with with_stand_ins() as s, with_stand_ins() as other:
            for one in (s, other):
                (one.root / "runs" / "run-a").mkdir()
            page_token = re.search(r'name="ldatm-console-token" content="([^"]*)"', s.ask("GET", "/").text()).group(1)
            for token in ("wrong", "", other.server.token, page_token + "x"):
                reply = s.command("/api/runs/run-a/answer", {"choice": "a"}, X_LDATm_Console=token)
                self.assertEqual((reply.status, reply.json()), (403, {"error": "token_refused"}), token[:5])
            self.assertFalse((s.root / "stand-in-command.json").exists())
            self.assertEqual(s.command("/api/runs/run-a/answer", {"choice": "a"}, X_LDATm_Console=page_token).status, 200)

    def test_static_files_come_from_the_list(self) -> None:
        """DR-CN1 (ADR 0032): GET /static/<name> gives a file of the list made at start, with its type, and 404 for any other name."""
        with contextlib.ExitStack() as stack:
            folder = pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
            (folder / "index.html").write_text((bench.STATIC / "index.html").read_text(encoding="utf-8"), encoding="utf-8")
            (folder / "app.mjs").write_text("export const one = 1;\n", encoding="utf-8")
            (folder / "look.css").write_text("body { margin: 0; }\n", encoding="utf-8")
            (folder / "notes.txt").write_text("not a type the page loads\n", encoding="utf-8")
            (folder / ".hidden.css").write_text("x\n", encoding="utf-8")
            (folder / "deeper").mkdir()
            (folder / "deeper" / "inner.css").write_text("x\n", encoding="utf-8")
            outside = folder.parent / f"{folder.name}-outside.css"
            outside.write_text("outside the static folder\n", encoding="utf-8")
            stack.callback(outside.unlink)
            (folder / "linked.css").symlink_to(outside)
            s = stack.enter_context(served(static_dir=folder))
            self.assertEqual(sorted(s.server.static), ["app.mjs", "look.css"])
            script, style = s.ask("GET", "/static/app.mjs"), s.ask("GET", "/static/look.css")
            self.assertEqual((script.status, script.header("Content-Type"), script.text()), (200, "text/javascript; charset=utf-8", "export const one = 1;\n"))
            self.assertEqual((style.status, style.header("Content-Type")), (200, "text/css; charset=utf-8"))
            (folder / "late.css").write_text("made after the start\n", encoding="utf-8")
            for name in ("late.css", "notes.txt", ".hidden.css", "linked.css", "index.html", "deeper", "inner.css", "..", "%2e%2e", "app.mjs%00", "APP.MJS", f"..%2f{outside.name}"):
                reply = s.ask("GET", f"/static/{name}")
                self.assertEqual((reply.status, reply.json()), (404, {"error": "not_found"}), name)
            (folder / "app.mjs").unlink()
            self.assertEqual(s.ask("GET", "/static/app.mjs").status, 404)

    def test_a_page_without_the_token_tag_is_not_served(self) -> None:
        """AC-CN0.12 (ADR 0032): a page file with no place for the token stops the server at its start."""
        with contextlib.ExitStack() as stack:
            folder = pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory()))
            (folder / "index.html").write_text("<!doctype html><title>no token tag</title>", encoding="utf-8")
            with self.assertRaises(ValueError):
                srv.make_server(runs_root=folder, port=0, run=bench.no_listeners, log=lambda line: None, static_dir=folder)

    def test_main_prints_an_address_with_no_token(self) -> None:
        """AC-CN0.12 (ADR 0032): the command serves only with --serve, and the one line it prints is the address, with no token in it."""
        seen: list = []
        out, err = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as stack:
            root = pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory()))
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(err))
            self.assertEqual(srv.main(["--subjects-root", str(root)], run=bench.no_listeners, serve=seen.append), 2)
            self.assertEqual((seen, out.getvalue()), ([], ""))
            self.assertEqual(srv.main(["--subjects-root", str(root), "--serve", "--port", "0"], run=bench.no_listeners, serve=seen.append), 0)
        self.assertEqual(len(seen), 1)
        printed = json.loads(out.getvalue())
        self.assertEqual(printed, {"serving": f"http://localhost:{seen[0].server_address[1]}/"})
        self.assertNotIn(seen[0].token, out.getvalue() + err.getvalue())
        self.assertEqual(seen[0].rules.runs_root, root.resolve() / "runs")
        with self.assertRaises(OSError):
            seen[0].socket.getsockname()  # main closed the socket when serving ended


if __name__ == "__main__":
    unittest.main()
