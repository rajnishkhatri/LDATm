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
import hashlib
import json
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

from author_stamp import AA60_SIGN_IN_XML, AA60_SITE_XML, _page_xml, arrival_reason, lint_text
from intake_form import xcuitest_session_capabilities
from ladder_index import STUDIO_FIXTURE_XML, candidate_table
from replay_runtime import SEAL_MANIFEST, ledger_append, seal_manifest
from schema_check import _looks_secret

UNSAFE_SNAPSHOT_KEYS = ("useFirstMatch", "snapshotMaxDepth", "snapshotMaxChildren")
DEFAULT_MIN_POLLS = 2
DEFAULT_DEADLINE_S = 15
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


class _SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)

    def monotonic(self) -> float:
        return time.perf_counter()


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
    """
    run_dir = Path(run_dir)
    clock = clock or _SystemClock()
    stopped = enforce_breaker(run_dir, step_index, clock.now())
    if stopped:
        return stopped
    if unsafe_snapshot_key(settings):
        return 2
    started_at = _stamp(clock.now())
    t0 = clock.monotonic()
    fetch_t = clock.monotonic()
    try:
        if loader is None and xml_text is None and not xml_path:
            if transport is None:
                return 1
            code, sid, status = prepare_session(run_dir, transport)
            if code != 0:
                if status:
                    print(json.dumps({"status": status}))
                return code
            xml_text = transport.fetch_source(sid)
        xml = _load_source(xml_path, xml_text, transport, loader)
    except FileNotFoundError:
        return 1
    page_source_s = clock.monotonic() - fetch_t
    if not source_carries_visible(xml):
        return 2
    table = candidate_table(xml)
    seq = 1
    jsonl_path = run_dir / "author-steps.jsonl"
    if jsonl_path.is_file():
        seq = sum(1 for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line.strip()) + 1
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
    }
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


def _write_no_progress(run_dir: Path, reason: str) -> None:
    path = run_dir / "author-meta.json"
    meta: dict = {}
    if path.is_file():
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            meta = loaded
    meta["status"] = "attempted_and_failed"
    meta["failure_reason"] = reason
    path.write_text(json.dumps(meta) + "\n", encoding="utf-8")


def _fire_breaker(run_dir: Path, step_index: int, why: str) -> int:
    policies = _policies(run_dir)
    if policies.get("on_unlocated_step") == "resolve_studio" and not _trace_has_index(run_dir, step_index):
        print(f"resolve_studio: {why}")
        return 4
    _write_no_progress(run_dir, f"no_progress: {why}")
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
    if now_utc - run_stamps[0] >= timedelta(minutes=float(minutes)):
        return _fire_breaker(run_dir, step_index, "stage cap")
    if step_stamps and not step_committed and now_utc - step_stamps[0] >= STEP_CLOCK:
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


def _latest_observe(rows: list[dict], step_index: int) -> dict | None:
    found = None
    for row in rows:
        if row.get("phase") == "observe" and row.get("step_index") == step_index:
            found = row
    return found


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


def _unique_on(table: dict, observe_row: dict, rung: str) -> dict | None:
    """The refetch row whose authored rung is unique, matched by node identity."""
    matches = [
        row
        for row in table["candidates"]
        if _same_node(row, observe_row) and row.get("rungs", {}).get(rung) == "unique"
    ]
    if len(matches) == 1:
        return matches[0]
    return None


def _identity_present(table: dict, observe_row: dict) -> bool:
    return any(_same_node(row, observe_row) for row in table["candidates"])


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
) -> int:
    """One gesture, then settle. A refusal appends committed false and exits 2.

    The gesture uses the refetch row's bounds. Settle commits when the authored
    rung has been unique on min_polls polls (settle_outcome present) or the
    authored node has been absent on min_polls consecutive visible polls
    (settle_outcome departed). Offset uniqueness does not satisfy an id, text,
    or structural rung.
    """
    run_dir = Path(run_dir)
    clock = clock or _SystemClock()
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
    polls_needed = DEFAULT_MIN_POLLS if min_polls is None else min_polls
    deadline = DEFAULT_DEADLINE_S if deadline_s is None else deadline_s
    started_at = _stamp(clock.now())
    t0 = clock.monotonic()
    kind = _one_gesture(gesture)
    jsonl = run_dir / "author-steps.jsonl"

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
        _append_jsonl(jsonl, record)
        return code

    if kind is None or _selector_refusal(_candidate_by_id(_latest_observe(_read_jsonl(jsonl), step_index), candidate_id), authored_rung):
        return finish(False, 2)
    chosen = _candidate_by_id(_latest_observe(_read_jsonl(jsonl), step_index), candidate_id)
    if fetch is None:
        if transport is None:
            return finish(False, 2)
        code, sid, status = prepare_session(run_dir, transport)
        if code != 0:
            if status:
                print(json.dumps({"status": status}))
            return finish(False, code)
        def fetch():
            return transport.fetch_source(sid)
    refetch = fetch()
    if not isinstance(refetch, str) or not source_carries_visible(refetch):
        return finish(False, 2)
    live = _unique_on(candidate_table(refetch), chosen, authored_rung)
    if live is None:
        return finish(False, 2)
    if transport is not None:
        try:
            if kind == "type":
                transport.perform(kind, live["bounds"], text, locator=_type_locator(live, authored_rung))
            else:
                transport.perform(kind, live["bounds"], None)
        except Exception as exc:  # noqa: BLE001 - any transport failure is one failed act, counted by the breaker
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
    while unique_polls < polls_needed and absent_run < polls_needed:
        if clock.monotonic() - settle_t >= deadline:
            deadline_hit = True
            break
        xml = fetch()
        if not isinstance(xml, str):
            break
        polls_completed += 1
        if not source_carries_visible(xml):
            absent_run = 0
        else:
            table = candidate_table(xml)
            hit = _unique_on(table, chosen, authored_rung)
            if hit is not None:
                unique_polls += 1
                absent_run = 0
                match_count = hit["match_counts"][authored_rung]
            elif not _identity_present(table, chosen):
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
    return finish(
        committed,
        0,
        match_count=match_count,
        polls_completed=polls_completed,
        settle_wait_s=clock.monotonic() - settle_t,
        deadline_hit=False if committed else deadline_hit,
        settle_outcome=settle_outcome,
    )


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


def _matches_env_value(run_dir: Path, text: str) -> bool:
    """True when literal text is, or contains, a value from credentials.env_path.

    The values are read in this process and never printed. No env file, or an
    unreadable one, means there is nothing to compare against.
    """
    try:
        intake = json.loads((Path(run_dir) / "intake.json").read_text(encoding="utf-8"))
        env_path = Path(intake["credentials"]["env_path"])
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError, KeyError, TypeError):
        return False
    stripped = text.strip()
    for line in lines:
        if line.startswith("#") or "=" not in line:
            continue
        value = line.split("=", 1)[1]
        if value == "":
            continue
        if stripped == value or (len(value) >= _ENV_VALUE_SUBSTRING_MIN and value in text):
            return True
    return False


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
    committed = [row for row in rows if row.get("phase") == "act" and row.get("committed") is True]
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


def _refused(reason: str) -> int:
    print(json.dumps({"result": "refused", "reason": reason}))
    return 2


def _arrival_refusal(run_dir: Path, rows: list[dict], ir: dict) -> str | None:
    """AC-IB1.1, AC-IB1.2: the stamp's arrival checks, again on the committed acts.

    The IR holds one step per committed act, in order (``_accepted_ir``), so the k-th committed act
    reads the k-th IR step's anchor.
    """
    latest_observe: dict = {}
    committed = 0
    for position, row in enumerate(rows):
        if row.get("phase") == "observe":
            latest_observe[row.get("step_index")] = row
            continue
        if row.get("phase") != "act" or row.get("committed") is not True:
            continue
        step = ir["steps"][committed]
        committed += 1
        query = step.get("arrival_query") if isinstance(step, dict) else None
        if query is None or query == "":
            if row.get("settle_outcome") == "departed":
                return "arrival_missing"
            continue
        later = _observes_after_act(rows, position)
        if not later:
            return "arrival_query"
        after_xml, reason = _page_xml(run_dir, later[-1])
        if reason:
            return reason
        own = latest_observe.get(row.get("step_index")) or {}
        reason = arrival_reason(own.get("candidates") or [], after_xml, query)
        if reason:
            return reason
    return None


def _folded(text: str) -> str:
    return " ".join(text.casefold().split())


def _terminal_anchor_rows(run_dir: Path, rows: list[dict], ir: dict) -> list[str]:
    """AC-IB1.7: the terminal step's arrival or finished row whose text neither the prose nor the
    intake's test title names. Before Wave B no binding can confirm one, so this is recorded only.

    A row with no text is listed: it names nothing the prose could confirm.
    """
    step = ir["steps"][-1] if isinstance(ir["steps"][-1], dict) else {}
    queries = [step.get("arrival_query")]
    if step.get("completion_claim") is True:
        queries.append(step.get("finished_query"))
    queries = [query for query in queries if isinstance(query, str) and query != ""]
    if not queries:
        return []
    last = max(index for index, row in enumerate(rows) if row.get("phase") == "act" and row.get("committed") is True)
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
        found = _row_for_query(after, query)
        text = found.get("text") if found else None
        if not isinstance(text, str) or _folded(text) == "" or _folded(text) not in haystack:
            unproven.append(query)
    return unproven


def finalize(run_dir, *, clock=None, agent=None, model=None, ledger=None, **_ignored) -> int:
    """Write helper-owned author-meta. Caller clocks and hashes are ignored.

    A missing jsonl fails before any duration is written. A script that names
    this module, a bad finished-state claim, or a secret-like descriptor exits 2
    and does not set status to authored. A run whose stamp does not match the
    script and the IR does not become authored. This function does not open a database.

    AC-IB1.1, AC-IB1.2: a departed act needs an arrival anchor that only the after-tap observe shows.
    AC-IB7.3: an authored run is sealed: ``seal-manifest.json`` plus one line on ``ledger``. With no
    ledger, or a broken chain, nothing is sealed and the run is not authored.
    """
    run_dir = Path(run_dir)
    meta_path = run_dir / "author-meta.json"
    existing, unreadable = _load_meta(meta_path)
    if unreadable:
        return 2
    if existing.get("carried_from") not in (None, ""):
        return 2
    jsonl_path = run_dir / "author-steps.jsonl"
    if not jsonl_path.is_file():
        return 2
    raw = jsonl_path.read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    counts = {key: 0 for key in RUNG_COUNT_KEYS}
    for row in rows:
        if row.get("phase") == "act" and row.get("committed") is True:
            rung = row.get("authored_rung")
            if rung not in counts:
                return 2
            counts[rung] += 1
    for script in sorted(run_dir.glob("*.py")):
        if script.name == "replay_runtime.py":
            continue
        if "author_observe_act" in script.read_text(encoding="utf-8"):
            return 2
    latest_observe: dict = {}
    server_check = None
    for position, row in enumerate(rows):
        if row.get("phase") == "observe":
            latest_observe[row.get("step_index")] = row
            continue
        if row.get("phase") != "act" or row.get("committed") is not True:
            continue
        observe = latest_observe.get(row.get("step_index"))
        if row.get("completion_claim") is True:
            later = _observes_after_act(rows, position)
            if not _completion_pair_holds(observe, later, row.get("finished_query"), row.get("in_progress_query")):
                return 2
            if row.get("write_claim") is True and "server_check" not in row:
                return 2
            if "server_check" in row and _secret_text(row.get("server_check")):
                return 2
        if "expected_count" in row and row.get("expected_count") is not None:
            if _row_for_query(observe, row.get("end_state_block_query")) is None:
                return 2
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
            return 2
        if earliest is None or stamp < earliest:
            earliest = stamp
            earliest_text = row["started_at"]
        duration = row.get("duration_s")
        if isinstance(duration, bool) or not isinstance(duration, (int, float)):
            return 2
        total += float(duration)
    if earliest_text is None:
        return 2
    ir = _accepted_ir(run_dir, rows, existing)
    if ir is None:
        return 2
    reason = _arrival_refusal(run_dir, rows, ir)
    if reason:
        return _refused(reason)
    if ledger is None or str(ledger) == "":
        return _refused("ledger_missing")
    unproven = _terminal_anchor_rows(run_dir, rows, ir)
    clock = clock or _SystemClock()
    finished_at = _stamp(clock.now())
    bundle = Path(__file__).resolve().parent / "replay_runtime.py"
    blob = bundle.read_bytes()
    (run_dir / "replay_runtime.py").write_bytes(blob)
    sealed, reason = seal_manifest(run_dir, "none", sealed_at=finished_at)
    if reason:
        return _refused(reason)
    line, reason = ledger_append(Path(ledger), sealed)
    if reason:
        (run_dir / SEAL_MANIFEST).unlink(missing_ok=True)
        return _refused(reason)
    meta = existing
    meta.update(
        {
            "status": "authored",
            "started_at": earliest_text,
            "finished_at": finished_at,
            "seal": {"manifest_sha256": line["manifest_sha256"], "sealed_at": line["sealed_at"],
                     "ledger_prev_sha256": line["prev_sha256"], "review": "none"},
            "terminal_anchor_unproven": bool(unproven),
            "terminal_anchor_unproven_rows": unproven,
            "duration_s": total,
            "runtime_sha256": hashlib.sha256(blob).hexdigest(),
            "rung_counts": counts,
            "stamped_by": "author_observe_act",
            "steps_sha256": hashlib.sha256(raw).hexdigest(),
            "steps_authored": len(ir["steps"]),
            "agent": agent if agent is not None else None,
            "model": model if model is not None else None,
        }
    )
    if server_check is not None:
        meta["server_check"] = server_check
    meta_path.write_text(json.dumps(meta) + "\n", encoding="utf-8")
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
        proc = subprocess.run([str(python), "-B", "-c", script], capture_output=True, text=True, timeout=240)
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
        """Tap is one pointer-only actions request.

        Type follows replay (author_stamp.perform_step): find the element by the
        committed rung and set its value, which focuses it first. Keys are never
        sent in the same actions request as the tap: input sources in one
        request tick together, so the keys raced the focusing tap and the text
        never landed. Without an id or text lookup, type taps the bounds,
        waits, and sets the value of the focused element.
        """
        if not self.session_id:
            raise RuntimeError("act has no live session")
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
    done = sub.add_parser("finalize")
    done.add_argument("--run-dir", required=True)
    done.add_argument("--agent", default=None)
    done.add_argument("--model", default=None)
    done.add_argument("--ledger", default=None, help="the provenance ledger: {{subjects_root}}/ledger/authored.jsonl")
    sub.add_parser("selftest")
    args = parser.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    if args.cmd == "observe":
        return run_observe(
            args.run_dir,
            args.step_index,
            xml_path=args.xml,
            settings=_settings_from_args(args),
            transport=None if args.xml else AppiumTransport(args.run_dir),
        )
    if args.cmd == "act":
        gestures = args.gesture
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
        "STEPS = [{'step_index': 1}]\n"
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
        ir = {"setup_steps": [], "steps": [{"step_index": index} for index in range(1, n_steps + 1)]}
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
                    "STEPS = [{'step_index': 1}]",
                    "STEPS = " + repr([{"step_index": index} for index in range(1, n_steps + 1)]),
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


def _sealable(run_dir: Path, records: list[dict], ir_steps: list[dict], prose: str = "1. Tap Create.\n") -> None:
    """A stamped run folder that lint accepts: jsonl, IR, script, meta, intake and prose. All synthetic."""
    import hashlib

    _write_lines(run_dir / "author-steps.jsonl", records)
    (run_dir / "prose.md").write_text(prose, encoding="utf-8")
    intake = {
        "run_id": run_dir.name,
        "test_source": {"kind": "prose", "path": str(run_dir / "prose.md")},
        "target": {"build": {"tree_sha256": "a" * 64}},
        "credentials": {"env_path": str(run_dir / "missing.env"), "keys_present": []},
    }
    (run_dir / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
    ir_bytes = (json.dumps({"setup_steps": [], "steps": ir_steps}, sort_keys=True) + "\n").encode("utf-8")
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

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = finalize(run_dir, **kwargs)
    text = buf.getvalue().strip()
    return rc, (json.loads(text) if text else {})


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
        ], [{"step_index": 1}])
        rc, out = _finalize_out(finished_only, ledger=ledger)
        _expect(rc == 0 and _status_of(finished_only) == "authored",
                f"AC-IB1.2: a completion claim with only a finished query must finalize, rc={rc} out={out!r}")

        bare = root / "departed-bare"
        bare.mkdir()
        _sealable(bare, [
            _observed(bare, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
            _committed(settle_outcome="departed"),
            _observed(bare, 2, _after_tap_xml(), "observe-0002.xml"),
        ], [{"step_index": 1}])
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
        ], [{"step_index": 1, "arrival_query": "floatingCreateButton"}])
        rc, out = _finalize_out(own, ledger=ledger)
        _expect(rc == 2 and out.get("reason") == "arrival_query" and _status_of(own) != "authored",
                f"AC-IB1.2: an anchor also on the own observe must refuse arrival_query, rc={rc} out={out!r}")

        aa60 = root / "aa60-shaped"
        aa60.mkdir()
        _sealable(aa60, [
            _observed(aa60, 1, _AA60_SIGN_IN, "observe-0001.xml"),
            _committed(settle_outcome="departed"),
            _observed(aa60, 2, _AA60_SITE, "observe-0002.xml"),
        ], [{"step_index": 1, "arrival_query": "site-title-button"}],
            prose="1. Sign in.\n2. Land on the My Site screen.\n")
        rc, out = _finalize_out(aa60, ledger=ledger)
        meta = json.loads((aa60 / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == 0 and meta.get("status") == "authored" and meta.get("terminal_anchor_unproven") is True,
                f"AC-IB1.7: an anchor whose text the prose never names must record terminal_anchor_unproven, "
                f"rc={rc} out={out!r} meta={meta!r}")

        named = root / "anchor-in-prose"
        named.mkdir()
        _sealable(named, [
            _observed(named, 1, _AA60_SIGN_IN, "observe-0001.xml"),
            _committed(settle_outcome="departed"),
            _observed(named, 2, _AA60_SITE, "observe-0002.xml"),
        ], [{"step_index": 1, "arrival_query": "site-title-button"}],
            prose="1. Sign in.\n2. See the  ldatm localhost test site title.\n")
        rc, out = _finalize_out(named, ledger=ledger)
        meta = json.loads((named / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == 0 and meta.get("terminal_anchor_unproven") is False,
                f"AC-IB1.7: an anchor the prose names must not be flagged, rc={rc} out={out!r} meta={meta!r}")

        raw = ledger.read_bytes().split(b"\n")
        first, second, third = (json.loads(line) for line in raw[:3])
        manifest_sha = hashlib.sha256((aa60 / "seal-manifest.json").read_bytes()).hexdigest()
        _expect(len(raw) == 4 and raw[3] == b""
                and first["run_id"] == "finished-only" and first["prev_sha256"] == "0" * 64
                and second["run_id"] == "aa60-shaped" and second["manifest_sha256"] == manifest_sha
                and second["prev_sha256"] == hashlib.sha256(raw[0]).hexdigest()
                and third["prev_sha256"] == hashlib.sha256(raw[1]).hexdigest(),
                f"AC-IB7.3: each authored finalize writes a manifest and one chained ledger line, got {raw!r}")
        seal = json.loads((aa60 / "seal-manifest.json").read_text(encoding="utf-8"))
        _expect(seal.get("review") == "none" and seal.get("run_id") == "aa60-shaped",
                f"AC-IB6.5 before Wave B: every seal records review none, got {seal!r}")

        missing = root / "no-ledger"
        missing.mkdir()
        _sealable(missing, [
            _observed(missing, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"),
            _committed(),
        ], [{"step_index": 1}])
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
        ], [{"step_index": 1}])
        chain = ledger.read_bytes()
        ledger.write_bytes(chain.replace(b'"run_id":"finished-only"', b'"run_id":"finished-0nly"', 1))
        edited = ledger.read_bytes()
        rc, out = _finalize_out(broken, ledger=ledger)
        _expect(rc == 2 and out.get("reason") == "ledger_chain_broken" and _status_of(broken) != "authored"
                and not (broken / "seal-manifest.json").exists() and ledger.read_bytes() == edited,
                f"AC-IB7.2: a broken chain must refuse, write no line and leave status unchanged, rc={rc} out={out!r}")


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
                    "5",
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

        def quit(self, session_id: str) -> None:
            return None

        def perform(self, kind: str, bounds: dict, text: str | None = None, locator=None) -> None:
            if _GuardTransport.fail:
                raise RuntimeError(f"element lookup failed while typing {text}")
            self.typed.append(text)

    def act_argv(run: Path, candidate: str, *extra: str) -> list[str]:
        return [
            "act", "--run-dir", str(run), "--step-index", "1", "--candidate-id", candidate,
            "--rung", "id", "--gesture", "type", "--min-polls", "1", "--deadline-s", "5", *extra,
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


def selftest() -> int:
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
    _selftest_session()
    _selftest_breaker()
    _selftest_finalize()
    _selftest_finalize_arrival_seal()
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
