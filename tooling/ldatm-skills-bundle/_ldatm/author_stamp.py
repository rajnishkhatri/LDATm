#!/usr/bin/env python3
"""Deterministic author-plan stamp.

Owns the merge of author-plan.json with author-steps.jsonl, the flat-script
template, lint, and pin-login. It does not boot a session, choose which row
the prose means, or copy a prior script.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import ast
import contextlib
import hashlib
import inspect
import io
import json
import re
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from ladder_index import (
    STUDIO_FIXTURE_XML,
    candidate_table,
    document_screen_box,
    id_and_text_counts,
    is_visible,
    parse_bounds,
    structural_locator,
)
from replay_runtime import ASSIST_KINDS, MAX_ASSISTS, approved_assist_steps
from schema_check import _looks_secret

RUNG_RANK = {"id": 4, "text": 3, "structural": 2, "offset+under-tap": 1, "vision_crop": 0}
TABLE_RUNGS = ("id", "text", "structural", "offset+under-tap")
DISAGREE_KEYS = (
    "arrival_query",
    "completion_claim",
    "finished_query",
    "in_progress_query",
    "expected_count",
    "end_state_block_query",
    "write_claim",
    "server_check",
)
SEMANTIC_KEYS = (
    "step_index",
    "prose",
    "candidate_id",
    "authored_rung",
    "precondition_query",
    "text",
    "text_env",
)
# AC-IB1.5: a plan step may lengthen its arrival wait to at most 120 s. 15 s is the default (spec §4).
DEADLINE_RANGE_S = (15, 120)
DEFAULT_DEADLINE_S = 15
KEYBOARD_TAGS = ("XCUIElementTypeKey", "XCUIElementTypeKeyboard")
# CQ-IB8: the named-target floor. A run of capitalised words directly before one of these nouns is a target.
UI_NOUNS = ("screen", "page", "tab", "button", "field", "menu", "sheet", "dialog", "alert", "row", "link")
_CAPITALISED = r"[A-Z][\w\u2019'&-]*"
_NAMED_RUN = re.compile(
    r"(?<![\w\u2019'])(" + _CAPITALISED + r"(?: " + _CAPITALISED + r")*) (?:" + "|".join(UI_NOUNS) + r")\b"
)
_QUOTED = re.compile(
    r'"([^"\n]+)"'
    r"|\u201c([^\u201d\n]+)\u201d"
    r"|(?<![\w\u2019'])'([^'\n]+)'(?![\w])"
)
_PROSE_ITEM = re.compile(r"^ {0,3}(\d+)[.)]\s+(.*?)\s*$")
_PROSE_EXPECTED = re.compile(r"^\s*(?:#{1,6}\s*)?\**\s*Expected\b[^:\n]*?:?\**\s*$|^\s*\**Expected\b[^:\n]*:\**\s*(.+)$", re.IGNORECASE)
_PROSE_HEADING = re.compile(r"^\s*#{1,6}\s")
_PROSE_BULLET = re.compile(r"^\s*[-*+]\s+")
PROSE_TARGET_SIDES = ("own", "after")
# AC-IB2.1 C3: the nodes an unplanned interruption shows as.
ALERT_TAGS = ("XCUIElementTypeAlert", "XCUIElementTypeSheet")
# Routing fields the IR carries so finalize routes on what was stamped and sealed, never on a plan edited since.
ROUTE_KEYS = ("prose_ref", "prose_targets", "helper_kind", "low_confidence")
# AC-IB9.2: an assist never taps a destructive or data-changing label and never fires on error text.
_DESTRUCTIVE_LABEL = re.compile(
    r"\b(?:delete|remove|erase|discard|clear|reset|publish|post|submit|send|purchase|buy|pay|order|checkout"
    r"|subscribe|unsubscribe|upgrade|update|install|download|save|confirm|transfer|sign ?out|log ?out)\b",
    re.IGNORECASE,
)
_ERROR_TEXT = re.compile(
    r"\b(?:error|errors|fail|fails|failed|failure|wrong|unable|cannot|can[\'\u2019]t|couldn[\'\u2019]t|could not"
    r"|invalid|denied|unavailable|problem|try again|occured|occurred)\b",
    re.IGNORECASE,
)
# AC-IB9.2: an assist's tap target is exact: an accessibility id or a text label, never a position.
ASSIST_RUNGS = ("id", "text")


def _emit(payload: dict) -> None:
    print(json.dumps(payload, sort_keys=True))


def _refuse(reason: str, **detail) -> int:
    _emit({"reason": reason, "result": "refused", **detail})
    return 2


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _has_secret(value) -> bool:
    return any(_looks_secret(item) for item in _strings(value))


def _is_type(gesture) -> bool:
    if gesture == "type":
        return True
    return isinstance(gesture, (list, tuple)) and len(gesture) == 1 and gesture[0] == "type"


def _nonempty_text(step: dict, key: str) -> bool:
    value = step.get(key)
    return isinstance(value, str) and value != ""


def _load_json_object(path: Path, reason: str) -> tuple[dict | None, str | None]:
    if not path.is_file():
        return None, None
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, reason
    if not isinstance(loaded, dict):
        return None, reason
    return loaded, None


def canonical_bytes(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def _missing(obj: dict, key: str) -> bool:
    return key not in obj or obj.get(key) is None


def _merged_value(step: dict, act: dict, key: str):
    step_set = not _missing(step, key)
    act_set = not _missing(act, key)
    if step_set and act_set and step.get(key) != act.get(key):
        return None, "disagree"
    if step_set:
        return step.get(key), None
    if act_set:
        return act.get(key), None
    return None, None


def _act_observe(rows: list, act: dict) -> dict | None:
    """The last observe line before this act, whatever its step index."""
    try:
        end = next(index for index, row in enumerate(rows) if row is act)
    except StopIteration:
        end = len(rows)
    found = None
    for row in rows[:end]:
        if isinstance(row, dict) and row.get("phase") == "observe":
            found = row
    return found


def _latest_observe(rows: list, step_index) -> dict | None:
    found = None
    for row in rows:
        if isinstance(row, dict) and row.get("phase") == "observe" and row.get("step_index") == step_index:
            found = row
    return found


def _page_xml(run_dir: Path, observe: dict | None) -> tuple[str | None, str | None]:
    if not isinstance(observe, dict):
        return None, "page_source"
    rel = observe.get("page_source_path")
    if not isinstance(rel, str) or rel == "" or Path(rel).is_absolute():
        return None, "page_source"
    path = (run_dir / rel).resolve()
    root = run_dir.resolve()
    if path != root and root not in path.parents:
        return None, "page_source"
    if not path.is_file():
        return None, "page_source"
    try:
        return path.read_text(encoding="utf-8"), None
    except (OSError, UnicodeDecodeError):
        return None, "page_source"


def _visible_elements(xml: str):
    root = ET.fromstring(xml)
    parent_map = {child: parent for parent in root.iter() for child in parent}
    id_counts, _text_counts = id_and_text_counts(root)
    screen = document_screen_box(root)
    screen_area = max(1.0, screen[2] * screen[3])
    elements = []
    for elem in root.iter():
        box = parse_bounds(elem)
        if box is None or box[2] <= 0 or box[3] <= 0 or not is_visible(elem):
            continue
        elements.append((elem, box))
    return parent_map, id_counts, screen_area, elements


def _row_for_query(rows: list[dict], query):
    if not isinstance(query, str) or query == "":
        return None
    for row in rows:
        if query in (row.get("candidate_id"), row.get("node_id"), row.get("text")):
            return row
    return None


def _derive_selector(xml: str, candidate_id, rung: str, act: dict) -> tuple[dict | None, str | None]:
    try:
        table = candidate_table(xml)
        parent_map, id_counts, screen_area, elements = _visible_elements(xml)
    except ET.ParseError:
        return None, "page_source"
    rows = table["candidates"]
    if len(rows) != len(elements):
        return None, "page_source"
    row = next((item for item in rows if item.get("candidate_id") == candidate_id), None)
    if row is None:
        return None, "candidate"
    if rung == "vision_crop":
        if any(row.get("rungs", {}).get(name) == "unique" for name in TABLE_RUNGS):
            return None, "vision"
        path = act.get("vision_crop")
        if not isinstance(path, str) or path == "":
            return None, "vision_crop"
        return {"kind": "vision_crop", "path": path}, None
    if rung not in RUNG_RANK or row.get("rungs", {}).get(rung) != "unique":
        return None, "not_unique"
    strongest = row.get("strongest_unique")
    if strongest in RUNG_RANK and RUNG_RANK[strongest] > RUNG_RANK[rung]:
        return None, "weaker"
    if rung == "id":
        node = row.get("node_id")
        if not isinstance(node, str) or node == "":
            return None, "selector"
        return {"kind": "id", "node_id": node}, None
    if rung == "text":
        label = row.get("text")
        if not isinstance(label, str) or label == "":
            return None, "selector"
        return {"kind": "text", "text": label}, None
    if rung == "offset+under-tap":
        bounds = row.get("bounds")
        if not isinstance(bounds, dict):
            return None, "selector"
        return {"kind": "offset+under-tap", "bounds": bounds}, None
    if rung == "structural":
        index = rows.index(row)
        elem, box = elements[index]
        locator = structural_locator(elem, parent_map, id_counts, screen_area=screen_area, box=box)
        if not isinstance(locator, dict):
            return None, "selector"
        return {
            "kind": "structural",
            "parent_id": locator.get("parent_id"),
            "parent_type": locator.get("parent_type"),
            "child_type": locator.get("child_type"),
            "index": locator.get("index"),
        }, None
    return None, "rung"


def _observes_after_act(rows: list, act: dict) -> list[dict]:
    """Observe rows after `act` (a committed act row of `rows`) and before the next committed act.

    The last of them is the step's after-tap observe (AC-SA1.3, AC-OA6.1 as amended 2026-12-08, CQ-AA16).
    """
    position = next(index for index, row in enumerate(rows) if row is act)
    found = []
    for row in rows[position + 1:]:
        if not isinstance(row, dict):
            continue
        if row.get("phase") == "act" and row.get("committed") is True:
            break
        if row.get("phase") == "observe":
            found.append(row)
    return found


def keyboard_candidate_ids(xml: str) -> set[str]:
    """Candidate ids of keyboard rows: an XCUIElementTypeKey, or any row inside an XCUIElementTypeKeyboard.

    The ids line up with ``candidate_table``: both count the same visible, positive-bounds nodes in order.
    """
    parent_map, _ids, _area, elements = _visible_elements(xml)
    found = set()
    for index, (elem, _box) in enumerate(elements):
        node = elem
        while node is not None:
            if node.tag.rsplit("}", 1)[-1] in KEYBOARD_TAGS:
                found.add(f"c{index}")
                break
            node = parent_map.get(node)
    return found


def matching_rows(rows: list[dict], query) -> list[dict]:
    """Every row a query names, by candidate id, accessibility id, or label."""
    if not isinstance(query, str) or query == "":
        return []
    return [row for row in rows if query in (row.get("candidate_id"), row.get("node_id"), row.get("text"))]


def arrival_reason(own_rows: list[dict], after_xml: str | None, query) -> str | None:
    """AC-IB1.2: the anchor is exactly one visible row on the after-tap observe, not a keyboard key, and no
    row on the step's own observe. Returns ``arrival_query`` when it is not; a person cannot waive this."""
    if not isinstance(after_xml, str):
        return "arrival_query"
    try:
        after_rows = candidate_table(after_xml)["candidates"]
        keys = keyboard_candidate_ids(after_xml)
    except ET.ParseError:
        return "page_source"
    named = matching_rows(after_rows, query)
    if len(named) != 1 or named[0].get("candidate_id") in keys:
        return "arrival_query"
    if matching_rows(own_rows, query):
        return "arrival_query"
    return None



def _norm(text) -> str:
    """Casefolded, with whitespace runs collapsed to one space (AC-IB2.1 C2)."""
    return " ".join(text.casefold().split()) if isinstance(text, str) else ""


def named_targets(prose_step: str) -> list[str]:
    """CQ-IB8: every quoted phrase ("…", '…', “…”), and every run of capitalised words directly before a
    UI noun, in the order they appear, each once."""
    if not isinstance(prose_step, str):
        return []
    found = []
    for match in _QUOTED.finditer(prose_step):
        phrase = next(group for group in match.groups() if group is not None)
        found.append((match.start(), phrase.strip()))
    for match in _NAMED_RUN.finditer(prose_step):
        found.append((match.start(1), match.group(1)))
    targets = []
    for _start, phrase in sorted(found):
        if phrase and phrase not in targets:
            targets.append(phrase)
    return targets


def prose_steps(text: str) -> dict[str, str]:
    """The prose file's steps: each ordered-list item numbered from 1 by position, and an Expected block as
    ``E``. An indented line continues the item above it. A file with no ordered list has no numbered steps."""
    steps: dict[str, list[str]] = {}
    current = None
    expected = False
    for line in text.splitlines():
        head = _PROSE_EXPECTED.match(line)
        if head:
            expected, current = True, "E"
            steps["E"] = [head.group(1).strip()] if head.group(1) else []
            continue
        if expected:
            if _PROSE_HEADING.match(line):
                expected, current = False, None
            elif line.strip():
                steps["E"].append(_PROSE_BULLET.sub("", line).strip())
            continue
        item = _PROSE_ITEM.match(line)
        if item:
            current = str(sum(1 for key in steps if key != "E") + 1)
            steps[current] = [item.group(2)]
        elif not line.strip():
            continue
        elif current is not None and line[:1].isspace():
            steps[current].append(line.strip())
        else:
            current = None
    ordered = {key: "\n".join(part for part in parts if part) for key, parts in steps.items() if key != "E"}
    if "E" in steps:
        ordered["E"] = "\n".join(part for part in steps["E"] if part)
    return ordered


def page_rows(xml: str) -> list[dict]:
    """Visible rows of a page source with the attributes C2 compares: name, label and value. The candidate
    ids line up with ``candidate_table``."""
    _parents, _ids, _area, elements = _visible_elements(xml)
    return [
        {
            "candidate_id": f"c{index}",
            "type": elem.tag.rsplit("}", 1)[-1],
            "name": elem.attrib.get("name"),
            "label": elem.attrib.get("label"),
            "value": elem.attrib.get("value"),
        }
        for index, (elem, _box) in enumerate(elements)
    ]


def alert_nodes(xml: str) -> list[dict]:
    """AC-IB2.1 C3: each visible alert or sheet with its type, name, label, the candidate ids inside it and
    how many visible buttons it holds. The ids line up with ``candidate_table``."""
    parent_map, _ids, _area, elements = _visible_elements(xml)
    found = []
    for elem, _box in elements:
        tag = elem.tag.rsplit("}", 1)[-1]
        if tag not in ALERT_TAGS:
            continue
        inside = []
        buttons = 0
        for index, (child, _child_box) in enumerate(elements):
            node = parent_map.get(child)
            while node is not None and node is not elem:
                node = parent_map.get(node)
            if node is elem:
                inside.append(f"c{index}")
                buttons += child.tag.rsplit("}", 1)[-1] == "XCUIElementTypeButton"
        found.append({"type": tag, "name": elem.attrib.get("name"), "label": elem.attrib.get("label"),
                      "candidate_ids": inside, "buttons": buttons})
    return found


_DONT_OPEN = re.compile(r"(?i)(?:^|[,;]|[.!?]\s+)(do not|don['\u2019]t|never)\b")
_KIND_NAMES = {
    "Button": "button",
    "StaticText": "text",
    "TextField": "text field",
    "SecureTextField": "text field",
    "TextView": "text",
    "SearchField": "text field",
    "Key": "keyboard key",
    "Table": "list",
    "Cell": "list",
    "Switch": "switch",
    "Image": "image",
}
_ARRIVAL_NOUNS = ("screen", "page")


def _dont_spans(text: str) -> list[tuple[int, int]]:
    """Don't-tap clauses. A mark inside quotes does not end one. `_QUOTED` says what is quoted, here and for
    the named targets, so an apostrophe inside a word (user's, don't) or at its start ('til) opens no quote."""
    spans = []
    for match in _DONT_OPEN.finditer(text):
        end = len(text)
        index = match.end(1)
        while index < len(text):
            quoted = _QUOTED.match(text, index)
            if quoted is not None:
                index = quoted.end()
                continue
            if text[index] in ".;:!?":
                end = index
                break
            index += 1
        spans.append((match.start(1), end))
    return spans


def _in_span(pos: int, spans: list[tuple[int, int]]) -> bool:
    return any(start <= pos < end for start, end in spans)


def _step_targets(text: str, prose_ref: str) -> list[dict]:
    """Named targets of one prose step, with role and don't-tap marks. Repeats are one target."""
    spans = _dont_spans(text)
    found = []
    for match in _QUOTED.finditer(text):
        phrase = next(group for group in match.groups() if group is not None).strip()
        if phrase:
            found.append((match.start(), phrase, "own"))
    for match in _NAMED_RUN.finditer(text):
        noun = match.group(0).rsplit(" ", 1)[-1].casefold()
        role = "arrival" if noun in _ARRIVAL_NOUNS else "own"
        found.append((match.start(1), match.group(1), role))
    by_word: dict[str, dict] = {}
    order = []
    for pos, phrase, role in found:
        # One word is one normalised phrase (AC-IB2.1 C2): "Save" and "save" are the same target, and the
        # first spelling the step writes names it.
        key = _norm(phrase)
        if key not in by_word:
            by_word[key] = {"word": phrase, "roles": [], "inside": [], "outside": []}
            order.append(key)
        item = by_word[key]
        item["roles"].append(role)
        (item["inside"] if _in_span(pos, spans) else item["outside"]).append(pos)
    targets = []
    for key in order:
        item = by_word[key]
        inside, outside = bool(item["inside"]), bool(item["outside"])
        role = "arrival" if prose_ref == "E" or "arrival" in item["roles"] else "own"
        targets.append({
            "word": item["word"],
            "normalised": key,
            "role": role,
            "dont_tap": inside and not outside,
            "conflicting": inside and outside,
        })
    return targets


def word_table(prose_text: str) -> list[dict]:
    """One row per prose step and one for the Expected block. Code derives it; nothing else edits it."""
    if not isinstance(prose_text, str):
        raise TypeError("word_table prose must be the test text")
    steps = prose_steps(prose_text)
    rows = []
    position = 0
    for prose_ref, text in steps.items():
        targets = []
        for target in _step_targets(text, prose_ref):
            target["position"] = position
            position += 1
            targets.append(target)
        rows.append({"prose_ref": prose_ref, "text": text, "targets": targets})
    return rows


def _row_kind(row: dict, keyboard_ids: set[str]) -> str:
    if row.get("candidate_id") in keyboard_ids:
        return "keyboard key"
    tag = str(row.get("type") or "")
    if tag.startswith("XCUIElementType"):
        tag = tag[len("XCUIElementType"):]
    return _KIND_NAMES.get(tag, tag.casefold() or "row")


def word_view(table_row: dict, xml: str) -> list[dict]:
    """Each named target on one observe: candidates with kind and tappable, and the avoided rows."""
    if not isinstance(table_row, dict):
        raise TypeError("word_view row must be a word-table row")
    rows = page_rows(xml)
    rung = {item["candidate_id"]: item.get("strongest_unique") for item in candidate_table(xml)["candidates"]}
    keyboard_ids = keyboard_candidate_ids(xml)
    view = []
    for target in table_row.get("targets") or []:
        matched = rows_matching(target["word"], rows)
        if target.get("dont_tap"):
            candidates = []
            avoided = [row["candidate_id"] for row in matched]
        else:
            candidates = [
                {
                    "candidate_id": row["candidate_id"],
                    "kind": _row_kind(row, keyboard_ids),
                    "tappable": rung.get(row["candidate_id"]) is not None,
                }
                for row in matched
            ]
            avoided = []
        view.append({
            "word": target["word"],
            "normalised": target["normalised"],
            "role": target["role"],
            "dont_tap": bool(target.get("dont_tap")),
            "conflicting": bool(target.get("conflicting")),
            "candidates": candidates,
            "avoided": avoided,
        })
    return view


def rows_matching(phrase, rows: list[dict]) -> list[dict]:
    """AC-IB2.1 C2: rows whose label, name or value equals the phrase, casefolded with whitespace collapsed."""
    wanted = _norm(phrase)
    if wanted == "":
        return []
    return [row for row in rows if wanted in {_norm(row.get(key)) for key in ("label", "name", "value")}]


def _prose_of(run_dir: Path) -> dict[str, str] | None:
    """The numbered prose steps of the intake's test file, or None when it can't be read."""
    intake, reason = _load_json_object(run_dir / "intake.json", "intake")
    source = intake.get("test_source") if isinstance(intake, dict) else None
    path = source.get("path") if isinstance(source, dict) else None
    if reason or not isinstance(path, str) or not Path(path).is_absolute():
        return None
    try:
        return prose_steps(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return None


# AA60 attempt 3 (2026-12-09): stamp refused one plan three times with the bare reason, so the model could not
# tell which phrases to add, and stopped. A refusal now names the plan step and the phrases. They come from the
# plan and the prose, both already in the model's context, and each list is bounded.
TARGET_DETAIL_ITEMS = 10
TARGET_DETAIL_CHARS = 120


def _phrase_list(phrases: list[str]) -> list[str]:
    return [phrase[:TARGET_DETAIL_CHARS] for phrase in phrases[:TARGET_DETAIL_ITEMS]]


def _targets_refusal(run_dir: Path, plan_steps: list[dict]) -> dict | None:
    """AC-IB2.2: each floor target of a step's prose is in its prose_targets, and each phrase there is a
    verbatim substring of a prose step the step names. A refusal names the plan step (`step_index`). For a
    phrase problem it lists the floor targets the step dropped (`missing`) and its phrases that are not in
    the prose (`not_verbatim`); otherwise `problem` says what is wrong."""
    prose = None
    for step in plan_steps:
        index = step.get("step_index")
        where = {"step_index": index if isinstance(index, int) and not isinstance(index, bool) else None}
        refs = step.get("prose_ref")
        targets = step.get("prose_targets")
        if refs is None and targets is None:
            continue
        targets = [] if targets is None else targets
        if not isinstance(refs, list) or not isinstance(targets, list):
            return dict(where, problem="shape")
        if any(
            not isinstance(target, dict) or not isinstance(target.get("phrase"), str) or target["phrase"] == ""
            or target.get("on") not in PROSE_TARGET_SIDES
            for target in targets
        ):
            return dict(where, problem="shape")
        if not refs:
            if targets:
                return dict(where, problem="targets_without_prose_ref")
            continue
        if prose is None:
            prose = _prose_of(run_dir)
            if prose is None:
                return dict(where, problem="prose_unreadable")
        texts = []
        for ref in refs:
            if isinstance(ref, bool) or str(ref) not in prose:
                return dict(where, problem="prose_ref")
            texts.append(prose[str(ref)])
        phrases = [target["phrase"] for target in targets]
        not_verbatim = [phrase for phrase in phrases if not any(phrase in text for text in texts)]
        declared = {_norm(phrase) for phrase in phrases}
        missing, seen = [], set()
        for text in texts:
            for target in named_targets(text):
                if _norm(target) not in declared and _norm(target) not in seen:
                    seen.add(_norm(target))
                    missing.append(target)
        if missing or not_verbatim:
            return dict(where, missing=_phrase_list(missing), not_verbatim=_phrase_list(not_verbatim))
    return None


def _prose_key(ref):
    """A prose step as a plan step or a decision names it: a number, or E."""
    if isinstance(ref, str) and ref.isdigit():
        return int(ref)
    return ref


def _decision_rows(ask: dict, answer: dict, refs, standing: set) -> tuple[list, list]:
    """What a decision-form answer bound for these prose steps: the phrases and their rows, in decision order.

    AC-IB3.2 as amended: an answered decision for that prose step whose answer is a row. The helper writes
    the row as a row identity (a list); a typed answer it matched to one row is a pick. A decision for
    another prose step, a note, go_on and stop bind nothing here, nor does a pick whose lock no longer
    stands: `standing` holds each standing person lock (_person_picks)."""
    wanted = {_prose_key(ref) for ref in refs if not isinstance(ref, bool)} if isinstance(refs, list) else set()
    decisions = ask.get("decisions") if isinstance(ask.get("decisions"), list) else []
    phrases, bound = [], []
    for item in answer.get("answers") or []:
        at = item.get("position") if isinstance(item, dict) else None
        if type(at) is not int or not 0 <= at < len(decisions) or not isinstance(decisions[at], dict):
            continue
        row = item.get("row")
        if item.get("answer") not in ("pick", "typed") or not isinstance(row, (str, list)) or not row:
            continue
        if _prose_key(decisions[at].get("prose_ref")) not in wanted:
            continue
        if _pick_key(decisions[at], row) not in standing:
            continue
        phrases.append(decisions[at].get("phrase"))
        bound.append(row)
    return phrases, bound


def _pick_key(decision: dict, row) -> tuple:
    """A picked row by its prose step, its word and its identity. An older ask names its word by the phrase."""
    word = decision.get("word") if "word" in decision else decision.get("phrase")
    return _prose_key(decision.get("prose_ref")), word, json.dumps(row)


def _person_picks(run_dir: Path, rows: list) -> set:
    """The standing locks a person's pick made, by _pick_key, from the one list of standing locks (AC-AS8.2)."""
    from author_walk import standing_locks

    return {_pick_key(lock, lock["row_identity"]) for lock in standing_locks(*_walk_fold(run_dir, rows))
            if lock["source"] == "person"}


def _bindings(run_dir: Path, rows: list, plan_steps: list[dict]) -> tuple[list | None, str | None]:
    """AC-IB3.2 as amended, AC-IB3.6: each binding_ref names an answered ask on the signed form whose choice
    was A or B, or an answered decision for one of the plan step's prose steps whose answer is a row. Returns
    one binding record per plan step (None where the step has no binding_ref)."""
    asks = {}
    answers = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("ask_id"), str):
            continue
        if row.get("phase") == "ask":
            asks.setdefault(row["ask_id"], row)
        elif row.get("phase") == "ask_answer":
            answers.setdefault(row["ask_id"], row)
    intake, _reason = _load_json_object(run_dir / "intake.json", "intake")
    target = intake.get("target") if isinstance(intake, dict) and isinstance(intake.get("target"), dict) else {}
    build = target.get("build") if isinstance(target.get("build"), dict) else {}
    tree = build.get("tree_sha256") if isinstance(build.get("tree_sha256"), str) else None
    records = []
    for step in plan_steps:
        ref = step.get("binding_ref")
        if ref is None:
            records.append(None)
            continue
        ask = asks.get(ref)
        answer = answers.get(ref)
        if ask is None or answer is None:
            return None, "binding_unconfirmed"
        if ask.get("form") == "decision":
            phrases, bound = _decision_rows(ask, answer, step.get("prose_ref"), _person_picks(run_dir, rows))
            if not bound:
                return None, "binding_unconfirmed"
            records.append({
                # One phrase when the step's decisions are one; the per-word records are the IR's locks.
                "phrase": phrases[0] if len(phrases) == 1 else phrases,
                "rows": bound,
                "ask_id": ref,
                "token_sha256": ask.get("token_sha256"),
                "answered_at": answer.get("answered_at"),
                "tree_sha256": tree,
                "source": "ask",
            })
            continue
        picked = [
            item.get("row") for item in (answer.get("answers") or [])
            if isinstance(item, dict) and item.get("answer") in ("pick", "typed")
            and isinstance(item.get("row"), str) and item.get("row") != ""
        ]
        if answer.get("choice") not in ("A", "B") and not picked:
            return None, "binding_unconfirmed"
        if answer.get("choice") in ("A", "B"):
            bound = ask.get("rows") if answer["choice"] == "A" else [answer.get("picked_row")]
        else:
            bound = picked
        if not isinstance(bound, list) or not bound or any(not isinstance(row, str) or row == "" for row in bound):
            return None, "binding_unconfirmed"
        records.append({
            "phrase": ask.get("phrase"),
            "rows": bound,
            "ask_id": ref,
            "token_sha256": ask.get("token_sha256"),
            "answered_at": answer.get("answered_at"),
            "tree_sha256": tree,
            "source": "ask",
        })
    return records, None


