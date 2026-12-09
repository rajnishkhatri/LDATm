#!/usr/bin/env python3
"""LDATm shared replay runtime — the single tested home for the verdict oracle.

`CQ-H1` = shared runtime: authored replay scripts in `runs/<id>/<slug>.py` import
these pure decision functions instead of re-implementing them per run. The
functions here are stdlib-only and device-free (they take evidence/records/steps
dicts), so the oracle is unit-testable in one place.

Contract (spec `ldatm-pipeline-hardening`):
  * `outcome_of`   — AC-H1.1/.2/.3: a defined terminal success signal that never
                     fired is `fail` (never a fall-through `pass`); an N-item
                     collection asserts editor end-state (block present AND
                     image-cell count >= N); unevaluated fields stay `None`.
                     A deviation is `amber`, promoted to `pass_with_deviation`
                     only by a token-bound reviewer approval (AC-H3.3).
                     AC-MB1: `evidence_gaps` lists `no_terminal_signal`,
                     `no_step_records`, `step_missing_amber`, `unknown_rung`.
                     AC-OA6.4 adds `no_in_progress_negation` only when
                     `completion_claim` is true and `in_progress_negation` is not.
                     A gap turns a would-be pass, pass_with_deviation, or amber
                     into fail. Existing fail paths and their causes stay.
  * `classify_write` — AC-H2.0/.1/.2: seven-way, evidence-before-classify; an
                     observed app/device refusal outranks a bare locator miss;
                     `data` and the new `infra`/`session_crash` classes are
                     reachable.
  * `weaker`/`RANK`  — AC-H2.3: rank table includes `vision_crop`; the check is
                     guarded so an unknown rung never raises `KeyError`.
  * `redact`         — AC-H5.2: a final pass over the serialized text covering
                     whitespace-stripped, URL-encoded and base64(user:secret).
  * `build_docker_sql_cmd`/`docker_exec_sql` — AC-H5.1: the secret passes via the
                     child environment (`env=`, `-e NAME` name-only), never argv.
  * `wait_unique`    — AC-IB1.4: after a gesture, read the page until the arrival
                     (or finished) query names one row on `min_polls` reads in a
                     row, bounded by the step's `deadline_s`. A miss is
                     `arrival_timeout`/`finished_timeout`, a gap in `evidence_gaps`.
                     AC-IB1.6: `no_in_progress_negation` needs a declared query.
  * `seal_manifest`/`ledger_append`/`verify_chain`/`verify_seal` — AC-IB7: at
                     `authored` the run's replay files and sources are hashed into
                     `seal-manifest.json`, whose sha256 goes onto a hash-chained
                     ledger outside the run folder; replay verifies both before its
                     first gesture. The ledger detects change; it is not anchored.
  * `fire_assist`/`assist_approval_reason` — AC-IB9 (Wave C): an approved assist
                     reads the page once and taps its exact target only when its exact
                     trigger is there (`assist_fired`, else `assist_skipped`); replay
                     refuses an assist the sealed review did not approve.

Run `python3 -B replay_runtime.py selftest` for the red->green gate.
"""
from __future__ import annotations

import base64
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

# AC-H2.0 — seven-way cause taxonomy (environment vs infra split; session_crash added).
CAUSE_CLASSES = ("environment", "infra", "app", "data", "test", "runner", "session_crash")

# AC-H2.3 — vision_crop is the weakest rung; guarded lookups never KeyError.
RANK = {"id": 4, "text": 3, "structural": 2, "offset+under-tap": 1, "vision_crop": 0}


# --------------------------------------------------------------------------- #
# Redaction (AC-H5.2)
# --------------------------------------------------------------------------- #
def _secret_variants(secret: str) -> set[str]:
    """Common transforms a secret can survive into a serialized log line."""
    variants = {secret}
    variants.add(re.sub(r"\s+", "", secret))            # whitespace-stripped
    variants.add(urllib.parse.quote(secret, safe=""))   # URL-encoded
    variants.add(urllib.parse.quote_plus(secret))       # URL-encoded (+ for space)
    return {v for v in variants if v}


def redact(text: str, secrets, basic_pairs=None) -> str:
    """Redact every secret and its common transforms from `text`.

    `basic_pairs` = iterable of (user, secret) whose base64("user:secret") HTTP
    Basic token is also masked. Longest variants first so a short variant never
    masks only part of a longer one.
    """
    out = text
    variants: set[str] = set()
    for secret in secrets or []:
        if secret:
            variants |= _secret_variants(str(secret))
    for user, secret in basic_pairs or []:
        if user and secret:
            token = base64.b64encode(f"{user}:{secret}".encode()).decode()
            variants.add(token)
    for variant in sorted(variants, key=len, reverse=True):
        if variant and variant in out:
            out = out.replace(variant, "[redacted]")
    return out


# --------------------------------------------------------------------------- #
# Locator-ladder deviation (AC-H2.3)
# --------------------------------------------------------------------------- #
def weaker(authored, resolving, authored_under=None, under=None) -> bool:
    """True when `resolving` is a weaker rung than `authored` (a deviation).

    Guarded: an unknown rung (authored or resolving) is simply 'not weaker'
    rather than a `KeyError` that the caller mislabels `runner` (F13).
    """
    if resolving is None:
        return False
    if authored not in RANK or resolving not in RANK:
        return False
    if authored and RANK[resolving] < RANK[authored]:
        return True
    if resolving == "offset+under-tap" and authored_under and under != authored_under:
        return True
    return False


def any_amber(records) -> bool:
    return any(r.get("amber") for r in (records or []))


def _in_progress_gap(evidence: dict) -> list[str]:
    """AC-OA6.4 as amended by AC-IB1.6. Only a true completion claim without a true negation, and only when
    an in-progress query was declared. ``in_progress_declared`` false means none was; evidence without the
    key comes from a script stamped before the amendment, which always declared one.

    Absent or false claims leave the existing gap list unchanged.
    """
    if evidence.get("in_progress_declared") is False:
        return []
    if evidence.get("completion_claim") is True and evidence.get("in_progress_negation") is not True:
        return ["no_in_progress_negation"]
    return []


# AC-IB1.4: the two bounded waits after a gesture, and their evidence codes.
WAIT_CODES = ("arrival_timeout", "finished_timeout")
DEFAULT_WAIT_MIN_POLLS = 2
DEFAULT_WAIT_DEADLINE_S = 15
WAIT_POLL_S = 0.25


def _wait_gaps(evidence: dict) -> list[str]:
    return [code for code in WAIT_CODES if evidence.get(code) is True]


def query_count(page_xml, query) -> int:
    """How many visible rows with a positive size `query` names, by candidate id, accessibility id or label.

    A candidate id is ``c<n>`` over those rows in document order, as the stamped script's ``_find_row`` counts.
    """
    if not isinstance(page_xml, str) or not isinstance(query, str) or query == "":
        return 0
    try:
        root = ET.fromstring(page_xml)
    except ET.ParseError:
        return 0
    count = 0
    index = 0
    for elem in root.iter():
        if elem.attrib.get("visible", "true").lower() == "false":
            continue
        try:
            width = float(elem.attrib["width"])
            height = float(elem.attrib["height"])
        except (KeyError, ValueError):
            continue
        if width <= 0 or height <= 0:
            continue
        node_id = (elem.attrib.get("name") or elem.attrib.get("resource-id") or "").strip()
        text = (elem.attrib.get("label") or elem.attrib.get("text") or "").strip()
        candidate_id = "c" + str(index)
        index += 1
        if query == candidate_id or (node_id != "" and query == node_id) or (text != "" and query == text):
            count += 1
    return count


def _read_page_source(driver):
    return driver.page_source


def wait_unique(driver, query, deadline_s, min_polls, *, timeout_code="arrival_timeout",
                read=None, clock=None, sleep=None) -> dict:
    """AC-IB1.4, AC-IB8.2: read the page until `query` names exactly one row on `min_polls` reads in a row.

    Returns ``{"result": "hit" | timeout_code, "polls": n, "page_xml": last page}``. It reads at least
    `min_polls` times, and at `deadline_s` it returns `timeout_code`, never a hit it did not see. It never
    repeats a gesture. `read` defaults to ``driver.page_source``; the stamped script passes its own reader,
    so a dead session raises as it does everywhere else in the script.
    """
    if timeout_code not in WAIT_CODES:
        raise ValueError(f"timeout_code must be one of {WAIT_CODES}")
    needed = min_polls
    if isinstance(needed, bool) or not isinstance(needed, int) or needed < 1:
        needed = DEFAULT_WAIT_MIN_POLLS
    deadline = deadline_s
    if isinstance(deadline, bool) or not isinstance(deadline, (int, float)) or deadline != deadline:
        deadline = DEFAULT_WAIT_DEADLINE_S
    read = read or _read_page_source
    clock = clock or time.monotonic
    sleep = sleep or time.sleep
    started = clock()
    polls = 0
    streak = 0
    page = None
    while True:
        page = read(driver)
        polls += 1
        streak = streak + 1 if query_count(page, query) == 1 else 0
        if streak >= needed:
            return {"result": "hit", "polls": polls, "page_xml": page}
        if polls >= needed and clock() - started >= deadline:
            return {"result": timeout_code, "polls": polls, "page_xml": page}
        sleep(WAIT_POLL_S)


