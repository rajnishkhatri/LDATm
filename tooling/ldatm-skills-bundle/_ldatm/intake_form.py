#!/usr/bin/env python3
"""intake_form — stdlib localhost Glance HITL form + preflight/wait/provision CLI (P02).

Subcommands:
  preflight   Scan LDATm-subjects/ and prepare preflight.json + .active-run pointer
  serve       Run foreground HTTP server on 127.0.0.1 (used by start & .claude/launch.json)
  start       Spawn background HTTP server on 127.0.0.1 and print JSON {url, pid, run_dir}
  wait        Block until intake.json is HITL-approved on disk (0 LLM polling calls)
  apply-json  Fallback: apply pasted JSON from [Copy JSON for Chat] (AC-1.2)
  provision   Enforce pre-registration order (AC-1.1), check pins, verify/boot session
  selftest    Red/green fixture verification for AC-0.3 and AC-1.1..AC-1.6

Stdlib only; zero bytecode; zero secret values printed to stdout.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import fnmatch
import hashlib
import html
import http.server
import inspect
import json
import os
import plistlib
import secrets
import socket
import stat
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import xml.parsers.expat
from datetime import datetime, timezone
from pathlib import Path

from schema_check import _looks_secret, validate_payload

DEFAULT_SUBJECTS = Path.home() / "Documents" / "LDATm-subjects"
PIN_EXPECTATIONS = {
    "appium": "3.9.0",
    "xcuitest": "12.12.4",
    "Appium-Python-Client": "6.1.6",
}
GLANCE_TOKEN_NAME = "glance-csrf.token"
# AC-IB6.1 R5: the sha256 of the intake the person approved, written when the Glance approves it.
INTAKE_APPROVED_NAME = "intake-approved.sha256"
# Keys provision writes after the approval. Every other key is what the person approved.
PROVISION_OWNED_KEYS = ("provision", "finished_at", "duration_s")
PROVISION_OWNED_TARGET_KEYS = ("build", "login_profile")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_diff_s(start_iso: str, end_iso: str) -> float:
    s = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    e = datetime.fromisoformat(end_iso.replace("Z", "+00:00"))
    return round(max(0.0, (e - s).total_seconds()), 3)


def parse_env_file(env_path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not env_path.is_file():
        return out
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def write_env_mode600(env_path: Path, updates: dict[str, str]) -> list[str]:
    """Merge non-empty updates into env_path and chmod 0600 (AC-1.5).

    The file is created at mode 0600 before it is visible at env_path, so a
    rejected caller never observes a world-readable intermediate.
    """
    existing = parse_env_file(env_path)
    for k, v in updates.items():
        key = k.strip()
        if not key:
            continue
        if v != "":
            existing[key] = v
        elif key not in existing:
            existing[key] = ""
    env_path.parent.mkdir(parents=True, exist_ok=True)
    payload = ("\n".join(f"{k}={v}" for k, v in existing.items()) + ("\n" if existing else "")).encode("utf-8")
    tmp = env_path.with_name(env_path.name + ".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, stat.S_IRUSR | stat.S_IWUSR)
    try:
        os.write(fd, payload)
    finally:
        os.close(fd)
    os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
    os.replace(tmp, env_path)
    os.chmod(env_path, stat.S_IRUSR | stat.S_IWUSR)
    return list(existing.keys())


def _tokens_match(supplied: str, expected: str) -> bool:
    if not supplied or not expected or len(supplied) != len(expected):
        return False
    return secrets.compare_digest(supplied, expected)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def served_token_sha(run_dir: Path) -> str | None:
    """sha256 of the one-time token this run's served Glance form issued, or None
    if no form was ever served for this run (GLANCE_TOKEN_NAME absent)."""
    token_path = run_dir / GLANCE_TOKEN_NAME
    if not token_path.is_file():
        return None
    return _sha256_text(token_path.read_text(encoding="utf-8").strip())


def verify_gate_token(run_dir: Path, token: str | None) -> bool:
    """AC-H4.1 / AC-H3.3 — a token is valid iff it matches the one-time token this
    run's served Glance form issued. The same binding gates apply-json/--resume
    approvals and a post-run reviewer approval (pass_with_deviation). A bar-raise,
    not a cryptographic guarantee against a same-host agent (refuted D1)."""
    expected = served_token_sha(run_dir)
    if expected is None or not token:
        return False
    return secrets.compare_digest(_sha256_text(token), expected)


def approved_intake_sha256(manifest: dict) -> str:
    """AC-IB6.1 R5: sha256 of the approved fields of an intake, so provision's own writes never read as an
    edit and any other change after the Glance does."""
    approved = {key: value for key, value in manifest.items() if key not in PROVISION_OWNED_KEYS}
    if isinstance(approved.get("target"), dict):
        approved["target"] = {key: value for key, value in approved["target"].items()
                              if key not in PROVISION_OWNED_TARGET_KEYS}
    return hashlib.sha256(json.dumps(approved, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _record_approval(run_dir: Path, manifest: dict) -> None:
    (run_dir / INTAKE_APPROVED_NAME).write_text(approved_intake_sha256(manifest) + "\n", encoding="utf-8")


def _write_secret_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, stat.S_IRUSR | stat.S_IWUSR)
    try:
        os.write(fd, text.encode("utf-8"))
    finally:
        os.close(fd)
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)


def subjects_root_from_preflight(preflight: dict) -> Path:
    raw = preflight.get("subjects_root")
    if isinstance(raw, str) and raw.strip():
        return Path(raw).expanduser().resolve()
    run_dir = Path(preflight["run_dir"]).expanduser().resolve()
    if run_dir.parent.name == "runs":
        return run_dir.parent.parent
    raise ValueError("subjects_root is not recorded on this preflight; run preflight again")


def confine_to_subjects(path: Path, subjects_root: Path) -> Path:
    resolved = path.expanduser().resolve()
    try:
        resolved.relative_to(subjects_root)
    except ValueError as exc:
        raise ValueError(f"env_path must stay inside the subjects workspace ({subjects_root})") from exc
    return resolved


def discover_subjects(subjects_root: Path) -> dict:
    tests: list[str] = []
    corpora_dir = subjects_root / "corpora"
    if corpora_dir.is_dir():
        for p in sorted(corpora_dir.rglob("*.md")):
            if p.name.lower() in {"app-instructions.md", "readme.md", "license.md"}:
                continue
            tests.append(str(p))

    ios_apps: list[str] = []
    ios_bin = subjects_root / "binaries" / "ios"
    if ios_bin.is_dir():
        ios_apps.extend(str(p) for p in sorted(ios_bin.glob("*.app")))

    android_apks: list[str] = []
    and_bin = subjects_root / "binaries" / "android"
    if and_bin.is_dir():
        android_apks.extend(str(p) for p in sorted(and_bin.glob("*.apk")))

    env_files: list[str] = []
    wp_env = subjects_root / "wordpress-localhost" / ".env"
    if wp_env.is_file():
        env_files.append(str(wp_env))
    sec_dir = subjects_root / "secrets"
    if sec_dir.is_dir():
        env_files.extend(str(p) for p in sorted(sec_dir.glob("*.env")))

    simulators: list[dict] = []
    try:
        proc = subprocess.run(
            ["xcrun", "simctl", "list", "devices", "available", "-j"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
            raw = json.loads(proc.stdout).get("devices", {})
            for runtime, devs in raw.items():
                if "iOS" not in runtime:
                    continue
                ver = runtime.split("iOS-")[-1].replace("-", ".")
                for d in devs:
                    simulators.append(
                        {
                            "name": d.get("name", ""),
                            "udid": d.get("udid", ""),
                            "platform_version": ver,
                            "state": d.get("state", ""),
                        }
                    )
    except Exception:
        pass
    simulators.sort(
        key=lambda d: (
            0 if d.get("state") == "Booted" else 1,
            0 if "iPhone 16" == d.get("name") else 1,
            d.get("name", ""),
        )
    )

    reset_script = subjects_root / "wordpress-localhost" / "scripts" / "reset-state.sh"
    return {
        "subjects_root": str(subjects_root),
        "tests": tests,
        "ios_apps": ios_apps,
        "android_apks": android_apks,
        "env_files": env_files,
        "simulators": simulators,
        "reset_script": str(reset_script) if reset_script.is_file() else None,
    }


def extract_markdown_title(md_path: str) -> str:
    p = Path(md_path)
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    return p.stem


def cmd_preflight(args: argparse.Namespace) -> int:
    subjects_root = Path(args.subjects_root).expanduser().resolve()
    run_id = args.run_id or f"run-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    runs_dir = Path(args.runs_dir).expanduser().resolve() if args.runs_dir else (subjects_root / "runs")
    run_dir = Path(args.run_dir).expanduser().resolve() if args.run_dir else (runs_dir / run_id)
    run_dir.mkdir(parents=True, exist_ok=True)
    # A new preflight is a new Glance cycle. An older intake.json must not
    # satisfy wait.
    stale_intake = run_dir / "intake.json"
    if stale_intake.is_file():
        stale_intake.unlink()
    stale_token = run_dir / GLANCE_TOKEN_NAME
    if stale_token.is_file():
        stale_token.unlink()

    started_at = utc_now()
    disc = discover_subjects(subjects_root)

    default_test = args.test or (disc["tests"][0] if disc["tests"] else "")
    for t in disc["tests"]:
        if not args.test and t.endswith("ui-tests/gallery-block.md"):
            default_test = t
            break

    platform = args.platform or "ios"
    default_app = args.app or (
        (disc["ios_apps"][0] if disc["ios_apps"] else "")
        if platform == "ios"
        else (disc["android_apks"][0] if disc["android_apks"] else "")
    )
    default_env = args.env or (disc["env_files"][0] if disc["env_files"] else str(run_dir / ".env"))
    env_keys = list(parse_env_file(Path(default_env)).keys())

    sim = disc["simulators"][0] if disc["simulators"] else {
        "name": "iPhone 16",
        "udid": "",
        "platform_version": "18.0",
        "state": "Unknown",
    }

    preflight = {
        "run_id": run_id,
        "run_dir": str(run_dir),
        "subjects_root": str(subjects_root),
        "started_at": started_at,
        "discovered": disc,
        "defaults": {
            "test_path": default_test,
            "platform": platform,
            "app_path": default_app,
            "device_name": sim["name"],
            "udid": sim["udid"],
            "platform_version": sim["platform_version"],
            "appium_url": args.appium_url,
            "reset_script": disc["reset_script"],
            "env_path": default_env,
            "env_keys": env_keys,
            "run_profile": args.profile,
            "want_resolve_walkthrough": False,
            "on_subject_unreachable": "stop",
            "on_unlocated_step": "resolve_studio",
            "on_weaker_rung": "amber_continue",
            "stop_loss_minutes": 60,
            "stop_loss_usd": 25,
        },
    }
    (run_dir / "preflight.json").write_text(json.dumps(preflight, indent=2) + "\n", encoding="utf-8")
    runs_dir.mkdir(parents=True, exist_ok=True)
    (runs_dir / ".active-run").write_text(str(run_dir) + "\n", encoding="utf-8")
    print(json.dumps({"status": "preflight_ready", "run_id": run_id, "run_dir": str(run_dir)}))
    return 0


def render_glance_html(preflight: dict, csrf_token: str) -> str:
    d = preflight["defaults"]
    disc = preflight["discovered"]

    def options_html(items: list[str], selected: str) -> str:
        vals = list(dict.fromkeys(([selected] if selected else []) + items))
        return "\n".join(
            f'<option value="{html.escape(v)}"{" selected" if v == selected else ""}>{html.escape(Path(v).name)} — {html.escape(v)}</option>'
            for v in vals
            if v
        )

    sim_opts = []
    for s in disc.get("simulators", []):
        val = f"{s['name']}|{s['udid']}|{s['platform_version']}"
        sel = " selected" if s["udid"] == d["udid"] else ""
        label = f"{s['name']} (iOS {s['platform_version']}, {s['state']}) [{s['udid'][:8]}]"
        sim_opts.append(f'<option value="{html.escape(val)}"{sel}>{html.escape(label)}</option>')
    if not sim_opts:
        fallback_val = f"{d['device_name']}|{d['udid']}|{d['platform_version']}"
        sim_opts.append(
            f'<option value="{html.escape(fallback_val)}" selected>{html.escape(d["device_name"])} ({html.escape(d["platform_version"])})</option>'
        )

    env_rows = []
    for idx, k in enumerate(d.get("env_keys", [])):
        ek = html.escape(k)
        env_rows.append(
            f"""<div class="env-row">
              <input type="text" name="env_key_{idx}" value="{ek}" readonly class="env-key" aria-label="Env key {ek}">
              <input type="password" name="env_val_{idx}" value="" placeholder="•••••••• (set on disk — type to override)" class="env-val" id="ev_{idx}" aria-label="Value for {ek}">
              <button type="button" class="btn-ghost" onclick="toggleVis('ev_{idx}', this)">Show</button>
            </div>"""
        )

    all_apps = disc.get("ios_apps", []) + disc.get("android_apks", [])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LDATm Intake — Glance Approval ({html.escape(preflight['run_id'])})</title>
<style>
  :root {{
    color-scheme: light dark;
    --bg: #f8fafc; --fg: #0f172a; --muted: #475569; --card: #ffffff;
    --border: #cbd5e1; --accent: #2563eb; --accent-fg: #ffffff; --ok: #15803d;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      --bg: #0f172a; --fg: #f1f5f9; --muted: #94a3b8; --card: #1e293b;
      --border: #334155; --accent: #3b82f6; --accent-fg: #ffffff; --ok: #22c55e;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 20px; font: 14px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: var(--bg); color: var(--fg); }}
  .wrap {{ max-width: 760px; margin: 0 auto; }}
  .banner {{ padding: 14px 16px; border: 1px solid var(--border); background: var(--card); border-radius: 8px; margin-bottom: 16px; }}
  h1 {{ font-size: 18px; margin: 0 0 4px; font-weight: 600; }}
  .sub {{ color: var(--muted); margin: 0; font-size: 13px; }}
  section {{ padding: 14px 16px; border: 1px solid var(--border); background: var(--card); border-radius: 8px; margin-bottom: 12px; }}
  h2 {{ font-size: 14px; margin: 0 0 10px; font-weight: 600; }}
  label.field {{ display: block; margin-bottom: 10px; }}
  label.field span {{ display: block; font-weight: 500; margin-bottom: 4px; font-size: 13px; }}
  select, input[type="text"], input[type="password"], input[type="number"] {{
    width: 100%; padding: 7px 9px; border: 1px solid var(--border); border-radius: 6px;
    background: var(--bg); color: var(--fg); font-size: 13px;
  }}
  .radio-row {{ display: flex; gap: 16px; flex-wrap: wrap; margin: 6px 0; }}
  .radio-row label {{ display: flex; align-items: center; gap: 6px; cursor: pointer; }}
  .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
  .env-row {{ display: grid; grid-template-columns: 210px 1fr auto; gap: 8px; margin-bottom: 6px; align-items: center; }}
  .actions {{ display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-top: 14px; }}
  button {{ padding: 9px 16px; border-radius: 6px; border: 1px solid transparent; font-size: 14px; font-weight: 500; cursor: pointer; }}
  .btn-primary {{ background: var(--accent); color: var(--accent-fg); }}
  .btn-secondary {{ background: var(--card); color: var(--fg); border-color: var(--border); }}
  .btn-ghost {{ padding: 6px 10px; font-size: 12px; background: transparent; color: var(--muted); border-color: var(--border); }}
  #status {{ margin-top: 12px; font-weight: 500; }}
  @media (max-width: 600px) {{ .grid2, .env-row {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<div class="wrap">
  <div class="banner">
    <h1>LDATm Intake — Glance Approval</h1>
    <p class="sub">Run <code>{html.escape(preflight['run_id'])}</code> · Review prefilled target &amp; policy, then click <strong>Approve &amp; Start</strong> (1 click).</p>
  </div>

  <form id="intakeForm" method="post" action="/submit">
    <input type="hidden" name="csrf_token" value="{html.escape(csrf_token)}">

    <section>
      <h2>1. Test &amp; Target Binary</h2>
      <label class="field">
        <span>Manual Prose Test</span>
        <select name="test_path_select" onchange="document.getElementById('test_path').value=this.value">
          {options_html(disc.get('tests', []), d['test_path'])}
        </select>
      </label>
      <label class="field">
        <span>Test Path (editable)</span>
        <input type="text" id="test_path" name="test_path" value="{html.escape(d['test_path'])}" required>
      </label>
      <div class="grid2">
        <label class="field">
          <span>Platform</span>
          <select name="platform" id="platform">
            <option value="ios"{" selected" if d['platform'] == 'ios' else ""}>iOS (live in Phase 1)</option>
            <option value="android"{" selected" if d['platform'] == 'android' else ""}>Android (schema-ready; driver deferred)</option>
          </select>
        </label>
        <label class="field">
          <span>Simulator / Device</span>
          <select name="sim_spec" id="sim_spec">
            {"".join(sim_opts)}
          </select>
        </label>
      </div>
      <label class="field">
        <span>App Binary Path (.app / .apk)</span>
        <select onchange="document.getElementById('app_path').value=this.value">
          {options_html(all_apps, d['app_path'])}
        </select>
      </label>
      <input type="text" id="app_path" name="app_path" value="{html.escape(d['app_path'])}" required aria-label="App binary path">
    </section>

    <section>
      <h2>2. Credentials (.env in LDATm-subjects — saved mode 0600 on disk)</h2>
      <label class="field">
        <span>.env File Path</span>
        <input type="text" name="env_path" id="env_path" value="{html.escape(d['env_path'])}">
      </label>
      <div id="envContainer">
        {"".join(env_rows)}
      </div>
      <button type="button" class="btn-ghost" onclick="addEnvRow()">+ Add .env Key</button>
    </section>

    <section>
      <h2>3. Run Profile &amp; Autonomous Steering Policy</h2>
      <div class="radio-row" role="radiogroup" aria-label="Run profile">
        <label><input type="radio" name="run_profile" value="single"{" checked" if d['run_profile'] == 'single' else ""}> <strong>Single (1×)</strong> — fast clean-reset verdict</label>
        <label><input type="radio" name="run_profile" value="rehearsal"{" checked" if d['run_profile'] == 'rehearsal' else ""}> <strong>Rehearsal (20×)</strong> — fresh install, ≥3 consecutive green</label>
      </div>
      <div class="radio-row">
        <label><input type="checkbox" name="want_resolve_walkthrough" value="true"> Open interactive screen-tap walkthrough first (<code>ldatm-resolve</code>)</label>
      </div>
      <div class="grid2" style="margin-top:8px;">
        <label class="field">
          <span>If step control is unlocated</span>
          <select name="on_unlocated_step">
            <option value="resolve_studio" selected>Escalate to ldatm-resolve studio</option>
            <option value="abort">Abort test (attempted-and-failed)</option>
          </select>
        </label>
        <label class="field">
          <span>If replay uses a weaker rung</span>
          <select name="on_weaker_rung">
            <option value="amber_continue" selected>Mark step AMBER &amp; continue</option>
            <option value="stop">Stop replay immediately</option>
          </select>
        </label>
      </div>
      <label class="field">
        <span>If the subject cannot boot</span>
        <select name="on_subject_unreachable">
          <option value="stop"{' selected' if d['on_subject_unreachable'] == 'stop' else ''}>Stop and record failed</option>
          <option value="ask"{' selected' if d['on_subject_unreachable'] == 'ask' else ''}>Ask — one click to retry or stop</option>
        </select>
      </label>
      <input type="hidden" name="appium_url" value="{html.escape(d['appium_url'])}">
      <input type="hidden" name="reset_script" value="{html.escape(d['reset_script'] or '')}">
      <input type="hidden" name="stop_loss_minutes" value="{d['stop_loss_minutes']}">
      <input type="hidden" name="stop_loss_usd" value="{d['stop_loss_usd']}">
    </section>

    <div class="actions">
      <button type="submit" class="btn-primary" id="approveBtn">Approve &amp; Start</button>
      <button type="button" class="btn-secondary" onclick="copyFallbackJson()">Copy JSON for Chat (Fallback)</button>
    </div>
    <div id="status" role="status"></div>
  </form>
</div>
<script>
let extraIdx = 100;
function toggleVis(id, btn) {{
  const el = document.getElementById(id);
  if (el.type === 'password') {{ el.type = 'text'; btn.textContent = 'Hide'; }}
  else {{ el.type = 'password'; btn.textContent = 'Show'; }}
}}
function addEnvRow() {{
  const c = document.getElementById('envContainer');
  const i = extraIdx++;
  const div = document.createElement('div');
  div.className = 'env-row';
  div.innerHTML = `<input type="text" name="env_key_${{i}}" placeholder="KEY_NAME" class="env-key">
                   <input type="password" name="env_val_${{i}}" placeholder="secret value" id="ev_${{i}}" class="env-val">
                   <button type="button" class="btn-ghost" onclick="toggleVis('ev_${{i}}', this)">Show</button>`;
  c.appendChild(div);
}}
function collectFormObject(includeSecrets) {{
  const f = new FormData(document.getElementById('intakeForm'));
  const simParts = (f.get('sim_spec') || '||').split('|');
  const envUpdates = {{}};
  const keysPresent = [];
  for (const [k, v] of f.entries()) {{
    if (k.startsWith('env_key_') && String(v).trim()) {{
      const idx = k.slice(8);
      const keyName = String(v).trim();
      keysPresent.push(keyName);
      const val = String(f.get('env_val_' + idx) || '');
      if (includeSecrets && val !== '') envUpdates[keyName] = val;
    }}
  }}
  const out = {{
    csrf_token: f.get('csrf_token'),
    test_path: f.get('test_path'),
    platform: f.get('platform'),
    app_path: f.get('app_path'),
    device_name: simParts[0] || 'iPhone 16',
    udid: simParts[1] || '',
    platform_version: simParts[2] || '18.0',
    appium_url: f.get('appium_url'),
    reset_script: f.get('reset_script') || null,
    env_path: f.get('env_path'),
    keys_present: keysPresent,
    run_profile: f.get('run_profile') || 'single',
    want_resolve_walkthrough: f.get('want_resolve_walkthrough') === 'true',
    on_subject_unreachable: f.get('on_subject_unreachable') || 'stop',
    on_unlocated_step: f.get('on_unlocated_step') || 'resolve_studio',
    on_weaker_rung: f.get('on_weaker_rung') || 'amber_continue',
    stop_loss_minutes: Number(f.get('stop_loss_minutes') || 60),
    stop_loss_usd: Number(f.get('stop_loss_usd') || 25)
  }};
  if (includeSecrets) out.env_updates = envUpdates;
  return out;
}}
document.getElementById('intakeForm').addEventListener('submit', async (ev) => {{
  ev.preventDefault();
  const st = document.getElementById('status');
  const btn = document.getElementById('approveBtn');
  btn.disabled = true;
  try {{
    const res = await fetch('/submit', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify(collectFormObject(true))
    }});
    const body = await res.json();
    if (!res.ok) throw new Error(body.error || ('HTTP ' + res.status));
    st.style.color = 'var(--ok)';
    st.textContent = 'Approved (' + body.run_id + '). Pipeline unlocked in your coding agent — you can leave or close this tab.';
  }} catch (err) {{
    btn.disabled = false;
    st.style.color = '#dc2626';
    st.textContent = 'Loopback submit failed (' + err.message + '). Click "Copy JSON for Chat (Fallback)" and paste into chat.';
  }}
}});
async function copyFallbackJson() {{
  const payload = collectFormObject(false);
  const text = JSON.stringify(payload, null, 2);
  await navigator.clipboard.writeText(text);
  document.getElementById('status').textContent = 'Copied redacted intake JSON to clipboard — paste it into chat.';
}}
</script>
</body>
</html>"""