def _walk_fold(run_dir: Path, rows: list) -> tuple[dict, list]:
    """author_walk.fold over the lines, with the start record's word table, as the helper builds it."""
    from author_walk import declared_expects, fold, walk_table

    start, _reason = _load_json_object(run_dir / "author-start.json", "start")
    listed = start.get("word_table") if isinstance(start, dict) and isinstance(start.get("word_table"), list) else []
    table, _target_at, _prose_text = walk_table(listed)
    lines = [row if isinstance(row, dict) else {} for row in rows]
    declared_expects(table, lines)
    return fold(lines, table, {}), lines


def _ir_locks(run_dir: Path, rows: list) -> list[dict]:
    """Standing locks from the log, with line numbers and no free text (AC-IB3.6 as amended).

    Which locks stand is author_walk.standing_locks over the fold, the list the helper's route and review
    read: a withdrawn lock is not written, and a later lock of the same word is. A trial, probe or shown
    lock holds its judging observe. A person's lock holds the ask id, the token's sha256, the answer time and,
    on the decision form, the decision's position in the ask (AC-AS8.1)."""
    from author_walk import standing_locks

    intake, _reason = _load_json_object(run_dir / "intake.json", "intake")
    target = intake.get("target") if isinstance(intake, dict) and isinstance(intake.get("target"), dict) else {}
    build = target.get("build") if isinstance(target, dict) else {}
    tree = build.get("tree_sha256") if isinstance(build, dict) and isinstance(build.get("tree_sha256"), str) else None
    state, lines = _walk_fold(run_dir, rows)
    records = []
    for lock in standing_locks(state, lines):
        index = lock["line"]
        if not isinstance(lock["word"], str) or lock["word"] == "" or type(index) is not int:
            continue
        row = lines[index - 1]
        entry = lock["record"] or {}
        source = lock["source"]
        if row.get("phase") == "ask_answer":
            evidence = {"ask_id": row.get("ask_id"), "token_sha256": row.get("token_sha256"),
                        "answered_at": row.get("answered_at"), "answer_line": index}
            ask = next((item for item in lines if item.get("phase") == "ask" and item.get("ask_id") == row.get("ask_id")), {})
            if ask.get("form") == "decision":
                evidence["decision"] = next(
                    (item["position"] for item in row.get("answers") or []
                     if isinstance(item, dict) and item.get("answer") in ("pick", "typed")
                     and _pick_key(ask["decisions"][item["position"]], item.get("row"))
                     == _pick_key(lock, lock["row_identity"])), None)
            locked_at = row.get("answered_at")
        elif source == "shown":
            evidence = {"observe_line": index}
            locked_at = row.get("started_at")
        elif source == "probe":
            evidence = {
                "probe_line": entry.get("act_line"),
                "observe_line": index,
                "probed_row": entry.get("row_identity"),
                "found_rows": entry.get("found_rows") if isinstance(entry.get("found_rows"), list) else [],
            }
            locked_at = row.get("started_at")
        else:
            evidence = {"act_line": entry.get("act_line"), "observe_line": index}
            locked_at = row.get("started_at")
        records.append({
            "prose_ref": lock["prose_ref"],
            "word": lock["word"],
            "row_identity": entry["row_identity"] if "row_identity" in entry else lock["row_identity"],
            "source": source,
            "evidence": evidence,
            "confidence": entry.get("confidence"),
            "locked_at": locked_at,
            "tree_sha256": tree,
        })

    def sort_key(item: dict):
        ref = item.get("prose_ref")
        if ref == "E":
            rank = (1, 0)
        elif isinstance(ref, int) and not isinstance(ref, bool):
            rank = (0, ref)
        else:
            rank = (2, str(ref))
        return rank, str(item.get("word"))

    records.sort(key=sort_key)
    return records


def _after_tap_source(run_dir: Path, rows: list, act: dict) -> tuple[str | None, str | None]:
    """The page source of the step's after-tap observe, or (None, None) when there is no such observe."""
    later = _observes_after_act(rows, act)
    if not later:
        return None, None
    return _page_xml(run_dir, later[-1])


def _deadline(step: dict, act: dict) -> tuple[object, str | None]:
    """AC-IB1.5: a plan step's deadline_s is a number from 15 to 120; otherwise the act's settle deadline."""
    if _missing(step, "deadline_s"):
        return act.get("deadline_s"), None
    value = step.get("deadline_s")
    low, high = DEADLINE_RANGE_S
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not (low <= value <= high):
        return None, "deadline_s"
    return value, None


def _completion_pair_reason(run_dir: Path, rows: list, act: dict, merged: dict, own_rows: list) -> str | None:
    """AC-SA1.3 as amended: the finished query is a row on the after-tap observe and not on the step's own;
    the in-progress query is a row on the step's own observe or one before the after-tap observe, and not on it.
    AC-IB1.2: a completion claim needs the finished query; the in-progress query is checked only when declared.
    """
    finished_set = not _missing(merged, "finished_query")
    progress_set = not _missing(merged, "in_progress_query")
    claim = merged.get("completion_claim") is True
    if claim and not finished_set:
        return "completion_pair"
    if not (finished_set or progress_set):
        return None
    screens = []
    for observe in _observes_after_act(rows, act):
        xml, reason = _page_xml(run_dir, observe)
        if reason:
            return reason
        try:
            screens.append(candidate_table(xml)["candidates"])
        except ET.ParseError:
            return "page_source"
    if not screens:
        return "after_tap_observe"
    after_rows = screens[-1]
    if finished_set:
        query = merged.get("finished_query")
        finished = _row_for_query(after_rows, query)
        if finished is None:
            return "finished_query"
        if claim and finished.get("strongest_unique") is None:
            return "completion_pair"
        if _row_for_query(own_rows, query) is not None:
            return "finished_before_tap"
    if progress_set:
        query = merged.get("in_progress_query")
        if all(_row_for_query(rows_seen, query) is None for rows_seen in [own_rows, *screens[:-1]]):
            return "in_progress_query"
        if _row_for_query(after_rows, query) is not None:
            return "in_progress_after_tap"
    return None


def _check_is_moot(run_dir: Path, rows: list, act: dict) -> bool:
    """AC-SA1.3 as amended 2026-12-14: an act names its finished query before the tap, so the name can be wrong.
    One that no row of the after-tap observe has proves nothing, and the plan may correct it: the screen checks
    judge the plan's name. Not on a completion claim, whose pair finalize reads from the act itself."""
    if act.get("completion_claim") is True or _missing(act, "finished_query"):
        return False
    xml, reason = _after_tap_source(run_dir, rows, act)
    if reason or xml is None:
        return False
    try:
        return _row_for_query(candidate_table(xml)["candidates"], act["finished_query"]) is None
    except ET.ParseError:
        return False


def _merge_steps(run_dir: Path, rows: list, plan_steps: list[dict], acts_by_index: dict) -> tuple[list | None, str | None]:
    merged_steps = []
    for step in plan_steps:
        if "selector" in step:
            return None, "selector"
        act = acts_by_index[step.get("step_index")]
        if step.get("candidate_id") != act.get("candidate_id"):
            return None, "candidate"
        if step.get("authored_rung") != act.get("authored_rung"):
            return None, "rung"
        merged = {key: step[key] for key in (*SEMANTIC_KEYS, *ROUTE_KEYS) if key in step}
        for key in DISAGREE_KEYS:
            corrected = key == "finished_query" and not _missing(step, key) and _check_is_moot(run_dir, rows, act)
            value, reason = _merged_value(step, {} if corrected else act, key)
            if reason:
                return None, reason
            if value is not None or (key in step and not _missing(step, key)) or (key in act and not _missing(act, key)):
                merged[key] = value
        if act.get("settle_outcome") == "departed" and _missing(act, "match_count"):
            return None, "match_count"
        xml, xml_reason = _page_xml(run_dir, _act_observe(rows, act))
        if xml_reason:
            return None, xml_reason
        selector, selector_reason = _derive_selector(xml, step.get("candidate_id"), step.get("authored_rung"), act)
        if selector_reason:
            return None, selector_reason
        deadline, deadline_reason = _deadline(step, act)
        if deadline_reason:
            return None, deadline_reason
        merged["gesture"] = act.get("gesture")
        merged["match_count"] = act.get("match_count")
        merged["min_polls"] = act.get("min_polls")
        merged["deadline_s"] = deadline
        merged["selector"] = selector
        try:
            table_rows = candidate_table(xml)["candidates"]
        except ET.ParseError:
            return None, "page_source"
        for key in ("precondition_query", "end_state_block_query"):
            if key in merged and not _missing(merged, key) and _row_for_query(table_rows, merged.get(key)) is None:
                return None, key
        pair_reason = _completion_pair_reason(run_dir, rows, act, merged, table_rows)
        if pair_reason:
            return None, pair_reason
        # AC-IB1.1, AC-IB1.2: a navigating step names the row that proves it arrived.
        if act.get("settle_outcome") == "departed" and _missing(merged, "arrival_query"):
            return None, "arrival_missing"
        if not _missing(merged, "arrival_query"):
            after_xml, after_reason = _after_tap_source(run_dir, rows, act)
            if after_reason:
                return None, after_reason
            reason = arrival_reason(table_rows, after_xml, merged.get("arrival_query"))
            if reason:
                return None, reason
            if _missing(merged, "deadline_s"):
                merged["deadline_s"] = DEFAULT_DEADLINE_S
        if merged.get("completion_claim") is True:
            if merged.get("write_claim") is True and _missing(merged, "server_check"):
                return None, "server_check"
        if "expected_count" in merged and not _missing(merged, "expected_count"):
            if _row_for_query(table_rows, merged.get("end_state_block_query")) is None:
                return None, "end_state_block"
        if _has_secret(merged.get("server_check")) or _has_secret(merged):
            return None, "secret"
        merged_steps.append(merged)
    return merged_steps, None


def _approved_assists(run_dir: Path) -> set:
    """AC-IB9.1: the steps a bound, valid approval keeps as approved assists; empty without one."""
    from author_forms import bound_answer, form_paths, review_answer_reason

    paths = form_paths(run_dir, "review")
    request, reason = _load_json_object(paths["request"], "review")
    if reason or request is None:
        return set()
    answer, reason = bound_answer(paths)
    if reason or not isinstance(answer, dict) or answer.get("decision") != "approve":
        return set()
    if review_answer_reason(request, answer) is not None:
        return set()
    return approved_assist_steps({"decisions": answer.get("decisions"), "items": request.get("items")})


def _number_or(value, default):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else default


def multi_action_alert(alerts: list[dict], candidate_id) -> bool:
    """AC-AS14.1: does this row lie inside an alert or sheet that holds more than one action? ``alerts`` are
    one observe's ``alert_nodes``. An action is a visible button of the alert or sheet, as C3 counts them."""
    return any(candidate_id in alert["candidate_ids"] and alert["buttons"] > 1 for alert in alerts)


def t2_answered_steps(rows: list) -> set:
    """AC-AS14.1(e): each ``step_index`` at which an ask with trigger T2 was answered. An ask on the signed
    form carries its trigger; an ask on the decision form carries one per decision."""
    answered = {row.get("ask_id") for row in rows if isinstance(row, dict) and row.get("phase") == "ask_answer"}
    found = set()
    for row in rows:
        if not isinstance(row, dict) or row.get("phase") != "ask" or not isinstance(row.get("ask_id"), str):
            continue
        decisions = row.get("decisions") if isinstance(row.get("decisions"), list) else []
        triggers = [row.get("trigger"), *(item.get("trigger") for item in decisions if isinstance(item, dict))]
        if row["ask_id"] in answered and "T2" in triggers:
            found.add(row.get("step_index"))
    return found


def _assist_limits(run_dir: Path, rows: list, step: dict, merged: dict) -> tuple[dict | None, str | None]:
    """AC-IB9.2 for one approved step, with AC-AS14.1's limit. Returns the assist fields it stamps, or
    ``assist_limits``."""
    kind = ASSIST_KINDS.get(step.get("helper_kind"))
    if kind is None or step.get("assist", kind) != kind:
        return None, "assist_limits"
    if merged.get("gesture") != "tap" or not _missing(step, "text") or not _missing(step, "text_env"):
        return None, "assist_limits"
    if merged.get("authored_rung") not in ASSIST_RUNGS:
        return None, "assist_limits"
    firings = step.get("assist_max_firings", 1)
    if isinstance(firings, bool) or firings != 1:
        return None, "assist_limits"
    # AC-AS14.1(e): the act that carries out a person's answer to a T2 ask is never an assist.
    if step.get("step_index") in t2_answered_steps(rows):
        return None, "assist_limits"
    trigger = step.get("assist_trigger")
    if not isinstance(trigger, dict) or set(trigger) != {"type", "label"} or any(
            not isinstance(trigger[key], str) or trigger[key].strip() == "" for key in ("type", "label")):
        return None, "assist_limits"
    from author_walk import step_acts
    acts = [row for row in step_acts(rows) if row.get("step_index") == step.get("step_index")]
    observe = _act_observe(rows, acts[-1]) if acts else None
    xml, reason = _page_xml(run_dir, observe)
    if reason:
        return None, "assist_limits"
    try:
        _parents, _ids, _area, elements = _visible_elements(xml)
    except ET.ParseError:
        return None, "assist_limits"
    # Only an assist observed while authoring: its exact trigger is one visible node on this step's own observe.
    nodes = [elem for elem, _box in elements
             if elem.tag.rsplit("}", 1)[-1] == trigger["type"] and elem.attrib.get("label") == trigger["label"]]
    if len(nodes) != 1:
        return None, "assist_limits"
    texts = [elem.attrib.get(key) for elem in nodes[0].iter() if is_visible(elem) for key in ("label", "value")]
    if any(_ERROR_TEXT.search(text) for text in texts if isinstance(text, str)):
        return None, "assist_limits"
    target = next((row for row in page_rows(xml) if row["candidate_id"] == merged.get("candidate_id")), None)
    labels = [target.get(key) for key in ("name", "label", "value")] if target else []
    labels += [merged["selector"].get(key) for key in ("node_id", "text")] if isinstance(merged.get("selector"), dict) else []
    if target is None or any(_DESTRUCTIVE_LABEL.search(text) for text in labels if isinstance(text, str)):
        return None, "assist_limits"
    # AC-AS14.1(a)(b): an assist never answers a choice. The page parsed above, so alert_nodes reads it too.
    if multi_action_alert(alert_nodes(xml), target["candidate_id"]):
        return None, "assist_limits"
    return {"kind": "assist", "assist": kind, "trigger": {"type": trigger["type"], "label": trigger["label"]},
            "max_firings": 1, "observed_on": observe.get("page_source_path")}, None


def _assist_triggers(run_dir: Path, rows: list, plan_steps: list[dict], merged: list[dict]) -> str | None:
    """IB56, AC-IB9.2 while authoring: a plan step that names ``assist_trigger`` must pass one assist's limits
    on every stamp, reviewed or not, so a bad trigger refuses while the author can still fix it. The IR
    carries the checked trigger, and the review offers "approved assist" only for a step that has one."""
    for step, merged_step in zip(plan_steps, merged):
        if step.get("assist_trigger") is None:
            continue
        fields, reason = _assist_limits(run_dir, rows, step, merged_step)
        if reason:
            return reason
        merged_step["assist_trigger"] = fields["trigger"]
    return None


def _assist_steps(run_dir: Path, rows: list, plan_steps: list[dict], merged: list[dict]) -> str | None:
    """AC-IB9.1, AC-IB9.2: turn each approved helper step into ``kind: assist`` in place, or refuse.

    A plan step that declares ``kind: assist`` without a bound approval refuses ``assist_unapproved``. Every
    other step is unchanged, so AC-SA1.5 (a guard never branches) holds for it.
    """
    approved = _approved_assists(run_dir)
    wanted = [index for index, step in enumerate(plan_steps)
              if step.get("kind") == "assist" or step.get("step_index") in approved]
    if any(plan_steps[index].get("step_index") not in approved for index in wanted):
        return "assist_unapproved"
    if len(wanted) > MAX_ASSISTS:
        return "assist_limits"
    for index in wanted:
        fields, reason = _assist_limits(run_dir, rows, plan_steps[index], merged[index])
        if reason:
            return reason
        following = next((later for later in range(index + 1, len(plan_steps)) if later not in wanted), None)
        if following is None:
            return "assist_limits"
        bound = _number_or(merged[index].get("deadline_s"), DEFAULT_DEADLINE_S)
        if bound > _number_or(merged[following].get("deadline_s"), DEFAULT_DEADLINE_S):
            return "assist_limits"
        fields["before_step"] = plan_steps[following].get("step_index")
        merged[index].update(fields)
        # The assist's own ``trigger`` replaces the authoring-time field, so the IR names it once.
        merged[index].pop("assist_trigger", None)
    return None


def _script_name(meta: dict) -> str | None:
    name = meta.get("script_path")
    if not isinstance(name, str) or name == "" or name.casefold() == "replay_runtime.py":
        return None
    if name != Path(name).name or not name.endswith(".py"):
        return None
    return name


# Scroll: one geometry for authoring, rebuild and replay (AC-OA5.6). The stamped script carries the source of
# these two functions, so the pinned replay_runtime.py, whose hash a login profile holds, stays as it is.
SCROLL_SCRIPT = "mobile: dragFromToWithVelocity"


def scroll_area(bounds, screen):
    """The part of a row the screen shows, or None when it is under a third of the screen high.

    A drag in a short strip moves the list by next to nothing, so it is refused and not made."""
    try:
        left = max(float(bounds["x"]), float(screen["x"]))
        top = max(float(bounds["y"]), float(screen["y"]))
        right = min(float(bounds["x"]) + float(bounds["width"]), float(screen["x"]) + float(screen["width"]))
        bottom = min(float(bounds["y"]) + float(bounds["height"]), float(screen["y"]) + float(screen["height"]))
        height = float(screen["height"])
    except (KeyError, TypeError, ValueError):
        return None
    if right <= left or bottom - top < height / 3:
        return None
    return {"x": left, "y": top, "width": right - left, "height": bottom - top}


def scroll_drag(area) -> dict:
    """The arguments of one upward drag over half the area. It ends held still, so the list does not coast."""
    x = int(area["x"] + area["width"] / 2)
    return {
        "pressDuration": 0.05,
        "holdDuration": 0.3,
        "velocity": 400,
        "fromX": x,
        "fromY": int(area["y"] + area["height"] * 3 / 4),
        "toX": x,
        "toY": int(area["y"] + area["height"] / 4),
    }


_SCRIPT = """\
import argparse
import json
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import appium
from appium import webdriver
from appium.options.ios import XCUITestOptions
import replay_runtime as rt

SETUP_STEPS = __LDATM_SETUP_STEPS__
STEPS = __LDATM_STEPS__


def run_folder():
    return Path(__file__).resolve().parent


def load_intake():
    return json.loads((run_folder() / "intake.json").read_text(encoding="utf-8"))


def env_value(env_path, key):
    prefix = key + "="
    for line in Path(env_path).read_text(encoding="utf-8").splitlines():
        if line.startswith(prefix):
            return line[len(prefix):]
    raise KeyError(key)


def guard_status(present):
    if not present:
        return "fail"
    return "ok"


def _bounded_row(elem):
    if elem.attrib.get("visible", "true").lower() == "false":
        return False
    try:
        width = float(elem.attrib["width"])
        height = float(elem.attrib["height"])
    except (KeyError, ValueError):
        return False
    return width > 0 and height > 0


def _find_row(page_xml, query):
    if not isinstance(page_xml, str) or not isinstance(query, str) or query == "":
        return None
    try:
        root = ET.fromstring(page_xml)
    except ET.ParseError:
        return None
    index = 0
    for elem in root.iter():
        if not _bounded_row(elem):
            continue
        node_id = (elem.attrib.get("name") or elem.attrib.get("resource-id") or "").strip()
        text = (elem.attrib.get("label") or elem.attrib.get("text") or "").strip()
        candidate_id = "c" + str(index)
        index += 1
        if query == candidate_id or (node_id != "" and query == node_id) or (text != "" and query == text):
            return elem
    return None


def query_present(page_xml, query):
    return _find_row(page_xml, query) is not None


def _image_cell_count(page_xml, block_query):
    matched = _find_row(page_xml, block_query)
    if matched is None:
        return 0
    count = 0
    for elem in matched.iter():
        if not _bounded_row(elem):
            continue
        tag = elem.tag.rsplit("}", 1)[-1]
        kind = elem.attrib.get("type") or tag
        if kind.endswith("Image") or kind.endswith("ImageView") or "ImageView" in kind:
            count += 1
    return count


def build_driver(intake):
    target = intake["target"]
    options = XCUITestOptions()
    options.platform_name = "iOS"
    options.automation_name = "XCUITest"
    options.device_name = target.get("device_name")
    options.udid = target.get("udid")
    options.app = target["app_path"]
    options.set_capability("appium:wdaBindingIP", "127.0.0.1")
    return webdriver.Remote(target["appium_url"], options=options)


def _predicate_text(text):
    escaped = str(text).replace("\\\\", "\\\\\\\\").replace('"', '\\\\"')
    return 'label == "' + escaped + '"'


def _class_chain(selector):
    parent_type = selector.get("parent_type")
    child_type = selector.get("child_type")
    index = selector.get("index")
    if not isinstance(parent_type, str) or not isinstance(child_type, str):
        return None
    if isinstance(index, bool) or not isinstance(index, int) or index < 0:
        return None
    parent_id = selector.get("parent_id")
    if isinstance(parent_id, str) and parent_id != "":
        escaped = parent_id.replace("\\\\", "\\\\\\\\").replace('"', '\\\\"')
        parent = parent_type + '[`name == "' + escaped + '"`]'
    else:
        parent = parent_type
    return "**/" + parent + "/" + child_type + "[" + str(index + 1) + "]"


class SessionDead(RuntimeError):
    # The Appium session crashed, disconnected, or failed to establish.
    pass


def _is_locator_miss(exc):
    return type(exc).__name__ in {"NoSuchElementException", "InvalidSelectorException"}


def _is_session_dead(exc):
    if _is_locator_miss(exc):
        return False
    if type(exc).__name__ in {"InvalidSessionIdException", "SessionNotCreatedException", "NoSuchWindowException"}:
        return True
    return isinstance(exc, (ConnectionError, TimeoutError, OSError))


def _matches(driver, by, value):
    try:
        if hasattr(driver, "find_elements"):
            found = driver.find_elements(by, value)
        else:
            found = driver.find_element(by, value)
            found = [] if found is None else [found]
    except Exception as exc:
        if _is_locator_miss(exc):
            return []
        if _is_session_dead(exc):
            raise SessionDead("the Appium session is dead") from exc
        raise
    if found is None:
        return []
    return list(found)


def _poll_unique(step, driver, by, value):
    needed = step.get("min_polls")
    if isinstance(needed, bool) or not isinstance(needed, int) or needed < 1:
        needed = 1
    deadline = step.get("deadline_s")
    if isinstance(deadline, bool) or not isinstance(deadline, (int, float)):
        deadline = 0
    started = time.monotonic()
    hits = 0
    found = None
    while True:
        matches = _matches(driver, by, value)
        if len(matches) == 1:
            hits += 1
            found = matches[0]
        else:
            hits = 0
            found = None
        if hits >= needed:
            return found
        if time.monotonic() - started >= deadline:
            return None
        time.sleep(0.01)


def _tap_bounds(driver, bounds):
    if not isinstance(bounds, dict):
        return False
    numbers = []
    for key in ("x", "y", "width", "height"):
        value = bounds.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        numbers.append(value)
    x = int(round(numbers[0] + numbers[2] / 2))
    y = int(round(numbers[1] + numbers[3] / 2))
    driver.execute_script("mobile: tap", {"x": x, "y": y})
    return True


def _typed_text(step, intake):
    if step.get("text_env"):
        return env_value(intake["credentials"]["env_path"], step["text_env"])
    if step.get("text") and not step.get("text_env"):
        return step.get("text")
    return None


def _miss_record(step):
    return {
        "authored_rung": step.get("authored_rung"),
        "resolving_rung": None,
        "amber": False,
        "missed": True,
    }


def _hit_record(step):
    authored = step.get("authored_rung")
    return {
        "authored_rung": authored,
        "resolving_rung": authored,
        "amber": bool(rt.weaker(authored, authored)),
        "missed": False,
    }


SCROLL_SCRIPT = "mobile: dragFromToWithVelocity"


__LDATM_SCROLL__

def _scroll_bounds(driver, bounds):
    size = driver.get_window_size()
    area = scroll_area(bounds, {"x": 0, "y": 0, "width": size["width"], "height": size["height"]})
    if area is None:
        return False
    driver.execute_script(SCROLL_SCRIPT, scroll_drag(area))
    return True


def perform_step(step, intake, driver):
    selector = step["selector"]
    kind = selector["kind"]
    if kind == "vision_crop":
        return _miss_record(step)
    if kind == "offset+under-tap":
        on_bounds = {"tap": _tap_bounds, "scroll": _scroll_bounds}.get(step.get("gesture"))
        if on_bounds is None or not on_bounds(driver, selector.get("bounds")):
            return _miss_record(step)
        return _hit_record(step)
    if kind == "id":
        element = _poll_unique(step, driver, "accessibility id", selector["node_id"])
    elif kind == "text":
        element = _poll_unique(step, driver, "-ios predicate string", _predicate_text(selector["text"]))
    elif kind == "structural":
        chain = _class_chain(selector)
        if chain is None:
            return _miss_record(step)
        element = _poll_unique(step, driver, "-ios class chain", chain)
    else:
        return _miss_record(step)
    if element is None:
        return _miss_record(step)
    gesture = step.get("gesture")
    if gesture == "tap":
        if not hasattr(element, "click"):
            return _miss_record(step)
        element.click()
    elif gesture == "type":
        typed = _typed_text(step, intake)
        if typed is None or not hasattr(element, "send_keys"):
            return _miss_record(step)
        element.send_keys(typed)
    elif gesture == "scroll":
        if not _scroll_bounds(driver, element.rect):
            return _miss_record(step)
    else:
        return _miss_record(step)
    return _hit_record(step)


def apply_server_check(step, intake):
    query = step.get("server_check")
    if query is None or query == "not_checked":
        return rt.honest(None, False)
    target = intake["target"]
    completed = rt.docker_exec_sql(
        target.get("db_container"),
        target.get("db_user"),
        target.get("db_pass"),
        target.get("db_name"),
        query,
    )
    stdout = completed.stdout
    observed = completed.returncode == 0 and isinstance(stdout, str) and stdout.strip() != ""
    return rt.honest(observed, True)


def await_step(step, driver, evidence):
    # AC-IB1.3, AC-IB1.4: after the gesture, wait for the arrival row, then for a claimed finished row, each
    # bounded by the step's deadline_s. A miss is evidence, never a pass, and the gesture is not repeated.
    page_xml = None
    waits = [("arrival_query", "arrival_timeout")]
    if step.get("completion_claim") is True:
        waits.append(("finished_query", "finished_timeout"))
    for key, code in waits:
        query = step.get(key)
        if not query:
            continue
        waited = rt.wait_unique(
            driver, query, step.get("deadline_s"), step.get("min_polls"), timeout_code=code, read=_read_page
        )
        page_xml = waited.get("page_xml")
        if waited.get("result") != "hit":
            evidence[code] = True
            break
    return page_xml


def note_evidence(step, evidence, page_xml, intake):
    if step.get("finished_query"):
        prior_defined = evidence.get("terminal_signal_defined") is True
        prior_miss = prior_defined and evidence.get("success_signal_observed") is not True
        observed = query_present(page_xml, step.get("finished_query"))
        # AC-IB1.6: the in-progress gap applies only when some step declared an in-progress query.
        evidence["in_progress_declared"] = evidence.get("in_progress_declared") is True or bool(step.get("in_progress_query"))
        if step.get("in_progress_query"):
            still_there = query_present(page_xml, step.get("in_progress_query"))
            negation = not still_there
            if evidence.get("in_progress_negation") is False:
                negation = False
            evidence["in_progress_negation"] = negation
            if still_there:
                observed = False
        if prior_miss:
            observed = False
        evidence["terminal_signal_defined"] = True
        evidence["success_signal_observed"] = observed
    if step.get("expected_count") is not None:
        evidence["expected_count"] = step.get("expected_count")
        block_query = step.get("end_state_block_query")
        evidence["end_state_block_present"] = query_present(page_xml, block_query)
        evidence["end_state_image_cells"] = _image_cell_count(page_xml, block_query)
    if step.get("write_claim") is True:
        evidence["post_created"] = apply_server_check(step, intake)
    if step.get("completion_claim") is True:
        evidence["completion_claim"] = True
    return evidence


def _read_page(driver):
    try:
        source = driver.page_source
    except Exception as exc:
        if _is_session_dead(exc):
            raise SessionDead("the Appium session is dead") from exc
        raise
    if not isinstance(source, str):
        raise SessionDead("the Appium session did not yield a page")
    return source


def capture_failure_source(driver, run_dir, run_index, page_xml=None):
    rel = f"failure-sources/run-{run_index}.xml"
    dest = run_dir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    source = page_xml if isinstance(page_xml, str) else None
    if source is None and driver is not None:
        try:
            source = driver.page_source
        except (ConnectionError, TimeoutError, OSError):
            return None
    if not isinstance(source, str):
        return None
    try:
        dest.write_text(source, encoding="utf-8")
    except OSError:
        return None
    return rel


def replay_once(run_index):
    intake = load_intake()
    run_dir = run_folder()
    reset_script = intake["target"]["reset_script"]
    subprocess.run([reset_script], check=False)
    driver = build_driver(intake)
    records = []
    evidence = {
        "terminal_signal_defined": False,
        "success_signal_observed": False,
        "post_created": None,
        "session_crash": False,
    }
    failure_source_path = None
    assists = []
    for step in list(SETUP_STEPS) + list(STEPS):
        if step.get("kind") == "assist":
            # AC-IB9.3: an approved assist reads the page once and taps only when its exact trigger is there.
            try:
                fired = rt.fire_assist(
                    driver, step, tap=lambda drv, assist: not perform_step(assist, intake, drv).get("missed"),
                    read=_read_page,
                )
            except SessionDead:
                evidence["session_crash"] = True
                break
            assists.append(fired)
            if fired.get("reason") == "target_missing":
                evidence["locator_miss"] = True
            continue
        try:
            page_xml = _read_page(driver)
        except SessionDead:
            evidence["session_crash"] = True
            break
        status = "ok"
        if step.get("precondition_query"):
            status = guard_status(query_present(page_xml, step.get("precondition_query")))
        if status == "fail":
            evidence["locator_miss"] = True
        try:
            record = perform_step(step, intake, driver)
        except SessionDead:
            evidence["session_crash"] = True
            break
        records.append(record)
        if record.get("missed"):
            evidence["locator_miss"] = True
        try:
            page_xml = None
            if not record.get("missed"):
                page_xml = await_step(step, driver, evidence)
            if page_xml is None:
                page_xml = _read_page(driver)
        except SessionDead:
            evidence["session_crash"] = True
            break
        evidence = note_evidence(step, evidence, page_xml, intake)
        step_failed = (
            status == "fail"
            or record.get("missed")
            or record.get("amber") is True
            or (bool(step.get("finished_query")) and evidence.get("success_signal_observed") is not True)
            or evidence.get("arrival_timeout") is True
            or evidence.get("finished_timeout") is True
        )
        if failure_source_path is None and step_failed and not evidence.get("session_crash"):
            failure_source_path = capture_failure_source(driver, run_dir, run_index, page_xml)
    viewed = []
    for step in STEPS:
        if step.get("kind") == "assist":
            continue
        item = dict(step)
        if item.get("write_claim") is True:
            item["kind"] = "write"
        viewed.append(item)
    result, cause = rt.outcome_of(records, evidence, steps=viewed)
    gaps = rt.evidence_gaps(records, evidence)
    rt.classify_write(evidence)
    if evidence.get("session_crash") or cause == "session_crash":
        failure_source_path = None
    row = {
        "setup_steps": list(SETUP_STEPS),
        "steps": records,
        "failure_source_path": failure_source_path,
        "evidence_gaps": gaps,
        "assists": assists,
    }
    return result, cause, row


def _log_line(run_dir, line):
    redacted = rt.redact(json.dumps(line), [])
    with (run_dir / "replay-log.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(redacted + "\\n")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--ledger", required=True)
    args = parser.parse_args(argv)
    run_dir = run_folder()
    # AC-IB7.4: check the seal before the first gesture. A mismatch replays nothing (AC-IB7.1).
    seal = rt.verify_seal(run_dir, Path(args.ledger))
    refused = seal.get("reason") if seal.get("seal") == "mismatch" else None
    if refused is None:
        # AC-IB6.1: only an authored run replays; one awaiting review, a draft or a failed run refuses.
        try:
            status = json.loads((run_dir / "author-meta.json").read_text(encoding="utf-8")).get("status")
        except (OSError, ValueError, AttributeError):
            status = "unreadable"
        if status != "authored":
            refused = "not_authored: " + str(status)
    if refused is None:
        # AC-IB9.1: an assist the sealed review did not approve refuses the script before any gesture.
        refused = rt.assist_approval_reason(run_dir, STEPS)
    if refused is not None:
        _log_line(run_dir, {
            "run": 1,
            "result": "fail",
            "cause": "test",
            "refused": refused,
            "provenance": seal,
            "setup_steps": [],
            "steps": [],
            "failure_source_path": None,
            "replay": args.replay,
        })
        return 3
    for index in range(1, args.runs + 1):
        result, cause, row = replay_once(index)
        _log_line(run_dir, {
            "run": index,
            "result": result,
            "cause": cause,
            "setup_steps": row["setup_steps"],
            "steps": row["steps"],
            "failure_source_path": row["failure_source_path"],
            "evidence_gaps": row["evidence_gaps"],
            "assists": row["assists"],
            "provenance": seal,
            "replay": args.replay,
        })
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
""".replace("__LDATM_SCROLL__", inspect.getsource(scroll_area) + "\n\n" + inspect.getsource(scroll_drag))