def evidence_gaps(records, evidence) -> list[str]:
    """AC-MB1.2 gap codes. A skipped record is not graded for amber or rung.

    Order is the spec order: missing terminal signal, empty records, then a
    non-skipped record with no boolean ``amber`` or a rung absent from ``RANK``.
    ``no_in_progress_negation`` is appended only for a completion claim (AC-OA6.4).
    """
    evidence = evidence if isinstance(evidence, dict) else {}
    gaps: list[str] = []
    if evidence.get("terminal_signal_defined") is not True:
        gaps.append("no_terminal_signal")
    recs = list(records) if records else []
    if not recs:
        gaps.append("no_step_records")
        gaps.extend(_in_progress_gap(evidence))
        gaps.extend(_wait_gaps(evidence))
        return gaps
    missing_amber = False
    unknown = False
    for rec in recs:
        if not isinstance(rec, dict):
            missing_amber = True
            unknown = True
            continue
        if rec.get("skipped") is True:
            continue
        if not isinstance(rec.get("amber"), bool):
            missing_amber = True
        if rec.get("authored_rung") not in RANK or rec.get("resolving_rung") not in RANK:
            unknown = True
    if missing_amber:
        gaps.append("step_missing_amber")
    if unknown:
        gaps.append("unknown_rung")
    gaps.extend(_in_progress_gap(evidence))
    gaps.extend(_wait_gaps(evidence))
    return gaps


def _gap_cause(evidence: dict) -> str:
    """Cause for a gap-closed result. Classifying signals only; otherwise test.

    ``environment``, ``tunnel_down`` / ``infra_unreachable``, an app dialog or
    device-log refusal, then ``data_shortfall``. This is not ``classify_write``:
    its default ``app`` and its write-left ``infra`` are not gap causes.
    """
    if not isinstance(evidence, dict):
        return "test"
    if evidence.get("environment"):
        return "environment"
    if evidence.get("tunnel_down") or evidence.get("infra_unreachable"):
        return "infra"
    dialog = evidence.get("dialog") or ""
    phone = evidence.get("phone") or ""
    access = evidence.get("access") or ""
    app_dialog = isinstance(dialog, str) and any(
        msg in dialog
        for msg in ("Something went wrong", "An error occured", "An error occurred")
    )
    write_left = isinstance(access, str) and ("/wp/v2/" in access or "wp/v2/" in access)
    device_log_refusal = (
        isinstance(phone, str) and "post-coordinator-post-publish-failed" in phone and not write_left
    )
    if (not evidence.get("post_created")) and (app_dialog or device_log_refusal):
        return "app"
    if evidence.get("data_shortfall"):
        return "data"
    return "test"


# --------------------------------------------------------------------------- #
# Honest telemetry (AC-H1.3)
# --------------------------------------------------------------------------- #
def honest(value, checked: bool):
    """An outcome field that was never evaluated reads as `None` (not_checked),
    never a default that looks like 'checked and negative'."""
    return value if checked else None


# --------------------------------------------------------------------------- #
# Cause classification (AC-H2.0/.1/.2)
# --------------------------------------------------------------------------- #
def classify_write(evidence: dict) -> str:
    """Seven-way, evidence-before-classify. Strongest/most-specific signal wins;
    an observed app/device refusal outranks a bare locator miss (F5)."""
    dialog = evidence.get("dialog") or ""
    phone = evidence.get("phone") or ""
    access = evidence.get("access") or ""
    write_left = "/wp/v2/" in access or "wp/v2/" in access
    same_phone = "post-coordinator-post-publish-failed" in phone
    app_dialog = any(
        msg in dialog
        for msg in ("Something went wrong", "An error occured", "An error occurred")
    )

    if evidence.get("session_crash"):
        return "session_crash"
    if evidence.get("runner"):
        return "runner"
    if evidence.get("environment"):
        return "environment"
    if evidence.get("tunnel_down") or evidence.get("infra_unreachable"):
        return "infra"
    # An observed app refusal (dialog or device-log) outranks a bare locator miss.
    if not evidence.get("post_created") and (app_dialog or (same_phone and not write_left)):
        return "app"
    # Seed/precondition shortfall with a healthy app+env — reachable (F4).
    if evidence.get("data_shortfall"):
        return "data"
    # The request left the device but the server never persisted it -> off-device.
    if write_left and not evidence.get("post_created") and not evidence.get("upload_visible"):
        return "infra"
    if evidence.get("upload_timeout"):
        return "app" if same_phone else "infra"
    # A locator miss with no higher-ranked evidence is genuinely the authored test.
    if evidence.get("locator_miss"):
        return "test"
    return "app"


# --------------------------------------------------------------------------- #
# Reviewer-gated deviation promotion (AC-H3.3)
# --------------------------------------------------------------------------- #
def review_ok(review, verify_token) -> bool:
    """A deviation becomes `pass_with_deviation` only with a token-bound,
    justified reviewer approval. `verify_token(token) -> bool` binds the
    approval to this run's served gate token (AC-H4.1 / H07)."""
    if not review or not review.get("reviewed"):
        return False
    if not (review.get("justification") or "").strip():
        return False
    token = review.get("token")
    if verify_token is None or not token:
        return False
    return bool(verify_token(token))


# --------------------------------------------------------------------------- #
# The verdict oracle (AC-H1.1/.2/.3, AC-H3.3)
# --------------------------------------------------------------------------- #
def outcome_of(records, evidence: dict, steps=None, review=None, verify_token=None):
    """Return (result, cause_class). result in
    {pass, pass_with_deviation, amber, fail}."""
    steps = steps or []

    # Hard faults first — a crashed session or a runner bug is never a pass.
    if evidence.get("session_crash"):
        return "fail", "session_crash"
    if evidence.get("runner"):
        return "fail", "runner"
    # A locator miss is a fail, but classify from evidence (F5) — not assumed 'test'.
    if evidence.get("locator_miss"):
        return "fail", classify_write(evidence)

    # F1/F2 — the terminal success-signal gate. A defined signal that never fired
    # (or an end state that does not hold the asserted collection) is a FAIL; a
    # terminal step MUST NOT fall through to pass on "no amber, no miss".
    if evidence.get("terminal_signal_defined"):
        if not evidence.get("success_signal_observed"):
            return "fail", classify_write(evidence)
        expected = evidence.get("expected_count")
        if expected is not None:
            if not evidence.get("end_state_block_present"):
                return "fail", classify_write(evidence)
            cells = evidence.get("end_state_image_cells")
            if cells is None or cells < expected:
                return "fail", classify_write(evidence)

    # Publish/write gate — only a truly-observed post_created clears it (F3: the
    # authored script emits post_created as None when it was never evaluated).
    write_steps = [s for s in steps if s.get("kind") == "write"]
    if write_steps and evidence.get("post_created") is not True:
        return "fail", classify_write(evidence)

    # Deviation -> amber, promotable to pass_with_deviation only by a token-bound
    # justified reviewer approval (AC-H3.3); absent that it stays amber.
    if any_amber(records):
        if review_ok(review, verify_token):
            result, cause = "pass_with_deviation", None
        else:
            result, cause = "amber", "test"
    else:
        result, cause = "pass", None
    # AC-MB1.1: a gap closes only these three results. Fail paths above are unchanged.
    if result in ("pass", "pass_with_deviation", "amber") and evidence_gaps(records, evidence):
        return "fail", _gap_cause(evidence)
    return result, cause


# --------------------------------------------------------------------------- #
# The provenance seal (AC-IB7). A record that detects change, not a proof of authorship:
# the ledger sits in a writable folder on this host and nothing anchors it (AC-IB7.6).
# --------------------------------------------------------------------------- #
SEAL_MANIFEST = "seal-manifest.json"
GENESIS_SHA256 = "0" * 64
LEDGER_KEYS = ("manifest_sha256", "prev_sha256", "run_id", "sealed_at")
SEALED_RUN_FILES = ("author-ir.json", "replay_runtime.py", "intake.json")


def canonical_json(obj) -> bytes:
    """The one byte form the manifest and the ledger lines are written and hashed in."""
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def _sha256_of(path) -> str | None:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def _json_object(path) -> dict | None:
    try:
        loaded = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return loaded if isinstance(loaded, dict) else None


def _script_name(meta: dict) -> str | None:
    name = meta.get("script_path")
    if not isinstance(name, str) or name == "" or name != Path(name).name or not name.endswith(".py"):
        return None
    if name.casefold() == "replay_runtime.py":
        return None
    return name


def _source_file(value) -> Path | None:
    """An absolute path from the intake, or None. A relative one is refused: the folder it was relative to is unknown."""
    if not isinstance(value, str) or value == "":
        return None
    path = Path(value).expanduser()
    return path if path.is_absolute() else None


