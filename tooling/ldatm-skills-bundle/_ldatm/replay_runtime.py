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
            return "pass_with_deviation", None
        return "amber", "test"
    return "pass", None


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

    # F1 — a defined terminal success signal that never fired is FAIL, not pass.
    ev_missing = {"terminal_signal_defined": True, "success_signal_observed": False,
                  "locator_miss": False, "post_created": None}
    res, cause = outcome_of([], ev_missing, STEPS)
    _expect(res == "fail", f"F1: missing terminal signal must be fail, got {res!r}/{cause!r}")

    # F1 — the healthy end state still passes.
    ev_ok = {"terminal_signal_defined": True, "success_signal_observed": True,
             "expected_count": 2, "end_state_block_present": True, "end_state_image_cells": 2}
    _expect(outcome_of([], ev_ok, STEPS)[0] == "pass", "F1: healthy end state must pass")

    # F2 — fewer image cells than asserted is FAIL (not 'N thumbnails were tappable').
    ev_short = dict(ev_ok, end_state_image_cells=1)
    _expect(outcome_of([], ev_short, STEPS)[0] == "fail", "F2: <N image cells must fail")
    ev_noblock = dict(ev_ok, end_state_block_present=False)
    _expect(outcome_of([], ev_noblock, STEPS)[0] == "fail", "F2: missing block must fail")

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
    amber_records = [{"amber": True}]
    good_review = {"reviewed": True, "justification": "flaky picker, cells correct", "token": "T-OK"}
    verify = lambda t: t == "T-OK"
    _expect(outcome_of([], ev_ok, STEPS)[0] == "pass", "sanity: clean pass")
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

    print("selftest: PASS (replay_runtime oracle, taxonomy, review-gate, redact, argv-safe sql)")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        raise SystemExit(selftest())
    print("usage: replay_runtime.py selftest", file=sys.stderr)
    raise SystemExit(2)