DEFAULT_SUBJECTS_ROOT = Path.home() / "Documents" / "LDATm-subjects"


def _git_root() -> Path | None:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / ".git").exists():
            return parent
    return None


def _is_inside(path: Path, root: Path) -> bool:
    resolved = path.expanduser().resolve()
    base = root.expanduser().resolve()
    return resolved == base or base in resolved.parents


def _intake_tree(run_dir: Path) -> str | None:
    intake, reason = _load_json_object(run_dir / "intake.json", "intake")
    if reason or not isinstance(intake, dict):
        return None
    target = intake.get("target")
    build = target.get("build") if isinstance(target, dict) else None
    if not isinstance(build, dict):
        return None
    tree = build.get("tree_sha256")
    if isinstance(tree, str) and tree:
        return tree
    return None


def _profile_expansion(profile_path, run_dir: Path) -> tuple[list | None, str | None, str | None]:
    path = Path(profile_path)
    if not path.is_file():
        return None, None, "login_profile_miss: missing"
    try:
        raw = path.read_bytes()
        loaded = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, None, "login_profile_miss: unreadable"
    if not isinstance(loaded, dict) or not isinstance(loaded.get("steps"), list):
        return None, None, "login_profile_miss: steps"
    steps = loaded["steps"]
    if loaded.get("ir_sha256") != hashlib.sha256(canonical_bytes(steps)).hexdigest():
        return None, None, "login_profile_miss: ir_sha256"
    bundle = Path(__file__).resolve().parent / "replay_runtime.py"
    if loaded.get("runtime_sha256") != hashlib.sha256(bundle.read_bytes()).hexdigest():
        return None, None, "login_profile_miss: runtime_sha256"
    if loaded.get("tree_sha256") != _intake_tree(run_dir):
        return None, None, "login_profile_miss: tree_sha256"
    for step in steps:
        if not isinstance(step, dict):
            return None, None, "login_profile_miss: steps"
        # AC-AS14.2: a setup row is never an assist. The key alone refuses, whatever it holds: the script fires
        # an assist row it finds in the setup rows, and no review approves one there.
        if "kind" in step:
            return None, None, "login_profile_miss: kind"
        if step.get("gesture") == "type" and (not _nonempty_text(step, "text_env") or _nonempty_text(step, "text")):
            return None, None, "login_profile_miss: type_step"
    return steps, hashlib.sha256(raw).hexdigest(), None