def seal_manifest(run_dir, review, *, sealed_at=None) -> tuple[dict | None, str | None]:
    """AC-IB7.3: write ``seal-manifest.json`` and return ``{run_id, manifest_sha256, sealed_at}``.

    It hashes what replay reads (the script, ``author-ir.json``, this folder's ``replay_runtime.py``,
    ``intake.json`` and the login profile when one is set) and what the test was authored from (the prose
    file). It records the review, or ``"none"``, the credential key names, and the skill tree the eval
    version is computed from. It never opens the credentials file. On a refusal it writes nothing and
    returns ``(None, "seal_unreadable: <item>")``.
    """
    run_dir = Path(run_dir)
    intake = _json_object(run_dir / "intake.json")
    if intake is None:
        return None, "seal_unreadable: intake.json"
    run_id = intake.get("run_id")
    if not isinstance(run_id, str) or run_id == "":
        return None, "seal_unreadable: run_id"
    meta = _json_object(run_dir / "author-meta.json")
    script = _script_name(meta) if meta is not None else None
    if script is None:
        return None, "seal_unreadable: script_path"
    files = []
    for name in (script, *SEALED_RUN_FILES):
        digest = _sha256_of(run_dir / name)
        if digest is None:
            return None, f"seal_unreadable: {name}"
        files.append({"name": name, "path": name, "sha256": digest})
    target = intake.get("target") if isinstance(intake.get("target"), dict) else {}
    if target.get("login_profile") not in (None, ""):
        profile = _source_file(target.get("login_profile"))
        digest = _sha256_of(profile) if profile is not None else None
        if digest is None:
            return None, "seal_unreadable: login_profile"
        files.append({"name": "login_profile", "path": str(profile), "sha256": digest})
    source = intake.get("test_source") if isinstance(intake.get("test_source"), dict) else {}
    if source.get("kind") == "prose":
        prose = _source_file(source.get("path"))
        digest = _sha256_of(prose) if prose is not None else None
        if digest is None:
            return None, "seal_unreadable: prose"
        files.append({"name": "prose", "path": str(prose), "sha256": digest})
    credentials = intake.get("credentials") if isinstance(intake.get("credentials"), dict) else {}
    keys = credentials.get("keys_present")
    approved = run_dir / "intake-approved.sha256"
    approved_sha = None
    if approved.is_file():
        try:
            approved_sha = approved.read_text(encoding="utf-8").strip() or None
        except (OSError, UnicodeDecodeError):
            return None, "seal_unreadable: intake-approved.sha256"
    provision = intake.get("provision") if isinstance(intake.get("provision"), dict) else {}
    skill = provision.get("skill_tree") if isinstance(provision.get("skill_tree"), dict) else {}
    head = skill.get("head")
    dirty = skill.get("dirty")
    stamp = sealed_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest = {
        "manifest_version": 1,
        "run_id": run_id,
        "sealed_at": stamp,
        "files": files,
        "intake_approved_sha256": approved_sha,
        "credentials_keys": [key for key in keys if isinstance(key, str)] if isinstance(keys, list) else [],
        "review": review,
        "eval_version": {
            "skill_head": head if isinstance(head, str) else None,
            "skill_tree_dirty": dirty if isinstance(dirty, bool) else None,
        },
    }
    data = canonical_json(manifest)
    (run_dir / SEAL_MANIFEST).write_bytes(data)
    return {"run_id": run_id, "manifest_sha256": hashlib.sha256(data).hexdigest(), "sealed_at": stamp}, None


def _ledger_entries(ledger) -> tuple[list | None, str | None]:
    """Each line's bytes (without its newline) and its record, or None for a line that is not a ledger record."""
    path = Path(ledger)
    if not path.exists():
        return [], None
    try:
        data = path.read_bytes()
    except OSError:
        return None, "ledger_unreadable"
    if data == b"":
        return [], None
    parts = data.split(b"\n")
    complete = data.endswith(b"\n")
    if complete:
        parts = parts[:-1]
    entries = []
    for number, raw in enumerate(parts):
        record = None
        try:
            loaded = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            loaded = None
        if (
            isinstance(loaded, dict)
            and set(loaded) == set(LEDGER_KEYS)
            and all(isinstance(loaded[key], str) and loaded[key] != "" for key in LEDGER_KEYS)
            and canonical_json(loaded)[:-1] == raw
            and (complete or number < len(parts) - 1)
        ):
            record = loaded
        entries.append((raw, record))
    return entries, None


def _first_break(entries) -> int | None:
    """The index of the first line whose prev_sha256 is not the sha256 of the line before it."""
    previous = GENESIS_SHA256
    for index, (raw, record) in enumerate(entries):
        if record is None or record["prev_sha256"] != previous:
            return index
        previous = hashlib.sha256(raw).hexdigest()
    return None


def verify_chain(ledger) -> tuple[bool, str | None]:
    """AC-IB7.2: True when every line chains to the one before it. A missing ledger is an empty chain."""
    entries, reason = _ledger_entries(ledger)
    if reason:
        return False, reason
    if _first_break(entries) is not None:
        return False, "ledger_chain_broken"
    return True, None


