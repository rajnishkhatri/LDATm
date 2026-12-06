#!/usr/bin/env python3
"""The axial-coding form's local server, for AC-X9 to AC-X14 and AC-N12 of the wave-1 spec.

Usage:  python3 ax_serve.py --set SET [--round 1] [--port 8772] [--binding PATH]
Then the person opens http://127.0.0.1:<port>/ in their own browser.

An agent never opens a real form page: every visit lands in the person's log. To test the
form, copy the set, the ledger and the binding to a scratch workspace and serve the copy on
its own port.

It serves one page, the built form `<evidence_home>/sets/<set>/axial-coding-form-r<round>.html`
(ax_build_form.py writes it), and these endpoints, on 127.0.0.1 only:

  GET  /api/ax/state    the ledger's counted rows, labels.csv's marks for the round, the log's
                        latest decision per item, the draft groups' state, and what `record`
                        has not applied yet
  POST /api/ax/events   append events to axial-coding-events.jsonl
  GET  /api/ax/export   the export JSON, built from the log on disk

What POST /api/ax/events does:
  - A decision line (a row's wording or class, a mark, a draft group, the close) is stamped
    with the author from the binding's `labelers`, never from the page; the server refuses to
    start if there is none.
  - A line with no decision (session start or end, export) is stamped
    `author = "unattributed"`: the server cannot tell who has the page open (AC-N12).
  - It stamps each line with schema eval.axial_coding.event/2, the server's time, an event id,
    the set, the round and labels.csv's hash.
  - It ignores a (session_id, seq) pair it has already logged, so a resent queue is never
    appended twice (AC-X9), whichever tab sends it (AC-N11).
  - It writes each line under a lock, then flushes and fsyncs before answering. No line is
    ever edited or removed.
  - It refuses a request from another origin or host, a body that is not JSON, one over 1 MB,
    an unknown event, an author set by the page, or a decision ax_log.py would reject.
It runs nothing else, opens no trace file, and writes nothing but the log.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True
if (_here := __import__("os").path.dirname(__import__("os").path.abspath(__file__))) not in sys.path:
    sys.path.insert(0, _here)  # the sibling scripts import under python -I (or -P) too

import argparse
import fcntl
import http.server
import json
import os
import pathlib
import tempfile
import threading
import urllib.error
import urllib.request
import uuid

import ax_log

MAX_BODY = 1_000_000
MAX_EVENTS = 500


class Log:
    """The append-only decision log for one set and round."""

    def __init__(self, info: ax_log.SetInfo, round_n: int, author: str):
        self.info, self.round, self.author = info, round_n, author
        self.lock = threading.Lock()
        self.pairs: set[tuple[str, int]] = set()
        self.lines = 0
        for _, obj, _ in ax_log.read_lines(info.log):
            self.lines += 1
            if obj:
                self.pairs.add((obj.get("session_id"), obj.get("seq")))

    def row_ids(self) -> set[str]:
        rows = ax_log.load_ledger(self.info.ledger)["rows"]
        return {r.get("id") for r in rows if r.get("state") in ax_log.COUNTED}

    def groups(self) -> dict:
        return {it["id"]: it for it in ax_log.load_proposals(self.info, self.round)["items"]}

    def validate(self, ev, row_ids: set[str], groups: dict) -> str:
        if not isinstance(ev, dict):
            return "an event is not an object"
        if ev.get("event") not in ax_log.EVENTS:
            return f"unknown event {ev.get('event')!r}"
        sid = ev.get("session_id")
        if not isinstance(sid, str) or not (8 <= len(sid) <= 64) or not sid.replace("-", "").isalnum():
            return "session_id must be 8 to 64 letters, digits or dashes"
        if not isinstance(ev.get("seq"), int) or ev["seq"] < 1:
            return "seq must be a whole number from 1"
        if "author" in ev:
            return "the page may not set author; the server takes it from the binding"
        data = ev.get("data", {})
        if not isinstance(data, dict):
            return "data must be an object"
        if ev["event"] in ax_log.DECISIONS:
            probs = ax_log.data_problems(ev["event"], data, self.info, row_ids, groups)
            if probs:
                return "decision rejected: " + "; ".join(probs[:3])
        return ""

    def append(self, events: list) -> tuple[list[str], list[dict]]:
        acked, problems, out = [], [], []
        row_ids, groups = self.row_ids(), self.groups()
        labels_sha = ax_log.sha256(self.info.labels)
        for ev in events:
            why = self.validate(ev, row_ids, groups)
            if why:
                key = f"{ev.get('session_id')}:{ev.get('seq')}" if isinstance(ev, dict) else ""
                problems.append({"key": key, "error": why})
                continue
            pair = (ev["session_id"], ev["seq"])
            if pair in self.pairs:
                acked.append(f"{pair[0]}:{pair[1]}")
                continue
            line = {
                "schema": ax_log.SCHEMA,
                "event_id": uuid.uuid4().hex,
                "ts": ax_log.now_iso(),
                "client_ts": str(ev.get("client_ts", ""))[:40],
                "session_id": ev["session_id"],
                "seq": ev["seq"],
                "event": ev["event"],
                "set": self.info.name,
                "round": self.round,
                "labels_sha256": labels_sha,
                "author": self.author if ev["event"] in ax_log.DECISIONS else ax_log.UNATTRIBUTED,
                "data": ev.get("data", {}),
            }
            out.append((pair, json.dumps(line, ensure_ascii=False, separators=(",", ":"))))
        if out:
            with self.lock, self.info.log.open("a", encoding="utf-8") as fh:
                fcntl.flock(fh, fcntl.LOCK_EX)
                try:
                    for pair, text in out:
                        if pair in self.pairs:
                            acked.append(f"{pair[0]}:{pair[1]}")
                            continue
                        fh.write(text + "\n")
                        self.pairs.add(pair)
                        self.lines += 1
                        acked.append(f"{pair[0]}:{pair[1]}")
                    fh.flush()
                    os.fsync(fh.fileno())
                finally:
                    fcntl.flock(fh, fcntl.LOCK_UN)
        return acked, problems

    def state(self) -> dict:
        st = ax_log.build_state(self.info, self.round)
        return {"ok": True, "author": self.author, "log": str(self.info.log), "log_lines": self.lines, **st}


class Handler(http.server.BaseHTTPRequestHandler):
    log_store: Log = None
    page: pathlib.Path = None
    port = 0
    quiet = False

    def allowed_host(self) -> bool:
        ok = {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}
        if self.headers.get("Host", "") not in ok:
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin in {f"http://{h}" for h in ok}

    def send_json(self, code: int, payload: dict, download: str = "") -> None:
        raw = json.dumps(payload, ensure_ascii=False, indent=2 if download else None, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if not self.allowed_host():
            self.send_json(403, {"ok": False, "error": "wrong host"})
            return
        path = self.path.split("?")[0]
        try:
            if path in ("/", "/form.html", "/" + self.page.name):
                raw = self.page.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)
            elif path == "/api/ax/state":
                self.send_json(200, self.log_store.state())
            elif path == "/api/ax/export":
                info = self.log_store.info
                self.send_json(200, ax_log.build_export(info, self.log_store.round),
                               download=f"{info.name}-round-{self.log_store.round}-axial-from-log.json")
            else:
                self.send_json(404, {"ok": False, "error": "not found"})
        except ax_log.SetupError as exc:
            self.send_json(500, {"ok": False, "error": str(exc)})

    def do_POST(self) -> None:
        if not self.allowed_host():
            self.send_json(403, {"ok": False, "error": "wrong host or origin"})
            return
        path = self.path.split("?")[0]
        if path != "/api/ax/events":
            self.send_json(404, {"ok": False, "error": "not found"})
            return
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            self.send_json(415, {"ok": False, "error": "send application/json"})
            return
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0 or length > MAX_BODY:
            self.send_json(413, {"ok": False, "error": f"body must be 1 to {MAX_BODY} bytes"})
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(400, {"ok": False, "error": "body is not JSON"})
            return
        events = body.get("events") if isinstance(body, dict) else None
        if not isinstance(events, list) or not events or len(events) > MAX_EVENTS:
            self.send_json(400, {"ok": False, "error": f"send {{\"events\": [...]}} with 1 to {MAX_EVENTS} events"})
            return
        try:
            acked, problems = self.log_store.append(events)
        except ax_log.SetupError as exc:
            self.send_json(500, {"ok": False, "error": str(exc)})
            return
        self.send_json(200 if not problems else 422,
                       {"ok": not problems, "acked": acked, "problems": problems, "log_lines": self.log_store.lines})

    def log_message(self, fmt: str, *args) -> None:
        if not self.quiet:
            sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))


def main() -> int:
    ap = argparse.ArgumentParser(description="The axial-coding form's local server")
    ap.add_argument("--set", required=True)
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--port", type=int, default=8772)
    ap.add_argument("--binding", default="", help="path to .eval/binding.toml (default: found from the working directory)")
    args = ap.parse_args()
    try:
        binding = ax_log.load_binding(pathlib.Path(args.binding) if args.binding else None)
        info = ax_log.SetInfo(binding, args.set)
        ax_log.load_ledger(info.ledger)
    except ax_log.SetupError as exc:
        print(f"ax_serve: {exc}", file=sys.stderr)
        return 2
    if not binding["labelers"]:
        print("ax_serve: the binding's labelers holds no human:<id>, so no author can be stamped", file=sys.stderr)
        return 2
    page = info.dir / f"axial-coding-form-r{args.round}.html"
    if not page.is_file():
        print(f"ax_serve: no form at {page}; run ax_build_form.py --set {args.set} --round {args.round} first", file=sys.stderr)
        return 2
    fails, _ = ax_log.check_log(info)
    if fails:
        print(f"ax_serve: the log has {len(fails)} problems; run ax_log.py check first", file=sys.stderr)
        return 1
    Handler.log_store = Log(info, args.round, binding["labelers"][0])
    Handler.page = page
    Handler.port = args.port
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Axial-coding form for {info.name}, round {args.round}: http://127.0.0.1:{args.port}/", flush=True)
    print(f"  log: {info.log} ({Handler.log_store.lines} lines); decisions stamped {Handler.log_store.author}, visits {ax_log.UNATTRIBUTED}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


# ---------------------------------------------------------------- server fixtures (run by ax_log.py selftest)

def selftest_server() -> list[tuple[str, bool]]:
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        info = ax_log._fixture(pathlib.Path(tmp), ax_log.FIXTURE_PROPOSALS)
        page = info.dir / "axial-coding-form-r1.html"
        page.write_text("<html>form</html>", encoding="utf-8")

        class H(Handler):
            pass

        H.log_store, H.page, H.quiet = Log(info, 1, "human:reader"), page, True
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        H.port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{H.port}"

        def post(body, headers=None):
            raw = body if isinstance(body, bytes) else json.dumps(body).encode()
            req = urllib.request.Request(base + "/api/ax/events", data=raw, method="POST",
                                         headers={"Content-Type": "application/json", **(headers or {})})
            try:
                with urllib.request.urlopen(req) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read() or b"{}")

        items = {it["id"]: it for it in ax_log.load_proposals(info, 1)["items"]}
        sha = ax_log.draft_sha(items["P1"])
        evs = [{"session_id": "tab-one-0001", "seq": 1, "event": "session_started", "data": {}},
               {"session_id": "tab-one-0001", "seq": 2, "event": "group_decided",
                "data": {"group": "P1", "decision": "accept", "why": "", "seen": {"draft_sha256": sha}}}]
        code, j = post({"events": evs})
        lines = [json.loads(x) for x in info.log.read_text().splitlines()]
        out.append(("server: a visit line is stamped unattributed (AC-N12)", code == 200 and lines[0]["author"] == ax_log.UNATTRIBUTED))
        out.append(("server: a group decision is stamped with the binding's person (AC-X14)", lines[1]["author"] == "human:reader" and lines[1]["schema"] == ax_log.SCHEMA))
        code, j = post({"events": evs})
        out.append(("server: a resent queue is acknowledged and written once", code == 200 and len(info.log.read_text().splitlines()) == 2))
        code, j = post({"events": [{"session_id": "tab-one-0001", "seq": 3, "event": "group_decided",
                                    "data": {"group": "P2", "decision": "split", "parts": [], "seen": {"draft_sha256": "x"}}}]})
        out.append(("server: a split with no parts is refused", code == 422))
        code, j = post({"events": [{"session_id": "tab-one-0001", "seq": 4, "event": "group_decided",
                                    "data": {"group": "P9", "decision": "reject", "seen": {"draft_sha256": "x"}}}]})
        out.append(("server: a decision on a group the draft does not hold is refused", code == 422))
        code, j = post({"events": [{"session_id": "tab-one-0001", "seq": 5, "event": "mark_checked", "author": "human:x",
                                    "data": {"trace_id": "run-a", "failure_id": "F01", "present": 1, "seen": {}}}]})
        out.append(("server: an author set by the page is refused", code == 422))
        code, j = post({"events": [{"session_id": "tab-one-0001", "seq": 6, "event": "mark_checked",
                                    "data": {"trace_id": "run-a", "failure_id": "F09", "present": 1, "seen": {}}}]})
        out.append(("server: an unknown row is refused", code == 422))
        code, j = post(b"{nope", None)
        out.append(("server: a body that is not JSON is refused", code == 400))
        code, j = post({"events": evs}, {"Origin": "http://evil.example"})
        out.append(("server: another origin is refused", code == 403))
        with urllib.request.urlopen(base + "/api/ax/state") as r:
            st = json.loads(r.read())
        out.append(("server: state names the undecided draft groups", st["groups"]["waiting"] == ["P2", "P3", "U4"]))
        out.append(("server: the log it wrote passes ax_log check", ax_log.check_log(info)[0] == []))
        srv.shutdown()
        srv.server_close()
    return out


if __name__ == "__main__":
    sys.exit(main())
