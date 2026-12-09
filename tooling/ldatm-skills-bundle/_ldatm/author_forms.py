#!/usr/bin/env python3
"""LDATm Author: the ask and review forms (AC-IB3.4, AC-IB3.5, AC-IB6.3, AC-IB6.6).

Subcommands:
  serve     --run-dir D --form ask --ask-id X   Serve one form on 127.0.0.1 until a bound answer arrives
            --run-dir D --form review
  start     Same arguments: serve detached, print {"url", "pid"} as JSON
  selftest  Offline checks with temporary folders; no device, no model

Each served form issues a one-time token (mode 600 next to the request). A post must carry it, and the
answer is written by exclusive create, so a second answer is rejected and the first stays. This is
AC-H4.1's bar: a raised bar, not a cryptographic guarantee against a same-host agent (CQ-H3).
Rows are rendered by code from the cited page source. Model text is labelled as the agent's, escaped,
and never truncated. Applying a decision to author-meta.json is the helper's job, not this module's.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import hashlib
import html
import http.server
import json
import os
import re
import secrets
import stat
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from author_stamp import page_rows
from replay_runtime import ASSIST_DECISION, assist_item

ASK_ID = re.compile(r"ask-[0-9]{4,}")
# AC-IB3.5: A accept, B another row on the right screen, C wrong screen (stop), D free text (binds nothing).
ASK_CHOICES = ("A", "B", "C", "D")
# AC-IB6.2-AC-IB6.4. An approved assist is offered only once Wave C is built (AC-IB9).
REVIEW_DECISIONS = ("approve", "reject", "prevent_in_setup")
ITEM_DECISIONS = ("keep", "prevent_in_setup", "reject")
START_WAIT_S = 5.0


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _nonempty(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def form_paths(run_dir, form: str, ask_id: str | None = None) -> dict[str, Path]:
    """Where a form's request, token, answer and server state live. An ask id is ``ask-NNNN``."""
    run_dir = Path(run_dir)
    if form == "ask":
        if not isinstance(ask_id, str) or not ASK_ID.fullmatch(ask_id):
            raise ValueError("ask_id")
        base = run_dir / "asks"
        return {"request": base / f"{ask_id}.json", "token": base / f"{ask_id}.token",
                "answer": base / f"{ask_id}.answer.json", "server": base / f"{ask_id}.server.json"}
    if form == "review":
        return {"request": run_dir / "review-request.json", "token": run_dir / "review.token",
                "answer": run_dir / "review-decision.json", "server": run_dir / "review-server.json"}
    raise ValueError("form")


def _write_private(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, stat.S_IRUSR | stat.S_IWUSR)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)


def form_token(path: Path) -> str:
    """The form's one-time token: the one already issued, or a new one. A re-served form keeps its token,
    so the sha256 an ask record holds stays the one an answer is bound to."""
    path = Path(path)
    if path.is_file():
        token = path.read_text(encoding="utf-8").strip()
        if token:
            return token
    token = secrets.token_urlsafe(24)
    _write_private(path, (token + "\n").encode("utf-8"))
    return token


def token_sha(path: Path) -> str | None:
    path = Path(path)
    if not path.is_file():
        return None
    token = path.read_text(encoding="utf-8").strip()
    return sha256_text(token) if token else None


