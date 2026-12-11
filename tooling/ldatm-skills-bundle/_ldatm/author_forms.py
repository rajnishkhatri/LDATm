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
import base64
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
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

from author_stamp import _row_kind, _visible_elements, keyboard_candidate_ids, page_rows, rows_matching
from ladder_index import candidate_table, document_screen_box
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
        if not _nonempty(answer.get("reason")):
            return "reason"
        # AC-AS8.6(b): a rejection may set locks to reject. Their choices must be readable to name them.
        return "decisions" if _lock_choices(request, answer) is None else None
    if decision == "prevent_in_setup":
        if not _nonempty(answer.get("note")):
            return "note"
        # AC-IB6.4 as amended: a lock set to reject needs the whole-test reject.
        chosen = _lock_choices(request, answer)
        return "decisions" if chosen is None or "reject" in chosen.values() else None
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


def lock_item(item) -> bool:
    """AC-AS8.6: a review item that stands for one lock. The helper puts the lock on the item."""
    return isinstance(item, dict) and isinstance(item.get("lock"), dict)


def _lock_choices(request: dict, answer: dict) -> dict | None:
    """Each lock item's choice in a rejection or a "prevent in setup" answer: keep when the answer does not
    name the item. None when `decisions` is not a mapping, or gives a lock a choice the form does not offer."""
    decisions = answer.get("decisions")
    if decisions is None:
        decisions = {}
    if not isinstance(decisions, dict):
        return None
    chosen = {item.get("id"): decisions.get(item.get("id"), "keep")
              for item in request.get("items") or [] if lock_item(item)}
    return chosen if all(choice in ("keep", "reject") for choice in chosen.values()) else None


def rejected_locks(request: dict, answer: dict) -> list[dict]:
    """AC-AS8.6(c): the locks a rejection sets to reject, each with its review item's id. Empty when none is
    set, and for every answer that is not a rejection."""
    if answer.get("decision") != "reject":
        return []
    chosen = _lock_choices(request, answer) or {}
    return [dict(item["lock"], item=item.get("id")) for item in request.get("items") or []
            if lock_item(item) and chosen.get(item.get("id")) == "reject"]


def assist_offered(item) -> bool:
    """IB56: "approved assist" only where stamp can make one: a dismiss or skip helper item whose stamped step
    carries the trigger stamp checked (AC-IB9.2). Without it the re-stamp could only refuse.

    AC-AS14.1(c)(e): and never for a step that answered an alert or sheet with more than one action
    (``multi_action``), or at whose step_index a T2 ask was answered (``t2_answered``)."""
    return (assist_item(item) and isinstance(item.get("assist_trigger"), dict)
            and item.get("multi_action") is not True and item.get("t2_answered") is not True)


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


PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def png_size(data) -> tuple[int, int] | None:
    """A PNG's width and height in pixels, read from its IHDR header. No image library is used."""
    if not isinstance(data, bytes) or len(data) < 24 or not data.startswith(PNG_MAGIC) or data[12:16] != b"IHDR":
        return None
    width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    return (width, height) if width > 0 and height > 0 else None


def _screen_rows(xml: str) -> tuple[list[dict], tuple[float, float]]:
    """Every visible row of a page source, as the decision form reads it, and the screen's size in points.
    The candidate ids line up with ``candidate_table``."""
    _parents, _ids, _area, elements = _visible_elements(xml)
    unique = {row["candidate_id"]: row.get("strongest_unique") for row in candidate_table(xml)["candidates"]}
    keyboard = keyboard_candidate_ids(xml)
    shown = {id(elem) for elem, _box in elements}
    rows = []
    for index, (elem, box) in enumerate(elements):
        cid = f"c{index}"
        label, value = elem.attrib.get("label"), elem.attrib.get("value")
        holds = [child.attrib["label"] for child in elem.iter()
                 if child is not elem and id(child) in shown and _nonempty(child.attrib.get("label"))]
        rows.append({
            "candidate_id": cid, "name": elem.attrib.get("name"), "label": label, "value": value,
            "text": label if _nonempty(label) else value if _nonempty(value) else "",
            "kind": _row_kind({"candidate_id": cid, "type": elem.tag.rsplit("}", 1)[-1]}, keyboard),
            "holds": holds, "box": tuple(box), "tappable": unique.get(cid) is not None,
        })
    screen = document_screen_box(ET.fromstring(xml))
    return rows, (float(screen[2]), float(screen[3]))


def _read_screens(run_dir: Path, cited: list, noted: dict, *, strict: bool) -> dict:
    """Each cited observe: its rows, read by code from its page source, and its real screenshot when one was
    saved and its header can be read. A page source that is gone raises when ``strict``, and is left out otherwise."""
    screens: dict = {}
    for rel in cited:
        if not isinstance(rel, str) or rel in screens:
            continue
        source = _inside(run_dir, rel)
        if source is None or not source.is_file():
            if strict:
                raise FileNotFoundError("observe_path")
            continue
        rows, size = _screen_rows(source.read_text(encoding="utf-8"))
        note = noted.get(rel) if isinstance(noted.get(rel), dict) else {}
        png, reason = None, note.get("screenshot_reason") or "no_screenshot"
        shot = _inside(run_dir, note.get("screenshot"))
        if shot is not None:
            data = shot.read_bytes() if shot.is_file() else b""
            if png_size(data) is None:
                reason = "unreadable_picture"
            else:
                png, reason = data, None
        screens[rel] = {"rows": rows, "size": size, "png": png, "reason": reason}
    return screens


def decision_screens(run_dir, request: dict) -> dict:
    """Each observe a decision-form ask cites (AC-AS7.2)."""
    cited = [request.get("observe_path")]
    cited += [item.get("cited_observe_path") for item in request.get("decisions") or [] if isinstance(item, dict)]
    noted = request.get("screens") if isinstance(request.get("screens"), dict) else {}
    return _read_screens(Path(run_dir), cited, noted, strict=True)


def review_screens(run_dir, request: dict) -> dict:
    """Each observe the review's locks, and the trials of a word that ends with no lock, are shown on (AC-AS8.3)."""
    cited = []
    for lock in [*(request.get("locks") or []), *(request.get("open_words") or [])]:
        if isinstance(lock, dict):
            cited.append(lock.get("observe_path"))
            cited += [trial.get("observe_path") for trial in lock.get("trials") or [] if isinstance(trial, dict)]
    noted = request.get("screens") if isinstance(request.get("screens"), dict) else {}
    return _read_screens(Path(run_dir), cited, noted, strict=False)


def _no_picture(reason) -> str:
    why = _NO_PICTURE.get(reason) or ("the device gave no screenshot" if str(reason).startswith("capture_failed")
                                      else "no screenshot was saved for this screen")
    return f"<p>No picture: {_esc(why)}.</p>"


_NO_PICTURE = {
    "screen_moving": "the screen was still moving when it was captured",
    "no_device": "this screen was read without a device",
    "unreadable_picture": "the saved screenshot could not be read",
}
_ANSWER_LABELS = {
    "typed": "The item isn't listed: type its exact screen text",
    "note": "Try again with my note (write it in the note box below)",
    "go_on": "Go on: this word needs no answer",
    "wrong_tap": "The last tap was wrong: undo that step and try another item",
    "back": "The device is back on that screen: go on",
    "stop": "None of these: stop the run",
}
_HOW_LOCKED = {"trial": "a trial that worked", "probe": "found by a probe", "shown": "shown by several items on its screen",
               "person": "a person's answer"}
_TRIAL_OUTCOMES = {"screen_unchanged": "stayed on this screen", "left_screen": "left this screen",
                   "check_failed": "its check did not pass",
                   "wrong_tap": "left this screen, and a person said it was the wrong tap"}


def _quoted(text) -> str:
    return f"“{text}”"


def _ordinal(number: int) -> str:
    if 10 <= number % 100 <= 20:
        return f"{number}th"
    return f"{number}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th') }"


def _where(box, size) -> str:
    """Top, middle or bottom and left, centre or right, by the box's centre."""
    x, y = box[0] + box[2] / 2, box[1] + box[3] / 2
    across = "left" if x < size[0] / 3 else "right" if x > 2 * size[0] / 3 else "centre"
    down = "top" if y < size[1] / 3 else "bottom" if y > 2 * size[1] / 3 else "middle"
    return f"{down} {across}"


def _describe(row: dict, size) -> str:
    """AC-AS7.1: the screen text and kind; with no screen text, the kind and the first texts the item holds,
    else the kind and where it is. Never an accessibility name or an id."""
    if row["text"]:
        return f'{_quoted(row["text"])}, {row["kind"]}'
    if row["holds"]:
        first = ", ".join(_quoted(text) for text in row["holds"][:3])
        return f'{row["kind"]} holding {first}{", …" if len(row["holds"]) > 3 else ""}'
    return f'unlabelled {row["kind"]}, {_where(row["box"], size)}'


def _identity_item(identity) -> str:
    """A row identity from the records, in a person's words: kind and screen text."""
    kind = _row_kind({"candidate_id": None, "type": identity[0] if identity else ""}, set())
    label = identity[2] if isinstance(identity, (list, tuple)) and len(identity) > 2 else None
    return f"the {kind} {_quoted(label)}" if _nonempty(label) else f"an unlabelled {kind}"


