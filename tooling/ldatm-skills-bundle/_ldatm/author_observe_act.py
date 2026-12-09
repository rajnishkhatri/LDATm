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

from author_stamp import (
    AA60_SIGN_IN_XML,
    AA60_SITE_XML,
    _derive_selector,
    _page_xml,
    _profile_expansion,
    _prose_of,
    alert_nodes,
    arrival_reason,
    lint_text,
    named_targets,
    page_rows,
    prose_steps,
    rows_matching,
)
from intake_form import INTAKE_APPROVED_NAME, approved_intake_sha256, xcuitest_session_capabilities
from ladder_index import STUDIO_FIXTURE_XML, candidate_table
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


def _write_failed(run_dir: Path, reason: str) -> None:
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
    probe: bool = False,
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
        if kind == "type" and text_env:
            # The key's name only, so a rebuild can type it again (AC-IB4.2). Never its value.
            record["text_env"] = text_env
        if probe:
            # AC-IB5.4: evidence for an ask, never a plan step, never replayed.
            record["probe"] = True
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


def _step_act(row) -> bool:
    """A committed act that is a plan step. A probe act (AC-IB5.4) is evidence for an ask, never a step."""
    return (
        isinstance(row, dict) and row.get("phase") == "act" and row.get("committed") is True
        and row.get("probe") is not True
    )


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
    committed = [row for row in rows if _step_act(row)]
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
    latest_observe: dict = {}
    committed = 0
    reasons: list[str | None] = []
    for position, row in enumerate(rows):
        if row.get("phase") == "observe":
            latest_observe[row.get("step_index")] = row
            continue
        if not _step_act(row):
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
        own = latest_observe.get(row.get("step_index")) or {}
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
    latest: dict = {}
    spans = []
    for position, row in enumerate(rows):
        if row.get("phase") == "observe":
            latest[row.get("step_index")] = row
            continue
        if not _step_act(row):
            continue
        observes, probes = [], []
        for later in rows[position + 1:]:
            if _step_act(later):
                break
            if later.get("phase") == "act" and later.get("committed") is True:
                probes.append(later)
            elif later.get("phase") == "observe":
                observes.append(later)
        spans.append({"act": row, "own": latest.get(row.get("step_index")),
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


def _reusable_bindings(run_dir: Path, ledger, tree) -> dict[str, dict]:
    """CQ-IB4: bindings a person confirmed on another sealed run of the same app build, by folded phrase.

    Only runs on the ledger count, and only while their seal verifies, so an unsealed or edited folder
    never lends a binding. A missing ``tree_sha256`` never reuses.
    """
    if not isinstance(tree, str) or tree == "" or ledger is None or str(ledger) == "":
        return {}
    try:
        lines = Path(ledger).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return {}
    found: dict[str, dict] = {}
    for line in lines:
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        run_id = record.get("run_id") if isinstance(record, dict) else None
        if not isinstance(run_id, str) or run_id in ("", ".", "..") or run_id != Path(run_id).name:
            continue
        sibling = run_dir.parent / run_id
        if sibling.resolve() == run_dir.resolve() or verify_seal(sibling, ledger).get("seal") != "sealed":
            continue
        try:
            sibling_ir = json.loads((sibling / "author-ir.json").read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        for step in sibling_ir.get("steps") or [] if isinstance(sibling_ir, dict) else []:
            binding = step.get("binding") if isinstance(step, dict) else None
            if (
                isinstance(binding, dict) and binding.get("source") == "ask" and binding.get("tree_sha256") == tree
                and isinstance(binding.get("phrase"), str) and _folded(binding["phrase"]) != ""
            ):
                found.setdefault(_folded(binding["phrase"]), {
                    "phrase": binding["phrase"], "rows": binding.get("rows"), "source": "reused",
                    "source_run": run_id, "ask_id": binding.get("ask_id"), "tree_sha256": tree,
                })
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
    intake = _load_meta(run_dir / "intake.json")[0] or {}
    target = intake.get("target") if isinstance(intake.get("target"), dict) else {}
    build = target.get("build") if isinstance(target.get("build"), dict) else {}
    reusable = _reusable_bindings(run_dir, ledger, build.get("tree_sha256"))
    phrases = {
        _folded(item.get("phrase"))
        for step in steps if isinstance(step, dict)
        for item in step.get("prose_targets") or [] if isinstance(item, dict) and isinstance(item.get("phrase"), str)
    }
    acted: set = set()
    state_changing: set = set()
    for step, span in zip(steps, spans):
        for alert in _alerts_on(run_dir, span["own"]):
            if span["act"].get("candidate_id") in alert["candidate_ids"]:
                acted.add(_alert_key(alert))
                if step.get("prose_ref") == [] and alert["buttons"] > 1:
                    state_changing.add(step.get("step_index"))
    arrivals = _arrival_reasons(run_dir, rows, ir)
    routed = []
    uncertain = []
    for step, span, arrival in zip(steps, spans, arrivals):
        index = step.get("step_index")
        c2: list[str] = []
        reused: list[dict] = []
        declared = {_folded(item.get("phrase")) for item in step.get("prose_targets") or []
                    if isinstance(item, dict) and isinstance(item.get("phrase"), str)}
        refs = step.get("prose_ref") if isinstance(step.get("prose_ref"), list) else []
        for ref in refs:
            for phrase in named_targets((prose or {}).get(str(ref), "")):
                if _folded(phrase) not in declared:
                    c2.append(f"{phrase!r} is not in prose_targets")
        binding = step.get("binding") if isinstance(step.get("binding"), dict) else {}
        for item in step.get("prose_targets") or []:
            phrase = item.get("phrase") if isinstance(item, dict) else None
            observe = span["own"] if item.get("on") == "own" else (span["after"][-1] if span["after"] else None)
            count = None
            if observe is not None:
                xml, reason = _page_xml(run_dir, observe)
                count = None if reason else len(rows_matching(phrase, page_rows(xml)))
            if count == 1:
                continue
            if (binding.get("source") == "ask" and binding.get("ask_id") in bound_ids
                    and _folded(binding.get("phrase") or "") == _folded(phrase or "")):
                continue
            if _folded(phrase or "") in reusable:
                reused.append(dict(reusable[_folded(phrase)]))
                continue
            seen = "no readable observe" if count is None else f"{count} rows"
            c2.append(f"{phrase!r} matches {seen} on {item.get('on')}")
        c3: list[str] = []
        if span["probes"]:
            c3.append("a probe act in the step's span")
        if index in state_changing:
            c3.append("a helper step acted on a state-changing alert (T2)")
        for observe in [span["own"], *span["observes"]]:
            for alert in _alerts_on(run_dir, observe):
                key = _alert_key(alert)
                if key in acted or key[1] in phrases or key[2] in phrases:
                    continue
                text = f"unnamed {alert['type']} {alert.get('label') or alert.get('name') or ''!r}"
                if text not in c3:
                    c3.append(text)
        conditions = {"C1": [arrival] if arrival else [], "C2": c2, "C3": c3}
        resolved_by = resolving.get(index, [])
        for condition, details in conditions.items():
            if details and not (condition == "C3" and resolved_by):
                uncertain.append({"step_index": index, "condition": condition, "detail": details})
        routed.append({"step_index": index, **{key: not value for key, value in conditions.items()},
                       "resolved_by": resolved_by if c3 else [], "bindings_reused": reused})
    return {
        "steps": routed,
        "uncertain": uncertain,
        "prose_unnumbered": not numbered,
        "deviations": _deviations(prose or {}, ir, answered),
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
    last = max(index for index, row in enumerate(rows) if _step_act(row))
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
    meta_path = run_dir / "author-meta.json"
    existing, unreadable = _load_meta(meta_path)
    if unreadable:
        return 2
    if existing.get("status") == "awaiting_review":
        return _refused("awaiting_review", url=existing.get("review_url"))
    if existing.get("carried_from") not in (None, ""):
        return 2
    jsonl_path = run_dir / "author-steps.jsonl"
    if not jsonl_path.is_file():
        return 2
    raw = jsonl_path.read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    counts = {key: 0 for key in RUNG_COUNT_KEYS}
    for row in rows:
        if _step_act(row):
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
        if not _step_act(row):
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
    route = route_steps(run_dir, rows, ir, ledger=ledger)
    if route["uncertain"]:
        failing = [{"step_index": item["step_index"], "condition": item["condition"], "detail": item["detail"]}
                   for item in route["uncertain"]]
        return _refused("uncertain_step", failing=failing)
    if route["deviations"]["skipped"] or route["deviations"]["backwards"]:
        return _refused("unasked_deviation", **route["deviations"])
    terminal = ir["steps"][-1] if isinstance(ir["steps"][-1], dict) else {}
    binding = terminal.get("binding") if isinstance(terminal.get("binding"), dict) else {}
    confirmed = set(binding.get("rows") or []) | {
        row for reused in route["steps"][-1].get("bindings_reused", []) for row in reused.get("rows") or []}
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
        "terminal_anchor_unproven_rows": unproven,
        "duration_s": total,
        "runtime_sha256": hashlib.sha256(blob).hexdigest(),
        "rung_counts": counts,
        "stamped_by": "author_observe_act",
        "steps_authored": len(ir["steps"]),
        "agent": agent if agent is not None else None,
        "model": model if model is not None else None,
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
    rows = _read_jsonl(run_dir / "author-steps.jsonl")
    source = Path(proposal_path)
    source = source if source.is_absolute() else run_dir / source
    root = run_dir.resolve()
    try:
        inside = root in source.resolve().parents
        proposal = json.loads(source.read_text(encoding="utf-8")) if inside else None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        proposal = None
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


def _ask_state(run_dir: Path, ask_id: str) -> tuple[dict, int]:
    """Read an ask's bound answer once. Record it the first time it is seen (AC-IB3.6); a C answer ends the
    run (AC-IB3.3). No answer yet is ``pending``, never a failure (AC-IB4.1)."""
    from author_forms import bound_answer, form_paths, set_aside

    try:
        paths = form_paths(run_dir, "ask", ask_id)
    except ValueError:
        return {"result": "refused", "reason": "ask_unknown"}, 2
    rows = _read_jsonl(run_dir / "author-steps.jsonl")
    ask = next((row for row in rows if row.get("phase") == "ask" and row.get("ask_id") == ask_id), None)
    if ask is None:
        return {"result": "refused", "reason": "ask_unknown"}, 2
    answer, reason = bound_answer(paths)
    if reason:
        set_aside(paths)
        return {"result": "refused", "reason": reason}, 2
    if answer is None:
        try:
            url = json.loads(paths["server"].read_text(encoding="utf-8")).get("url")
        except (OSError, json.JSONDecodeError):
            url = None
        return {"status": "pending", "ask_id": ask_id, "url": url}, 0
    if not any(row.get("phase") == "ask_answer" and row.get("ask_id") == ask_id for row in rows):
        record = {"phase": "ask_answer", "ask_id": ask_id, "choice": answer.get("choice"),
                  "answered_at": answer.get("answered_at"), "token_sha256": answer.get("token_sha256")}
        for key in ("picked_row", "free_text"):
            if key in answer:
                record[key] = answer[key]
        _append_jsonl(run_dir / "author-steps.jsonl", record)
    result = {"status": "answered", "ask_id": ask_id, "step_index": ask.get("step_index"),
              "proposal_sha256": ask.get("proposal_sha256"), "choice": answer.get("choice")}
    for key in ("picked_row", "free_text"):
        if key in answer:
            result[key] = answer[key]
    if answer.get("choice") == "C":
        reason = f"ask_stopped: {ask.get('step_index')}"
        _write_failed(run_dir, reason)
        result.update(status="stopped", failure_reason=reason)
    return result, 0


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
    matched = [row.get("ask_id") for row in rows if row.get("phase") == "ask" and row.get("input_sha256") == digest]
    if matched:
        return ask_status(run_dir, matched[-1])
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

    A run already paused keeps its first ``paused_at`` and gets no second ``pause`` record.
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
        "committed_steps": sum(1 for row in rows if _step_act(row)),
        "paused_at": previous.get("paused_at") or now,
        "spend_usd": spend_usd,
        "turns": turns,
    }
    if deferred is not None:
        # Arm C: the deferred call the resumed session will fire again (claude-code-hooks.md, defer).
        state["deferred_tool_use"] = deferred
    state_path.write_text(json.dumps(state) + "\n", encoding="utf-8")
    if not previous.get("paused_at"):
        _append_jsonl(run_dir / "author-steps.jsonl",
                      {"phase": "pause", "paused_at": now, "open": state["open"], "arm": arm})
    _end_session(run_dir, transport)
    return state


def _plan_steps_by_index(run_dir: Path) -> dict:
    plan, unreadable = _load_meta(run_dir / "author-plan.json")
    steps = plan.get("steps") if isinstance(plan, dict) and not unreadable else None
    return {step.get("step_index"): step for step in steps or [] if isinstance(step, dict)}


def _stable_query(observe: dict | None, query):
    """A candidate id names a row on one page only; on another page use that row's id or label."""
    row = _candidate_by_id(observe, query) if isinstance(query, str) else None
    if row is None:
        return query
    return row.get("node_id") or row.get("text") or query


def _resume_anchor(run_dir: Path, rows: list[dict]):
    """AC-IB4.2: the row the resumed screen must show once: the last step's arrival anchor; before any
    navigation, its act's row; for a departed act with no planned anchor yet, the open ask's proposed row."""
    acts = [(position, row) for position, row in enumerate(rows) if _step_act(row)]
    if not acts:
        return None
    position, last = acts[-1]
    after = _observes_after_act(rows, position)
    planned = _plan_steps_by_index(run_dir).get(last.get("step_index")) or {}
    if planned.get("arrival_query"):
        return _stable_query(after[-1] if after else None, planned["arrival_query"])
    own = _latest_observe(rows[:position], last.get("step_index"))
    if last.get("settle_outcome") != "departed":
        return _stable_query(own, last.get("candidate_id"))
    asks = [row for row in rows if row.get("phase") == "ask" and row.get("rows")]
    if asks:
        cited = next((row for row in rows if row.get("phase") == "observe"
                      and row.get("page_source_path") == asks[-1].get("observe_path")), None)
        return _stable_query(cited, asks[-1]["rows"][0])
    return None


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
    hits, reason = _selector_hits(transport.fetch_source(sid), item["selector"])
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
    try:
        transport.perform(item.get("gesture"), hits[0]["bounds"], text,
                          locator=locator if item.get("gesture") == "type" else None)
    except Exception as exc:  # noqa: BLE001 - a failed gesture blocks the rebuild; only the class name is kept
        return f"rebuild_gesture: {type(exc).__name__}"
    polls = item.get("min_polls") or DEFAULT_MIN_POLLS
    deadline = item.get("deadline_s") or DEFAULT_DEADLINE_S
    started = clock.monotonic()
    streak = 0
    while True:
        page = transport.fetch_source(sid)
        if item.get("arrival_query"):
            settled = query_count(page, item["arrival_query"]) == 1
        else:
            found, _reason = _selector_hits(page, item["selector"])
            settled = len(found or []) == (0 if item.get("settle_outcome") == "departed" else 1)
        streak = streak + 1 if settled else 0
        if streak >= polls:
            return None
        if clock.monotonic() - started >= deadline:
            return "rebuild_settle"


def _rebuild_items(run_dir: Path, rows: list[dict]) -> tuple[list[dict], list[dict], str | None]:
    """Setup steps (the login profile, when the intake pins one) and the committed non-probe steps, each
    through the selector ``stamp`` derives from its own observe (AC-IB4.2, AC-IB5.4)."""
    intake = _load_meta(run_dir / "intake.json")[0] or {}
    target = intake.get("target") if isinstance(intake.get("target"), dict) else {}
    setup = []
    if target.get("login_profile") not in (None, ""):
        steps, _sha, miss = _profile_expansion(target["login_profile"], run_dir)
        if miss:
            return [], [], miss
        setup = [dict(step) for step in steps]
    planned = _plan_steps_by_index(run_dir)
    committed = []
    for position, act in enumerate(rows):
        if not _step_act(act):
            continue
        own = _latest_observe(rows[:position], act.get("step_index"))
        xml, reason = _page_xml(run_dir, own) if own else (None, "page_source")
        if reason:
            return [], [], f"rebuild_selector: {reason}"
        selector, reason = _derive_selector(xml, act.get("candidate_id"), act.get("authored_rung"), act)
        if reason:
            return [], [], f"rebuild_selector: {reason}"
        plan_step = planned.get(act.get("step_index")) or {}
        committed.append({
            "selector": selector, "gesture": act.get("gesture"),
            "text": plan_step.get("text"), "text_env": plan_step.get("text_env") or act.get("text_env"),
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
    if answer.get("status") == "stopped":
        print(json.dumps(answer))
        return 2
    rows = _read_jsonl(run_dir / "author-steps.jsonl")
    anchor = _resume_anchor(run_dir, rows)
    code, sid, status = prepare_session(run_dir, transport)
    if code != 0:
        print(json.dumps({"status": "paused", "reason": f"session: {status}"}))
        return PAUSED_EXIT
    page = transport.fetch_source(sid)
    detail = None
    setup = None
    if anchor is None or query_count(page, anchor) == 1:
        result = "matched"
    else:
        detail, setup = _rebuild(run_dir, rows, transport, clock, run_script)
        session = _load_meta(run_dir / "author-session.json")[0] or {}
        sid = session.get("session_id") or sid
        if detail is None:
            page = transport.fetch_source(sid)
        result = "rebuilt" if detail is None and (anchor is None or query_count(page, anchor) == 1) else "blocked"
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


def _review_items(run_dir: Path, rows: list[dict], ir: dict, route: dict, unproven: list[str]) -> list[dict]:
    """AC-IB6.1 (``CQ-IB5``): every R1-R5 item that holds. An empty list means the run seals with no review."""
    found: list[tuple[str, object, str, bool]] = []
    if route["prose_unnumbered"]:
        found.append(("R1", None, "the prose file has no numbered steps (prose_unnumbered)", False))
    for text in route["deviations"].get("asked", []):
        found.append(("R1", None, text, False))
    spans = _step_spans(rows)
    for step, span in zip(ir["steps"], spans):
        index = step.get("step_index")
        refs = step.get("prose_ref")
        if step.get("helper_kind"):
            # AC-IB6.4: the item names its helper kind, so the form offers "approved assist" only where it applies;
            # IB56: and the trigger stamp checked, without which no assist can stamp.
            extra = {"helper_kind": step["helper_kind"]}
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
        for probe in span["probes"]:
            found.append(("R2", index, f"probe act on {probe.get('candidate_id')} (step {probe.get('step_index')})", True))
    for item in route["steps"]:
        for reused in item.get("bindings_reused", []):
            found.append(("R3", item["step_index"],
                          f"binding for {reused['phrase']!r} reused from {reused['source_run']} ({reused['ask_id']})", False))
    for ask, answer in _answered_asks(rows):
        found.append(("R3", ask.get("step_index"), f"{ask['ask_id']} answered {answer.get('choice')}", False))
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


def _review_request(run_dir: Path, rows: list[dict], ir: dict, items: list[dict]) -> dict:
    """AC-IB6.6: every authored step beside its prose step, with rows before and after, the anchor, and
    each ask and answer. The form renders it; model text stays whole."""
    prose = _prose_of(run_dir) or {}
    answers = {ask["ask_id"]: answer for ask, answer in _answered_asks(rows)}
    asks: dict = {}
    for row in rows:
        if row.get("phase") == "ask":
            answer = answers.get(row.get("ask_id")) or {}
            asks.setdefault(row.get("step_index"), []).append({
                "ask_id": row.get("ask_id"), "proposal": row.get("proposal"), "reason": row.get("reason"),
                "answer": {key: answer[key] for key in ("choice", "picked_row", "free_text") if key in answer} or None,
            })
    named = set()
    steps = []
    for step, span in zip(ir["steps"], _step_spans(rows)):
        refs = [str(ref) for ref in step.get("prose_ref") or []] if isinstance(step.get("prose_ref"), list) else []
        named.update(refs)
        steps.append({
            "step_index": step.get("step_index"),
            "prose": [{"ref": ref, "text": prose.get(ref, "")} for ref in refs],
            "authored": step,
            "arrival_query": step.get("arrival_query"),
            "rows_before": _distinguishing(run_dir, span["own"]),
            "rows_after": _distinguishing(run_dir, span["after"][-1] if span["after"] else None),
            "asks": asks.get(step.get("step_index"), []),
        })
    intake = _load_meta(run_dir / "intake.json")[0] or {}
    return {
        "run_id": intake.get("run_id") or run_dir.name,
        "items": items,
        "steps": steps,
        "prose_unnamed": [{"ref": key, "text": text} for key, text in prose.items() if key not in named],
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
    from author_forms import bound_answer, form_paths, review_answer_reason, set_aside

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
    record = {"phase": "review_decision", "decision": decision, "reviewer": answer.get("reviewer"),
              "decided_at": answer.get("answered_at"), "token_sha256": answer.get("token_sha256")}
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
        print(json.dumps({"status": "authored", "review": "approved", "manifest_sha256": line["manifest_sha256"]}))
        return 0
    _append_jsonl(run_dir / "author-steps.jsonl", record)
    reason = (f"review_rejected: {answer['reason']}" if decision == "reject"
              else f"review_returned: prevent_in_setup: {answer['note']}")
    _write_failed(run_dir, reason)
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
    act.add_argument("--probe", action="store_true", help="evidence for an ask; never a plan step (AC-IB5.4)")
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
    reviewed = sub.add_parser("review-open")
    reviewed.add_argument("--run-dir", required=True)
    decided = sub.add_parser("review-status")
    decided.add_argument("--run-dir", required=True)
    decided.add_argument("--ledger", default=None, help="the provenance ledger: {{subjects_root}}/ledger/authored.jsonl")
    sub.add_parser("selftest")
    args = parser.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    if args.cmd == "ask-open":
        return ask_open(args.run_dir, args.step_index, args.proposal, transport=AppiumTransport(args.run_dir),
                        arm=args.arm, session_id=args.session_id, spend_usd=args.spend_usd, turns=args.turns,
                        tool_use_id=args.tool_use_id, tool_name=args.tool_name)
    if args.cmd == "review-open":
        return review_open(args.run_dir)
    if args.cmd == "review-status":
        return review_status(args.run_dir, ledger=args.ledger)
    if args.cmd == "pause":
        state = pause(args.run_dir, open_kind=args.open_kind, open_id=args.open_id, arm=args.arm,
                      session_id=args.session_id, spend_usd=args.spend_usd, turns=args.turns,
                      transport=AppiumTransport(args.run_dir))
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
            probe=args.probe,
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
        _expect(rc == 2 and out.get("reason") == "uncertain_step" and failing == [(1, "C2")]
                and _status_of(bare) != "authored" and not (bare / "seal-manifest.json").exists(),
                f"AC-IB2.1: an AA60-shaped run with no ask must refuse uncertain_step on step 1 C2, rc={rc} out={out!r}")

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
        _expect([item["condition"] for item in _route_of(unbound, ledger)["uncertain"]] == ["C2"],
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
        _expect([(item["step_index"], item["condition"]) for item in route["uncertain"]] == [(1, "C3")],
                f"AC-IB5.4: a probe act in a step's span is a helper step, so C3 fails without an ask, route={route!r}")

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

        # CQ-IB4: a binding sealed on another run of the same build covers C2; another build's never does.
        source = root / "sealed-source"
        source.mkdir()
        _sealable(source, _aa60_records(source, _asked("ask-0001", 1, "A")),
                  [dict(_AA60_STEP, binding_ref="ask-0001", binding=dict(_AA60_BINDING))], prose=_SEED8_PROSE)
        (source / "replay_runtime.py").write_bytes((Path(__file__).resolve().parent / "replay_runtime.py").read_bytes())
        sealed, reason = seal_manifest(source, "none")
        _expect(reason is None and ledger_append(ledger, sealed)[1] is None, f"seal the source run, reason={reason!r}")
        for label, tree, wanted in (("other-build", "c" * 64, ["C2"]), ("same-build", "a" * 64, [])):
            run = root / f"reuse-{label}"
            run.mkdir()
            _sealable(run, _aa60_records(run), [dict(_AA60_STEP)], prose=_SEED8_PROSE, tree=tree)
            route = _route_of(run, ledger)
            _expect([item["condition"] for item in route["uncertain"]] == wanted,
                    f"AC-IB3.7: reuse from a {label} binding, route={route!r}")
        reused = _route_of(root / "reuse-same-build", ledger)["steps"][0]["bindings_reused"]
        _expect(reused == [{"phrase": "My Site", "rows": ["site-title-button"], "source": "reused",
                            "source_run": "sealed-source", "ask_id": "ask-0001", "tree_sha256": "a" * 64}],
                f"AC-IB3.7: a reuse records its source run and ask id, got {reused!r}")
        (source / "author-ir.json").write_text("{}\n", encoding="utf-8")
        _expect([item["condition"] for item in _route_of(root / "reuse-same-build", ledger)["uncertain"]] == ["C2"],
                "AC-IB3.7: a source run whose seal no longer verifies is never reused")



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

    def __call__(self, run_dir, form, ask_id=None):
        self.started.append((form, ask_id))
        return {"url": "http://127.0.0.1:9/", "port": 9, "pid": 0}, None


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

        rc, out = _out_of(ask_open, run, 1, _proposal(run, "second.json", trigger="T4"), start=forms)
        second = form_paths(run, "ask", "ask-0002")
        _expect(rc == 0 and out.get("ask_id") == "ask-0002", f"a second ask gets the next id, out={out!r}")
        write_answer(second, second["token"].read_text(encoding="utf-8").strip(), {"ask_id": "ask-0002", "choice": "C"})
        rc, out = _out_of(ask_status, run, "ask-0002")
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        _expect(rc == 0 and out.get("status") == "stopped" and meta.get("status") == "attempted_and_failed"
                and meta.get("failure_reason") == "ask_stopped: 1" and not (run / "seal-manifest.json").exists(),
                f"AC-IB3.3: a C answer ends attempted_and_failed with ask_stopped, rc={rc} out={out!r} meta={meta!r}")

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
    """An AA60-shaped run paused on an answered ask: one departed tap, one probe, an anchored plan."""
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
        records = [_observed(run, 1, STUDIO_FIXTURE_XML, "observe-0001.xml"), _committed(1, candidate_id=create, **act),
                   _observed(run, 2, screen, "observe-0002.xml"), _committed(2, candidate_id=ok, **act),
                   _observed(run, 3, STUDIO_FIXTURE_XML, "observe-0003.xml"), _committed(3, candidate_id=create, **act)]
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
    _selftest_route()
    _selftest_ask()
    _selftest_ask_input()
    _selftest_pause_resume()
    _selftest_review_gate()
    _selftest_review_assist()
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