def build_intake_manifest(preflight: dict, sub: dict, channel: str, gate_token: str | None = None) -> dict:
    subjects_root = subjects_root_from_preflight(preflight)
    env_path = confine_to_subjects(Path(str(sub.get("env_path") or "")), subjects_root)
    env_updates = sub.get("env_updates") or {}
    if not isinstance(env_updates, dict):
        raise ValueError("env_updates must be an object")
    will_write_env = bool(env_updates) or not env_path.is_file()
    if will_write_env:
        preview = parse_env_file(env_path)
        for key, value in env_updates.items():
            name = str(key).strip()
            if not name:
                continue
            if value != "":
                preview[name] = str(value)
            elif name not in preview:
                preview[name] = ""
        keys_present = list(preview.keys())
    else:
        keys_present = list(parse_env_file(env_path).keys()) or list(sub.get("keys_present", []))

    now = utc_now()
    started = preflight.get("started_at", now)
    test_path = str(sub["test_path"]).strip()
    manifest = {
        "schema_version": "1.0",
        "run_id": preflight["run_id"],
        "started_at": started,
        "finished_at": now,
        "duration_s": iso_diff_s(started, now),
        "test_source": {
            "kind": "prose",
            "path": test_path,
            "title": extract_markdown_title(test_path),
        },
        "target": {
            "platform": sub["platform"],
            "app_path": str(sub["app_path"]).strip(),
            "device_name": str(sub.get("device_name") or "iPhone 16"),
            "udid": str(sub.get("udid") or ""),
            "platform_version": str(sub.get("platform_version") or "18.0"),
            "appium_url": str(sub.get("appium_url") or "http://127.0.0.1:4723"),
            "reset_script": sub.get("reset_script") or None,
        },
        "credentials": {
            "env_path": str(env_path),
            "keys_present": keys_present,
        },
        "run_profile": sub.get("run_profile", "single"),
        "want_resolve_walkthrough": bool(sub.get("want_resolve_walkthrough", False)),
        "policies": {
            "on_subject_unreachable": sub.get("on_subject_unreachable", "stop"),
            "on_unlocated_step": sub.get("on_unlocated_step", "resolve_studio"),
            "on_weaker_rung": sub.get("on_weaker_rung", "amber_continue"),
            "stop_loss_minutes": float(sub.get("stop_loss_minutes", 60)),
            "stop_loss_usd": float(sub.get("stop_loss_usd", 25)),
        },
        "approval": {
            "approved_by": "hitl",
            "approved_at": now,
            "channel": channel,
        },
        "provision": {
            "status": "pending",
            "pins_verified": False,
            "pin_deviations": [],
            "session_boot_s": None,
            "session_id": None,
            "notes": "",
        },
    }
    # AC-H4.1: bind the approval to the one-time token the served Glance form
    # issued for this run, so provision can refuse an unbound/forged intake.json.
    if gate_token:
        manifest["approval"]["gate_token_sha256"] = _sha256_text(gate_token)
    errs = validate_payload("intake", manifest)
    if errs:
        raise ValueError("; ".join(errs))
    if will_write_env:
        manifest["credentials"]["keys_present"] = write_env_mode600(
            env_path, {str(k): "" if v is None else str(v) for k, v in env_updates.items()}
        )
    return manifest