def pin_login(destination, steps_path, tree_sha256, subjects_root=None) -> int:
    """Write a login profile outside the git checkout and under the subjects root."""
    root = Path(subjects_root).expanduser() if subjects_root else DEFAULT_SUBJECTS_ROOT
    dest = Path(destination).expanduser()
    repo = _git_root()
    if repo is not None and _is_inside(dest, repo):
        return _refuse("destination_in_git")
    if not _is_inside(dest, root):
        return _refuse("destination_outside_subjects")
    try:
        loaded = json.loads(Path(steps_path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return _refuse("steps_unreadable")
    if not isinstance(loaded, list) or any(not isinstance(step, dict) for step in loaded):
        return _refuse("steps")
    if _has_secret(loaded):
        return _refuse("secret")
    for step in loaded:
        # AC-AS14.2: stamp refuses a profile row that carries `kind`, so none is written here.
        if "kind" in step:
            return _refuse("kind")
        if step.get("gesture") == "type" and (not _nonempty_text(step, "text_env") or _nonempty_text(step, "text")):
            return _refuse("type_step")
    if not isinstance(tree_sha256, str) or tree_sha256 == "":
        return _refuse("tree_sha256")
    bundle = Path(__file__).resolve().parent / "replay_runtime.py"
    profile = {
        "ir_sha256": hashlib.sha256(canonical_bytes(loaded)).hexdigest(),
        "runtime_sha256": hashlib.sha256(bundle.read_bytes()).hexdigest(),
        "steps": loaded,
        "tree_sha256": tree_sha256,
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(canonical_bytes(profile))
    _emit({"result": "ok"})
    return 0


def render_script(document: dict) -> str:
    """Insert repr values without scanning them for the other token.

    Splitting the template keeps a setup string that contains
    ``__LDATM_STEPS__`` as data. A second ``str.replace`` would rewrite it.
    """
    setup = repr(document["setup_steps"])
    steps = repr(document["steps"])
    head, rest = _SCRIPT.split("__LDATM_SETUP_STEPS__", 1)
    middle, tail = rest.split("__LDATM_STEPS__", 1)
    return head + setup + middle + steps + tail


_FORBIDDEN_DEFS = {"outcome_of", "evidence_gaps", "redact", "classify_write"}
_FORBIDDEN_IMPORTS = {"author_observe_act", "author_stamp"}


def _calls_name(tree: ast.AST, name: str) -> bool:
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id == name:
            return True
        if isinstance(func, ast.Attribute) and func.attr == name:
            return True
    return False


def lint_text(script: bytes, ir: bytes, meta: dict) -> str | None:
    """Return a refusal reason, or None when the stamp bytes and the script shape agree."""
    if meta.get("script_sha256") != hashlib.sha256(script).hexdigest():
        return "script_sha256"
    if meta.get("ir_sha256") != hashlib.sha256(ir).hexdigest():
        return "ir_sha256"
    try:
        tree = ast.parse(script.decode("utf-8"))
    except (UnicodeDecodeError, SyntaxError):
        return "script"
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and _looks_secret(node.value):
            return "secret"
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in _FORBIDDEN_DEFS:
            return "forbidden"
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in _FORBIDDEN_IMPORTS:
                    return "forbidden"
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in _FORBIDDEN_IMPORTS:
            return "forbidden"
    if not _calls_name(tree, "outcome_of"):
        return "outcome_of"
    try:
        document = json.loads(ir.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "steps"
    if not isinstance(document, dict):
        return "steps"
    setup_lit = _assigned_literal(tree, "SETUP_STEPS")
    steps_lit = _assigned_literal(tree, "STEPS")
    if setup_lit != document.get("setup_steps") or steps_lit != document.get("steps"):
        return "steps"
    return None


def lint(run_dir) -> int:
    run_dir = Path(run_dir)
    meta, reason = _load_json_object(run_dir / "author-meta.json", "meta_unreadable")
    if reason:
        return _refuse(reason)
    if meta is None:
        return _refuse("meta_missing")
    name = _script_name(meta)
    if name is None:
        return _refuse("script_path")
    script_path = run_dir / name
    ir_path = run_dir / "author-ir.json"
    if not script_path.is_file() or not ir_path.is_file():
        return _refuse("missing_stamp")
    problem = lint_text(script_path.read_bytes(), ir_path.read_bytes(), meta)
    if problem:
        return _refuse(problem)
    _emit({"result": "ok"})
    return 0


def _index_conflict(values) -> bool:
    seen = set()
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            return True
        if value in seen:
            return True
        seen.add(value)
    return False


# What author-meta.json says of the views (AC-AS13.1 to AC-AS13.3), beside its `unavailable` entries.
VIEW_META = ("views", "main_flow_sha256", "main_flow_reason")
# A stop names these two records without a file name (AC-AS12.3(c)). A run that stamps holds both.
_STOP_RECORD_NAMES = ("replay script", "last observe page source")


def _without_stale(run_dir: Path, meta: dict) -> dict:
    """author-meta.json without what an earlier stamp or a stop said that this stamp makes untrue: its views
    and fingerprint, which derive_views writes again, and the records listed as missing that now exist."""
    kept = {key: value for key, value in meta.items() if key not in VIEW_META}
    if isinstance(meta.get("unavailable"), list):
        kept["unavailable"] = [
            item for item in meta["unavailable"]
            if isinstance(item, dict) and isinstance(item.get("name"), str)
            and item["name"] not in _STOP_RECORD_NAMES and not (run_dir / item["name"]).is_file()
        ]
    return kept


def derive_views(run_dir) -> None:
    """AC-AS13.3: write the three views and the fingerprint from the run's records, through author_views.

    AC-AS13.1(c), AC-AS13.4(a): no result depends on a view. author_views lists a view it cannot write as
    `unavailable`; what it cannot even record (the import fails, or author-meta.json cannot be read or
    written) is noted on stderr and dropped here, so the caller's exit and status stand.
    """
    try:
        from author_views import write_views

        write_views(run_dir)
    except Exception as exc:
        print(f"author_views: {type(exc).__name__}", file=sys.stderr)


def stamp(run_dir, profile=None) -> int:
    """Refuse a plan that must not become a script. Writes nothing on refusal.

    A login profile is expanded into setup steps only when its three hashes match.
    This path does not read credentials.env_path.
    """
    run_dir = Path(run_dir)
    jsonl_path = run_dir / "author-steps.jsonl"
    if not jsonl_path.is_file():
        return _refuse("jsonl_missing")
    try:
        raw = jsonl_path.read_bytes()
        rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return _refuse("jsonl_unreadable")
    meta, meta_reason = _load_json_object(run_dir / "author-meta.json", "meta_unreadable")
    if meta_reason:
        return _refuse(meta_reason)
    if meta is None:
        meta = {}
    if "steps_sha256" in meta and meta.get("steps_sha256") != hashlib.sha256(raw).hexdigest():
        return _refuse("steps_sha256_mismatch")
    plan, plan_reason = _load_json_object(run_dir / "author-plan.json", "plan_unreadable")
    if plan_reason:
        return _refuse(plan_reason)
    plan_steps = []
    if plan is not None:
        steps = plan.get("steps")
        if "steps" in plan and not isinstance(steps, list):
            return _refuse("plan_unreadable")
        if isinstance(steps, list):
            plan_steps = steps
    if any(not isinstance(step, dict) for step in plan_steps):
        return _refuse("plan_unreadable")
    # Steps' acts only. A failed trial, a probe, a return tap and a helper act inside a detour are not steps.
    from author_walk import refusal, step_acts
    committed = list(step_acts(rows))
    if (run_dir / "author-start.json").is_file():
        # Table R1's finalize rows (stale_observe, arrival_pending) on the state the helper's finalize reads:
        # author_walk.fold over the lines. No line carries a top-level arrival_pending list.
        state, _lines = _walk_fold(run_dir, rows)
        ref = refusal(state, {"call": "finalize"})
        if ref is not None:
            return _refuse(ref[0])
    act_indexes = [row.get("step_index") for row in committed]
    plan_indexes = [step.get("step_index") for step in plan_steps]
    if _index_conflict(act_indexes) or _index_conflict(plan_indexes):
        return _refuse("step_index")
    for step in plan_steps:
        if step.get("step_index") not in act_indexes:
            return _refuse("plan_without_act")
    for row in committed:
        if row.get("step_index") not in plan_indexes:
            return _refuse("act_without_plan")
    if not plan_steps or not committed:
        return _refuse("empty_steps")
    if _has_secret(plan_steps) or _has_secret(committed):
        return _refuse("secret")
    acts_by_index = {row.get("step_index"): row for row in committed}
    for step in plan_steps:
        refs = step.get("prose_ref")
        named = acts_by_index[step.get("step_index")].get("prose_ref")
        if isinstance(refs, list) and refs and (named is None or named not in refs):
            return _refuse("prose_ref_mismatch", step_index=step.get("step_index"))
    for step in plan_steps:
        act = acts_by_index[step.get("step_index")]
        if not _is_type(act.get("gesture")):
            continue
        has_text = _nonempty_text(step, "text")
        has_env = _nonempty_text(step, "text_env")
        if has_text == has_env:
            return _refuse("type_step")
    merged = []
    for step in plan_steps:
        one, merge_reason = _merge_steps(run_dir, rows, [step], acts_by_index)
        if merge_reason:
            return _refuse(merge_reason, step_index=step.get("step_index"))
        merged += one
    targets_refusal = _targets_refusal(run_dir, plan_steps)
    if targets_refusal:
        return _refuse("prose_targets", **targets_refusal)
    bindings, binding_reason = _bindings(run_dir, rows, plan_steps)
    if binding_reason:
        return _refuse(binding_reason)
    for step, binding in zip(merged, bindings):
        if binding is not None:
            step["binding"] = binding
    assist_reason = (_assist_triggers(run_dir, rows, plan_steps, merged)
                     or _assist_steps(run_dir, rows, plan_steps, merged))
    if assist_reason:
        return _refuse(assist_reason)
    setup_steps: list = []
    profile_sha = None
    if profile is not None:
        setup_steps, profile_sha, miss = _profile_expansion(profile, run_dir)
        if miss:
            return _refuse(miss)
    document = {"setup_steps": setup_steps, "steps": merged}
    locks = _ir_locks(run_dir, rows)
    if locks:
        document["locks"] = locks
    covers = plan.get("setup_covers") if plan is not None else None
    if covers is not None:
        if not isinstance(covers, list) or any(isinstance(ref, bool) or not isinstance(ref, (int, str)) for ref in covers):
            return _refuse("plan_unreadable")
        document["setup_covers"] = covers
    blob = canonical_bytes(document)
    if _has_secret(document):
        return _refuse("secret")
    script_name = _script_name(meta)
    if script_name is None:
        return _refuse("script_path")
    script_text = render_script(document)
    try:
        parsed = ast.parse(script_text)
    except SyntaxError:
        return _refuse("script")
    if _assigned_literal(parsed, "SETUP_STEPS") != document["setup_steps"] or _assigned_literal(parsed, "STEPS") != document["steps"]:
        return _refuse("script")
    script = script_text.encode("utf-8")
    (run_dir / "author-ir.json").write_bytes(blob)
    (run_dir / script_name).write_bytes(script)
    stored = _without_stale(run_dir, meta)
    stored["script_path"] = script_name
    stored["script_stamped_by"] = "author_stamp"
    stored["script_sha256"] = hashlib.sha256(script).hexdigest()
    stored["ir_sha256"] = hashlib.sha256(blob).hexdigest()
    stored["login_profile_sha256"] = profile_sha
    (run_dir / "author-meta.json").write_text(json.dumps(stored) + "\n", encoding="utf-8")
    derive_views(run_dir)
    _emit({"result": "ok"})
    return 0


def main(argv: list[str] | None = None) -> int:
    import argparse

    raw = list(sys.argv[1:] if argv is None else argv)
    if raw[:1] == ["selftest"]:
        return selftest()
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    stamp_cmd = sub.add_parser("stamp")
    stamp_cmd.add_argument("--run-dir", required=True)
    stamp_cmd.add_argument("--profile", default=None)
    lint_cmd = sub.add_parser("lint")
    lint_cmd.add_argument("--run-dir", required=True)
    pin_cmd = sub.add_parser("pin-login")
    pin_cmd.add_argument("--destination", required=True)
    pin_cmd.add_argument("--tree-sha256", required=True)
    pin_cmd.add_argument("--steps", required=True)
    pin_cmd.add_argument("--subjects-root", default=None)
    sub.add_parser("selftest")
    args = parser.parse_args(raw)
    if args.cmd == "selftest":
        return selftest()
    if args.cmd == "stamp":
        return stamp(args.run_dir, profile=args.profile)
    if args.cmd == "lint":
        return lint(args.run_dir)
    if args.cmd == "pin-login":
        return pin_login(args.destination, args.steps, args.tree_sha256, subjects_root=args.subjects_root)
    return 2


def _expect(cond: bool, msg: str) -> None:
    if not cond:
        print(f"[FAIL] {msg}", file=sys.stderr)
        raise AssertionError(msg)


def _invoke(argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, buf.getvalue()


def _snapshot(run: Path) -> dict[str, bytes]:
    found = {}
    for path in sorted(run.rglob("*")):
        if path.is_file():
            found[str(path.relative_to(run))] = path.read_bytes()
    return found


def _one_object(text: str) -> dict:
    lines = [line for line in text.splitlines() if line.strip()]
    _expect(len(lines) == 1, f"stdout must be one JSON object, got {text!r}")
    payload = json.loads(lines[0])
    _expect(isinstance(payload, dict), f"stdout must be an object, got {text!r}")
    return payload


def _write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def _observe(step_index: int = 1, source: str = "observe-0001.xml") -> dict:
    return {
        "phase": "observe",
        "step_index": step_index,
        "started_at": "2026-12-03T12:00:00+00:00",
        "duration_s": 1.0,
        "page_source_path": f"sources/{source}",
    }


_VISIBLE_SAVE_ROW = (
    '<XCUIElementTypeButton type="XCUIElementTypeButton" name="dualSave" label="Save"'
    ' x="16" y="540" width="80" height="36" visible="true"/>'
)


def _screen_with(row: str) -> str:
    """The fixture screen with its visible Save button swapped for `row`: a screen after a tap."""
    _expect(STUDIO_FIXTURE_XML.count(_VISIBLE_SAVE_ROW) == 1, "the fixture's visible Save row moved")
    return STUDIO_FIXTURE_XML.replace(_VISIBLE_SAVE_ROW, row)


def _after_tap_xml() -> str:
    return _screen_with(
        '<XCUIElementTypeStaticText type="XCUIElementTypeStaticText" name="publishedNotice" label="Published"'
        ' x="16" y="540" width="80" height="36" visible="true"/>'
    )


def _mid_tap_xml() -> str:
    return _screen_with(
        '<XCUIElementTypeActivityIndicator type="XCUIElementTypeActivityIndicator" name="uploadSpinner"'
        ' label="In progress" x="16" y="540" width="80" height="36" visible="true"/>'
    )


def _act(step_index: int = 1, gesture: str = "tap", **extra) -> dict:
    row = {
        "phase": "act",
        "step_index": step_index,
        "started_at": "2026-12-03T12:00:01+00:00",
        "duration_s": 1.0,
        "committed": True,
        "gesture": gesture,
        "candidate_id": "c2",
        "authored_rung": "id",
        "match_count": 1,
        "min_polls": 2,
        "deadline_s": 15,
    }
    row.update(extra)
    return row


def _plan_step(step_index: int = 1, prose: str = "tap create", **extra) -> dict:
    step = {
        "step_index": step_index,
        "prose": prose,
        "candidate_id": "c2",
        "authored_rung": "id",
    }
    step.update(extra)
    return step


def _prepare(run: Path, rows: list[dict], steps: list[dict], *, steps_sha256: str | None = "match") -> None:
    run.mkdir(parents=True, exist_ok=True)
    source = run / "sources"
    source.mkdir()
    (source / "observe-0001.xml").write_text(STUDIO_FIXTURE_XML, encoding="utf-8")
    jsonl = run / "author-steps.jsonl"
    _write_jsonl(jsonl, rows)
    _write_json(run / "author-plan.json", {"steps": steps})
    meta = {"script_path": "flow.py", "status": "draft"}
    if steps_sha256 == "match":
        meta["steps_sha256"] = hashlib.sha256(jsonl.read_bytes()).hexdigest()
    elif steps_sha256 is not None:
        meta["steps_sha256"] = steps_sha256
    _write_json(run / "author-meta.json", meta)
    _write_json(
        run / "intake.json",
        {
            "run_id": run.name,
            "test_source": {"kind": "prose", "path": str(run / "prose.md")},
            "target": {
                "app_path": "/tmp/fixture-app-do-not-embed",
                "build": {"tree_sha256": "a" * 64},
            },
            "credentials": {"env_path": str(run / "missing.env")},
            "provision": {"status": "ready"},
        },
    )


def _refuse_case(run: Path, label: str) -> None:
    before = _snapshot(run)
    code, out = _invoke(["stamp", "--run-dir", str(run)])
    payload = _one_object(out)
    _expect(
        code == 2
        and payload.get("result") == "refused"
        and _snapshot(run) == before
        and json.loads((run / "author-meta.json").read_text(encoding="utf-8")).get("status") != "authored"
        and not (run / "flow.py").exists(),
        f"{label} must exit 2, write no flow.py, and leave status unauthored, code={code} out={out!r}",
    )


def _selftest_refusals() -> None:
    source = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    banned = {"urllib", "socket", "appium", "author_observe_act"}
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module.split(".")[0])
    _expect(banned.isdisjoint(found), f"stamp must not import {sorted(banned & found)}")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        missing = root / "missing-jsonl"
        missing.mkdir()
        _write_json(missing / "author-meta.json", {"status": "draft", "script_path": "flow.py"})
        _write_json(missing / "author-plan.json", {"steps": [_plan_step()]})
        _refuse_case(missing, "missing jsonl")

        mismatch = root / "hash-mismatch"
        _prepare(mismatch, [_observe(), _act()], [_plan_step()], steps_sha256="0" * 64)
        _refuse_case(mismatch, "steps_sha256 mismatch")

        no_act = root / "plan-without-act"
        _prepare(no_act, [_observe(), _act(step_index=1)], [_plan_step(step_index=1), _plan_step(step_index=2, prose="second")])
        _refuse_case(no_act, "plan step without a committed act")

        no_plan = root / "act-without-plan"
        _prepare(
            no_plan,
            [_observe(), _act(step_index=1), _act(step_index=2)],
            [_plan_step(step_index=1)],
        )
        _refuse_case(no_plan, "committed act without a plan step")

        empty = root / "empty"
        _prepare(empty, [_observe()], [])
        _refuse_case(empty, "empty merged steps")

        secret = root / "secret-prose"
        _prepare(secret, [_observe(), _act()], [_plan_step(prose="password=hunter2")])
        _refuse_case(secret, "secret-like prose")

        both = root / "type-both"
        _prepare(
            both,
            [_observe(), _act(gesture="type")],
            [_plan_step(prose="type a title", text="hello", text_env="SAMPLE_KEY")],
        )
        _refuse_case(both, "type step with text and text_env")

        neither = root / "type-neither"
        _prepare(neither, [_observe(), _act(gesture="type")], [_plan_step(prose="type a title")])
        _refuse_case(neither, "type step with neither text nor text_env")

        env_only = root / "type-env"
        _prepare(
            env_only,
            [_observe(), _act(gesture="type", text_input_redacted="[typed]")],
            [_plan_step(prose="type a title", text_env="SAMPLE_KEY")],
        )
        code, out = _invoke(["stamp", "--run-dir", str(env_only)])
        payload = _one_object(out)
        _expect(
            code == 0 and payload.get("result") == "ok" and payload.get("reason") != "type_step",
            f"a type step with only text_env must not be refused for AC-SA1.4, code={code} out={out!r}",
        )
        _expect(not (env_only / "missing.env").exists(), "stamp must not create or read credentials.env_path")
        script = (env_only / "flow.py").read_text(encoding="utf-8") if (env_only / "flow.py").exists() else ""
        _expect("[typed]" not in script, "the jsonl marker [typed] must not become the characters the script types")


def _structural_expected(candidate_id: str) -> dict:
    import xml.etree.ElementTree as ET

    from ladder_index import (
        candidate_table,
        document_screen_box,
        id_and_text_counts,
        is_visible,
        parse_bounds,
        structural_locator,
    )

    table = candidate_table(STUDIO_FIXTURE_XML)
    index = next(i for i, row in enumerate(table["candidates"]) if row["candidate_id"] == candidate_id)
    root = ET.fromstring(STUDIO_FIXTURE_XML)
    parent_map = {child: parent for parent in root.iter() for child in parent}
    id_counts, _text_counts = id_and_text_counts(root)
    screen = document_screen_box(root)
    screen_area = max(1.0, screen[2] * screen[3])
    elements = []
    for elem in root.iter():
        box = parse_bounds(elem)
        if box is None or box[2] <= 0 or box[3] <= 0 or not is_visible(elem):
            continue
        elements.append((elem, box))
    elem, box = elements[index]
    return structural_locator(elem, parent_map, id_counts, screen_area=screen_area, box=box)


def _selftest_accept() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        invented = root / "invented-selector"
        _prepare(invented, [_observe(), _act()], [_plan_step()])
        plan = json.loads((invented / "author-plan.json").read_text(encoding="utf-8"))
        plan["steps"][0]["selector"] = {"kind": "id", "node_id": "floatingCreateButton"}
        _write_json(invented / "author-plan.json", plan)
        _refuse_case(invented, "plan selector object")

        weaker = root / "weaker-rung"
        _prepare(
            weaker,
            [_observe(), _act(authored_rung="text")],
            [_plan_step(authored_rung="text")],
        )
        _refuse_case(weaker, "weaker rung")

        blind = root / "vision-missing"
        _prepare(
            blind,
            [_observe(), _act(candidate_id="c12", authored_rung="vision_crop")],
            [_plan_step(candidate_id="c12", authored_rung="vision_crop", prose="tap the canvas")],
        )
        _refuse_case(blind, "vision act without vision_crop")

        disagree = root / "server-disagree"
        _prepare(
            disagree,
            [_observe(), _act(server_check="select 1")],
            [_plan_step(server_check="not_checked")],
        )
        _refuse_case(disagree, "disagreeing server_check")

        missing_pair = root / "missing-pair"
        _prepare(
            missing_pair,
            [_observe(), _act(completion_claim=True)],
            [_plan_step(completion_claim=True)],
        )
        _refuse_case(missing_pair, "completion claim without its pair")

        bad_query = root / "bad-precondition"
        _prepare(
            bad_query,
            [_observe(), _act()],
            [_plan_step(precondition_query="no-such-row")],
        )
        _refuse_case(bad_query, "precondition query off the observe")

        accepted = root / "accepted-id"
        _prepare(accepted, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(accepted)])
        payload = _one_object(out)
        ir_path = accepted / "author-ir.json"
        ir = json.loads(ir_path.read_text(encoding="utf-8"))
        meta = json.loads((accepted / "author-meta.json").read_text(encoding="utf-8"))
        _expect(
            code == 0
            and payload.get("result") == "ok"
            and ir["steps"][0]["selector"] == {"kind": "id", "node_id": "floatingCreateButton"}
            and meta.get("status") != "authored",
            f"floatingCreateButton must stamp an id selector, code={code} out={out!r} ir={ir!r}",
        )
        _expect(
            meta.get("ir_sha256") == hashlib.sha256(ir_path.read_bytes()).hexdigest(),
            f"ir_sha256 must be the author-ir.json bytes, meta={meta!r}",
        )
        _expect(
            meta.get("script_stamped_by") == "author_stamp"
            and "stamped_by" not in meta
            and "steps_authored" not in meta
            and "started_at" not in meta
            and "finished_at" not in meta
            and "duration_s" not in meta,
            f"stamp must record script_stamped_by and leave finalize clocks unset, meta={meta!r}",
        )

        typed_run = root / "text-env"
        _prepare(
            typed_run,
            [_observe(), _act(gesture="type")],
            [_plan_step(text_env="SAMPLE_KEY")],
        )
        code, out = _invoke(["stamp", "--run-dir", str(typed_run)])
        typed_script = (typed_run / "flow.py").read_text(encoding="utf-8")
        _expect(
            code == 0 and "SAMPLE_KEY" in typed_script and "[typed]" not in typed_script,
            f"a text_env script must contain the key name and not the redacted placeholder, code={code} out={out!r}",
        )

        photo = root / "structural-photo"
        _prepare(
            photo,
            [_observe(), _act(candidate_id="c6", authored_rung="structural")],
            [_plan_step(candidate_id="c6", authored_rung="structural", prose="tap the first photo")],
        )
        code, out = _invoke(["stamp", "--run-dir", str(photo)])
        ir = json.loads((photo / "author-ir.json").read_text(encoding="utf-8"))
        selector = ir["steps"][0]["selector"]
        expected = _structural_expected("c6")
        _expect(
            code == 0
            and selector.get("kind") == "structural"
            and selector.get("parent_id") == expected["parent_id"]
            and selector.get("parent_type") == expected["parent_type"]
            and selector.get("child_type") == expected["child_type"]
            and selector.get("index") == expected["index"],
            f"structural selector must be re-derived, got {selector!r} expected {expected!r} out={out!r}",
        )

        kept = root / "not-checked"
        _prepare(
            kept,
            [_observe(), _act()],
            [_plan_step(server_check="not_checked")],
        )
        code, out = _invoke(["stamp", "--run-dir", str(kept)])
        ir = json.loads((kept / "author-ir.json").read_text(encoding="utf-8"))
        _expect(
            code == 0 and ir["steps"][0].get("server_check") == "not_checked",
            f"server_check not_checked must round-trip into the IR, code={code} ir={ir!r} out={out!r}",
        )

        departed = root / "departed"
        _prepare(
            departed,
            [_observe(), _act(settle_outcome="departed"), _observe(2, "observe-0002.xml")],
            [_plan_step(arrival_query="publishedNotice")],
        )
        (departed / "sources" / "observe-0002.xml").write_text(_after_tap_xml(), encoding="utf-8")
        code, out = _invoke(["stamp", "--run-dir", str(departed)])
        ir = json.loads((departed / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {}
        _expect(
            code == 0
            and (departed / "flow.py").is_file()
            and ir["steps"][0]["selector"] == {"kind": "id", "node_id": "floatingCreateButton"},
            f"a departed commit with an arrival anchor must stamp from the observe source, code={code} out={out!r} ir={ir!r}",
        )

        missing_count = root / "departed-no-count"
        bare_act = _act(settle_outcome="departed")
        bare_act.pop("match_count")
        _prepare(missing_count, [_observe(), bare_act], [_plan_step()])
        _refuse_case(missing_count, "departed act without match_count")

        null_count = root / "departed-null-count"
        _prepare(
            null_count,
            [_observe(), _act(settle_outcome="departed", match_count=None)],
            [_plan_step()],
        )
        _refuse_case(null_count, "departed act with null match_count")

        lost = root / "departed-unrecoverable"
        _prepare(lost, [_observe(), _act(settle_outcome="departed")], [_plan_step()])
        (lost / "sources" / "observe-0001.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<XCUIElementTypeApplication type="XCUIElementTypeApplication" visible="true"/>\n',
            encoding="utf-8",
        )
        _refuse_case(lost, "departed act whose observe cannot recover the candidate")


def _calls(tree: ast.AST, name: str) -> bool:
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id == name:
            return True
        if isinstance(func, ast.Attribute) and func.attr == name:
            return True
    return False


def _assigned_literal(tree: ast.AST, name: str):
    for node in tree.body if isinstance(tree, ast.Module) else []:
        if not isinstance(node, ast.Assign):
            continue
        if any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
            return ast.literal_eval(node.value)
    return None


def _selftest_emit() -> None:
    app_path = "/tmp/fixture-app-do-not-embed"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        bad = root / "bad-script-path"
        _prepare(bad, [_observe(), _act()], [_plan_step()])
        meta = json.loads((bad / "author-meta.json").read_text(encoding="utf-8"))
        meta["script_path"] = "replay_runtime.py"
        _write_json(bad / "author-meta.json", meta)
        _refuse_case(bad, "script_path replay_runtime.py")

        nested = root / "nested-script-path"
        _prepare(nested, [_observe(), _act()], [_plan_step()])
        meta = json.loads((nested / "author-meta.json").read_text(encoding="utf-8"))
        meta["script_path"] = "sub/flow.py"
        _write_json(nested / "author-meta.json", meta)
        _refuse_case(nested, "script_path with a separator")

        emitted = root / "emitted"
        _prepare(emitted, [_observe(), _act()], [_plan_step(precondition_query="floatingCreateButton")])
        code, out = _invoke(["stamp", "--run-dir", str(emitted)])
        script_path = emitted / "flow.py"
        _expect(code == 0 and script_path.is_file(), f"stamp must write flow.py, code={code} out={out!r}")
        source = script_path.read_text(encoding="utf-8")
        _expect(app_path not in source and str(emitted) not in source, "the script must not embed the app path or the run folder")
        _expect("failure-sources/run-" in source, "failure-source capture must name failure-sources/run-")
        for banned in ("cookie", "session_blob", "logged_in"):
            _expect(banned not in source, f"the script must not mention {banned}")
        tree = ast.parse(source)
        _expect(_calls(tree, "outcome_of") and _calls(tree, "docker_exec_sql"), "the script must call outcome_of and docker_exec_sql")
        _expect(_assigned_literal(tree, "SETUP_STEPS") is not None and _assigned_literal(tree, "STEPS") is not None, "SETUP_STEPS and STEPS must be assigned")
        _expect(
            any(isinstance(node, ast.Constant) and node.value == "setup_steps" for node in ast.walk(tree)),
            "the replay row must carry setup_steps",
        )
        forbidden_defs = {"outcome_of", "evidence_gaps", "redact", "classify_write"}
        forbidden_imports = {"author_observe_act", "author_stamp"}
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                _expect(node.name not in forbidden_defs, f"the script must not define {node.name}")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    _expect(alias.name.split(".")[0] not in forbidden_imports, f"forbidden import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                _expect(node.module.split(".")[0] not in forbidden_imports, f"forbidden import {node.module}")
        guard_ifs = []
        for node in ast.walk(tree):
            if isinstance(node, ast.If) and _calls(node, "guard_status"):
                guard_ifs.append(node)
        _expect(guard_ifs and all(node.orelse == [] for node in guard_ifs), "the emitted guard must call guard_status and have no else")
        guard_def = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "guard_status")
        module = ast.Module(body=[guard_def], type_ignores=[])
        ast.fix_missing_locations(module)
        namespace: dict = {}
        exec(compile(module, "<guard>", "exec"), namespace)
        _expect(namespace["guard_status"](False) == "fail" and namespace["guard_status"](True) != "fail", "guard_status(False) must be fail")
        same_function = False
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            segment = ast.get_source_segment(source, node) or ""
            if "SETUP_STEPS" in segment and "reset_script" in segment:
                same_function = True
        _expect(same_function, "setup steps must sit in the same function as the fresh install")


def _selftest_lint() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "lint-run"
        _prepare(run, [_observe(), _act()], [_plan_step(prose="tap create")])
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        _expect(code == 0, f"stamp before lint failed, code={code} out={out!r}")
        script_path = run / "flow.py"
        ir_path = run / "author-ir.json"
        meta_path = run / "author-meta.json"
        original_script = script_path.read_bytes()
        original_ir = ir_path.read_bytes()
        code, out = _invoke(["lint", "--run-dir", str(run)])
        _expect(code == 0, f"lint of a fresh stamp must exit 0, code={code} out={out!r}")

        flipped = bytearray(original_script)
        flipped[20] ^= 1
        script_path.write_bytes(bytes(flipped))
        code, out = _invoke(["lint", "--run-dir", str(run)])
        _expect(code == 2, f"a flipped script byte must make lint exit 2, code={code} out={out!r}")
        script_path.write_bytes(original_script)

        flipped_ir = bytearray(original_ir)
        flipped_ir[20] ^= 1
        ir_path.write_bytes(bytes(flipped_ir))
        code, out = _invoke(["lint", "--run-dir", str(run)])
        _expect(code == 2, f"a flipped IR byte must make lint exit 2, code={code} out={out!r}")
        ir_path.write_bytes(original_ir)

        secret_script = original_script + b'\nNOTE = "password=hunter2"\n'
        script_path.write_bytes(secret_script)
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["script_sha256"] = hashlib.sha256(secret_script).hexdigest()
        _write_json(meta_path, meta)
        code, out = _invoke(["lint", "--run-dir", str(run)])
        _expect(code == 2, f"a secret-like literal must make lint exit 2, code={code} out={out!r}")
        script_path.write_bytes(original_script)

        helper_script = original_script + b"\nimport author_observe_act\n"
        script_path.write_bytes(helper_script)
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["script_sha256"] = hashlib.sha256(helper_script).hexdigest()
        _write_json(meta_path, meta)
        code, out = _invoke(["lint", "--run-dir", str(run)])
        _expect(code == 2, f"a forbidden import must make lint exit 2, code={code} out={out!r}")
        script_path.write_bytes(original_script)
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["script_sha256"] = hashlib.sha256(original_script).hexdigest()
        _write_json(meta_path, meta)

        renamed = original_script.replace(b"outcome_of", b"outcome_xx")
        script_path.write_bytes(renamed)
        meta["script_sha256"] = hashlib.sha256(renamed).hexdigest()
        _write_json(meta_path, meta)
        code, out = _invoke(["lint", "--run-dir", str(run)])
        _expect(code == 2, f"a script that does not call outcome_of must make lint exit 2, code={code} out={out!r}")
        script_path.write_bytes(original_script)
        meta["script_sha256"] = hashlib.sha256(original_script).hexdigest()
        _write_json(meta_path, meta)

        plan = json.loads((run / "author-plan.json").read_text(encoding="utf-8"))
        plan["steps"][0]["prose"] = "tap the create control"
        _write_json(run / "author-plan.json", plan)
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        restamped = json.loads(meta_path.read_text(encoding="utf-8"))
        _expect(
            code == 0
            and restamped["script_sha256"] != hashlib.sha256(original_script).hexdigest()
            and restamped["ir_sha256"] != hashlib.sha256(original_ir).hexdigest()
            and restamped["script_sha256"] == hashlib.sha256(script_path.read_bytes()).hexdigest()
            and restamped["ir_sha256"] == hashlib.sha256(ir_path.read_bytes()).hexdigest(),
            f"a re-stamp must replace both hashes, code={code} out={out!r} meta={restamped!r}",
        )
        kept_script = script_path.read_bytes()
        kept_ir = ir_path.read_bytes()
        kept_hashes = (restamped["script_sha256"], restamped["ir_sha256"])
        plan["steps"][0]["candidate_id"] = "c999"
        _write_json(run / "author-plan.json", plan)
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        after = json.loads(meta_path.read_text(encoding="utf-8"))
        _expect(
            code == 2
            and script_path.read_bytes() == kept_script
            and ir_path.read_bytes() == kept_ir
            and (after["script_sha256"], after["ir_sha256"]) == kept_hashes,
            f"a failed re-stamp must leave the previous bytes, code={code} out={out!r}",
        )


def _selftest_profile() -> None:
    repo = _git_root()
    _expect(repo is not None, "the workspace checkout must be findable from this file")
    probe = repo / "sa14-probe.json"
    steps = [
        {"authored_rung": "id", "candidate_id": "c2", "gesture": "tap", "prose": "open the form"},
        {"authored_rung": "text", "candidate_id": "c4", "gesture": "type", "prose": "enter the name", "text_env": "SAMPLE_KEY"},
    ]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            steps_path = root / "steps.json"
            _write_json(steps_path, steps)
            code, out = _invoke([
                "pin-login",
                "--destination", str(probe),
                "--tree-sha256", "a" * 64,
                "--steps", str(steps_path),
                "--subjects-root", str(root / "subjects"),
            ])
            _expect(code == 2 and not probe.exists(), f"a destination under the repo root must write nothing, code={code} out={out!r}")
    finally:
        if probe.exists():
            probe.unlink()

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subjects = root / "subjects"
        subjects.mkdir()
        steps_path = root / "steps.json"
        _write_json(steps_path, steps)
        outside = root / "outside" / "profile.json"
        code, out = _invoke([
            "pin-login",
            "--destination", str(outside),
            "--tree-sha256", "a" * 64,
            "--steps", str(steps_path),
            "--subjects-root", str(subjects),
        ])
        _expect(code == 2 and not outside.exists(), f"a destination outside the subjects root must write nothing, code={code} out={out!r}")

        secret_steps = root / "secret-steps.json"
        _write_json(secret_steps, [{"gesture": "tap", "prose": "password=hunter2"}])
        secret_dest = subjects / "secret.json"
        code, out = _invoke([
            "pin-login",
            "--destination", str(secret_dest),
            "--tree-sha256", "a" * 64,
            "--steps", str(secret_steps),
            "--subjects-root", str(subjects),
        ])
        _expect(code == 2 and not secret_dest.exists(), f"a secret-like step must write no profile, code={code} out={out!r}")

        typed = root / "typed-steps.json"
        _write_json(typed, [{"gesture": "type", "prose": "enter the name", "text": "hello"}])
        typed_dest = subjects / "typed.json"
        code, out = _invoke([
            "pin-login",
            "--destination", str(typed_dest),
            "--tree-sha256", "a" * 64,
            "--steps", str(typed),
            "--subjects-root", str(subjects),
        ])
        _expect(code == 2 and not typed_dest.exists(), f"a type step without text_env must write no profile, code={code} out={out!r}")

        # F35 (AC-AS14.2): stamp refuses a profile row that carries `kind`, so pinning one writes no profile.
        for name, kind in (("assist", "assist"), ("null", None)):
            kinds = root / f"kind-{name}-steps.json"
            _write_json(kinds, [*steps, {"authored_rung": "id", "candidate_id": "c2", "gesture": "tap", "prose": "close the tip", "kind": kind}])
            kind_dest = subjects / f"kind-{name}.json"
            code, out = _invoke([
                "pin-login",
                "--destination", str(kind_dest),
                "--tree-sha256", "a" * 64,
                "--steps", str(kinds),
                "--subjects-root", str(subjects),
            ])
            _expect(code == 2 and _one_object(out).get("reason") == "kind" and not kind_dest.exists(),
                    f"AC-AS14.2: a step that carries kind ({kind!r}) must write no profile, code={code} out={out!r}")

        dest = subjects / "login.json"
        code, out = _invoke([
            "pin-login",
            "--destination", str(dest),
            "--tree-sha256", "a" * 64,
            "--steps", str(steps_path),
            "--subjects-root", str(subjects),
        ])
        profile = json.loads(dest.read_text(encoding="utf-8"))
        bundle = hashlib.sha256((Path(__file__).resolve().parent / "replay_runtime.py").read_bytes()).hexdigest()
        _expect(
            code == 0
            and profile["runtime_sha256"] == bundle
            and profile["tree_sha256"] == "a" * 64
            and profile["steps"] == steps
            and profile["ir_sha256"] == hashlib.sha256(canonical_bytes(steps)).hexdigest()
            and "password=hunter2" not in dest.read_text(encoding="utf-8"),
            f"pin-login must record the steps hash and the bundle runtime, code={code} out={out!r} profile={profile!r}",
        )

        run = root / "profile-hit"
        _prepare(run, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(run), "--profile", str(dest)])
        script = (run / "flow.py").read_text(encoding="utf-8")
        tree = ast.parse(script)
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        _expect(
            code == 0
            and len(_assigned_literal(tree, "SETUP_STEPS")) == len(steps)
            and len(_assigned_literal(tree, "STEPS")) == 1
            and meta["login_profile_sha256"] == hashlib.sha256(dest.read_bytes()).hexdigest()
            and profile["ir_sha256"] != meta["login_profile_sha256"],
            f"a matching profile must expand setup steps, code={code} out={out!r} meta={meta!r}",
        )

        broken_runtime = json.loads(dest.read_text(encoding="utf-8"))
        broken_runtime["runtime_sha256"] = "0" * 64
        runtime_path = subjects / "broken-runtime.json"
        runtime_path.write_bytes(canonical_bytes(broken_runtime))
        runtime_run = root / "broken-runtime"
        _prepare(runtime_run, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(runtime_run), "--profile", str(runtime_path)])
        payload = _one_object(out)
        _expect(
            code == 2
            and str(payload.get("reason", "")).startswith("login_profile_miss:")
            and not (runtime_run / "flow.py").exists(),
            f"a broken runtime_sha256 must be login_profile_miss, code={code} out={out!r}",
        )

        broken_steps = json.loads(dest.read_text(encoding="utf-8"))
        broken_steps["ir_sha256"] = "0" * 64
        steps_path = subjects / "broken-steps.json"
        steps_path.write_bytes(canonical_bytes(broken_steps))
        steps_run = root / "broken-steps"
        _prepare(steps_run, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(steps_run), "--profile", str(steps_path)])
        payload = _one_object(out)
        _expect(
            code == 2
            and str(payload.get("reason", "")).startswith("login_profile_miss:")
            and not (steps_run / "flow.py").exists(),
            f"a broken steps hash must be login_profile_miss, code={code} out={out!r}",
        )

        flipped = json.loads(dest.read_text(encoding="utf-8"))
        flipped["tree_sha256"] = "b" * 64
        flipped_path = subjects / "flipped.json"
        _write_json(flipped_path, flipped)
        missed = root / "profile-miss"
        _prepare(missed, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(missed), "--profile", str(flipped_path)])
        payload = _one_object(out)
        _expect(
            code == 2
            and str(payload.get("reason", "")).startswith("login_profile_miss:")
            and not (missed / "flow.py").exists(),
            f"a flipped tree hash must be login_profile_miss and write no script, code={code} out={out!r}",
        )

        plain = root / "no-profile"
        _prepare(plain, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(plain)])
        plain_meta = json.loads((plain / "author-meta.json").read_text(encoding="utf-8"))
        plain_tree = ast.parse((plain / "flow.py").read_text(encoding="utf-8"))
        _expect(
            code == 0
            and plain_meta["login_profile_sha256"] is None
            and len(_assigned_literal(plain_tree, "STEPS")) == 1,
            f"omitting the profile must leave login_profile_sha256 null, code={code} out={out!r} meta={plain_meta!r}",
        )


def _selftest_substitution() -> None:
    """A setup string that contains the steps token must survive as data.

    The old chained replace rewrote that token inside the setup literal, so the
    emitted module was not the IR and could replace a previously valid script.
    """
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        run = root / "token-run"
        _prepare(run, [_observe(), _act()], [_plan_step(prose="tap create")])
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        _expect(code == 0, f"the first stamp must write a parsable script, code={code} out={out!r}")
        good = (run / "flow.py").read_bytes()
        ast.parse(good.decode("utf-8"))
        token = "__LDATM_STEPS__"
        profile_steps = [
            {
                "authored_rung": "id",
                "candidate_id": "c2",
                "gesture": "tap",
                "prose": f"keep {token} literal",
            }
        ]
        bundle = Path(__file__).resolve().parent / "replay_runtime.py"
        profile = {
            "ir_sha256": hashlib.sha256(canonical_bytes(profile_steps)).hexdigest(),
            "runtime_sha256": hashlib.sha256(bundle.read_bytes()).hexdigest(),
            "steps": profile_steps,
            "tree_sha256": "a" * 64,
        }
        profile_path = root / "profile.json"
        profile_path.write_bytes(canonical_bytes(profile))
        code, out = _invoke(["stamp", "--run-dir", str(run), "--profile", str(profile_path)])
        script_path = run / "flow.py"
        script = script_path.read_text(encoding="utf-8")
        tree = ast.parse(script)
        ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8"))
        _expect(
            code == 0
            and _assigned_literal(tree, "SETUP_STEPS") == ir["setup_steps"] == profile_steps
            and _assigned_literal(tree, "STEPS") == ir["steps"]
            and token in _assigned_literal(tree, "SETUP_STEPS")[0]["prose"],
            f"SETUP_STEPS and STEPS must equal the IR, code={code} out={out!r}",
        )
        _expect(
            script_path.read_bytes() != good and ast.parse(script_path.read_text(encoding="utf-8")) is not None,
            "a token in setup must not replace a good script with an unparsable module",
        )

        lint_run = root / "lint-assignments"
        _prepare(lint_run, [_observe(), _act()], [_plan_step(prose="tap create")])
        code, out = _invoke(["stamp", "--run-dir", str(lint_run)])
        _expect(code == 0, f"stamp before the assignment lint failed, code={code} out={out!r}")
        script_path = lint_run / "flow.py"
        meta_path = lint_run / "author-meta.json"
        source = script_path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        rewritten = source.replace(repr(_assigned_literal(tree, "STEPS")), repr([{"prose": "hand edit"}]), 1)
        script_path.write_text(rewritten, encoding="utf-8")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["script_sha256"] = hashlib.sha256(script_path.read_bytes()).hexdigest()
        _write_json(meta_path, meta)
        code, out = _invoke(["lint", "--run-dir", str(lint_run)])
        _expect(
            code == 2 and ast.parse(rewritten) is not None,
            f"lint must reject a script whose assignments are not the IR, code={code} out={out!r}",
        )


class _GestureElement:
    def __init__(self, name: str) -> None:
        self.name = name
        self.clicked = False
        self.keys = None

    def click(self) -> None:
        self.clicked = True

    def send_keys(self, text) -> None:
        self.keys = text


class _GestureDriver:
    def __init__(self, elements) -> None:
        self._elements = elements
        self.finds: list[tuple[str, str]] = []
        self.scripts: list[tuple] = []

    def find_element(self, by, value):
        self.finds.append((by, value))
        found = self._elements(by, value) if callable(self._elements) else list(self._elements)
        if len(found) != 1:
            raise LookupError(value)
        return found[0]

    def find_elements(self, by, value):
        self.finds.append((by, value))
        found = self._elements(by, value) if callable(self._elements) else list(self._elements)
        return list(found)

    def execute_script(self, script, payload):
        self.scripts.append((script, payload))


def _load_emitted(script_path: Path, runtime):
    import types

    saved = {name: sys.modules.get(name) for name in ("appium", "appium.webdriver", "appium.options", "appium.options.ios", "replay_runtime")}
    appium = types.ModuleType("appium")
    webdriver_mod = types.ModuleType("appium.webdriver")
    options_mod = types.ModuleType("appium.options")
    ios_mod = types.ModuleType("appium.options.ios")

    class XCUITestOptions:
        pass

    ios_mod.XCUITestOptions = XCUITestOptions
    appium.webdriver = webdriver_mod
    sys.modules["appium"] = appium
    sys.modules["appium.webdriver"] = webdriver_mod
    sys.modules["appium.options"] = options_mod
    sys.modules["appium.options.ios"] = ios_mod
    sys.modules["replay_runtime"] = runtime
    namespace = {"__name__": "emitted_flow", "__file__": str(script_path)}
    try:
        exec(compile(script_path.read_text(encoding="utf-8"), str(script_path), "exec"), namespace)
    finally:
        for name, module in saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
    return namespace


