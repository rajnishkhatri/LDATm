#!/usr/bin/env python3
"""The open-coding form's local server, for AC-N8 to AC-N12 of the wave-1 spec.

Usage:  python3 oc_serve.py --set SET [--round 1] [--port 8770] [--binding PATH] [--helper PATH]
Then the person opens http://127.0.0.1:<port>/ in their own browser.

An agent never opens a real form page: every visit lands in the person's log. To test the
form, copy the set to a scratch workspace and serve the copy on its own port.

It serves one page, the built form `<evidence_home>/sets/<set>/open-coding-form-r<round>.html`
(oc_build_form.py writes it), and these endpoints, on 127.0.0.1 only:

  GET  /api/oc/state    the log's latest answer per trace (with its line and time), the log's
                        line count, and which traces already have a notes.csv row this round
  POST /api/oc/events   append events to open-coding-events.jsonl
  GET  /api/oc/export   the export JSON, built from the log on disk
  GET  /api/simulator/status, POST /api/simulator/launch
                        only with --helper: a workspace module's sim_status() and launch_app()

What POST /api/oc/events does:
  - An `answer_saved` line holds a decision: the server stamps it with the author from the
    binding's `labelers`, never from the page, and refuses to start if there is none.
  - Every other line (session start or end, trace opened, export) holds no decision, and the
    server cannot tell who has the page open, so it stamps `author = "unattributed"` (AC-N12).
  - It stamps each line with schema eval.open_coding.event/2, the server's time, an event id,
    the set, the round and sample.csv's hash.
  - It ignores a (session_id, seq) pair it has already logged, so a resent queue is never
    appended twice (AC-N9), whichever tab sends it (AC-N11).
  - It writes each line under a lock, then flushes and fsyncs before answering. No line is
    ever edited or removed.
  - It refuses a request from another origin or host, a body that is not JSON, one over 1 MB,
    an unknown event, an author set by the page, or an answer oc_log.py would reject.
It runs nothing else (unless --helper names a module), opens no trace file, and writes
nothing but the log.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True
if (_here := __import__("os").path.dirname(__import__("os").path.abspath(__file__))) not in sys.path:
    sys.path.insert(0, _here)  # the sibling scripts import under python -I (or -P) too

import argparse
import csv
import fcntl
import http.server
import importlib.util
import json
import os
import pathlib
import tempfile
import threading
import urllib.error
import urllib.request
import uuid

import oc_log

MAX_BODY = 1_000_000
MAX_EVENTS = 500


def load_helper(path: str):
    """A workspace's own helper module (fixed targets, no input from the page), or None."""
    if not path:
        return None
    p = pathlib.Path(path)
    if not p.is_file():
        print(f"helper not loaded: no file at {p}", file=sys.stderr)
        return None
    spec = importlib.util.spec_from_file_location("oc_helper", p)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:  # the form works without it
        print(f"helper not loaded: {exc}", file=sys.stderr)
        return None
    return mod if hasattr(mod, "sim_status") and hasattr(mod, "launch_app") else None