def ledger_append(ledger, line) -> tuple[dict | None, str | None]:
    """AC-IB7.2, AC-IB7.3: append one ``{run_id, manifest_sha256, sealed_at, prev_sha256}`` line.

    It holds an exclusive lock on ``<ledger>.lock``, verifies the whole chain, and writes with ``O_APPEND``.
    A broken chain writes nothing and returns ``(None, "ledger_chain_broken")``. A line is never edited.
    """
    if not isinstance(line, dict) or any(
        not isinstance(line.get(key), str) or line.get(key) == "" for key in ("run_id", "manifest_sha256", "sealed_at")
    ):
        return None, "ledger_line"
    path = Path(ledger)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = os.open(str(path) + ".lock", os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        entries, reason = _ledger_entries(path)
        if reason:
            return None, reason
        if _first_break(entries) is not None:
            return None, "ledger_chain_broken"
        previous = hashlib.sha256(entries[-1][0]).hexdigest() if entries else GENESIS_SHA256
        record = {
            "manifest_sha256": line["manifest_sha256"],
            "prev_sha256": previous,
            "run_id": line["run_id"],
            "sealed_at": line["sealed_at"],
        }
        data = canonical_json(record)
        handle = os.open(str(path), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            written = 0
            while written < len(data):
                written += os.write(handle, data[written:])
            os.fsync(handle)
        finally:
            os.close(handle)
        return record, None
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        os.close(lock)


def _mismatch(item: str, manifest_sha256=None) -> dict:
    return {"seal": "mismatch", "manifest_sha256": manifest_sha256, "reason": f"provenance_mismatch: {item}"}


def _sealed_file(run_dir: Path, item) -> Path | None:
    if not isinstance(item, dict) or not all(isinstance(item.get(key), str) for key in ("name", "path", "sha256")):
        return None
    path = Path(item["path"])
    if path.is_absolute():
        return path
    resolved = (run_dir / path).resolve()
    root = run_dir.resolve()
    return resolved if root in resolved.parents else None


def verify_seal(run_dir, ledger) -> dict:
    """AC-IB7.1, AC-IB7.4, AC-IB7.5: check the seal before the first gesture.

    Returns ``{"seal": "sealed" | "mismatch" | "unsealed", "manifest_sha256", "reason"}``. A run with no
    manifest whose id is on no ledger line is ``unsealed`` (``CQ-IB9``). A ledgered run with no manifest, a
    manifest that is not the ledger's, a broken chain up to the run's line, or any file whose sha256 changed
    is ``mismatch`` with ``provenance_mismatch: <first differing item>``.
    """
    run_dir = Path(run_dir)
    entries, reason = _ledger_entries(ledger) if ledger else (None, "ledger_missing")
    manifest_path = run_dir / SEAL_MANIFEST
    if not manifest_path.exists():
        intake = _json_object(run_dir / "intake.json")
        run_id = intake.get("run_id") if intake is not None else None
        if not isinstance(run_id, str) or run_id == "":
            return _mismatch("intake.json")
        if entries is None:
            return _mismatch("ledger")
        named = run_id.encode("utf-8")
        for raw, record in entries:
            if (record is not None and record["run_id"] == run_id) or (record is None and named in raw):
                return _mismatch(SEAL_MANIFEST)
        return {"seal": "unsealed", "manifest_sha256": None, "reason": None}
    try:
        raw_manifest = manifest_path.read_bytes()
    except OSError:
        return _mismatch(SEAL_MANIFEST)
    manifest_sha = hashlib.sha256(raw_manifest).hexdigest()
    try:
        manifest = json.loads(raw_manifest.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _mismatch(SEAL_MANIFEST, manifest_sha)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        return _mismatch(SEAL_MANIFEST, manifest_sha)
    if entries is None:
        return _mismatch("ledger", manifest_sha)
    run_id = manifest.get("run_id")
    found = None
    for index, (_raw, record) in enumerate(entries):
        if record is not None and record["run_id"] == run_id:
            found = index
    if found is None or _first_break(entries[: found + 1]) is not None:
        return _mismatch("ledger", manifest_sha)
    if entries[found][1]["manifest_sha256"] != manifest_sha:
        return _mismatch(SEAL_MANIFEST, manifest_sha)
    for item in manifest["files"]:
        path = _sealed_file(run_dir, item)
        if path is None:
            return _mismatch(SEAL_MANIFEST, manifest_sha)
        if _sha256_of(path) != item["sha256"]:
            return _mismatch(item["name"], manifest_sha)
    return {"seal": "sealed", "manifest_sha256": manifest_sha, "reason": None}


# --------------------------------------------------------------------------- #
# Replay-time assists (AC-IB9, Wave C). An assist is a helper step a reviewer kept as an "approved assist":
# replay reads the page once and taps its exact target only when its exact trigger is on screen. No model runs.
# --------------------------------------------------------------------------- #
ASSIST_DECISION = "approved_assist"
# helper_kind -> assist. AC-IB9.2: dismiss or skip only; an extra wait is never an assist.
ASSIST_KINDS = {"dismiss": "dismiss", "unplanned_screen": "skip"}
MAX_ASSISTS = 3


def assist_item(item) -> bool:
    """A review item a reviewer may keep as an approved assist: an R2 helper step of an assist kind."""
    return (isinstance(item, dict) and item.get("trigger") == "R2" and item.get("helper") is True
            and item.get("helper_kind") in ASSIST_KINDS)


def approved_assist_steps(review) -> set:
    """AC-IB9.1: the step indexes whose helper-step item the review's decisions keep as an approved assist."""
    if not isinstance(review, dict):
        return set()
    decisions = review.get("decisions")
    items = review.get("items")
    if not isinstance(decisions, dict) or not isinstance(items, list):
        return set()
    return {item.get("step_index") for item in items
            if assist_item(item) and decisions.get(item.get("id")) == ASSIST_DECISION}


def assist_approval_reason(run_dir, steps) -> str | None:
    """AC-IB9.1: replay refuses an assist step the sealed review did not keep as an approved assist.

    The script calls this after ``verify_seal``, so the manifest it reads is the sealed one. A run with no
    manifest has no review, so any assist in it refuses.
    """
    assists = [step for step in steps or [] if isinstance(step, dict) and step.get("kind") == "assist"]
    if not assists:
        return None
    manifest = _json_object(Path(run_dir) / SEAL_MANIFEST)
    approved = approved_assist_steps(manifest.get("review") if manifest is not None else None)
    for step in assists:
        if step.get("step_index") not in approved:
            return f"assist_unapproved: step {step.get('step_index')}"
    return "assist_limits" if len(assists) > MAX_ASSISTS else None


def trigger_present(page_xml, trigger) -> bool:
    """AC-IB9.3: the exact trigger, element type and label, is one visible row with a positive size."""
    if not isinstance(trigger, dict) or not isinstance(page_xml, str):
        return False
    kind, label = trigger.get("type"), trigger.get("label")
    if not isinstance(kind, str) or not isinstance(label, str) or kind == "" or label == "":
        return False
    try:
        root = ET.fromstring(page_xml)
    except ET.ParseError:
        return False
    count = 0
    for elem in root.iter():
        if elem.tag.rsplit("}", 1)[-1] != kind or elem.attrib.get("label") != label:
            continue
        if elem.attrib.get("visible", "true").lower() == "false":
            continue
        try:
            if float(elem.attrib["width"]) <= 0 or float(elem.attrib["height"]) <= 0:
                continue
        except (KeyError, ValueError):
            continue
        count += 1
    return count == 1


def fire_assist(driver, step, *, tap, read=None) -> dict:
    """AC-IB9.3: read the page once. If the exact trigger is on it, tap the exact target and log
    ``assist_fired``; otherwise log ``assist_skipped``. No model runs and nothing retries.

    ``tap(driver, step)`` is the script's own gesture and returns whether it hit. A trigger whose target it
    could not tap logs ``assist_skipped`` with ``target_missing``, which the script counts as a locator miss.
    """
    page = (read or _read_page_source)(driver)
    record = {"step_index": step.get("step_index"), "before_step": step.get("before_step"), "assist": step.get("assist")}
    if not trigger_present(page, step.get("trigger")):
        return dict(record, event="assist_skipped", reason="trigger_absent")
    if not tap(driver, step):
        return dict(record, event="assist_skipped", reason="target_missing")
    return dict(record, event="assist_fired")


# --------------------------------------------------------------------------- #
# DB helper — secret via child env, never argv (AC-H5.1)
# --------------------------------------------------------------------------- #
def build_docker_sql_cmd(container, db_user, db_name, sql, pwd_var="MYSQL_PWD"):
    """Name-only `-e MYSQL_PWD`: docker forwards it from the child env; the value
    never appears in the host process table."""
    return [
        "docker", "exec", "-e", pwd_var, container,
        "mariadb", "-u", db_user, "--batch", "--raw", db_name, "-e", sql,
    ]


def docker_exec_sql(container, db_user, db_pass, db_name, sql,
                    pwd_var="MYSQL_PWD", runner=subprocess.run):
    cmd = build_docker_sql_cmd(container, db_user, db_name, sql, pwd_var)
    child_env = dict(os.environ)
    child_env[pwd_var] = db_pass
    return runner(cmd, capture_output=True, text=True, env=child_env)


# --------------------------------------------------------------------------- #
# selftest — each assertion encodes a finding (red -> green)
# --------------------------------------------------------------------------- #
def _expect(cond, msg):
    if not cond:
        print(f"[FAIL] {msg}", file=sys.stderr)
        raise AssertionError(msg)


def selftest() -> int:
    STEPS = [{"kind": "tap", "name": "add-image"}, {"kind": "assert", "name": "gallery", "wait_text": "Image Block. Row 1"}]
    complete_step = [{"authored_rung": "id", "resolving_rung": "id", "amber": False}]

    # F1 — a defined terminal success signal that never fired is FAIL, not pass.
    ev_missing = {"terminal_signal_defined": True, "success_signal_observed": False,
                  "locator_miss": False, "post_created": None}
    res, cause = outcome_of(complete_step, ev_missing, STEPS)
    _expect(res == "fail", f"F1: missing terminal signal must be fail, got {res!r}/{cause!r}")

    # F1 — the healthy end state still passes.
    ev_ok = {"terminal_signal_defined": True, "success_signal_observed": True,
             "expected_count": 2, "end_state_block_present": True, "end_state_image_cells": 2}
    _expect(outcome_of(complete_step, ev_ok, STEPS)[0] == "pass", "F1: healthy end state must pass")

    # F2 — fewer image cells than asserted is FAIL (not 'N thumbnails were tappable').
    ev_short = dict(ev_ok, end_state_image_cells=1)
    _expect(outcome_of(complete_step, ev_short, STEPS)[0] == "fail", "F2: <N image cells must fail")
    ev_noblock = dict(ev_ok, end_state_block_present=False)
    _expect(outcome_of(complete_step, ev_noblock, STEPS)[0] == "fail", "F2: missing block must fail")

    # F3 — honest unevaluated fields.
    _expect(honest(False, checked=False) is None, "F3: unevaluated field must be None")
    _expect(honest(True, checked=True) is True, "F3: evaluated field keeps its value")

    # F4 — data is reachable.
    _expect(classify_write({"data_shortfall": True}) == "data", "F4: data must be reachable")

    # F5 — an app dialog outranks a bare locator miss.
    _expect(classify_write({"locator_miss": True, "dialog": "Something went wrong",
                            "post_created": False}) == "app",
            "F5: app refusal must outrank locator_miss")
    _expect(classify_write({"locator_miss": True}) == "test",
            "F5: a bare locator miss with no higher evidence is test")

    # AC-H2.0 — infra and session_crash are reachable and distinct.
    _expect(classify_write({"tunnel_down": True}) == "infra", "H2.0: tunnel_down -> infra")
    _expect(classify_write({"session_crash": True}) == "session_crash",
            "H2.0: session drop -> session_crash")
    _expect(classify_write({"environment": True}) == "environment",
            "H2.0: device/OS signal -> environment")
    _expect(set(CAUSE_CLASSES) == {"environment", "infra", "app", "data", "test",
                                   "runner", "session_crash"}, "H2.0: seven classes")

    # F13 — vision_crop never KeyErrors and ranks weakest.
    _expect(weaker("id", "vision_crop") is True, "F13: vision_crop is weaker than id")
    _expect(weaker("vision_crop", "vision_crop") is False, "F13: same rung not weaker")
    _expect(weaker("id", "made_up_rung") is False, "F13: unknown rung guarded (no KeyError)")

    # AC-H3.3 — pass_with_deviation only via a token-bound justified review.
    amber_records = [{"amber": True, "authored_rung": "id", "resolving_rung": "offset+under-tap"}]
    good_review = {"reviewed": True, "justification": "flaky picker, cells correct", "token": "T-OK"}
    verify = lambda t: t == "T-OK"
    _expect(outcome_of(complete_step, ev_ok, STEPS)[0] == "pass", "sanity: clean pass")
    r_dev, _ = outcome_of(amber_records, ev_ok, STEPS, review=good_review, verify_token=verify)
    _expect(r_dev == "pass_with_deviation", f"H3.3: token-bound review -> pass_with_deviation, got {r_dev!r}")
    r_amber, _ = outcome_of(amber_records, ev_ok, STEPS)
    _expect(r_amber == "amber", f"H3.3: no review stays amber, got {r_amber!r}")
    r_forged, _ = outcome_of(amber_records, ev_ok, STEPS,
                             review=dict(good_review, token="FORGED"), verify_token=verify)
    _expect(r_forged == "amber", "H3.3: forged token stays amber")
    r_nojust, _ = outcome_of(amber_records, ev_ok, STEPS,
                             review=dict(good_review, justification=""), verify_token=verify)
    _expect(r_nojust == "amber", "H3.3: empty justification stays amber")

    # F11 — redaction survives common transforms.
    _expect("[redacted]" in redact("x abc123 y", ["abc 123"]),
            "F11: whitespace-stripped secret must redact")
    _expect("hunter2" not in redact("pw=hunter2", ["hunter2"]), "F11: exact secret must redact")
    _expect("a%2Fb" not in redact("tok=a%2Fb;", ["a/b"]), "F11: URL-encoded secret must redact")
    basic = base64.b64encode(b"admin:s3cret").decode()
    _expect("[redacted]" in redact(f"Authorization: Basic {basic}", [], [("admin", "s3cret")]),
            "F11: base64(user:secret) must redact")

    # F12 — the DB password never appears in argv; the name-only -e is present.
    captured = {}
    def fake_runner(cmd, **kw):
        captured["cmd"] = cmd
        captured["env"] = kw.get("env", {})
        class _P:  # noqa
            returncode, stdout, stderr = 0, "", ""
        return _P()
    docker_exec_sql("db-1", "wp", "TOPSECRETpw", "wp", "SELECT 1;",
                    runner=fake_runner)
    _expect(all("TOPSECRETpw" not in str(tok) for tok in captured["cmd"]),
            "F12: secret must not appear in argv")
    _expect("-e" in captured["cmd"] and "MYSQL_PWD" in captured["cmd"],
            "F12: name-only -e MYSQL_PWD must be present")
    _expect(captured["env"].get("MYSQL_PWD") == "TOPSECRETpw",
            "F12: secret must pass via child env")

    # AC-MB1 — a gap can only close a would-be pass / pass_with_deviation / amber.
    res, cause = outcome_of([], {})
    _expect(res == "fail" and cause == "test",
            f"AC-MB1.1: outcome_of([], {{}}) must be fail/test, got {res!r}/{cause!r}")
    _expect(evidence_gaps([], {}) == ["no_terminal_signal", "no_step_records"],
            f"AC-MB1.2: empty call gaps, got {evidence_gaps([], {})!r}")

    res, cause = outcome_of([], {"environment": True})
    _expect(res == "fail" and cause == "environment",
            f"AC-MB1.3: environment on a gap must be fail/environment, got {res!r}/{cause!r}")
    res, cause = outcome_of([], {"tunnel_down": True})
    _expect(res == "fail" and cause == "infra",
            f"AC-MB1.3: tunnel_down on a gap must be fail/infra, got {res!r}/{cause!r}")
    res, cause = outcome_of([], {"infra_unreachable": True})
    _expect(res == "fail" and cause == "infra",
            f"AC-MB1.3: infra_unreachable on a gap must be fail/infra, got {res!r}/{cause!r}")
    res, cause = outcome_of([], {"data_shortfall": True})
    _expect(res == "fail" and cause == "data",
            f"AC-MB1.3: data_shortfall on a gap must be fail/data, got {res!r}/{cause!r}")
    res, cause = outcome_of([], {"dialog": "Something went wrong", "post_created": False})
    _expect(res == "fail" and cause == "app",
            f"AC-MB1.3: app dialog on a gap must be fail/app, got {res!r}/{cause!r}")
    res, cause = outcome_of(
        [], {"phone": "post-coordinator-post-publish-failed", "post_created": False})
    _expect(res == "fail" and cause == "app",
            f"AC-MB1.3: device-log refusal on a gap must be fail/app, got {res!r}/{cause!r}")

    complete = [{"authored_rung": "id", "resolving_rung": "id", "amber": False}]
    ev_pass = {"terminal_signal_defined": True, "success_signal_observed": True}
    res, cause = outcome_of(complete, ev_pass)
    _expect(res == "pass" and cause is None and evidence_gaps(complete, ev_pass) == [],
            f"AC-MB1.2: complete record with signal defined and observed must pass, got {res!r}/{cause!r} gaps={evidence_gaps(complete, ev_pass)!r}")

    ev_nosig = {"success_signal_observed": True}
    res, cause = outcome_of(complete, ev_nosig)
    gaps = evidence_gaps(complete, ev_nosig)
    _expect(res == "fail" and cause == "test" and gaps == ["no_terminal_signal"],
            f"AC-MB1.2: removing the signal must be fail/test no_terminal_signal, got {res!r}/{cause!r} {gaps!r}")
    ev_sig_false = {"terminal_signal_defined": False, "success_signal_observed": True}
    res, cause = outcome_of(complete, ev_sig_false)
    gaps = evidence_gaps(complete, ev_sig_false)
    _expect(res == "fail" and cause == "test" and "no_terminal_signal" in gaps,
            f"AC-MB1.2: signal not true must be fail/test no_terminal_signal, got {res!r}/{cause!r} {gaps!r}")

    no_amber = [{"authored_rung": "id", "resolving_rung": "id"}]
    res, cause = outcome_of(no_amber, ev_pass)
    gaps = evidence_gaps(no_amber, ev_pass)
    _expect(res == "fail" and cause == "test" and gaps == ["step_missing_amber"],
            f"AC-MB1.2: removing amber must be fail/test step_missing_amber, got {res!r}/{cause!r} {gaps!r}")

    ocr = [{"authored_rung": "ocr", "resolving_rung": "id", "amber": False}]
    res, cause = outcome_of(ocr, ev_pass)
    gaps = evidence_gaps(ocr, ev_pass)
    _expect(res == "fail" and cause == "test" and gaps == ["unknown_rung"],
            f"AC-MB1.2: rung ocr must be fail/test unknown_rung, got {res!r}/{cause!r} {gaps!r}")
    missing_rung = [{"resolving_rung": "id", "amber": False}]
    gaps = evidence_gaps(missing_rung, ev_pass)
    _expect(outcome_of(missing_rung, ev_pass) == ("fail", "test") and gaps == ["unknown_rung"],
            f"AC-MB1.2: absent authored_rung must be fail/test unknown_rung, got {outcome_of(missing_rung, ev_pass)!r} {gaps!r}")
    missing_resolving = [{"authored_rung": "id", "amber": False}]
    gaps = evidence_gaps(missing_resolving, ev_pass)
    _expect(outcome_of(missing_resolving, ev_pass) == ("fail", "test") and gaps == ["unknown_rung"],
            f"AC-MB1.2: absent resolving_rung must be fail/test unknown_rung, got {outcome_of(missing_resolving, ev_pass)!r} {gaps!r}")

    skipped = [{"skipped": True, "authored_rung": "ocr"}]
    _expect(evidence_gaps(skipped, ev_pass) == [] and outcome_of(skipped, ev_pass) == ("pass", None),
            f"AC-MB1.2: skipped record must not open step_missing_amber or unknown_rung, got {evidence_gaps(skipped, ev_pass)!r} {outcome_of(skipped, ev_pass)!r}")

    amber_gap = [{"amber": True, "authored_rung": "ocr", "resolving_rung": "id"}]
    res, cause = outcome_of(amber_gap, ev_pass, review=good_review, verify_token=verify)
    _expect(res == "fail" and cause == "test" and "unknown_rung" in evidence_gaps(amber_gap, ev_pass),
            f"AC-MB1.1: amber record with a valid review but a gap must be fail, got {res!r}/{cause!r}")
    amber_ok = [{"amber": True, "authored_rung": "id", "resolving_rung": "text"}]
    res, cause = outcome_of(amber_ok, ev_pass, review=good_review, verify_token=verify)
    _expect(res == "pass_with_deviation" and evidence_gaps(amber_ok, ev_pass) == [],
            f"AC-MB1.1: amber record with a valid review and no gap must stay pass_with_deviation, got {res!r}/{cause!r}")

    # Existing fail paths keep today's result and cause even when gaps are also present.
    got = outcome_of([], {"session_crash": True})
    _expect(got == ("fail", "session_crash"),
            f"AC-MB1.1: session_crash evidence must stay fail/session_crash, got {got!r}")
    got = outcome_of(
        [],
        {"terminal_signal_defined": True, "success_signal_observed": False, "environment": True},
    )
    _expect(got == ("fail", "environment"),
            f"AC-MB1.1: signal defined, not observed, environment must stay fail/environment, got {got!r}")
    try:
        weaker("ocr", "id")
    except Exception as exc:
        _expect(False, f"AC-MB1.2: weaker('ocr', 'id') raised {type(exc).__name__}: {exc}")

    # AC-OA6.4 — a completion claim without the in-progress negation is a gap.
    # A claim that is absent or false must not add the code. authoring_window is untouched.
    ev_claim = dict(ev_pass, completion_claim=True, in_progress_negation=False)
    res, cause = outcome_of(complete, ev_claim)
    gaps = evidence_gaps(complete, ev_claim)
    _expect(
        res == "fail" and cause == "test" and "no_in_progress_negation" in gaps,
        "AC-OA6.4: completion claim without negation must be fail/test "
        f"with no_in_progress_negation, got {res!r}/{cause!r} {gaps!r}",
    )
    ev_held = dict(ev_pass, completion_claim=True, in_progress_negation=True)
    res, cause = outcome_of(complete, ev_held)
    gaps = evidence_gaps(complete, ev_held)
    _expect(
        res == "pass" and cause is None and "no_in_progress_negation" not in gaps,
        "AC-OA6.4: negation true must stay pass with no new code, "
        f"got {res!r}/{cause!r} {gaps!r}",
    )
    ev_false = dict(ev_pass, completion_claim=False)
    _expect(
        outcome_of(complete, ev_false) == ("pass", None)
        and "no_in_progress_negation" not in evidence_gaps(complete, ev_false)
        and "no_in_progress_negation" not in evidence_gaps(complete, ev_pass),
        "AC-OA6.4: claim absent or false must not add no_in_progress_negation",
    )
    res, cause = outcome_of(amber_records, ev_claim, review=good_review, verify_token=verify)
    _expect(
        res == "fail" and "no_in_progress_negation" in evidence_gaps(amber_records, ev_claim),
        "AC-OA6.4: a would-be pass_with_deviation with the claim and no negation must fail, "
        f"got {res!r}/{cause!r}",
    )
    res, cause = outcome_of(amber_records, ev_claim)
    _expect(
        res == "fail" and cause == "test" and "no_in_progress_negation" in evidence_gaps(amber_records, ev_claim),
        "AC-OA6.4: a would-be amber with the claim and no negation must fail, "
        f"got {res!r}/{cause!r}",
    )
    ev_env = dict(ev_claim, environment=True)
    res, cause = outcome_of(complete, ev_env)
    _expect(
        res == "fail" and cause == "environment" and "no_in_progress_negation" in evidence_gaps(complete, ev_env),
        "AC-OA6.4: an environment gap cause must stay environment, "
        f"got {res!r}/{cause!r} {evidence_gaps(complete, ev_env)!r}",
    )

    _selftest_wait()
    _selftest_must_fail()
    _selftest_seal()
    _selftest_assist()

    print("selftest: PASS (replay_runtime oracle, taxonomy, review-gate, redact, argv-safe sql, arrival wait, seal, assists)")
    return 0


def _seal_fixture(root, name: str = "run-a"):
    """A sealed-shape run folder under a temporary subjects root. Every file is synthetic."""
    import json
    from pathlib import Path

    subjects = Path(root) / "subjects"
    run = subjects / "runs" / name
    run.mkdir(parents=True)
    (subjects / "login-profiles").mkdir(exist_ok=True)
    prose = subjects / "tests" / f"{name}.md"
    prose.parent.mkdir(exist_ok=True)
    prose.write_text("1. Tap Create.\n", encoding="utf-8")
    profile = subjects / "login-profiles" / f"{name}.json"
    profile.write_text('{"steps": []}\n', encoding="utf-8")
    secret_file = subjects / "secrets" / f"{name}.env"
    secret_file.parent.mkdir(exist_ok=True)
    secret_file.write_text("SAMPLE_KEY=fixture-value-never-hashed\n", encoding="utf-8")
    intake = {
        "run_id": name,
        "test_source": {"kind": "prose", "path": str(prose)},
        "target": {"login_profile": str(profile), "build": {"tree_sha256": "a" * 64}},
        "credentials": {"env_path": str(secret_file), "keys_present": ["SAMPLE_KEY"]},
        "provision": {"status": "ready", "skill_tree": {"head": "abc1234", "dirty": False}},
    }
    (run / "intake.json").write_text(json.dumps(intake) + "\n", encoding="utf-8")
    (run / "author-meta.json").write_text(json.dumps({"script_path": "flow.py", "status": "draft"}) + "\n", encoding="utf-8")
    (run / "flow.py").write_text("import replay_runtime as rt\n", encoding="utf-8")
    (run / "author-ir.json").write_text('{"setup_steps":[],"steps":[]}\n', encoding="utf-8")
    (run / "replay_runtime.py").write_bytes(Path(__file__).read_bytes())
    return subjects, run, profile, secret_file


def _seal_run(run, ledger):
    sealed, reason = seal_manifest(run, "none", sealed_at="2026-12-09T12:00:00Z")
    if reason:
        return reason
    _line, reason = ledger_append(ledger, {
        "run_id": sealed["run_id"], "manifest_sha256": sealed["manifest_sha256"], "sealed_at": sealed["sealed_at"],
    })
    return reason


def _selftest_seal() -> None:
    """AC-IB7.1 to AC-IB7.6: seal at authored, verify before the first gesture, and claim no more than that."""
    import ast
    import hashlib
    import json
    import os
    import tempfile
    from pathlib import Path

    _expect(canonical_json({"b": 1, "a": "é"}) == '{"a":"é","b":1}\n'.encode("utf-8"),
            "canonical_json must sort keys, drop spaces, keep UTF-8, and end with one newline")

    with tempfile.TemporaryDirectory() as tmp:
        subjects, run, profile, secret_file = _seal_fixture(tmp)
        ledger = subjects / "ledger" / "authored.jsonl"
        os.chmod(secret_file, 0)
        try:
            reason = _seal_run(run, ledger)
        finally:
            os.chmod(secret_file, 0o600)
        _expect(reason is None, f"AC-IB7.3: seal and append must succeed, got {reason!r}")
        manifest_bytes = (run / SEAL_MANIFEST).read_bytes()
        manifest = json.loads(manifest_bytes)
        named = {item.get("name") for item in manifest.get("files", [])}
        _expect({"flow.py", "author-ir.json", "replay_runtime.py", "intake.json", "login_profile", "prose"} <= named
                and str(secret_file) not in manifest_bytes.decode("utf-8")
                and "fixture-value-never-hashed" not in manifest_bytes.decode("utf-8")
                and manifest.get("credentials_keys") == ["SAMPLE_KEY"]
                and manifest.get("review") == "none"
                and manifest.get("run_id") == "run-a"
                and manifest.get("sealed_at") == "2026-12-09T12:00:00Z"
                and manifest.get("eval_version") == {"skill_head": "abc1234", "skill_tree_dirty": False},
                f"AC-IB7.3: the manifest must hash what replay reads and the sources, never the credentials file, "
                f"got {manifest!r}")
        lines = ledger.read_bytes().split(b"\n")
        first = json.loads(lines[0])
        _expect(len(lines) == 2 and lines[1] == b"" and first == {
            "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(), "prev_sha256": "0" * 64,
            "run_id": "run-a", "sealed_at": "2026-12-09T12:00:00Z"},
            f"AC-IB7.3: one ledger line chained to 64 zeros, got {lines!r}")

        got = verify_seal(run, ledger)
        _expect(got == {"seal": "sealed", "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(), "reason": None},
                f"AC-IB7.4: an untouched seal must verify, got {got!r}")
        (run / "replay_runtime.py").write_bytes((run / "replay_runtime.py").read_bytes())
        _expect(verify_seal(run, ledger).get("seal") == "sealed",
                "a byte-identical rewrite of the runtime must still verify")

        for target, item in ((run / "flow.py", "flow.py"), (run / "author-ir.json", "author-ir.json"),
                             (run / "replay_runtime.py", "replay_runtime.py"), (run / "intake.json", "intake.json"),
                             (profile, "login_profile")):
            original = target.read_bytes()
            changed = bytearray(original)
            changed[-2] ^= 1
            target.write_bytes(bytes(changed))
            got = verify_seal(run, ledger)
            target.write_bytes(original)
            _expect(got.get("seal") == "mismatch" and got.get("reason") == f"provenance_mismatch: {item}",
                    f"AC-IB7.1: a changed byte in {item} must be provenance_mismatch: {item}, got {got!r}")

        original = (run / SEAL_MANIFEST).read_bytes()
        (run / SEAL_MANIFEST).write_bytes(original.replace(b'"review":"none"', b'"review":"nope"'))
        got = verify_seal(run, ledger)
        (run / SEAL_MANIFEST).write_bytes(original)
        _expect(got.get("reason") == "provenance_mismatch: seal-manifest.json",
                f"AC-IB7.1: an edited manifest is not the one on the ledger, got {got!r}")

        (run / SEAL_MANIFEST).unlink()
        got = verify_seal(run, ledger)
        (run / SEAL_MANIFEST).write_bytes(original)
        _expect(got.get("seal") == "mismatch" and got.get("reason") == "provenance_mismatch: seal-manifest.json",
                f"AC-IB7.1: a deleted manifest for a ledgered run must not fall back to unsealed, got {got!r}")

        _legacy_subjects, legacy, _p, _s = _seal_fixture(tmp, "legacy-run")
        got = verify_seal(legacy, ledger)
        _expect(got == {"seal": "unsealed", "manifest_sha256": None, "reason": None},
                f"AC-IB7.5: no manifest and no ledger line must verify as unsealed, got {got!r}")
        _expect(verify_seal(legacy, subjects / "ledger" / "missing.jsonl").get("seal") == "unsealed",
                "AC-IB7.5: a missing ledger file holds no line for the run")
        _expect(verify_seal(run, subjects / "ledger" / "missing.jsonl").get("reason") == "provenance_mismatch: ledger",
                "AC-IB7.1: a manifest that is on no ledger must not verify")

        _second_subjects, second, _p2, _s2 = _seal_fixture(tmp, "run-b")
        _expect(_seal_run(second, ledger) is None, "a second seal must append")
        ok, reason = verify_chain(ledger)
        _expect(ok and reason is None, f"a two-line chain must verify, got {ok!r} {reason!r}")
        lines = ledger.read_bytes().split(b"\n")
        _expect(json.loads(lines[1])["prev_sha256"] == hashlib.sha256(lines[0]).hexdigest(),
                "AC-IB7.3: prev_sha256 is the sha256 of the previous line's bytes")

        chain = ledger.read_bytes()
        ledger.write_bytes(chain.replace(b'"sealed_at":"2026-12-09T12:00:00Z"', b'"sealed_at":"2026-12-09T12:00:01Z"', 1))
        ok, reason = verify_chain(ledger)
        _expect(not ok and reason == "ledger_chain_broken", f"AC-IB7.2: an edited earlier line must break the chain, got {ok!r} {reason!r}")
        got = verify_seal(second, ledger)
        _expect(got.get("reason") == "provenance_mismatch: ledger",
                f"AC-IB7.1: a run after a broken line is not on an intact chain, got {got!r}")
        before = ledger.read_bytes()
        _third_subjects, third, _p3, _s3 = _seal_fixture(tmp, "run-c")
        sealed, _reason = seal_manifest(third, "none", sealed_at="2026-12-09T12:00:02Z")
        line, reason = ledger_append(ledger, {"run_id": "run-c", "manifest_sha256": sealed["manifest_sha256"],
                                              "sealed_at": sealed["sealed_at"]})
        _expect(line is None and reason == "ledger_chain_broken" and ledger.read_bytes() == before,
                f"AC-IB7.2: an append onto a broken chain must refuse and write nothing, got {line!r} {reason!r}")
        ledger.write_bytes(chain)

    tree = ast.parse(open(__file__, encoding="utf-8").read())
    claims = re.compile(r"(?i)\bsign(ed|ing|ature|atures|s)?\b|tamper[- ]?proof")
    found = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name.startswith(("selftest", "_selftest", "_seal", "_Wait", "_WAIT")):
            continue
        for sub in ast.walk(node):
            if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and claims.search(sub.value):
                found.append(sub.value[:60])
    _expect(not found, f"AC-IB7.6: no string in replay_runtime may claim the seal is a signature, found {found!r}")


_WAIT_SCREEN = (
    '<XCUIElementTypeApplication type="XCUIElementTypeApplication" x="0" y="0" width="393" height="852" visible="true">'
    '<XCUIElementTypeButton type="XCUIElementTypeButton" name="floatingCreateButton" label="Create"'
    ' x="320" y="745" width="56" height="56" visible="true"/>{rows}</XCUIElementTypeApplication>'
)
_WAIT_NOTICE = (
    '<XCUIElementTypeStaticText type="XCUIElementTypeStaticText" name="publishedNotice" label="Published"'
    ' x="16" y="{y}" width="80" height="36" visible="{visible}"/>'
)


class _WaitClock:
    """A fake monotonic clock; sleeping advances it, so no selftest waits for real."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class _WaitDriver:
    """Serves pages in order, then repeats the last one. Counts every read."""

    def __init__(self, pages) -> None:
        self.pages = list(pages)
        self.reads = 0

    @property
    def page_source(self) -> str:
        self.reads += 1
        if len(self.pages) > 1:
            return self.pages.pop(0)
        return self.pages[0]


_SPINNER_ROW = (
    '<XCUIElementTypeActivityIndicator type="XCUIElementTypeActivityIndicator" name="uploadSpinner"'
    ' label="In progress" x="16" y="500" width="80" height="36" visible="true"/>'
)
# Synthetic, AA60-shaped: the signed-in screen names the site; no row says "My Site".
_SITE_TITLE_ROW = (
    '<XCUIElementTypeButton type="XCUIElementTypeButton" name="site-title-button" label="LDATm Localhost Test Site"'
    ' x="16" y="120" width="300" height="30" visible="true"/>'
)


def _judge_pages(pages, arrival, finished=None, in_progress=None) -> tuple[str, list[str]]:
    """The template's order on fake pages: wait for the arrival row, then for a claimed finished row, then
    read the in-progress negation on the last page. Returns (result, gaps)."""
    clock = _WaitClock()
    driver = _WaitDriver(pages)
    evidence = {"terminal_signal_defined": finished is not None, "completion_claim": finished is not None,
                "in_progress_declared": in_progress is not None}
    waited = wait_unique(driver, arrival, 15, 2, clock=clock, sleep=clock.sleep)
    page = waited.get("page_xml")
    if waited.get("result") != "hit":
        evidence["arrival_timeout"] = True
    elif finished is not None:
        waited = wait_unique(driver, finished, 15, 2, timeout_code="finished_timeout", clock=clock, sleep=clock.sleep)
        page = waited.get("page_xml")
        if waited.get("result") != "hit":
            evidence["finished_timeout"] = True
    if finished is not None:
        evidence["success_signal_observed"] = query_count(page, finished) == 1
    if in_progress is not None:
        evidence["in_progress_negation"] = query_count(page, in_progress) == 0
    records = [{"authored_rung": "id", "resolving_rung": "id", "amber": False}]
    return outcome_of(records, evidence)[0], evidence_gaps(records, evidence)


def _selftest_must_fail() -> None:
    """AC-IB8.1, DR-IB2: the three must-fail pages never replay to pass; the same judge passes good pages."""
    before = _WAIT_SCREEN.format(rows="")
    notice = _WAIT_NOTICE.format(y=540, visible="true")
    good = _WAIT_SCREEN.format(rows=notice)
    site = _WAIT_SCREEN.format(rows=_SITE_TITLE_ROW)
    controls = {
        "a claim whose spinner leaves": _judge_pages([before, _WAIT_SCREEN.format(rows=_SPINNER_ROW), good],
                                                     "publishedNotice", "publishedNotice", "uploadSpinner"),
        "an AA60-shaped claim on its own screens": _judge_pages([before, site], "site-title-button", "site-title-button"),
    }
    for label, got in controls.items():
        _expect(got == ("pass", []), f"DR-IB2: control {label} must pass, got {got!r}")
    fixtures = {
        "F02-like: the in-progress row never leaves": _judge_pages(
            [before, _WAIT_SCREEN.format(rows=_SPINNER_ROW + notice)], "publishedNotice", "publishedNotice", "uploadSpinner"),
        "F05-like: chrome only, the content row missing": _judge_pages(
            [before], "publishedNotice", "publishedNotice"),
        "AA60 with the anchor removed from the after-tap page": _judge_pages(
            [before, _WAIT_SCREEN.format(rows="")], "site-title-button", "site-title-button"),
    }
    held = [label for label, (result, _gaps) in fixtures.items() if result != "pass"]
    _expect(len(held) == 3, f"AC-IB8.1: 3 of 3 must-fail pages must not pass, got {fixtures!r}")
    _expect("no_in_progress_negation" in fixtures["F02-like: the in-progress row never leaves"][1]
            and "arrival_timeout" in fixtures["F05-like: chrome only, the content row missing"][1]
            and "arrival_timeout" in fixtures["AA60 with the anchor removed from the after-tap page"][1],
            f"AC-IB8.1: each must-fail page must fail for its own guard, got {fixtures!r}")


def _selftest_wait() -> None:
    """AC-IB1.4, AC-IB1.6, AC-IB8.2, AC-IB0.2: a bounded wait after the gesture that never passes at its bound."""
    absent = _WAIT_SCREEN.format(rows="")
    present = _WAIT_SCREEN.format(rows=_WAIT_NOTICE.format(y=540, visible="true"))
    hidden = _WAIT_SCREEN.format(rows=_WAIT_NOTICE.format(y=540, visible="false"))
    twins = _WAIT_SCREEN.format(rows=_WAIT_NOTICE.format(y=540, visible="true") + _WAIT_NOTICE.format(y=600, visible="true"))

    _expect(query_count(present, "publishedNotice") == 1 and query_count(present, "Published") == 1,
            "query_count must name a row by accessibility id or label")
    _expect(query_count(hidden, "publishedNotice") == 0 and query_count(twins, "publishedNotice") == 2
            and query_count(present, "published") == 0,
            "query_count must skip hidden rows, count twins, and match whole identities only")

    clock = _WaitClock()
    driver = _WaitDriver([absent])
    got = wait_unique(driver, "publishedNotice", 15, 2, clock=clock, sleep=clock.sleep)
    _expect(got.get("result") == "arrival_timeout" and clock.now >= 15 and driver.reads >= 2,
            f"AC-IB1.4: a row that never shows must be arrival_timeout after the deadline, got {got!r} "
            f"now={clock.now} reads={driver.reads}")

    clock = _WaitClock()
    driver = _WaitDriver([absent])
    got = wait_unique(driver, "publishedNotice", 0, 3, timeout_code="finished_timeout", clock=clock, sleep=clock.sleep)
    _expect(got.get("result") == "finished_timeout" and driver.reads >= 3,
            f"AC-IB1.4: the wait must read min_polls times even at a zero bound, got {got!r} reads={driver.reads}")

    clock = _WaitClock()
    driver = _WaitDriver([twins])
    got = wait_unique(driver, "publishedNotice", 15, 2, clock=clock, sleep=clock.sleep)
    _expect(got.get("result") == "arrival_timeout",
            f"AC-IB1.4: a row that shows twice is not unique and must time out, got {got!r}")

    clock = _WaitClock()
    driver = _WaitDriver([absent, absent, present])
    got = wait_unique(driver, "publishedNotice", 15, 2, clock=clock, sleep=clock.sleep)
    _expect(got.get("result") == "hit" and driver.reads == 4 and got.get("page_xml") == present,
            f"a row unique on min_polls reads in a row must hit, got {got!r} reads={driver.reads}")

    clock = _WaitClock()
    driver = _WaitDriver([present, absent])
    got = wait_unique(driver, "publishedNotice", 1, 2, clock=clock, sleep=clock.sleep)
    _expect(got.get("result") == "arrival_timeout",
            f"AC-IB8.2: a row that flickers away must not pass at the bound, got {got!r}")

    complete = [{"authored_rung": "id", "resolving_rung": "id", "amber": False}]
    ev_pass = {"terminal_signal_defined": True, "success_signal_observed": True}
    for code in ("arrival_timeout", "finished_timeout"):
        evidence = dict(ev_pass, **{code: True})
        res, cause = outcome_of(complete, evidence)
        _expect(res == "fail" and code in evidence_gaps(complete, evidence),
                f"AC-IB1.4: {code} must be a gap that fails the run, got {res!r}/{cause!r} "
                f"{evidence_gaps(complete, evidence)!r}")

    undeclared = dict(ev_pass, completion_claim=True, in_progress_declared=False)
    _expect(outcome_of(complete, undeclared) == ("pass", None)
            and "no_in_progress_negation" not in evidence_gaps(complete, undeclared),
            f"AC-IB1.6: a claim with no declared in-progress query gains no code, "
            f"got {outcome_of(complete, undeclared)!r} {evidence_gaps(complete, undeclared)!r}")
    declared = dict(ev_pass, completion_claim=True, in_progress_declared=True, in_progress_negation=False)
    _expect(outcome_of(complete, declared)[0] == "fail"
            and "no_in_progress_negation" in evidence_gaps(complete, declared),
            "AC-IB1.6: a declared in-progress query without its negation keeps the code")

    import ast
    tree = ast.parse(open(__file__, encoding="utf-8").read())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    stdlib = {"__future__", "ast", "base64", "fcntl", "hashlib", "json", "os", "re", "subprocess", "sys",
              "time", "urllib", "xml", "datetime", "pathlib", "tempfile"}
    _expect(imported <= stdlib, f"AC-IB0.2: replay_runtime must import the standard library only, got {sorted(imported - stdlib)}")


# A synthetic notice over a plain screen, shaped like IB82's recorded interstitial. Not copied from a run.
_ASSIST_TRIGGER = {"type": "XCUIElementTypeOther", "label": "Update Available. Get the newest version."}
_ASSIST_PLAIN = (
    '<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="WordPress" x="0" y="0" width="393"'
    ' height="852" visible="true"><XCUIElementTypeWindow type="XCUIElementTypeWindow" x="0" y="0" width="393"'
    ' height="852" visible="true"><XCUIElementTypeButton type="XCUIElementTypeButton" name="floatingCreateButton"'
    ' label="Create" x="320" y="745" width="56" height="56" visible="true"/>{notice}</XCUIElementTypeWindow>'
    '</XCUIElementTypeApplication>'
)
_ASSIST_NOTICE = (
    '<XCUIElementTypeOther type="XCUIElementTypeOther" name="app_notice" label="{label}" x="9" y="687"'
    ' width="375" height="70" visible="{visible}"/><XCUIElementTypeButton type="XCUIElementTypeButton"'
    ' name="noticeDismiss" label="Not now" x="15" y="763" width="176" height="34" visible="true"/>'
)


def _assist_page(label: str | None = _ASSIST_TRIGGER["label"], visible: str = "true") -> str:
    notice = _ASSIST_NOTICE.format(label=label, visible=visible) if label is not None else ""
    return _ASSIST_PLAIN.format(notice=notice)


def _selftest_assist() -> None:
    """AC-IB9.1, AC-IB9.3: an assist reads once, taps only on its exact trigger, and replay refuses one no
    sealed review approved."""
    import tempfile

    step = {"step_index": 1, "kind": "assist", "assist": "dismiss", "trigger": dict(_ASSIST_TRIGGER),
            "before_step": 2, "max_firings": 1, "selector": {"kind": "id", "node_id": "noticeDismiss"}}

    def fire(page: str, tapped: bool = True) -> tuple[dict, int, list]:
        reads, taps = [], []

        def read(_driver):
            reads.append(1)
            return page

        def tap(_driver, assist):
            taps.append(assist.get("step_index"))
            return tapped

        return fire_assist(object(), step, tap=tap, read=read), len(reads), taps

    base = {"step_index": 1, "before_step": 2, "assist": "dismiss"}
    record, reads, taps = fire(_assist_page())
    _expect(record == dict(base, event="assist_fired") and reads == 1 and taps == [1],
            f"AC-IB9.3: the exact trigger on screen fires once and logs it, got {record!r} reads={reads} taps={taps}")
    for label, page in (("no notice", _assist_page(None)),
                        ("a hidden notice", _assist_page(visible="false")),
                        ("a label that is not exact", _assist_page("Update Available."))):
        record, reads, taps = fire(page)
        _expect(record == dict(base, event="assist_skipped", reason="trigger_absent") and reads == 1 and taps == [],
                f"AC-IB9.3: {label} logs assist_skipped and taps nothing, got {record!r} reads={reads} taps={taps}")
    record, _reads, taps = fire(_assist_page(), tapped=False)
    _expect(record == dict(base, event="assist_skipped", reason="target_missing") and taps == [1],
            f"AC-IB9.3: a trigger whose target can't be tapped logs target_missing, got {record!r}")

    approve = {"decisions": {"R2-1": ASSIST_DECISION}, "justification": "harmless",
               "items": [{"id": "R2-1", "trigger": "R2", "step_index": 1, "helper": True, "helper_kind": "dismiss"}]}
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        plain = [{"step_index": 2, "gesture": "tap"}]
        _expect(assist_approval_reason(run, plain) is None, "AC-IB9.1: a script with no assist needs no approval")
        _expect(assist_approval_reason(run, [step] + plain) == "assist_unapproved: step 1",
                "AC-IB9.1: replay refuses an assist in a run with no seal manifest")
        for label, review in (("review none", "none"),
                              ("a review that kept it", dict(approve, decisions={"R2-1": "keep"})),
                              ("a review of another step", dict(approve, items=[dict(approve["items"][0], step_index=3)]))):
            (run / SEAL_MANIFEST).write_bytes(canonical_json({"run_id": "r", "files": [], "review": review}))
            _expect(assist_approval_reason(run, [step] + plain) == "assist_unapproved: step 1",
                    f"AC-IB9.1: replay refuses an assist the sealed review did not approve ({label})")
        (run / SEAL_MANIFEST).write_bytes(canonical_json({"run_id": "r", "files": [], "review": approve}))
        _expect(assist_approval_reason(run, [step] + plain) is None,
                "AC-IB9.1: an assist the sealed review approved replays")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        raise SystemExit(selftest())
    print("usage: replay_runtime.py selftest", file=sys.stderr)
    raise SystemExit(2)