def _selftest_gestures() -> None:
    """Execute the emitted gesture branches. Parsing the AST is not enough."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "gestures"
        _prepare(run, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        _expect(code == 0, f"gesture fixture must stamp, code={code} out={out!r}")
        import replay_runtime as real_runtime

        namespace = _load_emitted(run / "flow.py", real_runtime)
        perform = namespace["perform_step"]
        element = _GestureElement("create")
        intake = {"credentials": {"env_path": str(run / "missing.env")}}

        text_driver = _GestureDriver(lambda _by, _value: [element])
        text_record = perform(
            {
                "authored_rung": "text",
                "gesture": "tap",
                "min_polls": 1,
                "deadline_s": 0,
                "selector": {"kind": "text", "text": "Create"},
            },
            intake,
            text_driver,
        )
        text_query = text_driver.finds[0][1] if text_driver.finds else ""
        _expect(
            element.clicked
            and text_record.get("missed") is not True
            and text_record.get("amber") is False
            and text_query != "Create"
            and 'label == "Create"' in text_query,
            f"text must tap a quoted label predicate, finds={text_driver.finds!r} record={text_record!r}",
        )

        structural = _GestureDriver(lambda _by, _value: [element])
        element.clicked = False
        structural_record = perform(
            {
                "authored_rung": "structural",
                "gesture": "tap",
                "min_polls": 1,
                "deadline_s": 0,
                "selector": {
                    "kind": "structural",
                    "parent_id": "PhotosGrid",
                    "parent_type": "XCUIElementTypeCollectionView",
                    "child_type": "XCUIElementTypeImage",
                    "index": 0,
                },
            },
            intake,
            structural,
        )
        chain = structural.finds[0][1] if structural.finds else ""
        _expect(
            element.clicked
            and structural_record.get("missed") is not True
            and "PhotosGrid" in chain
            and "XCUIElementTypeCollectionView" in chain
            and "XCUIElementTypeImage" in chain
            and "[1]" in chain,
            f"structural must use parent, type, and index, finds={structural.finds!r}",
        )

        offset = _GestureDriver(lambda _by, _value: [])
        offset_record = perform(
            {
                "authored_rung": "offset+under-tap",
                "gesture": "tap",
                "min_polls": 1,
                "deadline_s": 0,
                "selector": {"kind": "offset+under-tap", "bounds": {"x": 10, "y": 20, "width": 30, "height": 40}},
            },
            intake,
            offset,
        )
        _expect(
            offset.scripts == [("mobile: tap", {"x": 25, "y": 40})]
            and offset_record.get("missed") is not True
            and offset_record.get("amber") is real_runtime.weaker("offset+under-tap", "offset+under-tap"),
            f"offset must tap the bounds center, scripts={offset.scripts!r} record={offset_record!r}",
        )

        vision = _GestureDriver(lambda _by, _value: [])
        vision_record = perform(
            {
                "authored_rung": "vision_crop",
                "gesture": "tap",
                "min_polls": 1,
                "deadline_s": 0,
                "selector": {"kind": "vision_crop", "path": "crop.png"},
            },
            intake,
            vision,
        )
        _expect(
            vision_record.get("missed") is True and vision.scripts == [],
            f"vision geometry is not in the payload, so the gesture must not report success, record={vision_record!r}",
        )

        def scroll_on(selector, rect):
            row = _GestureElement("row")
            row.rect = rect
            device = _GestureDriver(lambda _by, _value: [row])
            device.get_window_size = lambda: {"width": 393, "height": 852}
            record = perform(
                {"authored_rung": selector["kind"], "gesture": "scroll", "min_polls": 1, "deadline_s": 0, "selector": selector},
                intake,
                device,
            )
            return record, device.scripts, row.clicked

        tall = {"x": 0, "y": 340, "width": 393, "height": 657}
        drag = scroll_drag({"x": 0, "y": 340, "width": 393, "height": 512})
        for selector in ({"kind": "id", "node_id": "PhotosGrid"}, {"kind": "offset+under-tap", "bounds": tall}):
            record, scripts, clicked = scroll_on(selector, tall)
            _expect(
                record.get("missed") is False and clicked is False and scripts == [(SCROLL_SCRIPT, drag)],
                f"AC-OA5.6: replay makes the drag authoring made, record={record!r} scripts={scripts!r}",
            )
        record, scripts, _clicked = scroll_on({"kind": "id", "node_id": "Row"}, dict(tall, height=40))
        _expect(
            record.get("missed") is True and scripts == [],
            f"AC-OA5.6: a row too short to scroll is a miss and no gesture, record={record!r} scripts={scripts!r}",
        )

        polls = {"count": 0}

        def _polled(_by, _value):
            polls["count"] += 1
            return [element]

        element.clicked = False
        poll_driver = _GestureDriver(_polled)
        poll_record = perform(
            {
                "authored_rung": "id",
                "gesture": "tap",
                "min_polls": 2,
                "deadline_s": 5,
                "selector": {"kind": "id", "node_id": "floatingCreateButton"},
            },
            intake,
            poll_driver,
        )
        _expect(
            polls["count"] >= 2 and element.clicked and poll_record.get("missed") is not True,
            f"min_polls must be read before the tap, polls={polls['count']} record={poll_record!r}",
        )

        missed = _GestureDriver(lambda _by, _value: [])
        missed_record = perform(
            {
                "authored_rung": "id",
                "gesture": "tap",
                "min_polls": 1,
                "deadline_s": 0,
                "selector": {"kind": "id", "node_id": "floatingCreateButton"},
            },
            intake,
            missed,
        )
        _expect(
            missed_record.get("missed") is True,
            f"a missed find must not look like a successful gesture, record={missed_record!r}",
        )


def _selftest_query_guard() -> None:
    """The precondition guard matches a row on the current page, not a substring."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "guard"
        _prepare(
            run,
            [_observe(), _act()],
            [_plan_step(precondition_query="floatingCreateButton")],
        )
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        _expect(code == 0, f"guard fixture must stamp, code={code} out={out!r}")
        import replay_runtime as real_runtime

        namespace = _load_emitted(run / "flow.py", real_runtime)
        present = namespace["query_present"]
        rows = candidate_table(STUDIO_FIXTURE_XML)["candidates"]
        _expect(
            present(STUDIO_FIXTURE_XML, rows[0]["candidate_id"]) is True
            and present(STUDIO_FIXTURE_XML, "floatingCreateButton") is True
            and present(STUDIO_FIXTURE_XML, "Create") is True
            and present(STUDIO_FIXTURE_XML, "floating") is False,
            "a query must be a row identity, not a substring of the page XML",
        )
        intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
        intake["target"]["reset_script"] = "/usr/bin/true"
        _write_json(run / "intake.json", intake)
        element = _GestureElement("create")
        events = []

        class _PageDriver(_GestureDriver):
            @property
            def page_source(self):
                events.append("page")
                return STUDIO_FIXTURE_XML

            def find_elements(self, by, value):
                events.append("find")
                self.finds.append((by, value))
                return [element]

        namespace["build_driver"] = lambda _intake: _PageDriver(lambda _by, _value: [element])
        namespace["replay_once"](1)
        _expect(
            events[:2] == ["page", "find"],
            f"the guard must read the current page before the gesture, events={events!r}",
        )


class _RecordingRuntime:
    def __init__(self, result) -> None:
        import replay_runtime as real_runtime

        self._real = real_runtime
        self.sql = []
        self.result = result
        self.evidence = None
        self.steps = None

    def __getattr__(self, name):
        return getattr(self._real, name)

    def docker_exec_sql(self, *args, **kwargs):
        self.sql.append(args)
        return self.result

    def honest(self, value, checked):
        return self._real.honest(value, checked)

    def weaker(self, *args, **kwargs):
        return self._real.weaker(*args, **kwargs)

    def outcome_of(self, records, evidence, steps=None, review=None, verify_token=None):
        self.evidence = evidence
        self.steps = steps
        return self._real.outcome_of(records, evidence, steps=steps, review=review, verify_token=verify_token)

    def evidence_gaps(self, records, evidence):
        return self._real.evidence_gaps(records, evidence)

    def classify_write(self, evidence):
        return self._real.classify_write(evidence)

    def redact(self, text, secrets, basic_pairs=None):
        return self._real.redact(text, secrets, basic_pairs=basic_pairs)


def _selftest_write_claim() -> None:
    """A write claim is visible to outcome_of and post_created comes from the server."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "write"
        _prepare(
            run,
            [
                _observe(),
                _act(finished_query="publishedNotice", write_claim=True, server_check="select 1"),
                _observe(2, "observe-0002.xml"),
            ],
            [_plan_step(finished_query="publishedNotice", write_claim=True, server_check="select 1")],
        )
        (run / "sources" / "observe-0002.xml").write_text(_after_tap_xml(), encoding="utf-8")
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        _expect(code == 0, f"write fixture must stamp, code={code} out={out!r}")
        intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
        intake["target"]["reset_script"] = "/usr/bin/true"
        _write_json(run / "intake.json", intake)
        created = type("SqlResult", (), {"returncode": 0, "stdout": "1\n"})()
        runtime = _RecordingRuntime(created)
        namespace = _load_emitted(run / "flow.py", runtime)
        element = _GestureElement("create")

        class _PageDriver(_GestureDriver):
            @property
            def page_source(self):
                return _after_tap_xml()

            def find_elements(self, by, value):
                self.finds.append((by, value))
                return [element]

        namespace["build_driver"] = lambda _intake: _PageDriver(lambda _by, _value: [element])
        result, cause, _row = namespace["replay_once"](1)
        wrote = [step for step in (runtime.steps or []) if step.get("kind") == "write"]
        _expect(
            result == "pass"
            and cause is None
            and len(runtime.sql) == 1
            and runtime.evidence.get("post_created") is True
            and len(wrote) == 1,
            f"a server row must be a true post_created on a write the oracle can see, result={result!r} cause={cause!r} sql={runtime.sql!r} evidence={runtime.evidence!r} steps={runtime.steps!r}",
        )

        runtime.sql.clear()
        runtime.result = type("SqlResult", (), {"returncode": 0, "stdout": ""})()
        absent = {"post_created": None, "terminal_signal_defined": False, "success_signal_observed": False}
        namespace["note_evidence"](
            {"write_claim": True, "server_check": "not_checked"},
            absent,
            STUDIO_FIXTURE_XML,
            intake,
        )
        _expect(
            runtime.sql == [] and absent.get("post_created") is None,
            f"not_checked must skip the database and stay unevaluated, evidence={absent!r} sql={runtime.sql!r}",
        )


def _selftest_build_driver() -> None:
    """The stamped script's device session binds the driver's agent to 127.0.0.1 (owner's decision of 2026-12-21,
    spec ldatm-console AC-CN0.15). Its build_driver runs against stand-ins and the capabilities it sends are read."""
    import types

    sent: dict = {}

    class _Options:
        def __init__(self) -> None:
            object.__setattr__(self, "caps", {})

        def __setattr__(self, name: str, value: object) -> None:
            self.caps[name] = value

        def set_capability(self, name: str, value: object) -> "_Options":
            self.caps[name] = value
            return self

    def _remote(url: str, options: _Options) -> str:
        sent.update(options.caps)
        sent["appium_url"] = url
        return "selftest-driver"

    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "build-driver"
        _prepare(run, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        _expect(code == 0, f"build_driver fixture must stamp, code={code} out={out!r}")
        import replay_runtime as real_runtime

        namespace = _load_emitted(run / "flow.py", real_runtime)
        namespace["XCUITestOptions"] = _Options
        namespace["webdriver"] = types.SimpleNamespace(Remote=_remote)
        target = {"device_name": "iPhone 16", "udid": "UDID-SELFTEST", "app_path": "/tmp/fixture-app.app", "appium_url": "http://127.0.0.1:4723"}
        driver = namespace["build_driver"]({"target": target})
        _expect(driver == "selftest-driver", f"build_driver must return the session webdriver.Remote opens, got {driver!r}")
        _expect(
            sent.get("appium:wdaBindingIP") == "127.0.0.1",
            f"the stamped script must send appium:wdaBindingIP 127.0.0.1, got {sent!r}",
        )
        _expect(
            sent.get("platform_name") == "iOS"
            and sent.get("automation_name") == "XCUITest"
            and sent.get("device_name") == "iPhone 16"
            and sent.get("udid") == "UDID-SELFTEST"
            and sent.get("app") == "/tmp/fixture-app.app"
            and sent.get("appium_url") == "http://127.0.0.1:4723",
            f"the stamped script must still send its other capabilities, got {sent!r}",
        )


def _selftest_collection() -> None:
    """A collection claim feeds outcome_of the image-cell count inside the block."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "collection"
        _prepare(run, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        _expect(code == 0, f"collection fixture must stamp, code={code} out={out!r}")
        import replay_runtime as real_runtime

        namespace = _load_emitted(run / "flow.py", real_runtime)
        evidence = {
            "terminal_signal_defined": False,
            "success_signal_observed": False,
            "post_created": None,
            "session_crash": False,
        }
        namespace["note_evidence"](
            {
                "finished_query": "floatingCreateButton",
                "expected_count": 4,
                "end_state_block_query": "PhotosGrid",
            },
            evidence,
            STUDIO_FIXTURE_XML,
            {},
        )
        record = [{"authored_rung": "id", "resolving_rung": "id", "amber": False}]
        result, cause = real_runtime.outcome_of(record, evidence, steps=[])
        _expect(
            evidence.get("end_state_block_present") is True
            and evidence.get("end_state_image_cells") == 4
            and result == "pass"
            and cause is None,
            f"four visible image cells inside PhotosGrid must pass, evidence={evidence!r} result={result!r} cause={cause!r}",
        )
        short = dict(evidence, expected_count=5)
        short_result, _short_cause = real_runtime.outcome_of(record, short, steps=[])
        _expect(short_result == "fail", f"more cells than the page holds must fail, result={short_result!r}")


def _selftest_sticky_signal() -> None:
    """An earlier absent terminal signal stays failed when a later query is present."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "sticky"
        _prepare(run, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        _expect(code == 0, f"sticky fixture must stamp, code={code} out={out!r}")
        import replay_runtime as real_runtime

        namespace = _load_emitted(run / "flow.py", real_runtime)
        evidence = {
            "terminal_signal_defined": False,
            "success_signal_observed": False,
            "post_created": None,
            "session_crash": False,
        }
        namespace["note_evidence"]({"finished_query": "no-such-row"}, evidence, STUDIO_FIXTURE_XML, {})
        namespace["note_evidence"]({"finished_query": "floatingCreateButton"}, evidence, STUDIO_FIXTURE_XML, {})
        record = [{"authored_rung": "id", "resolving_rung": "id", "amber": False}]
        result, cause = real_runtime.outcome_of(record, evidence, steps=[])
        _expect(
            evidence.get("success_signal_observed") is False and result == "fail",
            f"a later finished query must not clear an earlier miss, evidence={evidence!r} result={result!r} cause={cause!r}",
        )


def _selftest_query_fields() -> None:
    """Every query the spec names must be a row when either side sets it."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        finished = root / "finished-off-row"
        _prepare(finished, [_observe(), _act()], [_plan_step(finished_query="no-such-row")])
        _refuse_case(finished, "finished_query off the observe")
        progress = root / "progress-off-row"
        _prepare(progress, [_observe(), _act()], [_plan_step(in_progress_query="no-such-row")])
        _refuse_case(progress, "in_progress_query off the observe")
        block = root / "block-off-row"
        _prepare(block, [_observe(), _act()], [_plan_step(end_state_block_query="no-such-row")])
        _refuse_case(block, "end_state_block_query off the observe")


def _selftest_after_tap() -> None:
    """A completion pair is checked on the screens around its step's tap (AC-SA1.3, CQ-AA16)."""
    claim = {"completion_claim": True, "finished_query": "publishedNotice", "in_progress_query": "dualSave"}
    after = {"observe-0002.xml": _after_tap_xml()}
    cases = {
        "finished on the after-tap observe": (
            [_observe(), _act(), _observe(2, "observe-0002.xml")], [_plan_step(**claim)], after, "stamped"),
        "no after-tap observe": ([_observe(), _act()], [_plan_step(**claim)], {}, "after_tap_observe"),
        "finished already on the step's own observe": (
            [_observe(), _act(), _observe(2, "observe-0002.xml")],
            [_plan_step(**dict(claim, finished_query="floatingCreateButton"))], after, "finished_before_tap"),
        "in-progress still on the after-tap observe": (
            [_observe(), _act(), _observe(2, "observe-0002.xml")],
            [_plan_step(**dict(claim, in_progress_query="floatingCreateButton"))], after, "in_progress_after_tap"),
        "in-progress from an observe between the tap and the after-tap observe": (
            [_observe(), _act(), _observe(2, "observe-0002.xml"), _observe(2, "observe-0003.xml")],
            [_plan_step(**dict(claim, in_progress_query="uploadSpinner"))],
            {"observe-0002.xml": _mid_tap_xml(), "observe-0003.xml": _after_tap_xml()}, "stamped"),
        "an observe after the next committed act is not the after-tap observe": (
            [_observe(), _act(), _observe(2), _act(2), _observe(3, "observe-0002.xml")],
            [_plan_step(**claim), _plan_step(2, prose="tap create again")], after, "finished_query"),
        "the observe before the next committed act is the after-tap observe": (
            [_observe(), _act(), _observe(2, "observe-0002.xml"), _act(2), _observe(3)],
            [_plan_step(**claim), _plan_step(2, prose="tap create again")], after, "stamped"),
        "precondition and block queries stay on the step's own observe": (
            [_observe(), _act(), _observe(2, "observe-0002.xml")],
            [_plan_step(**dict(claim, precondition_query="dualSave", end_state_block_query="dualSave"))],
            after, "stamped"),
    }
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        for number, (label, (rows, steps, sources, want)) in enumerate(cases.items()):
            run = Path(tmp) / f"case-{number}"
            _prepare(run, rows, steps)
            for name, xml in sources.items():
                (run / "sources" / name).write_text(xml, encoding="utf-8")
            before = _snapshot(run)
            code, out = _invoke(["stamp", "--run-dir", str(run)])
            payload = _one_object(out)
            if want == "stamped":
                ok = code == 0
            else:
                ok = (
                    code == 2
                    and payload.get("result") == "refused"
                    and payload.get("reason") == want
                    and _snapshot(run) == before
                )
            if not ok:
                failures.append(f"{label}: want {want}, got code={code} out={out.strip()}")
    _expect(not failures, "completion-pair screens (CQ-AA16):\n  " + "\n  ".join(failures))


def _selftest_check_corrected() -> None:
    """L26: an act names its finished query before the tap. A name that no row of the after-tap screen has is
    corrected by the plan, and every refusal of a step names the step."""
    wrong, right = "Publish", "publishedNotice"
    rows = [_observe(), _act(), _observe(2), _act(2, finished_query=wrong), _observe(3, "observe-0002.xml")]
    claim = [*rows[:3], _act(2, finished_query=wrong, completion_claim=True), rows[4]]
    sound = [*rows[:3], _act(2, finished_query=right), rows[4]]
    cases = {
        "the plan corrects a name that is on no row": (rows, right, None),
        "the plan leaves the wrong name": (rows, None, "finished_query"),
        "the plan repeats the wrong name": (rows, wrong, "finished_query"),
        "the plan's own name is on no row": (rows, "no-such-row", "finished_query"),
        "the plan's own name was there before the tap": (rows, "floatingCreateButton", "finished_before_tap"),
        "the act's name is sound, so the plan may not differ": (sound, "floatingCreateButton", "disagree"),
        "the act made a completion claim, which finalize reads": (claim, right, "disagree"),
    }
    with tempfile.TemporaryDirectory() as tmp:
        for number, (label, (lines, query, want)) in enumerate(cases.items()):
            run = Path(tmp) / f"case-{number}"
            _prepare(run, lines, [_plan_step(), _plan_step(2, prose="tap create again", **({"finished_query": query} if query else {}))])
            (run / "sources" / "observe-0002.xml").write_text(_after_tap_xml(), encoding="utf-8")
            before = _snapshot(run)
            code, out = _invoke(["stamp", "--run-dir", str(run)])
            if want is None:
                steps = json.loads((run / "author-ir.json").read_text(encoding="utf-8"))["steps"] if code == 0 else []
                _expect(code == 0 and steps[1].get("finished_query") == right, f"L26: {label}, code={code} out={out!r}")
                continue
            _expect(code == 2 and _one_object(out) == {"reason": want, "result": "refused", "step_index": 2}
                    and _snapshot(run) == before, f"L26: {label}: want {want} at step 2, code={code} out={out!r}")


def _keyboard_xml() -> str:
    """An after-tap screen whose new rows are keyboard keys: one key, one button inside the keyboard."""
    return _screen_with(
        '<XCUIElementTypeKeyboard type="XCUIElementTypeKeyboard" x="0" y="560" width="393" height="290" visible="true">'
        '<XCUIElementTypeKey type="XCUIElementTypeKey" name="continueKey" label="continue"'
        ' x="300" y="800" width="80" height="40" visible="true"/>'
        '<XCUIElementTypeButton type="XCUIElementTypeButton" name="shiftKey" label="shift"'
        ' x="10" y="760" width="40" height="40" visible="true"/>'
        "</XCUIElementTypeKeyboard>"
    )


def _twin_notice_xml() -> str:
    """An after-tap screen with two visible Published notices: the anchor is not unique."""
    notice = (
        '<XCUIElementTypeStaticText type="XCUIElementTypeStaticText" name="publishedNotice" label="Published"'
        ' x="16" y="{y}" width="80" height="36" visible="true"/>'
    )
    return _screen_with(notice.format(y=540) + notice.format(y=600))


# Synthetic, AA60-shaped screens (not copied from a run folder): a sign-in screen, then a signed-in screen
# that names the site and has no row saying "My Site".
AA60_SIGN_IN_XML = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="Fixture" x="0" y="0" width="393" height="852" visible="true">'
    '<XCUIElementTypeTextField type="XCUIElementTypeTextField" name="usernameField" label="Username"'
    ' x="16" y="300" width="361" height="44" visible="true"/>'
    '<XCUIElementTypeButton type="XCUIElementTypeButton" name="continueButton" label="Continue"'
    ' x="16" y="700" width="361" height="44" visible="true"/>'
    "</XCUIElementTypeApplication>\n"
)
AA60_SITE_TITLE_ROW = (
    '<XCUIElementTypeButton type="XCUIElementTypeButton" name="site-title-button" label="LDATm Localhost Test Site"'
    ' x="16" y="120" width="300" height="30" visible="true"/>'
)
AA60_SITE_XML = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="Fixture" x="0" y="0" width="393" height="852" visible="true">'
    + AA60_SITE_TITLE_ROW
    + '<XCUIElementTypeTable type="XCUIElementTypeTable" name="Blog Details Table"'
    ' x="0" y="200" width="393" height="600" visible="true"/>'
    "</XCUIElementTypeApplication>\n"
)


def _spinner_and_notice_xml() -> str:
    """F02-like: the finished row shows, and the in-progress row never leaves."""
    return _screen_with(
        '<XCUIElementTypeActivityIndicator type="XCUIElementTypeActivityIndicator" name="uploadSpinner"'
        ' label="In progress" x="16" y="500" width="80" height="36" visible="true"/>'
        '<XCUIElementTypeStaticText type="XCUIElementTypeStaticText" name="publishedNotice" label="Published"'
        ' x="16" y="540" width="80" height="36" visible="true"/>'
    )


def _chrome_only_xml() -> str:
    """F05-like: after the tap only chrome remains; the content row is missing."""
    return _screen_with("")


def _stamp_then_replay(run: Path, own: str, after: list[str], act: dict, step: dict, pages: list[str]) -> tuple[str, object]:
    """Stamp from the authoring screens; if it stamps, replay once against ``pages`` (the last page repeats).

    Returns ("refused", reason) or (replay result, evidence gaps).
    """
    names = [f"observe-{index:04d}.xml" for index in range(2, len(after) + 2)]
    _prepare(run, [_observe(), _act(**act), *(_observe(2, name) for name in names)], [_plan_step(**step)])
    (run / "sources" / "observe-0001.xml").write_text(own, encoding="utf-8")
    for name, xml in zip(names, after):
        (run / "sources" / name).write_text(xml, encoding="utf-8")
    code, out = _invoke(["stamp", "--run-dir", str(run)])
    if code != 0:
        return "refused", _one_object(out).get("reason")
    intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
    intake["target"]["reset_script"] = "/usr/bin/true"
    _write_json(run / "intake.json", intake)
    namespace = _load_emitted(run / "flow.py", _FastRuntime())
    element = _GestureElement("tapped")

    class _PagedDriver(_GestureDriver):
        reads = 0

        @property
        def page_source(self):
            page = pages[min(_PagedDriver.reads, len(pages) - 1)]
            _PagedDriver.reads += 1
            return page

        def find_elements(self, by, value):
            self.finds.append((by, value))
            return [element]

    namespace["build_driver"] = lambda _intake: _PagedDriver(lambda _by, _value: [element])
    result, _cause, row = namespace["replay_once"](1)
    return result, row.get("evidence_gaps")


def _selftest_must_fail() -> None:
    """AC-IB8.1, DR-IB2: three must-fail fixtures each end in a stamp refusal or a replay that is not pass.

    The positive controls run the same chain on good pages and must pass (or stamp), so a fixture that
    ends in fail proves a guard fired, not that the harness never passes.
    """
    claim = {"completion_claim": True, "finished_query": "publishedNotice", "in_progress_query": "uploadSpinner",
             "arrival_query": "publishedNotice"}
    departed = {"settle_outcome": "departed"}
    good_after = [_mid_tap_xml(), _after_tap_xml()]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        control = _stamp_then_replay(root / "control-claim", STUDIO_FIXTURE_XML, good_after, departed, claim,
                                     [STUDIO_FIXTURE_XML, _mid_tap_xml(), _after_tap_xml()])
        _expect(control == ("pass", []), f"DR-IB2: the claim chain must pass on good pages, got {control!r}")
        # AA60's terminal claim: the signed-in screen's site title is both the arrival and the finished row.
        aa60_step = {"candidate_id": "c2", "arrival_query": "site-title-button", "completion_claim": True,
                     "finished_query": "site-title-button"}
        aa60_act = dict(departed, candidate_id="c2")
        control = _stamp_then_replay(root / "control-aa60", AA60_SIGN_IN_XML, [AA60_SITE_XML], aa60_act, aa60_step,
                                     [AA60_SIGN_IN_XML, AA60_SITE_XML])
        _expect(control == ("pass", []), f"DR-IB2: the AA60-shaped chain must pass on its own screens, got {control!r}")
        no_anchor = AA60_SITE_XML.replace(AA60_SITE_TITLE_ROW, "")

        fixtures = {
            "F02-like: the in-progress row never leaves": [
                (STUDIO_FIXTURE_XML, good_after, departed, claim, [STUDIO_FIXTURE_XML, _spinner_and_notice_xml()]),
                (STUDIO_FIXTURE_XML, good_after, departed, claim, [STUDIO_FIXTURE_XML, _mid_tap_xml()]),
            ],
            "F05-like: chrome only, the content row missing": [
                (STUDIO_FIXTURE_XML, [_chrome_only_xml()], departed,
                 dict(claim, finished_query="floatingCreateButton", arrival_query="floatingCreateButton",
                      in_progress_query=None), [STUDIO_FIXTURE_XML, _chrome_only_xml()]),
                (STUDIO_FIXTURE_XML, good_after, departed, claim, [STUDIO_FIXTURE_XML, _chrome_only_xml()]),
            ],
            "AA60 with the anchor removed from the after-tap observe": [
                (AA60_SIGN_IN_XML, [no_anchor], aa60_act, aa60_step, [AA60_SIGN_IN_XML, no_anchor]),
                (AA60_SIGN_IN_XML, [AA60_SITE_XML], aa60_act, aa60_step, [AA60_SIGN_IN_XML, no_anchor]),
            ],
        }
        held = []
        for number, (label, chains) in enumerate(fixtures.items()):
            outcomes = [
                _stamp_then_replay(root / f"must-fail-{number}-{index}", *chain) for index, chain in enumerate(chains)
            ]
            if all(outcome[0] != "pass" for outcome in outcomes):
                held.append(label)
            else:
                _expect(False, f"AC-IB8.1: {label} reached pass: {outcomes!r}")
        _expect(len(held) == 3, f"AC-IB8.1: 3 of 3 must-fail fixtures must hold, held {held!r}")


