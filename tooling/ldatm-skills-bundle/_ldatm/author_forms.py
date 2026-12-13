#!/usr/bin/env python3
"""LDATm Author: the ask and review forms (AC-IB3.4, AC-IB3.5, AC-IB6.3, AC-IB6.6, AC-FA2, AC-FA3.4, AC-FA4.2,
AC-FA5.5, AC-FA6, AC-FA9.2).

Subcommands:
  serve     --run-dir D --form ask --ask-id X [--turn N]   Serve one form on 127.0.0.1 until one submit is accepted
            --run-dir D --form review
  start     Same arguments: serve detached, print {"url", "pid"} as JSON
  selftest  Offline checks with temporary folders; no device, no model

An ask is an exchange of forms, one per turn: the first form, then a confirm form or an ask-back form for
each later turn. Every form of an ask offers one free-text box and each decision's direct answers as
buttons; no item on the picture or in the item list is a choice. A submit is a text, a direct answer for
every decision, or a confirm, and never a mix. This module stores the submit; reading a text is the run's
agent's job and checking the reading is `author_reading`'s.

Each served form issues a one-time token (mode 600 next to the request). A post must carry it, and the
answer is written by exclusive create, so a second answer is rejected and the first stays. This is
AC-H4.1's bar: a raised bar, not a cryptographic guarantee against a same-host agent (CQ-H3).
Items are listed by code from the cited page source. Model text is labelled as the agent's, escaped,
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

from author_reading import item_of, listed_items
from author_stamp import _row_kind, _visible_elements, keyboard_candidate_ids, page_rows
from ladder_index import candidate_table, document_screen_box
from replay_runtime import ASSIST_DECISION, assist_item

ASK_ID = re.compile(r"ask-[0-9]{4,}")
# AC-IB3.5: A accept, B another row on the right screen, C wrong screen (stop), D free text (binds nothing).
# AC-IB6.2-AC-IB6.4. An approved assist is offered only once Wave C is built (AC-IB9).
REVIEW_DECISIONS = ("approve", "reject", "prevent_in_setup")
ITEM_DECISIONS = ("keep", "prevent_in_setup", "reject")
# The sentence the review form shows for each refusal of `review_answer_reason`. The codes stay the record.
REVIEW_REFUSALS = {
    "decision": "Choose one decision: approve, reject, or prevent in setup.",
    "reviewer": "Type your name in the Reviewer box to approve.",
    "justification": "Type why you approve in the Justification box. It cannot be empty.",
    "reason": "Type why you reject the test in the Reason box. It cannot be empty.",
    "note": "Type what setup should do in the Note box. It cannot be empty.",
    "decisions": "The choices on the items do not fit this decision. To approve, keep every item. To set a lock to reject, "
                 "reject the whole test.",
}
START_WAIT_S = 5.0


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _nonempty(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def form_paths(run_dir, form: str, ask_id: str | None = None, turn: int = 1) -> dict[str, Path]:
    """Where a form's request, token, answer and server state live. An ask id is ``ask-NNNN``.

    AC-FA5.5: each form of an ask's exchange is one turn, with its own request, token and answer. Turn 1
    keeps the plain names; turn n from 2 up adds ``.t<n>``."""
    run_dir = Path(run_dir)
    if form == "ask":
        if not isinstance(ask_id, str) or not ASK_ID.fullmatch(ask_id):
            raise ValueError("ask_id")
        if type(turn) is not int or turn < 1:
            raise ValueError("turn")
        base = run_dir / "asks"
        stem = ask_id if turn == 1 else f"{ask_id}.t{turn}"
        return {"request": base / f"{stem}.json", "token": base / f"{stem}.token",
                "answer": base / f"{stem}.answer.json", "server": base / f"{stem}.server.json"}
    if form == "review":
        return {"request": run_dir / "review-request.json", "token": run_dir / "review.token",
                "answer": run_dir / "review-decision.json", "server": run_dir / "review-server.json"}
    raise ValueError("form")


def latest_turn(run_dir, ask_id: str) -> int:
    """The newest form of an ask's exchange: the last turn that has a request. Turn 1 when none has."""
    turn = 1
    while form_paths(run_dir, "ask", ask_id, turn + 1)["request"].is_file():
        turn += 1
    return turn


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
  let got = {};
  try { got = await r.json(); } catch (e) { got = {}; }
  document.getElementById('out').textContent = r.ok ? 'Your decision is saved. You can close this page.' : got.why || got.error || String(r.status);
});
</script>
"""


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
    """Each observe the review's locks, the trials of a word that ends with no lock, and the failed step acts
    are shown on (AC-AS8.3)."""
    cited = []
    for lock in [*(request.get("locks") or []), *(request.get("open_words") or [])]:
        if isinstance(lock, dict):
            cited.append(lock.get("observe_path"))
            cited += [trial.get("observe_path") for trial in lock.get("trials") or [] if isinstance(trial, dict)]
    cited += [item.get("observe_path") for holder in [request, *(request.get("steps") or [])] if isinstance(holder, dict)
              for item in holder.get("taken_back") or [] if isinstance(item, dict)]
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
# DR-FA5: the code-written labels of AC-AS7.7(d), (e), unchanged.
_ANSWER_LABELS = {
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
    # The last line that withdrew a lock of each word. The record names the act that ended the lock, which for
    # a wrong_tap is not the act that made it, so a lock is matched by its word and by coming before that line.
    withdrawn = {(str(item.get("prose_ref")), item.get("word")): at for at, row in enumerate(lines)
                 for item in row.get("lock_withdrawn") or [] if isinstance(item, dict)}
    wrong_taps = {row.get("act_line") for row in lines if row.get("phase") == "ask_answer" and row.get("lock_withdrawn")}
    out = []
    for at, row in enumerate(lines):
        for lock in (row.get("lock") or []) if row.get("phase") == "observe" else []:
            if not isinstance(lock, dict) or withdrawn.get((str(lock.get("prose_ref")), lock.get("word")), -1) > at:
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
        if row.get("act_result") == "failed":
            # A failed step act was for no word: its detour is named by its prose step (AC-AS2.15).
            if (str(act.get("prose_ref")), f"step {act.get('prose_ref')}") in wanted:
                out.append(f"For prose step {act.get('prose_ref')}: tapped {_identity_item(act.get('row_identity'))}: "
                           f"{_TRIAL_OUTCOMES['left_screen']}.")
            continue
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
ul.rows,ul.items,ul.would,ul.proposals{list-style:none;padding-left:0}
ul.items{columns:2;font-size:13px}
ul.items li{break-inside:avoid}
p.direct button{margin:2px 8px 2px 0}
button[aria-pressed="true"]{outline:3px solid #c2410c}
ol.exchange{list-style:none;padding-left:0}
li.turn{border-left:4px solid #ddd;padding-left:10px;margin:10px 0}
li.turn.newest{border-left-color:#2563eb}
p.built{color:#666;font-size:13px}
"""

# AC-FA2.5: what the form says about answering. It does not say how an answer has to be worded.
HELP_LINE = "Answer in your own words. You can name an item by its number, its text or where it is."
EMPTY_SUBMIT = "Type an answer in the box, or press a button."
MIXED_SUBMIT = "Use the box or a button, not both."
NO_CONFIRM = "This page has nothing to confirm."
ACCEPT_PICK = "Accept the agent's pick"
CONFIRM_BUTTON = "Yes, do this"
# AC-FA6.4, DR-FA5: every heading, legend and fold label of an ask's forms is one of these fixed strings.
# None is a statement about the run.
HEADINGS = (
    "Which item does the test mean?", "Put the device back on the screen it left", "A question about this step",
    "The screen", "Items on this screen", "Steps to reproduce", "Decision", "Agent's reasoning", "Agent's proposal",
    "Agent's reason", "Your answer", "Your reply", "The conversation so far", "What the agent understood", "The agent asks",
    "The agent's suggestions", "Details", "Saved", "The test's steps and named targets",
)
# AC-FA2.3: the answers that name no item. A person gives one by pressing its button; it needs no reading.
DIRECT_ANSWERS = ("go_on", "wrong_tap", "back", "stop")
_SIGNED_LABELS = {"accept": "A: accept the proposal", "stop": "C: wrong screen, stop the run"}
# AC-FA3.4: what a confirm form says would happen, one code-written line per decision.
_WOULD_LABELS = {"pick": "Use this item", "note": "Try again with what you wrote", "accept": "Accept the agent's proposal",
                 "signed_stop": "Wrong screen: stop the run"}
# AC-FA1.4, AC-FA1.5: the ask-back that code opens. Its line is written by code and names the failed check.
CODE_LINES = {
    "reading_shape": "The agent's reading of your answer could not be used: it was not in the shape the tool takes. "
                     "Please answer again, or press a button.",
    "reading_quote": "The agent's reading quoted words that are not in your answer. Please answer again, or press a button.",
    "reading_not_offered": "The agent's reading gave an answer that this question does not offer. Please answer again, "
                           "or press a button.",
    "reading_row": "The agent's reading picked an item that cannot be picked here. Please name another item, or press a button.",
    "open": "The agent's reading did not answer every decision on this page. Please answer each one, or press the buttons.",
}

_ASK_JS = """
<script>
const f = document.getElementById('f');
const n = Number(f.dataset.n);
const box = f.querySelector('[name="text"]');
const marked = {};
function chosen() { return Object.keys(marked).sort((a, b) => a - b).map((k) => marked[k]); }
function after() {
  const picked = chosen();
  document.getElementById('after').textContent = picked.some((a) => a.answer === 'stop')
    ? 'The run stops: a decision is set to stop the run, and no answer is bound.'
    : picked.some((a) => a.answer === 'back')
    ? 'The run reads the device again and goes on only if it shows the screen in the picture. Otherwise it stays paused.'
    : 'The run resumes with your answer once you send it.';
}
async function send(body) {
  body.token = f.querySelector('[name="token"]').value;
  const r = await fetch('/submit', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  let got = {};
  try { got = await r.json(); } catch (e) { got = {}; }
  if (r.ok && got.page) { document.getElementById('answer').innerHTML = got.page; return true; }
  document.getElementById('out').textContent = got.why || got.error || String(r.status);
  return false;
}
const pressed = {};
function press(d, b) {
  pressed[d] = b;
  f.querySelectorAll('button[data-d="' + d + '"]').forEach((o) => o.setAttribute('aria-pressed', o === b ? 'true' : 'false'));
}
function clear(d) { delete marked[d]; press(d, null); after(); }
f.querySelectorAll('button[data-answer]').forEach((b) => b.addEventListener('click', () => {
  const d = Number(b.dataset.d);
  // A second press on the pressed button takes it back, so the box can be sent alone (AC-FA2.3(b)).
  if (pressed[d] === b) { clear(d); return; }
  const a = {position: d, answer: b.dataset.answer};
  if (b.dataset.row) { a.row = b.dataset.row; }
  marked[d] = a;
  press(d, b);
  after();
  // With one decision a press is a send. A refused send leaves no button pressed.
  if (n === 1) { send({text: box.value, answers: chosen()}).then((ok) => { if (!ok) { clear(d); } }, () => clear(d)); }
}));
const yes = document.getElementById('yes');
if (yes) { yes.addEventListener('click', () => send({text: box.value, answers: chosen(), confirm: true})); }
f.addEventListener('submit', (e) => { e.preventDefault(); send({text: box.value, answers: chosen()}); });
document.querySelectorAll('[data-mark]').forEach((el) => {
  const mark = document.getElementById(el.dataset.mark);
  if (!mark) { return; }
  el.addEventListener('mouseenter', () => mark.classList.add('hot'));
  el.addEventListener('mouseleave', () => mark.classList.remove('hot'));
});
</script>
"""


def _local_time() -> str:
    """The local time of the machine that serves the form, which is the person's own (127.0.0.1)."""
    return datetime.now().astimezone().strftime("%H:%M")


def is_signed(request: dict) -> bool:
    """The signed form (AC-IB3.5) is every ask request that is not a decision form."""
    return request.get("form") != "decision"


def form_decisions(request: dict) -> list[dict]:
    """The ask's decisions. The signed form holds one: its named target, with accept, pick and stop."""
    if not is_signed(request):
        return [item for item in request.get("decisions") or [] if isinstance(item, dict)]
    return [{"phrase": request.get("phrase"), "signed": True, "pick": None, "candidates": [], "avoided": [],
             "cited_observe_path": request.get("observe_path"),
             "offered": [["accept", None], ["pick", None], ["stop", None]]}]