def reproduce_steps(lines: list[dict], keys) -> list[str]:
    """AC-AS7.4: the steps to reproduce, written by code from the run's records with no model text: each
    prose step's lock so far, then the trials and probes of the words asked about, with their outcomes. A
    lock a later record withdrew is not listed, and a leave tap a person called wrong (Table R5 wrong_tap)
    is told as that."""
    wanted = {(str(key[0]), key[1]) for key in keys if isinstance(key, (list, tuple)) and len(key) == 2}
    withdrawn = {(str(item.get("prose_ref")), item.get("word"), item.get("act_line"))
                 for row in lines for item in row.get("lock_withdrawn") or [] if isinstance(item, dict)}
    wrong_taps = {row.get("act_line") for row in lines if row.get("phase") == "ask_answer" and row.get("lock_withdrawn")}
    out = []
    for row in lines:
        for lock in (row.get("lock") or []) if row.get("phase") == "observe" else []:
            if not isinstance(lock, dict) or (str(lock.get("prose_ref")), lock.get("word"), lock.get("act_line")) in withdrawn:
                continue
            where = "The Expected block" if lock.get("prose_ref") == "E" else f'Prose step {lock.get("prose_ref")}'
            out.append(f'{where}: {_quoted(lock.get("word"))} is {_identity_item(lock.get("row_identity"))} '
                       f'({_HOW_LOCKED.get(lock.get("source"), "locked")}).')
    for row in lines:
        act_line = row.get("act_line") if row.get("phase") == "observe" else None
        act = lines[act_line - 1] if type(act_line) is int and 1 <= act_line <= len(lines) else None
        if not isinstance(act, dict) or act.get("phase") != "act":
            continue
        key = act.get("trial_for") or act.get("probe_for")
        if not isinstance(key, (list, tuple)) or len(key) != 2 or (str(key[0]), key[1]) not in wanted:
            continue
        item = _identity_item(act.get("row_identity"))
        if row.get("trial_result") in ("failed", "worked"):
            outcome = "it worked" if row["trial_result"] == "worked" else _TRIAL_OUTCOMES.get(row.get("trial_outcome"), "it did not work")
            if act_line in wrong_taps:
                outcome = _TRIAL_OUTCOMES["wrong_tap"]
            out.append(f"For {_quoted(key[1])}: tapped {item}: {outcome}.")
        elif row.get("probe_result") in ("found", "failed"):
            found = "it was found" if row["probe_result"] == "found" else "it was not found"
            out.append(f"For {_quoted(key[1])}: tapped {item} to look for it: {found}.")
    return out


def _word_table_html(table) -> str:
    """AC-AS12.6: one line per prose step and one for the Expected block, with each named target's marks, as
    the start record holds them. It has no control."""
    lines = []
    for row in table or []:
        if not isinstance(row, dict):
            continue
        marks = []
        for target in row.get("targets") or []:
            if not isinstance(target, dict):
                continue
            mark = "don't tap" if target.get("dont_tap") and not target.get("conflicting") else \
                "expects" if target.get("role") == "arrival" or row.get("prose_ref") == "E" else "taps"
            if target.get("conflicting"):
                mark += ", conflicting"
            marks.append(f'{_esc(_quoted(target.get("word")))} ({_esc(mark)})')
        head = "Expected" if row.get("prose_ref") == "E" else f'Step {_esc(str(row.get("prose_ref")))}'
        lines.append(f'<li>{head}: <q>{_esc(row.get("text") or "")}</q> {", ".join(marks) or "no named target"}</li>')
    return f'<section id="words"><h2>The test\'s steps and named targets</h2><ol>{"".join(lines)}</ol></section>'


def _marker_box(box, size, png) -> tuple[float, float, float, float] | None:
    """The marker's box in percent of the picture, scaled from the row's bounds in points by the PNG's pixel
    width. None when the row has no bounds or they fall outside the picture (AC-AS7.2(b))."""
    pixels = png_size(png)
    if pixels is None or not box or size[0] <= 0:
        return None
    scale = pixels[0] / size[0]
    left, top, width, height = (value * scale for value in box)
    if width <= 0 or height <= 0 or left < 0 or top < 0 or left + width > pixels[0] + 0.5 or top + height > pixels[1] + 0.5:
        return None
    return (left / pixels[0] * 100, top / pixels[1] * 100, width / pixels[0] * 100, height / pixels[1] * 100)


_DECISION_STYLE = """
.pic{position:relative;display:inline-block;max-width:420px;border:1px solid #ddd}
.pic img{display:block;width:100%}
.mark{position:absolute;box-sizing:border-box;border:2px solid #c2410c;color:#c2410c;font-size:11px;font-weight:700}
.mark.hot{background:rgba(194,65,12,.35)}
section.decision{border:1px solid #ddd;border-radius:8px;padding:10px;margin:12px 0}
ul.rows{list-style:none;padding-left:0}
"""

_DECISION_JS = """
<script>
const f = document.getElementById('f');
function chosen() {
  const out = [];
  for (let i = 0; i < Number(f.dataset.n); i++) {
    const r = f.querySelector('input[name="d' + i + '"]:checked');
    if (!r) { continue; }
    if (r.value.startsWith('pick:')) { out.push({position: i, answer: 'pick', row: r.value.slice(5)}); }
    else if (r.value === 'typed') { out.push({position: i, answer: 'typed', text: f.querySelector('[name="t' + i + '"]').value}); }
    else { out.push({position: i, answer: r.value}); }
  }
  return out;
}
f.addEventListener('change', () => {
  const picked = chosen();
  document.getElementById('after').textContent = picked.some((a) => a.answer === 'stop')
    ? 'The run stops: a decision is set to stop the run, and no answer is bound.'
    : picked.some((a) => a.answer === 'back')
    ? 'The run reads the device again and goes on only if it shows the screen in the picture. Otherwise it stays paused.'
    : 'The run resumes with your answers once you send them.';
});
f.addEventListener('submit', async (e) => {
  e.preventDefault();
  const body = {token: f.querySelector('[name="token"]').value, answers: chosen(), note: f.querySelector('[name="note"]').value};
  const r = await fetch('/submit', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  document.getElementById('out').textContent = r.status + ' ' + await r.text();
});
document.querySelectorAll('[data-mark]').forEach((el) => {
  const mark = document.getElementById(el.dataset.mark);
  if (!mark) { return; }
  el.addEventListener('mouseenter', () => mark.classList.add('hot'));
  el.addEventListener('mouseleave', () => mark.classList.remove('hot'));
});
</script>
"""


def _decision_html(position: int, decision: dict, request: dict, screen: dict, marks: list[str]) -> str:
    by_id = {row["candidate_id"]: row for row in screen["rows"]}
    offered = {(item[0], item[1]) for item in decision.get("offered") or [] if isinstance(item, (list, tuple)) and len(item) == 2}
    device = decision.get("device") is True
    # AC-AS7.6(i): the device's decision names no row, so it shows no candidate line and draws no marker.
    cands = [] if device else [item for item in decision.get("candidates") or []
                               if isinstance(item, dict) and item.get("candidate_id") in by_id]
    texts = [_describe(by_id[item["candidate_id"]], screen["size"]) for item in cands]
    lines = []
    for number, (item, text) in enumerate(zip(cands, texts), start=1):
        cid = item["candidate_id"]
        mark_id = f"m-{position}-{number}"
        notes = []
        if screen["png"] is not None:
            box = _marker_box(by_id[cid]["box"], screen["size"], screen["png"])
            if box is None:
                notes.append("no marker: this item lies outside the picture")
                mark_id = None
            else:
                notes.append(f"marker {position + 1}.{number}")
                marks.append(f'<div class="mark" id="{mark_id}" style="left:{box[0]:.3f}%;top:{box[1]:.3f}%;'
                             f'width:{box[2]:.3f}%;height:{box[3]:.3f}%">{position + 1}.{number}</div>')
        else:
            mark_id = None
        if texts.count(text) > 1:
            notes.append(f"{_ordinal(texts[:number].count(text))} of {texts.count(text)}")
        notes.append(str(item.get("result") or "untried"))
        if decision.get("pick") == cid:
            notes.append(f'agent\'s pick, confidence {decision.get("confidence")}')
        said = _esc(", ".join([text] + notes))
        point = f' data-mark="{mark_id}"' if mark_id else ""
        if ("pick", cid) in offered:
            lines.append(f'<li><label{point}><input type="radio" name="d{position}" value="pick:{_esc(cid)}"> {said}</label></li>')
        else:
            lines.append(f"<li><span{point}>{said} (no choice)</span></li>")
    phrase = _esc(_quoted(decision.get("phrase")))
    if device:
        rows_html = "<p>The device is not on the screen in the picture. Put it back on that screen, then answer.</p>"
    elif not cands:
        rows_html = f"<p>No item on this screen shows {phrase}.</p>"
    else:
        rows_html = f'<ul class="rows">{"".join(lines)}</ul>'
        if decision.get("pick") is None:
            rows_html += "<p>The agent picked none.</p>"
    others = []
    for answer, _row in decision.get("offered") or []:
        if answer == "pick" or answer not in _ANSWER_LABELS:
            continue
        extra = f' <input type="text" name="t{position}" size="40">' if answer == "typed" else ""
        others.append(f'<label><input type="radio" name="d{position}" value="{answer}"> {_esc(_ANSWER_LABELS[answer])}</label>{extra}<br>')
    ref = decision.get("prose_ref")
    place = "the Expected block" if ref == "E" else f'step {_esc(str(ref))} of {_esc(str(request.get("steps_total")))}'
    role = "the step expects it" if decision.get("role") == "arrival" or ref == "E" else "the step taps it"
    head = f"Put the device back on the screen it left while looking for {phrase}" if device else f"{phrase}: {role}"
    return f"""<section class="decision" id="d-{position}">
<h2>{position + 1}. {head}</h2>
<p>From {_esc(request.get("test_file") or "the test file")}, {place}:</p><pre>{_esc(decision.get("prose_text") or "")}</pre>
{rows_html}
{_agent_block("Agent's reasoning", decision.get("reasoning"))}
<fieldset><legend>Your answer{"" if device else f" for {phrase}"}</legend>{"".join(others)}</fieldset>
</section>"""