_SEED8_LIKE_PROSE = (
    "# Sign in\n\n## Steps\n"
    "1. On the first screen, choose to sign in with a site address.\n"
    "2. Tap \"Continue\" to sign in. Do not tap 'Log In': it goes back.\n"
    "   Don't wait for the spinner.\n\n"
    "## Expected Outcome\n"
    "- The app is signed in and shows the My Site screen for the site.\n"
)


def _ask_rows(ask_id: str = "ask-0001", choice: str | None = "A", **extra) -> list[dict]:
    ask = {"phase": "ask", "ask_id": ask_id, "step_index": 1, "trigger": "T1", "prose_step": "E",
           "phrase": "My Site", "proposal": "The site title row is the My Site screen.",
           "reason": "No row says My Site; the signed-in screen shows the site title.",
           "rows": ["site-title-button"], "observe_path": "sources/observe-0002.xml", "token_sha256": "b" * 64}
    ask.update(extra)
    found = [ask]
    if choice is not None:
        answer = {"phase": "ask_answer", "ask_id": ask_id, "choice": choice, "answered_at": "2026-12-09T12:00:00+00:00"}
        if choice == "B":
            answer["picked_row"] = "Blog Details Table"
        if choice == "D":
            answer["free_text"] = "try the table"
        found.append(answer)
    return found


def _aa60_stamp(run: Path, step: dict, extra_rows: list[dict] | None = None, prose: str = _SEED8_LIKE_PROSE) -> tuple[int, dict]:
    """An AA60-shaped departed tap on the sign-in screen, landing on the site screen."""
    refs = step.get("prose_ref") if isinstance(step.get("prose_ref"), list) else []
    named = next((ref for ref in refs if type(ref) is int), None)
    act = _act(settle_outcome="departed", candidate_id="c2", **({} if named is None else {"prose_ref": named}))
    rows = [_observe(), act, _observe(2, "observe-0002.xml"), *(extra_rows or [])]
    _prepare(run, rows, [_plan_step(candidate_id="c2", arrival_query="site-title-button", **step)])
    (run / "sources" / "observe-0001.xml").write_text(AA60_SIGN_IN_XML, encoding="utf-8")
    (run / "sources" / "observe-0002.xml").write_text(AA60_SITE_XML, encoding="utf-8")
    (run / "prose.md").write_text(prose, encoding="utf-8")
    code, out = _invoke(["stamp", "--run-dir", str(run)])
    return code, _one_object(out)