class Log:
    """The append-only log for one set and round."""

    def __init__(self, info: oc_log.SetInfo, round_n: int, author: str):
        self.info, self.round, self.author = info, round_n, author
        self.lock = threading.Lock()
        self.pairs: set[tuple[str, int]] = set()
        self.lines = 0
        for _, obj, _ in oc_log.read_lines(info.log):
            self.lines += 1
            if obj:
                self.pairs.add((obj.get("session_id"), obj.get("seq")))

    def validate(self, ev: dict) -> str:
        if not isinstance(ev, dict):
            return "an event is not an object"
        if ev.get("event") not in oc_log.EVENTS:
            return f"unknown event {ev.get('event')!r}"
        sid = ev.get("session_id")
        if not isinstance(sid, str) or not (8 <= len(sid) <= 64) or not sid.replace("-", "").isalnum():
            return "session_id must be 8 to 64 letters, digits or dashes"
        if not isinstance(ev.get("seq"), int) or ev["seq"] < 1:
            return "seq must be a whole number from 1"
        if ev["event"] in oc_log.TRACE_EVENTS and ev.get("trace_id") not in self.info.trace_ids:
            return f"trace_id {ev.get('trace_id')!r} is not an included trace of {self.info.name}"
        if "author" in ev:
            return "the page may not set author; the server takes it from the binding"
        data = ev.get("data", {})
        if not isinstance(data, dict):
            return "data must be an object"
        if ev["event"] == "answer_saved":
            probs = oc_log.answer_problems(data.get("answer"), self.info.stages)
            if probs:
                return "answer rejected: " + "; ".join(probs[:3])
        return ""

    def append(self, events: list[dict]) -> tuple[list[str], list[dict], dict]:
        """Write the new events. Returns ("session_id:seq" keys now on disk, problems, saved answers by trace)."""
        acked, problems, out = [], [], []
        for ev in events:
            why = self.validate(ev)
            if why:
                key = f"{ev.get('session_id')}:{ev.get('seq')}" if isinstance(ev, dict) else ""
                problems.append({"key": key, "error": why})
                continue
            pair = (ev["session_id"], ev["seq"])
            if pair in self.pairs:
                acked.append(f"{pair[0]}:{pair[1]}")  # already on disk: acknowledge, do not append again
                continue
            line = {
                "schema": oc_log.SCHEMA,
                "event_id": uuid.uuid4().hex,
                "ts": oc_log.now_iso(),
                "client_ts": str(ev.get("client_ts", ""))[:40],
                "session_id": ev["session_id"],
                "seq": ev["seq"],
                "event": ev["event"],
                "set": self.info.name,
                "round": self.round,
                "sample_sha256": self.info.sample_sha256,
                "trace_id": ev.get("trace_id") if ev["event"] in oc_log.TRACE_EVENTS else None,
                "author": self.author if ev["event"] in oc_log.DECISIONS else oc_log.UNATTRIBUTED,
                "data": ev.get("data", {}),
            }
            out.append((pair, line))
        saved = {}
        if out:
            with self.lock, self.info.log.open("a", encoding="utf-8") as fh:
                fcntl.flock(fh, fcntl.LOCK_EX)
                try:
                    for pair, line in out:
                        if pair in self.pairs:
                            acked.append(f"{pair[0]}:{pair[1]}")
                            continue
                        fh.write(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n")
                        self.pairs.add(pair)
                        self.lines += 1
                        acked.append(f"{pair[0]}:{pair[1]}")
                        if line["event"] == "answer_saved":
                            saved[line["trace_id"]] = {"ts": line["ts"], "line": self.lines,
                                                       "key": f"{pair[0]}:{pair[1]}"}
                    fh.flush()
                    os.fsync(fh.fileno())
                finally:
                    fcntl.flock(fh, fcntl.LOCK_UN)
        return acked, problems, saved

    def recorded(self) -> dict:
        """Traces with a notes.csv row this round, and which of its cells still read PENDING HUMAN."""
        out = {}
        if not self.info.notes.exists():
            return out
        with self.info.notes.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("round") != str(self.round):
                    continue
                pend = [k for k in ("note", "second_note", "first_bad_stage", "last_good_stage") if r.get(k) == oc_log.PENDING]
                out[r["trace_id"]] = {"reader_label": r.get("reader_label", ""), "pending": pend}
        return out

    def state(self) -> dict:
        latest = oc_log.latest_answers(self.info, self.round)
        return {
            "ok": True,
            "set": self.info.name,
            "round": self.round,
            "author": self.author,
            "log": str(self.info.log),
            "log_lines": self.lines,
            "answers": {tid: {"answer": v["answer"], "ts": v["ts"], "line": v["line"]} for tid, v in latest.items()},
            "recorded": self.recorded(),
        }


class Handler(http.server.BaseHTTPRequestHandler):
    log_store: Log = None
    page: pathlib.Path = None
    sim = None
    port = 0
    quiet = False

    def allowed_host(self) -> bool:
        ok = {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}
        if self.headers.get("Host", "") not in ok:
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin in {f"http://{h}" for h in ok}

    def send_json(self, code: int, payload: dict, download: str = "") -> None:
        raw = json.dumps(payload, ensure_ascii=False, indent=2 if download else None).encode("utf-8")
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
        if path in ("/", "/form.html", "/" + self.page.name):
            raw = self.page.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/api/oc/state":
            self.send_json(200, self.log_store.state())
        elif path == "/api/oc/export":
            info = self.log_store.info
            self.send_json(200, oc_log.build_export(info, self.log_store.round),
                           download=f"{info.name}-round-{self.log_store.round}-notes-from-log.json")
        elif path == "/api/simulator/status" and self.sim:
            self.send_json(200, self.sim.sim_status())
        else:
            self.send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self) -> None:
        if not self.allowed_host():
            self.send_json(403, {"ok": False, "error": "wrong host or origin"})
            return
        path = self.path.split("?")[0]
        length = int(self.headers.get("Content-Length", "0") or "0")
        if path == "/api/simulator/launch" and self.sim:
            if length:
                self.rfile.read(min(length, 4096))
            result = self.sim.launch_app()
            self.send_json(200 if result.get("ok") else 500, result)
            return
        if path != "/api/oc/events":
            self.send_json(404, {"ok": False, "error": "not found"})
            return
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            self.send_json(415, {"ok": False, "error": "send application/json"})
            return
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
        acked, problems, saved = self.log_store.append(events)
        self.send_json(200 if not problems else 422,
                       {"ok": not problems, "acked": acked, "problems": problems, "saved": saved,
                        "log_lines": self.log_store.lines})

    def log_message(self, fmt: str, *args) -> None:
        if not self.quiet:
            sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))