def render_decision_html(request: dict, screens: dict, token: str) -> str:
    """AC-AS7: the decision form. One picture per cited screen, the real screenshot with code-drawn boxes over
    it; one section per decision with one line per candidate row; code-written steps to reproduce."""
    decisions = [item for item in request.get("decisions") or [] if isinstance(item, dict)]
    marks: dict = {rel: [] for rel in screens}
    sections = []
    starts: dict = {}
    device_only = bool(decisions) and all(item.get("device") is True for item in decisions)
    # AC-AS6.13(b): the device's decision is shown on the observe its detour started from. An ask that holds
    # nothing else shows that screen alone: the screen the ask cites is the one the device must leave.
    shown = [] if device_only else [request.get("observe_path")]
    for position, decision in enumerate(decisions):
        rel = decision.get("cited_observe_path") if decision.get("cited_observe_path") in screens else request.get("observe_path")
        if rel not in shown:
            shown.append(rel)
        if decision.get("device") is True:
            starts.setdefault(rel, position)
        sections.append(_decision_html(position, decision, request, screens[rel], marks[rel]))
    pictures = []
    for rel in shown:
        screen = screens[rel]
        back = f"Put the device back on this screen (decision {starts[rel] + 1})." if rel in starts else ""
        if screen["png"] is None:
            pictures.append(_no_picture(screen["reason"]) + (
                f"<p>Put the device back on the screen its detour started from (decision {starts[rel] + 1}). "
                "The steps to reproduce below lead to it.</p>" if back
                else "<p>The choices below are read from the screen's page source.</p>"))
            continue
        data = base64.b64encode(screen["png"]).decode("ascii")
        caption = f"<figcaption>{_esc(back)}</figcaption>" if back else ""
        pictures.append(f'<figure><div class="pic"><img class="shot" src="data:image/png;base64,{data}" alt="the screen as the '
                        f'agent saw it">{"".join(marks[rel])}</div>{caption}</figure>')
    moved = ("<p><b>The app has moved on from this screen</b> since the agent read it. Your answer still binds the "
             "word.</p>") if request.get("moved_on") else ""
    steps = "".join(f"<li>{_esc(step)}</li>" for step in request.get("reproduce") or [])
    rebuild = ("The run rebuilds this screen on resume if the app has left it." if request.get("rebuild_can_run") else
               "The run cannot rebuild this screen: the app must be back on this screen before the run resumes.")
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>LDATm ask {_esc(request.get("ask_id"))}</title>
<style>{_STYLE}{_DECISION_STYLE}</style></head><body>
<h1>Ask {_esc(request.get("ask_id"))}: {"put the device back on the screen it left" if device_only else "which item does the test mean?"}</h1>
{moved}
<h2>The screen</h2>{"".join(pictures)}
<h2>Steps to reproduce</h2><ol class="reproduce">{steps}</ol>
<p>You may try these steps on the device. {_esc(rebuild)}</p>
<form id="f" data-n="{len(decisions)}">
<input type="hidden" name="token" value="{_esc(token)}">
{"".join(sections)}
<fieldset><legend>Note for the agent (optional, kept word for word)</legend>
<textarea name="note" rows="3" cols="80"></textarea></fieldset>
<p id="after">The run resumes with your answers once you send them.</p>
<button type="submit">Send answers</button></form><pre id="out"></pre>
{_word_table_html(request.get("word_table"))}
{_DECISION_JS}</body></html>"""


def decision_answer_reason(request: dict, screens: dict, sub: dict) -> tuple[str | None, str | None, dict | None]:
    """AC-AS6.6, AC-AS7.7: check one submit of the decision form. Returns (reason, why, the answers to bind).

    Every decision needs one answer, and each must be one the form offers for it. Typed text is matched by
    code on the decision's cited observe (AC-AS6.6(b)). A refused submit binds nothing."""
    decisions = [item for item in request.get("decisions") or [] if isinstance(item, dict)]
    answers = sub.get("answers")
    note = sub.get("note") if isinstance(sub.get("note"), str) else ""
    positions = [item.get("position") for item in answers if isinstance(item, dict)] if isinstance(answers, list) else None
    if positions is None or len(positions) != len(answers) or sorted(map(str, positions)) != sorted(map(str, range(len(decisions)))):
        return "answers", "Every decision needs exactly one answer.", None
    bound = []
    for item in sorted(answers, key=lambda entry: entry["position"]):
        position = item["position"]
        decision = decisions[position]
        offered = {(entry[0], entry[1]) for entry in decision.get("offered") or [] if isinstance(entry, (list, tuple)) and len(entry) == 2}
        answer = item.get("answer")
        phrase = _quoted(decision.get("phrase"))
        if answer == "pick" and ("pick", item.get("row")) in offered:
            bound.append({"position": position, "answer": "pick", "row": item["row"]})
        elif answer == "typed" and ("typed", None) in offered:
            screen = screens.get(decision.get("cited_observe_path")) or screens[request.get("observe_path")]
            hits = rows_matching(item.get("text"), screen["rows"])
            flags = {entry.get("candidate_id"): entry.get("tappable") for entry in decision.get("candidates") or [] if isinstance(entry, dict)}
            if not hits:
                return "typed_none", f"For {phrase}: no item on that screen has that exact text.", None
            if len(hits) > 1:
                return "typed_several", f"For {phrase}: {len(hits)} items on that screen have that text. Pick one instead.", None
            cid = hits[0]["candidate_id"]
            if cid in (decision.get("avoided") or []):
                return "typed_avoided", f"For {phrase}: the test says not to tap that item.", None
            if decision.get("role") == "own" and not flags.get(cid, hits[0]["tappable"]):
                return "typed_untappable", f"For {phrase}: that item cannot be tapped.", None
            bound.append({"position": position, "answer": "pick", "row": cid, "typed": True})
        elif answer != "pick" and answer != "typed" and (answer, None) in offered:
            if answer == "note" and note.strip() == "":
                return "note", f"For {phrase}: write the note the agent should try again with.", None
            bound.append({"position": position, "answer": answer})
        else:
            return "answer", f"For {phrase}: that answer is not one the form offers.", None
    return None, None, {"answers": bound, "note": note}


def _item_choices(item: dict) -> tuple[str, ...]:
    """AC-IB6.4: "approved assist" is offered only for a helper step that replay may assist (AC-IB9.2, IB56).
    AC-AS8.6: a lock is offered keep or reject."""
    if lock_item(item):
        return ("keep", "reject")
    if assist_offered(item):
        return ("keep", ASSIST_DECISION, "prevent_in_setup", "reject")
    return ITEM_DECISIONS if item.get("helper") else ("keep", "reject")


_ROW_STATES = {"chosen": "chosen", "failed": "failed", "untried": "not tried", "shown": "shows the word"}


def _review_picture(screens: dict, order: list, rel, marks: list[str]) -> str:
    """One screen with code-drawn boxes over the real screenshot. The picture's bytes are in the page once,
    as a style rule; each use is a box of the picture's shape with that rule's background."""
    screen = screens.get(rel)
    if screen is None:
        return "<p>No picture: this screen's page source could not be read.</p>"
    if screen["png"] is None:
        return _no_picture(screen["reason"])
    width, height = png_size(screen["png"])
    return f'<div class="pic bg shot-{order.index(rel)}" style="aspect-ratio:{width}/{height}">{"".join(marks)}</div>'


def _marked_rows(prefix: str, entries: list, screen: dict | None, marks: list[str]) -> list[str]:
    """One line of text per row entry, with its marker's number when the picture can carry one (AC-AS7.2)."""
    if screen is None:
        return []
    by_id = {row["candidate_id"]: row for row in screen["rows"]}
    kept = [item for item in entries if isinstance(item, dict) and item.get("candidate_id") in by_id]
    texts = [_describe(by_id[item["candidate_id"]], screen["size"]) for item in kept]
    lines = []
    for number, (item, text) in enumerate(zip(kept, texts), start=1):
        notes = []
        if screen["png"] is not None:
            box = _marker_box(by_id[item["candidate_id"]]["box"], screen["size"], screen["png"])
            if box is None:
                notes.append("no marker: this item lies outside the picture")
            else:
                notes.append(f"marker {number}")
                marks.append(f'<div class="mark" id="{prefix}-{number}" style="left:{box[0]:.3f}%;top:{box[1]:.3f}%;'
                             f'width:{box[2]:.3f}%;height:{box[3]:.3f}%">{number}</div>')
        if texts.count(text) > 1:
            notes.append(f"{_ordinal(texts[:number].count(text))} of {texts.count(text)}")
        if item.get("state") in _ROW_STATES:
            notes.append(_ROW_STATES[item["state"]])
        lines.append(_esc(", ".join([text] + notes)))
    return lines


def _reason_html(item: dict) -> str:
    if item.get("reason_withheld"):
        return f'<p>Reason: withheld ({_esc(item["reason_withheld"])})</p>'
    if _nonempty(item.get("reason")):
        return _agent_block("Agent's reason", item["reason"])
    return "<p>Reason: none recorded</p>"


def _trial_html(trial: dict, screens: dict) -> str:
    screen = screens.get(trial.get("observe_path"))
    row = next((entry for entry in (screen or {}).get("rows", []) if entry["candidate_id"] == trial.get("candidate_id")), None)
    item = _describe(row, screen["size"]) if row else "an item this page source no longer shows"
    outcome = "it worked" if trial.get("result") == "worked" else _TRIAL_OUTCOMES.get(trial.get("outcome"), "it did not work")
    confidence = trial.get("confidence")
    return (f'<p>Tapped {_esc(item)}: {_esc(outcome)}. Confidence: {_esc("none recorded" if confidence is None else confidence)}.</p>'
            f"{_reason_html(trial)}")


def _item_select(item: dict, form: str = "") -> str:
    """One review item's choice. `form` ties a control outside the form element to it."""
    options = "".join(f'<option value="{choice}">{choice.replace("_", " ")}</option>' for choice in _item_choices(item))
    return f'<select name="item:{_esc(item.get("id"))}"{form}>{options}</select>'


def _lock_key(lock: dict) -> str:
    return json.dumps([lock.get("prose_ref"), lock.get("word")], sort_keys=True)


