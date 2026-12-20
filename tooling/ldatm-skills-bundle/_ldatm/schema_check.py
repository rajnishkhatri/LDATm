#!/usr/bin/env python3
"""schema_check — stdlib validator for LDATm stage artifacts (P01).

Usage:
  python3 -B tooling/ldatm-skills-bundle/_ldatm/schema_check.py check <kind> <json-path>
  python3 -B tooling/ldatm-skills-bundle/_ldatm/schema_check.py selftest

Kinds: intake | navigation-trace | verdict | author-meta
Stdlib only; zero third-party packages.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

from datetime import datetime

SCHEMAS_DIR = Path(__file__).resolve().parent / "schemas"


def _matches_type(val: object, t: str) -> bool:
    if t == "null":
        return val is None
    if t == "boolean":
        return isinstance(val, bool)
    if t == "integer":
        return isinstance(val, int) and not isinstance(val, bool)
    if t == "number":
        return isinstance(val, (int, float)) and not isinstance(val, bool)
    if t == "string":
        return isinstance(val, str)
    if t == "array":
        return isinstance(val, list)
    if t == "object":
        return isinstance(val, dict)
    return True


def _check_schema(schema: dict, val: object, path: str, errs: list[str]) -> None:
    if "const" in schema and val != schema["const"]:
        errs.append(f"{path}: expected const {schema['const']!r}, got {val!r}")
        return
    if "enum" in schema and val not in schema["enum"]:
        errs.append(f"{path}: {val!r} not in {schema['enum']!r}")
        return
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_matches_type(val, t) for t in types):
            errs.append(f"{path}: expected type {types}, got {type(val).__name__}")
            return
    if isinstance(val, str):
        if "minLength" in schema and len(val) < schema["minLength"]:
            errs.append(f"{path}: string length < {schema['minLength']}")
        if schema.get("format") == "date-time":
            try:
                datetime.fromisoformat(val.replace("Z", "+00:00"))
            except ValueError:
                errs.append(f"{path}: invalid ISO-8601 date-time {val!r}")
    elif isinstance(val, (int, float)) and not isinstance(val, bool):
        if "minimum" in schema and val < schema["minimum"]:
            errs.append(f"{path}: {val} < minimum {schema['minimum']}")
        if "maximum" in schema and val > schema["maximum"]:
            errs.append(f"{path}: {val} > maximum {schema['maximum']}")
    elif isinstance(val, list):
        if "minItems" in schema and len(val) < schema["minItems"]:
            errs.append(f"{path}: array length {len(val)} < minItems {schema['minItems']}")
        if "maxItems" in schema and len(val) > schema["maxItems"]:
            errs.append(f"{path}: array length {len(val)} > maxItems {schema['maxItems']}")
        if "items" in schema:
            for idx, item in enumerate(val):
                _check_schema(schema["items"], item, f"{path}[{idx}]", errs)
    elif isinstance(val, dict):
        for req in schema.get("required", []):
            if req not in val:
                errs.append(f"{path}: missing required key {req!r}")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False and props:
            for k in val:
                if k not in props:
                    errs.append(f"{path}: unexpected property {k!r}")
        for k, sub in props.items():
            if k in val:
                _check_schema(sub, val[k], f"{path}.{k}", errs)


# AC-H4.2: content-based secret heuristics (not structural-only).
_SECRET_ASSIGN = re.compile(r"(?i)\b(pass(word|wd)?|secret|token|api[_-]?key)\b\s*[:=]\s*\S+")
_ENV_ASSIGN = re.compile(r"\b[A-Z][A-Z0-9_]{2,}=\S")
_ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _looks_secret(value: object) -> bool:
    if not isinstance(value, str):
        return False
    return bool(_SECRET_ASSIGN.search(value) or _ENV_ASSIGN.search(value))


def validate_payload(kind: str, data: object) -> list[str]:
    schema_path = SCHEMAS_DIR / f"{kind}.schema.json"
    if not schema_path.is_file():
        return [f"unknown schema kind: {kind!r}"]
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errs: list[str] = []
    _check_schema(schema, data, "$", errs)
    if errs or not isinstance(data, dict):
        return errs

    # Domain invariants beyond structural JSON Schema:
    if kind == "verdict":
        pwd = data.get("pass_with_deviation_count", 0)
        total = data["pass_count"] + pwd + data["amber_count"] + data["fail_count"]
        if total != data["runs_executed"]:
            errs.append(
                f"$.runs_executed ({data['runs_executed']}) != pass+pass_with_deviation+amber+fail ({total})"
            )
        # AC-H3.3: a PASS_WITH_DEVIATION verdict MUST carry a reviewer approval.
        if data["verdict"] == "PASS_WITH_DEVIATION" and "review" not in data:
            errs.append("AC-H3.3: PASS_WITH_DEVIATION requires a review object (token-bound reviewer approval)")
        if data["run_profile"] == "single" and data["verdict"] == "PASS":
            if (
                data["runs_executed"] != 1
                or data["pass_count"] != 1
                or data["amber_count"] != 0
                or data["fail_count"] != 0
            ):
                errs.append("AC-4.3: single profile PASS requires exactly 1/1 green")
        if data["run_profile"] == "rehearsal" and data["verdict"] == "PASS":
            if not data["three_consecutive_green"]:
                errs.append("AC-4.1/4.3: rehearsal profile PASS requires three_consecutive_green=true")
        if data["pass_count"] == 0 and data["verdict"] == "PASS":
            errs.append("AC-4.1: verdict cannot be PASS when pass_count == 0")
        # AC-IB7.1: a run whose seal does not verify is never a pass.
        if data["provenance"]["seal"] == "mismatch" and data["verdict"] in ("PASS", "PASS_WITH_DEVIATION"):
            errs.append("AC-IB7.1: a provenance mismatch cannot be PASS or PASS_WITH_DEVIATION")

    if kind == "intake":
        creds = data.get("credentials", {}) if isinstance(data.get("credentials"), dict) else {}
        # keys_present items are bare env-var NAMES — never a KEY=value carrying a secret.
        for item in creds.get("keys_present", []) or []:
            if not isinstance(item, str) or "=" in item or not _ENV_NAME.match(item):
                errs.append(f"AC-H4.2 $.credentials.keys_present: {item!r} is not a bare env-var name (no '=' / values)")
        # String fields that must never carry secret-like content.
        prov = data.get("provision", {}) if isinstance(data.get("provision"), dict) else {}
        tsrc = data.get("test_source", {}) if isinstance(data.get("test_source"), dict) else {}
        for path, val in (
            ("$.provision.notes", prov.get("notes")),
            ("$.test_source.path", tsrc.get("path")),
            ("$.test_source.title", tsrc.get("title")),
            ("$.credentials.env_path", creds.get("env_path")),
        ):
            if _looks_secret(val):
                errs.append(f"AC-H4.2 {path}: contains secret-like content (use keys_present names only)")
    return errs


def sample_intake() -> dict:
    return {
        "schema_version": "1.0",
        "run_id": "run-20261117-001",
        "started_at": "2026-11-17T18:00:00Z",
        "finished_at": "2026-11-17T18:00:12Z",
        "duration_s": 12.0,
        "test_source": {"kind": "prose", "path": "/tmp/gallery-block.md", "title": "Add a Gallery Block"},
        "target": {
            "platform": "ios",
            "app_path": "/tmp/WordPress.app",
            "device_name": "iPhone 16",
            "udid": "55642314-E93F-45CA-AD8C-0690A988F927",
            "platform_version": "18.0",
            "appium_url": "http://127.0.0.1:4723",
            "reset_script": "/tmp/reset-state.sh",
            "build": {
                "identity_status": "ok",
                "bundle_id": "org.example.sample",
                "version": "1.0",
                "build_number": "1",
                "tree_sha256": "a" * 64,
                "hash_method": "sorted-tree-v1",
            },
        },
        "credentials": {
            "env_path": "/tmp/.env",
            "keys_present": ["WP_ADMIN_USER", "WP_ADMIN_PASS"],
        },
        "run_profile": "single",
        "want_resolve_walkthrough": False,
        "policies": {
            "on_subject_unreachable": "stop",
            "on_unlocated_step": "resolve_studio",
            "on_weaker_rung": "amber_continue",
            "stop_loss_minutes": 60,
            "stop_loss_usd": 25,
        },
        "approval": {
            "approved_by": "hitl",
            "approved_at": "2026-11-17T18:00:05Z",
            "channel": "http_post",
        },
        "provision": {
            "status": "ready",
            "pins_verified": True,
            "pin_deviations": [],
            "session_boot_s": 6.8,
            "session_id": "sess-1",
            "notes": "",
            "reset_script_sha256": "b" * 64,
            "skill_tree": {"head": "abc1234", "dirty": False},
        },
    }


def sample_trace() -> dict:
    return {
        "schema_version": "1.0",
        "run_id": "run-20261117-001",
        "started_at": "2026-11-17T18:01:00Z",
        "finished_at": "2026-11-17T18:01:25Z",
        "duration_s": 25.0,
        "steps": [
            {
                "index": 1,
                "action": "tap",
                "tap_xy": [349.0, 774.0],
                "text_input_redacted": None,
                "intent_note": "open create sheet",
                "resolved_rung": "id",
                "locator": {"id": "floatingCreateButton"},
                "crop_path": None,
                "page_source_path": "/tmp/step-01.xml",
                "screenshot_path": "/tmp/step-01.png",
            }
        ],
    }


def sample_verdict() -> dict:
    return {
        "schema_version": "1.0",
        "run_id": "run-20261117-001",
        "test_id": "ui-tests/gallery-block.md",
        "run_profile": "single",
        "started_at": "2026-11-17T18:05:00Z",
        "finished_at": "2026-11-17T18:05:01Z",
        "duration_s": 1.0,
        "verdict": "PASS",
        "runs_executed": 1,
        "pass_count": 1,
        "amber_count": 0,
        "fail_count": 0,
        "pass_rate_pct": 100.0,
        "amber_rate_pct": 0.0,
        "fail_rate_pct": 0.0,
        "three_consecutive_green": False,
        "cause_breakdown": {"runner": 0, "test": 0, "data": 0, "environment": 0,
                            "infra": 0, "app": 0, "session_crash": 0},
        "evidence_gaps": [],
        "wait_timeouts": {"arrival_timeout": 0, "finished_timeout": 0},
        "assists_fired": 0,
        "assists_never_fired": [],
        "rung_breakdown": {"id": 8, "text": 2, "structural": 1, "offset+under-tap": 0, "vision_crop": 0},
        "stage_durations_s": {
            "intake": 12.0,
            "resolve": None,
            "author": 45.2,
            "replay_total": 82.4,
            "replay_avg_per_run": 82.4,
            "report": 1.0,
            "pipeline_total": 140.6,
        },
        "latency_medians_s": {"session_start_s": 6.9, "screenshot_s": 0.085},
        "provenance": {
            "agent": "cursor",
            "model": "gemini-4-carbon",
            "skill_commit": "abc1234",
            "script_name": "flow.py",
            "script_sha256": "c" * 64,
            "runtime_sha256": "d" * 64,
            "runtime_matches_author": True,
            "skill_head": "abc1234",
            "skill_tree_dirty": False,
            "script_portable": True,
            "seal": "sealed",
            "manifest_sha256": "e" * 64,
            "build": {
                "bundle_id": "org.example.sample",
                "version": "1.0",
                "build_number": "1",
                "tree_sha256": "a" * 64,
            },
        },
        "authoring_window": {
            "status": "ok",
            "start": "2026-11-17T18:00:00Z",
            "end": "2026-11-17T18:09:50Z",
            "end_source": "author_meta_mtime",
            "seconds": 590,
            "reason": None,
            "resolve_s": None,
            "script_modified_after_end": None,
        },
    }


# The keywords _check_schema reads, and the annotations it ignores. A schema that uses any other keyword would be
# read as if that keyword weren't there (ADR 0029, FF-29.6).
SUPPORTED_KEYWORDS = frozenset({
    "const", "enum", "type", "minLength", "format", "minimum", "maximum", "minItems", "maxItems", "items",
    "required", "properties", "additionalProperties",
})
ANNOTATIONS = frozenset({"$schema", "$id", "title", "description"})


def unsupported_keywords(schema: object, path: str = "$") -> list[str]:
    """Each keyword in ``schema`` that the house validator would ignore, as ``<path>.<keyword>``."""
    found: list[str] = []
    if not isinstance(schema, dict):
        return found
    for key, value in schema.items():
        if key not in SUPPORTED_KEYWORDS and key not in ANNOTATIONS:
            found.append(f"{path}.{key}")
        if key == "properties" and isinstance(value, dict):
            for name, sub in value.items():
                found += unsupported_keywords(sub, f"{path}.properties.{name}")
        elif key == "items":
            found += unsupported_keywords(value, f"{path}.items")
    return found


def sample_author_meta(status: str) -> dict:
    """A good author-meta.json for each of the four statuses. Every value is made up."""
    meta = {"status": status, "agent": "ldatm-app", "model": "model-x", "script_path": None, "failure_reason": None}
    if status == "authored":
        meta.update(script_path="flow.py", steps_authored=3, duration_s=12.5, rung_counts={"id": 3},
                    seal={"manifest_sha256": "c" * 64, "sealed_at": "2026-12-19T12:00:00Z"})
    if status == "awaiting_review":
        meta.update(review_items=[{"id": "R1"}], review_url=None)
    if status == "attempted_and_failed":
        meta.update(failure_reason="no_progress: device_lost", failure_code="device_lost")
    return meta


def run_selftest() -> int:
    failures: list[str] = []

    def expect(cond: bool, msg: str) -> None:
        if not cond:
            failures.append(msg)

    for name in ("intake", "navigation-trace", "verdict"):
        sp = SCHEMAS_DIR / f"{name}.schema.json"
        expect(sp.is_file(), f"missing schema file {sp.name}")

    expect(validate_payload("intake", sample_intake()) == [], "valid intake rejected")
    expect(validate_payload("navigation-trace", sample_trace()) == [], "valid trace rejected")
    expect(validate_payload("verdict", sample_verdict()) == [], "valid verdict rejected")

    # ADR 0029 FF-29.6: the author-meta kind takes each of the four statuses, and refuses an unknown status and a
    # wrong type. Its schema uses only the keywords this validator reads.
    expect((SCHEMAS_DIR / "author-meta.schema.json").is_file(), "ADR 0029 FF-29.6: missing schema file author-meta.schema.json")
    for status in ("draft", "awaiting_review", "authored", "attempted_and_failed"):
        got = validate_payload("author-meta", sample_author_meta(status))
        expect(got == [], f"ADR 0029 FF-29.6: a good {status} author-meta was refused: {got}")
    unknown_status = sample_author_meta("authored")
    unknown_status["status"] = "finished"
    expect(bool(validate_payload("author-meta", unknown_status)), "ADR 0029 FF-29.6: an unknown status was accepted")
    wrong_type = sample_author_meta("authored")
    wrong_type["steps_authored"] = "3"
    expect(bool(validate_payload("author-meta", wrong_type)), "ADR 0029 FF-29.6: a string steps_authored was accepted")
    for key, value in (("memory_write_failed", "unwritable: store"), ("memory_skipped", "secret")):
        with_memory = {**sample_author_meta("authored"), key: value}
        got = validate_payload("author-meta", with_memory)
        expect(got == [], f"ADR 0029 FF-29.6: an authored author-meta with {key} was refused: {got}")
    unknown_key = sample_author_meta("draft")
    unknown_key["secret_note"] = "x"
    expect(bool(validate_payload("author-meta", unknown_key)), "ADR 0029 FF-29.6: an unknown key was accepted")
    meta_schema = (SCHEMAS_DIR / "author-meta.schema.json")
    if meta_schema.is_file():
        odd = unsupported_keywords(json.loads(meta_schema.read_text(encoding="utf-8")))
        expect(odd == [], f"ADR 0029 FF-29.6: author-meta.schema.json uses keywords this validator ignores: {odd}")
    expect(unsupported_keywords({"type": "object", "properties": {"a": {"pattern": "^x$"}}}) == ["$.properties.a.pattern"],
           "ADR 0029 FF-29.6: the keyword check misses an unsupported keyword")

    # AC-IB7.1, AC-IB7.4, AC-IB7.5: the three seal values, and a mismatch is never a pass.
    for seal in ("sealed", "mismatch", "unsealed"):
        sealed = copy.deepcopy(sample_verdict())
        sealed["provenance"]["seal"] = seal
        if seal == "mismatch":
            sealed.update(verdict="FAIL", pass_count=0, fail_count=1, pass_rate_pct=0.0, fail_rate_pct=100.0)
        expect(validate_payload("verdict", sealed) == [], f"AC-IB7: seal {seal} rejected: {validate_payload('verdict', sealed)}")
    odd_seal = copy.deepcopy(sample_verdict())
    odd_seal["provenance"]["seal"] = "signed"
    expect(bool(validate_payload("verdict", odd_seal)), "AC-IB7: a fourth seal value was accepted")
    no_seal = copy.deepcopy(sample_verdict())
    no_seal["provenance"].pop("seal", None)
    expect(bool(validate_payload("verdict", no_seal)), "AC-IB7.4: a verdict with no provenance.seal was accepted")
    for claim in ("PASS", "PASS_WITH_DEVIATION"):
        mismatch_pass = copy.deepcopy(sample_verdict())
        mismatch_pass["provenance"]["seal"] = "mismatch"
        mismatch_pass["verdict"] = claim
        mismatch_pass["review"] = {"reviewed": True, "reviewer": "r", "justification": "j", "token": "t"}
        expect(bool(validate_payload("verdict", mismatch_pass)), f"AC-IB7.1: a mismatch verdict {claim} was accepted")
    no_waits = copy.deepcopy(sample_verdict())
    no_waits.pop("wait_timeouts", None)
    expect(bool(validate_payload("verdict", no_waits)), "AC-IB1.4: a verdict with no wait_timeouts was accepted")
    # AC-IB9.4 (CQ-IB1): the verdict counts firings and names each approved assist that never fired.
    fired = copy.deepcopy(sample_verdict())
    fired.update(assists_fired=2, assists_never_fired=[{"step_index": 3, "before_step": 4, "replays": 20}])
    expect(validate_payload("verdict", fired) == [], f"AC-IB9.4: an assist count was rejected: {validate_payload('verdict', fired)}")
    for key in ("assists_fired", "assists_never_fired"):
        missing = copy.deepcopy(sample_verdict())
        missing.pop(key, None)
        expect(bool(validate_payload("verdict", missing)), f"AC-IB9.4: a verdict with no {key} was accepted")
    negative = copy.deepcopy(sample_verdict())
    negative["assists_fired"] = -1
    expect(bool(validate_payload("verdict", negative)), "AC-IB9.4: a negative assists_fired was accepted")

    bad_approver = copy.deepcopy(sample_intake())
    bad_approver["approval"]["approved_by"] = "agent"
    expect(bool(validate_payload("intake", bad_approver)), "agent self-approval was not rejected (AC-0.3)")

    secret_leak = copy.deepcopy(sample_intake())
    secret_leak["credentials"]["values"] = {"WP_ADMIN_PASS": "hunter2"}
    expect(bool(validate_payload("intake", secret_leak)), "raw secret dict in credentials was not rejected (AC-1.5)")

    # AC-H4.2: content-based secret checks (not structural-only).
    key_value_leak = copy.deepcopy(sample_intake())
    key_value_leak["credentials"]["keys_present"] = ["WP_ADMIN_USER", "WP_ADMIN_PASS=hunter2"]
    expect(bool(validate_payload("intake", key_value_leak)), "AC-H4.2: KEY=value in keys_present was accepted")

    notes_leak = copy.deepcopy(sample_intake())
    notes_leak["provision"]["notes"] = "WP_DB_PASSWORD=s3cr3t-value in the notes field"
    expect(bool(validate_payload("intake", notes_leak)), "AC-H4.2: secret-like content in provision.notes was accepted")

    notes_leak2 = copy.deepcopy(sample_intake())
    notes_leak2["provision"]["notes"] = "password: hunter2"
    expect(bool(validate_payload("intake", notes_leak2)), "AC-H4.2: 'password: <value>' in notes was accepted")

    expect(validate_payload("intake", sample_intake()) == [], "AC-H4.2: a clean intake was wrongly rejected")

    missing_ts = copy.deepcopy(sample_trace())
    del missing_ts["started_at"]
    expect(bool(validate_payload("navigation-trace", missing_ts)), "missing started_at was not rejected (AC-5.2)")

    amber_pass = copy.deepcopy(sample_verdict())
    amber_pass["amber_count"] = 1
    amber_pass["pass_count"] = 0
    amber_pass["verdict"] = "PASS"
    expect(bool(validate_payload("verdict", amber_pass)), "amber run marked PASS was not rejected (AC-4.1)")

    two_green = copy.deepcopy(sample_verdict())
    two_green["runs_executed"] = 2
    two_green["pass_count"] = 2
    two_green["verdict"] = "PASS"
    expect(bool(validate_payload("verdict", two_green)), "AC-4.3: single PASS with two green runs was accepted")

    # AC-H3.3 / H06: a PASS_WITH_DEVIATION verdict validates with a review object...
    pwd = copy.deepcopy(sample_verdict())
    pwd["verdict"] = "PASS_WITH_DEVIATION"
    pwd["pass_count"] = 0
    pwd["pass_with_deviation_count"] = 1
    pwd["review"] = {"reviewed": True, "reviewer": "rajnish",
                     "justification": "picker fell to offset; cells verified", "token": "T-1"}
    expect(validate_payload("verdict", pwd) == [], f"valid PASS_WITH_DEVIATION rejected: {validate_payload('verdict', pwd)}")

    # ...and is rejected without one.
    pwd_noreview = copy.deepcopy(pwd)
    del pwd_noreview["review"]
    expect(bool(validate_payload("verdict", pwd_noreview)), "AC-H3.3: PASS_WITH_DEVIATION without review was accepted")

    # AC-H2.0: a verdict whose cause_breakdown lacks the new infra/session_crash keys is rejected.
    old_causes = copy.deepcopy(sample_verdict())
    old_causes["cause_breakdown"] = {"runner": 0, "test": 0, "data": 0, "environment": 0, "app": 0}
    expect(bool(validate_payload("verdict", old_causes)), "AC-H2.0: five-key cause_breakdown was accepted")

    if failures:
        for f in failures:
            print(f"[FAIL] {f}")
        print(f"selftest: FAIL ({len(failures)} failures)")
        return 2
    print("selftest: PASS (all schema & invariant checks green)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("kind", choices=["intake", "navigation-trace", "verdict", "author-meta"])
    c.add_argument("path")
    sub.add_parser("selftest")
    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return run_selftest()
    data = json.loads(Path(args.path).read_text(encoding="utf-8"))
    errs = validate_payload(args.kind, data)
    if errs:
        for e in errs:
            sys.stderr.write(f"INVALID {args.kind}: {e}\n")
        return 2
    print(f"OK {args.kind}: {args.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