def _selftest_targets() -> None:
    """AC-IB2.2, AC-IB3.2, AC-IB3.6, AC-IB5.4: the named-target floor, bindings into the IR, probe acts."""
    _expect(named_targets("The app is signed in and shows the My Site screen for the site.") == ["My Site"],
            f"CQ-IB8: AA60's sentence must yield My Site, got {named_targets('shows the My Site screen')!r}")
    got = named_targets("Tap \"Continue\" to sign in. Do not tap 'Log In': it goes back. Don't tap “Help”.")
    _expect(got == ["Continue", "Log In", "Help"], f"CQ-IB8: quoted phrases in three quote styles, got {got!r}")
    got = named_targets("Open the Reader tab, then the Blog Posts page. Don't stop.")
    _expect(got == ["Reader", "Blog Posts"], f"CQ-IB8: capitalised runs before a UI noun, got {got!r}")
    _expect(named_targets("tap the button that goes on") == [], "CQ-IB8: a lowercase phrase names no target")

    steps = prose_steps(_SEED8_LIKE_PROSE)
    _expect(list(steps) == ["1", "2", "E"] and "Don't wait" in steps["2"] and "My Site screen" in steps["E"],
            f"prose numbering: ordered items from 1, continuation lines kept, Expected as E, got {steps!r}")
    _expect(prose_steps("- Add a verse block\n- Type some text\n") == {},
            "prose numbering: a bulleted list has no numbered steps")

    rows = page_rows(AA60_SITE_XML)
    _expect([row["name"] for row in rows_matching("ldatm   LOCALHOST test site", rows)] == ["site-title-button"]
            and rows_matching("My Site", rows) == [],
            "AC-IB2.1 C2: casefold, collapsed whitespace, label or name; AA60's screen has no My Site row")
    hidden = AA60_SITE_XML.replace('label="LDATm Localhost Test Site"', 'label="LDATm Localhost Test Site" value="Home"')
    _expect([row["name"] for row in rows_matching("home", page_rows(hidden))] == ["site-title-button"],
            "AC-IB2.1 C2: a row matches by its value too")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        code, out = _aa60_stamp(root / "dropped", {"prose_ref": [1, "E"]})
        _expect(code == 2 and out.get("reason") == "prose_targets",
                f"AC-IB2.2: a plan without My Site must refuse prose_targets, code={code} out={out!r}")
        # AA60 attempt 3 (2026-12-09): stamp refused this plan three times with the bare reason, so the model
        # could not tell which phrases to add, and stopped. The refusal names the step and the phrases.
        _expect(out.get("step_index") == 1 and out.get("missing") == ["My Site"] and out.get("not_verbatim") == [],
                f"AC-IB2.2: the refusal names the step and the dropped floor target, out={out!r}")
        code, out = _aa60_stamp(root / "attempt-3", {"prose_ref": [2, "E"],
                                                     "prose_targets": [{"phrase": "Continue", "on": "own"},
                                                                       {"phrase": "My Site screen", "on": "after"}]})
        _expect(code == 2 and out.get("reason") == "prose_targets" and out.get("step_index") == 1
                and out.get("missing") == ["Log In", "My Site"] and out.get("not_verbatim") == [],
                f"AC-IB2.2: attempt 3's plan names Log In and My Site as missing, code={code} out={out!r}")
        code, out = _aa60_stamp(root / "not-verbatim", {"prose_ref": [1, "E"],
                                                        "prose_targets": [{"phrase": "My Site", "on": "after"},
                                                                          {"phrase": "the site title", "on": "after"}]})
        _expect(code == 2 and out.get("reason") == "prose_targets",
                f"AC-IB2.2: a phrase that is not a verbatim substring must refuse, code={code} out={out!r}")
        _expect(out.get("step_index") == 1 and out.get("missing") == [] and out.get("not_verbatim") == ["the site title"],
                f"AC-IB2.2: the refusal names the phrase that is not in the prose, out={out!r}")
        code, out = _aa60_stamp(root / "named", {"prose_ref": [1, "E"],
                                                 "prose_targets": [{"phrase": "My Site", "on": "after"}]})
        _expect(code == 0, f"AC-IB2.2: a plan naming every floor target must stamp, code={code} out={out!r}")

        targets = {"prose_ref": [1, "E"], "prose_targets": [{"phrase": "My Site", "on": "after"}]}
        for label, extra, choice in (("unanswered", {}, None), ("answered D", {}, "D"), ("answered C", {}, "C")):
            code, out = _aa60_stamp(root / f"binding-{label.replace(' ', '-')}", dict(targets, binding_ref="ask-0001"),
                                    _ask_rows(choice=choice))
            _expect(code == 2 and out.get("reason") == "binding_unconfirmed",
                    f"AC-IB3.2: binding_ref to an ask {label} must refuse binding_unconfirmed, code={code} out={out!r}")
        code, out = _aa60_stamp(root / "binding-missing", dict(targets, binding_ref="ask-0009"), _ask_rows())
        _expect(code == 2 and out.get("reason") == "binding_unconfirmed",
                f"AC-IB3.2: binding_ref to no ask must refuse, code={code} out={out!r}")

        bound = root / "binding-a"
        code, out = _aa60_stamp(bound, dict(targets, binding_ref="ask-0001"), _ask_rows())
        ir = json.loads((bound / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {}
        binding = (ir.get("steps") or [{}])[0].get("binding")
        _expect(code == 0 and ir["steps"][0].get("arrival_query") == "site-title-button",
                f"AC-IB3.6: the bound step's IR carries the concrete anchor, ir={ir!r}")
        _expect(code == 0 and binding == {
            "phrase": "My Site", "rows": ["site-title-button"], "ask_id": "ask-0001", "token_sha256": "b" * 64,
            "answered_at": "2026-12-09T12:00:00+00:00", "tree_sha256": "a" * 64, "source": "ask"},
            f"AC-IB3.6: an A answer must write the anchors and a binding record, code={code} out={out!r} binding={binding!r}")
        picked = root / "binding-b"
        code, _out = _aa60_stamp(picked, dict(targets, binding_ref="ask-0001"), _ask_rows(choice="B"))
        ir = json.loads((picked / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {}
        _expect(code == 0 and (ir.get("steps") or [{}])[0].get("binding", {}).get("rows") == ["Blog Details Table"],
                f"AC-IB3.6: a B answer binds the picked row, ir={ir!r}")

        probed = root / "probe"
        probe = _act(step_index=2, candidate_id="c1", probe=True)
        code, out = _aa60_stamp(probed, targets, [probe, _observe(3, "observe-0002.xml")])
        ir = json.loads((probed / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {}
        _expect(code == 0 and [step.get("step_index") for step in ir.get("steps", [])] == [1]
                and "probe" not in (probed / "flow.py").read_text(encoding="utf-8"),
                f"AC-IB5.4: a probe act must be absent from the IR and the script, code={code} out={out!r} ir={ir!r}")


def _selftest_arrival() -> None:
    """AC-IB1.1, AC-IB1.2, AC-IB1.3, AC-IB1.5: a navigating step needs an anchor that tells the screens apart."""
    departed = _act(settle_outcome="departed")
    two_screens = [_observe(), departed, _observe(2, "observe-0002.xml")]
    after = {"observe-0002.xml": _after_tap_xml()}
    claim = {"completion_claim": True, "finished_query": "publishedNotice"}
    cases = {
        "a departed act with no anchor": (two_screens, [_plan_step()], after, "arrival_missing"),
        "an anchor also on the own observe": (
            two_screens, [_plan_step(arrival_query="floatingCreateButton")], after, "arrival_query"),
        "an anchor not on the after-tap observe": (
            two_screens, [_plan_step(arrival_query="no-such-row")], after, "arrival_query"),
        "an anchor with no after-tap observe": (
            [_observe(), departed], [_plan_step(arrival_query="publishedNotice")], {}, "arrival_query"),
        "an anchor that is not unique after the tap": (
            two_screens, [_plan_step(arrival_query="publishedNotice")],
            {"observe-0002.xml": _twin_notice_xml()}, "arrival_query"),
        "an anchor that is a keyboard key": (
            two_screens, [_plan_step(arrival_query="continue")],
            {"observe-0002.xml": _keyboard_xml()}, "arrival_query"),
        "an anchor that is a button inside the keyboard": (
            two_screens, [_plan_step(arrival_query="shiftKey")],
            {"observe-0002.xml": _keyboard_xml()}, "arrival_query"),
        "a deadline above 120": (
            two_screens, [_plan_step(arrival_query="publishedNotice", deadline_s=121)], after, "deadline_s"),
        "a deadline below 15": (
            two_screens, [_plan_step(arrival_query="publishedNotice", deadline_s=14)], after, "deadline_s"),
        "a boolean deadline": (
            two_screens, [_plan_step(arrival_query="publishedNotice", deadline_s=True)], after, "deadline_s"),
        "a completion claim with no finished query": (
            [_observe(), _act(), _observe(2, "observe-0002.xml")],
            [_plan_step(completion_claim=True, in_progress_query="dualSave")], after, "completion_pair"),
        "a valid anchor": (two_screens, [_plan_step(arrival_query="publishedNotice")], after, "stamped"),
        "a valid anchor at deadline 120": (
            two_screens, [_plan_step(arrival_query="publishedNotice", deadline_s=120)], after, "stamped"),
        "a completion pair with no in-progress query": (
            [_observe(), _act(), _observe(2, "observe-0002.xml")], [_plan_step(**claim)], after, "stamped"),
    }
    failures = []
    stamped_irs = {}
    with tempfile.TemporaryDirectory() as tmp:
        for number, (label, (rows, steps, sources, want)) in enumerate(cases.items()):
            run = Path(tmp) / f"arrival-{number}"
            _prepare(run, rows, steps)
            for name, xml in sources.items():
                (run / "sources" / name).write_text(xml, encoding="utf-8")
            before = _snapshot(run)
            code, out = _invoke(["stamp", "--run-dir", str(run)])
            payload = _one_object(out)
            if want == "stamped":
                ok = code == 0 and (run / "flow.py").is_file()
                if ok:
                    stamped_irs[label] = json.loads((run / "author-ir.json").read_text(encoding="utf-8"))
            else:
                ok = (
                    code == 2
                    and payload.get("reason") == want
                    and _snapshot(run) == before
                    and not (run / "flow.py").exists()
                )
            if not ok:
                failures.append(f"{label}: want {want}, got code={code} out={out.strip()}")
    _expect(not failures, "arrival anchor (AC-IB1.1, AC-IB1.2, AC-IB1.5):\n  " + "\n  ".join(failures))
    step = stamped_irs["a valid anchor"]["steps"][0]
    _expect(
        step.get("arrival_query") == "publishedNotice" and step.get("deadline_s") == 15,
        f"AC-IB1.3: a valid anchor and the default deadline must reach the IR, got {step!r}",
    )
    step = stamped_irs["a valid anchor at deadline 120"]["steps"][0]
    _expect(step.get("deadline_s") == 120, f"AC-IB1.5: the authored deadline must reach the IR, got {step!r}")
    step = stamped_irs["a completion pair with no in-progress query"]["steps"][0]
    _expect(
        step.get("finished_query") == "publishedNotice" and "in_progress_query" not in step,
        f"AC-IB1.2: a pair without the in-progress query must stamp as given, got {step!r}",
    )


class _FastRuntime:
    """The real runtime, with a fake clock inside wait_unique, so a 15 s bound costs no real time."""

    def __init__(self) -> None:
        import replay_runtime as real_runtime

        self._real = real_runtime
        self.waits: list[tuple] = []
        self.now = 0.0

    def __getattr__(self, name):
        return getattr(self._real, name)

    def _clock(self) -> float:
        return self.now

    def _sleep(self, seconds: float) -> None:
        self.now += seconds

    def wait_unique(self, driver, query, deadline_s, min_polls, **kwargs):
        self.waits.append((query, deadline_s, kwargs.get("timeout_code", "arrival_timeout")))
        kwargs.setdefault("clock", self._clock)
        kwargs.setdefault("sleep", self._sleep)
        return self._real.wait_unique(driver, query, deadline_s, min_polls, **kwargs)


def _call_lines(node: ast.AST, name: str) -> list[int]:
    lines = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            func = sub.func
            if (isinstance(func, ast.Name) and func.id == name) or (isinstance(func, ast.Attribute) and func.attr == name):
                lines.append(sub.lineno)
    return sorted(lines)


def _anchored_run(run: Path) -> None:
    """A departed tap whose after-tap observe shows publishedNotice, stamped with that anchor."""
    _prepare(
        run,
        [_observe(), _act(settle_outcome="departed"), _observe(2, "observe-0002.xml")],
        [_plan_step(arrival_query="publishedNotice")],
    )
    (run / "sources" / "observe-0002.xml").write_text(_after_tap_xml(), encoding="utf-8")
    code, out = _invoke(["stamp", "--run-dir", str(run)])
    _expect(code == 0, f"the anchored fixture must stamp, code={code} out={out!r}")
    intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
    intake["target"]["reset_script"] = "/usr/bin/true"
    _write_json(run / "intake.json", intake)
    _set_status(run, "authored")


def _set_status(run: Path, status: str) -> None:
    """What finalize or a review decision leaves in author-meta.json."""
    meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
    meta["status"] = status
    _write_json(run / "author-meta.json", meta)


def _selftest_template_wait_seal() -> None:
    """AC-IB1.3, AC-IB1.4, AC-IB7.1, AC-IB7.4: the script waits after the gesture and checks the seal first."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        run = root / "anchored"
        _anchored_run(run)
        source = (run / "flow.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        defs = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
        replay = defs.get("replay_once")
        perform_lines = _call_lines(replay, "perform_step") if replay else []
        await_lines = _call_lines(replay, "await_step") if replay else []
        _expect(
            perform_lines and await_lines and perform_lines[0] < await_lines[0]
            and "await_step" in defs and _call_lines(defs["await_step"], "wait_unique"),
            f"AC-IB1.3: replay_once must call await_step, which calls rt.wait_unique, after perform_step, "
            f"perform={perform_lines} await={await_lines}",
        )
        main_def = defs.get("main")
        seal_lines = _call_lines(main_def, "verify_seal") if main_def else []
        run_lines = _call_lines(main_def, "replay_once") if main_def else []
        _expect(
            seal_lines and run_lines and seal_lines[0] < run_lines[0],
            f"AC-IB7.4: main must call rt.verify_seal before replay_once, seal={seal_lines} replay={run_lines}",
        )

        runtime = _FastRuntime()
        namespace = _load_emitted(run / "flow.py", runtime)
        element = _GestureElement("create")
        built = []

        class _StillDriver(_GestureDriver):
            @property
            def page_source(self):
                return STUDIO_FIXTURE_XML

            def find_elements(self, by, value):
                self.finds.append((by, value))
                return [element]

        def _build(_intake):
            built.append(True)
            return _StillDriver(lambda _by, _value: [element])

        namespace["build_driver"] = _build
        result, _cause, row = namespace["replay_once"](1)
        _expect(
            element.clicked
            and runtime.waits == [("publishedNotice", 15, "arrival_timeout")]
            and result == "fail"
            and "arrival_timeout" in (row.get("evidence_gaps") or []),
            f"AC-IB1.4: an anchor that never shows must fail with arrival_timeout after the tap, "
            f"result={result!r} waits={runtime.waits!r} row={row!r}",
        )

        class _ArrivingDriver(_StillDriver):
            reads = 0

            @property
            def page_source(self):
                _ArrivingDriver.reads += 1
                return STUDIO_FIXTURE_XML if _ArrivingDriver.reads == 1 else _after_tap_xml()

        runtime.waits.clear()
        namespace["build_driver"] = lambda _intake: _ArrivingDriver(lambda _by, _value: [element])
        _result, _cause, row = namespace["replay_once"](1)
        _expect(
            runtime.waits == [("publishedNotice", 15, "arrival_timeout")]
            and "arrival_timeout" not in (row.get("evidence_gaps") or []),
            f"an anchor that shows after the tap must not time out, waits={runtime.waits!r} row={row!r}",
        )

        _write_json(run / "seal-manifest.json", {"run_id": run.name, "files": []})
        built.clear()
        namespace["build_driver"] = _build
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                code = namespace["main"](["--runs", "1"])
        except SystemExit as exc:
            code = exc.code
        _expect(
            code not in (0, None) and not built and not (run / "replay-log.jsonl").exists(),
            f"AC-IB7.4: a sealed script run with no --ledger must exit non-zero before any gesture, code={code!r} built={built!r}",
        )

        ledger = root / "ledger" / "authored.jsonl"
        code = namespace["main"](["--runs", "1", "--ledger", str(ledger)])
        logged = [json.loads(line) for line in (run / "replay-log.jsonl").read_text(encoding="utf-8").splitlines()]
        _expect(
            code not in (0, None) and not built and len(logged) == 1
            and logged[0].get("result") == "fail"
            and (logged[0].get("provenance") or {}).get("seal") == "mismatch"
            and logged[0].get("refused") == "provenance_mismatch: ledger",
            f"AC-IB7.1: a manifest on no ledger must refuse before any gesture and log the mismatch, "
            f"code={code!r} built={built!r} logged={logged!r}",
        )

        (run / "seal-manifest.json").unlink()
        (run / "replay-log.jsonl").unlink()
        for status in ("awaiting_review", "draft", "attempted_and_failed"):
            _set_status(run, status)
            code = namespace["main"](["--runs", "1", "--ledger", str(ledger)])
            logged = [json.loads(line) for line in (run / "replay-log.jsonl").read_text(encoding="utf-8").splitlines()]
            (run / "replay-log.jsonl").unlink()
            _expect(
                code not in (0, None) and not built and len(logged) == 1 and logged[0].get("result") == "fail"
                and logged[0].get("refused") == f"not_authored: {status}"
                and (logged[0].get("provenance") or {}).get("seal") == "unsealed",
                f"AC-IB6.1: replay of a {status} run must refuse before any gesture, code={code!r} built={built!r} logged={logged!r}",
            )
        _set_status(run, "authored")
        code = namespace["main"](["--runs", "1", "--ledger", str(ledger)])
        logged = [json.loads(line) for line in (run / "replay-log.jsonl").read_text(encoding="utf-8").splitlines()]
        _expect(
            code == 0 and built and (logged[0].get("provenance") or {}).get("seal") == "unsealed",
            f"AC-IB7.5: a run with no manifest and no ledger line must replay as unsealed, code={code!r} logged={logged!r}",
        )


def _selftest_indexes() -> None:
    """Plan and act indexes are one-to-one. A non-scalar index is a refusal, not a traceback."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        dup_plan = root / "dup-plan"
        _prepare(dup_plan, [_observe(), _act()], [_plan_step(), _plan_step(prose="again")])
        _refuse_case(dup_plan, "duplicate plan step_index")
        dup_act = root / "dup-act"
        _prepare(dup_act, [_observe(), _act(), _act()], [_plan_step()])
        _refuse_case(dup_act, "duplicate act step_index")
        bad = root / "bad-index"
        _prepare(bad, [_observe(), _act(step_index={"n": 1})], [_plan_step(step_index={"n": 1})])
        before = _snapshot(bad)
        code, out = _invoke(["stamp", "--run-dir", str(bad)])
        payload = _one_object(out)
        _expect(
            code == 2 and payload.get("result") == "refused" and _snapshot(bad) == before and not (bad / "flow.py").exists(),
            f"a non-scalar step_index must exit 2 with one JSON object, code={code} out={out!r}",
        )


def _selftest_profile_type() -> None:
    """A hash-valid profile whose type step carries text is the same refusal as pin-login."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        run = root / "typed-profile"
        _prepare(run, [_observe(), _act()], [_plan_step()])
        steps = [{"authored_rung": "text", "candidate_id": "c4", "gesture": "type", "prose": "enter the name", "text": "hunter2"}]
        bundle = Path(__file__).resolve().parent / "replay_runtime.py"
        profile = {
            "ir_sha256": hashlib.sha256(canonical_bytes(steps)).hexdigest(),
            "runtime_sha256": hashlib.sha256(bundle.read_bytes()).hexdigest(),
            "steps": steps,
            "tree_sha256": "a" * 64,
        }
        profile_path = root / "typed.json"
        profile_path.write_bytes(canonical_bytes(profile))
        before = _snapshot(run)
        code, out = _invoke(["stamp", "--run-dir", str(run), "--profile", str(profile_path)])
        payload = _one_object(out)
        _expect(
            code == 2
            and str(payload.get("reason", "")).startswith("login_profile_miss:")
            and _snapshot(run) == before
            and not (run / "flow.py").exists(),
            f"a type step with text must refuse before a script is written, code={code} out={out!r}",
        )

        # AC-AS14.2: a setup row is never an assist. A hash-valid profile whose row carries `kind` refuses.
        for name, kind in (("assist", "assist"), ("null", None)):
            run = root / f"kind-{name}"
            _prepare(run, [_observe(), _act()], [_plan_step()])
            steps = [{"authored_rung": "id", "candidate_id": "c2", "gesture": "tap", "prose": "close the tip", "kind": kind,
                      "assist": "dismiss", "trigger": {"type": "XCUIElementTypeAlert", "label": "Tip"}, "max_firings": 1}]
            profile = dict(profile, ir_sha256=hashlib.sha256(canonical_bytes(steps)).hexdigest(), steps=steps)
            profile_path = root / f"kind-{name}.json"
            profile_path.write_bytes(canonical_bytes(profile))
            before = _snapshot(run)
            code, out = _invoke(["stamp", "--run-dir", str(run), "--profile", str(profile_path)])
            payload = _one_object(out)
            _expect(
                code == 2 and payload.get("reason") == "login_profile_miss: kind" and _snapshot(run) == before
                and not (run / "flow.py").exists(),
                f"AC-AS14.2: a profile row that carries kind ({kind!r}) must refuse login_profile_miss: kind and write"
                f" nothing, code={code} out={out!r}",
            )


def _selftest_redact_log() -> None:
    """The replay log line is redact's return value, not the unredacted dump."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "redact"
        _prepare(run, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        _expect(code == 0, f"redact fixture must stamp, code={code} out={out!r}")
        intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
        intake["target"]["reset_script"] = "/usr/bin/true"
        _write_json(run / "intake.json", intake)
        _set_status(run, "authored")
        runtime = _RecordingRuntime(type("SqlResult", (), {"returncode": 0, "stdout": ""})())

        def _redact(text, secrets, basic_pairs=None):
            return "REDACTED:" + text

        runtime.redact = _redact
        namespace = _load_emitted(run / "flow.py", runtime)
        element = _GestureElement("create")

        class _PageDriver(_GestureDriver):
            @property
            def page_source(self):
                return STUDIO_FIXTURE_XML

            def find_elements(self, by, value):
                self.finds.append((by, value))
                return [element]

        namespace["build_driver"] = lambda _intake: _PageDriver(lambda _by, _value: [element])
        namespace["main"](["--runs", "1", "--ledger", str(Path(tmp) / "ledger" / "authored.jsonl")])
        log = (run / "replay-log.jsonl").read_text(encoding="utf-8")
        _expect(
            log.startswith("REDACTED:") and log.endswith("\n"),
            f"the log line must be the redacted value, log={log!r}",
        )


def _selftest_script_case() -> None:
    """A case-variant of replay_runtime.py must not overwrite the vendored runtime."""
    _expect(
        _script_name({"script_path": "Replay_Runtime.py"}) is None,
        "Replay_Runtime.py must be refused on a case-insensitive volume",
    )
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "case"
        _prepare(run, [_observe(), _act()], [_plan_step()])
        marker = b"runtime-marker\n"
        (run / "replay_runtime.py").write_bytes(marker)
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        meta["script_path"] = "Replay_Runtime.py"
        _write_json(run / "author-meta.json", meta)
        before = _snapshot(run)
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        payload = _one_object(out)
        _expect(
            code == 2
            and payload.get("result") == "refused"
            and (run / "replay_runtime.py").read_bytes() == marker
            and _snapshot(run) == before,
            f"a case-variant script name must leave replay_runtime.py unchanged, code={code} out={out!r}",
        )


def _selftest_failure_source() -> None:
    """Save the page at the first failing step. A dead session is session_crash; a miss is not."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        run = root / "capture"
        _prepare(
            run,
            [_observe(1), _act(1, min_polls=1, deadline_s=0), _observe(2), _act(2, min_polls=1, deadline_s=0)],
            [_plan_step(1), _plan_step(2)],
        )
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        _expect(code == 0, f"capture fixture must stamp, code={code} out={out!r}")
        intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
        intake["target"]["reset_script"] = "/usr/bin/true"
        _write_json(run / "intake.json", intake)
        import replay_runtime as real_runtime

        pages = ["PAGE-1", "PAGE-FAIL", "PAGE-3", "PAGE-4", "PAGE-LAST"]
        namespace = _load_emitted(run / "flow.py", real_runtime)
        element = _GestureElement("create")
        finds = {"n": 0}

        class _SeqDriver(_GestureDriver):
            @property
            def page_source(self):
                return pages.pop(0)

            def find_elements(self, by, value):
                self.finds.append((by, value))
                finds["n"] += 1
                if finds["n"] == 1:
                    return []
                return [element]

        namespace["build_driver"] = lambda _intake: _SeqDriver(lambda _by, _value: [])
        namespace["replay_once"](1)
        saved = (run / "failure-sources" / "run-1.xml").read_text(encoding="utf-8")
        _expect(saved == "PAGE-FAIL", f"the failure source must be the first failing step, saved={saved!r} left={pages!r}")

        crash_run = root / "crash"
        _prepare(crash_run, [_observe(), _act(min_polls=1, deadline_s=0)], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(crash_run)])
        _expect(code == 0, f"crash fixture must stamp, code={code} out={out!r}")
        intake = json.loads((crash_run / "intake.json").read_text(encoding="utf-8"))
        intake["target"]["reset_script"] = "/usr/bin/true"
        _write_json(crash_run / "intake.json", intake)

        class InvalidSessionIdException(Exception):
            pass

        class NoSuchElementException(Exception):
            pass

        crash_ns = _load_emitted(crash_run / "flow.py", real_runtime)

        class _DeadDriver(_GestureDriver):
            @property
            def page_source(self):
                raise InvalidSessionIdException("session gone")

        crash_ns["build_driver"] = lambda _intake: _DeadDriver(lambda _by, _value: [])
        result, cause, row = crash_ns["replay_once"](1)
        _expect(
            result == "fail" and cause == "session_crash" and row["failure_source_path"] is None,
            f"a dead session must be session_crash with no failure source, result={result!r} cause={cause!r} row={row!r}",
        )

        miss_ns = _load_emitted(crash_run / "flow.py", real_runtime)

        class _MissDriver(_GestureDriver):
            @property
            def page_source(self):
                return STUDIO_FIXTURE_XML

            def find_elements(self, by, value):
                raise NoSuchElementException(value)

        miss_ns["build_driver"] = lambda _intake: _MissDriver(lambda _by, _value: [])
        result, cause, row = miss_ns["replay_once"](1)
        _expect(
            cause != "session_crash" and result == "fail",
            f"a locator miss must not be a session crash, result={result!r} cause={cause!r}",
        )


# A synthetic app notice over the Studio screen, shaped like IB82's recorded interstitial (a labelled Other
# with two buttons under it). Not copied from a run folder.
_NOTICE_LABEL = "Update Available. Get the newest version."
_NOTICE_BUTTONS = (("noticeDismiss", "Not now"), ("noticeAccept", "Update"))


def _notice_xml(label: str = _NOTICE_LABEL, buttons=_NOTICE_BUTTONS) -> str:
    rows = [f'<XCUIElementTypeOther type="XCUIElementTypeOther" name="app_notice" label="{label}"'
            ' x="9" y="687" width="375" height="70" visible="true"/>']
    rows += [f'<XCUIElementTypeButton type="XCUIElementTypeButton" name="{name}" label="{text}"'
             f' x="{15 + 187 * index}" y="763" width="176" height="34" visible="true"/>'
             for index, (name, text) in enumerate(buttons)]
    return STUDIO_FIXTURE_XML.replace("</XCUIElementTypeWindow>", "".join(rows) + "</XCUIElementTypeWindow>", 1)


def _candidate_named(xml: str, name: str) -> str:
    return next(row["candidate_id"] for row in page_rows(xml) if row["name"] == name)


def _choice_xml(buttons, tag: str = "XCUIElementTypeAlert", label: str = "Tip") -> str:
    """The Studio screen under a synthetic alert or sheet that holds these (name, text) buttons."""
    inner = "".join(
        f'<XCUIElementTypeButton type="XCUIElementTypeButton" name="{name}" label="{text}"'
        f' x="{40 + 150 * index}" y="430" width="140" height="44" visible="true"/>'
        for index, (name, text) in enumerate(buttons))
    alert = (f'<{tag} type="{tag}" name="{label}" label="{label}" x="20" y="300" width="350" height="200"'
             f' visible="true">{inner}</{tag}>')
    return STUDIO_FIXTURE_XML.replace("</XCUIElementTypeWindow>", alert + "</XCUIElementTypeWindow>", 1)


def _t2_ask(step_index: int, trigger: str = "T2", ask_id: str = "ask-0001") -> list[dict]:
    """A signed-form ask at this step_index, and its answer, as `ask-open` and `ask-wait` record them."""
    return [
        {"phase": "ask", "ask_id": ask_id, "step_index": step_index, "trigger": trigger, "prose_step": "1",
         "phrase": None, "proposal": "Close the tip with OK.", "reason": "An alert the test does not name is on the screen.",
         "rows": ["tipOk"], "observe_path": "sources/notice.xml", "token_sha256": "b" * 64},
        {"phase": "ask_answer", "ask_id": ask_id, "choice": "A", "answered_at": "2026-12-09T12:00:00+00:00"},
    ]


def _assist_run(run: Path, *, helpers: int = 1, xml: str | None = None, target: str = "noticeDismiss",
                act_extra: dict | None = None, plan_extra: dict | None = None, trailing: bool = True,
                asks: list | None = None) -> None:
    """Helper steps 1..helpers each dismiss the notice on their own observe; then step helpers+1 taps Create.
    `asks` are ask records written after the first helper step's observe, before its act."""
    xml = xml or _notice_xml()
    candidate = _candidate_named(xml, target)
    rows: list[dict] = []
    steps: list[dict] = []
    for index in range(1, helpers + 1):
        rows += [_observe(index, "notice.xml"), *(asks or [] if index == 1 else []),
                 _act(index, candidate_id=candidate, **(act_extra or {}))]
        fields = {"prose_ref": [], "helper_kind": "dismiss",
                  "assist_trigger": {"type": "XCUIElementTypeOther", "label": _NOTICE_LABEL}}
        fields.update(plan_extra or {})
        steps.append(_plan_step(index, prose="dismiss the update notice", candidate_id=candidate, **fields))
    if trailing:
        rows += [_observe(helpers + 1), _act(helpers + 1)]
        steps.append(_plan_step(helpers + 1))
    _prepare(run, rows, steps)
    (run / "sources" / "notice.xml").write_text(xml, encoding="utf-8")


def _bind_review(run: Path, decisions: dict, *, decision: str = "approve") -> None:
    """A review request with one R2 helper-step item per helper step, and a bound reviewer answer. Each item
    carries the trigger, as finalize's items do for a step whose trigger stamp checked (IB56)."""
    from author_forms import form_paths, form_token, write_answer

    paths = form_paths(run, "review")
    items = [{"id": f"R2-{index}", "trigger": "R2", "step_index": index, "summary": "helper step (dismiss)",
              "helper": True, "helper_kind": "dismiss",
              "assist_trigger": {"type": "XCUIElementTypeOther", "label": _NOTICE_LABEL}}
             for index in range(1, len(decisions) + 1)]
    _write_json(paths["request"], {"run_id": run.name, "items": items, "steps": []})
    answer = {"decision": decision, "reviewer": "owner", "decisions": decisions,
              "justification": "The update notice is the app's own and dismissing it changes nothing."}
    _expect(write_answer(paths, form_token(paths["token"]), answer) is None, "bind the review answer")


def _refused_with(run: Path, reason: str, label: str) -> None:
    before = _snapshot(run)
    code, out = _invoke(["stamp", "--run-dir", str(run)])
    payload = _one_object(out)
    _expect(code == 2 and payload.get("reason") == reason and _snapshot(run) == before
            and not (run / "flow.py").exists(),
            f"{label}: stamp must refuse {reason} and write nothing, code={code} out={out!r}")


def _selftest_assists() -> None:
    """AC-IB9.1, AC-IB9.2: stamp writes kind assist only with a bound "approved assist", within the limits."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        run = root / "declared-no-review"
        _assist_run(run, plan_extra={"kind": "assist"})
        _refused_with(run, "assist_unapproved", "AC-IB9.1: a plan assist with no review")

        run = root / "declared-kept"
        _assist_run(run, plan_extra={"kind": "assist"})
        _bind_review(run, {"R2-1": "keep"})
        _refused_with(run, "assist_unapproved", "AC-IB9.1: a plan assist the reviewer kept as a regular step")

        run = root / "declared-rejected"
        _assist_run(run, plan_extra={"kind": "assist"})
        _bind_review(run, {"R2-1": "approved_assist"}, decision="reject")
        _refused_with(run, "assist_unapproved", "AC-IB9.1: an approved-assist item in a rejected review")

        run = root / "approved"
        _assist_run(run)
        _bind_review(run, {"R2-1": "approved_assist"})
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {"steps": [{}, {}]}
        assist, after = ir["steps"][0], ir["steps"][1]
        _expect(code == 0 and assist.get("kind") == "assist" and assist.get("assist") == "dismiss"
                and assist.get("trigger") == {"type": "XCUIElementTypeOther", "label": _NOTICE_LABEL}
                and assist.get("before_step") == 2 and assist.get("max_firings") == 1
                and assist.get("observed_on") == "sources/notice.xml"
                and assist.get("selector") == {"kind": "id", "node_id": "noticeDismiss"}
                and "kind" not in after and "assist_trigger" not in assist,
                f"AC-IB9.1: an approved helper step stamps as kind assist before step 2, code={code} out={out!r} ir={ir!r}")

        run = root / "helper-unreviewed"
        _assist_run(run)
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {"steps": [{}]}
        _expect(code == 0 and "kind" not in ir["steps"][0] and ir["steps"][0].get("helper_kind") == "dismiss",
                f"AC-SA1.5 stays for every other step: an unreviewed helper step stamps as a regular step, out={out!r}")
        _expect(ir["steps"][0].get("assist_trigger") == {"type": "XCUIElementTypeOther", "label": _NOTICE_LABEL},
                f"IB56: the IR carries a trigger stamp checked, so the review may offer an assist, ir={ir!r}")

        # IB56: a trigger is checked on every stamp, reviewed or not, so a bad one fails while authoring.
        run = root / "unreviewed-not-observed"
        _assist_run(run, plan_extra={"assist_trigger": {"type": "XCUIElementTypeOther", "label": "Rate this app"}})
        _refused_with(run, "assist_limits", "IB56: an unreviewed trigger not on the step's own observe")
        run = root / "unreviewed-wait-kind"
        _assist_run(run, plan_extra={"helper_kind": "wait"})
        _refused_with(run, "assist_limits", "IB56: an unreviewed trigger on a wait helper")
        run = root / "unreviewed-destructive"
        _assist_run(run, xml=_notice_xml(buttons=(("noticeDelete", "Delete draft"), ("noticeAccept", "Update"))),
                    target="noticeDelete")
        _refused_with(run, "assist_limits", "IB56: an unreviewed trigger whose tap is destructive")
        run = root / "unreviewed-no-trigger"
        _assist_run(run, plan_extra={"assist_trigger": None})
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {"steps": [{}]}
        _expect(code == 0 and "assist_trigger" not in ir["steps"][0] and "kind" not in ir["steps"][0],
                f"IB56: a helper step with no trigger stamps as a regular step and carries none, out={out!r}")

        def limits(name: str, label: str, decisions: int = 1, **kwargs) -> None:
            run = root / name
            _assist_run(run, **kwargs)
            _bind_review(run, {f"R2-{index}": "approved_assist" for index in range(1, decisions + 1)})
            _refused_with(run, "assist_limits", f"AC-IB9.2: {label}")

        limits("destructive", "a destructive label",
               xml=_notice_xml(buttons=(("noticeDelete", "Delete draft"), ("noticeAccept", "Update"))),
               target="noticeDelete")
        limits("typing", "an assist that types", act_extra={"gesture": "type"}, plan_extra={"text": "hello"})
        limits("fourth", "a fourth assist in the test", decisions=4, helpers=4)
        limits("error-text", "a trigger with error text",
               xml=_notice_xml(label="Upload failed. Something went wrong."),
               plan_extra={"assist_trigger": {"type": "XCUIElementTypeOther",
                                              "label": "Upload failed. Something went wrong."}})
        limits("bound", "a bound above its step's deadline", plan_extra={"deadline_s": 30})
        limits("not-observed", "a trigger not on the observe it was authored on",
               plan_extra={"assist_trigger": {"type": "XCUIElementTypeOther", "label": "Rate this app"}})
        limits("no-trigger", "an assist with no exact trigger",
               plan_extra={"assist_trigger": {"type": "XCUIElementTypeOther"}})
        limits("wait-kind", "an assist that is not dismiss or skip", plan_extra={"helper_kind": "wait"})
        limits("last-step", "an assist placed before no step", trailing=False)

        run = root / "three"
        _assist_run(run, helpers=3)
        _bind_review(run, {f"R2-{index}": "approved_assist" for index in range(1, 4)})
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {"steps": []}
        _expect(code == 0 and [step.get("kind") for step in ir["steps"]] == ["assist", "assist", "assist", None],
                f"AC-IB9.2: three assists stamp, out={out!r}")

        # AC-AS14.1(a)(b): an assist never answers a choice. An alert or sheet that holds more than one action
        # refuses, on the unreviewed stamp and on the approved one.
        tip = {"assist_trigger": {"type": "XCUIElementTypeAlert", "label": "Tip"}}
        two = (("tipOk", "OK"), ("tipMore", "Learn more"))
        run = root / "alert-two-unreviewed"
        _assist_run(run, xml=_choice_xml(two), target="tipOk", plan_extra=tip)
        _refused_with(run, "assist_limits", "AC-AS14.1(b): an unreviewed trigger on an alert with two actions")
        limits("alert-two", "AC-AS14.1(b): an assist for an alert with two actions",
               xml=_choice_xml(two), target="tipOk", plan_extra=tip)
        limits("sheet-two", "AC-AS14.1(b): an assist for a sheet with two actions",
               xml=_choice_xml(two, tag="XCUIElementTypeSheet"), target="tipOk",
               plan_extra={"assist_trigger": {"type": "XCUIElementTypeSheet", "label": "Tip"}})

        def stamps_assist(name: str, label: str, **kwargs) -> None:
            run = root / name
            _assist_run(run, xml=_choice_xml((("tipOk", "OK"),)), target="tipOk", plan_extra=tip, **kwargs)
            _bind_review(run, {"R2-1": "approved_assist"})
            code, out = _invoke(["stamp", "--run-dir", str(run)])
            ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {"steps": [{}]}
            _expect(code == 0 and ir["steps"][0].get("kind") == "assist"
                    and ir["steps"][0].get("trigger") == tip["assist_trigger"],
                    f"{label}, code={code} out={out!r}")

        stamps_assist("alert-one", "AC-AS14.3(b): an alert with a single dismiss action may stamp as an assist")

        # AC-AS14.1(e): a helper step at whose step_index a T2 ask was answered is never an assist.
        run = root / "t2-unreviewed"
        _assist_run(run, xml=_choice_xml((("tipOk", "OK"),)), target="tipOk", plan_extra=tip, asks=_t2_ask(1))
        _refused_with(run, "assist_limits", "AC-AS14.1(e): an unreviewed trigger on a step whose T2 ask was answered")
        limits("t2-answered", "AC-AS14.1(e): a helper step at whose step_index a T2 ask was answered",
               xml=_choice_xml((("tipOk", "OK"),)), target="tipOk", plan_extra=tip, asks=_t2_ask(1))
        stamps_assist("t2-elsewhere", "AC-AS14.1(e): a T2 ask answered at another step_index bars no assist here",
                      asks=_t2_ask(2))
        stamps_assist("t1-answered", "AC-AS14.1(e): an answered ask whose trigger is not T2 bars no assist",
                      asks=_t2_ask(1, trigger="T1"))
        stamps_assist("t2-unanswered", "AC-AS14.1(e): a T2 ask with no answer bars no assist",
                      asks=_t2_ask(1)[:1])
        _expect(t2_answered_steps([*_t2_ask(1), *_t2_ask(4, ask_id="ask-0002"), *_t2_ask(5, "T1", "ask-0003"),
                                   _t2_ask(6, ask_id="ask-0004")[0]]) == {1, 4},
                "AC-AS14.1(e): the answered T2 asks' step indexes")
        # F40: an ask on the decision form carries its triggers on its decisions.
        form = [{"phase": "ask", "form": "decision", "ask_id": "ask-0005", "step_index": 7, "decisions": [{"trigger": "T1"}, {"trigger": "T2"}]},
                {"phase": "ask_answer", "ask_id": "ask-0005"},
                {"phase": "ask", "form": "decision", "ask_id": "ask-0006", "step_index": 8, "decisions": [{"trigger": "T1"}]},
                {"phase": "ask_answer", "ask_id": "ask-0006"}]
        _expect(t2_answered_steps(form) == {7}, "AC-AS14.1(e): a decision's T2 trigger counts as its ask's")


def _selftest_assist_replay() -> None:
    """AC-IB9.1, AC-IB9.3, AC-IB9.4: the stamped script fires or skips an approved assist, keeps it out of the
    step records, and refuses one that no sealed review approved, before any gesture."""
    import replay_runtime as real_runtime

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        run = root / "assist-replay"
        xml = _notice_xml()
        dismiss = _candidate_named(xml, "noticeDismiss")
        trigger = {"type": "XCUIElementTypeOther", "label": _NOTICE_LABEL}
        _prepare(run, [_observe(1, "notice.xml"), _act(1, candidate_id=dismiss), _observe(2), _act(2),
                       _observe(3, "after.xml")],
                 [_plan_step(1, prose="dismiss the update notice", candidate_id=dismiss, prose_ref=[],
                             helper_kind="dismiss", assist_trigger=trigger),
                  _plan_step(2, finished_query="publishedNotice")])
        (run / "sources" / "notice.xml").write_text(xml, encoding="utf-8")
        (run / "sources" / "after.xml").write_text(_after_tap_xml(), encoding="utf-8")
        _bind_review(run, {"R2-1": "approved_assist"})
        code, out = _invoke(["stamp", "--run-dir", str(run)])
        _expect(code == 0, f"the approved-assist fixture must stamp, code={code} out={out!r}")
        intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
        intake["target"]["reset_script"] = "/usr/bin/true"
        _write_json(run / "intake.json", intake)
        _set_status(run, "authored")

        def driver_for(notice: bool, dismissable: bool = True):
            dismiss_el, create_el = _GestureElement("dismiss"), _GestureElement("create")

            class _NoticeDriver(_GestureDriver):
                @property
                def page_source(self):
                    if create_el.clicked:
                        return _after_tap_xml()
                    return xml if notice and not dismiss_el.clicked else STUDIO_FIXTURE_XML

            def find(_by, value):
                if value == "noticeDismiss":
                    return [dismiss_el] if notice and dismissable and not dismiss_el.clicked else []
                return [create_el] if value == "floatingCreateButton" else []

            return _NoticeDriver(find), dismiss_el, create_el

        fired = {"step_index": 1, "before_step": 2, "assist": "dismiss", "event": "assist_fired"}
        namespace = _load_emitted(run / "flow.py", real_runtime)
        for notice, want in ((True, fired), (False, dict(fired, event="assist_skipped", reason="trigger_absent"))):
            driver, dismiss_el, create_el = driver_for(notice)
            namespace["build_driver"] = lambda _intake, driver=driver: driver
            result, cause, row = namespace["replay_once"](1)
            _expect(result == "pass" and row.get("assists") == [want] and len(row["steps"]) == 1
                    and dismiss_el.clicked == notice and create_el.clicked,
                    f"AC-IB9.3, AC-IB9.4: notice={notice} must log {want['event']} and still pass, "
                    f"result={result!r} cause={cause!r} row={row!r}")

        # A trigger on screen whose target can't be tapped is a locator miss, never a silent pass.
        driver, _dismiss_el, _create_el = driver_for(True, dismissable=False)
        namespace["build_driver"] = lambda _intake: driver
        real_perform = namespace["perform_step"]
        namespace["perform_step"] = lambda step, intake, drv: (
            {"missed": True} if step.get("kind") == "assist" else real_perform(step, intake, drv))
        result, _cause, row = namespace["replay_once"](1)
        namespace["perform_step"] = real_perform
        _expect(result == "fail" and (row.get("assists") or [{}])[0].get("reason") == "target_missing",
                f"AC-IB9.3: a trigger whose target is missing must fail the run, result={result!r} row={row!r}")

        built = []
        namespace["build_driver"] = lambda _intake: built.append(True) or driver_for(True)[0]
        ledger = root / "ledger" / "authored.jsonl"
        code = namespace["main"](["--runs", "1", "--ledger", str(ledger)])
        logged = [json.loads(line) for line in (run / "replay-log.jsonl").read_text(encoding="utf-8").splitlines()]
        (run / "replay-log.jsonl").unlink()
        _expect(code == 3 and not built and len(logged) == 1 and logged[0].get("refused") == "assist_unapproved: step 1",
                f"AC-IB9.1: replay must refuse an assist no sealed review approved, before any gesture, "
                f"code={code!r} built={built!r} logged={logged!r}")

        class _SealedRuntime:
            def __getattr__(self, name):
                return getattr(real_runtime, name)

            def verify_seal(self, _run_dir, _ledger):
                return {"seal": "sealed", "manifest_sha256": "e" * 64, "reason": None}

        review = {"decisions": {"R2-1": "approved_assist"}, "items": [
            {"id": "R2-1", "trigger": "R2", "step_index": 1, "helper": True, "helper_kind": "dismiss"}]}
        (run / "seal-manifest.json").write_bytes(canonical_bytes({"run_id": run.name, "files": [], "review": review}))
        sealed_ns = _load_emitted(run / "flow.py", _SealedRuntime())
        sealed_ns["build_driver"] = lambda _intake: driver_for(True)[0]
        code = sealed_ns["main"](["--runs", "1", "--ledger", str(ledger)])
        logged = [json.loads(line) for line in (run / "replay-log.jsonl").read_text(encoding="utf-8").splitlines()]
        _expect(code == 0 and len(logged) == 1 and logged[0].get("result") == "pass" and logged[0].get("assists") == [fired],
                f"AC-IB9.3: a sealed, approved assist replays and its firing is logged, code={code!r} logged={logged!r}")


_AA60_LIKE = """\
1. Open the app.
2. Type the site.
3. Type the name.
4. Type the secret.
5. Leave the field.
6. Tap "Continue" to sign in. Do not tap "Log In": on this screen it goes back.
Expected
shows the My Site screen
"""


def _selftest_word_table() -> None:
    table = {row["prose_ref"]: row for row in word_table(_AA60_LIKE)}
    _expect(set(table) == {"1", "2", "3", "4", "5", "6", "E"}, f"word table rows: {sorted(table)}")
    for step in ("1", "2", "3", "4", "5"):
        _expect(table[step]["targets"] == [], f"step {step} should name nothing")
    step6 = {item["word"]: item for item in table["6"]["targets"]}
    _expect(step6["Continue"]["role"] == "own" and not step6["Continue"]["dont_tap"] and not step6["Continue"]["conflicting"],
            f"Continue: {step6.get('Continue')}")
    _expect(step6["Log In"]["dont_tap"] and step6["Log In"]["role"] == "own" and not step6["Log In"]["conflicting"],
            f"Log In: {step6.get('Log In')}")
    expected = table["E"]["targets"]
    _expect(len(expected) == 1 and expected[0]["word"] == "My Site" and expected[0]["role"] == "arrival",
            f"E: {expected}")
    save = word_table('1. Don\'t forget to tap "Save".')
    save_word = save[0]["targets"][0]
    _expect(save_word["word"] == "Save" and save_word["dont_tap"] and not save_word["conflicting"], f"Save: {save_word}")
    quoted = word_table('1. Don\'t tap "Save." or "Keep".')
    marks = {item["word"]: item for item in quoted[0]["targets"]}
    _expect(marks["Save." if "Save." in marks else "Save"]["dont_tap"] and marks["Keep"]["dont_tap"],
            f"a mark inside quotes ended a clause: {marks}")
    clash = word_table('1. Do not tap "X". "X" goes back.')
    cross = clash[0]["targets"][0]
    _expect(cross["word"] == "X" and cross["conflicting"] and not cross["dont_tap"], f"X: {cross}")

    extra = (
        '<XCUIElementTypeKeyboard type="XCUIElementTypeKeyboard" x="0" y="560" width="393" height="200" visible="true">'
        '<XCUIElementTypeKey type="XCUIElementTypeKey" name="continueKey" label="Continue"'
        ' x="300" y="700" width="80" height="40" visible="true"/>'
        "</XCUIElementTypeKeyboard>"
        '<XCUIElementTypeButton type="XCUIElementTypeButton" name="logInNav" label="Log In"'
        ' x="16" y="40" width="80" height="30" visible="true"/>'
        '<XCUIElementTypeButton type="XCUIElementTypeButton" name="logInBack" label="Log In"'
        ' x="16" y="80" width="40" height="30" visible="true"/>'
        '<XCUIElementTypeStaticText type="XCUIElementTypeStaticText" name="logInTitle" label="Log In"'
        ' x="120" y="40" width="160" height="30" visible="true"/>'
    )
    xml = AA60_SIGN_IN_XML.replace("</XCUIElementTypeApplication>", extra + "</XCUIElementTypeApplication>")
    view = {item["word"]: item for item in word_view(table["6"], xml)}
    kinds = sorted(item["kind"] for item in view["Continue"]["candidates"])
    _expect(kinds == ["button", "keyboard key"] and view["Continue"]["avoided"] == [], f"Continue view: {view['Continue']}")
    _expect(view["Log In"]["candidates"] == [] and len(view["Log In"]["avoided"]) == 3, f"Log In view: {view['Log In']}")

    # F18 (second review, item 8). An apostrophe inside a word opens no quote, so the clause ends at its mark.
    marks = {t["word"]: (t["role"], t["dont_tap"], t["conflicting"])
             for t in _step_targets('Do not tap Cancel, use the user\'s "Save". Tap "Go".', "1")}
    _expect(marks == {"Save": ("own", True, False), "Go": ("own", False, False)},
            f"F18: a possessive inside a don't-tap clause leaves the next sentence's word an own word, got {marks!r}")
    for opened in ("'til the list loads", "in the '90s list"):
        marks = {t["word"]: t["dont_tap"] for t in _step_targets(f'Don\'t tap "Cancel" {opened}. Tap "Go".', "1")}
        _expect(marks == {"Cancel": True, "Go": False},
                f"F31: an apostrophe that starts a word ({opened}) opens no quote, got {marks!r}")
    marks = {t["word"]: t["dont_tap"] for t in _step_targets("Don't tap 'Cancel. Now' or 'Skip'. Tap 'Go'.", "1")}
    _expect(marks == {"Cancel. Now": True, "Skip": True, "Go": False},
            f"F31: a mark inside single quotes does not end the clause, got {marks!r}")
    marks = {t["word"]: t["dont_tap"] for t in _step_targets("Never tap Cancel, I don't mean 'Skip'. Tap 'Go'.", "1")}
    _expect(marks == {"Skip": True, "Go": False}, f"F18: a quoted phrase still opens after a word's apostrophe, got {marks!r}")
    # One word whatever its case or spacing: inside a don't-tap clause and outside one, it is conflicting.
    cased = _step_targets('Never tap "Save" here. Then tap "save  " twice.', "1")
    _expect([(t["word"], t["normalised"], t["dont_tap"], t["conflicting"]) for t in cased] == [("Save", "save", False, True)],
            f'F18: "Save" inside a don\'t-tap clause and "save" outside it are one conflicting word, got {cased!r}')
    ghost = word_table('1. Tap "Ghost".')[0]
    huge = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="Fixture" x="0" y="0" width="393" height="852" visible="true">'
        '<XCUIElementTypeStaticText type="XCUIElementTypeStaticText" label="Ghost"'
        ' x="0" y="0" width="393" height="800" visible="true"/>'
        '<XCUIElementTypeStaticText type="XCUIElementTypeStaticText" label="Ghost"'
        ' x="0" y="0" width="393" height="800" visible="true"/>'
        "</XCUIElementTypeApplication>\n"
    )
    ghost_view = word_view(ghost, huge)[0]
    untried = [item["candidate_id"] for item in ghost_view["candidates"] if item["tappable"]]
    _expect(len(ghost_view["candidates"]) == 2 and untried == [], f"untappable rows were counted untried: {ghost_view}")


def _selftest_step_acts_stamp() -> None:
    """AC-AS8.8 and AC-AS8.4: detours are not steps, and the act's observe supplies the selector."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shared = root / "shared"
        failed = _act(candidate_id="c9")
        judge = {
            "phase": "observe", "step_index": 1, "trial_result": "failed", "act_line": 2,
            "page_source_path": "sources/observe-0001.xml", "started_at": "2026-12-03T12:00:02+00:00",
        }
        _prepare(shared, [_observe(), failed, judge, _act(), _observe(source="observe-0002.xml")], [_plan_step()])
        (shared / "sources" / "observe-0002.xml").write_text(
            '<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="Later" visible="true" '
            'x="0" y="0" width="200" height="400"/>\n',
            encoding="utf-8",
        )
        code, out = _invoke(["stamp", "--run-dir", str(shared)])
        _expect(code == 0 and "step_index" not in out, f"a failed trial and its retry share an index, code={code} out={out!r}")
        ir = json.loads((shared / "author-ir.json").read_text(encoding="utf-8"))
        good, _reason = _derive_selector(STUDIO_FIXTURE_XML, "c2", "id", _act())
        _expect(ir["steps"][0]["selector"] == good, f"the retry keeps its own observe's selector, got {ir['steps'][0].get('selector')!r}")

        doubled = root / "doubled"
        _prepare(doubled, [_observe(), _act(), _act(candidate_id="c3")], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(doubled)])
        _expect(code == 2 and _one_object(out).get("reason") == "step_index",
                f"two steps' acts on one index still refuse, code={code} out={out!r}")

        returned = root / "returned"
        _prepare(returned, [_observe(), _act(), _act(helper="return", candidate_id="c8")], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(returned)])
        _expect(code == 0 and _one_object(out).get("reason") != "act_without_plan",
                f"a return tap is not a step, code={code} out={out!r}")

        dismissed = root / "dismissed"
        open_judge = dict(judge, off_path_set={"start_line": 1, "return_taken": False, "word": [1, "Go"]})
        _prepare(dismissed, [
            _observe(), failed, open_judge,
            _act(helper="dismiss", candidate_id="c7"),
            _act(),
        ], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(dismissed)])
        ir = json.loads((dismissed / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {}
        _expect(code == 0 and len(ir.get("steps", [])) == 1 and ir["steps"][0].get("candidate_id") == "c2",
                f"a dismiss inside the detour is not a step, code={code} out={out!r} ir={ir!r}")

        named = root / "named"
        _prepare(named, [_observe(), _act(prose_ref=6)], [_plan_step(prose_ref=[6, "E"])])
        (named / "prose.md").write_text(
            "\n".join(f"{i}. Continue." for i in range(1, 7)) + "\n\nExpected\ndone\n",
            encoding="utf-8",
        )
        code, out = _invoke(["stamp", "--run-dir", str(named)])
        _expect(code == 0, f"[6, E] whose act names 6 stamps, code={code} out={out!r}")
        mismatch = root / "mismatch"
        _prepare(mismatch, [_observe(), _act(prose_ref=6)], [_plan_step(prose_ref=[5])])
        (mismatch / "prose.md").write_text("5. Continue.\n6. Continue.\n", encoding="utf-8")
        code, out = _invoke(["stamp", "--run-dir", str(mismatch)])
        _expect(code == 2 and _one_object(out).get("reason") == "prose_ref_mismatch",
                f"[5] whose act names 6 refuses prose_ref_mismatch, code={code} out={out!r}")

        withheld = root / "withheld"
        _prepare(withheld, [_observe(), _act(reason="[withheld]")], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(withheld)])
        _expect(code == 0 and _one_object(out).get("reason") != "secret",
                f"a withheld reason does not refuse secret, code={code} out={out!r}")
        secret = root / "secret-plan"
        _prepare(secret, [_observe(), _act()], [_plan_step(prose="password: hunter2")])
        code, out = _invoke(["stamp", "--run-dir", str(secret)])
        _expect(code == 2 and _one_object(out).get("reason") == "secret",
                f"a secret-looking plan string still refuses secret, code={code} out={out!r}")

        stale = root / "stale"
        _prepare(stale, [_observe(), _act()], [_plan_step()])
        (stale / "author-start.json").write_text(json.dumps({
            "prose_path": str(stale / "prose.md"), "prose_sha256": "ab", "word_table": [],
        }) + "\n", encoding="utf-8")
        code, out = _invoke(["stamp", "--run-dir", str(stale)])
        _expect(code == 2 and _one_object(out).get("reason") == "stale_observe",
                f"no observe after the latest act refuses stale_observe, code={code} out={out!r}")

        # F13 (second review, item 4): the last observe leaves an arrival word pending, in the fields the helper
        # writes (arrival_pending_set, and the same word under latches). Table R1's arrival_pending row refuses.
        def pinned(name: str, later: list[dict]) -> tuple[int, dict, Path]:
            folder = root / name
            landed = dict(_observe(2), act_line=2, trial_result="worked", arrival_pending_set=[[1, "Home"]],
                          latches={"arrival_pending": [[1, "Home"]]})
            _prepare(folder, [_observe(), _act(prose_ref=1, expect="leave", trial_for=[1, "Go"]), landed, *later], [_plan_step()])
            (folder / "author-start.json").write_text(json.dumps({
                "prose_path": str(folder / "prose.md"), "prose_sha256": "ab", "word_table": [
                    {"prose_ref": "1", "text": 'Tap "Go". The "Home" screen opens.', "targets": [
                        {"word": "Go", "normalised": "go", "position": 0, "role": "own", "dont_tap": False, "conflicting": False},
                        {"word": "Home", "normalised": "home", "position": 1, "role": "arrival", "dont_tap": False,
                         "conflicting": False}]}],
            }) + "\n", encoding="utf-8")
            code, out = _invoke(["stamp", "--run-dir", str(folder)])
            return code, _one_object(out) if code != 0 else {}, folder

        code, out, folder = pinned("arrival-pending", [])
        _expect(code == 2 and out.get("reason") == "arrival_pending"
                and not (folder / "author-ir.json").exists() and not (folder / "flow.py").exists(),
                f"F13: stamp refuses arrival_pending and writes no IR and no script, code={code} out={out!r}")
        code, out, folder = pinned("arrival-cleared", [dict(_observe(2), arrival_pending_cleared=[[1, "Home"]])])
        _expect(code == 0 and (folder / "author-ir.json").exists(),
                f"F13: once the word is cleared, stamp goes on, code={code} out={out!r}")

        # AS67 (AC-AS8.8, Table R5 wrong_tap): the ask_answer record names the leave lock's act by act_line, in
        # the shape the helper writes it. That act is then no step: neither the IR's steps nor its locks hold it.
        go_a, go_b = ["XCUIElementTypeButton", "goWrong", "Go", 0], ["XCUIElementTypeButton", "floatingCreateButton", "Go", 0]

        def after_wrong_tap(name: str, told: dict) -> tuple[int, dict, dict]:
            lines = [
                dict(_observe(2), act_line=2, trial_result="worked", arrival_pending_set=[[1, "Home"]],
                     lock=[{"prose_ref": 1, "word": "Go", "source": "trial", "row_identity": go_a, "act_line": 2}]),
                {"phase": "ask", "form": "decision", "ask_id": "ask-0001", "observe_path": "sources/observe-0001.xml",
                 "step_index": 2, "late": False, "decisions": [{
                     "phrase": "Home", "word": "Home", "prose_ref": 1, "step_index": 2, "rows": [], "pick": None,
                     "cause": "no_candidate", "cited_observe_path": "sources/observe-0001.xml"}]},
                told,
                {"phase": "resume", "result": "matched", "resumed_at": "2026-12-03T12:01:01+00:00"},
                dict(_observe(1), return_check="passed", rebuild="rebuilt"),
                _act(prose_ref=1, expect="leave", trial_for=[1, "Go"], row_identity=go_b),
                dict(_observe(2), act_line=8, trial_result="worked", settled=[[1, "Home"]],
                     lock=[{"prose_ref": 1, "word": "Go", "source": "trial", "row_identity": go_b, "act_line": 8}]),
            ]
            folder = root / name
            _prepare(folder, [_observe(), _act(candidate_id="c9", prose_ref=1, expect="leave", trial_for=[1, "Go"],
                                               row_identity=go_a), *lines], [_plan_step()])
            (folder / "author-start.json").write_text(json.dumps({
                "prose_path": str(folder / "prose.md"), "prose_sha256": "ab", "word_table": [
                    {"prose_ref": "1", "text": 'Tap "Go". The "Home" screen opens.', "targets": [
                        {"word": "Go", "normalised": "go", "position": 0, "role": "own", "dont_tap": False, "conflicting": False},
                        {"word": "Home", "normalised": "home", "position": 1, "role": "arrival", "dont_tap": False,
                         "conflicting": False}]}],
            }) + "\n", encoding="utf-8")
            code, out = _invoke(["stamp", "--run-dir", str(folder)])
            ir = json.loads((folder / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {}
            return code, _one_object(out) if code != 0 else {}, ir

        answered = {"phase": "ask_answer", "ask_id": "ask-0001", "answered_at": "2026-12-03T12:01:00Z",
                    "token_sha256": "0" * 64, "note": "", "answers": [{"position": 0, "answer": "wrong_tap", "row": None}]}
        code, out, ir = after_wrong_tap("wrong-tap", dict(answered, act_line=2, lock_withdrawn=[
            {"prose_ref": 1, "word": "Go", "act_line": 2}]))
        locks = ir.get("locks") or []
        _expect(code == 0 and [step.get("candidate_id") for step in ir.get("steps") or []] == ["c2"]
                and [(lock.get("word"), lock.get("row_identity"), lock.get("evidence")) for lock in locks]
                == [("Go", go_b, {"act_line": 8, "observe_line": 9})] and "goWrong" not in json.dumps(ir),
                f"AC-AS8.8: stamp drops the act a wrong_tap answer withdrew, by act_line, and the IR holds only the "
                f"later act and its lock, code={code} out={out!r} ir={ir!r}")
        code, out, ir = after_wrong_tap("wrong-tap-unrecorded", answered)
        _expect(code == 2 and out.get("reason") == "step_index",
                f"CQ-AS119: it is the answer record's lock_withdrawn that drops the act; without it two acts share "
                f"the step, code={code} out={out!r}")


def _selftest_views() -> None:
    """AS74 (AC-AS13.2 to AC-AS13.4): stamp writes the views and the fingerprint after the IR, and nothing
    reads them: lint exits 0 on a null fingerprint, a view that fails leaves stamp's exit 0, and deleting
    them changes no later result."""
    import author_views

    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    top = [alias.name for node in tree.body if isinstance(node, ast.Import) for alias in node.names]
    top += [node.module for node in tree.body if isinstance(node, ast.ImportFrom)]
    _expect("author_views" not in top, "author_stamp imports author_views lazily, never at module level")
    view_keys = ("views", "unavailable", "main_flow_sha256", "main_flow_reason")

    def meta_of(run: Path) -> dict:
        return json.loads((run / "author-meta.json").read_text(encoding="utf-8"))

    def prepared(root: Path, name: str, step: dict, *, platform: str | None = None, **act) -> Path:
        run = root / name
        _prepare(run, [_observe(), _act(**act)], [step])
        (run / "prose.md").write_text("1. Continue.\n", encoding="utf-8")
        if platform is not None:
            intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
            intake["target"]["platform"] = platform
            _write_json(run / "intake.json", intake)
        return run

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        legacy = prepared(root, "legacy", _plan_step())
        code, out = _invoke(["stamp", "--run-dir", str(legacy)])
        meta = meta_of(legacy)
        _expect(code == 0 and all(key in meta for key in view_keys) and meta["main_flow_sha256"] is None
                and meta["main_flow_reason"] == "legacy_ir",
                f"AC-AS13.3, AC-AS13.2: stamp writes the fingerprint, null with legacy_ir for an IR with no prose_ref, "
                f"code={code} out={out!r} meta={meta!r}")
        code, out = _invoke(["lint", "--run-dir", str(legacy)])
        _expect(code == 0 and _one_object(out) == {"result": "ok"}, f"AC-AS13.2(b): lint exits 0 on a legacy fingerprint, code={code} out={out!r}")

        bare = prepared(root, "bare", _plan_step(prose_ref=[1], precondition_query="c2"), platform="ios", prose_ref=1)
        code, out = _invoke(["stamp", "--run-dir", str(bare)])
        meta = meta_of(bare) if code == 0 else {}
        _expect(code == 0 and meta.get("main_flow_sha256") is None and meta.get("main_flow_reason") == "candidate_id_query"
                and (bare / author_views.MAIN_FLOW).is_file(),
                f"AC-AS13.2: a main step whose query is a bare candidate id has a null fingerprint, code={code} out={out!r} meta={meta!r}")
        code, out = _invoke(["lint", "--run-dir", str(bare)])
        _expect(code == 0 and _one_object(out) == {"result": "ok"}, f"AC-AS13.2(b): lint exits 0 on a null fingerprint, code={code} out={out!r}")

        plain = prepared(root, "plain", _plan_step(prose_ref=[1]), platform="ios", prose_ref=1)
        code, out = _invoke(["stamp", "--run-dir", str(plain)])
        meta = meta_of(plain) if code == 0 else {}
        view = json.loads((plain / author_views.MAIN_FLOW).read_text(encoding="utf-8")) if (plain / author_views.MAIN_FLOW).is_file() else {}
        sha = meta.get("main_flow_sha256")
        _expect(code == 0 and _one_object(out) == {"result": "ok"} and isinstance(sha, str) and len(sha) == 64
                and meta.get("main_flow_reason") is None and author_views.MAIN_FLOW in (meta.get("views") or [])
                and view.get("main_flow_sha256") == sha and [row.get("prose_ref") for row in view.get("rows") or []] == [[1]],
                f"AC-AS13.3: stamp writes the main-flow view and the fingerprint after the IR, code={code} out={out!r} meta={meta!r}")
        ir_bytes, script = (plain / "author-ir.json").read_bytes(), (plain / "flow.py").read_bytes()
        _expect(not any(name.encode() in script for name in author_views.VIEW_FILES) and b"main_flow" not in script and b"main_flow" not in ir_bytes,
                "AC-AS13.4: neither the IR nor the script names a view or the fingerprint")
        # AC-AS13.4(c): with the views and their meta keys deleted, lint and a second stamp give the same result.
        for name in author_views.VIEW_FILES:
            (plain / name).unlink(missing_ok=True)
        _write_json(plain / "author-meta.json", {key: value for key, value in meta.items() if key not in view_keys})
        code, out = _invoke(["lint", "--run-dir", str(plain)])
        _expect(code == 0 and _one_object(out) == {"result": "ok"}, f"AC-AS13.4(c): lint is the same with the views deleted, code={code} out={out!r}")
        code, out = _invoke(["stamp", "--run-dir", str(plain)])
        _expect(code == 0 and (plain / "author-ir.json").read_bytes() == ir_bytes and (plain / "flow.py").read_bytes() == script
                and meta_of(plain).get("main_flow_sha256") == sha,
                f"AC-AS13.4(c): a stamp after the views were deleted writes the same IR, script and fingerprint, code={code} out={out!r}")
        # A view made to fail never changes stamp's exit (AC-AS13.1(c), AC-AS13.4(a)).
        real = author_views.write_views

        def boom(run_dir):
            raise RuntimeError("fixture: the views fail")

        author_views.write_views = boom
        try:
            with contextlib.redirect_stderr(io.StringIO()) as noted:
                code, out = _invoke(["stamp", "--run-dir", str(plain)])
        finally:
            author_views.write_views = real
        _expect(code == 0 and _one_object(out) == {"result": "ok"} and (plain / "author-ir.json").read_bytes() == ir_bytes
                and "RuntimeError" in noted.getvalue(),
                f"a view made to fail leaves stamp's exit 0 and its one result line, code={code} out={out!r} err={noted.getvalue()!r}")
        # F33 (AC-AS13.1(b), AC-AS12.3(c)): what an earlier stamp or a stop recorded is not carried forward.
        stale = meta_of(plain)
        _expect(not any(key in stale for key in ("views", "main_flow_sha256", "main_flow_reason")),
                f"a stamp whose views fail names no view and no fingerprint of an earlier one, got {stale!r}")
        _write_json(plain / "author-meta.json", dict(stale, unavailable=[
            {"name": "author-ir.json", "reason": "missing"}, {"name": "flow.py", "reason": "missing"},
            {"name": "replay script", "reason": "missing"}, {"name": "author-start.json", "reason": "missing"}]))
        code, out = _invoke(["stamp", "--run-dir", str(plain)])
        listed = [item.get("name") for item in meta_of(plain).get("unavailable") or [] if item.get("name") not in author_views.VIEW_FILES]
        _expect(code == 0 and listed == ["author-start.json"] and meta_of(plain).get("main_flow_sha256") == sha,
                f"AC-AS12.3(c): after a stop, a stamp lists only the records the folder still lacks, code={code} got {listed}")


_PLAIN_IR = (
    b'{"setup_steps":[],"steps":[{"authored_rung":"id","candidate_id":"c2","deadline_s":15,'
    b'"gesture":"tap","match_count":1,"min_polls":2,"prose":"tap create","selector":{"kind":"id",'
    b'"node_id":"floatingCreateButton"},"step_index":1}]}\n'
)
# The plain script with the device session bound to 127.0.0.1 (owner's decision of 2026-12-21; was c082bea7…, the one line apart).
_PLAIN_SCRIPT_SHA = "683088cba47a6598da5d5cd5773a8316456e5c7484c2e43c674e9aa9157b1f8c"


def _selftest_locks() -> None:
    """AC-AS8.1: the IR lists standing locks and nothing of the free text."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        plain = root / "plain"
        _prepare(plain, [_observe(), _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(plain)])
        ir_bytes = (plain / "author-ir.json").read_bytes()
        script_sha = hashlib.sha256((plain / "flow.py").read_bytes()).hexdigest()
        _expect(code == 0 and ir_bytes == _PLAIN_IR and script_sha == _PLAIN_SCRIPT_SHA and b"locks" not in ir_bytes,
                f"a run with no lock keeps the previous IR and script, code={code} out={out!r}")

        locked = root / "locked"
        observe = _observe()
        observe["lock"] = [
            {"prose_ref": 1, "word": "Save", "source": "probe", "row_identity": "c4", "confidence": 0.8,
             "act_line": 2, "reason": "because the label", "instruction": "Tap the quoted Save"},
            {"prose_ref": 1, "word": "Go", "source": "trial", "row_identity": "c2", "confidence": 0.9,
             "act_line": 2, "reason": "the visible Go", "instruction": "Tap Go"},
        ]
        _prepare(locked, [observe, _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(locked)])
        ir = json.loads((locked / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {}
        text = (locked / "author-ir.json").read_text(encoding="utf-8") if code == 0 else ""
        words = [item.get("word") for item in ir.get("locks") or []]
        _expect(code == 0 and words == ["Go", "Save"]
                and [item.get("source") for item in ir["locks"]] == ["trial", "probe"]
                and "because the label" not in text and "Tap the quoted Save" not in text
                and "instruction" not in text and "reason" not in text,
                f"two locks, no free text, code={code} out={out!r} locks={ir.get('locks')!r}")
        first = (locked / "author-ir.json").read_bytes()
        code, _out = _invoke(["stamp", "--run-dir", str(locked)])
        _expect(code == 0 and (locked / "author-ir.json").read_bytes() == first, "a second stamp writes the same bytes")

        secret = root / "secret-label"
        bad = _observe()
        bad["lock"] = [{"prose_ref": 1, "word": "Go", "source": "trial", "row_identity": "password: hunter2", "act_line": 2}]
        _prepare(secret, [bad, _act()], [_plan_step()])
        code, out = _invoke(["stamp", "--run-dir", str(secret)])
        _expect(code == 2 and _one_object(out).get("reason") == "secret",
                f"a secret-looking row label still refuses secret, code={code} out={out!r}")

        unanswered = root / "unanswered"
        _prepare(unanswered, [_observe(), _act(),
                              {"phase": "ask", "ask_id": "ask-0009", "step_index": 1, "phrase": "Go", "rows": ["c2"]}],
                 [_plan_step(binding_ref="ask-0009")])
        code, out = _invoke(["stamp", "--run-dir", str(unanswered)])
        _expect(code == 2 and _one_object(out).get("reason") == "binding_unconfirmed",
                f"an unanswered binding_ref refuses binding_unconfirmed, code={code} out={out!r}")

        decided = root / "decided"
        _prepare(decided, [_observe(), _act(),
                           {"phase": "ask", "ask_id": "ask-0004", "step_index": 1, "phrase": "Go",
                            "token_sha256": "c" * 64, "rows": ["c2"]},
                           {"phase": "ask_answer", "ask_id": "ask-0004",
                            "answers": [{"answer": "pick", "row": "c2"}],
                            "answered_at": "2026-12-03T12:00:03+00:00"}],
                 [_plan_step(binding_ref="ask-0004")])
        code, out = _invoke(["stamp", "--run-dir", str(decided)])
        ir = json.loads((decided / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {}
        binding = (ir.get("steps") or [{}])[0].get("binding") or {}
        _expect(code == 0 and binding.get("rows") == ["c2"],
                f"a decision answered with a row confirms the binding, code={code} out={out!r} binding={binding!r}")

        # F12 (second review, item 9): a decision-form ask, in the shape the helper writes it. The answer's row
        # is a row identity, and only a decision for one of the plan step's prose steps binds (AC-IB3.2 as amended).
        go_row = ["XCUIElementTypeButton", "goB", "Go", 0]
        save_row = ["XCUIElementTypeButton", "save", "Save", 0]

        def decision(phrase: str, prose_ref) -> dict:
            return {"phrase": phrase, "word": phrase, "prose_ref": prose_ref, "step_index": 1, "rows": ["c1", "c2"],
                    "pick": "c1", "reasoning": "the first one", "confidence": 0.7, "cause": "conflicting",
                    "cited_observe_path": "sources/observe-0001.xml"}

        def asked(*decisions: dict) -> dict:
            return {"phase": "ask", "form": "decision", "ask_id": "ask-0001", "observe_path": "sources/observe-0001.xml",
                    "step_index": 1, "token_sha256": "d" * 64, "input_sha256": "e" * 64,
                    "opened_at": "2026-12-03T12:00:02+00:00", "late": False, "decisions": list(decisions)}

        def told(*answers: dict) -> dict:
            return {"phase": "ask_answer", "ask_id": "ask-0001", "answered_at": "2026-12-03T12:00:03Z",
                    "token_sha256": "d" * 64, "note": "", "answers": list(answers)}

        def stamped(name: str, lines: list[dict], prose_ref: list) -> tuple[int, dict, dict]:
            folder = root / name
            _prepare(folder, [_observe(), *lines, _act(prose_ref=prose_ref[0])],
                     [_plan_step(prose_ref=prose_ref, binding_ref="ask-0001")])
            (folder / "prose.md").write_text("1. Continue.\n2. Continue.\n3. Continue.\n\nExpected\ndone\n", encoding="utf-8")
            code, out = _invoke(["stamp", "--run-dir", str(folder)])
            ir = json.loads((folder / "author-ir.json").read_text(encoding="utf-8")) if code == 0 else {}
            return code, _one_object(out) if code != 0 else {}, (ir.get("steps") or [{}])[0].get("binding") or {}

        code, out, binding = stamped("decision-pick", [asked(decision("Go", 1)),
                                                       told({"position": 0, "answer": "pick", "row": go_row})], [1])
        _expect(code == 0 and binding.get("rows") == [go_row] and binding.get("phrase") == "Go"
                and binding.get("ask_id") == "ask-0001" and binding.get("token_sha256") == "d" * 64
                and binding.get("answered_at") == "2026-12-03T12:00:03Z",
                f"F12(a): a binding_ref that names an answered decision-form ask is accepted, code={code} out={out!r} "
                f"binding={binding!r}")
        two = [asked(decision("Go", 1), decision("Save", 2)),
               told({"position": 0, "answer": "pick", "row": go_row}, {"position": 1, "answer": "pick", "row": save_row})]
        code, out, binding = stamped("decision-own-step", two, [1])
        _expect(code == 0 and binding.get("rows") == [go_row] and binding.get("phrase") == "Go",
                f"F12(b): only the decision for the plan step's prose step binds, code={code} out={out!r} binding={binding!r}")
        code, out, binding = stamped("decision-other-step", two, [3])
        _expect(code == 2 and out.get("reason") == "binding_unconfirmed",
                f"F12(c): an ask with no decision for the plan step's prose step refuses binding_unconfirmed, "
                f"code={code} out={out!r}")
        code, out, binding = stamped("decision-note", [asked(decision("Go", 1)),
                                                       told({"position": 0, "answer": "note", "row": None})], [1])
        _expect(code == 2 and out.get("reason") == "binding_unconfirmed",
                f"F12: a note binds nothing, code={code} out={out!r}")
        # F29 (AC-IB3.2 as amended, AC-AS8.2): the pick failed on its screen, so its lock no longer stands.
        taken = dict(_act(prose_ref=1, trial_for=[1, "Go"], expect="leave"), row_identity=go_row)
        withdrawn = dict(_observe(), act_line=4, trial_result="failed",
                         lock_withdrawn=[{"prose_ref": 1, "word": "Go", "act_line": 4}])
        code, out, binding = stamped("decision-withdrawn", [asked(decision("Go", 1)),
                                                            told({"position": 0, "answer": "pick", "row": go_row}),
                                                            taken, withdrawn], [1])
        _expect(code == 2 and out.get("reason") == "binding_unconfirmed",
                f"F29: a binding_ref to a pick whose lock was withdrawn refuses, code={code} out={out!r} binding={binding!r}")
        code, out, binding = stamped("decision-expected", [asked(decision("My Site", "E")),
                                                           told({"position": 0, "answer": "pick", "row": go_row})], [1, "E"])
        _expect(code == 0 and binding.get("rows") == [go_row],
                f"F12: a decision for the Expected block binds a plan step that names E, code={code} out={out!r}")


def selftest() -> int:
    _selftest_step_acts_stamp()
    _selftest_locks()
    _selftest_substitution()
    _selftest_gestures()
    _selftest_query_guard()
    _selftest_write_claim()
    _selftest_collection()
    _selftest_build_driver()
    _selftest_sticky_signal()
    _selftest_query_fields()
    _selftest_after_tap()
    _selftest_check_corrected()
    _selftest_arrival()
    _selftest_template_wait_seal()
    _selftest_must_fail()
    _selftest_targets()
    _selftest_assists()
    _selftest_assist_replay()
    _selftest_indexes()
    _selftest_profile_type()
    _selftest_redact_log()
    _selftest_script_case()
    _selftest_failure_source()
    _selftest_refusals()
    _selftest_accept()
    _selftest_emit()
    _selftest_lint()
    _selftest_profile()
    _selftest_word_table()
    _selftest_views()
    print("selftest: PASS (author_stamp refusals, accept, emit, lint, profile, views)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
