#!/usr/bin/env python3
"""Authoring observe/act helper.

One process owns the uniqueness table, and later the gesture, the breaker, and
the author-meta stamps. The model still chooses which unique row the prose
means. OA20 is the observe command: fixture XML in, one append-only
author-steps.jsonl line out. No socket when --xml is set. No Appium import.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import base64
import hashlib
import html
import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

from author_walk import CONFIDENCE_MIN, _norm
from author_stamp import (
    AA60_SIGN_IN_XML,
    AA60_SITE_XML,
    SCROLL_SCRIPT,
    _derive_selector,
    _page_xml,
    _profile_expansion,
    _prose_of,
    _visible_elements,
    alert_nodes,
    arrival_reason,
    derive_views,
    lint_text,
    multi_action_alert,
    named_targets,
    page_rows,
    prose_steps,
    rows_matching,
    scroll_area,
    scroll_drag,
    t2_answered_steps,
    word_table,
    word_view,
)
from intake_form import INTAKE_APPROVED_NAME, approved_intake_sha256, xcuitest_session_capabilities
from ladder_index import STUDIO_FIXTURE_XML, candidate_table, document_screen_box, structural_locator
from replay_runtime import (
    ASSIST_DECISION,
    SEAL_MANIFEST,
    canonical_json,
    ledger_append,
    query_count,
    seal_manifest,
    verify_seal,
)
from schema_check import _looks_secret

UNSAFE_SNAPSHOT_KEYS = ("useFirstMatch", "snapshotMaxDepth", "snapshotMaxChildren")
DEFAULT_MIN_POLLS = 2
DEFAULT_DEADLINE_S = 15
JUDGE_POLL_S = 0.5  # between two reads of the judge's wait (AC-AS2.14)
RUNG_RANK = {"id": 4, "text": 3, "structural": 2, "offset+under-tap": 1, "vision_crop": 0}
TABLE_RUNGS = ("id", "text", "structural", "offset+under-tap")
GESTURES = ("tap", "type", "scroll")
ROW_KEYS = (
    "candidate_id",
    "type",
    "node_id",
    "text",
    "visible",
    "bounds",
    "rungs",
    "match_counts",
    "strongest_unique",
)
RUNG_KEYS = ("id", "text", "structural", "offset+under-tap")
FRAGILE_RUNG = "offset+under-tap"  # spec §2: the rung that finds an item only by its position (AC-AS8.7)


class _SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)

    def monotonic(self) -> float:
        return time.perf_counter()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


def _stamp(moment: datetime) -> str:
    if moment.tzinfo is None:
        raise ValueError("helper stamp requires a UTC offset")
    return moment.astimezone(timezone.utc).isoformat()


def unsafe_snapshot_key(settings: dict | None) -> str | None:
    """The key that would drop visible or cap the tree, or None when safe.

    useFirstMatch is set only when true. A depth or child cap is set when the
    caller passed a value, including 0.
    """
    if not isinstance(settings, dict):
        return None
    for key in UNSAFE_SNAPSHOT_KEYS:
        if key not in settings:
            continue
        value = settings[key]
        if key == "useFirstMatch":
            if value is True:
                return key
            continue
        if value is not None:
            return key
    return None


def source_carries_visible(xml: str) -> bool:
    """False when the document cannot be parsed or no element carries visible.

    A lean snapshot that drops visible is a failed observe, not an empty screen.
    """
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return False
    return any("visible" in elem.attrib for elem in root.iter())


def _settings_from_args(args: argparse.Namespace) -> dict:
    settings: dict = {}
    if args.snapshot_max_depth is not None:
        settings["snapshotMaxDepth"] = args.snapshot_max_depth
    if args.snapshot_max_children is not None:
        settings["snapshotMaxChildren"] = args.snapshot_max_children
    if args.use_first_match:
        settings["useFirstMatch"] = True
    return settings


def _row_identity(row: dict):
    """The screen-change identity: element type, name, and label."""
    name = row.get("name") if isinstance(row.get("name"), str) and row.get("name") != "" else row.get("node_id")
    label = row.get("label") if isinstance(row.get("label"), str) else row.get("text")
    return (row.get("type"), name, label)


def _identity_sha(rows: list[dict]) -> str:
    packed = sorted(json.dumps(list(_row_identity(row)), ensure_ascii=False) for row in rows)
    return hashlib.sha256("\n".join(packed).encode("utf-8")).hexdigest()


def _json_value(value):
    if isinstance(value, tuple):
        return [_json_value(item) for item in value]
    if isinstance(value, frozenset):
        return [_json_value(item) for item in sorted(value, key=str)]
    return value


def _start_table(run_dir: Path) -> list[dict]:
    path = Path(run_dir) / "author-start.json"
    if not path.is_file():
        return []
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return []
    table = record.get("word_table") if isinstance(record, dict) else None
    return [row for row in table or [] if isinstance(row, dict)]


def _observe_words(run_dir: Path, xml: str, rows: list[dict], *, open_picks: bool = False) -> list[dict]:
    """Named targets no standing lock covers (AC-AS1.3). A planted table or locator map is not read. With
    `open_picks`, also each word whose picked row no act has proved yet."""
    locks = _walk_state(run_dir, rows)["locks"]
    covered = {key for key, lock in locks.items() if not (open_picks and lock[0] == "person" and "acted" not in lock)}
    listed = []
    for item in _start_table(run_dir):
        ref = item.get("prose_ref")
        prose_ref: int | str | None = "E" if ref == "E" else int(ref) if isinstance(ref, str) and ref.isdigit() else ref
        for entry in word_view(item, xml):
            if (prose_ref, entry.get("word")) in covered:
                continue
            listed.append({
                "prose_ref": prose_ref,
                "word": entry.get("word"),
                "role": entry.get("role"),
                "dont_tap": entry.get("dont_tap"),
                "conflicting": entry.get("conflicting"),
                "candidates": entry.get("candidates") or [],
                "avoided": entry.get("avoided") or [],
            })
    return listed


def _memory_scope(run_dir: Path) -> dict:
    """What a run's memory lines are keyed by (AC-AS9.2, AC-AS9.5(a)): the app id (the iOS bundle id) and the
    platform, with the build and the run id each line also holds. The store is under `subjects_root`, the
    run folder's grandparent."""
    intake = _load_meta(Path(run_dir) / "intake.json")[0] or {}
    target = intake.get("target") if isinstance(intake.get("target"), dict) else {}
    build = target.get("build") if isinstance(target.get("build"), dict) else {}
    return {
        "subjects_root": Path(run_dir).resolve().parents[1],
        "app_id": build.get("bundle_id"),
        "platform": target.get("platform"),
        "build": {key: build.get(key) for key in ("version", "build_number", "tree_sha256")},
        "run_id": intake.get("run_id") if isinstance(intake.get("run_id"), str) and intake.get("run_id") else Path(run_dir).name,
    }


def _observe_memory(run_dir: Path, prior: list[dict], record: dict) -> None:
    """AC-AS9.2, AC-AS10.1(t): when this observe shows an unsettled own word, read the app's memory once and
    name each such word's hit, with its source run and build, and each candidate the memory holds as
    rejected (AC-AS2.8(a)). `memory` is "unavailable" when the store cannot be read (AC-AS9.1(a)). A word the
    person picked a row for is read too until an act proves the pick: its lock records what the memory holds
    on that row (AC-AS9.6(f))."""
    from author_memory import hits_in, read_records

    words = [
        word for word in _observe_words(run_dir, _page_xml(run_dir, record)[0], [*prior, record], open_picks=True)
        if word.get("role") == "own" and not word.get("dont_tap")
        and (len(word.get("candidates") or []) != 1 or word.get("conflicting"))
    ]
    if not words:
        return
    scope = _memory_scope(run_dir)
    known = isinstance(scope["platform"], str) and scope["platform"] != ""
    records = read_records(scope["subjects_root"], scope["app_id"]) if known else None
    if records is None:
        record["memory"] = "unavailable"
        return
    table = {row.get("candidate_id"): row for row in record.get("candidates") or []}
    hits, rejected = [], []
    for word in words:
        shown = [
            {"candidate_id": cand.get("candidate_id"), "row_identity": list(_row_identity(table[cand.get("candidate_id")])),
             "strongest_unique": table[cand.get("candidate_id")].get("strongest_unique")}
            for cand in word.get("candidates") or [] if cand.get("candidate_id") in table
        ]
        found = hits_in(records, scope["platform"], word.get("word"), shown)
        named = {"prose_ref": word.get("prose_ref"), "word": word.get("word")}
        if found["hit"] is not None:
            kept = found["hit"]["record"]
            hits.append(dict(named, candidate_id=found["hit"]["candidate_id"], source_run=kept.get("run_id"),
                             build=kept.get("build"), build_differs=kept.get("build") != scope["build"], record=kept))
        for item in found["rejected"]:
            rejected.append(dict(named, candidate_id=item["candidate_id"], source_run=item["record"].get("run_id"),
                                 record=item["record"]))
    record["memory"] = hits
    if rejected:
        record["memory_rejected"] = rejected


def _words_on_rows(xml: str, table: list[dict]) -> dict:
    found: dict = {}
    for item in table:
        for entry in word_view(item, xml):
            for cand in entry.get("candidates") or []:
                found.setdefault(cand.get("candidate_id"), []).append(entry.get("word"))
            for cand_id in entry.get("avoided") or []:
                if isinstance(cand_id, str):
                    found.setdefault(cand_id, []).append(entry.get("word"))
    return found


def _walk_rows(xml: str, table: list[dict]) -> list[dict]:
    """The walk's rows. A row's id is its identity and its rank among rows of that identity on the screen,
    so a lock, a failed row or a probed row names the same row on every observe that shows it. Candidate
    ids are per observe; only the call that names one is translated."""
    words = _words_on_rows(xml, table)
    attributes = {row["candidate_id"]: row for row in page_rows(xml)}
    rows = []
    seen: dict = {}
    for cand in candidate_table(xml)["candidates"]:
        identity = _row_identity(cand)
        rank = seen.get(identity, 0)
        seen[identity] = rank + 1
        shown = attributes.get(cand.get("candidate_id")) or {}
        rows.append({
            "id": identity + (rank,),
            "candidate_id": cand.get("candidate_id"),
            "identity": identity,
            "tappable": cand.get("strongest_unique") is not None,
            "words": tuple(words.get(cand.get("candidate_id"), ())),
            # The stay checks read these (AC-AS2.6(b)): the value check and finished_query.
            "name": shown.get("name"),
            "label": shown.get("label"),
            "value": shown.get("value"),
        })
    return rows


def _row_id_of(rows: list[dict], candidate_id):
    """The walk's row id of a candidate id on these rows, or the candidate id when no row has it."""
    for row in rows:
        if row.get("candidate_id") == candidate_id:
            return row["id"]
    return candidate_id


def _unnamed_alert(xml: str, table: list[dict]) -> dict | None:
    """The first visible alert or sheet the test does not name (AC-AS2.6(a)): no named target matches
    its name or label."""
    named = set()
    for item in table:
        for target in item.get("targets") or []:
            if isinstance(target, dict) and isinstance(target.get("word"), str):
                named.add(_norm(target["word"]))
    for node in alert_nodes(xml):
        if _norm(node.get("label")) in named or _norm(node.get("name")) in named:
            continue
        return {"type": node.get("type"), "name": node.get("name"), "label": node.get("label"),
                "candidate_ids": list(node.get("candidate_ids") or []), "buttons": node.get("buttons")}
    return None


def _open_act(rows: list[dict]) -> int | None:
    """The latest unjudged prose act or probe. A later dismissal does not replace it."""
    found = None
    for index, row in enumerate(rows):
        if row.get("phase") == "observe" and isinstance(row.get("act_line"), int) and not row.get("alert"):
            found = None
        elif (
            row.get("phase") == "act" and row.get("committed") is True
            and (row.get("prose_ref") is not None or row.get("helper") == "probe")
        ):
            found = index
    return found


def _judge_origin(rows: list[dict], act_index: int):
    """The clock the steady-screen wait uses: the act, a later act, or a resume. A pause does not count."""
    origin = parse_helper_stamp(rows[act_index].get("started_at"))
    for row in rows[act_index + 1:]:
        stamp = None
        if row.get("phase") == "act":
            stamp = parse_helper_stamp(row.get("started_at"))
        elif row.get("phase") == "resume":
            stamp = parse_helper_stamp(row.get("resumed_at"))
        if stamp is not None and (origin is None or stamp > origin):
            origin = stamp
    return origin


def _latches_of(state: dict) -> dict:
    latches: dict = {}
    if state.get("judge") is not None:
        latches["judge_pending"] = True
    off = state.get("off_path")
    if isinstance(off, tuple) and len(off) >= 3:
        word = list(off[2]) if isinstance(off[2], tuple) else off[2]
        latches["off_path"] = {"return_taken": bool(off[1]), "word": word}
    pending = state.get("arrival_pending") or ()
    if pending:
        latches["arrival_pending"] = [list(item) if isinstance(item, tuple) else item for item in sorted(pending, key=str)]
    due = state.get("due") or {}
    if due.get("device"):
        latches["ask_due"] = "device"
    elif due:
        latches["ask_due"] = [
            [key[0], key[1], cause] if isinstance(key, tuple) else [key, cause]
            for key, cause in due.items()
        ]
    return latches


def _load_source(xml_path, xml_text, transport, loader) -> str:
    if loader is not None:
        return loader()
    if xml_text is not None:
        return xml_text
    if xml_path is not None:
        return Path(xml_path).read_text(encoding="utf-8")
    if transport is not None:
        return transport.fetch_source()
    raise FileNotFoundError("observe has no fixture XML and no session transport")


def _waits_for_leave(prior: list[dict], act: dict) -> bool:
    """A probe, or an act whose effect is leave, as the walk reads it."""
    from author_walk import effect_of

    if act.get("helper") == "probe":
        return True
    prose = act.get("prose_ref")
    if type(prose) is not int:
        return act.get("expect") == "leave"
    declared = None
    for row in prior:
        if (
            row.get("phase") == "act" and row.get("prose_ref") == prose
            and row.get("expect") in ("leave", "stay")
        ):
            declared = row["expect"]
    return effect_of(act.get("expect"), declared) == "leave"


def _identities(xml: str) -> frozenset:
    """A screen as the judge reads it: the set of its rows' identities. How many rows share one is not part
    of it, so the wait and the judge never disagree on whether the screen changed."""
    return frozenset(_row_identity(row) for row in candidate_table(xml)["candidates"])


def _steady_screen(run_dir, prior, xml, clock, loader, transport, sid):
    """Re-read a leave trial or a probe until the screen is steady, or its deadline passes (AC-AS2.14(a)).

    The wait ends on two reads in a row that show one set differing from the act's observe, or at the
    act's deadline_s. It sleeps JUDGE_POLL_S between reads, through the injected clock. An observe that
    has nothing to read again (a fixture) takes its one read and is judged only when the deadline passed."""
    act_index = _open_act(prior)
    if act_index is None:
        return xml, None, False, None
    act = prior[act_index]
    if not _waits_for_leave(prior, act):
        return xml, None, False, act_index
    origin = _judge_origin(prior, act_index)
    deadline = act.get("deadline_s") if isinstance(act.get("deadline_s"), (int, float)) else DEFAULT_DEADLINE_S
    act_xml, _reason = _page_xml(run_dir, _act_observe(prior, act_index))
    act_rows = _identities(act_xml) if isinstance(act_xml, str) else None
    can_read = loader is not None or (transport is not None and isinstance(sid, str))
    before = (clock.now() - origin).total_seconds() if origin is not None else 0
    slept = 0.0
    last, last_rows, same = xml, _identities(xml), False
    deadline_hit = False
    while True:
        # The time slept counts even on a clock that stands still, so the wait always ends.
        elapsed = max((clock.now() - origin).total_seconds() if origin is not None else 0, before + slept)
        if elapsed >= deadline:
            deadline_hit = True
            break
        if (same and last_rows != act_rows) or not can_read:
            break
        clock.sleep(JUDGE_POLL_S)
        slept += JUDGE_POLL_S
        nxt = loader() if loader is not None else transport.fetch_source(sid)
        if not isinstance(nxt, str):
            break
        nxt_rows = _identities(nxt)
        last, last_rows, same = nxt, nxt_rows, nxt_rows == last_rows
    wait_s = max((clock.now() - origin).total_seconds(), before + slept) if origin is not None else None
    return last, wait_s, deadline_hit, act_index


PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _screen_key(xml: str) -> list:
    """What a marker is drawn from: each visible row's identity and bounds."""
    return sorted(
        json.dumps([list(_row_identity(row)), row.get("bounds")], ensure_ascii=False, sort_keys=True)
        for row in candidate_table(xml)["candidates"]
    )


def _capture(transport, sid: str, xml: str) -> tuple[bytes | None, str | None, str]:
    """AC-AS10.3: capture, then read the source again; when the two reads differ, retry once.

    Returns (png, reason, xml): the picture and the read it matches, or no picture, its reason and the
    read the observe was given. A screen still moving after the retry is not the screen to judge or save:
    the line keeps the read taken before the capture (AC-AS2.14). A capture that fails is not retried,
    and no read follows it."""
    given = xml
    for _attempt in range(2):
        try:
            png = transport.screenshot(sid)
        except (OSError, RuntimeError, ValueError) as exc:
            # OSError: the socket; RuntimeError: Appium answered with no picture; ValueError: bad base64 or JSON.
            return None, f"capture_failed: {exc.__class__.__name__}", given
        if not isinstance(png, bytes) or not png.startswith(PNG_MAGIC):
            return None, "capture_failed: not_png", given
        again = transport.fetch_source(sid)
        if not isinstance(again, str) or not source_carries_visible(again):
            return None, "screen_moving", given
        if _screen_key(again) == _screen_key(xml):
            return png, None, again
        xml = again
    return None, "screen_moving", given


def _save_shot(run_dir: Path, record: dict, png: bytes | None, reason: str | None) -> None:
    """Write the picture beside the line's page source, or record why there is none. Never a stale file."""
    rel = record.get("page_source_path")
    shot = rel[: -len(".xml")] + ".png" if isinstance(rel, str) and rel.endswith(".xml") else None
    if shot is not None and png is None:
        (Path(run_dir) / shot).unlink(missing_ok=True)
    if shot is None or png is None:
        record["screenshot"] = None
        record["screenshot_reason"] = reason or "no_page_source"
        return
    (Path(run_dir) / shot).write_bytes(png)
    record["screenshot"] = shot
    record["screenshot_reason"] = None


def _session_id(run_dir: Path) -> str | None:
    path = Path(run_dir) / "author-session.json"
    if not path.is_file():
        return None
    try:
        sid = json.loads(path.read_text(encoding="utf-8")).get("session_id")
    except (OSError, json.JSONDecodeError):
        return None
    return sid if isinstance(sid, str) else None


def _start_identities(run_dir: Path, rows: list[dict], off) -> frozenset | None:
    """The detour's start screen. off_path names the 1-based line of the act's observe (_act_observe)."""
    if not isinstance(off, tuple) or not off:
        return None
    start = off[0]
    if isinstance(start, frozenset):
        return start
    if type(start) is not int or not (1 <= start <= len(rows)):
        return None
    xml, reason = _page_xml(run_dir, rows[start - 1])
    if reason or not isinstance(xml, str):
        return None
    try:
        return frozenset(_row_identity(row) for row in candidate_table(xml)["candidates"])
    except ET.ParseError:
        return None  # a damaged page source: no start screen is known, so nothing can match it


def _key_list(items) -> list:
    return [list(item) if isinstance(item, tuple) else item for item in sorted(items, key=str)]


def _due_added(before: dict, after: dict):
    """New ask_due entries, as an observe or answer line records them: [prose_ref, word, cause] each, or
    "device" for the device."""
    old = before.get("due") or {}
    new = after.get("due") or {}
    if new.get("device") and not old.get("device"):
        return "device"
    added = [[key[0], key[1], cause] for key, cause in new.items() if isinstance(key, tuple) and key not in old]
    return sorted(added, key=str) or None


def _judge_observe(run_dir, prior, record, xml, act_index, judge_wait_s, judge_deadline_hit, clock, transport) -> None:
    """One observe line: judge the open act, then the return check. Never a second line.

    The state is the fold over the earlier lines (_walk_state). Each change this observe makes is written
    as a field on its own line, so the next fold sees it."""
    from author_walk import observe, return_check

    table = _start_table(run_dir)
    state = _walk_state(run_dir, prior)
    after = _walk_rows(xml, table)
    judge = state.get("judge")
    alert = _unnamed_alert(xml, table)
    if alert is not None:
        # judge_pending: an alert the test does not name judges nothing, checks no arrival, runs no return check.
        record["alert"] = alert
        if judge is not None:
            record[{"probe": "probe_result", "left": "act_result"}.get(judge[0], "trial_result")] = "alert"
            record["act_line"] = judge[4]
        record["latches"] = _latches_of(state)
        return
    judged = dict(state)
    judged["rows"] = after
    judged["seen"] = {"step_index": record.get("step_index", 0)}
    if judge is not None:
        act = prior[judge[4] - 1]
        judged = observe(state, {
            "rows": after,
            "step_index": record.get("step_index", 0),
            "settle_outcome": act.get("settle_outcome"),
            "judge_deadline_hit": judge_deadline_hit,
            "alert": False,
        })
        if judged.get("judge") is None:
            record["act_line"] = judge[4]
            record.update(judged.get("result") or {})
            fresh = _lock_records(state, judged, judge[4], act, prior[state["judge_line"] - 1], state.get("act_rows") or [])
            if fresh:
                record["lock"] = fresh
            withdrawn = _withdrawn_records(state, judged, judge[4])
            if withdrawn:
                record["lock_withdrawn"] = withdrawn
            if judged.get("off_path") is not None and state.get("off_path") != judged.get("off_path"):
                record["off_path_set"] = {
                    "start_line": state.get("judge_line"),
                    "return_taken": False,
                    "word": _json_value(judged["off_path"][2]),
                }
        if judge_wait_s is not None:
            record["judge_wait_s"] = judge_wait_s
            record["judge_deadline_hit"] = bool(judge_deadline_hit)
    settled = (judged.get("settled") or frozenset()) - (state.get("settled") or frozenset())
    if settled:
        record["settled"] = _key_list(settled)
    pending_now = judged.get("arrival_pending") or frozenset()
    pending_before = state.get("arrival_pending") or frozenset()
    if pending_now - pending_before:
        record["arrival_pending_set"] = _key_list(pending_now - pending_before)
    if pending_before - pending_now:
        record["arrival_pending_cleared"] = _key_list(pending_before - pending_now)
    due = _due_added(state, judged)
    if due:
        record["ask_due_set"] = due
    record["latches"] = _latches_of(judged)
    record["words"] = _observe_words(run_dir, xml, [*prior, record])
    off = judged.get("off_path")
    opened_here = judge is not None and state.get("off_path") != off
    if off is None or opened_here:
        return
    start = _start_identities(run_dir, prior, off)
    if start is None:
        return
    current = frozenset(_row_identity(row) for row in candidate_table(xml)["candidates"])
    held = dict(judged)
    held["off_path"] = (start, off[1], off[2])
    decision = return_check(held, [{"identity": item} for item in current], first=False, rebuild_ok=transport is not None)
    record["return_check"] = decision.get("return_check")
    if decision.get("rebuild") != "called":
        record["latches"] = _latches_of(decision)
        return
    outcome, extra = _on_device(_rebuild, run_dir, prior, transport, clock, None)
    landing = None
    if outcome == "not_started":
        record["rebuild"] = "not_started"
        record["rebuild_detail"] = extra
        decision = return_check(held, [{"identity": item} for item in current], first=False, rebuild_ok=False)
    elif outcome is None:
        sid = _session_id(run_dir)
        landing = _on_device(transport.fetch_source, sid) if sid else xml
        landing_ids = frozenset(_row_identity(row) for row in candidate_table(landing)["candidates"])
        decision = return_check(
            held, [{"identity": item} for item in current], first=False, rebuild_ok=True,
            rebuilt_rows=[{"identity": item} for item in landing_ids],
        )
        record["rebuild"] = decision.get("rebuild")
    else:
        record["rebuild"] = "blocked"
        record["rebuild_detail"] = outcome
        decision = return_check(held, [{"identity": item} for item in current], first=False, rebuild_ok=False)
    record["return_check"] = decision.get("return_check")
    record["latches"] = _latches_of(decision)
    if decision.get("due", {}).get("device"):
        record["ask_due_set"] = "device"
    if decision.get("rebuild") == "rebuilt" and isinstance(landing, str):
        _describe_landing(run_dir, record, xml, landing, prior)
        png, why = None, "no_device"
        if sid:
            png, why, shown = _on_device(_capture, transport, sid, landing)
            if png is not None and _screen_key(shown) != _screen_key(landing):
                png, why = None, "screen_moving"
        _save_shot(run_dir, record, png, why)


def _describe_landing(run_dir: Path, record: dict, before_xml: str, landing: str, prior: list[dict]) -> None:
    """After a rebuild lands, the line describes the landing screen: its source, rows, hash and words.
    The screen the rebuild started from is kept beside it."""
    rel = record.get("page_source_path")
    if not isinstance(rel, str):
        return
    before_rel = rel[: -len(".xml")] + "-before-rebuild.xml" if rel.endswith(".xml") else rel + ".before-rebuild"
    (Path(run_dir) / before_rel).write_text(before_xml, encoding="utf-8")
    (Path(run_dir) / rel).write_text(landing, encoding="utf-8")
    table = candidate_table(landing)
    record["rebuild_from_path"] = before_rel
    record["candidates"] = table["candidates"]
    record["candidate_count"] = table["candidate_count"]
    record["ambiguous_count"] = table["ambiguous_count"]
    record["row_set_sha256"] = _identity_sha(table["candidates"])
    record["words"] = _observe_words(run_dir, landing, [*prior, record])


def _lock_records(before: dict, after: dict, act_line: int, act: dict, named: dict | None = None, act_rows=()) -> list[dict]:
    """The locks this judging observe made. `named` is the act's observe line and `act_rows` its rows: a
    trial lock on the hit that line named holds `rank: "memory"` and `memory_record` (AC-AS2.7), and a
    trial or person lock on a row that line named as rejected holds `rejected_record` (AC-AS9.6(f))."""
    old = before.get("locks") or {}
    new = after.get("locks") or {}
    named = named if isinstance(named, dict) else {}

    def record_of(listed, key, rid):
        for item in listed if isinstance(listed, list) else []:
            if (isinstance(item, dict) and (item.get("prose_ref"), item.get("word")) == key
                    and _row_id_of(list(act_rows), item.get("candidate_id")) == rid):
                return item.get("record")
        return None

    records = []
    for key, lock in new.items():
        if key in old and old[key] == lock:
            continue
        prose, word = key if isinstance(key, tuple) and len(key) == 2 else (None, key)
        source = lock[0] if isinstance(lock, tuple) and lock else None
        identity = _json_value(lock[1]) if isinstance(lock, tuple) and len(lock) > 1 else None
        record = {
            "prose_ref": prose, "word": word, "row_identity": identity, "source": source,
            "act_line": act_line, "confidence": act.get("confidence"),
        }
        rid = lock[1] if isinstance(lock, tuple) and len(lock) > 1 else None
        detail = (after.get("lock_detail") or {}).get(key) or {}
        if source == "trial" and detail.get("rank") == "memory":
            record["rank"] = "memory"
            record["memory_record"] = record_of(named.get("memory"), key, rid)
        if source in ("trial", "person"):
            rejected = record_of(named.get("memory_rejected"), key, rid)
            if rejected is not None:
                record["rejected_record"] = rejected
        records.append(record)
    return records


def _withdrawn_records(before: dict, after: dict, act_line: int) -> list[dict]:
    old = before.get("locks") or {}
    new = after.get("locks") or {}
    return [
        {"prose_ref": key[0], "word": key[1], "act_line": act_line}
        for key in old
        if key not in new and isinstance(key, tuple)
    ]


# AC-AS5.1: what "the device does not answer" raises. OSError: the socket, a timeout, or an HTTP error for a
# session that is gone. RuntimeError: the boot script failed. SubprocessError: the boot timed out.
DEVICE_ERRORS = (OSError, RuntimeError, subprocess.SubprocessError)
DEVICE_LOST = "no_progress: device_lost"
# How long one session boot may take. The slowest of 307 recorded boots took 99.3 s (median 1.5 s). A dead
# device can cost two boots before the run ends, so a longer wait doubles.
BOOT_WAIT_S = 120


class _DeviceLost(Exception):
    """The device stopped answering inside a rebuild, which had already opened its one new session."""


def _on_device(fn, *args):
    """Run one device step of a rebuild; a device that does not answer there is lost (AC-AS5.1)."""
    try:
        return fn(*args)
    except DEVICE_ERRORS as exc:
        raise _DeviceLost() from exc


def _reopen(run_dir: Path, transport):
    """AC-AS5.1(a): drop the recorded session and open one new one. Returns prepare_session's triple."""
    _end_session(Path(run_dir), transport)
    return prepare_session(run_dir, transport)


def _still_reachable(run_dir: Path, transport, sid) -> bool:
    """After a call failed: does the session still answer, or else does one new session? No gesture is made."""
    try:
        transport.fetch_source(sid)
        return True
    except DEVICE_ERRORS:
        pass
    try:
        code, fresh, _status = _reopen(run_dir, transport)
        if code != 0:
            return False
        transport.fetch_source(fresh)
        return True
    except DEVICE_ERRORS:
        return False


def _device_lost(run_dir: Path) -> int:
    """AC-AS5.1(c), (d), (g): end the run. No line, no lock, no trial result and no pause-state.json."""
    _write_failed(Path(run_dir), DEVICE_LOST)
    print(json.dumps({"status": "attempted_and_failed", "failure_reason": DEVICE_LOST}))
    return 3


def _paused_on_ask(run_dir: Path) -> dict | None:
    """AC-FA5.1: is the run paused on an open ask? Returns the fields of the `paused` refusal, or None. This
    reads pause-state.json only, so a run folder without one behaves as it always did. A file that is there
    and cannot be read is a pause as well: it is written when a run pauses, and code that cannot tell what
    is open reaches no device. `resume` cannot read it either, so that refusal names no next move."""
    path = run_dir / "pause-state.json"
    if not path.is_file():
        return None
    state, unreadable = _load_meta(path)
    if unreadable:
        return {"detail": "pause_state_unreadable"}
    opened = state.get("open")
    return {"next": "resume"} if isinstance(opened, dict) and opened.get("kind") == "ask" else None


def run_observe(
    run_dir,
    step_index: int,
    *,
    xml_path=None,
    xml_text: str | None = None,
    settings: dict | None = None,
    clock=None,
    transport=None,
    loader=None,
) -> int:
    """Append one observe line, or refuse before any fetch.

    Exit 2: unsafe snapshot setting, or a source that does not carry visible.
    Exit 1: nothing to read. Exit 0: the jsonl line and the page source exist.
    Exit 3 or 4: the no-progress breaker, before any fetch.
    Exit 2: the start record cannot be written (start_record_unavailable), before any fetch.
    """
    run_dir = Path(run_dir)
    clock = clock or _SystemClock()
    paused = _paused_on_ask(run_dir)
    if paused is not None:
        # AC-FA5.1: about the pause only. It is no row of Table R1, and no line is appended.
        return _refused("paused", **paused)
    pinned = write_start_record(run_dir, clock)
    if pinned != 0:
        return pinned
    stopped = enforce_breaker(run_dir, step_index, clock.now())
    if stopped:
        return stopped
    if unsafe_snapshot_key(settings):
        return 2
    started_at = _stamp(clock.now())
    t0 = clock.monotonic()
    jsonl_path = run_dir / "author-steps.jsonl"
    prior = _read_jsonl(jsonl_path)
    live = loader is None and xml_text is None and not xml_path
    if live and transport is None:
        return 1
    reopened = False
    for attempt in (1, 2):
        # AC-AS5.1(a): the device reads of one observe. When one fails, open one new session and repeat them.
        fetch_t = clock.monotonic()
        sid = None
        png, shot_reason = None, "no_device"
        try:
            if live:
                code, sid, status = prepare_session(run_dir, transport) if attempt == 1 else _reopen(run_dir, transport)
                if code != 0:
                    if status:
                        print(json.dumps({"status": status}))
                    return code
                xml_text = transport.fetch_source(sid)
            xml = _load_source(xml_path, xml_text, transport, loader)
            page_source_s = clock.monotonic() - fetch_t
            if not source_carries_visible(xml):
                return 2
            xml, judge_wait_s, judge_deadline_hit, act_index = _steady_screen(
                run_dir, prior, xml, clock, loader, transport, sid,
            )
            if not isinstance(xml, str) or not source_carries_visible(xml):
                return 2
            if live:
                png, shot_reason, xml = _capture(transport, sid, xml)
            break
        except FileNotFoundError:
            # No fixture file, or no toolchain to boot with: nothing to read. That is not a lost device.
            return 1
        except DEVICE_ERRORS:
            if not live:
                raise
            if attempt == 2:
                return _device_lost(run_dir)
            xml_text = None
            reopened = True
    table = candidate_table(xml)
    seq = len(prior) + 1
    rel = f"sources/observe-{seq:04d}.xml"
    dest = run_dir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(xml, encoding="utf-8")
    record = {
        "phase": "observe",
        "step_index": step_index,
        "started_at": started_at,
        "duration_s": clock.monotonic() - t0,
        "page_source_s": page_source_s,
        "candidate_count": table["candidate_count"],
        "ambiguous_count": table["ambiguous_count"],
        "page_source_path": rel,
        "candidates": table["candidates"],
        "row_set_sha256": _identity_sha(table["candidates"]),
        "words": _observe_words(run_dir, xml, prior),
        "latches": {},
    }
    if reopened:
        record["session_reopened"] = True
    _save_shot(run_dir, record, png, shot_reason)
    try:
        _judge_observe(run_dir, prior, record, xml, act_index, judge_wait_s, judge_deadline_hit, clock, transport)
    except _DeviceLost:
        return _device_lost(run_dir)
    # After the judge: a lock made here, or a rebuild's landing screen, changes the words this line lists.
    _observe_memory(run_dir, prior, record)
    with jsonl_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
    return 0


STEP_CLOCK = timedelta(minutes=8)
DEFAULT_STOP_LOSS_MINUTES = 60


def parse_helper_stamp(value) -> datetime | None:
    """Aware UTC, or None when the text is missing, naive, or unparseable."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    elif not (len(text) >= 6 and text[-6] in "+-" and text[-3] == ":"):
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def _policies(run_dir: Path) -> dict:
    path = run_dir / "intake.json"
    if not path.is_file():
        return {}
    intake = json.loads(path.read_text(encoding="utf-8"))
    policies = intake.get("policies") if isinstance(intake, dict) else None
    return policies if isinstance(policies, dict) else {}


def _trace_has_index(run_dir: Path, step_index: int) -> bool:
    path = run_dir / "navigation-trace.json"
    if not path.is_file():
        return False
    data = json.loads(path.read_text(encoding="utf-8"))
    steps = data.get("steps") if isinstance(data, dict) else None
    if not isinstance(steps, list):
        return False
    return any(isinstance(step, dict) and step.get("step_index") == step_index for step in steps)


def _author_prose_path(run_dir: Path) -> Path | None:
    """The intake's prose file, or None when this run does not name one."""
    path = run_dir / "intake.json"
    if not path.is_file():
        return None
    try:
        intake = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(intake, dict):
        return None
    source = intake.get("test_source")
    if not isinstance(source, dict) or source.get("kind") != "prose":
        return None
    prose = source.get("path")
    if not isinstance(prose, str) or prose == "":
        return None
    return Path(prose)


def _start_record_failed(run_dir: Path) -> int:
    """The pin could not be written. Name that failure; write no observe line."""
    print(json.dumps({"failure_reason": "start_record_unavailable"}))
    try:
        _write_failed(run_dir, "start_record_unavailable")
    except OSError:
        pass
    return 2


def write_start_record(run_dir, clock=None) -> int:
    """Pin the prose and its word table once. A second call does not rewrite either file."""
    run_dir = Path(run_dir)
    copy_path = run_dir / "author-start-prose.txt"
    record_path = run_dir / "author-start.json"
    if copy_path.is_file() and record_path.is_file():
        return 0
    prose = _author_prose_path(run_dir)
    if prose is None:
        return 0
    if not prose.is_file() or not os.access(run_dir, os.W_OK):
        return _start_record_failed(run_dir)
    try:
        data = prose.read_bytes()
        if not copy_path.exists():
            copy_path.write_bytes(data)
        if not record_path.exists():
            moment = (clock or _SystemClock()).now()
            record_path.write_text(
                json.dumps({
                    "prose_path": str(prose),
                    "prose_sha256": hashlib.sha256(data).hexdigest(),
                    "written_at": _stamp(moment),
                    "word_table": word_table(data.decode("utf-8")),
                }) + "\n",
                encoding="utf-8",
            )
    except OSError:
        return _start_record_failed(run_dir)
    return 0


# AC-AS12.3: the records a run folder holds besides its script, its last observe's page source and the views.
STOP_RECORDS = ("author-start.json", "author-start-prose.txt", "author-steps.jsonl", "author-plan.json", "author-ir.json")


def _missing_records(run_dir: Path, meta: dict) -> list[dict]:
    """AC-AS12.3(c): each record a stopped run's folder lacks, as `{name, reason}`. The views and the
    fingerprint are listed by author_views, which derive_views calls next."""
    found = [{"name": name, "reason": "missing"} for name in STOP_RECORDS if not (run_dir / name).is_file()]
    script = meta.get("script_path") if isinstance(meta.get("script_path"), str) and meta.get("script_path") else None
    if script is None or not (run_dir / script).is_file():
        found.append({"name": script or "replay script", "reason": "missing"})
    log = run_dir / "author-steps.jsonl"
    try:
        observes = [row for row in _read_jsonl(log) if isinstance(row, dict) and row.get("phase") == "observe"]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return found + [{"name": "last observe page source", "reason": "author-steps.jsonl unreadable"}]
    source = observes[-1].get("page_source_path") if observes else None
    if not observes:
        found.append({"name": "last observe page source", "reason": "no observe was recorded"})
    elif not isinstance(source, str) or source == "":
        found.append({"name": "last observe page source", "reason": "the last observe names no page source"})
    elif not (run_dir / source).is_file():
        found.append({"name": source, "reason": "missing"})
    return found


def _write_failed(run_dir: Path, reason: str) -> None:
    """End the run `attempted_and_failed` with its reason (AC-AS12.3(a)), and list what its folder lacks:
    each missing record here, and each view through derive_views, which names a view as written only when
    its file is (AC-AS12.3(c), (d))."""
    path = run_dir / "author-meta.json"
    meta: dict = {}
    if path.is_file():
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            meta = loaded
    meta["status"] = "attempted_and_failed"
    meta["failure_reason"] = reason
    meta["unavailable"] = _missing_records(run_dir, meta)
    path.write_text(json.dumps(meta) + "\n", encoding="utf-8")
    derive_views(run_dir)


def _fire_breaker(run_dir: Path, step_index: int, why: str) -> int:
    policies = _policies(run_dir)
    if policies.get("on_unlocated_step") == "resolve_studio" and not _trace_has_index(run_dir, step_index):
        print(f"resolve_studio: {why}")
        return 4
    _write_failed(run_dir, f"no_progress: {why}")
    return 3


def enforce_breaker(run_dir: Path, step_index: int, now: datetime) -> int | None:
    """Exit 3 or 4 when author-steps.jsonl already shows no progress. Otherwise None.

    Strikes count failed acts only. Observe lines start the step clock and do
    not add strikes. A commit resets strikes for that index. The stage cap
    stays on the earliest stamp in the run.
    """
    meta_path = run_dir / "author-meta.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        reason = meta.get("failure_reason") if isinstance(meta, dict) else None
        if isinstance(reason, str) and reason.startswith("no_progress:"):
            return 3
    rows = _read_jsonl(run_dir / "author-steps.jsonl")
    run_stamps: list[datetime] = []
    step_stamps: list[datetime] = []
    strikes = 0
    step_committed = False
    previous: datetime | None = None
    for row in rows:
        if row.get("phase") not in ("observe", "act"):
            continue
        stamp = parse_helper_stamp(row.get("started_at"))
        if stamp is None or (previous is not None and stamp < previous):
            return _fire_breaker(run_dir, step_index, "bad or backwards stamp")
        previous = stamp
        run_stamps.append(stamp)
        if row.get("step_index") != step_index:
            continue
        step_stamps.append(stamp)
        if row.get("phase") != "act":
            continue
        if row.get("committed") is True:
            strikes = 0
            step_committed = True
        elif row.get("committed") is False:
            strikes += 1
    if not run_stamps:
        return None
    if now.tzinfo is None:
        return _fire_breaker(run_dir, step_index, "bad or backwards stamp")
    now_utc = now.astimezone(timezone.utc)
    if now_utc < run_stamps[0]:
        return _fire_breaker(run_dir, step_index, "bad or backwards stamp")
    policies = _policies(run_dir)
    minutes = policies.get("stop_loss_minutes", DEFAULT_STOP_LOSS_MINUTES)
    if isinstance(minutes, bool) or not isinstance(minutes, (int, float)):
        minutes = DEFAULT_STOP_LOSS_MINUTES
    if now_utc - run_stamps[0] - _paused_since(rows, run_stamps[0], now_utc) >= timedelta(minutes=float(minutes)):
        return _fire_breaker(run_dir, step_index, "stage cap")
    if (step_stamps and not step_committed
            and now_utc - step_stamps[0] - _paused_since(rows, step_stamps[0], now_utc) >= STEP_CLOCK):
        return _fire_breaker(run_dir, step_index, "step clock")
    if strikes >= 3:
        return _fire_breaker(run_dir, step_index, "3 failed acts")
    return None


def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _append_jsonl(path: Path, record: dict) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")


def _one_gesture(gesture) -> str | None:
    if isinstance(gesture, str) and gesture in GESTURES:
        return gesture
    if isinstance(gesture, (list, tuple)) and len(gesture) == 1 and gesture[0] in GESTURES:
        return gesture[0]
    return None


def _candidate_by_id(observe: dict | None, candidate_id: str) -> dict | None:
    if not observe:
        return None
    for row in observe.get("candidates") or []:
        if row.get("candidate_id") == candidate_id:
            return row
    return None


def _same_node(row: dict, observe_row: dict) -> bool:
    """Node identity shared by uniqueness and absence: type plus id, or bounds and text."""
    if row.get("type") != observe_row.get("type"):
        return False
    if observe_row.get("node_id"):
        return row.get("node_id") == observe_row.get("node_id")
    return row.get("bounds") == observe_row.get("bounds") and row.get("text") == observe_row.get("text")


def _places(xml: str) -> dict[str, tuple]:
    """Each candidate's parent type, type and index: the place its structural selector names."""
    parent_map, id_counts, area, elements = _visible_elements(xml)
    found = {}
    for index, (elem, box) in enumerate(elements):
        locator = structural_locator(elem, parent_map, id_counts, screen_area=area, box=box)
        if locator is not None:
            found[f"c{index}"] = (locator["parent_type"], locator["child_type"], locator["index"])
    return found


class _Target:
    """The observed row an act names, found again on a later read.

    Type plus id, or bounds and text, names most rows. Rows that share an id or a label need their place too:
    the structural place on rung structural, the bounds on rung offset+under-tap. The place decides only which row
    the gesture goes to. After it, the app may rebuild the row elsewhere, so the settle goes by the name alone."""

    def __init__(self, row: dict, rung: str, observed_xml: str | None) -> None:
        self.row = row
        self.rung = rung
        counts = row.get("match_counts") or {}
        repeated = any((counts.get(name) or 0) > 1 for name in ("id", "text"))
        self.by_place = repeated and rung == "structural"
        self.by_bounds = repeated and rung == "offset+under-tap"
        self.place = _places(observed_xml).get(row.get("candidate_id")) if self.by_place and observed_xml else None

    def named(self, xml: str) -> list[dict]:
        return [row for row in candidate_table(xml)["candidates"] if _same_node(row, self.row)]

    def settled_on(self, rows: list[dict]) -> dict | None:
        """A row that shows the tapped one is still there: the one match, or any match of a repeated name."""
        matches = [row for row in rows if row.get("rungs", {}).get(self.rung) == "unique"]
        return matches[0] if len(matches) == 1 or (matches and (self.by_place or self.by_bounds)) else None

    def rows(self, xml: str) -> list[dict]:
        """The rows that can take the gesture."""
        found = self.named(xml)
        if self.by_place:
            places = _places(xml)
            return [row for row in found if self.place is not None and places.get(row["candidate_id"]) == self.place]
        if self.by_bounds:
            return [row for row in found if row.get("bounds") == self.row.get("bounds")]
        return found

    def unique(self, rows: list[dict]) -> dict | None:
        """The one row whose authored rung is unique."""
        matches = [row for row in rows if row.get("rungs", {}).get(self.rung) == "unique"]
        return matches[0] if len(matches) == 1 else None


def _selector_refusal(row: dict | None, rung: str) -> str | None:
    if row is None:
        return "candidate"
    if rung == "vision_crop":
        if any(row.get("rungs", {}).get(name) == "unique" for name in TABLE_RUNGS):
            return "vision"
        return None
    if rung not in RUNG_RANK or row.get("rungs", {}).get(rung) != "unique":
        return "not-unique"
    strongest = row.get("strongest_unique")
    if strongest in RUNG_RANK and RUNG_RANK[strongest] > RUNG_RANK[rung]:
        return "stronger"
    if rung == "offset+under-tap" and any(row.get("rungs", {}).get(name) == "unique" for name in TABLE_RUNGS[:3]):
        return "offset"
    return None


def _predicate_text(text) -> str:
    # Same body as _predicate_text in the script author_stamp emits; the type
    # transport selftest checks the two agree.
    escaped = str(text).replace("\\", "\\\\").replace('"', '\\"')
    return 'label == "' + escaped + '"'


def _type_locator(row: dict | None, rung: str) -> tuple[str, str] | None:
    """The element lookup replay uses for a typed step (author_stamp.perform_step).

    Only the id and text rungs map to one lookup without the page tree. Other
    rungs return None, and the transport types into the focused element.
    """
    if not isinstance(row, dict):
        return None
    if rung == "id":
        node = row.get("node_id")
        if isinstance(node, str) and node != "":
            return ("accessibility id", node)
    if rung == "text":
        label = row.get("text")
        if isinstance(label, str) and label != "":
            return ("-ios predicate string", _predicate_text(label))
    return None


def _act_observe(rows: list[dict], before: int | None = None) -> dict | None:
    """The observe an act is made against: the last observe line before that act, not the latest at its index."""
    limit = len(rows) if before is None else before
    found = None
    for row in rows[:limit]:
        if isinstance(row, dict) and row.get("phase") == "observe":
            found = row
    return found


def _walk_table(run_dir: Path) -> tuple[dict, dict, dict]:
    """The start record's word table in the walk's shape, its target positions, and each step's text."""
    from author_walk import walk_table

    return walk_table(_start_table(run_dir))


def _declared_expects(table: dict, rows: list[dict]) -> None:
    """Each prose step's expect is the one its acts declare (AC-AS10.1(d)); the latest act line wins."""
    from author_walk import declared_expects

    declared_expects(table, rows)


def _line_rows(run_dir: Path, rows: list[dict], line, table_rows: list[dict], cache: dict) -> list[dict]:
    if type(line) is not int or not (1 <= line <= len(rows)):
        return []
    if line not in cache:
        xml, reason = _page_xml(run_dir, rows[line - 1])
        cache[line] = _walk_rows(xml, table_rows) if not reason and isinstance(xml, str) else []
    return cache[line]


def _act_call(act: dict, act_rows: list[dict]) -> dict:
    """The call an act line records, as the walk judges it."""
    call = {
        "call": "probe" if act.get("helper") == "probe" or act.get("probe") is True else "act",
        "row": _row_id_of(act_rows, act.get("candidate_id")),
        "gesture": act.get("gesture") or "tap",
        "expect": act.get("expect"),
        "confidence": act.get("confidence"),
        "screen_changed": act.get("screen_changed", True),
        "reason": act.get("reason"),
        "instruction": act.get("instruction"),
    }
    if act.get("prose_ref") is not None:
        call["prose_ref"] = act["prose_ref"]
    if act.get("helper"):
        call["helper"] = act["helper"]
    if isinstance(act.get("probe_for"), list):
        call["probe_for"] = tuple(act["probe_for"])
    if act.get("typed_word") is not None:
        call["typed_word"] = act["typed_word"]
        call["check"] = "text"
    elif act.get("text_env"):
        call["check"] = "text_env"
    elif act.get("finished_query") is not None:
        call["check"] = "finished_query"
        call["finished_query"] = act["finished_query"]
    return call


def _with_row_ids(run_dir: Path, rows: list[dict], table_rows: list[dict], cache: dict) -> list[dict]:
    """A committed act line written before row_identity existed gets it from its own observe."""
    out = []
    observe_line = None
    for line, row in enumerate(rows, start=1):
        if isinstance(row, dict) and row.get("phase") == "observe":
            observe_line = line
        if (
            isinstance(row, dict) and row.get("phase") == "act" and row.get("committed") is True
            and "row_identity" not in row and isinstance(row.get("candidate_id"), str)
        ):
            found = _row_id_of(_line_rows(run_dir, rows, observe_line, table_rows, cache), row["candidate_id"])
            if isinstance(found, tuple):
                row = dict(row, row_identity=list(found))
        out.append(row)
    return out


def _line_memory(observe: dict, on_screen: list[dict], failed: dict) -> dict:
    """The walk's memory input, `{(prose step, word): ("locked" | "rejected", row id)}`, from what one
    observe line named (AC-AS2.3: "the observe named a memory hit").

    The walk holds one entry per word. It is the word's hit until a trial of the word fails: the hit comes
    first only for the first trial (AC-AS2.3). After that, or with no hit, it is the newest rejected row that
    has not failed, which stays refused while another row is untried (AC-AS9.6(c)). With no such row, the
    hit stands while it has not failed."""
    found: dict = {}

    def entries(name: str) -> list[tuple]:
        listed = observe.get(name) if isinstance(observe.get(name), list) else []
        out = []
        for item in listed:
            if not isinstance(item, dict):
                continue
            key = (item.get("prose_ref"), item.get("word"))
            rid = _row_id_of(on_screen, item.get("candidate_id"))
            if isinstance(rid, tuple) and rid not in (failed.get(key) or ()):
                out.append((key, rid))
        return out

    # The line lists rejected rows newest first, so the newest is set last and stands.
    for key, rid in reversed(entries("memory_rejected")):
        found[key] = ("rejected", rid)
    for key, rid in entries("memory"):
        if key not in found or not failed.get(key):
            found[key] = ("locked", rid)
    return found


def _walk_state(run_dir: Path, rows: list[dict], memory=None) -> dict:
    """The walk's state: author_walk.fold over the lines, with the rows of the observes it names.

    The fold gives line numbers; this reads those observes' page sources for the current rows, the judged
    act's rows and start screen, and the last leave act's rows. Nothing else is read. With no `memory`
    given, the memory is what the act's observe line named: the open act's observe while it is not judged,
    else the latest observe."""
    from author_walk import fold

    table, target_at, prose_text = _walk_table(run_dir)
    _declared_expects(table, rows)
    table_rows = _start_table(run_dir)
    cache: dict = {}
    rows = _with_row_ids(run_dir, rows, table_rows, cache)
    folded = fold(rows, table, memory or {})
    state = dict(folded)
    state["word_table"] = table
    state["target_at"] = target_at
    state["prose_text"] = prose_text
    seen_line = folded.get("seen")
    shown_line = seen_line if seen_line is not None else folded.get("observe_line")
    state["rows"] = _line_rows(run_dir, rows, shown_line, table_rows, cache)
    if memory is None:
        named_line = folded["judge"][3] if folded.get("judge") is not None else shown_line
        memory = {}
        if type(named_line) is int and 1 <= named_line <= len(rows):
            memory = _line_memory(rows[named_line - 1], _line_rows(run_dir, rows, named_line, table_rows, cache),
                                  folded.get("failed") or {})
    state["memory"] = dict(memory)
    state["seen"] = None if seen_line is None else {"step_index": rows[seen_line - 1].get("step_index"), "line": seen_line}
    alert = folded.get("alert") if seen_line is not None else None
    inside = set((alert or {}).get("candidate_ids") or [])
    state["alert_rows"] = frozenset(row["id"] for row in state["rows"] if row.get("candidate_id") in inside)
    judge = folded.get("judge")
    state["judge_line"] = None
    if judge is not None:
        kind, key, rid, obs_line, act_line, person = judge
        act_rows = _line_rows(run_dir, rows, obs_line, table_rows, cache)
        state["judge"] = (kind, key, rid, frozenset(row["identity"] for row in act_rows), act_line, person)
        state["judge_line"] = obs_line
        state["act_rows"] = act_rows
        state["pending_act"] = _act_call(rows[act_line - 1], act_rows)
    state["leave_rows"] = {
        step: _line_rows(run_dir, rows, entry[2], table_rows, cache)
        for step, entry in (folded.get("last_leave") or {}).items()
    }
    # What an ask reads: the typed words, and the probe's judging observe of a word found conflicting (AC-AS6.2(f)).
    state["typed"] = frozenset(target_at[pos] for pos in folded.get("typed_at") or () if pos in target_at)
    cited = {key: line for key, line in (folded.get("cite_line") or {}).items() if type(line) is int and 1 <= line <= len(rows)}
    state["cite"] = {key: _line_rows(run_dir, rows, line, table_rows, cache) for key, line in cited.items()}
    state["cite_path"] = {key: rows[line - 1].get("page_source_path") for key, line in cited.items()}
    return state


def _typed_position(state: dict, prose_ref, text: str | None) -> int | None:
    from author_walk import _norm

    if prose_ref is None or not isinstance(text, str) or text == "":
        return None
    want = _norm(text)
    for pos, key in (state.get("target_at") or {}).items():
        if isinstance(key, tuple) and len(key) == 2 and key[0] == prose_ref and key[1] == want:
            return pos
    return None


def _guard_sentence(cause: str) -> str:
    from author_walk import GUARDS

    for row in GUARDS:
        if row[0] == cause:
            return row[5]
    return ""


def _append_refusal(run_dir: Path, clock, step_index: int, call: dict, ref) -> int:
    cause, hit, sets, nxt = ref
    record = {
        "phase": "refusal",
        "started_at": _stamp(clock.now()),
        "step_index": step_index,
        "cause": cause,
        "next": nxt,
    }
    if call.get("prose_ref") is not None:
        record["prose_ref"] = call["prose_ref"]
    if call.get("helper"):
        record["helper"] = call["helper"]
    if isinstance(hit, (list, tuple)) and len(hit) == 2:
        record["word"] = [hit[0], hit[1]]
    if call.get("row"):
        record["candidate_id"] = call["row"]
    if sets:
        record["ask_due_set"] = sets
    if cause == "arrival_pending" and isinstance(hit, (list, tuple)):
        record["pending"] = [list(item) if isinstance(item, tuple) else item for item in hit]
    print(json.dumps({"refused": cause, "next": nxt, "sentence": _guard_sentence(cause)}))
    _append_jsonl(Path(run_dir) / "author-steps.jsonl", record)
    return 2


def _walk_engage(run_dir: Path, step_index: int, call: dict, rows: list[dict], clock, *, walk=None):
    """Ask Table R1 before the gesture. Returns (exit code of the refusal, None) or (None, the act line's walk fields)."""
    from author_walk import refusal

    from author_walk import _table_call, _typed_key, do_act, trial_key

    walk = _walk_state(run_dir, rows) if walk is None else walk
    agent_row = call.get("row")
    inner = dict(call)
    inner["row"] = _row_id_of(walk.get("rows") or [], agent_row)
    refused = refusal(walk, inner)
    if refused:
        return _append_refusal(run_dir, clock, step_index, call, refused), None
    fields: dict = {}
    if inner["row"] is not None and inner["row"] != agent_row:
        fields["row_identity"] = _json_value(inner["row"])
    if _table_call(inner) == "act":
        key = trial_key(walk, inner)
        if key is not None:
            fields["trial_for"] = list(key)
        settled = do_act(walk, inner).get("settled", frozenset()) - (walk.get("settled") or frozenset())
        # AC-AS2.11(b): the line names a typed word only by typed_word, never by its text (L27).
        settled = settled - {_typed_key(walk, inner)}
        if settled:
            fields["settled"] = _key_list(settled)
    return None, fields


def _answer_record(run_dir: Path, rows: list[dict], ask_id: str, choice) -> dict:
    """The decision form's ask_answer line for one choice of (word, (answer, row or typed text)) pairs.

    Each answer names its decision by position. The line also records the changes the fold cannot work
    out without the cited screen: the failed rows a note clears, the ask_due a wrong_tap sets, and the
    lock a wrong_tap withdraws, with that act's line. Typed text is never written. A back answer changes
    nothing on this line: its check runs at resume, and the resume record holds the result."""
    from author_walk import answer

    state = _walk_state(run_dir, rows)
    ask = next((row for row in rows if row.get("phase") == "ask" and row.get("ask_id") == ask_id), {}) or {}
    keys = []
    for decision in ask.get("decisions") or []:
        if decision.get("cause") == "device_off_path":
            keys.append("device")
        else:
            prose = decision.get("prose_ref")
            keys.append((int(prose) if isinstance(prose, str) and prose.isdigit() else prose,
                         decision.get("word") if "word" in decision else decision.get("phrase")))
    cited = None
    for line, row in enumerate(rows, start=1):
        if row.get("phase") == "observe" and row.get("page_source_path") == ask.get("observe_path"):
            cited = line
    screen = _line_rows(run_dir, rows, cited, _start_table(run_dir), {}) if cited else (state.get("rows") or [])
    after = answer(state, choice, rows=screen, check_passed=False)
    answers = []
    for key, (act, row) in choice:
        position = keys.index(key) if key in keys else None
        item = {"position": position, "answer": act, "row": None if act == "typed" else _json_value(row)}
        if act == "typed":
            lock = (after.get("locks") or {}).get(key)
            item["row"] = _json_value(lock[1]) if lock and lock[0] == "person" else None
        answers.append(item)
    record = {"phase": "ask_answer", "ask_id": ask_id, "answers": answers}
    cleared = [
        key for key, rows_failed in (state.get("failed") or {}).items()
        if rows_failed and not (after.get("failed") or {}).get(key)
        and any(act == "note" and k == key for k, (act, _r) in choice)
    ]
    if cleared:
        record["failed_cleared"] = _key_list(cleared)
    due = _due_added(state, after)
    if due and due != "device":
        record["ask_due_set"] = due
    withdrawn = _withdrawn_records(state, after, None)
    tapped = after.get("withdrawn_act")
    if any(act == "wrong_tap" for _k, (act, _r) in choice) and type(tapped) is int:
        record["act_line"] = tapped
        record["lock_withdrawn"] = [dict(item, act_line=tapped) for item in withdrawn if item.get("word")]
    return record


def run_act(
    run_dir,
    step_index: int,
    *,
    candidate_id: str,
    authored_rung: str,
    gesture,
    min_polls: int | None = None,
    deadline_s: float | None = None,
    clock=None,
    transport=None,
    fetch=None,
    text: str | None = None,
    text_env: str | None = None,
    vision_crop: str | None = None,
    completion_claim: bool = False,
    finished_query: str | None = None,
    in_progress_query: str | None = None,
    expected_count: int | None = None,
    end_state_block_query: str | None = None,
    write_claim: bool = False,
    server_check: str | None = None,
    probe: bool = False,
    prose_ref: int | None = None,
    helper: str | None = None,
    probe_for=None,
    expect: str | None = None,
    confidence: float | None = None,
    reason: str | None = None,
    instruction: str | None = None,
) -> int:
    """One gesture, then settle. A refusal appends committed false and exits 2.

    The gesture uses the refetch row's bounds. Settle commits when the authored
    rung has been unique on min_polls polls (settle_outcome present), a scroll's
    screen has shown the same rows on min_polls polls (present, AC-OA5.6), or the
    authored node has been absent on min_polls consecutive visible polls
    (settle_outcome departed). Offset uniqueness does not satisfy an id, text,
    or structural rung.
    """
    run_dir = Path(run_dir)
    clock = clock or _SystemClock()
    paused = _paused_on_ask(run_dir)
    if paused is not None:
        # AC-FA5.1: no act reaches the walk while an ask's exchange is open.
        return _refused("paused", **paused)
    stopped = enforce_breaker(run_dir, step_index, clock.now())
    if stopped:
        return stopped
    literal = text_env is None and text is not None
    if text_env:
        text = _env_value(run_dir, text_env)
    # Argument refusals: nothing is typed and no act line is written. The reason never echoes the text.
    if text is not None and text == "":
        print(json.dumps({"refused": "text is empty; type at least one character, or tap instead"}))
        return 2
    if literal and _matches_env_value(run_dir, text):
        print(json.dumps({"refused": "text matches a credentials value; pass its key name in text_env instead"}))
        return 2
    # Free text is checked before any line. A credential value is written nowhere (AC-AS10.4).
    if any(isinstance(item, str) and item != "" and _matches_env_value(run_dir, item) for item in (reason, instruction)):
        print(json.dumps({
            "refused": "free_text_credential",
            "next": "fix_call",
            "sentence": "Repeat the call with the field put right.",
        }))
        return 2
    jsonl = run_dir / "author-steps.jsonl"
    rows = _read_jsonl(jsonl)
    walk = _walk_state(run_dir, rows)
    typed_word = _typed_position(walk, prose_ref, text if literal else None)
    engaged = prose_ref is not None or helper not in (None, "")
    walk_fields: dict = {}
    if engaged:
        call = {
            "call": "act",
            "row": candidate_id,
            "gesture": _one_gesture(gesture) or gesture,
        }
        if prose_ref is not None:
            call["prose_ref"] = prose_ref
        if helper not in (None, ""):
            call["helper"] = helper
        if probe_for is not None:
            call["probe_for"] = tuple(probe_for) if isinstance(probe_for, (list, tuple)) else probe_for
        if expect is not None:
            call["expect"] = expect
        if confidence is not None:
            call["confidence"] = confidence
        if reason is not None:
            call["reason"] = reason
        if instruction is not None:
            call["instruction"] = instruction
        if literal and text:
            call["check"] = "text"
        elif text_env:
            call["check"] = "text_env"
        elif finished_query is not None:
            call["check"] = "finished_query"
        if typed_word is not None:
            call["typed_word"] = typed_word
        refused, walk_fields = _walk_engage(run_dir, step_index, call, rows, clock, walk=walk)
        if refused is not None:
            return refused
    if isinstance(reason, str) and _looks_secret(reason):
        reason, reason_flag = "[withheld]", "secret_like"
    else:
        reason_flag = None
    if isinstance(instruction, str) and _looks_secret(instruction):
        instruction, instruction_flag = "[withheld]", "secret_like"
    else:
        instruction_flag = None
    if helper == "probe":
        probe = True
    polls_needed = DEFAULT_MIN_POLLS if min_polls is None else min_polls
    deadline = DEFAULT_DEADLINE_S if deadline_s is None else deadline_s
    started_at = _stamp(clock.now())
    t0 = clock.monotonic()
    kind = _one_gesture(gesture)

    def finish(committed: bool, code: int, *, match_count=None, polls_completed=0, settle_wait_s=0.0, deadline_hit=False, settle_outcome: str | None = None) -> int:
        record = {
            "phase": "act",
            "step_index": step_index,
            "started_at": started_at,
            "duration_s": clock.monotonic() - t0,
            "gesture": kind,
            "candidate_id": candidate_id,
            "authored_rung": authored_rung,
            "match_count": match_count,
            "committed": committed,
            "polls_completed": polls_completed,
            "settle_wait_s": settle_wait_s,
            "deadline_hit": deadline_hit,
            "min_polls": polls_needed,
            "deadline_s": deadline,
        }
        if kind == "type" and text:
            record["text_input_redacted"] = "[typed]"
            if typed_word is not None:
                record["typed_word"] = typed_word
        if kind == "type" and text_env:
            # The key's name only, so a rebuild can type it again (AC-IB4.2). Never its value.
            record["text_env"] = text_env
        if probe:
            # AC-IB5.4: evidence for an ask, never a plan step, never replayed.
            record["probe"] = True
        if prose_ref is not None:
            record["prose_ref"] = prose_ref
        if helper not in (None, ""):
            record["helper"] = helper
        if probe_for is not None:
            record["probe_for"] = list(probe_for) if isinstance(probe_for, (list, tuple)) else probe_for
        if expect is not None:
            record["expect"] = expect
        if confidence is not None:
            record["confidence"] = confidence
        if reason is not None:
            record["reason"] = reason
        if reason_flag is not None:
            record["reason_withheld"] = reason_flag
        if instruction is not None:
            record["instruction"] = instruction
        if instruction_flag is not None:
            record["instruction_withheld"] = instruction_flag
        if completion_claim:
            record["completion_claim"] = True
        if finished_query is not None:
            record["finished_query"] = finished_query
        if in_progress_query is not None:
            record["in_progress_query"] = in_progress_query
        if expected_count is not None:
            record["expected_count"] = expected_count
        if end_state_block_query is not None:
            record["end_state_block_query"] = end_state_block_query
        if write_claim:
            record["write_claim"] = True
        if server_check is not None:
            record["server_check"] = server_check
        if vision_crop is not None:
            record["vision_crop"] = vision_crop
        if settle_outcome is not None:
            record["settle_outcome"] = settle_outcome
        record.update(walk_fields or {})
        _append_jsonl(jsonl, record)
        return code

    act_observe = _act_observe(_read_jsonl(jsonl))
    if kind is None or _selector_refusal(_candidate_by_id(act_observe, candidate_id), authored_rung):
        return finish(False, 2)
    chosen = _candidate_by_id(act_observe, candidate_id)
    if fetch is None:
        if transport is None:
            return finish(False, 2)
        refetch = None
        for attempt in (1, 2):
            # AC-AS5.1(a): before the gesture nothing has been done, so one new session may read again.
            try:
                code, sid, status = prepare_session(run_dir, transport) if attempt == 1 else _reopen(run_dir, transport)
                if code != 0:
                    if status:
                        print(json.dumps({"status": status}))
                    return finish(False, code)
                refetch = transport.fetch_source(sid)
                break
            except FileNotFoundError:
                raise  # no toolchain to boot with is not a lost device
            except DEVICE_ERRORS:
                if attempt == 2:
                    return _device_lost(run_dir)
        def fetch():
            return transport.fetch_source(sid)
    else:
        sid = None
        refetch = fetch()
    if not isinstance(refetch, str) or not source_carries_visible(refetch):
        return finish(False, 2)
    observed_xml, _reason = _page_xml(run_dir, act_observe)
    target = _Target(chosen, authored_rung, observed_xml)
    live = target.unique(target.rows(refetch))
    if live is None:
        print(json.dumps({"refused": "the row is not on the screen now, or is no longer the only match on this rung; observe again"}))
        return finish(False, 2)
    if kind == "scroll":
        screen = dict(zip(("x", "y", "width", "height"), document_screen_box(ET.fromstring(refetch))))
        area = scroll_area(live["bounds"], screen)
        if area is None:
            print(json.dumps({"refused": "the row is too short to scroll; name the row that holds the whole list or grid"}))
            return finish(False, 2)
        live = dict(live, bounds=area)
    if transport is not None:
        try:
            if kind == "type":
                transport.perform(kind, live["bounds"], text, locator=_type_locator(live, authored_rung))
            else:
                transport.perform(kind, live["bounds"], None)
        except Exception as exc:  # noqa: BLE001 - any transport failure is one failed act, counted by the breaker
            if sid is not None and isinstance(exc, DEVICE_ERRORS) and not _still_reachable(run_dir, transport, sid):
                # AC-AS5.1(b): the act is not repeated. Its one line has no result, and the run ends.
                finish(False, 3)
                return _device_lost(run_dir)
            # Only the class name: a transport message can carry request details.
            print(json.dumps({"refused": f"the gesture failed: {type(exc).__name__}"}))
            return finish(False, 2)

    settle_t = clock.monotonic()
    pre_tap_count = live["match_counts"][authored_rung]
    unique_polls = 0
    absent_run = 0
    polls_completed = 0
    deadline_hit = False
    match_count = None
    lost_after_gesture = False
    last_rows = None
    while unique_polls < polls_needed and absent_run < polls_needed:
        if clock.monotonic() - settle_t >= deadline:
            deadline_hit = True
            break
        try:
            xml = fetch()
        except DEVICE_ERRORS:
            if sid is None:
                raise
            # AC-AS5.1(b): the gesture was made and cannot be confirmed. It is not repeated and gets no result.
            lost_after_gesture = not _still_reachable(run_dir, transport, sid)
            unique_polls = absent_run = 0
            break
        if not isinstance(xml, str):
            break
        polls_completed += 1
        if not source_carries_visible(xml):
            absent_run = 0
        elif kind == "scroll":
            # AC-OA5.6: a scroll moves its own row and can rename it, so it settles when the screen stands still.
            now_rows = _identity_sha(candidate_table(xml)["candidates"])
            unique_polls = unique_polls + 1 if now_rows == last_rows else 1
            last_rows = now_rows
            match_count = pre_tap_count
        else:
            there = target.named(xml)
            hit = target.settled_on(there)
            if hit is not None:
                unique_polls += 1
                absent_run = 0
                match_count = hit["match_counts"][authored_rung]
            elif not there:
                absent_run += 1
            else:
                absent_run = 0
        if (
            clock.monotonic() - settle_t >= deadline
            and unique_polls < polls_needed
            and absent_run < polls_needed
        ):
            deadline_hit = True
            break
    if unique_polls >= polls_needed:
        settle_outcome = "present"
        committed = True
    elif absent_run >= polls_needed:
        settle_outcome = "departed"
        committed = True
        match_count = pre_tap_count
    else:
        settle_outcome = None
        committed = False
        match_count = None
    if committed and finished_query is not None and _row_for_query(candidate_table(xml), finished_query) is None:
        # L26: the name was given before the gesture. Told now, the agent can read the right one off the next observe.
        print(json.dumps({
            "notice": "finished_query_absent",
            "sentence": "No row has the finished_query as its whole text or id on the screen after this gesture. "
                        "If the next observe has none either, give the step's finished_query in the plan as the exact "
                        "text or id of a row that is there and was not there before.",
        }))
    code = finish(
        committed,
        3 if lost_after_gesture else 0,
        match_count=match_count,
        polls_completed=polls_completed,
        settle_wait_s=clock.monotonic() - settle_t,
        deadline_hit=False if committed else deadline_hit,
        settle_outcome=settle_outcome,
    )
    return _device_lost(run_dir) if lost_after_gesture else code


def wda_derived_path(run_dir) -> Path:
    """Subjects-workspace WDA derived data for a run folder under runs/<id>."""
    return Path(run_dir).resolve().parents[1] / "toolchains" / "appium" / "wda-derived"


def author_boot_script(caps: dict) -> str:
    """Boot script for an authoring session. It leaves the session open.

    This is not intake_form._boot_ios_session: that probe records the id and quits.
    """
    return (
        "import json\n"
        "from appium import webdriver\n"
        "from appium.options.ios import XCUITestOptions\n"
        "opts = XCUITestOptions()\n"
        f"opts.platform_name = {caps['platform_name']!r}\n"
        f"opts.automation_name = {caps['automation_name']!r}\n"
        f"opts.device_name = {caps['device_name']!r}\n"
        f"opts.platform_version = {caps['platform_version']!r}\n"
        f"if {caps['udid']!r}:\n"
        f"    opts.udid = {caps['udid']!r}\n"
        f"opts.app = {caps['app']!r}\n"
        f"opts.derived_data_path = {caps['derived_data_path']!r}\n"
        f"opts.use_prebuilt_wda = {caps['use_prebuilt_wda']!r}\n"
        f"opts.use_new_wda = {caps['use_new_wda']!r}\n"
        f"opts.no_reset = {caps['no_reset']!r}\n"
        f"opts.set_capability('appium:wdaBindingIP', {caps['wda_binding_ip']!r})\n"
        f"drv = webdriver.Remote({caps['appium_url']!r}, options=opts)\n"
        "sid = drv.session_id\n"
        "print(json.dumps({\"session_id\": sid}))\n"
    )


def _env_value(run_dir: Path, key: str) -> str:
    """Read one key from credentials.env_path. A missing key is KeyError, not a blank."""
    intake = json.loads((Path(run_dir) / "intake.json").read_text(encoding="utf-8"))
    env_path = Path(intake["credentials"]["env_path"])
    prefix = key + "="
    for line in env_path.read_text(encoding="utf-8").splitlines():
        if line.startswith(prefix):
            return line[len(prefix):]
    raise KeyError(key)


# A credentials value this long or longer is also refused inside a longer literal text.
_ENV_VALUE_SUBSTRING_MIN = 6


def _env_values(run_dir: Path) -> list[str]:
    """The values in credentials.env_path. They are read in this process and never printed. No env file, or
    an unreadable one, means there is nothing to compare against."""
    try:
        intake = json.loads((Path(run_dir) / "intake.json").read_text(encoding="utf-8"))
        env_path = Path(intake["credentials"]["env_path"])
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError, KeyError, TypeError):
        return []
    values = [line.split("=", 1)[1] for line in lines if not line.startswith("#") and "=" in line]
    return [value for value in values if value != ""]


def _matches_env_value(run_dir: Path, text: str) -> bool:
    """True when literal text is, or contains, a value from credentials.env_path."""
    stripped = text.strip()
    return any(stripped == value or (len(value) >= _ENV_VALUE_SUBSTRING_MIN and value in text) for value in _env_values(run_dir))


def _holds_env_value(run_dir: Path, text: str) -> bool:
    """AC-AS9.4: the locator memory's own test. The store outlives the run and its word is case-folded, so a
    value of any length counts, in any case and spacing. It may skip a line that only looks like a match."""
    folded = _folded(text)
    return any(_folded(value) != "" and _folded(value) in folded for value in _env_values(run_dir))


def prepare_session(run_dir, transport):
    """Return (exit_code, session_id, status).

    Exit 1 when intake is missing or not ready, the platform is android, or the
    new session cannot be recorded (that session is quit first). Exit 0 reuses
    a live author-session.json or boots one session from xcuitest_session_capabilities.
    """
    run_dir = Path(run_dir)
    intake_path = run_dir / "intake.json"
    if not intake_path.is_file():
        return (1, None, "intake_missing")
    intake = json.loads(intake_path.read_text(encoding="utf-8"))
    provision = intake.get("provision") if isinstance(intake.get("provision"), dict) else {}
    if provision.get("status") != "ready":
        return (1, None, "intake_not_ready")
    target = intake.get("target") if isinstance(intake.get("target"), dict) else {}
    if target.get("platform") == "android":
        print(json.dumps({"status": "deferred_android"}))
        return (1, None, "deferred_android")
    session_path = run_dir / "author-session.json"
    if session_path.is_file():
        current = json.loads(session_path.read_text(encoding="utf-8"))
        sid = current.get("session_id")
        if isinstance(sid, str) and current.get("appium_url") == target.get("appium_url") and transport.answers(sid):
            return (0, sid, None)
    caps = xcuitest_session_capabilities(target, wda_derived_path(run_dir))
    script = author_boot_script(caps)
    sid = transport.boot(caps, script)
    try:
        session_path.write_text(
            json.dumps({"session_id": sid, "appium_url": target["appium_url"]}) + "\n",
            encoding="utf-8",
        )
    except OSError:
        transport.quit(sid)
        return (1, None, "session_not_recorded")
    return (0, sid, None)


RUNG_COUNT_KEYS = ("id", "text", "structural", "offset+under-tap", "vision_crop")


def _step_ids(rows: list[dict]) -> set[int]:
    """Steps' acts only. A failed trial, a probe and a return tap are detours (AC-AS8.8)."""
    from author_walk import step_acts

    return {id(row) for row in step_acts(rows)}


def _row_for_query(observe: dict | None, query) -> dict | None:
    if not isinstance(query, str) or query == "" or not observe:
        return None
    for row in observe.get("candidates") or []:
        if query in (row.get("candidate_id"), row.get("node_id"), row.get("text")):
            return row
    return None


def _observes_after_act(rows: list, position: int) -> list[dict]:
    """Observe rows after the committed act at `position` and before the next committed act.

    The last of them is the step's after-tap observe (AC-OA6.1 as amended 2026-12-08, CQ-AA16).
    """
    found = []
    for row in rows[position + 1:]:
        if row.get("phase") == "act" and row.get("committed") is True:
            break
        if row.get("phase") == "observe":
            found.append(row)
    return found


def _completion_pair_holds(own: dict | None, later: list[dict], finished_query, in_progress_query) -> bool:
    """AC-OA6.1: the finished query is a unique row on the after-tap observe and not on the step's own;
    the in-progress query is a row on the step's own observe or one before the after-tap observe, and not on it.
    AC-IB1.2: the in-progress half is checked only when the step declares one."""
    if not later:
        return False
    after = later[-1]
    finished = _row_for_query(after, finished_query)
    if finished is None or finished.get("strongest_unique") is None:
        return False
    if _row_for_query(own, finished_query) is not None:
        return False
    if in_progress_query is None or in_progress_query == "":
        return True
    if all(_row_for_query(observe, in_progress_query) is None for observe in [own, *later[:-1]]):
        return False
    return _row_for_query(after, in_progress_query) is None


def _secret_text(value) -> bool:
    if isinstance(value, str):
        return _looks_secret(value)
    if isinstance(value, dict):
        return any(_secret_text(item) for item in value.values())
    if isinstance(value, list):
        return any(_secret_text(item) for item in value)
    return False


def _load_meta(path: Path) -> tuple[dict | None, bool]:
    """Return (object, unreadable). A missing file is ({}, False)."""
    if not path.is_file():
        return {}, False
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, True
    if not isinstance(loaded, dict):
        return None, True
    return loaded, False


def _accepted_ir(run_dir: Path, rows: list[dict], meta: dict) -> dict | None:
    """The IR when the stamp hashes, the lint, and the committed-act count agree."""
    ir_path = run_dir / "author-ir.json"
    if not ir_path.is_file():
        return None
    try:
        ir = json.loads(ir_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(ir, dict) or not isinstance(ir.get("steps"), list) or not ir["steps"]:
        return None
    committed = [row for row in rows if id(row) in _step_ids(rows)]
    if not committed or len(committed) != len(ir["steps"]):
        return None
    if meta.get("script_stamped_by") != "author_stamp":
        return None
    name = meta.get("script_path")
    if not isinstance(name, str) or name != Path(name).name or not name.endswith(".py") or name == "replay_runtime.py":
        return None
    script_path = run_dir / name
    if not script_path.is_file():
        return None
    if lint_text(script_path.read_bytes(), ir_path.read_bytes(), meta) is not None:
        return None
    return ir


def _refused(reason: str, **detail) -> int:
    print(json.dumps({"result": "refused", "reason": reason, **detail}))
    return 2


def _arrival_reasons(run_dir: Path, rows: list[dict], ir: dict) -> list[str | None]:
    """AC-IB1.1, AC-IB1.2: the stamp's arrival checks, again on the committed acts, one result per step.

    The IR holds one step per committed act, in order (``_accepted_ir``), so the k-th committed act
    reads the k-th IR step's anchor.
    """
    committed = 0
    reasons: list[str | None] = []
    for position, row in enumerate(rows):
        if id(row) not in _step_ids(rows):
            continue
        step = ir["steps"][committed]
        committed += 1
        query = step.get("arrival_query") if isinstance(step, dict) else None
        if query is None or query == "":
            reasons.append("arrival_missing" if row.get("settle_outcome") == "departed" else None)
            continue
        later = _observes_after_act(rows, position)
        if not later:
            reasons.append("arrival_query")
            continue
        after_xml, reason = _page_xml(run_dir, later[-1])
        if reason:
            reasons.append(reason)
            continue
        own = _act_observe(rows, position) or {}
        reasons.append(arrival_reason(own.get("candidates") or [], after_xml, query))
    return reasons


def _arrival_refusal(run_dir: Path, rows: list[dict], ir: dict) -> str | None:
    return next((reason for reason in _arrival_reasons(run_dir, rows, ir) if reason), None)


# AC-IB3.5: A and B bind; C stops the run; D is free text and binds nothing.
BINDING_CHOICES = ("A", "B")


def _answered_asks(rows: list[dict]) -> list[tuple[dict, dict]]:
    """Each ask with its first answer, in the order the asks were opened."""
    asks: dict = {}
    answers: dict = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("ask_id"), str):
            continue
        if row.get("phase") == "ask":
            asks.setdefault(row["ask_id"], row)
        elif row.get("phase") == "ask_answer":
            answers.setdefault(row["ask_id"], row)
    return [(ask, answers[ask_id]) for ask_id, ask in asks.items() if ask_id in answers]


def _step_spans(rows: list[dict]) -> list[dict]:
    """Per plan step, in order: its act, its own observe, its after-tap observes, every observe up to the
    next step's act, and the probe acts in between."""
    spans = []
    for position, row in enumerate(rows):
        if id(row) not in _step_ids(rows):
            continue
        observes, probes = [], []
        kept = _step_ids(rows)
        for later in rows[position + 1:]:
            if id(later) in kept:
                break
            if later.get("phase") == "act" and (later.get("probe") is True or later.get("helper") == "probe"):
                probes.append(later)
            elif later.get("phase") == "observe":
                observes.append(later)
        spans.append({"act": row, "own": _act_observe(rows, position),
                      "after": _observes_after_act(rows, position), "observes": observes, "probes": probes})
    return spans


def _alerts_on(run_dir: Path, observe: dict | None) -> list[dict]:
    if observe is None:
        return []
    xml, reason = _page_xml(run_dir, observe)
    if reason:
        return []
    try:
        return alert_nodes(xml)
    except Exception:  # noqa: BLE001 - an unparseable page shows no alert here; _page_xml's readers refuse it elsewhere
        return []


def _alert_key(alert: dict) -> tuple:
    return (alert["type"], _folded(alert.get("name") or ""), _folded(alert.get("label") or ""))


def _ref_key(ref):
    """A prose step as the word table stores it: an int, or ``E``."""
    if ref == "E":
        return "E"
    if isinstance(ref, int):
        return ref
    if isinstance(ref, str) and ref.isdigit():
        return int(ref)
    return ref


def _route_words(run_dir: Path) -> dict:
    """The start record's word table, keyed by prose step. A missing prose file is an empty table."""
    intake = _load_meta(run_dir / "intake.json")[0] or {}
    source = intake.get("test_source") if isinstance(intake.get("test_source"), dict) else {}
    path = source.get("path") if isinstance(source, dict) else None
    if not isinstance(path, str) or path == "":
        return {}
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    table = {}
    for row in word_table(text):
        key = _ref_key(row.get("prose_ref"))
        words = {}
        for target in row.get("targets") or []:
            if isinstance(target, dict) and isinstance(target.get("word"), str):
                words[_folded(target["word"])] = target
        table[key] = {"text": row.get("text") or "", "words": words, "targets": row.get("targets") or []}
    return table


def _walk_locks(run_dir: Path, rows: list[dict]) -> list[dict]:
    """The locks that stand: author_walk.standing_locks over the fold of the lines.

    The route (C2), the review and, in author_stamp, the IR all ask this one list which locks stand, so a
    withdrawn lock stands nowhere and a later lock of the same word stands everywhere (AC-AS8.2)."""
    from author_walk import fold, standing_locks

    table, _target_at, _prose_text = _walk_table(run_dir)
    _declared_expects(table, rows)
    lines = _with_row_ids(run_dir, rows, _start_table(run_dir), {})
    return standing_locks(fold(lines, table, {}), lines)


def _person_locks(run_dir: Path, rows: list[dict]) -> list[tuple]:
    """The standing locks, plus a signed-form A or B answer that names a phrase (AC-IB3.2 as amended).

    A decision-form pick is a standing lock with source person. The signed form's binding is not a walk
    lock: no line withdraws it, and it is read here as it was."""
    found = [
        (_ref_key(lock["prose_ref"]), _folded(lock["word"]), lock["source"])
        for lock in _walk_locks(run_dir, rows)
        if isinstance(lock["word"], str) and lock["word"] != ""
    ]
    for ask, answer in _answered_asks(rows):
        if answer.get("choice") in BINDING_CHOICES and isinstance(ask.get("phrase"), str) and ask.get("phrase") != "":
            found.append((_ref_key(ask.get("prose_step")), _folded(ask["phrase"]), "person"))
    return found


def _typed_pairs(rows: list[dict], table: dict) -> set[tuple]:
    """(prose step, folded word) for each typed_word position a step's act recorded."""
    at = {}
    for key, info in table.items():
        for target in info.get("targets") or []:
            if isinstance(target, dict) and isinstance(target.get("position"), int):
                at[target["position"]] = (key, _folded(target.get("word") or ""))
    found = set()
    kept = _step_ids(rows)
    for row in rows:
        if row.get("phase") == "act" and id(row) in kept and isinstance(row.get("typed_word"), int):
            pair = at.get(row["typed_word"])
            if pair is not None and pair[0] == _ref_key(row.get("prose_ref")):
                found.add(pair)
    return found


def _row_count(run_dir: Path, observe: dict | None, phrase: str):
    if observe is None:
        return None
    xml, reason = _page_xml(run_dir, observe)
    if reason or not isinstance(xml, str):
        return None
    return len(rows_matching(phrase, page_rows(xml)))


def _c2_observe(span: dict, item: dict, target: dict | None, ref):
    """Arrival words and ``E`` are read on the arrival observe. ``on`` governs a listed phrase only."""
    after = span["after"][-1] if span.get("after") else None
    if target is None:
        return span.get("own") if item.get("on") == "own" else after
    if ref == "E" or target.get("role") == "arrival":
        return after
    return span.get("own")


def _target_covered(run_dir, steps, spans, span, item, key, phrase, folded, target, locks, typed) -> bool:
    """One visible row, a lock, a don't-tap word, or a typed word. A listed or conflicting word is narrower."""
    person = any(ref == key and word == folded and source == "person" for ref, word, source in locks)
    if target is None:
        return person or _row_count(run_dir, _c2_observe(span, item, None, key), phrase) == 1
    if target.get("conflicting"):
        return person
    if target.get("dont_tap") or (key, folded) in typed:
        return True
    if any(ref == key and word == folded for ref, word, _source in locks):
        return True
    return _pooled_one_row(run_dir, steps, spans, key, phrase, folded, target)


def _pooled_one_row(run_dir, steps, spans, key, phrase, folded, target) -> bool:
    """A named target one plan step shows once is covered for every plan step that names it, unless conflicting."""
    if target is not None and target.get("conflicting"):
        return False
    for step, span in zip(steps, spans):
        refs = step.get("prose_ref") if isinstance(step.get("prose_ref"), list) else []
        if key not in {_ref_key(ref) for ref in refs}:
            continue
        item = next((entry for entry in step.get("prose_targets") or []
                     if isinstance(entry, dict) and _folded(entry.get("phrase") or "") == folded), {})
        if _row_count(run_dir, _c2_observe(span, item, target, key), phrase) == 1:
            return True
    return False


def _avoided_tap(run_dir, span, refs, words) -> list[str]:
    """The don't-tap words whose avoided row this step's act tapped. Nothing clears the condition."""
    act = span.get("act") or {}
    chosen = act.get("candidate_id")
    xml, reason = _page_xml(run_dir, span.get("own"))
    if reason or not isinstance(xml, str) or not isinstance(chosen, str):
        return []
    hits = []
    for ref in refs:
        info = words.get(_ref_key(ref)) or {}
        for target in info.get("targets") or []:
            if not isinstance(target, dict) or not target.get("dont_tap"):
                continue
            view = word_view({"targets": [target]}, xml)
            avoided = view[0].get("avoided") if view else []
            if chosen in (avoided or []):
                hits.append(f"{target.get('word')!r} row {chosen}")
    return hits


def _detour_observes(rows: list[dict], step_index) -> list[dict]:
    """Observes inside a detour whose first act carries this step index, up to the step's act."""
    kept = _step_ids(rows)
    found = []
    for index, row in enumerate(rows):
        if row.get("phase") != "act" or row.get("committed") is not True or id(row) in kept:
            continue
        if row.get("step_index") != step_index or row.get("helper") == "return":
            continue
        if row.get("probe") is not True and not any(
            later.get("act_line") == index + 1 and "failed" in (later.get("trial_result"), later.get("act_result"))
            for later in rows[index + 1:]
        ):
            continue
        end = len(rows)
        for later in range(index + 1, len(rows)):
            if rows[later].get("return_check") == "passed" or id(rows[later]) in kept:
                end = later
                break
        found.extend(item for item in rows[index + 1:end] if item.get("phase") == "observe")
    return found


def _prose_rank(ref) -> float:
    return float("inf") if str(ref) == "E" else float(int(ref)) if str(ref).isdigit() else float("nan")


def _deviations(prose: dict, ir: dict, answered: list[tuple[dict, dict]]) -> dict:
    """AC-IB5.3: prose steps no prose_ref or setup_covers names, and plan steps whose prose_ref goes back,
    that no answered A or B ask covers."""
    if not any(key != "E" for key in prose):
        return {"skipped": [], "backwards": [], "asked": []}
    binding = [ask for ask, answer in answered if answer.get("choice") in BINDING_CHOICES]
    covered_prose = {str(ask.get("prose_step")) for ask in binding}
    covered_steps = {ask.get("step_index") for ask in binding}
    covers = ir.get("setup_covers")
    named = {str(ref) for ref in covers} if isinstance(covers, list) else set()
    backwards = []
    asked: list[str] = []
    reached = float("-inf")
    for step in ir["steps"]:
        refs = step.get("prose_ref") if isinstance(step, dict) and isinstance(step.get("prose_ref"), list) else []
        refs = [str(ref) for ref in refs]
        named.update(refs)
        ranks = [_prose_rank(ref) for ref in refs]
        if not ranks:
            continue
        if min(ranks) < reached:
            if step.get("step_index") not in covered_steps and not set(refs) & covered_prose:
                backwards.append(step.get("step_index"))
            else:
                asked.append(f"plan step {step.get('step_index')} goes back to prose {min(refs, key=_prose_rank)}")
        reached = max(reached, *ranks)
    skipped = [key for key in prose if key not in named and key not in covered_prose]
    asked += [f"prose step {key} skipped" for key in prose if key not in named and key in covered_prose]
    return {"skipped": skipped, "backwards": backwards, "asked": asked}


def route_steps(run_dir, rows: list[dict], ir: dict, *, ledger=None) -> dict:
    """AC-IB2.1: C1, C2 and C3 for each authored step, computed from the IR, the jsonl and the observes.

    C1 is the arrival rule. C2: each named target matches exactly one visible row on the observe it names,
    or a confirmed binding covers it (this step's, or one reused from a sealed run of the same build).
    C3: no probe act in the step's span, and every visible alert or sheet in it is one the plan names, by a
    target phrase or by a step acting inside it; a helper step acting on a state-changing alert needs an ask.
    An answered A or B ask with the step's index resolves C3. Nothing resolves C1 (AC-IB1.2). Code decides;
    no plan field marks a step certain (AC-IB2.3).
    """
    run_dir = Path(run_dir)
    steps = ir["steps"]
    spans = _step_spans(rows)
    answered = _answered_asks(rows)
    resolving = {}
    for ask, answer in answered:
        if answer.get("choice") in BINDING_CHOICES:
            resolving.setdefault(ask.get("step_index"), []).append(ask["ask_id"])
    bound_ids = set(ask["ask_id"] for ask, answer in answered if answer.get("choice") in BINDING_CHOICES)
    prose = _prose_of(run_dir)
    numbered = prose is not None and any(key != "E" for key in prose)
    words = _route_words(run_dir)
    locks = _person_locks(run_dir, rows)
    typed = _typed_pairs(rows, words)
    phrases = {
        _folded(item.get("phrase"))
        for step in steps if isinstance(step, dict)
        for item in step.get("prose_targets") or [] if isinstance(item, dict) and isinstance(item.get("phrase"), str)
    }
    acted: set = set()
    state_changing: set = set()
    kept = _step_ids(rows)
    for step, span in zip(steps, spans):
        for alert in _alerts_on(run_dir, span["own"]):
            if span["act"].get("candidate_id") in alert["candidate_ids"]:
                acted.add(_alert_key(alert))
                if step.get("prose_ref") == [] and alert["buttons"] > 1:
                    state_changing.add(step.get("step_index"))
    for row in rows:
        if row.get("phase") != "act" or row.get("committed") is not True or id(row) in kept:
            continue
        if row.get("helper") not in ("dismiss", "unplanned_screen", "wait"):
            continue
        for step, span in zip(steps, spans):
            for observe in [span.get("own"), *span.get("observes", []), *_detour_observes(rows, step.get("step_index"))]:
                for alert in _alerts_on(run_dir, observe):
                    if row.get("candidate_id") in (alert.get("candidate_ids") or []) and (alert.get("buttons") or 0) <= 1:
                        acted.add(_alert_key(alert))
    arrivals = _arrival_reasons(run_dir, rows, ir)
    routed = []
    uncertain = []
    open_words: list[dict] = []
    for step, span, arrival in zip(steps, spans, arrivals):
        index = step.get("step_index")
        c2: list[str] = []
        reused: list[dict] = []
        declared = {_folded(item.get("phrase")) for item in step.get("prose_targets") or []
                    if isinstance(item, dict) and isinstance(item.get("phrase"), str)}
        refs = step.get("prose_ref") if isinstance(step.get("prose_ref"), list) else []
        for ref in refs:
            key = _ref_key(ref)
            text = (words.get(key) or {}).get("text") or (prose or {}).get(str(ref), "")
            for phrase in named_targets(text):
                if _folded(phrase) not in declared:
                    c2.append(f"{phrase!r} is not in prose_targets")
        for item in step.get("prose_targets") or []:
            phrase = item.get("phrase") if isinstance(item, dict) else None
            if not isinstance(phrase, str) or phrase == "":
                continue
            folded = _folded(phrase)
            for ref in refs:
                key = _ref_key(ref)
                info = words.get(key) or {}
                text = info.get("text") or (prose or {}).get(str(ref), "")
                if folded not in _folded(text):
                    continue
                target = (info.get("words") or {}).get(folded)
                if _target_covered(run_dir, steps, spans, span, item, key, phrase, folded, target, locks, typed):
                    continue
                if target is not None:
                    # AC-AS8.12 (ADR 0025): a named target nothing covers is a deviation for the review, not C2.
                    open_words.append({"step_index": index, "prose_ref": key, "word": phrase,
                                       "own": isinstance(target, dict) and target.get("role") == "own"})
                    continue
                seen = _row_count(run_dir, _c2_observe(span, item, target, key), phrase)
                where = "no readable observe" if seen is None else f"{seen} rows"
                c2.append(f"{phrase!r} matches {where} for prose {ref}")
        avoided = _avoided_tap(run_dir, span, refs, words)
        c3: list[str] = []
        if index in state_changing:
            c3.append("a helper step acted on a state-changing alert (T2)")
        for observe in [span["own"], *span["observes"], *_detour_observes(rows, index)]:
            for alert in _alerts_on(run_dir, observe):
                key = _alert_key(alert)
                if key in acted or key[1] in phrases or key[2] in phrases:
                    continue
                text = f"unnamed {alert['type']} {alert.get('label') or alert.get('name') or ''!r}"
                if text not in c3:
                    c3.append(text)
        conditions = {"C1": [arrival] if arrival else [], "C2": c2, "C3": c3, "dont_tap": avoided}
        resolved_by = resolving.get(index, [])
        for condition, details in conditions.items():
            # A signed-form A or B answer resolves C3 only. A lock and an answer leave dont_tap set.
            if details and not (condition == "C3" and resolved_by):
                uncertain.append({"step_index": index, "condition": condition, "detail": details})
        routed.append({"step_index": index, **{key: not value for key, value in conditions.items()},
                       "resolved_by": resolved_by if c3 else [], "bindings_reused": reused})
    return {
        "steps": routed,
        "uncertain": uncertain,
        "prose_unnumbered": not numbered,
        "deviations": _deviations(prose or {}, ir, answered),
        "open_words": open_words,
    }


def _folded(text: str) -> str:
    return " ".join(text.casefold().split())


def _terminal_anchor_rows(run_dir: Path, rows: list[dict], ir: dict, confirmed=()) -> list[str]:
    """AC-IB1.7: the terminal step's arrival or finished row whose text neither the prose nor the
    intake's test title names, and that no binding confirms (``confirmed``: rows a person bound).

    A row with no text is listed: it names nothing the prose could confirm.
    """
    step = ir["steps"][-1] if isinstance(ir["steps"][-1], dict) else {}
    queries = [step.get("arrival_query")]
    if step.get("completion_claim") is True:
        queries.append(step.get("finished_query"))
    queries = [query for query in queries if isinstance(query, str) and query != ""]
    if not queries:
        return []
    last = max(index for index, row in enumerate(rows) if id(row) in _step_ids(rows))
    later = _observes_after_act(rows, last)
    after = later[-1] if later else None
    # An unreadable intake or prose names nothing here; seal_manifest then refuses the run, so this
    # list never reaches the meta for such a run.
    try:
        intake = json.loads((run_dir / "intake.json").read_text(encoding="utf-8"))
        source = intake.get("test_source") if isinstance(intake, dict) else None
        source = source if isinstance(source, dict) else {}
        known = [Path(source["path"]).read_text(encoding="utf-8")] if isinstance(source.get("path"), str) else []
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        source, known = {}, []
    if isinstance(source.get("title"), str):
        known.append(source["title"])
    haystack = _folded("\n".join(known))
    unproven = []
    for query in queries:
        if query in confirmed:
            continue
        found = _row_for_query(after, query)
        text = found.get("text") if found else None
        if not isinstance(text, str) or _folded(text) == "" or _folded(text) not in haystack:
            unproven.append(query)
    return unproven


def _prose_changed(run_dir: Path) -> str | None:
    """The prose path when its bytes no longer match the start record, else None."""
    path = run_dir / "author-start.json"
    if not path.is_file():
        return None
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(record, dict):
        return None
    expected = record.get("prose_sha256")
    prose = record.get("prose_path")
    if not isinstance(expected, str) or not isinstance(prose, str) or prose == "":
        return None
    try:
        actual = hashlib.sha256(Path(prose).read_bytes()).hexdigest()
    except OSError:
        return prose
    if actual != expected:
        return prose
    return None


def _c2_observes(rows: list[dict], state: dict) -> dict:
    """The observe C2 reads for each named word (spec §3.1, C2 row): for an own word, the observe its prose
    step's latest step's act was made against (`on: own`); for an arrival word or a word of E, the first
    observe after that act (`on: after`). A word whose step has no step's act names the latest observe."""
    from author_walk import last_n, step_acts

    def path(row) -> str | None:
        return row.get("page_source_path") if isinstance(row, dict) and isinstance(row.get("page_source_path"), str) else None

    latest = None
    for row in rows:
        if row.get("phase") == "observe" and path(row):
            latest = path(row)
    kept = {id(row) for row in step_acts(rows)}
    act_at: dict = {}
    for index, row in enumerate(rows):
        if id(row) in kept and type(row.get("prose_ref")) is int:
            act_at[row["prose_ref"]] = index
    table = state.get("word_table") or {}
    try:
        final = last_n(state)
    except ValueError:
        final = None
    observes = {}
    for key, info in table.items():
        step = final if key == "E" else key
        index = act_at.get(step)
        for word in info.get("own") or []:
            own = _act_observe(rows, index) if index is not None else None
            observes[(key, word)] = path(own) or latest
        for word in info.get("arrival") or []:
            after = None
            if index is not None:
                after = next((row for row in rows[index + 1:] if row.get("phase") == "observe" and path(row)), None)
            observes[(key, word)] = path(after) or latest
    return observes


def _walk_finalize(run_dir: Path, rows: list[dict], clock) -> tuple[int | None, list[dict]]:
    """Table R1's finalize rows, then the walk's deviations (AC-AS8.12, ADR 0025): (exit code of a refusal or
    None, the words nothing covers). A deviation appends no line and refuses nothing; the review decides it."""
    if not (run_dir / "author-start.json").is_file():
        return None, []
    from author_walk import evaluate_finalize

    state = _walk_state(run_dir, rows)
    verdict = evaluate_finalize(state, _c2_observes(rows, state))
    if verdict.get("outcome") == "refused":
        return _refused(verdict.get("cause")), []
    return None, list(verdict.get("deviations") or [])


def _element_of(act: dict | None, observe: dict | None) -> dict:
    """The element a step's act tapped, as a deviation shows it: its line's candidate, screen text, id and rung."""
    if not act:
        return {"kind": "missing"}
    row = _candidate_by_id(observe, act.get("candidate_id")) or {}
    return {"kind": "element", "candidate_id": act.get("candidate_id"), "text": row.get("text"),
            "id": row.get("node_id"), "rung": act.get("authored_rung")}


def _word_deviations(rows: list[dict], walked: list[dict], route: dict, steps: list) -> list[dict]:
    """AC-AS8.12: one deviation per prose step and word that nothing covers, from the walk or the route's C2.
    The walk names the last kept act of the prose step; the route names its plan step's act."""
    found: dict = {}
    for item in walked:
        record = {"prose_ref": item.get("prose_ref"), "word": item.get("word"), "observe_path": item.get("observe_path")}
        line = item.get("act_line") if item.get("kind") == "element" else None
        if type(line) is int and 1 <= line <= len(rows):
            record.update(_element_of(rows[line - 1], _act_observe(rows, line - 1)))
            record["act_line"] = line
        else:
            record["kind"] = "missing"
        found[(_ref_key(record["prose_ref"]), _folded(str(record["word"] or "")))] = record
    spans = dict(zip((step.get("step_index") for step in steps if isinstance(step, dict)), _step_spans(rows)))
    for item in route.get("open_words") or []:
        key = (_ref_key(item.get("prose_ref")), _folded(str(item.get("word") or "")))
        if key in found:
            continue
        span = spans.get(item.get("step_index")) or {}
        act = span.get("act")
        if not act or _ref_key(act.get("prose_ref")) != key[0] or item.get("own") is not True:
            act = None  # as in the walk: an own word of the prose step the act names; an expected word never
        record = {"prose_ref": item.get("prose_ref"), "word": item.get("word"), "observe_path": None}
        record.update(_element_of(act, span.get("own")))
        found[key] = record
    return list(found.values())


def finalize(run_dir, *, clock=None, agent=None, model=None, ledger=None, start=None, **_ignored) -> int:
    """Write helper-owned author-meta. Caller clocks and hashes are ignored.

    A missing jsonl fails before any duration is written. A script that names
    this module, a bad finished-state claim, or a secret-like descriptor exits 2
    and does not set status to authored. A run whose stamp does not match the
    script and the IR does not become authored. This function does not open a database.

    AC-IB1.1, AC-IB1.2: a departed act needs an arrival anchor that only the after-tap observe shows.
    AC-IB2.1, AC-IB5.3: an uncertain step or an unasked deviation refuses. AC-IB6.1: any R1-R5 item sets
    ``awaiting_review`` and serves the review form (exit ``PAUSED_EXIT``) instead of sealing.
    AC-IB7.3: an authored run is sealed: ``seal-manifest.json`` plus one line on ``ledger``. With no
    ledger, or a broken chain, nothing is sealed and the run is not authored.
    """
    run_dir = Path(run_dir)
    changed = _prose_changed(run_dir)
    if changed:
        _write_failed(run_dir, "prose_changed")
        return _refused("prose_changed", prose_path=changed)
    meta_path = run_dir / "author-meta.json"
    existing, unreadable = _load_meta(meta_path)
    if unreadable:
        return _refused("meta_unreadable")
    if existing.get("status") == "awaiting_review":
        return _refused("awaiting_review", url=existing.get("review_url"))
    if existing.get("carried_from") not in (None, ""):
        return _refused("carried_run")
    jsonl_path = run_dir / "author-steps.jsonl"
    if not jsonl_path.is_file():
        return _refused("steps_missing")
    raw = jsonl_path.read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    counts = {key: 0 for key in RUNG_COUNT_KEYS}
    for row in rows:
        if id(row) in _step_ids(rows):
            rung = row.get("authored_rung")
            if rung not in counts:
                return _refused("rung_unknown", step_index=row.get("step_index"))
            counts[rung] += 1
    for script in sorted(run_dir.glob("*.py")):
        if script.name == "replay_runtime.py":
            continue
        if "author_observe_act" in script.read_text(encoding="utf-8"):
            return _refused("script_names_helper", script=script.name)
    server_check = None
    for position, row in enumerate(rows):
        if id(row) not in _step_ids(rows):
            continue
        observe = _act_observe(rows, position)
        if row.get("completion_claim") is True:
            later = _observes_after_act(rows, position)
            if not _completion_pair_holds(observe, later, row.get("finished_query"), row.get("in_progress_query")):
                return _refused("completion_pair", step_index=row.get("step_index"))
            if row.get("write_claim") is True and "server_check" not in row:
                return _refused("server_check_missing", step_index=row.get("step_index"))
            if "server_check" in row and _secret_text(row.get("server_check")):
                return _refused("server_check_secret", step_index=row.get("step_index"))
        if "expected_count" in row and row.get("expected_count") is not None:
            if _row_for_query(observe, row.get("end_state_block_query")) is None:
                return _refused("block_query_missing", step_index=row.get("step_index"))
        if "server_check" in row:
            server_check = row.get("server_check")
    earliest_text = None
    earliest = None
    total = 0.0
    for row in rows:
        if row.get("phase") not in ("observe", "act"):
            continue
        stamp = parse_helper_stamp(row.get("started_at"))
        if stamp is None:
            return _refused("started_at_unreadable")
        if earliest is None or stamp < earliest:
            earliest = stamp
            earliest_text = row["started_at"]
        duration = row.get("duration_s")
        if isinstance(duration, bool) or not isinstance(duration, (int, float)):
            return _refused("duration_unreadable")
        total += float(duration)
    if earliest_text is None:
        return _refused("no_steps")
    ir = _accepted_ir(run_dir, rows, existing)
    if ir is None:
        # No stamped plan matches the committed steps: stamp never ran, it refused, or an act followed it.
        return _refused("not_stamped", next="stamp",
                        detail="no stamped plan matches the committed steps: run stamp, and follow its refusal if it refuses")
    reason = _arrival_refusal(run_dir, rows, ir)
    if reason:
        return _refused(reason)
    if ledger is None or str(ledger) == "":
        return _refused("ledger_missing")
    walked, walk_open = _walk_finalize(run_dir, rows, clock)
    if walked is not None:
        return walked
    route = route_steps(run_dir, rows, ir, ledger=ledger)
    route["word_deviations"] = _word_deviations(rows, walk_open, route, ir["steps"])
    if route["uncertain"]:
        failing = [{"step_index": item["step_index"], "condition": item["condition"], "detail": item["detail"]}
                   for item in route["uncertain"]]
        return _refused("uncertain_step", failing=failing)
    if route["deviations"]["skipped"] or route["deviations"]["backwards"]:
        return _refused("unasked_deviation", **route["deviations"])
    terminal = ir["steps"][-1] if isinstance(ir["steps"][-1], dict) else {}
    binding = terminal.get("binding") if isinstance(terminal.get("binding"), dict) else {}
    confirmed = set()
    for lock in _walk_locks(run_dir, rows):
        # A person's standing lock: a pick, acted on or not. A withdrawn one confirms nothing (AC-IB1.7).
        if lock["source"] != "person":
            continue
        identity = lock["row_identity"]
        if isinstance(identity, str):
            confirmed.add(identity)
        elif isinstance(identity, list):
            confirmed.update(item for item in identity if isinstance(item, str))
    for ask, answer in _answered_asks(rows):
        if answer.get("choice") in BINDING_CHOICES:
            confirmed.update(item for item in ask.get("rows") or [] if isinstance(item, str))
    unproven = _terminal_anchor_rows(run_dir, rows, ir, confirmed)
    items = _review_items(run_dir, rows, ir, route, unproven)
    clock = clock or _SystemClock()
    finished_at = _stamp(clock.now())
    bundle = Path(__file__).resolve().parent / "replay_runtime.py"
    blob = bundle.read_bytes()
    (run_dir / "replay_runtime.py").write_bytes(blob)
    common = {
        "started_at": earliest_text,
        "finished_at": finished_at,
        "route": {"steps": route["steps"], "prose_unnumbered": route["prose_unnumbered"]},
        "paused_s": sum((end - start).total_seconds()
                        for start, end in _pause_intervals(rows, parse_helper_stamp(finished_at))),
        "terminal_anchor_unproven": bool(unproven),
        "deviations": route["word_deviations"],
        "passed_with_deviations": bool(route["word_deviations"]),
        "terminal_anchor_unproven_rows": unproven,
        "duration_s": total,
        "runtime_sha256": hashlib.sha256(blob).hexdigest(),
        "rung_counts": counts,
        "stamped_by": "author_observe_act",
        "steps_authored": len(ir["steps"]),
        "agent": agent if agent is not None else None,
        "model": model if model is not None else None,
        "confidence_min": CONFIDENCE_MIN,
    }
    if items:
        from author_forms import form_paths, form_token, set_aside

        paths = form_paths(run_dir, "review")
        set_aside(paths)
        paths["request"].write_text(json.dumps(_review_request(run_dir, rows, ir, items)) + "\n", encoding="utf-8")
        token = form_token(paths["token"])
        _append_jsonl(jsonl_path, {"phase": "review_request", "items": [item["id"] for item in items],
                                   "requested_at": finished_at,
                                   "token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest()})
        url, form_reason = _open_review(run_dir, start)
        meta = existing
        meta.update(common)
        meta.update(status="awaiting_review", review_items=items, review_url=url,
                    steps_sha256=hashlib.sha256(jsonl_path.read_bytes()).hexdigest())
        if server_check is not None:
            meta["server_check"] = server_check
        meta_path.write_text(json.dumps(meta) + "\n", encoding="utf-8")
        print(json.dumps({"result": "awaiting_review", "url": url, "form": form_reason, "items": items}))
        return PAUSED_EXIT
    sealed, reason = seal_manifest(run_dir, "none", sealed_at=finished_at)
    if reason:
        return _refused(reason)
    line, reason = ledger_append(Path(ledger), sealed)
    if reason:
        (run_dir / SEAL_MANIFEST).unlink(missing_ok=True)
        return _refused(reason)
    meta = existing
    meta.update(common)
    meta.update(
        {
            "status": "authored",
            "seal": {"manifest_sha256": line["manifest_sha256"], "sealed_at": line["sealed_at"],
                     "ledger_prev_sha256": line["prev_sha256"], "review": "none"},
            "steps_sha256": hashlib.sha256(raw).hexdigest(),
        }
    )
    if server_check is not None:
        meta["server_check"] = server_check
    meta_path.write_text(json.dumps(meta) + "\n", encoding="utf-8")
    # AC-AS9.3: the run is sealed, so its kept locks are remembered. A lock raises R3, so a run that seals
    # with no review holds none today; the write is here so that a lock that needs no review is not lost.
    _remember_run(run_dir, "kept", line["manifest_sha256"])
    return 0


# AC-IB3.5: T1 named target, T2 alert or sheet, T3 skip or reorder, T4 the agent's own doubt, T5 other.
ASK_TRIGGERS = ("T1", "T2", "T3", "T4", "T5")
# AC-IB4.7: one ask-wait call returns within its slice, so a host tool-call timeout never fails the run.
ASK_SLICE_MAX_S = 60.0
ASK_POLL_S = 0.5


def _recorded_observes(rows: list[dict]) -> set[str]:
    return {row["page_source_path"] for row in rows
            if row.get("phase") == "observe" and isinstance(row.get("page_source_path"), str)}


def _ask_shape_reason(run_dir: Path, rows: list[dict], proposal) -> str | None:
    """AC-IB3.1: a proposal sentence, a reason, a trigger, a prose step the file has, and rows that are all on
    the observe it cites, an observe this run recorded. Returns the field that fails, or None."""
    if not isinstance(proposal, dict):
        return "proposal"
    for key in ("proposal", "reason"):
        if not isinstance(proposal.get(key), str) or proposal[key].strip() == "":
            return key
    if proposal.get("trigger") not in ASK_TRIGGERS:
        return "trigger"
    if proposal.get("phrase") is not None and not isinstance(proposal.get("phrase"), str):
        return "phrase"
    prose = _prose_of(run_dir)
    if prose and any(key != "E" for key in prose) and str(proposal.get("prose_step")) not in prose:
        return "prose_step"
    observe_path = proposal.get("observe_path")
    if observe_path not in _recorded_observes(rows):
        return "observe_path"
    xml, reason = _page_xml(run_dir, {"page_source_path": observe_path})
    if reason:
        return "observe_path"
    named = proposal.get("rows")
    if not isinstance(named, list) or not named:
        return "rows"
    page = page_rows(xml)
    for query in named:
        if not isinstance(query, str) or query == "":
            return "rows"
        if not any(query in (row.get("candidate_id"), row.get("name"), row.get("label"), row.get("value")) for row in page):
            return "rows"
    return None


def _input_sha256(value) -> str:
    """The one normaliser for "this exact input" (arm C permission policy): sha256 of ``canonical_json``."""
    return hashlib.sha256(canonical_json(value)).hexdigest()


def _cause_trigger(cause: str) -> str | None:
    """Table R4: the trigger of a cause. Code writes it; the agent supplies neither (AC-AS6.9)."""
    from author_walk import CAUSES

    return next((row[2] for row in CAUSES if row[0] == cause), None)


def _is_decision_form(value) -> bool:
    return isinstance(value, dict) and "decisions" in value


def _cited_observes(run_dir: Path, rows: list[dict], state: dict, ask: dict) -> dict:
    """The observes a decision-form ask reads, as ask_shape takes them: the one it cites and, for a word a
    probe found conflicting, that probe's judging observe (AC-AS6.2(f)). Keyed by page source path."""
    wanted = {ask.get("observe_path")} | set((state.get("cite_path") or {}).values())
    off = state.get("off_path")
    start = off[0] if isinstance(off, tuple) and off and type(off[0]) is int and 1 <= off[0] <= len(rows) else None
    if start is not None:
        wanted.add(rows[start - 1].get("page_source_path"))
    table = _start_table(run_dir)
    found: dict = {}
    for line, row in enumerate(rows, start=1):
        path = row.get("page_source_path")
        if row.get("phase") != "observe" or not isinstance(path, str) or path not in wanted:
            continue
        xml, reason = _page_xml(run_dir, row)
        if reason or not isinstance(xml, str):
            continue
        found[path] = {"step_index": row.get("step_index"), "rows": _walk_rows(xml, table), "line": line, "xml": xml,
                       "screenshot": row.get("screenshot"), "screenshot_reason": row.get("screenshot_reason")}
    return found


def _decision_refusal(run_dir: Path, rows: list[dict], ask: dict):
    """A decision-form ask's refusal before any form: Table R2 (AC-AS6.14), then ask_shape (AC-AS6.2,
    AC-AS6.3). Returns (exit code, None, None), or (None, the walk's state, the cited observes)."""
    from author_walk import ASK_REFUSALS, ask_refusal, ask_shape

    if "late" in ask:
        # AC-AS10.1(n): code writes late; the input never carries it.
        return _refused("ask_shape", decision=None, field="late"), None, None
    if any(isinstance(item, dict) and isinstance(item.get(key), str) and item[key] != "" and _matches_env_value(run_dir, item[key])
           for item in ask.get("decisions") or [] if isinstance(ask.get("decisions"), list) for key in ("reasoning", "phrase")):
        return _refused("free_text_credential", next="fix_call"), None, None
    state = _walk_state(run_dir, rows)
    timing = ask_refusal(state)
    if timing is not None:
        cause, nxt = timing
        sentence = next(row[1] for row in ASK_REFUSALS if row[0] == cause)
        return _refused(cause, next=nxt, sentence=sentence), None, None
    observes = _cited_observes(run_dir, rows, state, ask)
    shape = ask_shape(state, ask, observes)
    if shape is not None:
        return _refused("ask_shape", decision=shape[0], field=shape[1], detail=shape[2]), None, None
    return None, state, observes


def _decision_parts(state: dict, ask: dict, observes: dict, rows: list[dict]) -> list[dict]:
    """Each decision of a checked ask with what code reads for it: its word, the observe it is read on, and
    whether it is the device's. In the ask's order."""
    from author_walk import _device_decision, _norm, _table_word

    due = state.get("due") or {}
    device_at = _device_decision(state, ask["decisions"]) if due.get("device") else None
    off = state.get("off_path")
    start = rows[off[0] - 1].get("page_source_path") if isinstance(off, tuple) and off and type(off[0]) is int else None
    parts = []
    for position, decision in enumerate(ask["decisions"]):
        n = decision.get("prose_ref")
        if position == device_at:
            parts.append({"decision": decision, "key": "device", "word": off[2][1], "device": True, "detour": off[2],
                          "path": start if start in observes else ask["observe_path"], "own_cite": False})
            continue
        word = _table_word(state, n, decision["phrase"])
        if word is None:
            word = next(key[1] for key in state.get("late") or () if key[0] == n and _norm(key[1]) == _norm(decision["phrase"]))
        key = (n, word)
        cite = (state.get("cite_path") or {}).get(key)
        parts.append({"decision": decision, "key": key, "word": word, "device": False,
                      "path": cite if cite in observes else ask["observe_path"], "own_cite": cite in observes})
    return parts


def _rows_moved(parts: list[dict], observes: dict, live_xml: str) -> bool:
    """AC-AS6.4: do the rows the decisions name differ, in identity or bounds, from the cited observe? The
    device's decision names no rows, and a decision read on a probe's judging observe is not compared."""
    live = {json.dumps([list(_row_identity(row)), row.get("bounds")], sort_keys=True)
            for row in candidate_table(live_xml)["candidates"]}
    for part in parts:
        if part["device"] or part["own_cite"]:
            continue
        cited = {row["candidate_id"]: row for row in candidate_table(observes[part["path"]]["xml"])["candidates"]}
        for name in part["decision"].get("rows") or []:
            row = cited.get(name)
            if row is None or json.dumps([list(_row_identity(row)), row.get("bounds")], sort_keys=True) not in live:
                return True
    return False


def _decision_record(state: dict, ask: dict, observes: dict, rows: list[dict], moved: bool) -> tuple[list[dict], bool, list[dict]]:
    """AC-AS6.9, AC-AS6.5(c): the ask record's decisions, with the cause, trigger and cited observe code
    writes, and whether the ask is late. Also returns each decision's parts, for the form's request."""
    from author_walk import cause_of

    parts = _decision_parts(state, ask, observes, rows)
    named_late = state.get("late") or ()
    recorded = []
    for part in parts:
        late = bool(moved) or part["key"] in named_late
        cause = cause_of(state, part["key"], observes[ask["observe_path"]]["rows"], late)
        part.update(cause=cause, trigger=_cause_trigger(cause), late=late)
        recorded.append(dict(part["decision"], word=part["word"], cause=cause, trigger=part["trigger"],
                             cited_observe_path=part["path"]))
    return recorded, bool(moved) or any(part["key"] in named_late for part in parts), parts


def _rebuild_can_run(run_dir: Path, rows: list[dict]) -> bool:
    """AC-AS6.12: code decides before any reset or gesture whether a rebuild could run."""
    setup, committed, reason = _rebuild_items(run_dir, rows)
    return reason is None and _rebuild_preflight(setup, committed) is None


def _decision_request(run_dir: Path, rows: list[dict], state: dict, ask: dict, observes: dict, parts: list[dict],
                      ask_id: str, late: bool, moved: bool) -> dict:
    """What the decision form renders (AC-AS7): each decision's candidate rows with their trial results, the
    answers the walk offers, the cited screens' screenshots, the code-written steps to reproduce and the
    start record's word table."""
    from author_forms import reproduce_steps
    from author_walk import _on, candidates, form_answers, own_words

    start, _unreadable = _load_meta(run_dir / "author-start.json")
    table = _start_table(run_dir)
    latest = next((row.get("page_source_path") for row in reversed(rows) if row.get("phase") == "observe"), None)
    shown = []
    for part in parts:
        decision, key = part["decision"], part["key"]
        screen = observes[part["path"]]["rows"]
        view = _on(state, screen)
        by_id = {row["id"]: row for row in screen}
        item = {key_: decision.get(key_) for key_ in ("phrase", "prose_ref", "step_index", "reasoning", "pick", "confidence")}
        item.update(device=part["device"], cause=part["cause"], trigger=part["trigger"], cited_observe_path=part["path"],
                    prose_text=(state.get("prose_text") or {}).get(decision.get("prose_ref"), ""),
                    candidates=[], probed=[], avoided=[])
        offered = form_answers(state, key, part["cause"], observes[ask["observe_path"]]["rows"])
        item["offered"] = [[answer, by_id[row]["candidate_id"] if row in by_id else row] for answer, row in offered]
        if not part["device"]:
            n = key[0]
            own = type(n) is int and key in own_words(view, n)
            failed = (state.get("failed") or {}).get(key, ())
            item["role"] = "own" if own else "arrival"
            for rid in candidates(view, key):
                result = "failed" if rid in failed else "cannot be tapped" if own and not by_id[rid]["tappable"] else "untried"
                item["candidates"].append({"candidate_id": by_id[rid]["candidate_id"], "tappable": bool(by_id[rid]["tappable"]),
                                           "result": result})
            item["probed"] = [by_id[rid]["candidate_id"] for rid in (state.get("probe_rows") or {}).get(key, ()) if rid in by_id]
            dont = set((state.get("word_table") or {}).get(n, {}).get("dont") or ())
            item["avoided"] = [row["candidate_id"] for row in screen if dont & set(row.get("words") or ())]
            # AC-FA1.3: what the row check of a reading reads, for every row of the decision's cited observe.
            item["row_flags"] = {row["candidate_id"]: {"avoided": row["candidate_id"] in item["avoided"],
                                                       "tappable": bool(row["tappable"]), "failed": row["id"] in failed}
                                 for row in screen}
        shown.append(item)
    request = {
        "form": "decision", "ask_id": ask_id, "step_index": ask["step_index"], "observe_path": ask["observe_path"],
        "late": late, "moved_on": bool(late and (moved or ask["observe_path"] != latest)),
        "test_file": Path(str((start or {}).get("prose_path") or "")).name,
        "steps_total": sum(1 for row in table if str(row.get("prose_ref")).isdigit()),
        "word_table": table,
        # AC-AS6.13(b): the device's decision shows its detour's own trials and probes.
        "reproduce": reproduce_steps(rows, [part["detour"] if part["device"] else part["key"] for part in parts]),
        # AC-AS6.11(d): after a back answer the run does not rebuild, so a device ask promises none (AC-AS7.4(c)).
        "rebuild_can_run": not any(part["device"] for part in parts) and _rebuild_can_run(run_dir, rows),
        "screens": {path: {"screenshot": seen.get("screenshot"), "screenshot_reason": seen.get("screenshot_reason")}
                    for path, seen in observes.items() if path in {part["path"] for part in parts} | {ask["observe_path"]}},
        "decisions": shown,
    }
    return _with_items(run_dir, request)


def _with_items(run_dir: Path, request: dict) -> dict:
    """AC-FA2.3, AC-FA2.4: add to an ask's request the listed items of each cited screen, one numbering per
    screen, and each decision's direct answers. The form, the agent and the name check then read one list."""
    from author_forms import ask_screens, direct_offers, form_decisions, is_signed, request_items

    request["items"] = request_items(request, ask_screens(run_dir, request))
    if not is_signed(request):
        for decision in form_decisions(request):
            decision["direct"] = [[answer, row, label] for answer, row, label in direct_offers(request, decision)]
    return request


def _ask_open_decision(run_dir: Path, rows: list[dict], ask: dict, *, start, clock, transport, arm, session_id,
                       spend_usd, turns, tool_use_id, tool_name) -> int:
    """Open an ask on the decision form: Table R2 and ask_shape, the late check against the live screen
    (AC-AS6.4; a device that does not answer ends the run, AC-AS5.2), then the form, the record and the pause."""
    from author_forms import form_paths, form_token

    refused, state, observes = _decision_refusal(run_dir, rows, ask)
    if refused is not None:
        return refused
    parts = _decision_parts(state, ask, observes, rows)
    moved = False
    if transport is not None and any(not part["device"] and not part["own_cite"] and part["decision"].get("rows") for part in parts):
        live_xml = None
        for attempt in (1, 2):
            try:
                code, sid, status = prepare_session(run_dir, transport) if attempt == 1 else _reopen(run_dir, transport)
                if code != 0:
                    return _refused(f"session: {status}")
                live_xml = transport.fetch_source(sid)
                break
            except FileNotFoundError:
                raise  # no toolchain to boot with is not a lost device
            except DEVICE_ERRORS:
                if attempt == 2:
                    return _device_lost(run_dir)
        moved = _rows_moved(parts, observes, live_xml)
    recorded, late, parts = _decision_record(state, ask, observes, rows, moved)
    ask_id = f"ask-{sum(row.get('phase') == 'ask' for row in rows) + 1:04d}"
    paths = form_paths(run_dir, "ask", ask_id)
    request = _decision_request(run_dir, rows, state, ask, observes, parts, ask_id, late, moved)
    paths["request"].parent.mkdir(parents=True, exist_ok=True)
    paths["request"].write_text(json.dumps(request) + "\n", encoding="utf-8")
    token = form_token(paths["token"])
    served, reason = start(run_dir, "ask", ask_id)
    if reason:
        paths["request"].unlink(missing_ok=True)
        paths["token"].unlink(missing_ok=True)
        return _refused(reason)
    record = {
        "phase": "ask", "form": "decision", "ask_id": ask_id, "observe_path": ask["observe_path"],
        "step_index": ask["step_index"], "token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
        "input_sha256": _input_sha256(ask), "opened_at": _stamp(clock.now()), "late": late, "decisions": recorded,
    }
    _append_jsonl(run_dir / "author-steps.jsonl", record)
    deferred = ({"id": tool_use_id, "name": tool_name, "input": ask} if tool_use_id is not None else None)
    pause(run_dir, open_kind="ask", open_id=ask_id, arm=arm, session_id=session_id, spend_usd=spend_usd,
          turns=turns, transport=transport, clock=clock, deferred=deferred)
    print(json.dumps({"result": "ok", "status": "pending", "ask_id": ask_id, "url": served.get("url")}))
    return 0


def _same_input_ask(rows: list[dict], digest: str) -> str | None:
    """The latest ask opened for this exact input, unless the run moved on since its answer (AC-AS6.10): an
    act line or a refusal record after its ask_answer record, or an observe line there with no resume record
    before it. Then the call is unasked, and the earlier answer is not returned."""
    at = next((index for index in range(len(rows) - 1, -1, -1)
               if rows[index].get("phase") == "ask" and rows[index].get("input_sha256") == digest), None)
    if at is None:
        return None
    ask_id = rows[at].get("ask_id")
    answered = next((index for index in range(at + 1, len(rows))
                     if rows[index].get("phase") == "ask_answer" and rows[index].get("ask_id") == ask_id), None)
    resumed = False
    for row in rows[answered + 1:] if answered is not None else []:
        phase = row.get("phase")
        if phase == "resume":
            resumed = True
        elif phase in ("act", "refusal") or (phase == "observe" and not resumed):
            return None
    return ask_id


def _signed_timing(run_dir: Path, rows: list[dict]) -> int | None:
    """AC-AS6.14: an ask on the signed form is refused only stale_observe (Table R1 row 1). The refusal's exit
    code, or None when an observe follows the latest act."""
    from author_walk import ASK_REFUSALS, g_stale

    if not g_stale(_walk_state(run_dir, rows), {}):
        return None
    cause, sentence, nxt = ASK_REFUSALS[0]
    return _refused(cause, next=nxt, sentence=sentence)


def ask_open(run_dir, step_index: int, proposal_path, *, start=None, clock=None, transport=None, arm=None,
             session_id=None, spend_usd=None, turns=None, tool_use_id=None, tool_name=None) -> int:
    """AC-IB3.1, AC-IB3.5: validate the proposal, serve the ask form, append the ``ask`` record, and pause.

    A proposal that fails AC-IB3.1 refuses ``ask_shape``: no form is served and nothing is appended. The
    record keeps ``input_sha256``, so ``ask-status --input`` finds this ask from the tool input itself. In arm
    C the proposal file is ``deferred_tool_use.input``; with ``tool_use_id`` the pause keeps that deferred call.
    """
    from author_forms import form_paths, form_token, start_form

    run_dir = Path(run_dir)
    start = start or start_form
    paused = _paused_on_ask(run_dir)
    if paused is not None:
        # AC-FA5.1: a late ask reads the live screen, and one ask is open at a time.
        return _refused("paused", **paused)
    rows = _read_jsonl(run_dir / "author-steps.jsonl")
    source = Path(proposal_path)
    source = source if source.is_absolute() else run_dir / source
    root = run_dir.resolve()
    try:
        inside = root in source.resolve().parents
        proposal = json.loads(source.read_text(encoding="utf-8")) if inside else None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        proposal = None
    if _is_decision_form(proposal):
        # The decision form (AC-AS6.2). Its step_index may be 0, and the input's own one is the record's.
        if step_index != proposal.get("step_index"):
            return _refused("ask_shape", decision=None, field="step_index")
        return _ask_open_decision(run_dir, rows, proposal, start=start, clock=clock or _SystemClock(), transport=transport,
                                  arm=arm, session_id=session_id, spend_usd=spend_usd, turns=turns,
                                  tool_use_id=tool_use_id, tool_name=tool_name)
    refused = _signed_timing(run_dir, rows)
    if refused is not None:
        return refused
    field = _ask_shape_reason(run_dir, rows, proposal) if isinstance(step_index, int) and step_index >= 1 else "step_index"
    if field:
        return _refused("ask_shape", field=field)
    ask_id = f"ask-{sum(row.get('phase') == 'ask' for row in rows) + 1:04d}"
    paths = form_paths(run_dir, "ask", ask_id)
    prose = _prose_of(run_dir) or {}
    request = {
        "ask_id": ask_id,
        "step_index": step_index,
        "trigger": proposal["trigger"],
        "prose_step": proposal.get("prose_step"),
        "prose_text": prose.get(str(proposal.get("prose_step")), ""),
        "phrase": proposal.get("phrase"),
        "proposal": proposal["proposal"],
        "reason": proposal["reason"],
        "rows": proposal["rows"],
        "observe_path": proposal["observe_path"],
    }
    # AC-FA9.2, S5: the signed form shows its cited screen and the listed items, as the decision form does.
    seen = next((row for row in reversed(rows) if row.get("phase") == "observe"
                 and row.get("page_source_path") == proposal["observe_path"]), {})
    request["screens"] = {proposal["observe_path"]: {"screenshot": seen.get("screenshot"),
                                                     "screenshot_reason": seen.get("screenshot_reason")}}
    _with_items(run_dir, request)
    paths["request"].parent.mkdir(parents=True, exist_ok=True)
    paths["request"].write_text(json.dumps(request) + "\n", encoding="utf-8")
    token = form_token(paths["token"])
    state, reason = start(run_dir, "ask", ask_id)
    if reason:
        paths["request"].unlink(missing_ok=True)
        paths["token"].unlink(missing_ok=True)
        return _refused(reason)
    clock = clock or _SystemClock()
    record = {
        "phase": "ask",
        **{key: request[key] for key in ("ask_id", "step_index", "trigger", "prose_step", "phrase", "proposal",
                                         "reason", "rows", "observe_path")},
        "token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
        "proposal_sha256": hashlib.sha256(json.dumps(proposal, sort_keys=True).encode("utf-8")).hexdigest(),
        "input_sha256": _input_sha256(proposal),
        "opened_at": _stamp(clock.now()),
    }
    _append_jsonl(run_dir / "author-steps.jsonl", record)
    deferred = ({"id": tool_use_id, "name": tool_name, "input": proposal} if tool_use_id is not None else None)
    pause(run_dir, open_kind="ask", open_id=ask_id, arm=arm, session_id=session_id, spend_usd=spend_usd,
          turns=turns, transport=transport, clock=clock, deferred=deferred)
    print(json.dumps({"result": "ok", "status": "pending", "ask_id": ask_id, "url": state.get("url")}))
    return 0


def _form_request(paths: dict) -> dict | None:
    """One form's request, as it was written. None when it cannot be read."""
    try:
        value = json.loads(paths["request"].read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _readings(rows: list[dict], ask_id: str, turn: int | None = None) -> list[dict]:
    """The reading records of an ask, or of one turn of its exchange."""
    return [row for row in rows if row.get("phase") == "reading" and row.get("ask_id") == ask_id
            and (turn is None or row.get("turn") == turn)]


def _kept_words(rows: list[dict], ask_id: str | None = None) -> list[dict]:
    """AC-FA7.2: the kept words of every reading that passed its checks, once each, in order."""
    kept = []
    for row in rows:
        if row.get("phase") == "reading" and row.get("outcome") != "refused" and ask_id in (None, row.get("ask_id")):
            kept += [item for item in row.get("kept") or [] if isinstance(item, dict) and item not in kept]
    return kept


def _ask_state(run_dir: Path, ask_id: str) -> tuple[dict, int]:
    """Read where an ask's exchange stands. The latest form decides (AC-FA5.2): no accepted submit is
    ``pending``, never a failure (AC-IB4.1); an answer text with no reading that bound is ``to_read``
    (AC-FA5.3); a direct answer, a confirm, or a text whose checked reading bound at once is ``answered``,
    recorded the first time it is seen (AC-IB3.6). A stop ends the run (AC-IB3.3, AC-AS6.7)."""
    from author_forms import bound_answer, form_paths, latest_turn, set_aside
    from author_reading import READ_TRIES, offered_summary

    try:
        form_paths(run_dir, "ask", ask_id)
    except ValueError:
        return {"result": "refused", "reason": "ask_unknown"}, 2
    rows = _read_jsonl(run_dir / "author-steps.jsonl")
    ask = next((row for row in rows if row.get("phase") == "ask" and row.get("ask_id") == ask_id), None)
    if ask is None:
        return {"result": "refused", "reason": "ask_unknown"}, 2
    turn = latest_turn(run_dir, ask_id)
    paths = form_paths(run_dir, "ask", ask_id, turn)
    answer, reason = bound_answer(paths)
    if reason:
        set_aside(paths)
        return {"result": "refused", "reason": reason}, 2
    if answer is None:
        try:
            url = json.loads(paths["server"].read_text(encoding="utf-8")).get("url")
        except (OSError, json.JSONDecodeError):
            url = None
        return {"status": "pending", "ask_id": ask_id, "url": url, **({"turn": turn} if turn > 1 else {})}, 0
    later = _form_request(paths) if turn > 1 else {}
    if later is None:
        return {"result": "refused", "reason": "ask_request_unreadable"}, 2
    exchange = [dict(entry) for entry in later.get("exchange") or [] if isinstance(entry, dict)]
    signed = ask.get("form") != "decision"
    bound = {"answered_at": answer.get("answered_at"), "token_sha256": answer.get("token_sha256")}
    # An answer file with no kind is one an earlier form wrote: the person's own choices, a direct answer.
    kind = answer.get("kind", "direct")
    if kind == "text":
        text = answer.get("text")
        if not any(row.get("phase") == "ask_text" and row.get("ask_id") == ask_id and row.get("turn") == turn for row in rows):
            # AC-FA7.1: the answer text, verbatim, the first time it is read.
            record = {"phase": "ask_text", "ask_id": ask_id, "turn": turn, "text": text,
                      "answered_at": answer.get("answered_at"), "token_sha256": answer.get("token_sha256")}
            _append_jsonl(run_dir / "author-steps.jsonl", record)
            rows.append(record)
        exchange.append({"turn": turn, "text": text})
        tried = _readings(rows, ask_id, turn)
        done = next((row for row in tried if row.get("outcome") == "bound"), None)
        if done is None:
            first = _form_request(form_paths(run_dir, "ask", ask_id))
            if first is None:
                return {"result": "refused", "reason": "ask_request_unreadable"}, 2
            # What each decision offers, read from the decisions the reading is checked against, so the agent
            # sends no answer the check refuses `reading_not_offered` (AA60 attempt 7 lost a try that way).
            told = offered_summary(*_reading_decisions(ask, first))
            result = {"status": "to_read", "ask_id": ask_id, "form": "signed" if signed else "decision",
                      "step_index": ask.get("step_index"), "turn": turn, "text": text, "exchange": exchange,
                      "items": first.get("items") or {}, "offered": told,
                      "tries_left": max(0, READ_TRIES - len(tried))}
            if tried:
                result["refused"] = [row.get("reason") for row in tried]
            return result, 0
        # AC-FA6.3: the reading's sentence is the last line of the exchange.
        exchange[-1].update(by="agent", asked=False, line=(done.get("reading") or {}).get("summary"))
        # AC-FA3.6: a reading that bound because the person agreed in words on a confirm form is a confirm.
        bound.update(bound_by="agreed" if done.get("agreed") is True else "checked_tap", answers=done.get("answers") or [],
                     choice=done.get("choice"), summary=(done.get("reading") or {}).get("summary"))
    elif kind == "confirm":
        bound.update(bound_by="confirm", answers=later.get("answers") or [], choice=later.get("choice"),
                     summary=later.get("summary"))
    else:
        bound.update(bound_by="direct", answers=answer.get("answers") or [], choice=answer.get("choice"))
        bound.update({key: answer[key] for key in ("picked_row", "free_text") if key in answer})
    bound.update(exchange=exchange, kept=_kept_words(rows, ask_id))
    if signed:
        return _signed_answered(run_dir, rows, ask, bound)
    return _decision_answered(run_dir, rows, ask, bound)


def _picked_query(run_dir: Path, ask: dict, candidate_id) -> str | None:
    """AC-IB3.5 choice B: the query a picked row binds: its accessibility id, else its label, else its
    candidate id on the cited observe."""
    xml, reason = _page_xml(run_dir, {"page_source_path": ask.get("observe_path")})
    row = None if reason else next((item for item in page_rows(xml) if item.get("candidate_id") == candidate_id), None)
    if row is None:
        return None
    return next((row[key] for key in ("name", "label") if isinstance(row.get(key), str) and row[key].strip()), candidate_id)


def _exchange_fields(bound: dict) -> dict:
    """AC-FA7.1: what the one binding ask_answer line says about its exchange: how it was bound, each
    answer text with its turn, and the kept words."""
    fields = {"bound_by": bound["bound_by"]} if bound.get("bound_by") else {}
    if bound.get("bound_by") in ("confirm", "agreed"):
        fields["confirmed"] = True  # by "Yes, do this", or by an answer text that agrees (AC-FA3.6)
    if bound.get("exchange"):
        fields["exchange"] = bound["exchange"]
    if bound.get("kept"):
        fields["kept"] = bound["kept"]
    return fields


def _signed_answered(run_dir: Path, rows: list[dict], ask: dict, bound: dict) -> tuple[dict, int]:
    """AC-IB3.3, AC-IB3.6, AC-FA9.2: a signed form's bound choice. A and C are direct answers or a confirmed
    reading; B is a reading's pick; D is an answer text whose reading binds none of them, and binds nothing."""
    ask_id = ask["ask_id"]
    choice = bound.get("choice")
    read = bound.get("bound_by") in ("checked_tap", "confirm", "agreed")
    extra = {key: bound[key] for key in ("picked_row", "free_text") if key in bound}
    if read and choice == "B":
        row = next((item.get("row") for item in bound.get("answers") or [] if item.get("answer") == "pick"), None)
        extra["picked_row"] = _picked_query(run_dir, ask, row)
    if read and choice == "D":
        texts = [entry.get("text") for entry in bound.get("exchange") or [] if isinstance(entry.get("text"), str)]
        extra["free_text"] = texts[-1] if texts else ""
        bound = dict(bound, bound_by=None)  # choice D binds nothing
    if bound.get("bound_by") == "checked_tap" or (read and choice == "D"):
        extra["read"] = True
    if not any(row.get("phase") == "ask_answer" and row.get("ask_id") == ask_id for row in rows):
        record = {"phase": "ask_answer", "ask_id": ask_id, "choice": choice,
                  "answered_at": bound.get("answered_at"), "token_sha256": bound.get("token_sha256"), **extra,
                  **_exchange_fields(bound)}
        _append_jsonl(run_dir / "author-steps.jsonl", record)
    result = {"status": "answered", "ask_id": ask_id, "step_index": ask.get("step_index"),
              "proposal_sha256": ask.get("proposal_sha256"), "choice": choice, **extra, **_exchange_fields(bound)}
    if bound.get("summary"):
        result["summary"] = bound["summary"]
    if choice == "C":
        reason = f"ask_stopped: {ask.get('step_index')}"
        _write_failed(run_dir, reason)
        result.update(status="stopped", failure_reason=reason)
    return result, 0


def _decision_answered(run_dir: Path, rows: list[dict], ask: dict, bound: dict) -> tuple[dict, int]:
    """AC-AS6.6, AC-AS6.7: a decision form's bound answers: a direct submit's, a confirmed reading's, or a
    checked reading's that bound at once (AC-FA3.3). The first read appends plan section 3's ask_answer
    record, each answer applied through author_walk.answer; a pick's row is written as its identity. Any
    stop binds nothing and ends the run, and the record still keeps every decision's answer. The record
    also says how it was bound and repeats the exchange's answer texts (AC-FA7.1)."""
    ask_id = ask["ask_id"]
    decisions = [item for item in ask.get("decisions") or [] if isinstance(item, dict)]
    given = sorted((item for item in bound.get("answers") or []
                    if isinstance(item, dict) and type(item.get("position")) is int and 0 <= item["position"] < len(decisions)),
                   key=lambda item: item["position"])
    read = bound.get("bound_by") == "checked_tap"
    if not any(row.get("phase") == "ask_answer" and row.get("ask_id") == ask_id for row in rows):
        table = _start_table(run_dir)
        cache: dict = {}
        lines = {row.get("page_source_path"): line for line, row in enumerate(rows, start=1) if row.get("phase") == "observe"}
        choice = []
        for item in given:
            decision = decisions[item["position"]]
            prose = decision.get("prose_ref")
            key = "device" if decision.get("cause") == "device_off_path" else (
                int(prose) if isinstance(prose, str) and prose.isdigit() else prose, decision.get("word"))
            row = None
            if item.get("answer") == "pick":
                # The form names a row by its candidate id on the decision's cited observe.
                line = lines.get(decision.get("cited_observe_path"))
                screen = _line_rows(run_dir, rows, line, table, cache) if line else []
                row = next((entry["id"] for entry in screen if entry.get("candidate_id") == item.get("row")), None)
                if row is None:
                    return {"result": "refused", "reason": "answer_row_unknown", "ask_id": ask_id}, 2
            choice.append((key, (item.get("answer"), row)))
        built = _answer_record(run_dir, rows, ask_id, tuple(choice))
        for item, written in zip(given, built["answers"]):
            if read and item.get("answer") == "pick":
                written["read"] = True  # AC-FA3.3: a checked tap
        record = {"phase": "ask_answer", "ask_id": ask_id, "answered_at": bound.get("answered_at"),
                  "token_sha256": bound.get("token_sha256"), "answers": built["answers"]}
        record.update({key: value for key, value in built.items() if key not in ("phase", "ask_id", "answers")})
        record.update(_exchange_fields(bound))
        _append_jsonl(run_dir / "author-steps.jsonl", record)
    answers = []
    for item in given:
        decision = decisions[item["position"]]
        said = {"position": item["position"], "phrase": decision.get("phrase"), "prose_ref": decision.get("prose_ref"),
                "answer": item.get("answer")}
        if item.get("answer") == "pick":
            said["row"] = item.get("row")
            if read:
                said["read"] = True
        answers.append(said)
    result = {"status": "answered", "ask_id": ask_id, "form": "decision", "step_index": ask.get("step_index"),
              "answers": answers, **_exchange_fields(bound)}
    if bound.get("summary"):
        result["summary"] = bound["summary"]
    stopped = [decisions[item["position"]].get("step_index") for item in given if item.get("answer") == "stop"]
    if stopped:
        reason = f"ask_stopped: {min(index for index in stopped if type(index) is int)}"
        _write_failed(run_dir, reason)
        result.update(status="stopped", failure_reason=reason)
    return result, 0


def _reading_decisions(ask: dict, first: dict) -> tuple[list[dict], bool]:
    """What `author_reading.check_reading` reads of an ask: for each decision what the walk offers it, whether
    its word is the step's own, its candidates, its rows' flags and the listed items of its screen. All of it
    is the first form's request, so the checks read what the person saw."""
    items = first.get("items") if isinstance(first.get("items"), dict) else {}
    if ask.get("form") != "decision":
        return [{"offered": [["accept", None], ["pick", None], ["stop", None]], "own": False, "candidates": [],
                 "pick": None, "rows": {}, "items": items.get(first.get("observe_path")) or []}], True
    decisions = []
    for decision in first.get("decisions") or []:
        cited = decision.get("cited_observe_path")
        decisions.append({
            "offered": decision.get("offered") or [], "own": decision.get("role") == "own", "pick": decision.get("pick"),
            "candidates": [entry.get("candidate_id") for entry in decision.get("candidates") or [] if isinstance(entry, dict)],
            "rows": decision.get("row_flags") or {},
            "items": items.get(cited if cited in items else first.get("observe_path")) or []})
    return decisions, False


def _refused_rows(run_dir: Path, ask_id: str, turn: int, decisions: list[dict]) -> tuple[list[tuple], list | None]:
    """Spec section 2, "Refused row" and "Agreed in words": the rows the person refused in this exchange, and
    what the form of the latest answer text showed where that form is a confirm form (else None). A row is
    refused when a confirm form showed it as a pick and the person answered that form with a new answer text
    that code does not read as agreement (DR-FA6), and not with "Yes, do this"."""
    from author_forms import bound_answer, form_paths
    from author_reading import agrees

    refused, shown = [], None
    for at in range(2, turn + 1):
        paths = form_paths(run_dir, "ask", ask_id, at)
        request, (answer, _reason) = _form_request(paths) or {}, bound_answer(paths)
        if request.get("kind") != "confirm" or not isinstance(answer, dict) or answer.get("kind") != "text":
            continue
        answers = [item for item in request.get("answers") or [] if isinstance(item, dict)]
        if at == turn:
            shown = answers
        if not agrees(answer.get("text"), decisions, answers):
            refused += [(item.get("position"), item.get("row")) for item in answers if item.get("answer") == "pick"]
    return refused, shown


def _next_form(run_dir: Path, ask_id: str, turn: int, first: dict, fields: dict, start) -> tuple[dict | None, str | None]:
    """AC-FA5.5: write the next form of an exchange with its own one-time token, and start it. Returns
    (what the reading record says of the form, None), or (None, why it could not start); then nothing is left."""
    from author_forms import form_paths, form_token

    paths = form_paths(run_dir, "ask", ask_id, turn)
    request = dict(first, turn=turn, **fields)
    paths["request"].write_text(json.dumps(request) + "\n", encoding="utf-8")
    token = form_token(paths["token"])
    served, reason = start(run_dir, "ask", ask_id, turn)
    if reason:
        paths["request"].unlink(missing_ok=True)
        paths["token"].unlink(missing_ok=True)
        return None, reason
    return {"turn": turn, "kind": fields["kind"], "token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
            "url": (served or {}).get("url")}, None


def read_answer(run_dir, ask_id: str, raw, *, start=None, clock=None) -> int:
    """AC-FA1, AC-FA3, AC-FA4, AC-FA5.5: take the agent's reading of the latest answer text and check it.

    Refused ``not_to_read`` unless the ask's status is ``to_read``. The checks are `author_reading`'s. Every
    checked reading is recorded on a ``reading`` line. Then, by outcome:

    - ``bound``: the answers are applied as a direct submit's are, and the result is the ask's ``answered`` state;
    - ``confirm``, ``ask_back``: the next form of the exchange is written and started, and nothing is bound;
    - ``refused``: the reason is returned (exit 2). After ``READ_TRIES`` refused readings for one answer text
      the helper opens an ask-back whose line code writes (AC-FA1.4).

    The run stays paused throughout: no session is opened and no line reaches the walk."""
    from author_forms import CODE_LINES, form_paths, start_form
    from author_reading import READ_TRIES, check_reading, kept_proposals

    run_dir = Path(run_dir)
    start = start or start_form
    clock = clock or _SystemClock()
    state, rc = _ask_state(run_dir, ask_id)
    if rc != 0:
        print(json.dumps(state))
        return rc
    if state.get("status") != "to_read":
        return _refused("not_to_read", ask_id=ask_id, status=state.get("status"))
    rows = _read_jsonl(run_dir / "author-steps.jsonl")
    ask = next(row for row in rows if row.get("phase") == "ask" and row.get("ask_id") == ask_id)
    first = _form_request(form_paths(run_dir, "ask", ask_id))
    if first is None:
        return _refused("ask_request_unreadable")
    turn, exchange = state["turn"], state["exchange"]
    decisions, signed = _reading_decisions(ask, first)
    refused, shown = _refused_rows(run_dir, ask_id, turn, decisions)
    tried = _readings(rows, ask_id, turn)

    def code_ask_back(reason: str) -> tuple[dict | None, str | None]:
        said = exchange[:-1] + [dict(exchange[-1], by="code", asked=True, line=CODE_LINES[reason])]
        return _next_form(run_dir, ask_id, turn + 1, first, {
            "kind": "ask_back", "exchange": said, "question": "", "asked_by": "code", "code_reason": reason,
            "proposals": [], "summary": ""}, start)

    if len(tried) >= READ_TRIES:
        # The ask-back that follows the last refused reading could not be started then. Start it now.
        form, reason = code_ask_back(tried[-1].get("reason"))
        if reason:
            return _refused(reason)
        return _refused("read_tries", ask_id=ask_id, next="paused", status="pending", turn=form["turn"], url=form["url"])
    try:
        reading = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        reading = None
    if isinstance(reading, dict) and reading.get("ask_id") != ask_id:
        result = check_reading(decisions, [], None, signed=signed)
        result["detail"] = "ask_id names another ask"
    else:
        # The exchange's texts in order, the unread one last: a row is named by the latest text only, and a row
        # the person refused on a confirm form of this exchange is never a checked tap (spec section 2).
        result = check_reading(decisions, [entry.get("text") for entry in exchange], reading, signed=signed, refused=refused,
                               shown=shown)
    outcome = result["outcome"]
    kept, dropped = ([], [])
    if outcome != "refused":
        kept, dropped = kept_proposals(reading.get("proposals", []), decisions, refused, signed=signed)
    record = {"phase": "reading", "ask_id": ask_id, "turn": turn, "try": len(tried) + 1, "read_at": _stamp(clock.now()),
              "reading": reading if reading is not None else {"unreadable": True}, "checks": result["checks"],
              "named": result["named"], "outcome": outcome, "reason": result["reason"], "proposals_dropped": dropped}
    if outcome != "refused":
        record["kept"] = result["kept"]  # AC-FA7.2: verbatim, with their kind
    if result["agreed"]:
        record["agreed"] = True  # AC-FA3.6: bound by the person's agreement in words, not by a named row
    if outcome in ("bound", "confirm"):
        record["answers"] = result["answers"]
        if signed:
            record["choice"] = result["choice"]
    journal = run_dir / "author-steps.jsonl"
    if outcome == "refused":
        _append_jsonl(journal, record)
        left = READ_TRIES - record["try"]
        if left > 0:
            return _refused(result["reason"], detail=result["detail"], ask_id=ask_id, tries_left=left, next="read_again")
        form, reason = code_ask_back(result["reason"])
        if reason:
            return _refused(result["reason"], detail=result["detail"], ask_id=ask_id, tries_left=0, next="read_again",
                            form=reason)
        return _refused(result["reason"], detail=result["detail"], ask_id=ask_id, tries_left=0, next="paused",
                        status="pending", turn=form["turn"], url=form["url"])
    if outcome == "bound":
        _append_jsonl(journal, record)
        state, rc = _ask_state(run_dir, ask_id)
        print(json.dumps({"result": "ok", "outcome": "bound", **state}))
        return rc
    if outcome == "confirm":
        said = exchange[:-1] + [dict(exchange[-1], by="agent", asked=False, line=result["summary"])]
        fields = {"kind": "confirm", "exchange": said, "answers": result["answers"], "summary": result["summary"],
                  "sure": reading["sure"], "named": result["named"], "checks": result["checks"], "kept": result["kept"]}
        if signed:
            fields["choice"] = result["choice"]
    else:
        # AC-FA4.2: the agent's question, or the line code writes for a decision left open (AC-FA1.5).
        asked_by = "agent" if result["question"] else "code"
        line = result["question"] or CODE_LINES["open"]
        said = exchange[:-1] + [dict(exchange[-1], by=asked_by, asked=True, line=line)]
        fields = {"kind": "ask_back", "exchange": said, "question": result["question"], "asked_by": asked_by,
                  "code_reason": None if result["question"] else "open", "proposals": kept, "summary": result["summary"]}
    form, reason = _next_form(run_dir, ask_id, turn + 1, first, fields, start)
    if reason:
        return _refused(reason)
    record["form"] = {key: form[key] for key in ("turn", "kind", "token_sha256")}
    _append_jsonl(journal, record)
    print(json.dumps({"result": "ok", "outcome": outcome, "status": "pending", "ask_id": ask_id, "turn": form["turn"],
                      "url": form["url"], "next": "paused"}))
    return 0


def ask_status(run_dir, ask_id: str) -> int:
    result, rc = _ask_state(Path(run_dir), ask_id)
    print(json.dumps(result))
    return rc


def ask_status_input(run_dir, raw: str) -> int:
    """Arm C's gate and handler: the state of the ask opened for this exact tool input.

    ``unasked`` (exit 0) is a well-formed input no ask was opened for; an input that fails AC-IB3.1 refuses
    ``ask_shape`` with its field. Otherwise the latest ask whose ``input_sha256`` matches is read as
    ``ask-status`` reads it: ``pending``, ``answered`` or ``stopped``.
    """
    run_dir = Path(run_dir)
    try:
        value = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        value = None
    if not isinstance(value, dict):
        return _refused("input_unreadable")
    digest = _input_sha256(value)
    rows = _read_jsonl(run_dir / "author-steps.jsonl")
    matched = _same_input_ask(rows, digest)
    if matched:
        return ask_status(run_dir, matched)
    if _is_decision_form(value):
        refused, _state, _observes = _decision_refusal(run_dir, rows, value)
        if refused is not None:
            return refused
        print(json.dumps({"status": "unasked", "input_sha256": digest}))
        return 0
    refused = _signed_timing(run_dir, rows)
    if refused is not None:
        return refused
    step_index = value.get("step_index")
    if isinstance(step_index, bool) or not isinstance(step_index, int) or step_index < 1:
        return _refused("ask_shape", field="step_index")
    field = _ask_shape_reason(run_dir, rows, value)
    if field:
        return _refused("ask_shape", field=field)
    print(json.dumps({"status": "unasked", "input_sha256": digest}))
    return 0


def ask_wait(run_dir, ask_id: str, slice_s: float, *, sleep=None, monotonic=None) -> int:
    """AC-IB4.7: wait at most one slice for a bound answer, then return ``pending`` with exit 0."""
    sleep = sleep or time.sleep
    monotonic = monotonic or time.monotonic
    if isinstance(slice_s, bool) or not isinstance(slice_s, (int, float)) or not 0 < slice_s <= ASK_SLICE_MAX_S:
        return _refused("slice_s")
    deadline = monotonic() + float(slice_s)
    while True:
        result, rc = _ask_state(Path(run_dir), ask_id)
        remaining = deadline - monotonic()
        if rc != 0 or result.get("status") != "pending" or remaining <= 0:
            print(json.dumps(result))
            return rc
        sleep(min(ASK_POLL_S, remaining))


# The helper's exit code for a run that is paused: not resumed, neither success nor failure (AC-IB4.1).
PAUSED_EXIT = 5
PAUSE_STATE = "pause-state.json"


def _pause_intervals(rows: list[dict], now: datetime) -> list[tuple[datetime, datetime]]:
    """Each pause up to the resume that left it (matched or rebuilt). A pause still open runs to ``now``."""
    intervals = []
    start = None
    for row in rows:
        if row.get("phase") == "pause" and start is None:
            start = parse_helper_stamp(row.get("paused_at"))
        elif row.get("phase") == "resume" and row.get("result") in ("matched", "rebuilt") and start is not None:
            end = parse_helper_stamp(row.get("resumed_at"))
            if end is not None:
                intervals.append((start, end))
            start = None
    if start is not None:
        intervals.append((start, now))
    return intervals


def _paused_since(rows: list[dict], since: datetime, now: datetime) -> timedelta:
    """AC-IB4.5: paused time after ``since``, which no authoring clock counts."""
    total = timedelta(0)
    for start, end in _pause_intervals(rows, now):
        overlap = min(end, now) - max(start, since)
        if overlap > timedelta(0):
            total += overlap
    return total


def _end_session(run_dir: Path, transport) -> None:
    """Delete the Appium session, if one is recorded. The simulator stays booted."""
    session_path = run_dir / "author-session.json"
    if not session_path.is_file():
        return
    try:
        sid = json.loads(session_path.read_text(encoding="utf-8")).get("session_id")
    except (OSError, json.JSONDecodeError, AttributeError):
        sid = None
    if isinstance(sid, str) and sid and transport is not None:
        try:
            transport.quit(sid)
        except Exception:  # noqa: BLE001 - a session that is already gone needs no delete
            pass
    session_path.unlink(missing_ok=True)


def pause(run_dir, *, open_kind: str, open_id=None, arm=None, session_id=None, spend_usd=None, turns=None,
          transport=None, clock=None, deferred=None) -> dict:
    """AC-IB4.3: write ``pause-state.json``, append a ``pause`` record, and close the Appium session.

    A run already paused keeps its first ``paused_at`` and gets no second ``pause`` record. A later pause on
    the same open ask that passes no deferred call keeps the one first written: arm C's runner pauses again
    after a read segment, and ``--resume`` still needs the call's id. When the resumed session lost the tool,
    ``resume`` has already removed the state, so that pause passes the call again (``_deferred_call``).
    """
    run_dir = Path(run_dir)
    clock = clock or _SystemClock()
    rows = _read_jsonl(run_dir / "author-steps.jsonl")
    state_path = run_dir / PAUSE_STATE
    previous, _unreadable = _load_meta(state_path) if state_path.is_file() else ({}, False)
    previous = previous or {}
    now = _stamp(clock.now())
    state = {
        "open": {"kind": open_kind, "id": open_id},
        "arm": arm,
        "session_id": session_id,
        "committed_steps": len(_step_ids(rows)),
        "paused_at": previous.get("paused_at") or now,
        "spend_usd": spend_usd,
        "turns": turns,
    }
    if deferred is not None:
        # Arm C: the deferred call the resumed session will fire again (claude-code-hooks.md, defer).
        state["deferred_tool_use"] = deferred
    elif previous.get("open") == state["open"] and isinstance(previous.get("deferred_tool_use"), dict):
        state["deferred_tool_use"] = previous["deferred_tool_use"]
    state_path.write_text(json.dumps(state) + "\n", encoding="utf-8")
    if not previous.get("paused_at"):
        _append_jsonl(run_dir / "author-steps.jsonl",
                      {"phase": "pause", "paused_at": now, "open": state["open"], "arm": arm})
    _end_session(run_dir, transport)
    return state


def _deferred_call(run_dir: Path, tool_use_id, tool_name, proposal_path) -> dict | None:
    """The deferred call as `ask-open` records it: its id, its name and its input, read from a file inside the
    run folder. None when a part is missing or the file cannot be read as a JSON object: a call that
    `--resume` could not recall is not written."""
    if not all(isinstance(part, str) and part.strip() for part in (tool_use_id, tool_name, proposal_path)):
        return None
    source = Path(proposal_path)
    source = source if source.is_absolute() else run_dir / source
    try:
        if run_dir.resolve() not in source.resolve().parents:
            return None
        proposal = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return {"id": tool_use_id, "name": tool_name, "input": proposal} if isinstance(proposal, dict) else None


def _plan_steps_by_index(run_dir: Path, name: str = "author-plan.json") -> dict:
    plan, unreadable = _load_meta(run_dir / name)
    steps = plan.get("steps") if isinstance(plan, dict) and not unreadable else None
    return {step.get("step_index"): step for step in steps or [] if isinstance(step, dict)}


def _stable_query(observe: dict | None, query):
    """A candidate id names a row on one page only; on another page use that row's id or label."""
    row = _candidate_by_id(observe, query) if isinstance(query, str) else None
    if row is None:
        return query
    return row.get("node_id") or row.get("text") or query


def _row_set_anchor(rows: list[dict]):
    """AC-AS6.11(a): where the signed check names no row, the observe whose row identities the resumed screen
    must show: the open ask's cited observe or, for a late ask, the last observe before the pause. An ask on
    the signed form records no `late`, so it takes the last observe, which is the one it cites unless it is
    late. None when the run recorded no such observe, and then no check can pass."""
    paused = next((index for index in range(len(rows) - 1, -1, -1) if rows[index].get("phase") == "pause"), len(rows))
    ask = next((row for row in reversed(rows[:paused]) if row.get("phase") == "ask"), None) or {}
    recorded = [row.get("page_source_path") for row in rows[:paused]
                if row.get("phase") == "observe" and isinstance(row.get("page_source_path"), str)]
    path = ask.get("observe_path")
    if ask.get("late") is True or ask.get("form") != "decision" or path not in recorded:
        path = recorded[-1] if recorded else None
    return {"row_set": path} if path else None


def _anchor_holds(run_dir: Path, rows: list[dict], anchor, page: str) -> bool:
    """The resume check (AC-IB4.2 as amended): the anchor row is on the page once, or the page shows the
    same set of row identities as the observe a row_set anchor names. No anchor never passes (AC-AS6.11(c))."""
    from author_walk import _identity_set

    if anchor is None or not isinstance(page, str):
        return False
    if not (isinstance(anchor, dict) and set(anchor) == {"row_set"}):
        return query_count(page, anchor) == 1
    cited = next((row for row in rows if row.get("phase") == "observe" and row.get("page_source_path") == anchor["row_set"]), None)
    xml, reason = _page_xml(run_dir, cited) if cited is not None else (None, "no_observe")
    if reason or not isinstance(xml, str):
        return False
    table = _start_table(run_dir)
    try:
        cited_rows = _identity_set(_walk_rows(xml, table))
    except ET.ParseError:
        return False  # a damaged page source matches no screen (AC-AS6.11(c))
    return _identity_set(_walk_rows(page, table)) == cited_rows


def _resume_anchor(run_dir: Path, rows: list[dict]):
    """AC-IB4.2 as amended: what the resumed screen is checked against. A row it must show once: the last
    step's arrival anchor, where a step of an accepted stamp names one; where the act stayed on its screen, its
    act's row. A name is used only when one row of the last observe before the pause carries it (CQ-AS122).
    Everywhere else, ``{"row_set": <observe path>}`` (AC-AS6.11)."""
    acts = [(position, row) for position, row in enumerate(rows) if id(row) in _step_ids(rows)]
    if not acts:
        return _row_set_anchor(rows)
    position, last = acts[-1]
    after = _observes_after_act(rows, position)
    accepted = _plan_steps_by_index(run_dir, "author-ir.json").get(last.get("step_index")) or {}
    if accepted.get("arrival_query"):
        name = _stable_query(after[-1] if after else None, accepted["arrival_query"])
    elif last.get("settle_outcome") != "departed":
        name = _stable_query(_act_observe(rows, position), last.get("candidate_id"))
    else:
        return _row_set_anchor(rows)
    paused = next((index for index in range(len(rows) - 1, -1, -1) if rows[index].get("phase") == "pause"), len(rows))
    observed = next((row for row in reversed(rows[:paused]) if row.get("phase") == "observe"), None)
    page, reason = _page_xml(run_dir, observed) if observed is not None else (None, "no_observe")
    if reason or not isinstance(page, str) or query_count(page, name) != 1:
        return _row_set_anchor(rows)
    return name


def _back_answered(rows: list[dict], ask_id) -> bool:
    """Whether the ask's bound answer holds back: the device's decision, put back by the person (Table R5)."""
    line = next((row for row in rows if row.get("phase") == "ask_answer" and row.get("ask_id") == ask_id), None) or {}
    return any(isinstance(item, dict) and item.get("answer") == "back" for item in line.get("answers") or [])


def _back_anchor(rows: list[dict], state: dict):
    """AC-AS6.11(a), (b): after a back answer the resumed screen is compared with the detour's start observe."""
    off = state.get("off_path")
    line = off[0] if isinstance(off, tuple) and off else None
    if type(line) is not int or not (1 <= line <= len(rows)) or not isinstance(rows[line - 1].get("page_source_path"), str):
        return None
    return {"row_set": rows[line - 1]["page_source_path"]}


def _back_check(run_dir: Path, rows: list[dict], state: dict, page) -> str:
    """AC-AS6.13(d): the return check of a resume after back, against the detour's start observe. It
    rebuilds nothing (AC-AS6.11(d)). ``passed`` when author_walk.answer then clears the device's ask_due
    and off_path (Table R5), else ``failed``."""
    from author_walk import answer, return_check

    off = state.get("off_path")
    start = _start_identities(run_dir, rows, off)
    if start is None or not isinstance(page, str):
        return "failed"
    current = frozenset(_row_identity(row) for row in candidate_table(page)["candidates"])
    held = dict(state, off_path=(start, off[1], off[2]))
    checked = return_check(held, [{"identity": item} for item in current], first=True)
    after = answer(state, (("device", ("back", None)),), check_passed=checked.get("return_check") == "passed")
    return "passed" if after.get("off_path") is None and not (after.get("due") or {}).get("device") else "failed"


def _selector_hits(xml: str, selector: dict) -> tuple[list[dict] | None, str | None]:
    rows = candidate_table(xml)["candidates"]
    kind = selector.get("kind") if isinstance(selector, dict) else None
    if kind == "id":
        return [row for row in rows if row.get("node_id") == selector.get("node_id")], None
    if kind == "text":
        return [row for row in rows if row.get("text") == selector.get("text")], None
    if kind == "offset+under-tap":
        return [{"bounds": selector.get("bounds")}], None
    return None, f"rebuild_unsupported: {kind}"


def _replay_item(run_dir: Path, transport, sid: str, item: dict, clock) -> str | None:
    """One rebuild step through its derived selector: a gesture, then its settle. None when it settled."""
    before = transport.fetch_source(sid)
    hits, reason = _selector_hits(before, item["selector"])
    if reason:
        return reason
    if len(hits) != 1:
        return "rebuild_target"
    text = None
    if item.get("gesture") == "type":
        try:
            text = _env_value(run_dir, item["text_env"]) if item.get("text_env") else item.get("text")
        except (KeyError, OSError, ValueError):
            text = None
        if not isinstance(text, str) or text == "":
            return "rebuild_text_unknown"
    kind = item["selector"]["kind"]
    locator = None
    if kind == "id":
        locator = ("accessibility id", item["selector"]["node_id"])
    elif kind == "text":
        locator = ("-ios predicate string", _predicate_text(item["selector"]["text"]))
    bounds = hits[0]["bounds"]
    if item.get("gesture") == "scroll":
        bounds = scroll_area(bounds, dict(zip(("x", "y", "width", "height"), document_screen_box(ET.fromstring(before)))))
        if bounds is None:
            return "rebuild_target"
    try:
        transport.perform(item.get("gesture"), bounds, text,
                          locator=locator if item.get("gesture") == "type" else None)
    except Exception as exc:  # noqa: BLE001 - a failed gesture blocks the rebuild; only the class name is kept
        return f"rebuild_gesture: {type(exc).__name__}"
    polls = item.get("min_polls") or DEFAULT_MIN_POLLS
    deadline = item.get("deadline_s") or DEFAULT_DEADLINE_S
    started = clock.monotonic()
    streak = 0
    last_rows = None
    while True:
        page = transport.fetch_source(sid)
        if item.get("gesture") == "scroll":
            now_rows = _identity_sha(candidate_table(page)["candidates"])
            if now_rows != last_rows:
                streak = 0
            last_rows = now_rows
            settled = True
        elif item.get("arrival_query"):
            settled = query_count(page, item["arrival_query"]) == 1
        else:
            found, _reason = _selector_hits(page, item["selector"])
            settled = len(found or []) == (0 if item.get("settle_outcome") == "departed" else 1)
        streak = streak + 1 if settled else 0
        if streak >= polls:
            return None
        if clock.monotonic() - started >= deadline:
            return "rebuild_settle"


def _rebuild_preflight(setup: list[dict], committed: list[dict]) -> str | None:
    """AC-AS6.12, before any reset or gesture. None when a rebuild is allowed to start.

    A step that types literal text is rebuilt from the text its plan step holds (`text` on the item): the
    act line keeps only "[typed]". With no such text, no `text_env`, or text that looks like a secret, the
    rebuild has nothing it may type: rebuild_text_unknown."""
    for item in [*setup, *committed]:
        selector = item.get("selector") if isinstance(item.get("selector"), dict) else {}
        kind = selector.get("kind")
        if kind not in ("id", "text", "offset+under-tap"):
            return f"rebuild_unsupported: {kind}"
        if item.get("gesture") == "type" and not item.get("text_env"):
            held = item.get("text")
            if not isinstance(held, str) or held == "" or _looks_secret(held):
                return "rebuild_text_unknown"
    return None


def _rebuild_items(run_dir: Path, rows: list[dict]) -> tuple[list[dict], list[dict], str | None]:
    """Setup steps (the login profile, when the intake pins one) and the steps' acts, each
    through the selector ``stamp`` derives from its own observe (AC-IB4.2, AC-AS8.8)."""
    from author_walk import step_acts

    intake = _load_meta(run_dir / "intake.json")[0] or {}
    target = intake.get("target") if isinstance(intake.get("target"), dict) else {}
    setup = []
    if target.get("login_profile") not in (None, ""):
        steps, _sha, miss = _profile_expansion(target["login_profile"], run_dir)
        if miss:
            return [], [], miss
        setup = [dict(step) for step in steps]
    planned = _plan_steps_by_index(run_dir)
    kept = {id(act) for act in step_acts(rows)}
    committed = []
    for position, act in enumerate(rows):
        if id(act) not in kept:
            continue
        own = _act_observe(rows, position)
        xml, reason = _page_xml(run_dir, own) if own else (None, "page_source")
        if reason:
            return [], [], f"rebuild_selector: {reason}"
        selector, reason = _derive_selector(xml, act.get("candidate_id"), act.get("authored_rung"), act)
        if reason:
            return [], [], f"rebuild_selector: {reason}"
        plan_step = planned.get(act.get("step_index")) or {}
        committed.append({
            "selector": selector, "gesture": act.get("gesture"),
            "text": plan_step.get("text"),
            "text_env": plan_step.get("text_env") or act.get("text_env"),
            "arrival_query": _stable_query(None, plan_step.get("arrival_query")),
            "settle_outcome": act.get("settle_outcome"),
            "min_polls": act.get("min_polls"), "deadline_s": act.get("deadline_s"),
        })
    return setup, committed, None


def _run_reset(path: str) -> bool:
    """Run the intake's reset script. Its output is discarded: it may name the subject's settings."""
    try:
        return subprocess.run(["bash", path], capture_output=True, timeout=300, check=False).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _rebuild(run_dir: Path, rows: list[dict], transport, clock, run_script) -> tuple[str | None, str | None]:
    """AC-IB4.2: reset (when pinned), relaunch, run the setup steps when the app comes up where they start,
    then replay the committed non-probe steps. Returns (reason it stopped, setup "ran" or "skipped")."""
    intake = _load_meta(run_dir / "intake.json")[0] or {}
    target = intake.get("target") if isinstance(intake.get("target"), dict) else {}
    provision = intake.get("provision") if isinstance(intake.get("provision"), dict) else {}
    setup, committed, reason = _rebuild_items(run_dir, rows)
    if reason:
        return reason, None
    blocked = _rebuild_preflight(setup, committed)
    if blocked:
        return "not_started", blocked
    reset = target.get("reset_script")
    if reset not in (None, ""):
        try:
            actual = hashlib.sha256(Path(reset).read_bytes()).hexdigest()
        except OSError:
            actual = None
        if actual is None or actual != provision.get("reset_script_sha256"):
            return "reset_script_changed", None
        if not (run_script or _run_reset)(str(reset)):
            return "reset_script_failed", None
    _end_session(run_dir, transport)
    code, sid, status = prepare_session(run_dir, transport)
    if code != 0:
        return f"session: {status}", None
    ran = "skipped"
    if setup:
        hits, _reason = _selector_hits(transport.fetch_source(sid), setup[0].get("selector"))
        if hits and len(hits) == 1:
            ran = "ran"
            for item in setup:
                reason = _replay_item(run_dir, transport, sid, item, clock)
                if reason:
                    return f"setup: {reason}", ran
    for item in committed:
        reason = _replay_item(run_dir, transport, sid, item, clock)
        if reason:
            return reason, ran
    return None, ran


def resume(run_dir, *, transport, clock=None, run_script=None) -> int:
    """AC-IB4.2, AC-IB4.4: once the open ask has a bound answer, open a new session (``noReset``), check the
    screen, rebuild it when it moved, and append ``resume`` with ``matched``, ``rebuilt`` or ``blocked``.
    After a back answer (AC-AS6.13(d)) the check is the return check against the detour's start observe,
    its result is the record's ``return_check``, and nothing is rebuilt.

    Exit 0 resumed; ``PAUSED_EXIT`` still paused (no answer yet, or the screen could not be rebuilt);
    2 refused (not paused, or the run ended).
    """
    run_dir = Path(run_dir)
    clock = clock or _SystemClock()
    state_path = run_dir / PAUSE_STATE
    state, unreadable = _load_meta(state_path)
    if unreadable or not state_path.is_file():
        return _refused("not_paused")
    opened = state.get("open") if isinstance(state.get("open"), dict) else {}
    if opened.get("kind") != "ask":
        return _refused("review_not_resumable")
    answer, rc = _ask_state(run_dir, opened.get("id"))
    if rc != 0:
        print(json.dumps(answer))
        return rc
    if answer.get("status") == "pending":
        print(json.dumps({"status": "paused", "reason": "answer_pending", "url": answer.get("url")}))
        return PAUSED_EXIT
    if answer.get("status") == "to_read":
        # AC-FA5.3: an answer text is read, and its reading checked, before any session opens.
        print(json.dumps({"status": "paused", "reason": "answer_unread", "ask_id": answer.get("ask_id"),
                          "turn": answer.get("turn")}))
        return PAUSED_EXIT
    if answer.get("status") == "stopped":
        print(json.dumps(answer))
        return 2
    rows = _read_jsonl(run_dir / "author-steps.jsonl")
    # An answer does not move the device, so the screen is checked as the ask's pause left it: a wrong_tap
    # answer makes the last step's act a detour, and the asked screen is still the one to resume on (AC-AS6.11(a)).
    # back closes the detour the form showed, also where a wrong_tap in the same answer opened its own (Table R5).
    answered = next((index for index, row in enumerate(rows)
                     if row.get("phase") == "ask_answer" and row.get("ask_id") == opened.get("id")), len(rows))
    back = _back_answered(rows, opened.get("id"))
    walk = _walk_state(run_dir, rows[:answered]) if back else {}
    anchor = _back_anchor(rows, walk) if back else _resume_anchor(run_dir, rows[:answered])
    code, sid, status = prepare_session(run_dir, transport)
    if code != 0:
        print(json.dumps({"status": "paused", "reason": f"session: {status}"}))
        return PAUSED_EXIT
    page = transport.fetch_source(sid)
    detail = None
    setup = None
    check = None
    if back:
        check = _back_check(run_dir, rows, walk, page)
        result = "matched" if check == "passed" else "blocked"
    elif _anchor_holds(run_dir, rows, anchor, page):
        result = "matched"
    else:
        outcome, extra = _rebuild(run_dir, rows, transport, clock, run_script)
        if outcome == "not_started":
            detail, setup = extra, None
        else:
            detail, setup = outcome, extra
        session = _load_meta(run_dir / "author-session.json")[0] or {}
        sid = session.get("session_id") or sid
        if detail is None:
            page = transport.fetch_source(sid)
        result = "rebuilt" if detail is None and _anchor_holds(run_dir, rows, anchor, page) else "blocked"
    seq = sum(1 for row in rows if row.get("phase") == "resume") + 1
    relative = f"sources/resume-{seq:04d}.xml"
    (run_dir / "sources").mkdir(parents=True, exist_ok=True)
    (run_dir / relative).write_text(page if isinstance(page, str) else "", encoding="utf-8")
    now = clock.now()
    paused_at = parse_helper_stamp(state.get("paused_at"))
    paused_s = (now - paused_at).total_seconds() if paused_at is not None else None
    record = {"phase": "resume", "result": result, "resumed_at": _stamp(now), "paused_s": paused_s,
              "anchor": anchor, "page_source_path": relative, "setup": setup}
    if detail:
        record["detail"] = detail
    if check:
        record["return_check"] = check
    _append_jsonl(run_dir / "author-steps.jsonl", record)
    if result == "blocked":
        state["resume_blocked"] = "screen_mismatch"
        state_path.write_text(json.dumps(state) + "\n", encoding="utf-8")
        print(json.dumps({"status": "paused", "resume": "blocked", "reason": "resume_blocked: screen_mismatch",
                          "detail": detail}))
        return PAUSED_EXIT
    state_path.unlink()
    print(json.dumps({"status": "resumed", "resume": result, "session_id": state.get("session_id"),
                      "spend_usd": state.get("spend_usd"), "turns": state.get("turns"), "paused_s": paused_s}))
    return 0


def _distinguishing(run_dir: Path, observe: dict | None) -> list[dict]:
    """An observe's rows that carry a name, label or value, read from its page source (AC-IB6.6)."""
    if observe is None:
        return []
    xml, reason = _page_xml(run_dir, observe)
    if reason:
        return []
    return [row for row in page_rows(xml) if any(row.get(key) for key in ("name", "label", "value"))]


def _pick_decision(rows: list[dict], answer: dict, lock: dict) -> tuple[dict, dict]:
    """The ask and the decision a person's lock answers: the picked decision of this prose step and word."""
    ask = next((row for row in rows if row.get("phase") == "ask" and row.get("ask_id") == answer.get("ask_id")), {})
    decisions = ask.get("decisions") or []
    for item in answer.get("answers") or []:
        at = item.get("position") if isinstance(item, dict) else None
        if type(at) is not int or not 0 <= at < len(decisions) or not isinstance(decisions[at], dict):
            continue
        decision = decisions[at]
        word = decision.get("word") if "word" in decision else decision.get("phrase")
        if _ref_key(decision.get("prose_ref")) == _ref_key(lock["prose_ref"]) and word == lock["word"]:
            return ask, decision
    return ask, {}


def _standing_locks(run_dir: Path, rows: list[dict]) -> list[dict]:
    """Locks that still stand, each with its line's evidence. A signed-form A or B answer that names a
    phrase is a person lock too.

    Which locks stand comes from _walk_locks. A trial, probe or shown lock is its observe line's `lock`
    entry. A person's pick is its ask_answer record (spec, the lock entry): the ask id and the cited observe."""
    found = []
    seen = set()

    def add(lock: dict) -> None:
        key = (_ref_key(lock.get("prose_ref")), _folded(str(lock.get("word") or "")))
        if not key[1] or key in seen:
            return
        seen.add(key)
        found.append(lock)

    for lock in _walk_locks(run_dir, rows):
        line = lock["line"]
        row = rows[line - 1] if type(line) is int else {}
        base = {"prose_ref": lock["prose_ref"], "word": lock["word"], "source": lock["source"],
                "row_identity": lock["row_identity"]}
        if row.get("phase") == "ask_answer":
            ask, decision = _pick_decision(rows, row, lock)
            # AC-AS9.6(f): the judging line of the act on the person's pick holds any rejected memory record.
            acted = [entry for later in rows[line:] for entry in later.get("lock") or []
                     if isinstance(entry, dict) and entry.get("source") == "person"
                     and (entry.get("prose_ref"), entry.get("word")) == (lock["prose_ref"], lock["word"])]
            add(dict(base, ask_id=ask.get("ask_id"), cited_observe_path=decision.get("cited_observe_path"),
                     confidence=None, line=line, rejected_record=acted[-1].get("rejected_record") if acted else None,
                     acted_line=acted[-1].get("act_line") if acted else None))
        else:
            add(dict(lock["record"] or base, line=line))
    for ask, answer in _answered_asks(rows):
        phrase = ask.get("phrase")
        if ask.get("form") != "decision" and answer.get("choice") in BINDING_CHOICES and isinstance(phrase, str) and phrase.strip():
            add({"prose_ref": ask.get("prose_step"), "word": phrase, "source": "person"})
    return found


def _memory_locks(run_dir: Path, rows: list[dict]) -> list[dict]:
    """AC-AS9.3(a): each standing lock as the locator memory takes it: its word, row identity, source and
    confidence, whether a memory hit ranked it, when it was made, and the rung of the act that tapped its row.

    A trial's or a probe's lock was made at its judging observe, a shown lock at its arrival observe, and a
    person's lock at the answer. A person's row that no act tapped has no rung."""
    found = []
    for lock in _standing_locks(run_dir, rows):
        line = lock.get("line")
        row = rows[line - 1] if type(line) is int and 1 <= line <= len(rows) else {}
        act_line = lock.get("acted_line") if lock.get("source") == "person" else lock.get("act_line")
        act = rows[act_line - 1] if type(act_line) is int and 1 <= act_line <= len(rows) else {}
        found.append({
            "prose_ref": lock.get("prose_ref"), "word": lock.get("word"), "row_identity": lock.get("row_identity"),
            "source": lock.get("source"), "confidence": lock.get("confidence"), "from_memory": lock.get("rank") == "memory",
            "locked_at": row.get("answered_at") if row.get("phase") == "ask_answer" else row.get("started_at"),
            "rung": act.get("authored_rung"),
        })
    return found


def _remember(run_dir: Path, locks: list[dict], status: str, seal_sha256) -> dict:
    """AC-AS9.3, AC-AS9.6: append one line to the locator memory for each of these locks: `kept` with the
    seal manifest's sha256 when the run is sealed, `rejected` with a null seal field when a review rejected
    the lock. A probe lock, a shown lock, a lock on the fragile rung and a row with no identity write no line
    (AC-AS9.5(b)).

    Returns what author-meta.json records: `memory_write_failed` with the first reason a line could not be
    written (AC-AS9.1(b)), and `memory_skipped: secret` for a line that holds a credential value or looks
    secret (AC-AS9.4). Neither changes the run's outcome."""
    from author_memory import append, lock_line

    scope = _memory_scope(run_dir)
    noted: dict = {}
    for lock in locks:
        line, _barred = lock_line(lock, app_id=scope["app_id"], platform=scope["platform"], build=scope["build"],
                                  run_id=scope["run_id"], seal_manifest_sha256=seal_sha256, status=status)
        if line is None:
            continue
        reason = append(scope["subjects_root"], line, is_secret=lambda text: _holds_env_value(run_dir, text))
        if reason == "secret":
            noted["memory_skipped"] = "secret"
        elif reason:
            noted.setdefault("memory_write_failed", reason)
    return noted


def _remember_run(run_dir: Path, status: str, seal_sha256, named: list[dict] | None = None) -> None:
    """Write a sealed or rejected run's locks to the locator memory, and record in author-meta.json what
    could not be written (AC-AS9.1(b), AC-AS9.4(b)).

    This runs after the run's outcome is written, so the outcome stands whatever happens here: an error is
    recorded as a write that failed, and the command still prints the outcome. `named` is a rejection's
    `rejected_locks`: only those locks are written. With none given, every standing lock is."""
    try:
        locks = _memory_locks(run_dir, _lines(run_dir / "author-steps.jsonl"))
        if named is not None:
            keys = {(_ref_key(lock.get("prose_ref")), _folded(str(lock.get("word") or ""))) for lock in named}
            locks = [lock for lock in locks if (_ref_key(lock["prose_ref"]), _folded(str(lock["word"] or ""))) in keys]
        noted = _remember(run_dir, locks, status, seal_sha256)
    except Exception as exc:  # noqa: BLE001 - AC-AS9.1(b): no error of the memory changes a run's outcome
        noted = {"memory_write_failed": f"error: {type(exc).__name__}"}
    if noted:
        path = run_dir / "author-meta.json"
        meta = json.loads(path.read_text(encoding="utf-8"))
        meta.update(noted)
        path.write_text(json.dumps(meta) + "\n", encoding="utf-8")


def _ask_has_lock(ask: dict, locks: list[dict]) -> bool:
    if ask.get("form") == "decision":
        return any(lock.get("ask_id") == ask.get("ask_id") for lock in locks)
    phrase = ask.get("phrase")
    if not isinstance(phrase, str) or not phrase.strip():
        return False
    key = (_ref_key(ask.get("prose_step")), _folded(phrase))
    return any((_ref_key(lock.get("prose_ref")), _folded(str(lock.get("word") or ""))) == key for lock in locks)


def _returns_of(rows: list[dict], probe: dict) -> list[dict]:
    """Return taps of this probe's detour, up to the next step's act."""
    try:
        start = next(index for index, row in enumerate(rows) if row is probe)
    except StopIteration:
        return []
    kept = _step_ids(rows)
    found = []
    for later in rows[start + 1:]:
        if id(later) in kept:
            break
        if later.get("helper") == "return":
            found.append(later)
        if later.get("return_check") == "passed":
            break
    return found


def _open_failed_words(rows: list[dict], locks: list[dict]) -> list[tuple]:
    """Prose step and word whose failed trials end with no lock."""
    standing = {(_ref_key(lock.get("prose_ref")), _folded(str(lock.get("word") or ""))) for lock in locks}
    found = []
    seen = set()
    for row in rows:
        if row.get("trial_result") != "failed":
            continue
        ref, word = row.get("prose_ref"), row.get("word")
        if word is None and type(row.get("act_line")) is int and 1 <= row["act_line"] <= len(rows):
            # The helper's own judging line names its act; the act line names the trial's prose step and word.
            word = rows[row["act_line"] - 1].get("trial_for")
        if isinstance(word, (list, tuple)) and len(word) == 2:
            ref, word = word
        if not isinstance(word, str) or not word.strip():
            continue
        key = (_ref_key(ref), _folded(word))
        if key in standing or key in seen:
            continue
        seen.add(key)
        found.append((ref, word))
    return found


INTAKE_REPORT_NAME = "intake-report.json"  # ADR 0026: written by the Author app's intake stage


def _earlier_firsts(run_dir: Path) -> list[dict]:
    """ADR 0026: the first candidate a passed earlier run gave for each prose step, from the run's intake report.
    The app kept only candidates whose locator it found in that run's files. A missing or unreadable report has none."""
    report, _unreadable = _load_meta(run_dir / INTAKE_REPORT_NAME)
    if not isinstance(report, dict) or report.get("schema_version") != 1:
        return []
    return [item for item in report.get("candidates") or []
            if isinstance(item, dict) and item.get("try_first") is True and item.get("run_passed") is True
            and isinstance(item.get("locator"), str) and item.get("locator") and isinstance(item.get("run_id"), str)]


def _earlier_match(firsts: list[dict], deviation: dict) -> str | None:
    """AC-26.9: the run id whose first candidate for the deviation's prose step is the tapped element: the locator is
    the element's id or screen text, or names one of them as a quoted value. None when no run's does."""
    names = [value for value in (deviation.get("id"), deviation.get("text")) if isinstance(value, str) and value]
    for item in firsts:
        if str(item.get("step")) != str(deviation.get("prose_ref")):
            continue
        locator = item["locator"]
        if any(locator == name or f"'{name}'" in locator or f'"{name}"' in locator for name in names):
            return item["run_id"]
    return None


def _review_items(run_dir: Path, rows: list[dict], ir: dict, route: dict, unproven: list[str]) -> list[dict]:
    """AC-IB6.1 (``CQ-IB5``): every R1-R5 item that holds. An empty list means the run seals with no review."""
    found: list[tuple[str, object, str, bool]] = []
    if route["prose_unnumbered"]:
        found.append(("R1", None, "the prose file has no numbered steps (prose_unnumbered)", False))
    for text in route["deviations"].get("asked", []):
        found.append(("R1", None, text, False))
    spans = _step_spans(rows)
    t2_steps = t2_answered_steps(rows)
    for step, span in zip(ir["steps"], spans):
        index = step.get("step_index")
        refs = step.get("prose_ref")
        if step.get("helper_kind"):
            # AC-IB6.4: the item names its helper kind, so the form offers "approved assist" only where it applies;
            # IB56: and the trigger stamp checked, without which no assist can stamp.
            # AC-AS14.1(c)(e): and the two marks that bar the assist choice, read from the run's own records.
            extra = {"helper_kind": step["helper_kind"],
                     "multi_action": multi_action_alert(_alerts_on(run_dir, span["own"]), span["act"].get("candidate_id")),
                     "t2_answered": index in t2_steps}
            if isinstance(step.get("assist_trigger"), dict):
                extra["assist_trigger"] = step["assist_trigger"]
            found.append(("R2", index, f"helper step ({step['helper_kind']})", True, extra))
        elif not refs:
            found.append(("R1", index, "a plan step no prose step names (added)", False))
        if step.get("low_confidence") is True:
            found.append(("R4", index, "the agent marked this step low_confidence", False))
        deadline = step.get("deadline_s")
        if isinstance(deadline, (int, float)) and not isinstance(deadline, bool) and deadline > DEFAULT_DEADLINE_S:
            found.append(("R4", index, f"arrival deadline {deadline} s is above {DEFAULT_DEADLINE_S} s (AC-IB1.5)", False))
        chosen = _candidate_by_id(span["own"], span["act"].get("candidate_id"))
        strongest = chosen.get("strongest_unique") if chosen else None
        rung = span["act"].get("authored_rung")
        if strongest in RUNG_RANK and rung in RUNG_RANK and RUNG_RANK[rung] < RUNG_RANK[strongest]:
            found.append(("R4", index, f"authored on {rung}, weaker than the unique {strongest}", False))
        # AC-AS8.7: a tap on the rung that finds an item only by its position is used, and flagged. A scroll
        # names a whole list and not one item, and replay misses a vision_crop selector, so neither raises one.
        if rung == FRAGILE_RUNG and span["act"].get("gesture") == "tap":
            found.append(("R4", index, f"authored on {rung}, which finds the item only by its position (fragile_rung)",
                          False, {"reason": "fragile_rung"}))
        for probe in span["probes"]:
            returns = [row.get("candidate_id") for row in _returns_of(rows, probe)]
            tail = f" return {', '.join(str(item) for item in returns)}" if returns else ""
            found.append(("R2", index, f"probe act on {probe.get('candidate_id')}{tail}", True))
    locks = _standing_locks(run_dir, rows)
    for lock in locks:
        # AC-AS8.6: the item names its lock, so the form offers keep or reject on it and a rejection can name it.
        found.append(("R3", lock.get("prose_ref"), f"lock {lock.get('source')} {lock.get('word')}", False,
                      {"lock": {key: lock.get(key) for key in ("prose_ref", "word", "source", "row_identity")}}))
    for ask, answer in _answered_asks(rows):
        if _ask_has_lock(ask, locks):
            continue
        how = answer.get("choice")
        if how is None:
            names = [item.get("answer") for item in answer.get("answers") or [] if isinstance(item, dict)]
            how = ",".join(str(name) for name in names)
        found.append(("R3", ask.get("step_index"), f"{ask['ask_id']} answered {how}", False))
    for ref, word in _open_failed_words(rows, locks):
        found.append(("R2", ref, f"failed trials of {word!r} on prose {ref} ended with no lock", False))
    earlier = _earlier_firsts(run_dir)
    for item in route.get("word_deviations") or []:
        # AC-AS8.12 (ADR 0025): one R2 per deviation. Approving the review accepts it; rejecting it fails the run.
        extra = {"deviation": item}
        if item.get("kind") == "element":
            summary = (f"deviation: {item.get('word')!r} (prose {item.get('prose_ref')}) is on no item; the step tapped "
                       f"{item.get('text')!r} (id {item.get('id')}, rung {item.get('rung')}) instead")
            # ADR 0026, AC-26.9: say when a passed earlier run's first candidate for the step is this element.
            match = _earlier_match(earlier, item)
            if match is not None:
                summary += f"; a passed earlier run, {match}, used the same item first"
                extra["earlier_run"] = match
        else:
            summary = (f"deviation: {item.get('word')!r} (prose {item.get('prose_ref')}) is on no item, and no step's "
                       f"act names prose {item.get('prose_ref')}")
        found.append(("R2", None, summary, False, extra))
    if unproven:
        found.append(("R4", ir["steps"][-1].get("step_index"),
                      f"terminal anchor unproven: {', '.join(unproven)} (AC-IB1.7)", False))
    if ir.get("setup_covers"):
        found.append(("R5", None, f"setup covers prose steps {ir['setup_covers']}", False))
    intake, unreadable = _load_meta(run_dir / "intake.json")
    try:
        recorded = (run_dir / INTAKE_APPROVED_NAME).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        recorded = ""
    if recorded == "":
        found.append(("R5", None, "no approved intake sha256 was recorded at the Glance", False))
    elif unreadable or approved_intake_sha256(intake) != recorded:
        found.append(("R5", None, "intake.json was edited after the Glance approved it", False))
    counts: dict[str, int] = {}
    items = []
    for trigger, index, summary, helper, *extra in sorted(found, key=lambda entry: entry[0]):
        counts[trigger] = counts.get(trigger, 0) + 1
        item = {"id": f"{trigger}-{counts[trigger]}", "trigger": trigger, "step_index": index,
                "summary": summary, "helper": helper}
        if extra:
            item.update(extra[0])
        items.append(item)
    return items


def _lock_exchange(rows: list[dict], lock: dict) -> dict | None:
    """AC-FA7.3: for a lock a person's answer set, what the review also shows: the agent's pick and reasoning
    from the ask, the answer texts of the exchange, the sentence of the reading that bound it, and how the lock
    was bound. None for every other lock."""
    line = lock.get("line")
    answer = rows[line - 1] if type(line) is int and 1 <= line <= len(rows) else {}
    if answer.get("phase") != "ask_answer":
        return None
    _ask, decision = _pick_decision(rows, answer, lock)
    exchange = [entry for entry in answer.get("exchange") or [] if isinstance(entry, dict)]
    # The reading's sentence is shown only where that reading bound the lock: a checked tap, or a confirm of
    # it. A button drops the reading, and its sentence is then not what the lock was bound on.
    said = [entry["line"] for entry in exchange
            if entry.get("by") == "agent" and entry.get("asked") is False and isinstance(entry.get("line"), str)
            ] if answer.get("bound_by") in ("checked_tap", "confirm", "agreed") else []
    return {"bound_by": answer.get("bound_by"), "pick": decision.get("pick"), "reasoning": decision.get("reasoning"),
            "confidence": decision.get("confidence"),
            "texts": [{"turn": entry.get("turn"), "text": entry["text"]} for entry in exchange if isinstance(entry.get("text"), str)],
            "summary": said[-1] if said else None}


def _taken_back(run_dir: Path, rows: list[dict]) -> list[dict]:
    """AC-AS8.3 (CQ-AS123): each failed step act, in the shape of a failed trial, with its prose step."""
    found = []
    for row in rows:
        line = row.get("act_line")
        if row.get("phase") != "observe" or row.get("act_result") != "failed" or type(line) is not int or not 1 <= line <= len(rows):
            continue
        act = rows[line - 1]
        found.append({
            "prose_ref": act.get("prose_ref"), "candidate_id": act.get("candidate_id"),
            "observe_path": (_act_observe(rows, line - 1) or {}).get("page_source_path"), "reason": act.get("reason"),
            "reason_withheld": act.get("reason_withheld"), "instruction": act.get("instruction"),
            "confidence": act.get("confidence"), "result": "failed", "outcome": row.get("act_outcome"),
        })
    return found


def _review_locks(run_dir: Path, rows: list[dict]) -> tuple[list[dict], list[dict], dict]:
    """AC-AS8.3: for each standing lock, what the review shows: its source, rank, reason and confidence, its
    candidate rows with the chosen and the untried, its trials with outcomes, and whether a step's act
    tapped it. Also the failed trials of each word that ends with no lock, and the screens they are on."""
    from author_walk import _on, candidates, own_words

    table = _start_table(run_dir)
    state = _walk_state(run_dir, rows)
    cache: dict = {}
    lines = {row.get("page_source_path"): line for line, row in enumerate(rows, start=1) if row.get("phase") == "observe"}
    screens: dict = {}

    def screen(path) -> list[dict]:
        line = lines.get(path)
        if line is None:
            return []
        observed = rows[line - 1]
        screens[path] = {"screenshot": observed.get("screenshot"), "screenshot_reason": observed.get("screenshot_reason")}
        return _line_rows(run_dir, rows, line, table, cache)

    def own_path(line: int):
        """The page source of the observe an act line was taken on."""
        return (_act_observe(rows, line - 1) or {}).get("page_source_path")

    # Table R5 wrong_tap: a leave tap a person called wrong is a failed trial, whatever its judging observe says.
    wrong_taps = {row.get("act_line") for row in rows if row.get("phase") == "ask_answer" and row.get("lock_withdrawn")}
    trials: dict = {}
    for line, act in enumerate(rows, start=1):
        named = act.get("trial_for") if act.get("phase") == "act" else None
        if not isinstance(named, (list, tuple)) or len(named) != 2:
            continue
        judged = next((row for row in rows[line:] if row.get("phase") == "observe" and row.get("act_line") == line
                       and row.get("trial_result") in ("failed", "worked")), None)
        if judged is None:
            continue
        path = own_path(line)
        screen(path)
        result, outcome = judged["trial_result"], judged.get("trial_outcome")
        if line in wrong_taps:
            result, outcome = "failed", "wrong_tap"
        trials.setdefault((_ref_key(named[0]), named[1]), []).append({
            "candidate_id": act.get("candidate_id"), "observe_path": path, "reason": act.get("reason"),
            "reason_withheld": act.get("reason_withheld"), "instruction": act.get("instruction"),
            "confidence": act.get("confidence"), "result": result, "outcome": outcome,
            "row_identity": act.get("row_identity"),
        })

    def shown(trial: dict) -> dict:
        return {key: value for key, value in trial.items() if key != "row_identity"}

    kept = _step_ids(rows)
    locks = []
    for lock in _standing_locks(run_dir, rows):
        ref, word, source = _ref_key(lock.get("prose_ref")), lock.get("word"), lock.get("source")
        key = (ref, word)
        act_line = lock.get("act_line") if type(lock.get("act_line")) is int and 1 <= lock["act_line"] <= len(rows) else None
        act = rows[act_line - 1] if act_line and source == "trial" else {}
        if source == "person":
            path = lock.get("cited_observe_path")
        elif source == "trial" and act_line:
            path = own_path(act_line)
        else:
            path = rows[lock["line"] - 1].get("page_source_path") if lock.get("line") else None
        on_screen = screen(path)
        identity = lock.get("row_identity")
        failed = [trial["row_identity"] for trial in trials.get(key, []) if trial["result"] == "failed"]
        several = source == "shown" and isinstance(identity, list)
        listed = []
        for rid in candidates(_on(state, on_screen), key) if on_screen else []:
            row = next(entry for entry in on_screen if entry["id"] == rid)
            if several:
                mark = "shown"
            elif list(rid) == identity:
                mark = "chosen"
            else:
                mark = "failed" if _json_value(rid) in failed else "untried"
            listed.append({"candidate_id": row["candidate_id"], "state": mark})
        own = type(ref) is int and key in own_words(state, ref)
        acted = None
        if own and not several:
            acted = any(id(row) in kept and _ref_key(row.get("prose_ref")) == ref and row.get("row_identity") == identity
                        for row in rows)
        answered = _lock_exchange(rows, lock) if source == "person" else None
        for entry in listed if answered else []:
            if entry["candidate_id"] == answered["pick"]:
                entry["agent_pick"] = True
        locks.append({
            "prose_ref": ref, "word": word, "source": source,
            "rank": (lock.get("rank") or ("instruction" if act.get("instruction") else "agent")) if source == "trial" else None,
            "reason": act.get("reason"), "reason_withheld": act.get("reason_withheld"), "instruction": act.get("instruction"),
            "confidence": lock.get("confidence"), "observe_path": path, "rows": listed,
            "trials": [shown(trial) for trial in trials.get(key, [])], "acted_on": acted,
            "memory_record": lock.get("memory_record"), "rejected_record": lock.get("rejected_record"),
            "ask_id": lock.get("ask_id"),
        })
        if answered:
            locks[-1]["answered"] = answered
    opened = [{"prose_ref": _ref_key(ref), "word": word,
               "trials": [shown(trial) for trial in trials.get((_ref_key(ref), word), []) if trial["result"] == "failed"]}
              for ref, word in _open_failed_words(rows, _standing_locks(run_dir, rows))]
    used = {lock["observe_path"] for lock in locks}
    used |= {trial["observe_path"] for item in [*locks, *opened] for trial in item["trials"]}
    return locks, opened, {path: note for path, note in screens.items() if path in used}


def _review_request(run_dir: Path, rows: list[dict], ir: dict, items: list[dict]) -> dict:
    """AC-IB6.6: every authored step beside its prose step, with rows before and after, the anchor, and
    each ask and answer. The form renders it; model text stays whole."""
    prose = _prose_of(run_dir) or {}
    answers = {ask["ask_id"]: answer for ask, answer in _answered_asks(rows)}
    asks: dict = {}
    for row in rows:
        if row.get("phase") == "ask" and row.get("form") == "decision":
            # AC-AS10.1(r): a decision-form ask has no top-level proposal or reason; read its decisions.
            answer = answers.get(row.get("ask_id")) or {}
            given = {item.get("position"): item for item in answer.get("answers") or [] if isinstance(item, dict)}
            asks.setdefault(row.get("step_index"), []).append({
                "ask_id": row.get("ask_id"), "form": "decision", "bound_by": answer.get("bound_by"),
                "exchange": answer.get("exchange") or [],
                "decisions": [{"phrase": decision.get("phrase"), "prose_ref": decision.get("prose_ref"),
                               "cause": decision.get("cause"), "reasoning": decision.get("reasoning"),
                               "pick": decision.get("pick"), "confidence": decision.get("confidence"),
                               "answer": (given.get(position) or {}).get("answer"),
                               "read": (given.get(position) or {}).get("read") is True}
                              for position, decision in enumerate(row.get("decisions") or []) if isinstance(decision, dict)],
            })
        elif row.get("phase") == "ask":
            answer = answers.get(row.get("ask_id")) or {}
            asks.setdefault(row.get("step_index"), []).append({
                "ask_id": row.get("ask_id"), "proposal": row.get("proposal"), "reason": row.get("reason"),
                "answer": {key: answer[key] for key in ("choice", "picked_row", "free_text") if key in answer} or None,
                "bound_by": answer.get("bound_by"), "exchange": answer.get("exchange") or [],
            })
    named = set()
    steps = []
    taken_back = _taken_back(run_dir, rows)
    for step, span in zip(ir["steps"], _step_spans(rows)):
        refs = [str(ref) for ref in step.get("prose_ref") or []] if isinstance(step.get("prose_ref"), list) else []
        named.update(refs)
        mine = [item for item in taken_back if str(item["prose_ref"]) in refs]
        taken_back = [item for item in taken_back if item not in mine]
        steps.append({
            "step_index": step.get("step_index"),
            "taken_back": mine,
            "prose": [{"ref": ref, "text": prose.get(ref, "")} for ref in refs],
            "authored": step,
            "arrival_query": step.get("arrival_query"),
            "rows_before": _distinguishing(run_dir, span["own"]),
            "rows_after": _distinguishing(run_dir, span["after"][-1] if span["after"] else None),
            "asks": asks.get(step.get("step_index"), []),
        })
    intake = _load_meta(run_dir / "intake.json")[0] or {}
    locks, open_words, screens = _review_locks(run_dir, rows)
    shots = {row.get("page_source_path"): row for row in rows if row.get("phase") == "observe"}
    for item in _taken_back(run_dir, rows):
        shot = shots.get(item["observe_path"])
        if shot is not None:
            screens.setdefault(item["observe_path"], {key: shot.get(key) for key in ("screenshot", "screenshot_reason")})
    return {
        "run_id": intake.get("run_id") or run_dir.name,
        "items": items,
        "steps": steps,
        "prose_unnamed": [{"ref": key, "text": text} for key, text in prose.items() if key not in named],
        "word_table": _start_table(run_dir),
        "locks": locks,
        "open_words": open_words,
        # A failed step act whose prose step no plan step names.
        "taken_back": taken_back,
        "screens": screens,
        # AC-FA7.3: the run's kept words, once.
        "kept_words": _kept_words(rows),
    }


def _open_review(run_dir: Path, start) -> tuple[str | None, str | None]:
    from author_forms import start_form

    state, reason = (start or start_form)(run_dir, "review")
    return (state or {}).get("url"), reason


def review_open(run_dir, *, start=None) -> int:
    """Serve the review form again for a run awaiting review (for example after a restart)."""
    run_dir = Path(run_dir)
    meta, unreadable = _load_meta(run_dir / "author-meta.json")
    if unreadable or meta.get("status") != "awaiting_review":
        return _refused("not_awaiting_review")
    url, reason = _open_review(run_dir, start)
    if reason:
        return _refused(reason)
    print(json.dumps({"status": "awaiting_review", "url": url}))
    return 0


def _ir_has_assist(run_dir: Path) -> bool:
    ir = _load_meta(run_dir / "author-ir.json")[0] or {}
    steps = ir.get("steps") if isinstance(ir.get("steps"), list) else []
    return any(isinstance(step, dict) and step.get("kind") == "assist" for step in steps)


def _restamp(run_dir: Path) -> str | None:
    """Run ``author_stamp.stamp`` again, with the intake's login profile, now that a bound approval keeps a
    helper step as an assist. Returns its refusal reason, or None. On a refusal stamp writes nothing."""
    import contextlib
    import io

    from author_stamp import stamp

    intake = _load_meta(run_dir / "intake.json")[0] or {}
    target = intake.get("target") if isinstance(intake.get("target"), dict) else {}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = stamp(run_dir, profile=target.get("login_profile") or None)
    if code == 0:
        return None
    lines = buf.getvalue().strip().splitlines()
    try:
        return json.loads(lines[-1]).get("reason") or "stamp"
    except (IndexError, json.JSONDecodeError, AttributeError):
        return "stamp"


def review_status(run_dir, *, ledger=None, clock=None) -> int:
    """AC-IB6.2-AC-IB6.4: apply a bound review decision. The model never sees or makes it (AC-IB6.7).

    No decision yet is ``pending`` (exit 0, never a failure). A decision that fails AC-IB6.2 or AC-IB6.3 is
    rejected and set aside; the run stays ``awaiting_review``. Approve seals with the review; reject and
    "prevent in setup" end ``attempted_and_failed``.
    """
    from author_forms import bound_answer, form_paths, rejected_locks, review_answer_reason, set_aside

    run_dir = Path(run_dir)
    meta_path = run_dir / "author-meta.json"
    meta, unreadable = _load_meta(meta_path)
    if unreadable or meta.get("status") != "awaiting_review":
        return _refused("not_awaiting_review")
    paths = form_paths(run_dir, "review")
    request, request_unreadable = _load_meta(paths["request"])
    if request_unreadable or not request:
        return _refused("review_request_unreadable")
    answer, reason = bound_answer(paths)
    if reason:
        set_aside(paths)
        return _refused(reason, status="awaiting_review")
    if answer is None:
        print(json.dumps({"status": "pending", "url": meta.get("review_url")}))
        return 0
    field = review_answer_reason(request, answer)
    if field:
        set_aside(paths)
        return _refused(field, status="awaiting_review")
    decision = answer["decision"]
    if decision == "approve" and (ledger is None or str(ledger) == ""):
        return _refused("ledger_missing", status="awaiting_review")
    if decision == "approve" and (ASSIST_DECISION in (answer.get("decisions") or {}).values() or _ir_has_assist(run_dir)):
        # AC-IB6.4, AC-IB9.1: stamp the approved assists before the seal, so what replays is what was reviewed.
        # An IR that already holds an assist is stamped again too: an earlier stamp may have read an answer
        # this one replaced.
        reason = _restamp(run_dir)
        if reason:
            set_aside(paths)
            return _refused(reason, status="awaiting_review")
        meta, unreadable = _load_meta(meta_path)
        if unreadable:
            return _refused("meta_unreadable", status="awaiting_review")
    clock = clock or _SystemClock()
    # AC-AS8.6(c): the record names each lock the review set to reject. The list is empty when none is set.
    record = {"phase": "review_decision", "decision": decision, "reviewer": answer.get("reviewer"),
              "decided_at": answer.get("answered_at"), "token_sha256": answer.get("token_sha256"),
              "rejected_locks": rejected_locks(request, answer)}
    if decision == "approve":
        review = {key: answer.get(key) for key in ("reviewer", "token_sha256", "decisions", "justification")}
        review.update(decided_at=answer.get("answered_at"), items=request.get("items"))
        sealed_at = _stamp(clock.now())
        sealed, reason = seal_manifest(run_dir, review, sealed_at=sealed_at)
        if reason:
            return _refused(reason, status="awaiting_review")
        line, reason = ledger_append(Path(ledger), sealed)
        if reason:
            (run_dir / SEAL_MANIFEST).unlink(missing_ok=True)
            return _refused(reason, status="awaiting_review")
        _append_jsonl(run_dir / "author-steps.jsonl", record)
        meta.update(status="authored", review=review, seal={
            "manifest_sha256": line["manifest_sha256"], "sealed_at": line["sealed_at"],
            "ledger_prev_sha256": line["prev_sha256"],
            "review": {"reviewer": review["reviewer"], "token_sha256": review["token_sha256"]},
        })
        meta["steps_sha256"] = hashlib.sha256((run_dir / "author-steps.jsonl").read_bytes()).hexdigest()
        meta_path.write_text(json.dumps(meta) + "\n", encoding="utf-8")
        # AC-AS13.3: the views again, now that the decision is applied. They are outside the seal.
        derive_views(run_dir)
        # AC-AS9.3: the run is sealed and the review kept every lock, so each is remembered.
        _remember_run(run_dir, "kept", line["manifest_sha256"])
        print(json.dumps({"status": "authored", "review": "approved", "manifest_sha256": line["manifest_sha256"]}))
        return 0
    _append_jsonl(run_dir / "author-steps.jsonl", record)
    reason = (f"review_rejected: {answer['reason']}" if decision == "reject"
              else f"review_returned: prevent_in_setup: {answer['note']}")
    # _write_failed writes the views again (AC-AS13.3: a rejection is a review decision too).
    _write_failed(run_dir, reason)
    # AC-AS9.6: a rejection remembers each lock it named as rejected. A rejection that names none, and
    # "prevent in setup", write nothing (AC-AS9.3(c)).
    if record["rejected_locks"]:
        _remember_run(run_dir, "rejected", None, record["rejected_locks"])
    print(json.dumps({"status": "attempted_and_failed", "failure_reason": reason}))
    return 0


def _blank_measure() -> dict:
    return {
        "phases_status": "not_recorded",
        "observe_s": None,
        "act_s": None,
        "settle_s": None,
        "candidate_count": None,
        "ambiguous_count": None,
        "page_source_s": None,
        "polls_completed": None,
        "deadline_hit": None,
        "committed": None,
        "script_loc": None,
        "replay_imports_author_helper": None,
        "official_seconds": None,
        "evidence_gaps": None,
        "terminal_signal_defined": None,
    }


def _verdict_fields(run_dir: Path) -> dict:
    path = run_dir / "verdict.json"
    fields = {
        "official_seconds": None,
        "evidence_gaps": None,
        "terminal_signal_defined": None,
        "window_status": None,
    }
    if not path.is_file():
        return fields
    try:
        verdict = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return fields
    if not isinstance(verdict, dict):
        return fields
    window = verdict.get("authoring_window") if isinstance(verdict.get("authoring_window"), dict) else {}
    status = window.get("status")
    if isinstance(status, str) and status:
        fields["window_status"] = status
    if status == "ok":
        fields["official_seconds"] = window.get("seconds")
    if "evidence_gaps" in verdict:
        fields["evidence_gaps"] = verdict["evidence_gaps"]
    if "terminal_signal_defined" in verdict:
        fields["terminal_signal_defined"] = verdict["terminal_signal_defined"]
    return fields


def _sum_key(rows: list[dict], key: str, phase: str | None = None) -> float:
    total = 0.0
    for row in rows:
        if phase is not None and row.get("phase") != phase:
            continue
        value = row.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        total += float(value)
    return total


def _sha_file(path: Path | None):
    if path is None or not path.is_file():
        return None
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _read_meta(run_dir: Path) -> dict:
    path = run_dir / "author-meta.json"
    if not path.is_file():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    if isinstance(loaded, dict):
        return loaded
    return {}


def _script_file(run_dir: Path, meta: dict) -> Path | None:
    name = meta.get("script_path")
    if not isinstance(name, str) or name != Path(name).name or not name.endswith(".py"):
        return None
    if name.casefold() == "replay_runtime.py":
        return None
    candidate = run_dir / name
    if candidate.is_file():
        return candidate
    return None


def _prose_sha(run_dir: Path):
    path = run_dir / "intake.json"
    if not path.is_file():
        return None
    try:
        intake = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(intake, dict):
        return None
    source = intake.get("test_source")
    if not isinstance(source, dict) or source.get("kind") != "prose":
        return None
    prose = source.get("path")
    if not isinstance(prose, str) or prose == "":
        return None
    return _sha_file(Path(prose))


def _identity_fields(run_dir: Path, earlier_script_hashes) -> dict:
    meta = _read_meta(run_dir)
    script = _script_file(run_dir, meta)
    script_sha = _sha_file(script)
    ir_sha = _sha_file(run_dir / "author-ir.json")
    runtime_sha = _sha_file(run_dir / "replay_runtime.py")
    login = meta.get("login_profile_sha256")
    if not isinstance(login, str):
        login = None
    carried = meta.get("carried_from")
    carried_present = "carried_from" in meta and carried not in (None, "")
    if carried_present:
        produced = "carry"
    elif (
        meta.get("script_stamped_by") == "author_stamp"
        and isinstance(meta.get("script_sha256"), str)
        and script_sha == meta.get("script_sha256")
        and isinstance(meta.get("ir_sha256"), str)
        and ir_sha == meta.get("ir_sha256")
    ):
        produced = "stamp"
    else:
        produced = "unknown"
    pin = False
    if isinstance(carried, dict):
        prose_sha = _prose_sha(run_dir)
        pin = (
            prose_sha is not None
            and runtime_sha is not None
            and script_sha is not None
            and carried.get("prose_sha256") == prose_sha
            and carried.get("runtime_sha256") == runtime_sha
            and carried.get("script_sha256") == script_sha
        )
    if earlier_script_hashes is None:
        informal = None
    else:
        informal = (not carried_present) and script_sha is not None and script_sha in earlier_script_hashes
    return {
        "script_sha256": script_sha,
        "ir_sha256": ir_sha,
        "login_profile_sha256": login,
        "script_produced_by": produced,
        "carry_pin_complete": pin,
        "informal_copy": informal,
    }


def measure_authoring(run_dir, earlier_script_hashes=None) -> dict:
    """Phase sums from author-steps.jsonl when its sha256 matches author-meta.

    A missing, unreadable, or mismatched log returns null phase fields. It does
    not substitute author-meta.duration_s and it does not substitute 0.
    Official seconds stay the verdict window when that window is ok.
    """
    run_dir = Path(run_dir)
    result = _blank_measure()
    result.update(_verdict_fields(run_dir))
    result.update(_identity_fields(run_dir, earlier_script_hashes))
    path = run_dir / "author-steps.jsonl"
    try:
        if not path.is_file():
            return result
        raw = path.read_bytes()
        rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return result
    meta_path = run_dir / "author-meta.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return result
    if not isinstance(meta, dict) or meta.get("steps_sha256") != hashlib.sha256(raw).hexdigest():
        return result
    scripts = [item for item in sorted(run_dir.glob("*.py")) if item.name != "replay_runtime.py"]
    script_text = "".join(item.read_text(encoding="utf-8") for item in scripts)
    committed = [
        {
            "candidate_id": row.get("candidate_id"),
            "authored_rung": row.get("authored_rung"),
            "match_count": row.get("match_count"),
        }
        for row in rows
        if row.get("phase") == "act" and row.get("committed") is True
    ]
    result.update(
        {
            "phases_status": "ok",
            "observe_s": _sum_key(rows, "duration_s", "observe"),
            "act_s": _sum_key(rows, "duration_s", "act"),
            "settle_s": _sum_key(rows, "settle_wait_s", "act"),
            "candidate_count": _sum_key(rows, "candidate_count"),
            "ambiguous_count": _sum_key(rows, "ambiguous_count"),
            "page_source_s": _sum_key(rows, "page_source_s"),
            "polls_completed": _sum_key(rows, "polls_completed"),
            "deadline_hit": sum(1 for row in rows if row.get("deadline_hit") is True),
            "committed": committed,
            "script_loc": sum(len(item.read_text(encoding="utf-8").splitlines()) for item in scripts),
            "replay_imports_author_helper": "author_observe_act" in script_text,
        }
    )
    return result


class AppiumTransport:
    """Live session for the CLI. Selftests pass a fake and never construct this.

    Boot is a subprocess of the subjects venv, and it uses author_boot_script,
    which does not quit. A dead socket is a connection error, not an empty screen.
    """

    def __init__(self, run_dir) -> None:
        self.run_dir = Path(run_dir)
        self.session_id: str | None = None

    def _target(self) -> dict:
        intake = json.loads((self.run_dir / "intake.json").read_text(encoding="utf-8"))
        return intake["target"]

    def _session_url(self, session_id: str) -> str:
        return self._target()["appium_url"].rstrip("/") + f"/session/{session_id}"

    def answers(self, session_id: str) -> bool:
        try:
            with urllib.request.urlopen(self._session_url(session_id) + "/source", timeout=5) as resp:
                ok = resp.status == 200
        except (urllib.error.URLError, TimeoutError, OSError):
            return False
        if ok:
            self.session_id = session_id
        return ok

    def boot(self, caps: dict, script: str) -> str:
        python = wda_derived_path(self.run_dir).parents[2] / "toolchains" / "appium-venv" / "bin" / "python"
        proc = subprocess.run([str(python), "-B", "-c", script], capture_output=True, text=True, timeout=BOOT_WAIT_S)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "boot failed").strip()
            raise RuntimeError(detail[:300])
        lines = [line for line in proc.stdout.splitlines() if line.strip()]
        if not lines:
            raise RuntimeError("boot probe produced no stdout")
        info = json.loads(lines[-1])
        self.session_id = info["session_id"]
        return self.session_id

    def fetch_source(self, session_id: str) -> str:
        with urllib.request.urlopen(self._session_url(session_id) + "/source", timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        return payload["value"]

    def screenshot(self, session_id: str) -> bytes:
        """The device's screenshot as PNG bytes (W3C GET /session/{id}/screenshot, base64 in "value")."""
        with urllib.request.urlopen(self._session_url(session_id) + "/screenshot", timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        value = payload.get("value") if isinstance(payload, dict) else None
        if not isinstance(value, str):
            raise RuntimeError("the screenshot call returned no picture")
        return base64.b64decode(value, validate=True)

    def quit(self, session_id: str) -> None:
        request = urllib.request.Request(self._session_url(session_id), method="DELETE")
        urllib.request.urlopen(request, timeout=20).read()

    # Pause between the focusing tap and the active-element lookup when a typed
    # step has no id or text lookup. Selftests set it to 0.
    type_focus_settle_s = 0.5

    def _call(self, method: str, path: str, body: dict | None = None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            self._session_url(self.session_id) + path,
            data=data,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        with urllib.request.urlopen(request, timeout=20) as resp:
            raw = resp.read()
        if not raw:
            return None
        return json.loads(raw.decode("utf-8")).get("value")

    @staticmethod
    def _element_id(value) -> str:
        if isinstance(value, dict):
            for key in ("element-6066-11e4-a52e-4f735466cecf", "ELEMENT"):
                if isinstance(value.get(key), str) and value[key]:
                    return value[key]
        raise RuntimeError("element lookup returned no element id")

    def _tap(self, bounds: dict) -> None:
        x = int(round(bounds["x"] + bounds["width"] / 2))
        y = int(round(bounds["y"] + bounds["height"] / 2))
        pointer = {
            "type": "pointer",
            "id": "finger1",
            "parameters": {"pointerType": "touch"},
            "actions": [
                {"type": "pointerMove", "duration": 0, "x": x, "y": y},
                {"type": "pointerDown", "button": 0},
                {"type": "pause", "duration": 80},
                {"type": "pointerUp", "button": 0},
            ],
        }
        self._call("POST", "/actions", {"actions": [pointer]})

    def perform(self, kind: str, bounds: dict, text: str | None = None, locator: tuple[str, str] | None = None) -> None:
        """Tap is one pointer-only actions request. Scroll is one drag over `bounds`, the visible part of its row.

        Type follows replay (author_stamp.perform_step): find the element by the
        committed rung and set its value, which focuses it first. Keys are never
        sent in the same actions request as the tap: input sources in one
        request tick together, so the keys raced the focusing tap and the text
        never landed. Without an id or text lookup, type taps the bounds,
        waits, and sets the value of the focused element.
        """
        if not self.session_id:
            raise RuntimeError("act has no live session")
        if kind == "scroll":
            self._call("POST", "/execute/sync", {"script": SCROLL_SCRIPT, "args": [scroll_drag(bounds)]})
            return
        if kind != "type" or not text:
            self._tap(bounds)
            return
        if locator is not None:
            using, value = locator
            element = self._element_id(self._call("POST", "/element", {"using": using, "value": value}))
        else:
            self._tap(bounds)
            if self.type_focus_settle_s > 0:
                time.sleep(self.type_focus_settle_s)
            element = self._element_id(self._call("GET", "/element/active"))
        self._call("POST", f"/element/{element}/value", {"text": text, "value": list(text)})


def _probe_for_arg(text: str) -> list:
    """`--probe-for=<JSON pair>`: a prose step (an integer from 1, or "E") and a word."""
    try:
        pair = json.loads(text)
    except json.JSONDecodeError as exc:
        raise argparse.ArgumentTypeError("probe_for is a JSON pair: a prose step and a word") from exc
    if not isinstance(pair, list) or len(pair) != 2 or not isinstance(pair[1], str) or pair[1] == "":
        raise argparse.ArgumentTypeError("probe_for is a JSON pair: a prose step and a word")
    step = pair[0]
    if isinstance(step, str) and step.isdigit():
        step = int(step)
    if not (step == "E" or (type(step) is int and step >= 1)):
        raise argparse.ArgumentTypeError("probe_for's prose step is an integer from 1, or E")
    return [step, pair[1]]


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if any(_looks_secret(item) for item in raw):
        # The reason names no argument, so the value is not echoed.
        print(json.dumps({"refused": "an argument looks like a secret; pass a key name in text_env instead"}))
        return 2
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    observe = sub.add_parser("observe")
    observe.add_argument("--run-dir", required=True)
    observe.add_argument("--step-index", type=int, required=True)
    observe.add_argument("--xml", default=None)
    observe.add_argument("--snapshot-max-depth", type=int, default=None)
    observe.add_argument("--snapshot-max-children", type=int, default=None)
    observe.add_argument("--use-first-match", action="store_true")
    act = sub.add_parser("act")
    act.add_argument("--run-dir", required=True)
    act.add_argument("--step-index", type=int, required=True)
    act.add_argument("--candidate-id", required=True)
    act.add_argument("--rung", required=True)
    act.add_argument("--gesture", action="append", required=True)
    text_source = act.add_mutually_exclusive_group()
    text_source.add_argument("--text", default=None)
    text_source.add_argument("--text-env", default=None)
    act.add_argument("--min-polls", type=int, default=None)
    act.add_argument("--deadline-s", type=float, default=None)
    act.add_argument("--vision-crop", default=None)
    act.add_argument("--completion-claim", action="store_true")
    act.add_argument("--finished-query", default=None)
    act.add_argument("--in-progress-query", default=None)
    act.add_argument("--expected-count", type=int, default=None)
    act.add_argument("--end-state-block-query", default=None)
    act.add_argument("--write-claim", action="store_true")
    act.add_argument("--server-check", default=None)
    act.add_argument("--probe", action="store_true", help="evidence for an ask; never a plan step (AC-IB5.4)")
    act.add_argument("--prose-ref", type=int, default=None)
    act.add_argument("--helper", choices=("dismiss", "unplanned_screen", "wait", "probe", "return"), default=None)
    act.add_argument("--probe-for", type=_probe_for_arg, default=None, metavar='["STEP","WORD"]',
                     help="one argv item, --probe-for=<JSON pair>, so a word that starts with - is not an option")
    act.add_argument("--expect", choices=("leave", "stay"), default=None)
    act.add_argument("--confidence", type=float, default=None)
    act.add_argument("--free-text", choices=("-",), default=None, help="read {reason, instruction} as one JSON object on stdin")
    done = sub.add_parser("finalize")
    done.add_argument("--run-dir", required=True)
    done.add_argument("--agent", default=None)
    done.add_argument("--model", default=None)
    done.add_argument("--ledger", default=None, help="the provenance ledger: {{subjects_root}}/ledger/authored.jsonl")
    opened = sub.add_parser("ask-open")
    opened.add_argument("--run-dir", required=True)
    opened.add_argument("--step-index", type=int, required=True)
    opened.add_argument("--proposal", required=True, help="a JSON file in the run folder")
    opened.add_argument("--tool-use-id", default=None, help="arm C: deferred_tool_use.id")
    opened.add_argument("--tool-name", default=None, help="arm C: deferred_tool_use.name")
    for parser_ in (opened,):
        parser_.add_argument("--arm", choices=("A", "B", "C"), default=None)
        parser_.add_argument("--session-id", default=None)
        parser_.add_argument("--spend-usd", type=float, default=None)
        parser_.add_argument("--turns", type=int, default=None)
    paused = sub.add_parser("pause")
    paused.add_argument("--run-dir", required=True)
    paused.add_argument("--open-kind", choices=("ask", "review"), required=True)
    paused.add_argument("--open-id", default=None)
    paused.add_argument("--arm", choices=("A", "B", "C"), default=None)
    paused.add_argument("--session-id", default=None)
    paused.add_argument("--spend-usd", type=float, default=None)
    paused.add_argument("--turns", type=int, default=None)
    paused.add_argument("--tool-use-id", default=None, help="arm C: the paused call's deferred_tool_use.id, to write it again")
    paused.add_argument("--tool-name", default=None, help="arm C: deferred_tool_use.name")
    paused.add_argument("--proposal", default=None, help="arm C: the file in the run folder that holds deferred_tool_use.input")
    resumed = sub.add_parser("resume")
    resumed.add_argument("--run-dir", required=True)
    waited = sub.add_parser("ask-wait")
    waited.add_argument("--run-dir", required=True)
    waited.add_argument("--ask-id", required=True)
    waited.add_argument("--slice-s", type=float, default=50.0)
    status = sub.add_parser("ask-status")
    status.add_argument("--run-dir", required=True)
    keyed = status.add_mutually_exclusive_group(required=True)
    keyed.add_argument("--ask-id")
    keyed.add_argument("--input", choices=("-",), help="read the raw tool input on stdin (arm C)")
    read = sub.add_parser("read-answer")
    read.add_argument("--run-dir", required=True)
    read.add_argument("--ask-id", required=True)
    read.add_argument("--reading", required=True, choices=("-",), help="read the reading, as JSON, on stdin")
    reviewed = sub.add_parser("review-open")
    reviewed.add_argument("--run-dir", required=True)
    decided = sub.add_parser("review-status")
    decided.add_argument("--run-dir", required=True)
    decided.add_argument("--ledger", default=None, help="the provenance ledger: {{subjects_root}}/ledger/authored.jsonl")
    sub.add_parser("selftest")
    started = sub.add_parser("start-record")
    started.add_argument("--run-dir", required=True)
    args = parser.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    if args.cmd == "start-record":
        return write_start_record(args.run_dir)
    if args.cmd == "ask-open":
        return ask_open(args.run_dir, args.step_index, args.proposal, transport=AppiumTransport(args.run_dir),
                        arm=args.arm, session_id=args.session_id, spend_usd=args.spend_usd, turns=args.turns,
                        tool_use_id=args.tool_use_id, tool_name=args.tool_name)
    if args.cmd == "review-open":
        return review_open(args.run_dir)
    if args.cmd == "review-status":
        return review_status(args.run_dir, ledger=args.ledger)
    if args.cmd == "pause":
        deferred = None
        if args.tool_use_id is not None:
            # FA71: `resume` removes pause-state.json, so a pause that follows it is told the paused call again.
            deferred = _deferred_call(Path(args.run_dir), args.tool_use_id, args.tool_name, args.proposal)
            if deferred is None:
                return _refused("deferred_call_unreadable")
        state = pause(args.run_dir, open_kind=args.open_kind, open_id=args.open_id, arm=args.arm,
                      session_id=args.session_id, spend_usd=args.spend_usd, turns=args.turns,
                      transport=AppiumTransport(args.run_dir), deferred=deferred)
        print(json.dumps(state))
        return 0
    if args.cmd == "resume":
        return resume(args.run_dir, transport=AppiumTransport(args.run_dir))
    if args.cmd == "ask-wait":
        return ask_wait(args.run_dir, args.ask_id, args.slice_s)
    if args.cmd == "ask-status":
        if args.input == "-":
            return ask_status_input(args.run_dir, sys.stdin.read())
        return ask_status(args.run_dir, args.ask_id)
    if args.cmd == "read-answer":
        # AC-FA5.3: the reading quotes the person's words, so it travels on stdin, never on argv.
        return read_answer(args.run_dir, args.ask_id, sys.stdin.read())
    if args.cmd == "observe":
        return run_observe(
            args.run_dir,
            args.step_index,
            xml_path=args.xml,
            settings=_settings_from_args(args),
            transport=None if args.xml else AppiumTransport(args.run_dir),
        )
    if args.cmd == "act":
        from author_stamp import DEADLINE_RANGE_S

        low, high = DEADLINE_RANGE_S
        if args.deadline_s is not None and not low <= args.deadline_s <= high:
            # The plan's range (AC-IB1.5). A NaN compares false, so it is refused here too.
            print(json.dumps({"refused": f"deadline_s must be a number from {low} to {high}"}))
            return 2
        gestures = args.gesture
        reason = instruction = None
        if args.free_text == "-":
            try:
                body = json.loads(sys.stdin.read() or "{}")
            except json.JSONDecodeError:
                print(json.dumps({"refused": "free_text_unreadable"}))
                return 2
            if not isinstance(body, dict):
                print(json.dumps({"refused": "free_text_unreadable"}))
                return 2
            reason = body.get("reason") if isinstance(body.get("reason"), str) else None
            instruction = body.get("instruction") if isinstance(body.get("instruction"), str) else None
        if args.prose_ref is not None:
            # AC-AS10.1(d): an act for a prose step declares its effect, its confidence and a one-line reason.
            one_line = isinstance(reason, str) and reason.strip() != "" and len(reason.splitlines()) == 1
            missing = [name for name, given in (("expect", args.expect is not None), ("confidence", args.confidence is not None),
                                                ("reason", one_line)) if not given]
            if missing:
                print(json.dumps({"refused": "act_fields", "fields": missing, "next": "fix_call",
                                  "sentence": "Repeat the call with the field put right."}))
                return 2
        probe_for = args.probe_for
        return run_act(
            args.run_dir,
            args.step_index,
            candidate_id=args.candidate_id,
            authored_rung=args.rung,
            gesture=gestures[0] if len(gestures) == 1 else gestures,
            text=args.text,
            text_env=args.text_env,
            min_polls=args.min_polls,
            deadline_s=args.deadline_s,
            vision_crop=args.vision_crop,
            completion_claim=args.completion_claim,
            finished_query=args.finished_query,
            in_progress_query=args.in_progress_query,
            expected_count=args.expected_count,
            end_state_block_query=args.end_state_block_query,
            write_claim=args.write_claim,
            server_check=args.server_check,
            probe=args.probe,
            prose_ref=args.prose_ref,
            helper=args.helper,
            probe_for=probe_for,
            expect=args.expect,
            confidence=args.confidence,
            reason=reason,
            instruction=instruction,
            transport=AppiumTransport(args.run_dir),
        )
    if args.cmd == "finalize":
        return finalize(args.run_dir, agent=args.agent, model=args.model, ledger=args.ledger)
    return 2


def _expect(cond: bool, msg: str) -> None:
    if not cond:
        print(f"[FAIL] {msg}", file=sys.stderr)
        raise AssertionError(msg)


class _Clock:
    def __init__(self) -> None:
        self.mono = 0.0
        self.wall = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)

    def monotonic(self) -> float:
        return self.mono

    def now(self) -> datetime:
        return self.wall

    def sleep(self, seconds: float) -> None:
        self.mono += seconds
        self.wall += timedelta(seconds=seconds)


class _Boom:
    def __init__(self) -> None:
        self.calls = 0

    def fetch_source(self) -> str:
        self.calls += 1
        raise AssertionError("socket opened")


def _lines(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _aware(stamp: str) -> datetime:
    text = stamp[:-1] + "+00:00" if stamp.endswith("Z") else stamp
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise ValueError(stamp)
    return parsed


class _Sink:
    def __init__(self) -> None:
        self.gestures: list[dict] = []
        self.locators: list = []

    def perform(self, kind: str, bounds: dict, text: str | None = None, locator=None) -> None:
        self.gestures.append({"gesture": kind, "bounds": dict(bounds)})
        self.locators.append(locator)


class _FakeHTTP:
    """Stands in for urllib.request.urlopen so AppiumTransport.perform can be
    checked without a socket. Records method, path and JSON body per request."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def __call__(self, request, timeout=None):
        body = request.data
        path = request.full_url.split("/session/", 1)[1].split("/", 1)
        self.calls.append(
            {
                "method": request.get_method(),
                "path": "/" + (path[1] if len(path) > 1 else ""),
                "body": json.loads(body.decode("utf-8")) if body else None,
            }
        )
        value = None
        if self.calls[-1]["path"] == "/element" or self.calls[-1]["path"] == "/element/active":
            value = {"element-6066-11e4-a52e-4f735466cecf": "E1"}
        payload = json.dumps({"value": value}).encode("utf-8")

        class _Resp:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return payload

        return _Resp()


def _selftest_type_transport() -> None:
    """D0: type must not send keys in the tap's actions request (AC: typed
    text lands); id and text rungs use replay's element lookup."""
    row = {"node_id": "usernameField", "text": "Username"}
    _expect(_type_locator(row, "id") == ("accessibility id", "usernameField"), "id rung must look up by accessibility id")
    _expect(
        _type_locator(row, "text") == ("-ios predicate string", 'label == "Username"'),
        "text rung must look up by replay's label predicate",
    )
    _expect(_type_locator(row, "structural") is None and _type_locator(None, "id") is None, "other rungs have no lookup")
    import author_stamp

    start = author_stamp._SCRIPT.index("def _predicate_text(text):")
    end = author_stamp._SCRIPT.index("\n\n\n", start)
    emitted: dict = {}
    exec(author_stamp._SCRIPT[start:end], emitted)
    for sample in ['Log In', 'Say "hi"', "back\\slash", 'mix \\" both']:
        _expect(
            _predicate_text(sample) == emitted["_predicate_text"](sample),
            f"author and replay predicates must agree on {sample!r}",
        )
    with tempfile.TemporaryDirectory() as tmp:
        run_dir = Path(tmp)
        (run_dir / "intake.json").write_text(
            json.dumps({"target": {"appium_url": "http://127.0.0.1:4723"}}), encoding="utf-8"
        )
        bounds = {"x": 10, "y": 20, "width": 100, "height": 40}
        real = urllib.request.urlopen
        try:
            fake = _FakeHTTP()
            urllib.request.urlopen = fake
            transport = AppiumTransport(run_dir)
            transport.session_id = "S1"
            transport.type_focus_settle_s = 0

            transport.perform("type", bounds, "s3cret", locator=("accessibility id", "usernameField"))
            _expect(
                [(c["method"], c["path"]) for c in fake.calls] == [("POST", "/element"), ("POST", "/element/E1/value")],
                f"typed id step must look up then set value, got {fake.calls!r}",
            )
            _expect(fake.calls[0]["body"] == {"using": "accessibility id", "value": "usernameField"}, f"lookup body {fake.calls[0]!r}")
            _expect(fake.calls[1]["body"]["text"] == "s3cret", "set-value must carry the text")

            fake.calls.clear()
            transport.perform("type", bounds, "abc", locator=None)
            _expect(
                [(c["method"], c["path"]) for c in fake.calls]
                == [("POST", "/actions"), ("GET", "/element/active"), ("POST", "/element/E1/value")],
                f"typed step without lookup must tap, then type into the focused element, got {fake.calls!r}",
            )
            sources = fake.calls[0]["body"]["actions"]
            _expect(
                [s["type"] for s in sources] == ["pointer"],
                f"the tap request must carry the pointer source only, got {sources!r}",
            )

            fake.calls.clear()
            transport.perform("tap", bounds, None)
            _expect(
                len(fake.calls) == 1
                and fake.calls[0]["path"] == "/actions"
                and [s["type"] for s in fake.calls[0]["body"]["actions"]] == ["pointer"]
                and fake.calls[0]["body"]["actions"][0]["actions"][0] == {"type": "pointerMove", "duration": 0, "x": 60, "y": 40},
                f"tap must be one pointer-only actions request at the bounds centre, got {fake.calls!r}",
            )
            fake.calls.clear()
            transport.perform("scroll", {"x": 0, "y": 340, "width": 393, "height": 512}, None)
            _expect(
                [c["path"] for c in fake.calls] == ["/execute/sync"]
                and fake.calls[0]["body"]["script"] == "mobile: dragFromToWithVelocity"
                and [{key: fake.calls[0]["body"]["args"][0][key] for key in ("fromX", "fromY", "toX", "toY")}]
                == [{"fromX": 196, "fromY": 724, "toX": 196, "toY": 468}],
                f"L18: a scroll is one upward drag from three quarters down to one quarter down, got {fake.calls!r}",
            )
            fake.calls.clear()
            transport.perform("tap", bounds, None)
            _expect(
                not any(s.get("type") == "key" for c in fake.calls if c["path"] == "/actions" for s in c["body"]["actions"]),
                "no actions request may carry a key source",
            )
        finally:
            urllib.request.urlopen = real


def _with_create_twin(xml: str) -> str:
    marker = '<XCUIElementTypeButton type="XCUIElementTypeButton" name="floatingCreateButton"'
    twin = (
        '<XCUIElementTypeButton type="XCUIElementTypeButton" name="floatingCreateButton" '
        'label="Create" x="1" y="1" width="2" height="2" visible="false"/>'
    )
    return xml.replace(marker, twin + marker, 1)


def _shift_create(xml: str) -> str:
    return xml.replace(
        'name="floatingCreateButton" label="Create" x="320"',
        'name="floatingCreateButton" label="Create" x="321"',
        1,
    )


def _without_create(xml: str) -> str:
    start = xml.index("    <!-- 1. Unique accessibility id -->\n")
    end = xml.index("    <!-- 2. Empty id, unique text label -->\n")
    return xml[:start] + xml[end:]


def _strip_visible(xml: str) -> str:
    return xml.replace(' visible="true"', "").replace(' visible="false"', "")


def _scripted(xmls: list[str], clock: _Clock | None = None, jump_on: int | None = None, jump: float = 0):
    state = {"i": 0}

    def fetch():
        if state["i"] >= len(xmls):
            return None
        xml = xmls[state["i"]]
        state["i"] += 1
        if clock is not None and jump_on is not None and state["i"] == jump_on:
            clock.mono += jump
        return xml

    return fetch


def _create_row(run_dir: Path, clock=None) -> dict:
    rc = run_observe(run_dir, 1, xml_text=STUDIO_FIXTURE_XML, clock=clock)
    _expect(rc == 0, f"observe setup failed rc={rc}")
    observe = _lines(run_dir / "author-steps.jsonl")[-1]
    return next(row for row in observe["candidates"] if row["node_id"] == "floatingCreateButton")


def _act_line(run_dir: Path) -> dict:
    acts = [line for line in _lines(run_dir / "author-steps.jsonl") if line.get("phase") == "act"]
    _expect(len(acts) == 1, f"expected one act line, got {acts!r}")
    return acts[0]


def _selftest_act() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shifted = _shift_create(STUDIO_FIXTURE_XML)
        twin = _with_create_twin(STUDIO_FIXTURE_XML)

        ok = root / "ok"
        ok.mkdir()
        ok_clock = _Clock()
        row = _create_row(ok, ok_clock)
        sink = _Sink()
        rc = run_act(
            ok,
            1,
            candidate_id=row["candidate_id"],
            authored_rung="id",
            gesture="tap",
            clock=ok_clock,
            transport=sink,
            fetch=_scripted([shifted, STUDIO_FIXTURE_XML, STUDIO_FIXTURE_XML]),
        )
        act = _act_line(ok)
        _expect(
            rc == 0
            and act["committed"] is True
            and act["deadline_hit"] is False
            and act.get("settle_outcome") == "present",
            f"successful settle must commit present without a deadline hit, rc={rc} act={act!r}",
        )
        _expect(
            act["candidate_id"] == row["candidate_id"]
            and act["authored_rung"] == "id"
            and act["match_count"] == 1
            and act["min_polls"] == 2
            and act["deadline_s"] == 15
            and act["polls_completed"] == 2,
            f"commit line must record the candidate, rung, match count, and defaults, got {act!r}",
        )
        _expect(
            len(sink.gestures) == 1 and sink.gestures[0]["bounds"]["x"] == 321,
            f"gesture must use the refetch bounds once, got {sink.gestures!r}",
        )

        early = root / "early"
        early.mkdir()
        row = _create_row(early)
        sink = _Sink()
        rc = run_act(
            early,
            1,
            candidate_id=row["candidate_id"],
            authored_rung="id",
            gesture="tap",
            transport=sink,
            fetch=_scripted([STUDIO_FIXTURE_XML, STUDIO_FIXTURE_XML, twin]),
        )
        act = _act_line(early)
        _expect(
            rc == 0
            and act["committed"] is False
            and act["polls_completed"] == 2
            and act["deadline_hit"] is False
            and act.get("settle_outcome") != "departed",
            f"unique on poll 1 and not on poll 2 must not commit at poll 1, rc={rc} act={act!r}",
        )
        _expect(len(sink.gestures) == 1, f"the missed settle must not gesture again, got {sink.gestures!r}")

        clock = _Clock()
        late = root / "late"
        late.mkdir()
        row = _create_row(late, clock)
        sink = _Sink()
        rc = run_act(
            late,
            1,
            candidate_id=row["candidate_id"],
            authored_rung="id",
            gesture="tap",
            clock=clock,
            transport=sink,
            fetch=_scripted(
                [STUDIO_FIXTURE_XML, STUDIO_FIXTURE_XML, STUDIO_FIXTURE_XML],
                clock=clock,
                jump_on=2,
                jump=15,
            ),
        )
        act = _act_line(late)
        _expect(
            act["committed"] is False
            and act["deadline_hit"] is True
            and act["polls_completed"] < act["min_polls"]
            and len(sink.gestures) == 1,
            f"deadline with polls_completed below min_polls must not gesture twice, rc={rc} act={act!r}",
        )

        lost = root / "lost"
        lost.mkdir()
        row = _create_row(lost)
        sink = _Sink()
        rc = run_act(
            lost,
            1,
            candidate_id=row["candidate_id"],
            authored_rung="id",
            gesture="tap",
            transport=sink,
            fetch=_scripted([twin, STUDIO_FIXTURE_XML, STUDIO_FIXTURE_XML]),
        )
        act = _act_line(lost)
        _expect(
            rc == 2 and act["committed"] is False and sink.gestures == [],
            f"a refetch that loses uniqueness must not gesture, rc={rc} act={act!r} gestures={sink.gestures!r}",
        )

        offset = root / "offset"
        offset.mkdir()
        row = _create_row(offset)
        sink = _Sink()
        rc = run_act(
            offset,
            1,
            candidate_id=row["candidate_id"],
            authored_rung="id",
            gesture="tap",
            transport=sink,
            fetch=_scripted([STUDIO_FIXTURE_XML, twin, twin]),
        )
        act = _act_line(offset)
        _expect(
            act["committed"] is False and act["authored_rung"] == "id",
            f"a unique offset must not commit an id rung, rc={rc} act={act!r}",
        )

        gone = _without_create(STUDIO_FIXTURE_XML)
        blank = _strip_visible(STUDIO_FIXTURE_XML)
        live = next(
            item for item in candidate_table(STUDIO_FIXTURE_XML)["candidates"] if item["node_id"] == "floatingCreateButton"
        )

        departed = root / "departed"
        departed.mkdir()
        row = _create_row(departed)
        sink = _Sink()
        rc = run_act(
            departed,
            1,
            candidate_id=row["candidate_id"],
            authored_rung="id",
            gesture="tap",
            transport=sink,
            fetch=_scripted([STUDIO_FIXTURE_XML, gone, gone]),
        )
        act = _act_line(departed)
        _expect(
            rc == 0
            and act["committed"] is True
            and act["deadline_hit"] is False
            and act.get("settle_outcome") == "departed"
            and act["match_count"] == live["match_counts"]["id"]
            and act["candidate_id"] == row["candidate_id"]
            and act["authored_rung"] == "id"
            and len(sink.gestures) == 1
            and sink.gestures[0]["bounds"] == live["bounds"],
            f"two visible absences must commit departed from the refetch row, rc={rc} act={act!r} gestures={sink.gestures!r}",
        )

        interrupted = root / "interrupted"
        interrupted.mkdir()
        row = _create_row(interrupted)
        sink = _Sink()
        rc = run_act(
            interrupted,
            1,
            candidate_id=row["candidate_id"],
            authored_rung="id",
            gesture="tap",
            transport=sink,
            fetch=_scripted([STUDIO_FIXTURE_XML, gone, blank, gone]),
        )
        act = _act_line(interrupted)
        _expect(
            rc == 0 and act["committed"] is False and act.get("settle_outcome") != "departed" and len(sink.gestures) == 1,
            f"a non-visible poll between absences must not commit departed, rc={rc} act={act!r}",
        )

        flicker = root / "flicker"
        flicker.mkdir()
        row = _create_row(flicker)
        sink = _Sink()
        rc = run_act(
            flicker,
            1,
            candidate_id=row["candidate_id"],
            authored_rung="id",
            gesture="tap",
            transport=sink,
            fetch=_scripted([STUDIO_FIXTURE_XML, gone, STUDIO_FIXTURE_XML]),
        )
        act = _act_line(flicker)
        _expect(
            rc == 0 and act.get("settle_outcome") != "departed" and len(sink.gestures) == 1,
            f"one absence then the node present again must not commit departed, rc={rc} act={act!r}",
        )

        left_clock = _Clock()
        left = root / "left-once"
        left.mkdir()
        row = _create_row(left, left_clock)
        sink = _Sink()
        rc = run_act(
            left,
            1,
            candidate_id=row["candidate_id"],
            authored_rung="id",
            gesture="tap",
            clock=left_clock,
            transport=sink,
            fetch=_scripted([STUDIO_FIXTURE_XML, gone], clock=left_clock, jump_on=2, jump=15),
        )
        act = _act_line(left)
        _expect(
            act["committed"] is False
            and act["deadline_hit"] is True
            and act["polls_completed"] == 1
            and "settle_outcome" not in act
            and len(sink.gestures) == 1,
            f"one absence before the deadline must stay uncommitted, rc={rc} act={act!r}",
        )

        edge_clock = _Clock()
        edge = root / "departed-on-deadline"
        edge.mkdir()
        row = _create_row(edge, edge_clock)
        sink = _Sink()
        rc = run_act(
            edge,
            1,
            candidate_id=row["candidate_id"],
            authored_rung="id",
            gesture="tap",
            clock=edge_clock,
            transport=sink,
            fetch=_scripted([STUDIO_FIXTURE_XML, gone, gone], clock=edge_clock, jump_on=3, jump=15),
        )
        act = _act_line(edge)
        _expect(
            rc == 0
            and act["committed"] is True
            and act["deadline_hit"] is False
            and act.get("settle_outcome") == "departed"
            and len(sink.gestures) == 1,
            f"a streak that finishes on the deadline poll must commit departed, rc={rc} act={act!r}",
        )

        def _refuse(name: str, **kwargs) -> None:
            slot = root / name
            slot.mkdir()
            chosen = _create_row(slot)
            sink = _Sink()

            def boom():
                raise AssertionError("fetched")

            rc = run_act(
                slot,
                1,
                candidate_id=kwargs.pop("candidate_id", chosen["candidate_id"]),
                authored_rung=kwargs.pop("authored_rung", "id"),
                gesture=kwargs.pop("gesture", "tap"),
                transport=sink,
                fetch=boom,
                **kwargs,
            )
            act = _act_line(slot)
            _expect(
                rc == 2 and act["committed"] is False and sink.gestures == [],
                f"{name} must exit 2 and append committed false, rc={rc} act={act!r} gestures={sink.gestures!r}",
            )

        _refuse("missing", candidate_id="missing")
        _refuse("weaker", authored_rung="text")
        _refuse("second", gesture=["tap", "scroll"])
        _refuse("vision", authored_rung="vision_crop", vision_crop="crop.png")


class _FakeSession:
    """In-memory Appium stand-in. It never binds a socket."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.alive: set[str] = set()
        self.boots: list[dict] = []
        self.scripts: list[str] = []
        self.quits: list[str] = []

    def answers(self, session_id: str) -> bool:
        return session_id in self.alive

    def boot(self, caps: dict, script: str) -> str:
        self.boots.append(caps)
        self.scripts.append(script)
        sid = f"author-{len(self.boots)}"
        self.alive.add(sid)
        return sid

    def quit(self, session_id: str) -> None:
        self.quits.append(session_id)
        self.alive.discard(session_id)

    def fetch_source(self, session_id: str) -> str:
        if session_id not in self.alive:
            raise ConnectionError(f"session {session_id} is not answering")
        return self.source

    def screenshot(self, session_id: str) -> bytes:
        if session_id not in self.alive:
            raise ConnectionError(f"session {session_id} is not answering")
        return _fake_png(tag=hashlib.sha256(self.source.encode("utf-8")).digest())


def _write_intake(run_dir: Path, *, platform: str = "ios", status: str = "ready", env_path: str | None = None) -> dict:
    target = {
        "platform": platform,
        "device_name": "iPhone 16",
        "platform_version": "18.0",
        "udid": "SIM-UDID-1",
        "app_path": "/tmp/fixture/WordPress.app",
        "appium_url": "http://127.0.0.1:4723",
    }
    body = {
        "target": target,
        "provision": {"status": status, "session_id": "provision-dead"},
    }
    if env_path is not None:
        body["credentials"] = {"env_path": env_path}
    (run_dir / "intake.json").write_text(json.dumps(body), encoding="utf-8")
    return body


def _selftest_wda_binding() -> None:
    """AC-CN0.15 (spec ldatm-console, task CN17): the authoring boot sends the control port's address as this Mac's own."""
    import intake_form

    target = {
        "platform": "ios",
        "device_name": "iPhone 16",
        "platform_version": "18.0",
        "udid": "SIM-UDID-1",
        "app_path": "/tmp/fixture/WordPress.app",
        "appium_url": "http://127.0.0.1:4723",
    }
    caps = intake_form.xcuitest_session_capabilities(target, "/tmp/fixture/wda-derived")
    sent = intake_form._selftest_sent_capabilities(author_boot_script(caps))
    _expect(
        sent.get("appium:wdaBindingIP") == "127.0.0.1",
        f"the authoring boot must send appium:wdaBindingIP 127.0.0.1, got {sent!r}",
    )
    _expect(
        sent.get("no_reset") is True and sent.get("appium_url") == target["appium_url"],
        f"the authoring boot must still send its other capabilities, got {sent!r}",
    )


def _selftest_session() -> None:
    import socket

    import intake_form

    secret = "fixture-secret-991"

    def forbid_boot(*_args, **_kwargs):
        raise AssertionError("called _boot_ios_session")

    class _NoSocket:
        def __init__(self, *_args, **_kwargs):
            raise AssertionError("socket opened")

    old_boot = intake_form._boot_ios_session
    old_socket = socket.socket
    intake_form._boot_ios_session = forbid_boot
    socket.socket = _NoSocket
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "subjects"
            (root / "runs").mkdir(parents=True)
            (root / "toolchains" / "appium" / "wda-derived").mkdir(parents=True)

            missing = root / "runs" / "missing"
            missing.mkdir()
            code, sid, _status = prepare_session(missing, _FakeSession(STUDIO_FIXTURE_XML))
            _expect(
                code == 1 and sid is None and not (missing / "author-session.json").exists(),
                f"missing intake must exit 1 and create no session, code={code} sid={sid!r}",
            )

            unready = root / "runs" / "unready"
            unready.mkdir()
            _write_intake(unready, status="failed")
            fake = _FakeSession(STUDIO_FIXTURE_XML)
            code, sid, _status = prepare_session(unready, fake)
            _expect(
                code == 1 and sid is None and fake.boots == [] and not (unready / "author-session.json").exists(),
                f"non-ready intake must exit 1 and create no session, code={code} boots={fake.boots!r}",
            )

            live = root / "runs" / "live"
            live.mkdir()
            intake = _write_intake(live)
            fake = _FakeSession(STUDIO_FIXTURE_XML)
            code, sid, status = prepare_session(live, fake)
            expected = intake_form.xcuitest_session_capabilities(intake["target"], wda_derived_path(live))
            _expect(
                code == 0 and sid and sid != "provision-dead" and status is None and fake.quits == [] and sid in fake.alive,
                f"a dead provision session must boot once and stay open, code={code} sid={sid!r} quits={fake.quits!r}",
            )
            _expect(fake.boots == [expected], f"boot caps must equal xcuitest_session_capabilities, got {fake.boots!r}")
            _expect(
                len(fake.scripts) == 1 and "quit" not in fake.scripts[0],
                f"authoring boot script must not quit, got {fake.scripts!r}",
            )
            recorded = json.loads((live / "author-session.json").read_text(encoding="utf-8"))
            _expect(
                set(recorded) == {"session_id", "appium_url"} and recorded["session_id"] == sid,
                f"author-session.json must hold only session_id and appium_url, got {recorded!r}",
            )
            code2, sid2, _status = prepare_session(live, fake)
            _expect(
                code2 == 0 and sid2 == sid and len(fake.boots) == 1 and fake.quits == [],
                f"a live author-session must be reused without another boot, code={code2} sid={sid2!r} boots={len(fake.boots)}",
            )
            rc = run_observe(live, 7, transport=fake)
            line = [item for item in _lines(live / "author-steps.jsonl") if item.get("phase") == "observe"][-1]
            _expect(
                rc == 0 and line["candidate_count"] > 0 and len(fake.boots) == 1,
                f"observe must reuse the live session, rc={rc} boots={len(fake.boots)} line={line!r}",
            )

            android = root / "runs" / "android"
            android.mkdir()
            _write_intake(android, platform="android")
            fake = _FakeSession(STUDIO_FIXTURE_XML)
            code, sid, status = prepare_session(android, fake)
            _expect(
                code == 1 and sid is None and status == "deferred_android" and fake.boots == [] and fake.scripts == [],
                f"android must exit 1 deferred and must not build an iOS probe, code={code} status={status!r} boots={fake.boots!r}",
            )

            secret_run = root / "runs" / "secret"
            secret_run.mkdir()
            rc = main(
                ["observe", "--run-dir", str(secret_run), "--step-index", "1", f"WP_ADMIN_PASS={secret}"]
            )
            _expect(
                rc == 2 and not (secret_run / "author-session.json").exists() and not (secret_run / "author-steps.jsonl").exists(),
                f"secret-like argv must exit 2 and create nothing, rc={rc}",
            )

            typed = root / "runs" / "typed"
            typed.mkdir()
            env_path = root / "credentials.env"
            env_path.write_text(f"WP_ADMIN_PASS={secret}\n", encoding="utf-8")
            _write_intake(typed, env_path=str(env_path))
            row_run = run_observe(typed, 1, xml_text=STUDIO_FIXTURE_XML)
            _expect(row_run == 0, f"fixture observe before type failed rc={row_run}")
            chosen = next(
                row for row in _lines(typed / "author-steps.jsonl")[-1]["candidates"] if row["node_id"] == "floatingCreateButton"
            )
            typed_sink = _Sink()
            rc = run_act(
                typed,
                1,
                candidate_id=chosen["candidate_id"],
                authored_rung="id",
                gesture="type",
                text_env="WP_ADMIN_PASS",
                fetch=_scripted([STUDIO_FIXTURE_XML, STUDIO_FIXTURE_XML, STUDIO_FIXTURE_XML]),
                transport=typed_sink,
            )
            blob = (typed / "author-steps.jsonl").read_text(encoding="utf-8")
            act = [item for item in _lines(typed / "author-steps.jsonl") if item.get("phase") == "act"][-1]
            _expect(
                rc == 0 and act.get("text_input_redacted") == "[typed]" and secret not in blob,
                f"text-env must store [typed] and not the secret, rc={rc} act={act!r}",
            )
            _expect(
                typed_sink.locators == [("accessibility id", "floatingCreateButton")],
                f"a typed id step must hand the transport replay's lookup, got {typed_sink.locators!r}",
            )

            blocked = root / "runs" / "blocked"
            blocked.mkdir()
            _write_intake(blocked)
            (blocked / "author-session.json").mkdir()
            fake = _FakeSession(STUDIO_FIXTURE_XML)
            code, sid, _status = prepare_session(blocked, fake)
            _expect(
                code == 1 and fake.quits == [fake.boots and "author-1"] and fake.alive == set(),
                f"an unrecordable session must be quit before exit, code={code} quits={fake.quits!r} alive={fake.alive!r}",
            )
    finally:
        intake_form._boot_ios_session = old_boot
        socket.socket = old_socket


def _stamp_line(phase: str, step_index: int, started_at: str, *, committed: bool | None = None) -> dict:
    line = {"phase": phase, "step_index": step_index, "started_at": started_at}
    if phase == "act":
        line["committed"] = committed
    return line


def _selftest_breaker() -> None:
    import io
    from contextlib import redirect_stdout

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        strikes = root / "strikes"
        strikes.mkdir()

        def fail_act():
            return run_act(
                strikes,
                1,
                candidate_id="missing",
                authored_rung="id",
                gesture="tap",
                fetch=lambda: (_ for _ in ()).throw(AssertionError("fetched")),
            )

        for _ in range(3):
            _expect(fail_act() == 2, "a failed act before the latch must still append")
        rc = fail_act()
        meta_path = strikes / "author-meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
        _expect(
            rc == 3 and str(meta.get("failure_reason") or "").startswith("no_progress:") and meta.get("status") == "attempted_and_failed",
            f"the third failed act must latch no_progress, rc={rc} meta={meta!r}",
        )
        before = (strikes / "author-steps.jsonl").read_text(encoding="utf-8")
        rc = fail_act()
        after = (strikes / "author-steps.jsonl").read_text(encoding="utf-8")
        _expect(rc == 3 and after == before, f"a later act must exit 3 and append no committed line, rc={rc}")

        reset = root / "reset-strikes"
        reset.mkdir()
        reset_clock = _Clock()
        for _ in range(2):
            rc = run_act(
                reset,
                1,
                candidate_id="missing",
                authored_rung="id",
                gesture="tap",
                clock=reset_clock,
            )
            _expect(rc == 2, f"a refusal before the departed commit must exit 2, rc={rc}")
        row = _create_row(reset, reset_clock)
        sink = _Sink()
        rc = run_act(
            reset,
            1,
            candidate_id=row["candidate_id"],
            authored_rung="id",
            gesture="tap",
            clock=reset_clock,
            transport=sink,
            fetch=_scripted([STUDIO_FIXTURE_XML, _without_create(STUDIO_FIXTURE_XML), _without_create(STUDIO_FIXTURE_XML)]),
        )
        acts = [line for line in _lines(reset / "author-steps.jsonl") if line.get("phase") == "act"]
        _expect(
            rc == 0 and acts[-1]["committed"] is True and acts[-1].get("settle_outcome") == "departed",
            f"a departed commit after two refusals must land, rc={rc} acts={acts!r}",
        )
        rc = run_act(
            reset,
            1,
            candidate_id="missing",
            authored_rung="id",
            gesture="tap",
            clock=reset_clock,
        )
        _expect(rc == 2, f"a departed commit must reset strikes so the next act is not the 3-strike stop, rc={rc}")

        clock = _Clock()
        watched = root / "watched"
        watched.mkdir()
        for _ in range(3):
            rc = run_observe(watched, 1, xml_text=STUDIO_FIXTURE_XML, clock=clock)
            _expect(rc == 0, f"observe lines must not add strikes, rc={rc}")
        _expect(len(_lines(watched / "author-steps.jsonl")) == 3, "three observes must remain three lines")
        clock.wall += timedelta(minutes=8)
        rc = run_observe(watched, 1, xml_text=STUDIO_FIXTURE_XML, clock=clock)
        meta = json.loads((watched / "author-meta.json").read_text(encoding="utf-8"))
        _expect(
            rc == 3 and len(_lines(watched / "author-steps.jsonl")) == 3 and str(meta["failure_reason"]).startswith("no_progress:"),
            f"eight minutes on an observe-only step must latch, rc={rc} meta={meta!r}",
        )

        capped = root / "capped"
        capped.mkdir()
        cap_clock = _Clock()
        _expect(run_observe(capped, 1, xml_text=STUDIO_FIXTURE_XML, clock=cap_clock) == 0, "stage seed observe failed")
        cap_clock.wall += timedelta(minutes=60)
        rc = run_observe(capped, 2, xml_text=STUDIO_FIXTURE_XML, clock=cap_clock)
        _expect(rc == 3, f"a second step_index must not clear the stage cap, rc={rc}")

        short = root / "short"
        short.mkdir()
        (short / "intake.json").write_text(json.dumps({"policies": {"stop_loss_minutes": 1}}), encoding="utf-8")
        short_clock = _Clock()
        _expect(run_observe(short, 1, xml_text=STUDIO_FIXTURE_XML, clock=short_clock) == 0, "policy seed observe failed")
        short_clock.wall += timedelta(minutes=1)
        rc = run_observe(short, 9, xml_text=STUDIO_FIXTURE_XML, clock=short_clock)
        _expect(rc == 3, f"policies.stop_loss_minutes must replace the 60 minute default, rc={rc}")

        bad = root / "bad"
        bad.mkdir()
        (bad / "author-steps.jsonl").write_text(
            json.dumps(_stamp_line("observe", 1, "2026-12-03T12:00:00")) + "\n",
            encoding="utf-8",
        )
        rc = run_observe(bad, 1, xml_text=STUDIO_FIXTURE_XML, clock=_Clock())
        _expect(rc == 3, f"a stamp with no UTC offset must stop, rc={rc}")

        backwards = root / "backwards"
        backwards.mkdir()
        (backwards / "author-steps.jsonl").write_text(
            json.dumps(_stamp_line("observe", 1, "2026-12-03T12:08:00+00:00"))
            + "\n"
            + json.dumps(_stamp_line("observe", 1, "2026-12-03T12:00:00+00:00"))
            + "\n",
            encoding="utf-8",
        )
        rc = run_observe(backwards, 1, xml_text=STUDIO_FIXTURE_XML, clock=_Clock())
        _expect(rc == 3, f"a backwards stamp must stop, rc={rc}")

        studio = root / "studio"
        studio.mkdir()
        (studio / "intake.json").write_text(
            json.dumps({"policies": {"on_unlocated_step": "resolve_studio"}}),
            encoding="utf-8",
        )
        for _ in range(3):
            _expect(
                run_act(
                    studio,
                    4,
                    candidate_id="missing",
                    authored_rung="id",
                    gesture="tap",
                    fetch=lambda: (_ for _ in ()).throw(AssertionError("fetched")),
                )
                == 2,
                "resolve-studio strikes must append before the redirect",
            )
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = run_observe(studio, 4, xml_text=STUDIO_FIXTURE_XML)
        studio_meta = studio / "author-meta.json"
        status = None
        if studio_meta.is_file():
            status = json.loads(studio_meta.read_text(encoding="utf-8")).get("status")
        _expect(
            rc == 4 and status is None and "resolve_studio:" in buf.getvalue(),
            f"resolve_studio must exit 4 and must not set author-meta.status, rc={rc} status={status!r} out={buf.getvalue()!r}",
        )


def _write_lines(path: Path, records: list[dict]) -> None:
    path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")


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


def _status_of(run_dir: Path):
    path = run_dir / "author-meta.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8")).get("status")


def _selftest_finalize() -> None:
    import hashlib
    import sqlite3

    table = candidate_table(STUDIO_FIXTURE_XML)
    create = next(row for row in table["candidates"] if row["node_id"] == "floatingCreateButton")
    observe = {
        "phase": "observe",
        "step_index": 1,
        "started_at": "2026-12-03T12:00:00+00:00",
        "duration_s": 1.5,
        "candidates": table["candidates"],
        "candidate_count": table["candidate_count"],
        "ambiguous_count": table["ambiguous_count"],
    }
    act = {
        "phase": "act",
        "step_index": 1,
        "started_at": "2026-12-03T12:00:01+00:00",
        "duration_s": 2.5,
        "committed": True,
        "authored_rung": "id",
        "candidate_id": create["candidate_id"],
    }
    after_observe = dict(observe, step_index=2, candidates=candidate_table(_after_tap_xml())["candidates"])
    mid_observe = dict(observe, step_index=2, candidates=candidate_table(_mid_tap_xml())["candidates"])

    clean_script = (
        "import replay_runtime as rt\n"
        "SETUP_STEPS = []\n"
        "STEPS = [{'prose_ref': [1], 'step_index': 1}]\n"
        "\n"
        "def replay():\n"
        "    return rt.outcome_of([], {})\n"
    )

    def planted(run_dir: Path, records: list[dict], script: str | None = None) -> None:
        run_dir.mkdir(parents=True)
        _write_lines(run_dir / "author-steps.jsonl", records)
        if script is not None:
            (run_dir / "flow.py").write_text(script, encoding="utf-8")

    def install_stamp(run_dir: Path, script_text: str, n_steps: int = 1) -> None:
        ir = {"setup_steps": [], "steps": [{"step_index": index, "prose_ref": [1]} for index in range(1, n_steps + 1)]}
        ir_bytes = (json.dumps(ir, sort_keys=True) + "\n").encode("utf-8")
        script_bytes = script_text.encode("utf-8")
        (run_dir / "author-ir.json").write_bytes(ir_bytes)
        (run_dir / "flow.py").write_bytes(script_bytes)
        meta_path = run_dir / "author-meta.json"
        meta = {}
        if meta_path.is_file():
            loaded = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                meta = loaded
        meta.update(
            {
                "ir_sha256": hashlib.sha256(ir_bytes).hexdigest(),
                "script_path": "flow.py",
                "script_sha256": hashlib.sha256(script_bytes).hexdigest(),
                "script_stamped_by": "author_stamp",
                "steps_authored": 99,
            }
        )
        meta_path.write_text(json.dumps(meta) + "\n", encoding="utf-8")
        # AC-IB7.3: what seal_manifest reads. Synthetic prose and intake, no credentials file.
        (run_dir / "prose.md").write_text("1. Tap Create.\n", encoding="utf-8")
        intake = {"run_id": run_dir.name, "test_source": {"kind": "prose", "path": str(run_dir / "prose.md")}}
        (run_dir / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
        (run_dir / "intake-approved.sha256").write_text(approved_intake_sha256(intake) + "\n", encoding="utf-8")

    real_connect = sqlite3.connect

    def _refuse_db(*_args, **_kwargs):
        raise AssertionError("database opened")

    sqlite3.connect = _refuse_db
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = root / "subjects" / "ledger" / "authored.jsonl"
            happy = root / "happy"
            planted(happy, [observe, act])
            clock = _Clock()
            clock.wall = datetime(2026, 12, 3, 12, 5, tzinfo=timezone.utc)
            rc = finalize(
                happy,
                clock=clock,
                started_at="1999-01-01T00:00:00+00:00",
                finished_at="1999-01-01T01:00:00+00:00",
                duration_s=99999,
                runtime_sha256="deadbeef",
                rung_counts={"id": 9},
            )
            _expect(
                rc != 0 and _status_of(happy) != "authored",
                f"an unstamped finalize must not be authored, rc={rc} status={_status_of(happy)!r}",
            )

            stamped = root / "stamped"
            planted(stamped, [observe, act])
            install_stamp(stamped, clean_script, 1)
            rc = finalize(
                stamped,
                ledger=ledger,
                clock=clock,
                started_at="1999-01-01T00:00:00+00:00",
                finished_at="1999-01-01T01:00:00+00:00",
                duration_s=99999,
                runtime_sha256="deadbeef",
                rung_counts={"id": 9},
                steps_authored=99,
            )
            meta_path = stamped / "author-meta.json"
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            body = meta_path.read_text(encoding="utf-8")
            bundle = hashlib.sha256((Path(__file__).resolve().parent / "replay_runtime.py").read_bytes()).hexdigest()
            copied = hashlib.sha256((stamped / "replay_runtime.py").read_bytes()).hexdigest()
            steps_hash = hashlib.sha256((stamped / "author-steps.jsonl").read_bytes()).hexdigest()
            _expect(
                rc == 0
                and meta["stamped_by"] == "author_observe_act"
                and meta["started_at"] == observe["started_at"]
                and meta["finished_at"] == "2026-12-03T12:05:00+00:00"
                and meta["duration_s"] == 4.0
                and "1999" not in body
                and meta["duration_s"] != 99999
                and meta["runtime_sha256"] == bundle == copied
                and meta["runtime_sha256"] != "deadbeef"
                and meta["rung_counts"] == {"id": 1, "text": 0, "structural": 0, "offset+under-tap": 0, "vision_crop": 0}
                and meta["steps_sha256"] == steps_hash
                and meta["steps_authored"] == 1
                and meta["steps_authored"] != 99
                and meta["agent"] is None
                and meta["model"] is None
                and meta["status"] == "authored",
                f"a stamped finalize must own the stamps, rc={rc} meta={meta!r}",
            )

            for label, carried in (("string", "prior-run"), ("object", {"source_run_id": "prior-run"})):
                frozen = root / f"frozen-{label}"
                planted(frozen, [observe, act])
                install_stamp(frozen, clean_script, 1)
                frozen_meta = json.loads((frozen / "author-meta.json").read_text(encoding="utf-8"))
                frozen_meta["carried_from"] = carried
                frozen_text = json.dumps(frozen_meta) + "\n"
                (frozen / "author-meta.json").write_text(frozen_text, encoding="utf-8")
                before = (frozen / "author-meta.json").read_bytes()
                rc = finalize(frozen, steps_authored=99)
                _expect(
                    rc == 2 and (frozen / "author-meta.json").read_bytes() == before,
                    f"carried_from {label} must exit 2 and leave the meta bytes unchanged, rc={rc}",
                )

            missing = root / "missing"
            missing.mkdir()
            rc = finalize(missing, duration_s=0)
            written = (missing / "author-meta.json").read_text(encoding="utf-8") if (missing / "author-meta.json").is_file() else ""
            _expect(rc != 0 and '"duration_s": 0' not in written and '"duration_s":0' not in written,
                    f"missing jsonl must not write duration_s 0, rc={rc} meta={written!r}")

            unknown = root / "unknown"
            planted(unknown, [observe, dict(act, authored_rung="ocr")])
            install_stamp(unknown, clean_script, 1)
            _expect(finalize(unknown) != 0, "an unknown authored_rung must fail finalize")

            helper_import = root / "helper-import"
            planted(helper_import, [observe, act], script="import author_observe_act\n")
            install_stamp(helper_import, "import author_observe_act\n", 1)
            _expect(
                finalize(helper_import) == 2 and _status_of(helper_import) != "authored",
                "a script that names author_observe_act must exit 2 and must not be authored",
            )

            bad_claim = root / "bad-claim"
            planted(bad_claim, [observe, dict(act, completion_claim=True, finished_query="not-a-row", in_progress_query="dualSave")])
            install_stamp(bad_claim, clean_script, 1)
            _expect(
                finalize(bad_claim) == 2 and _status_of(bad_claim) != "authored",
                "a completion claim whose queries were not on the observe must exit 2",
            )

            no_block = root / "no-block"
            planted(no_block, [observe, dict(act, expected_count=2)])
            install_stamp(no_block, clean_script, 1)
            _expect(finalize(no_block) == 2, "expected_count without end_state_block_query must exit 2")

            no_server = root / "no-server"
            planted(
                no_server,
                [observe, dict(act, completion_claim=True, finished_query="publishedNotice", in_progress_query="dualSave", write_claim=True), after_observe],
            )
            install_stamp(no_server, clean_script, 1)
            _expect(finalize(no_server) == 2, "write_claim without server_check must exit 2")

            honest = root / "honest"
            planted(
                honest,
                [observe, dict(
                    act,
                    completion_claim=True,
                    finished_query="publishedNotice",
                    in_progress_query="dualSave",
                    write_claim=True,
                    server_check="not_checked",
                ), after_observe],
            )
            install_stamp(honest, clean_script, 1)
            rc = finalize(honest, ledger=ledger)
            honest_meta = json.loads((honest / "author-meta.json").read_text(encoding="utf-8"))
            _expect(
                rc == 0 and honest_meta.get("server_check") == "not_checked",
                f"server_check not_checked must round-trip, rc={rc} meta={honest_meta!r}",
            )

            secret_claim = root / "secret-claim"
            planted(
                secret_claim,
                [observe, dict(
                    act,
                    completion_claim=True,
                    finished_query="publishedNotice",
                    in_progress_query="dualSave",
                    write_claim=True,
                    server_check="password=hunter2",
                ), after_observe],
            )
            install_stamp(secret_claim, clean_script, 1)
            _expect(finalize(secret_claim) == 2, "a secret-like server descriptor must exit 2")

            # AC-OA6.1 as amended 2026-12-08 (CQ-AA16): the screens around the step's tap.
            claim = dict(act, completion_claim=True, finished_query="publishedNotice", in_progress_query="dualSave")
            second = dict(act, step_index=2)
            screen_cases = {
                "finished on the after-tap observe": ([observe, claim, after_observe], 1, 0),
                "no after-tap observe": ([observe, claim], 1, 2),
                "finished already on the step's own observe": (
                    [observe, dict(claim, finished_query="floatingCreateButton"), after_observe], 1, 2),
                "in-progress still on the after-tap observe": (
                    [observe, dict(claim, in_progress_query="floatingCreateButton"), after_observe], 1, 2),
                "in-progress from an observe between the tap and the after-tap observe": (
                    [observe, dict(claim, in_progress_query="uploadSpinner"), mid_observe, after_observe], 1, 0),
                "an observe after the next committed act is not the after-tap observe": (
                    [observe, claim, dict(observe, step_index=2), second, dict(after_observe, step_index=3)], 2, 2),
                "the observe before the next committed act is the after-tap observe": (
                    [observe, claim, after_observe, second, dict(observe, step_index=3)], 2, 0),
            }
            failures = []
            for number, (label, (records, n_steps, want)) in enumerate(screen_cases.items()):
                run = root / f"screen-case-{number}"
                planted(run, records)
                steps_script = clean_script.replace(
                    "STEPS = [{'prose_ref': [1], 'step_index': 1}]",
                    "STEPS = " + repr([{"prose_ref": [1], "step_index": index} for index in range(1, n_steps + 1)]),
                )
                install_stamp(run, steps_script, n_steps)
                rc = finalize(run, ledger=ledger)
                authored = _status_of(run) == "authored"
                if rc != want or authored != (want == 0):
                    failures.append(f"{label}: want rc {want}, got rc {rc} status {_status_of(run)!r}")
            _expect(not failures, "completion-pair screens (CQ-AA16):\n  " + "\n  ".join(failures))
    finally:
        sqlite3.connect = real_connect


# Synthetic, AA60-shaped screens shared with the stamp's must-fail fixtures.
_AA60_SIGN_IN = AA60_SIGN_IN_XML
_AA60_SITE = AA60_SITE_XML

def _observed(run_dir: Path, step_index: int, xml: str, name: str) -> dict:
    """An observe row with its candidates inline and its page source on disk, as run_observe writes it."""
    (run_dir / "sources").mkdir(parents=True, exist_ok=True)
    (run_dir / "sources" / name).write_text(xml, encoding="utf-8")
    return {
        "phase": "observe",
        "step_index": step_index,
        "started_at": "2026-12-03T12:00:00+00:00",
        "duration_s": 1.0,
        "candidates": candidate_table(xml)["candidates"],
        "page_source_path": f"sources/{name}",
    }


def _committed(step_index: int = 1, **extra) -> dict:
    row = {
        "phase": "act",
        "step_index": step_index,
        "started_at": "2026-12-03T12:00:01+00:00",
        "duration_s": 1.0,
        "committed": True,
        "authored_rung": "id",
        "candidate_id": "c0",
    }
    row.update(extra)
    return row


def _sealable(run_dir: Path, records: list[dict], ir_steps: list[dict], prose: str = "1. Tap Create.\n",
              *, setup_covers: list | None = None, tree: str | None = "a" * 64, approved: bool = True) -> None:
    """A stamped run folder that lint accepts: jsonl, IR, script, meta, intake and prose. All synthetic."""
    import hashlib

    _write_lines(run_dir / "author-steps.jsonl", records)
    (run_dir / "prose.md").write_text(prose, encoding="utf-8")
    intake = {
        "run_id": run_dir.name,
        "test_source": {"kind": "prose", "path": str(run_dir / "prose.md")},
        "target": {"build": {"tree_sha256": tree}},
        "credentials": {"env_path": str(run_dir / "missing.env"), "keys_present": []},
    }
    (run_dir / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
    if approved:
        (run_dir / "intake-approved.sha256").write_text(approved_intake_sha256(intake) + "\n", encoding="utf-8")
    document = {"setup_steps": [], "steps": ir_steps}
    if setup_covers is not None:
        document["setup_covers"] = setup_covers
    ir_bytes = (json.dumps(document, sort_keys=True) + "\n").encode("utf-8")
    script = (
        "import replay_runtime as rt\nSETUP_STEPS = []\nSTEPS = " + repr(ir_steps)
        + "\n\ndef replay():\n    return rt.outcome_of([], {})\n"
    ).encode("utf-8")
    (run_dir / "author-ir.json").write_bytes(ir_bytes)
    (run_dir / "flow.py").write_bytes(script)
    meta = {
        "status": "draft",
        "script_path": "flow.py",
        "script_stamped_by": "author_stamp",
        "script_sha256": hashlib.sha256(script).hexdigest(),
        "ir_sha256": hashlib.sha256(ir_bytes).hexdigest(),
    }
    (run_dir / "author-meta.json").write_text(json.dumps(meta) + "\n", encoding="utf-8")


def _finalize_out(run_dir: Path, **kwargs) -> tuple[int, dict]:
    import contextlib
    import io

    kwargs.setdefault("start", _FakeForms())
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = finalize(run_dir, **kwargs)
    text = buf.getvalue().strip()
    return rc, (json.loads(text) if text else {})


def _selftest_finalize_reasons() -> None:
    """FA84: a refused finalize always says why. AA60 attempt 7 ended on an exit 2 with nothing printed: the
    stamp had refused, so no stamped plan existed, and finalize returned before any check that names a reason."""
    import inspect
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        def run_of(name: str) -> Path:
            run = root / name
            run.mkdir()
            _sealable(run, [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed()],
                      [{"step_index": 1, "prose_ref": [1]}])
            return run

        run = run_of("no-stamp")
        (run / "author-ir.json").unlink()
        rc, out = _finalize_out(run)
        _expect(rc == 2 and out.get("result") == "refused" and out.get("reason") == "not_stamped" and out.get("next") == "stamp"
                and isinstance(out.get("detail"), str) and _status_of(run) != "authored",
                f"FA84 red first: finalize with no stamped plan says not_stamped and names stamp, rc={rc} out={out!r}")
        run = run_of("bad-meta")
        (run / "author-meta.json").write_text("not json\n", encoding="utf-8")
        rc, out = _finalize_out(run)
        _expect(rc == 2 and out.get("reason") == "meta_unreadable", f"FA84: an unreadable author-meta.json, rc={rc} out={out!r}")
        run = run_of("no-steps")
        (run / "author-steps.jsonl").unlink()
        rc, out = _finalize_out(run)
        _expect(rc == 2 and out.get("reason") == "steps_missing", f"FA84: no author-steps.jsonl, rc={rc} out={out!r}")
    body = inspect.getsource(finalize)
    _expect("return 2\n" not in body, "FA84: no path of finalize returns 2 without printing a reason")


def _selftest_finalize_arrival_seal() -> None:
    """AC-IB1.1, AC-IB1.2, AC-IB1.7, AC-IB7.3: finalize checks arrival, flags an unproven anchor, and seals."""
    import hashlib

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ledger = root / "subjects" / "ledger" / "authored.jsonl"

        finished_only = root / "finished-only"
        finished_only.mkdir()
        _sealable(finished_only, [
            _observed(finished_only, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
            _committed(completion_claim=True, finished_query="publishedNotice"),
            _observed(finished_only, 2, _after_tap_xml(), "observe-0002.xml"),
        ], [{"step_index": 1, "prose_ref": [1]}])
        rc, out = _finalize_out(finished_only, ledger=ledger)
        _expect(rc == 0 and _status_of(finished_only) == "authored",
                f"AC-IB1.2: a completion claim with only a finished query must finalize, rc={rc} out={out!r}")

        bare = root / "departed-bare"
        bare.mkdir()
        _sealable(bare, [
            _observed(bare, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
            _committed(settle_outcome="departed"),
            _observed(bare, 2, _after_tap_xml(), "observe-0002.xml"),
        ], [{"step_index": 1, "prose_ref": [1]}])
        lines_before = ledger.read_bytes()
        rc, out = _finalize_out(bare, ledger=ledger)
        _expect(rc == 2 and out.get("reason") == "arrival_missing" and _status_of(bare) != "authored"
                and not (bare / "seal-manifest.json").exists() and ledger.read_bytes() == lines_before,
                f"AC-IB1.1: a departed act with no anchor must refuse arrival_missing and seal nothing, rc={rc} out={out!r}")

        own = root / "departed-own"
        own.mkdir()
        _sealable(own, [
            _observed(own, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
            _committed(settle_outcome="departed"),
            _observed(own, 2, _after_tap_xml(), "observe-0002.xml"),
        ], [{"step_index": 1, "arrival_query": "floatingCreateButton", "prose_ref": [1]}])
        rc, out = _finalize_out(own, ledger=ledger)
        _expect(rc == 2 and out.get("reason") == "arrival_query" and _status_of(own) != "authored",
                f"AC-IB1.2: an anchor also on the own observe must refuse arrival_query, rc={rc} out={out!r}")

        aa60 = root / "aa60-shaped"
        aa60.mkdir()
        _sealable(aa60, [
            _observed(aa60, 1, _AA60_SIGN_IN, "observe-0001.xml"),
            _committed(settle_outcome="departed"),
            _observed(aa60, 2, _AA60_SITE, "observe-0002.xml"),
        ], [{"step_index": 1, "arrival_query": "site-title-button", "prose_ref": [1, 2]}],
            prose="1. Sign in.\n2. Land on the signed-in screen.\n")
        rc, out = _finalize_out(aa60, ledger=ledger)
        meta = json.loads((aa60 / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == PAUSED_EXIT and meta.get("status") == "awaiting_review" and meta.get("terminal_anchor_unproven") is True
                and [item["trigger"] for item in out.get("items", [])] == ["R4"] and not (aa60 / "seal-manifest.json").exists(),
                f"AC-IB1.7: an anchor whose text the prose never names records terminal_anchor_unproven and raises R4, "
                f"rc={rc} out={out!r} meta={meta!r}")

        named = root / "anchor-in-prose"
        named.mkdir()
        _sealable(named, [
            _observed(named, 1, _AA60_SIGN_IN, "observe-0001.xml"),
            _committed(settle_outcome="departed"),
            _observed(named, 2, _AA60_SITE, "observe-0002.xml"),
        ], [{"step_index": 1, "arrival_query": "site-title-button", "prose_ref": [1, 2]}],
            prose="1. Sign in.\n2. See the  ldatm localhost test site title.\n")
        rc, out = _finalize_out(named, ledger=ledger)
        meta = json.loads((named / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == 0 and meta.get("terminal_anchor_unproven") is False,
                f"AC-IB1.7: an anchor the prose names must not be flagged, rc={rc} out={out!r} meta={meta!r}")

        raw = ledger.read_bytes().split(b"\n")
        first, second = (json.loads(line) for line in raw[:2])
        manifest_sha = hashlib.sha256((named / "seal-manifest.json").read_bytes()).hexdigest()
        _expect(len(raw) == 3 and raw[2] == b""
                and first["run_id"] == "finished-only" and first["prev_sha256"] == "0" * 64
                and second["run_id"] == "anchor-in-prose" and second["manifest_sha256"] == manifest_sha
                and second["prev_sha256"] == hashlib.sha256(raw[0]).hexdigest(),
                f"AC-IB7.3: each authored finalize writes a manifest and one chained ledger line, got {raw!r}")
        seal = json.loads((named / "seal-manifest.json").read_text(encoding="utf-8"))
        _expect(seal.get("review") == "none" and seal.get("run_id") == "anchor-in-prose",
                f"AC-IB6.5: a run with no trigger seals with review none, got {seal!r}")

        missing = root / "no-ledger"
        missing.mkdir()
        _sealable(missing, [
            _observed(missing, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
            _committed(),
        ], [{"step_index": 1, "prose_ref": [1]}])
        rc, out = _finalize_out(missing)
        _expect(rc == 2 and out.get("reason") == "ledger_missing" and _status_of(missing) != "authored",
                f"AC-IB7.3: finalize without --ledger must not author an unsealed test, rc={rc} out={out!r}")
        import contextlib
        import io

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["finalize", "--run-dir", str(missing)])
            rc_ledger = main(["finalize", "--run-dir", str(missing), "--ledger", str(ledger)])
        _expect(rc == 2 and '"ledger_missing"' in buf.getvalue() and rc_ledger == 0 and _status_of(missing) == "authored",
                f"AC-IB7.3: the finalize CLI takes --ledger, rc={rc} rc_ledger={rc_ledger} out={buf.getvalue()!r}")

        broken = root / "broken-chain"
        broken.mkdir()
        _sealable(broken, [
            _observed(broken, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
            _committed(),
        ], [{"step_index": 1, "prose_ref": [1]}])
        chain = ledger.read_bytes()
        ledger.write_bytes(chain.replace(b'"run_id":"finished-only"', b'"run_id":"finished-0nly"', 1))
        edited = ledger.read_bytes()
        rc, out = _finalize_out(broken, ledger=ledger)
        _expect(rc == 2 and out.get("reason") == "ledger_chain_broken" and _status_of(broken) != "authored"
                and not (broken / "seal-manifest.json").exists() and ledger.read_bytes() == edited,
                f"AC-IB7.2: a broken chain must refuse, write no line and leave status unchanged, rc={rc} out={out!r}")



def _alert_xml(label: str, buttons: tuple[str, ...]) -> str:
    """A synthetic screen with one visible alert over the Studio screen."""
    inner = "".join(
        f'<XCUIElementTypeButton type="XCUIElementTypeButton" name="{name}" label="{name}" enabled="true"'
        f' visible="true" x="{40 + 120 * index}" y="420" width="110" height="44"/>'
        for index, name in enumerate(buttons)
    )
    alert = (
        f'<XCUIElementTypeAlert type="XCUIElementTypeAlert" name="{label}" label="{label}" enabled="true"'
        f' visible="true" x="20" y="300" width="350" height="200">{inner}</XCUIElementTypeAlert>'
    )
    return STUDIO_FIXTURE_XML.replace("</XCUIElementTypeWindow>", alert + "</XCUIElementTypeWindow>", 1)


def _asked(ask_id: str, step_index: int, choice: str, prose_step="E", phrase="My Site", rows=("site-title-button",)) -> list[dict]:
    return [
        {"phase": "ask", "ask_id": ask_id, "step_index": step_index, "trigger": "T1", "prose_step": prose_step,
         "phrase": phrase, "proposal": "The site title row is the My Site screen.", "reason": "No row says My Site.",
         "rows": list(rows), "observe_path": "sources/observe-0002.xml", "token_sha256": "b" * 64},
        {"phase": "ask_answer", "ask_id": ask_id, "choice": choice, "answered_at": "2026-12-09T12:00:00+00:00"},
    ]


_SEED8_PROSE = "## Steps\n1. Sign in.\n\n## Expected Outcome\n- The app shows the My Site screen for the site.\n"
_AA60_STEP = {"step_index": 1, "arrival_query": "site-title-button", "prose_ref": [1, "E"],
              "prose_targets": [{"phrase": "My Site", "on": "after"}]}
_AA60_BINDING = {"phrase": "My Site", "rows": ["site-title-button"], "ask_id": "ask-0001", "token_sha256": "b" * 64,
                 "answered_at": "2026-12-09T12:00:00+00:00", "tree_sha256": "a" * 64, "source": "ask"}


def _aa60_records(run: Path, extra: list[dict] = ()) -> list[dict]:
    return [_observed(run, 1, _AA60_SIGN_IN, "observe-0001.xml"), _committed(settle_outcome="departed"),
            _observed(run, 2, _AA60_SITE, "observe-0002.xml"), *extra]


def _route_of(run: Path, ledger=None) -> dict:
    rows = [json.loads(line) for line in (run / "author-steps.jsonl").read_text(encoding="utf-8").splitlines() if line]
    ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8"))
    return route_steps(run, rows, ir, ledger=ledger)


def _selftest_route() -> None:
    """AC-IB2.1, AC-IB3.7, AC-IB5.1-AC-IB5.4, AC-IB0.4: routing by C1-C3, deviations, probes, binding reuse."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ledger = root / "subjects" / "ledger" / "authored.jsonl"

        bare = root / "aa60-no-ask"
        bare.mkdir()
        _sealable(bare, _aa60_records(bare), [dict(_AA60_STEP)], prose=_SEED8_PROSE)
        rc, out = _finalize_out(bare, ledger=ledger)
        failing = [(item.get("step_index"), item.get("condition")) for item in out.get("failing", [])]
        words = [(item["deviation"]["prose_ref"], item["deviation"]["kind"]) for item in out.get("items") or [] if item.get("deviation")]
        # AC-AS8.12 (ADR 0025): the uncovered word goes to the review as a deviation; nothing is authored until it.
        _expect(rc == PAUSED_EXIT and failing == [] and words == [("E", "missing")]
                and _status_of(bare) == "awaiting_review" and not (bare / "seal-manifest.json").exists(),
                f"AC-AS8.12: an AA60-shaped run with no ask goes to the review with its deviation, rc={rc} out={out!r}")

        asked = root / "aa60-asked"
        asked.mkdir()
        _sealable(asked, _aa60_records(asked, _asked("ask-0001", 1, "A")),
                  [dict(_AA60_STEP, binding_ref="ask-0001", binding=dict(_AA60_BINDING))], prose=_SEED8_PROSE)
        route = _route_of(asked, ledger)
        _expect(route["uncertain"] == [] and route["deviations"]["skipped"] == [] and route["deviations"]["backwards"] == [],
                f"AC-IB2.1: the same run with an answered A ask and its binding passes routing, route={route!r}")
        unbound = root / "aa60-asked-d"
        unbound.mkdir()
        _sealable(unbound, _aa60_records(unbound, _asked("ask-0001", 1, "D")),
                  [dict(_AA60_STEP, binding_ref="ask-0001", binding=dict(_AA60_BINDING))], prose=_SEED8_PROSE)
        _expect([item["step_index"] for item in _route_of(unbound, ledger)["open_words"]] == [1],
                "AC-IB3.5: a D answer binds nothing, so the binding does not cover C2")

        alert = root / "unnamed-alert"
        alert.mkdir()
        _sealable(alert, [_observed(alert, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                          _observed(alert, 2, _alert_xml("Rate this app", ("Rate", "Later")), "observe-0002.xml")],
                  [{"step_index": 1, "prose_ref": [1]}])
        route = _route_of(alert, ledger)
        _expect([(item["step_index"], item["condition"]) for item in route["uncertain"]] == [(1, "C3")],
                f"AC-IB2.1 C3: an unnamed visible alert fails C3, route={route!r}")
        rc, out = _finalize_out(alert, ledger=ledger)
        _expect(rc == 2 and out.get("reason") == "uncertain_step", f"C3 refuses at finalize, rc={rc} out={out!r}")

        def dismissed(run: Path, buttons: tuple[str, ...], extra: list[dict] = ()) -> None:
            run.mkdir()
            screen = _alert_xml("Tip", buttons)
            ok = next(row["candidate_id"] for row in page_rows(screen) if row["name"] == buttons[0])
            _sealable(run, [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                            _observed(run, 2, screen, "observe-0002.xml"), _committed(2, candidate_id=ok),
                            _observed(run, 3, STUDIO_FIXTURE_XML, "observe-0003.xml"), *extra],
                      [{"step_index": 1, "prose_ref": [1]}, {"step_index": 2, "prose_ref": [], "helper_kind": "dismiss"}])

        dismissed(root / "dismiss-one", ("OK",))
        route = _route_of(root / "dismiss-one", ledger)
        _expect(route["uncertain"] == [],
                f"AC-IB5.2: a recorded dismiss of a single-action alert names it and needs no ask, route={route!r}")
        dismissed(root / "dismiss-two", ("Allow", "Don't Allow"))
        route = _route_of(root / "dismiss-two", ledger)
        _expect([(item["step_index"], item["condition"]) for item in route["uncertain"]] == [(2, "C3")],
                f"AC-IB5.1: acting on a state-changing alert without an ask fails C3, route={route!r}")
        dismissed(root / "dismiss-two-asked", ("Allow", "Don't Allow"),
                  _asked("ask-0002", 2, "A", prose_step=1, phrase=None, rows=("c6",)))
        _expect(_route_of(root / "dismiss-two-asked", ledger)["uncertain"] == [],
                "AC-IB5.1: an answered T2 ask with the helper's step_index resolves C3")

        probed = root / "probe"
        probed.mkdir()
        probe_rows = [_observed(probed, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                      _observed(probed, 2, _after_tap_xml(), "observe-0002.xml"),
                      _committed(2, probe=True, authored_rung="text"),
                      _observed(probed, 3, STUDIO_FIXTURE_XML, "observe-0003.xml")]
        _sealable(probed, probe_rows, [{"step_index": 1, "prose_ref": [1]}])
        route = _route_of(probed, ledger)
        _expect(route["uncertain"] == [],
                f"AC-AS8.8: a probe in a step's span does not fail C3, route={route!r}")

        skipped = root / "skipped"
        skipped.mkdir()
        _sealable(skipped, [_observed(skipped, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed()],
                  [{"step_index": 1, "prose_ref": [1]}], prose="1. Tap Create.\n2. Tap Publish.\n")
        rc, out = _finalize_out(skipped, ledger=ledger)
        _expect(rc == 2 and out.get("reason") == "unasked_deviation" and out.get("skipped") == ["2"]
                and _status_of(skipped) != "authored",
                f"AC-IB5.3: a skipped prose step without an ask refuses unasked_deviation, rc={rc} out={out!r}")
        covered = root / "skipped-asked"
        covered.mkdir()
        _sealable(covered, [_observed(covered, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                            *_asked("ask-0003", 1, "A", prose_step=2, phrase=None, rows=("c0",))],
                  [{"step_index": 1, "prose_ref": [1]}], prose="1. Tap Create.\n2. Tap Publish.\n")
        _expect(_route_of(covered, ledger)["deviations"]["skipped"] == [],
                "AC-IB5.3: an answered ask on the skipped prose step covers it")
        setup = root / "setup-covers"
        setup.mkdir()
        _sealable(setup, [_observed(setup, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed()],
                  [{"step_index": 1, "prose_ref": [2]}], prose="1. Sign in.\n2. Tap Create.\n", setup_covers=[1])
        _expect(_route_of(setup, ledger)["deviations"] == {"skipped": [], "backwards": [], "asked": []},
                "AC-IB5.3: a prose step that setup_covers names is not skipped")
        backwards = root / "backwards"
        backwards.mkdir()
        _sealable(backwards, [_observed(backwards, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                              _observed(backwards, 2, STUDIO_FIXTURE_XML, "observe-0002.xml"), _committed(2)],
                  [{"step_index": 1, "prose_ref": [2]}, {"step_index": 2, "prose_ref": [1]}],
                  prose="1. Tap Create.\n2. Tap Publish.\n")
        rc, out = _finalize_out(backwards, ledger=ledger)
        _expect(rc == 2 and out.get("reason") == "unasked_deviation" and out.get("backwards") == [2],
                f"AC-IB5.3: a prose_ref that goes backwards refuses unasked_deviation, rc={rc} out={out!r}")
        unnumbered = root / "unnumbered"
        unnumbered.mkdir()
        _sealable(unnumbered, [_observed(unnumbered, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed()],
                  [{"step_index": 1, "prose_ref": []}], prose="- Add a verse block\n- Type some text\n")
        route = _route_of(unnumbered, ledger)
        _expect(route["prose_unnumbered"] is True and route["deviations"]["skipped"] == [] and route["deviations"]["backwards"] == [],
                f"prose numbering: a file with no ordered list is prose_unnumbered, route={route!r}")

        # AC-AS8.10: a sealed sibling run covers nothing. The same build and another build both leave C2 open.
        source = root / "sealed-source"
        source.mkdir()
        _sealable(source, _aa60_records(source, _asked("ask-0001", 1, "A")),
                  [dict(_AA60_STEP, binding_ref="ask-0001", binding=dict(_AA60_BINDING))], prose=_SEED8_PROSE)
        (source / "replay_runtime.py").write_bytes((Path(__file__).resolve().parent / "replay_runtime.py").read_bytes())
        sealed, reason = seal_manifest(source, "none")
        _expect(reason is None and ledger_append(ledger, sealed)[1] is None, f"seal the source run, reason={reason!r}")
        for label, tree in (("other-build", "c" * 64), ("same-build", "a" * 64)):
            run = root / f"reuse-{label}"
            run.mkdir()
            _sealable(run, _aa60_records(run), [dict(_AA60_STEP)], prose=_SEED8_PROSE, tree=tree)
            route = _route_of(run, ledger)
            _expect([item["step_index"] for item in route["open_words"]] == [1] and route["uncertain"] == []
                    and route["steps"][0]["bindings_reused"] == [],
                    f"AC-AS8.10: a sealed {label} run covers nothing, route={route!r}")



def _out_of(fn, *args, **kwargs) -> tuple[int, dict]:
    import contextlib
    import io

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn(*args, **kwargs)
    text = buf.getvalue().strip().splitlines()
    return rc, (json.loads(text[-1]) if text else {})


class _FakeForms:
    """Stands in for author_forms.start_form: records each start, serves nothing."""

    def __init__(self) -> None:
        self.started: list[tuple] = []

    def __call__(self, run_dir, form, ask_id=None, turn=1):
        # A later form of an exchange is recorded with its turn (AC-FA5.5).
        self.started.append((form, ask_id) if turn == 1 else (form, ask_id, turn))
        return {"url": "http://127.0.0.1:9/", "port": 9, "pid": 0}, None


class _FailingForms(_FakeForms):
    """A form starter that records each try and starts nothing."""

    def __call__(self, run_dir, form, ask_id=None, turn=1):
        super().__call__(run_dir, form, ask_id, turn)
        return None, "form_start_failed"


class _SliceClock:
    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def _proposal(run: Path, name: str, **fields) -> Path:
    body = {"trigger": "T1", "prose_step": "E", "phrase": "My Site",
            "proposal": "The site title row shows the My Site screen.",
            "reason": "No row says My Site; the signed-in screen shows the site title.",
            "rows": ["site-title-button"], "observe_path": "sources/observe-0002.xml"}
    body.update(fields)
    path = run / name
    path.write_text(json.dumps({key: value for key, value in body.items() if value is not None}) + "\n", encoding="utf-8")
    return path


def _selftest_ask() -> None:
    """AC-IB3.1, AC-IB3.3, AC-IB3.5, AC-IB3.6, AC-IB4.1, AC-IB4.7: open an ask, wait in slices, read its answer."""
    from author_forms import form_paths, write_answer

    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "ask-run"
        run.mkdir()
        _sealable(run, _aa60_records(run), [dict(_AA60_STEP)], prose=_SEED8_PROSE)
        forms = _FakeForms()
        for label, fields in (("no reason", {"reason": " "}), ("no proposal", {"proposal": None}),
                              ("a row not on the observe", {"rows": ["Not On Screen"]}),
                              ("an observe the run never recorded", {"observe_path": "sources/other.xml"}),
                              ("an unknown trigger", {"trigger": "T9"}), ("an unknown prose step", {"prose_step": "7"})):
            rc, out = _out_of(ask_open, run, 1, _proposal(run, "bad.json", **fields), start=forms)
            _expect(rc == 2 and out.get("reason") == "ask_shape" and forms.started == []
                    and not (run / "asks").exists() and all(row.get("phase") != "ask" for row in _read_jsonl(run / "author-steps.jsonl")),
                    f"AC-IB3.1: a proposal with {label} refuses ask_shape and serves nothing, rc={rc} out={out!r}")

        rc, out = _out_of(ask_open, run, 1, _proposal(run, "proposal.json"), start=forms)
        paths = form_paths(run, "ask", "ask-0001")
        asks = [row for row in _read_jsonl(run / "author-steps.jsonl") if row.get("phase") == "ask"]
        token = paths["token"].read_text(encoding="utf-8").strip() if paths["token"].is_file() else ""
        _expect(rc == 0 and out.get("ask_id") == "ask-0001" and out.get("status") == "pending" and forms.started == [("ask", "ask-0001")]
                and len(asks) == 1 and asks[0]["token_sha256"] == hashlib.sha256(token.encode("utf-8")).hexdigest()
                and asks[0]["rows"] == ["site-title-button"] and asks[0]["trigger"] == "T1" and asks[0]["step_index"] == 1
                and asks[0]["prose_step"] == "E" and asks[0]["observe_path"] == "sources/observe-0002.xml"
                and isinstance(asks[0].get("proposal_sha256"), str),
                f"AC-IB3.5: an ask appends its record with the token's sha256 and starts the form, rc={rc} out={out!r} asks={asks!r}")
        request = json.loads(paths["request"].read_text(encoding="utf-8"))
        _expect("My Site screen for the site" in request.get("prose_text", ""), "the form shows the prose step's text")
        state = json.loads((run / "pause-state.json").read_text(encoding="utf-8")) if (run / "pause-state.json").exists() else {}
        _expect(state.get("open") == {"kind": "ask", "id": "ask-0001"}
                and [row.get("phase") for row in _read_jsonl(run / "author-steps.jsonl")][-2:] == ["ask", "pause"],
                f"plan §5: ask-open pauses the run after it appends the ask, state={state!r}")

        clock = _SliceClock()
        rc, out = _out_of(ask_wait, run, "ask-0001", 50, sleep=clock.sleep, monotonic=clock.monotonic)
        _expect(rc == 0 and out.get("status") == "pending" and 50 <= clock.now <= 51,
                f"AC-IB4.7: ask-wait with no answer returns pending, exit 0, within its slice, rc={rc} out={out!r} t={clock.now}")
        started = time.monotonic()
        rc, out = _out_of(ask_wait, run, "ask-0001", 0.2)
        _expect(rc == 0 and out.get("status") == "pending" and time.monotonic() - started < 2,
                f"AC-IB4.7: a real slice returns on time, rc={rc} out={out!r}")
        for bad in (0, -1, 61):
            rc, out = _out_of(ask_wait, run, "ask-0001", bad)
            _expect(rc == 2 and out.get("reason") == "slice_s", f"a slice of {bad} s is refused, rc={rc} out={out!r}")

        _expect(write_answer(paths, token, {"ask_id": "ask-0001", "choice": "A"}) is None, "bind an A answer")
        rc, out = _out_of(ask_wait, run, "ask-0001", 50, sleep=clock.sleep, monotonic=clock.monotonic)
        answers = [row for row in _read_jsonl(run / "author-steps.jsonl") if row.get("phase") == "ask_answer"]
        _expect(rc == 0 and out.get("status") == "answered" and out.get("choice") == "A" and len(answers) == 1
                and answers[0]["ask_id"] == "ask-0001" and answers[0]["choice"] == "A" and answers[0].get("answered_at"),
                f"AC-IB3.6: a bound A answer is returned and an ask_answer line appended, rc={rc} out={out!r}")
        rc, out = _out_of(ask_status, run, "ask-0001")
        _expect(rc == 0 and out.get("status") == "answered"
                and sum(row.get("phase") == "ask_answer" for row in _read_jsonl(run / "author-steps.jsonl")) == 1,
                "ask-status reads the same answer and appends no second line")

        _unpause(run)
        rc, out = _out_of(ask_open, run, 1, _proposal(run, "second.json", trigger="T4"), start=forms)
        second = form_paths(run, "ask", "ask-0002")
        _expect(rc == 0 and out.get("ask_id") == "ask-0002", f"a second ask gets the next id, out={out!r}")
        write_answer(second, second["token"].read_text(encoding="utf-8").strip(), {"ask_id": "ask-0002", "choice": "C"})
        rc, out = _out_of(ask_status, run, "ask-0002")
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == 0 and out.get("status") == "stopped" and meta.get("status") == "attempted_and_failed"
                and meta.get("failure_reason") == "ask_stopped: 1" and not (run / "seal-manifest.json").exists(),
                f"AC-IB3.3: a C answer ends attempted_and_failed with ask_stopped, rc={rc} out={out!r} meta={meta!r}")

        _unpause(run)
        rc, out = _out_of(ask_open, run, 1, _proposal(run, "third.json"), start=forms)
        third = form_paths(run, "ask", "ask-0003")
        third["answer"].write_text(json.dumps({"choice": "A", "token_sha256": "0" * 64}) + "\n", encoding="utf-8")
        rc, out = _out_of(ask_status, run, "ask-0003")
        _expect(rc == 2 and out.get("reason") == "answer_unbound", f"AC-IB3.4: an unbound answer is rejected, out={out!r}")
        rc, out = _out_of(ask_status, run, "ask-0009")
        _expect(rc == 2 and out.get("reason") == "ask_unknown", f"an ask the run never opened, out={out!r}")

    here = Path(__file__).resolve().parent
    for name in ("author_observe_act.py", "author_forms.py"):
        source = (here / name).read_text(encoding="utf-8")
        _expect(("ask_" + "unanswered") not in source and ("review_" + "unanswered") not in source,
                f"AC-IB4.1: no code path in {name} writes an unanswered failure")



class _FakeDevice(_FakeSession):
    """A fake session client over named screens. A tap on a node moves to the screen ``moves`` names; a new
    session lands on ``launch`` when one is set (the app relaunched), else stays where it was."""

    def __init__(self, screens: dict[str, str], at: str, moves: dict, launch: str | None = None) -> None:
        super().__init__(screens[at])
        self.screens, self.at, self.moves, self.launch = screens, at, moves, launch
        self.taps: list[str] = []

    def boot(self, caps: dict, script: str) -> str:
        if self.launch is not None:
            self.at = self.launch
        return super().boot(caps, script)

    def fetch_source(self, session_id: str) -> str:
        self.source = self.screens[self.at]
        return super().fetch_source(session_id)

    def perform(self, kind: str, bounds: dict, text=None, locator=None) -> None:
        row = next(row for row in candidate_table(self.screens[self.at])["candidates"] if row["bounds"] == bounds)
        self.taps.append(row.get("node_id") or row.get("text"))
        self.at = self.moves.get((self.at, row.get("node_id")), self.at)


class _TickClock(_Clock):
    """Each monotonic read moves one second, so a wait that never settles reaches its deadline."""

    def monotonic(self) -> float:
        self.mono += 1.0
        return self.mono


_POSTS_XML = AA60_SITE_XML.replace("site-title-button", "posts-back-button").replace("LDATm Localhost Test Site", "My Site")
_SCREENS = {"sign-in": AA60_SIGN_IN_XML, "site": AA60_SITE_XML, "posts": _POSTS_XML}
_MOVES = {("sign-in", "continueButton"): "site", ("site", "Blog Details Table"): "posts"}


def _paused_run(root: Path, name: str) -> Path:
    """An AA60-shaped run paused on an answered ask: one departed tap, one probe and its return tap, and a
    plan that no stamp accepted."""
    run = root / "runs" / name
    run.mkdir(parents=True)
    _write_intake(run)
    intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
    (run / "prose.md").write_text(_SEED8_PROSE, encoding="utf-8")
    intake.update(run_id=name, test_source={"kind": "prose", "path": str(run / "prose.md")})
    intake["target"]["build"] = {"tree_sha256": "a" * 64}
    (run / "intake.json").write_text(json.dumps(intake), encoding="utf-8")
    _write_lines(run / "author-steps.jsonl", [
        _observed(run, 1, AA60_SIGN_IN_XML, "observe-0001.xml"),
        _committed(candidate_id="c2", settle_outcome="departed", min_polls=2, deadline_s=15),
        _observed(run, 2, AA60_SITE_XML, "observe-0002.xml"),
        _committed(2, candidate_id="c2", probe=True),
        _observed(run, 3, _POSTS_XML, "observe-0003.xml"),
        _committed(3, candidate_id="c1", helper="return"),
        _observed(run, 4, AA60_SITE_XML, "observe-0004.xml"),
        *_asked("ask-0001", 1, "A"),
    ])
    (run / "author-plan.json").write_text(json.dumps({"steps": [dict(_AA60_STEP, candidate_id="c2", authored_rung="id")]}),
                                          encoding="utf-8")
    (run / "author-session.json").write_text(json.dumps({"session_id": "live-1", "appium_url": "http://127.0.0.1:4723"}),
                                             encoding="utf-8")
    return run


def _selftest_ask_input() -> None:
    """Arm C, permission policy row "one normalising function": ``ask-status --input`` keys an ask by the
    sha256 of the tool input's ``canonical_json``, so the gate and the handler carry no normaliser."""
    from author_forms import form_paths, write_answer
    from replay_runtime import canonical_json

    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "ask-input"
        run.mkdir()
        _sealable(run, _aa60_records(run), [dict(_AA60_STEP)], prose=_SEED8_PROSE)
        forms = _FakeForms()
        source = _proposal(run, "asks-deferred.json")
        tool_input = dict(json.loads(source.read_text(encoding="utf-8")), step_index=1)
        # The runner writes deferred_tool_use.input as the proposal file, byte for byte.
        source.write_text(json.dumps(tool_input) + "\n", encoding="utf-8")
        reordered = json.dumps(dict(reversed(list(tool_input.items()))))
        altered = json.dumps(dict(tool_input, proposal=tool_input["proposal"] + " Also the header."))

        rc, out = _out_of(ask_status_input, run, reordered)
        _expect(rc == 0 and out.get("status") == "unasked", f"a well-formed input with no ask is unasked, rc={rc} out={out!r}")
        for label, raw, field in (("an unknown trigger", json.dumps(dict(tool_input, trigger="T9")), "trigger"),
                                  ("a row not on the observe", json.dumps(dict(tool_input, rows=["Nope"])), "rows"),
                                  ("step_index 0", json.dumps(dict(tool_input, step_index=0)), "step_index")):
            rc, out = _out_of(ask_status_input, run, raw)
            _expect(rc == 2 and out.get("reason") == "ask_shape" and out.get("field") == field,
                    f"AC-IB3.1: {label} refuses ask_shape before any ask opens, rc={rc} out={out!r}")
        rc, out = _out_of(ask_status_input, run, "not json")
        _expect(rc == 2 and out.get("reason") == "input_unreadable", f"input that is not a JSON object, out={out!r}")

        rc, out = _out_of(ask_open, run, 1, source, start=forms, arm="C", session_id="sess-1", spend_usd=1.5, turns=4,
                          tool_use_id="toolu_01", tool_name="mcp__ldatm__ask")
        ask = next(row for row in _read_jsonl(run / "author-steps.jsonl") if row.get("phase") == "ask")
        state = json.loads((run / "pause-state.json").read_text(encoding="utf-8"))
        _expect(rc == 0 and ask.get("input_sha256") == hashlib.sha256(canonical_json(tool_input)).hexdigest()
                and state.get("deferred_tool_use") == {"id": "toolu_01", "name": "mcp__ldatm__ask", "input": tool_input}
                and state.get("session_id") == "sess-1" and state.get("arm") == "C",
                f"IB31: ask-open records the input's sha256, and pause-state.json keeps deferred_tool_use, "
                f"rc={rc} ask={ask!r} state={state!r}")
        # FA44 (plan step 2.4): the runner pauses again on the same ask after a read segment, to record its
        # spend, turns and session id. That pause passes no deferred call, and the first one is kept.
        again = pause(run, open_kind="ask", open_id="ask-0001", arm="C", session_id="sess-1", spend_usd=1.75, turns=6)
        _expect(again.get("deferred_tool_use") == state["deferred_tool_use"] and again.get("spend_usd") == 1.75
                and again.get("turns") == 6 and again.get("paused_at") == state.get("paused_at")
                and json.loads((run / "pause-state.json").read_text(encoding="utf-8")) == again,
                f"a second pause on the same ask keeps deferred_tool_use as first written, again={again!r}")
        other = pause(Path(tmp), open_kind="ask", open_id="ask-0002", arm="C", session_id="sess-1")
        _expect("deferred_tool_use" not in other, f"a pause with no earlier state carries no deferred call, other={other!r}")
        (Path(tmp) / "pause-state.json").write_text(json.dumps(again) + "\n", encoding="utf-8")
        moved = pause(Path(tmp), open_kind="ask", open_id="ask-0002", arm="C", session_id="sess-1")
        _expect("deferred_tool_use" not in moved, f"a pause on another ask does not carry the first ask's deferred call, moved={moved!r}")
        # FA71: `resume` removes pause-state.json. A pause that follows it is told the call again, from the file
        # the runner wrote when the ask was deferred, and writes it as `ask-open` did.
        call = _deferred_call(run, "toolu_01", "mcp__ldatm__ask", source.name)
        (run / "pause-state.json").unlink()
        back = pause(run, open_kind="ask", open_id="ask-0001", arm="C", session_id="sess-2", spend_usd=2.0, turns=7, deferred=call)
        _expect(call == state["deferred_tool_use"] and back.get("deferred_tool_use") == state["deferred_tool_use"]
                and back.get("session_id") == "sess-2",
                f"FA71: a pause after resume that passes the call writes it as first written, back={back!r}")
        outside = Path(tmp) / "elsewhere.json"
        outside.write_text(json.dumps(tool_input), encoding="utf-8")
        (run / "no-object.json").write_text("[1]", encoding="utf-8")
        _expect(all(_deferred_call(run, *parts) is None for parts in (
            ("toolu_01", "mcp__ldatm__ask", "missing.json"), ("toolu_01", "mcp__ldatm__ask", str(outside)),
            ("toolu_01", "mcp__ldatm__ask", "no-object.json"), ("", "mcp__ldatm__ask", source.name),
            ("toolu_01", None, source.name), ("toolu_01", "mcp__ldatm__ask", None))),
            "FA71: a call with a part missing, or an input that is not a JSON object inside the run folder, is not written")
        (run / "pause-state.json").write_text(json.dumps(again) + "\n", encoding="utf-8")
        rc, out = _out_of(ask_status_input, run, reordered)
        _expect(rc == 0 and out.get("status") == "pending" and out.get("ask_id") == "ask-0001",
                f"the same input in another key order finds the ask, pending, rc={rc} out={out!r}")
        paths = form_paths(run, "ask", "ask-0001")
        write_answer(paths, paths["token"].read_text(encoding="utf-8").strip(), {"ask_id": "ask-0001", "choice": "A"})
        rc, out = _out_of(ask_status_input, run, reordered)
        _expect(rc == 0 and out.get("status") == "answered" and out.get("choice") == "A" and out.get("ask_id") == "ask-0001",
                f"a bound answer for this exact input is answered, rc={rc} out={out!r}")
        rc, out = _out_of(ask_status_input, run, altered)
        _expect(rc == 0 and out.get("status") == "unasked",
                f"an answer for a near-miss input is not an answer, rc={rc} out={out!r}")


def _selftest_pause_resume() -> None:
    """AC-IB4.2-AC-IB4.5, AC-IB5.4: pause closes the session, resume checks the screen and rebuilds it."""
    from author_forms import form_paths, form_token, write_answer

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "subjects"
        (root / "toolchains" / "appium" / "wda-derived").mkdir(parents=True)

        def answered(run: Path) -> None:
            paths = form_paths(run, "ask", "ask-0001")
            write_answer(paths, form_token(paths["token"]), {"ask_id": "ask-0001", "choice": "A"})

        run = _paused_run(root, "matched")
        device = _FakeDevice(_SCREENS, "posts", _MOVES)
        device.alive.add("live-1")
        clock = _TickClock()
        clock.wall = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
        state = pause(run, open_kind="ask", open_id="ask-0001", arm="A", spend_usd=1.25, turns=7,
                      transport=device, clock=clock)
        saved = json.loads((run / "pause-state.json").read_text(encoding="utf-8"))
        pauses = [row for row in _read_jsonl(run / "author-steps.jsonl") if row.get("phase") == "pause"]
        _expect(device.quits == ["live-1"] and not (run / "author-session.json").exists() and saved == state
                and saved["open"] == {"kind": "ask", "id": "ask-0001"} and saved["arm"] == "A" and saved["committed_steps"] == 1
                and saved["spend_usd"] == 1.25 and saved["turns"] == 7 and saved["paused_at"] and len(pauses) == 1,
                f"AC-IB4.3: pause sends one session delete, writes the state file and a pause record, state={saved!r}")
        rc, out = _out_of(resume, run, transport=device, clock=clock)
        _expect(rc == PAUSED_EXIT and out.get("reason") == "answer_pending" and len(device.boots) == 0,
                f"AC-IB4.1: no bound answer keeps the run paused and boots nothing, rc={rc} out={out!r}")

        answered(run)
        device.at = "site"
        clock.wall = datetime(2026, 12, 9, 12, 30, tzinfo=timezone.utc)
        rc, out = _out_of(resume, run, transport=device, clock=clock)
        resumed = [row for row in _read_jsonl(run / "author-steps.jsonl") if row.get("phase") == "resume"]
        _expect(rc == 0 and out.get("resume") == "matched" and len(device.boots) == 1 and device.boots[0]["no_reset"] is True
                and resumed and resumed[-1]["result"] == "matched" and resumed[-1]["paused_s"] == 1800.0
                and not (run / "pause-state.json").exists() and device.taps == [] and out.get("spend_usd") == 1.25,
                f"AC-IB4.4: resume on the matching screen records matched, rc={rc} out={out!r} rows={resumed!r}")

        run = _paused_run(root, "rebuilt")
        device = _FakeDevice(_SCREENS, "posts", _MOVES, launch="sign-in")
        device.alive.add("live-1")
        pause(run, open_kind="ask", open_id="ask-0001", arm="A", transport=device, clock=clock)
        answered(run)
        rc, out = _out_of(resume, run, transport=device, clock=clock)
        resumed = [row for row in _read_jsonl(run / "author-steps.jsonl") if row.get("phase") == "resume"]
        _expect(rc == 0 and out.get("resume") == "rebuilt" and device.taps == ["continueButton"] and device.at == "site"
                and resumed[-1]["result"] == "rebuilt",
                f"AC-IB4.2, AC-IB5.4: a moved screen replays the committed non-probe steps and records rebuilt, "
                f"rc={rc} out={out!r} taps={device.taps!r}")

        run = _paused_run(root, "blocked")
        device = _FakeDevice(_SCREENS, "posts", {}, launch="sign-in")
        device.alive.add("live-1")
        pause(run, open_kind="ask", open_id="ask-0001", arm="A", transport=device, clock=clock)
        answered(run)
        rc, out = _out_of(resume, run, transport=device, clock=clock)
        state = json.loads((run / "pause-state.json").read_text(encoding="utf-8")) if (run / "pause-state.json").exists() else {}
        resumed = [row for row in _read_jsonl(run / "author-steps.jsonl") if row.get("phase") == "resume"]
        _expect(rc == PAUSED_EXIT and out.get("reason") == "resume_blocked: screen_mismatch" and resumed[-1]["result"] == "blocked"
                and state.get("resume_blocked") == "screen_mismatch",
                f"AC-IB4.2: a rebuilt screen that still differs records blocked and stays paused, rc={rc} out={out!r}")

        run = _paused_run(root, "reset-changed")
        intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
        script = root / "reset-state.sh"
        script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        intake["target"]["reset_script"] = str(script)
        intake["provision"]["reset_script_sha256"] = hashlib.sha256(script.read_bytes()).hexdigest()
        (run / "intake.json").write_text(json.dumps(intake), encoding="utf-8")
        ran: list[str] = []
        device = _FakeDevice(_SCREENS, "posts", _MOVES, launch="sign-in")
        device.alive.add("live-1")
        pause(run, open_kind="ask", open_id="ask-0001", arm="A", transport=device, clock=clock)
        answered(run)
        rc, out = _out_of(resume, run, transport=device, clock=clock, run_script=lambda path: ran.append(path) or True)
        _expect(rc == 0 and out.get("resume") == "rebuilt" and ran == [str(script)],
                f"AC-IB4.2: rebuild runs the intake's pinned reset script, rc={rc} out={out!r} ran={ran!r}")
        script.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        pause(run, open_kind="ask", open_id="ask-0001", arm="A", transport=device, clock=clock)
        device.at = "posts"
        ran.clear()
        rc, out = _out_of(resume, run, transport=device, clock=clock, run_script=lambda path: ran.append(path) or True)
        _expect(rc == PAUSED_EXIT and ran == [], f"a reset script that changed since the Glance never runs, rc={rc} out={out!r}")

        # AC-IB4.5: paused time is excluded from the stage cap and the step clock.
        paused = root / "runs" / "clock"
        paused.mkdir()
        start = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
        _write_lines(paused / "author-steps.jsonl", [
            {"phase": "observe", "step_index": 1, "started_at": _stamp(start), "duration_s": 1.0},
            {"phase": "pause", "paused_at": _stamp(start + timedelta(minutes=1))},
            {"phase": "resume", "result": "matched", "resumed_at": _stamp(start + timedelta(minutes=66)), "paused_s": 3900.0},
        ])
        _expect(enforce_breaker(paused, 1, start + timedelta(minutes=70)) is None,
                "AC-IB4.5: 65 paused minutes do not count toward the 60-minute stage cap")
        _expect(enforce_breaker(paused, 1, start + timedelta(minutes=130)) == 3,
                "the stage cap still fires on 64 unpaused minutes")
        ongoing = root / "runs" / "clock-ongoing"
        ongoing.mkdir()
        _write_lines(ongoing / "author-steps.jsonl", [
            {"phase": "observe", "step_index": 1, "started_at": _stamp(start), "duration_s": 1.0},
            {"phase": "pause", "paused_at": _stamp(start + timedelta(minutes=1))},
        ])
        _expect(enforce_breaker(ongoing, 1, start + timedelta(hours=20)) is None,
                "AC-IB4.1: a run paused overnight is not stopped by the clock")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ledger = root / "ledger" / "authored.jsonl"
        timed = root / "timed"
        timed.mkdir()
        _sealable(timed, [_observed(timed, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                          {"phase": "pause", "paused_at": "2026-12-03T12:00:02+00:00"},
                          {"phase": "resume", "result": "matched", "resumed_at": "2026-12-03T12:30:02+00:00",
                           "paused_s": 1800.0}],
                  [{"step_index": 1, "prose_ref": [1]}])
        rc, out = _finalize_out(timed, ledger=ledger)
        meta = json.loads((timed / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == 0 and meta.get("paused_s") == 1800.0 and meta.get("duration_s") == 2.0,
                f"AC-IB4.5: finalize records paused_s and keeps it out of duration_s, rc={rc} out={out!r} meta={meta!r}")
        buf_rc, buf_out = _out_of(main, ["pause", "--run-dir", str(timed), "--open-kind", "ask", "--open-id", "ask-0001",
                                         "--arm", "B"])
        _expect(buf_rc == 0 and buf_out.get("arm") == "B" and (timed / "pause-state.json").is_file(),
                f"the pause CLI writes the state, rc={buf_rc} out={buf_out!r}")
        buf_rc, buf_out = _out_of(main, ["resume", "--run-dir", str(root / "nowhere")])
        _expect(buf_rc == 2 and buf_out.get("reason") == "not_paused", f"the resume CLI, rc={buf_rc} out={buf_out!r}")

    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        _write_lines(run / "author-steps.jsonl", [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml")])
        row = next(row for row in candidate_table(STUDIO_FIXTURE_XML)["candidates"] if row.get("strongest_unique") == "id")
        rc = run_act(run, 1, candidate_id=row["candidate_id"], authored_rung="id", gesture="tap",
                     fetch=lambda: STUDIO_FIXTURE_XML, clock=_TickClock(), probe=True)
        act = [line for line in _read_jsonl(run / "author-steps.jsonl") if line.get("phase") == "act"][-1]
        _expect(rc == 0 and act.get("probe") is True and act.get("committed") is True,
                f"AC-IB5.4: act --probe records probe true, rc={rc} act={act!r}")



def _triggers_of(out: dict) -> list[str]:
    return sorted({item["trigger"] for item in out.get("items", [])})


def _selftest_review_gate() -> None:
    """AC-IB6.1-AC-IB6.5, AC-IB6.7, AC-IB1.5, AC-IB1.7: R1-R5 hold a run for review; a bound decision ends it."""
    from author_forms import form_paths, form_token, write_answer

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ledger = root / "ledger" / "authored.jsonl"

        def simple(name: str, step: dict | None = None, prose: str = "1. Tap Create.\n", **kwargs) -> Path:
            run = root / name
            run.mkdir()
            _sealable(run, [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed()],
                      [dict({"step_index": 1, "prose_ref": [1]}, **(step or {}))], prose=prose, **kwargs)
            return run

        forms = _FakeForms()
        clean = simple("no-trigger")
        rc, out = _finalize_out(clean, ledger=ledger, start=forms)
        seal = json.loads((clean / "seal-manifest.json").read_text(encoding="utf-8")) if rc == 0 else {}
        _expect(rc == 0 and _status_of(clean) == "authored" and seal.get("review") == "none" and forms.started == [],
                f"AC-IB6.5: a run with no trigger seals with review none and serves no form, rc={rc} out={out!r}")

        held: dict[str, Path] = {}

        def awaits(label: str, run: Path, wanted: list[str]) -> None:
            forms = _FakeForms()
            rc, out = _finalize_out(run, ledger=ledger, start=forms)
            request = json.loads((run / "review-request.json").read_text(encoding="utf-8")) if (run / "review-request.json").exists() else {}
            _expect(rc == PAUSED_EXIT and _status_of(run) == "awaiting_review" and _triggers_of(out) == wanted
                    and not (run / "seal-manifest.json").exists() and forms.started == [("review", None)]
                    and len(request.get("steps", [])) == len(json.loads((run / "author-ir.json").read_text())["steps"])
                    and [item["id"] for item in request.get("items", [])] == [item["id"] for item in out["items"]],
                    f"AC-IB6.1: {label} alone sets awaiting_review, serves the form and seals nothing, rc={rc} out={out!r}")
            held[label] = run

        awaits("R1 prose_unnumbered", simple("r1", {"prose_ref": []}, prose="- Add a verse block\n"), ["R1"])
        dismiss = root / "r2"
        dismiss.mkdir()
        screen = _alert_xml("Tip", ("OK",))
        ok = next(row["candidate_id"] for row in page_rows(screen) if row["name"] == "OK")
        _sealable(dismiss, [_observed(dismiss, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                            _observed(dismiss, 2, screen, "observe-0002.xml"), _committed(2, candidate_id=ok),
                            _observed(dismiss, 3, STUDIO_FIXTURE_XML, "observe-0003.xml")],
                  [{"step_index": 1, "prose_ref": [1]}, {"step_index": 2, "prose_ref": [], "helper_kind": "dismiss"}])
        awaits("R2 helper step", dismiss, ["R2"])
        asked = root / "r3"
        asked.mkdir()
        _sealable(asked, _aa60_records(asked, _asked("ask-0001", 1, "A")),
                  [dict(_AA60_STEP, binding_ref="ask-0001", binding=dict(_AA60_BINDING))], prose=_SEED8_PROSE)
        awaits("R3 answered ask", asked, ["R3"])
        awaits("R4 low_confidence", simple("r4", {"low_confidence": True}), ["R4"])
        awaits("R4 deadline above 15", simple("r4-deadline", {"deadline_s": 30}), ["R4"])
        awaits("R5 setup_covers", simple("r5", {"prose_ref": [2]}, prose="1. Sign in.\n2. Tap Create.\n",
                                        setup_covers=[1]), ["R5"])
        edited = simple("r5-edited")
        intake = json.loads((edited / "intake.json").read_text(encoding="utf-8"))
        intake["test_source"]["title"] = "edited after the Glance"
        (edited / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
        awaits("R5 intake edited", edited, ["R5"])
        awaits("R5 intake never approved", simple("r5-unrecorded", approved=False), ["R5"])
        rc, out = _finalize_out(held["R4 low_confidence"], ledger=ledger)
        _expect(rc == 2 and out.get("reason") == "awaiting_review",
                f"AC-IB10.1: finalize again on a run awaiting review refuses, never works around it, out={out!r}")

        def decide(run: Path, decision: dict) -> tuple[int, dict]:
            paths = form_paths(run, "review")
            paths["answer"].unlink(missing_ok=True)
            _expect(write_answer(paths, form_token(paths["token"]), decision) is None, "bind a decision")
            return _out_of(review_status, run, ledger=ledger)

        run = held["R2 helper step"]
        rc, out = _out_of(review_status, run, ledger=ledger)
        _expect(rc == 0 and out.get("status") == "pending" and _status_of(run) == "awaiting_review",
                f"AC-IB4.1: no decision yet is pending, never a failure, rc={rc} out={out!r}")
        items = {item["id"]: "keep" for item in json.loads((run / "review-request.json").read_text())["items"]}
        rc, out = decide(run, {"decision": "approve", "reviewer": "owner", "decisions": items, "justification": " "})
        _expect(rc == 2 and out.get("reason") == "justification" and _status_of(run) == "awaiting_review"
                and not (run / "seal-manifest.json").exists(),
                f"AC-IB6.3: an approval without a justification is rejected and the run stays awaiting_review, out={out!r}")
        rc, out = decide(run, {"decision": "approve", "reviewer": "owner", "decisions": items,
                               "justification": "The tip alert is harmless and dismissing it is the intended path."})
        token = form_paths(run, "review")["token"].read_text(encoding="utf-8").strip()
        seal = json.loads((run / "seal-manifest.json").read_text(encoding="utf-8")) if (run / "seal-manifest.json").exists() else {}
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        review = seal.get("review") if isinstance(seal.get("review"), dict) else {}
        _expect(rc == 0 and _status_of(run) == "authored" and review.get("token_sha256") == hashlib.sha256(token.encode()).hexdigest()
                and review.get("reviewer") == "owner" and review.get("decisions") == items and meta.get("review", {}).get("reviewer") == "owner"
                and meta["seal"]["manifest_sha256"] == hashlib.sha256((run / "seal-manifest.json").read_bytes()).hexdigest()
                and json.loads(ledger.read_bytes().splitlines()[-1])["run_id"] == "r2",
                f"AC-IB6.4: an approval seals with the token's sha256 and writes the review, rc={rc} out={out!r} seal={seal!r}")

        run = held["R4 low_confidence"]
        rc, out = decide(run, {"decision": "reject", "reason": ""})
        _expect(rc == 2 and out.get("reason") == "reason" and _status_of(run) == "awaiting_review",
                f"AC-IB6.2: a rejection with an empty reason is rejected, out={out!r}")
        rc, out = decide(run, {"decision": "reject", "reason": "the step guessed its target"})
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == 0 and meta.get("status") == "attempted_and_failed"
                and meta.get("failure_reason") == "review_rejected: the step guessed its target"
                and not (run / "seal-manifest.json").exists(),
                f"AC-IB6.2: a rejection ends attempted_and_failed with its reason, out={out!r} meta={meta!r}")
        run = held["R4 deadline above 15"]
        rc, out = decide(run, {"decision": "prevent_in_setup", "note": "warm the cache in setup"})
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == 0 and meta.get("failure_reason") == "review_returned: prevent_in_setup: warm the cache in setup",
                f"AC-IB6.2: prevent in setup ends the run for a new Glance, out={out!r} meta={meta!r}")
        rc, out = _out_of(review_status, clean, ledger=ledger)
        _expect(rc == 2 and out.get("reason") == "not_awaiting_review", f"no review to apply on a sealed run, out={out!r}")


def _selftest_review_assist() -> None:
    """AC-IB6.4, AC-IB9.1: a helper step the reviewer keeps as an approved assist is stamped as one before
    the seal, so what replays is what was reviewed; a kept assist outside its limits seals nothing."""
    import contextlib
    import io

    from author_forms import form_paths, form_token, write_answer
    from author_stamp import stamp

    screen = _alert_xml("Tip", ("OK",))
    ok = next(row["candidate_id"] for row in page_rows(screen) if row["name"] == "OK")
    create = next(row["candidate_id"] for row in page_rows(STUDIO_FIXTURE_XML) if row["name"] == "floatingCreateButton")

    def held(run: Path, trigger: dict | None) -> list[dict]:
        run.mkdir()
        act = {"gesture": "tap", "min_polls": 2, "deadline_s": 15}
        records = [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
                   _committed(1, candidate_id=create, prose_ref=1, **act),
                   _observed(run, 2, screen, "observe-0002.xml"), _committed(2, candidate_id=ok, **act),
                   _observed(run, 3, STUDIO_FIXTURE_XML, "observe-0003.xml"),
                   _committed(3, candidate_id=create, prose_ref=2, **act)]
        helper = {"step_index": 2, "candidate_id": ok, "authored_rung": "id", "prose_ref": [], "helper_kind": "dismiss"}
        if trigger is not None:
            helper["assist_trigger"] = trigger
        steps = [{"step_index": 1, "candidate_id": create, "authored_rung": "id", "prose_ref": [1]}, helper,
                 {"step_index": 3, "candidate_id": create, "authored_rung": "id", "prose_ref": [2]}]
        _sealable(run, records, [], prose="1. Tap Create.\n2. Tap Create again.\n")
        (run / "author-plan.json").write_text(json.dumps({"steps": steps}) + "\n", encoding="utf-8")
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        meta["steps_sha256"] = hashlib.sha256((run / "author-steps.jsonl").read_bytes()).hexdigest()
        (run / "author-meta.json").write_text(json.dumps(meta) + "\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            _expect(stamp(run) == 0, f"the review-assist fixture {run.name} must stamp")
        rc, out = _finalize_out(run, ledger=ledger)
        _expect(rc == PAUSED_EXIT and [item["trigger"] for item in out.get("items", [])] == ["R2"],
                f"the dismiss helper step holds {run.name} for review, rc={rc} out={out!r}")
        return out["items"]

    def approve(run: Path, items: list[dict]) -> tuple[int, dict]:
        paths = form_paths(run, "review")
        answer = {"decision": "approve", "reviewer": "owner", "decisions": {item["id"]: "approved_assist" for item in items},
                  "justification": "The tip alert is the app's own and harmless; replay may dismiss it."}
        _expect(write_answer(paths, form_token(paths["token"]), answer) is None, "bind the approval")
        return _out_of(review_status, run, ledger=ledger)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ledger = root / "ledger" / "authored.jsonl"
        run = root / "kept-as-assist"
        items = held(run, {"type": "XCUIElementTypeAlert", "label": "Tip"})
        _expect(items[0].get("helper_kind") == "dismiss",
                f"AC-IB6.4: the helper step's review item names its helper kind, items={items!r}")
        _expect(items[0].get("assist_trigger") == {"type": "XCUIElementTypeAlert", "label": "Tip"},
                f"IB56: the helper step's review item carries the trigger stamp checked, items={items!r}")
        rc, out = approve(run, items)
        ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8"))
        seal = json.loads((run / "seal-manifest.json").read_text(encoding="utf-8")) if (run / "seal-manifest.json").exists() else {}
        _expect(rc == 0 and _status_of(run) == "authored" and [step.get("kind") for step in ir["steps"]] == [None, "assist", None]
                and ir["steps"][1].get("before_step") == 3 and verify_seal(run, ledger).get("seal") == "sealed"
                and (seal.get("review") or {}).get("decisions") == {items[0]["id"]: "approved_assist"},
                f"AC-IB9.1: an approved assist is stamped before the seal and the seal verifies, rc={rc} out={out!r} "
                f"ir={ir['steps']!r}")

        run = root / "kept-after-an-assist-stamp"
        items = held(run, {"type": "XCUIElementTypeAlert", "label": "Tip"})
        paths = form_paths(run, "review")
        answer = {"decision": "approve", "reviewer": "owner", "decisions": {items[0]["id"]: "approved_assist"},
                  "justification": "first answer"}
        _expect(write_answer(paths, form_token(paths["token"]), answer) is None, "bind the first approval")
        with contextlib.redirect_stdout(io.StringIO()):
            _expect(stamp(run) == 0, "a stamp while the first approval is bound")
        paths["answer"].unlink()
        answer = dict(answer, decisions={items[0]["id"]: "keep"}, justification="Keep the dismissal as a regular step.")
        _expect(write_answer(paths, form_token(paths["token"]), answer) is None, "bind the second approval")
        rc, out = _out_of(review_status, run, ledger=ledger)
        ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8"))
        _expect(rc == 0 and [step.get("kind") for step in ir["steps"]] == [None, None, None]
                and verify_seal(run, ledger).get("seal") == "sealed",
                f"AC-IB9.1: an approval that keeps the step seals no assist left by an earlier stamp, rc={rc} out={out!r} "
                f"ir={ir['steps']!r}")

        # F40, AC-AS14.1(c)(d)(e): an item the form bars keeps its trigger when an earlier stamp left one. An
        # answer that still says "approved assist" is refused by review_status, stamps nothing and seals nothing.
        for mark in ("multi_action", "t2_answered"):
            run = root / f"barred-{mark}"
            items = held(run, {"type": "XCUIElementTypeAlert", "label": "Tip"})
            request_path = form_paths(run, "review")["request"]
            request = json.loads(request_path.read_text(encoding="utf-8"))
            for item in request["items"]:
                item[mark] = True
            request_path.write_text(json.dumps(request) + "\n", encoding="utf-8")
            before = (run / "author-ir.json").read_bytes()
            rc, out = approve(run, items)
            _expect(rc == 2 and out.get("reason") == "decisions" and _status_of(run) == "awaiting_review"
                    and not (run / "seal-manifest.json").exists() and (run / "author-ir.json").read_bytes() == before
                    and not form_paths(run, "review")["answer"].exists(),
                    f"AC-AS14.1: an approved assist on an item marked {mark} is refused end to end, rc={rc} out={out!r}")

        run = root / "no-trigger"
        items = held(run, None)
        before = (run / "author-ir.json").read_bytes()
        rc, out = approve(run, items)
        # IB56: with no trigger the form never offers "approved assist", so an answer that sets it is rejected
        # as a bad decision before any stamp runs (it was refused later, at the stamp, as assist_limits).
        _expect("assist_trigger" not in items[0] and rc == 2 and out.get("reason") == "decisions"
                and _status_of(run) == "awaiting_review"
                and not (run / "seal-manifest.json").exists() and (run / "author-ir.json").read_bytes() == before
                and not form_paths(run, "review")["answer"].exists(),
                f"AC-IB9.2: a kept assist with no exact trigger seals nothing and the decision is set aside, out={out!r}")


def _selftest_assist_marks() -> None:
    """AC-AS14.1(c)(d)(e), AC-AS14.3: a helper step's review item says whether its step answered an alert or
    sheet with more than one action, and whether a T2 ask was answered at its step_index. The form offers no
    assist choice for either, also where an earlier stamp left a trigger on the step."""
    from author_forms import ITEM_DECISIONS, _item_choices, assist_offered

    tip = {"type": "XCUIElementTypeAlert", "label": "Tip"}

    def asked(trigger: str, row: str) -> list[dict]:
        return [dict(line, trigger=trigger) if line["phase"] == "ask" else line
                for line in _asked("ask-0001", 2, "A", prose_step=1, phrase=None, rows=(row,))]

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        def helper_item(name: str, buttons: tuple, kind: str, trigger: str | None = None, sheet: bool = False):
            run = root / name
            run.mkdir()
            screen = _alert_xml("Tip", buttons)
            if sheet:
                screen = screen.replace("XCUIElementTypeAlert", "XCUIElementTypeSheet")
            tapped = next(row["candidate_id"] for row in page_rows(screen) if row["name"] == buttons[0])
            act = _committed(2, candidate_id=tapped, helper=kind)
            asks = asked(trigger, tapped) if trigger else []
            _sealable(run, [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                            _observed(run, 2, screen, "observe-0002.xml"), *asks, act,
                            _observed(run, 3, STUDIO_FIXTURE_XML, "observe-0003.xml")],
                      [{"step_index": 1, "prose_ref": [1]},
                       {"step_index": 2, "prose_ref": [], "helper_kind": kind, "assist_trigger": dict(tip)}])
            rows = _read_jsonl(run / "author-steps.jsonl")
            ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8"))
            route = {"prose_unnumbered": False, "deviations": {"asked": []}, "steps": []}
            items = _review_items(run, rows, ir, route, [])
            helpers = [item for item in items if item.get("helper_kind")]
            _expect(len(helpers) == 1 and helpers[0]["trigger"] == "R2" and helpers[0].get("assist_trigger") == tip
                    and all("multi_action" not in item and "t2_answered" not in item
                            for item in items if not item.get("helper_kind")),
                    f"{name}: one R2 helper item, and only it carries the marks, items={items!r}")
            return helpers[0], act

        def marks(item: dict) -> tuple:
            return item.get("multi_action"), item.get("t2_answered"), assist_offered(item)

        single, _act = helper_item("single", ("OK",), "dismiss")
        _expect(marks(single) == (False, False, True) and ASSIST_DECISION in _item_choices(single),
                f"AC-AS14.3(a)(b): a single-dismiss helper step raises R2 and may be kept as an assist, item={single!r}")

        choice, _act = helper_item("two-actions", ("Not now", "Rate"), "unplanned_screen", trigger="T2")
        _expect(marks(choice) == (True, True, False) and _item_choices(choice) == ITEM_DECISIONS,
                f"AC-AS14.1(c)(d): a step that answered a two-action alert is offered no assist choice, item={choice!r}")

        bare, _act = helper_item("two-actions-no-ask", ("Not now", "Rate"), "dismiss")
        _expect(marks(bare) == (True, False, False),
                f"AC-AS14.1(c): two actions alone bar the assist choice, item={bare!r}")

        sheet, _act = helper_item("sheet-two-actions", ("Not now", "Rate"), "dismiss", sheet=True)
        _expect(marks(sheet) == (True, False, False),
                f"AC-AS14.1(c): a sheet with two actions bars the assist choice, item={sheet!r}")

        answered, act = helper_item("t2-answer", ("OK",), "unplanned_screen", trigger="T2")
        _expect(act.get("helper") == "unplanned_screen" and marks(answered) == (False, True, False)
                and _item_choices(answered) == ITEM_DECISIONS,
                f"AC-AS14.1(e), AC-AS1.1(c): a T2 answer act with helper unplanned_screen is offered no assist choice, "
                f"item={answered!r}")

        other, _act = helper_item("t1-answer", ("OK",), "unplanned_screen", trigger="T1")
        _expect(marks(other) == (False, False, True),
                f"AC-AS14.1(e): an answered ask whose trigger is not T2 bars no assist choice, item={other!r}")


def _grid_xml(photos=("Photo A", "Photo B", "Photo B", "Photo B"), *, top: int = 340, name: str = "Photos grid", toolbar: str = "") -> str:
    """A synthetic photo grid: one named container, 657 high, and photos that share labels, three to a row."""
    cells = "".join(
        f'<XCUIElementTypeImage type="XCUIElementTypeImage" name="{label}" label="{label}" x="{131 * (n % 3)}"'
        f' y="{top + 131 * (n // 3)}" width="131" height="131" visible="true"/>'
        for n, label in enumerate(photos)
    )
    return ('<?xml version="1.0"?><XCUIElementTypeApplication type="XCUIElementTypeApplication" name="Fixture" label="Fixture"'
            ' x="0" y="0" width="393" height="852" visible="true">'
            f'<XCUIElementTypeOther type="XCUIElementTypeOther" name="{name}" label="{name}" x="0" y="{top}" width="393"'
            f' height="657" visible="true">{cells}</XCUIElementTypeOther>'
            '<XCUIElementTypeButton type="XCUIElementTypeButton" name="doneButton" label="Done" x="330" y="60" width="50"'
            f' height="30" visible="true"/>{toolbar}</XCUIElementTypeApplication>')


def _act_on(root: Path, name: str, before: str, polls: list[str], *, pick, rung: str, gesture: str = "tap", **fields):
    """Observe `before`, act on the row `pick` chooses, and settle on `polls`. Returns rc, the act line, the sink, stdout."""
    import contextlib
    import io

    run = root / name
    run.mkdir()
    _expect(run_observe(run, 1, xml_text=before) == 0, f"{name}: the fixture screen must observe")
    row = [item for item in _last_observe(run)["candidates"] if pick(item)][0]
    sink = _Sink()
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        rc = run_act(run, 1, candidate_id=row["candidate_id"], authored_rung=rung, gesture=gesture,
                     transport=sink, fetch=_scripted(polls), **fields)
    return rc, _act_line(run), sink, said.getvalue()


def _last_observe(run: Path) -> dict:
    return [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "observe"][-1]


def _selftest_repeated_label() -> None:
    """L19: a row whose label other rows share is acted on at its own place, as the replay's class chain finds it."""
    grid = _grid_xml()
    second = lambda row: row["text"] == "Photo B" and row["bounds"]["x"] == 262  # noqa: E731
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        rc, act, sink, _said = _act_on(root, "repeat", grid, [grid] * 3, pick=second, rung="structural")
        _expect(rc == 0 and act["committed"] is True and act.get("settle_outcome") == "present"
                and [item["bounds"]["x"] for item in sink.gestures] == [262],
                f"L19: the second of three photos with one label is tapped once, rc={rc} act={act!r} gestures={sink.gestures!r}")

        # The tap made the app rebuild the row: its name is still shown, at another place. That is not a row that left
        # (seed 1's fifth run, where a right tap on the empty paragraph was taken back).
        for name, after in (("one", _grid_xml(("Photo B", "Photo A"))), ("two", _grid_xml(("Photo B", "Photo B", "Photo A")))):
            rc, act, sink, _said = _act_on(root, f"rebuilt-{name}", grid, [grid, after, after], pick=second, rung="structural")
            _expect(rc == 0 and act["committed"] is True and act.get("settle_outcome") == "present" and act["match_count"] == 1,
                    f"L25: a repeated name still shown at another place settles present, rc={rc} act={act!r}")
        rc, act, sink, _said = _act_on(root, "left", grid, [grid] + [_grid_xml(("Photo A",))] * 2, pick=second, rung="structural")
        _expect(rc == 0 and act["committed"] is True and act.get("settle_outcome") == "departed",
                f"L19: no row shows the name any more, so the act settles departed, rc={rc} act={act!r}")

        gone = _grid_xml(("Photo A", "Photo B"))

        rc, act, sink, said = _act_on(root, "stale", grid, [gone], pick=second, rung="structural")
        _expect(rc == 2 and act["committed"] is False and sink.gestures == []
                and "observe" in json.loads(said)["refused"] and "Photo" not in said,
                f"L19: a row that is gone before the gesture is refused with a reason, rc={rc} said={said!r} act={act!r}")

        # The position rung has the same need: equal names, and only the place tells them apart.
        loose = grid.replace("XCUIElementTypeOther", "XCUIElementTypeWindow")
        rows = [row for row in candidate_table(loose)["candidates"] if row["text"] == "Photo B"]
        rung = rows[0]["strongest_unique"]
        rc, act, sink, _said = _act_on(root, "place", loose, [loose] * 3, pick=second, rung=rung)
        _expect(rc == 0 and [item["bounds"]["x"] for item in sink.gestures] == [262],
                f"L19: on rung {rung} the same photo is tapped, rc={rc} gestures={sink.gestures!r}")


def _selftest_check_absent() -> None:
    """L26: the act says at once when its finished_query is on no row of the screen the tap left."""
    grid = _grid_xml(("Photo A",))
    after = _grid_xml(("Photo A",), toolbar='<XCUIElementTypeOther type="XCUIElementTypeOther" name="Paragraph Block. Row 1. Empty"'
                      ' label="Paragraph Block. Row 1. Empty" x="0" y="100" width="393" height="60" visible="true"/>')
    photo = lambda row: row["text"] == "Photo A"  # noqa: E731
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        rc, act, _sink, said = _act_on(root, "short", grid, [after] * 3, pick=photo, rung="id", finished_query="Paragraph Block. Row 1")
        _expect(rc == 0 and act["committed"] is True and json.loads(said or "{}").get("notice") == "finished_query_absent"
                and "Paragraph" not in said,
                f"L26: a name on no row is told with the act and the tap stands, rc={rc} said={said!r} act={act!r}")
        for name, fields in (("whole", {"finished_query": "Paragraph Block. Row 1. Empty"}), ("none", {})):
            rc, act, _sink, said = _act_on(root, name, grid, [after] * 3, pick=photo, rung="id", **fields)
            _expect(rc == 0 and act["committed"] is True and said == "", f"L26: {name} says nothing, rc={rc} said={said!r}")


def _selftest_scroll() -> None:
    """L18: a scroll is one drag over the visible part of its row, and it settles when the screen stands still."""
    grid = _grid_xml()
    moved = _grid_xml(("Photo A", "Photo B", "Photo B", "Photo B", "Photo C"), top=112, name="Photos grid, Photo C")
    named = lambda row: row["node_id"] == "Photos grid"  # noqa: E731
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        rc, act, sink, _said = _act_on(root, "down", grid, [grid, moved, moved], pick=named, rung="id", gesture="scroll")
        _expect(rc == 0 and act["committed"] is True and act["gesture"] == "scroll" and act.get("settle_outcome") == "present"
                and act["match_count"] == 1 and act["polls_completed"] == 2
                and [item["gesture"] for item in sink.gestures] == ["scroll"],
                f"L18: a scroll that renames its own list is present, not departed, rc={rc} act={act!r}")
        _expect(sink.gestures[0]["bounds"] == {"x": 0.0, "y": 340.0, "width": 393.0, "height": 512.0},
                f"L18: the drag stays in the part of the row the screen shows, gestures={sink.gestures!r}")

        rc, act, sink, _said = _act_on(root, "moving", grid, [grid, grid, moved, moved], pick=named, rung="id", gesture="scroll")
        _expect(rc == 0 and act["committed"] is True and act["polls_completed"] == 3,
                f"L18: the settle waits for two equal reads, act={act!r}")

        # A rebuild repeats the scroll with the same drag and the same settle; the list's old name is gone after it.
        item = {"gesture": "scroll", "selector": {"kind": "id", "node_id": "Photos grid"}, "settle_outcome": "present"}

        class _Device(_Sink):
            def __init__(self, pages: list[str]) -> None:
                super().__init__()
                self.pages = pages

            def fetch_source(self, _sid: str) -> str:
                return self.pages.pop(0)

        device = _Device([grid, grid, moved, moved])
        _expect(_replay_item(root, device, "S1", item, _Clock()) is None and device.pages == []
                and device.gestures == [{"gesture": "scroll", "bounds": {"x": 0.0, "y": 340.0, "width": 393.0, "height": 512.0}}],
                f"L18: a rebuild makes the same drag and waits for the screen to stand still, gestures={device.gestures!r}")

        rc, act, sink, said = _act_on(root, "short", grid, [grid] * 3, pick=lambda row: row["text"] == "Done", rung="id",
                                      gesture="scroll")
        _expect(rc == 2 and act["committed"] is False and sink.gestures == [] and "list" in json.loads(said)["refused"],
                f"L18: a row too short to scroll is refused with a reason, rc={rc} said={said!r}")


def _position_only_xml() -> tuple[str, str]:
    """The Studio screen with one synthetic picture that only its position finds: no id, no text, and a parent
    that gives it no structural locator. Returns the page source and the picture's candidate id."""
    picture = ('<XCUIElementTypeOther type="XCUIElementTypeOther" name="" label="" x="30" y="600" width="60" height="60"'
               ' visible="true"><XCUIElementTypeImage type="XCUIElementTypeImage" name="" label="" x="40" y="610"'
               ' width="40" height="40" visible="true"/></XCUIElementTypeOther>')
    xml = STUDIO_FIXTURE_XML.replace("</XCUIElementTypeWindow>", picture + "</XCUIElementTypeWindow>", 1)
    rows = [row for row in candidate_table(xml)["candidates"] if row.get("strongest_unique") == "offset+under-tap"]
    _expect(len(rows) == 1 and rows[0]["type"] == "XCUIElementTypeImage",
            f"the fixture holds one row that is unique on the position rung alone, got {rows!r}")
    return xml, rows[0]["candidate_id"]


def _selftest_fragile_rung() -> None:
    """AC-AS8.7: a tap authored on the fragile rung is used and raises R4 `fragile_rung`. A scroll step and a
    `vision_crop` selector raise none."""
    import contextlib
    import io

    from author_stamp import stamp

    xml, picture = _position_only_xml()

    def fragile_items(run: Path) -> list[dict]:
        rows = _read_jsonl(run / "author-steps.jsonl")
        ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8"))
        route = {"prose_unnumbered": False, "deviations": {"asked": []}, "steps": []}
        return [item for item in _review_items(run, rows, ir, route, [])
                if item.get("reason") == "fragile_rung" or "fragile" in item["summary"]]

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        def items_of(name: str, **act) -> list[dict]:
            run = root / name
            run.mkdir()
            _sealable(run, [_observed(run, 1, xml, "observe-0001.xml"), _committed(1, **act)],
                      [{"step_index": 1, "prose_ref": [1]}])
            return fragile_items(run)

        found = items_of("tap", candidate_id=picture, authored_rung="offset+under-tap", gesture="tap")
        _expect(len(found) == 1 and found[0]["trigger"] == "R4" and found[0].get("reason") == "fragile_rung"
                and found[0]["step_index"] == 1 and found[0]["helper"] is False and "fragile_rung" in found[0]["summary"],
                f"AC-AS8.7: a tap authored on the fragile rung raises one R4 with reason fragile_rung, got {found!r}")
        for name, act in (
            ("scroll", {"candidate_id": picture, "authored_rung": "offset+under-tap", "gesture": "scroll"}),
            ("vision-crop", {"candidate_id": "c12", "authored_rung": "vision_crop", "gesture": "tap",
                             "vision_crop": "crops/icon.png"}),
            ("id", {"candidate_id": "c2", "authored_rung": "id", "gesture": "tap"}),
        ):
            found = items_of(name, **act)
            _expect(found == [], f"AC-AS8.7: a {name} step raises no fragile_rung item, got {found!r}")

        # The step is used: stamp writes its position selector, and the R4 alone holds the run for review.
        run = root / "held"
        run.mkdir()
        _sealable(run, [_observed(run, 1, xml, "observe-0001.xml"),
                        _committed(1, candidate_id=picture, authored_rung="offset+under-tap", gesture="tap",
                                   prose_ref=1, min_polls=2, deadline_s=15),
                        _observed(run, 2, xml, "observe-0002.xml")], [], prose="1. Tap the picture.\n")
        steps = [{"step_index": 1, "candidate_id": picture, "authored_rung": "offset+under-tap", "prose_ref": [1]}]
        (run / "author-plan.json").write_text(json.dumps({"steps": steps}) + "\n", encoding="utf-8")
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        meta["steps_sha256"] = hashlib.sha256((run / "author-steps.jsonl").read_bytes()).hexdigest()
        (run / "author-meta.json").write_text(json.dumps(meta) + "\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            _expect(stamp(run) == 0, "the fragile-rung fixture must stamp")
        ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8"))
        _expect((ir["steps"][0].get("selector") or {}).get("kind") == "offset+under-tap",
                f"AC-AS8.7: the step is used, with its position selector, ir={ir['steps']!r}")
        rc, out = _finalize_out(run, ledger=root / "ledger" / "authored.jsonl")
        held = [(item["trigger"], item.get("reason")) for item in out.get("items", [])]
        _expect(rc == PAUSED_EXIT and _status_of(run) == "awaiting_review" and held == [("R4", "fragile_rung")]
                and not (run / "seal-manifest.json").exists(),
                f"AC-AS8.7: a fragile rung alone holds the run for review, rc={rc} out={out!r}")


def _selftest_measure() -> None:
    import hashlib

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        mismatched = root / "mismatched"
        mismatched.mkdir()
        lines = [
            {"phase": "observe", "step_index": 1, "started_at": "2026-12-03T12:00:00+00:00", "duration_s": 1.25,
             "candidate_count": 2, "ambiguous_count": 1, "page_source_s": 0.5},
        ]
        _write_lines(mismatched / "author-steps.jsonl", lines)
        (mismatched / "author-meta.json").write_text(
            json.dumps({"duration_s": 12, "script_path": "flow.py", "steps_sha256": "not-the-file"}) + "\n",
            encoding="utf-8",
        )
        kept_script = b"print('kept')\n"
        (mismatched / "flow.py").write_bytes(kept_script)
        measured = measure_authoring(mismatched)
        _expect(
            measured["phases_status"] == "not_recorded"
            and measured["observe_s"] is None
            and measured["observe_s"] != 12
            and measured.get("act_s") is None
            and measured.get("settle_s") is None
            and measured.get("script_sha256") == hashlib.sha256(kept_script).hexdigest()
            and measured.get("script_sha256") != 0,
            f"a sha256 mismatch must be not_recorded and must not reuse duration_s 12 or 0, got {measured!r}",
        )

        missing = root / "missing"
        missing.mkdir()
        (missing / "author-meta.json").write_text(json.dumps({"duration_s": 12}) + "\n", encoding="utf-8")
        missing_measure = measure_authoring(missing)
        _expect(
            missing_measure["phases_status"] == "not_recorded" and missing_measure["observe_s"] is None,
            f"a missing jsonl must be not_recorded, got {missing_measure!r}",
        )

        agreed = root / "agreed"
        agreed.mkdir()
        records = [
            {"phase": "observe", "duration_s": 1.5, "candidate_count": 4, "ambiguous_count": 1, "page_source_s": 0.4,
             "started_at": "2026-12-03T12:00:00+00:00", "step_index": 1},
            {"phase": "observe", "duration_s": 0.5, "candidate_count": 1, "ambiguous_count": 0, "page_source_s": 0.1,
             "started_at": "2026-12-03T12:00:02+00:00", "step_index": 1},
            {"phase": "act", "duration_s": 3, "settle_wait_s": 1.25, "polls_completed": 2, "deadline_hit": False,
             "committed": True, "candidate_id": "c0", "authored_rung": "id", "match_count": 1,
             "started_at": "2026-12-03T12:00:03+00:00", "step_index": 1},
            {"phase": "act", "duration_s": 1, "settle_wait_s": 0.25, "polls_completed": 1, "deadline_hit": True,
             "committed": False, "started_at": "2026-12-03T12:00:04+00:00", "step_index": 1},
        ]
        _write_lines(agreed / "author-steps.jsonl", records)
        digest = hashlib.sha256((agreed / "author-steps.jsonl").read_bytes()).hexdigest()
        (agreed / "author-meta.json").write_text(
            json.dumps({"duration_s": 12, "script_path": "flow.py", "steps_sha256": digest}) + "\n",
            encoding="utf-8",
        )
        (agreed / "flow.py").write_text("print('one')\nprint('two')\n", encoding="utf-8")
        no_verdict = measure_authoring(agreed)
        _expect(
            no_verdict["phases_status"] == "ok"
            and no_verdict["observe_s"] == 2.0
            and no_verdict["act_s"] == 4
            and no_verdict["settle_s"] == 1.5
            and no_verdict["candidate_count"] == 5
            and no_verdict["ambiguous_count"] == 1
            and no_verdict["page_source_s"] == 0.5
            and no_verdict["polls_completed"] == 3
            and no_verdict["deadline_hit"] == 1
            and no_verdict["committed"] == [{"candidate_id": "c0", "authored_rung": "id", "match_count": 1}]
            and no_verdict["script_loc"] == 2
            and no_verdict["replay_imports_author_helper"] is False
            and no_verdict["official_seconds"] is None
            and no_verdict["evidence_gaps"] is None
            and no_verdict["terminal_signal_defined"] is None,
            f"a matching folder must sum the jsonl and leave official seconds null, got {no_verdict!r}",
        )
        (agreed / "verdict.json").write_text(
            json.dumps({
                "authoring_window": {"status": "ok", "seconds": 40},
                "evidence_gaps": ["no_terminal_signal"],
                "terminal_signal_defined": False,
            }) + "\n",
            encoding="utf-8",
        )
        with_verdict = measure_authoring(agreed)
        _expect(
            with_verdict["official_seconds"] == 40
            and with_verdict["evidence_gaps"] == ["no_terminal_signal"]
            and with_verdict["terminal_signal_defined"] is False
            and with_verdict["observe_s"] == 2.0,
            f"official seconds must be the verdict window, got {with_verdict!r}",
        )
        oa7_keys = (
            "phases_status", "observe_s", "act_s", "settle_s", "candidate_count", "ambiguous_count",
            "page_source_s", "polls_completed", "deadline_hit", "committed", "script_loc",
            "replay_imports_author_helper", "official_seconds", "evidence_gaps", "terminal_signal_defined",
        )
        _expect(all(key in with_verdict for key in oa7_keys), f"AC-OA7.2 keys must stay present, got {sorted(with_verdict)}")

        carried = root / "carried-object"
        carried.mkdir()
        prose = carried / "prose.md"
        prose.write_bytes(b"same prose\n")
        script_bytes = b"print('carried')\n"
        runtime_bytes = b"runtime\n"
        (carried / "flow.py").write_bytes(script_bytes)
        (carried / "replay_runtime.py").write_bytes(runtime_bytes)
        ir_bytes = b'{"steps":[]}\n'
        (carried / "author-ir.json").write_bytes(ir_bytes)
        script_sha = hashlib.sha256(script_bytes).hexdigest()
        runtime_sha = hashlib.sha256(runtime_bytes).hexdigest()
        ir_sha = hashlib.sha256(ir_bytes).hexdigest()
        prose_sha = hashlib.sha256(prose.read_bytes()).hexdigest()
        (carried / "intake.json").write_text(
            json.dumps({"test_source": {"kind": "prose", "path": str(prose)}}) + "\n",
            encoding="utf-8",
        )
        (carried / "author-meta.json").write_text(
            json.dumps({
                "script_path": "flow.py",
                "script_stamped_by": "author_stamp",
                "script_sha256": script_sha,
                "ir_sha256": ir_sha,
                "carried_from": {
                    "source_run_id": "earlier",
                    "prose_sha256": prose_sha,
                    "runtime_sha256": runtime_sha,
                    "script_sha256": script_sha,
                },
            }) + "\n",
            encoding="utf-8",
        )
        (carried / "verdict.json").write_text(
            json.dumps({"authoring_window": {"status": "carried", "seconds": 9}}) + "\n",
            encoding="utf-8",
        )
        carried_measure = measure_authoring(carried, earlier_script_hashes={script_sha})
        _expect(
            carried_measure["script_produced_by"] == "carry"
            and carried_measure["carry_pin_complete"] is True
            and carried_measure["informal_copy"] is False
            and carried_measure["official_seconds"] is None
            and carried_measure["window_status"] == "carried",
            f"a carried object with matching pins must win over a stamp, got {carried_measure!r}",
        )

        copied = root / "carried-string"
        copied.mkdir()
        (copied / "flow.py").write_bytes(script_bytes)
        (copied / "author-meta.json").write_text(
            json.dumps({"carried_from": "earlier", "script_path": "flow.py"}) + "\n",
            encoding="utf-8",
        )
        (copied / "verdict.json").write_text(
            json.dumps({"authoring_window": {"status": "carried", "seconds": 9}}) + "\n",
            encoding="utf-8",
        )
        string_measure = measure_authoring(copied)
        _expect(
            string_measure["script_produced_by"] == "carry"
            and string_measure["carry_pin_complete"] is False
            and string_measure["official_seconds"] is None
            and string_measure["informal_copy"] is None,
            f"a carried string must not complete the pin and must not become 0 seconds, got {string_measure!r}",
        )

        informal = root / "informal"
        informal.mkdir()
        (informal / "flow.py").write_bytes(script_bytes)
        (informal / "author-meta.json").write_text(json.dumps({"script_path": "flow.py"}) + "\n", encoding="utf-8")
        informal_measure = measure_authoring(informal, earlier_script_hashes={script_sha})
        _expect(
            informal_measure["informal_copy"] is True and informal_measure["script_produced_by"] == "unknown",
            f"a prior hash without carried_from is an informal copy, got {informal_measure!r}",
        )
        absent = measure_authoring(informal, earlier_script_hashes={"other"})
        _expect(absent["informal_copy"] is False, f"a hash outside the prior set is not an informal copy, got {absent!r}")

        unnamed = root / "unnamed-script"
        unnamed.mkdir()
        (unnamed / "other.py").write_bytes(script_bytes)
        (unnamed / "author-ir.json").write_bytes(ir_bytes)
        (unnamed / "author-meta.json").write_text(
            json.dumps({
                "script_stamped_by": "author_stamp",
                "script_sha256": script_sha,
                "ir_sha256": ir_sha,
            }) + "\n",
            encoding="utf-8",
        )
        unnamed_measure = measure_authoring(unnamed)
        _expect(
            unnamed_measure["script_produced_by"] == "unknown" and unnamed_measure["script_sha256"] is None,
            f"a missing script_path must not hash some other py as a stamp, got {unnamed_measure!r}",
        )

        stamped = root / "real-stamp"
        stamped.mkdir()
        (stamped / "flow.py").write_bytes(script_bytes)
        (stamped / "author-ir.json").write_bytes(ir_bytes)
        (stamped / "author-meta.json").write_text(
            json.dumps({
                "script_path": "flow.py",
                "script_stamped_by": "author_stamp",
                "script_sha256": script_sha,
                "ir_sha256": ir_sha,
            }) + "\n",
            encoding="utf-8",
        )
        stamped_measure = measure_authoring(stamped)
        _expect(
            stamped_measure["script_produced_by"] == "stamp" and stamped_measure["script_sha256"] == script_sha,
            f"a real stamp with matching hashes must be stamp, got {stamped_measure!r}",
        )
        (stamped / "author-meta.json").write_text(
            json.dumps({
                "script_path": "flow.py",
                "script_stamped_by": "author_stamp",
                "script_sha256": script_sha,
                "ir_sha256": ir_sha,
                "carried_from": "earlier",
            }) + "\n",
            encoding="utf-8",
        )
        both = measure_authoring(stamped)
        _expect(
            both["script_produced_by"] == "carry",
            f"carried_from must win over a matching stamp, got {both!r}",
        )


def _call_main(argv: list[str]) -> tuple[int, str]:
    import io
    from contextlib import redirect_stderr

    err = io.StringIO()
    with redirect_stderr(err):
        try:
            rc = main(argv)
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 2
    return rc, err.getvalue()


def _selftest_text_flag() -> None:
    """AC-AA10: literal --text, secret-like --text, and both flags together."""
    literal = "hello-literal"
    secret_text = "password=hunter2"

    class _CliTransport:
        created: list[_CliTransport] = []

        def __init__(self, run_dir) -> None:
            self.run_dir = run_dir
            self.session_id = None
            self.typed: list[str | None] = []
            _CliTransport.created.append(self)

        def answers(self, session_id: str) -> bool:
            return False

        def boot(self, caps: dict, script: str) -> str:
            self.session_id = "cli-text-1"
            return self.session_id

        def fetch_source(self, session_id: str) -> str:
            return STUDIO_FIXTURE_XML

        def screenshot(self, session_id: str) -> bytes:
            return _fake_png()

        def quit(self, session_id: str) -> None:
            return None

        def perform(self, kind: str, bounds: dict, text: str | None = None, locator=None) -> None:
            self.typed.append(text)

    global AppiumTransport
    old_transport = AppiumTransport
    AppiumTransport = _CliTransport
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            literal_run = root / "literal-text"
            literal_run.mkdir()
            _write_intake(literal_run)
            rc_obs = run_observe(literal_run, 1, xml_text=STUDIO_FIXTURE_XML)
            _expect(rc_obs == 0, f"literal --text setup observe failed rc={rc_obs}")
            chosen = next(
                row
                for row in _lines(literal_run / "author-steps.jsonl")[-1]["candidates"]
                if row["node_id"] == "floatingCreateButton"
            )
            _CliTransport.created.clear()
            rc, _err = _call_main(
                [
                    "act",
                    "--run-dir",
                    str(literal_run),
                    "--step-index",
                    "1",
                    "--candidate-id",
                    chosen["candidate_id"],
                    "--rung",
                    "id",
                    "--gesture",
                    "type",
                    "--text",
                    literal,
                    "--min-polls",
                    "1",
                    "--deadline-s",
                    "15",
                ]
            )
            blob = (literal_run / "author-steps.jsonl").read_text(encoding="utf-8")
            act = [item for item in _lines(literal_run / "author-steps.jsonl") if item.get("phase") == "act"][-1]
            _expect(
                rc == 0 and act.get("text_input_redacted") == "[typed]" and literal not in blob,
                f"literal --text must log [typed] and not the characters, rc={rc} act={act!r}",
            )
            typed_literal = [text for transport in _CliTransport.created for text in transport.typed]
            _expect(typed_literal == [literal], f"literal --text must reach perform once, got {typed_literal!r}")

            secret_run = root / "secret-text"
            secret_run.mkdir()
            before = list(secret_run.iterdir())
            rc, _err = _call_main(
                [
                    "act",
                    "--run-dir",
                    str(secret_run),
                    "--step-index",
                    "1",
                    "--candidate-id",
                    "c1",
                    "--rung",
                    "id",
                    "--gesture",
                    "type",
                    "--text",
                    secret_text,
                ]
            )
            _expect(
                rc == 2 and not (secret_run / "author-steps.jsonl").exists() and list(secret_run.iterdir()) == before,
                f"secret-like --text must exit 2 and create no jsonl line, rc={rc}",
            )

            both = root / "both-flags"
            both.mkdir()
            _write_intake(both)
            rc_obs = run_observe(both, 1, xml_text=STUDIO_FIXTURE_XML)
            _expect(rc_obs == 0, f"both --text and --text-env setup observe failed rc={rc_obs}")
            _CliTransport.created.clear()
            rc, err = _call_main(
                [
                    "act",
                    "--run-dir",
                    str(both),
                    "--step-index",
                    "1",
                    "--candidate-id",
                    chosen["candidate_id"],
                    "--rung",
                    "id",
                    "--gesture",
                    "type",
                    "--text",
                    literal,
                    "--text-env",
                    "WP_ADMIN_PASS",
                ]
            )
            acts = [item for item in _lines(both / "author-steps.jsonl") if item.get("phase") == "act"]
            typed = [text for transport in _CliTransport.created for text in transport.typed]
            _expect(
                rc == 2
                and acts == []
                and typed == []
                and "not allowed with argument" in err,
                f"both --text and --text-env must exit 2 and type nothing, rc={rc} err={err!r} acts={acts!r}",
            )
    finally:
        AppiumTransport = old_transport


def _call_main_out(argv: list[str]) -> tuple[int, str]:
    import io
    from contextlib import redirect_stderr, redirect_stdout

    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        try:
            rc = main(argv)
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 2
    return rc, out.getvalue()


def _selftest_text_guards() -> None:
    """Empty text, a literal that is a credentials value, a dash-leading literal, and a gesture that fails."""
    secret = "Hunter2!xyz"

    class _GuardTransport:
        created: list["_GuardTransport"] = []
        fail = False

        def __init__(self, run_dir) -> None:
            self.typed: list[str | None] = []
            _GuardTransport.created.append(self)

        def answers(self, session_id: str) -> bool:
            return False

        def boot(self, caps: dict, script: str) -> str:
            return "guard-1"

        def fetch_source(self, session_id: str) -> str:
            return STUDIO_FIXTURE_XML

        def screenshot(self, session_id: str) -> bytes:
            return _fake_png()

        def quit(self, session_id: str) -> None:
            return None

        def perform(self, kind: str, bounds: dict, text: str | None = None, locator=None) -> None:
            if _GuardTransport.fail:
                raise RuntimeError(f"element lookup failed while typing {text}")
            self.typed.append(text)

    def act_argv(run: Path, candidate: str, *extra: str) -> list[str]:
        return [
            "act", "--run-dir", str(run), "--step-index", "1", "--candidate-id", candidate,
            "--rung", "id", "--gesture", "type", "--min-polls", "1", "--deadline-s", "15", *extra,
        ]

    def acts(run: Path) -> list[dict]:
        path = run / "author-steps.jsonl"
        return [item for item in _lines(path) if item.get("phase") == "act"] if path.exists() else []

    def typed() -> list[str | None]:
        return [text for transport in _GuardTransport.created for text in transport.typed]

    global AppiumTransport
    old_transport = AppiumTransport
    AppiumTransport = _GuardTransport
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env_path = root / "credentials.env"
            env_path.write_text(f"# fixture\nWP_ADMIN_PASS={secret}\nEMPTY=\n", encoding="utf-8")

            def prepared(name: str) -> tuple[Path, str]:
                run = root / name
                run.mkdir()
                _write_intake(run, env_path=str(env_path))
                _expect(run_observe(run, 1, xml_text=STUDIO_FIXTURE_XML) == 0, f"{name} setup observe failed")
                row = next(
                    item
                    for item in _lines(run / "author-steps.jsonl")[-1]["candidates"]
                    if item["node_id"] == "floatingCreateButton"
                )
                return run, row["candidate_id"]

            cases = [
                ("empty literal", ["--text", ""]),
                ("empty env value", ["--text-env", "EMPTY"]),
                ("literal equal to a credentials value", ["--text", secret]),
                ("literal containing a credentials value", [f"--text=my {secret} now"]),
            ]
            for name, extra in cases:
                run, candidate = prepared(name.replace(" ", "-"))
                _GuardTransport.created.clear()
                rc, out = _call_main_out(act_argv(run, candidate, *extra))
                _expect(
                    rc == 2 and acts(run) == [] and typed() == [] and '"refused"' in out and secret not in out,
                    f"{name} must exit 2, type nothing, write no act line and name no value: rc={rc} out={out!r}",
                )

            run, candidate = prepared("dash-literal")
            _GuardTransport.created.clear()
            rc, _out = _call_main_out(act_argv(run, candidate, "--text=-10%"))
            _expect(rc == 0 and typed() == ["-10%"], f"--text=-10% must type -10%, rc={rc} typed={typed()!r}")

            run, candidate = prepared("gesture-fails")
            _GuardTransport.created.clear()
            _GuardTransport.fail = True
            try:
                rc, out = _call_main_out(act_argv(run, candidate, "--text", "hello-guard"))
            finally:
                _GuardTransport.fail = False
            failed = acts(run)
            _expect(
                rc == 2
                and len(failed) == 1
                and failed[0].get("committed") is False
                and "the gesture failed: RuntimeError" in out
                and "hello-guard" not in out,
                f"a failing gesture must write one uncommitted act and exit 2, rc={rc} acts={failed!r} out={out!r}",
            )
    finally:
        AppiumTransport = old_transport


def _selftest_start_record() -> None:
    """AC-AS12.4 and AC-AS12.2. The record is pinned before the first observe and never overwritten."""
    prose = '6. Tap "Continue" to sign in. Do not tap "Log In".\n'
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "run"
        run.mkdir()
        prose_path = run / "prose.md"
        prose_path.write_bytes(prose.encode("utf-8"))
        (run / "intake.json").write_text(
            json.dumps({"test_source": {"kind": "prose", "path": str(prose_path)}}) + "\n",
            encoding="utf-8",
        )
        seen = {"pinned": False}

        def loader() -> str:
            seen["pinned"] = (run / "author-start.json").is_file() and (run / "author-start-prose.txt").is_file()
            return STUDIO_FIXTURE_XML

        rc = run_observe(run, 1, clock=_Clock(), loader=loader, transport=_Boom())
        record_path = run / "author-start.json"
        copy_path = run / "author-start-prose.txt"
        _expect(rc == 0 and seen["pinned"], f"start record must exist before the observe reads, rc={rc} pinned={seen}")
        body = json.loads(record_path.read_text(encoding="utf-8"))
        digest = hashlib.sha256(prose_path.read_bytes()).hexdigest()
        _expect(body.get("prose_sha256") == digest and copy_path.read_bytes() == prose_path.read_bytes(),
                f"prose pin mismatch: {body!r}")
        _expect(isinstance(body.get("word_table"), list) and body["word_table"], "word table missing from the start record")
        frozen_copy = copy_path.read_bytes()
        frozen_record = record_path.read_bytes()
        again = main(["start-record", "--run-dir", str(run)])
        _expect(again == 0 and copy_path.read_bytes() == frozen_copy and record_path.read_bytes() == frozen_record,
                "a second start-record must leave both files unchanged")
        try:
            main(["start-record", "--run-dir", str(run), "--word-table", "[]"])
            took_table = True
        except SystemExit as exc:
            took_table = exc.code == 0
        _expect(not took_table, "start-record must not take a word-table argument")

        locked = Path(tmp) / "locked"
        locked.mkdir()
        (locked / "prose.md").write_text(prose, encoding="utf-8")
        (locked / "intake.json").write_text(
            json.dumps({"test_source": {"kind": "prose", "path": str(locked / "prose.md")}}) + "\n",
            encoding="utf-8",
        )
        import io
        from contextlib import redirect_stdout
        captured = io.StringIO()
        locked.chmod(0o555)
        try:
            with redirect_stdout(captured):
                blocked = run_observe(
                    locked, 1, clock=_Clock(),
                    loader=lambda: (_ for _ in ()).throw(AssertionError("fetched")),
                )
        finally:
            locked.chmod(0o755)
        meta_path = locked / "author-meta.json"
        reason = None
        if meta_path.is_file():
            reason = json.loads(meta_path.read_text(encoding="utf-8")).get("failure_reason")
        reported = reason == "start_record_unavailable" or "start_record_unavailable" in captured.getvalue()
        _expect(
            blocked != 0 and not (locked / "author-steps.jsonl").exists() and reported,
            f"a read-only run folder must end start_record_unavailable with no observe, rc={blocked} reason={reason!r} out={captured.getvalue()!r}",
        )


def _selftest_rebuild_block() -> None:
    """AC-AS6.12: text and selector checks happen before any reset or gesture, and detours are not replayed."""
    from author_stamp import canonical_bytes

    class _Transport:
        def __init__(self, xml: str) -> None:
            self.xml = xml
            self.gestures: list = []
            self.session_id = "s"

        def fetch_source(self, _sid: str) -> str:
            return self.xml

        def screenshot(self, _sid: str) -> bytes:
            return _fake_png()

        def perform(self, *_args, **_kwargs) -> None:
            self.gestures.append(_args)

        def answers(self, _sid: str) -> bool:
            return False

        def boot(self, _caps, _script) -> str:
            return "s"

        def quit(self, _sid: str) -> None:
            return None

    def pinned(run: Path, xml: str, act: dict, plan: list[dict], *, profile: dict | None = None) -> None:
        run.mkdir(parents=True)
        (run / "sources").mkdir()
        (run / "sources" / "observe-0001.xml").write_text(xml, encoding="utf-8")
        observe = {
            "phase": "observe", "step_index": act.get("step_index", 1),
            "page_source_path": "sources/observe-0001.xml",
            "candidates": candidate_table(xml)["candidates"],
        }
        _write_lines(run / "author-steps.jsonl", [observe, act])
        (run / "author-plan.json").write_text(json.dumps({"steps": plan}) + "\n", encoding="utf-8")
        target = {"build": {"tree_sha256": "a" * 64}}
        if profile is not None:
            path = run / "profile.json"
            path.write_bytes(canonical_bytes(profile))
            target["login_profile"] = str(path)
        (run / "intake.json").write_text(json.dumps({"target": target, "provision": {"status": "ready"}}) + "\n",
                                         encoding="utf-8")

    script = root_ran = None

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        button = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="Fixture" '
            'x="0" y="0" width="393" height="852" visible="true">'
            '<XCUIElementTypeButton type="XCUIElementTypeButton" name="continueButton" label="Continue" '
            'x="16" y="700" width="80" height="44" visible="true"/>'
            "</XCUIElementTypeApplication>\n"
        )
        act = _committed(candidate_id="c1", authored_rung="id", gesture="type", text="hello-literal")
        typed = root / "typed"
        pinned(typed, button, act, [{"step_index": 1, "arrival_query": "elsewhere"}])
        transport = _Transport(button)
        ran: list[str] = []
        outcome = _rebuild(typed, _read_jsonl(typed / "author-steps.jsonl"), transport, _Clock(), ran.append)
        _expect(outcome[0] == "not_started" and outcome[1] == "rebuild_text_unknown" and ran == [] and transport.gestures == [],
                f"literal text must not start a rebuild, outcome={outcome!r} ran={ran!r} gestures={transport.gestures!r}")

        # F14 (second review, item 6): an act line never holds the typed text (it keeps "[typed]"). The plan
        # step holds it, and that is where a rebuild takes it from (AC-AS6.12).
        literal = root / "literal"
        literal.mkdir()
        (literal / "author-plan.json").write_text("{}\n", encoding="utf-8")
        run_observe(literal, 1, xml_text=button, clock=_Clock())
        field = _lines(literal / "author-steps.jsonl")[-1]["candidates"][0]["candidate_id"]
        rc = run_act(literal, 1, candidate_id=field, authored_rung="id", gesture="type", text="hello-literal",
                     clock=_Clock(), fetch=lambda: button, min_polls=1, transport=_Transport(button))
        typed_line = _lines(literal / "author-steps.jsonl")[-1]
        _expect(rc == 0 and typed_line.get("committed") is True and "text" not in typed_line
                and typed_line.get("text_input_redacted") == "[typed]", f"the act line keeps no typed text, line={typed_line!r}")
        (literal / "intake.json").write_text(json.dumps({"target": {"build": {"tree_sha256": "a" * 64}},
                                                         "provision": {"status": "ready"}}) + "\n", encoding="utf-8")
        lines = _read_jsonl(literal / "author-steps.jsonl")
        setup_items, committed_items, why = _rebuild_items(literal, lines)
        _expect(why is None and _rebuild_preflight(setup_items, committed_items) == "rebuild_text_unknown"
                and _rebuild_can_run(literal, lines) is False,
                f"with no plan step that holds the text a rebuild cannot run (AS69 relies on it), why={why!r}")
        (literal / "author-plan.json").write_text(json.dumps({"steps": [{"step_index": 1, "text": "hello-literal"}]}) + "\n",
                                                  encoding="utf-8")
        setup_items, committed_items, why = _rebuild_items(literal, lines)
        _expect(why is None and _rebuild_preflight(setup_items, committed_items) is None
                and _rebuild_can_run(literal, lines) is True,
                f"F14: a typed step whose plan step holds its text can be rebuilt, why={why!r} "
                f"preflight={_rebuild_preflight(setup_items, committed_items)!r}")
        (literal / "author-plan.json").write_text(json.dumps({"steps": [{"step_index": 1, "text": "password: hunter2"}]}) + "\n",
                                                  encoding="utf-8")
        setup_items, committed_items, why = _rebuild_items(literal, lines)
        _expect(_rebuild_preflight(setup_items, committed_items) == "rebuild_text_unknown",
                "F14: plan text that looks like a secret is not typed by a rebuild")

        twin = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="Fixture" '
            'x="0" y="0" width="393" height="852" visible="true">'
            '<XCUIElementTypeOther type="XCUIElementTypeOther" name="host" x="0" y="0" width="200" height="200" visible="true">'
            '<XCUIElementTypeStaticText type="XCUIElementTypeStaticText" label="Twin" '
            'x="10" y="10" width="40" height="20" visible="true"/>'
            '<XCUIElementTypeStaticText type="XCUIElementTypeStaticText" label="Twin" '
            'x="80" y="10" width="40" height="20" visible="true"/>'
            "</XCUIElementTypeOther>"
            "</XCUIElementTypeApplication>\n"
        )
        structural = root / "structural"
        pinned(structural, twin, _committed(candidate_id="c2", authored_rung="structural", gesture="tap"),
               [{"step_index": 1}])
        transport = _Transport(twin)
        ran = []
        outcome = _rebuild(structural, _read_jsonl(structural / "author-steps.jsonl"), transport, _Clock(), ran.append)
        _expect(outcome[0] == "not_started" and str(outcome[1]).startswith("rebuild_unsupported: structural")
                and ran == [] and transport.gestures == [],
                f"a structural selector must not start a rebuild, outcome={outcome!r}")

        runtime = hashlib.sha256((Path(__file__).resolve().parent / "replay_runtime.py").read_bytes()).hexdigest()
        setup_steps = [{"gesture": "tap", "selector": {"kind": "structural", "index": 0}}]
        profile = {
            "steps": setup_steps,
            "ir_sha256": hashlib.sha256(canonical_bytes(setup_steps)).hexdigest(),
            "runtime_sha256": runtime,
            "tree_sha256": "a" * 64,
        }
        setup_run = root / "setup"
        pinned(setup_run, button, _committed(candidate_id="c1", authored_rung="id", gesture="tap"),
               [{"step_index": 1}], profile=profile)
        transport = _Transport(button)
        ran = []
        outcome = _rebuild(setup_run, _read_jsonl(setup_run / "author-steps.jsonl"), transport, _Clock(), ran.append)
        _expect(outcome[0] == "not_started" and str(outcome[1]).startswith("rebuild_unsupported:")
                and ran == [] and transport.gestures == [],
                f"an unsupported setup row must not start a rebuild, outcome={outcome!r}")

        detour = root / "detour"
        detour.mkdir()
        (detour / "sources").mkdir()
        (detour / "sources" / "observe-0001.xml").write_text(button, encoding="utf-8")
        rows = [
            {"phase": "observe", "step_index": 1, "page_source_path": "sources/observe-0001.xml"},
            _committed(candidate_id="c1", authored_rung="id", gesture="tap"),
            {"phase": "observe", "step_index": 1, "trial_result": "failed", "act_line": 2,
             "page_source_path": "sources/observe-0001.xml"},
            _committed(candidate_id="c9", probe=True, gesture="tap"),
            _committed(candidate_id="c8", helper="return", gesture="tap"),
            _committed(candidate_id="c1", authored_rung="id", gesture="tap"),
        ]
        _write_lines(detour / "author-steps.jsonl", rows)
        (detour / "author-plan.json").write_text(json.dumps({"steps": [{"step_index": 1}]}) + "\n", encoding="utf-8")
        (detour / "intake.json").write_text("{}\n", encoding="utf-8")
        _setup, committed, reason = _rebuild_items(detour, rows)
        ids = [item.get("selector", {}).get("node_id") for item in committed]
        _expect(reason is None and ids == ["continueButton"],
                f"a rebuild must replay steps' acts only, reason={reason!r} ids={ids!r}")

        from author_forms import form_paths, form_token, write_answer
        resumed_run = _paused_run(root, "text-blocked")
        logged = _read_jsonl(resumed_run / "author-steps.jsonl")
        for row in logged:
            if row.get("phase") == "act" and row.get("probe") is not True:
                row["gesture"] = "type"
                row["text"] = "hello-literal"
        _write_lines(resumed_run / "author-steps.jsonl", logged)
        script = root / "reset-blocked.sh"
        script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        intake = json.loads((resumed_run / "intake.json").read_text(encoding="utf-8"))
        intake["target"]["reset_script"] = str(script)
        intake.setdefault("provision", {})["reset_script_sha256"] = hashlib.sha256(script.read_bytes()).hexdigest()
        (resumed_run / "intake.json").write_text(json.dumps(intake), encoding="utf-8")
        device = _FakeDevice(_SCREENS, "posts", _MOVES, launch="sign-in")
        device.alive.add("live-1")
        pause(resumed_run, open_kind="ask", open_id="ask-0001", arm="A", transport=device, clock=_Clock())
        paths = form_paths(resumed_run, "ask", "ask-0001")
        write_answer(paths, form_token(paths["token"]), {"ask_id": "ask-0001", "choice": "A"})
        called: list[str] = []
        rc, out = _out_of(resume, resumed_run, transport=device, clock=_Clock(),
                          run_script=lambda path: called.append(path) or True)
        state = json.loads((resumed_run / "pause-state.json").read_text(encoding="utf-8"))
        record = [row for row in _read_jsonl(resumed_run / "author-steps.jsonl") if row.get("phase") == "resume"][-1]
        _expect(rc == PAUSED_EXIT and record.get("result") == "blocked" and record.get("detail") == "rebuild_text_unknown"
                and state.get("resume_blocked") == "screen_mismatch" and called == [] and device.taps == [],
                f"resume must stay paused when the rebuild cannot start, rc={rc} out={out!r} record={record!r}")


def _selftest_act_fields() -> None:
    """AC-AS10.4 and AC-AS1.6: new act fields, stdin free text, and one refusal line."""
    import io

    candidate = {
        "candidate_id": "c1", "node_id": "own-button", "type": "XCUIElementTypeButton",
        "rungs": {"id": "unique"}, "strongest_unique": "id",
        "bounds": {"x": 1, "y": 2, "width": 10, "height": 10},
    }
    later = dict(candidate, node_id="later-button", bounds={"x": 9, "y": 9, "width": 10, "height": 10})

    def start(run: Path) -> None:
        run.mkdir(parents=True)
        (run / "author-start.json").write_text(json.dumps({
            "prose_path": "prose.txt", "prose_sha256": "ab", "written_at": "2026-12-03T12:00:00+00:00",
            "word_table": [
                {"prose_ref": "1", "text": 'Type "Hello".', "targets": [
                    {"word": "Hello", "normalised": "hello", "position": 0, "role": "own",
                     "dont_tap": False, "conflicting": False},
                ]},
                {"prose_ref": "2", "text": "Open the Home screen.", "targets": [
                    {"word": "Home", "normalised": "home", "position": 1, "role": "arrival",
                     "dont_tap": False, "conflicting": False},
                ]},
            ],
        }) + "\n", encoding="utf-8")

    def observe(extra=None) -> dict:
        row = {"phase": "observe", "step_index": 1, "started_at": "2026-12-03T12:00:00+00:00", "candidates": [candidate]}
        if extra:
            row.update(extra)
        return row

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        fields = root / "fields"
        start(fields)
        _write_lines(fields / "author-steps.jsonl", [observe()])
        rc = run_act(fields, 2, candidate_id="c1", authored_rung="id", gesture="tap", clock=_Clock(),
                     prose_ref=1, expect="leave", confidence=0.9, reason="the visible label",
                     instruction="Type the quoted word")
        line = _lines(fields / "author-steps.jsonl")[-1]
        _expect(rc == 2 and line.get("phase") == "act" and line.get("step_index") == 2
                and line.get("prose_ref") == 1 and line.get("expect") == "leave" and line.get("confidence") == 0.9
                and line.get("reason") == "the visible label" and line.get("instruction") == "Type the quoted word"
                and line.get("cause") != "stale_observe",
                f"a fresh act at another index must keep its fields, rc={rc} line={line!r}")

        probed = root / "probed"
        start(probed)
        _write_lines(probed / "author-steps.jsonl", [observe({"arrival_pending_set": [[2, "Home"]]})])
        rc = run_act(probed, 1, candidate_id="c1", authored_rung="id", gesture="tap", clock=_Clock(),
                     helper="probe", probe_for=[2, "Home"], confidence=0.8)
        line = _lines(probed / "author-steps.jsonl")[-1]
        _expect(rc == 2 and line.get("phase") == "act" and line.get("helper") == "probe"
                and line.get("probe_for") == [2, "Home"] and line.get("confidence") == 0.8 and line.get("probe") is True,
                f"a probe must keep its fields and stay a detour, rc={rc} line={line!r}")

        returned = root / "returned"
        start(returned)
        _write_lines(returned / "author-steps.jsonl", [observe({
            "off_path_set": {"start_line": 1, "return_taken": False, "word": [2, "Home"]},
        })])
        rc = run_act(returned, 1, candidate_id="c1", authored_rung="id", gesture="tap", clock=_Clock(),
                     helper="return")
        line = _lines(returned / "author-steps.jsonl")[-1]
        from author_walk import step_acts
        _expect(rc == 2 and line.get("phase") == "act" and line.get("helper") == "return" and line.get("probe") is not True
                and step_acts(_lines(returned / "author-steps.jsonl")) == [],
                f"a return tap must be recorded as a detour, rc={rc} line={line!r}")

        typed = root / "typed"
        start(typed)
        _write_lines(typed / "author-steps.jsonl", [observe()])
        rc = run_act(typed, 1, candidate_id="c1", authored_rung="id", gesture="type", text="Hello",
                     clock=_Clock(), prose_ref=1, expect="stay", confidence=0.9)
        line = _lines(typed / "author-steps.jsonl")[-1]
        _expect(line.get("typed_word") == 0 and "Hello" not in json.dumps(line),
                f"a typed act records the word's position and never the text, rc={rc} line={line!r}")

        secret = root / "secret"
        start(secret)
        _write_lines(secret / "author-steps.jsonl", [observe()])
        secret_reason = "password: hunter2"
        secret_instruction = "token: abcdef"
        rc = run_act(secret, 1, candidate_id="c1", authored_rung="id", gesture="tap", clock=_Clock(),
                     prose_ref=1, reason=secret_reason, instruction=secret_instruction)
        line = _lines(secret / "author-steps.jsonl")[-1]
        held = json.dumps(line)
        _expect(line.get("reason") == "[withheld]" and line.get("reason_withheld") == "secret_like"
                and line.get("instruction") == "[withheld]" and line.get("instruction_withheld") == "secret_like"
                and secret_reason not in held and secret_instruction not in held,
                f"secret-like free text is withheld, rc={rc} line={line!r}")
        argv_rc, argv_out = _out_of(main, ["act", "--run-dir", str(secret), "--step-index", "1",
                                           "--candidate-id", "c1", "--rung", "id", "--gesture", "tap",
                                           "--text", secret_reason])
        _expect(argv_rc == 2 and "secret" in json.dumps(argv_out).casefold(),
                f"the same text on argv is still refused, rc={argv_rc} out={argv_out!r}")

        cred = root / "cred"
        start(cred)
        env = cred / "credentials.env"
        planted = "cred-value-zz9"
        env.write_text(f"PASSWORD={planted}\n", encoding="utf-8")
        (cred / "intake.json").write_text(json.dumps({"credentials": {"env_path": str(env)}}) + "\n", encoding="utf-8")
        cred_rc, cred_out = _out_of(
            run_act, cred, 1, candidate_id="c1", authored_rung="id", gesture="tap", clock=_Clock(),
            prose_ref=1, reason=f"use {planted}",
        )
        spilled = [path.name for path in cred.rglob("*") if path.is_file() and planted in path.read_text(encoding="utf-8")]
        _expect(cred_rc == 2 and cred_out.get("refused") == "free_text_credential"
                and not (cred / "author-steps.jsonl").is_file() and spilled == ["credentials.env"],
                f"a credential in free text writes nothing, rc={cred_rc} out={cred_out!r} spilled={spilled!r}")

        refused = root / "refused"
        start(refused)
        clock = _Clock()
        for _ in range(3):
            run_act(refused, 1, candidate_id="c1", authored_rung="id", gesture="tap", clock=clock, prose_ref=1)
        rows = _lines(refused / "author-steps.jsonl")
        _expect(len(rows) == 3 and all(row.get("phase") == "refusal" and row.get("next") for row in rows)
                and not any(row.get("phase") == "act" for row in rows)
                and enforce_breaker(refused, 1, clock.now()) is None,
                f"a refusal is one line and no strike, rows={rows!r}")

        owned = root / "owned"
        start(owned)
        rows = [
            observe(),
            {"phase": "act", "committed": False, "step_index": 1, "candidate_id": "c1", "prose_ref": 1},
            {"phase": "act", "committed": True, "step_index": 1, "candidate_id": "c1", "prose_ref": 1},
            observe({"candidates": [later]}),
        ]
        _write_lines(owned / "author-steps.jsonl", rows)
        found = _act_observe(rows, 3)
        _expect(found["candidates"][0]["node_id"] == "own-button"
                and rows[-1]["step_index"] == 1 and rows[-1]["candidates"][0]["node_id"] == "later-button",
                f"the retry is read from its own observe, found={found!r}")

        stdin_run = root / "stdin"
        start(stdin_run)
        _write_lines(stdin_run / "author-steps.jsonl", [observe({"started_at": _stamp(datetime.now(timezone.utc))})])
        payload = json.dumps({"reason": "the visible label", "instruction": "Type the quoted word"})
        old = sys.stdin
        sys.stdin = io.StringIO(payload)
        try:
            cli_rc, cli_out = _out_of(main, ["act", "--run-dir", str(stdin_run), "--step-index", "1",
                                             "--candidate-id", "c1", "--rung", "id", "--gesture", "tap",
                                             "--prose-ref", "1", "--expect", "leave", "--confidence", "0.9",
                                             "--free-text", "-"])
        finally:
            sys.stdin = old
        recorded = _lines(stdin_run / "author-steps.jsonl")[-1]
        _expect(recorded.get("reason") == "the visible label" and recorded.get("instruction") == "Type the quoted word"
                and payload not in " ".join(sys.argv),
                f"free text arrives on stdin, rc={cli_rc} out={cli_out!r} line={recorded!r}")


def _review_fixtures() -> dict:
    """Screens and word tables for the 2026-12-11 review round (F2 to F4)."""

    def screen(*nodes: str) -> str:
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="Fixture" '
            'visible="true" x="0" y="0" width="390" height="844">' + "".join(nodes) +
            "</XCUIElementTypeApplication>\n"
        )

    def node(name: str, label: str, x: int, kind: str = "Button", value: str | None = None) -> str:
        extra = "" if value is None else f' value="{value}"'
        return (
            f'<XCUIElementType{kind} type="XCUIElementType{kind}" name="{name}" label="{label}"{extra} '
            f'visible="true" x="{x}" y="100" width="80" height="44"/>'
        )

    def pin(run: Path, steps: list[dict]) -> None:
        run.mkdir(parents=True)
        (run / "author-start.json").write_text(json.dumps({
            "prose_path": "prose.txt", "prose_sha256": "ab", "written_at": "2026-12-03T12:00:00+00:00",
            "word_table": steps,
        }) + "\n", encoding="utf-8")

    def target(word: str, position: int, role: str = "own") -> dict:
        return {"word": word, "normalised": word.casefold(), "position": position, "role": role,
                "dont_tap": False, "conflicting": False}

    def cid(run: Path, name: str):
        observe = [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "observe"][-1]
        return next(row["candidate_id"] for row in observe["candidates"] if row.get("node_id") == name)

    def then(before: str, after: str):
        """The refetch before the gesture sees the act's screen; every poll after it sees the next one."""
        queue = [before]
        return lambda: queue.pop(0) if queue else after

    go_steps = [{"prose_ref": "1", "text": 'Tap "Go".', "targets": [target("Go", 0)]},
                {"prose_ref": "E", "text": "Welcome", "targets": [target("Welcome", 1, "arrival")]}]
    twins = screen(node("goA", "Go", 16), node("goB", "Go", 120))
    elsewhere = screen(node("other", "Other", 16), node("back", "Back", 120))
    return {'screen': screen, 'node': node, 'pin': pin, 'target': target, 'cid': cid, 'then': then,
            'go_steps': go_steps, 'twins': twins, 'elsewhere': elsewhere}


def _review_start_line() -> None:
    """F2: a failed trial that left its screen, with a refusal line between it and its observe: off_path_set
    names the act's observe line (1-based), and the return check clears it."""
    import contextlib
    import io

    import author_walk

    f = _review_fixtures()
    screen, node, pin, target, cid, then = f['screen'], f['node'], f['pin'], f['target'], f['cid'], f['then']
    go_steps, twins, elsewhere = f['go_steps'], f['twins'], f['elsewhere']
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        run = root / "start-line"
        pin(run, go_steps)
        run_observe(run, 1, xml_text=twins, clock=_Clock())
        _append_jsonl(run / "author-steps.jsonl", {"phase": "refusal", "step_index": 1, "cause": "trial_repeat",
                                                    "next": "other_row", "started_at": "2026-12-03T12:00:00+00:00"})
        rc = run_act(run, 1, candidate_id=cid(run, "goA"), authored_rung="id", gesture="tap", clock=_Clock(),
                     fetch=then(twins, elsewhere), min_polls=1, prose_ref=1, expect="stay", confidence=0.9,
                     reason="the first Go")
        run_observe(run, 1, xml_text=elsewhere, clock=_Clock())
        judged = _lines(run / "author-steps.jsonl")[-1]
        _expect(rc == 0 and judged.get("trial_result") == "failed"
                and (judged.get("off_path_set") or {}).get("start_line") == 1,
                f"off_path_set must name the act's observe line, 1-based: {judged.get('off_path_set')!r}")
        rc = run_act(run, 1, candidate_id=cid(run, "back"), authored_rung="id", gesture="tap", clock=_Clock(),
                     fetch=then(elsewhere, twins), min_polls=1, helper="return")
        run_observe(run, 1, xml_text=twins, clock=_Clock())
        back = _lines(run / "author-steps.jsonl")[-1]
        _expect(rc == 0 and back.get("return_check") == "passed" and "off_path" not in (back.get("latches") or {}),
                f"the return check must run and clear off_path past a refusal line, back={back!r}")
        _expect(_walk_state(run, _lines(run / "author-steps.jsonl")).get("off_path") is None,
                "the fold must clear off_path on the passed return check")


def _review_landing() -> None:
    """F3: after a rebuild lands, the observe line describes the landing screen; the screen it started from
    is kept beside it."""
    import contextlib
    import io

    import author_walk

    f = _review_fixtures()
    screen, node, pin, target, cid, then = f['screen'], f['node'], f['pin'], f['target'], f['cid'], f['then']
    go_steps, twins, elsewhere = f['go_steps'], f['twins'], f['elsewhere']
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        run = root / "rebuilt"
        pin(run, go_steps)
        (run / "author-session.json").write_text(json.dumps({"session_id": "s"}) + "\n", encoding="utf-8")
        run_observe(run, 1, xml_text=twins, clock=_Clock())
        run_act(run, 1, candidate_id=cid(run, "goA"), authored_rung="id", gesture="tap", clock=_Clock(),
                fetch=then(twins, elsewhere), min_polls=1, prose_ref=1, expect="stay", confidence=0.9,
                reason="the first Go")
        run_observe(run, 1, xml_text=elsewhere, clock=_Clock())

        class Landing:
            def fetch_source(self, _sid=None):
                return twins

            def screenshot(self, _sid=None):
                return _fake_png(tag=b"landing")

        saved = globals()["_rebuild"]
        globals()["_rebuild"] = lambda *_args, **_kwargs: (None, "skipped")
        try:
            run_observe(run, 1, xml_text=elsewhere, clock=_Clock(), transport=Landing())
        finally:
            globals()["_rebuild"] = saved
        lines = _lines(run / "author-steps.jsonl")
        landed = lines[-1]
        names = {row.get("node_id") for row in landed.get("candidates") or []}
        source = (run / landed["page_source_path"]).read_text(encoding="utf-8")
        go = next((item for item in landed.get("words") or [] if item.get("word") == "Go"), {})
        _expect(landed.get("rebuild") == "rebuilt" and names == {"Fixture", "goA", "goB"}
                and landed.get("row_set_sha256") == lines[0].get("row_set_sha256") and source == twins
                and len(go.get("candidates") or []) == 2,
                f"a rebuilt observe must describe the landing screen: rebuild={landed.get('rebuild')!r} names={names!r}")
        shot = landed.get("screenshot")
        _expect(isinstance(shot, str) and shot == landed["page_source_path"][:-4] + ".png"
                and (run / shot).read_bytes() == _fake_png(tag=b"landing"),
                f"AC-AS10.3: a rebuilt observe's picture is of the landing screen, got {shot!r} "
                f"{landed.get('screenshot_reason')!r}")


def _review_stay_omitted() -> None:
    """F4: a stay trial that omits expect is judged by the stay its step declared."""
    import contextlib
    import io

    import author_walk

    f = _review_fixtures()
    screen, node, pin, target, cid, then = f['screen'], f['node'], f['pin'], f['target'], f['cid'], f['then']
    go_steps, twins, elsewhere = f['go_steps'], f['twins'], f['elsewhere']
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        switches = [{"prose_ref": "1", "text": 'Turn on "Wifi".', "targets": [target("Wifi", 0)]},
                    {"prose_ref": "E", "text": "", "targets": []}]
        run = root / "stay-omitted"
        pin(run, switches)
        off = screen(node("wifiA", "Wifi", 16, "Switch", "0"), node("wifiB", "Wifi", 120, "Switch", "0"))
        on_b = screen(node("wifiA", "Wifi", 16, "Switch", "0"), node("wifiB", "Wifi", 120, "Switch", "1"))
        run_observe(run, 1, xml_text=off, clock=_Clock())
        run_act(run, 1, candidate_id=cid(run, "wifiA"), authored_rung="id", gesture="tap", clock=_Clock(),
                fetch=then(off, off), min_polls=1, prose_ref=1, expect="stay", confidence=0.9, reason="the first")
        run_observe(run, 1, xml_text=off, clock=_Clock())
        first = _lines(run / "author-steps.jsonl")[-1]
        rc = run_act(run, 1, candidate_id=cid(run, "wifiB"), authored_rung="id", gesture="tap", clock=_Clock(),
                     fetch=then(off, on_b), min_polls=1, prose_ref=1, confidence=0.9, reason="the second")
        run_observe(run, 1, xml_text=on_b, clock=_Clock())
        second = _lines(run / "author-steps.jsonl")[-1]
        _expect(first.get("trial_result") == "failed" and rc == 0 and second.get("trial_result") == "worked"
                and any(item.get("source") == "trial" for item in second.get("lock") or []),
                f"a stay trial with no expect must be judged as its step's stay: first={first.get('trial_result')!r} "
                f"second={second.get('trial_result')!r}")


def _review_stay_end() -> None:
    """F4: a stay last step whose Expected word shows on one row seals."""
    import contextlib
    import io

    import author_walk

    f = _review_fixtures()
    screen, node, pin, target, cid, then = f['screen'], f['node'], f['pin'], f['target'], f['cid'], f['then']
    go_steps, twins, elsewhere = f['go_steps'], f['twins'], f['elsewhere']
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        shown = [{"prose_ref": "1", "text": 'Tap "Toggle".', "targets": [target("Toggle", 0)]},
                 {"prose_ref": "E", "text": "Synced", "targets": [target("Synced", 1, "arrival")]}]
        run = root / "stay-end"
        pin(run, shown)
        page = screen(node("toggle", "Toggle", 16, "Switch", "0"), node("state", "Synced", 120, "StaticText"))
        flipped = screen(node("toggle", "Toggle", 16, "Switch", "1"), node("state", "Synced", 120, "StaticText"))
        run_observe(run, 1, xml_text=page, clock=_Clock())
        run_act(run, 1, candidate_id=cid(run, "toggle"), authored_rung="id", gesture="tap", clock=_Clock(),
                fetch=then(page, flipped), min_polls=1, prose_ref=1, expect="stay", confidence=0.9, reason="the toggle")
        run_observe(run, 1, xml_text=flipped, clock=_Clock())
        verdict = author_walk.evaluate_finalize(_walk_state(run, _lines(run / "author-steps.jsonl")))
        _expect(verdict.get("outcome") == "sealed",
                f"a stay last step whose Expected word shows once must seal, got {verdict.get('outcome')!r} "
                f"{verdict.get('failing')!r}")


def _selftest_deviation_review() -> None:
    """AC-AS8.12 (ADR 0025): a word no item shows goes to the review as a deviation, never uncertain_step. The
    element is the row the step tapped; a prose step that no act names is a missing deviation."""
    create = next(row for row in candidate_table(STUDIO_FIXTURE_XML)["candidates"] if row["node_id"] == "floatingCreateButton")
    prose = '1. Tap "+".\n2. Tap "Gone".\n'
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        run = root / "deviation"
        run.mkdir()
        _sealable(run, [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
                        _committed(candidate_id=create["candidate_id"], prose_ref=1, expect="stay", gesture="tap"),
                        _observed(run, 2, STUDIO_FIXTURE_XML, "observe-0002.xml")],
                  [{"step_index": 1, "prose_ref": [1, 2], "prose_targets": [{"phrase": "+"}, {"phrase": "Gone"}]}],
                  prose=prose)
        pinned = (run / "prose.md").read_bytes()
        (run / "author-start.json").write_text(json.dumps({
            "prose_path": str(run / "prose.md"),
            "prose_sha256": hashlib.sha256(pinned).hexdigest(),
            "word_table": word_table(pinned.decode("utf-8")),
        }) + "\n", encoding="utf-8")
        forms = _FakeForms()
        rc, out = _finalize_out(run, ledger=root / "ledger.jsonl", start=forms)
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        refusals = [row for row in _read_jsonl(run / "author-steps.jsonl") if row.get("phase") == "refusal"]
        found = {(item.get("prose_ref"), item.get("word")): item for item in meta.get("deviations") or []}
        _expect(rc == PAUSED_EXIT and out.get("result") == "awaiting_review" and refusals == [] and forms.started != [],
                f"AC-AS8.12: open words go to the review, rc={rc} out={out!r} refusals={refusals!r}")
        plus, gone = found.get((1, "+")) or {}, found.get((2, "Gone")) or {}
        _expect(plus.get("kind") == "element" and plus.get("id") == "floatingCreateButton"
                and plus.get("candidate_id") == create["candidate_id"] and gone.get("kind") == "missing"
                and meta.get("passed_with_deviations") is True and len(found) == 2,
                f"AC-AS8.12: the tapped element stands in for '+', and 'Gone' is missing: {meta.get('deviations')!r}")
        items = [item for item in meta.get("review_items") or [] if item.get("deviation")]
        _expect(len(items) == 2 and all(item["trigger"] == "R2" and item["helper"] is False for item in items)
                and any("floatingCreateButton" in item["summary"] for item in items)
                and not any(item.get("earlier_run") for item in items),
                f"AC-AS8.12: one R2 item per deviation, naming the element: {items!r}")
        # ADR 0026, AC-26.9: with an intake report whose passed run used this element first for step 1, the item
        # names that run. A run that did not pass, a candidate not tried first, or another step names nothing.
        report = {"schema_version": 1, "candidates": [
            {"step": "1", "locator": "type == 'XCUIElementTypeButton' AND name == 'floatingCreateButton'",
             "run_id": "run-passed", "run_passed": True, "try_first": True},
            {"step": "1", "locator": "floatingCreateButton", "run_id": "run-failed", "run_passed": False, "try_first": True},
            {"step": "1", "locator": "floatingCreateButton", "run_id": "run-second", "run_passed": True, "try_first": False},
            {"step": "2", "locator": "floatingCreateButton", "run_id": "run-other-step", "run_passed": True, "try_first": True},
        ]}
        named = [item for item in _review_items(run, _lines(run / "author-steps.jsonl"), {"steps": [{}]},
                                                {"word_deviations": meta.get("deviations"), "deviations": {}, "prose_unnumbered": False}, []) if item.get("deviation")]
        _expect(not any(item.get("earlier_run") for item in named), f"AC-26.9: no report names no run: {named!r}")
        (run / INTAKE_REPORT_NAME).write_text(json.dumps(report) + "\n", encoding="utf-8")
        named = [item for item in _review_items(run, _lines(run / "author-steps.jsonl"), {"steps": [{}]},
                                                {"word_deviations": meta.get("deviations"), "deviations": {}, "prose_unnumbered": False}, []) if item.get("deviation")]
        runs = {item["deviation"].get("word"): item.get("earlier_run") for item in named}
        _expect(runs == {"+": "run-passed", "Gone": None}
                and any("a passed earlier run, run-passed, used the same item first" in item["summary"] for item in named),
                f"AC-26.9: the '+' item names the passed run whose first candidate was the tapped element: {named!r}")


def _review_finalize_observes() -> None:
    """F5: uncertain_step names, for each open word, the observe C2 reads for it: the step's act's own
    observe for an own word, the observe after it for an arrival word, not the latest observe."""
    import contextlib
    import io

    f = _review_fixtures()
    screen, node, pin, target, cid, then = f['screen'], f['node'], f['pin'], f['target'], f['cid'], f['then']
    steps = [{"prose_ref": "1", "text": 'Tap "Go" by "Name".', "targets": [target("Go", 0), target("Name", 1)]},
             {"prose_ref": "E", "text": "Welcome", "targets": [target("Welcome", 2, "arrival")]}]
    home = screen(node("go", "Go", 16), node("nameA", "Name", 120), node("nameB", "Name", 220))
    later = screen(node("go", "Go", 16), node("nameA", "Name", 120), node("nameB", "Name", 220),
                   node("welcomeA", "Welcome", 320), node("welcomeB", "Welcome", 420))
    last = screen(node("more", "More", 16))
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        run = Path(tmp) / "finalize-observes"
        pin(run, steps)
        run_observe(run, 1, xml_text=home, clock=_Clock())
        run_act(run, 1, candidate_id=cid(run, "go"), authored_rung="id", gesture="tap", clock=_Clock(),
                fetch=then(home, later), min_polls=1, prose_ref=1, expect="stay", confidence=0.9, reason="Go")
        run_observe(run, 1, xml_text=later, clock=_Clock())
        _append_jsonl(run / "author-steps.jsonl", {"phase": "act", "committed": True, "helper": "wait",
                                                    "step_index": 2, "started_at": "2026-12-03T12:00:00+00:00"})
        run_observe(run, 2, xml_text=last, clock=_Clock())
        rows = _lines(run / "author-steps.jsonl")
        code, found = _walk_finalize(run, rows, _Clock())
        after = _lines(run / "author-steps.jsonl")
    named = {(item.get("prose_ref"), item.get("word")): item.get("observe_path") for item in found or []}
    _expect(code is None and len(after) == len(rows)
            and named.get((1, "Name")) == rows[0].get("page_source_path")
            and named.get(("E", "Welcome")) == rows[2].get("page_source_path"),
            f"AC-AS8.12: a deviation names the observe C2 reads for each word, and appends no line: {code!r} {named!r}")


def _selftest_observe_walk() -> None:
    """AC-AS1.3 through AC-AS4.2: one observe line carries the words, the judgement and the return check."""

    def screen(*nodes: str) -> str:
        body = "".join(nodes)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="Fixture" '
            'visible="true" x="0" y="0" width="390" height="844">' + body +
            "</XCUIElementTypeApplication>\n"
        )

    def button(name: str, label: str, x: int) -> str:
        return (
            f'<XCUIElementTypeButton type="XCUIElementTypeButton" name="{name}" label="{label}" '
            f'visible="true" x="{x}" y="100" width="80" height="44"/>'
        )

    def pin(run: Path) -> None:
        run.mkdir(parents=True)
        (run / "author-start.json").write_text(json.dumps({
            "prose_path": "prose.txt", "prose_sha256": "ab", "written_at": "2026-12-03T12:00:00+00:00",
            "word_table": [
                {"prose_ref": "1", "text": 'Tap "Go".', "targets": [
                    {"word": "Go", "normalised": "go", "position": 0, "role": "own",
                     "dont_tap": False, "conflicting": False},
                ]},
                {"prose_ref": "E", "text": "My Site", "targets": [
                    {"word": "My Site", "normalised": "my site", "position": 1, "role": "arrival",
                     "dont_tap": False, "conflicting": False},
                ]},
            ],
        }) + "\n", encoding="utf-8")

    home = screen(button("goButton", "Go", 16))
    arrived = screen(
        button("siteA", "My Site", 16),
        button("siteB", "My Site", 120),
    )
    twins = screen(button("goA", "Go", 16), button("goB", "Go", 120))

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        listed = root / "listed"
        pin(listed)
        (listed / "planted-words.json").write_text(json.dumps({"words": ["Planted"]}) + "\n", encoding="utf-8")
        (listed / "author-locator-map.json").write_text(json.dumps({"names": {"Planted": []}}) + "\n", encoding="utf-8")
        rc = run_observe(listed, 1, xml_text=home, clock=_Clock())
        line = _lines(listed / "author-steps.jsonl")[-1]
        words = {item.get("word") for item in line.get("words") or []}
        go = next(item for item in line["words"] if item.get("word") == "Go")
        _expect(rc == 0 and words == {"Go", "My Site"} and "Planted" not in words
                and go["candidates"] and "tappable" in go["candidates"][0] and "kind" in go["candidates"][0]
                and "latches" in line and line.get("row_set_sha256"),
                f"an observe must list the uncovered words and the latches, rc={rc} line_words={line.get('words')!r}")
        try:
            main(["observe", "--run-dir", str(listed), "--step-index", "1", "--words", "[]"])
            raised = False
        except SystemExit:
            raised = True
        _expect(raised, "observe must take no new argument")

        clock = _Clock()
        clock.wall = datetime(2026, 12, 3, 12, 30, 2, tzinfo=timezone.utc)
        waited = root / "waited"
        pin(waited)
        run_observe(waited, 1, xml_text=home, clock=_Clock())
        _append_jsonl(waited / "author-steps.jsonl", {
            "phase": "act", "committed": True, "step_index": 1, "prose_ref": 1, "candidate_id": "c1",
            "authored_rung": "id", "gesture": "tap", "expect": "leave", "settle_outcome": "departed",
            "started_at": "2026-12-03T12:00:00+00:00", "deadline_s": 15,
        })
        _append_jsonl(waited / "author-steps.jsonl", {
            "phase": "act", "committed": True, "helper": "dismiss", "step_index": 1, "candidate_id": "c1",
            "gesture": "tap", "started_at": "2026-12-03T12:30:00+00:00",
        })
        _append_jsonl(waited / "author-steps.jsonl", {
            "phase": "resume", "resumed_at": "2026-12-03T12:30:00+00:00",
        })
        queue = [home, arrived, arrived]
        before = len(_lines(waited / "author-steps.jsonl"))
        rc = run_observe(waited, 1, loader=lambda: queue.pop(0), clock=clock)
        rows = _lines(waited / "author-steps.jsonl")
        judged = rows[-1]
        _expect(rc == 0 and len(rows) == before + 1 and judged.get("judge_wait_s", 99) < 15
                and any(item.get("source") == "shown" for item in judged.get("lock") or [])
                and not any(row.get("phase") == "resume" and row is not rows[3] for row in rows[-1:]),
                f"a steady new screen locks on the one observe line, rc={rc} judged={judged!r}")

        expired = root / "expired"
        pin(expired)
        run_observe(expired, 1, xml_text=twins, clock=_Clock())
        own = _lines(expired / "author-steps.jsonl")[-1]
        tapped = next(row["candidate_id"] for row in own["candidates"] if row.get("node_id") == "goA")
        late_clock = _Clock()
        late_clock.wall = datetime(2026, 12, 3, 12, 0, 1, tzinfo=timezone.utc)
        _append_jsonl(expired / "author-steps.jsonl", {
            "phase": "act", "committed": True, "step_index": 1, "prose_ref": 1, "candidate_id": tapped,
            "authored_rung": "id", "gesture": "tap", "expect": "leave", "settle_outcome": "present",
            "started_at": "2026-12-03T12:00:00+00:00", "deadline_s": 15, "trial_for": [1, "Go"],
        })

        def same_and_late():
            late_clock.wall += timedelta(seconds=20)
            return twins

        rc = run_observe(expired, 1, loader=same_and_late, clock=late_clock)
        missed = _lines(expired / "author-steps.jsonl")[-1]
        _expect(missed.get("judge_deadline_hit") is True and missed.get("trial_result") == "failed"
                and missed.get("act_line") == 2 and len(_lines(expired / "author-steps.jsonl")) == 3,
                f"an unchanged screen at the deadline fails on one line, rc={rc} missed={missed!r}")

        # F9 (second review, item 1): the wait runs to the deadline when the clock does not jump (AC-AS2.14(a)).
        steady = root / "steady"
        pin(steady)
        run_observe(steady, 1, xml_text=twins, clock=_Clock())
        own = _lines(steady / "author-steps.jsonl")[-1]
        by_node = {row.get("node_id"): row["candidate_id"] for row in own["candidates"]}
        steady_clock = _Clock()
        steady_clock.wall = datetime(2026, 12, 3, 12, 0, 1, tzinfo=timezone.utc)
        _append_jsonl(steady / "author-steps.jsonl", {
            "phase": "act", "committed": True, "step_index": 1, "prose_ref": 1, "candidate_id": by_node["goA"],
            "authored_rung": "id", "gesture": "tap", "expect": "leave", "settle_outcome": "present",
            "started_at": "2026-12-03T12:00:00+00:00", "deadline_s": 15, "trial_for": [1, "Go"],
        })
        reads = []

        def same(read=reads):
            read.append(steady_clock.wall)
            return twins

        rc = run_observe(steady, 1, loader=same, clock=steady_clock)
        polled = _lines(steady / "author-steps.jsonl")[-1]
        _expect(rc == 0 and polled.get("judge_deadline_hit") is True and polled.get("trial_result") == "failed"
                and polled.get("act_line") == 2 and len(reads) > 8 and polled.get("judge_wait_s", 0) >= 15
                and len(set(reads)) > 8,
                f"F9: an unchanged screen is read until the deadline, with a sleep between reads: "
                f"reads={len(reads)} line={ {k: polled.get(k) for k in ('judge_deadline_hit', 'trial_result', 'judge_wait_s')} }")
        # A later trial of the step names no expect: it takes the step's, and waits the same way.
        steady_clock.wall = datetime(2026, 12, 3, 12, 1, 1, tzinfo=timezone.utc)
        _append_jsonl(steady / "author-steps.jsonl", {
            "phase": "act", "committed": True, "step_index": 1, "prose_ref": 1, "candidate_id": by_node["goB"],
            "authored_rung": "id", "gesture": "tap", "settle_outcome": "present",
            "started_at": "2026-12-03T12:01:00+00:00", "deadline_s": 15, "trial_for": [1, "Go"],
        })
        del reads[:]
        rc = run_observe(steady, 1, loader=same, clock=steady_clock)
        inherited = _lines(steady / "author-steps.jsonl")[-1]
        _expect(rc == 0 and inherited.get("judge_deadline_hit") is True and inherited.get("trial_result") == "failed"
                and inherited.get("act_line") == 4 and len(reads) > 8,
                f"F9: a trial that takes its step's expect: leave waits to its deadline too: reads={len(reads)} "
                f"line={ {k: inherited.get(k) for k in ('act_line', 'judge_deadline_hit', 'trial_result')} }")

        pending = root / "pending"
        pin(pending)
        run_observe(pending, 1, xml_text=home, clock=_Clock())
        _append_jsonl(pending / "author-steps.jsonl", {
            "phase": "act", "committed": True, "step_index": 1, "prose_ref": 1,
            "candidate_id": _lines(pending / "author-steps.jsonl")[-1]["candidates"][0]["candidate_id"],
            "gesture": "tap", "expect": "leave", "settle_outcome": "departed",
            "started_at": "2026-12-03T12:00:00+00:00",
        })
        bare = screen(button("other", "Other", 16))
        rc = run_observe(pending, 1, xml_text=bare, clock=_Clock())
        held = _lines(pending / "author-steps.jsonl")[-1]
        _expect(any(item == ["E", "My Site"] for item in (held.get("latches") or {}).get("arrival_pending") or []),
                f"a missing arrival word pends under E, rc={rc} latches={held.get('latches')!r}")

        probed = root / "probed"
        pin(probed)
        one_site = screen(button("siteA", "My Site", 16))
        run_observe(probed, 1, xml_text=home, clock=_Clock())
        _append_jsonl(probed / "author-steps.jsonl", {
            "phase": "act", "committed": True, "helper": "probe", "probe": True, "step_index": 1,
            "probe_for": ["E", "My Site"], "candidate_id": "c1", "gesture": "tap",
            "settle_outcome": "present", "started_at": "2026-12-03T12:00:00+00:00", "confidence": 0.9,
        })
        rc = run_observe(probed, 1, xml_text=one_site, clock=_Clock())
        found = _lines(probed / "author-steps.jsonl")[-1]
        act = _lines(probed / "author-steps.jsonl")[1]
        _expect(found.get("probe_result") == "found" and found.get("act_line") == 2 and "probe_result" not in act,
                f"a probe is judged on its observe, rc={rc} found={found!r}")

        class _Boot:
            def __init__(self, xml: str) -> None:
                self.xml = xml
                self.boots = 0
                self.gestures: list = []

            def answers(self, _sid: str) -> bool:
                return False

            def boot(self, _caps, _script) -> str:
                self.boots += 1
                return "live"

            def quit(self, _sid: str) -> None:
                return None

            def fetch_source(self, _sid: str) -> str:
                return self.xml

            def screenshot(self, _sid: str) -> bytes:
                return _fake_png()

            def perform(self, *args, **kwargs) -> None:
                self.gestures.append(args)

        rebuilt = root / "rebuilt"
        pin(rebuilt)
        run_observe(rebuilt, 1, xml_text=home, clock=_Clock())
        _append_jsonl(rebuilt / "author-steps.jsonl", {
            "phase": "act", "committed": True, "step_index": 1, "prose_ref": 1, "candidate_id": "c9",
            "gesture": "tap", "expect": "leave", "started_at": "2026-12-03T12:00:00+00:00",
        })
        _append_jsonl(rebuilt / "author-steps.jsonl", {
            "phase": "observe", "step_index": 1, "act_line": 2, "trial_result": "failed",
            "started_at": "2026-12-03T12:00:01+00:00",
            "off_path_set": {"start_line": 1, "return_taken": False, "word": [1, "Go"]},
            "page_source_path": "sources/observe-0001.xml",
        })
        (rebuilt / "intake.json").write_text(json.dumps({
            "provision": {"status": "ready"},
            "target": {"platform": "ios", "device_name": "iPhone", "platform_version": "17.0",
                       "app_path": "/tmp/Fixture.app", "appium_url": "http://127.0.0.1:4723"},
        }) + "\n", encoding="utf-8")
        device = _Boot(home)
        rebuild_clock = _Clock()
        rebuild_clock.wall = datetime(2026, 12, 3, 12, 0, 2, tzinfo=timezone.utc)
        rc = run_observe(rebuilt, 1, loader=lambda: bare, transport=device, clock=rebuild_clock)
        back = _lines(rebuilt / "author-steps.jsonl")[-1]
        _expect(rc == 0 and back.get("return_check") == "passed" and back.get("rebuild") == "rebuilt"
                and device.gestures == [] and not any(row.get("phase") == "resume" for row in _lines(rebuilt / "author-steps.jsonl")),
                f"a return check with no return tap rebuilds on the observe, rc={rc} back={back!r} boots={device.boots}")

        blocked = root / "blocked"
        pin(blocked)
        run_observe(blocked, 1, xml_text=home, clock=_Clock())
        first = _lines(blocked / "author-steps.jsonl")[-1]
        button_id = next(row["candidate_id"] for row in first["candidates"] if row.get("node_id") == "goButton")
        _append_jsonl(blocked / "author-steps.jsonl", {
            "phase": "act", "committed": True, "step_index": 1, "prose_ref": 1, "candidate_id": button_id,
            "authored_rung": "id", "gesture": "type", "text": "hello-literal",
            "started_at": "2026-12-03T12:00:00+00:00",
        })
        _append_jsonl(blocked / "author-steps.jsonl", {
            "phase": "observe", "step_index": 1, "act_line": 2,
            "started_at": "2026-12-03T12:00:01+00:00",
            "off_path_set": {"start_line": 1, "return_taken": False, "word": [1, "Go"]},
            "page_source_path": "sources/observe-0001.xml",
        })
        (blocked / "author-plan.json").write_text(json.dumps({"steps": [{"step_index": 1}]}) + "\n", encoding="utf-8")
        stuck = _Boot(home)
        block_clock = _Clock()
        block_clock.wall = datetime(2026, 12, 3, 12, 0, 2, tzinfo=timezone.utc)
        rc = run_observe(blocked, 1, loader=lambda: bare, transport=stuck, clock=block_clock)
        stopped = _lines(blocked / "author-steps.jsonl")[-1]
        rc_act = run_act(blocked, 1, candidate_id=button_id, authored_rung="id", gesture="tap",
                         clock=_Clock(), prose_ref=1, transport=stuck)
        refusal = _lines(blocked / "author-steps.jsonl")[-1]
        _expect(stopped.get("rebuild") == "not_started" and stopped.get("rebuild_detail") == "rebuild_text_unknown"
                and (stopped.get("latches") or {}).get("ask_due") == "device" and stuck.boots == 0 and stuck.gestures == []
                and refusal.get("phase") == "refusal" and refusal.get("cause") == "device_off_path",
                f"a rebuild that cannot start asks for the device, rc={rc} act={rc_act} stopped={stopped!r} refusal={refusal!r}")


def _selftest_step_acts_only() -> None:
    """AC-AS8.8: a failed trial, a probe and a return tap are not steps."""
    import hashlib

    table = candidate_table(STUDIO_FIXTURE_XML)
    create = next(row for row in table["candidates"] if row["node_id"] == "floatingCreateButton")
    observe = {
        "phase": "observe", "step_index": 1, "started_at": "2026-12-03T12:00:00+00:00",
        "duration_s": 1.0, "candidates": table["candidates"],
    }
    failed = {
        "phase": "act", "committed": True, "step_index": 1, "candidate_id": "c-fail",
        "authored_rung": "id", "started_at": "2026-12-03T12:00:01+00:00", "duration_s": 0.1,
    }
    failed_observe = {
        "phase": "observe", "step_index": 1, "trial_result": "failed", "act_line": 2,
        "started_at": "2026-12-03T12:00:02+00:00", "duration_s": 0.1,
    }
    probe = {
        "phase": "act", "committed": True, "probe": True, "helper": "probe", "step_index": 1,
        "candidate_id": "c-probe", "started_at": "2026-12-03T12:00:03+00:00", "duration_s": 0.1,
    }
    returned = {
        "phase": "act", "committed": True, "helper": "return", "step_index": 1,
        "candidate_id": "c-return", "started_at": "2026-12-03T12:00:04+00:00", "duration_s": 0.1,
    }
    act = {
        "phase": "act", "committed": True, "step_index": 1, "candidate_id": create["candidate_id"],
        "authored_rung": "id", "started_at": "2026-12-03T12:00:05+00:00", "duration_s": 0.1,
    }
    second = dict(act, step_index=2, started_at="2026-12-03T12:00:06+00:00")
    script = "import replay_runtime as rt\nSETUP_STEPS = []\nSTEPS = [{'prose_ref': [1], 'step_index': 1}]\n\ndef replay():\n    return rt.outcome_of([], {})\n"
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "detour"
        run.mkdir()
        rows = [observe, failed, failed_observe, probe, returned, act]
        _write_lines(run / "author-steps.jsonl", rows)
        ir = {"setup_steps": [], "steps": [{"step_index": 1, "prose_ref": [1]}]}
        ir_bytes = (json.dumps(ir, sort_keys=True) + "\n").encode("utf-8")
        script_bytes = script.encode("utf-8")
        (run / "author-ir.json").write_bytes(ir_bytes)
        (run / "flow.py").write_bytes(script_bytes)
        (run / "author-meta.json").write_text(json.dumps({
            "ir_sha256": hashlib.sha256(ir_bytes).hexdigest(),
            "script_path": "flow.py",
            "script_sha256": hashlib.sha256(script_bytes).hexdigest(),
            "script_stamped_by": "author_stamp",
        }) + "\n", encoding="utf-8")
        (run / "prose.md").write_text("1. Tap Create.\n", encoding="utf-8")
        intake = {"run_id": run.name, "test_source": {"kind": "prose", "path": str(run / "prose.md")}}
        (run / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
        (run / "intake-approved.sha256").write_text(approved_intake_sha256(intake) + "\n", encoding="utf-8")
        accepted = _accepted_ir(run, rows, json.loads((run / "author-meta.json").read_text(encoding="utf-8")))
        clock = _Clock()
        clock.wall = datetime(2026, 12, 3, 12, 5, tzinfo=timezone.utc)
        ledger = Path(tmp) / "ledger" / "authored.jsonl"
        rc = finalize(run, ledger=ledger, clock=clock)
        state = pause(run, open_kind="review", clock=clock, transport=_Bootless())
        span_fail = dict(failed_observe, act_line=3)
        spanned = _step_spans([observe, act, failed, span_fail, probe, returned, second])
        filed = [row.get("helper") or row.get("candidate_id") for row in spanned[0]["probes"]]
        _expect(accepted is not None and rc == 0 and state["committed_steps"] == 1 and filed == ["probe"],
                f"detours are not steps, accepted={accepted is not None} rc={rc} pause={state!r} filed={filed!r}")


class _Bootless:
    def quit(self, _sid) -> None:
        return None


def _selftest_route_cover() -> None:
    """AC-AS8.2, AC-AS8.5, AC-AS8.8, AC-AS8.10, AC-AS8.11: what covers a target, and what a detour does not fail."""

    def screen(*nodes: str) -> str:
        body = "".join(nodes)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="Fixture" visible="true" '
            'x="0" y="0" width="390" height="844">' + body + "</XCUIElementTypeApplication>\n"
        )

    def button(name: str, label: str, x: int) -> str:
        return (
            f'<XCUIElementTypeButton type="XCUIElementTypeButton" name="{name}" label="{label}" '
            f'visible="true" x="{x}" y="80" width="90" height="40"/>'
        )

    def conditions(run: Path) -> list[tuple]:
        # A named target nothing covers is listed in open_words (a deviation, AC-AS8.12); it is still uncovered.
        route = _route_of(run, None)
        return [(item.get("step_index"), item.get("condition")) for item in route["uncertain"]] + \
            [(item.get("step_index"), "C2") for item in route["open_words"]]

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        other = screen(button("other", "Other", 10))
        one_go = screen(button("go", "Go", 10))
        home = screen(button("home", "Home", 10))
        save = screen(button("go", "Go", 10), button("save", "Save", 120))

        locked = root / "locked"
        locked.mkdir()
        own = _observed(locked, 1, other, "observe-0001.xml")
        own["lock"] = [{"prose_ref": 1, "word": "Go", "source": "trial", "row_identity": "c1"}]
        _sealable(locked, [own, _committed(prose_ref=1, candidate_id="c1")],
                  [{"step_index": 1, "prose_ref": [1], "prose_targets": [{"phrase": "Go", "on": "own"}]}],
                  prose='1. Tap "Go".\n')
        _expect((1, "C2") not in conditions(locked), f"a lock covers C2, got {conditions(locked)!r}")

        banned = root / "banned"
        banned.mkdir()
        _sealable(banned, [_observed(banned, 1, other, "observe-0001.xml"), _committed(prose_ref=1)],
                  [{"step_index": 1, "prose_ref": [1], "prose_targets": [{"phrase": "Save", "on": "own"}]}],
                  prose='1. Do not tap "Save".\n')
        _expect((1, "C2") not in conditions(banned), f"a don't-tap word covers C2, got {conditions(banned)!r}")

        typed = root / "typed"
        typed.mkdir()
        _sealable(typed, [_observed(typed, 1, other, "observe-0001.xml"),
                          _committed(prose_ref=1, gesture="type", typed_word=0)],
                  [{"step_index": 1, "prose_ref": [1], "prose_targets": [{"phrase": "Hello", "on": "own"}]}],
                  prose='1. Type "Hello".\n')
        _expect((1, "C2") not in conditions(typed), f"a typed word covers C2, got {conditions(typed)!r}")

        split = root / "split"
        split.mkdir()
        first = _observed(split, 1, other, "observe-0001.xml")
        first["lock"] = [{"prose_ref": 1, "word": "Go", "source": "trial"}]
        _sealable(split, [first, _committed(prose_ref=1),
                          _observed(split, 2, other, "observe-0002.xml"), _committed(2, prose_ref=1)],
                  [{"step_index": 1, "prose_ref": [1], "prose_targets": [{"phrase": "Go", "on": "own"}]},
                   {"step_index": 2, "prose_ref": [1], "prose_targets": [{"phrase": "Go", "on": "own"}]}],
                  prose='1. Tap "Go".\n')
        _expect((1, "C2") not in conditions(split) and (2, "C2") not in conditions(split),
                f"one lock covers a prose step split over two plan steps, got {conditions(split)!r}")

        pooled = root / "pooled"
        pooled.mkdir()
        _sealable(pooled, [_observed(pooled, 1, one_go, "observe-0001.xml"), _committed(prose_ref=1, candidate_id="c1"),
                           _observed(pooled, 2, other, "observe-0002.xml"), _committed(2, prose_ref=1)],
                  [{"step_index": 1, "prose_ref": [1], "prose_targets": [{"phrase": "Go", "on": "own"}]},
                   {"step_index": 2, "prose_ref": [1], "prose_targets": [{"phrase": "Go", "on": "own"}]}],
                  prose='1. Tap "Go".\n')
        _expect((1, "C2") not in conditions(pooled) and (2, "C2") not in conditions(pooled),
                f"one visible row on one plan step covers both, got {conditions(pooled)!r}")

        clash = root / "clash"
        clash.mkdir()
        _sealable(clash, [_observed(clash, 1, screen(button("x", "X", 10)), "observe-0001.xml"), _committed(prose_ref=1),
                          _observed(clash, 2, other, "observe-0002.xml"), _committed(2, prose_ref=1)],
                  [{"step_index": 1, "prose_ref": [1], "prose_targets": [{"phrase": "X", "on": "own"}]},
                   {"step_index": 2, "prose_ref": [1], "prose_targets": [{"phrase": "X", "on": "own"}]}],
                  prose='1. Do not tap "X". "X" goes back.\n')
        _expect((1, "C2") in conditions(clash) and (2, "C2") in conditions(clash),
                f"a conflicting word is not covered by one row, got {conditions(clash)!r}")

        later = root / "later-only"
        later.mkdir()
        _sealable(later, [_observed(later, 1, other, "observe-0001.xml"),
                          _committed(prose_ref=2, settle_outcome="departed"),
                          _observed(later, 2, home, "observe-0002.xml")],
                  [{"step_index": 1, "prose_ref": [2, "E"],
                    "prose_targets": [{"phrase": "Go", "on": "own"}, {"phrase": "My Site", "on": "after"}],
                    "arrival_query": "home"}],
                  prose='1. Wait.\n2. Tap "Go".\n\nExpected\nMy Site screen\n')
        # A trial lock under 2 does not cover E.
        rows = _read_jsonl(later / "author-steps.jsonl")
        rows[2]["lock"] = [{"prose_ref": 2, "word": "My Site", "source": "trial"}]
        _write_lines(later / "author-steps.jsonl", rows)
        _expect((1, "C2") in conditions(later), f"a lock under 2 does not cover E, got {conditions(later)!r}")

        arrival = root / "arrival-own"
        arrival.mkdir()
        _sealable(arrival, [_observed(arrival, 1, other, "observe-0001.xml"),
                            _committed(settle_outcome="departed"),
                            _observed(arrival, 2, home, "observe-0002.xml")],
                  [{"step_index": 1, "prose_ref": [1], "arrival_query": "home",
                    "prose_targets": [{"phrase": "Home", "on": "own"}]}],
                  prose="1. Open the Home screen.\n")
        _expect((1, "C2") not in conditions(arrival),
                f"an arrival word is read on the arrival observe, got {conditions(arrival)!r}")

        tapped = root / "tapped-save"
        tapped.mkdir()
        _sealable(tapped, [_observed(tapped, 1, save, "observe-0001.xml"), _committed(prose_ref=1)],
                  [{"step_index": 1, "prose_ref": [1], "prose_targets": [{"phrase": "Go", "on": "own"}]}],
                  prose='1. Tap "Go". Do not tap "Save".\n')
        save_id = next(row["candidate_id"] for row in page_rows(save) if row.get("label") == "Save" or row.get("name") == "save")
        rows = _read_jsonl(tapped / "author-steps.jsonl")
        rows[1]["candidate_id"] = save_id
        _write_lines(tapped / "author-steps.jsonl", rows)
        _expect((1, "dont_tap") in conditions(tapped), f"an avoided row is dont_tap, got {conditions(tapped)!r}")
        rows.extend(_asked("ask-0009", 1, "A", prose_step=1, phrase="Save"))
        rows[0]["lock"] = [{"prose_ref": 1, "word": "Save", "source": "person"}]
        _write_lines(tapped / "author-steps.jsonl", rows)
        _expect((1, "dont_tap") in conditions(tapped),
                f"an answer and a person lock do not clear dont_tap, got {conditions(tapped)!r}")

        probed = root / "probed"
        probed.mkdir()
        _sealable(probed, [_observed(probed, 1, other, "observe-0001.xml"), _committed(),
                           _observed(probed, 2, other, "observe-0002.xml"),
                           _committed(2, probe=True, helper="probe"),
                           _observed(probed, 3, other, "observe-0003.xml")],
                  [{"step_index": 1, "prose_ref": [1]}])
        _expect((1, "C3") not in conditions(probed), f"a probe in the span is not C3, got {conditions(probed)!r}")

        alerted = root / "alerted"
        alerted.mkdir()
        tip = _alert_xml("Tip", ("OK",))
        ok = next(row["candidate_id"] for row in page_rows(tip) if row.get("name") == "OK")
        failed = _committed(candidate_id="c0")
        judge = _observed(alerted, 1, tip, "observe-0002.xml")
        judge["trial_result"] = "failed"
        judge["act_line"] = 2
        judge["off_path_set"] = {"start_line": 1, "return_taken": False, "word": [1, "Go"]}
        _sealable(alerted, [_observed(alerted, 1, other, "observe-0001.xml"), failed, judge,
                            _committed(1, candidate_id=ok, helper="dismiss"),
                            _observed(alerted, 1, other, "observe-0003.xml"),
                            _committed(1, candidate_id="c1")],
                  [{"step_index": 1, "prose_ref": [1]}])
        _expect((1, "C3") not in conditions(alerted),
                f"a dismiss inside the detour names the alert, got {conditions(alerted)!r}")

        asked = root / "decision"
        asked.mkdir()
        _sealable(asked, [_observed(asked, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                          _observed(asked, 2, _alert_xml("Rate this app", ("Rate", "Later")), "observe-0002.xml"),
                          {"phase": "ask", "ask_id": "ask-0004", "step_index": 1, "form": "decision",
                           "decisions": [{"phrase": "Rate", "prose_ref": 1, "rows": ["c1"]}],
                           "started_at": "2026-12-03T12:00:02+00:00"},
                          {"phase": "ask_answer", "ask_id": "ask-0004",
                           "answers": [{"answer": "pick", "row": "c1"}],
                           "answered_at": "2026-12-03T12:00:03+00:00"}],
                  [{"step_index": 1, "prose_ref": [1]}])
        _expect((1, "C3") in conditions(asked),
                f"a decision answer does not resolve C3, got {conditions(asked)!r}")
        _expect(getattr(sys.modules[__name__], "_reusable_bindings", None) is None,
                "a sealed sibling run is not read")


def _selftest_finalize_order() -> None:
    """AC-AS12.1, AC-AS1.8, AC-AS6.5, AC-AS8.9: prose_changed, then the walk, then one uncertain_step line."""
    prose = '1. Tap "Go".\n2. Tap "Save".\n'
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        changed = root / "changed"
        changed.mkdir()
        _sealable(changed, [_observed(changed, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed()],
                  [{"step_index": 1, "prose_ref": [1]}], prose=prose)
        original = (changed / "prose.md").read_bytes()
        (changed / "author-start.json").write_text(json.dumps({
            "prose_path": str(changed / "prose.md"),
            "prose_sha256": hashlib.sha256(original).hexdigest(),
            "word_table": [],
        }) + "\n", encoding="utf-8")
        rows = _read_jsonl(changed / "author-steps.jsonl")
        rows[0]["latches"] = {"ask_due": [[1, "Go", "all_failed"]]}
        _write_lines(changed / "author-steps.jsonl", rows)
        (changed / "prose.md").write_bytes(original + b"\n")
        forms = _FakeForms()
        rc, out = _finalize_out(changed, ledger=root / "ledger.jsonl", start=forms)
        meta = json.loads((changed / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == 2 and out.get("reason") == "prose_changed" and meta.get("failure_reason") == "prose_changed"
                and meta.get("status") == "attempted_and_failed" and forms.started == [],
                f"a changed prose file ends the run before any other refusal, rc={rc} out={out!r} meta={meta!r}")

        stale = root / "stale"
        stale.mkdir()
        _sealable(stale, [_observed(stale, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed()],
                  [{"step_index": 1, "prose_ref": [1]}], prose=prose)
        pinned = (stale / "prose.md").read_bytes()
        (stale / "author-start.json").write_text(json.dumps({
            "prose_path": str(stale / "prose.md"),
            "prose_sha256": hashlib.sha256(pinned).hexdigest(),
            "word_table": word_table(pinned.decode("utf-8")),
        }) + "\n", encoding="utf-8")
        rc, out = _finalize_out(stale, ledger=root / "ledger.jsonl")
        _expect(rc == 2 and out.get("reason") == "stale_observe",
                f"finalize with no observe after the act refuses stale_observe, rc={rc} out={out!r}")

        open_words = root / "open"
        open_words.mkdir()
        _sealable(open_words, [_observed(open_words, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                               _observed(open_words, 2, STUDIO_FIXTURE_XML, "observe-0002.xml")],
                  [{"step_index": 1, "prose_ref": [1]}], prose=prose)
        pinned = (open_words / "prose.md").read_bytes()
        (open_words / "author-start.json").write_text(json.dumps({
            "prose_path": str(open_words / "prose.md"),
            "prose_sha256": hashlib.sha256(pinned).hexdigest(),
            "word_table": word_table(pinned.decode("utf-8")),
        }) + "\n", encoding="utf-8")
        forms = _FakeForms()
        rc, out = _finalize_out(open_words, ledger=root / "ledger.jsonl", start=forms)
        refusal = [row for row in _read_jsonl(open_words / "author-steps.jsonl") if row.get("phase") == "refusal"]
        # AC-AS8.12 (ADR 0025): open words are deviations, not a walk refusal. This plan names no prose_targets,
        # so the route still refuses the plan itself, with no line and no form.
        _expect(refusal == [] and not any(item.get("word") for item in out.get("failing") or []) and forms.started == [],
                f"two open words make no walk refusal line, rc={rc} out={out!r} refusal={refusal!r}")

        for source in ("probe", "shown"):
            anchored = root / f"anchor-{source}"
            anchored.mkdir()
            observed = _observed(anchored, 1, _AA60_SIGN_IN, "observe-0001.xml")
            identity = "site-title-button" if source == "probe" else ["site-title-button", "c2"]
            observed["lock"] = [{"prose_ref": "E", "word": "My Site", "source": source, "row_identity": identity}]
            _sealable(anchored, [observed, _committed(settle_outcome="departed"),
                                 _observed(anchored, 2, _AA60_SITE, "observe-0002.xml")],
                      [{"step_index": 1, "arrival_query": "site-title-button", "prose_ref": [1],
                        "binding": {"source": "ask", "rows": ["site-title-button"]}}],
                      prose="1. Sign in.\n")
            rc, out = _finalize_out(anchored, ledger=root / "ledger.jsonl")
            meta = json.loads((anchored / "author-meta.json").read_text(encoding="utf-8"))
            _expect(meta.get("terminal_anchor_unproven") is True and meta.get("confidence_min") == 0.6,
                    f"a {source} lock leaves the anchor unproven, rc={rc} out={out!r} meta={meta!r}")


def _item_triggers(run: Path) -> list[str]:
    rows = _read_jsonl(run / "author-steps.jsonl")
    ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8"))
    route = {"prose_unnumbered": False, "deviations": {"asked": []}, "steps": []}
    return [item["trigger"] for item in _review_items(run, rows, ir, route, [])]


def _selftest_review_counts() -> None:
    """AC-AS8.3: one item per lock, per unanswered-by-a-lock ask, and per failed word."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        def triggers(run: Path) -> list[str]:
            return _item_triggers(run)

        locked = root / "two-locks"
        locked.mkdir()
        own = _observed(locked, 1, STUDIO_FIXTURE_XML, "observe-0001.xml")
        own["lock"] = [
            {"prose_ref": 1, "word": "Go", "source": "trial"},
            {"prose_ref": 1, "word": "Save", "source": "probe"},
        ]
        _sealable(locked, [own, _committed()], [{"step_index": 1, "prose_ref": [1]}])
        _expect(triggers(locked).count("R3") == 2, f"one R3 per lock, got {triggers(locked)!r}")

        person = root / "person"
        person.mkdir()
        _sealable(person, [_observed(person, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                           *_asked("ask-0001", 1, "A", prose_step=1, phrase="Go")],
                  [{"step_index": 1, "prose_ref": [1]}])
        _expect(triggers(person).count("R3") == 1, f"a person's lock is one R3, got {triggers(person)!r}")

        shown = root / "shown"
        shown.mkdir()
        screen = _observed(shown, 1, STUDIO_FIXTURE_XML, "observe-0001.xml")
        screen["lock"] = [{"prose_ref": "E", "word": "My Site", "source": "shown", "row_identity": ["a", "b"]}]
        _sealable(shown, [screen, _committed()], [{"step_index": 1, "prose_ref": [1]}])
        _expect(triggers(shown).count("R3") == 1, f"a shown lock is one R3, got {triggers(shown)!r}")

        for label, answer in (
            ("note", {"phase": "ask_answer", "ask_id": "ask-0008", "answers": [{"answer": "note"}]}),
            ("go_on", {"phase": "ask_answer", "ask_id": "ask-0008", "answers": [{"answer": "go_on"}]}),
        ):
            run = root / label
            run.mkdir()
            _sealable(run, [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                            {"phase": "ask", "ask_id": "ask-0008", "step_index": 1, "phrase": "Go",
                             "prose_step": 1, "rows": ["c1"]},
                            answer],
                      [{"step_index": 1, "prose_ref": [1]}])
            rc, out = _finalize_out(run, ledger=root / "ledger.jsonl", start=_FakeForms())
            _expect(triggers(run).count("R3") == 1 and rc == PAUSED_EXIT and _status_of(run) == "awaiting_review",
                    f"a {label} answer is one R3 and awaits review, rc={rc} out={out!r} items={triggers(run)!r}")

        # AS68 (AC-AS8.3, AC-AS6.13(e)): an answered device ask, and an ask answered wrong_tap, each raise one R3,
        # and a run with no other trigger still ends in the review. The ask and answer lines are in the shape the
        # helper writes; _selftest_wrong_tap counts the same items on a walk the helper wrote itself.
        def asked_on_form(cause: str) -> dict:
            return {"phase": "ask", "form": "decision", "ask_id": "ask-0008", "step_index": 1, "late": False,
                    "observe_path": "sources/observe-0001.xml", "decisions": [{
                        "phrase": "Go", "word": "Go", "prose_ref": 1, "step_index": 1, "rows": [], "pick": None,
                        "cause": cause, "trigger": "T5" if cause == "device_off_path" else "T1",
                        "cited_observe_path": "sources/observe-0001.xml"}]}

        def told(answer: str, **fields) -> dict:
            return dict({"phase": "ask_answer", "ask_id": "ask-0008", "answered_at": "2026-12-03T12:01:00Z",
                         "token_sha256": "0" * 64, "note": "", "answers": [{"position": 0, "answer": answer, "row": None}]},
                        **fields)

        for label, lines in (
            ("back", [_committed(), asked_on_form("device_off_path"), told("back"),
                      {"phase": "resume", "result": "matched", "resumed_at": "2026-12-03T12:01:01+00:00",
                       "return_check": "passed"}]),
            ("wrong_tap", [_committed(candidate_id="c-wrong"), asked_on_form("no_candidate"),
                           told("wrong_tap", act_line=2, lock_withdrawn=[{"prose_ref": 1, "word": "Go", "act_line": 2}]),
                           _committed()]),
        ):
            run = root / f"asked-{label}"
            run.mkdir()
            _sealable(run, [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), *lines],
                      [{"step_index": 1, "prose_ref": [1]}])
            rc, out = _finalize_out(run, ledger=root / "ledger.jsonl", start=_FakeForms())
            items = [(item.get("trigger"), item.get("summary")) for item in out.get("items") or []]
            _expect(rc == PAUSED_EXIT and _status_of(run) == "awaiting_review" and items == [("R3", f"ask-0008 answered {label}")],
                    f"AS68: an ask answered {label} is one R3, and a run whose only trigger it is awaits review, "
                    f"rc={rc} out={out!r}")

        withdrawn = root / "withdrawn"
        withdrawn.mkdir()
        first = _observed(withdrawn, 1, STUDIO_FIXTURE_XML, "observe-0001.xml")
        first["lock"] = [{"prose_ref": 1, "word": "Go", "source": "person"}]
        later = _observed(withdrawn, 2, STUDIO_FIXTURE_XML, "observe-0002.xml")
        later["lock_withdrawn"] = [{"prose_ref": 1, "word": "Go"}]
        _sealable(withdrawn, [first, _committed(), later, *_asked("ask-0001", 1, "A", prose_step=1, phrase="Go")],
                  [{"step_index": 1, "prose_ref": [1]}])
        _expect(triggers(withdrawn).count("R3") == 1, f"a withdrawn person lock is one R3, got {triggers(withdrawn)!r}")

        probed = root / "probe-r2"
        probed.mkdir()
        _sealable(probed, [_observed(probed, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(prose_ref=1),
                           _committed(1, probe=True, helper="probe", candidate_id="c-probe"),
                           _committed(1, helper="return", candidate_id="c-return"),
                           _committed(1, candidate_id="c-fail"),
                           {"phase": "observe", "step_index": 1, "trial_result": "failed", "act_line": 5,
                            "started_at": "2026-12-03T12:00:04+00:00", "duration_s": 0.1}],
                  [{"step_index": 1, "prose_ref": [1]}])
        items = _review_items(probed, _read_jsonl(probed / "author-steps.jsonl"),
                              json.loads((probed / "author-ir.json").read_text(encoding="utf-8")),
                              {"prose_unnumbered": False, "deviations": {"asked": []}, "steps": []}, [])
        probe_items = [item for item in items if item["trigger"] == "R2" and "probe" in item["summary"]]
        _expect(len(probe_items) == 1 and "c-return" in probe_items[0]["summary"]
                and not any("c-fail" in item["summary"] for item in items),
                f"one R2 for a probe and its return, none for the failed trial, got {items!r}")

        missed = root / "missed"
        missed.mkdir()
        _sealable(missed, [_observed(missed, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
                           _committed(prose_ref=1, candidate_id="c-fail"),
                           {"phase": "observe", "step_index": 1, "trial_result": "failed", "act_line": 2,
                            "prose_ref": 1, "word": "Go", "started_at": "2026-12-03T12:00:02+00:00", "duration_s": 0.1},
                           _committed(candidate_id="c-ok")],
                  [{"step_index": 1, "prose_ref": [1]}])
        rc, out = _finalize_out(missed, ledger=root / "ledger.jsonl", start=_FakeForms())
        _expect(triggers(missed).count("R2") == 1 and rc == PAUSED_EXIT,
                f"a word whose trials failed is one R2 and awaits review, rc={rc} items={triggers(missed)!r}")

        two = root / "two-words"
        two.mkdir()
        _sealable(two, [_observed(two, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
                        _committed(prose_ref=1, candidate_id="c1"),
                        {"phase": "observe", "step_index": 1, "trial_result": "failed", "act_line": 2,
                         "prose_ref": 1, "word": "Go", "started_at": "2026-12-03T12:00:02+00:00", "duration_s": 0.1},
                        _committed(prose_ref=2, candidate_id="c2"),
                        {"phase": "observe", "step_index": 2, "trial_result": "failed", "act_line": 4,
                         "prose_ref": 2, "word": "Save", "started_at": "2026-12-03T12:00:04+00:00", "duration_s": 0.1},
                        _committed(candidate_id="c-ok")],
                  [{"step_index": 1, "prose_ref": [1]}])
        _expect(triggers(two).count("R2") == 2, f"two failed words raise two R2s, got {triggers(two)!r}")

        outside = root / "dismiss-out"
        outside.mkdir()
        screen = _alert_xml("Tip", ("OK",))
        ok = next(row["candidate_id"] for row in page_rows(screen) if row.get("name") == "OK")
        _sealable(outside, [_observed(outside, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                            _observed(outside, 2, screen, "observe-0002.xml"),
                            _committed(2, candidate_id=ok, helper="dismiss"),
                            _observed(outside, 3, STUDIO_FIXTURE_XML, "observe-0003.xml")],
                  [{"step_index": 1, "prose_ref": [1]},
                   {"step_index": 2, "prose_ref": [], "helper_kind": "dismiss"}])
        _expect(triggers(outside).count("R2") == 1, f"a dismiss outside a detour is one R2, got {triggers(outside)!r}")

        inside = root / "dismiss-in"
        inside.mkdir()
        _sealable(inside, [_observed(inside, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
                           _committed(candidate_id="c-fail"),
                           {"phase": "observe", "step_index": 1, "trial_result": "failed", "act_line": 2,
                            "started_at": "2026-12-03T12:00:02+00:00", "duration_s": 0.1,
                            "page_source_path": "sources/observe-0001.xml"},
                           _committed(helper="dismiss", candidate_id=ok),
                           _committed(candidate_id="c-ok")],
                  [{"step_index": 1, "prose_ref": [1]}])
        _expect(triggers(inside).count("R2") == 0, f"a dismiss inside a detour is not an R2, got {triggers(inside)!r}")

        alert_act = root / "unplanned"
        alert_act.mkdir()
        _sealable(alert_act, [_observed(alert_act, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                              _observed(alert_act, 2, screen, "observe-0002.xml"),
                              _committed(2, candidate_id=ok, helper="unplanned_screen"),
                              *_asked("ask-0003", 2, "A", prose_step=1, phrase=None, rows=(ok,))],
                  [{"step_index": 1, "prose_ref": [1]},
                   {"step_index": 2, "prose_ref": [], "helper_kind": "unplanned_screen"}])
        _expect(triggers(alert_act).count("R2") == 1,
                f"an unplanned_screen answer raises one R2, got {triggers(alert_act)!r}")


def _aa60_like_sign_in() -> str:
    """The synthetic sign-in screen with the keyboard's "Continue" key and three "Log In" rows added."""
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
    return AA60_SIGN_IN_XML.replace("</XCUIElementTypeApplication>", extra + "</XCUIElementTypeApplication>")


def _selftest_aa60_like() -> None:
    """AC-AS1.3, AC-AS10.1, AC-AS11.2: a scripted sign-in. No model, no device, no ask before finalize."""
    from author_stamp import _AA60_LIKE, stamp as stamp_run

    sign_in = _aa60_like_sign_in()
    screens = {"sign-in": sign_in, "site": AA60_SITE_XML, "posts": _POSTS_XML}
    moves = {
        ("sign-in", "continueButton"): "site",
        ("site", "site-title-button"): "posts",
        ("posts", "posts-back-button"): "site",
    }
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        run = root / "aa60-like"
        run.mkdir()
        prose = run / "prose.md"
        prose.write_text(_AA60_LIKE, encoding="utf-8")
        intake = {
            "run_id": "aa60-like",
            "test_source": {"kind": "prose", "path": str(prose)},
            "target": {
                "platform": "ios", "device_name": "iPhone 16", "platform_version": "18.0",
                "udid": "SIM-UDID-1", "app_path": "/tmp/fixture/WordPress.app",
                "appium_url": "http://127.0.0.1:4723", "build": {"tree_sha256": "a" * 64},
            },
            "provision": {"status": "ready", "session_id": "provision-dead"},
            "credentials": {"env_path": str(run / "missing.env"), "keys_present": []},
        }
        (run / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
        (run / "intake-approved.sha256").write_text(approved_intake_sha256(intake) + "\n", encoding="utf-8")
        device = _FakeDevice(screens, "sign-in", moves)
        sid = device.boot({}, "")
        clock = _Clock()

        def see(step: int) -> int:
            return run_observe(run, step, xml_text=device.fetch_source(sid), clock=clock)

        def tap(step: int, candidate: str, **kwargs) -> int:
            return run_act(
                run, step, candidate_id=candidate, authored_rung="id", gesture="tap",
                transport=device, fetch=lambda: device.fetch_source(sid), clock=clock, **kwargs,
            )

        rc = see(0)
        first = _lines(run / "author-steps.jsonl")[-1]
        by_node = {row.get("node_id"): row.get("candidate_id") for row in first.get("candidates") or []}
        _expect(rc == 0 and by_node.get("usernameField") and by_node.get("continueButton"),
                f"the sign-in observe must name the field and Continue, rc={rc} nodes={sorted(by_node)}")
        name_id = by_node["usernameField"]
        rc = tap(0, name_id, prose_ref=3, confidence=0.9, reason="the name field")
        rc = see(0)
        judged = _lines(run / "author-steps.jsonl")[-1]
        named = [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "act" and row.get("prose_ref") == 3]
        _expect(rc == 0 and len(named) == 1 and not judged.get("lock"),
                f"step 3's tap names 3 and writes no lock, rc={rc} judged={judged!r}")
        logins = [row.get("candidate_id") for row in first["candidates"] if row.get("text") == "Log In"]
        refused = []
        for candidate in logins:
            tap(1, candidate, prose_ref=6, confidence=0.9, reason="not this row")
            refused.append(_lines(run / "author-steps.jsonl")[-1])
        _expect(len(logins) == 3 and all(row.get("phase") == "refusal" and row.get("cause") == "dont_tap" for row in refused),
                f"each Log In row is refused dont_tap, rows={logins!r} refused={refused!r}")
        rc = tap(1, by_node["continueButton"], prose_ref=6, expect="leave", confidence=0.9, reason="the Continue button")
        rc = see(1)
        arrived = _lines(run / "author-steps.jsonl")[-1]
        trial = [item for item in arrived.get("lock") or [] if item.get("source") == "trial" and item.get("word") == "Continue"]
        pending = (arrived.get("latches") or {}).get("arrival_pending") or []
        _expect(rc == 0 and trial and any(item == ["E", "My Site"] for item in pending),
                f"Continue locks trial and My Site pends under E, rc={rc} arrived={arrived!r}")
        site = {row.get("node_id"): row.get("candidate_id") for row in arrived.get("candidates") or []}
        rc = tap(1, site["site-title-button"], helper="probe", probe_for=["E", "My Site"], confidence=0.9, reason="open the next screen")
        rc = see(1)
        opened = _lines(run / "author-steps.jsonl")[-1]
        probe_lock = [item for item in opened.get("lock") or [] if item.get("source") == "probe" and item.get("word") == "My Site"]
        _expect(rc == 0 and probe_lock and (opened.get("latches") or {}).get("off_path"),
                f"My Site locks probe and the detour is open, rc={rc} opened={opened!r}")
        posts = {row.get("node_id"): row.get("candidate_id") for row in opened.get("candidates") or []}
        rc = tap(1, posts["posts-back-button"], helper="return")
        rc = see(1)
        back = _lines(run / "author-steps.jsonl")[-1]
        _expect(rc == 0 and back.get("return_check") == "passed" and not (back.get("latches") or {}).get("off_path"),
                f"one return tap clears off_path, rc={rc} back={back!r}")
        rows = _lines(run / "author-steps.jsonl")
        _expect(not any(row.get("phase") == "ask" for row in rows) and not (run / "pause-state.json").is_file(),
                "zero asks and zero pauses before finalize")
        (run / "author-plan.json").write_text(json.dumps({"steps": [
            {"step_index": 0, "prose": "Type the name.", "candidate_id": name_id, "authored_rung": "id",
             "prose_ref": [1, 2, 3], "prose_targets": []},
            {"step_index": 1, "prose": 'Tap "Continue".', "candidate_id": by_node["continueButton"],
             "authored_rung": "id", "prose_ref": [4, 5, 6, "E"], "arrival_query": "site-title-button",
             "prose_targets": [
                 {"phrase": "Continue", "on": "own"},
                 {"phrase": "Log In", "on": "own"},
                 {"phrase": "My Site", "on": "after"},
             ]},
        ]}) + "\n", encoding="utf-8")
        (run / "author-meta.json").write_text(
            json.dumps({"status": "draft", "script_path": "flow.py"}) + "\n", encoding="utf-8")
        stamped = stamp_run(run)
        rc, out = _finalize_out(run, ledger=root / "ledger.jsonl")
        triggers = [item.get("trigger") for item in out.get("items") or []]
        _expect(stamped == 0 and rc == PAUSED_EXIT and triggers.count("R3") == 2
                and triggers.count("R2") == 1 and triggers.count("R4") == 1 and len(triggers) == 4,
                f"the review holds R3 twice, R2 once and R4 once, stamp={stamped} rc={rc} out={out!r}")


def _fake_png(width: int = 390, height: int = 844, tag: bytes = b"") -> bytes:
    """A hand-built PNG header (signature and IHDR sizes), never a real capture."""
    return b"\x89PNG\r\n\x1a\n" + (13).to_bytes(4, "big") + b"IHDR" + width.to_bytes(4, "big") + height.to_bytes(4, "big") + tag


class _ShotDevice(_FakeSession):
    """A fake session that scripts each source read and each capture, and records the call order."""

    def __init__(self, sources: list[str], shots: list) -> None:
        super().__init__(sources[0])
        self.sources, self.shots, self.calls = list(sources), list(shots), []

    def fetch_source(self, session_id: str) -> str:
        self.calls.append("source")
        source = self.sources.pop(0) if len(self.sources) > 1 else self.sources[0]
        if isinstance(source, Exception):
            raise source
        return source

    def screenshot(self, session_id: str) -> bytes:
        self.calls.append("capture")
        shot = self.shots.pop(0) if len(self.shots) > 1 else self.shots[0]
        if isinstance(shot, Exception):
            raise shot
        return shot


def _selftest_screenshot() -> None:
    """AS50 (AC-AS10.3): every observe reads the source, captures, and reads again; one retry; then null with
    a reason. The observe succeeds either way, and the picture is of the screen the line describes."""
    import contextlib
    import io

    still = AA60_SIGN_IN_XML
    moved = AA60_SITE_XML
    later = _POSTS_XML

    def observed(root: Path, name: str, device) -> tuple[int, dict, Path]:
        run = root / name
        run.mkdir()
        _write_intake(run)
        with contextlib.redirect_stdout(io.StringIO()):
            code = run_observe(run, 1, clock=_Clock(), transport=device)
        lines = _lines(run / "author-steps.jsonl")
        _expect(len(lines) == 1, f"{name}: an observe appends one line, got {len(lines)}")
        return code, lines[0], run

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        device = _ShotDevice([still], [_fake_png(tag=b"still")])
        code, line, run = observed(root, "steady", device)
        _expect(device.calls == ["source", "capture", "source"],
                f"AC-AS10.3(a): the call order is source, capture, source, got {device.calls!r}")
        shot = line.get("screenshot")
        _expect(code == 0 and shot == "sources/observe-0001.png" and line.get("screenshot_reason") is None
                and (run / shot).read_bytes() == _fake_png(tag=b"still"),
                f"a steady screen saves its capture beside the page source, got {shot!r} {line.get('screenshot_reason')!r}")

        device = _ShotDevice([still, moved, moved], [_fake_png(tag=b"one"), _fake_png(tag=b"two")])
        code, line, run = observed(root, "retry", device)
        _expect(device.calls == ["source", "capture", "source", "capture", "source"],
                f"AC-AS10.3(b): two reads that differ retry once, got {device.calls!r}")
        _expect(code == 0 and line.get("screenshot") == "sources/observe-0001.png"
                and (run / "sources/observe-0001.png").read_bytes() == _fake_png(tag=b"two")
                and (run / line["page_source_path"]).read_text(encoding="utf-8") == moved
                and line["row_set_sha256"] == _identity_sha(candidate_table(moved)["candidates"]),
                f"the retry's capture and the screen it shows are the line's: {line.get('screenshot')!r}")

        device = _ShotDevice([still, moved, later], [_fake_png()])
        code, line, run = observed(root, "moving", device)
        _expect(device.calls == ["source", "capture", "source", "capture", "source"],
                f"AC-AS10.3(b): one retry and no more, got {device.calls!r}")
        _expect(code == 0 and "screenshot" in line and line["screenshot"] is None
                and line.get("screenshot_reason") == "screen_moving" and not list((run / "sources").glob("*.png")),
                f"AC-AS10.3(c): two reads that still differ give null with screen_moving, got {line.get('screenshot')!r} "
                f"{line.get('screenshot_reason')!r}")
        _expect((run / line["page_source_path"]).read_text(encoding="utf-8") == still
                and line["row_set_sha256"] == _identity_sha(candidate_table(still)["candidates"]),
                "F15 (second review, item 12): with no picture, the line's rows and its saved page source are the "
                "read the observe took before the capture, not a later read of a screen still moving")

        device = _ShotDevice([still], [RuntimeError("no capture")])
        code, line, run = observed(root, "failed", device)
        _expect(code == 0 and "screenshot" in line and line["screenshot"] is None
                and line.get("screenshot_reason") == "capture_failed: RuntimeError"
                and not list((run / "sources").glob("*.png")),
                f"AC-AS10.3(c): a failed capture gives null with its reason, got {line.get('screenshot_reason')!r}")

        device = _ShotDevice([still], [b"<html>not a picture</html>"])
        code, line, run = observed(root, "not-png", device)
        _expect(code == 0 and line.get("screenshot", 0) is None and line.get("screenshot_reason") == "capture_failed: not_png",
                f"bytes that are not a PNG are not saved, got {line.get('screenshot_reason')!r}")

        fixture = root / "fixture"
        fixture.mkdir()
        with contextlib.redirect_stdout(io.StringIO()):
            run_observe(fixture, 1, xml_text=still, clock=_Clock())
        line = _lines(fixture / "author-steps.jsonl")[0]
        _expect(line.get("screenshot", 0) is None and line.get("screenshot_reason") == "no_device",
                f"an observe with no device records no picture and says why, got {line.get('screenshot_reason')!r}")


class _FlakyDevice(_FakeSession):
    """A fake whose session can drop (it stops answering reads) and whose device can die (no read, no new
    session). It counts gestures and session-open attempts."""

    def __init__(self, source: str, *, dead: bool = False, on_gesture: str | None = None) -> None:
        super().__init__(source)
        self.dead, self.on_gesture = dead, on_gesture
        self.stale: set[str] = set()
        self.gestures = 0
        self.opens = 0

    def answers(self, session_id: str) -> bool:
        return not self.dead and session_id in self.alive

    def boot(self, caps: dict, script: str) -> str:
        self.opens += 1
        if self.dead:
            raise RuntimeError("boot failed")
        return super().boot(caps, script)

    def fetch_source(self, session_id: str) -> str:
        if self.dead or session_id in self.stale:
            raise ConnectionError(f"session {session_id} is not answering")
        return super().fetch_source(session_id)

    def screenshot(self, session_id: str) -> bytes:
        if self.dead or session_id in self.stale:
            raise ConnectionError(f"session {session_id} is not answering")
        return super().screenshot(session_id)

    def perform(self, kind: str, bounds: dict, text=None, locator=None) -> None:
        self.gestures += 1
        if self.on_gesture == "die_before":
            self.dead = True
            raise ConnectionError("the device went away")
        if self.on_gesture == "die_after":
            self.dead = True
        if self.on_gesture == "drop_after":
            self.stale |= set(self.alive)


def _selftest_boot_wait() -> None:
    """R4 (L16): one session boot has a bounded wait, above the slowest boot on record (99.3 s of 307)."""
    from unittest import mock

    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "subjects" / "runs" / "run-boot"
        run.mkdir(parents=True)
        with mock.patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("python", 1)) as ran:
            try:
                AppiumTransport(run).boot({}, "pass")
                raised = None
            except DEVICE_ERRORS as exc:
                raised = exc
        _expect(isinstance(raised, subprocess.TimeoutExpired), f"a boot that hangs is a device error, got {raised!r}")
        _expect(ran.call_args.kwargs.get("timeout") == BOOT_WAIT_S and 100 <= BOOT_WAIT_S <= 120,
                f"R4: a boot waits 100 to 120 s, got {ran.call_args.kwargs.get('timeout')}")


def _selftest_device_lost() -> None:
    """AS51 (AC-AS5.1): an observe that cannot reach the device opens one new session and repeats; an act
    is never repeated; a device that still does not answer ends the run device_lost with exit 3."""
    import contextlib
    import io

    lost = "no_progress: device_lost"

    def fresh(root: Path, name: str, device, *, stale_session: bool = False) -> Path:
        run = root / name
        run.mkdir()
        _write_intake(run)
        if stale_session:
            device.alive.add("old")
            device.stale.add("old")
            (run / "author-session.json").write_text(
                json.dumps({"session_id": "old", "appium_url": "http://127.0.0.1:4723"}) + "\n", encoding="utf-8")
        return run

    def meta_of(run: Path) -> dict:
        path = run / "author-meta.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    def quiet(fn, *args, **kwargs) -> int:
        with contextlib.redirect_stdout(io.StringIO()):
            return fn(*args, **kwargs)

    def create_id(run: Path) -> str:
        quiet(run_observe, run, 1, xml_text=STUDIO_FIXTURE_XML, clock=_Clock())
        return next(row["candidate_id"] for row in _lines(run / "author-steps.jsonl")[-1]["candidates"]
                    if row["node_id"] == "floatingCreateButton")

    def act(run: Path, device) -> int:
        return quiet(run_act, run, 1, candidate_id=create_id(run), authored_rung="id", gesture="tap",
                     clock=_Clock(), transport=device)

    def bare(run: Path) -> bool:
        lines = _lines(run / "author-steps.jsonl")
        return (not (run / PAUSE_STATE).exists()
                and not any(key in line for line in lines for key in ("lock", "trial_result", "probe_result")))

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        device = _FlakyDevice(STUDIO_FIXTURE_XML)
        run = fresh(root, "dropped", device, stale_session=True)
        code = quiet(run_observe, run, 1, clock=_Clock(), transport=device)
        lines = _lines(run / "author-steps.jsonl")
        session = json.loads((run / "author-session.json").read_text(encoding="utf-8"))
        _expect(code == 0 and len(lines) == 1 and device.opens == 1 and session["session_id"] != "old"
                and lines[0].get("session_reopened") is True and "old" in device.quits and not meta_of(run),
                f"AC-AS5.1(a): a dropped session reopens once and the observe repeats, code={code} "
                f"lines={len(lines)} opens={device.opens} session={session!r}")

        device = _ShotDevice([STUDIO_FIXTURE_XML, ConnectionError("dropped"), STUDIO_FIXTURE_XML], [_fake_png()])
        run = fresh(root, "dropped-mid-observe", device)
        code = quiet(run_observe, run, 1, clock=_Clock(), transport=device)
        lines = _lines(run / "author-steps.jsonl")
        _expect(code == 0 and len(lines) == 1 and len(device.boots) == 2
                and device.calls == ["source", "capture", "source", "source", "capture", "source"]
                and lines[0].get("screenshot") == "sources/observe-0001.png",
                f"AC-AS5.1(a): a session dropped inside an observe repeats the whole observe once, code={code} "
                f"calls={device.calls!r} boots={len(device.boots)}")

        device = _FlakyDevice(STUDIO_FIXTURE_XML, dead=True)
        run = fresh(root, "dead-observe", device)
        code = quiet(run_observe, run, 1, clock=_Clock(), transport=device)
        meta = meta_of(run)
        _expect(code == 3 and meta.get("status") == "attempted_and_failed" and meta.get("failure_reason") == lost
                and _lines(run / "author-steps.jsonl") == [] and bare(run) and device.opens == 2,
                f"AC-AS5.1(c)-(g): a dead device ends the run device_lost with exit 3 and no line, code={code} "
                f"meta={meta!r} opens={device.opens}")
        opens = device.opens
        again = quiet(run_observe, run, 1, clock=_Clock(), transport=device)
        _expect(again == 3 and device.opens == opens, f"a run ended device_lost refuses the next call, got {again}")

        device = _FlakyDevice(STUDIO_FIXTURE_XML, on_gesture="die_before")
        run = fresh(root, "dead-at-gesture", device)
        code = act(run, device)
        lines = _lines(run / "author-steps.jsonl")
        acts = [line for line in lines if line.get("phase") == "act"]
        _expect(code == 3 and meta_of(run).get("failure_reason") == lost and device.gestures == 1 and len(lines) == 2
                and len(acts) == 1 and acts[0].get("committed") is False and "settle_outcome" not in acts[0]
                and bare(run),
                f"AC-AS5.1(b),(e),(f): an act on a dead device is not repeated and leaves its one line with no "
                f"result, code={code} gestures={device.gestures} lines={len(lines)} acts={acts!r}")

        device = _FlakyDevice(STUDIO_FIXTURE_XML, on_gesture="die_after")
        run = fresh(root, "dead-after-gesture", device)
        code = act(run, device)
        acts = [line for line in _lines(run / "author-steps.jsonl") if line.get("phase") == "act"]
        _expect(code == 3 and meta_of(run).get("failure_reason") == lost and device.gestures == 1 and len(acts) == 1
                and acts[0].get("committed") is False and "settle_outcome" not in acts[0] and bare(run),
                f"AC-AS5.1(b): an act the helper could not confirm has no result, code={code} acts={acts!r}")

        device = _FlakyDevice(STUDIO_FIXTURE_XML, on_gesture="drop_after")
        run = fresh(root, "dropped-after-gesture", device)
        code = act(run, device)
        acts = [line for line in _lines(run / "author-steps.jsonl") if line.get("phase") == "act"]
        _expect(code == 0 and not meta_of(run) and device.gestures == 1 and device.opens == 2 and len(acts) == 1
                and acts[0].get("committed") is False and "settle_outcome" not in acts[0],
                f"AC-AS5.1(b): a session dropped after the gesture reopens once, and the act is neither repeated "
                f"nor given a result, code={code} gestures={device.gestures} opens={device.opens} acts={acts!r}")

        f = _review_fixtures()
        run = root / "dead-in-rebuild"
        f["pin"](run, f["go_steps"])
        (run / "author-session.json").write_text(json.dumps({"session_id": "s"}) + "\n", encoding="utf-8")
        quiet(run_observe, run, 1, xml_text=f["twins"], clock=_Clock())
        quiet(run_act, run, 1, candidate_id=f["cid"](run, "goA"), authored_rung="id", gesture="tap", clock=_Clock(),
              fetch=f["then"](f["twins"], f["elsewhere"]), min_polls=1, prose_ref=1, expect="stay", confidence=0.9,
              reason="the first Go")
        quiet(run_observe, run, 1, xml_text=f["elsewhere"], clock=_Clock())
        before = len(_lines(run / "author-steps.jsonl"))

        def unreachable(*_args, **_kwargs):
            raise ConnectionError("the rebuild's new session did not open")

        saved = globals()["_rebuild"]
        globals()["_rebuild"] = unreachable
        try:
            code = quiet(run_observe, run, 1, xml_text=f["elsewhere"], clock=_Clock(),
                         transport=_FlakyDevice(f["twins"], dead=True))
        finally:
            globals()["_rebuild"] = saved
        _expect(code == 3 and meta_of(run).get("failure_reason") == lost
                and len(_lines(run / "author-steps.jsonl")) == before and not (run / PAUSE_STATE).exists(),
                f"AC-AS5.1: a rebuild on a dead device ends the run device_lost with no line, code={code} "
                f"meta={meta_of(run)!r}")

        device = _FlakyDevice(STUDIO_FIXTURE_XML)
        run = fresh(root, "dropped-before-gesture", device, stale_session=True)
        code = act(run, device)
        acts = [line for line in _lines(run / "author-steps.jsonl") if line.get("phase") == "act"]
        _expect(code == 0 and device.gestures == 1 and device.opens == 1 and len(acts) == 1
                and acts[0].get("committed") is True and not meta_of(run),
                f"AC-AS5.1(a): a session dropped before the gesture reopens once and the act runs once, "
                f"code={code} gestures={device.gestures} opens={device.opens} acts={acts!r}")


def _decision_run(root: Path, name: str, *, step_index: int = 1) -> tuple[Path, dict]:
    """A run on the twins screen (two rows that show "Go") with its first observe, and the decision-form
    input that asks which one the test means."""
    f = _review_fixtures()
    run = root / name
    f["pin"](run, f["go_steps"])
    _write_intake(run)
    run_observe(run, step_index, xml_text=f["twins"], clock=_Clock())
    ask = {"observe_path": "sources/observe-0001.xml", "step_index": step_index, "decisions": [{
        "phrase": "Go", "prose_ref": 1, "step_index": step_index, "rows": [f["cid"](run, "goA"), f["cid"](run, "goB")],
        "pick": f["cid"](run, "goA"), "reasoning": "the first Go sits under the title", "confidence": 0.7}]}
    return run, ask


def _ask_file(run: Path, ask: dict, name: str = "ask-input.json") -> Path:
    path = run / name
    path.write_text(json.dumps(ask) + "\n", encoding="utf-8")
    return path


def _selftest_decision_ask() -> None:
    """AS53: ask-open and ask-status --input take the decision form (AC-AS6.2 to AC-AS6.5, AC-AS6.9,
    AC-AS6.10, AC-AS6.14, AC-AS10.1, AC-AS5.2)."""
    import contextlib
    import io

    from author_forms import form_paths, write_answer
    from author_walk import CAUSES

    f = _review_fixtures()
    twins, elsewhere, then, cid = f["twins"], f["elsewhere"], f["then"], f["cid"]

    def phases(run: Path) -> list:
        return [row.get("phase") for row in _lines(run / "author-steps.jsonl")]

    def refused_both(label: str, run: Path, ask: dict, cause: str, nxt: str) -> None:
        before = phases(run)
        forms = _FakeForms()
        rc, out = _out_of(ask_status_input, run, json.dumps(ask))
        _expect(rc == 2 and out.get("reason") == cause and out.get("next") == nxt,
                f"AC-AS6.14: {label}: ask-status --input refuses {cause} with exit 2 before unasked, rc={rc} out={out!r}")
        rc, out = _out_of(ask_open, run, ask["step_index"], _ask_file(run, ask), start=forms)
        _expect(rc == 2 and out.get("reason") == cause and out.get("next") == nxt and forms.started == []
                and phases(run) == before and not (run / PAUSE_STATE).exists(),
                f"AC-AS6.14: {label}: ask-open refuses {cause}, serves no form and does not pause, rc={rc} out={out!r}")

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)

        # AC-AS10.1(i), (o): an ask at step_index 0 passes both, and its record keeps observe_path and step_index.
        run, ask = _decision_run(root, "index-zero", step_index=0)
        rc, out = _out_of(ask_status_input, run, json.dumps(ask))
        _expect(rc == 0 and out.get("status") == "unasked", f"a decision-form ask at step_index 0 is unasked, rc={rc} out={out!r}")
        forms = _FakeForms()
        rc, out = _out_of(ask_open, run, 0, _ask_file(run, ask), start=forms, arm="C", tool_use_id="toolu_02",
                          tool_name="mcp__ldatm__ask")
        record = _lines(run / "author-steps.jsonl")[-2]
        _expect(rc == 0 and out.get("status") == "pending" and forms.started == [("ask", "ask-0001")]
                and record.get("phase") == "ask" and record.get("form") == "decision"
                and record.get("observe_path") == "sources/observe-0001.xml" and record.get("step_index") == 0
                and record.get("input_sha256") == _input_sha256(ask) and record.get("late") is False
                and phases(run)[-1] == "pause" and (run / PAUSE_STATE).is_file(),
                f"a decision-form ask at step_index 0 opens and pauses, rc={rc} out={out!r} record={record!r}")
        decision = record["decisions"][0]
        _expect(decision.get("cause") == "agent_choice" and decision.get("trigger") == "T4"
                and decision.get("cited_observe_path") == "sources/observe-0001.xml" and decision.get("word") == "Go"
                and all(decision.get(key) == ask["decisions"][0][key] for key in ask["decisions"][0]),
                f"AC-AS6.9: code writes the cause and trigger beside the agent's fields, got {decision!r}")
        request = json.loads(form_paths(run, "ask", "ask-0001")["request"].read_text(encoding="utf-8"))
        shown = request["decisions"][0]
        _expect(request.get("form") == "decision" and request.get("moved_on") is False and request.get("steps_total") == 1
                and [item["candidate_id"] for item in shown["candidates"]] == ask["decisions"][0]["rows"]
                and ["pick", ask["decisions"][0]["rows"][0]] in shown["offered"] and ["typed", None] in shown["offered"]
                and shown.get("role") == "own" and shown.get("prose_text") == 'Tap "Go".'
                and request["screens"]["sources/observe-0001.xml"] == {"screenshot": None, "screenshot_reason": "no_device"},
                f"the form's request holds what the form renders, got {request!r}")
        _expect(all(row[2] == _cause_trigger(row[0]) for row in CAUSES),
                "AC-AS6.9: each cause of Table R4 gives its trigger")

        # AC-AS10.1(n): the input has no late field; code writes it.
        run, ask = _decision_run(root, "late-field")
        rc, out = _out_of(ask_status_input, run, json.dumps(dict(ask, late=True)))
        _expect(rc == 2 and out.get("reason") == "ask_shape" and out.get("field") == "late",
                f"AC-AS10.1: an input that carries late refuses ask_shape, rc={rc} out={out!r}")
        rc, out = _out_of(ask_status_input, run, json.dumps(dict(ask, decisions=[dict(ask["decisions"][0], pick="zz")])))
        _expect(rc == 2 and out.get("reason") == "ask_shape" and out.get("decision") == 0 and out.get("field") == "pick",
                f"AC-AS6.2: ask_shape names the decision and the field, rc={rc} out={out!r}")

        # AC-AS6.14, Table R2 row 1: no observe follows the latest act.
        run, ask = _decision_run(root, "stale")
        run_act(run, 1, candidate_id=cid(run, "goA"), authored_rung="id", gesture="tap", clock=_Clock(),
                fetch=then(twins, twins), min_polls=1, prose_ref=1, expect="stay", confidence=0.9, reason="the first Go")
        refused_both("no observe after the act", run, ask, "stale_observe", "observe")

        # Row 2: a trial is not judged yet (its observe shows an alert the test does not name).
        run_observe(run, 1, xml_text=_alert_xml("Rate this app?", ("Not now", "Rate")), clock=_Clock())
        waiting = dict(ask, observe_path="sources/observe-0003.xml")
        refused_both("a trial not judged yet", run, waiting, "judge_first", "observe")
        signed = {"step_index": 1, "trigger": "T2", "prose_step": "1", "proposal": "Dismiss the rating prompt with Not now.",
                  "reason": "An alert the test does not name is on the screen.", "rows": ["Not now"],
                  "observe_path": "sources/observe-0003.xml"}
        forms = _FakeForms()
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, signed, "signed.json"), start=forms)
        _expect(rc == 0 and forms.started == [("ask", "ask-0001")],
                f"AC-AS6.14: a signed-form ask while judge_pending is set is accepted, rc={rc} out={out!r}")

        # Row 3: a detour is open and the device is not lost.
        run, ask = _decision_run(root, "detour")
        run_act(run, 1, candidate_id=cid(run, "goA"), authored_rung="id", gesture="tap", clock=_Clock(),
                fetch=then(twins, elsewhere), min_polls=1, prose_ref=1, expect="stay", confidence=0.9, reason="the first Go")
        run_observe(run, 1, xml_text=elsewhere, clock=_Clock())
        away = dict(ask, observe_path="sources/observe-0003.xml")
        refused_both("a detour open", run, away, "return_first", "return_or_observe")

        # AC-AS6.13(a), AC-AS6.4: the device's decision lifts return_first and is never late.
        lost = dict(_observed(run, 1, elsewhere, "observe-0004.xml"), ask_due_set="device", return_check="failed",
                    rebuild="blocked")
        _append_jsonl(run / "author-steps.jsonl", lost)
        device = {"observe_path": "sources/observe-0004.xml", "step_index": 1, "decisions": [{
            "phrase": "Go", "prose_ref": 1, "step_index": 1, "rows": [], "pick": None, "confidence": None,
            "reasoning": "the return tap did not bring the first screen back"}]}
        live = _FakeSession(twins)
        live.alive.add("s")
        (run / "author-session.json").write_text(json.dumps({"session_id": "s", "appium_url": "http://127.0.0.1:4723"}) + "\n",
                                                 encoding="utf-8")
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, device), start=_FakeForms(), transport=live)
        record = next(row for row in reversed(_lines(run / "author-steps.jsonl")) if row.get("phase") == "ask")
        _expect(rc == 0 and record.get("late") is False and record["decisions"][0].get("cause") == "device_off_path"
                and record["decisions"][0].get("trigger") == "T5"
                and record["decisions"][0].get("cited_observe_path") == "sources/observe-0001.xml",
                f"AC-AS6.4: a device ask is never late, and it cites the detour's start, rc={rc} record={record!r}")
        request = json.loads(form_paths(run, "ask", record["ask_id"])["request"].read_text(encoding="utf-8"))
        _expect(_rebuild_can_run(run, _lines(run / "author-steps.jsonl")) and request.get("rebuild_can_run") is False,
                "AC-AS6.11(d), AC-AS7.4(c): a device ask promises no rebuild even where one could run: after back "
                "the run does not rebuild")

        # AC-AS6.4: the screen changed before the form opened.
        for name, source, late in (("still", twins, False), ("moved", elsewhere, True)):
            run, ask = _decision_run(root, name)
            live = _FakeSession(source)
            live.alive.add("s")
            (run / "author-session.json").write_text(json.dumps({"session_id": "s", "appium_url": "http://127.0.0.1:4723"}) + "\n",
                                                     encoding="utf-8")
            rc, out = _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms(), transport=live)
            record = next(row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "ask")
            request = json.loads(form_paths(run, "ask", "ask-0001")["request"].read_text(encoding="utf-8"))
            _expect(rc == 0 and record.get("late") is late and request.get("moved_on") is late and "s" in live.quits,
                    f"AC-AS6.4: a {name} screen at open gives late {late}, rc={rc} late={record.get('late')!r}")

        # AC-AS6.5(c): a decision for a word an uncertain_step record names is late; on the latest, unchanged
        # observe the form has no moved-on line.
        run, ask = _decision_run(root, "uncertain")
        _append_jsonl(run / "author-steps.jsonl", {
            "phase": "refusal", "cause": "uncertain_step", "next": "ask", "step_index": 0,
            "started_at": "2026-12-03T12:00:05+00:00",
            "failing": [{"prose_ref": "E", "word": "Welcome", "observe_path": "sources/observe-0001.xml"}]})
        named = {"observe_path": "sources/observe-0001.xml", "step_index": 1, "decisions": [{
            "phrase": "Welcome", "prose_ref": "E", "step_index": 1, "rows": [], "pick": None, "confidence": None,
            "reasoning": "no item shows Welcome; the title reads Fixture"}]}
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, named), start=_FakeForms())
        record = next(row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "ask")
        request = json.loads(form_paths(run, "ask", "ask-0001")["request"].read_text(encoding="utf-8"))
        _expect(rc == 0 and record.get("late") is True and record["decisions"][0].get("cause") == "no_candidate"
                and record["decisions"][0].get("trigger") == "T1" and request.get("moved_on") is False
                and ["go_on", None] in request["decisions"][0]["offered"],
                f"AC-AS6.5(c): a word an uncertain_step record names is asked late, rc={rc} record={record!r}")

        # F40, AC-AS6.10: which lines after the answer end its reuse. Only a resume, then an observe, do not.
        held = [{"phase": "ask", "ask_id": "ask-0001", "input_sha256": "d"}, {"phase": "ask_answer", "ask_id": "ask-0001"}]
        line = {name: {"phase": name} for name in ("observe", "act", "refusal", "resume")}
        for label, after, want in (
            ("the answer alone", (), "ask-0001"),
            ("a resume", ("resume",), "ask-0001"),
            ("a resume, then an observe", ("resume", "observe"), "ask-0001"),
            ("an observe with no resume before it", ("observe",), None),
            ("a refusal", ("refusal",), None),
            ("a resume, then a refusal", ("resume", "refusal"), None),
            ("a resume, an observe, then a refusal", ("resume", "observe", "refusal"), None),
            ("a resume, then an act", ("resume", "act"), None),
        ):
            _expect(_same_input_ask([*held, *(line[name] for name in after)], "d") == want,
                    f"AC-AS6.10: after {label}, the same input finds {want}")
        _expect(_same_input_ask(held[:1], "d") == "ask-0001" and _same_input_ask(held, "other") is None,
                "AC-AS6.10: an open ask is found by its input, and another input finds none")

        # AC-AS6.10: the same input again.
        run, ask = _decision_run(root, "again")
        raw = json.dumps(ask)
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms())
        paths = form_paths(run, "ask", "ask-0001")
        write_answer(paths, paths["token"].read_text(encoding="utf-8").strip(),
                     {"kind": "direct", "form": "decision", "ask_id": "ask-0001", "turn": 1,
                      "answers": [{"position": 0, "answer": "note"}]})
        rc, out = _out_of(ask_status_input, run, raw)
        _expect(rc == 0 and out.get("status") == "answered" and out.get("ask_id") == "ask-0001",
                f"a bound answer for this exact input is answered, rc={rc} out={out!r}")
        _append_jsonl(run / "author-steps.jsonl", {"phase": "resume", "result": "matched", "resumed_at": "2026-12-03T12:01:00+00:00"})
        (run / PAUSE_STATE).unlink(missing_ok=True)
        run_observe(run, 1, xml_text=twins, clock=_Clock())
        rc, out = _out_of(ask_status_input, run, raw)
        _expect(rc == 0 and out.get("status") == "answered" and out.get("ask_id") == "ask-0001",
                f"AC-AS6.10(c): after a resume record and an observe line only, the earlier answer is returned, "
                f"rc={rc} out={out!r}")
        run_act(run, 1, candidate_id=cid(run, "goB"), authored_rung="id", gesture="tap", clock=_Clock(),
                fetch=then(twins, twins), min_polls=1, prose_ref=1, expect="stay", confidence=0.9, reason="the second Go")
        run_observe(run, 1, xml_text=twins, clock=_Clock())
        again = dict(ask, observe_path="sources/observe-0001.xml")
        rc, out = _out_of(ask_status_input, run, json.dumps(again))
        _expect(rc == 0 and out.get("status") == "unasked",
                f"AC-AS6.10(a), (b): a byte-identical ask after a later act line is unasked, rc={rc} out={out!r}")
        forms = _FakeForms()
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, again), start=forms)
        _expect(rc == 0 and out.get("ask_id") == "ask-0002" and forms.started == [("ask", "ask-0002")]
                and (run / PAUSE_STATE).is_file(),
                f"AC-AS6.10(a): it opens a new ask with a new id, and the run pauses, rc={rc} out={out!r}")

        # AC-AS5.2: an ask on a dead device.
        run, ask = _decision_run(root, "dead")
        before = phases(run)
        forms = _FakeForms()
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms, transport=_FlakyDevice(twins, dead=True))
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == 3 and meta.get("failure_reason") == "no_progress: device_lost" and forms.started == []
                and phases(run) == before and not (run / PAUSE_STATE).exists(),
                f"AC-AS5.2: an ask on a dead device serves no form, appends no record and ends device_lost, "
                f"rc={rc} out={out!r} meta={meta!r}")


def _bind_decision(run: Path, ask_id: str, answers: list[dict]) -> None:
    """Stand in for the person's answers once they are bound: the stored submit of one press per decision.
    A test of an answer's effect uses it for any offered answer; how a reading reaches the same answers
    is `_selftest_read_answer`'s to prove."""
    _submit(run, ask_id, {"kind": "direct", "form": "decision", "answers": answers})


def _unpause(run: Path) -> None:
    """Stand in for `resume` in a test with no device: the pause ends, so device commands run again (AC-FA5.1)."""
    (run / PAUSE_STATE).unlink()


def _submit(run: Path, ask_id: str, stored: dict, turn: int = 1) -> None:
    """Stand in for the form: store the one accepted submit of a turn's form, as its server would."""
    from author_forms import form_paths, write_answer

    paths = form_paths(run, "ask", ask_id, turn)
    refused = write_answer(paths, paths["token"].read_text(encoding="utf-8").strip(), dict(stored, ask_id=ask_id, turn=turn))
    _expect(refused is None, f"the fixture's submit is stored, got {refused!r}")


def _later_form(run: Path, ask_id: str, turn: int, **fields) -> dict:
    """Write a later form of an exchange by hand: the first form's request with the fields of its kind."""
    from author_forms import form_paths, form_token

    first = json.loads(form_paths(run, "ask", ask_id)["request"].read_text(encoding="utf-8"))
    paths = form_paths(run, "ask", ask_id, turn)
    request = dict(first, turn=turn, **fields)
    paths["request"].write_text(json.dumps(request) + "\n", encoding="utf-8")
    form_token(paths["token"])
    return request


def _selftest_to_read() -> None:
    """FA33 (AC-FA2.3(a), AC-FA3.4(a), (b), AC-FA5.2, AC-FA8.1): the request's items and direct answers, and the
    statuses of an exchange: pending, to_read, answered."""
    import contextlib
    import io

    from author_forms import ACCEPT_PICK, form_paths

    f = _review_fixtures()

    def lines(run: Path, phase: str) -> list[dict]:
        return [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == phase]

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        run, ask = _decision_run(root, "text")
        go_a, go_b = ask["decisions"][0]["rows"]
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms())
        request = json.loads(form_paths(run, "ask", "ask-0001")["request"].read_text(encoding="utf-8"))
        items = (request.get("items") or {}).get("sources/observe-0001.xml") or []
        shown = request["decisions"][0]
        _expect([(item["number"], item["candidate_id"], item["text"], item["kind"], item["is_candidate"]) for item in items]
                == [(1, go_a, "Go", "button", True), (2, go_b, "Go", "button", True)],
                f"AC-FA2.4: the request holds the cited screen's listed items, one numbering per screen, got {items!r}")
        _expect(shown.get("direct") == [["pick", go_a, ACCEPT_PICK], ["go_on", None, "Go on: this word needs no answer"],
                                        ["stop", None, "None of these: stop the run"]]
                and shown.get("row_flags", {}).get(go_b) == {"avoided": False, "tappable": True, "failed": False},
                f"AC-FA2.3: the request holds each decision's direct answers and its rows' flags, got {shown.get('direct')!r}")

        rc, out = _out_of(ask_status, run, "ask-0001")
        _expect(rc == 0 and out.get("status") == "pending", f"AC-FA5.2: with no submit the status is pending, out={out!r}")
        words = "  the second Go,\n not the <b>first</b>  "
        _submit(run, "ask-0001", {"kind": "text", "text": words})
        rc, out = _out_of(ask_status, run, "ask-0001")
        _expect(rc == 0 and out.get("status") == "to_read",
                f"FA33 red first: after a text submit ask-status prints to_read, not answered, rc={rc} out={out!r}")
        _expect(out.get("text") == words and out.get("exchange") == [{"turn": 1, "text": words}] and out.get("turn") == 1
                and out.get("items") == request["items"] and out.get("tries_left") == 2 and out.get("form") == "decision"
                and lines(run, "ask_answer") == [],
                f"AC-FA8.1: to_read carries the exchange, the answer text verbatim and the items, and binds nothing, out={out!r}")
        told = (out.get("offered") or [{}])[0]
        _expect(len(out.get("offered") or []) == 1 and told.get("decision") == 0 and told.get("pick") == "any_item"
                and told.get("rows") == [go_a, go_b] and set(told.get("answers") or []) == {"go_on", "pick", "note", "stop"}
                and "typed" not in json.dumps(out.get("offered")),
                f"FA82 red first: to_read tells the agent which answers each decision is offered, out={out.get('offered')!r}")
        rc, again = _out_of(ask_status_input, run, json.dumps(ask))
        texts = lines(run, "ask_text")
        _expect(rc == 0 and again == out and len(texts) == 1 and texts[0].get("text") == words and texts[0].get("turn") == 1
                and isinstance(texts[0].get("answered_at"), str) and isinstance(texts[0].get("token_sha256"), str),
                f"AC-FA7.1: --input gives the same status, and the text is recorded once on an ask_text line, got {texts!r}")
        device = _FakeSession(f["twins"])
        rc, held = _out_of(resume, run, transport=device, clock=_Clock())
        _expect(rc == PAUSED_EXIT and held.get("status") == "paused" and held.get("reason") == "answer_unread"
                and device.boots == [] and (run / PAUSE_STATE).is_file(),
                f"AC-FA5.3: resume does not go on while an answer text is unread, and opens no session, rc={rc} out={held!r}")

        # AC-FA3.4(a): "Yes, do this" binds the answers stored in the confirm form's request.
        exchange = [{"turn": 1, "text": words, "by": "agent", "asked": False, "line": "You mean the second Go."}]
        _later_form(run, "ask-0001", 2, kind="confirm", exchange=exchange, summary="You mean the second Go.", sure=True,
                    answers=[{"position": 0, "answer": "pick", "row": go_b}], named=[False], kept=[],
                    checks={"shape": True, "quote": True, "offered": True, "row": True})
        rc, out = _out_of(ask_status, run, "ask-0001")
        _expect(rc == 0 and out.get("status") == "pending" and lines(run, "ask_answer") == [],
                f"AC-FA5.2: the latest form of the exchange has no submit, so the status is pending, out={out!r}")
        _submit(run, "ask-0001", {"kind": "confirm"}, turn=2)
        rc, out = _out_of(ask_status, run, "ask-0001")
        record = (lines(run, "ask_answer") or [{}])[-1]
        lock = _walk_state(run, _lines(run / "author-steps.jsonl"))["locks"].get((1, "Go"))
        _expect(rc == 0 and out.get("status") == "answered" and out.get("bound_by") == "confirm"
                and out.get("answers") == [{"position": 0, "phrase": "Go", "prose_ref": 1, "answer": "pick", "row": go_b}]
                and record.get("confirmed") is True and record.get("bound_by") == "confirm"
                and record.get("exchange") == exchange and lock is not None and lock[0] == "person"
                and len(lines(run, "ask_answer")) == 1,
                f"AC-FA3.4(a): a confirm binds the stored answers with confirmed: true, out={out!r} record={record!r}")

        # AC-FA3.4(b): an answer text on a confirm form drops the stored reading.
        run, ask = _decision_run(root, "dropped")
        go_a, go_b = ask["decisions"][0]["rows"]
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms())
        _submit(run, "ask-0001", {"kind": "text", "text": "the lower one"})
        _out_of(ask_status, run, "ask-0001")
        first = [{"turn": 1, "text": "the lower one", "by": "agent", "asked": False, "line": "You mean the second Go."}]
        _later_form(run, "ask-0001", 2, kind="confirm", exchange=first, summary="You mean the second Go.", sure=False,
                    answers=[{"position": 0, "answer": "pick", "row": go_b}], named=[False], kept=[],
                    checks={"shape": True, "quote": True, "offered": True, "row": True})
        _submit(run, "ask-0001", {"kind": "text", "text": "no, the first"}, turn=2)
        rc, out = _out_of(ask_status, run, "ask-0001")
        _expect(rc == 0 and out.get("status") == "to_read" and out.get("turn") == 2 and out.get("text") == "no, the first"
                and out.get("exchange") == first + [{"turn": 2, "text": "no, the first"}] and lines(run, "ask_answer") == []
                and [row.get("turn") for row in lines(run, "ask_text")] == [1, 2],
                f"AC-FA3.4(b): a text on a confirm form is a new answer text, and the stored reading binds nothing, out={out!r}")

        # AC-FA2.3(a): a direct answer binds as signed, with no reading and no confirm.
        run, ask = _decision_run(root, "direct")
        go_a, go_b = ask["decisions"][0]["rows"]
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms())
        _submit(run, "ask-0001", {"kind": "direct", "form": "decision", "answers": [{"position": 0, "answer": "pick", "row": go_a}]})
        rc, out = _out_of(ask_status, run, "ask-0001")
        record = (lines(run, "ask_answer") or [{}])[-1]
        lock = _walk_state(run, _lines(run / "author-steps.jsonl"))["locks"].get((1, "Go"))
        _expect(rc == 0 and out.get("status") == "answered" and out.get("form") == "decision" and out.get("step_index") == 1
                and out.get("answers") == [{"position": 0, "phrase": "Go", "prose_ref": 1, "answer": "pick", "row": go_a}]
                and out.get("bound_by") == "direct" and record.get("bound_by") == "direct"
                and record.get("answers") == [{"position": 0, "answer": "pick", "row": list(lock[1]) if lock else None}]
                and isinstance(record.get("answered_at"), str) and isinstance(record.get("token_sha256"), str)
                and "confirmed" not in record and "exchange" not in record and lines(run, "ask_text") == []
                and lines(run, "reading") == [] and lock is not None and lock[0] == "person",
                f"AC-FA2.3(a): a direct submit gives today's ask_answer fields plus bound_by direct, out={out!r} record={record!r}")

        # AC-FA9.2, S5: the signed form's request holds its screen and items, and reports the same statuses.
        run = root / "signed"
        run.mkdir()
        _sealable(run, _aa60_records(run), [dict(_AA60_STEP)], prose=_SEED8_PROSE)
        rc, out = _out_of(ask_open, run, 1, _proposal(run, "proposal.json"), start=_FakeForms())
        request = json.loads(form_paths(run, "ask", "ask-0001")["request"].read_text(encoding="utf-8"))
        items = (request.get("items") or {}).get("sources/observe-0002.xml") or []
        _expect(rc == 0 and set(request.get("screens") or {}) == {"sources/observe-0002.xml"}
                and [item["text"] for item in items] == ["LDATm Localhost Test Site"],
                f"AC-FA9.2: the signed request holds its cited screen and the listed items, rc={rc} request={request!r}")
        _submit(run, "ask-0001", {"kind": "text", "text": "use the site title"})
        rc, out = _out_of(ask_status, run, "ask-0001")
        _expect(rc == 0 and out.get("status") == "to_read" and out.get("form") == "signed" and out.get("items") == request["items"]
                and out.get("exchange") == [{"turn": 1, "text": "use the site title"}] and lines(run, "ask_answer") == [],
                f"AC-FA9.2: a text on the signed form is to_read, rc={rc} out={out!r}")
        _expect(out.get("offered") == [{"decision": 0, "answers": ["accept", "pick", "stop"], "pick": "any_item", "rows": []}],
                f"FA82: on the signed form to_read tells accept, a pick of a listed row, and stop, out={out.get('offered')!r}")


def _reading(ask_id: str = "ask-0001", **over) -> str:
    """A reading written by hand, as the agent would send it on stdin (AC-FA8.2). No selftest calls a model."""
    base = {"ask_id": ask_id, "summary": "You mean the second Go.", "sure": True, "question": "", "answers": [],
            "kept": [], "proposals": []}
    base.update(over)
    return json.dumps(base)


def _picks(row, quote: str, decision: int = 0) -> list[dict]:
    return [{"decision": decision, "answer": "pick", "row": row, "quote": quote}]


def _selftest_read_answer() -> None:
    """FA34 (AC-FA1.4, AC-FA3.3, AC-FA3.5, AC-FA4.4, AC-FA5.5, AC-FA9.2; DR-FA1): read-answer, each outcome
    with a fake form starter."""
    import contextlib
    import io

    from author_forms import CODE_LINES, form_paths

    def lines(run: Path, phase: str) -> list[dict]:
        return [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == phase]

    def opened(root: Path, name: str) -> tuple[Path, dict, _FakeForms]:
        run, ask = _decision_run(root, name)
        forms = _FakeForms()
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms)
        return run, ask, forms

    def request_of(run: Path, turn: int) -> dict:
        return json.loads(form_paths(run, "ask", "ask-0001", turn)["request"].read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)

        # AC-FA1.4, red first: a reading whose quote is not the person's binds nothing and is recorded.
        run, ask, forms = opened(root, "refused")
        go_a, go_b = ask["decisions"][0]["rows"]
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "the second Go")), start=forms)
        _expect(rc == 2 and out.get("reason") == "not_to_read" and out.get("status") == "pending" and lines(run, "reading") == [],
                f"read-answer is refused not_to_read while nothing is to be read, rc={rc} out={out!r}")
        _submit(run, "ask-0001", {"kind": "text", "text": "the second Go"})
        before = _lines(run / "author-steps.jsonl")
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "the third Go")), start=forms)
        record = (lines(run, "reading") or [{}])[-1]
        _expect(rc == 2 and out.get("result") == "refused" and out.get("reason") == "reading_quote" and out.get("tries_left") == 1
                and out.get("next") == "read_again" and record.get("reason") == "reading_quote" and record.get("outcome") == "refused"
                and record.get("try") == 1 and record.get("turn") == 1 and record["checks"] == {"shape": True, "quote": False,
                                                                                             "offered": None, "row": None}
                and record["reading"]["answers"] == _picks(go_b, "the third Go") and lines(run, "ask_answer") == []
                and forms.started == [("ask", "ask-0001")] and len(lines(run, "reading")) == 1
                and len(_lines(run / "author-steps.jsonl")) == len(before) + 2,
                f"FA34 red first: a reading that fails the quote check binds nothing and appends a reading record with "
                f"the reason, rc={rc} out={out!r} record={record!r}")
        rc, state = _out_of(ask_status, run, "ask-0001")
        _expect(state.get("status") == "to_read" and state.get("tries_left") == 1 and state.get("refused") == ["reading_quote"],
                f"AC-FA1.4: the answer text is kept and the agent may send one more reading, got {state!r}")

        # DR-FA1: a second refused reading for one text opens the ask-back whose line code writes; a third call is refused.
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "the second Go", decision=5)), start=forms)
        asked = request_of(run, 2) if form_paths(run, "ask", "ask-0001", 2)["request"].is_file() else {}
        _expect(rc == 2 and out.get("reason") == "reading_shape" and out.get("tries_left") == 0 and out.get("next") == "paused"
                and out.get("status") == "pending" and out.get("turn") == 2 and forms.started[-1] == ("ask", "ask-0001", 2)
                and asked.get("kind") == "ask_back" and asked.get("asked_by") == "code" and asked.get("code_reason") == "reading_shape"
                and asked.get("exchange") == [{"turn": 1, "text": "the second Go", "by": "code", "asked": True,
                                               "line": CODE_LINES["reading_shape"]}]
                and [row.get("try") for row in lines(run, "reading")] == [1, 2] and lines(run, "ask_answer") == [],
                f"AC-FA1.4: the second refused reading opens a code-written ask-back that names the failed check, "
                f"rc={rc} out={out!r} asked={asked!r}")
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "the second Go")), start=forms)
        _expect(rc == 2 and out.get("reason") == "not_to_read" and len(lines(run, "reading")) == 2,
                f"DR-FA1: a third reading for one answer text is refused, rc={rc} out={out!r}")
        token2 = form_paths(run, "ask", "ask-0001", 2)["token"].read_text(encoding="utf-8")
        _expect(token2 != form_paths(run, "ask", "ask-0001")["token"].read_text(encoding="utf-8")
                and (run / PAUSE_STATE).is_file(),
                "AC-FA5.5: the next form has its own one-time token, and the run stays paused")

        # AC-FA4.4: four rounds on one ask. Round 2: the agent asks back, with proposals (AC-FA4.1).
        _submit(run, "ask-0001", {"kind": "text", "text": "hm, the one below"}, turn=2)
        proposals = [{"decision": 0, "row": go_b, "confidence": "low", "reason": "it sits below"},
                     {"decision": 0, "row": go_b, "confidence": "high", "reason": "again"},
                     {"decision": 0, "row": "zz", "confidence": "high", "reason": "not on the screen"}]
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(summary="You mean a Go, I am not sure which.",
                          question="Which Go do you mean?", proposals=proposals), start=forms)
        asked, record = request_of(run, 3), lines(run, "reading")[-1]
        _expect(rc == 0 and out.get("outcome") == "ask_back" and out.get("status") == "pending" and out.get("turn") == 3
                and forms.started[-1] == ("ask", "ask-0001", 3) and asked.get("kind") == "ask_back" and asked.get("asked_by") == "agent"
                and asked.get("question") == "Which Go do you mean?"
                and asked.get("proposals") == [{"decision": 0, "row": go_b, "confidence": "low", "reason": "it sits below"}]
                and [item.get("dropped") for item in record.get("proposals_dropped") or []] == ["repeat", "row_unknown"]
                and record.get("outcome") == "ask_back" and record.get("form", {}).get("turn") == 3
                and asked["exchange"][-1] == {"turn": 2, "text": "hm, the one below", "by": "agent", "asked": True,
                                              "line": "Which Go do you mean?"} and lines(run, "ask_answer") == [],
                f"AC-FA4.2: an ask_back outcome starts the next form with the kept proposals and binds nothing, "
                f"rc={rc} out={out!r} record={record!r}")
        # Round 3: a pick the agent is not sure of needs a confirm.
        _submit(run, "ask-0001", {"kind": "text", "text": "item 2 I think"}, turn=3)
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(sure=False, answers=_picks(go_b, "item 2")), start=forms)
        shown = request_of(run, 4)
        _expect(rc == 0 and out.get("outcome") == "confirm" and out.get("turn") == 4 and shown.get("kind") == "confirm"
                and shown.get("answers") == [{"position": 0, "answer": "pick", "row": go_b}] and shown.get("named") == [True]
                and shown.get("sure") is False and lines(run, "ask_answer") == [],
                f"AC-FA3.1: sure false adds a confirm to a pick the person named, rc={rc} out={out!r} shown={shown!r}")
        # Round 4 (FA78): the person answers the confirm form in words that do not agree. That form showed item 2
        # as its pick, so item 2 is a refused row, and the same pick waits for a confirm again, though the latest
        # text names the item.
        _submit(run, "ask-0001", {"kind": "text", "text": "hm, not number 2"}, turn=4)
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "number 2")), start=forms)
        again = request_of(run, 5) if form_paths(run, "ask", "ask-0001", 5)["request"].is_file() else {}
        _expect(rc == 0 and out.get("outcome") == "confirm" and out.get("turn") == 5 and again.get("kind") == "confirm"
                and again.get("named") == [False] and again.get("answers") == [{"position": 0, "answer": "pick", "row": go_b}]
                and lines(run, "ask_answer") == [],
                f"FA78: a pick of the row the person refused on a confirm form is never a checked tap, rc={rc} out={out!r} "
                f"again={again!r}")
        # Round 5 (FA80, AC-FA3.6): the person answers that confirm form with "yes" in the box. Code reads the
        # text as agreement, the reading is the one the form showed, and it binds with no press.
        _submit(run, "ask-0001", {"kind": "text", "text": "yes"}, turn=5)
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "yes")), start=forms)
        answer, record = (lines(run, "ask_answer") or [{}])[-1], lines(run, "reading")[-1]
        _expect(rc == 0 and out.get("outcome") == "bound" and out.get("status") == "answered" and out.get("bound_by") == "agreed"
                and out.get("summary") == "You mean the second Go." and record.get("agreed") is True
                and record.get("named") == [False] and answer.get("bound_by") == "agreed" and answer.get("confirmed") is True
                and "read" not in answer["answers"][0] and answer["answers"][0]["row"][1] == "goB"
                and [(entry["turn"], entry["text"]) for entry in answer.get("exchange") or []]
                == [(1, "the second Go"), (2, "hm, the one below"), (3, "item 2 I think"), (4, "hm, not number 2"), (5, "yes")]
                and [row.get("turn") for row in lines(run, "ask_text")] == [1, 2, 3, 4, 5] and len(lines(run, "ask_answer")) == 1
                and len(forms.started) == 5,
                f"FA80, AC-FA3.6, AC-FA4.4: a yes in words confirms the reading the form showed; five rounds on one ask "
                f"work, and no constant caps them, rc={rc} out={out!r} answer={answer!r} record={record!r}")

        # AC-FA3.3: every answer a checked tap, and sure: it binds at once, with read: true.
        run, ask, forms = opened(root, "bound")
        go_a, go_b = ask["decisions"][0]["rows"]
        _submit(run, "ask-0001", {"kind": "text", "text": "the second Go, number 2. Never tap Delete."})
        kept = [{"kind": "run_rule", "text": "Never tap Delete in this run.", "quote": "Never tap Delete."}]
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "number 2"), kept=kept), start=forms)
        answer, record = (lines(run, "ask_answer") or [{}])[-1], lines(run, "reading")[-1]
        lock = _walk_state(run, _lines(run / "author-steps.jsonl"))["locks"].get((1, "Go"))
        _expect(rc == 0 and out.get("result") == "ok" and out.get("outcome") == "bound" and out.get("status") == "answered"
                and out.get("summary") == "You mean the second Go."
                and out.get("answers") == [{"position": 0, "phrase": "Go", "prose_ref": 1, "answer": "pick", "row": go_b, "read": True}]
                and answer.get("answers") == [{"position": 0, "answer": "pick", "row": list(lock[1]) if lock else None, "read": True}]
                and answer.get("bound_by") == "checked_tap" and "confirmed" not in answer and answer.get("kept") == kept
                and answer.get("exchange") == [{"turn": 1, "text": "the second Go, number 2. Never tap Delete.", "by": "agent",
                                                "asked": False, "line": "You mean the second Go."}]
                and record.get("outcome") == "bound" and record.get("named") == [True] and record.get("kept") == kept
                and lock is not None and lock[0] == "person" and lock[1][1] == "goB" and forms.started == [("ask", "ask-0001")]
                and len(lines(run, "ask_answer")) == 1,
                f"AC-FA3.3, AC-FA6.3: a bound outcome writes one ask_answer with read: true and the reading's sentence, "
                f"rc={rc} out={out!r} answer={answer!r}")

        # AC-FA3.2, AC-FA5.5: a pick the person did not name starts the confirm form and binds nothing.
        run, ask, forms = opened(root, "confirm")
        go_a, go_b = ask["decisions"][0]["rows"]
        _submit(run, "ask-0001", {"kind": "text", "text": "the lower one"})
        failing = _FailingForms()
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "the lower one")), start=failing)
        _expect(rc == 2 and out.get("reason") == "form_start_failed" and lines(run, "reading") == []
                and not form_paths(run, "ask", "ask-0001", 2)["request"].exists()
                and not form_paths(run, "ask", "ask-0001", 2)["token"].exists()
                and failing.started == [("ask", "ask-0001", 2)] and forms.started == [("ask", "ask-0001")],
                f"FA69: a form that cannot start is tried once, and it leaves no request, no token, no reading record "
                f"and no started form, rc={rc} out={out!r} tried={failing.started!r} started={forms.started!r}")
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "the lower one")), start=forms)
        shown, record = request_of(run, 2), lines(run, "reading")[-1]
        _expect(rc == 0 and out.get("outcome") == "confirm" and out.get("status") == "pending" and out.get("next") == "paused"
                and forms.started == [("ask", "ask-0001"), ("ask", "ask-0001", 2)] and shown.get("kind") == "confirm"
                and shown.get("answers") == [{"position": 0, "answer": "pick", "row": go_b}] and shown.get("named") == [False]
                and shown.get("summary") == "You mean the second Go." and shown.get("items") == request_of(run, 1)["items"]
                and record.get("outcome") == "confirm" and record.get("try") == 1 and record.get("named") == [False]
                and isinstance(record.get("form", {}).get("token_sha256"), str) and lines(run, "ask_answer") == []
                and (run / PAUSE_STATE).is_file(),
                f"AC-FA3.4, AC-FA5.5: a confirm outcome starts turn 2's form and binds nothing, rc={rc} out={out!r} shown={shown!r}")
        _submit(run, "ask-0001", {"kind": "confirm"}, turn=2)
        rc, out = _out_of(ask_status, run, "ask-0001")
        answer = (lines(run, "ask_answer") or [{}])[-1]
        _expect(rc == 0 and out.get("status") == "answered" and out.get("bound_by") == "confirm" and answer.get("confirmed") is True
                and "read" not in answer["answers"][0] and answer["answers"][0]["row"][1] == "goB",
                f"AC-FA3.4(a): Yes, do this binds the reading the form showed, out={out!r} answer={answer!r}")

        # FA80, spec section 2 "Refused row": a text that agrees refuses nothing, so a row it names is a checked tap.
        run, ask, forms = opened(root, "agree")
        go_a, go_b = ask["decisions"][0]["rows"]
        _submit(run, "ask-0001", {"kind": "text", "text": "the lower one"})
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "the lower one")), start=forms)
        _submit(run, "ask-0001", {"kind": "text", "text": "yes, number 2"}, turn=2)
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "number 2")), start=forms)
        answer = (lines(run, "ask_answer") or [{}])[-1]
        _expect(rc == 0 and out.get("outcome") == "bound" and out.get("bound_by") == "checked_tap"
                and lines(run, "reading")[-1].get("named") == [True] and "agreed" not in lines(run, "reading")[-1]
                and answer["answers"][0].get("read") is True and len(forms.started) == 2,
                f"FA80: a yes that names the item the form showed binds as a checked tap, rc={rc} out={out!r} answer={answer!r}")
        # A text that names another item agrees with nothing, whatever the agent reads.
        run, ask, forms = opened(root, "agree-other")
        go_a, go_b = ask["decisions"][0]["rows"]
        _submit(run, "ask-0001", {"kind": "text", "text": "the lower one"})
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "the lower one")), start=forms)
        _submit(run, "ask-0001", {"kind": "text", "text": "ok, number 1"}, turn=2)
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "ok")), start=forms)
        _expect(rc == 0 and out.get("outcome") == "confirm" and out.get("turn") == 3 and lines(run, "ask_answer") == [],
                f"FA80, DR-FA6 (4): a text that names another item confirms nothing, rc={rc} out={out!r}")

        # AC-FA3.5: a stop is never a checked tap, and a confirmed stop ends the run as AC-AS6.7 says.
        run, ask, forms = opened(root, "stop")
        _submit(run, "ask-0001", {"kind": "text", "text": "stop, this is the wrong screen"})
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(
            summary="You want the run stopped.", answers=[{"decision": 0, "answer": "stop", "row": None, "quote": "stop"}]),
            start=forms)
        _expect(rc == 0 and out.get("outcome") == "confirm" and not (run / "author-meta.json").exists(),
                f"AC-FA3.2: a stop by reading needs a confirm, and ends nothing before it, rc={rc} out={out!r}")
        _submit(run, "ask-0001", {"kind": "confirm"}, turn=2)
        rc, out = _out_of(ask_status, run, "ask-0001")
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        after = _walk_state(run, _lines(run / "author-steps.jsonl"))
        _expect(rc == 0 and out.get("status") == "stopped" and out.get("failure_reason") == "ask_stopped: 1"
                and meta.get("failure_reason") == "ask_stopped: 1" and after["locks"] == {} and after.get("end") == "stopped",
                f"AC-FA3.5: a confirmed stop writes ask_stopped:, out={out!r} meta={meta!r}")

        # AC-FA5.3: the reading arrives on stdin, and argv holds no text.
        run, ask, forms = opened(root, "stdin")
        go_a, go_b = ask["decisions"][0]["rows"]
        _submit(run, "ask-0001", {"kind": "text", "text": "the lower one"})
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                main(["read-answer", "--run-dir", str(run), "--ask-id", "ask-0001", "--reading", _reading()])
            parsed = True
        except SystemExit:
            parsed = False
        _expect(not parsed and lines(run, "reading") == [], "AC-FA5.3: --reading takes - only, so argv holds no text")
        stdin = sys.stdin
        sys.stdin = io.StringIO(_reading(answers=_picks(go_b, "the third one")))
        try:
            rc, out = _out_of(main, ["read-answer", "--run-dir", str(run), "--ask-id", "ask-0001", "--reading", "-"])
        finally:
            sys.stdin = stdin
        _expect(rc == 2 and out.get("reason") == "reading_quote" and len(lines(run, "reading")) == 1,
                f"AC-FA5.3: read-answer reads the reading on stdin, rc={rc} out={out!r}")
        rc, out = _out_of(read_answer, run, "ask-0001", "not json", start=forms)
        _expect(rc == 2 and out.get("reason") == "reading_shape" and lines(run, "reading")[-1]["reading"] == {"unreadable": True}
                and forms.started[-1] == ("ask", "ask-0001", 2),
                f"a reading that is no JSON object is a reading_shape refusal, rc={rc} out={out!r}")

        # AC-FA9.2: the signed form. A named pick is choice B; no answer and no question is choice D.
        for name, text, reading, want in (
            ("signed-b", "the LDATm Localhost Test Site button", {"answers": _picks("c1", "LDATm Localhost Test Site")},
             {"choice": "B", "picked_row": "site-title-button", "read": True, "bound_by": "checked_tap"}),
            ("signed-d", "look in the menu instead", {"summary": "You want me to look in the menu."},
             {"choice": "D", "free_text": "look in the menu instead", "read": True}),
        ):
            run = root / name
            run.mkdir()
            _sealable(run, _aa60_records(run), [dict(_AA60_STEP)], prose=_SEED8_PROSE)
            forms = _FakeForms()
            _out_of(ask_open, run, 1, _proposal(run, "proposal.json"), start=forms)
            _submit(run, "ask-0001", {"kind": "text", "text": text})
            rc, out = _out_of(read_answer, run, "ask-0001", _reading(**reading), start=forms)
            answer = (lines(run, "ask_answer") or [{}])[-1]
            _expect(rc == 0 and out.get("outcome") == "bound" and out.get("status") == "answered"
                    and all(out.get(key) == value and answer.get(key) == value for key, value in want.items())
                    and ("bound_by" in want or "bound_by" not in answer) and forms.started == [("ask", "ask-0001")],
                    f"AC-FA9.2: on the signed form {name} gives {want!r}, rc={rc} out={out!r} answer={answer!r}")
        run = root / "signed-a"
        run.mkdir()
        _sealable(run, _aa60_records(run), [dict(_AA60_STEP)], prose=_SEED8_PROSE)
        forms = _FakeForms()
        _out_of(ask_open, run, 1, _proposal(run, "proposal.json"), start=forms)
        _submit(run, "ask-0001", {"kind": "text", "text": "yes that is right"})
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(
            summary="You accept the proposal.", answers=[{"decision": 0, "answer": "accept", "row": None, "quote": "yes"}]), start=forms)
        _expect(rc == 0 and out.get("outcome") == "confirm" and forms.started[-1] == ("ask", "ask-0001", 2)
                and lines(run, "ask_answer") == [],
                f"AC-FA3.2: an accept by reading needs a confirm, rc={rc} out={out!r}")
        _submit(run, "ask-0001", {"kind": "confirm"}, turn=2)
        rc, out = _out_of(ask_status, run, "ask-0001")
        answer = (lines(run, "ask_answer") or [{}])[-1]
        _expect(rc == 0 and out.get("status") == "answered" and out.get("choice") == "A" and answer.get("choice") == "A"
                and answer.get("confirmed") is True and answer.get("bound_by") == "confirm",
                f"AC-FA9.2: a confirmed accept is choice A, out={out!r} answer={answer!r}")

        # FA64 (AC-FA4.1 with AC-FA9.2): on the signed form a proposal is kept when its row is on the rendered list.
        run = root / "signed-proposals"
        run.mkdir()
        _sealable(run, _aa60_records(run), [dict(_AA60_STEP)], prose=_SEED8_PROSE)
        forms = _FakeForms()
        _out_of(ask_open, run, 1, _proposal(run, "proposal.json"), start=forms)
        _submit(run, "ask-0001", {"kind": "text", "text": "no, not that one"})
        offered = [{"decision": 0, "row": "c1", "confidence": "medium", "reason": "it shows the site's name"},
                   {"decision": 0, "row": "zz", "confidence": "high", "reason": "not on the list"}]
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(
            summary="You do not mean the proposed item.", question="Which item do you mean?", answers=[], proposals=offered), start=forms)
        asked, record = request_of(run, 2), lines(run, "reading")[-1]
        _expect(rc == 0 and out.get("outcome") == "ask_back" and asked.get("proposals") == [offered[0]]
                and [(item.get("row"), item.get("dropped")) for item in record.get("proposals_dropped") or []] == [("zz", "row_unknown")],
                f"FA64: on the signed form a proposal for a listed item is kept, and one for a row not on the rendered "
                f"list is dropped, rc={rc} out={out!r} asked={asked.get('proposals')!r} record={record.get('proposals_dropped')!r}")


def _selftest_paused_refusal() -> None:
    """FA35 (AC-FA5.1): while pause-state.json names an open ask, the device commands refuse `paused`."""
    import contextlib
    import io

    f = _review_fixtures()
    twins, cid, then = f["twins"], f["cid"], f["then"]
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        run, ask = _decision_run(root, "paused")
        go_a = ask["decisions"][0]["rows"][0]
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms())
        journal = run / "author-steps.jsonl"
        before = journal.read_bytes()
        device = _CountingDevice({"twins": twins}, "twins", {})

        def act():
            return _out_of(run_act, run, 1, candidate_id=go_a, authored_rung="id", gesture="tap", clock=_Clock(),
                           transport=device, fetch=then(twins, twins), min_polls=1, prose_ref=1, expect="stay",
                           confidence=0.9, reason="the first Go")

        rc, out = act()
        _expect(rc == 2 and out.get("result") == "refused" and out.get("reason") == "paused" and device.calls == 0,
                f"FA35 red first: on a paused run act refuses paused and the device sees no call, rc={rc} out={out!r} "
                f"calls={device.calls}")
        rc, out = _out_of(run_observe, run, 1, transport=device, clock=_Clock())
        _expect(rc == 2 and out.get("reason") == "paused" and device.calls == 0,
                f"AC-FA5.1: observe refuses paused the same way, rc={rc} out={out!r}")
        other = dict(ask, decisions=[dict(ask["decisions"][0], reasoning="another question")])
        forms = _FakeForms()
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, other, "ask-2.json"), start=forms, transport=device)
        _expect(rc == 2 and out.get("reason") == "paused" and forms.started == [] and device.calls == 0,
                f"AC-FA5.1: a second ask cannot open while one is open, rc={rc} out={out!r}")
        _expect(journal.read_bytes() == before, "AC-FA5.1: a paused refusal appends no line, so none reaches the walk")
        for name, call in (("ask-status", lambda: _out_of(ask_status, run, "ask-0001")),
                           ("ask-wait", lambda: _out_of(ask_wait, run, "ask-0001", 0.01, sleep=lambda _s: None)),
                           ("read-answer", lambda: _out_of(read_answer, run, "ask-0001", _reading(), start=forms)),
                           ("pause", lambda: (0, pause(run, open_kind="ask", open_id="ask-0001", clock=_Clock())))):
            rc, out = call()
            _expect(out.get("reason") != "paused", f"AC-FA5.1: {name} is not refused paused, rc={rc} out={out!r}")
        _submit(run, "ask-0001", {"kind": "direct", "form": "decision", "answers": [{"position": 0, "answer": "pick", "row": go_a}]})
        device.alive.clear()
        rc, out = _out_of(resume, run, transport=device, clock=_Clock())
        _expect(rc == 0 and out.get("status") == "resumed" and not (run / PAUSE_STATE).exists() and device.calls > 0,
                f"resume is not refused, and it removes pause-state.json, rc={rc} out={out!r}")
        rc, out = _out_of(run_observe, run, 1, xml_text=twins, clock=_Clock())
        _expect(rc == 0, f"AC-FA5.1: after resume observe runs, rc={rc} out={out!r}")
        rc, out = act()
        _expect(rc == 0 and _lines(journal)[-1].get("phase") == "act",
                f"AC-FA5.1: after resume act runs, rc={rc} out={out!r}")

        # FA68: a pause-state.json that is there and cannot be read is a pause too. The file is written when a run
        # pauses, so code that cannot tell what is open reaches no device.
        for name, body in (("empty", ""), ("no-json", "{"), ("no-object", "[1]")):
            run, ask = _decision_run(root, f"unreadable-{name}")
            go_a = ask["decisions"][0]["rows"][0]
            (run / PAUSE_STATE).write_text(body, encoding="utf-8")
            journal = run / "author-steps.jsonl"
            before = journal.read_bytes()
            device = _CountingDevice({"twins": twins}, "twins", {})
            forms = _FakeForms()
            for label, call in (("observe", lambda: _out_of(run_observe, run, 1, transport=device, clock=_Clock())), ("act", act),
                                ("ask-open", lambda: _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms, transport=device))):
                rc, out = call()
                _expect(rc == 2 and out.get("reason") == "paused" and out.get("detail") == "pause_state_unreadable"
                        and "next" not in out and device.calls == 0 and forms.started == [] and journal.read_bytes() == before,
                        f"FA68 red first: with a pause-state.json that is {name}, {label} refuses paused and appends no "
                        f"line, rc={rc} out={out!r} calls={device.calls}")

        # The check reads pause-state.json only: a review pause, and a folder without the file, behave as today.
        run, ask = _decision_run(root, "review-pause")
        pause(run, open_kind="review", clock=_Clock())
        rc, out = _out_of(run_observe, run, 1, xml_text=twins, clock=_Clock())
        _expect(rc == 0, f"a pause that names no open ask does not refuse observe, rc={rc} out={out!r}")


_WALK_KEYS = ("locks", "due", "settled", "notes", "late", "low", "answer_failed", "arrival_pending", "failed", "off_path", "end")


def _walk_view(run: Path) -> dict:
    """What an answer changes in the walk: the locks, the due words, the settled words and the rest of its state."""
    state = _walk_state(run, _lines(run / "author-steps.jsonl"))
    return {key: state.get(key) for key in _WALK_KEYS}


def _selftest_exchange_records() -> None:
    """FA36 (AC-FA7.1, AC-FA7.2, AC-FA6.3): the lines of an exchange, and that they change the walk as a form
    pick of the same row does."""
    import contextlib
    import io

    def lines(run: Path, phase: str) -> list[dict]:
        return [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == phase]

    kept = [{"kind": "run_rule", "text": "Never tap Delete in this run.", "quote": "never tap Delete"},
            {"kind": "tool_feedback", "text": "The pictures are small.", "quote": "the pictures are <small>"}]
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        run, ask = _decision_run(root, "two-texts")
        go_a, go_b = ask["decisions"][0]["rows"]
        forms = _FakeForms()
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms)
        # The confirm form shows the first Go. The person answers it in words and names the second, which that form
        # did not show, so the second reading binds at once (FA78: a row shown and not confirmed would wait again).
        first = "the upper one; the pictures are <small>"
        _submit(run, "ask-0001", {"kind": "text", "text": first})
        _out_of(read_answer, run, "ask-0001", _reading(sure=False, answers=_picks(go_a, "the upper one"), kept=kept[1:]), start=forms)
        second = "no, number 2 - and never tap Delete"
        _submit(run, "ask-0001", {"kind": "text", "text": second}, turn=2)
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "number 2"), kept=kept[:1]), start=forms)
        texts, readings, answers = lines(run, "ask_text"), lines(run, "reading"), lines(run, "ask_answer")
        _expect(rc == 0 and len(texts) == 2 and len(answers) == 1,
                f"FA36 red first: an ask with two text turns has two ask_text lines and one ask_answer line, "
                f"got {len(texts)} and {len(answers)}, rc={rc} out={out!r}")
        answer = answers[0]
        _expect([(row["turn"], row["text"]) for row in texts] == [(1, first), (2, second)]
                and [(row["turn"], row["try"], row["outcome"], row["named"]) for row in readings]
                == [(1, 1, "confirm", [False]), (2, 1, "bound", [True])]
                and all(row["checks"] == {"shape": True, "quote": True, "offered": True, "row": True} for row in readings)
                and readings[1]["reading"]["answers"] == _picks(go_b, "number 2") and readings[1]["reason"] is None,
                f"AC-FA7.1: each turn has its answer text verbatim and a reading line with the reading as sent, each "
                f"check's result, each pick's named flag and the outcome, got {readings!r}")
        _expect(answer.get("bound_by") == "checked_tap" and answer["answers"][0].get("read") is True
                and answer.get("exchange") == [
                    {"turn": 1, "text": first, "by": "agent", "asked": False, "line": "You mean the second Go."},
                    {"turn": 2, "text": second, "by": "agent", "asked": False, "line": "You mean the second Go."}]
                and out.get("summary") == "You mean the second Go.",
                f"AC-FA7.1, AC-FA6.3: the one ask_answer line repeats the texts with their turns, and the reading's "
                f"sentence is the exchange's last line, got {answer!r}")
        _expect(answer.get("kept") == [kept[1], kept[0]] and readings[0].get("kept") == kept[1:] and readings[1].get("kept") == kept[:1],
                f"AC-FA7.2: kept words are recorded verbatim with their kind, got {answer.get('kept')!r}")
        _expect(set(answer) - {"bound_by", "exchange", "kept"} == {"phase", "ask_id", "answered_at", "token_sha256", "answers"}
                and set(_answer_record(run, [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") != "ask_answer"],
                                       "ask-0001", ())) == {"phase", "ask_id", "answers"},
                f"_answer_record keeps today's fields, and the binding line adds only the exchange's, got {sorted(answer)!r}")

        # The same row as a form pick: the walk ends in the same state, so no line of the exchange changed it.
        plain, ask = _decision_run(root, "form-pick")
        _out_of(ask_open, plain, 1, _ask_file(plain, ask), start=_FakeForms())
        _bind_decision(plain, "ask-0001", [{"position": 0, "answer": "pick", "row": ask["decisions"][0]["rows"][1]}])
        _out_of(ask_status, plain, "ask-0001")
        _expect(_walk_view(run) == _walk_view(plain) and _walk_view(run)["locks"][(1, "Go")][0] == "person",
                f"AC-FA7.2, AC-FA9.1: author_walk.fold gives the same state as for a form pick of the same row, "
                f"got {_walk_view(run)!r} and {_walk_view(plain)!r}")
        rows = _lines(run / "author-steps.jsonl")
        bare = [dict({key: value for key, value in row.items() if key not in ("bound_by", "exchange", "kept")},
                     **({"answers": [{key: value for key, value in item.items() if key != "read"} for item in row["answers"]]}
                        if row.get("phase") == "ask_answer" else {}))
                for row in rows if row.get("phase") not in ("ask_text", "reading")]
        full, cut = _walk_state(run, rows), _walk_state(run, bare)
        _expect({key: full.get(key) for key in _WALK_KEYS} == {key: cut.get(key) for key in _WALK_KEYS},
                "AC-FA7.2: the fold skips ask_text and reading lines and reads none of the exchange's fields")


def _selftest_review_exchange() -> None:
    """FA37 (AC-FA7.3): the review of a lock that came from an exchange, and the run's kept words."""
    import contextlib
    import io

    from author_forms import _page_text, render_review_html, review_screens

    f = _review_fixtures()
    twins, cid, then = f["twins"], f["cid"], f["then"]
    kept = [{"kind": "run_rule", "text": "Never tap <Delete> in this run.", "quote": "never tap <Delete>"}]

    def reviewed(run: Path) -> tuple[dict, str]:
        request = _review_request(run, _lines(run / "author-steps.jsonl"), {"steps": []}, [])
        return request, render_review_html(request, "token-value", review_screens(run, request))

    def lock_of(page: str) -> str:
        return page.split('<section class="lock"')[1].split("</section>")[0]

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        run, ask = _decision_run(root, "confirmed")
        go_a, go_b = ask["decisions"][0]["rows"]
        forms = _FakeForms()
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms)
        words = "the <b>lower</b> one, and never tap <Delete>"
        _submit(run, "ask-0001", {"kind": "text", "text": words})
        _out_of(read_answer, run, "ask-0001", _reading(summary="You mean the second <Go>.", answers=_picks(go_b, "lower"), kept=kept),
                start=forms)
        _submit(run, "ask-0001", {"kind": "confirm"}, turn=2)
        _out_of(ask_status, run, "ask-0001")
        request, page = reviewed(run)
        lock = request["locks"][0] if request.get("locks") else {}
        shown = lock_of(page)
        _expect("the &lt;b&gt;lower&lt;/b&gt; one, and never tap &lt;Delete&gt;" in shown and "confirmed" in shown,
                f"FA37 red first: the review item of a lock bound by a confirm shows the answer text and confirmed, "
                f"got {lock.get('answered')!r}")
        _expect(lock.get("answered") == {"bound_by": "confirm", "pick": go_a, "reasoning": "the first Go sits under the title",
                                         "confidence": 0.7, "texts": [{"turn": 1, "text": words}],
                                         "summary": "You mean the second <Go>."}
                and lock.get("rows") == [{"candidate_id": go_a, "state": "untried", "agent_pick": True},
                                         {"candidate_id": go_b, "state": "chosen"}],
                f"AC-FA7.3: the review request holds the agent's pick and reasoning, the answer texts, the reading's "
                f"sentence and how the lock was bound, got {lock!r}")
        _expect("the first Go sits under the title" in shown and "the agent's pick" in _page_text(shown)
                and "You mean the second &lt;Go&gt;." in shown and "<b>lower</b>" not in shown and "<Delete>" not in page,
                "AC-FA7.3: the lock shows the agent's pick and reasoning and the reading's sentence, all escaped")
        _expect(request.get("kept_words") == kept and page.count("Never tap &lt;Delete&gt; in this run.") == 1
                and "run_rule" in page.split('<section id="kept">')[1].split("</section>")[0],
                f"AC-FA7.3: the review lists the run's kept words once, got {request.get('kept_words')!r}")

        # FA67: the person answers the confirm form with a button. That drops the reading, so its sentence is not
        # what the lock was bound on, and the review does not show it as what the agent understood.
        run, ask = _decision_run(root, "dropped")
        go_a, go_b = ask["decisions"][0]["rows"]
        forms = _FakeForms()
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms)
        _submit(run, "ask-0001", {"kind": "text", "text": "the lower one"})
        _out_of(read_answer, run, "ask-0001", _reading(summary="You mean the second <Go>.", answers=_picks(go_b, "lower")), start=forms)
        _submit(run, "ask-0001", {"kind": "direct", "form": "decision", "answers": [{"position": 0, "answer": "pick", "row": go_a}]}, turn=2)
        _out_of(ask_status, run, "ask-0001")
        request, page = reviewed(run)
        answered = (request["locks"][0] if request.get("locks") else {}).get("answered") or {}
        shown = lock_of(page)
        _expect(answered.get("bound_by") == "direct" and answered.get("summary") is None
                and answered.get("texts") == [{"turn": 1, "text": "the lower one"}] and "a direct answer" in shown
                and "the lower one" in shown and "You mean the second" not in shown,
                f"FA67 red first (AC-FA7.3): a lock bound by a button shows the answer texts and no dropped reading's "
                f"sentence, got {answered!r}")

        # FA80 (AC-FA3.6): the person answers the confirm form in the box, in words that agree. The reading the form
        # showed is what the lock was bound on, and the review says it was confirmed in words.
        run, ask = _decision_run(root, "agreed")
        go_a, go_b = ask["decisions"][0]["rows"]
        forms = _FakeForms()
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms)
        _submit(run, "ask-0001", {"kind": "text", "text": "the lower one"})
        _out_of(read_answer, run, "ask-0001", _reading(summary="You mean the second <Go>.", answers=_picks(go_b, "lower")), start=forms)
        _submit(run, "ask-0001", {"kind": "text", "text": "sounds good to me"}, turn=2)
        _out_of(read_answer, run, "ask-0001", _reading(summary="You mean the second <Go>.", answers=_picks(go_b, "sounds good")),
                start=forms)
        request, page = reviewed(run)
        answered = (request["locks"][0] if request.get("locks") else {}).get("answered") or {}
        shown = lock_of(page)
        _expect(answered.get("bound_by") == "agreed" and answered.get("summary") == "You mean the second <Go>."
                and answered.get("texts") == [{"turn": 1, "text": "the lower one"}, {"turn": 2, "text": "sounds good to me"}]
                and "confirmed in words" in shown and "sounds good to me" in shown and "You mean the second &lt;Go&gt;." in shown
                and "Yes, do this" not in shown and "a checked tap" not in shown and len(forms.started) == 2,
                f"FA80 (AC-FA7.3): a lock bound by agreement in words shows both answer texts, the reading's sentence and "
                f"its own label, got {answered!r}")

        for name, text, quote, label in (("tapped", "number 2, and never tap <Delete>", "number 2", "a checked tap"), (None, None, None, "a direct answer")):
            run, ask = _decision_run(root, name or "pressed")
            go_a, go_b = ask["decisions"][0]["rows"]
            forms = _FakeForms()
            _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms)
            if name:
                _submit(run, "ask-0001", {"kind": "text", "text": text})
                _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, quote), kept=kept), start=forms)
            else:
                _bind_decision(run, "ask-0001", [{"position": 0, "answer": "pick", "row": go_a}])
                _out_of(ask_status, run, "ask-0001")
            request, page = reviewed(run)
            shown = lock_of(page)
            others = [word for word in ("confirmed", "a checked tap", "a direct answer") if word != label and word in shown]
            _expect(label in shown and not others and request["locks"][0]["answered"]["bound_by"] == ("checked_tap" if name else "direct")
                    and (page.count("Never tap &lt;Delete&gt; in this run.") == (1 if name else 0)),
                    f"AC-FA7.3: a lock bound by {label} shows its own label, got {others!r}")

        # A lock from a trial shows none of this.
        run, ask = _decision_run(root, "trial")
        clock = _Clock()
        run_act(run, 1, candidate_id=cid(run, "goA"), authored_rung="id", gesture="tap", clock=clock,
                fetch=then(twins, f["elsewhere"]), min_polls=1, prose_ref=1, expect="leave", confidence=0.9, reason="the first Go")
        clock.sleep(1)
        run_observe(run, 1, xml_text=f["elsewhere"], clock=clock)
        request, page = reviewed(run)
        lock = request["locks"][0] if request.get("locks") else {}
        _expect(lock.get("source") == "trial" and "answered" not in lock and "How this lock was bound" not in page
                and '<section id="kept">' not in page and request.get("kept_words") == [],
                f"AC-FA7.3: a lock from a trial shows no exchange, and a run with no kept words lists none, got {lock!r}")


def _selftest_decision_answered() -> None:
    """AS54: _ask_state reads a decision form's answers (AC-AS6.5 to AC-AS6.7, Table R5 at the record level)."""
    import contextlib
    import io

    f = _review_fixtures()
    twins, elsewhere, then, cid, node, screen, target = (f["twins"], f["elsewhere"], f["then"], f["cid"], f["node"],
                                                         f["screen"], f["target"])

    def state_of(run: Path) -> dict:
        rows = _lines(run / "author-steps.jsonl")
        return _walk_state(run, rows)

    def answered(run: Path) -> list[dict]:
        return [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "ask_answer"]

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        go = (1, "Go")

        # Table R5, pick: the person's lock, written with the row's identity.
        run, ask = _decision_run(root, "pick")
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms())
        rc, out = _out_of(ask_status, run, "ask-0001")
        _expect(rc == 0 and out.get("status") == "pending" and answered(run) == [], f"no answer yet is pending, out={out!r}")
        picked = ask["decisions"][0]["rows"][1]
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "pick", "row": picked}])
        rc, out = _out_of(ask_status, run, "ask-0001")
        record = answered(run)[-1] if answered(run) else {}
        lock = state_of(run)["locks"].get(go)
        _expect(rc == 0 and out.get("status") == "answered" and out.get("form") == "decision" and out.get("step_index") == 1
                and out.get("answers") == [{"position": 0, "phrase": "Go", "prose_ref": 1, "answer": "pick", "row": picked}]
                and record.get("answers") == [{"position": 0, "answer": "pick", "row": list(lock[1]) if lock else None}]
                and isinstance(record.get("answered_at"), str) and isinstance(record.get("token_sha256"), str)
                and "note" not in record and record.get("bound_by") == "direct" and lock is not None and lock[0] == "person"
                and lock[1][2] == "Go" and "choice" not in record,
                f"Table R5 pick: the answer is the person's lock, rc={rc} out={out!r} record={record!r} lock={lock!r}")
        _out_of(ask_status, run, "ask-0001")
        _expect(len(answered(run)) == 1, "a second read appends no second ask_answer record")

        # AC-FA3.3, in place of AC-AS6.6(b) and the typed box: an item the person names in their own words locks
        # as a pick, with read: true. No exact screen text is typed, and no answer carries typed.
        run, ask = _decision_run(root, "named")
        forms = _FakeForms()
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms)
        _submit(run, "ask-0001", {"kind": "text", "text": "item 1 please"})
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(summary="You mean item 1, the first Go.",
                          answers=_picks(ask["decisions"][0]["rows"][0], "item 1")), start=forms)
        record, lock = answered(run)[-1], state_of(run)["locks"].get(go)
        _expect(rc == 0 and record["answers"][0].get("answer") == "pick" and record["answers"][0].get("read") is True
                and "typed" not in record["answers"][0] and out["answers"][0].get("read") is True and "typed" not in out["answers"][0]
                and lock is not None and lock[0] == "person" and lock[1][1] == "goA",
                f"AC-FA3.3: an item named in the person's words locks as a pick with read: true, record={record!r} lock={lock!r}")

        # AC-AS6.6(c) as amended, Table R5 note, in place of the note field: the whole answer text reaches the agent
        # verbatim; the note answer is given by a reading, needs a confirm, and binds nothing.
        run, ask = _decision_run(root, "note")
        forms = _FakeForms()
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms)
        words = "  Try the <b>second</b> Go: it's under “Sign in”.\n"
        _submit(run, "ask-0001", {"kind": "text", "text": words})
        rc, read = _out_of(ask_status, run, "ask-0001")
        _expect(rc == 0 and read.get("status") == "to_read" and read.get("text") == words,
                f"AC-AS6.6(c) as amended: the whole answer text is sent to the agent verbatim, out={read!r}")
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(
            summary="You want me to try again, with the second Go.",
            answers=[{"decision": 0, "answer": "note", "row": None, "quote": "Try the <b>second</b> Go"}]), start=forms)
        _expect(rc == 0 and out.get("outcome") == "confirm" and answered(run) == [],
                f"AC-FA3.2: a note by reading needs a confirm, out={out!r}")
        _submit(run, "ask-0001", {"kind": "confirm"}, turn=2)
        rc, out = _out_of(ask_status, run, "ask-0001")
        after = state_of(run)
        _expect(rc == 0 and out.get("status") == "answered" and "note" not in out and out["exchange"][0]["text"] == words
                and answered(run)[-1]["exchange"][0]["text"] == words and answered(run)[-1].get("confirmed") is True
                and [item.get("answer") for item in answered(run)[-1]["answers"]] == ["note"]
                and go not in after["locks"] and go in after["notes"] and after.get("end") is None,
                f"AC-AS6.6(c) as amended: the note answer keeps its effect and binds nothing, out={out!r}")

        # AC-AS6.7: any stop binds nothing, ends with the lowest stopped step_index, and keeps every answer.
        run = root / "stop"
        f["pin"](run, [{"prose_ref": "1", "text": 'Tap "Go" and "More".', "targets": [target("Go", 0), target("More", 1)]},
                       {"prose_ref": "E", "text": "Welcome", "targets": [target("Welcome", 2, "arrival")]}])
        _write_intake(run)
        both = screen(node("goA", "Go", 16), node("goB", "Go", 120), node("moreA", "More", 224), node("moreB", "More", 300))
        run_observe(run, 1, xml_text=both, clock=_Clock())
        pair = {"observe_path": "sources/observe-0001.xml", "step_index": 1, "decisions": [
            {"phrase": word, "prose_ref": 1, "step_index": 1, "rows": [cid(run, low + "A"), cid(run, low + "B")],
             "pick": cid(run, low + "A"), "reasoning": f"the first {word}", "confidence": 0.6}
            for word, low in (("Go", "go"), ("More", "more"))]}
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, pair), start=_FakeForms())
        _expect(rc == 0, f"a two-decision ask opens, rc={rc} out={out!r}")
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "pick", "row": cid(run, "goB")}, {"position": 1, "answer": "stop"}])
        rc, out = _out_of(ask_status, run, "ask-0001")
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        record, after = answered(run)[-1], state_of(run)
        _expect(rc == 0 and out.get("status") == "stopped" and out.get("failure_reason") == "ask_stopped: 1"
                and meta.get("status") == "attempted_and_failed" and meta.get("failure_reason") == "ask_stopped: 1"
                and [item.get("answer") for item in record["answers"]] == ["pick", "stop"]
                and record["answers"][0].get("row") is not None and after["locks"] == {} and after.get("end") == "stopped",
                f"AC-AS6.7: a stop binds nothing and the record keeps every answer, out={out!r} record={record!r}")

        # AC-AS6.5(e): a late answer after uncertain_step only locks: no act follows it. go_on binds nothing.
        hello = screen(node("goA", "Go", 16), node("hello", "Hello", 120, "StaticText"))
        for name, answers in (("late-lock", "read"), ("late-go-on", "go_on")):
            run = root / name
            f["pin"](run, f["go_steps"])
            _write_intake(run)
            run_observe(run, 1, xml_text=hello, clock=_Clock())
            _append_jsonl(run / "author-steps.jsonl", {
                "phase": "refusal", "cause": "uncertain_step", "next": "ask", "step_index": 0,
                "started_at": "2026-12-03T12:00:05+00:00",
                "failing": [{"prose_ref": "E", "word": "Welcome", "observe_path": "sources/observe-0001.xml"}]})
            named = {"observe_path": "sources/observe-0001.xml", "step_index": 1, "decisions": [{
                "phrase": "Welcome", "prose_ref": "E", "step_index": 1, "rows": [], "pick": None, "confidence": None,
                "reasoning": "no item shows Welcome"}]}
            forms = _FakeForms()
            _out_of(ask_open, run, 1, _ask_file(run, named), start=forms)
            if answers == "read":
                # AC-FA1.2, in place of the typed box: a pick of an item that is no candidate of the word is offered
                # where Table R4 lists typed, and binds as a pick of that row.
                _submit(run, "ask-0001", {"kind": "text", "text": "it is the Hello text"})
                rc, out = _out_of(read_answer, run, "ask-0001", _reading(summary="You mean the Hello text.",
                                  answers=_picks(cid(run, "hello"), "the Hello text")), start=forms)
                wanted = ["ask", "pause", "ask_text", "reading", "ask_answer"]
            else:
                _bind_decision(run, "ask-0001", [{"position": 0, "answer": "go_on"}])
                rc, out = _out_of(ask_status, run, "ask-0001")
                wanted = ["ask", "pause", "ask_answer"]
            after = state_of(run)
            lock = after["locks"].get(("E", "Welcome"))
            phases = [row.get("phase") for row in _lines(run / "author-steps.jsonl")]
            _expect(rc == 0 and out.get("status") == "answered" and phases[-len(wanted):] == wanted
                    and after.get("late") == frozenset() and after.get("end") is None
                    and ((lock is not None and lock[0] == "person" and lock[1][2] == "Hello"
                          and answered(run)[-1]["answers"][0].get("read") is True) if answers == "read" else lock is None),
                    f"AC-AS6.5(e): a late {answers} answer {'locks' if answers == 'read' else 'binds nothing'} with no act, "
                    f"out={out!r} lock={lock!r} phases={phases!r}")

        # AC-AS6.5(f), AC-AS6.6(a): a pick on an own word in an ask AC-AS6.4 served late is acted on after resume.
        run, ask = _decision_run(root, "late-act")
        live = _FakeSession(elsewhere)
        live.alive.add("s")
        (run / "author-session.json").write_text(json.dumps({"session_id": "s", "appium_url": "http://127.0.0.1:4723"}) + "\n",
                                                 encoding="utf-8")
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms(), transport=live)
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "pick", "row": cid(run, "goB")}])
        _out_of(ask_status, run, "ask-0001")
        _append_jsonl(run / "author-steps.jsonl", {"phase": "resume", "result": "rebuilt", "resumed_at": "2026-12-03T12:01:00+00:00"})
        (run / PAUSE_STATE).unlink(missing_ok=True)
        run_observe(run, 1, xml_text=twins, clock=_Clock())
        rc = run_act(run, 1, candidate_id=cid(run, "goB"), authored_rung="id", gesture="tap", clock=_Clock(),
                     fetch=then(twins, elsewhere), min_polls=1, prose_ref=1, expect="leave", confidence=0.9,
                     reason="the person picked the second Go")
        act = _lines(run / "author-steps.jsonl")[-1]
        _expect(rc == 0 and act.get("phase") == "act" and act.get("committed") is True and act.get("trial_for") == [1, "Go"],
                f"AC-AS6.5(f): the pick of an ask served late is acted on after resume, as a trial, rc={rc} act={act!r}")


class _CountingDevice(_FakeDevice):
    """A fake device that counts every call made to it."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.calls = 0

    def __getattribute__(self, name):
        value = super().__getattribute__(name)
        if name in ("answers", "boot", "quit", "fetch_source", "screenshot", "perform"):
            object.__setattr__(self, "calls", super().__getattribute__("calls") + 1)
        return value


def _selftest_free_text_run() -> None:
    """FA38 (AC-FA5.4, AC-FA9.1): one fixture run, end to end and offline: ask-open, a text submit, to_read,
    read-answer, a confirm, answered, resume on a fake device. A second pass with a named pick binds at once."""
    import contextlib
    import io

    from author_forms import form_paths

    f = _review_fixtures()
    twins = f["twins"]

    def lines(run: Path, phase: str) -> list[dict]:
        return [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == phase]

    def paused_run(root: Path, name: str) -> tuple[Path, dict, _CountingDevice, _FakeForms, int]:
        run, ask = _decision_run(root / "runs", name)
        device = _CountingDevice({"twins": twins}, "twins", {})
        device.alive.add("s")
        (run / "author-session.json").write_text(json.dumps({"session_id": "s", "appium_url": "http://127.0.0.1:4723"}) + "\n",
                                                 encoding="utf-8")
        forms = _FakeForms()
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms, transport=device)
        _expect(rc == 0 and out.get("status") == "pending" and (run / PAUSE_STATE).is_file(), f"the ask pauses the run, out={out!r}")
        return run, ask, device, forms, device.calls

    def resumed(run: Path, device: _CountingDevice, seen: int) -> dict:
        _expect(device.calls == seen, f"AC-FA5.1: the fake device saw no call before resume, got {device.calls - seen}")
        rc, out = _out_of(resume, run, transport=device, clock=_TickClock())
        _expect(rc == 0 and out.get("status") == "resumed" and out.get("resume") == "matched" and device.calls > seen
                and not (run / PAUSE_STATE).exists(),
                f"AC-FA5.4: once the answers are bound the resume goes on as signed, rc={rc} out={out!r}")
        return _walk_view(run)

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp) / "subjects"
        (root / "toolchains" / "appium" / "wda-derived").mkdir(parents=True)

        # Pass 1: an answer in the person's own words that names no item needs one confirm click.
        run, ask, device, forms, seen = paused_run(root, "confirm")
        go_b = ask["decisions"][0]["rows"][1]
        _submit(run, "ask-0001", {"kind": "text", "text": "the lower one"})
        rc, out = _out_of(ask_status_input, run, json.dumps(ask))
        _expect(rc == 0 and out.get("status") == "to_read" and out.get("text") == "the lower one", f"to_read, out={out!r}")
        rc, held = _out_of(resume, run, transport=device, clock=_TickClock())
        _expect(rc == PAUSED_EXIT and held.get("reason") == "answer_unread" and device.calls == seen,
                f"AC-FA5.3: no resume before the answer is read, rc={rc} out={held!r}")
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(go_b, "the lower one")), start=forms)
        _expect(rc == 0 and out.get("outcome") == "confirm" and forms.started == [("ask", "ask-0001"), ("ask", "ask-0001", 2)]
                and lines(run, "ask_answer") == [], f"the reading needs a confirm, rc={rc} out={out!r}")
        rc, held = _out_of(resume, run, transport=device, clock=_TickClock())
        _expect(rc == PAUSED_EXIT and held.get("reason") == "answer_pending" and device.calls == seen,
                f"AC-FA5.2: a resume with no submit on the latest form is refused as today, rc={rc} out={held!r}")
        _submit(run, "ask-0001", {"kind": "confirm"}, turn=2)
        rc, out = _out_of(ask_status_input, run, json.dumps(ask))
        _expect(rc == 0 and out.get("status") == "answered" and out.get("bound_by") == "confirm"
                and out.get("answers") == [{"position": 0, "phrase": "Go", "prose_ref": 1, "answer": "pick", "row": go_b}],
                f"the confirm binds the pick, rc={rc} out={out!r}")
        confirmed = resumed(run, device, seen)

        # Pass 2: the person names the item by its marker number, so the checked reading binds with no click.
        run2, ask2, device2, forms2, seen2 = paused_run(root, "named")
        _submit(run2, "ask-0001", {"kind": "text", "text": "number 2"})
        rc, out = _out_of(read_answer, run2, "ask-0001", _reading(answers=_picks(ask2["decisions"][0]["rows"][1], "number 2")),
                          start=forms2)
        _expect(rc == 0 and out.get("status") == "answered" and out.get("outcome") == "bound"
                and not form_paths(run2, "ask", "ask-0001", 2)["request"].exists() and forms2.started == [("ask", "ask-0001")],
                f"FA38 red first: the second pass ends answered with no confirm form written, rc={rc} out={out!r}")
        named = resumed(run2, device2, seen2)

        # Today's form pick of the same row, for comparison.
        run3, ask3, device3, _forms3, seen3 = paused_run(root, "form-pick")
        _bind_decision(run3, "ask-0001", [{"position": 0, "answer": "pick", "row": ask3["decisions"][0]["rows"][1]}])
        _out_of(ask_status, run3, "ask-0001")
        plain = resumed(run3, device3, seen3)
        lock = confirmed["locks"].get((1, "Go"))
        _expect(confirmed == plain and named == plain,
                f"AC-FA9.1: each pass gives the same locks, due words and settled words as a form pick of the same row, "
                f"got {confirmed!r}, {named!r} and {plain!r}")
        _expect(lock is not None and lock[0] == "person" and lock[1][1] == "goB" and plain["due"] == {}
                and [row.get("phase") for row in _lines(run / "author-steps.jsonl")][-1] == "resume"
                and _standing_locks(run, _lines(run / "author-steps.jsonl"))[0].get("source") == "person",
                f"the walk's lock holds the picked row with source person, got {lock!r}")


def _selftest_decision_resume() -> None:
    """AS55: resume checks the screen by row set when no row is planned (AC-AS6.11), reads a decision-form
    ask (AC-AS10.1(r)), and nothing touches the device while the run is paused (AC-AS6.8)."""
    import contextlib
    import io

    f = _review_fixtures()
    twins, elsewhere, cid = f["twins"], f["elsewhere"], f["cid"]
    screens = {"twins": twins, "elsewhere": elsewhere}

    def resumes(run: Path) -> list[dict]:
        return [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "resume"]

    def on_device(run: Path, at: str, launch=None) -> _CountingDevice:
        device = _CountingDevice(screens, at, {}, launch=launch)
        device.alive.add("s")
        (run / "author-session.json").write_text(json.dumps({"session_id": "s", "appium_url": "http://127.0.0.1:4723"}) + "\n",
                                                 encoding="utf-8")
        return device

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp) / "subjects"
        (root / "toolchains" / "appium" / "wda-derived").mkdir(parents=True)

        # AC-AS6.8: while paused, nothing calls the device.
        run, ask = _decision_run(root / "runs", "row-set")
        device = on_device(run, "twins")
        forms = _FakeForms()
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms, transport=device)
        _expect(rc == 0 and (run / PAUSE_STATE).is_file() and device.quits == ["s"], f"the ask pauses the run, rc={rc} out={out!r}")
        seen = device.calls
        _out_of(ask_status, run, "ask-0001")
        _out_of(ask_wait, run, "ask-0001", 1.0, sleep=lambda _s: None, monotonic=_TickClock().monotonic)
        rc, out = _out_of(resume, run, transport=device, clock=_TickClock())
        _expect(rc == PAUSED_EXIT and out.get("reason") == "answer_pending" and device.calls == seen and device.boots == [],
                f"AC-AS6.8: while paused, the device sees no call, rc={rc} out={out!r} calls={device.calls - seen}")

        # AC-AS6.11: no step's act yet, so no row is planned: the check is the cited observe's row set.
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "pick", "row": cid(run, "goB")}])
        device.at, device.launch = "elsewhere", "elsewhere"
        rc, out = _out_of(resume, run, transport=device, clock=_TickClock())
        last = resumes(run)[-1] if resumes(run) else {}
        state = json.loads((run / PAUSE_STATE).read_text(encoding="utf-8")) if (run / PAUSE_STATE).exists() else {}
        _expect(rc == PAUSED_EXIT and out.get("reason") == "resume_blocked: screen_mismatch" and last.get("result") == "blocked"
                and last.get("anchor") == {"row_set": "sources/observe-0001.xml"} and state.get("resume_blocked") == "screen_mismatch",
                f"AC-AS6.11(a), (c), (e): a resume on another screen is never matched unchecked, rc={rc} out={out!r} last={last!r}")
        device.at, device.launch = "twins", None
        rc, out = _out_of(resume, run, transport=device, clock=_TickClock())
        last = resumes(run)[-1]
        _expect(rc == 0 and out.get("resume") == "matched" and last.get("result") == "matched"
                and last.get("anchor") == {"row_set": "sources/observe-0001.xml"} and not (run / PAUSE_STATE).exists()
                and forms.started == [("ask", "ask-0001")] and device.taps == []
                and sum(row.get("phase") == "ask_answer" for row in _lines(run / "author-steps.jsonl")) == 1,
                f"AC-AS6.11(e): a second resume on the restored screen records matched; the answer is kept and no form "
                f"is served again, rc={rc} out={out!r} last={last!r}")

        # AC-AS6.11(d): a failed check rebuilds once when a rebuild can run, and checks again.
        run, ask = _decision_run(root / "runs", "rebuilt")
        device = on_device(run, "twins")
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms(), transport=device)
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "note"}])
        device.at = "elsewhere"
        first_boot = device.boot

        def relaunch(caps, script):
            # The resume's own session finds the app where the person left it; the rebuild's relaunch restores it.
            if device.boots:
                device.at = "twins"
            return first_boot(caps, script)

        device.boot = relaunch
        rc, out = _out_of(resume, run, transport=device, clock=_TickClock())
        last = resumes(run)[-1]
        _expect(rc == 0 and out.get("resume") == "rebuilt" and len(device.boots) == 2
                and last.get("anchor") == {"row_set": "sources/observe-0001.xml"},
                f"AC-AS6.11(d): a moved screen is rebuilt once and checked again, rc={rc} out={out!r} last={last!r}")

        # AC-AS10.1(r): _resume_anchor reads the open decision-form ask, not an earlier ask's top-level rows.
        run = root / "runs" / "anchor"
        f["pin"](run, f["go_steps"])
        first = _observed(run, 1, twins, "observe-0001.xml")
        second = _observed(run, 2, elsewhere, "observe-0002.xml")
        tap = _committed(candidate_id=first["candidates"][0]["candidate_id"], settle_outcome="departed")
        decision = {"phase": "ask", "form": "decision", "ask_id": "ask-0002", "observe_path": "sources/observe-0002.xml",
                    "step_index": 2, "late": False, "decisions": [{"phrase": "Welcome", "word": "Welcome", "prose_ref": "E",
                                                                   "step_index": 2, "rows": [], "pick": None,
                                                                   "cited_observe_path": "sources/observe-0002.xml"}]}
        rows = [first, {"phase": "ask", "ask_id": "ask-0001", "step_index": 1, "trigger": "T4", "rows": ["goA"],
                        "observe_path": "sources/observe-0001.xml"},
                {"phase": "ask_answer", "ask_id": "ask-0001", "choice": "A"}, tap, second, decision,
                {"phase": "pause", "paused_at": "2026-12-03T12:00:09+00:00"}]
        _expect(_resume_anchor(run, rows) == {"row_set": "sources/observe-0002.xml"},
                f"AC-AS10.1(r): the anchor of a decision-form ask is its cited observe's row set, got {_resume_anchor(run, rows)!r}")
        late = dict(decision, observe_path="sources/observe-0001.xml", late=True)
        _expect(_resume_anchor(run, rows[:5] + [late, rows[6]]) == {"row_set": "sources/observe-0002.xml"},
                "AC-AS6.11(a): for a late ask the row set is the last observe's before the pause")
        signed = {"phase": "ask", "ask_id": "ask-0002", "step_index": 2, "trigger": "T4", "rows": ["goA"],
                  "observe_path": "sources/observe-0001.xml"}
        _expect(_resume_anchor(run, rows[:5] + [signed, rows[6]]) == {"row_set": "sources/observe-0002.xml"},
                "R1: a signed-form ask's proposed row is no check; the row set is the last observe's before the pause, "
                "also where the ask cites an earlier one")


def _selftest_review_locks() -> None:
    """AS58: the review request holds, per lock, what AC-AS8.3 lists, the word table (AC-AS12.6), and a
    decision-form ask's decisions (AC-AS10.1(r))."""
    import contextlib
    import io

    f = _review_fixtures()
    twins, elsewhere, then, cid = f["twins"], f["elsewhere"], f["then"], f["cid"]

    def request_of(run: Path) -> dict:
        return _review_request(run, _lines(run / "author-steps.jsonl"), {"steps": []}, [])

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)

        # A failed trial, then a trial that works: first a word with no lock, then its trial lock.
        run, _ask = _decision_run(root, "trial")
        first, second = cid(run, "goA"), cid(run, "goB")
        run_act(run, 1, candidate_id=first, authored_rung="id", gesture="tap", clock=_Clock(), fetch=then(twins, elsewhere),
                min_polls=1, prose_ref=1, expect="stay", confidence=0.6, reason="the first Go")
        run_observe(run, 1, xml_text=elsewhere, clock=_Clock())
        request = request_of(run)
        table = json.loads((run / "author-start.json").read_text(encoding="utf-8"))["word_table"]
        failed = {"candidate_id": first, "observe_path": "sources/observe-0001.xml", "reason": "the first Go",
                  "reason_withheld": None, "instruction": None, "confidence": 0.6, "result": "failed",
                  "outcome": "left_screen"}
        _expect(request.get("locks") == [] and request.get("open_words") == [{"prose_ref": 1, "word": "Go", "trials": [failed]}]
                and request.get("word_table") == table
                and request.get("screens") == {"sources/observe-0001.xml": {"screenshot": None, "screenshot_reason": "no_device"}},
                f"AC-AS8.3: a word with no lock lists its failed trials; AC-AS12.6: the word table is the start record's, "
                f"got {request.get('open_words')!r} screens={request.get('screens')!r}")
        run_act(run, 1, candidate_id=cid(run, "back"), authored_rung="id", gesture="tap", clock=_Clock(),
                fetch=then(elsewhere, twins), min_polls=1, helper="return")
        run_observe(run, 1, xml_text=twins, clock=_Clock())
        back_on = _lines(run / "author-steps.jsonl")[-1]["page_source_path"]
        run_act(run, 1, candidate_id=second, authored_rung="id", gesture="tap", clock=_Clock(), fetch=then(twins, elsewhere),
                min_polls=1, prose_ref=1, expect="leave", confidence=0.8, reason="the second Go")
        run_observe(run, 1, xml_text=elsewhere, clock=_Clock())
        request = request_of(run)
        lock = request["locks"][0] if request.get("locks") else {}
        _expect(len(request["locks"]) == 1 and request["open_words"] == []
                and {key: lock.get(key) for key in ("prose_ref", "word", "source", "rank", "reason", "confidence", "acted_on",
                                                    "observe_path", "memory_record", "rejected_record")}
                == {"prose_ref": 1, "word": "Go", "source": "trial", "rank": "agent", "reason": "the second Go",
                    "confidence": 0.8, "acted_on": True, "observe_path": back_on,
                    "memory_record": None, "rejected_record": None}
                and lock.get("rows") == [{"candidate_id": first, "state": "failed"}, {"candidate_id": second, "state": "chosen"}]
                and [(item["candidate_id"], item["result"], item["outcome"]) for item in lock.get("trials") or []]
                == [(first, "failed", "left_screen"), (second, "worked", None)],
                f"AC-AS8.3: a trial lock holds its source, rank, reason, confidence, rows and trials, got {lock!r}")

        # A person's pick that no act tapped; the ask is read from its decisions.
        run, ask = _decision_run(root, "person")
        forms = _FakeForms()
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms)
        _submit(run, "ask-0001", {"kind": "text", "text": "the lower one"})
        _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(cid(run, "goB"), "the lower one")), start=forms)
        _submit(run, "ask-0001", {"kind": "confirm"}, turn=2)
        _out_of(ask_status, run, "ask-0001")
        rows = _lines(run / "author-steps.jsonl")
        locks = _standing_locks(run, rows)
        opened = next(row for row in rows if row.get("phase") == "ask")
        _expect(len(locks) == 1 and locks[0].get("source") == "person" and locks[0].get("word") == "Go"
                and _ask_has_lock(opened, locks),
                f"AC-AS8.3: a person's answer that locks is one lock, and its ask raises no item of its own, got {locks!r}")
        request = request_of(run)
        lock = request["locks"][0] if request.get("locks") else {}
        _expect(len(request["locks"]) == 1 and lock.get("source") == "person" and lock.get("ask_id") == "ask-0001"
                and lock.get("acted_on") is False and lock.get("observe_path") == "sources/observe-0001.xml"
                and lock.get("rows") == [{"candidate_id": cid(run, "goA"), "state": "untried", "agent_pick": True},
                                         {"candidate_id": cid(run, "goB"), "state": "chosen"}],
                f"AC-AS8.3: a person-answered lock that no act tapped is not acted on, got {lock!r}")
        step = {"step_index": 1, "prose_ref": [1]}
        rows.append(dict(_committed(candidate_id=cid(run, "goB")), prose_ref=1, row_identity=locks[0]["row_identity"]))
        with_step = _review_request(run, rows, {"steps": [step]}, [])
        shown = with_step["steps"][0]["asks"]
        _expect(with_step["locks"][0].get("acted_on") is True and len(shown) == 1 and shown[0].get("form") == "decision"
                and "note" not in shown[0] and shown[0].get("bound_by") == "confirm"
                and [entry.get("text") for entry in shown[0].get("exchange") or []] == ["the lower one"]
                and shown[0].get("decisions") == [{"phrase": "Go", "prose_ref": 1, "cause": "agent_choice",
                                                   "reasoning": "the first Go sits under the title", "pick": cid(run, "goA"),
                                                   "confidence": 0.7, "answer": "pick", "read": False}],
                f"AC-AS10.1(r): _review_request reads a decision-form ask's decisions, got {shown!r}")


def _selftest_decision_seam() -> None:
    """The helper and the forms module agree on the decision form's request and answer: the request ask-open
    writes renders, the form's check binds an answer, _ask_state reads it, and the review shows the lock."""
    import contextlib
    import io

    from author_forms import (ACCEPT_PICK, HELP_LINE, decision_screens, form_paths, render_decision_html,
                              render_review_html, review_screens, submit_reason, write_answer)

    f = _review_fixtures()
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        run, ask = _decision_run(Path(tmp), "seam")
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms())
        paths = form_paths(run, "ask", "ask-0001")
        request = json.loads(paths["request"].read_text(encoding="utf-8"))
        token = paths["token"].read_text(encoding="utf-8").strip()
        screens = decision_screens(run, request)
        page = render_decision_html(request, screens, token)
        first, second = ask["decisions"][0]["rows"]
        _expect(page.count('<section class="decision"') == 1 and f'data-answer="pick" data-row="{first}">{html.escape(ACCEPT_PICK, quote=True)}<' in page
                and f'data-row="{second}"' not in page and page.count("<textarea") == 1 and HELP_LINE in page
                and "1st of 2" in page and "2nd of 2" in page and 'value="typed"' not in page and "step 1 of 1" in page
                and "prose.txt" in page and "the first Go sits under the title" in page and "confidence 0.7" in page
                and "No picture: this screen was read without a device" in page and '<section id="words">' in page,
                "the request ask-open writes renders as the decision form: one box, the agent's pick as a button, the items")
        reason, why, bound = submit_reason(request, {"answers": [{"position": 0, "answer": "pick", "row": second}]})
        _expect(reason == "answer" and bound is None and isinstance(why, str),
                f"AC-FA2.3: a row that is not the agent's pick has no button; it is named in the box, got {reason!r}")
        reason, why, bound = submit_reason(request, {"text": "the lower one"})
        _expect(reason is None and bound == {"kind": "text", "text": "the lower one"},
                f"an answer text the form takes is stored as it is, got {reason!r} {bound!r}")
        write_answer(paths, token, dict(bound, ask_id="ask-0001", turn=1))
        forms = _FakeForms()
        rc, out = _out_of(read_answer, run, "ask-0001", _reading(answers=_picks(second, "the lower one")), start=forms)
        shown = json.loads(form_paths(run, "ask", "ask-0001", 2)["request"].read_text(encoding="utf-8"))
        confirm = render_decision_html(shown, decision_screens(run, shown), "tok")
        _expect(rc == 0 and out.get("outcome") == "confirm" and "Yes, do this" in confirm and "the lower one" in confirm
                and "You mean the second Go." in confirm and "Use this item: “Go”, button, marker 2" in confirm,
                f"the request read-answer writes renders as the confirm form, rc={rc} out={out!r}")
        reason, _why, bound = submit_reason(shown, {"confirm": True})
        _expect(reason is None and bound == {"kind": "confirm"}, f"the confirm form takes Yes, do this, got {reason!r}")
        _submit(run, "ask-0001", bound, turn=2)
        rc, out = _out_of(ask_status, run, "ask-0001")
        rows = _lines(run / "author-steps.jsonl")
        lock = _walk_state(run, rows)["locks"].get((1, "Go"))
        _expect(rc == 0 and out.get("status") == "answered" and out.get("bound_by") == "confirm"
                and lock is not None and lock[0] == "person" and lock[1][1] == "goB",
                f"the confirmed reading is the person's lock, rc={rc} out={out!r} lock={lock!r}")
        review = _review_request(run, rows, {"steps": []}, [])
        shown = render_review_html(review, "token-value", review_screens(run, review))
        _expect(shown.count('<section class="lock"') == 1 and "not acted on: replay does not tap this row" in shown
                and "2nd of 2, chosen" in shown and "1st of 2, not tried, the agent&#x27;s pick" in shown
                and "the lower one" in shown and "confirmed" in shown and '<section id="words">' in shown,
                "the review request the helper builds renders its lock, its exchange and the word table")


def _selftest_one_lock_list() -> None:
    """F11 (second review, item 3): the route, the review and the stamp's IR read which locks stand from one
    list, author_walk.standing_locks over the fold (AC-AS8.2, AC-AS8.3, AC-IB3.6 as amended)."""
    import contextlib
    import io

    from author_stamp import _ir_locks

    f = _review_fixtures()
    twins, elsewhere, cid, then = f["twins"], f["elsewhere"], f["cid"], f["then"]
    go = (1, "Go")

    def keys(locks: list[dict]) -> list[tuple]:
        return [(lock.get("prose_ref"), lock.get("word"), lock.get("source"),
                 (lock.get("row_identity") or [None, None])[1]) for lock in locks]

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        clock = _Clock()
        # Lines the helper writes: the person picks the first Go, the pick fails on its own screen, the person
        # leaves a note, and a trial of the second Go works.
        run, ask = _decision_run(root, "relocked")
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms())
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "pick", "row": cid(run, "goA")}])
        _out_of(ask_status, run, "ask-0001")
        _unpause(run)
        answered = _lines(run / "author-steps.jsonl")
        _expect(keys(_standing_locks(run, answered)) == [(1, "Go", "person", "goA")]
                and _standing_locks(run, answered)[0].get("ask_id") == "ask-0001"
                and _standing_locks(run, answered)[0].get("cited_observe_path") == "sources/observe-0001.xml",
                f"review: a pick stands as the person's lock, with its ask, got {_standing_locks(run, answered)!r}")
        picked = _ir_locks(run, answered)
        record = next(row for row in answered if row.get("phase") == "ask_answer")
        _expect(keys(picked) == [(1, "Go", "person", "goA")]
                and picked[0].get("evidence") == {"ask_id": "ask-0001", "token_sha256": record.get("token_sha256"),
                                                  "answered_at": record.get("answered_at"), "answer_line": 4, "decision": 0},
                f"stamp: a decision-form pick is a person lock in the IR, with the ask id, the token's sha256, the "
                f"answer time and the decision position (AC-AS8.1, AC-IB3.6 as amended), got {picked!r}")
        _expect((1, "go", "person") in _person_locks(run, answered),
                f"route: a decision-form pick covers C2, got {_person_locks(run, answered)!r}")
        clock.sleep(1)
        run_observe(run, 1, xml_text=twins, clock=clock)
        run_act(run, 1, candidate_id=cid(run, "goA"), authored_rung="id", gesture="tap", clock=clock,
                fetch=then(twins, twins), min_polls=1, prose_ref=1, expect="leave", confidence=0.9, reason="the person's pick")
        clock.sleep(20)
        run_observe(run, 1, xml_text=twins, clock=clock)
        failed = _lines(run / "author-steps.jsonl")
        state = _walk_state(run, failed)
        _expect(go not in state["locks"] and state["due"].get(go) == "answer_failed"
                and failed[-1].get("lock_withdrawn") == [{"prose_ref": 1, "word": "Go", "act_line": 6}],
                f"the pick fails on its own screen and its lock is withdrawn, last={failed[-1].get('lock_withdrawn')!r}")
        _expect(not any(ref == 1 and word == "go" for ref, word, _source in _person_locks(run, failed))
                and _standing_locks(run, failed) == [] and _ir_locks(run, failed) == [],
                f"a withdrawn lock stands nowhere: route {_person_locks(run, failed)!r} review "
                f"{_standing_locks(run, failed)!r} ir {_ir_locks(run, failed)!r}")
        again = {"observe_path": "sources/observe-0007.xml", "step_index": 1, "decisions": [{
            "phrase": "Go", "prose_ref": 1, "step_index": 1, "rows": [cid(run, "goA"), cid(run, "goB")],
            "pick": cid(run, "goB"), "reasoning": "the first Go did nothing", "confidence": 0.7}]}
        _out_of(ask_open, run, 1, _ask_file(run, again, "ask-2.json"), start=_FakeForms())
        _bind_decision(run, "ask-0002", [{"position": 0, "answer": "note"}])
        _out_of(ask_status, run, "ask-0002")
        _unpause(run)  # the second ask pauses again, so it adds a pause line of its own
        clock.sleep(1)
        run_observe(run, 1, xml_text=twins, clock=clock)
        run_act(run, 1, candidate_id=cid(run, "goB"), authored_rung="id", gesture="tap", clock=clock,
                fetch=then(twins, elsewhere), min_polls=1, prose_ref=1, expect="leave", confidence=0.9, reason="the other Go")
        clock.sleep(1)
        run_observe(run, 2, xml_text=elsewhere, clock=clock)
        rows = _lines(run / "author-steps.jsonl")
        _expect(_walk_state(run, rows)["locks"].get(go, (None,))[0] == "trial", "the second Go locks by its trial")
        standing = _standing_locks(run, rows)
        _expect(keys(standing) == [(1, "Go", "trial", "goB")] and standing[0].get("line") == 13
                and standing[0].get("act_line") == 12,
                f"review: a word whose lock was withdrawn and that then locked again shows its standing lock, got {standing!r}")
        _locks, opened, _screens = _review_locks(run, rows)
        _expect([lock.get("word") for lock in _locks] == ["Go"] and opened == [],
                f"review: that word is not listed as a word with no lock, locks={_locks!r} opened={opened!r}")
        ir = _ir_locks(run, rows)
        _expect(keys(ir) == [(1, "Go", "trial", "goB")] and ir[0].get("evidence") == {"act_line": 12, "observe_line": 13},
                f"stamp: the IR names only the later row, got {ir!r}")
        _expect((1, "go", "trial") in _person_locks(run, rows), f"route: the later lock covers C2, got {_person_locks(run, rows)!r}")
        # A wrong_tap answer withdraws a trial lock. The answer line is in the shape _answer_record writes.
        wrong = rows + [
            {"phase": "ask", "form": "decision", "ask_id": "ask-0003", "observe_path": "sources/observe-0013.xml", "step_index": 2,
             "late": False, "decisions": [{"phrase": "Welcome", "word": "Welcome", "prose_ref": "E", "step_index": 2, "rows": [],
                                           "pick": None, "cited_observe_path": "sources/observe-0013.xml"}]},
            {"phase": "ask_answer", "ask_id": "ask-0003", "answered_at": "2026-12-03T12:01:00Z", "token_sha256": "0" * 64,
             "answers": [{"position": 0, "answer": "wrong_tap", "row": None}], "act_line": 12,
             "lock_withdrawn": [{"prose_ref": 1, "word": "Go", "act_line": 12}]},
        ]
        _expect(go not in _walk_state(run, wrong)["locks"], "the fold withdraws the trial lock on a wrong_tap answer")
        _expect(not any(ref == 1 and word == "go" for ref, word, _source in _person_locks(run, wrong)),
                f"route: the only lock of a word is withdrawn, so C2 is not covered, got {_person_locks(run, wrong)!r}")
        _expect(_ir_locks(run, wrong) == [] and _standing_locks(run, wrong) == [],
                f"stamp and review: a lock a wrong_tap withdrew is not standing, ir={_ir_locks(run, wrong)!r}")

        # Route, over the route selftest's fixture lines: a withdrawn lock leaves C2 uncovered, and a pick covers it.
        def conditions(folder: Path) -> list[tuple]:
            route = _route_of(folder, None)
            return [(item.get("step_index"), item.get("condition")) for item in route["uncertain"]] + \
                [(item.get("step_index"), "C2") for item in route["open_words"]]

        other = f["screen"](f["node"]("other", "Other", 16))
        plan = [{"step_index": 1, "prose_ref": [1], "prose_targets": [{"phrase": "Go", "on": "own"}]}]
        gone = root / "gone"
        gone.mkdir()
        own = _observed(gone, 1, other, "observe-0001.xml")
        own["lock"] = [{"prose_ref": 1, "word": "Go", "source": "trial", "row_identity": ["Button", "other", "Other", 0]}]
        late = _observed(gone, 1, other, "observe-0003.xml")
        late.update({"act_line": 2, "trial_result": "failed", "lock_withdrawn": [{"prose_ref": 1, "word": "Go", "act_line": 2}]})
        # The act whose lock was withdrawn is a detour. The step's act is the later one, and no lock covers its word.
        _sealable(gone, [own, _committed(prose_ref=1, candidate_id="c1"), late,
                         _observed(gone, 2, other, "observe-0004.xml"), _committed(2, prose_ref=1, candidate_id="c1")],
                  [dict(plan[0], step_index=2)], prose='1. Tap "Go".\n')
        _expect((2, "C2") in conditions(gone), f"route: a withdrawn lock does not cover C2, got {conditions(gone)!r}")
        chosen = root / "chosen"
        chosen.mkdir()
        _sealable(chosen, [
            _observed(chosen, 1, other, "observe-0001.xml"),
            {"phase": "ask", "form": "decision", "ask_id": "ask-0001", "observe_path": "sources/observe-0001.xml", "step_index": 1,
             "late": False, "decisions": [{"phrase": "Go", "word": "Go", "prose_ref": 1, "step_index": 1, "rows": [], "pick": None,
                                           "cited_observe_path": "sources/observe-0001.xml"}]},
            {"phase": "ask_answer", "ask_id": "ask-0001", "answered_at": "2026-12-03T12:00:30Z", "token_sha256": "0" * 64,
             "note": "", "answers": [{"position": 0, "answer": "pick", "row": ["XCUIElementTypeButton", "other", "Other", 0]}]},
            _committed(prose_ref=1, candidate_id="c1"),
        ], plan, prose='1. Tap "Go".\n')
        _expect((1, "C2") not in conditions(chosen), f"route: a decision-form pick covers C2, got {conditions(chosen)!r}")

        # finalize, AC-IB1.7: a person's pick of the last step's anchor row confirms it, acted on or not; a
        # withdrawn person lock confirms nothing.
        def unproven(name: str, extra: list[dict]) -> object:
            folder = root / name
            folder.mkdir()
            _sealable(folder, [_observed(folder, 1, _AA60_SIGN_IN, "observe-0001.xml"),
                               _committed(settle_outcome="departed", prose_ref=1),
                               _observed(folder, 2, _AA60_SITE, "observe-0002.xml"), *extra],
                      [{"step_index": 1, "arrival_query": "site-title-button", "prose_ref": [1]}], prose="1. Sign in.\n")
            _finalize_out(folder, ledger=root / f"{name}.jsonl")
            return json.loads((folder / "author-meta.json").read_text(encoding="utf-8")).get("terminal_anchor_unproven")

        site = ["XCUIElementTypeButton", "site-title-button", "LDATm Localhost Test Site", 0]
        asked = {"phase": "ask", "form": "decision", "ask_id": "ask-0001", "observe_path": "sources/observe-0002.xml",
                 "step_index": 2, "late": False, "decisions": [{"phrase": "My Site", "word": "My Site", "prose_ref": "E",
                                                                "step_index": 2, "rows": [], "pick": None,
                                                                "cited_observe_path": "sources/observe-0002.xml"}]}
        told = {"phase": "ask_answer", "ask_id": "ask-0001", "answered_at": "2026-12-03T12:00:30Z", "token_sha256": "0" * 64,
                "note": "", "answers": [{"position": 0, "answer": "pick", "row": site}]}
        _expect(unproven("anchor-open", []) is True, "with no lock the last step's anchor is unproven")
        _expect(unproven("anchor-picked", [asked, told]) is not True,
                "finalize: a person's pick of the anchor row confirms it without an act (AC-IB1.7)")
        # The pick's own act fails, and its judging line withdraws the person's lock: finalize reads its
        # confirmed rows from _walk_locks, where that lock no longer stands.
        folder = root / "anchor-withdrawn"
        folder.mkdir()
        lines = [_observed(folder, 2, _AA60_SITE, "observe-0001.xml"), asked, told,
                 _committed(2, prose_ref=1, candidate_id="c9", trial_for=["E", "My Site"], row_identity=site),
                 {"phase": "observe", "step_index": 2, "act_line": 4, "trial_result": "failed",
                  "lock_withdrawn": [{"prose_ref": "E", "word": "My Site", "act_line": 4}]}]
        _expect([lock["source"] for lock in _walk_locks(folder, lines[:3])] == ["person"]
                and _walk_locks(folder, lines) == [],
                f"finalize: a withdrawn person lock confirms no anchor, got {_walk_locks(folder, lines)!r}")


def _selftest_failed_then_settled() -> None:
    """F16 (second review, item 5's open question): finalize does reach the review item for a word whose
    trials failed and that holds no lock (AC-AS8.3, AC-IB6.1 R2 as amended). The word is not open at
    finalize when a later act of its step saw exactly one candidate for it: the walk settles it there, so
    uncertain_step does not refuse first. Every line is the helper's own."""
    import contextlib
    import io

    from author_stamp import stamp as stamp_run

    f = _review_fixtures()
    screen, node = f["screen"], f["node"]
    screens = {
        "two": screen(node("moreA", "More", 16), node("moreB", "More", 120), node("goA", "Go", 224)),
        "one": screen(node("moreB", "More", 120), node("goA", "Go", 224)),
        "welcome": screen(node("welcome", "Welcome", 16, "StaticText")),
    }
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        run = root / "failed-then-settled"
        run.mkdir()
        prose = run / "prose.md"
        prose.write_text('1. Tap "More", then tap "Go".\n\nExpected\nThe "Welcome" screen opens.\n', encoding="utf-8")
        intake = {
            "run_id": "failed-then-settled", "test_source": {"kind": "prose", "path": str(prose)},
            "target": {"platform": "ios", "device_name": "iPhone 16", "platform_version": "18.0", "udid": "SIM-UDID-1",
                       "app_path": "/tmp/fixture/App.app", "appium_url": "http://127.0.0.1:4723",
                       "build": {"tree_sha256": "a" * 64}},
            "provision": {"status": "ready", "session_id": "provision-dead"},
            "credentials": {"env_path": str(run / "missing.env"), "keys_present": []},
        }
        (run / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
        (run / "intake-approved.sha256").write_text(approved_intake_sha256(intake) + "\n", encoding="utf-8")
        device = _FakeDevice(screens, "two", {("one", "goA"): "welcome"})
        sid = device.boot({}, "")
        clock = _Clock()

        def see(step: int) -> dict:
            run_observe(run, step, xml_text=device.fetch_source(sid), clock=clock)
            return _lines(run / "author-steps.jsonl")[-1]

        def tap(step: int, candidate: str, reason: str) -> int:
            return run_act(run, step, candidate_id=candidate, authored_rung="id", gesture="tap", transport=device,
                           fetch=lambda: device.fetch_source(sid), clock=clock, prose_ref=1, expect="leave",
                           confidence=0.9, reason=reason)

        first = {row.get("node_id"): row.get("candidate_id") for row in see(1)["candidates"]}
        tap(1, first["moreA"], "the first More")
        clock.sleep(20)
        failed = see(1)
        _expect(failed.get("trial_result") == "failed" and failed.get("act_line") == 2 and not failed.get("lock"),
                f"the first More's trial fails at its deadline, line={failed!r}")
        device.at = "one"
        second = {row.get("node_id"): row.get("candidate_id") for row in see(1)["candidates"]}
        tap(1, second["goA"], "the Go button")
        clock.sleep(1)
        see(2)
        rows = _lines(run / "author-steps.jsonl")
        state = _walk_state(run, rows)
        _expect((1, "More") not in state["locks"] and (1, "More") in state["settled"] and state["failed"].get((1, "More")),
                f"More holds a failed trial, no lock, and is settled: locks={state['locks']!r} settled={state['settled']!r}")
        (run / "author-plan.json").write_text(json.dumps({"steps": [
            {"step_index": 1, "prose": 'Tap "More", then tap "Go".', "candidate_id": second["goA"], "authored_rung": "id",
             "prose_ref": [1, "E"], "arrival_query": "welcome",
             "prose_targets": [{"phrase": "More", "on": "own"}, {"phrase": "Go", "on": "own"},
                               {"phrase": "Welcome", "on": "after"}]},
        ]}) + "\n", encoding="utf-8")
        (run / "author-meta.json").write_text(json.dumps({"status": "draft", "script_path": "flow.py"}) + "\n", encoding="utf-8")
        stamped = stamp_run(run)
        rc, out = _finalize_out(run, ledger=root / "ledger.jsonl")
        items = [(item.get("trigger"), item.get("summary")) for item in out.get("items") or []]
        _expect(stamped == 0 and rc == PAUSED_EXIT and out.get("result") == "awaiting_review"
                and ("R2", "failed trials of 'More' on prose 1 ended with no lock") in items,
                f"F16: finalize ends awaiting_review with the R2 for the word's failed trials, stamp={stamped} rc={rc} out={out!r}")
        request = next(row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "review_request")
        _expect(isinstance(request, dict), "the review request is on the log")


def _wave3_run(root: Path, name: str, key_fails: bool = False) -> dict:
    """AS65 to AS68: an AA60-like walk on a fake device, read live, so each observe has a picture and a
    rebuild can be tried. Step 3 types literal text that no plan holds, so no rebuild can run (AC-AS6.12).
    "Continue" locks by a trial that left the sign-in screen, and "My Site" pends under E. With
    ``key_fails`` the keyboard's "Continue" key is tried first and does nothing, so the button is the
    word's last tappable candidate."""
    from author_stamp import _AA60_LIKE

    screens = {"sign-in": _aa60_like_sign_in(), "site": AA60_SITE_XML, "posts": _POSTS_XML,
               "lost": _review_fixtures()["elsewhere"]}
    moves = {("sign-in", "continueButton"): "site", ("sign-in", "continueKey"): "posts",
             ("site", "site-title-button"): "posts", ("posts", "posts-back-button"): "lost"}
    if key_fails:
        del moves[("sign-in", "continueKey")]
    (root / "toolchains" / "appium" / "wda-derived").mkdir(parents=True, exist_ok=True)
    run = root / "runs" / name
    run.mkdir(parents=True)
    prose = run / "prose.md"
    prose.write_text(_AA60_LIKE, encoding="utf-8")
    intake = {
        "run_id": name, "test_source": {"kind": "prose", "path": str(prose)},
        "target": {"platform": "ios", "device_name": "iPhone 16", "platform_version": "18.0", "udid": "SIM-UDID-1",
                   "app_path": "/tmp/fixture/WordPress.app", "appium_url": "http://127.0.0.1:4723",
                   "build": {"tree_sha256": "a" * 64}},
        "provision": {"status": "ready", "session_id": "provision-dead"},
        "credentials": {"env_path": str(run / "missing.env"), "keys_present": []},
    }
    (run / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
    (run / "intake-approved.sha256").write_text(approved_intake_sha256(intake) + "\n", encoding="utf-8")
    device = _FakeDevice(screens, "sign-in", moves)
    device.alive.add("s")
    (run / "author-session.json").write_text(json.dumps({"session_id": "s", "appium_url": "http://127.0.0.1:4723"}) + "\n",
                                             encoding="utf-8")
    clock = _Clock()

    def lines() -> list[dict]:
        return _lines(run / "author-steps.jsonl")

    def see(step: int) -> int:
        return run_observe(run, step, transport=device, clock=clock)

    def node(name_: str) -> str:
        observe = [row for row in lines() if row.get("phase") == "observe"][-1]
        return next(row["candidate_id"] for row in observe["candidates"] if row.get("node_id") == name_)

    def act(step: int, name_: str, gesture: str = "tap", **kwargs) -> int:
        return run_act(run, step, candidate_id=node(name_), authored_rung="id", gesture=gesture, transport=device,
                       clock=clock, min_polls=1, **kwargs)

    def state() -> dict:
        return _walk_state(run, lines())

    # The observe an act is chosen from carries that act's step_index (CQ-AS77).
    see(0)
    act(0, "usernameField", "type", text="hello-literal", prose_ref=3, confidence=0.9, reason="the name field")
    see(1)
    if key_fails:
        act(1, "continueKey", prose_ref=6, expect="leave", confidence=0.9, reason="the keyboard's Continue key")
        see(1)
    act(1, "continueButton", prose_ref=6, expect="leave", confidence=0.9, reason="the Continue button")
    see(1)
    arrived = lines()[-1]
    phases = ["observe", "act", "observe"] + ["act", "observe"] * (2 if key_fails else 1)
    _expect([row.get("phase") for row in lines()] == phases
            and any(item.get("word") == "Continue" and item.get("source") == "trial" for item in arrived.get("lock") or [])
            and ["E", "My Site"] in ((arrived.get("latches") or {}).get("arrival_pending") or [])
            and arrived.get("screenshot") == f"sources/observe-{len(phases):04d}.png",
            f"the Wave 3 walk starts with Continue locked by a trial and My Site pending under E, got {arrived!r}")
    return {"run": run, "device": device, "clock": clock, "lines": lines, "see": see, "node": node, "act": act,
            "state": state, "screens": screens}


def _lose_device(w: dict) -> dict:
    """A probe finds "My Site" and leaves the site screen; its return tap lands on another screen; the next
    observe's return check fails and no rebuild can run. Returns that observe's line."""
    w["act"](1, "site-title-button", helper="probe", probe_for=["E", "My Site"], confidence=0.9, reason="open the next screen")
    w["see"](1)
    w["act"](1, "posts-back-button", helper="return")
    rc = w["see"](1)
    lost = w["lines"]()[-1]
    _expect(rc == 0 and lost.get("return_check") == "failed" and lost.get("rebuild") == "not_started"
            and lost.get("rebuild_detail") == "rebuild_text_unknown" and lost.get("ask_due_set") == "device"
            and w["device"].boots == [] and w["device"].at == "lost",
            f"AC-AS4.2(b), AC-AS6.12(c): a return tap that misses, with no rebuild, sets the device's ask_due, got {lost!r}")
    return lost


def _device_ask(w: dict, phrase: str, prose_ref) -> dict:
    """The agent's device ask on the latest observe: the detour's word, no rows, no pick (AC-AS6.2(d))."""
    latest = [row for row in w["lines"]() if row.get("phase") == "observe"][-1]
    return {"observe_path": latest["page_source_path"], "step_index": latest["step_index"], "decisions": [{
        "phrase": phrase, "prose_ref": prose_ref, "step_index": latest["step_index"], "rows": [], "pick": None,
        "confidence": None, "reasoning": "the return tap did not bring the screen back"}]}


def _selftest_device_ask() -> None:
    """AS65 (AC-AS6.13(a) to (c)): the device's decision, from the helper's own lines: ask_open takes it and
    it is never late; its form shows the detour's start screenshot and offers back and stop only; back binds
    nothing and keeps the lock."""
    import base64
    import contextlib
    import io

    from author_forms import decision_screens, form_paths, render_decision_html

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        w = _wave3_run(Path(tmp) / "subjects", "device-ask")
        run = w["run"]
        _lose_device(w)
        before = w["state"]()
        locks = dict(before["locks"])
        _expect(before["due"].get("device") == "device_off_path" and before["off_path"][0] == 5
                and locks.get(("E", "My Site"), ("",))[0] == "probe" and locks.get((6, "Continue"), ("",))[0] == "trial",
                f"the device is lost on a detour that started on line 5, and its word holds a lock, got {before['off_path']!r}")
        ask = _device_ask(w, "My Site", "E")
        forms = _FakeForms()
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, ask), start=forms, transport=w["device"])
        record = w["lines"]()[-2]
        decision = (record.get("decisions") or [{}])[0]
        _expect(rc == 0 and out.get("status") == "pending" and forms.started == [("ask", "ask-0001")]
                and record.get("phase") == "ask" and record.get("late") is False
                and decision.get("cause") == "device_off_path" and decision.get("trigger") == "T5"
                and decision.get("cited_observe_path") == "sources/observe-0005.xml" and decision.get("word") == "My Site",
                f"AC-AS6.13(a): ask_open takes the device's decision, and it is never late, rc={rc} out={out!r} record={record!r}")
        request = json.loads(form_paths(run, "ask", "ask-0001")["request"].read_text(encoding="utf-8"))
        shown = request["decisions"][0]
        _expect(shown.get("device") is True and shown.get("candidates") == [] and shown.get("probed") == []
                and shown.get("offered") == [["back", None], ["stop", None]],
                f"AC-AS6.13(c): the device's decision offers back and stop only, and names no row, got {shown!r}")
        _expect(request["screens"].get("sources/observe-0005.xml") == {"screenshot": "sources/observe-0005.png",
                                                                       "screenshot_reason": None}
                and request.get("rebuild_can_run") is False,
                f"AC-AS6.13(b): the request names the detour's start screenshot and promises no rebuild, got {request['screens']!r}")
        _expect(any("My Site" in step and "to look for it: it was found" in step for step in request.get("reproduce") or []),
                f"AC-AS6.13(b), AC-AS7.4: the steps to reproduce hold the detour's own probe, got {request.get('reproduce')!r}")
        page = render_decision_html(request, decision_screens(run, request), "tok")
        start_png = base64.b64encode((run / "sources" / "observe-0005.png").read_bytes()).decode("ascii")
        _expect(page.count("<img") == 1 and start_png in page and 'data-answer="back"' in page and "data-row" not in page,
                "AC-AS6.13(b): the form the helper's request renders shows the detour's start screenshot")

        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "back"}])
        rc, out = _out_of(ask_status, run, "ask-0001")
        answer = w["lines"]()[-1]
        after = w["state"]()
        _expect(rc == 0 and out.get("status") == "answered" and answer.get("phase") == "ask_answer"
                and answer.get("answers") == [{"position": 0, "answer": "back", "row": None}]
                and "lock_withdrawn" not in answer and "lock" not in answer and "ask_due_set" not in answer,
                f"AC-AS6.13(c): back is recorded as it is, rc={rc} out={out!r} answer={answer!r}")
        _expect(after["locks"] == locks and after["due"].get("device") == "device_off_path" and after["off_path"] is not None,
                f"AC-AS6.13(c): back binds nothing and changes no lock; the device stays due until the resume check "
                f"passes, got locks={after['locks']!r} due={after['due']!r}")


def _resumes(run: Path) -> list[dict]:
    return [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "resume"]


def _selftest_back_resume() -> None:
    """AS66 (AC-AS6.13(d), AC-AS6.11(a), (d), (e); Table R5 back, end to end): a resume after back passes only
    on the detour's start row set, with no rebuild; a pass clears the device's ask_due and off_path, and an
    act is accepted again; on another screen the run stays paused."""
    import contextlib
    import io

    from author_walk import step_acts

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        w = _wave3_run(Path(tmp) / "subjects", "back-resume")
        run, device, clock = w["run"], w["device"], w["clock"]
        _lose_device(w)
        _out_of(ask_open, run, 1, _ask_file(run, _device_ask(w, "My Site", "E")), start=_FakeForms(), transport=device)
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "back"}])
        taps = list(device.taps)

        # The person answered back, yet the device is still where the return tap left it.
        global _rebuild
        real, rebuilds = _rebuild, []

        def watched(*args, **kwargs):
            rebuilds.append(args)
            return real(*args, **kwargs)

        _rebuild = watched
        try:
            rc, out = _out_of(resume, run, transport=device, clock=clock)
        finally:
            _rebuild = real
        _expect(rebuilds == [], "F40, AC-AS6.11(d): a failed back check calls no rebuild, also where none could run")
        last = (_resumes(run) or [{}])[-1]
        paused = json.loads((run / PAUSE_STATE).read_text(encoding="utf-8")) if (run / PAUSE_STATE).exists() else {}
        state = w["state"]()
        _expect(rc == PAUSED_EXIT and out.get("reason") == "resume_blocked: screen_mismatch" and last.get("result") == "blocked"
                and last.get("anchor") == {"row_set": "sources/observe-0005.xml"} and last.get("return_check") == "failed"
                and "detail" not in last and paused.get("resume_blocked") == "screen_mismatch",
                f"AC-AS6.13(d), AC-AS6.11(e): after back, a resume on the screen the device was lost on stays paused, "
                f"checked against the detour's start observe, rc={rc} out={out!r} last={last!r}")
        _expect(len(device.boots) == 1 and device.taps == taps and last.get("setup") is None
                and state["due"].get("device") == "device_off_path" and state["off_path"] is not None,
                f"AC-AS6.11(d): after back the resume runs no rebuild (it would record rebuild_text_unknown here), "
                f"and a failed check clears nothing, boots={len(device.boots)} taps={device.taps!r} due={state['due']!r}")

        # Another screen that is not the detour's start: the same check, the same result.
        device.at = "posts"
        rc, out = _out_of(resume, run, transport=device, clock=clock)
        last = _resumes(run)[-1]
        _expect(rc == PAUSED_EXIT and last.get("result") == "blocked" and last.get("return_check") == "failed"
                and "detail" not in last and len(_resumes(run)) == 2 and len(device.boots) == 1 and device.taps == taps,
                f"AC-AS6.11(e): each later resume runs the same check, rc={rc} out={out!r} last={last!r}")

        # F40, AC-AS6.11(c): the detour's start observe cannot be read, so nothing can match it. The run stays
        # paused, though the device is back on that screen.
        device.at = "site"
        start = run / "sources/observe-0005.xml"
        kept = start.read_bytes()
        for name, content in (("not XML", b"not a page source"), ("missing", None)):
            start.write_bytes(content) if content is not None else start.unlink()
            _expect(_anchor_holds(run, w["lines"](), {"row_set": "sources/observe-0005.xml"}, device.screens["site"]) is False,
                    f"AC-AS6.11(c): no row-set check passes against a cited observe that is {name}")
            rc, out = _out_of(resume, run, transport=device, clock=clock)
            _expect(rc == PAUSED_EXIT and _resumes(run)[-1].get("return_check") == "failed" and (run / PAUSE_STATE).exists(),
                    f"AC-AS6.11(c): with the start observe {name}, back does not pass, rc={rc} out={out!r} last={_resumes(run)[-1]!r}")
        start.write_bytes(kept)

        # The detour's start screen: the check passes, and the device's ask_due and off_path clear.
        device.at = "site"
        rc, out = _out_of(resume, run, transport=device, clock=clock)
        last = _resumes(run)[-1]
        state = w["state"]()
        _expect(rc == 0 and out.get("resume") == "matched" and last.get("result") == "matched"
                and last.get("anchor") == {"row_set": "sources/observe-0005.xml"} and last.get("return_check") == "passed"
                and "detail" not in last and not (run / PAUSE_STATE).exists() and len(device.boots) == 1 and device.taps == taps,
                f"AC-AS6.13(d): a resume after back passes on the detour's start row set, with no rebuild, "
                f"rc={rc} out={out!r} last={last!r}")
        _expect("device" not in state["due"] and state["off_path"] is None and state["seen"] is None
                and dict(state["locks"]).get(("E", "My Site"), ("",))[0] == "probe"
                and dict(state["locks"]).get((6, "Continue"), ("",))[0] == "trial",
                f"Table R5 back: a passing check clears the device's ask_due and off_path and changes no lock, "
                f"got due={state['due']!r} off_path={state['off_path']!r} seen={state['seen']!r}")
        _expect([row.get("candidate_id") is not None and row.get("helper") for row in step_acts(w["lines"]())] == [None, None],
                f"the probe and its return tap stay a closed detour: the steps' acts are the two before it, "
                f"got {[(row.get('helper'), row.get('gesture')) for row in step_acts(w['lines']())]!r}")

        # Then an act is accepted: no device_off_path and no off_path refusal is left.
        rc = w["see"](1)
        seen = w["lines"]()[-1]
        _expect(rc == 0 and "return_check" not in seen and "rebuild" not in seen and "ask_due_set" not in seen,
                f"after a passed back, the next observe runs no return check, got {seen!r}")
        before = len(w["lines"]())
        rc = w["act"](1, "site-title-button", prose_ref=6, confidence=0.9, reason="the walk goes on")
        row = w["lines"]()[-1]
        _expect(rc == 0 and len(w["lines"]()) == before + 1 and row.get("phase") == "act" and row.get("committed") is True,
                f"AC-AS6.13(d): after the resume check passes an act is accepted, rc={rc} row={row!r}")


def _my_site_ask(w: dict) -> dict:
    """The agent's ask for the Expected block's "My Site" on step 6's arrival observe: no row shows it."""
    latest = [row for row in w["lines"]() if row.get("phase") == "observe"][-1]
    return {"observe_path": latest["page_source_path"], "step_index": 1, "decisions": [{
        "phrase": "My Site", "prose_ref": "E", "step_index": 1, "rows": [], "pick": None, "confidence": None,
        "reasoning": "no item on this screen reads My Site"}]}


def _selftest_wrong_tap() -> None:
    """AS67 (Table R5 wrong_tap end to end, AC-AS8.8, CQ-AS119), from the helper's own lines: the answer's
    record withdraws the leave lock by act_line; the walk is on a detour from that act's observe; the device
    ask that follows is answered back; then the keyboard's "Continue" key is accepted as a trial. stamp,
    the IR and a rebuild hold the withdrawn act nowhere."""
    import contextlib
    import io

    from author_forms import form_paths
    from author_stamp import stamp as stamp_run
    from author_walk import refusal, step_acts

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp) / "subjects"
        w = _wave3_run(root, "wrong-tap")
        run, device, clock = w["run"], w["device"], w["clock"]
        button = w["lines"]()[3]
        _expect(button.get("phase") == "act" and button.get("trial_for") == [6, "Continue"],
                f"line 4 is the Continue button's trial, got {button!r}")

        # The ask for "My Site" offers wrong_tap: step 6's last leave act holds a lock with source trial.
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, _my_site_ask(w)), start=_FakeForms(), transport=device)
        request = json.loads(form_paths(run, "ask", "ask-0001")["request"].read_text(encoding="utf-8"))
        _expect(rc == 0 and ["wrong_tap", None] in request["decisions"][0].get("offered", []),
                f"Table R5: the arrival word's decision offers wrong_tap, rc={rc} out={out!r} "
                f"offered={request['decisions'][0].get('offered')!r}")
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "wrong_tap"}])
        rc, out = _out_of(ask_status, run, "ask-0001")
        answer = w["lines"]()[-1]
        _expect(rc == 0 and out.get("status") == "answered" and answer.get("phase") == "ask_answer"
                and answer.get("lock_withdrawn") == [{"prose_ref": 6, "word": "Continue", "act_line": 4}]
                and answer.get("act_line") == 4 and "ask_due_set" not in answer,
                f"CQ-AS119: the ask_answer record holds lock_withdrawn with the act's line, rc={rc} answer={answer!r}")
        state = w["state"]()
        rid = tuple(button.get("row_identity") or ())
        _expect((6, "Continue") not in state["locks"] and rid in state["failed"].get((6, "Continue"), ())
                and state["off_path"] == (3, False, (6, "Continue")) and ("E", "My Site") not in state["arrival_pending"]
                and not state["due"] and state["seen"] is None,
                f"Table R5: the lock is a failed trial, off_path is set from that act's observe, and the arrival word "
                f"is no longer pending, got locks={state['locks']!r} failed={state['failed']!r} off_path={state['off_path']!r} "
                f"pending={state['arrival_pending']!r} due={state['due']!r}")
        _expect([row.get("gesture") for row in step_acts(w["lines"]())] == ["type"],
                f"the withdrawn act is a detour by act_line: the steps' acts are {step_acts(w['lines']())!r}")
        fresh = dict(state, seen={"step_index": 1, "line": 5})
        call = {"call": "act", "prose_ref": 6, "row": rid, "gesture": "tap", "expect": "leave", "confidence": 0.9}
        _expect((refusal(state, call) or ("",))[0] == "stale_observe" and (refusal(fresh, call) or ("",))[0] == "off_path",
                f"Table R1: after a wrong_tap answer an act is refused, stale_observe first and off_path under it, "
                f"got {refusal(state, call)!r} and {refusal(fresh, call)!r}")

        # The person left the app on the asked screen: the resume check is the ask's own, as when it paused.
        rc, out = _out_of(resume, run, transport=device, clock=clock)
        last = (_resumes(run) or [{}])[-1]
        _expect(rc == 0 and out.get("resume") == "matched" and last.get("anchor") == {"row_set": "sources/observe-0005.xml"}
                and "return_check" not in last and device.at == "site",
                f"AC-AS6.11(a): after wrong_tap the resume checks the asked screen, rc={rc} out={out!r} last={last!r}")
        before = len(w["lines"]())
        rc = w["act"](1, "site-title-button", prose_ref=6, confidence=0.9, reason="go on")
        refused = w["lines"]()[-1]
        _expect(rc == 2 and len(w["lines"]()) == before + 1 and refused.get("phase") == "refusal"
                and refused.get("cause") == "stale_observe" and refused.get("next") == "observe",
                f"after a wrong_tap answer the next act is refused, and no act row is written, rc={rc} got {refused!r}")

        # The observe's return check fails, and no rebuild can run: step 3 typed literal text (AC-AS6.12).
        setup, committed, reason = _rebuild_items(run, w["lines"]())
        _expect(reason is None and [item.get("gesture") for item in committed] == ["type"],
                f"AC-AS8.8: a rebuild holds the steps' acts only, never the withdrawn tap, got {committed!r} reason={reason!r}")
        rc = w["see"](1)
        lost = w["lines"]()[-1]
        _expect(rc == 0 and lost.get("return_check") == "failed" and lost.get("rebuild") == "not_started"
                and lost.get("rebuild_detail") == "rebuild_text_unknown" and lost.get("ask_due_set") == "device"
                and device.taps == ["usernameField", "continueButton"],
                f"AC-AS4.2(b): the return check fails against the withdrawn act's observe and the device's ask_due "
                f"is set, got {lost!r}")
        w["act"](1, "site-title-button", prose_ref=6, confidence=0.9, reason="go on")
        _expect(w["lines"]()[-1].get("cause") == "device_off_path",
                f"with the device lost, an act is refused device_off_path, got {w['lines']()[-1]!r}")

        # The device ask names the detour's word, and is cited on the withdrawn act's observe.
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, _device_ask(w, "Continue", 6), "ask-2.json"), start=_FakeForms(),
                          transport=device)
        record = w["lines"]()[-2]
        decision = (record.get("decisions") or [{}])[0]
        _expect(rc == 0 and decision.get("cause") == "device_off_path" and decision.get("word") == "Continue"
                and decision.get("cited_observe_path") == "sources/observe-0003.xml",
                f"AC-AS6.13: the device ask after a wrong_tap cites the withdrawn act's observe, rc={rc} out={out!r} "
                f"record={record!r}")
        request = json.loads(form_paths(run, "ask", "ask-0002")["request"].read_text(encoding="utf-8"))
        _expect(len(request.get("reproduce") or []) == 1 and "a person said it was the wrong tap" in request["reproduce"][0]
                and "sources/observe-0003.xml" in request.get("screens", {}),
                f"AC-AS6.13(b), AC-AS7.4: the device ask shows the sign-in screen and tells the withdrawn tap as a wrong "
                f"tap, never as a lock, got {request.get('reproduce')!r}")
        _bind_decision(run, "ask-0002", [{"position": 0, "answer": "back"}])
        _out_of(ask_status, run, "ask-0002")
        rc, out = _out_of(resume, run, transport=device, clock=clock)
        _expect(rc == PAUSED_EXIT and _resumes(run)[-1].get("return_check") == "failed",
                f"the person answered back with the app still signed in: the run stays paused, rc={rc} out={out!r}")
        device.at = "sign-in"
        rc, out = _out_of(resume, run, transport=device, clock=clock)
        last = _resumes(run)[-1]
        _expect(rc == 0 and last.get("anchor") == {"row_set": "sources/observe-0003.xml"} and last.get("return_check") == "passed"
                and w["state"]()["off_path"] is None and not w["state"]()["due"],
                f"AC-AS6.13(d): back on the sign-in screen the resume check passes, rc={rc} out={out!r} last={last!r}")

        # The keyboard's "Continue" key is accepted as a trial; the button, a failed trial, is not tried again.
        w["see"](1)
        w["act"](1, "continueButton", prose_ref=6, expect="leave", confidence=0.9, reason="the Continue button")
        _expect(w["lines"]()[-1].get("cause") == "trial_repeat",
                f"the withdrawn row is barred as a failed trial, got {w['lines']()[-1]!r}")
        rc = w["act"](1, "continueKey", prose_ref=6, expect="leave", confidence=0.9, reason="the keyboard's Continue key")
        key = w["lines"]()[-1]
        key_line = len(w["lines"]())
        _expect(rc == 0 and key.get("phase") == "act" and key.get("committed") is True and key.get("trial_for") == [6, "Continue"]
                and device.at == "posts",
                f"Table R5, section 11: after back, the keyboard's Continue key is accepted as a trial, rc={rc} got {key!r}")
        rc = w["see"](1)
        arrived = w["lines"]()[-1]
        state = w["state"]()
        _expect(rc == 0 and state["locks"].get((6, "Continue"), ("", None))[:2] == ("trial", tuple(key.get("row_identity") or ()))
                and ("E", "My Site") not in state["arrival_pending"] and not state["due"] and state["off_path"] is None,
                f"the key's trial locks Continue, and the Expected block's word is shown, got {arrived!r}")

        # AC-AS8.8: stamp drops the withdrawn act by act_line: one act per step index, and the IR names the key only.
        (run / "author-plan.json").write_text(json.dumps({"steps": [
            {"step_index": 0, "prose": "Type the name.", "candidate_id": w["lines"]()[1].get("candidate_id"),
             "authored_rung": "id", "text": "hello-literal", "prose_ref": [1, 2, 3], "prose_targets": []},
            {"step_index": 1, "prose": 'Tap "Continue".', "candidate_id": key.get("candidate_id"), "authored_rung": "id",
             "prose_ref": [4, 5, 6, "E"], "arrival_query": "posts-back-button", "prose_targets": [
                 {"phrase": "Continue", "on": "own"}, {"phrase": "Log In", "on": "own"}, {"phrase": "My Site", "on": "after"}]},
        ]}) + "\n", encoding="utf-8")
        (run / "author-meta.json").write_text(json.dumps({"status": "draft", "script_path": "flow.py"}) + "\n", encoding="utf-8")
        stamped, said = _out_of(stamp_run, run)
        ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8")) if stamped == 0 else {}
        taps = [step for step in ir.get("steps") or [] if step.get("gesture") == "tap"]
        named = [lock for lock in ir.get("locks") or [] if lock.get("word") == "Continue"]
        _expect(stamped == 0 and len(ir.get("steps") or []) == 2 and len(taps) == 1
                and taps[0].get("selector") == {"kind": "id", "node_id": "continueKey"}
                and "continueButton" not in json.dumps(ir)
                and len(named) == 1 and (named[0].get("evidence") or {}).get("act_line") == key_line,
                f"AC-AS8.8: stamp drops the leave lock's act by act_line, and the IR holds only the key's act and lock, "
                f"stamp={stamped} said={said!r} ir={ir!r}")
        setup, committed, reason = _rebuild_items(run, w["lines"]())
        _expect(reason is None and [item.get("selector") for item in committed if item.get("gesture") == "tap"]
                == [{"kind": "id", "node_id": "continueKey"}],
                f"AC-AS8.8: a rebuild replays the key's tap and never the withdrawn one, got {committed!r} reason={reason!r}")

        # AS68 (AC-AS8.3, AC-AS6.13(e)): the review counts each of the two asks once, and under the word's lock it
        # tells the withdrawn tap as a failed trial, never as one that worked.
        rc, out = _finalize_out(run, ledger=root / "ledger.jsonl")
        items = [(item.get("trigger"), item.get("summary")) for item in out.get("items") or []]
        _expect(rc == PAUSED_EXIT and _status_of(run) == "awaiting_review"
                and [item for item in items if "ask-" in str(item[1])]
                == [("R3", "ask-0001 answered wrong_tap"), ("R3", "ask-0002 answered back")]
                and ("R3", "lock trial Continue") in items,
                f"AS68: one R3 for the ask answered wrong_tap and one for the answered device ask, rc={rc} out={out!r}")
        locks, _opened, _screens = _review_locks(run, w["lines"]())
        held = next((lock for lock in locks if lock.get("word") == "Continue"), {})
        tried = [(trial.get("candidate_id"), trial.get("result"), trial.get("outcome")) for trial in held.get("trials") or []]
        states = {row.get("candidate_id"): row.get("state") for row in held.get("rows") or []}
        _expect(tried == [(button.get("candidate_id"), "failed", "wrong_tap"), (key.get("candidate_id"), "worked", None)]
                and states.get(button.get("candidate_id")) == "failed" and states.get(key.get("candidate_id")) == "chosen",
                f"AC-AS8.3: the lock's trials show the tap a person called wrong as failed, got trials={tried!r} rows={states!r}")

        # Table R5: where the word's other tappable candidate had already failed, the own word's ask_due is set.
        w = _wave3_run(root, "wrong-tap-last", key_fails=True)
        run = w["run"]
        _out_of(ask_open, run, 1, _ask_file(run, _my_site_ask(w)), start=_FakeForms(), transport=w["device"])
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "wrong_tap"}])
        _out_of(ask_status, run, "ask-0001")
        answer = w["lines"]()[-1]
        state = w["state"]()
        _expect(answer.get("ask_due_set") == [[6, "Continue", "all_failed"]]
                and answer.get("lock_withdrawn") == [{"prose_ref": 6, "word": "Continue", "act_line": 6}]
                and state["due"] == {(6, "Continue"): "all_failed"} and len(state["failed"].get((6, "Continue"), ())) == 2
                and state["off_path"] == (5, False, (6, "Continue")),
                f"Table R5: every tappable candidate has now failed, so the own word's ask_due is set on the "
                f"ask_answer record, got {answer!r} due={state['due']!r}")


def _selftest_views() -> None:
    """AS74 (AC-AS13.3, AC-AS13.4, AC-AS13.6): the three views after stamp and after a review decision; a
    pending helper row has an R2 item; the seal does not name a view; deleting them changes no later result."""
    import contextlib
    import io

    from author_forms import form_paths, form_token, write_answer
    from author_stamp import lint, stamp
    from author_views import FINGERPRINT, SETUP_ARRIVAL, VIEW_FILES
    from replay_runtime import SEALED_RUN_FILES

    screen = _alert_xml("Tip", ("OK",))
    ok = next(row["candidate_id"] for row in page_rows(screen) if row["name"] == "OK")
    create = next(row["candidate_id"] for row in page_rows(STUDIO_FIXTURE_XML) if row["name"] == "floatingCreateButton")
    view_keys = ("views", "unavailable", FINGERPRINT, "main_flow_reason")

    def quiet(fn, *args, **kwargs) -> tuple[int, str]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = fn(*args, **kwargs)
        return code, buf.getvalue().strip()

    def meta_of(run: Path) -> dict:
        return json.loads((run / "author-meta.json").read_text(encoding="utf-8"))

    def views_on_disk(run: Path) -> list[str]:
        return [name for name in VIEW_FILES if (run / name).is_file()]

    def helper_states(run: Path) -> list:
        rows = json.loads((run / SETUP_ARRIVAL).read_text(encoding="utf-8"))["rows"]
        return [row["state"] for row in rows if row["row"] == "helper"]

    def drop_views(run: Path) -> None:
        for name in VIEW_FILES:
            (run / name).unlink(missing_ok=True)
        meta = {key: value for key, value in meta_of(run).items() if key not in view_keys}
        (run / "author-meta.json").write_text(json.dumps(meta) + "\n", encoding="utf-8")

    def held(run: Path, ledger: Path, trigger: dict | None = None) -> list[dict]:
        """A stamped run with one dismiss helper step between two main steps, held for review."""
        run.mkdir()
        act = {"gesture": "tap", "min_polls": 2, "deadline_s": 15}
        records = [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
                   _committed(1, candidate_id=create, prose_ref=1, **act),
                   _observed(run, 2, screen, "observe-0002.xml"), _committed(2, candidate_id=ok, **act),
                   _observed(run, 3, STUDIO_FIXTURE_XML, "observe-0003.xml"),
                   _committed(3, candidate_id=create, prose_ref=2, **act),
                   _observed(run, 4, STUDIO_FIXTURE_XML, "observe-0004.xml")]
        helper = {"step_index": 2, "candidate_id": ok, "authored_rung": "id", "prose_ref": [], "helper_kind": "dismiss",
                  "prose": "dismiss the tip"}
        if trigger is not None:
            helper["assist_trigger"] = trigger
        steps = [{"step_index": 1, "candidate_id": create, "authored_rung": "id", "prose_ref": [1], "prose": "tap create"}, helper,
                 {"step_index": 3, "candidate_id": create, "authored_rung": "id", "prose_ref": [2], "prose": "tap create again"}]
        _sealable(run, records, [], prose="1. Tap Create.\n2. Tap Create again.\n")
        intake = json.loads((run / "intake.json").read_text(encoding="utf-8"))
        intake["target"].update(platform="ios", device_name="fixture phone")
        (run / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
        (run / "intake-approved.sha256").write_text(approved_intake_sha256(intake) + "\n", encoding="utf-8")
        _expect(write_start_record(run) == 0, "the views fixture pins its prose")
        (run / "author-plan.json").write_text(json.dumps({"steps": steps}) + "\n", encoding="utf-8")
        meta = meta_of(run)
        meta["steps_sha256"] = hashlib.sha256((run / "author-steps.jsonl").read_bytes()).hexdigest()
        (run / "author-meta.json").write_text(json.dumps(meta) + "\n", encoding="utf-8")
        code, out = quiet(stamp, run)
        _expect(code == 0, f"the views fixture {run.name} must stamp, out={out!r}")
        meta = meta_of(run)
        _expect(views_on_disk(run) == list(VIEW_FILES) and meta.get("views") == list(VIEW_FILES) and isinstance(meta.get(FINGERPRINT), str)
                and not [item for item in meta.get("unavailable") or [] if item.get("name") in VIEW_FILES],
                f"AC-AS13.3: the three views and the fingerprint exist after stamp, on disk={views_on_disk(run)} meta={meta!r}")
        _expect(helper_states(run) == ["pending"], f"AC-AS13.6: a helper row is pending before the review, got {helper_states(run)}")
        rc, out = _finalize_out(run, ledger=ledger)
        _expect(rc == PAUSED_EXIT and [item["trigger"] for item in out.get("items", [])] == ["R2"],
                f"the dismiss helper step holds {run.name} for review, rc={rc} out={out!r}")
        pending = len([state for state in helper_states(run) if state == "pending"])
        r2 = [item for item in meta_of(run).get("review_items") or [] if item.get("trigger") == "R2" and item.get("helper") is True]
        _expect(pending == len(r2) == 1 and r2[0].get("step_index") == 2,
                f"AC-AS13.6(a): every pending row has an R2 item in the review, pending={pending} items={r2!r}")
        return out["items"]

    def decide(run: Path, ledger: Path, answer: dict) -> tuple[int, dict]:
        paths = form_paths(run, "review")
        _expect(write_answer(paths, form_token(paths["token"]), answer) is None, "bind the decision")
        return _out_of(review_status, run, ledger=ledger)

    def sealed_files(run: Path) -> dict:
        manifest = json.loads((run / "seal-manifest.json").read_text(encoding="utf-8"))
        return {item.get("name") or item.get("path"): item.get("sha256") for item in manifest.get("files") or []}

    _expect(not set(SEALED_RUN_FILES) & set(VIEW_FILES), "AC-AS13.4(b): the seal's file list names no view")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ledger = root / "ledger" / "authored.jsonl"
        keep = {"decision": "approve", "reviewer": "owner", "justification": "The tip alert is harmless; keep the dismissal as a step."}

        control = root / "kept"
        items = held(control, ledger)
        rc, out = decide(control, ledger, dict(keep, decisions={items[0]["id"]: "keep"}))
        _expect(rc == 0 and _status_of(control) == "authored" and views_on_disk(control) == list(VIEW_FILES)
                and helper_states(control) == ["required"] and meta_of(control).get("views") == list(VIEW_FILES),
                f"AC-AS13.3, AC-AS13.6: after an approval the views are written again and a kept helper row is required, "
                f"rc={rc} out={out!r} states={helper_states(control) if (control / SETUP_ARRIVAL).is_file() else None}")
        files = sealed_files(control)
        _expect(files and not [name for name in files if name in VIEW_FILES or "main-flow" in str(name)] and verify_seal(control, ledger).get("seal") == "sealed",
                f"AC-AS13.4(b): the seal manifest names no view, files={sorted(map(str, files))}")

        # AC-AS13.4(c): the same run with its views deleted before lint and the review: the same results.
        deleted = root / "kept-with-no-views"
        items = held(deleted, ledger)
        drop_views(deleted)
        code, out = quiet(lint, deleted)
        _expect(code == 0 and json.loads(out) == {"result": "ok"}, f"AC-AS13.4(c): lint is the same with the views deleted, code={code} out={out!r}")
        rc, out = decide(deleted, ledger, dict(keep, decisions={items[0]["id"]: "keep"}))
        other = sealed_files(deleted) if (deleted / "seal-manifest.json").is_file() else {}
        same = all(other.get(name) == files.get(name) for name in ("flow.py", "author-ir.json", "replay_runtime.py"))
        _expect(rc == 0 and _status_of(deleted) == "authored" and same and verify_seal(deleted, ledger).get("seal") == "sealed",
                f"AC-AS13.4(c): a review of a run whose views were deleted seals the same script and IR, rc={rc} out={out!r}")
        _expect(views_on_disk(deleted) == list(VIEW_FILES) and helper_states(deleted) == ["required"],
                f"AC-AS13.3: the review decision writes the views again, on disk={views_on_disk(deleted)}")
        drop_views(deleted)
        code, out = quiet(lint, deleted)
        _expect(verify_seal(deleted, ledger).get("seal") == "sealed" and code == 0,
                f"AC-AS13.4(c): deleting the views of a sealed run changes neither its seal check nor lint, code={code} out={out!r}")

        assist = root / "kept-as-assist"
        items = held(assist, ledger, {"type": "XCUIElementTypeAlert", "label": "Tip"})
        rc, out = decide(assist, ledger, dict(keep, decisions={items[0]["id"]: "approved_assist"}))
        _expect(rc == 0 and _status_of(assist) == "authored" and helper_states(assist) == ["may appear"]
                and isinstance(meta_of(assist).get(FINGERPRINT), str) and meta_of(assist)[FINGERPRINT] == meta_of(control)[FINGERPRINT],
                f"AC-AS13.6, AC-AS13.7: a helper row kept as an approved assist is `may appear`, and the fingerprint is the "
                f"kept run's, rc={rc} out={out!r}")

        rejected = root / "rejected"
        held(rejected, ledger)
        drop_views(rejected)
        rc, out = decide(rejected, ledger, {"decision": "reject", "reason": "the tip should not be dismissed"})
        _expect(rc == 0 and _status_of(rejected) == "attempted_and_failed" and views_on_disk(rejected) == list(VIEW_FILES)
                and helper_states(rejected) == ["pending"],
                f"AC-AS13.3: a rejection is a review decision too: the views are written, and its helper row stays pending, "
                f"rc={rc} out={out!r} on disk={views_on_disk(rejected)}")


_MEMORY_APP = "example.fixture.app"


def _memory_line(node: str, status: str = "kept", *, run_id: str = "run-old", build_number: str = "7",
                 locked_at: str = "2026-12-01T10:00:00+00:00", source: str = "trial") -> dict:
    """A synthetic memory line for one of the fixture's Go buttons."""
    return {
        "app_id": _MEMORY_APP, "platform": "ios",
        "build": {"version": "1.0", "build_number": build_number, "tree_sha256": "a" * 64},
        "word": "go", "row_identity": ["XCUIElementTypeButton", node, "Go"], "source": source, "confidence": 0.8,
        "from_memory": False, "run_id": run_id, "seal_manifest_sha256": "b" * 64 if status == "kept" else None,
        "status": status, "locked_at": locked_at,
    }


def _memory_run(root: Path, name: str, *, stays: tuple = (), build_number: str = "7", env_text: str | None = None,
                two_steps: bool = False) -> dict:
    """AS85 to AS87: a walk under <root>/runs/<name>, so <root> is its subjects_root. Its one step taps "Go",
    which three rows show. A tap on one opens the Welcome screen, unless `stays` names it. With `two_steps`, a
    second step taps "Next", which two rows of the Welcome screen show, and `hold_two` walks both. All
    synthetic."""
    f = _review_fixtures()
    screen, node = f["screen"], f["node"]
    screens = {"three": screen(node("goA", "Go", 16), node("goB", "Go", 120), node("goC", "Go", 224)),
               "welcome": screen(node("welcome", "Welcome", 16, "StaticText"),
                                 *((node("nextA", "Next", 120), node("nextB", "Next", 224)) if two_steps else ())),
               "done": screen(node("done", "Done", 16, "StaticText"))}
    run = root / "runs" / name
    run.mkdir(parents=True)
    prose = run / "prose.md"
    prose.write_text('1. Tap "Go".\n2. Tap "Next".\n\nExpected\nThe "Done" screen opens.\n' if two_steps
                     else '1. Tap "Go".\n\nExpected\nThe "Welcome" screen opens.\n', encoding="utf-8")
    intake = {
        "run_id": name, "test_source": {"kind": "prose", "path": str(prose)},
        "target": {"platform": "ios", "device_name": "iPhone 16", "platform_version": "18.0", "udid": "SIM-UDID-1",
                   "app_path": "/tmp/fixture/App.app", "appium_url": "http://127.0.0.1:4723",
                   "build": {"bundle_id": _MEMORY_APP, "version": "1.0", "build_number": build_number,
                             "tree_sha256": "a" * 64}},
        "provision": {"status": "ready", "session_id": "provision-dead"},
        "credentials": {"env_path": str(run / "missing.env"), "keys_present": []},
    }
    if env_text is not None:
        (run / "missing.env").write_text(env_text, encoding="utf-8")
    (run / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
    (run / "intake-approved.sha256").write_text(approved_intake_sha256(intake) + "\n", encoding="utf-8")
    device = _FakeDevice(screens, "three", {**{("three", name_): "welcome" for name_ in ("goA", "goB", "goC") if name_ not in stays},
                                            ("welcome", "nextA"): "done", ("welcome", "nextB"): "done"})
    sid = device.boot({}, "")
    clock = _Clock()

    def see(step: int) -> dict:
        run_observe(run, step, xml_text=device.fetch_source(sid), clock=clock)
        return _lines(run / "author-steps.jsonl")[-1]

    def cid(node_name: str):
        observe = [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "observe"][-1]
        return next(row["candidate_id"] for row in observe["candidates"] if row.get("node_id") == node_name)

    def tap(node_name: str, **over) -> tuple[int, dict]:
        fields = {"prose_ref": 1, "expect": "leave", "confidence": 0.9, "reason": f"the {node_name} button",
                  "authored_rung": "id"}
        fields.update(over)
        rc = run_act(run, 1, candidate_id=cid(node_name), gesture="tap", transport=device,
                     fetch=lambda: device.fetch_source(sid), clock=clock, **fields)
        return rc, _lines(run / "author-steps.jsonl")[-1]

    def fails(node_name: str, **over) -> dict:
        """A trial that stays on its screen: it fails at its deadline."""
        tap(node_name, **over)
        clock.sleep(20)
        return see(1)

    def hold(node_name: str, **over) -> tuple[int, dict]:
        """Tap the named Go, which locks the word, then stamp and finalize: the lock's R3 holds the run for review."""
        from author_stamp import stamp as stamp_run

        if not [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "observe"]:
            see(1)
        tapped = cid(node_name)
        tap(node_name, **over)
        clock.sleep(1)
        see(2)
        (run / "author-plan.json").write_text(json.dumps({"steps": [
            {"step_index": 1, "prose": 'Tap "Go".', "candidate_id": tapped, "authored_rung": over.get("authored_rung", "id"),
             "prose_ref": [1, "E"], "arrival_query": "welcome",
             "prose_targets": [{"phrase": "Go", "on": "own"}, {"phrase": "Welcome", "on": "after"}]},
        ]}) + "\n", encoding="utf-8")
        (run / "author-meta.json").write_text(json.dumps({"status": "draft", "script_path": "flow.py"}) + "\n", encoding="utf-8")
        _expect(stamp_run(run) == 0, "fixture: the walk stamps")
        return _finalize_out(run, ledger=root / "ledger.jsonl")

    def hold_two() -> tuple[int, dict]:
        """Lock "Go" on goB and "Next" on nextB, then stamp and finalize: two locks hold the run for review."""
        from author_stamp import stamp as stamp_run

        see(1)
        go = cid("goB")
        tap("goB")
        clock.sleep(1)
        see(2)
        next_ = cid("nextB")
        run_act(run, 2, candidate_id=next_, gesture="tap", transport=device, fetch=lambda: device.fetch_source(sid), clock=clock,
                prose_ref=2, expect="leave", confidence=0.8, reason="the lower Next button", authored_rung="id")
        clock.sleep(1)
        see(3)
        (run / "author-plan.json").write_text(json.dumps({"steps": [
            {"step_index": 1, "prose": 'Tap "Go".', "candidate_id": go, "authored_rung": "id", "prose_ref": [1],
             "arrival_query": "welcome", "prose_targets": [{"phrase": "Go", "on": "own"}]},
            {"step_index": 2, "prose": 'Tap "Next".', "candidate_id": next_, "authored_rung": "id", "prose_ref": [2, "E"],
             "arrival_query": "done", "prose_targets": [{"phrase": "Next", "on": "own"}, {"phrase": "Done", "on": "after"}]},
        ]}) + "\n", encoding="utf-8")
        (run / "author-meta.json").write_text(json.dumps({"status": "draft", "script_path": "flow.py"}) + "\n", encoding="utf-8")
        _expect(stamp_run(run) == 0, "fixture: the two-step walk stamps")
        return _finalize_out(run, ledger=root / "ledger.jsonl")

    def decide(decision: dict) -> tuple[int, dict]:
        """Bind a review decision as the served form would, then apply it."""
        from author_forms import form_paths, form_token, write_answer

        paths = form_paths(run, "review")
        paths["answer"].unlink(missing_ok=True)
        _expect(write_answer(paths, form_token(paths["token"]), decision) is None, "fixture: bind a decision")
        return _out_of(review_status, run, ledger=root / "ledger.jsonl")

    return {"run": run, "see": see, "tap": tap, "cid": cid, "fails": fails, "device": device, "clock": clock, "root": root,
            "hold": hold, "hold_two": hold_two, "decide": decide}


def _selftest_memory_many() -> None:
    """F40 (AC-AS9.3(a), AC-AS9.5(b), AC-AS9.6(a), AC-AS9.2): a run with two locks writes one kept line per lock,
    and a rejection writes only the lock it set to reject; a person's lock is written as `person`, and not at
    all when its act is on the fragile rung; an observe whose only open words are arrival words reads no
    memory."""
    import contextlib
    import io

    from author_memory import STORE

    def stored(root: Path) -> list[tuple]:
        path = root / STORE / f"{_MEMORY_APP}.jsonl"
        return [(line["word"], line["row_identity"][1], line["source"], line["status"]) for line in _lines(path)] if path.exists() else []

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp) / "many"
        (root / STORE).mkdir(parents=True)
        items = {}
        for name in ("both", "one"):
            w = _memory_run(root, name, two_steps=True)
            rc, _out = w["hold_two"]()
            request = json.loads((w["run"] / "review-request.json").read_text(encoding="utf-8"))
            locks = {item["lock"]["word"]: item["id"] for item in request["items"] if isinstance(item.get("lock"), dict)}
            _expect(rc == PAUSED_EXIT and set(locks) == {"Go", "Next"}, f"fixture: the run holds two locks, rc={rc} got {locks!r}")
            items[name] = (w, {item["id"]: "keep" for item in request["items"]}, locks)
        w, keep, locks = items["one"]
        w["decide"]({"decision": "reject", "reason": "the wrong Next", "decisions": dict(keep, **{locks["Next"]: "reject"})})
        _expect(stored(root) == [("next", "nextB", "trial", "rejected")],
                f"AC-AS9.6(a): a rejection writes only the lock it set to reject, got {stored(root)!r}")
        w, keep, _locks = items["both"]
        rc, out = w["decide"]({"decision": "approve", "reviewer": "owner", "justification": "both rows are right", "decisions": keep})
        _expect(rc == 0 and stored(root)[1:] == [("go", "goB", "trial", "kept"), ("next", "nextB", "trial", "kept")],
                f"AC-AS9.3(a): a sealed run writes one kept line per lock, rc={rc} out={out!r} got {stored(root)!r}")

        # A person's pick, then the act on it.
        root = Path(tmp) / "person"
        (root / STORE).mkdir(parents=True)
        w = _memory_run(root, "picked")
        w["see"](1)
        rows_ = [w["cid"](name) for name in ("goA", "goB", "goC")]
        ask = {"observe_path": "sources/observe-0001.xml", "step_index": 1, "decisions": [{
            "phrase": "Go", "prose_ref": 1, "step_index": 1, "rows": rows_, "pick": rows_[0],
            "reasoning": "the first Go sits under the title", "confidence": 0.7}]}
        _expect(_out_of(ask_open, w["run"], 1, _ask_file(w["run"], ask), start=_FakeForms())[0] == 0, "fixture: the ask opens")
        _bind_decision(w["run"], "ask-0001", [{"position": 0, "answer": "pick", "row": rows_[0]}])
        _out_of(ask_status, w["run"], "ask-0001")
        rc, out = _out_of(resume, w["run"], transport=w["device"], clock=w["clock"])
        _expect(rc == 0, f"fixture: the run resumes after the pick, rc={rc} out={out!r}")
        w["see"](1)
        rc, act = w["tap"]("goA")
        _expect(rc == 0 and act.get("committed") is True, f"fixture: the picked row is tapped, rc={rc} got {act!r}")
        w["clock"].sleep(1)
        w["see"](2)
        logged = _lines(w["run"] / "author-steps.jsonl")
        by_position = [dict(row, authored_rung=FRAGILE_RUNG) if row.get("phase") == "act" else row for row in logged]
        _remember(w["run"], _memory_locks(w["run"], by_position), "kept", "c" * 64)
        _expect(stored(root) == [], f"AC-AS9.5(b): a person's lock whose act is on the fragile rung writes no line, got {stored(root)!r}")
        _remember(w["run"], _memory_locks(w["run"], logged), "kept", "c" * 64)
        _expect(stored(root) == [("go", "goA", "person", "kept")], f"AC-AS9.3(a): a person's lock is written as person, got {stored(root)!r}")

        # AC-AS9.2: only an unsettled own word reads the memory. Here the open words are the arrival word's.
        f = _review_fixtures()
        root = Path(tmp) / "arrival"
        (root / STORE).mkdir(parents=True)
        w = _memory_run(root, "pending")
        w["see"](1)
        w["tap"]("goA")
        w["clock"].sleep(1)
        run_observe(w["run"], 2, xml_text=f["screen"](f["node"]("other", "Other", 16, "StaticText")), clock=w["clock"])
        seen = _lines(w["run"] / "author-steps.jsonl")[-1]
        open_words = [(word.get("word"), word.get("role")) for word in seen.get("words") or []]
        _expect(("Welcome", "arrival") in open_words and not [word for word in open_words if word[1] == "own"],
                f"fixture: the arrival word is open and no own word is, got {open_words!r}")
        _expect("memory" not in seen and "memory_rejected" not in seen,
                f"AC-AS9.2: an open arrival word reads no memory, got {seen.get('memory')!r}")


def _selftest_memory_walk() -> None:
    """AS85 (AC-AS2.3, AC-AS2.7, AC-AS2.8(a)(b), AC-AS9.1(a), AC-AS9.2, AC-AS9.6(c)-(h), AC-AS10.1(t)): the
    observe names the memory's hit and its rejected rows, the walk's memory_first and memory_rejected rows
    refuse with them, and a trial lock records the memory record that ranked it and any rejected record.
    Every store is under a temporary subjects_root."""
    import contextlib
    import io

    from author_memory import STORE, append as remember

    def root_of(tmp: str, name: str, *lines: dict, store: bool = True) -> Path:
        root = Path(tmp) / name
        root.mkdir()
        if store:
            (root / STORE).mkdir()
        for item in lines:
            _expect(remember(root, item) is None, f"fixture: a memory line is written, got {remember(root, item)!r}")
        return root

    def named(line: dict) -> dict:
        return {key: line.get(key) for key in ("prose_ref", "word", "candidate_id", "source_run", "build", "build_differs")}

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        # AC-AS9.1(a): no store. The observe reports unavailable, names no hit, makes no folder, and refuses nothing.
        w = _memory_run(root_of(tmp, "none", store=False), "no-store")
        first = w["see"](1)
        _expect(first.get("memory") == "unavailable" and "memory_rejected" not in first and not (w["root"] / STORE).exists(),
                f"AC-AS9.1(a): with no store the observe reports memory unavailable and names no hit, got {first.get('memory')!r}")
        rc, line = w["tap"]("goA")
        _expect(rc == 0 and line.get("phase") == "act", f"with no memory any candidate may be tried, rc={rc} line={line!r}")
        w = _memory_run(root_of(tmp, "empty"), "empty-store")
        _expect(w["see"](1).get("memory") == [], "a store with no record for the app names no hit and is not unavailable")

        # AC-AS9.2(e), AC-AS10.1(t): a hit, with its source run and build, flagged when the build differs.
        kept = _memory_line("goB", build_number="6")
        w = _memory_run(root_of(tmp, "hit", kept), "hit")
        seen = w["see"](1)
        hits = seen.get("memory")
        _expect(isinstance(hits, list) and len(hits) == 1 and named(hits[0]) == {
            "prose_ref": 1, "word": "Go", "candidate_id": w["cid"]("goB"), "source_run": "run-old",
            "build": kept["build"], "build_differs": True} and hits[0].get("record") == kept and "memory_rejected" not in seen,
                f"AC-AS10.1(t): the observe line lists the hit with its source run and build, flagged when the build "
                f"differs, got {hits!r}")
        # AC-AS2.3: a trial on another row is refused memory_first, before the gesture.
        rc, line = w["tap"]("goA")
        _expect(rc == 2 and line.get("phase") == "refusal" and line.get("cause") == "memory_first"
                and line.get("next") == "other_row" and line.get("word") == [1, "Go"] and w["device"].taps == [],
                f"AC-AS2.3: a trial on another row than the hit refuses memory_first, rc={rc} line={line!r}")
        rc, line = w["tap"]("goB")
        w["clock"].sleep(1)
        judged = w["see"](2)
        lock = (judged.get("lock") or [{}])[0]
        _expect(rc == 0 and judged.get("trial_result") == "worked" and lock.get("source") == "trial"
                and lock.get("rank") == "memory" and lock.get("memory_record") == kept and "rejected_record" not in lock,
                f"AC-AS2.7: the trial on the hit locks with rank memory and the record that ranked it, got {lock!r}")
        _expect("memory" not in judged and "memory_rejected" not in judged,
                f"AC-AS9.2: an observe that lists no unsettled own word reads no memory, got {judged.get('memory')!r}")
        shown = _review_locks(w["run"], _lines(w["run"] / "author-steps.jsonl"))[0]
        _expect(len(shown) == 1 and shown[0].get("rank") == "memory" and shown[0].get("memory_record") == kept
                and shown[0].get("rejected_record") is None,
                f"AC-AS8.3: the review shows the lock's rank and the memory record that ranked it, got {shown!r}")
        same = _memory_run(root_of(tmp, "same", _memory_line("goB")), "same-build")
        _expect(same["see"](1)["memory"][0].get("build_differs") is False, "a hit from the same build is not flagged")
        # AC-AS2.3(a): a verbatim instruction wins over the hit, and the lock's rank is not memory.
        w = _memory_run(root_of(tmp, "quoted", kept), "quoted")
        w["see"](1)
        rc, line = w["tap"]("goA", instruction='Tap "Go"')
        w["clock"].sleep(1)
        lock = (w["see"](2).get("lock") or [{}])[0]
        _expect(rc == 0 and lock.get("row_identity", [None, None])[1] == "goA" and "rank" not in lock and "memory_record" not in lock,
                f"AC-AS2.3(a): a verbatim instruction is not refused memory_first and its lock is not ranked memory, got {lock!r}")

        # AC-AS9.6(c): a rejected row is refused while another candidate is untried, and tried last.
        bad = _memory_line("goA", "rejected", run_id="run-bad")
        w = _memory_run(root_of(tmp, "rejected", bad), "rejected", stays=("goA", "goB", "goC"))
        seen = w["see"](1)
        _expect(seen.get("memory") == [] and [(item.get("prose_ref"), item.get("word"), item.get("candidate_id"),
                                                item.get("source_run"), item.get("record")) for item in seen.get("memory_rejected") or []]
                == [(1, "Go", w["cid"]("goA"), "run-bad", bad)],
                f"AC-AS2.8(a): the observe line names the row the memory holds as rejected, got {seen.get('memory_rejected')!r}")
        rc, line = w["tap"]("goA")
        _expect(rc == 2 and line.get("cause") == "memory_rejected" and line.get("next") == "other_row" and w["device"].taps == [],
                f"AC-AS9.6(c): a trial on the rejected row refuses memory_rejected while another candidate is untried, line={line!r}")
        w["fails"]("goB")
        rc, line = w["tap"]("goA")
        _expect(rc == 2 and line.get("cause") == "memory_rejected", f"one candidate is still untried, line={line!r}")
        w["fails"]("goC")
        rc, line = w["tap"]("goA")
        _expect(rc == 0 and line.get("phase") == "act" and line.get("trial_for") == [1, "Go"],
                f"AC-AS2.8(a): the rejected row comes last: it may be tried once every other candidate has failed, line={line!r}")
        # F36 (AC-AS9.6(c)): the rejected row stays refused also where the memory holds a hit nobody tried yet.
        both = [bad, _memory_line("goB", "kept", run_id="run-good", locked_at="2026-12-05T10:00:00+00:00")]
        w = _memory_run(root_of(tmp, "hit-and-rejected", *both), "hit-and-rejected", stays=("goA", "goB", "goC"))
        seen = w["see"](1)
        _expect([item.get("source_run") for item in seen.get("memory") or []] == ["run-good"]
                and [item.get("source_run") for item in seen.get("memory_rejected") or []] == ["run-bad"],
                f"the observe names the hit and the rejected row, got {seen.get('memory')!r} {seen.get('memory_rejected')!r}")
        rc, line = w["tap"]("goA")
        _expect(rc == 2 and line.get("cause") == "memory_first", f"AC-AS2.3: the untried hit comes first, line={line!r}")
        w["fails"]("goC", instruction='Tap "Go"')
        rc, line = w["tap"]("goA")
        _expect(rc == 2 and line.get("cause") == "memory_rejected",
                f"AC-AS9.6(c): the rejected row is refused while the hit is untried, also after a failed trial, line={line!r}")
        w["fails"]("goB")
        rc, line = w["tap"]("goA")
        _expect(rc == 0 and line.get("phase") == "act", f"AC-AS2.8(a): the rejected row comes last, line={line!r}")
        # AC-AS9.6(d)(e)(f): a verbatim instruction is not refused, and its lock records the rejected record.
        w = _memory_run(root_of(tmp, "rejected-quoted", bad), "rejected-quoted")
        w["see"](1)
        rc, line = w["tap"]("goA", instruction='Tap "Go"')
        w["clock"].sleep(1)
        lock = (w["see"](2).get("lock") or [{}])[0]
        _expect(rc == 0 and lock.get("source") == "trial" and lock.get("rejected_record") == bad and "rank" not in lock,
                f"AC-AS9.6(d)(f): a verbatim instruction on a rejected row is not refused, and its lock records the "
                f"rejected record, rc={rc} lock={lock!r}")
        shown = _review_locks(w["run"], _lines(w["run"] / "author-steps.jsonl"))[0]
        _expect(shown[0].get("rank") == "instruction" and shown[0].get("rejected_record") == bad,
                f"AC-AS9.6(g): the review shows the rejected record beside that lock, got {shown!r}")
        # A row that is not the rejected one locks with no rejected record.
        w = _memory_run(root_of(tmp, "rejected-other", bad), "rejected-other")
        w["see"](1)
        w["tap"]("goB")
        w["clock"].sleep(1)
        lock = (w["see"](2).get("lock") or [{}])[0]
        _expect(lock.get("source") == "trial" and "rejected_record" not in lock and "rank" not in lock,
                f"a lock on another row records no rejected record, got {lock!r}")
        # AC-AS9.6(d)(f): the act on a row a person's answer locked is not refused, and records the rejected record.
        w = _memory_run(root_of(tmp, "rejected-person", bad), "rejected-person")
        w["see"](1)
        ask = {"observe_path": "sources/observe-0001.xml", "step_index": 1, "decisions": [{
            "phrase": "Go", "prose_ref": 1, "step_index": 1, "rows": [w["cid"]("goA"), w["cid"]("goB"), w["cid"]("goC")],
            "pick": w["cid"]("goA"), "reasoning": "the first Go sits under the title", "confidence": 0.7}]}
        _out_of(ask_open, w["run"], 1, _ask_file(w["run"], ask), start=_FakeForms())
        _bind_decision(w["run"], "ask-0001", [{"position": 0, "answer": "pick", "row": w["cid"]("goA")}])
        _out_of(ask_status, w["run"], "ask-0001")
        _unpause(w["run"])
        w["see"](1)
        rc, line = w["tap"]("goA")
        w["clock"].sleep(1)
        lock = (w["see"](2).get("lock") or [{}])[0]
        _expect(rc == 0 and lock.get("source") == "person" and lock.get("rejected_record") == bad,
                f"AC-AS9.6(d)(f): the act on a person-answered row is not refused, and its lock records the rejected "
                f"record, rc={rc} line={line!r} lock={lock!r}")
        shown = _review_locks(w["run"], _lines(w["run"] / "author-steps.jsonl"))[0]
        _expect(len(shown) == 1 and shown[0].get("source") == "person" and shown[0].get("rejected_record") == bad,
                f"AC-AS9.6(g): the review shows the rejected record beside the person's lock, got {shown!r}")

        # One word with a hit and a rejected row: the hit first; once it has failed, the rejected row is refused
        # while another candidate is untried.
        newer = _memory_line("goB", run_id="run-new", locked_at="2026-12-02T10:00:00+00:00")
        w = _memory_run(root_of(tmp, "both", bad, newer), "both", stays=("goB",))
        seen = w["see"](1)
        _expect([item.get("candidate_id") for item in seen.get("memory") or []] == [w["cid"]("goB")]
                and [item.get("candidate_id") for item in seen.get("memory_rejected") or []] == [w["cid"]("goA")],
                f"the observe names the hit and the rejected row of one word, got {seen.get('memory')!r} {seen.get('memory_rejected')!r}")
        rc, line = w["tap"]("goA")
        _expect(rc == 2 and line.get("cause") == "memory_first", f"the hit comes first, line={line!r}")
        failed = w["fails"]("goB")
        _expect(failed.get("trial_result") == "failed", f"the hit's trial fails, line={failed!r}")
        rc, line = w["tap"]("goA")
        _expect(rc == 2 and line.get("cause") == "memory_rejected",
                f"once the hit has failed, the rejected row is refused while another candidate is untried, line={line!r}")
        rc, line = w["tap"]("goC")
        w["clock"].sleep(1)
        lock = (w["see"](2).get("lock") or [{}])[0]
        _expect(rc == 0 and lock.get("row_identity", [None, None])[1] == "goC" and "rank" not in lock and "rejected_record" not in lock,
                f"the third row locks as the agent's own choice, got {lock!r}")



def _selftest_reject_lock() -> None:
    """AS86 (AC-AS8.6, AC-IB6.2 and AC-IB6.4 as amended): the review offers keep or reject on each lock; an
    approval with a lock set to reject is refused and the run stays awaiting_review; a rejection with a reason
    ends the run, and its review_decision record names the locks it rejected."""
    import contextlib
    import io

    from author_forms import _item_choices

    def decision_of(run: Path) -> dict:
        return [row for row in _lines(run / "author-steps.jsonl") if row.get("phase") == "review_decision"][-1]

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        w = _memory_run(Path(tmp) / "one", "reject-lock")
        rc, out = w["hold"]("goB")
        request = json.loads((w["run"] / "review-request.json").read_text(encoding="utf-8"))
        locks = [item for item in request["items"] if isinstance(item.get("lock"), dict)]
        made = next(row["lock"][0] for row in _lines(w["run"] / "author-steps.jsonl") if row.get("lock"))
        go = {"prose_ref": 1, "word": "Go", "source": "trial", "row_identity": made["row_identity"]}
        _expect(made["row_identity"][:3] == ["XCUIElementTypeButton", "goB", "Go"], f"fixture: the lock is on goB, got {made!r}")
        _expect(rc == PAUSED_EXIT and _status_of(w["run"]) == "awaiting_review"
                and [(item["trigger"], item["lock"]) for item in locks] == [("R3", go)]
                and all(_item_choices(item) == ("keep", "reject") for item in locks),
                f"AC-AS8.6: each lock's review item names its lock and offers keep or reject, rc={rc} locks={locks!r}")
        keep = {item["id"]: "keep" for item in request["items"]}
        one = dict(keep, **{locks[0]["id"]: "reject"})
        rc, out = w["decide"]({"decision": "approve", "reviewer": "owner", "justification": "looked at the lock",
                               "decisions": one})
        _expect(rc == 2 and out.get("reason") == "decisions" and _status_of(w["run"]) == "awaiting_review"
                and not (w["run"] / "seal-manifest.json").exists()
                and not [row for row in _lines(w["run"] / "author-steps.jsonl") if row.get("phase") == "review_decision"],
                f"AC-AS8.6(a): an approval with a lock set to reject is refused decisions and the run stays "
                f"awaiting_review, rc={rc} out={out!r}")
        rc, out = w["decide"]({"decision": "prevent_in_setup", "note": "seed it in setup", "decisions": one})
        _expect(rc == 2 and out.get("reason") == "decisions" and _status_of(w["run"]) == "awaiting_review",
                f"AC-IB6.4 as amended: a lock set to reject needs the whole-test reject, rc={rc} out={out!r}")
        rc, out = w["decide"]({"decision": "reject", "reason": "the second Go is the wrong one", "decisions": one})
        meta = json.loads((w["run"] / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == 0 and meta.get("status") == "attempted_and_failed"
                and meta.get("failure_reason") == "review_rejected: the second Go is the wrong one"
                and not (w["run"] / "seal-manifest.json").exists(),
                f"AC-AS8.6(b): a rejection with a reason and a lock set to reject ends review_rejected and seals "
                f"nothing, rc={rc} out={out!r} meta={meta!r}")
        _expect(decision_of(w["run"]).get("rejected_locks") == [dict(go, item=locks[0]["id"])],
                f"AC-AS8.6(c): the review_decision record names the rejected lock, got {decision_of(w['run'])!r}")

        w = _memory_run(Path(tmp) / "two", "reject-test")
        w["hold"]("goA")
        rc, out = w["decide"]({"decision": "reject", "reason": "not the flow we wanted"})
        _expect(rc == 0 and _status_of(w["run"]) == "attempted_and_failed" and decision_of(w["run"]).get("rejected_locks") == [],
                f"AC-AS8.6(c): a rejection that sets no lock to reject carries an empty list, got {decision_of(w['run'])!r}")

        w = _memory_run(Path(tmp) / "three", "approve-all")
        w["hold"]("goA")
        request = json.loads((w["run"] / "review-request.json").read_text(encoding="utf-8"))
        rc, out = w["decide"]({"decision": "approve", "reviewer": "owner", "justification": "the first Go is right",
                               "decisions": {item["id"]: "keep" for item in request["items"]}})
        _expect(rc == 0 and _status_of(w["run"]) == "authored" and decision_of(w["run"]).get("rejected_locks") == [],
                f"AC-AS8.6(c): an approval carries an empty rejected_locks, rc={rc} out={out!r} got {decision_of(w['run'])!r}")


def _selftest_memory_write() -> None:
    """AS87 (AC-AS9.1(b), AC-AS9.3, AC-AS9.4, AC-AS9.5(b), AC-AS9.6(a)(b)): a sealed run appends one kept
    line per kept lock; a rejection appends one rejected line, with a null seal field, per lock it names; a
    run that is neither sealed nor rejected writes nothing; a lock the memory never holds writes no line; a
    store that cannot be written is recorded and the outcome stands. Every store is under a temporary
    subjects_root."""
    import contextlib
    import io

    from author_memory import LINE_KEYS, STORE

    def stored(root: Path) -> list[dict]:
        return _lines(root / STORE / f"{_MEMORY_APP}.jsonl")

    def meta_of(run: Path) -> dict:
        return json.loads((run / "author-meta.json").read_text(encoding="utf-8"))

    def all_keep(run: Path) -> dict:
        return {item["id"]: "keep" for item in json.loads((run / "review-request.json").read_text(encoding="utf-8"))["items"]}

    def lock_item(run: Path) -> str:
        items = json.loads((run / "review-request.json").read_text(encoding="utf-8"))["items"]
        return next(item["id"] for item in items if isinstance(item.get("lock"), dict))

    approve = {"decision": "approve", "reviewer": "owner", "justification": "the lock is on the right row"}
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp) / "subjects"
        (root / STORE).mkdir(parents=True)
        # AC-AS9.3(c): nothing is written before a seal: not at the lock, not while the review waits, not at
        # a refused decision, and not when the review sends the run back to setup.
        first = _memory_run(root, "keeps")
        rc, _out = first["hold"]("goB")
        _expect(rc == PAUSED_EXIT and stored(root) == [] and list((root / STORE).iterdir()) == [],
                f"AC-AS9.3(c): a run held for review has written nothing, got {stored(root)!r}")
        first["decide"](dict(approve, decisions=dict(all_keep(first["run"]), **{lock_item(first["run"]): "reject"})))
        _expect(_status_of(first["run"]) == "awaiting_review" and stored(root) == [],
                "AC-AS9.3(c): a refused decision writes nothing")
        back = _memory_run(root, "sent-back")
        back["hold"]("goB")
        back["decide"]({"decision": "prevent_in_setup", "note": "seed the account in setup"})
        _expect(_status_of(back["run"]) == "attempted_and_failed" and stored(root) == [],
                f"AC-AS9.3(c): a run that is neither sealed nor rejected writes nothing, got {stored(root)!r}")
        # AC-AS9.3(a): a sealed run appends one kept line per kept lock.
        rc, out = first["decide"](dict(approve, decisions=all_keep(first["run"])))
        meta = meta_of(first["run"])
        judged = next(row for row in _lines(first["run"] / "author-steps.jsonl") if row.get("lock"))
        lines = stored(root)
        _expect(rc == 0 and meta.get("status") == "authored" and len(lines) == 1 and tuple(lines[0]) == LINE_KEYS
                and lines[0] == {
                    "app_id": _MEMORY_APP, "platform": "ios",
                    "build": {"version": "1.0", "build_number": "7", "tree_sha256": "a" * 64}, "word": "go",
                    "row_identity": ["XCUIElementTypeButton", "goB", "Go"], "source": "trial", "confidence": 0.9,
                    "from_memory": False, "run_id": "keeps", "seal_manifest_sha256": meta["seal"]["manifest_sha256"],
                    "status": "kept", "locked_at": judged["started_at"]}
                and "memory_write_failed" not in meta and "memory_skipped" not in meta,
                f"AC-AS9.3(a): a sealed run appends one kept line per kept lock, with the fields the spec lists, "
                f"rc={rc} out={out!r} lines={lines!r}")
        # AC-AS9.3(a), AC-AS9.6(a): a later run's lock on the hit is from_memory; rejecting it appends a rejected
        # line with a null seal field. A rejection that keeps the lock writes nothing.
        second = _memory_run(root, "rejects", build_number="8")
        seen = second["see"](1)
        _expect([hit.get("source_run") for hit in seen.get("memory") or []] == ["keeps"],
                f"the next run's observe names the kept row as a hit, got {seen.get('memory')!r}")
        second["hold"]("goB")
        spared = _memory_run(root, "rejects-the-test")
        spared["hold"]("goB")
        spared["decide"]({"decision": "reject", "reason": "the wrong flow", "decisions": all_keep(spared["run"])})
        _expect(_status_of(spared["run"]) == "attempted_and_failed" and len(stored(root)) == 1,
                f"AC-AS9.6: a rejection that sets no lock to reject writes no line, got {stored(root)!r}")
        rc, out = second["decide"]({"decision": "reject", "reason": "that Go opens the wrong screen",
                                    "decisions": dict(all_keep(second["run"]), **{lock_item(second["run"]): "reject"})})
        lines = stored(root)
        meta = meta_of(second["run"])
        _expect(rc == 0 and meta.get("failure_reason") == "review_rejected: that Go opens the wrong screen"
                and len(lines) == 2 and lines[0]["status"] == "kept"
                and {key: lines[1][key] for key in ("word", "row_identity", "source", "from_memory", "run_id",
                                                     "seal_manifest_sha256", "status")} == {
                    "word": "go", "row_identity": ["XCUIElementTypeButton", "goB", "Go"], "source": "trial",
                    "from_memory": True, "run_id": "rejects", "seal_manifest_sha256": None, "status": "rejected"}
                and lines[1]["build"]["build_number"] == "8" and "memory_write_failed" not in meta,
                f"AC-AS9.6(a): a rejected lock appends one rejected line with a null seal field, and the memory is "
                f"append-only, rc={rc} out={out!r} lines={lines!r}")
        # AC-AS9.6(b): the newest record decides. The row that was a hit is now a rejected row.
        third = _memory_run(root, "after")
        seen = third["see"](1)
        _expect(seen.get("memory") == [] and [(item.get("candidate_id"), item.get("source_run")) for item in
                                              seen.get("memory_rejected") or []] == [(third["cid"]("goB"), "rejects")],
                f"AC-AS9.6(b): the newest record for the word and row decides, got memory={seen.get('memory')!r} "
                f"rejected={seen.get('memory_rejected')!r}")

        # AC-AS9.5(b), AC-AS9.6: a probe lock, a shown lock and a lock whose step is on the fragile rung write
        # no line, kept or rejected, and nothing is recorded as failed.
        bare = Path(tmp) / "bare"
        (bare / STORE).mkdir(parents=True)
        run = _memory_run(bare, "barred")["run"]
        made = {"prose_ref": 1, "word": "Go", "row_identity": ["XCUIElementTypeButton", "goA", "Go"], "confidence": 0.9,
                "from_memory": False, "locked_at": "2026-12-11T10:00:00+00:00", "rung": "id"}
        barred = [dict(made, source="probe"), dict(made, source="shown"), dict(made, source="trial", rung=FRAGILE_RUNG),
                  dict(made, source="person", row_identity=None)]
        _expect(_remember(run, barred, "rejected", None) == {} and _remember(run, barred, "kept", "c" * 64) == {}
                and stored(bare) == [],
                f"AC-AS9.5(b), AC-AS9.6: a probe, shown or fragile lock appends no line, got {stored(bare)!r}")
        _expect(_remember(run, [dict(made, source="person", confidence=None)], "rejected", None) == {}
                and [(line["source"], line["status"], line["seal_manifest_sha256"]) for line in stored(bare)]
                == [("person", "rejected", None)],
                f"AC-AS9.6: a rejected person lock is written, got {stored(bare)!r}")
        # The rung is read from the act that tapped the lock's row. The fixture's device takes no tap by
        # position, so the fragile act is this run's own log with its act line naming the fragile rung.
        fragile = _memory_run(bare, "fragile")
        fragile["hold"]("goC")
        logged = _lines(fragile["run"] / "author-steps.jsonl")
        by_position = [dict(row, authored_rung=FRAGILE_RUNG) if row.get("phase") == "act" else row for row in logged]
        _expect([lock.get("rung") for lock in _memory_locks(fragile["run"], logged)] == ["id"]
                and [lock.get("rung") for lock in _memory_locks(fragile["run"], by_position)] == [FRAGILE_RUNG],
                "the memory reads a lock's rung from the act that tapped its row")
        _expect(_remember(fragile["run"], _memory_locks(fragile["run"], by_position), "rejected", None) == {}
                and _remember(fragile["run"], _memory_locks(fragile["run"], by_position), "kept", "c" * 64) == {}
                and len(stored(bare)) == 1,
                f"AC-AS9.5(b), AC-AS9.6: a lock whose step is on the fragile rung appends no line, got {stored(bare)!r}")

        # AC-AS9.1(b): a store that cannot be written is recorded, and the outcome stands, sealed or rejected.
        for name, decision, status in (("unwritable-seal", approve, "authored"),
                                       ("unwritable-reject", {"decision": "reject", "reason": "wrong row"}, "attempted_and_failed")):
            blocked = Path(tmp) / name
            blocked.mkdir()
            (blocked / STORE).write_text("not a folder\n", encoding="utf-8")
            w = _memory_run(blocked, name)
            _expect(w["see"](1).get("memory") == "unavailable", "AC-AS9.1(a): a store that is not a folder is unavailable")
            w["hold"]("goA")
            choices = all_keep(w["run"]) if status == "authored" else dict(all_keep(w["run"]), **{lock_item(w["run"]): "reject"})
            rc, out = w["decide"](dict(decision, decisions=choices))
            meta = meta_of(w["run"])
            _expect(rc == 0 and meta.get("status") == status and str(meta.get("memory_write_failed")).startswith("unwritable")
                    and (blocked / STORE).read_text(encoding="utf-8") == "not a folder\n"
                    and (status != "authored" or (w["run"] / "seal-manifest.json").exists())
                    and (status == "authored" or meta.get("failure_reason") == "review_rejected: wrong row"),
                    f"AC-AS9.1(b): an unwritable store records memory_write_failed and the outcome stands, "
                    f"rc={rc} out={out!r} meta={ {key: meta.get(key) for key in ('status', 'memory_write_failed')}!r}")

        # AC-AS9.4: a record that holds a credential value from the intake's env file is not written.
        quiet = Path(tmp) / "quiet"
        (quiet / STORE).mkdir(parents=True)
        w = _memory_run(quiet, "secret", env_text="FIXTURE_LOGIN=goA\n")
        w["hold"]("goA")
        rc, out = w["decide"](dict(approve, decisions=all_keep(w["run"])))
        meta = meta_of(w["run"])
        _expect(rc == 0 and meta.get("status") == "authored" and meta.get("memory_skipped") == "secret"
                and "memory_write_failed" not in meta and stored(quiet) == [],
                f"AC-AS9.4: a record that holds a credential value is skipped and recorded, rc={rc} out={out!r} "
                f"stored={stored(quiet)!r}")
        # F38 (AC-AS9.4): "equals or contains", for a value of any length and in any case. The word of a line is
        # case-folded before the test.
        for name, env_text in (("short", "FIXTURE_USER=demo1\n"), ("cased", "FIXTURE_SITE=MyFixtureSite\n")):
            w = _memory_run(quiet, name, env_text=env_text)
            for label in ("Howdy, demo1", "Howdy, DEMO1") if name == "short" else ("MYFIXTURESITE", "open  myfixturesite now"):
                held = dict(made, word=label, row_identity=["XCUIElementTypeButton", "goA", label], source="trial")
                noted = _remember(w["run"], [held, dict(made, source="trial")], "kept", "c" * 64)
                lines = stored(quiet)
                _expect(noted == {"memory_skipped": "secret"} and [line["word"] for line in lines] == ["go"],
                        f"AC-AS9.4(a): {label!r} holds a credential value and is not written, the next lock is, got {noted!r} {lines!r}")
                (quiet / STORE / f"{_MEMORY_APP}.jsonl").unlink()
            _expect(not _matches_env_value(w["run"], "Howdy, DEMO1"), "typed text keeps its own, narrower test")

        # F37 (AC-AS9.1(b)): an error inside the memory write changes no outcome, and no exception leaves the command.
        import author_memory

        real = author_memory.append

        def boom(*_args, **_kwargs):
            raise RuntimeError("fixture: the write fails")

        for name, decision, status in (("boom-seal", approve, "authored"),
                                       ("boom-reject", {"decision": "reject", "reason": "wrong row"}, "attempted_and_failed")):
            w = _memory_run(quiet, name)
            w["hold"]("goA")
            choices = all_keep(w["run"]) if status == "authored" else dict(all_keep(w["run"]), **{lock_item(w["run"]): "reject"})
            author_memory.append = boom
            try:
                rc, out = w["decide"](dict(decision, decisions=choices))
            finally:
                author_memory.append = real
            meta = meta_of(w["run"])
            _expect(rc == 0 and out.get("status") and meta.get("status") == status
                    and meta.get("memory_write_failed") == "error: RuntimeError",
                    f"AC-AS9.1(b): an error in the memory write is recorded and the outcome is printed, rc={rc} out={out!r} "
                    f"meta={ {key: meta.get(key) for key in ('status', 'memory_write_failed')}!r}")


def _selftest_stop_record() -> None:
    """AS75 (AC-AS12.3): a stopped run names its reason, keeps every trial record written so far and the
    last observe's page source, and lists each missing record or view as unavailable with a reason, never
    as written. Every stop goes through _write_failed, the one place that sets attempted_and_failed."""
    import ast
    import contextlib
    import io

    from author_views import FINGERPRINT, VIEW_FILES

    def quiet(fn, *args, **kwargs) -> int:
        with contextlib.redirect_stdout(io.StringIO()):
            return fn(*args, **kwargs)

    def meta_of(run: Path) -> dict:
        return json.loads((run / "author-meta.json").read_text(encoding="utf-8"))

    def listed(run: Path) -> dict:
        return {item["name"]: item["reason"] for item in meta_of(run).get("unavailable") or []}

    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))

    def writes(function) -> bool:
        """Does it use the status anywhere but in a comparison or in what it prints?"""
        parents = {child: parent for parent in ast.walk(function) for child in ast.iter_child_nodes(parent)}
        for node in ast.walk(function):
            if not (isinstance(node, ast.Constant) and node.value == "attempted_and_failed"):
                continue
            above = parents.get(node)
            while above is not None and not isinstance(above, (ast.Compare, ast.stmt)):
                above = parents.get(above)
            printed = isinstance(above, ast.Expr) and isinstance(above.value, ast.Call) and getattr(above.value.func, "id", None) == "print"
            if not printed and not isinstance(above, ast.Compare):
                return True
        return False

    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and not node.name.startswith("_selftest")]
    writers = [node.name for node in functions if writes(node)]
    _expect(writers == ["_write_failed"], f"AC-AS12.3: one function ends a run attempted_and_failed, got {writers}")
    for body in ('meta.update(status="attempted_and_failed")', 'meta.update({"status": "attempted_and_failed"})',
                 'meta["status"] = "attempted_and_failed"', 'return dict(meta, status="attempted_and_failed")'):
        _expect(writes(ast.parse(f"def other(meta):\n    {body}").body[0]), f"F40: a second writer is seen when it says {body}")
    for body in ('return meta["status"] == "attempted_and_failed"', 'print(json.dumps({"status": "attempted_and_failed"}))'):
        _expect(not writes(ast.parse(f"def other(meta):\n    {body}").body[0]), f"a reader is no writer: {body}")

    f = _review_fixtures()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # The device is lost after a judged trial: the stop of AC-AS5.1, `no_progress: device_lost`.
        run = root / "lost-after-a-trial"
        f["pin"](run, f["go_steps"])
        (run / "author-session.json").write_text(json.dumps({"session_id": "s"}) + "\n", encoding="utf-8")
        quiet(run_observe, run, 1, xml_text=f["twins"], clock=_Clock())
        quiet(run_act, run, 1, candidate_id=f["cid"](run, "goA"), authored_rung="id", gesture="tap", clock=_Clock(),
              fetch=f["then"](f["twins"], f["elsewhere"]), min_polls=1, prose_ref=1, expect="stay", confidence=0.9,
              reason="the first Go")
        quiet(run_observe, run, 1, xml_text=f["elsewhere"], clock=_Clock())
        before = (run / "author-steps.jsonl").read_bytes()
        lines = _lines(run / "author-steps.jsonl")
        _expect(len([line for line in lines if line.get("trial_result")]) == 1 and lines[-1].get("phase") == "observe",
                f"the stop fixture holds one judged trial and ends on an observe, lines={len(lines)}")
        last_source = lines[-1]["page_source_path"]

        def unreachable(*_args, **_kwargs):
            raise ConnectionError("the rebuild's new session did not open")

        saved = globals()["_rebuild"]
        globals()["_rebuild"] = unreachable
        try:
            code = quiet(run_observe, run, 1, xml_text=f["elsewhere"], clock=_Clock(),
                         transport=_FlakyDevice(f["twins"], dead=True))
        finally:
            globals()["_rebuild"] = saved
        meta, names = meta_of(run), listed(run)
        _expect(code == 3 and meta.get("status") == "attempted_and_failed" and meta.get("failure_reason") == DEVICE_LOST,
                f"AC-AS12.3(a): the device_lost stop names its reason, code={code} meta={meta!r}")
        _expect((run / "author-steps.jsonl").read_bytes() == before and (run / last_source).is_file(),
                "AC-AS12.3(b): the folder holds every trial record written so far and the last observe's page source")
        _expect(names.get("author-plan.json") == "missing" and names.get("author-ir.json") == "missing"
                and names.get("author-start-prose.txt") == "missing" and names.get("replay script") == "missing"
                and all(names.get(view) == "author-ir.json missing" for view in VIEW_FILES)
                and names.get(FINGERPRINT) == "author-ir.json missing",
                f"AC-AS12.3(c): each missing record and view is listed unavailable with a reason, got {names}")
        _expect(meta.get("views") == [] and not [name for name in names if (run / name).is_file()]
                and not {"author-steps.jsonl", "author-start.json", last_source} & set(names),
                f"AC-AS12.3(d): nothing missing is named as written, and nothing written is listed missing, "
                f"views={meta.get('views')!r} names={names}")

        # The last observe's page source is gone when the run stops: it is listed, by its path.
        run = root / "source-gone"
        run.mkdir()
        _write_intake(run)
        quiet(run_observe, run, 1, xml_text=STUDIO_FIXTURE_XML, clock=_Clock())
        source = _lines(run / "author-steps.jsonl")[-1]["page_source_path"]
        (run / source).unlink()
        code = quiet(run_observe, run, 1, clock=_Clock(), transport=_FlakyDevice(STUDIO_FIXTURE_XML, dead=True))
        names = listed(run)
        _expect(code == 3 and meta_of(run).get("failure_reason") == DEVICE_LOST and names.get(source) == "missing"
                and "author-steps.jsonl" not in names,
                f"AC-AS12.3(c): a last observe whose page source is missing is listed unavailable, code={code} names={names}")

        # A stop before any observe: there is no log and no page source to hold, and the record says so.
        run = root / "no-observe"
        run.mkdir()
        _write_intake(run)
        code = quiet(run_observe, run, 1, clock=_Clock(), transport=_FlakyDevice(STUDIO_FIXTURE_XML, dead=True))
        names = listed(run)
        _expect(code == 3 and names.get("author-steps.jsonl") == "missing"
                and names.get("last observe page source") == "no observe was recorded",
                f"AC-AS12.3(c): a run that stops before any observe lists the log and the page source, code={code} names={names}")

        # finalize's stop: the prose changed after the start record pinned it.
        run = root / "prose-changed"
        run.mkdir()
        (run / "prose.md").write_text("1. Tap Create.\n", encoding="utf-8")
        (run / "author-start.json").write_text(json.dumps({
            "prose_path": str(run / "prose.md"), "prose_sha256": "0" * 64, "word_table": []}) + "\n", encoding="utf-8")
        (run / "author-meta.json").write_text(json.dumps({"status": "draft", "script_path": "flow.py"}) + "\n", encoding="utf-8")
        code = quiet(finalize, run, ledger=root / "ledger.jsonl")
        meta, names = meta_of(run), listed(run)
        _expect(code == 2 and meta.get("failure_reason") == "prose_changed" and names.get("flow.py") == "missing"
                and names.get("author-steps.jsonl") == "missing" and meta.get("views") == []
                and all(view in names for view in VIEW_FILES) and "author-start.json" not in names,
                f"AC-AS12.3: finalize's prose_changed stop names its reason and lists what is missing, code={code} "
                f"meta={meta!r}")


# ---------------------------------------------------------------------------------------------
# Review fix round 3 (F22 to F41): the findings of the code review of Waves 2 to 6
# ---------------------------------------------------------------------------------------------


def _selftest_signed_stale() -> None:
    """F22 (AC-AS6.14, last sentence; Table R1 row 1): a signed-form ask after an act with no observe since is
    refused stale_observe, before any form, by ask-status and by ask-open. After an observe it opens."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "signed-stale"
        run.mkdir()
        records = _aa60_records(run)
        _sealable(run, records[:2], [dict(_AA60_STEP)], prose=_SEED8_PROSE)
        forms = _FakeForms()
        row = next(item["node_id"] for item in records[0]["candidates"] if item.get("node_id"))
        source = _proposal(run, "signed.json", observe_path="sources/observe-0001.xml", rows=[row])
        raw = json.dumps(dict(json.loads(source.read_text(encoding="utf-8")), step_index=1))
        before = _read_jsonl(run / "author-steps.jsonl")
        for label, (rc, out) in (("ask-status --input", _out_of(ask_status_input, run, raw)),
                                 ("ask-open", _out_of(ask_open, run, 1, source, start=forms))):
            _expect(rc == 2 and out.get("reason") == "stale_observe" and out.get("next") == "observe" and out.get("sentence")
                    and forms.started == [] and not (run / PAUSE_STATE).exists() and not (run / "asks").exists()
                    and _read_jsonl(run / "author-steps.jsonl") == before,
                    f"AC-AS6.14: {label} refuses a signed-form ask with no observe after the latest act, rc={rc} out={out!r}")
        _append_jsonl(run / "author-steps.jsonl", records[2])
        rc, out = _out_of(ask_status_input, run, raw)
        _expect(rc == 0 and out.get("status") == "unasked", f"after an observe the signed form is well formed, rc={rc} out={out!r}")
        rc, out = _out_of(ask_open, run, 1, source, start=forms)
        _expect(rc == 0 and forms.started == [("ask", "ask-0001")], f"after an observe it opens, rc={rc} out={out!r}")


def _selftest_back_and_wrong_tap() -> None:
    """F24 (AC-AS6.13(d), Table R5): one ask answered back for the device and wrong_tap for a word. back is
    applied first: the resume checks the screen the form showed, and the wrong tap's own detour stays open."""
    import contextlib
    import io

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        w = _wave3_run(Path(tmp) / "subjects", "back-and-wrong-tap")
        run, device, clock = w["run"], w["device"], w["clock"]
        # A posts screen that does not show "My Site", so the probe fails and the word is due beside the device.
        w["screens"]["posts"] = AA60_SITE_XML.replace("site-title-button", "posts-back-button").replace(
            "LDATm Localhost Test Site", "Posts")
        w["act"](1, "site-title-button", helper="probe", probe_for=["E", "My Site"], confidence=0.9, reason="look")
        w["see"](1)
        w["act"](1, "posts-back-button", helper="return")
        w["see"](1)
        due = w["state"]()["due"]
        _expect(set(due) == {"device", ("E", "My Site")}, f"the device and the word are both due, got {due!r}")
        ask = _device_ask(w, "My Site", "E")
        ask["decisions"].append(dict(ask["decisions"][0], reasoning="no item reads My Site"))
        rc, out = _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms(), transport=device)
        record = w["lines"]()[-2]
        shown = record["decisions"][0]["cited_observe_path"]
        _expect(rc == 0 and shown == "sources/observe-0005.xml", f"the form shows the detour's start, rc={rc} record={record!r}")
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "back"}, {"position": 1, "answer": "wrong_tap"}])
        _out_of(ask_status, run, "ask-0001")

        device.at = "sign-in"
        rc, out = _out_of(resume, run, transport=device, clock=clock)
        last = _resumes(run)[-1]
        _expect(rc == PAUSED_EXIT and last.get("anchor") == {"row_set": shown} and last.get("return_check") == "failed",
                f"AC-AS6.13(d): a screen the form never showed does not pass, rc={rc} last={last!r}")
        device.at = "site"
        rc, out = _out_of(resume, run, transport=device, clock=clock)
        last = _resumes(run)[-1]
        state = w["state"]()
        _expect(rc == 0 and last.get("result") == "matched" and last.get("anchor") == {"row_set": shown}
                and last.get("return_check") == "passed" and not (run / PAUSE_STATE).exists(),
                f"AC-AS6.13(d): the screen in the form's picture passes, rc={rc} out={out!r} last={last!r}")
        _expect("device" not in state["due"] and state["off_path"] == (3, False, (6, "Continue"))
                and (6, "Continue") not in state["locks"] and state["seen"] is None,
                f"Table R5: back closes its own detour, and the wrong tap's detour stays open from line 3, "
                f"got due={state['due']!r} off_path={state['off_path']!r} locks={state['locks']!r}")


def _selftest_resume_row_set() -> None:
    """F25 (R1; AC-IB4.2 as amended): the last act left its screen and no plan names its arrival anchor, so the
    resume compares the row set with the signed-form ask's cited observe. Its first cited row is no check: here
    two rows carry its name, and the screen has not moved."""
    from author_forms import form_paths, form_token, write_answer

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "subjects"
        (root / "toolchains" / "appium" / "wda-derived").mkdir(parents=True)
        twice = AA60_SITE_XML.replace('name="Blog Details Table"', 'name="site-title-button"', 1)
        _expect(query_count(twice, "site-title-button") == 2, "the fixture's cited name is on two rows")
        for name, at, launch, want in (("unmoved", "site", None, "matched"), ("moved", "posts", "posts", "blocked")):
            run = _paused_run(root, f"row-set-{name}")
            (run / "author-plan.json").unlink()
            lines = [row for row in _read_jsonl(run / "author-steps.jsonl")
                     if row.get("probe") is not True and row.get("helper") != "return"
                     and row.get("page_source_path") not in ("sources/observe-0003.xml", "sources/observe-0004.xml")]
            observe = next(row for row in lines if row.get("page_source_path") == "sources/observe-0002.xml")
            observe.update(_observed(run, 2, twice, "observe-0002.xml"))
            _write_lines(run / "author-steps.jsonl", lines)
            device = _FakeDevice(dict(_SCREENS, site=twice), "site", {}, launch=launch)
            device.alive.add("live-1")
            pause(run, open_kind="ask", open_id="ask-0001", arm="A", transport=device, clock=_TickClock())
            paths = form_paths(run, "ask", "ask-0001")
            write_answer(paths, form_token(paths["token"]), {"ask_id": "ask-0001", "choice": "A"})
            device.at = at
            rc, out = _out_of(resume, run, transport=device, clock=_TickClock())
            last = _resumes(run)[-1]
            _expect((rc == 0) == (want == "matched") and last.get("result") == want
                    and last.get("anchor") == {"row_set": "sources/observe-0002.xml"},
                    f"AC-IB4.2: with no arrival anchor a resume on the {name} screen is {want}, checked by the row set, "
                    f"rc={rc} out={out!r} last={last!r}")

        # CQ-AS122 (2026-12-13): which names are a row to look for. The plan a refused stamp left names an
        # anchor, and so may an accepted stamp's steps; a name on no row, or on two, names no row.
        by_rows = {"row_set": "sources/observe-0002.xml"}
        step = {"step_index": 1, "arrival_query": "site-title-button"}
        for label, page, files, want in (
            ("a plan no stamp accepted", AA60_SITE_XML, {"author-plan.json": step}, by_rows),
            ("an accepted step, on one row", AA60_SITE_XML, {"author-ir.json": step}, "site-title-button"),
            ("an accepted step, on two rows", twice, {"author-ir.json": step}, by_rows),
            ("an accepted step, on no row", AA60_SITE_XML, {"author-ir.json": dict(step, arrival_query="Nowhere")}, by_rows),
            ("an accepted step and a newer plan", AA60_SITE_XML,
             {"author-ir.json": step, "author-plan.json": dict(step, arrival_query="Posts")}, "site-title-button"),
        ):
            run = _paused_run(root, "anchor-" + label.replace(" ", "-").replace(",", ""))
            (run / "author-plan.json").unlink()
            for file_name, named in files.items():
                (run / file_name).write_text(json.dumps({"steps": [named]}) + "\n", encoding="utf-8")
            lines = [_observed(run, 1, AA60_SIGN_IN_XML, "observe-0001.xml"),
                     _committed(candidate_id="c2", settle_outcome="departed"),
                     _observed(run, 2, page, "observe-0002.xml"), *_asked("ask-0001", 1, "A")]
            got = _resume_anchor(run, lines)
            _expect(got == want, f"AC-IB4.2, CQ-AS122: {label}: the resume check is {want!r}, got {got!r}")
        # The act's own row, where the act stayed: named by one row it is looked for, by two it is not.
        for label, page, want in (("one row", AA60_SITE_XML, "site-title-button"), ("two rows", twice, by_rows)):
            run = _paused_run(root, "own-row-" + label.replace(" ", "-"))
            (run / "author-plan.json").unlink()
            first = _observed(run, 1, AA60_SITE_XML, "observe-0001.xml")
            cid = next(row["candidate_id"] for row in first["candidates"] if row.get("node_id") == "site-title-button")
            lines = [first, _committed(candidate_id=cid, settle_outcome="present"),
                     _observed(run, 2, page, "observe-0002.xml"), *_asked("ask-0001", 1, "A")]
            got = _resume_anchor(run, lines)
            _expect(got == want, f"AC-IB4.2, CQ-AS122: the act's row, on {label}: the resume check is {want!r}, got {got!r}")


def _selftest_act_screen() -> None:
    """F26 (AC-AS4.2(a), CQ-AS77): a rebuild, the resume check and the review read an act's row on the observe
    the act was taken on, the last one before it, whatever step_index that observe carries."""
    import contextlib
    import io

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        w = _wave3_run(Path(tmp) / "subjects", "act-screen")
        run, device = w["run"], w["device"]
        # Chosen from the site screen, which was read at step_index 1, and numbered step 0.
        cid = w["node"]("site-title-button")
        older = next(row for row in w["lines"]() if row.get("phase") == "observe" and row.get("step_index") == 0)
        _expect(any(row["candidate_id"] == cid and row.get("node_id") != "site-title-button" for row in older["candidates"]),
                "on the older observe at step_index 0 the same candidate id is another row")
        w["act"](0, "site-title-button", prose_ref=6, expect="leave", confidence=0.9, reason="open it")
        lines = w["lines"]()
        _setup, committed, reason = _rebuild_items(run, lines)
        _expect(reason is None and committed[-1]["selector"] == {"kind": "id", "node_id": "site-title-button"}
                and device.taps[-1] == "site-title-button",
                f"AC-AS4.2(a): the rebuild replays the row that was tapped, got {committed!r} reason={reason!r}")
        here = dict(lines[-1], settle_outcome="present")
        _expect(_resume_anchor(run, [*lines[:-1], here]) == "site-title-button",
                f"AC-IB4.2: the resume check names the act's own row, got {_resume_anchor(run, [*lines[:-1], here])!r}")


def _selftest_withdrawn_probe_lock() -> None:
    """F27 (AC-AS7.4): a wrong_tap answer withdraws the step's probe locks too, under the wrong tap's act line.
    A later form does not list one as found."""
    from author_forms import reproduce_steps

    identity = ["XCUIElementTypeButton", "x", "Posts"]
    lines = [
        {"phase": "observe"}, {"phase": "act", "trial_for": [6, "Continue"], "row_identity": identity},
        {"phase": "observe", "act_line": 2, "trial_result": "worked",
         "lock": [{"prose_ref": 6, "word": "Continue", "source": "trial", "row_identity": identity, "act_line": 2}]},
        {"phase": "act", "probe_for": ["E", "My Site"], "row_identity": identity},
        {"phase": "observe", "act_line": 4, "probe_result": "found",
         "lock": [{"prose_ref": "E", "word": "My Site", "source": "probe", "row_identity": identity, "act_line": 4}]},
    ]
    told = [step for step in reproduce_steps(lines, []) if "found by a probe" in step]
    _expect(len(told) == 1 and "My Site" in told[0], f"the standing probe lock is listed, got {told!r}")
    answer = {"phase": "ask_answer", "act_line": 2, "lock_withdrawn": [
        {"prose_ref": 6, "word": "Continue", "act_line": 2}, {"prose_ref": "E", "word": "My Site", "act_line": 2}]}
    steps = reproduce_steps([*lines, answer], [])
    _expect(steps == [], f"AC-AS7.4: no lock that the wrong_tap answer withdrew is listed, got {steps!r}")
    again = {"phase": "observe", "act_line": 4, "lock": [dict(lines[4]["lock"][0])]}
    _expect(len(reproduce_steps([*lines, answer, again], [])) == 1, "a later lock of the same word is listed")


def _selftest_undeclared_effect() -> None:
    """F23 (AC-AS10.1(d), AC-AS2.14, AC-AS13.8): the command line refuses prose_ref without expect, confidence
    and a one-line reason. A trial line with none, as an older run wrote it, is read as leave everywhere: the
    wait, the judge, the fold and the locator map."""
    import contextlib
    import io

    from author_stamp import _ir_locks
    from author_views import _effect

    f = _review_fixtures()
    twins, elsewhere, cid, then = f["twins"], f["elsewhere"], f["cid"], f["then"]
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "cli"
        f["pin"](run, f["go_steps"])
        with contextlib.redirect_stdout(io.StringIO()):
            run_observe(run, 1, xml_text=twins, clock=_Clock())
        before = _read_jsonl(run / "author-steps.jsonl")
        base = ["act", "--run-dir", str(run), "--step-index", "1", "--candidate-id", cid(run, "goA"), "--rung", "id",
                "--gesture", "tap", "--prose-ref", "1"]
        full = {"expect": ["--expect", "leave"], "confidence": ["--confidence", "0.9"], "reason": ["--free-text", "-"]}
        for missing, body in (("expect", '{"reason": "the first Go"}'), ("confidence", '{"reason": "the first Go"}'),
                              ("reason", "{}"), ("reason", '{"reason": "two\\nlines"}'), ("reason", '{"reason": "  "}')):
            argv = base + [part for name, parts in full.items() if name != missing or name == "reason" for part in parts]
            old, sys.stdin = sys.stdin, io.StringIO(body)
            try:
                rc, out = _out_of(main, argv)
            finally:
                sys.stdin = old
            _expect(rc == 2 and out.get("refused") == "act_fields" and out.get("next") == "fix_call"
                    and out.get("fields") == [missing] and _read_jsonl(run / "author-steps.jsonl") == before,
                    f"AC-AS10.1(d): act with prose_ref and no {missing} is refused before any line, rc={rc} out={out!r}")

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        run = Path(tmp) / "older"
        f["pin"](run, f["go_steps"])
        clock = _Clock()
        run_observe(run, 1, xml_text=twins, clock=clock)
        run_act(run, 1, candidate_id=cid(run, "goA"), authored_rung="id", gesture="tap", clock=clock,
                fetch=then(twins, twins), min_polls=1, prose_ref=1, confidence=0.9, reason="the first Go")
        reads: list[int] = []

        def slow() -> str:
            # The next screen is drawn on the third read.
            reads.append(1)
            return twins if len(reads) < 3 else elsewhere

        clock.sleep(0.2)
        rc = run_observe(run, 1, loader=slow, clock=clock)
        rows = _lines(run / "author-steps.jsonl")
        _expect(rc == 0 and len(reads) == 4 and rows[-1].get("trial_result") == "worked" and rows[-1].get("judge_wait_s", 0) > 0
                and (1, "Go") in _walk_state(run, rows)["locks"] and 1 in _walk_state(run, rows)["last_leave"],
                f"AC-AS2.14: a trial with no expect waits for its screen as a leave, rc={rc} reads={len(reads)} line={rows[-1]!r}")
        _expect(_effect(rows, _ir_locks(run, rows)[0]["evidence"]["act_line"]) == "leave",
                f"AC-AS13.8: the locator map names its effect, got {_effect(rows, 2)!r}")


def _selftest_failed_step_act() -> None:
    """AC-AS2.15, CQ-AS123 (2026-12-13): a tap that should stay and whose row is gone, in a step that names no
    word. The next observe records it as failed and opens its detour; one return tap closes it. The review shows
    it with its prose step, and it is no plan step."""
    import contextlib
    import io

    from author_forms import render_review_html, reproduce_steps, review_screens
    from author_walk import _device_decision, step_acts

    f = _review_fixtures()
    screen, node, target, then, cid = f["screen"], f["node"], f["target"], f["then"], f["cid"]
    grid = screen(node("p1", "Photo one", 16), node("p2", "Photo two", 120), node("sync", "Sync", 220), node("done", "Done", 300))
    chosen = screen(node("p1", "Photo one", 16, value="chosen"), node("p2", "Photo two", 120), node("sync", "Sync", 220),
                    node("done", "Done", 300), node("count", "1 chosen", 16))
    preview = screen(node("big", "Preview", 16), node("back", "Back", 120))
    table = [{"prose_ref": "1", "text": "Choose one photo.", "targets": []},
             {"prose_ref": "2", "text": 'Turn on "Sync".', "targets": [target("Sync", 0)]},
             {"prose_ref": "E", "text": "Welcome", "targets": [target("Welcome", 1, "arrival")]}]
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)

        def walk(name: str):
            run = root / name
            f["pin"](run, table)
            _write_intake(run)
            run_observe(run, 1, xml_text=grid, clock=_Clock())

            def act(row: str, before: str, after: str, ref=1, **over) -> int:
                fields = {"prose_ref": ref, "expect": "stay", "confidence": 0.9, "reason": "the photo the step means"}
                if over:
                    fields = over
                return run_act(run, ref, candidate_id=cid(run, row), authored_rung="id", gesture="tap", clock=_Clock(),
                               fetch=then(before, after), min_polls=1, **fields)

            return run, act, lambda: _lines(run / "author-steps.jsonl")

        run, act, lines = walk("mis-tap")
        _expect(act("p2", grid, preview) == 0 and lines()[-1].get("settle_outcome") == "departed",
                f"the tap opens the photo, and its row is gone: {lines()[-1]!r}")
        _expect(run_observe(run, 1, xml_text=preview, clock=_Clock()) == 0, "the judging observe is written")
        judged = lines()[-1]
        _expect((judged.get("act_result"), judged.get("act_outcome"), judged.get("act_line")) == ("failed", "left_screen", 2)
                and judged.get("off_path_set") == {"start_line": 1, "return_taken": False, "word": [1, "step 1"]}
                and (judged.get("latches") or {}).get("off_path") == {"return_taken": False, "word": [1, "step 1"]}
                and not judged.get("trial_result") and not judged.get("ask_due_set"),
                f"AC-AS2.15: the judging observe records the failed step act and opens its detour, got "
                f"{ {key: judged.get(key) for key in ('act_result', 'act_outcome', 'act_line', 'off_path_set', 'latches')} }")
        _expect(act("big", preview, preview) == 2 and lines()[-1].get("cause") == "off_path",
                f"AC-AS4.1: no act is taken on the wrong screen, got {lines()[-1]!r}")
        _expect(act("back", preview, grid, helper="return") == 0, "the one return tap is taken")
        run_observe(run, 1, xml_text=grid, clock=_Clock())
        _expect(lines()[-1].get("return_check") == "passed" and "off_path" not in (lines()[-1].get("latches") or {}),
                f"AC-AS4.1: the return check closes the detour, got {lines()[-1]!r}")
        p1 = cid(run, "p1")
        _expect(act("p1", grid, chosen) == 0, "the second photo is tapped")
        run_observe(run, 1, xml_text=chosen, clock=_Clock())
        rows = lines()
        _expect(not any(rows[-1].get(key) for key in ("act_result", "off_path_set", "act_line")),
                f"a stay act whose row is still there has nothing to judge, though the row set changed: {rows[-1]!r}")
        _expect([row.get("candidate_id") for row in step_acts(rows)] == [p1],
                f"section 2, Step's act: the failed step act is a detour: {step_acts(rows)!r}")
        told = reproduce_steps(rows, [(1, "step 1")])
        _expect(told == ["For prose step 1: tapped the button “Photo two”: left this screen."],
                f"AC-AS7.4: the steps to reproduce of its device ask name the tap that left, got {told!r}")
        ir = {"steps": [{"step_index": 1, "prose_ref": [1]}]}
        request = _review_request(run, rows, ir, [])
        back = request["steps"][0].get("taken_back")
        _expect(isinstance(back, list) and len(back) == 1 and back[0].get("prose_ref") == 1
                and back[0].get("observe_path") == "sources/observe-0001.xml" and back[0].get("outcome") == "left_screen"
                and back[0].get("reason") == "the photo the step means" and request.get("taken_back") == []
                and "sources/observe-0001.xml" in request["screens"],
                f"AC-AS8.3: the review lists the act with its prose step, got {back!r}")
        page = render_review_html(request, "t", review_screens(run, request))
        _expect(page.count('class="taken-back"') == 1 and "Failed act, taken back" in page and "“Photo two”" in page
                and "left this screen" in page.split('class="taken-back"')[1].split("</section>")[0]
                and page.index('class="taken-back"') > page.index("<h2>Step 1</h2>"),
                "AC-AS8.3: the review page shows the failed step act inside its step")
        loose = _review_request(run, rows, {"steps": []}, [])
        _expect(len(loose.get("taken_back") or []) == 1
                and 'class="taken-back"' in render_review_html(loose, "t", review_screens(run, loose)),
                f"AC-AS8.3: an act whose prose step no plan step names is still shown, got {loose.get('taken_back')!r}")
        _expect(_review_items(run, rows[:1], {"steps": []}, {"prose_unnumbered": False, "deviations": {}}, [])
                == _review_items(run, rows, {"steps": []}, {"prose_unnumbered": False, "deviations": {}}, []),
                "AC-AS8.3: a failed step act raises no item of its own")

        # An own word the act settled is open again, and an alert on the next screen leaves the act unjudged.
        run, act, lines = walk("word")
        detail = screen(node("detail", "Sync details", 16), node("back", "Back", 120))
        _expect(act("p2", grid, detail, ref=2) == 0 and lines()[-1].get("settled") == [[2, "Sync"]]
                and not lines()[-1].get("trial_for"), f"the act settles the own word its screen shows once: {lines()[-1]!r}")
        run_observe(run, 2, xml_text=screen(
            '<XCUIElementTypeAlert type="XCUIElementTypeAlert" name="Allow" label="Allow" visible="true" x="40" y="300" '
            'width="300" height="200">' + node("ok", "OK", 60) + "</XCUIElementTypeAlert>"), clock=_Clock())
        waits = lines()[-1]
        _expect(waits.get("act_result") == "alert" and waits.get("act_line") == 2 and not waits.get("trial_result")
                and (waits.get("latches") or {}).get("judge_pending") is True,
                f"AC-AS1.5: an alert the test does not name leaves the act unjudged, got {waits!r}")
        run_observe(run, 2, xml_text=detail, clock=_Clock())
        _expect(lines()[-1].get("act_result") == "failed" and (2, "Sync") not in _walk_state(run, lines())["settled"],
                f"AC-AS2.15: the word waits for an act that works, got {lines()[-1]!r}")
        state = _walk_state(run, lines())
        _expect(_device_decision(dict(state, due={"device": "device_off_path"}),
                                 [{"prose_ref": 2, "phrase": "step 2", "rows": [], "pick": None, "confidence": None}]) == 0,
                "AC-AS6.2(d): a device ask names the detour by its prose step")
        # AC-AS2.11: a word counts as typed only when a step's act typed it.
        words = {2: {"targets": [{"word": "Hello", "position": 0}]}}
        typed = [{"phase": "observe"}, dict(_committed(2, gesture="type", settle_outcome="departed"), prose_ref=2, typed_word=0)]
        taken = [*typed, {"phase": "observe", "act_line": 2, "act_result": "failed"}]
        _expect(len(_typed_pairs(typed, words)) == 1 and _typed_pairs(taken, words) == set(),
                f"AC-AS2.11: text typed by an act that was taken back covers no word, got {_typed_pairs(taken, words)!r}")


def _selftest_steady_sets() -> None:
    """F28 (AC-AS2.14): the wait and the judge compare one thing, the set of row identities. A screen that only
    gains a second row of an identity it had is unchanged for both, and is judged at the deadline. --deadline-s
    takes 15 to 120, as the plan's deadline does, and is refused before the gesture otherwise."""
    import contextlib
    import io

    f = _review_fixtures()
    screen, node, cid, then = f["screen"], f["node"], f["cid"], f["then"]
    before = screen(node("goA", "Go", 16), node("goB", "Go", 120), node("item", "Item", 224, "StaticText"))
    after = screen(node("goA", "Go", 16), node("goB", "Go", 120), node("item", "Item", 224, "StaticText"),
                   node("item", "Item", 300, "StaticText"))
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        run = Path(tmp) / "twin-row"
        f["pin"](run, f["go_steps"])
        clock = _Clock()
        run_observe(run, 1, xml_text=before, clock=clock)
        run_act(run, 1, candidate_id=cid(run, "goA"), authored_rung="id", gesture="tap", clock=clock,
                fetch=then(before, after), min_polls=1, prose_ref=1, expect="leave", confidence=0.9, reason="the first Go")
        rc = run_observe(run, 1, loader=lambda: after, clock=clock)
        line = _lines(run / "author-steps.jsonl")[-1]
        _expect(rc == 0 and line.get("trial_result") == "failed" and line.get("judge_deadline_hit") is True
                and "judge_pending" not in line.get("latches", {}),
                f"AC-AS2.14: the same set at the deadline is a failed trial, not an open one, rc={rc} line={line!r}")
        lines = _lines(run / "author-steps.jsonl")
        for value in ("600", "14.9", "0", "-1", "inf", "nan"):
            rc, out = _out_of(main, ["act", "--run-dir", str(run), "--step-index", "1", "--candidate-id", cid(run, "goB"),
                                     "--rung", "id", "--gesture", "tap", f"--deadline-s={value}"])
            _expect(rc == 2 and out.get("refused") == "deadline_s must be a number from 15 to 120"
                    and _lines(run / "author-steps.jsonl") == lines,
                    f"AC-AS2.14: --deadline-s {value} is refused before the gesture, rc={rc} out={out!r}")


def _selftest_live_polling() -> None:
    """F40 (AC-AS2.14(a), AC-AS5.1(a)): on a live device the wait reads the session's own source. It ends early
    on two reads of one new screen, or at the deadline on the old one; a read that fails mid-wait opens one new
    session, and the observe starts over and still judges the trial."""
    import contextlib
    import io

    f = _review_fixtures()
    twins, elsewhere, cid, then = f["twins"], f["elsewhere"], f["cid"], f["then"]
    lost = ConnectionError("fixture: the session does not answer")
    cases = (
        # reads of the device; what the judging line must hold; whether the session was reopened
        ("settles", [twins, twins, elsewhere, elsewhere], ("worked", False, elsewhere), False),
        ("stays", [twins], ("failed", True, twins), False),
        ("drops", [twins, lost, elsewhere, elsewhere], ("worked", False, elsewhere), True),
    )
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        for name, sources, (result, hit, shown), reopened in cases:
            run = Path(tmp) / name
            f["pin"](run, f["go_steps"])
            _write_intake(run)
            clock = _Clock()
            run_observe(run, 1, xml_text=twins, clock=clock)
            run_act(run, 1, candidate_id=cid(run, "goA"), authored_rung="id", gesture="tap", clock=clock,
                    fetch=then(twins, twins), min_polls=1, prose_ref=1, expect="leave", confidence=0.9, reason="the first Go")
            device = _ShotDevice(sources, [_fake_png()])
            started = clock.monotonic()
            rc = run_observe(run, 1, transport=device, clock=clock)
            line = _lines(run / "author-steps.jsonl")[-1]
            took = clock.monotonic() - started
            _expect(rc == 0 and line.get("phase") == "observe" and (line.get("trial_result"), line.get("judge_deadline_hit")) == (result, hit)
                    and (run / line["page_source_path"]).read_text(encoding="utf-8") == shown
                    and bool(line.get("session_reopened")) is reopened,
                    f"AC-AS2.14: {name}: rc={rc} got {({key: line.get(key) for key in ('trial_result', 'judge_deadline_hit', 'session_reopened')})!r}")
            waited = device.calls.index("capture")
            _expect(took >= 15 and waited > 2 if hit else took < 15 and waited == len(sources),
                    f"AC-AS2.14(a): {name}: the wait ends on two reads in a row of one new screen, never on the first "
                    f"changed read, else at the deadline; took {took}s over {waited} reads")


def _selftest_words_after_withdrawal() -> None:
    """F29 (AC-AS1.3, AC-AS8.2): observe lists each named target no standing lock covers, so a word whose lock
    a wrong_tap answer or a failed pick withdrew is listed again, and a word the person picked is not."""
    import contextlib
    import io

    f = _review_fixtures()
    twins, elsewhere, cid, then = f["twins"], f["elsewhere"], f["cid"], f["then"]

    def listed(line: dict) -> list:
        return [(item["prose_ref"], item["word"]) for item in line.get("words") or []]

    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        root = Path(tmp)
        run = root / "wrong"
        f["pin"](run, f["go_steps"])
        _write_intake(run)
        clock = _Clock()
        run_observe(run, 1, xml_text=twins, clock=clock)
        _expect((1, "Go") in listed(_lines(run / "author-steps.jsonl")[-1]), "with no lock the word is listed")
        run_act(run, 1, candidate_id=cid(run, "goA"), authored_rung="id", gesture="tap", clock=clock,
                fetch=then(twins, elsewhere), min_polls=1, prose_ref=1, expect="leave", confidence=0.9, reason="the first Go")
        clock.sleep(1)
        run_observe(run, 2, xml_text=elsewhere, clock=clock)
        _expect((1, "Go") not in listed(_lines(run / "author-steps.jsonl")[-1]), "its own judging observe does not list a locked word")
        ask = {"observe_path": "sources/observe-0003.xml", "step_index": 2, "decisions": [{
            "phrase": "Welcome", "prose_ref": "E", "step_index": 2, "rows": [], "pick": None,
            "reasoning": "no item reads Welcome", "confidence": None}]}
        rc, out = _out_of(ask_open, run, 2, _ask_file(run, ask), start=_FakeForms())
        _expect(rc == 0, f"the ask opens, rc={rc} out={out!r}")
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "wrong_tap"}])
        _out_of(ask_status, run, "ask-0001")
        _unpause(run)
        run_observe(run, 1, xml_text=twins, clock=clock)
        last = _lines(run / "author-steps.jsonl")[-1]
        _expect((1, "Go") not in _walk_state(run, _lines(run / "author-steps.jsonl"))["locks"] and (1, "Go") in listed(last),
                f"AC-AS1.3: after a wrong_tap the word is listed again, got {listed(last)!r}")

        run, ask = _decision_run(root, "picked")
        _out_of(ask_open, run, 1, _ask_file(run, ask), start=_FakeForms())
        _bind_decision(run, "ask-0001", [{"position": 0, "answer": "pick", "row": cid(run, "goA")}])
        _out_of(ask_status, run, "ask-0001")
        _unpause(run)
        clock = _Clock()
        clock.sleep(10)
        run_observe(run, 1, xml_text=twins, clock=clock)
        _expect((1, "Go") not in listed(_lines(run / "author-steps.jsonl")[-1]), "a word the person's pick covers is not listed")
        run_act(run, 1, candidate_id=cid(run, "goA"), authored_rung="id", gesture="tap", clock=clock,
                fetch=then(twins, twins), min_polls=1, prose_ref=1, expect="leave", confidence=0.9, reason="the person's pick")
        clock.sleep(20)
        run_observe(run, 1, xml_text=twins, clock=clock)
        last = _lines(run / "author-steps.jsonl")[-1]
        _expect(last.get("lock_withdrawn") and (1, "Go") in listed(last),
                f"AC-AS1.3: the observe that withdraws a failed pick lists its word, got {listed(last)!r}")


def _selftest_one_act_screen() -> None:
    """F34 (AC-AS14.1(c), CQ-AS102): every reader of a step's screen takes the last observe before its act,
    whatever step_index that observe carries: the review's alert mark and the arrival and completion checks."""
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "alert"
        run.mkdir()
        screen = _alert_xml("Tip", ("Not now", "Rate"))
        tapped = next(row["candidate_id"] for row in page_rows(screen) if row["name"] == "Not now")
        # The alert was read at step_index 1 and answered at step_index 2.
        _sealable(run, [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(),
                        _observed(run, 1, screen, "observe-0002.xml"), _committed(2, candidate_id=tapped, helper="dismiss"),
                        _observed(run, 3, STUDIO_FIXTURE_XML, "observe-0003.xml")],
                  [{"step_index": 1, "prose_ref": [1]},
                   {"step_index": 2, "prose_ref": [], "helper_kind": "dismiss",
                    "assist_trigger": {"type": "XCUIElementTypeAlert", "label": "Tip"}}])
        rows = _read_jsonl(run / "author-steps.jsonl")
        ir = json.loads((run / "author-ir.json").read_text(encoding="utf-8"))
        items = _review_items(run, rows, ir, {"prose_unnumbered": False, "deviations": {"asked": []}, "steps": []}, [])
        marks = [item.get("multi_action") for item in items if item.get("helper_kind")]
        _expect(marks == [True], f"AC-AS14.1(c): the alert the act answered has two actions, got {marks!r}")
        _expect([(span["own"] or {}).get("page_source_path") for span in _step_spans(rows)]
                == ["sources/observe-0001.xml", "sources/observe-0002.xml"],
                "each step's own screen is the one its act was taken on")
        # The arrival check: a row the act's own screen already showed proves no arrival.
        present = next(row["node_id"] for row in rows[2]["candidates"] if row.get("node_id") == "Not now")
        after = dict(rows[4], **_observed(run, 3, screen, "observe-0004.xml"))
        walked = [*rows[:3], dict(rows[3], settle_outcome="departed"), after]
        reasons = _arrival_reasons(run, walked, {"steps": [{}, {"arrival_query": present}]})
        _expect(reasons[1] == "arrival_query", f"AC-IB1.2: a row of the act's own screen is no arrival anchor, got {reasons!r}")


def selftest() -> int:
    _selftest_one_act_screen()
    _selftest_undeclared_effect()
    _selftest_steady_sets()
    _selftest_failed_step_act()
    _selftest_live_polling()
    _selftest_words_after_withdrawal()
    _selftest_signed_stale()
    _selftest_back_and_wrong_tap()
    _selftest_resume_row_set()
    _selftest_act_screen()
    _selftest_withdrawn_probe_lock()
    _selftest_memory_walk()
    _selftest_memory_many()
    _selftest_reject_lock()
    _selftest_memory_write()
    _selftest_stop_record()
    _selftest_views()
    _selftest_wrong_tap()
    _selftest_back_resume()
    _selftest_device_ask()
    _selftest_failed_then_settled()
    _selftest_one_lock_list()
    _selftest_aa60_like()
    _selftest_screenshot()
    _selftest_boot_wait()
    _selftest_device_lost()
    _selftest_decision_ask()
    _selftest_decision_answered()
    _selftest_to_read()
    _selftest_read_answer()
    _selftest_paused_refusal()
    _selftest_exchange_records()
    _selftest_review_exchange()
    _selftest_free_text_run()
    _selftest_decision_resume()
    _selftest_review_locks()
    _selftest_decision_seam()
    _selftest_start_record()
    _selftest_rebuild_block()
    _selftest_act_fields()
    _selftest_observe_walk()
    _review_start_line()
    _review_landing()
    _review_stay_omitted()
    _review_stay_end()
    _review_finalize_observes()
    _selftest_deviation_review()
    _selftest_step_acts_only()
    _selftest_route_cover()
    _selftest_finalize_order()
    _selftest_review_counts()
    table = candidate_table(STUDIO_FIXTURE_XML)
    with tempfile.TemporaryDirectory() as tmp:
        run_dir = Path(tmp)
        xml_path = run_dir / "fixture.xml"
        xml_path.write_text(STUDIO_FIXTURE_XML, encoding="utf-8")
        clock = _Clock()
        boom = _Boom()

        def loader() -> str:
            clock.mono += 1.25
            clock.wall += timedelta(hours=3)
            return xml_path.read_text(encoding="utf-8")

        rc = run_observe(
            run_dir,
            4,
            xml_path=xml_path,
            clock=clock,
            transport=boom,
            loader=loader,
        )
        lines = _lines(run_dir / "author-steps.jsonl")
        _expect(rc == 0 and len(lines) == 1, f"observe must append one line, rc={rc} lines={lines!r}")
        line = lines[0]
        _expect(line["phase"] == "observe", f"phase must be observe, got {line!r}")
        _expect(line["step_index"] == 4, f"step_index missing, got {line!r}")
        _aware(line["started_at"])
        _expect("+" in line["started_at"], f"started_at needs a UTC offset, got {line['started_at']!r}")
        _expect(
            line["duration_s"] == 1.25 and line["page_source_s"] == 1.25,
            f"duration_s and page_source_s must be the monotonic fetch, got {line!r}",
        )
        _expect(boom.calls == 0, "fixture --xml opened a socket")
        _expect(
            line["candidate_count"] == table["candidate_count"] == len(line["candidates"]),
            f"candidate_count must match the visible rows, got {line['candidate_count']!r}",
        )
        dual = [row for row in line["candidates"] if row.get("node_id") == "dualSave"]
        _expect(
            len(dual) == 1 and dual[0]["rungs"]["id"] == "ambiguous" and line["ambiguous_count"] >= 1,
            f"ambiguous_count must include the dualSave id, got {line.get('ambiguous_count')!r} {dual!r}",
        )
        for row in line["candidates"]:
            missing = [key for key in ROW_KEYS if key not in row]
            _expect(not missing and row["visible"] is True, f"row missing {missing} or not visible: {row!r}")
            _expect(
                set(row["rungs"]) == set(RUNG_KEYS) and set(row["match_counts"]) == set(RUNG_KEYS),
                f"row rungs incomplete: {row!r}",
            )
        rel = line["page_source_path"]
        _expect(
            not Path(rel).is_absolute() and (run_dir / rel).read_text(encoding="utf-8") == STUDIO_FIXTURE_XML,
            f"page source was not written under the run folder, got {rel!r}",
        )

        refused = run_dir / "refused"
        refused.mkdir()
        boom2 = _Boom()
        rc_depth = run_observe(
            refused,
            0,
            xml_text=STUDIO_FIXTURE_XML,
            settings={"snapshotMaxDepth": 4},
            transport=boom2,
        )
        _expect(
            rc_depth == 2 and not (refused / "author-steps.jsonl").exists() and boom2.calls == 0,
            f"snapshotMaxDepth must exit 2 and append nothing, rc={rc_depth} calls={boom2.calls}",
        )
        for key, value in (("snapshotMaxChildren", 1), ("useFirstMatch", True)):
            slot = run_dir / key
            slot.mkdir()
            rc_key = run_observe(
                slot,
                0,
                xml_text=STUDIO_FIXTURE_XML,
                settings={key: value},
                transport=_Boom(),
            )
            _expect(
                rc_key == 2 and not (slot / "author-steps.jsonl").exists(),
                f"{key} must exit 2 and append nothing, rc={rc_key}",
            )
        rc_cli = main(
            [
                "observe",
                "--run-dir",
                str(refused),
                "--step-index",
                "0",
                "--xml",
                str(xml_path),
                "--snapshot-max-depth",
                "2",
            ]
        )
        _expect(rc_cli == 2 and not (refused / "author-steps.jsonl").exists(), f"CLI snapshotMaxDepth rc={rc_cli}")

        bare = run_dir / "bare"
        bare.mkdir()
        rc_bare = run_observe(
            bare,
            0,
            xml_text='<XCUIElementTypeButton name="go" label="Go" x="0" y="0" width="8" height="8"/>',
        )
        written = _lines(bare / "author-steps.jsonl")
        _expect(
            rc_bare != 0 and not any(item.get("phase") == "observe" for item in written),
            f"source missing visible must not write a success line, rc={rc_bare} lines={written!r}",
        )

    _selftest_act()
    _selftest_repeated_label()
    _selftest_scroll()
    _selftest_check_absent()
    _selftest_session()
    _selftest_wda_binding()
    _selftest_breaker()
    _selftest_finalize()
    _selftest_finalize_reasons()
    _selftest_finalize_arrival_seal()
    _selftest_route()
    _selftest_ask()
    _selftest_ask_input()
    _selftest_pause_resume()
    _selftest_review_gate()
    _selftest_review_assist()
    _selftest_assist_marks()
    _selftest_fragile_rung()
    _selftest_measure()
    _selftest_type_transport()
    _selftest_text_flag()
    _selftest_text_guards()
    print(
        "selftest: PASS (author_observe_act observe, act, session, breaker, finalize, type transport,"
        " literal --text, secret-like --text, both --text and --text-env,"
        " empty and credential-valued text, dash-leading text, failed gesture)"
    )
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        raise SystemExit(selftest())
    raise SystemExit(main())