def _lock_html(index: int, lock: dict, screens: dict, order: list, item: dict | None = None) -> str:
    """AC-AS8.3: one lock: its source, rank, reason and confidence; its candidate rows with the chosen and the
    untried; its trials; whether a step's act tapped it; its memory records; and the marked screenshot.
    AC-AS8.6: and the reviewer's keep or reject on this lock, sent with the review's one form."""
    ref = lock.get("prose_ref")
    place = "the Expected block" if ref == "E" else f"prose step {_esc(ref)}"
    source = _HOW_LOCKED.get(lock.get("source"), str(lock.get("source")))
    if lock.get("source") == "person" and lock.get("ask_id"):
        source += f' ({lock["ask_id"]})'
    confidence = lock.get("confidence")
    marks: list[str] = []
    rows = _marked_rows(f"lk-{index}", lock.get("rows") or [], screens.get(lock.get("observe_path")), marks)
    acted = {True: "<p>Acted on: a step's act tapped this row.</p>",
             False: "<p>This lock was not acted on: replay does not tap this row.</p>"}.get(lock.get("acted_on"), "")
    quoted = (f'<p>Instruction quoted from the test: <q>{_esc(lock["instruction"])}</q></p>'
              if _nonempty(lock.get("instruction")) else "")
    trials = "".join(f"<li>{_trial_html(trial, screens)}</li>" for trial in lock.get("trials") or [] if isinstance(trial, dict))
    memory = [json.dumps(lock[key], sort_keys=True) if lock.get(key) is not None else "none"
              for key in ("memory_record", "rejected_record")]
    choice = (f'<p class="item"><label>{_esc(item.get("id"))}: keep or reject this lock '
              f'{_item_select(item, " form=" + chr(34) + "f" + chr(34))}</label> '
              f"A lock set to reject needs the whole test rejected.</p>" if item else "")
    return f"""<section class="lock" id="lock-{index}">
<h3>{_esc(_quoted(lock.get("word")))}, {place}</h3>
<p>Source: {_esc(source)} · Rank: {_esc(lock.get("rank") or "does not apply")} · Confidence: {_esc("none recorded" if confidence is None else confidence)}</p>
{_reason_html(lock) if lock.get("source") == "trial" else ""}{quoted}
{_review_picture(screens, order, lock.get("observe_path"), marks)}
<ul class="rows">{"".join(f"<li>{line}</li>" for line in rows)}</ul>
{f"<h4>Trials</h4><ol>{trials}</ol>" if trials else ""}{acted}
<p>Memory record that ranked it: {_esc(memory[0])}. Rejected memory record for this row: {_esc(memory[1])}.</p>
{choice}</section>"""


def _open_word_html(index: int, word: dict, screens: dict, order: list) -> str:
    """AC-AS8.3: a prose step and word that end the run with no lock: each failed trial's row, reason,
    confidence, outcome and marked screenshot."""
    ref = word.get("prose_ref")
    place = "the Expected block" if ref == "E" else f"prose step {_esc(ref)}"
    shown = []
    for number, trial in enumerate([item for item in word.get("trials") or [] if isinstance(item, dict)], start=1):
        marks: list[str] = []
        rows = _marked_rows(f"ow-{index}-{number}", [{"candidate_id": trial.get("candidate_id")}],
                            screens.get(trial.get("observe_path")), marks)
        shown.append(f'<li>{_review_picture(screens, order, trial.get("observe_path"), marks)}'
                     f'<p>{"".join(rows)}</p>{_trial_html(trial, screens)}</li>')
    return (f'<section class="open-word" id="open-{index}"><h3>{_esc(_quoted(word.get("word")))}, {place}: '
            f'ended with no lock</h3><ol>{"".join(shown)}</ol></section>')


def _locks_html(request: dict, screens: dict) -> tuple[str, str, set]:
    """The review's lock sections, the style rules that carry each screenshot once, and the ids of the lock
    items whose choice a lock section carries (AC-AS8.6)."""
    locks = [item for item in request.get("locks") or [] if isinstance(item, dict)]
    opened = [item for item in request.get("open_words") or [] if isinstance(item, dict)]
    if not locks and not opened:
        return "", "", set()
    by_lock = {}
    for item in request.get("items") or []:
        if lock_item(item):
            by_lock.setdefault(_lock_key(item["lock"]), item)
    order = list(screens)
    style = "".join(
        f'.shot-{order.index(rel)}{{background-image:url(data:image/png;base64,{base64.b64encode(screen["png"]).decode("ascii")})}}'
        for rel, screen in screens.items() if screen["png"] is not None)
    placed = [by_lock.pop(_lock_key(lock), None) for lock in locks]
    body = "".join(_lock_html(index, lock, screens, order, placed[index]) for index, lock in enumerate(locks))
    body += "".join(_open_word_html(index, word, screens, order) for index, word in enumerate(opened))
    return (f"<h2>Locks</h2>{body}", f".pic.bg{{width:320px;background-size:100% 100%}}{style}",
            {item.get("id") for item in placed if item})


def _ask_html(ask: dict) -> str:
    """An ask and its answer on the review form. A decision-form ask shows its decisions (AC-AS10.1(r))."""
    if ask.get("form") != "decision":
        return (_agent_block(f"Ask {ask.get('ask_id')} proposal", ask.get("proposal"))
                + _agent_block(f"Ask {ask.get('ask_id')} reason", ask.get("reason"))
                + f"<p>Answer: <code>{_esc(ask.get('answer'))}</code></p>")
    out = []
    for decision in ask.get("decisions") or []:
        if not isinstance(decision, dict):
            continue
        said = str(decision.get("answer") or "no answer") + (" (typed)" if decision.get("typed") else "")
        out.append(_agent_block(f"Ask {ask.get('ask_id')}, {_quoted(decision.get('phrase'))}: agent's reasoning", decision.get("reasoning"))
                   + f"<p>Cause: <code>{_esc(decision.get('cause'))}</code> · Answer: <code>{_esc(said)}</code></p>")
    if _nonempty(ask.get("note")):
        out.append(_agent_block(f"Ask {ask.get('ask_id')}: the person's note", ask.get("note")))
    return "".join(out)


def render_review_html(request: dict, token: str, screens: dict | None = None) -> str:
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
        asks = "".join(_ask_html(ask) for ask in step.get("asks") or [] if isinstance(ask, dict))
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
    lock_sections, lock_style, on_locks = _locks_html(request, screens or {})
    # AC-AS8.6: a lock's keep or reject is on its lock, above; every other item's choice is in the Decision box.
    selects = "".join(f'<p>{_esc(item.get("id"))} {_esc(item.get("trigger"))}: {_item_select(item)}</p>'
                      for item in items if item.get("id") not in on_locks)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>LDATm review {_esc(request.get("run_id"))}</title>
<style>{_STYLE}{_DECISION_STYLE}{lock_style}</style></head><body>
<h1>Review {_esc(request.get("run_id"))}</h1>
<p>{len(items)} trigger item(s). Every authored step is shown beside its prose step.</p>
{run_items}{unnamed}{''.join(sections)}
{lock_sections}
{_word_table_html(request["word_table"]) if isinstance(request.get("word_table"), list) else ""}
<form id="f"><input type="hidden" name="token" value="{_esc(token)}">
<fieldset><legend>Decision</legend>
<label>Reviewer <input name="reviewer"></label><br>{selects}
<label><input type="radio" name="decision" value="approve"> Approve (every item kept, a dismiss or skip helper step perhaps as an approved assist; justification required)</label><br>
<label><input type="radio" name="decision" value="reject"> Reject the test (reason required; each lock set to reject is remembered as wrong)</label><br>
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
    decision = form == "ask" and request.get("form") == "decision"
    screens = decision_screens(run_dir, request) if decision else {}
    rows = ask_rows(run_dir, request) if form == "ask" and not decision else []
    token = form_token(paths["token"])
    if decision:
        page = render_decision_html(request, screens, token).encode("utf-8")
    else:
        page = (render_ask_html(request, rows, token) if form == "ask"
                else render_review_html(request, token, review_screens(run_dir, request))).encode("utf-8")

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
            if decision:
                # AC-AS6.6(d): a refused submit binds nothing and leaves the token unused.
                reason, why, bound = decision_answer_reason(request, screens, sub)
                if reason:
                    self._json(400, {"error": reason, "why": why})
                    return
                answer = dict(bound, form="decision")
            else:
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