def _offer_pairs(decision: dict) -> set:
    return {(entry[0], entry[1]) for entry in decision.get("offered") or [] if isinstance(entry, (list, tuple)) and len(entry) == 2}


def direct_offers(request: dict, decision: dict) -> list[tuple]:
    """AC-FA2.3: the code-drawn buttons of one decision, as (answer, row, label): "Accept the agent's pick"
    where the decision has a pick the walk offers, then the offered answers that name no item. On the
    signed form: A and C."""
    if is_signed(request):
        return [("accept", None, _SIGNED_LABELS["accept"]), ("stop", None, _SIGNED_LABELS["stop"])]
    offered = _offer_pairs(decision)
    pick = decision.get("pick")
    out = [("pick", pick, ACCEPT_PICK)] if isinstance(pick, str) and ("pick", pick) in offered else []
    return out + [(answer, None, _ANSWER_LABELS[answer]) for answer in DIRECT_ANSWERS if (answer, None) in offered]


def _decision_screen(request: dict, decision: dict, screens: dict):
    rel = decision.get("cited_observe_path")
    return rel if rel in screens else request.get("observe_path")


def _proposed_ids(request: dict, screen: dict) -> list[str]:
    """The candidate ids of the rows a signed-form ask proposes, which it names by id, name, label or value."""
    wanted = {query for query in request.get("rows") or [] if isinstance(query, str)}
    return [row["candidate_id"] for row in screen["rows"]
            if wanted & {row.get("candidate_id"), row.get("name"), row.get("label"), row.get("value")} - {None, ""}]


def request_items(request: dict, screens: dict) -> dict:
    """AC-FA2.4, DR-FA4: the listed items of each cited screen, keyed by its page source path. One numbering
    per screen. The items the request already holds are used as they are, so the form, the agent and the
    name check read one list. A screen that only the device's decision cites lists none (AC-AS7.6(i))."""
    held = request.get("items") if isinstance(request.get("items"), dict) else {}
    signed = is_signed(request)
    found = {}
    for rel, screen in screens.items():
        if isinstance(held.get(rel), list):
            found[rel] = held[rel]
            continue
        mine = [item for item in form_decisions(request)
                if item.get("device") is not True and _decision_screen(request, item, screens) == rel]
        if not mine:
            found[rel] = []
            continue
        wanted = _proposed_ids(request, screen) if signed else [
            entry.get("candidate_id") for item in mine for entry in item.get("candidates") or [] if isinstance(entry, dict)]
        found[rel] = listed_items(screen["rows"], wanted, screen["size"])
    return found


def _item_said(item: dict, screen: dict) -> str:
    """An item in a person's words (AC-AS7.1): its screen text and kind, or what `_describe` says of a row
    with no text. Never an accessibility name or an id."""
    if item.get("text"):
        return f'{_quoted(item["text"])}, {item.get("kind")}'
    row = next((entry for entry in screen["rows"] if entry["candidate_id"] == item.get("candidate_id")), None)
    return _describe(row, screen["size"]) if row else f'unlabelled {item.get("kind")}'


def _row_said(candidate_id, items: list, screen: dict) -> str:
    """A picked or proposed row, written by code from the row: its item's text, kind and marker number."""
    item = item_of(items, candidate_id)
    if item is not None:
        return f'{_item_said(item, screen)}, marker {item["number"]}'
    row = next((entry for entry in screen["rows"] if entry["candidate_id"] == candidate_id), None)
    return f"{_describe(row, screen['size'])}, not numbered" if row else "an item this screen does not show"


def _item_notes(request: dict, item: dict, decisions: list[dict], proposed: list[str]) -> list[str]:
    ids = {item["candidate_id"], *(item.get("parts") or [])}
    notes = []
    avoided = False
    for decision in decisions:
        results = []
        for entry in decision.get("candidates") or []:
            if isinstance(entry, dict) and entry.get("candidate_id") in ids and str(entry.get("result") or "untried") not in results:
                results.append(str(entry.get("result") or "untried"))
        if results:
            notes.append(f'a candidate for {_quoted(decision.get("phrase"))}: {" / ".join(results)}')
        if decision.get("pick") in ids:
            notes.append(f'the agent\'s pick, confidence {decision.get("confidence")}')
        avoided = avoided or bool(ids & set(decision.get("avoided") or []))
    if ids & set(proposed):
        notes.append("the agent's proposed item")
    if avoided:
        notes.append("the test says not to tap it")
    return notes


def _screens_html(request: dict, screens: dict, items: dict) -> str:
    """AC-FA2.4: each cited screen: the real screenshot with a numbered marker on each listed item, and one
    line per item. Nothing on the picture or in the list is a choice."""
    decisions = form_decisions(request)
    device_only = bool(decisions) and all(item.get("device") is True for item in decisions)
    # AC-AS6.13(b): the device's decision is shown on the observe its detour started from. An ask that holds
    # nothing else shows that screen alone: the screen the ask cites is the one the device must leave.
    shown = [] if device_only else [request.get("observe_path")]
    starts: dict = {}
    for position, decision in enumerate(decisions):
        rel = _decision_screen(request, decision, screens)
        if rel not in shown:
            shown.append(rel)
        if decision.get("device") is True:
            starts.setdefault(rel, position)
    out = []
    for index, rel in enumerate(shown):
        screen = screens[rel]
        mine = [item for item in decisions if item.get("device") is not True and _decision_screen(request, item, screens) == rel]
        proposed = _proposed_ids(request, screen) if is_signed(request) else []
        marks, lines = [], []
        for item in items.get(rel) or []:
            row = next((entry for entry in screen["rows"] if entry["candidate_id"] == item.get("candidate_id")), None)
            notes = [item["position_hint"]] if item.get("position_hint") else []
            notes += _item_notes(request, item, mine, proposed)
            mark_id = None
            if screen["png"] is not None:
                box = _marker_box(row["box"], screen["size"], screen["png"]) if row else None
                if box is None:
                    notes.append("no marker: this item lies outside the picture")
                else:
                    mark_id = f'm-{index}-{item["number"]}'
                    marks.append(f'<div class="mark" id="{mark_id}" style="left:{box[0]:.3f}%;top:{box[1]:.3f}%;'
                                 f'width:{box[2]:.3f}%;height:{box[3]:.3f}%">{item["number"]}</div>')
            point = f' data-mark="{mark_id}"' if mark_id else ""
            lines.append(f'<li{point}>{_esc(str(item["number"]) + ". " + ", ".join([_item_said(item, screen)] + notes))}</li>')
        back = f"Put the device back on this screen (decision {starts[rel] + 1})." if rel in starts else ""
        if screen["png"] is None:
            out.append(_no_picture(screen["reason"]) + (
                f"<p>Put the device back on the screen its detour started from (decision {starts[rel] + 1}). "
                "The steps to reproduce below lead to it.</p>" if back
                else "<p>The items below are read from the screen's page source.</p>"))
        else:
            data = base64.b64encode(screen["png"]).decode("ascii")
            caption = f"<figcaption>{_esc(back)}</figcaption>" if back else ""
            out.append(f'<figure><div class="pic"><img class="shot" src="data:image/png;base64,{data}" alt="the screen as the '
                       f'agent saw it">{"".join(marks)}</div>{caption}</figure>')
        if lines:
            out.append(f'<h3>Items on this screen</h3><ul class="items">{"".join(lines)}</ul>')
    return f'<h2>The screen</h2>{"".join(out)}'


def _direct_html(request: dict, position: int, decision: dict) -> str:
    buttons = "".join(
        f'<button type="button" data-d="{position}" data-answer="{answer}"'
        f'{" data-row=" + chr(34) + _esc(row) + chr(34) if row else ""}>{_esc(label)}</button>'
        for answer, row, label in direct_offers(request, decision))
    return f'<p class="direct">{buttons}</p>'


def _decision_html(position: int, decision: dict, request: dict, screen: dict, items: list) -> str:
    """One decision: the word, the test's step, what the screen shows for it, the agent's pick and
    reasoning, and the decision's direct answers (AC-FA2.3). It offers no choice per row."""
    device = decision.get("device") is True
    phrase = _esc(_quoted(decision.get("phrase")))
    # AC-AS7.6(i): the device's decision names no row.
    cands = [] if device else [entry.get("candidate_id") for entry in decision.get("candidates") or [] if isinstance(entry, dict)]
    numbers = sorted({found["number"] for found in (item_of(items, cid) for cid in cands) if found})
    if device:
        rows_html = "<p>The device is not on the screen in the picture. Put it back on that screen, then answer.</p>"
    elif not numbers:
        rows_html = f"<p>No item on this screen shows {phrase}.</p>"
    else:
        listed = ", ".join(str(number) for number in numbers)
        rows_html = f'<p>On the screen above, {"item" if len(numbers) == 1 else "items"} {listed} {"shows" if len(numbers) == 1 else "show"} {phrase}.</p>'
        picked = item_of(items, decision.get("pick"))
        rows_html += (f'<p>The agent picked item {picked["number"]}, confidence {_esc(decision.get("confidence"))}.</p>' if picked
                      else "<p>The agent picked none.</p>")
    ref = decision.get("prose_ref")
    place = "the Expected block" if ref == "E" else f'step {_esc(str(ref))} of {_esc(str(request.get("steps_total")))}'
    role = "the step expects it" if decision.get("role") == "arrival" or ref == "E" else "the step taps it"
    head = f"Put the device back on the screen it left while looking for {phrase}" if device else f"{phrase}: {role}"
    return f"""<section class="decision" id="d-{position}">
<h2>Decision</h2><p class="word">{position + 1}. {head}</p>
<p>From {_esc(request.get("test_file") or "the test file")}, {place}:</p><pre>{_esc(decision.get("prose_text") or "")}</pre>
{rows_html}
{_agent_block("Agent's reasoning", decision.get("reasoning"))}
{_direct_html(request, position, decision)}
</section>"""


def _signed_decision_html(request: dict) -> str:
    """The signed form's one decision: the prose step, the named target, the agent's proposal and reason, and
    buttons A and C (AC-IB3.5 as amended, AC-FA9.2)."""
    decision = form_decisions(request)[0]
    return f"""<section class="decision" id="d-0">
<h2>Decision</h2><p class="word">1. Step {_esc(request.get("step_index"))}, trigger {_esc(request.get("trigger"))}, prose step {_esc(request.get("prose_step"))}</p>
<pre>{_esc(request.get("prose_text") or "")}</pre>
<p>Named target: <b>{_esc(request.get("phrase") or "(none)")}</b></p>
{_agent_block("Agent's proposal", request.get("proposal"))}
{_agent_block("Agent's reason", request.get("reason"))}
{_direct_html(request, 0, decision)}
</section>"""


def _would_lines(request: dict, screens: dict, items: dict) -> str:
    """AC-FA3.4: for each decision, one line written by code that says what would happen: the answer's
    code-written label and, for a pick, the item's screen text, kind and marker number. It is built from
    the row and the label, never from the agent's sentence."""
    decisions = form_decisions(request)
    signed = is_signed(request)
    lines = []
    for answer in sorted((item for item in request.get("answers") or [] if isinstance(item, dict)
                          and type(item.get("position")) is int and 0 <= item["position"] < len(decisions)),
                         key=lambda item: item["position"]):
        decision = decisions[answer["position"]]
        name = answer.get("answer")
        if name == "pick":
            rel = _decision_screen(request, decision, screens)
            said = f'{_WOULD_LABELS["pick"]}: {_row_said(answer.get("row"), items.get(rel) or [], screens[rel])}'
        elif signed and name == "stop":
            said = _WOULD_LABELS["signed_stop"]
        else:
            said = _WOULD_LABELS.get(name) or _ANSWER_LABELS.get(name) or str(name)
        lines.append(f'<li>{_esc(f"{answer["position"] + 1}. {_quoted(decision.get("phrase"))}: {said}")}</li>')
    return f'<ul class="would">{"".join(lines)}</ul>'


def _checks_line(request: dict) -> str:
    """The check results of the reading a form shows, in fixed words (AC-FA6.4)."""
    said = ["Checked by code: every quote is in your own words, every answer is one this question offers, and every "
            "picked item can be picked."]
    flags = [flag for flag in request.get("named") or [] if flag is not None]
    if request.get("kind") == "confirm":
        if flags and all(flag is True for flag in flags) and len(flags) == len(request.get("answers") or []):
            said.append("You named each picked item by its number or its text.")
        else:
            said.append("Code cannot tie this to an item you named by its number or its text, so it waits for your yes.")
        if request.get("sure") is False:
            said.append("The agent was not sure.")
    return f'<p class="checks">{_esc(" ".join(said))}</p>'