def write_answer(paths: dict, token, answer: dict) -> str | None:
    """AC-IB3.4: bind the answer to the form's token and write it by exclusive create.

    Returns ``token_mismatch``, ``already_answered``, or None. The bytes are linked into place whole, so a
    reader never sees half an answer, and a second answer never replaces the first.
    """
    expected = token_sha(paths["token"])
    if expected is None or not _nonempty(token) or not secrets.compare_digest(sha256_text(token), expected):
        return "token_mismatch"
    record = dict(answer, token_sha256=expected, answered_at=utc_now())
    final = Path(paths["answer"])
    tmp = final.with_name(f"{final.name}.{secrets.token_hex(8)}.tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, stat.S_IRUSR | stat.S_IWUSR)
    try:
        os.write(fd, (json.dumps(record, sort_keys=True) + "\n").encode("utf-8"))
    finally:
        os.close(fd)
    try:
        os.link(tmp, final)
    except FileExistsError:
        return "already_answered"
    finally:
        tmp.unlink(missing_ok=True)
    return None


def bound_answer(paths: dict) -> tuple[dict | None, str | None]:
    """``(answer, None)`` when a bound answer exists, ``(None, None)`` while none does, and
    ``(None, reason)`` for an answer file that is unreadable or not bound to the form's token."""
    answer_path = Path(paths["answer"])
    if not answer_path.exists():
        return None, None
    try:
        answer = json.loads(answer_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, "answer_unreadable"
    expected = token_sha(paths["token"])
    if not isinstance(answer, dict) or expected is None or answer.get("token_sha256") != expected:
        return None, "answer_unbound"
    return answer, None


def set_aside(paths: dict) -> Path | None:
    """Move a rejected answer file aside, kept for the record, so the form can accept a bound one."""
    answer = Path(paths["answer"])
    if not answer.exists():
        return None
    number = 1
    while True:
        target = answer.with_name(f"{answer.name[:-len('.json')]}.rejected-{number}.json")
        try:
            os.link(answer, target)
            break
        except FileExistsError:
            number += 1
    answer.unlink()
    return target


def _inside(run_dir: Path, relative) -> Path | None:
    if not isinstance(relative, str) or relative == "":
        return None
    path = (run_dir / relative).resolve()
    root = run_dir.resolve()
    return path if path == root or root in path.parents else None


def _row_query(row: dict) -> str:
    """The query a picked row binds: its accessibility id, else its label, else its candidate id."""
    for key in ("name", "label"):
        if _nonempty(row.get(key)):
            return row[key]
    return row["candidate_id"]


def ask_rows(run_dir, request: dict) -> list[dict]:
    """The cited observe's distinguishing rows (a name, label or value), read by code from its page source."""
    path = _inside(Path(run_dir), request.get("observe_path"))
    if path is None or not path.is_file():
        raise FileNotFoundError("observe_path")
    rows = [row for row in page_rows(path.read_text(encoding="utf-8"))
            if any(_nonempty(row.get(key)) for key in ("name", "label", "value"))]
    return [dict(row, query=_row_query(row)) for row in rows]


def ask_answer_reason(rows: list[dict], answer: dict) -> str | None:
    choice = answer.get("choice")
    if choice not in ASK_CHOICES:
        return "choice"
    if choice == "B" and answer.get("picked_row") not in {row["query"] for row in rows}:
        return "picked_row"
    if choice == "D" and not _nonempty(answer.get("free_text")):
        return "free_text"
    return None


def _ask_fields(answer: dict) -> dict:
    kept = {"choice": answer["choice"]}
    if answer["choice"] == "B":
        kept["picked_row"] = answer["picked_row"]
    if answer["choice"] == "D":
        kept["free_text"] = answer["free_text"]
    return kept


def review_answer_reason(request: dict, answer: dict) -> str | None:
    """AC-IB6.2, AC-IB6.3: an approval names a reviewer, keeps every trigger item, and justifies itself;
    a rejection gives a reason; "prevent in setup" gives a note."""
    decision = answer.get("decision")
    if decision not in REVIEW_DECISIONS:
        return "decision"
    if decision == "reject":
        return None if _nonempty(answer.get("reason")) else "reason"
    if decision == "prevent_in_setup":
        return None if _nonempty(answer.get("note")) else "note"
    if not _nonempty(answer.get("reviewer")):
        return "reviewer"
    if not _nonempty(answer.get("justification")):
        return "justification"
    items = [item for item in request.get("items") or [] if isinstance(item, dict)]
    ids = [item.get("id") for item in items]
    decisions = answer.get("decisions")
    if not isinstance(decisions, dict) or sorted(decisions) != sorted(ids):
        return "decisions"
    # AC-IB6.4, AC-IB9.1: an approval keeps every item; a dismiss or skip helper step with a checked trigger may
    # be kept as an assist (IB56).
    if any(decisions[item.get("id")] != "keep"
           and not (decisions[item.get("id")] == ASSIST_DECISION and assist_offered(item)) for item in items):
        return "decisions"
    return None


def assist_offered(item) -> bool:
    """IB56: "approved assist" only where stamp can make one: a dismiss or skip helper item whose stamped step
    carries the trigger stamp checked (AC-IB9.2). Without it the re-stamp could only refuse."""
    return assist_item(item) and isinstance(item.get("assist_trigger"), dict)


def _review_fields(answer: dict) -> dict:
    keys = ("decision", "reviewer", "decisions", "justification", "reason", "note")
    return {key: answer[key] for key in keys if key in answer}


_STYLE = """
body{font:15px/1.45 -apple-system,system-ui,sans-serif;margin:24px;max-width:1100px;color:#1a1a1a}
pre{white-space:pre-wrap;word-break:break-word;background:#f6f6f4;padding:8px;border-radius:6px;margin:4px 0}
.agent{border-left:4px solid #b26b00;padding-left:10px}
.agent h3:after{content:" (the agent's words)";font-weight:normal;color:#b26b00;font-size:13px}
table{border-collapse:collapse;width:100%;margin:8px 0}
td,th{border:1px solid #ddd;padding:4px 6px;text-align:left;vertical-align:top}
tr.proposed td{background:#fff3c4;font-weight:600}
section.step{border:1px solid #ddd;border-radius:8px;padding:10px;margin:12px 0}
section.step.trigger{border:2px solid #c2410c;background:#fff7ed}
.item{color:#c2410c;font-weight:600}
fieldset{margin:12px 0}
"""


def _esc(value) -> str:
    return html.escape(value if isinstance(value, str) else json.dumps(value, sort_keys=True), quote=True)


def _agent_block(title: str, text) -> str:
    return f'<div class="agent"><h3>{_esc(title)}</h3><pre>{_esc(text if text is not None else "")}</pre></div>'


def _rows_table(rows: list[dict], proposed: set | None = None, pick: bool = False) -> str:
    proposed = proposed or set()
    head = "<tr>" + ("<th>Pick</th>" if pick else "") + "<th>Row</th><th>Type</th><th>Name</th><th>Label</th><th>Value</th></tr>"
    body = []
    for row in rows:
        marked = bool({row.get("candidate_id"), row.get("name"), row.get("label"), row.get("query")} & proposed)
        cells = (f'<td><input type="radio" name="picked_row" value="{_esc(row.get("query"))}"></td>' if pick else "")
        cells += "".join(f"<td>{_esc(row.get(key) or '')}</td>" for key in ("candidate_id", "type", "name", "label", "value"))
        body.append(f'<tr class="proposed">{cells}</tr>' if marked else f"<tr>{cells}</tr>")
    return f"<table>{head}{''.join(body)}</table>"


_SUBMIT_JS = """
<script>
document.getElementById('f').addEventListener('submit', async (e) => {
  e.preventDefault();
  const data = {};
  for (const [k, v] of new FormData(e.target).entries()) {
    if (k.startsWith('item:')) { (data.decisions = data.decisions || {})[k.slice(5)] = v; } else { data[k] = v; }
  }
  const r = await fetch('/submit', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)});
  document.getElementById('out').textContent = r.status + ' ' + await r.text();
});
</script>
"""


def render_ask_html(request: dict, rows: list[dict], token: str) -> str:
    """AC-IB3.5: the prose step, the agent's proposal and reason, the cited rows with the proposed ones
    highlighted, and the four choices."""
    proposed = {row for row in request.get("rows") or [] if isinstance(row, str)}
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>LDATm ask {_esc(request.get("ask_id"))}</title>
<style>{_STYLE}</style></head><body>
<h1>Ask {_esc(request.get("ask_id"))}: step {_esc(request.get("step_index"))}, trigger {_esc(request.get("trigger"))}</h1>
<h2>Prose step {_esc(request.get("prose_step"))}</h2><pre>{_esc(request.get("prose_text") or "")}</pre>
<p>Named target: <b>{_esc(request.get("phrase") or "(none)")}</b></p>
{_agent_block("Agent's proposal", request.get("proposal"))}
{_agent_block("Agent's reason", request.get("reason"))}
<form id="f">
<input type="hidden" name="token" value="{_esc(token)}">
<h2>Rows on the cited screen ({_esc(request.get("observe_path"))}), read from its page source</h2>
{_rows_table(rows, proposed, pick=True)}
<fieldset><legend>Your answer</legend>
<label><input type="radio" name="choice" value="A"> A: accept the proposal</label><br>
<label><input type="radio" name="choice" value="B"> B: right screen, another anchor (pick a row above)</label><br>
<label><input type="radio" name="choice" value="C"> C: wrong screen, stop the run</label><br>
<label><input type="radio" name="choice" value="D"> D: free text (binds nothing; the agent must ask again)</label><br>
<textarea name="free_text" rows="4" cols="80"></textarea>
</fieldset>
<button type="submit">Send answer</button></form><pre id="out"></pre>{_SUBMIT_JS}</body></html>"""


def _item_choices(item: dict) -> tuple[str, ...]:
    """AC-IB6.4: "approved assist" is offered only for a helper step that replay may assist (AC-IB9.2, IB56)."""
    if assist_offered(item):
        return ("keep", ASSIST_DECISION, "prevent_in_setup", "reject")
    return ITEM_DECISIONS if item.get("helper") else ("keep", "reject")


def render_review_html(request: dict, token: str) -> str:
    """AC-IB6.6: every authored step beside its prose step, unchanged ones included, each trigger item
    highlighted with its rows before and after, its anchor, the agent's reason, and any ask and answer."""
    items = [item for item in request.get("items") or [] if isinstance(item, dict)]
    by_step: dict = {}
    for item in items:
        by_step.setdefault(item.get("step_index"), []).append(item)
    sections = []
    for step in request.get("steps") or []:
        index = step.get("step_index")
        flagged = by_step.get(index, [])
        prose = "".join(f"<p><b>Prose {_esc(ref.get('ref'))}</b></p><pre>{_esc(ref.get('text') or '')}</pre>"
                        for ref in step.get("prose") or []) or "<p><i>No prose step (helper step)</i></p>"
        flags = "".join(f'<p class="item">{_esc(item.get("id"))} {_esc(item.get("trigger"))}: '
                        f'{_esc(item.get("summary") or "")}</p>' for item in flagged)
        asks = "".join(
            _agent_block(f"Ask {ask.get('ask_id')} proposal", ask.get("proposal"))
            + _agent_block(f"Ask {ask.get('ask_id')} reason", ask.get("reason"))
            + f"<p>Answer: <code>{_esc(ask.get('answer'))}</code></p>"
            for ask in step.get("asks") or []
        )
        reason = _agent_block("Agent's reason", step.get("agent_reason")) if step.get("agent_reason") else ""
        sections.append(
            f'<section class="step{" trigger" if flagged else ""}"><h2>Step {_esc(index)}</h2>{flags}'
            f'<table><tr><th>Prose</th><th>Authored step</th></tr><tr><td>{prose}</td>'
            f'<td><pre>{_esc(json.dumps(step.get("authored"), indent=2, sort_keys=True))}</pre>'
            f'<p>Arrival anchor: <code>{_esc(step.get("arrival_query") or "(none)")}</code></p></td></tr></table>'
            f'{reason}{asks}<h3>Rows before</h3>{_rows_table(step.get("rows_before") or [])}'
            f'<h3>Rows after</h3>{_rows_table(step.get("rows_after") or [])}</section>'
        )
    run_items = "".join(f'<p class="item">{_esc(item.get("id"))} {_esc(item.get("trigger"))}: '
                        f'{_esc(item.get("summary") or "")}</p>' for item in by_step.get(None, []))
    unnamed = "".join(f"<p><b>Prose {_esc(ref.get('ref'))}</b> (no authored step)</p><pre>{_esc(ref.get('text') or '')}</pre>"
                      for ref in request.get("prose_unnamed") or [])
    selects = "".join(
        f'<p>{_esc(item.get("id"))} {_esc(item.get("trigger"))}: <select name="item:{_esc(item.get("id"))}">'
        + "".join(f'<option value="{choice}">{choice.replace("_", " ")}</option>'
                  for choice in _item_choices(item))
        + "</select></p>"
        for item in items
    )
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>LDATm review {_esc(request.get("run_id"))}</title>
<style>{_STYLE}</style></head><body>
<h1>Review {_esc(request.get("run_id"))}</h1>
<p>{len(items)} trigger item(s). Every authored step is shown beside its prose step.</p>
{run_items}{unnamed}{''.join(sections)}
<form id="f"><input type="hidden" name="token" value="{_esc(token)}">
<fieldset><legend>Decision</legend>
<label>Reviewer <input name="reviewer"></label><br>{selects}
<label><input type="radio" name="decision" value="approve"> Approve (every item kept, a dismiss or skip helper step perhaps as an approved assist; justification required)</label><br>
<label><input type="radio" name="decision" value="reject"> Reject the test (reason required)</label><br>
<label><input type="radio" name="decision" value="prevent_in_setup"> Prevent in setup (note required)</label><br>
<label>Justification<br><textarea name="justification" rows="3" cols="80"></textarea></label><br>
<label>Reason (reject)<br><textarea name="reason" rows="2" cols="80"></textarea></label><br>
<label>Note (prevent in setup)<br><textarea name="note" rows="2" cols="80"></textarea></label>
</fieldset><button type="submit">Send decision</button></form><pre id="out"></pre>{_SUBMIT_JS}</body></html>"""


def make_server(run_dir, form: str, ask_id: str | None = None, port: int = 0):
    """One form on 127.0.0.1. It stops serving after it writes a bound answer."""
    run_dir = Path(run_dir)
    paths = form_paths(run_dir, form, ask_id)
    request = json.loads(paths["request"].read_text(encoding="utf-8"))
    rows = ask_rows(run_dir, request) if form == "ask" else []
    token = form_token(paths["token"])
    page = (render_ask_html(request, rows, token) if form == "ask" else render_review_html(request, token)).encode("utf-8")

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            return

        def _send(self, code: int, body: bytes, kind: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "SAMEORIGIN")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: dict) -> None:
            self._send(code, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            if self.path.split("?", 1)[0] not in ("/", "/index.html"):
                self._json(404, {"error": "not_found"})
                return
            self._send(200, page, "text/html; charset=utf-8")

        def do_POST(self) -> None:
            if self.path != "/submit":
                self._json(404, {"error": "not_found"})
                return
            try:
                sub = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._json(400, {"error": "invalid_json"})
                return
            if not isinstance(sub, dict):
                self._json(400, {"error": "invalid_json"})
                return
            supplied = sub.pop("token", None)
            expected = token_sha(paths["token"])
            if expected is None or not _nonempty(supplied) or not secrets.compare_digest(sha256_text(supplied), expected):
                self._json(403, {"error": "token_mismatch"})
                return
            reason = ask_answer_reason(rows, sub) if form == "ask" else review_answer_reason(request, sub)
            if reason:
                self._json(400, {"error": reason})
                return
            answer = _ask_fields(sub) if form == "ask" else _review_fields(sub)
            if form == "ask":
                answer["ask_id"] = ask_id
            refused = write_answer(paths, supplied, answer)
            if refused:
                self._json(409 if refused == "already_answered" else 403, {"error": refused})
                return
            self._json(200, {"status": "answered"})
            threading.Thread(target=self.server.shutdown, daemon=True).start()

    return http.server.HTTPServer(("127.0.0.1", port), Handler), token


def cmd_serve(args: argparse.Namespace) -> int:
    paths = form_paths(args.run_dir, args.form, args.ask_id)
    httpd, _token = make_server(args.run_dir, args.form, args.ask_id, int(args.port))
    port = httpd.server_address[1]
    state = {"url": f"http://127.0.0.1:{port}/", "port": port, "pid": os.getpid()}
    paths["server"].write_text(json.dumps(state) + "\n", encoding="utf-8")
    print(json.dumps(state), flush=True)
    try:
        httpd.serve_forever()
    finally:
        httpd.server_close()
    return 0


def start_form(run_dir, form: str, ask_id: str | None = None) -> tuple[dict | None, str | None]:
    """Serve a form detached, so it outlives the calling process while the run is paused."""
    paths = form_paths(run_dir, form, ask_id)
    if not paths["request"].is_file():
        return None, "request_missing"
    paths["server"].unlink(missing_ok=True)
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "serve", "--run-dir", str(run_dir), "--form", form]
    if ask_id is not None:
        command += ["--ask-id", ask_id]
    proc = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    deadline = time.monotonic() + START_WAIT_S
    while time.monotonic() < deadline:
        if paths["server"].is_file():
            try:
                return json.loads(paths["server"].read_text(encoding="utf-8")), None
            except (OSError, json.JSONDecodeError):
                pass
        if proc.poll() is not None:
            return None, "form_exited"
        time.sleep(0.05)
    proc.terminate()
    return None, "form_start_timeout"


def cmd_start(args: argparse.Namespace) -> int:
    state, reason = start_form(args.run_dir, args.form, args.ask_id)
    if reason:
        print(json.dumps({"result": "refused", "reason": reason}))
        return 2
    print(json.dumps(state))
    return 0


def _post(url: str, body: dict) -> tuple[int, dict]:
    import urllib.error
    import urllib.request

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(url + "submit", data=json.dumps(body).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json"})
    try:
        with opener.open(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def _get(url: str) -> tuple[int, str]:
    import urllib.request

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=5) as response:
        return response.status, response.read().decode("utf-8")


def _expect(condition: bool, msg: str) -> None:
    if not condition:
        raise AssertionError(msg)


def _ask_request(ask_id: str, proposal: str) -> dict:
    return {"ask_id": ask_id, "step_index": 1, "trigger": "T1", "prose_step": "E",
            "prose_text": "The app shows the My Site screen for the site.", "phrase": "My Site",
            "proposal": proposal, "reason": "No row says My Site & the site title row is unique.",
            "rows": ["site-title-button"], "observe_path": "sources/observe-0002.xml"}


def _selftest_ask_form(run: Path) -> None:
    proposal = "<script>alert(1)</script> " + ("x" * 100_000) + " END"
    request = _ask_request("ask-0001", proposal)
    paths = form_paths(run, "ask", "ask-0001")
    paths["request"].write_text(json.dumps(request) + "\n", encoding="utf-8")
    rows = ask_rows(run, request)
    page = render_ask_html(request, rows, "token-value")
    _expect("<script>alert(1)" not in page and "&lt;script&gt;alert(1)&lt;/script&gt;" in page,
            "AC-IB3.5: a <script> in the proposal renders escaped")
    _expect(html.escape(proposal, quote=True) in page, "AC-IB6.6: a 100 KB proposal renders whole, never truncated")
    _expect("Agent&#x27;s proposal" in page and "the agent&#x27;s words" not in page and "(the agent's words)" in page,
            "AC-IB3.5: the proposal is labelled as the agent's")
    marked = [line for line in page.split("<tr") if line.startswith(' class="proposed"')]
    _expect(len(marked) == 1 and "site-title-button" in marked[0],
            f"AC-IB3.5: the proposed row is highlighted, rows read from page source, got {marked!r}")
    _expect(all(choice in page for choice in ('value="A"', 'value="B"', 'value="C"', 'value="D"')),
            "AC-IB3.5: four choices")

    httpd, token = make_server(run, "ask", "ask-0001", 0)
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        code, body = _get(url)
        _expect(code == 200 and "ask-0001" in body, "the form serves its page on 127.0.0.1")
        code, body = _post(url, {"token": "wrong", "choice": "A"})
        _expect(code == 403 and not paths["answer"].exists(), f"AC-IB3.4: a wrong token is rejected, got {code} {body}")
        code, body = _post(url, {"token": token, "choice": "B", "picked_row": "Not On Screen"})
        _expect(code == 400 and body.get("error") == "picked_row" and not paths["answer"].exists(),
                f"AC-IB3.5: B picks a rendered row, got {code} {body}")
        code, body = _post(url, {"token": token, "choice": "D", "free_text": "   "})
        _expect(code == 400 and body.get("error") == "free_text", f"AC-IB3.5: D records text, got {code} {body}")
        code, body = _post(url, {"token": token, "choice": "A"})
        answer, reason = bound_answer(paths)
        _expect(code == 200 and reason is None and answer and answer["choice"] == "A" and answer["ask_id"] == "ask-0001"
                and answer["token_sha256"] == sha256_text(token), f"AC-IB3.4: a bound A answer, got {code} {answer!r}")
        thread.join(timeout=5)
        _expect(not thread.is_alive(), "the form stops serving after a bound answer")
    finally:
        httpd.shutdown()
        httpd.server_close()
    first = paths["answer"].read_bytes()
    _expect(write_answer(paths, token, {"ask_id": "ask-0001", "choice": "C"}) == "already_answered"
            and paths["answer"].read_bytes() == first,
            "AC-IB3.4: a second answer is rejected and the first stays")
    _expect(list(paths["answer"].parent.glob("*.tmp")) == [], "no half-written answer is left behind")

    other = form_paths(run, "ask", "ask-0002")
    form_token(other["token"])
    _expect(bound_answer(other) == (None, None), "no answer yet is pending, not a failure")
    other["answer"].write_text(json.dumps({"choice": "A", "token_sha256": "0" * 64}) + "\n", encoding="utf-8")
    _expect(bound_answer(other) == (None, "answer_unbound"), "AC-IB3.4: an answer not bound to the token is rejected")
    _expect(oct(paths["token"].stat().st_mode & 0o777) == "0o600", "the token file is private")
    try:
        form_paths(run, "ask", "../escape")
        escaped = True
    except ValueError:
        escaped = False
    _expect(not escaped, "an ask id never names a path outside asks/")


def _selftest_detached(run: Path) -> None:
    import contextlib
    import io
    import signal

    paths = form_paths(run, "ask", "ask-0003")
    paths["request"].write_text(json.dumps(_ask_request("ask-0003", "Tap the title.")) + "\n", encoding="utf-8")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main(["start", "--run-dir", str(run), "--form", "ask", "--ask-id", "ask-0003"])
    state = json.loads(buf.getvalue())
    pid = state.get("pid")
    try:
        _expect(rc == 0 and state["url"].startswith("http://127.0.0.1:"), f"start serves detached, got {state!r}")
        token = paths["token"].read_text(encoding="utf-8").strip()
        code, _body = _post(state["url"], {"token": token, "choice": "A"})
        _expect(code == 200 and bound_answer(paths)[0]["choice"] == "A", "a detached form binds an answer")
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            done, _status = os.waitpid(pid, os.WNOHANG)
            if done:
                pid = None
                break
            time.sleep(0.05)
        _expect(pid is None, "the detached form exits after its answer")
    finally:
        if pid:
            os.kill(pid, signal.SIGTERM)


def _selftest_review(run: Path) -> None:
    request = {
        "run_id": "run-1",
        "items": [{"id": "R2-1", "trigger": "R2", "step_index": 2, "summary": "dismissed an alert", "helper": True},
                  {"id": "R5-1", "trigger": "R5", "step_index": None, "summary": "intake edited after approval"}],
        "steps": [
            {"step_index": 1, "prose": [{"ref": "1", "text": "Tap Create."}], "authored": {"gesture": "tap"},
             "arrival_query": None, "rows_before": [], "rows_after": []},
            {"step_index": 2, "prose": [], "authored": {"gesture": "tap", "helper_kind": "dismiss"},
             "arrival_query": None, "agent_reason": "<b>OK</b> closes the tip", "rows_before": [], "rows_after": []},
            {"step_index": 3, "prose": [{"ref": "2", "text": "Tap Publish."}], "authored": {"gesture": "tap"},
             "arrival_query": "publishedNotice", "rows_before": [], "rows_after": []},
        ],
        "prose_unnamed": [],
    }
    paths = form_paths(run, "review")
    paths["request"].write_text(json.dumps(request) + "\n", encoding="utf-8")
    page = render_review_html(request, "token-value")
    sections = page.split("<section")[1:]
    _expect(len(sections) == 3 and "Tap Create." in sections[0] and "Tap Publish." in sections[2]
            and "No prose step (helper step)" in sections[1],
            "AC-IB6.6: every authored step is shown beside its prose step, unchanged ones included")
    _expect(sections[1].startswith(' class="step trigger"') and not sections[0].startswith(' class="step trigger"'),
            "AC-IB6.6: the trigger item's step is highlighted")
    _expect("<b>OK</b>" not in page and "&lt;b&gt;OK&lt;/b&gt;" in page, "AC-IB6.6: the agent's reason is escaped")
    _expect("intake edited after approval" in page, "a run-level item is shown")
    approve = {"decision": "approve", "reviewer": "owner", "decisions": {"R2-1": "keep", "R5-1": "keep"},
               "justification": "The tip is harmless."}
    _expect(review_answer_reason(request, approve) is None, "a complete approval is accepted")
    _expect(review_answer_reason(request, dict(approve, justification=" ")) == "justification",
            "AC-IB6.3: an approval without a justification is rejected")
    _expect(review_answer_reason(request, dict(approve, reviewer="")) == "reviewer", "AC-IB6.3: a reviewer is named")
    _expect(review_answer_reason(request, dict(approve, decisions={"R2-1": "keep"})) == "decisions",
            "AC-IB6.3: an approval decides every trigger item")
    _expect(review_answer_reason(request, {"decision": "reject", "reason": ""}) == "reason",
            "AC-IB6.2: a rejection with an empty reason is rejected")
    _expect(review_answer_reason(request, {"decision": "prevent_in_setup", "note": "dismiss in setup"}) is None,
            "AC-IB6.2: prevent in setup carries a note")


def _selftest_review_assist() -> None:
    """AC-IB6.4, AC-IB9.1: "approved assist" is offered, and accepted, only for a helper step of an assist kind."""
    request = {
        "run_id": "run-1",
        "items": [
            {"id": "R2-1", "trigger": "R2", "step_index": 2, "summary": "helper step (dismiss)", "helper": True,
             "helper_kind": "dismiss", "assist_trigger": {"type": "XCUIElementTypeAlert", "label": "Tip"}},
            {"id": "R2-2", "trigger": "R2", "step_index": 2, "summary": "probe act on c4 (step 2)", "helper": True},
            {"id": "R2-3", "trigger": "R2", "step_index": 3, "summary": "helper step (wait)", "helper": True,
             "helper_kind": "wait"},
            {"id": "R2-4", "trigger": "R2", "step_index": 4, "summary": "helper step (dismiss)", "helper": True,
             "helper_kind": "dismiss"},
            {"id": "R4-1", "trigger": "R4", "step_index": 3, "summary": "the agent marked this step low_confidence"},
        ],
        "steps": [
            {"step_index": 2, "prose": [], "authored": {"gesture": "tap", "helper_kind": "dismiss"},
             "arrival_query": None, "rows_before": [], "rows_after": []},
            {"step_index": 3, "prose": [], "authored": {"gesture": "tap", "helper_kind": "wait"},
             "arrival_query": None, "rows_before": [], "rows_after": []},
        ],
        "prose_unnamed": [],
    }
    page = render_review_html(request, "token-value")
    selects = {chunk.split('"', 1)[0]: chunk.split("</select>", 1)[0] for chunk in page.split('<select name="item:')[1:]}
    offered = sorted(item for item, body in selects.items() if 'value="approved_assist"' in body)
    _expect(sorted(selects) == ["R2-1", "R2-2", "R2-3", "R2-4", "R4-1"] and offered == ["R2-1"],
            f"AC-IB6.4, IB56: approved assist is offered only for the dismiss helper step with a checked trigger, "
            f"offered={offered!r}")
    approve = {"decision": "approve", "reviewer": "owner", "justification": "The notice is harmless.",
               "decisions": {"R2-1": "approved_assist", "R2-2": "keep", "R2-3": "keep", "R2-4": "keep", "R4-1": "keep"}}
    _expect(review_answer_reason(request, approve) is None, "AC-IB6.4: an approval may keep a helper step as an assist")
    for item in ("R2-2", "R2-3", "R2-4", "R4-1"):
        decisions = dict(approve["decisions"], **{item: "approved_assist"})
        _expect(review_answer_reason(request, dict(approve, decisions=decisions)) == "decisions",
                f"AC-IB9.1, IB56: approved assist on {item}, not a dismiss or skip helper step with a trigger, "
                f"is rejected")
    _expect(review_answer_reason(request, dict(approve, decisions=dict(approve["decisions"], **{"R2-1": "assist"})))
            == "decisions", "an unknown item decision is rejected")


def _selftest() -> None:
    from author_stamp import AA60_SITE_XML

    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "run"
        (run / "sources").mkdir(parents=True)
        (run / "asks").mkdir()
        (run / "sources" / "observe-0002.xml").write_text(AA60_SITE_XML, encoding="utf-8")
        _selftest_ask_form(run)
        _selftest_detached(run)
        _selftest_review(run)
    _selftest_review_assist()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("serve", "start"):
        form = sub.add_parser(name)
        form.add_argument("--run-dir", required=True)
        form.add_argument("--form", required=True, choices=("ask", "review"))
        form.add_argument("--ask-id", default=None)
        if name == "serve":
            form.add_argument("--port", default="0")
    sub.add_parser("selftest")
    args = parser.parse_args(argv)
    if args.cmd == "selftest":
        _selftest()
        print("selftest: PASS (author_forms token, exclusive answer, escape, whole text, review view, approved assist, detached serve)")
        return 0
    if args.cmd == "serve":
        return cmd_serve(args)
    return cmd_start(args)


if __name__ == "__main__":
    raise SystemExit(main())