def _selftest_review_locks() -> None:
    """AS58 (AC-AS8.3, AC-AS12.6): the review form shows each lock, a word that ends with no lock, and the
    word table."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        asked, ids = _decision_fixture(run)
        shot = "sources/observe-0003.xml"

        def trial(cid, result, outcome=None, **over) -> dict:
            base = {"candidate_id": cid, "observe_path": shot, "reason": "the <i>first</i> Go under the title",
                    "reason_withheld": None, "instruction": None, "confidence": 0.6, "result": result, "outcome": outcome}
            base.update(over)
            return base

        def lock(word, ref, source, rows, **over) -> dict:
            base = {"prose_ref": ref, "word": word, "source": source, "rank": None, "reason": None, "reason_withheld": None,
                    "instruction": None, "confidence": None, "observe_path": shot, "rows": rows, "trials": [],
                    "acted_on": None, "memory_record": None, "rejected_record": None, "ask_id": None}
            base.update(over)
            return base

        request = {
            "run_id": "run-1", "items": [], "steps": [], "prose_unnamed": [], "word_table": asked["word_table"],
            "screens": {shot: {"screenshot": "sources/observe-0003.png", "screenshot_reason": None}},
            "locks": [
                lock("Go", 1, "trial", [{"candidate_id": ids["go1"], "state": "failed"}, {"candidate_id": ids["go2"], "state": "chosen"}],
                     rank="instruction", reason="the second Go sits <b>under</b> Sign in", instruction="the Go under Sign in",
                     confidence=0.7, acted_on=True,
                     trials=[trial(ids["go1"], "failed", "screen_unchanged"), trial(ids["go2"], "worked", confidence=0.7)]),
                lock("mailboxes", 1, "person", [{"candidate_id": ids["mailboxes"], "state": "chosen"},
                                                {"candidate_id": ids["plain"], "state": "untried"}],
                     acted_on=False, ask_id="ask-0001"),
                lock("Save", 2, "trial", [{"candidate_id": ids["dim"], "state": "chosen"}], rank="agent", reason="[withheld]",
                     reason_withheld="secret_like", confidence=0.9, acted_on=True),
                lock("Welcome", "E", "shown", [{"candidate_id": ids["go1"], "state": "shown"}, {"candidate_id": ids["go2"], "state": "shown"}]),
            ],
            "open_words": [{"prose_ref": 2, "word": "Next", "trials": [
                trial(ids["far"], "failed", "left_screen", reason="Next is past the edge", confidence=0.4),
                trial(ids["dim"], "failed", "check_failed", reason="[withheld]", reason_withheld="credential")]}],
        }
        screens = review_screens(run, request)
        page = render_review_html(request, "token-value", screens)
        text = _page_text(page)
        parts = page.split('<section class="lock"')[1:]
        _expect(len(parts) == 4 and all(word in part for word, part in zip(("“Go”", "“mailboxes”", "“Save”", "“Welcome”"), parts)),
                f"AC-AS8.3: one section per lock, got {len(parts)}")
        go, boxes, save, welcome = parts[0], parts[1], parts[2], parts[3].split('<section class="open-word"')[0]
        _expect("Source: a trial that worked" in go and "Rank: instruction" in go and "Confidence: 0.7" in go
                and "the second Go sits &lt;b&gt;under&lt;/b&gt; Sign in" in go and "<b>under</b>" not in page
                and "the Go under Sign in" in go,
                "AC-AS8.3: a lock shows its source, rank, confidence, and its reason and instruction verbatim and escaped")
        _expect("1st of 2, failed" in _page_text(go) and "2nd of 2, chosen" in _page_text(go)
                and "stayed on this screen" in go and "it worked" in go and "the &lt;i&gt;first&lt;/i&gt; Go under the title" in go,
                "AC-AS8.3: a lock shows its candidate rows, the chosen one, and its trials with outcomes")
        _expect("Acted on: a step's act tapped this row" in go and "not acted on: replay does not tap this row" in boxes
                and "not acted on" not in go and "cted on" not in welcome,
                "AC-AS8.3: a person-answered lock that no act tapped shows as not acted on; an expected word has no such line")
        _expect("Source: a person's answer (ask-0001)" in _page_text(boxes) and "not tried" in _page_text(boxes)
                and "list holding “Inbox”, “Sent”, “Drafts”, …" in _page_text(boxes),
                "AC-AS8.3: a person lock shows its ask, the row chosen and the rows not tried")
        _expect("Reason: withheld (secret_like)" in save and "[withheld]" not in save,
                "AC-AS8.3: a withheld reason is shown as withheld")
        _expect("Memory record that ranked it: none" in go and "Rejected memory record for this row: none" in go,
                "AC-AS8.3: the memory records are shown (Wave 6 fills them)")
        _expect("Source: shown by several items" in welcome and welcome.count('class="mark"') == 2 and "chosen" not in welcome
                and "shows the word" in welcome,
                "AC-AS8.3: a shown lock shows every row with a marker and no chosen row")
        _expect(go.count('class="mark"') == 2 and 'id="lk-0-1"' in go and 'id="lk-0-2"' in go
                and page.count(base64.b64encode(_fake_png()).decode("ascii")) == 1,
                "AC-AS8.3: each lock's rows are marked on the real screenshot, embedded once for the page")
        opened = page.split('<section class="open-word"')[1:]
        _expect(len(opened) == 1 and "“Next”" in opened[0] and "prose step 2" in opened[0]
                and "left this screen" in opened[0] and "its check did not pass" in opened[0]
                and "Next is past the edge" in opened[0] and "Confidence: 0.4" in opened[0]
                and "Reason: withheld (credential)" in opened[0]
                and opened[0].count('class="mark"') == 1 and "no marker: this item lies outside the picture" in opened[0],
                "AC-AS8.3: a word with no lock shows each failed trial's row, reason, confidence, outcome and marked screenshot")
        words = page.split('<section id="words">')[1].split("</section>")[0]
        _expect(words.count("<li>") == len(asked["word_table"]) and "“Delete” (don't tap)" in _page_text(words)
                and "“Welcome” (expects)" in _page_text(words) and "<input" not in words and "<select" not in words,
                "AC-AS12.6: the review form shows the word table as the start record holds it, with no control")
        bare = dict(request, screens={shot: {"screenshot": None, "screenshot_reason": "screen_moving"}})
        plain = render_review_html(bare, "token-value", review_screens(run, bare))
        _expect('class="mark"' not in plain and "No picture: the screen was still moving when it was captured" in plain
                and "2nd of 2, chosen" in _page_text(plain),
                "AC-AS8.3: with no capture the lock's rows are still listed, and no marker or stand-in is drawn")
        old = {"run_id": "run-1", "items": [], "steps": [], "prose_unnamed": []}
        _expect('<section class="lock"' not in render_review_html(old, "token-value")
                and review_screens(run, old) == {},
                "a request with no lock renders as before")
        gone = dict(request, locks=[lock("Go", 1, "trial", [], observe_path="sources/observe-0099.xml")], open_words=[])
        _expect("No picture: this screen's page source could not be read" in render_review_html(gone, "t", review_screens(run, gone)),
                "a lock whose page source is gone is still shown, with no picture")


def _selftest_lock_choices() -> None:
    """AS86 (AC-AS8.6): the review form offers keep or reject on each lock, in the lock's own section; an
    approval, or "prevent in setup", with a lock set to reject is refused `decisions`; a rejection with a reason
    names the locks it rejects."""
    go = {"prose_ref": 1, "word": "Go", "source": "trial", "row_identity": ["XCUIElementTypeButton", "goB", "Go"]}
    save = {"prose_ref": 2, "word": "Save", "source": "person", "row_identity": ["XCUIElementTypeButton", "save", "Save"]}
    request = {
        "run_id": "run-1", "steps": [], "prose_unnamed": [],
        "items": [
            {"id": "R3-1", "trigger": "R3", "step_index": 1, "summary": "lock trial Go", "helper": False, "lock": go},
            {"id": "R3-2", "trigger": "R3", "step_index": 2, "summary": "lock person Save", "helper": False, "lock": save},
            {"id": "R3-3", "trigger": "R3", "step_index": 2, "summary": "ask-0002 answered go_on", "helper": False},
            {"id": "R4-1", "trigger": "R4", "step_index": 1, "summary": "the agent marked this step low_confidence", "helper": False},
        ],
        "locks": [{"prose_ref": 1, "word": "Go", "source": "trial", "rows": [], "trials": []},
                  {"prose_ref": 2, "word": "Save", "source": "person", "rows": [], "trials": []}],
    }
    _expect(_item_choices(dict(request["items"][0], helper=True)) == ("keep", "reject"),
            "AC-AS8.6: a lock is offered keep or reject, and nothing else")
    page = render_review_html(request, "token-value", {})
    sections = page.split('<section class="lock"')[1:]
    options = '<option value="keep">keep</option><option value="reject">reject</option></select>'
    _expect(len(sections) == 2
            and all(f'<select name="item:{item}" form="f">{options}' in part.split("</section>")[0]
                    for item, part in zip(("R3-1", "R3-2"), sections)),
            "AC-AS8.6: each lock's section offers keep or reject on that lock, as part of the review's one form")
    box = page.split("<legend>Decision</legend>")[1]
    _expect(page.count('name="item:R3-1"') == 1 and page.count('name="item:R3-2"') == 1 and 'name="item:R3-1"' not in box
            and 'name="item:R3-3"' in box and 'name="item:R4-1"' in box,
            "AC-AS8.6: a lock's choice is on its lock and is not repeated; the other items keep theirs in the Decision box")
    bare = dict(request, locks=[])
    _expect('name="item:R3-1"' in render_review_html(bare, "token-value", {}).split("<legend>Decision</legend>")[1],
            "a lock item with no lock section still gets its choice")
    keep_all = {item["id"]: "keep" for item in request["items"]}
    approve = {"decision": "approve", "reviewer": "pat", "justification": "checked each lock", "decisions": keep_all}
    _expect(review_answer_reason(request, approve) is None and rejected_locks(request, approve) == [],
            "an approval that keeps every lock is accepted and rejects no lock")
    one = dict(keep_all, **{"R3-1": "reject"})
    _expect(review_answer_reason(request, dict(approve, decisions=one)) == "decisions",
            "AC-AS8.6(a): an approval with a lock set to reject is refused decisions")
    reject = {"decision": "reject", "reason": "the Go under the banner is the wrong one", "decisions": one}
    _expect(review_answer_reason(request, reject) is None
            and rejected_locks(request, reject) == [dict(go, item="R3-1")],
            f"AC-AS8.6(b)(c): a rejection with a reason names the lock it rejects, got {rejected_locks(request, reject)!r}")
    both = dict(one, **{"R3-2": "reject", "R3-3": "reject", "R4-1": "reject"})
    _expect([entry["item"] for entry in rejected_locks(request, dict(reject, decisions=both))] == ["R3-1", "R3-2"],
            "AC-AS8.6(c): rejected_locks names locks only, in the items' order")
    _expect(review_answer_reason(request, {"decision": "reject", "reason": "wrong app"}) is None
            and rejected_locks(request, {"decision": "reject", "reason": "wrong app"}) == [],
            "AC-IB6.2: a rejection that names no lock is accepted as before, and its list is empty")
    _expect(review_answer_reason(request, dict(reject, decisions=["R3-1"])) == "decisions"
            and review_answer_reason(request, dict(reject, decisions={"R3-1": "approved_assist"})) == "decisions"
            and review_answer_reason(request, dict(reject, reason=" ")) == "reason",
            "a rejection whose lock choices cannot be read is refused decisions; one with no reason is refused reason")
    setup = {"decision": "prevent_in_setup", "note": "seed the account first", "decisions": keep_all}
    _expect(review_answer_reason(request, setup) is None
            and review_answer_reason(request, dict(setup, decisions=one)) == "decisions"
            and rejected_locks(request, setup) == [],
            "AC-IB6.4 as amended: a lock set to reject needs the whole-test reject")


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

    # AC-AS14.1(c), AC-IB6.4 as amended: no assist choice for a helper step that answered an alert or sheet with
    # more than one action, or at whose step_index a T2 ask was answered, even where the item carries a trigger.
    tip = {"type": "XCUIElementTypeAlert", "label": "Tip"}

    def helper_item(item_id: str, kind: str, **marks) -> dict:
        return {"id": item_id, "trigger": "R2", "step_index": int(item_id[-1]) + 1, "summary": f"helper step ({kind})",
                "helper": True, "helper_kind": kind, "assist_trigger": tip, **marks}

    barred = {
        "run_id": "run-1",
        "items": [helper_item("R2-1", "dismiss", multi_action=False, t2_answered=False),
                  helper_item("R2-2", "dismiss", multi_action=True, t2_answered=False),
                  helper_item("R2-3", "unplanned_screen", multi_action=False, t2_answered=True),
                  helper_item("R2-4", "unplanned_screen", multi_action=True, t2_answered=True)],
        "steps": [], "prose_unnamed": [],
    }
    _expect([assist_offered(item) for item in barred["items"]] == [True, False, False, False],
            "AC-AS14.3(b): a single-dismiss helper step may be kept as an assist; AC-AS14.1(c): a step that answered a "
            f"choice or a T2 ask is offered none, got {[assist_offered(item) for item in barred['items']]!r}")
    _expect(_item_choices(barred["items"][0]) == ("keep", ASSIST_DECISION, "prevent_in_setup", "reject")
            and all(_item_choices(item) == ITEM_DECISIONS and ASSIST_DECISION not in ITEM_DECISIONS
                    for item in barred["items"][1:]),
            "AC-AS14.1(c): a barred helper item keeps the helper choices without the assist")
    page = render_review_html(barred, "token-value")
    selects = {chunk.split('"', 1)[0]: chunk.split("</select>", 1)[0] for chunk in page.split('<select name="item:')[1:]}
    offered = sorted(item for item, body in selects.items() if 'value="approved_assist"' in body)
    _expect(sorted(selects) == ["R2-1", "R2-2", "R2-3", "R2-4"] and offered == ["R2-1"],
            f"AC-AS14.1(c): the form offers the assist for the single-dismiss step only, offered={offered!r}")
    keep = {"decision": "approve", "reviewer": "owner", "justification": "The tip is harmless.",
            "decisions": {"R2-1": "approved_assist", "R2-2": "keep", "R2-3": "keep", "R2-4": "keep"}}
    _expect(review_answer_reason(barred, keep) is None, "AC-AS14.3(b): the single-dismiss step may be kept as an assist")
    for item in ("R2-2", "R2-3", "R2-4"):
        _expect(review_answer_reason(barred, dict(keep, decisions=dict(keep["decisions"], **{item: ASSIST_DECISION})))
                == "decisions", f"AC-AS14.1(c): an approved assist on the barred item {item} is rejected")


def _fake_png(width: int = 780, height: int = 1688) -> bytes:
    """A hand-built PNG header (signature and IHDR sizes), never a real capture."""
    return PNG_MAGIC + (13).to_bytes(4, "big") + b"IHDR" + width.to_bytes(4, "big") + height.to_bytes(4, "big")


def _decision_fixture(run: Path) -> tuple[dict, dict]:
    """A cited observe with two equal texts, two text-less items, an avoided row and a row off the picture,
    and a decision-form request over it. Returns (request, candidate ids by accessibility name)."""
    def node(kind: str, name: str, label: str, x: int, y: int, inner: str = "") -> str:
        tag = "XCUIElementType" + kind
        text = f' label="{label}"' if label else ""
        return f'<{tag} type="{tag}" name="{name}"{text} x="{x}" y="{y}" width="100" height="40" visible="true">{inner}</{tag}>'

    boxes = "".join(node("StaticText", f"box{i}", text, 220, 300 + 10 * i) for i, text in enumerate(("Inbox", "Sent", "Drafts", "Junk")))
    xml = ('<?xml version="1.0" encoding="UTF-8"?><XCUIElementTypeApplication type="XCUIElementTypeApplication" '
           'name="Fixture" x="0" y="0" width="390" height="844" visible="true">'
           + node("Button", "go1", "Go", 20, 100) + node("Button", "go2", "Go", 20, 200)
           + node("Button", "plain", "", 10, 20) + node("Table", "mailboxes", "", 200, 300, boxes)
           + node("Button", "del", "Delete", 20, 500) + node("Button", "far", "Next", 600, 100)
           + node("Button", "dim", "Save", 20, 600) + "</XCUIElementTypeApplication>")
    (run / "sources").mkdir(parents=True, exist_ok=True)
    (run / "sources" / "observe-0003.xml").write_text(xml, encoding="utf-8")
    (run / "sources" / "observe-0003.png").write_bytes(_fake_png())
    ids = {row["name"]: row["candidate_id"] for row in page_rows(xml)}
    table = [
        {"prose_ref": "1", "text": 'Tap "Go", then "mailboxes". Do not tap "Delete".', "targets": [
            {"word": "Go", "normalised": "go", "role": "own", "position": 0},
            {"word": "mailboxes", "normalised": "mailboxes", "role": "own", "position": 1},
            {"word": "Delete", "normalised": "delete", "role": "own", "dont_tap": True, "position": 2}]},
        {"prose_ref": "2", "text": 'Tap "Save" and "Next".', "targets": [
            {"word": "Save", "normalised": "save", "role": "own", "position": 3},
            {"word": "Next", "normalised": "next", "role": "own", "position": 4}]},
        {"prose_ref": "E", "text": "The Welcome screen is shown.", "targets": [
            {"word": "Welcome", "normalised": "welcome", "role": "arrival", "position": 5}]},
    ]

    def decision(phrase, prose_ref, text, role, cause, candidates, offered, **over) -> dict:
        base = {"phrase": phrase, "prose_ref": prose_ref, "step_index": 1, "prose_text": text, "role": role,
                "cause": cause, "trigger": "T4", "cited_observe_path": "sources/observe-0003.xml",
                "reasoning": "<b>the agent's words</b> stay verbatim", "pick": None, "confidence": None,
                "candidates": candidates, "probed": [], "avoided": [ids["del"]], "offered": offered}
        base.update(over)
        return base

    request = {
        "form": "decision", "ask_id": "ask-0001", "step_index": 1, "observe_path": "sources/observe-0003.xml",
        "late": False, "moved_on": False, "test_file": "sign-in.md", "steps_total": 2, "word_table": table,
        "reproduce": ['Prose step 1: "Go" is the button "Go" (a trial that worked).',
                      'Tapped the button "Next": stayed on this screen.'],
        "rebuild_can_run": False,
        "screens": {"sources/observe-0003.xml": {"screenshot": "sources/observe-0003.png", "screenshot_reason": None}},
        "decisions": [
            decision("Go", 1, table[0]["text"], "own", "agent_choice",
                     [{"candidate_id": ids["go1"], "tappable": True, "result": "failed"},
                      {"candidate_id": ids["go2"], "tappable": True, "result": "untried"}],
                     [["pick", ids["go2"]], ["typed", None], ["note", None], ["stop", None]],
                     pick=ids["go2"], confidence=0.7),
            decision("mailboxes", 1, table[0]["text"], "own", "agent_choice",
                     [{"candidate_id": ids["mailboxes"], "tappable": True, "result": "untried"},
                      {"candidate_id": ids["plain"], "tappable": True, "result": "untried"}],
                     [["pick", ids["mailboxes"]], ["pick", ids["plain"]], ["typed", None], ["stop", None]]),
            decision("Next", 2, table[1]["text"], "own", "agent_choice",
                     [{"candidate_id": ids["far"], "tappable": True, "result": "untried"}],
                     [["pick", ids["far"]], ["typed", None], ["stop", None]], pick=ids["far"], confidence=0.9),
            decision("Welcome", "E", table[2]["text"], "arrival", "no_candidate", [],
                     [["go_on", None], ["typed", None], ["note", None], ["wrong_tap", None], ["stop", None]]),
        ],
    }
    return request, ids


def _page_text(page: str) -> str:
    """What a person reads: the page without its script, style and tags."""
    body = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", body))


def _selftest_decision_form() -> None:
    """AS56 (AC-AS7.1 to AC-AS7.6, AC-AS6.5(c), AC-AS12.6): the decision form, drawn over a fake screenshot."""
    _expect(png_size(_fake_png(780, 1688)) == (780, 1688) and png_size(b"not a picture") is None,
            "the PNG's size is read from its header, and bytes that are no PNG have none")
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        request, ids = _decision_fixture(run)
        page = render_decision_html(request, decision_screens(run, request), "tok")
        text = _page_text(page)
        parts = page.split('<section class="decision"')[1:]
        _expect(len(parts) == 4, f"one section per decision, got {len(parts)}")
        go, boxes, far, none = parts

        _expect("list holding “Inbox”, “Sent”, “Drafts”, …" in _page_text(boxes),
                "AC-AS7.1: a text-less candidate is named by its kind and the first texts it holds")
        _expect("unlabelled button, top left" in _page_text(boxes),
                "AC-AS7.1: else a text-less candidate is named by its kind and position")
        shown = [name for name in ("go1", "go2", "plain", "box0", "Fixture", "XCUIElementType") if name in text]
        _expect(not shown and not re.search(r"\bc\d+\b", text) and "<th>Type" not in page and "<th>Name" not in page,
                f"AC-AS7.1, AC-AS7.6(h): no type column, accessibility name or internal id is shown, got {shown!r}")

        _expect('<img class="shot" src="data:image/png;base64,' in page and "<svg" not in page and "<canvas" not in page,
                "AC-AS7.2, AC-AS7.5(a): the picture is the real screenshot, and nothing draws a stand-in")
        mark = re.search(r'<div class="mark" id="m-0-1" style="left:([0-9.]+)%;top:([0-9.]+)%;width:([0-9.]+)%;height:([0-9.]+)%">', page)
        want = (20 / 390 * 100, 100 / 844 * 100, 100 / 390 * 100, 40 / 844 * 100)
        _expect(mark is not None and all(abs(float(got) - exp) < 0.01 for got, exp in zip(mark.groups(), want)),
                f"AC-AS7.5(b): a marker is a box scaled from the row's bounds and the PNG's size, got {mark and mark.groups()!r}")
        _expect('data-mark="m-0-2"' in go and "mouseenter" in page and "classList.add('hot')" in page,
                "AC-AS7.5(c): pointing at a choice highlights its item")
        _expect("m-2-" not in page and "no marker: this item lies outside the picture" in _page_text(far),
                "AC-AS7.2(b): a row with bounds outside the picture is listed with no marker, and the form says so")

        _expect(html.escape(request["decisions"][0]["prose_text"], quote=True) in go and "sign-in.md" in text
                and "step 1 of 2" in _page_text(go) and "the Expected block" in _page_text(none),
                "AC-AS7.3: the exact step text, the test file's name and the step's number of the total")
        steps = page.split('<ol class="reproduce">')[1].split("</ol>")[0]
        _expect(steps.count("<li>") == 2 and "stayed on this screen" in steps,
                "AC-AS7.4: the steps to reproduce are the code-written ones")
        may, cannot = text.find("You may try these steps on the device"), text.find("The run cannot rebuild this screen")
        _expect(0 <= may < cannot and "rebuilds this screen on resume" not in text
                and "must be back on this screen before the run resumes" in text,
                "AC-AS7.4(a), (c): the person may try the steps, and no rebuild is promised when none can run")
        able = _page_text(render_decision_html(dict(request, rebuild_can_run=True), decision_screens(run, request), "tok"))
        _expect("rebuilds this screen on resume" in able and "cannot rebuild" not in able,
                "AC-AS7.4(b): where a rebuild can run, the form says the run rebuilds the screen")
        _expect('id="after"' in page and "The run stops" in page,
                "AC-AS7.4(d): a line says what happens after the answer and follows the choices")

        _expect("1st of 2" in _page_text(go) and "2nd of 2" in _page_text(go) and "failed" in _page_text(go)
                and "untried" in _page_text(go) and "agent's pick, confidence 0.7" in _page_text(go),
                "AC-AS7.6(b)-(d): one line per candidate with a position hint for repeated texts, its trial result "
                "and the agent's pick")
        _expect("&lt;b&gt;the agent&#x27;s words&lt;/b&gt; stay verbatim" in go, "AC-AS7.6(e): the reasoning is verbatim and escaped")
        _expect("No item on this screen shows" in _page_text(none) and 'value="pick:' not in none
                and "confidence" not in _page_text(none),
                "AC-AS7.6(f): a word with no candidate shows no row, no pick and no confidence, and says so")
        _expect("The agent picked none" in _page_text(boxes) and "The agent picked none" not in _page_text(go),
                "AC-AS7.6(g): rows with no pick say the agent picked none")
        _expect("the step taps it" in _page_text(go) and "the step expects it" in _page_text(none),
                "AC-AS7.6(a): the word as the test writes it, and whether the step taps it or expects it")

        blind = dict(request, screens={"sources/observe-0003.xml": {"screenshot": None, "screenshot_reason": "screen_moving"}})
        bare = render_decision_html(blind, decision_screens(run, blind), "tok")
        _expect("<img" not in bare and 'class="mark"' not in bare and "<svg" not in bare
                and "No picture: the screen was still moving when it was captured" in _page_text(bare)
                and f'value="pick:{ids["go2"]}"' in bare,
                "AC-AS7.2(a): with no screenshot the form shows the choices with no picture and says why")

        _expect("moved on" not in text, "AC-AS6.5(c): an ask on the latest, unchanged observe has no moved-on line")
        late = _page_text(render_decision_html(dict(request, late=True, moved_on=False), decision_screens(run, request), "tok"))
        moved = _page_text(render_decision_html(dict(request, late=True, moved_on=True), decision_screens(run, request), "tok"))
        _expect("moved on" not in late and "The app has moved on from this screen" in moved,
                "AC-AS6.5(c): a late ask says the app has moved on, unless its observe is the latest and unchanged")

        words = page.split('<section id="words">')[1].split("</section>")[0]
        lines = [_page_text(item) for item in words.split("<li>")[1:]]
        _expect(len(lines) == 3 and all(row["text"] in line for row, line in zip(request["word_table"], lines))
                and "“Delete” (don't tap)" in lines[0] and "“Go” (taps)" in lines[0] and "“Welcome” (expects)" in lines[2]
                and not re.search(r"<(input|select|textarea|button)\b", words),
                f"AC-AS12.6: one line per prose step and one for the Expected block, with each target's marks and "
                f"no control, got {lines!r}")

    log = [
        {"phase": "observe"},
        {"phase": "act", "committed": True, "prose_ref": 1, "trial_for": [1, "Go"], "row_identity": ["XCUIElementTypeButton", "go1", "Go", 0]},
        {"phase": "observe", "act_line": 2, "trial_result": "failed", "trial_outcome": "screen_unchanged"},
        {"phase": "act", "committed": True, "prose_ref": 1, "trial_for": [1, "Go"], "row_identity": ["XCUIElementTypeButton", "go2", "Go", 0]},
        {"phase": "observe", "act_line": 4, "trial_result": "worked",
         "lock": [{"prose_ref": 1, "word": "Go", "source": "trial", "row_identity": ["XCUIElementTypeButton", "go2", "Go", 0], "act_line": 4}]},
        {"phase": "act", "committed": True, "helper": "probe", "probe": True, "probe_for": ["E", "Welcome"],
         "row_identity": ["XCUIElementTypeButton", "far", "Next", 0]},
        {"phase": "observe", "act_line": 6, "probe_result": "failed"},
    ]
    steps = reproduce_steps(log, [("E", "Welcome")])
    _expect(steps == ['Prose step 1: “Go” is the button “Go” (a trial that worked).',
                      'For “Welcome”: tapped the button “Next” to look for it: it was not found.'],
            f"AC-AS7.4: steps to reproduce come from the run's records, got {steps!r}")
    mine = reproduce_steps(log[:3], [(1, "Go")])
    _expect(mine == ['For “Go”: tapped the button “Go”: stayed on this screen.'],
            f"AC-AS7.4: this step's trials come with their outcomes, got {mine!r}")
    # AS67 (Table R5 wrong_tap): a person called the leave tap wrong, so the device ask that follows names that
    # tap as a failed trial, and lists no lock for its step (AC-AS7.4, AC-AS6.13(b)).
    wrong = log[:5] + [{"phase": "ask_answer", "answers": [{"position": 0, "answer": "wrong_tap", "row": None}],
                        "act_line": 4, "lock_withdrawn": [{"prose_ref": 1, "word": "Go", "act_line": 4}]}]
    after = reproduce_steps(wrong, [(1, "Go")])
    _expect(after == ['For “Go”: tapped the button “Go”: stayed on this screen.',
                      'For “Go”: tapped the button “Go”: left this screen, and a person said it was the wrong tap.'],
            f"AC-AS7.4: a lock a wrong_tap answer withdrew is not listed as locked, and its trial is not said to "
            f"have worked, got {after!r}")


def _selftest_decision_answers() -> None:
    """AS57 (AC-AS6.6, AC-AS7.7): the decision form offers what the walk offers and binds every decision or none."""
    import author_walk

    word = (1, "Go")
    cited = [{"id": "a", "words": ("Go",), "tappable": True}, {"id": "dead", "words": ("Go",), "tappable": False},
             {"id": "used", "words": ("Go",), "tappable": True}]
    state = {"word_table": {1: {"own": ["Go"], "arrival": [], "dont": [], "conflict": []}}, "due": {word: "trial_cap"},
             "failed": {word: frozenset({"used"})}, "notes": frozenset(), "locks": {}, "rows": cited}
    answers = author_walk.form_answers(state, word, "trial_cap", cited)
    _expect(answers == [("pick", "a"), ("typed", None), ("note", None), ("stop", None)],
            f"AC-AS7.7: the form's answers are the walk's offered ones, with typed where Table R4 lists it, got {answers!r}")
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        request, ids = _decision_fixture(run)
        dim = {"phrase": "Save", "prose_ref": 2, "step_index": 1, "prose_text": request["word_table"][1]["text"],
               "role": "own", "cause": "untappable", "trigger": "T5", "cited_observe_path": "sources/observe-0003.xml",
               "reasoning": "it is greyed out", "pick": None, "confidence": None, "probed": [], "avoided": [ids["del"]],
               "candidates": [{"candidate_id": ids["dim"], "tappable": False, "result": "cannot be tapped"}],
               "offered": [["typed", None], ["stop", None]]}
        request["decisions"] = [request["decisions"][0], dim]
        paths = form_paths(run, "ask", "ask-0001")
        paths["request"].parent.mkdir(parents=True, exist_ok=True)
        paths["request"].write_text(json.dumps(request) + "\n", encoding="utf-8")
        screens = decision_screens(run, request)
        page = render_decision_html(request, screens, "tok")
        go, save = page.split('<section class="decision"')[1:]
        offered = lambda part: sorted(re.findall(r'name="d\d+" value="([^"]+)"', part))
        _expect(offered(go) == sorted([f'pick:{ids["go2"]}', "typed", "note", "stop"]),
                f"AC-AS7.7: a decision offers exactly its offered answers, got {offered(go)!r}")
        _expect("cannot be tapped" in _page_text(save) and offered(save) == ["stop", "typed"],
                f"AC-AS7.7(a): for an own word an untappable row is listed with no choice, got {offered(save)!r}")
        _expect('name="note"' in page, "AC-AS7.7(f): the form offers one optional note")

        def check(*answers, note=""):
            return decision_answer_reason(request, screens, {"answers": list(answers), "note": note})

        good = {"position": 0, "answer": "pick", "row": ids["go2"]}
        stop = {"position": 1, "answer": "stop"}
        reason, _why, bound = check(good, stop)
        _expect(reason is None and bound == {"answers": [good, stop], "note": ""}, f"a well-formed submit binds, got {reason!r} {bound!r}")
        for label, answers, want in (
            ("a pick of a row that failed a trial", (dict(good, row=ids["go1"]), stop), "answer"),
            ("an answer the decision does not offer", (good, {"position": 1, "answer": "note"}), "answer"),
            ("a decision with no answer", (good,), "answers"),
            ("typed text that matches no row", ({"position": 0, "answer": "typed", "text": "Missing"}, stop), "typed_none"),
            ("typed text that matches two rows", ({"position": 0, "answer": "typed", "text": "go"}, stop), "typed_several"),
            ("typed text that matches an avoided row", ({"position": 0, "answer": "typed", "text": "Delete"}, stop), "typed_avoided"),
            ("typed text that matches an own word's untappable row", (good, {"position": 1, "answer": "typed", "text": "Save"}), "typed_untappable"),
            ("a note answer with no note", ({"position": 0, "answer": "note"}, stop), "note"),
        ):
            reason, why, bound = check(*answers)
            _expect(reason == want and isinstance(why, str) and why != "" and bound is None,
                    f"AC-AS6.6: {label} is refused {want} and says why, got {reason!r} {why!r}")
        reason, _why, bound = check({"position": 0, "answer": "typed", "text": " next "}, stop)
        _expect(reason is None and bound["answers"][0] == {"position": 0, "answer": "pick", "row": ids["far"], "typed": True},
                f"AC-AS6.6(b): typed text with one match locks as a pick with typed true, got {reason!r} {bound!r}")
        reason, _why, bound = check({"position": 0, "answer": "note"}, stop, note="  look under <More>  ")
        _expect(reason is None and bound["note"] == "  look under <More>  ", f"AC-AS6.6(c): the note is kept verbatim, got {bound!r}")

        httpd, token = make_server(run, "ask", "ask-0001", 0)
        url = f"http://127.0.0.1:{httpd.server_address[1]}/"
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            code, body = _get(url)
            _expect(code == 200 and 'class="decision"' in body, "the decision form is served for a decision request")
            import urllib.error
            try:
                code, _body = _get(url + "progress")
            except urllib.error.HTTPError as exc:
                code = exc.code
            _expect(code == 404, "AC-AS7.5: no page is served between asks")
            code, body = _post(url, {"token": token, "answers": [dict(good, row=ids["go1"]), stop], "note": ""})
            _expect(code == 400 and body.get("error") == "answer" and body.get("why") and not paths["answer"].exists(),
                    f"AC-AS6.6(d): an answer the form does not offer is refused and binds nothing, got {code} {body}")
            code, body = _post(url, {"token": token, "answers": [good], "note": ""})
            _expect(code == 400 and not paths["answer"].exists(), f"AC-AS7.7(g): one decision short binds none, got {code} {body}")
            code, body = _post(url, {"token": token, "answers": [good, stop], "note": "see the header"})
            answer, reason = bound_answer(paths)
            _expect(code == 200 and reason is None and answer and answer["form"] == "decision"
                    and answer["answers"] == [good, stop] and answer["note"] == "see the header"
                    and answer["ask_id"] == "ask-0001" and answer["token_sha256"] == sha256_text(token),
                    f"AC-AS7.7(g): the token stays unused by a refused submit, and one submit binds every decision, "
                    f"got {code} {answer!r}")
        finally:
            httpd.shutdown()
            httpd.server_close()


def _selftest_device_form() -> None:
    """AS65 (AC-AS6.13(b), (c), AC-AS7.4, AC-AS7.6(i), AC-AS7.7(e)): the device's decision on the form."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        request, ids = _decision_fixture(run)
        # The detour started on observe-0001. The ask cites observe-0003, the screen the device is on now.
        start_xml = ('<?xml version="1.0" encoding="UTF-8"?><XCUIElementTypeApplication type="XCUIElementTypeApplication" '
                     'name="Fixture" x="0" y="0" width="390" height="844" visible="true"><XCUIElementTypeButton '
                     'type="XCUIElementTypeButton" name="go0" label="Go" x="20" y="100" width="100" height="40" visible="true"/>'
                     "</XCUIElementTypeApplication>")
        (run / "sources" / "observe-0001.xml").write_text(start_xml, encoding="utf-8")
        (run / "sources" / "observe-0001.png").write_bytes(_fake_png(776, 1688))
        start_png = base64.b64encode(_fake_png(776, 1688)).decode("ascii")
        now_png = base64.b64encode(_fake_png()).decode("ascii")
        device = {"phrase": "Go", "prose_ref": 1, "step_index": 1, "prose_text": request["word_table"][0]["text"],
                  "device": True, "cause": "device_off_path", "trigger": "T5", "cited_observe_path": "sources/observe-0001.xml",
                  "reasoning": "the return tap did not bring the first screen back", "pick": None, "confidence": None,
                  # A device decision names no row. A row that reached the request is still never shown.
                  "candidates": [{"candidate_id": "c1", "tappable": True, "result": "failed"}], "probed": [], "avoided": [],
                  "offered": [["back", None], ["stop", None]]}
        screens_noted = {"sources/observe-0001.xml": {"screenshot": "sources/observe-0001.png", "screenshot_reason": None},
                         "sources/observe-0003.xml": {"screenshot": "sources/observe-0003.png", "screenshot_reason": None}}
        lost = dict(request, decisions=[device], screens=screens_noted, rebuild_can_run=False,
                    reproduce=["For “Go”: tapped the button “Go”: left this screen."])
        screens = decision_screens(run, lost)
        page = render_decision_html(lost, screens, "tok")
        text = _page_text(page)
        section = page.split('<section class="decision')[1]
        _expect(page.count("<img") == 1 and start_png in page and now_png not in page
                and "Put the device back on this screen" in text,
                "AC-AS6.13(b): a device ask shows the screenshot of the observe the detour started from, and says so")
        _expect("The device is not on the screen in the picture" in _page_text(section)
                and "must be back on this screen before the run resumes" in text and "rebuilds this screen" not in text,
                "AC-AS6.13(b): the form says the device is not on that screen and must be put back on it")
        steps = page.split('<ol class="reproduce">')[1].split("</ol>")[0]
        _expect(steps.count("<li>") == 1 and "left this screen" in steps, "AC-AS6.13(b): the steps to reproduce are shown")
        _expect('class="rows"' not in section and 'value="pick:' not in section and 'class="mark"' not in page
                and "The agent picked none" not in section and "No item on this screen shows" not in section,
                "AC-AS7.6(i): the device's decision shows no candidate line")
        offered = sorted(re.findall(r'name="d\d+" value="([^"]+)"', section))
        _expect(offered == ["back", "stop"] and _ANSWER_LABELS["back"] in _page_text(section)
                and _ANSWER_LABELS["stop"] in _page_text(section),
                f"AC-AS6.13(c), AC-AS7.7(e): the device's decision offers back and stop only, got {offered!r}")
        _expect("the step taps it" not in _page_text(section) and "the step expects it" not in _page_text(section)
                and "put the device back" in page.split("<h1>")[1].split("</h1>")[0],
                "the device's decision is headed as a device ask, not as a choice of item")
        _expect("'back'" in page and "goes on only if" in page,
                "AC-AS7.4(d): the line that says what happens next follows a back answer")

        def check(*answers):
            return decision_answer_reason(lost, screens, {"answers": list(answers), "note": ""})

        reason, _why, bound = check({"position": 0, "answer": "back"})
        _expect(reason is None and bound == {"answers": [{"position": 0, "answer": "back"}], "note": ""},
                f"AC-AS6.13(c): back is bound as it is, with no row, got {reason!r} {bound!r}")
        for answer in ({"answer": "pick", "row": "c1"}, {"answer": "typed", "text": "Go"}, {"answer": "note"},
                       {"answer": "go_on"}, {"answer": "wrong_tap"}):
            reason, _why, bound = check(dict(answer, position=0))
            _expect(reason == "answer" and bound is None,
                    f"AC-AS6.13(c): a device ask takes back or stop only; {answer['answer']} gave {reason!r}")

        blind = dict(lost, screens={"sources/observe-0001.xml": {"screenshot": None, "screenshot_reason": "screen_moving"}})
        bare = _page_text(render_decision_html(blind, decision_screens(run, blind), "tok"))
        _expect("No picture: the screen was still moving" in bare and "The steps to reproduce below lead to it" in bare
                and "choices below" not in bare,
                "AC-AS7.2(a): with no picture of the detour's start, the form says why and points at the steps")

        # One ask may hold the device's decision and a word's (AC-AS6.3): each is shown on its own screen.
        both = dict(lost, decisions=[request["decisions"][3], device])
        mixed = render_decision_html(both, decision_screens(run, both), "tok")
        _expect(mixed.count("<img") == 2 and start_png in mixed and now_png in mixed
                and mixed.index(now_png) < mixed.index(start_png),
                "an ask with a word's decision and the device's shows both screens, each decision's own")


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
    _selftest_review_locks()
    _selftest_lock_choices()
    _selftest_decision_form()
    _selftest_decision_answers()
    _selftest_device_form()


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