def _exchange_html(request: dict) -> str:
    """AC-FA6.2: the exchange in order: each answer text verbatim and escaped, and under it one line that
    says what the agent understood, or what it asked. The newest turn is marked (AC-FA6.4)."""
    entries = [entry for entry in request.get("exchange") or [] if isinstance(entry, dict)]
    turns = []
    for index, entry in enumerate(entries):
        newest = index == len(entries) - 1
        if entry.get("by") == "agent":
            who = "The agent asked" if entry.get("asked") else "The agent understood"
            under = f'<p class="agent">{who} (the agent\'s words): {_esc(entry.get("line") or "")}</p>'
        else:
            under = f'<p class="code-line">{_esc(entry.get("line") or "")}</p>'
        turns.append(f'<li class="turn{" newest" if newest else ""}"><p>You wrote{" (your newest answer)" if newest else ""}:</p>'
                     f'<pre>{_esc(entry.get("text") if isinstance(entry.get("text"), str) else "")}</pre>{under}</li>')
    return f'<h2>The conversation so far</h2><ol class="exchange">{"".join(turns)}</ol>'


def _account_html(request: dict, screens: dict, items: dict) -> str:
    """The one-line account of a later form: what the agent understood, with "Yes, do this" (AC-FA3.4), or
    what it asks, with its proposals (AC-FA4.2). The per-decision lines and the check results fold under it."""
    if request.get("kind") == "confirm":
        return (f'<section id="understood">{_agent_block("What the agent understood", request.get("summary"))}'
                f'<details open><summary>Details</summary>{_would_lines(request, screens, items)}{_checks_line(request)}</details>'
                f'<p><button type="button" id="yes">{_esc(CONFIRM_BUTTON)}</button></p></section>')
    decisions = form_decisions(request)
    if request.get("asked_by") == "code":
        asked = f'<p class="code-line">{_esc(CODE_LINES.get(request.get("code_reason")) or CODE_LINES["reading_shape"])}</p>'
    else:
        asked = _agent_block("The agent asks", request.get("question"))
    lines = []
    for proposal in request.get("proposals") or []:
        if not isinstance(proposal, dict) or type(proposal.get("decision")) is not int or not 0 <= proposal["decision"] < len(decisions):
            continue
        decision = decisions[proposal["decision"]]
        rel = _decision_screen(request, decision, screens)
        item = item_of(items.get(rel) or [], proposal.get("row"))
        said = f'item {item["number"]}: {_item_said(item, screens[rel])}' if item else _row_said(proposal.get("row"), [], screens[rel])
        word = f'For {_quoted(decision.get("phrase"))}: ' if len(decisions) > 1 else ""
        lines.append(f'<li>{_esc(f"{word}{said} · confidence: {proposal.get("confidence")} · {proposal.get("reason") or ""}")}</li>')
    proposals = (f'<div class="agent"><h3>The agent\'s suggestions</h3><ul class="proposals">{"".join(lines)}</ul>'
                 f"<p>To take one, name its item in your reply.</p></div>") if lines else ""
    understood = (f'<p class="agent">The agent understood (the agent\'s words): {_esc(request.get("summary"))}</p>'
                  if _nonempty(request.get("summary")) else "")
    # A reading that code refused failed a check, and the line above names which. The fold then says nothing
    # of checks: "every check passed" would be false (AC-FA1.4). A reading that left a decision open passed them.
    refused = request.get("asked_by") == "code" and request.get("code_reason") != "open"
    folded = understood + ("" if refused else _checks_line(request))
    fold = f"<details><summary>Details</summary>{folded}</details>" if folded else ""
    return f'<section id="asks">{asked}{proposals}{fold}</section>'


def _ask_page(request: dict, screens: dict, token: str) -> str:
    """One form of an ask's exchange (AC-FA2, AC-FA3.4, AC-FA4.2, AC-FA6): the first form, a confirm form or
    an ask-back form, for the decision form and for the signed form. Each offers one free-text box and the
    decisions' direct answers, and shows the cited screen with its numbered items."""
    signed = is_signed(request)
    decisions = form_decisions(request)
    later = request.get("kind") in ("confirm", "ask_back")
    items = request_items(request, screens)
    device_only = bool(decisions) and all(item.get("device") is True for item in decisions)
    title = ("A question about this step" if signed else
             "Put the device back on the screen it left" if device_only else "Which item does the test mean?")
    turn = f', form {_esc(request.get("turn"))} of this ask' if later else ""
    if signed:
        sections = _signed_decision_html(request)
        steps = ""
    else:
        sections = "".join(
            _decision_html(position, decision, request, screens[_decision_screen(request, decision, screens)],
                           items.get(_decision_screen(request, decision, screens)) or [])
            for position, decision in enumerate(decisions))
        listed = "".join(f"<li>{_esc(step)}</li>" for step in request.get("reproduce") or [])
        rebuild = ("The run rebuilds this screen on resume if the app has left it." if request.get("rebuild_can_run") else
                   "The run cannot rebuild this screen: the app must be back on this screen before the run resumes.")
        steps = (f'<h2>Steps to reproduce</h2><ol class="reproduce">{listed}</ol>'
                 f"<p>You may try these steps on the device. {_esc(rebuild)}</p>")
    moved = ("<p><b>The app has moved on from this screen</b> since the agent read it. Your answer still binds the "
             "word.</p>") if request.get("moved_on") else ""
    box = (f'<fieldset><legend>{"Your reply" if later else "Your answer"}</legend><p>{_esc(HELP_LINE)}</p>'
           f'<textarea name="text" rows="4" cols="80"></textarea><br><button type="submit">Send</button></fieldset>')
    after = '<p id="after">The run resumes with your answer once you send it.</p>'
    screen_html = _screens_html(request, screens, items)
    table = "" if signed else _word_table_html(request.get("word_table"))
    form_open = f'<div id="answer"><form id="f" data-n="{len(decisions)}"><input type="hidden" name="token" value="{_esc(token)}">'
    if later:
        body = (f"{_exchange_html(request)}{form_open}{_account_html(request, screens, items)}{box}{sections}{after}</form></div>"
                f'<pre id="out"></pre>{screen_html}{steps}')
    else:
        body = f'{moved}{screen_html}{steps}{form_open}{sections}{box}{after}</form></div><pre id="out"></pre>'
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>LDATm ask {_esc(request.get("ask_id"))}</title>
<style>{_STYLE}{_DECISION_STYLE}</style></head><body>
<h1>{title}</h1>
<p class="built">Ask {_esc(request.get("ask_id"))}{turn}. This page was built at {_esc(_local_time())}.</p>
{body}
{table}
{_ASK_JS}</body></html>"""


def render_decision_html(request: dict, screens: dict, token: str) -> str:
    """AC-AS7 as amended by AC-FA2: a form of a decision-form ask. One picture per cited screen, the real
    screenshot with a numbered marker on each listed item; one section per decision; one free-text box."""
    return _ask_page(request, screens, token)


def render_ask_html(request: dict, screens: dict, token: str) -> str:
    """AC-IB3.5 as amended by AC-FA9.2: a form of a signed-form ask, drawn with the same parts: the prose
    step, the agent's proposal and reason, buttons A and C, the box, the picture and the items."""
    return _ask_page(request, screens, token)


def ask_screens(run_dir, request: dict) -> dict:
    """The observes an ask's form shows: a decision form's cited ones, or the signed form's one."""
    if not is_signed(request):
        return decision_screens(run_dir, request)
    noted = request.get("screens") if isinstance(request.get("screens"), dict) else {}
    return _read_screens(Path(run_dir), [request.get("observe_path")], noted, strict=True)


def submit_reason(request: dict, sub: dict) -> tuple[str | None, str | None, dict | None]:
    """AC-FA2.1, AC-FA2.3, AC-FA3.4: check one submit of an ask's form. Returns (reason, why, what to store).

    A submit is one of three kinds, and a mix is refused: `text`, the person's answer in the box, kept
    verbatim; `direct`, one pressed button for every decision, each an answer the form offers as a button;
    `confirm`, a press of "Yes, do this" on a confirm form. A refused submit stores nothing."""
    text = sub.get("text") if isinstance(sub.get("text"), str) else ""
    answers = sub.get("answers") if isinstance(sub.get("answers"), list) else []
    choice = sub.get("choice")
    confirm = sub.get("confirm") is True
    kinds = [text.strip() != "", bool(answers) or choice is not None, confirm]
    if sum(kinds) > 1:
        return "mixed", MIXED_SUBMIT, None
    if not any(kinds):
        return "empty", EMPTY_SUBMIT, None
    if kinds[0]:
        return None, None, {"kind": "text", "text": text}
    if confirm:
        if request.get("kind") != "confirm":
            return "confirm", NO_CONFIRM, None
        return None, None, {"kind": "confirm"}
    decisions = form_decisions(request)
    if is_signed(request):
        # AC-FA9.2: A and C are direct answers. B and D are given through the box.
        if choice is None and len(answers) == 1 and isinstance(answers[0], dict) and answers[0].get("position") == 0:
            choice = next((letter for answer, letter in (("accept", "A"), ("stop", "C")) if answers[0].get("answer") == answer), "")
        if choice not in ("A", "C"):
            return "choice", "Press A or C, or answer in the box.", None
        return None, None, {"kind": "direct", "choice": choice}
    positions = [item.get("position") for item in answers if isinstance(item, dict) and type(item.get("position")) is int]
    if choice is not None or len(positions) != len(answers) or sorted(positions) != list(range(len(decisions))):
        return "answers", "Press one button for every decision, or answer in the box.", None
    bound = []
    for item in sorted(answers, key=lambda entry: entry["position"]):
        decision = decisions[item["position"]]
        offered = [(answer, row) for answer, row, _label in direct_offers(request, decision)]
        if (item.get("answer"), item.get("row")) not in offered:
            return "answer", f'For {_quoted(decision.get("phrase"))}: that is not one of this decision\'s buttons.', None
        kept = {"position": item["position"], "answer": item["answer"]}
        if item.get("row") is not None:
            kept["row"] = item["row"]
        bound.append(kept)
    return None, None, {"kind": "direct", "form": "decision", "answers": bound}


def ack_html(request: dict, stored: dict, when: str) -> str:
    """AC-FA6.1: what the page says where the answer was given, once a submit is accepted: that it was
    saved, at what local time, and that the agent reads it when the run resumes or, for a direct answer or
    a confirm, what happens next."""
    if stored.get("kind") == "text":
        lines = [f"Your answer was saved at {when}.", "The agent reads it when the run resumes."]
    else:
        if stored.get("kind") == "confirm":
            given = [item.get("answer") for item in request.get("answers") or [] if isinstance(item, dict)]
            lines = [f"Your yes was saved at {when}."]
        else:
            given = [item.get("answer") for item in stored.get("answers") or [] if isinstance(item, dict)]
            given += ["stop"] if stored.get("choice") == "C" else []
            lines = [f"Your answer was saved at {when}."]
        if "stop" in given:
            lines.append("The run stops when it resumes: a decision is set to stop the run, and no answer is bound.")
        elif "back" in given:
            lines.append("When the run resumes it reads the device again, and it goes on only if the device shows the "
                         "screen in the picture.")
        else:
            lines.append("The run goes on with this when it resumes.")
    said = "".join(f"<p>{_esc(line)}</p>" for line in lines + ["You can close this page."])
    return f'<section id="ack"><h2>Saved</h2>{said}</section>'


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
        if item.get("agent_pick") is True:
            notes.append("the agent's pick")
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


# AC-FA7.3: how a person's answer was bound, in the review's words.
_BOUND_BY = {"checked_tap": "a checked tap: the person named the item in their own words, and code checked the reading",
             "confirm": "confirmed: the person pressed “Yes, do this” on what the agent understood",
             "agreed": "confirmed in words: the person answered what the agent understood in the box, and code read "
                       "the words as agreement",
             "direct": "a direct answer: the person pressed a button on the form"}