def main() -> int:
    ap = argparse.ArgumentParser(description="The open-coding form's local server")
    ap.add_argument("--set", required=True)
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--port", type=int, default=8770)
    ap.add_argument("--binding", default="", help="path to .eval/binding.toml (default: found from the working directory)")
    ap.add_argument("--helper", default="", help="a workspace module with sim_status() and launch_app(), for the page's simulator button")
    args = ap.parse_args()
    try:
        binding = oc_log.load_binding(pathlib.Path(args.binding) if args.binding else None)
        info = oc_log.SetInfo(binding, args.set)
    except oc_log.SetupError as exc:
        print(f"oc_serve: {exc}", file=sys.stderr)
        return 2
    if not binding["labelers"]:
        print("oc_serve: the binding's labelers holds no human:<id>, so no author can be stamped", file=sys.stderr)
        return 2
    page = info.dir / f"open-coding-form-r{args.round}.html"
    if not page.is_file():
        print(f"oc_serve: no form at {page}; run oc_build_form.py --set {args.set} --round {args.round} first", file=sys.stderr)
        return 2
    fails, _ = oc_log.check_log(info)
    if fails:
        print(f"oc_serve: the log has {len(fails)} problems; run oc_log.py check first", file=sys.stderr)
        return 1
    Handler.log_store = Log(info, args.round, binding["labelers"][0])
    Handler.page = page
    Handler.sim = load_helper(args.helper)
    Handler.port = args.port
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Open-coding form for {info.name}, round {args.round}: http://127.0.0.1:{args.port}/", flush=True)
    print(f"  log: {info.log} ({Handler.log_store.lines} lines); decisions stamped {Handler.log_store.author}, visits {oc_log.UNATTRIBUTED}", flush=True)
    print(f"  simulator helper: {'on' if Handler.sim else 'off'}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


# ---------------------------------------------------------------- server fixtures (run by oc_log.py selftest)

def selftest_server() -> list[tuple[str, bool]]:
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        info = oc_log._fixture(pathlib.Path(tmp))
        page = info.dir / "open-coding-form-r1.html"
        page.write_text("<html>form</html>", encoding="utf-8")

        class H(Handler):
            pass

        H.log_store, H.page, H.sim, H.quiet = Log(info, 1, "human:reader"), page, None, True
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        H.port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        base = f"http://127.0.0.1:{H.port}"

        def post(body, headers=None):
            raw = body if isinstance(body, bytes) else json.dumps(body).encode()
            req = urllib.request.Request(base + "/api/oc/events", data=raw, method="POST",
                                         headers={"Content-Type": "application/json", **(headers or {})})
            try:
                with urllib.request.urlopen(req) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read() or b"{}")

        ans = {"reader_label": "pass", "defer": False, "obs": [], "first": "", "separate": "", "last_good_stage": "", "updated": ""}
        evs = [{"session_id": "tab-one-0001", "seq": 1, "event": "session_started", "data": {}},
               {"session_id": "tab-one-0001", "seq": 2, "event": "answer_saved", "trace_id": "run-b", "data": {"answer": ans}}]
        code, j = post({"events": evs})
        lines = [json.loads(x) for x in info.log.read_text().splitlines()]
        out.append(("server: a visit line is stamped unattributed (AC-N12)", code == 200 and lines[0]["author"] == oc_log.UNATTRIBUTED))
        out.append(("server: a decision line is stamped with the binding's person", lines[1]["author"] == "human:reader" and lines[1]["schema"] == oc_log.SCHEMA))
        out.append(("server: the reply names the saved answer's line, for the page's on-disk echo (AC-N8)", j.get("saved", {}).get("run-b", {}).get("line") == 2))
        code, j = post({"events": evs})
        out.append(("server: a resent queue is acknowledged and written once (AC-N9)", code == 200 and len(info.log.read_text().splitlines()) == 2))
        code, j = post({"events": [{"session_id": "tab-two-0002", "seq": 1, "event": "trace_opened", "trace_id": "run-a", "data": {}},
                                   {"session_id": "tab-one-0001", "seq": 3, "event": "session_ended", "data": {}}]})
        out.append(("server: one tab may send another tab's left-over queue (AC-N11)", code == 200 and len(info.log.read_text().splitlines()) == 4))
        code, j = post({"events": [{"session_id": "tab-one-0001", "seq": 9, "event": "answer_saved", "trace_id": "run-b",
                                    "author": "human:someone", "data": {"answer": ans}}]})
        out.append(("server: an author set by the page is refused", code == 422 and "may not set author" in j["problems"][0]["error"]))
        code, j = post({"events": [{"session_id": "tab-one-0001", "seq": 10, "event": "label_guessed", "data": {}}]})
        out.append(("server: an unknown event is refused", code == 422))
        code, j = post(b"{nope", None)
        out.append(("server: a body that is not JSON is refused", code == 400))
        code, j = post({"events": evs}, {"Origin": "http://evil.example"})
        out.append(("server: another origin is refused", code == 403))
        req = urllib.request.Request(base + "/api/oc/state", headers={"Host": "example.com"})
        try:
            urllib.request.urlopen(req)
            out.append(("server: another host is refused", False))
        except urllib.error.HTTPError as e:
            out.append(("server: another host is refused", e.code == 403))
        with urllib.request.urlopen(base + "/api/oc/state") as r:
            st = json.loads(r.read())
        out.append(("server: state gives the latest answer with its line", st["answers"]["run-b"]["line"] == 2))
        out.append(("server: the log it wrote passes oc_log check", oc_log.check_log(info)[0] == []))
        srv.shutdown()
        srv.server_close()
    return out


if __name__ == "__main__":
    sys.exit(main())
