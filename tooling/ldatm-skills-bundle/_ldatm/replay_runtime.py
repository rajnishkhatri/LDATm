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

Run `python3 -B replay_runtime.py selftest` for the red->green gate.
"""
from __future__ import annotations

import base64
import os
import re
import subprocess
import sys
import urllib.parse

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
    """AC-OA6.4. Only a true completion claim without a true negation.

    Absent or false claims leave the existing gap list unchanged.
    """
    if evidence.get("completion_claim") is True and evidence.get("in_progress_negation") is not True:
        return ["no_in_progress_negation"]
    return []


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

    print("selftest: PASS (replay_runtime oracle, taxonomy, review-gate, redact, argv-safe sql)")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        raise SystemExit(selftest())
    print("usage: replay_runtime.py selftest", file=sys.stderr)
    raise SystemExit(2)