def resolve_run_dir(run_dir_arg: str | None, subjects_root_arg: str | None) -> Path:
    if run_dir_arg:
        return Path(run_dir_arg).expanduser().resolve()
    subjects_root = Path(subjects_root_arg).expanduser().resolve() if subjects_root_arg else DEFAULT_SUBJECTS
    pointer = subjects_root / "runs" / ".active-run"
    if pointer.is_file():
        return Path(pointer.read_text(encoding="utf-8").strip()).resolve()
    raise FileNotFoundError("No --run-dir provided and no runs/.active-run pointer found; run preflight first.")


def make_server(run_dir: Path, port: int) -> tuple[http.server.HTTPServer, str]:
    preflight_path = run_dir / "preflight.json"
    if not preflight_path.is_file():
        raise FileNotFoundError(f"preflight.json missing in {run_dir}; run preflight first.")
    preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
    csrf_token = secrets.token_urlsafe(24)
    _write_secret_file(run_dir / GLANCE_TOKEN_NAME, csrf_token + "\n")

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            return

        def _send_json(self, code: int, obj: dict) -> None:
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path.split("?", 1)[0] not in ("/", "/index.html"):
                self._send_json(404, {"error": "not_found"})
                return
            page = render_glance_html(preflight, csrf_token).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "SAMEORIGIN")
            self.end_headers()
            self.wfile.write(page)

        def do_POST(self) -> None:
            if self.path != "/submit":
                self._send_json(404, {"error": "not_found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            try:
                sub = json.loads(raw)
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid_json"})
                return
            if not secrets.compare_digest(str(sub.get("csrf_token") or ""), csrf_token):
                self._send_json(403, {"error": "csrf_token_mismatch"})
                return
            try:
                manifest = build_intake_manifest(preflight, sub, channel="http_post", gate_token=csrf_token)
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
                return
            tmp = run_dir / "intake.json.tmp"
            tmp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            tmp.replace(run_dir / "intake.json")
            _record_approval(run_dir, manifest)
            self._send_json(200, {"status": "approved", "run_id": manifest["run_id"]})
            threading.Thread(target=self.server.shutdown, daemon=True).start()

    httpd = http.server.HTTPServer(("127.0.0.1", port), Handler)
    return httpd, csrf_token


def cmd_serve(args: argparse.Namespace) -> int:
    run_dir = resolve_run_dir(args.run_dir, args.subjects_root)
    port = int(args.port if args.port is not None else os.environ.get("PORT", "0"))
    httpd, _ = make_server(run_dir, port)
    actual_port = httpd.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/"
    state = {"url": url, "port": actual_port, "pid": os.getpid(), "run_dir": str(run_dir)}
    (run_dir / "server-state.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(state), flush=True)
    try:
        httpd.serve_forever()
    finally:
        httpd.server_close()
    return 0


def cmd_start(args: argparse.Namespace) -> int:
    run_dir = resolve_run_dir(args.run_dir, args.subjects_root)
    state_file = run_dir / "server-state.json"
    if state_file.is_file():
        state_file.unlink()
    proc = subprocess.Popen(
        [sys.executable, "-B", str(Path(__file__).resolve()), "serve", "--run-dir", str(run_dir)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if state_file.is_file():
            state = json.loads(state_file.read_text(encoding="utf-8"))
            if args.open_os_browser:
                webbrowser.open(state["url"])
            print(json.dumps(state))
            return 0
        time.sleep(0.05)
    proc.terminate()
    sys.stderr.write("ERROR: timed out starting intake_form server\n")
    return 1


def cmd_wait(args: argparse.Namespace) -> int:
    run_dir = resolve_run_dir(args.run_dir, args.subjects_root)
    intake_path = run_dir / "intake.json"
    deadline = time.monotonic() + float(args.timeout)
    while time.monotonic() < deadline:
        if intake_path.is_file():
            data = json.loads(intake_path.read_text(encoding="utf-8"))
            errs = validate_payload("intake", data)
            if errs:
                sys.stderr.write(f"ERROR: invalid intake.json: {errs}\n")
                return 2
            print(
                json.dumps(
                    {
                        "status": "approved",
                        "run_id": data["run_id"],
                        "intake_path": str(intake_path),
                        "run_profile": data["run_profile"],
                        "platform": data["target"]["platform"],
                        "want_resolve_walkthrough": data.get("want_resolve_walkthrough", False),
                        "keys_present": data["credentials"]["keys_present"],
                    }
                )
            )
            return 0
        time.sleep(0.2)
    sys.stderr.write(f"ERROR: timed out after {args.timeout}s waiting for HITL approval\n")
    return 1


def cmd_apply_json(args: argparse.Namespace) -> int:
    run_dir = resolve_run_dir(args.run_dir, args.subjects_root)
    preflight = json.loads((run_dir / "preflight.json").read_text(encoding="utf-8"))
    raw = Path(args.json).read_text(encoding="utf-8") if Path(args.json).is_file() else args.json
    sub = json.loads(raw)
    token_path = run_dir / GLANCE_TOKEN_NAME
    if not token_path.is_file():
        sys.stderr.write("ERROR (AC-0.3): open the Glance form before apply-json\n")
        return 2
    expected = token_path.read_text(encoding="utf-8").strip()
    if not _tokens_match(str(sub.get("csrf_token") or ""), expected):
        sys.stderr.write("ERROR (AC-0.3): apply-json csrf_token does not match the Glance form\n")
        return 2
    try:
        manifest = build_intake_manifest(preflight, sub, channel="chat_json_paste", gate_token=expected)
    except ValueError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 2
    intake_path = run_dir / "intake.json"
    intake_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    _record_approval(run_dir, manifest)
    print(json.dumps({"status": "approved", "run_id": manifest["run_id"], "intake_path": str(intake_path)}))
    return 0


def check_ios_pins(subjects_root: Path) -> tuple[bool, list[str]]:
    deviations: list[str] = []
    appium_pkg = subjects_root / "toolchains" / "appium" / "node_modules" / "appium" / "package.json"
    if appium_pkg.is_file():
        ver = json.loads(appium_pkg.read_text(encoding="utf-8")).get("version", "")
        if ver != PIN_EXPECTATIONS["appium"]:
            deviations.append(f"appium={ver} (expected {PIN_EXPECTATIONS['appium']})")
    else:
        deviations.append("appium package not found under toolchains/appium")

    xcui_pkg = (
        subjects_root
        / "toolchains"
        / "appium"
        / "home"
        / "node_modules"
        / "appium-xcuitest-driver"
        / "package.json"
    )
    if xcui_pkg.is_file():
        ver = json.loads(xcui_pkg.read_text(encoding="utf-8")).get("version", "")
        if ver != PIN_EXPECTATIONS["xcuitest"]:
            deviations.append(f"xcuitest={ver} (expected {PIN_EXPECTATIONS['xcuitest']})")
    else:
        deviations.append("xcuitest driver not found under toolchains/appium/home")

    venv_py = subjects_root / "toolchains" / "appium-venv" / "bin" / "python"
    if venv_py.is_file():
        proc = subprocess.run(
            [str(venv_py), "-B", "-c", "import importlib.metadata as m; print(m.version('Appium-Python-Client'))"],
            capture_output=True,
            text=True,
        )
        ver = proc.stdout.strip()
        if proc.returncode != 0 or ver != PIN_EXPECTATIONS["Appium-Python-Client"]:
            deviations.append(
                f"Appium-Python-Client={ver or 'missing'} (expected {PIN_EXPECTATIONS['Appium-Python-Client']})"
            )
    else:
        deviations.append("appium-venv not found")
    return (len(deviations) == 0), deviations


def ensure_appium_listening(subjects_root: Path, appium_url: str) -> bool:
    status_url = appium_url.rstrip("/") + "/status"
    try:
        with urllib.request.urlopen(status_url, timeout=2) as resp:
            if resp.status == 200:
                return True
    except Exception:
        pass
    appium_bin = subjects_root / "toolchains" / "appium" / "node_modules" / ".bin" / "appium"
    if not appium_bin.is_file():
        return False
    env = dict(os.environ)
    env["APPIUM_HOME"] = str(subjects_root / "toolchains" / "appium" / "home")
    subprocess.Popen(
        [str(appium_bin), "--address", "127.0.0.1", "--port", "4723"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(status_url, timeout=2) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def _write_intake(intake_path: Path, manifest: dict) -> None:
    intake_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def _repo_root_from_helper() -> Path:
    """Repository root that contains this helper: ``_ldatm/`` → bundle → tooling → root."""
    return Path(__file__).resolve().parents[3]


def _unavailable_build(reason: str) -> dict:
    """AC-MB2.1: identity could not be read. Null fields, never a guessed build."""
    return {
        "identity_status": "unavailable",
        "reason": reason,
        "bundle_id": None,
        "version": None,
        "build_number": None,
        "tree_sha256": None,
        "hash_method": None,
    }


def _plist_text(info: dict, key: str):
    value = info.get(key)
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return None


def _sorted_tree_v1(root: Path) -> str:
    """sha256 over sorted relative paths.

    Each file contributes its relative path and the sha256 of its bytes.
    A symlink contributes its target string instead of the bytes it points at.
    Any path with a ``_CodeSignature`` component is excluded.
    """
    entries: list[tuple[str, bytes]] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        base = Path(dirpath)
        kept: list[str] = []
        for name in dirnames:
            child = base / name
            if "_CodeSignature" in child.relative_to(root).parts:
                continue
            if child.is_symlink():
                rel = child.relative_to(root).as_posix()
                entries.append((rel, os.readlink(child).encode("utf-8")))
                continue
            kept.append(name)
        dirnames[:] = kept
        for name in filenames:
            child = base / name
            if "_CodeSignature" in child.relative_to(root).parts:
                continue
            rel = child.relative_to(root).as_posix()
            if child.is_symlink():
                payload = os.readlink(child).encode("utf-8")
            else:
                payload = hashlib.sha256(child.read_bytes()).hexdigest().encode("ascii")
            entries.append((rel, payload))
    hasher = hashlib.sha256()
    for rel, payload in sorted(entries, key=lambda item: item[0]):
        hasher.update(rel.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(payload)
        hasher.update(b"\n")
    return hasher.hexdigest()


def build_identity(app_path) -> dict:
    """AC-MB2.1 / AC-MB2.2. A failure here is a record, not a provision outcome."""
    if not isinstance(app_path, str) or not app_path.strip():
        return _unavailable_build("app_path is missing")
    path = Path(app_path)
    if not path.is_dir() or not path.name.endswith(".app"):
        return _unavailable_build("app_path is not an iOS .app directory")
    plist_path = path / "Info.plist"
    if not plist_path.is_file():
        return _unavailable_build("Info.plist is missing")
    try:
        with plist_path.open("rb") as handle:
            info = plistlib.load(handle)
    except (OSError, plistlib.InvalidFileException, ValueError, xml.parsers.expat.ExpatError) as exc:
        return _unavailable_build(f"Info.plist unreadable: {type(exc).__name__}: {exc}")
    if not isinstance(info, dict):
        return _unavailable_build("Info.plist is not a dictionary")
    try:
        digest = _sorted_tree_v1(path)
    except OSError as exc:
        return _unavailable_build(f"bundle tree unreadable: {type(exc).__name__}: {exc}")
    return {
        "identity_status": "ok",
        "bundle_id": _plist_text(info, "CFBundleIdentifier"),
        "version": _plist_text(info, "CFBundleShortVersionString"),
        "build_number": _plist_text(info, "CFBundleVersion"),
        "tree_sha256": digest,
        "hash_method": "sorted-tree-v1",
    }


def reset_script_sha256(reset_script) -> str | None:
    """AC-MB2.3. Null when the setting is null or the file cannot be read."""
    if not isinstance(reset_script, str) or reset_script == "":
        return None
    try:
        payload = Path(reset_script).read_bytes()
    except OSError:
        # Missing or unreadable reset script: there is no hash to record.
        return None
    return hashlib.sha256(payload).hexdigest()


def _has_ldatm_member(skills_dir: Path) -> bool:
    if not skills_dir.is_dir():
        return False
    try:
        return any(entry.name.startswith("ldatm-") for entry in skills_dir.iterdir())
    except OSError:
        return False


def _porcelain_path(line: str) -> str | None:
    if len(line) < 4:
        return None
    body = line[3:]
    if " -> " in body:
        body = body.split(" -> ", 1)[1]
    if len(body) >= 2 and body[0] == '"' and body[-1] == '"':
        body = body[1:-1]
    return body


def _path_in_skill_stamp(path: str) -> bool:
    norm = path.replace("\\", "/").rstrip("/")
    if norm == "tooling/ldatm-skills-bundle" or norm.startswith("tooling/ldatm-skills-bundle/"):
        return True
    for prefix in (".claude/skills/", ".cursor/skills/"):
        if not norm.startswith(prefix):
            continue
        member = norm[len(prefix):].split("/", 1)[0]
        if member.startswith("ldatm-"):
            return True
    return False


def skill_tree_stamp(repo_root: Path | None = None) -> dict:
    """AC-MB2.4. ``{head, dirty}``, or both null when git or a stamp path is unavailable.

    ``repo_root`` defaults to the repository that contains this file. Tests pass
    a temporary repository; provision does not.
    """
    unavailable = {"head": None, "dirty": None}
    root = Path(repo_root) if repo_root is not None else _repo_root_from_helper()
    if not (root / "tooling" / "ldatm-skills-bundle").is_dir():
        return unavailable
    if not _has_ldatm_member(root / ".claude" / "skills"):
        return unavailable
    if not _has_ldatm_member(root / ".cursor" / "skills"):
        return unavailable
    try:
        head = subprocess.run(
            ["git", "--no-optional-locks", "rev-parse", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        status = subprocess.run(
            [
                "git",
                "--no-optional-locks",
                "status",
                "--porcelain",
                "--untracked-files=all",
                "--",
                "tooling/ldatm-skills-bundle",
                ".claude/skills",
                ".cursor/skills",
            ],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        # The git executable is missing or could not be started.
        return unavailable
    if head.returncode != 0 or status.returncode != 0:
        return unavailable
    dirty = False
    for line in status.stdout.splitlines():
        rel = _porcelain_path(line)
        if rel and _path_in_skill_stamp(rel):
            dirty = True
            break
    sha = head.stdout.strip()
    if not sha:
        return unavailable
    return {"head": sha, "dirty": dirty}


_READINESS_CAUSES = ("data", "infra", "environment", "app")


def _readiness_record(status: str, path: Path | None, reason: str | None = None, checks: list | None = None, sha: str | None = None) -> dict:
    return {
        "status": status,
        "reason": reason,
        "manifest_path": str(path) if path is not None else None,
        "manifest_sha256": sha,
        "checks": checks or [],
    }


def _check_is_malformed(check: object) -> bool:
    if not isinstance(check, dict):
        return True
    argv = check.get("argv")
    timeout_s = check.get("timeout_s")
    if not isinstance(check.get("id"), str) or check.get("id") == "":
        return True
    if not isinstance(argv, list) or not argv or not all(isinstance(item, str) for item in argv):
        return True
    if isinstance(timeout_s, bool) or not isinstance(timeout_s, (int, float)) or timeout_s <= 0:
        return True
    if check.get("cause_on_fail") not in _READINESS_CAUSES:
        return True
    applies = check.get("applies_to", None)
    if applies is not None and (
        not isinstance(applies, list) or not all(isinstance(item, str) for item in applies)
    ):
        return True
    return False


def _argv_or_id_is_secret(check: dict) -> bool:
    if _looks_secret(check.get("id")):
        return True
    return any(_looks_secret(item) for item in check.get("argv") or [])


def run_readiness(manifest_path, ctx: dict) -> dict:
    """Run the subject's readiness manifest. No shell. Check output is not returned.

    A missing manifest is ``not_configured`` (not passed). Malformed JSON or a
    secret-like id or argv item is ``invalid`` and runs no check.
    """
    path = Path(manifest_path) if manifest_path else None
    if path is None or not path.is_file():
        return _readiness_record("not_configured", path, reason="no readiness manifest")
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        # The manifest path exists but cannot be read.
        return _readiness_record("invalid", path, reason=f"readiness manifest unreadable: {type(exc).__name__}")
    try:
        document = json.loads(raw)
    except json.JSONDecodeError:
        return _readiness_record("invalid", path, reason="readiness manifest is malformed JSON")
    checks = document.get("checks") if isinstance(document, dict) else None
    if not isinstance(checks, list):
        return _readiness_record("invalid", path, reason="readiness manifest is malformed")
    for check in checks:
        if _check_is_malformed(check):
            return _readiness_record("invalid", path, reason="readiness check is malformed")
        if _argv_or_id_is_secret(check):
            return _readiness_record("invalid", path, reason="readiness argv contains secret-like content")
    sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    test_name = Path(str(ctx.get("test_path") or "")).name
    child_env = dict(os.environ)
    child_env["LDATM_RUN_DIR"] = str(ctx.get("run_dir") or "")
    child_env["LDATM_SUBJECTS_ROOT"] = str(ctx.get("subjects_root") or "")
    child_env["LDATM_TEST_PATH"] = str(ctx.get("test_path") or "")
    child_env["LDATM_ENV_PATH"] = str(ctx.get("env_path") or "")
    results: list[dict] = []
    for check in checks:
        applies = check.get("applies_to")
        applicable = True
        if isinstance(applies, list):
            applicable = any(fnmatch.fnmatch(test_name, pattern) for pattern in applies)
        if not applicable:
            results.append({
                "id": check["id"],
                "applicable": False,
                "exit_code": None,
                "timed_out": False,
                "duration_s": 0,
                "cause_on_fail": check["cause_on_fail"],
            })
            continue
        started = time.perf_counter()
        timed_out = False
        exit_code = None
        try:
            proc = subprocess.run(
                list(check["argv"]),
                capture_output=True,
                text=True,
                timeout=float(check["timeout_s"]),
                env=child_env,
                shell=False,
            )
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            # The child exceeded its declared timeout and was killed. Output is discarded.
            timed_out = True
        except OSError:
            # The command could not be started. The check failed; output is discarded.
            exit_code = None
        duration_s = round(time.perf_counter() - started, 3)
        results.append({
            "id": check["id"],
            "applicable": True,
            "exit_code": exit_code,
            "timed_out": timed_out,
            "duration_s": duration_s,
            "cause_on_fail": check["cause_on_fail"],
        })
        if timed_out or exit_code != 0:
            return _readiness_record("failed", path, checks=results, sha=sha)
    return _readiness_record("passed", path, checks=results, sha=sha)


def _readiness_for(manifest: dict, subjects_root: Path, run_dir: Path) -> dict:
    target = manifest.get("target") if isinstance(manifest.get("target"), dict) else {}
    build = target.get("build") if isinstance(target.get("build"), dict) else {}
    bundle_id = build.get("bundle_id")
    if not isinstance(bundle_id, str) or bundle_id == "":
        return _readiness_record("not_configured", None, reason="bundle id is unavailable")
    test_source = manifest.get("test_source") if isinstance(manifest.get("test_source"), dict) else {}
    creds = manifest.get("credentials") if isinstance(manifest.get("credentials"), dict) else {}
    ctx = {
        "run_dir": str(run_dir),
        "subjects_root": str(subjects_root),
        "test_path": test_source.get("path") if isinstance(test_source.get("path"), str) else "",
        "env_path": creds.get("env_path") if isinstance(creds.get("env_path"), str) else "",
    }
    return run_readiness(subjects_root / "readiness" / f"{bundle_id}.json", ctx)


def _resolve_login_profile(build, subjects_root) -> str | None:
    """The login profile pinned for this exact app build, or None.

    Convention: ``<subjects_root>/login-profiles/<tree_sha256>.json``. Keying by
    the build tree hash lets several builds coexist and makes a stale pin a
    visible miss, since ``author_stamp`` re-validates the profile's tree_sha256
    before expanding it into SETUP_STEPS — a wrong-build file is refused, never
    replayed. Recording only: a missing profile leaves login_profile null and
    does not change provision status.
    """
    tree = build.get("tree_sha256") if isinstance(build, dict) else None
    if not isinstance(tree, str) or not tree:
        return None
    path = Path(subjects_root) / "login-profiles" / f"{tree}.json"
    return str(path) if path.is_file() else None


def _write_provision(
    manifest: dict,
    *,
    status: str,
    pins_verified: bool,
    pin_deviations: list,
    session_boot_s,
    session_id,
    notes: str,
    readiness: dict | None = None,
) -> None:
    """Single writer for manifest['provision'] so later keys are never dropped.

    Identity is record-only: an unreadable build does not change ``status``.
    """
    target = manifest["target"]
    target["build"] = build_identity(target.get("app_path"))
    note = notes if isinstance(notes, str) else ""
    provision = {
        "status": status,
        "pins_verified": bool(pins_verified),
        "pin_deviations": list(pin_deviations),
        "session_boot_s": session_boot_s,
        "session_id": session_id,
        "notes": note[:300],
        "reset_script_sha256": reset_script_sha256(target.get("reset_script")),
        "skill_tree": skill_tree_stamp(),
    }
    if readiness is not None:
        provision["readiness"] = readiness
    manifest["provision"] = provision


def _mark_failed(manifest: dict, notes: str, pins_ok: bool, deviations: list[str]) -> None:
    _write_provision(
        manifest,
        status="failed",
        pins_verified=pins_ok,
        pin_deviations=deviations,
        session_boot_s=None,
        session_id=None,
        notes=notes,
    )


def serve_unreachable_choice(run_dir: Path) -> str:
    """One-click retry-or-stop page. Returns 'retry' or 'stop'. Does not change the target."""
    token = secrets.token_urlsafe(24)
    chosen: dict[str, str] = {}

    class ChoiceHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            return

        def _send(self, code: int, body: bytes, content_type: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Subject unreachable</title></head>
<body>
<p>The subject did not boot. The recorded target is unchanged.</p>
<input type="hidden" name="csrf_token" value="{html.escape(token)}">
<button type="button" id="stopBtn">Stop</button>
<button type="button" id="retryBtn">Retry boot once</button>
<p id="msg"></p>
<script>
const CSRF = {json.dumps(token)};
async function choose(choice) {{
  const res = await fetch('/', {{
    method: 'POST',
    headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ csrf_token: CSRF, choice: choice }})
  }});
  document.getElementById('msg').textContent = res.ok
    ? (choice === 'retry' ? 'Retrying boot once.' : 'Stopped. Target unchanged.')
    : 'Choice was rejected.';
}}
document.getElementById('stopBtn').addEventListener('click', () => choose('stop'));
document.getElementById('retryBtn').addEventListener('click', () => choose('retry'));
</script>
</body></html>"""
            self._send(200, page.encode("utf-8"), "text/html; charset=utf-8")

        def do_POST(self) -> None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
                self._send(400, b'{"error":"invalid_json"}', "application/json")
                return
            if not _tokens_match(str(body.get("csrf_token") or ""), token):
                self._send(403, b'{"error":"csrf_token_mismatch"}', "application/json")
                return
            choice = body.get("choice")
            if choice not in ("stop", "retry"):
                self._send(400, b'{"error":"choice_required"}', "application/json")
                return
            chosen["choice"] = str(choice)
            self._send(200, json.dumps({"choice": choice}).encode("utf-8"), "application/json")
            threading.Thread(target=self.server.shutdown, daemon=True).start()

    httpd = http.server.HTTPServer(("127.0.0.1", 0), ChoiceHandler)
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    (run_dir / "unreachable-choice.json").write_text(json.dumps({"url": url}) + "\n", encoding="utf-8")
    print(json.dumps({"status": "unreachable_ask", "url": url}), flush=True)
    try:
        httpd.serve_forever()
    finally:
        httpd.server_close()
    return chosen.get("choice", "stop")


def xcuitest_session_capabilities(target: dict, wda_derived) -> dict:
    """XCUITest capability set shared by the provision probe and authoring boot.

    `use_prebuilt_wda`, `use_new_wda` false, and `no_reset` true are the whole
    reset policy. No auto-accept and no extra permission capability. The
    provision probe still quits; authoring boot must leave the session open.
    """
    return {
        "platform_name": "iOS",
        "automation_name": "XCUITest",
        "device_name": target["device_name"],
        "platform_version": target["platform_version"],
        "udid": target.get("udid") or "",
        "app": target["app_path"],
        "derived_data_path": str(wda_derived),
        "appium_url": target["appium_url"],
        "use_prebuilt_wda": True,
        "use_new_wda": False,
        "no_reset": True,
        "wda_binding_ip": "127.0.0.1",
    }


def _boot_ios_session(subjects_root: Path, manifest: dict) -> tuple[dict | None, str]:
    """Return (boot_info, "") on success, or (None, named failure) without raising."""
    venv_py = subjects_root / "toolchains" / "appium-venv" / "bin" / "python"
    if not venv_py.is_file():
        return None, f"FileNotFoundError: Appium interpreter missing at {venv_py}"
    wda_derived = subjects_root / "toolchains" / "appium" / "wda-derived"
    caps = xcuitest_session_capabilities(manifest["target"], wda_derived)
    boot_probe = f"""
import json, time
from appium import webdriver
from appium.options.ios import XCUITestOptions
opts = XCUITestOptions()
opts.platform_name = {caps["platform_name"]!r}
opts.automation_name = {caps["automation_name"]!r}
opts.device_name = {caps["device_name"]!r}
opts.platform_version = {caps["platform_version"]!r}
if {caps["udid"]!r}:
    opts.udid = {caps["udid"]!r}
opts.app = {caps["app"]!r}
opts.derived_data_path = {caps["derived_data_path"]!r}
opts.use_prebuilt_wda = {caps["use_prebuilt_wda"]!r}
opts.use_new_wda = {caps["use_new_wda"]!r}
opts.no_reset = {caps["no_reset"]!r}
opts.set_capability("appium:wdaBindingIP", {caps["wda_binding_ip"]!r})
t0 = time.perf_counter()
drv = webdriver.Remote({caps["appium_url"]!r}, options=opts)
dt = round(time.perf_counter() - t0, 3)
sid = drv.session_id
drv.quit()
print(json.dumps({{"session_boot_s": dt, "session_id": sid}}))
"""
    try:
        proc = subprocess.run([str(venv_py), "-B", "-c", boot_probe], capture_output=True, text=True, timeout=240)
    except subprocess.TimeoutExpired as exc:
        return None, f"TimeoutExpired: {exc}"
    except OSError as exc:
        return None, f"{type(exc).__name__}: {exc}"
    if proc.returncode != 0:
        return None, (proc.stderr or proc.stdout).strip()[:300] or "session boot failed"
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    if not lines:
        return None, "JSONDecodeError: boot probe produced no stdout"
    try:
        info = json.loads(lines[-1])
    except json.JSONDecodeError as exc:
        return None, f"JSONDecodeError: boot probe stdout was not JSON ({exc.msg})"
    if not isinstance(info, dict) or "session_boot_s" not in info or "session_id" not in info:
        return None, "JSONDecodeError: boot probe JSON missing session_boot_s or session_id"
    return info, ""


def cmd_provision(args: argparse.Namespace) -> int:
    run_dir = resolve_run_dir(args.run_dir, args.subjects_root)
    intake_path = run_dir / "intake.json"
    # AC-1.1: hard order invariant — Provision MUST NOT run before intake.json is HITL-approved
    if not intake_path.is_file():
        sys.stderr.write("ERROR (AC-1.1): intake.json missing — HITL Glance Gate must complete before Provision\n")
        return 2
    manifest = json.loads(intake_path.read_text(encoding="utf-8"))
    errs = validate_payload("intake", manifest)
    if errs:
        sys.stderr.write(f"ERROR (AC-1.1): invalid intake.json: {errs}\n")
        return 2

    # AC-H4.1: the approval MUST be bound to the one-time token this run's served
    # Glance form issued. An intake.json that bypassed the gate (no binding, or a
    # binding that does not match the served token) is refused before any work.
    bound = str(manifest.get("approval", {}).get("gate_token_sha256") or "")
    expected_sha = served_token_sha(run_dir)
    if not bound or expected_sha is None or not secrets.compare_digest(bound, expected_sha):
        sys.stderr.write("ERROR (AC-H4.1): intake.json approval is not bound to this run's served Glance token\n")
        return 2

    subjects_root = Path(args.subjects_root).expanduser().resolve() if args.subjects_root else DEFAULT_SUBJECTS
    platform = manifest["target"]["platform"]
    # Phase 1 has no UiAutomator2 session. An installed driver must not fall
    # through into the iOS pin check, XCUITest boot, or a --skip-boot ready.
    if platform == "android":
        uia_pkg = (
            subjects_root
            / "toolchains"
            / "appium"
            / "home"
            / "node_modules"
            / "appium-uiautomator2-driver"
            / "package.json"
        )
        driver_note = (
            "appium-uiautomator2-driver is installed; Android session boot is not implemented in Phase 1."
            if uia_pkg.is_file()
            else "appium-uiautomator2-driver is not installed."
        )
        _write_provision(
            manifest,
            status="deferred_android",
            pins_verified=False,
            pin_deviations=["appium-uiautomator2-driver deferred in Phase 1"],
            session_boot_s=None,
            session_id=None,
            notes="Android schema validated. iOS pin check and XCUITest were not run. " + driver_note,
        )
        _write_intake(intake_path, manifest)
        print(json.dumps(manifest["provision"]))
        return 0

    pins_ok, deviations = check_ios_pins(subjects_root)
    ask = manifest.get("policies", {}).get("on_subject_unreachable") == "ask"

    def finish_with_readiness(session_boot_s, session_id, notes: str) -> int:
        """Readiness runs before a ready stamp. A failure does not serve the retry page."""
        manifest["target"]["build"] = build_identity(manifest["target"].get("app_path"))
        manifest["target"]["login_profile"] = _resolve_login_profile(
            manifest["target"]["build"], subjects_root
        )
        readiness = _readiness_for(manifest, subjects_root, run_dir)
        failed = readiness["status"] in ("failed", "invalid")
        _write_provision(
            manifest,
            status="failed" if failed else "ready",
            pins_verified=pins_ok,
            pin_deviations=deviations,
            session_boot_s=session_boot_s,
            session_id=session_id,
            notes="Readiness did not pass." if failed else notes,
            readiness=readiness,
        )
        if not failed:
            # AC-MB3.7: finished_at is after the last check, on every ready path.
            manifest["finished_at"] = utc_now()
            manifest["duration_s"] = iso_diff_s(manifest["started_at"], manifest["finished_at"])
        _write_intake(intake_path, manifest)
        if failed:
            sys.stderr.write("ERROR (AC-MB3): readiness did not pass\n")
            print(json.dumps({"status": manifest["provision"]["status"], "readiness": readiness["status"]}))
            return 2
        print(json.dumps(manifest["provision"]))
        return 0

    if args.skip_boot:
        return finish_with_readiness(0.0, "skipped-boot-check", "Pin check completed (--skip-boot).")

    def record_failure(notes: str) -> str:
        _mark_failed(manifest, notes, pins_ok, deviations)
        _write_intake(intake_path, manifest)
        sys.stderr.write(f"ERROR (AC-1.3): {notes}\n")
        if ask:
            return serve_unreachable_choice(run_dir)
        return "stop"

    def mark_ready(boot_info: dict) -> int:
        return finish_with_readiness(
            boot_info["session_boot_s"],
            boot_info["session_id"],
            "Warm prebuilt-WDA session verified and quit cleanly.",
        )

    if not ensure_appium_listening(subjects_root, manifest["target"]["appium_url"]):
        choice = record_failure("Appium server unreachable at " + manifest["target"]["appium_url"])
        if choice != "retry" or not ensure_appium_listening(subjects_root, manifest["target"]["appium_url"]):
            return 2

    boot_info, boot_notes = _boot_ios_session(subjects_root, manifest)
    if boot_info is None:
        choice = record_failure(boot_notes)
        if choice != "retry":
            return 2
        boot_info, boot_notes = _boot_ios_session(subjects_root, manifest)
        if boot_info is None:
            _mark_failed(manifest, boot_notes, pins_ok, deviations)
            _write_intake(intake_path, manifest)
            sys.stderr.write(f"ERROR (AC-1.3): {boot_notes}\n")
            return 2
    return mark_ready(boot_info)


def _selftest_sent_capabilities(script: str) -> dict:
    """Run a boot script against stand-ins for the Appium client and return the capabilities it sends.

    Selftest support, with no device and no Appium (spec ldatm-console, AC-CN0.15). The stand-in keeps an option set
    as an attribute under the attribute's name, and one set by `set_capability` under the name it was given.
    """
    import contextlib
    import io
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

    class _Driver:
        session_id = "selftest-session"

        def quit(self) -> None:
            pass

    def _remote(url: str, options: _Options) -> _Driver:
        sent.update(options.caps)
        sent["appium_url"] = url
        return _Driver()

    stand_ins = {name: types.ModuleType(name) for name in ("appium", "appium.webdriver", "appium.options", "appium.options.ios")}
    stand_ins["appium.webdriver"].Remote = _remote
    stand_ins["appium"].webdriver = stand_ins["appium.webdriver"]
    stand_ins["appium.options.ios"].XCUITestOptions = _Options
    saved = {name: sys.modules.get(name) for name in stand_ins}
    sys.modules.update(stand_ins)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            exec(script, {"__name__": "boot_script_selftest"})
    finally:
        for name, module in saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
    return sent


def run_selftest() -> int:
    failures: list[str] = []

    def expect(cond: bool, msg: str) -> None:
        if not cond:
            failures.append(msg)

    # AC-OA3.2: one capability dict, and the provision probe still quits.
    fixture_target = {
        "platform": "ios",
        "device_name": "iPhone 16",
        "platform_version": "18.0",
        "udid": "SIM-UDID-1",
        "app_path": "/tmp/fixture/WordPress.app",
        "appium_url": "http://127.0.0.1:4723",
    }
    caps = xcuitest_session_capabilities(fixture_target, "/tmp/fixture/wda-derived")
    expect(caps.get("use_prebuilt_wda") is True, f"use_prebuilt_wda must be true, got {caps!r}")
    expect(caps.get("use_new_wda") is False, f"use_new_wda must be false, got {caps!r}")
    expect(caps.get("no_reset") is True, f"no_reset must be true, got {caps!r}")
    expect(caps.get("app") == fixture_target["app_path"], f"app path missing from capabilities, got {caps!r}")
    expect(caps.get("udid") == fixture_target["udid"], f"udid missing from capabilities, got {caps!r}")
    expect("quit" in inspect.getsource(_boot_ios_session), "provision probe must still quit the session")
    expect(
        "xcuitest_session_capabilities" in inspect.getsource(_boot_ios_session),
        "probe must be built from xcuitest_session_capabilities",
    )

    # AC-CN0.15 (spec ldatm-console, task CN17): the control port's address is this Mac's own, in the set and as sent.
    expect(caps.get("wda_binding_ip") == "127.0.0.1", f"wda_binding_ip must be 127.0.0.1, got {caps!r}")
    with tempfile.TemporaryDirectory() as td:
        probe_root = Path(td)
        stand_in_python = probe_root / "toolchains" / "appium-venv" / "bin" / "python"
        stand_in_python.parent.mkdir(parents=True)
        stand_in_python.write_text("", encoding="utf-8")
        probe_scripts: list[str] = []

        def capture_probe(argv, **_kwargs):
            probe_scripts.append(argv[-1])
            return subprocess.CompletedProcess(argv, 0, stdout='{"session_boot_s": 0.1, "session_id": "selftest-session"}\n', stderr="")

        saved_run = subprocess.run
        subprocess.run = capture_probe
        try:
            probe_info, probe_note = _boot_ios_session(probe_root, {"target": fixture_target})
        finally:
            subprocess.run = saved_run
        expect(probe_info is not None and len(probe_scripts) == 1, f"the provision probe must start one script, got {probe_note!r}")
        probe_sent = _selftest_sent_capabilities(probe_scripts[0]) if probe_scripts else {}
        expect(
            probe_sent.get("appium:wdaBindingIP") == "127.0.0.1",
            f"the provision probe must send appium:wdaBindingIP 127.0.0.1, got {probe_sent!r}",
        )
        expect(
            probe_sent.get("no_reset") is True and probe_sent.get("appium_url") == fixture_target["appium_url"],
            f"the provision probe must still send its other capabilities, got {probe_sent!r}",
        )

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        subj = root / "subjects"
        (subj / "corpora" / "ui-tests").mkdir(parents=True)
        (subj / "binaries" / "ios" / "WordPress.app").mkdir(parents=True)
        (subj / "wordpress-localhost").mkdir(parents=True)
        prose = subj / "corpora" / "ui-tests" / "gallery-block.md"
        prose.write_text("# Add a Gallery Block\n1. Tap +\n", encoding="utf-8")
        env_file = subj / "wordpress-localhost" / ".env"
        SECRET_OLD = "old_super_secret_991"
        SECRET_NEW = "new_rotated_secret_774"
        env_file.write_text(f"WP_ADMIN_USER=admin\nWP_ADMIN_PASS={SECRET_OLD}\n", encoding="utf-8")

        run_dir = subj / "runs" / "run-test-01"
        # 1. Preflight
        rc = main(
            [
                "preflight",
                "--subjects-root",
                str(subj),
                "--run-dir",
                str(run_dir),
                "--profile",
                "single",
            ]
        )
        expect(rc == 0 and (run_dir / "preflight.json").is_file(), "preflight failed to write preflight.json")
        expect(SECRET_OLD not in (run_dir / "preflight.json").read_text(encoding="utf-8"), "secret leaked into preflight.json")

        # 2. AC-1.1: provision before approval MUST fail
        rc_early = main(["provision", "--run-dir", str(run_dir), "--subjects-root", str(subj), "--skip-boot"])
        expect(rc_early != 0, "AC-1.1 violated: provision succeeded before HITL approval")

        # 3. Serve HTML on ephemeral port: verify GET /, CSRF enforcement, and valid POST /submit
        httpd, token = make_server(run_dir, 0)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3) as resp:
                body = resp.read().decode("utf-8")
                expect(resp.status == 200, "GET / did not return 200")
                expect('name="csrf_token"' in body and token in body, "CSRF token not embedded in GET / HTML (AC-0.3)")
                expect(SECRET_OLD not in body, "existing .env secret leaked into HTML DOM")
                expect('value="single" checked' in body, "CQ1 violated: single profile not preselected")
                expect(
                    '<select name="on_subject_unreachable"' in body,
                    "on_subject_unreachable is not a clickable control",
                )

            outside_env = root / "outside.env"
            outside_env.write_text("KEEP=1\n", encoding="utf-8")
            outside_payload = {
                "csrf_token": token,
                "test_path": str(prose),
                "platform": "ios",
                "app_path": str(subj / "binaries" / "ios" / "WordPress.app"),
                "device_name": "iPhone 16",
                "udid": "SIM-UDID-1",
                "platform_version": "18.0",
                "appium_url": "http://127.0.0.1:4723",
                "env_path": str(outside_env),
                "env_updates": {"KEEP": "replaced"},
                "run_profile": "single",
            }
            outside_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/submit",
                data=json.dumps(outside_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                urllib.request.urlopen(outside_req, timeout=3)
                expect(False, "env_path outside the subjects workspace was accepted")
            except urllib.error.HTTPError as e:
                expect(e.code == 400, f"expected 400 for outside env_path, got {e.code}")
            expect(outside_env.read_text(encoding="utf-8") == "KEEP=1\n", "rejected submit replaced an env file outside subjects")

            rejected_payload = {
                "csrf_token": token,
                "test_path": str(prose),
                "platform": "ios",
                "app_path": str(subj / "binaries" / "ios" / "WordPress.app"),
                "device_name": "iPhone 16",
                "udid": "SIM-UDID-1",
                "platform_version": "18.0",
                "appium_url": "http://127.0.0.1:4723",
                "env_path": str(env_file),
                "env_updates": {"WP_ADMIN_PASS": SECRET_NEW},
                "run_profile": "nope",
            }
            rejected_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/submit",
                data=json.dumps(rejected_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                urllib.request.urlopen(rejected_req, timeout=3)
                expect(False, "schema-invalid submit was accepted")
            except urllib.error.HTTPError as e:
                expect(e.code == 400, f"expected 400 for invalid run_profile, got {e.code}")
            expect(parse_env_file(env_file).get("WP_ADMIN_PASS") == SECRET_OLD, "rejected submit wrote .env before validation")

            # Bad CSRF -> 403
            bad_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/submit",
                data=json.dumps({"csrf_token": "wrong"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                urllib.request.urlopen(bad_req, timeout=3)
                expect(False, "AC-0.3 violated: bad CSRF token was accepted")
            except urllib.error.HTTPError as e:
                expect(e.code == 403, f"expected 403 on bad CSRF, got {e.code}")

            # Valid POST /submit updating .env secret + waking wait
            good_payload = {
                "csrf_token": token,
                "test_path": str(prose),
                "platform": "ios",
                "app_path": str(subj / "binaries" / "ios" / "WordPress.app"),
                "device_name": "iPhone 16",
                "udid": "SIM-UDID-1",
                "platform_version": "18.0",
                "appium_url": "http://127.0.0.1:4723",
                "env_path": str(env_file),
                "keys_present": ["WP_ADMIN_USER", "WP_ADMIN_PASS"],
                "env_updates": {"WP_ADMIN_PASS": SECRET_NEW},
                "run_profile": "single",
                "want_resolve_walkthrough": False,
            }
            good_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/submit",
                data=json.dumps(good_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(good_req, timeout=3) as resp2:
                expect(resp2.status == 200, "valid POST /submit failed")
        finally:
            httpd.shutdown()
            httpd.server_close()

        # 4. Verify wait returns 0 immediately, .env is mode 0600 with new secret, and intake.json has zero secrets
        rc_wait = main(["wait", "--run-dir", str(run_dir), "--timeout", "2"])
        expect(rc_wait == 0, "wait failed after valid POST /submit")
        mode = stat.S_IMODE(env_file.stat().st_mode)
        expect(mode == 0o600, f"AC-1.5 violated: .env mode is {oct(mode)}, expected 0o600")
        expect(parse_env_file(env_file).get("WP_ADMIN_PASS") == SECRET_NEW, ".env secret was not updated on disk")
        intake_raw = (run_dir / "intake.json").read_text(encoding="utf-8")
        expect(SECRET_NEW not in intake_raw and SECRET_OLD not in intake_raw, "AC-1.5 violated: secret leaked into intake.json")
        expect((run_dir / INTAKE_APPROVED_NAME).read_text(encoding="utf-8").strip()
               == approved_intake_sha256(json.loads(intake_raw)),
               "AC-IB6.1 R5: the Glance submit records the approved intake's sha256")
        expect(validate_payload("intake", json.loads(intake_raw)) == [], "intake.json failed schema validation")

        # Re-preflight must not let wait treat the previous intake.json as a new approval.
        expect(main(["preflight", "--subjects-root", str(subj), "--run-dir", str(run_dir), "--profile", "single"]) == 0, "re-preflight failed")
        expect(not (run_dir / "intake.json").is_file(), "re-preflight left the previous intake.json in place")
        expect(main(["wait", "--run-dir", str(run_dir), "--timeout", "0.4"]) != 0, "wait treated a stale intake.json as approval")

        # 5. apply-json requires the Glance CSRF token (AC-0.3 / AC-1.2)
        run_dir_2 = subj / "runs" / "run-test-02"
        main(["preflight", "--subjects-root", str(subj), "--run-dir", str(run_dir_2), "--platform", "android"])
        httpd2, token2 = make_server(run_dir_2, 0)
        httpd2.server_close()
        fallback = {
            "test_path": str(prose),
            "platform": "android",
            "app_path": str(subj / "binaries" / "ios" / "WordPress.app"),
            "device_name": "Pixel_8",
            "udid": "emulator-5554",
            "platform_version": "15",
            "appium_url": "http://127.0.0.1:4723",
            "env_path": str(env_file),
            "keys_present": ["WP_ADMIN_USER", "WP_ADMIN_PASS"],
            "run_profile": "single",
        }
        forged = dict(fallback)
        forged["csrf_token"] = "forged-token"
        expect(
            main(["apply-json", "--run-dir", str(run_dir_2), "--json", json.dumps(forged)]) != 0,
            "apply-json approved a run without the Glance CSRF token",
        )
        expect(not (run_dir_2 / "intake.json").is_file(), "forged apply-json wrote intake.json")
        fallback["csrf_token"] = token2
        expect(
            main(["apply-json", "--run-dir", str(run_dir_2), "--json", json.dumps(fallback)]) == 0,
            "apply-json with the Glance token failed",
        )

        driver_pkg = (
            subj / "toolchains" / "appium" / "home" / "node_modules" / "appium-uiautomator2-driver" / "package.json"
        )
        driver_pkg.parent.mkdir(parents=True)
        driver_pkg.write_text('{"name":"appium-uiautomator2-driver","version":"8.7.3"}\n', encoding="utf-8")
        expect(
            main(["provision", "--run-dir", str(run_dir_2), "--subjects-root", str(subj), "--skip-boot"]) == 0,
            "android provision failed when the driver package was present",
        )
        m2 = json.loads((run_dir_2 / "intake.json").read_text(encoding="utf-8"))
        expect(
            m2["provision"]["status"] == "deferred_android",
            f"installed Android driver fell through to iOS provision: {m2['provision']}",
        )
        # AC-H6.1: the android branch must return BEFORE the iOS boot probe even
        # without --skip-boot (the driver-present path never runs XCUITest).
        expect(
            main(["provision", "--run-dir", str(run_dir_2), "--subjects-root", str(subj)]) == 0,
            "android provision (no --skip-boot) did not return deferred_android before the iOS boot probe",
        )
        expect(
            json.loads((run_dir_2 / "intake.json").read_text(encoding="utf-8"))["provision"]["status"] == "deferred_android",
            "android provision without --skip-boot did not record deferred_android",
        )

        # AC-H4.1: a schema-valid intake.json that is NOT bound to this run's served
        # Glance token (written directly, bypassing the gate) MUST be refused by provision.
        run_dir_forge = subj / "runs" / "run-forge"
        main(["preflight", "--subjects-root", str(subj), "--run-dir", str(run_dir_forge), "--platform", "android"])
        forged_manifest = json.loads((run_dir_2 / "intake.json").read_text(encoding="utf-8"))
        forged_manifest["run_id"] = "run-forge"
        forged_manifest["approval"].pop("gate_token_sha256", None)  # strip any binding
        (run_dir_forge / "intake.json").write_text(json.dumps(forged_manifest, indent=2) + "\n", encoding="utf-8")
        expect(
            main(["provision", "--run-dir", str(run_dir_forge), "--subjects-root", str(subj), "--skip-boot"]) != 0,
            "AC-H4.1: provision accepted an intake.json not bound to the served Glance token",
        )
        # AC-H4.1 / AC-H3.3: verify_gate_token binds to the served one-time token.
        served = (run_dir_2 / GLANCE_TOKEN_NAME).read_text(encoding="utf-8").strip()
        expect(verify_gate_token(run_dir_2, served), "verify_gate_token rejected the token it issued")
        expect(not verify_gate_token(run_dir_2, "forged-token"), "verify_gate_token accepted a forged token")
        expect(not verify_gate_token(run_dir_forge, served), "verify_gate_token accepted a token from another run's form")

        # Missing Appium interpreter must record failed, not leave pending (AC-1.3).
        run_dir_3 = subj / "runs" / "run-test-03"
        main(["preflight", "--subjects-root", str(subj), "--run-dir", str(run_dir_3), "--platform", "ios"])
        httpd3, token3 = make_server(run_dir_3, 0)
        httpd3.server_close()
        ios_fallback = dict(fallback)
        ios_fallback["platform"] = "ios"
        ios_fallback["csrf_token"] = token3
        ios_fallback["device_name"] = "iPhone 16"
        expect(main(["apply-json", "--run-dir", str(run_dir_3), "--json", json.dumps(ios_fallback)]) == 0, "ios apply-json failed")

        class _StatusHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: object) -> None:
                return

            def do_GET(self) -> None:
                raw = b'{"value":{"ready":true}}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        status_httpd = http.server.HTTPServer(("127.0.0.1", 0), _StatusHandler)
        status_port = status_httpd.server_address[1]
        status_thread = threading.Thread(target=status_httpd.serve_forever, daemon=True)
        status_thread.start()
        try:
            ios_manifest = json.loads((run_dir_3 / "intake.json").read_text(encoding="utf-8"))
            ios_manifest["target"]["appium_url"] = f"http://127.0.0.1:{status_port}"
            (run_dir_3 / "intake.json").write_text(json.dumps(ios_manifest, indent=2) + "\n", encoding="utf-8")
            try:
                rc_missing = main(["provision", "--run-dir", str(run_dir_3), "--subjects-root", str(subj)])
            except OSError as exc:
                rc_missing = 99
                expect(False, f"missing interpreter raised {type(exc).__name__} before recording failed")
            missing_manifest = json.loads((run_dir_3 / "intake.json").read_text(encoding="utf-8"))
            expect(rc_missing != 0, "missing Appium interpreter exited 0")
            expect(
                missing_manifest["provision"]["status"] == "failed",
                f"missing interpreter left provision {missing_manifest['provision']['status']}",
            )

            ios_manifest = json.loads((run_dir_3 / "intake.json").read_text(encoding="utf-8"))
            ios_manifest["provision"]["status"] = "pending"
            ios_manifest["policies"]["on_subject_unreachable"] = "ask"
            (run_dir_3 / "intake.json").write_text(json.dumps(ios_manifest, indent=2) + "\n", encoding="utf-8")
            holder: dict = {}

            def _ask_provision() -> None:
                holder["rc"] = main(["provision", "--run-dir", str(run_dir_3), "--subjects-root", str(subj)])

            ask_thread = threading.Thread(target=_ask_provision)
            ask_thread.start()
            choice_path = run_dir_3 / "unreachable-choice.json"
            deadline = time.monotonic() + 2.0
            choice_info = None
            while time.monotonic() < deadline:
                if choice_path.is_file():
                    choice_info = json.loads(choice_path.read_text(encoding="utf-8"))
                    break
                time.sleep(0.05)
            expect(choice_info is not None, "ask policy did not offer a one-click choice")
            if choice_info is not None:
                with urllib.request.urlopen(choice_info["url"], timeout=3) as choice_page:
                    choice_html = choice_page.read().decode("utf-8")
                marker = 'name="csrf_token" value="'
                start = choice_html.find(marker)
                token_match = None
                if start >= 0:
                    rest = choice_html[start + len(marker):]
                    token_match = rest.split('"', 1)[0]
                expect(bool(token_match), "unreachable choice page has no CSRF token")
                if token_match:
                    stop_req = urllib.request.Request(
                        choice_info["url"],
                        data=json.dumps({"csrf_token": token_match, "choice": "stop"}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(stop_req, timeout=3) as stop_resp:
                        expect(stop_resp.status == 200, "stop choice was rejected")
            ask_thread.join(timeout=5)
            asked = json.loads((run_dir_3 / "intake.json").read_text(encoding="utf-8"))
            expect(holder.get("rc") == 2, f"ask/stop provision returned {holder.get('rc')}")
            expect(asked["provision"]["status"] == "failed", f"ask/stop left status {asked['provision']['status']}")
        finally:
            status_httpd.shutdown()
            status_httpd.server_close()

        # AC-MB2 — build identity, reset-script hash, skill-tree stamp.
        import contextlib
        import io
        import plistlib

        def load_intake(rd: Path) -> dict:
            return json.loads((rd / "intake.json").read_text(encoding="utf-8"))

        def approve_ios(name: str, app_path: Path, reset_script) -> Path:
            rd = subj / "runs" / name
            expect(
                main(["preflight", "--subjects-root", str(subj), "--run-dir", str(rd), "--platform", "ios"]) == 0,
                f"preflight failed for {name}",
            )
            httpd_i, token_i = make_server(rd, 0)
            httpd_i.server_close()
            payload = {
                "csrf_token": token_i,
                "test_path": str(prose),
                "platform": "ios",
                "app_path": str(app_path),
                "device_name": "iPhone 16",
                "udid": "SIM-UDID-1",
                "platform_version": "18.0",
                "appium_url": "http://127.0.0.1:4723",
                "env_path": str(env_file),
                "keys_present": ["WP_ADMIN_USER", "WP_ADMIN_PASS"],
                "run_profile": "single",
                "reset_script": reset_script,
            }
            expect(
                main(["apply-json", "--run-dir", str(rd), "--json", json.dumps(payload)]) == 0,
                f"apply-json failed for {name}",
            )
            expect((rd / INTAKE_APPROVED_NAME).read_text(encoding="utf-8").strip()
                   == approved_intake_sha256(load_intake(rd)),
                   f"AC-IB6.1 R5: apply-json records the approved intake's sha256 for {name}")
            return rd

        def provision(rd: Path, *extra: str) -> tuple[int, str]:
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                rc = main(["provision", "--run-dir", str(rd), "--subjects-root", str(subj), *extra])
            return rc, buf.getvalue()

        app = root / "Fixture.app"
        (app / "Payload").mkdir(parents=True)
        (app / "Frameworks" / "X.framework" / "_CodeSignature").mkdir(parents=True)
        icon = app / "Payload" / "icon.png"
        icon.write_bytes(b"icon-v1")
        signature = app / "Frameworks" / "X.framework" / "_CodeSignature" / "CodeResources"
        signature.write_bytes(b"signature-v1")
        link = app / "Payload" / "alias.txt"
        link.symlink_to("original-target")
        info = {
            "CFBundleIdentifier": "org.example.fixture",
            "CFBundleShortVersionString": "25.4.2",
            "CFBundleVersion": "100",
        }
        with (app / "Info.plist").open("wb") as fh:
            plistlib.dump(info, fh, fmt=plistlib.FMT_XML)
        reset_file = root / "reset-state.sh"
        reset_file.write_bytes(b"#!/bin/sh\necho reset-fixture\n")
        reset_sha = hashlib.sha256(reset_file.read_bytes()).hexdigest()

        id_run = approve_ios("run-identity", app, str(reset_file))
        rc_id, err_id = provision(id_run, "--skip-boot")
        ident = load_intake(id_run)
        build = ident.get("target", {}).get("build")
        expect(
            rc_id == 0
            and isinstance(build, dict)
            and build.get("identity_status") == "ok"
            and build.get("bundle_id") == "org.example.fixture"
            and build.get("version") == "25.4.2"
            and build.get("build_number") == "100"
            and build.get("hash_method") == "sorted-tree-v1"
            and isinstance(build.get("tree_sha256"), str)
            and len(build.get("tree_sha256")) == 64,
            f"AC-MB2.2: identity on a temporary .app must match the fixture plist, got rc={rc_id} build={build!r} err={err_id!r}",
        )
        tree_sha = build.get("tree_sha256") if isinstance(build, dict) else None
        rc_again, _ = provision(id_run, "--skip-boot")
        again = load_intake(id_run).get("target", {}).get("build") or {}
        expect(
            rc_again == 0 and again.get("tree_sha256") == tree_sha and tree_sha is not None,
            f"AC-MB2.2: hashing twice must be equal, got {again.get('tree_sha256')!r} vs {tree_sha!r}",
        )
        signature.write_bytes(b"signature-v2")
        provision(id_run, "--skip-boot")
        sig_build = load_intake(id_run).get("target", {}).get("build") or {}
        expect(
            tree_sha is not None and sig_build.get("tree_sha256") == tree_sha,
            f"AC-MB2.2: a change under Frameworks/X.framework/_CodeSignature/ must not change tree_sha256, got {sig_build.get('tree_sha256')!r}",
        )
        signature.write_bytes(b"signature-v1")
        icon.write_bytes(b"icon-v2")
        provision(id_run, "--skip-boot")
        byte_build = load_intake(id_run).get("target", {}).get("build") or {}
        expect(
            byte_build.get("tree_sha256") not in (None, tree_sha),
            f"AC-MB2.2: changing one byte must change tree_sha256, got {byte_build.get('tree_sha256')!r}",
        )
        icon.write_bytes(b"icon-v1")
        link.unlink()
        link.symlink_to("retargeted")
        provision(id_run, "--skip-boot")
        link_build = load_intake(id_run).get("target", {}).get("build") or {}
        expect(
            link_build.get("tree_sha256") not in (None, tree_sha),
            f"AC-MB2.2: retargeting a symlink must change tree_sha256, got {link_build.get('tree_sha256')!r}",
        )
        link.unlink()
        link.symlink_to("original-target")

        status_before = load_intake(id_run)["provision"]["status"]
        os.chmod(app / "Info.plist", 0)
        rc_bad, _ = provision(id_run, "--skip-boot")
        bad = load_intake(id_run)
        bad_build = bad.get("target", {}).get("build") or {}
        expect(
            rc_bad == 0
            and bad["provision"]["status"] == status_before
            and bad_build.get("identity_status") == "unavailable"
            and isinstance(bad_build.get("reason"), str)
            and bad_build.get("reason")
            and bad_build.get("bundle_id") is None
            and bad_build.get("version") is None
            and bad_build.get("build_number") is None
            and bad_build.get("tree_sha256") is None,
            f"AC-MB2.1: unreadable plist must be unavailable without changing provision status "
            f"(before {status_before!r}), got rc={rc_bad} status={bad['provision']['status']!r} build={bad_build!r}",
        )
        os.chmod(app / "Info.plist", 0o644)

        expect(
            load_intake(id_run)["provision"].get("reset_script_sha256") == reset_sha,
            f"AC-MB2.3: readable reset script sha mismatch, got {load_intake(id_run)['provision'].get('reset_script_sha256')!r}",
        )
        missing_reset = load_intake(id_run)
        missing_reset["target"]["reset_script"] = str(root / "no-such-reset.sh")
        (id_run / "intake.json").write_text(json.dumps(missing_reset, indent=2) + "\n", encoding="utf-8")
        rc_miss, _ = provision(id_run, "--skip-boot")
        missed = load_intake(id_run)["provision"]
        expect(
            rc_miss == 0 and "reset_script_sha256" in missed and missed["reset_script_sha256"] is None,
            f"AC-MB2.3: unreadable reset path must record null, got {missed.get('reset_script_sha256')!r} keys={list(missed)}",
        )
        null_reset = load_intake(id_run)
        null_reset["target"]["reset_script"] = None
        (id_run / "intake.json").write_text(json.dumps(null_reset, indent=2) + "\n", encoding="utf-8")
        rc_null, _ = provision(id_run, "--skip-boot")
        nulled = load_intake(id_run)["provision"]
        expect(
            rc_null == 0 and "reset_script_sha256" in nulled and nulled["reset_script_sha256"] is None,
            f"AC-MB2.3: null reset_script must record null, got {nulled.get('reset_script_sha256')!r} keys={list(nulled)}",
        )

        ready_run = approve_ios("run-ready-identity", app, str(reset_file))
        saved_listen = ensure_appium_listening
        saved_boot = _boot_ios_session
        globals()["ensure_appium_listening"] = lambda subjects_root, appium_url: True
        globals()["_boot_ios_session"] = lambda subjects_root, manifest: (
            {"session_boot_s": 1.25, "session_id": "sess-injected"},
            "",
        )
        try:
            rc_ready, err_ready = provision(ready_run)
        finally:
            globals()["ensure_appium_listening"] = saved_listen
            globals()["_boot_ios_session"] = saved_boot
        ready_manifest = load_intake(ready_run)
        ready_build = ready_manifest.get("target", {}).get("build") or {}
        expect((ready_run / INTAKE_APPROVED_NAME).read_text(encoding="utf-8").strip()
               == approved_intake_sha256(ready_manifest),
               "AC-IB6.1 R5: provision writes only its own keys, so the approved sha still matches")
        edited = json.loads(json.dumps(ready_manifest))
        edited["test_source"]["path"] = "/elsewhere/other.md"
        expect(approved_intake_sha256(edited) != approved_intake_sha256(ready_manifest),
               "AC-IB6.1 R5: an approved field edited after the Glance changes the sha")
        expect(
            rc_ready == 0
            and ready_manifest["provision"]["status"] == "ready"
            and ready_manifest["provision"].get("session_id") == "sess-injected"
            and ready_build.get("bundle_id") == "org.example.fixture"
            and ready_manifest["provision"].get("reset_script_sha256") == reset_sha
            and isinstance(ready_manifest["provision"].get("skill_tree"), dict),
            f"AC-MB2: ready path dropped identity keys, got rc={rc_ready} provision={ready_manifest.get('provision')!r} "
            f"build={ready_build!r} err={err_ready!r}",
        )

        for label, rd in (("deferred android", run_dir_2), ("failed boot", run_dir_3)):
            written = load_intake(rd)
            expect(
                isinstance(written.get("target", {}).get("build"), dict)
                and "reset_script_sha256" in written.get("provision", {})
                and isinstance(written.get("provision", {}).get("skill_tree"), dict),
                f"AC-MB2: {label} provision dropped identity keys, "
                f"target={list(written.get('target', {}))} provision={list(written.get('provision', {}))}",
            )

        git_env = dict(os.environ)
        git_env.update({
            "GIT_AUTHOR_NAME": "LDATm Test",
            "GIT_AUTHOR_EMAIL": "ldatm@example.com",
            "GIT_COMMITTER_NAME": "LDATm Test",
            "GIT_COMMITTER_EMAIL": "ldatm@example.com",
        })

        def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
            return subprocess.run(
                ["git", *args], cwd=repo, capture_output=True, text=True, env=git_env,
            )

        repo = root / "skill-repo"
        for rel in (
            "tooling/ldatm-skills-bundle/README.txt",
            ".claude/skills/ldatm-author/SKILL.md",
            ".cursor/skills/ldatm-author/SKILL.md",
        ):
            path = repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(rel + "\n", encoding="utf-8")
        stamp_fn = globals().get("skill_tree_stamp")
        expect(callable(stamp_fn), "AC-MB2.4: skill_tree_stamp is not defined")
        if callable(stamp_fn):
            expect(git(repo, "init").returncode == 0, "git init failed for the skill-tree fixture")
            expect(git(repo, "add", ".").returncode == 0, "git add failed for the skill-tree fixture")
            expect(git(repo, "commit", "-m", "init").returncode == 0, "git commit failed for the skill-tree fixture")
            head = git(repo, "rev-parse", "HEAD").stdout.strip()
            clean = stamp_fn(repo)
            expect(
                clean.get("dirty") is False and clean.get("head") == head and bool(head),
                f"AC-MB2.4: clean skill tree must be dirty false at HEAD, got {clean!r} head={head!r}",
            )
            tracked = repo / ".cursor" / "skills" / "ldatm-author" / "SKILL.md"
            tracked.write_text("modified\n", encoding="utf-8")
            modified = stamp_fn(repo)
            expect(
                modified.get("dirty") is True and modified.get("head") == head,
                f"AC-MB2.4: a modified tracked file must be dirty true, got {modified!r}",
            )
            expect(git(repo, "checkout", "--", ".").returncode == 0, "git checkout failed to restore the skill-tree fixture")
            untracked = repo / ".claude" / "skills" / "ldatm-author" / "UNTRACKED.txt"
            untracked.write_text("new\n", encoding="utf-8")
            dirty_untracked = stamp_fn(repo)
            expect(
                dirty_untracked.get("dirty") is True,
                f"AC-MB2.4: an untracked file must be dirty true, got {dirty_untracked!r}",
            )
            import shutil
            shutil.rmtree(repo / ".cursor" / "skills" / "ldatm-author")
            missing_path = stamp_fn(repo)
            expect(
                missing_path.get("head") is None and missing_path.get("dirty") is None,
                f"AC-MB2.4: a missing skill path must null both fields, got {missing_path!r}",
            )
            norepo = root / "not-a-repo"
            for rel in (
                "tooling/ldatm-skills-bundle/README.txt",
                ".claude/skills/ldatm-author/SKILL.md",
                ".cursor/skills/ldatm-author/SKILL.md",
            ):
                path = norepo / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("x\n", encoding="utf-8")
            absent = stamp_fn(norepo)
            expect(
                absent.get("head") is None and absent.get("dirty") is None,
                f"AC-MB2.4: no repository must null both fields, got {absent!r}",
            )

        preflight = json.loads((run_dir / "preflight.json").read_text(encoding="utf-8"))
        built = build_intake_manifest(
            preflight,
            {
                "test_path": str(prose),
                "platform": "ios",
                "app_path": str(subj / "binaries" / "ios" / "WordPress.app"),
                "device_name": "iPhone 16",
                "udid": "SIM-UDID-1",
                "platform_version": "18.0",
                "appium_url": "http://127.0.0.1:4723",
                "env_path": str(env_file),
                "run_profile": "single",
            },
            channel="http_post",
            gate_token="builder-token",
        )
        expect(
            "build" not in built["target"]
            and "reset_script_sha256" not in built["provision"]
            and "skill_tree" not in built["provision"]
            and validate_payload("intake", built) == [],
            f"AC-MB2: manifest builder intake must validate without the new keys, "
            f"errs={validate_payload('intake', built)} keys={list(built['provision'])} target={list(built['target'])}",
        )

        for label, rd, extra in (
            ("deferred android", run_dir_2, []),
            ("failed boot", run_dir_3, []),
            ("skip-boot identity", id_run, ["--skip-boot"]),
            ("ready identity", ready_run, []),
        ):
            # The failed-boot fixture left on_subject_unreachable=ask. Entry
            # validation is the claim here; do not serve the retry page.
            current = load_intake(rd)
            if current.get("policies", {}).get("on_subject_unreachable") == "ask":
                current["policies"]["on_subject_unreachable"] = "stop"
                (rd / "intake.json").write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
            rc2, err2 = provision(rd, *extra)
            written = load_intake(rd)
            errs = validate_payload("intake", written)
            expect(
                "invalid intake.json" not in err2 and errs == [],
                f"AC-MB2: second provision on {label} failed entry validation rc={rc2} errs={errs} err={err2!r}",
            )

        # AC-MB3 — readiness checks run inside provision, with no shell and no captured output.
        ready_root = subj / "readiness"
        ready_root.mkdir(parents=True, exist_ok=True)
        manifest_path = ready_root / "org.example.fixture.json"
        readiness_run = approve_ios("run-readiness", app, str(reset_file))

        def write_checks(checks: list) -> None:
            manifest_path.write_text(
                json.dumps({
                    "schema_version": "1.0",
                    "bundle_id": "org.example.fixture",
                    "checks": checks,
                }),
                encoding="utf-8",
            )

        def readiness_of(rd: Path) -> dict:
            return load_intake(rd).get("provision", {}).get("readiness") or {}

        env_out = root / "readiness-env.json"
        marker = "MARKER-NOT-IN-INTAKE"
        write_checks([{
            "id": "pass-env",
            "argv": [
                sys.executable, "-B", "-c",
                "import json, os, sys\n"
                f"open({str(env_out)!r}, 'w').write(json.dumps({{k: os.environ.get(k) for k in "
                "('LDATM_RUN_DIR', 'LDATM_SUBJECTS_ROOT', 'LDATM_TEST_PATH', 'LDATM_ENV_PATH')}))\n"
                f"sys.stdout.write({marker!r} + '\\n')\n"
                f"sys.stderr.write({marker!r} + '\\n')\n",
            ],
            "timeout_s": 5,
            "cause_on_fail": "environment",
        }])
        rc_pass, err_pass = provision(readiness_run, "--skip-boot")
        passed = load_intake(readiness_run)
        passed_ready = readiness_of(readiness_run)
        expect(
            rc_pass == 0
            and passed["provision"]["status"] == "ready"
            and passed_ready.get("status") == "passed",
            f"AC-MB3.4: a passing check must leave readiness passed and provision ready, "
            f"got rc={rc_pass} readiness={passed_ready!r} err={err_pass!r}",
        )
        expect(marker not in (readiness_run / "intake.json").read_text(encoding="utf-8"),
               "AC-MB3.5: check stdout or stderr was written to intake.json")
        if env_out.is_file():
            seen = json.loads(env_out.read_text(encoding="utf-8"))
            expect(
                Path(seen.get("LDATM_RUN_DIR") or "").resolve() == readiness_run.resolve()
                and Path(seen.get("LDATM_SUBJECTS_ROOT") or "").resolve() == subj.resolve()
                and Path(seen.get("LDATM_TEST_PATH") or "").resolve() == prose.resolve()
                and Path(seen.get("LDATM_ENV_PATH") or "").resolve() == env_file.resolve(),
                f"AC-MB3.4: child env must carry the run paths, got {seen!r}",
            )
        else:
            expect(False, "AC-MB3.4: passing check did not run, so the child env was not observed")

        next_side = root / "next-check-ran"
        write_checks([
            {
                "id": "short",
                "argv": [sys.executable, "-B", "-c", "import sys; sys.exit(3)"],
                "timeout_s": 5,
                "cause_on_fail": "data",
            },
            {
                "id": "next",
                "argv": [sys.executable, "-B", "-c", f"open({str(next_side)!r}, 'w').write('ran')"],
                "timeout_s": 5,
                "cause_on_fail": "app",
            },
        ])
        asked = load_intake(readiness_run)
        asked["policies"]["on_subject_unreachable"] = "ask"
        (readiness_run / "intake.json").write_text(json.dumps(asked), encoding="utf-8")
        rc_fail, err_fail = provision(readiness_run, "--skip-boot")
        failed = load_intake(readiness_run)
        failed_ready = readiness_of(readiness_run)
        failed_checks = failed_ready.get("checks") or []
        expect(
            rc_fail != 0
            and failed["provision"]["status"] == "failed"
            and failed_ready.get("status") == "failed"
            and any(c.get("id") == "short" and c.get("exit_code") == 3 and c.get("cause_on_fail") == "data"
                    for c in failed_checks)
            and not any(c.get("id") == "next" and c.get("exit_code") not in (None,) for c in failed_checks)
            and not next_side.exists()
            and not (readiness_run / "unreachable-choice.json").exists(),
            f"AC-MB3.1: exit 3 / data must fail, name the check, skip the next check, and not serve retry, "
            f"got rc={rc_fail} status={failed['provision']['status']!r} readiness={failed_ready!r} err={err_fail!r}",
        )
        stopped = load_intake(readiness_run)
        stopped["policies"]["on_subject_unreachable"] = "stop"
        (readiness_run / "intake.json").write_text(json.dumps(stopped), encoding="utf-8")

        write_checks([{
            "id": "sleeper",
            "argv": [sys.executable, "-B", "-c", "import time; time.sleep(30)"],
            "timeout_s": 0.4,
            "cause_on_fail": "infra",
        }])
        rc_time, _ = provision(readiness_run, "--skip-boot")
        timed = readiness_of(readiness_run)
        timed_checks = timed.get("checks") or []
        expect(
            rc_time != 0
            and timed.get("status") == "failed"
            and any(c.get("id") == "sleeper" and c.get("timed_out") is True for c in timed_checks),
            f"AC-MB3.1: a sleeping check must time out, got rc={rc_time} readiness={timed!r}",
        )

        if manifest_path.exists():
            manifest_path.unlink()
        plain = load_intake(readiness_run)
        plain["policies"]["on_subject_unreachable"] = "stop"
        plain["provision"]["status"] = "pending"
        (readiness_run / "intake.json").write_text(json.dumps(plain), encoding="utf-8")
        rc_none, _ = provision(readiness_run, "--skip-boot")
        none_ready = readiness_of(readiness_run)
        none_manifest = load_intake(readiness_run)
        expect(
            rc_none == 0
            and none_manifest["provision"]["status"] == "ready"
            and none_ready.get("status") == "not_configured"
            and none_ready.get("status") != "passed",
            f"AC-MB3.3: no manifest must be not_configured and still ready, got rc={rc_none} readiness={none_ready!r}",
        )

        manifest_path.write_text("{", encoding="utf-8")
        rc_bad_json, _ = provision(readiness_run, "--skip-boot")
        bad_json = readiness_of(readiness_run)
        expect(
            rc_bad_json != 0
            and load_intake(readiness_run)["provision"]["status"] == "failed"
            and bad_json.get("status") == "invalid"
            and not bad_json.get("checks"),
            f"AC-MB3.2: malformed JSON must be invalid with no check run, got rc={rc_bad_json} readiness={bad_json!r}",
        )
        secret_side = root / "secret-check-ran"
        write_checks([{
            "id": "leaky",
            "argv": [
                sys.executable, "-B", "-c", f"open({str(secret_side)!r}, 'w').write('ran')",
                "password: hunter2",
            ],
            "timeout_s": 5,
            "cause_on_fail": "data",
        }])
        rc_secret, _ = provision(readiness_run, "--skip-boot")
        secret_ready = readiness_of(readiness_run)
        expect(
            rc_secret != 0
            and secret_ready.get("status") == "invalid"
            and not secret_ready.get("checks")
            and not secret_side.exists(),
            f"AC-MB3.2: a secret-like argv item must be invalid and run no check, got rc={rc_secret} readiness={secret_ready!r}",
        )

        glob_side = root / "glob-check-ran"
        write_checks([{
            "id": "scoped",
            "argv": [sys.executable, "-B", "-c", f"open({str(glob_side)!r}, 'w').write('ran')"],
            "timeout_s": 5,
            "cause_on_fail": "app",
            "applies_to": ["no-such-*.md"],
        }])
        rc_glob, _ = provision(readiness_run, "--skip-boot")
        glob_ready = readiness_of(readiness_run)
        glob_checks = glob_ready.get("checks") or []
        expect(
            rc_glob == 0
            and glob_ready.get("status") == "passed"
            and any(c.get("id") == "scoped" and c.get("applicable") is False for c in glob_checks)
            and not glob_side.exists(),
            f"AC-MB3.4: an applies_to glob that does not match must record applicable false and not run, "
            f"got rc={rc_glob} readiness={glob_ready!r}",
        )

        write_checks([{
            "id": "pause",
            "argv": [sys.executable, "-B", "-c", "import time; time.sleep(2)"],
            "timeout_s": 10,
            "cause_on_fail": "environment",
        }])
        pause_start = datetime.now(timezone.utc).replace(microsecond=0)
        rc_pause, _ = provision(readiness_run, "--skip-boot")
        pause_finished = datetime.fromisoformat(
            load_intake(readiness_run)["finished_at"].replace("Z", "+00:00")
        )
        expect(
            rc_pause == 0
            and (pause_finished - pause_start).total_seconds() >= 2,
            f"AC-MB3.7: --skip-boot finished_at must be at least 2s after provision start, "
            f"start={pause_start.isoformat()} finished={pause_finished.isoformat()} rc={rc_pause}",
        )
        boot_run = approve_ios("run-readiness-boot", app, str(reset_file))
        saved_listen = ensure_appium_listening
        saved_boot = _boot_ios_session
        globals()["ensure_appium_listening"] = lambda subjects_root, appium_url: True
        globals()["_boot_ios_session"] = lambda subjects_root, manifest: (
            {"session_boot_s": 0.2, "session_id": "sess-readiness"},
            "",
        )
        boot_start = datetime.now(timezone.utc).replace(microsecond=0)
        try:
            rc_boot, err_boot = provision(boot_run)
        finally:
            globals()["ensure_appium_listening"] = saved_listen
            globals()["_boot_ios_session"] = saved_boot
        boot_manifest = load_intake(boot_run)
        boot_finished = datetime.fromisoformat(boot_manifest["finished_at"].replace("Z", "+00:00"))
        expect(
            rc_boot == 0
            and boot_manifest["provision"]["status"] == "ready"
            and readiness_of(boot_run).get("status") == "passed"
            and (boot_finished - boot_start).total_seconds() >= 2,
            f"AC-MB3.7: the booted ready path must stamp finished_at after the check, "
            f"rc={rc_boot} status={boot_manifest['provision']['status']!r} "
            f"readiness={readiness_of(boot_run)!r} "
            f"start={boot_start.isoformat()} finished={boot_finished.isoformat()} err={err_boot!r}",
        )
        write_checks([{
            "id": "again",
            "argv": [sys.executable, "-B", "-c", "import sys; sys.exit(0)"],
            "timeout_s": 5,
            "cause_on_fail": "environment",
        }])
        for label, rd, extra in (
            ("readiness skip-boot", readiness_run, ["--skip-boot"]),
            ("readiness boot", boot_run, []),
        ):
            globals()["ensure_appium_listening"] = lambda subjects_root, appium_url: True
            globals()["_boot_ios_session"] = lambda subjects_root, manifest: (
                {"session_boot_s": 0.2, "session_id": "sess-readiness"},
                "",
            )
            try:
                rc_again, err_again = provision(rd, *extra)
            finally:
                globals()["ensure_appium_listening"] = saved_listen
                globals()["_boot_ios_session"] = saved_boot
            again_errs = validate_payload("intake", load_intake(rd))
            expect(
                "invalid intake.json" not in err_again and again_errs == [],
                f"AC-MB3: second provision on {label} failed entry validation rc={rc_again} "
                f"errs={again_errs} err={err_again!r}",
            )

    if failures:
        for f in failures:
            print(f"[FAIL] {f}")
        print(f"selftest: FAIL ({len(failures)} failures)")
        return 2
    print("selftest: PASS (all intake_form HTTP, CSRF, .env 0600, order & Android checks green)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_pre = sub.add_parser("preflight")
    p_pre.add_argument("--subjects-root", default=str(DEFAULT_SUBJECTS))
    p_pre.add_argument("--runs-dir", default=None)
    p_pre.add_argument("--run-dir", default=None)
    p_pre.add_argument("--run-id", default=None)
    p_pre.add_argument("--test", default=None)
    p_pre.add_argument("--platform", choices=["ios", "android"], default="ios")
    p_pre.add_argument("--app", default=None)
    p_pre.add_argument("--env", default=None)
    p_pre.add_argument("--appium-url", default="http://127.0.0.1:4723")
    p_pre.add_argument("--profile", choices=["single", "rehearsal"], default="single")

    p_srv = sub.add_parser("serve")
    p_srv.add_argument("--run-dir", default=None)
    p_srv.add_argument("--subjects-root", default=str(DEFAULT_SUBJECTS))
    p_srv.add_argument("--port", type=int, default=None)

    p_st = sub.add_parser("start")
    p_st.add_argument("--run-dir", default=None)
    p_st.add_argument("--subjects-root", default=str(DEFAULT_SUBJECTS))
    p_st.add_argument("--open-os-browser", action="store_true")

    p_wt = sub.add_parser("wait")
    p_wt.add_argument("--run-dir", default=None)
    p_wt.add_argument("--subjects-root", default=str(DEFAULT_SUBJECTS))
    p_wt.add_argument("--timeout", type=float, default=900.0)

    p_aj = sub.add_parser("apply-json")
    p_aj.add_argument("--run-dir", default=None)
    p_aj.add_argument("--subjects-root", default=str(DEFAULT_SUBJECTS))
    p_aj.add_argument("--json", required=True)

    p_pr = sub.add_parser("provision")
    p_pr.add_argument("--run-dir", default=None)
    p_pr.add_argument("--subjects-root", default=str(DEFAULT_SUBJECTS))
    p_pr.add_argument("--skip-boot", action="store_true")

    sub.add_parser("selftest")

    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return run_selftest()
    if args.cmd == "preflight":
        return cmd_preflight(args)
    if args.cmd == "serve":
        return cmd_serve(args)
    if args.cmd == "start":
        return cmd_start(args)
    if args.cmd == "wait":
        return cmd_wait(args)
    if args.cmd == "apply-json":
        return cmd_apply_json(args)
    if args.cmd == "provision":
        return cmd_provision(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