def _exchange_lines(exchange) -> str:
    """The answer texts of an exchange, each verbatim and escaped, with the line the agent or code wrote under it."""
    out = []
    for entry in exchange or []:
        if not isinstance(entry, dict) or not isinstance(entry.get("text"), str):
            continue
        under = ""
        if isinstance(entry.get("line"), str) and entry["line"]:
            who = "Code asked" if entry.get("by") == "code" else "The agent asked" if entry.get("asked") else "The agent understood"
            under = f"<p>{who}:</p><pre>{_esc(entry['line'])}</pre>"
        out.append(f"<li><p>The person's answer, turn {_esc(entry.get('turn'))}:</p><pre>{_esc(entry['text'])}</pre>{under}</li>")
    return f'<ol class="exchange">{"".join(out)}</ol>' if out else ""


def _answered_html(lock: dict, screens: dict) -> str:
    """AC-FA7.3: for a lock that came from an ask's exchange: the agent's pick and reasoning, the answer
    texts, the reading's sentence, and how the lock was bound."""
    answered = lock.get("answered")
    if not isinstance(answered, dict):
        return ""
    how = _BOUND_BY.get(answered.get("bound_by")) or "not recorded"
    texts = "".join(f"<li><p>Turn {_esc(item.get('turn'))}:</p><pre>{_esc(item.get('text') or '')}</pre></li>"
                    for item in answered.get("texts") or [] if isinstance(item, dict))
    said = _agent_block("What the agent understood", answered.get("summary")) if _nonempty(answered.get("summary")) else ""
    picked = ("The agent picked none." if answered.get("pick") is None else
              f"The agent's pick is marked in the rows below, confidence {_esc(answered.get('confidence'))}.")
    return (f'<div class="answered"><h4>How this lock was bound</h4><p>{_esc(how)}.</p>'
            f'{f"<p>The person answered:</p><ol>{texts}</ol>" if texts else ""}{said}'
            f'<p>{picked}</p>{_agent_block("Agent\'s reasoning in the ask", answered.get("reasoning"))}</div>')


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
{_reason_html(lock) if lock.get("source") == "trial" else ""}{quoted}{_answered_html(lock, screens)}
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


def _taken_back_html(prefix: str, items, screens: dict) -> str:
    """AC-AS8.3: each failed step act of a prose step, as a failed act that was taken back. It has no choice."""
    shown = []
    for number, item in enumerate([entry for entry in items or [] if isinstance(entry, dict)], start=1):
        marks: list[str] = []
        rows = _marked_rows(f"tb-{prefix}-{number}", [{"candidate_id": item.get("candidate_id")}],
                            screens.get(item.get("observe_path")), marks)
        shown.append(f'<section class="taken-back"><h3>Failed act, taken back: prose step {_esc(item.get("prose_ref"))}</h3>'
                     f"<p>This tap should have stayed on its screen, and it left it. It is in no step of the script.</p>"
                     f'{_review_picture(screens, list(screens), item.get("observe_path"), marks)}'
                     f'<p>{"".join(rows)}</p>{_trial_html(item, screens)}</section>')
    return "".join(shown)


def _locks_html(request: dict, screens: dict) -> tuple[str, str, set]:
    """The review's lock sections, the style rules that carry each screenshot once, and the ids of the lock
    items whose choice a lock section carries (AC-AS8.6)."""
    locks = [item for item in request.get("locks") or [] if isinstance(item, dict)]
    opened = [item for item in request.get("open_words") or [] if isinstance(item, dict)]
    if not locks and not opened and not screens:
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
    return (f"<h2>Locks</h2>{body}" if body else "", f".pic.bg{{width:320px;background-size:100% 100%}}{style}",
            {item.get("id") for item in placed if item})


def _ask_html(ask: dict) -> str:
    """An ask and its answer on the review form. A decision-form ask shows its decisions (AC-AS10.1(r)).
    Both forms show the exchange's answer texts and how the answer was bound (AC-FA7.3)."""
    bound = (f"<p>How it was bound: {_esc(_BOUND_BY.get(ask.get('bound_by')) or 'not recorded')}.</p>"
             if ask.get("bound_by") or ask.get("exchange") else "")
    said = _exchange_lines(ask.get("exchange")) + bound
    if ask.get("form") != "decision":
        return (_agent_block(f"Ask {ask.get('ask_id')} proposal", ask.get("proposal"))
                + _agent_block(f"Ask {ask.get('ask_id')} reason", ask.get("reason"))
                + f"<p>Answer: <code>{_esc(ask.get('answer'))}</code></p>" + said)
    out = []
    for decision in ask.get("decisions") or []:
        if not isinstance(decision, dict):
            continue
        answer = str(decision.get("answer") or "no answer") + (" (read from the person's words)" if decision.get("read") else "")
        out.append(_agent_block(f"Ask {ask.get('ask_id')}, {_quoted(decision.get('phrase'))}: agent's reasoning", decision.get("reasoning"))
                   + f"<p>Cause: <code>{_esc(decision.get('cause'))}</code> · Answer: <code>{_esc(answer)}</code></p>")
    return "".join(out) + said


def _kept_html(request: dict) -> str:
    """AC-FA7.3, AC-FA7.2: the run's kept words, once: words the person wrote that are no answer. They bind nothing."""
    lines = "".join(f"<li><code>{_esc(item.get('kind'))}</code>: {_esc(item.get('text') or '')} "
                    f"<q>{_esc(item.get('quote') or '')}</q></li>"
                    for item in request.get("kept_words") or [] if isinstance(item, dict))
    if not lines:
        return ""
    return (f'<section id="kept"><h2>Words the person asked to keep</h2><p>The agent kept these from the person\'s answers. '
            f"They bind nothing. Each line gives the kind, the agent's wording and the person's own words.</p><ul>{lines}</ul></section>")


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
            f'{reason}{asks}{_taken_back_html(str(index), step.get("taken_back"), screens or {})}<h3>Rows before</h3>{_rows_table(step.get("rows_before") or [])}'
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
{_taken_back_html("run", request.get("taken_back"), screens or {})}
{lock_sections}
{_kept_html(request)}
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


def make_server(run_dir, form: str, ask_id: str | None = None, port: int = 0, turn: int = 1):
    """One form on 127.0.0.1. It stops serving after its one accepted submit (AC-IB3.4). For an ask, `turn`
    names the form of the exchange it serves (AC-FA5.5)."""
    run_dir = Path(run_dir)
    paths = form_paths(run_dir, form, ask_id, turn) if form == "ask" else form_paths(run_dir, form)
    request = json.loads(paths["request"].read_text(encoding="utf-8"))
    token = form_token(paths["token"])
    if form == "ask":
        screens = ask_screens(run_dir, request)
        page = (render_ask_html if is_signed(request) else render_decision_html)(request, screens, token).encode("utf-8")
    else:
        page = render_review_html(request, token, review_screens(run_dir, request)).encode("utf-8")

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
            if form == "ask":
                # AC-FA2.1, AC-AS6.6(d): a refused submit binds nothing and leaves the token unused.
                reason, why, stored = submit_reason(request, sub)
                if reason:
                    self._json(400, {"error": reason, "why": why})
                    return
                answer = dict(stored, ask_id=ask_id, turn=turn)
            else:
                reason = review_answer_reason(request, sub)
                if reason:
                    self._json(400, {"error": reason, "why": REVIEW_REFUSALS[reason]})
                    return
                answer = _review_fields(sub)
            refused = write_answer(paths, supplied, answer)
            if refused:
                self._json(409 if refused == "already_answered" else 403, {"error": refused})
                return
            if form == "ask":
                # AC-FA6.1: the page says, where the answer was given, that it was saved and what happens next.
                self._json(200, {"status": "saved", "kind": stored["kind"], "page": ack_html(request, stored, _local_time())})
            else:
                self._json(200, {"status": "answered"})
            threading.Thread(target=self.server.shutdown, daemon=True).start()

    return http.server.HTTPServer(("127.0.0.1", port), Handler), token


def cmd_serve(args: argparse.Namespace) -> int:
    turn = int(args.turn)
    paths = form_paths(args.run_dir, args.form, args.ask_id, turn) if args.form == "ask" else form_paths(args.run_dir, args.form)
    httpd, _token = make_server(args.run_dir, args.form, args.ask_id, int(args.port), turn)
    port = httpd.server_address[1]
    state = {"url": f"http://127.0.0.1:{port}/", "port": port, "pid": os.getpid()}
    paths["server"].write_text(json.dumps(state) + "\n", encoding="utf-8")
    print(json.dumps(state), flush=True)
    try:
        httpd.serve_forever()
    finally:
        httpd.server_close()
    return 0


def start_form(run_dir, form: str, ask_id: str | None = None, turn: int = 1) -> tuple[dict | None, str | None]:
    """Serve a form detached, so it outlives the calling process while the run is paused. For an ask, `turn`
    names the form of the exchange (AC-FA5.5)."""
    paths = form_paths(run_dir, form, ask_id, turn) if form == "ask" else form_paths(run_dir, form)
    if not paths["request"].is_file():
        return None, "request_missing"
    paths["server"].unlink(missing_ok=True)
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "serve", "--run-dir", str(run_dir), "--form", form]
    if ask_id is not None:
        command += ["--ask-id", ask_id, "--turn", str(turn)]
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
    state, reason = start_form(args.run_dir, args.form, args.ask_id, int(args.turn))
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
    screens = ask_screens(run, request)
    page = render_ask_html(request, screens, "token-value")
    _expect("<script>alert(1)" not in page and "&lt;script&gt;alert(1)&lt;/script&gt;" in page,
            "AC-IB3.5: a <script> in the proposal renders escaped")
    _expect(html.escape(proposal, quote=True) in page, "AC-IB6.6: a 100 KB proposal renders whole, never truncated")
    _expect("Agent&#x27;s proposal" in page and "the agent&#x27;s words" not in page and "(the agent's words)" in page,
            "AC-IB3.5: the proposal is labelled as the agent's")
    listed = page.split('<ul class="items">')[1].split("</ul>")[0]
    marked = [line for line in listed.split("<li")[1:] if "the agent&#x27;s proposed item" in line]
    _expect(len(marked) == 1 and "LDATm Localhost Test Site" in marked[0] and "site-title-button" not in _page_text(page)
            and "No picture: no screenshot was saved for this screen" in _page_text(page),
            f"AC-IB3.5 as amended by AC-FA9.2: the proposed item is marked in the item list, read from the page source, "
            f"with no accessibility name, got {marked!r}")
    _expect([(answer, label) for _d, answer, _row, label in _buttons(page)]
            == [("accept", "A: accept the proposal"), ("stop", "C: wrong screen, stop the run")]
            and page.count("<textarea") == 1 and 'type="radio"' not in page and "<table" not in page,
            "AC-FA9.2: buttons A and C and one free-text box; B and D have no control of their own")

    httpd, token = make_server(run, "ask", "ask-0001", 0)
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        code, body = _get(url)
        _expect(code == 200 and "ask-0001" in body, "the form serves its page on 127.0.0.1")
        code, body = _post(url, {"token": "wrong", "choice": "A"})
        _expect(code == 403 and not paths["answer"].exists(), f"AC-IB3.4: a wrong token is rejected, got {code} {body}")
        code, body = _post(url, {"token": token, "choice": "B", "picked_row": "site-title-button"})
        _expect(code == 400 and body.get("error") == "choice" and body.get("why") and not paths["answer"].exists(),
                f"AC-FA9.2: B is given through the box, not as a direct answer, got {code} {body}")
        code, body = _post(url, {"token": token, "choice": "D", "free_text": "look elsewhere"})
        _expect(code == 400 and body.get("error") == "choice" and not paths["answer"].exists(),
                f"AC-FA9.2: D is given through the box, not as a direct answer, got {code} {body}")
        code, body = _post(url, {"token": token, "text": "   "})
        _expect(code == 400 and body.get("error") == "empty" and body.get("why") == EMPTY_SUBMIT and not paths["answer"].exists(),
                f"AC-FA2.1: an empty box with no button stores nothing and says why, got {code} {body}")
        code, body = _post(url, {"token": token, "choice": "A"})
        answer, reason = bound_answer(paths)
        _expect(code == 200 and body.get("status") == "saved" and reason is None and answer and answer["kind"] == "direct"
                and answer["choice"] == "A" and answer["ask_id"] == "ask-0001" and answer["turn"] == 1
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


def _selftest_turns() -> None:
    """FA27 (AC-FA5.5, AC-IB3.4 as amended): each form of an exchange has its own request, token and answer."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        first, second = form_paths(run, "ask", "ask-0001"), form_paths(run, "ask", "ask-0001", 2)
        one, two = form_token(first["token"]), form_token(second["token"])
        _expect(one != two and second["token"] != first["token"]
                and write_answer(second, one, {"kind": "text", "text": "the top one"}) == "token_mismatch"
                and not second["answer"].exists(),
                "AC-FA5.5: turn 2 of an ask has its own token, and a submit with turn 1's token is refused token_mismatch")
        _expect(write_answer(second, two, {"kind": "text", "text": "the top one"}) is None
                and write_answer(second, two, {"kind": "confirm"}) == "already_answered"
                and bound_answer(second)[0]["text"] == "the top one" and bound_answer(first) == (None, None),
                "AC-IB3.4 as amended: a second submit on one turn's token is refused already_answered, and the first stays")
        names = {key: path.name for key, path in first.items()}
        _expect(names == {"request": "ask-0001.json", "token": "ask-0001.token", "answer": "ask-0001.answer.json",
                          "server": "ask-0001.server.json"} and first == form_paths(run, "ask", "ask-0001", 1),
                f"turn 1's file names are today's, got {names!r}")
        _expect({key: path.name for key, path in second.items()}
                == {"request": "ask-0001.t2.json", "token": "ask-0001.t2.token", "answer": "ask-0001.t2.answer.json",
                    "server": "ask-0001.t2.server.json"},
                "turn n's file names add .t<n>")
        _expect(latest_turn(run, "ask-0001") == 1, "with no later request the latest turn is the first")
        second["request"].write_text("{}\n", encoding="utf-8")
        _expect(latest_turn(run, "ask-0001") == 2, "the latest turn is the last one that has a request")
        aside = set_aside(second)
        _expect(aside is not None and aside.name == "ask-0001.t2.answer.rejected-1.json" and not second["answer"].exists(),
                "a rejected answer of a later turn is set aside beside it")
        for bad in (0, -1, True, "2", 1.0):
            try:
                form_paths(run, "ask", "ask-0001", bad)
                refused = False
            except ValueError:
                refused = True
            _expect(refused, f"a turn that is no whole number from 1 up is refused, got {bad!r}")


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
    # R3 (L5): each refusal has its own sentence for the person, and the page shows it.
    for code in ("decision", "reason", "note", "reviewer", "justification", "decisions"):
        _expect(len(REVIEW_REFUSALS.get(code, "")) > 20, f"R3: the review form says why it refused {code}")
    _expect("justification" in REVIEW_REFUSALS["justification"].lower(), "R3: the sentence names the empty box")
    with tempfile.TemporaryDirectory() as tmp:
        own = form_paths(Path(tmp), "review")
        own["request"].parent.mkdir(parents=True, exist_ok=True)
        own["request"].write_text(json.dumps(request), encoding="utf-8")
        httpd, token = make_server(Path(tmp), "review")
        url = f"http://127.0.0.1:{httpd.server_address[1]}/"
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            code, body = _post(url, {"token": token, **dict(approve, justification=" ")})
            _expect(code == 400 and body == {"error": "justification", "why": REVIEW_REFUSALS["justification"]}
                    and not own["answer"].exists(), f"R3: the refusal carries its sentence, got {code} {body}")
            code, _body = _post(url, {"token": token, **approve})
            _expect(code == 200 and own["answer"].is_file(), f"R3: the same page then takes the decision, got {code}")
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join(timeout=5)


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
        screen_items = request_items(request, decision_screens(run, request))["sources/observe-0003.xml"]
        number = {name: (item_of(screen_items, cid) or {}).get("number") for name, cid in ids.items()}
        listed = page.split('<ul class="items">')[1].split("</ul>")[0]
        line = {name: next((_page_text("<li" + part) for part in listed.split("<li")[1:]
                            if _page_text("<li" + part).strip().startswith(f"{number[name]}. ")), "") for name in ids}

        _expect("list holding “Inbox”, “Sent”, “Drafts”, …" in line["mailboxes"],
                "AC-AS7.1: a text-less candidate is named by its kind and the first texts it holds")
        _expect("unlabelled button, top left" in line["plain"],
                "AC-AS7.1: else a text-less candidate is named by its kind and position")
        shown = [name for name in ("go1", "go2", "plain", "box0", "Fixture", "XCUIElementType") if name in text]
        _expect(not shown and not re.search(r"\bc\d+\b", text) and "<th>Type" not in page and "<th>Name" not in page,
                f"AC-AS7.1, AC-AS7.6(h): no type column, accessibility name or internal id is shown, got {shown!r}")

        _expect('<img class="shot" src="data:image/png;base64,' in page and "<svg" not in page and "<canvas" not in page,
                "AC-AS7.2, AC-AS7.5(a): the picture is the real screenshot, and nothing draws a stand-in")
        mark = re.search(rf'<div class="mark" id="m-0-{number["go1"]}" style="left:([0-9.]+)%;top:([0-9.]+)%;width:([0-9.]+)%;height:([0-9.]+)%">', page)
        want = (20 / 390 * 100, 100 / 844 * 100, 100 / 390 * 100, 40 / 844 * 100)
        _expect(mark is not None and all(abs(float(got) - exp) < 0.01 for got, exp in zip(mark.groups(), want)),
                f"AC-AS7.5(b): a marker is a box scaled from the row's bounds and the PNG's size, got {mark and mark.groups()!r}")
        # F40 (AC-AS7.5(b)): a decision with no candidate still has a marker on the row its probe went through.
        probed = dict(request, decisions=[dict(request["decisions"][3], probed=[ids["del"]])])
        shot = decision_screens(run, probed)
        item = item_of(request_items(probed, shot)["sources/observe-0003.xml"], ids["del"])
        _expect(item is not None and f'id="m-0-{item["number"]}"' in render_decision_html(probed, shot, "tok"),
                "AC-AS7.5(b): a probed row has its marker, also where the decision has no candidate")
        _expect(f'data-mark="m-0-{number["go2"]}"' in listed and "mouseenter" in page and "classList.add('hot')" in page,
                "AC-AS7.5(c) as amended by AC-FA2.4: pointing at an item's line highlights its marker")
        _expect(f'm-0-{number["far"]}"' not in page and "no marker: this item lies outside the picture" in line["far"],
                "AC-AS7.2(b): a row with bounds outside the picture is listed with no marker, and the form says so")
        _expect(not re.search(r"<(input|button|select|textarea|a)\b", listed) and 'type="radio"' not in page
                and "onclick" not in page.split("<script>")[0],
                "AC-FA2.4: nothing on the picture or in the item list is a choice")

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

        _expect("1st of 2" in line["go1"] and "a candidate for “Go”: failed" in line["go1"]
                and "2nd of 2" in line["go2"] and "a candidate for “Go”: untried" in line["go2"]
                and "the agent's pick, confidence 0.7" in line["go2"]
                and f'items {number["go1"]}, {number["go2"]} show “Go”' in _page_text(go)
                and f'The agent picked item {number["go2"]}, confidence 0.7' in _page_text(go),
                "AC-AS7.6(b)-(d) as amended by AC-FA2.4: one line per item with a position hint for repeated texts, "
                "its trial result and the agent's pick, and the decision names its items by number")
        _expect("&lt;b&gt;the agent&#x27;s words&lt;/b&gt; stay verbatim" in go, "AC-AS7.6(e): the reasoning is verbatim and escaped")
        _expect("No item on this screen shows" in _page_text(none) and "data-row" not in none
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
                and "The items below are read from the screen's page source" in _page_text(bare)
                and bare.count("<li data-mark") == 0 and bare.split('<ul class="items">')[1].count("<li") >= len(screen_items)
                and f'data-row="{ids["go2"]}"' in bare,
                "AC-AS7.2(a): with no screenshot the form shows the items and the answers with no picture and says why")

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


# A JSON value of every type a field may wrongly hold. "0" is a position written as text.
_WRONG_TYPES = ([], {}, ["pick"], {"a": 1}, 5, -1, 0.5, True, None, "", "0")


def _selftest_decision_answers() -> None:
    """AS57 as amended by FA28, FA29 (AC-AS6.6, AC-AS7.7, AC-FA2.1 to AC-FA2.3): the decision form's buttons are
    the walk's offered answers that name no item, and a direct submit binds every decision or none."""
    import author_walk

    word = (1, "Go")
    cited = [{"id": "a", "words": ("Go",), "tappable": True}, {"id": "dead", "words": ("Go",), "tappable": False},
             {"id": "used", "words": ("Go",), "tappable": True}]
    state = {"word_table": {1: {"own": ["Go"], "arrival": [], "dont": [], "conflict": []}}, "due": {word: "trial_cap"},
             "failed": {word: frozenset({"used"})}, "notes": frozenset(), "locks": {}, "rows": cited}
    answers = author_walk.form_answers(state, word, "trial_cap", cited)
    _expect(answers == [("pick", "a"), ("typed", None), ("note", None), ("stop", None)],
            f"AC-AS7.7: the walk's offered answers are unchanged: a reading may pick an item that is no candidate "
            f"where Table R4 lists typed, got {answers!r}")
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
        offered = lambda part: [(answer, row) for _d, answer, row, _label in _buttons(part)]
        _expect(offered(go) == [("pick", ids["go2"]), ("stop", None)] and ACCEPT_PICK in _page_text(go),
                f"AC-FA2.3: a decision's buttons are the agent's pick, where the walk offers it, and the offered answers "
                f"that name no item, got {offered(go)!r}")
        _expect("cannot be tapped" in _page_text(page.split('<ul class="items">')[1].split("</ul>")[0]) and offered(save) == [("stop", None)],
                f"AC-AS7.7(a): for an own word an untappable row is listed with no button, got {offered(save)!r}")
        _expect('name="note"' not in page and 'value="typed"' not in page and 'type="radio"' not in page
                and page.count("<textarea") == 1 and HELP_LINE in _page_text(page),
                "AC-FA2.2: one free-text box replaces the typed box and the note field, with the help line")

        def check(*answers, **more):
            return submit_reason(request, dict({"answers": list(answers)}, **more))

        good = {"position": 0, "answer": "pick", "row": ids["go2"]}
        stop = {"position": 1, "answer": "stop"}
        reason, _why, bound = check(good, stop)
        _expect(reason is None and bound == {"kind": "direct", "form": "decision", "answers": [good, stop]},
                f"a well-formed direct submit binds, got {reason!r} {bound!r}")
        for label, answers, want in (
            ("a pick of a row that failed a trial", (dict(good, row=ids["go1"]), stop), "answer"),
            ("a pick of a row that is not the agent's pick", (dict(good, row=ids["far"]), stop), "answer"),
            ("an answer the decision does not offer", (good, {"position": 1, "answer": "go_on"}), "answer"),
            ("a decision with no answer", (good,), "answers"),
            ("the old typed answer, which is no button now", ({"position": 0, "answer": "typed", "text": "Next"}, stop), "answer"),
            ("the old note answer, which is no button now", ({"position": 0, "answer": "note"}, stop), "answer"),
        ):
            reason, why, bound = check(*answers)
            _expect(reason == want and isinstance(why, str) and why != "" and bound is None,
                    f"AC-AS6.6: {label} is refused {want} and says why, got {reason!r} {why!r}")
        # F39 (AC-AS6.6(d)): a submit whose fields hold the wrong type is refused. It never raises, so the form
        # stays up and its token unused.
        for field in ("position", "answer", "row"):
            for value in _WRONG_TYPES:
                if field == "row" and value is None:
                    continue
                reason, why, bound = check(dict(good, **{field: value}), stop)
                _expect(reason in ("answer", "answers") and isinstance(why, str) and bound is None,
                        f"AC-AS6.6(d): {field} {value!r} is refused, got {reason!r} {bound!r}")
        for value in (*_WRONG_TYPES, [None], [[good]], [5, stop]):
            for sub in ({"answers": value}, {"text": value}, {"confirm": value}, {"choice": value}):
                if sub.get("confirm") is True:
                    continue
                reason, why, bound = submit_reason(request, sub)
                _expect(isinstance(reason, str) and isinstance(why, str) and bound is None or sub.get("text") == "0",
                        f"AC-AS6.6(d): {sub!r} is refused, got {reason!r} {bound!r}")
        reason, why, bound = check(good, stop, text="the lower one")
        _expect(reason == "mixed" and why == MIXED_SUBMIT and bound is None,
                f"AC-FA2.1: text in the box together with a button is refused, got {reason!r}")
        reason, _why, bound = check(text="  look under <More>  ")
        _expect(reason is None and bound == {"kind": "text", "text": "  look under <More>  "},
                f"AC-FA2.1: an answer text is kept verbatim, got {bound!r}")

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
            code, body = _post(url, {"token": token, "answers": [dict(good, row=ids["go1"]), stop]})
            _expect(code == 400 and body.get("error") == "answer" and body.get("why") and not paths["answer"].exists(),
                    f"AC-AS6.6(d): an answer the form does not offer is refused and binds nothing, got {code} {body}")
            code, body = _post(url, {"token": token, "answers": [good]})
            _expect(code == 400 and not paths["answer"].exists(), f"AC-AS7.7(g): one decision short binds none, got {code} {body}")
            code, body = _post(url, {"token": token, "answers": [good, stop]})
            answer, reason = bound_answer(paths)
            _expect(code == 200 and "Your answer was saved at" in body.get("page", "") and reason is None and answer
                    and answer["kind"] == "direct" and answer["form"] == "decision"
                    and answer["answers"] == [good, stop] and "note" not in answer and answer["turn"] == 1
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
        _expect('class="rows"' not in section and "data-row" not in section and 'class="mark"' not in page
                and '<ul class="items">' not in page
                and "The agent picked none" not in section and "No item on this screen shows" not in section,
                "AC-AS7.6(i): the device's decision shows no candidate line")
        offered = [answer for _d, answer, _row, _label in _buttons(section)]
        _expect(offered == ["back", "stop"] and _ANSWER_LABELS["back"] in _page_text(section)
                and _ANSWER_LABELS["stop"] in _page_text(section),
                f"AC-AS6.13(c), AC-AS7.7(e): the device's decision offers back and stop only, got {offered!r}")
        _expect("the step taps it" not in _page_text(section) and "the step expects it" not in _page_text(section)
                and page.split("<h1>")[1].split("</h1>")[0] == "Put the device back on the screen it left",
                "the device's decision is headed as a device ask, not as a choice of item")
        _expect("'back'" in page and "goes on only if" in page,
                "AC-AS7.4(d): the line that says what happens next follows a back answer")

        def check(*answers):
            return submit_reason(lost, {"answers": list(answers)})

        reason, _why, bound = check({"position": 0, "answer": "back"})
        _expect(reason is None and bound == {"kind": "direct", "form": "decision", "answers": [{"position": 0, "answer": "back"}]},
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


def _headings(page: str) -> set:
    """Every heading, legend and fold label of a page, as a person reads it."""
    return {html.unescape(re.sub(r"<[^>]+>", "", text)).strip()
            for _tag, text in re.findall(r"<(h[1-6]|legend|summary)\b[^>]*>(.*?)</\1>", page, flags=re.S)}


def _buttons(page: str) -> list[tuple]:
    """The form's direct-answer buttons: (decision, answer, row, label)."""
    return [(int(at), answer, row or None, html.unescape(label))
            for at, answer, row, label in re.findall(
                r'<button type="button" data-d="(\d+)" data-answer="([^"]+)"(?: data-row="([^"]+)")?>([^<]+)</button>', page)]


def _selftest_first_form() -> None:
    """FA28 (AC-FA2.2 to AC-FA2.5, AC-FA6.4, DR-FA5): the first form of an ask: one box, the direct answers,
    and the numbered items of the cited screen."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        request, ids = _decision_fixture(run)
        source = run / "sources" / "observe-0003.xml"
        source.write_text(source.read_text(encoding="utf-8").replace('label="Save"', 'label="&lt;b&gt;Save&lt;/b&gt;"'), encoding="utf-8")
        screens = decision_screens(run, request)
        page = render_decision_html(request, screens, "tok")
        text = _page_text(page)
        _expect(page.count("<textarea") == 1 and 'type="radio"' not in page and 'type="text"' not in page
                and 'name="note"' not in page and "type its exact screen text" not in text,
                "AC-FA2.2: the page holds one free-text box, and no choice per row, typed-text box, note choice or note field")
        go2, far = ids["go2"], ids["far"]
        stop, accept = _ANSWER_LABELS["stop"], "Accept the agent's pick"
        _expect(_buttons(page) == [
            (0, "pick", go2, accept), (0, "stop", None, stop), (1, "stop", None, stop),
            (2, "pick", far, accept), (2, "stop", None, stop),
            (3, "go_on", None, _ANSWER_LABELS["go_on"]), (3, "wrong_tap", None, _ANSWER_LABELS["wrong_tap"]), (3, "stop", None, stop)],
                f"AC-FA2.3: each direct answer the walk offers has one button with its code-written label, none that is "
                f"not offered, and Accept the agent's pick only where the decision has a pick, got {_buttons(page)!r}")
        _expect(_ANSWER_LABELS["stop"] == "None of these: stop the run" and _ANSWER_LABELS["go_on"] == "Go on: this word needs no answer"
                and _ANSWER_LABELS["wrong_tap"] == "The last tap was wrong: undo that step and try another item"
                and _ANSWER_LABELS["back"] == "The device is back on that screen: go on" and ACCEPT_PICK == accept
                and "typed" not in _ANSWER_LABELS,
                "DR-FA5: the code-written labels of AC-AS7.7(d), (e) are unchanged, and the typed label is gone")
        items = request_items(request, screens)["sources/observe-0003.xml"]
        listed = page.split('<ul class="items">')[1].split("</ul>")[0]
        lines = [_page_text(line) for line in listed.split("<li")[1:]]
        _expect(len(items) == 11 and len(lines) == 11 and all(f"{item['number']}. " in line for item, line in zip(items, lines))
                and page.count('class="mark"') == 10 and all(f'id="m-0-{number}"' in page for number in (1, 2, 4, 11))
                and 'id="m-0-3"' not in page and "no marker: this item lies outside the picture" in lines[2],
                f"AC-FA2.4: a numbered marker and one line per item; an item outside the picture has a line and no marker, "
                f"got {len(items)} items, {len(lines)} lines, {page.count('class=' + chr(34) + 'mark' + chr(34))} markers")
        _expect("2. “Go”, button, 1st of 2, a candidate for “Go”: failed" in lines[1]
                and "4. “Go”, button, 2nd of 2, a candidate for “Go”: untried, the agent's pick, confidence 0.7" in lines[3],
                f"AC-FA2.4(b): a candidate's line says so and gives its trial result, with a position hint for a repeated "
                f"text, got {lines[1]!r} {lines[3]!r}")
        _expect("“Delete”, button" in lines[9] and "the test says not to tap it" in lines[9],
                f"AC-FA2.4(c): an avoided row that is listed says the test says not to tap it, got {lines[9]!r}")
        figure = page.split("<figure>")[1].split("</figure>")[0]
        _expect(not re.search(r"<(input|button|select|textarea|a)\b", listed + figure) and 'data-mark="m-0-2"' in listed
                and "mouseenter" in page,
                "AC-FA2.4(d): nothing on the picture or in the list is a choice, and pointing at a line highlights its marker")
        _expect("&lt;b&gt;Save&lt;/b&gt;" in listed and "<b>Save</b>" not in page, "AC-FA2.4: an item's text is escaped")
        _expect("1. unlabelled button, top left" in lines[0] and "list holding “Inbox”, “Sent”, “Drafts”, …" in lines[4]
                and "6. “Inbox”, text" in lines[5],
                f"AC-FA2.4(e), AC-AS7.1: an item with no text is named by its kind and what it holds, else by its kind "
                f"and place, got {lines[0]!r} {lines[4]!r}")
        shown = [name for name in ("go1", "go2", "plain", "box0", "Fixture", "XCUIElementType") if name in text]
        _expect(not shown and not re.search(r"\bc\d+\b", text),
                f"AC-AS6.6(h) as amended: accessibility names and internal ids stay hidden, got {shown!r}")
        _expect(HELP_LINE == "Answer in your own words. You can name an item by its number, its text or where it is."
                and page.count(html.escape(HELP_LINE, quote=True)) == 1,
                "AC-FA2.5: the help line is the fixed string, once")
        _expect(_headings(page) <= set(HEADINGS) and {"Your answer", "Decision", "The screen", "Items on this screen"} <= _headings(page)
                and "Your reply" not in _headings(page),
                f"AC-FA6.4: every heading comes from the tuple of fixed strings, got {sorted(_headings(page) - set(HEADINGS))!r}")
        _expect({"Your answer", "Your reply", "Yes, do this", "Accept the agent's pick"} <= set(HEADINGS) | {CONFIRM_BUTTON, ACCEPT_PICK},
                "DR-FA5: the fixed strings")
        _expect(re.search(r"This page was built at \d\d:\d\d\.", text) is not None, "AC-FA6.4: the page says when it was built")


def _exchange_request(run: Path) -> tuple[dict, dict]:
    """The decision fixture cut to two decisions (“Go”, with a pick, and “Welcome”), as the first form of an ask."""
    request, ids = _decision_fixture(run)
    request["decisions"] = [request["decisions"][0], request["decisions"][3]]
    return request, ids


def _selftest_submits() -> None:
    """FA29 (AC-FA2.1, AC-FA2.3, AC-FA6.1): the three kinds of submit, their refusals, and the acknowledgment."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        request, ids = _exchange_request(run)
        accept = {"position": 0, "answer": "pick", "row": ids["go2"]}
        go_on = {"position": 1, "answer": "go_on"}
        reason, why, stored = submit_reason(request, {"text": "the second one", "answers": [accept, go_on]})
        _expect(reason == "mixed" and why == MIXED_SUBMIT and stored is None,
                f"AC-FA2.3(b): a submit with a text and a direct answer is refused, got {reason!r} {why!r}")
        for label, sub in (("nothing", {}), ("a blank text and no button", {"text": "  \n", "answers": []})):
            reason, why, stored = submit_reason(request, sub)
            _expect(reason == "empty" and why == EMPTY_SUBMIT and stored is None,
                    f"AC-FA2.1: a submit with {label} is refused with the fixed sentence, got {reason!r} {why!r}")
        _expect(EMPTY_SUBMIT == "Type an answer in the box, or press a button." and MIXED_SUBMIT == "Use the box or a button, not both.",
                "the two refusal sentences are fixed strings")
        for label, answers, want in (
            ("a decision with no direct answer", [accept], "answers"),
            ("two answers for one decision", [accept, dict(accept), go_on], "answers"),
            ("a pick of a row that is not the agent's pick", [dict(accept, row=ids["go1"]), go_on], "answer"),
            ("note, which is no direct answer", [{"position": 0, "answer": "note"}, go_on], "answer"),
            ("typed, which the form no longer has", [{"position": 0, "answer": "typed", "text": "Go"}, go_on], "answer"),
            ("an answer the decision is not offered", [accept, {"position": 1, "answer": "back"}], "answer"),
        ):
            reason, why, stored = submit_reason(request, {"answers": answers})
            _expect(reason == want and isinstance(why, str) and why and stored is None,
                    f"AC-FA2.3: {label} is refused {want} and says why, got {reason!r} {why!r}")
        reason, why, stored = submit_reason(request, {"answers": [go_on, accept], "text": ""})
        _expect(reason is None and stored == {"kind": "direct", "form": "decision", "answers": [accept, go_on]},
                f"AC-FA2.3(a): a direct answer for every decision is accepted, got {reason!r} {stored!r}")
        reason, why, stored = submit_reason(request, {"text": "  the lower <Go>  "})
        _expect(reason is None and stored == {"kind": "text", "text": "  the lower <Go>  "},
                f"AC-FA2.2: an answer text is kept verbatim, got {stored!r}")
        reason, why, stored = submit_reason(request, {"confirm": True})
        _expect(reason == "confirm" and stored is None, f"a confirm submit is refused on a form that is not a confirm form, got {reason!r}")
        confirm = dict(request, kind="confirm", turn=2, answers=[accept, {"position": 1, "answer": "go_on", "row": None}])
        _expect(submit_reason(confirm, {"confirm": True}) == (None, None, {"kind": "confirm"})
                and submit_reason(confirm, {"confirm": True, "text": "no, the other"})[0] == "mixed"
                and submit_reason(confirm, {"text": "no, the other"})[2] == {"kind": "text", "text": "no, the other"},
                "AC-FA3.4: a confirm form takes a yes, or a new answer text, not both")

        paths = form_paths(run, "ask", "ask-0001")
        paths["request"].parent.mkdir(parents=True, exist_ok=True)
        paths["request"].write_text(json.dumps(request) + "\n", encoding="utf-8")
        httpd, token = make_server(run, "ask", "ask-0001", 0)
        url = f"http://127.0.0.1:{httpd.server_address[1]}/"
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            code, body = _post(url, {"token": token, "text": "the second one", "answers": [accept, go_on]})
            _expect(code == 400 and body.get("error") == "mixed" and body.get("why") == MIXED_SUBMIT and not paths["answer"].exists(),
                    f"AC-FA2.3(b): a mixed submit is refused and the token stays unused, got {code} {body}")
            code, body = _post(url, {"token": token})
            _expect(code == 400 and body.get("error") == "empty" and not paths["answer"].exists() and thread.is_alive(),
                    f"AC-FA2.1: an empty submit binds nothing, and the server stays up after a refused submit, got {code} {body}")
            code, body = _post(url, {"token": token, "text": "the lower Go"})
            answer, reason = bound_answer(paths)
            said = _page_text(body.get("page") or "")
            _expect(code == 200 and body.get("status") == "saved" and body.get("kind") == "text" and reason is None
                    and answer["kind"] == "text" and answer["text"] == "the lower Go" and answer["ask_id"] == "ask-0001"
                    and answer["turn"] == 1 and answer["token_sha256"] == sha256_text(token),
                    f"a text submit is stored with its turn and bound to the token, got {code} {answer!r}")
            _expect(re.search(r"Your answer was saved at \d\d:\d\d\.", said) is not None
                    and "The agent reads it when the run resumes." in said and _headings(body["page"]) <= set(HEADINGS),
                    f"AC-FA6.1: the page says the answer was saved, the local time, and that the agent reads it when the run "
                    f"resumes, got {said!r}")
            thread.join(timeout=5)
            _expect(not thread.is_alive(), "the server stops after the accepted submit")
        finally:
            httpd.shutdown()
            httpd.server_close()

        second = form_paths(run, "ask", "ask-0001", 2)
        second["request"].write_text(json.dumps(confirm) + "\n", encoding="utf-8")
        httpd, token = make_server(run, "ask", "ask-0001", 0, turn=2)
        url = f"http://127.0.0.1:{httpd.server_address[1]}/"
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            code, body = _get(url)
            _expect(code == 200 and "Yes, do this" in body, "a later turn's server serves that turn's form")
            code, body = _post(url, {"token": form_paths(run, "ask", "ask-0001")["token"].read_text(encoding="utf-8").strip(), "confirm": True})
            _expect(code == 403 and not second["answer"].exists(), f"AC-FA5.5: turn 1's token does not open turn 2, got {code} {body}")
            code, body = _post(url, {"token": token, "confirm": True})
            said = _page_text(body.get("page") or "")
            _expect(code == 200 and body.get("kind") == "confirm" and bound_answer(second)[0]["kind"] == "confirm"
                    and bound_answer(second)[0]["turn"] == 2 and re.search(r"saved at \d\d:\d\d", said) is not None
                    and "The run goes on with this when it resumes." in said,
                    f"AC-FA6.1: an accepted confirm says what happens next, got {code} {said!r}")
        finally:
            httpd.shutdown()
            httpd.server_close()
        _expect("The run stops when it resumes" in ack_html(request, {"kind": "direct", "answers": [accept, {"position": 1, "answer": "stop"}]}, "09:05")
                and "saved at 09:05" in ack_html(request, {"kind": "direct", "answers": [accept, go_on]}, "09:05")
                and "reads the device again" in ack_html(request, {"kind": "direct", "answers": [{"position": 0, "answer": "back"}]}, "09:05"),
                "AC-FA6.1: an accepted direct submit says what happens next: the run goes on, stops, or checks the device")


def _selftest_confirm_form() -> None:
    """FA30 (AC-FA3.4, AC-FA6.2, AC-FA6.4): the confirm form."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        first, ids = _exchange_request(run)
        answers = [{"position": 0, "answer": "pick", "row": ids["go2"]}, {"position": 1, "answer": "go_on", "row": None}]
        exchange = [{"turn": 1, "text": "hm, <i>which</i> one is lower?", "by": "agent", "asked": True, "line": "Do you mean the <b>second</b> Go?"},
                    {"turn": 2, "text": "the lower Go & go on", "by": "agent", "asked": False, "line": "You mean the first Go, item 2."}]
        request = dict(first, kind="confirm", turn=3, exchange=exchange, answers=answers, summary="You mean the first Go, item 2.",
                       sure=True, named=[False, None], checks={"shape": True, "quote": True, "offered": True, "row": True})
        screens = decision_screens(run, request)
        page = render_decision_html(request, screens, "tok")
        text = _page_text(page)
        would = page.split('<ul class="would">')[1].split("</ul>")[0]
        other = render_decision_html(dict(request, summary="You mean item 10, <b>Delete</b>."), screens, "tok")
        _expect("1. “Go”: Use this item: “Go”, button, marker 3" in _page_text(would)
                and "2. “Welcome”: Go on: this word needs no answer" in _page_text(would)
                and other.split('<ul class="would">')[1].split("</ul>")[0] == would and "Delete" not in would,
                f"AC-FA3.4: the per-decision line is built from the row and the label, and a reading whose sentence names "
                f"another item does not change it, got {_page_text(would)!r}")
        turns = page.split('<ol class="exchange">')[1].split("</ol>")[0].split("<li")[1:]
        _expect(len(turns) == 2 and "hm, &lt;i&gt;which&lt;/i&gt; one is lower?" in turns[0] and "the lower Go &amp; go on" in turns[1]
                and "<i>which</i>" not in page and "Do you mean the &lt;b&gt;second&lt;/b&gt; Go?" in turns[0]
                and "The agent asked (the agent's words):" in _page_text(turns[0])
                and "The agent understood (the agent's words): You mean the first Go, item 2." in _page_text(turns[1]),
                "AC-FA6.2: each earlier answer text is shown verbatim and escaped, with one line under it that says what the "
                "agent understood or asked")
        _expect(turns[1].startswith(' class="turn newest"') and not turns[0].startswith(' class="turn newest"')
                and page.count('class="turn newest"') == 1,
                "AC-FA6.4: the newest turn is marked")
        _expect(page.count("<textarea") == 1 and page.count(f'<button type="button" id="yes">{CONFIRM_BUTTON}</button>') == 1
                and CONFIRM_BUTTON == "Yes, do this" and "<legend>Your reply</legend>" in page and "<legend>Your answer</legend>" not in page,
                "AC-FA3.4: exactly one box, and Yes, do this")
        _expect('<div class="agent"><h3>What the agent understood</h3><pre>You mean the first Go, item 2.</pre>' in page
                and "<b>Delete</b>" not in other and "&lt;b&gt;Delete&lt;/b&gt;" in other,
                "AC-FA3.4: the reading's sentence is labelled as the agent's, and escaped")
        _expect("<details" in page and "<summary>Details</summary>" in page and would in page.split("<details")[1].split("</details>")[0]
                and re.search(r"This page was built at \d\d:\d\d\.", text) is not None,
                "AC-FA6.4: the per-decision lines and the check results fold under the account, and the page says when it was built")
        _expect(_buttons(page) == _buttons(render_decision_html(first, screens, "tok")) and len(_buttons(page)) == 5,
                "AC-FA3.4(c): the direct answers stay offered")
        _expect(_headings(page) <= set(HEADINGS) and {"The conversation so far", "What the agent understood", "Your reply"} <= _headings(page),
                f"AC-FA6.4: every heading comes from the tuple of fixed strings, got {sorted(_headings(page) - set(HEADINGS))!r}")
        off_list = render_decision_html(dict(request, answers=[{"position": 0, "answer": "pick", "row": "c0"}, answers[1]]), screens, "tok")
        _expect("1. “Go”: Use this item: application holding “Go”, “Go”, “Inbox”, …, not numbered" in _page_text(off_list)
                and "Fixture" not in _page_text(off_list),
                "a picked row that is no listed item is still described by code, from the row, with no accessibility name")


def _selftest_ask_back_form() -> None:
    """FA31 (AC-FA4.2, AC-FA1.4, AC-FA6.2, AC-FA6.4): the ask-back form, the agent's and the code-written one."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        first, ids = _exchange_request(run)
        question = "Which <u>Go</u> do you mean, " + ("the one near the top or the one near the bottom, " * 12) + "the lower one?"
        exchange = [{"turn": 1, "text": "not that one", "by": "agent", "asked": True, "line": question}]
        proposals = [{"decision": 0, "row": ids["go2"], "confidence": "low", "reason": "it sits <u>under</u> the title"},
                     {"decision": 0, "row": ids["dim"], "confidence": "high", "reason": "the only other button"}]
        request = dict(first, kind="ask_back", turn=2, exchange=exchange, question=question, asked_by="agent", proposals=proposals,
                       summary="You do not mean the first Go.")
        screens = decision_screens(run, request)
        page = render_decision_html(request, screens, "tok")
        listed = page.split('<ul class="proposals">')[1].split("</ul>")[0]
        _expect(not re.search(r"<(input|button|select|textarea|a)\b", listed) and listed.count("<li") == 2,
                "AC-FA4.2(b): a proposal line holds no input element, and the form offers no button per proposal")
        _expect(len(question) > 600 and html.escape(question, quote=True) in page and "<u>Go</u>" not in page
                and '<div class="agent"><h3>The agent asks</h3>' in page,
                "AC-FA4.3: a 600-character question is shown whole, escaped and labelled as the agent's")
        lines = [_page_text(line) for line in listed.split("<li")[1:]]
        _expect("For “Go”: item 3: “Go”, button · confidence: low · it sits <u>under</u> the title" in lines[0]
                and "For “Go”: item 9: “Save”, button · confidence: high · the only other button" in lines[1]
                and "&lt;u&gt;under&lt;/u&gt;" in listed and "The agent's suggestions" in _headings(page),
                f"AC-FA4.2(a): each proposal is one line: the item's number, text and kind, the confidence word and the "
                f"reason, got {lines!r}")
        _expect(page.count("<textarea") == 1 and "Yes, do this" not in page and len(_buttons(page)) == 5
                and "<legend>Your reply</legend>" in page,
                "AC-FA4.2: exactly one box, no yes button, and the direct answers stay offered")
        _expect(_headings(page) <= set(HEADINGS), f"AC-FA6.4: headings are fixed strings, got {sorted(_headings(page) - set(HEADINGS))!r}")
        _expect(sorted(CODE_LINES) == ["open", "reading_not_offered", "reading_quote", "reading_row", "reading_shape"],
                "one code-written line per refusal reason, and one for a decision left open")
        for reason, line in CODE_LINES.items():
            coded = dict(first, kind="ask_back", turn=2, asked_by="code", code_reason=reason, question="", proposals=[],
                         exchange=[{"turn": 1, "text": "not that one", "by": "code", "line": line}])
            shown = render_decision_html(coded, screens, "tok")
            _expect(shown.count(html.escape(line, quote=True)) >= 1 and "The agent asks" not in shown
                    and '<ul class="proposals">' not in shown and shown.count("<textarea") == 1
                    and _headings(shown) <= set(HEADINGS),
                    f"AC-FA1.4: the code-written ask-back shows the fixed line for {reason}")
            # FA66: the reading that code refused passed no check, so the page must not say that every check passed.
            passed = "Checked by code: every quote is in your own words" in _page_text(shown)
            _expect(passed == (reason == "open") and ("<details>" in shown) == (reason == "open"),
                    f"FA66 (AC-FA1.4, AC-FA6.4): the ask-back that code wrote for {reason} says that every check passed "
                    f"only where the reading left a decision open, got {passed!r}")
        _expect("Checked by code: every quote is in your own words" in _page_text(page),
                "AC-FA6.4: the agent's own ask-back still shows the fixed check line")


def _signed_fixture(run: Path) -> dict:
    """A signed-form request over the AA60 site screen, with a fake screenshot noted for it."""
    from author_stamp import AA60_SITE_XML

    (run / "sources").mkdir(parents=True, exist_ok=True)
    (run / "sources" / "observe-0002.xml").write_text(AA60_SITE_XML, encoding="utf-8")
    (run / "sources" / "observe-0002.png").write_bytes(_fake_png())
    request = _ask_request("ask-0001", "The site title row shows the My Site screen.")
    request["screens"] = {"sources/observe-0002.xml": {"screenshot": "sources/observe-0002.png", "screenshot_reason": None}}
    return request


def _selftest_signed_form() -> None:
    """FA32 (AC-FA9.2, S5): the signed form with the same parts: buttons A and C, the box, the picture and the items."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        request = _signed_fixture(run)
        screens = ask_screens(run, request)
        page = render_ask_html(request, screens, "tok")
        _expect('<img class="shot" src="data:image/png;base64,' in page and page.count('class="mark"') >= 1,
                "S5: the signed form shows the cited screenshot with markers")
        _expect(_buttons(page) == [(0, "accept", None, "A: accept the proposal"), (0, "stop", None, "C: wrong screen, stop the run")]
                and page.count("<textarea") == 1 and 'type="radio"' not in page and "<legend>Your answer</legend>" in page,
                f"AC-FA9.2: buttons A and C, and the box, got {_buttons(page)!r}")
        items = request_items(request, screens)["sources/observe-0002.xml"]
        listed = page.split('<ul class="items">')[1].split("</ul>")[0]
        proposed = [line for line in (_page_text("<li" + part) for part in listed.split("<li")[1:]) if "the agent's proposed item" in line]
        _expect(len(items) >= 1 and listed.count("<li") == len(items) and len(proposed) == 1 and "Blog Details Table" not in _page_text(page)
                and not re.search(r"<(input|button|select|textarea|a)\b", listed) and "site-title-button" not in _page_text(page),
                f"AC-FA9.2: the items of the cited screen, with the agent's proposed item marked and no accessibility name, "
                f"got {proposed!r}")
        _expect(_headings(page) <= set(HEADINGS) and "A question about this step" in _headings(page),
                f"AC-FA6.4: headings are fixed strings, got {sorted(_headings(page) - set(HEADINGS))!r}")
        for sub, want in (({"choice": "A"}, {"kind": "direct", "choice": "A"}), ({"choice": "C"}, {"kind": "direct", "choice": "C"}),
                          ({"answers": [{"position": 0, "answer": "accept"}]}, {"kind": "direct", "choice": "A"}),
                          ({"answers": [{"position": 0, "answer": "stop"}]}, {"kind": "direct", "choice": "C"}),
                          ({"text": "it is the site title"}, {"kind": "text", "text": "it is the site title"})):
            _expect(submit_reason(request, sub) == (None, None, want), f"AC-FA9.2: {sub!r} is accepted as {want!r}, got {submit_reason(request, sub)!r}")
        for value in _WRONG_TYPES:
            for sub in ({"choice": value}, {"answers": [{"position": 0, "answer": value}]}, {"answers": [{"position": value, "answer": "accept"}]}):
                reason, why, stored = submit_reason(request, sub)
                _expect(isinstance(reason, str) and isinstance(why, str) and stored is None,
                        f"AC-AS6.6(d): on the signed form {sub!r} is refused, got {reason!r} {stored!r}")
        for sub in ({"choice": "B", "picked_row": "site-title-button"}, {"choice": "D", "free_text": "not sure"},
                    {"answers": [{"position": 0, "answer": "pick", "row": "c3"}]}):
            reason, why, stored = submit_reason(request, sub)
            _expect(reason in ("choice", "answer") and why and stored is None,
                    f"AC-FA9.2: a submit that names B or D directly is refused, got {reason!r} for {sub!r}")
        confirm = dict(request, kind="confirm", turn=2, summary="You accept the proposal.", choice="A",
                       answers=[{"position": 0, "answer": "accept", "row": None}],
                       exchange=[{"turn": 1, "text": "yes that is it", "by": "agent", "asked": False, "line": "You accept the proposal."}])
        shown = render_ask_html(confirm, screens, "tok")
        _expect("1. “My Site”: Accept the agent's proposal" in _page_text(shown.split('<ul class="would">')[1].split("</ul>")[0])
                and "Yes, do this" in shown and shown.count("<textarea") == 1 and _headings(shown) <= set(HEADINGS),
                "AC-FA9.2: the signed form's confirm form is drawn with the same parts")


# A small DOM for the ask form's script: N decisions with one direct button each, the box, "Send" and,
# when asked for, "Yes, do this". Its server takes a submit as `submit_reason` does a mix or an empty one;
# `_selftest_form_script` then holds every verdict against `submit_reason` itself.
_FORM_SCRIPT_DRIVER = r"""
const fs = require('fs');
const spec = JSON.parse(process.argv[2]);
const sent = [];
function el(props) {
  const heard = {};
  return Object.assign({ dataset: {}, attrs: {}, addEventListener(type, fn) { heard[type] = fn; },
    fire(type) { return heard[type] && heard[type]({ preventDefault() {} }); },
    setAttribute(key, value) { this.attrs[key] = value; }, getAttribute(key) { return this.attrs[key]; },
    classList: { add() {}, remove() {} } }, props);
}
const box = el({ value: '' }), token = el({ value: 'tok' });
const buttons = [];
for (let d = 0; d < spec.n; d++) { buttons.push(el({ dataset: { d: String(d), answer: 'stop' } })); }
const form = el({ dataset: { n: String(spec.n) },
  querySelector(sel) { return sel.includes('text') ? box : token; },
  querySelectorAll(sel) { const m = sel.match(/data-d="(\d+)"/); return m ? buttons.filter((b) => b.dataset.d === m[1]) : buttons; } });
const parts = { f: form, out: el({ textContent: '' }), after: el({ textContent: '' }), answer: el({ innerHTML: '' }),
  yes: spec.yes ? el({}) : null };
global.document = { getElementById(id) { return parts[id]; }, querySelectorAll() { return []; } };
global.fetch = async (url, opt) => {
  const body = JSON.parse(opt.body);
  const kinds = [body.text.trim() !== '', body.answers.length > 0, body.confirm === true].filter(Boolean).length;
  const ok = kinds === 1;
  sent.push({ body, ok });
  return { ok, status: ok ? 200 : 400, json: async () => (ok ? { page: 'saved' } : { error: 'refused', why: 'refused' }) };
};
eval(fs.readFileSync(process.argv[3], 'utf8'));
const tick = () => new Promise((done) => setTimeout(done, 5));
(async () => {
  const seen = [];
  for (const [what, arg] of spec.steps) {
    if (what === 'type') { box.value = arg; }
    if (what === 'press') { await buttons[arg].fire('click'); }
    if (what === 'send') { await form.fire('submit'); }
    if (what === 'yes') { await parts.yes.fire('click'); }
    await tick();
    seen.push({ pressed: buttons.map((b) => b.attrs['aria-pressed'] === 'true'), sent: sent.length,
      saved: parts.answer.innerHTML === 'saved' });
  }
  console.log(JSON.stringify({ sent, seen }));
})();
"""


def _run_form_script(node: str, folder: Path, n: int, steps: list, yes: bool = False) -> dict:
    done = subprocess.run([node, str(folder / "driver.js"), json.dumps({"n": n, "yes": yes, "steps": steps}), str(folder / "ask.js")],
                          capture_output=True, text=True, timeout=60)
    _expect(done.returncode == 0, f"the form's script runs under node, got {done.returncode}: {done.stderr[-600:]}")
    got = json.loads(done.stdout)
    for entry in got["sent"]:
        reason = submit_reason({}, entry["body"])[0]
        _expect(entry["ok"] == (reason not in ("mixed", "empty")),
                f"the stub's server and submit_reason agree on a mix and on an empty submit, got {entry!r} and {reason!r}")
    return got


def _selftest_form_script() -> bool:
    """FA65 (AC-FA2.2, AC-FA2.3(b)): the ask form's own script, run under Node where Node is installed. A
    pressed button can be un-pressed, and after a refused mix the box can be sent alone. Returns False, and
    checks nothing, where no `node` is on PATH: the helper needs no Node, so it is no dependency."""
    import shutil

    node = shutil.which("node")
    if node is None:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "driver.js").write_text(_FORM_SCRIPT_DRIVER, encoding="utf-8")
        (folder / "ask.js").write_text(_ASK_JS.replace("<script>", "").replace("</script>", ""), encoding="utf-8")

        def run(n: int, steps: list, yes: bool = False) -> dict:
            return _run_form_script(node, folder, n, steps, yes)

        one = run(1, [["type", "the lower one"], ["press", 0], ["send"]])
        _expect([entry["ok"] for entry in one["sent"]] == [False, True] and one["sent"][1]["body"]["answers"] == []
                and one["sent"][1]["body"]["text"] == "the lower one" and one["seen"][1]["pressed"] == [False] and one["seen"][2]["saved"],
                f"FA65 red first: after a text and a button are refused as a mix, Send sends the text alone, got {one!r}")
        plain = run(1, [["press", 0]])
        _expect([entry["ok"] for entry in plain["sent"]] == [True] and plain["sent"][0]["body"]["answers"] == [{"position": 0, "answer": "stop"}],
                f"AC-FA2.3: with one decision a button alone is sent at once, got {plain!r}")
        two = run(2, [["press", 0], ["type", "for the second one, the lower item"], ["send"], ["press", 0], ["send"]])
        _expect([entry["ok"] for entry in two["sent"]] == [False, True] and len(two["sent"][0]["body"]["answers"]) == 1
                and two["sent"][1]["body"]["answers"] == [] and [seen["pressed"] for seen in two["seen"]][2:4] == [[True, False], [False, False]],
                f"AC-FA2.3(b): a button for one decision and words for the rest is still a mix, and un-pressing the "
                f"button lets the text go, got {two!r}")
        both = run(2, [["press", 0], ["press", 0], ["press", 0], ["press", 1], ["send"]])
        _expect([seen["pressed"] for seen in both["seen"]][:4] == [[True, False], [False, False], [True, False], [True, True]]
                and [entry["ok"] for entry in both["sent"]] == [True] and len(both["sent"][0]["body"]["answers"]) == 2,
                f"AC-FA2.3: a button pressed, un-pressed and pressed again still gives a direct answer for every decision, got {both!r}")
        yes = run(1, [["type", "no, the other one"], ["yes"], ["send"]], yes=True)
        _expect([entry["ok"] for entry in yes["sent"]] == [False, True] and yes["sent"][1]["body"] == {"text": "no, the other one",
                                                                                                    "answers": [], "token": "tok"},
                f'AC-FA3.4: after "Yes, do this" with text in the box is refused, Send sends the text alone, got {yes!r}')
        held = run(2, [["press", 0], ["yes"], ["press", 0], ["yes"]], yes=True)
        _expect([entry["ok"] for entry in held["sent"]] == [False, True] and held["sent"][1]["body"].get("confirm") is True
                and held["sent"][1]["body"]["answers"] == [],
                f'AC-FA3.4: "Yes, do this" with a pressed button is a mix, and un-pressing lets the yes go, got {held!r}')
    return True


def _selftest() -> bool:
    from author_stamp import AA60_SITE_XML

    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "run"
        (run / "sources").mkdir(parents=True)
        (run / "asks").mkdir()
        (run / "sources" / "observe-0002.xml").write_text(AA60_SITE_XML, encoding="utf-8")
        _selftest_ask_form(run)
        _selftest_detached(run)
        _selftest_review(run)
    _selftest_turns()
    _selftest_review_assist()
    _selftest_review_locks()
    _selftest_lock_choices()
    _selftest_decision_form()
    _selftest_decision_answers()
    _selftest_device_form()
    _selftest_first_form()
    _selftest_submits()
    _selftest_confirm_form()
    _selftest_ask_back_form()
    _selftest_signed_form()
    return _selftest_form_script()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("serve", "start"):
        form = sub.add_parser(name)
        form.add_argument("--run-dir", required=True)
        form.add_argument("--form", required=True, choices=("ask", "review"))
        form.add_argument("--ask-id", default=None)
        form.add_argument("--turn", default="1", help="for an ask: which form of its exchange (AC-FA5.5)")
        if name == "serve":
            form.add_argument("--port", default="0")
    sub.add_parser("selftest")
    args = parser.parse_args(argv)
    if args.cmd == "selftest":
        script = "form script under node" if _selftest() else "form script NOT RUN: no node on PATH"
        print("selftest: PASS (author_forms token, exclusive answer, escape, whole text, review view, approved assist, "
              f"detached serve, turns, free-text box, direct answers, confirm form, ask-back form, signed form, {script})")
        return 0
    if args.cmd == "serve":
        return cmd_serve(args)
    return cmd_start(args)


if __name__ == "__main__":
    raise SystemExit(main())
