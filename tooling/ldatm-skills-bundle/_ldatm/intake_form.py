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
import html
import http.server
import json
import os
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
from datetime import datetime, timezone
from pathlib import Path

from schema_check import validate_payload

DEFAULT_SUBJECTS = Path.home() / "Documents" / "LDATm-subjects"
PIN_EXPECTATIONS = {
    "appium": "3.9.0",
    "xcuitest": "12.12.4",
    "Appium-Python-Client": "6.1.6",
}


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
    """Merge non-empty updates into env_path and chmod 0600 (AC-1.5)."""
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
    lines = [f"{k}={v}" for k, v in existing.items()]
    env_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    os.chmod(env_path, stat.S_IRUSR | stat.S_IWUSR)
    return list(existing.keys())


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
      <input type="hidden" name="on_subject_unreachable" value="{html.escape(d['on_subject_unreachable'])}">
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
  delete payload.csrf_token;
  const text = JSON.stringify(payload, null, 2);
  await navigator.clipboard.writeText(text);
  document.getElementById('status').textContent = 'Copied redacted intake JSON to clipboard — paste it into chat.';
}}
</script>
</body>
</html>"""


def build_intake_manifest(preflight: dict, sub: dict, channel: str) -> dict:
    env_path = Path(sub["env_path"]).expanduser()
    env_updates = sub.get("env_updates") or {}
    if env_updates or not env_path.is_file():
        keys_present = write_env_mode600(env_path, env_updates)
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
    errs = validate_payload("intake", manifest)
    if errs:
        raise ValueError("; ".join(errs))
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
                manifest = build_intake_manifest(preflight, sub, channel="http_post")
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
                return
            tmp = run_dir / "intake.json.tmp"
            tmp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            tmp.replace(run_dir / "intake.json")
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
    manifest = build_intake_manifest(preflight, sub, channel="chat_json_paste")
    intake_path = run_dir / "intake.json"
    intake_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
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

    subjects_root = Path(args.subjects_root).expanduser().resolve() if args.subjects_root else DEFAULT_SUBJECTS
    platform = manifest["target"]["platform"]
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
        if not uia_pkg.is_file():
            manifest["provision"] = {
                "status": "deferred_android",
                "pins_verified": False,
                "pin_deviations": ["appium-uiautomator2-driver@8.7.3 deferred in Phase 1"],
                "session_boot_s": None,
                "session_id": None,
                "notes": "Android schema validated; UiAutomator2 install deferred per Phase-1 scope.",
            }
            intake_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(manifest["provision"]))
            return 0

    pins_ok, deviations = check_ios_pins(subjects_root)
    if args.skip_boot:
        manifest["provision"] = {
            "status": "ready",
            "pins_verified": pins_ok,
            "pin_deviations": deviations,
            "session_boot_s": 0.0,
            "session_id": "skipped-boot-check",
            "notes": "Pin check completed (--skip-boot).",
        }
        intake_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(manifest["provision"]))
        return 0

    if not ensure_appium_listening(subjects_root, manifest["target"]["appium_url"]):
        manifest["provision"] = {
            "status": "failed",
            "pins_verified": pins_ok,
            "pin_deviations": deviations,
            "session_boot_s": None,
            "session_id": None,
            "notes": "Appium server unreachable at " + manifest["target"]["appium_url"],
        }
        intake_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        sys.stderr.write("ERROR (AC-1.3): Appium server unreachable\n")
        return 2

    venv_py = subjects_root / "toolchains" / "appium-venv" / "bin" / "python"
    wda_derived = subjects_root / "toolchains" / "appium" / "wda-derived"
    boot_probe = f"""
import json, time
from appium import webdriver
from appium.options.ios import XCUITestOptions
opts = XCUITestOptions()
opts.platform_name = "iOS"
opts.automation_name = "XCUITest"
opts.device_name = {manifest['target']['device_name']!r}
opts.platform_version = {manifest['target']['platform_version']!r}
if {manifest['target']['udid']!r}:
    opts.udid = {manifest['target']['udid']!r}
opts.app = {manifest['target']['app_path']!r}
opts.derived_data_path = {str(wda_derived)!r}
opts.use_prebuilt_wda = True
opts.use_new_wda = False
opts.no_reset = True
t0 = time.perf_counter()
drv = webdriver.Remote({manifest['target']['appium_url']!r}, options=opts)
dt = round(time.perf_counter() - t0, 3)
sid = drv.session_id
drv.quit()
print(json.dumps({{"session_boot_s": dt, "session_id": sid}}))
"""
    proc = subprocess.run([str(venv_py), "-B", "-c", boot_probe], capture_output=True, text=True, timeout=240)
    if proc.returncode != 0:
        manifest["provision"] = {
            "status": "failed",
            "pins_verified": pins_ok,
            "pin_deviations": deviations,
            "session_boot_s": None,
            "session_id": None,
            "notes": (proc.stderr or proc.stdout).strip()[:300],
        }
        intake_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        sys.stderr.write(f"ERROR (AC-1.3): session boot failed: {manifest['provision']['notes']}\n")
        return 2

    boot_info = json.loads(proc.stdout.strip().splitlines()[-1])
    manifest["provision"] = {
        "status": "ready",
        "pins_verified": pins_ok,
        "pin_deviations": deviations,
        "session_boot_s": boot_info["session_boot_s"],
        "session_id": boot_info["session_id"],
        "notes": "Warm prebuilt-WDA session verified and quit cleanly.",
    }
    manifest["finished_at"] = utc_now()
    manifest["duration_s"] = iso_diff_s(manifest["started_at"], manifest["finished_at"])
    intake_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest["provision"]))
    return 0


def run_selftest() -> int:
    failures: list[str] = []

    def expect(cond: bool, msg: str) -> None:
        if not cond:
            failures.append(msg)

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
        expect(validate_payload("intake", json.loads(intake_raw)) == [], "intake.json failed schema validation")

        # 5. Verify apply-json fallback & android deferred status (AC-1.2, AC-1.6)
        run_dir_2 = subj / "runs" / "run-test-02"
        main(["preflight", "--subjects-root", str(subj), "--run-dir", str(run_dir_2), "--platform", "android"])
        fallback_json = json.dumps(
            {
                "test_path": str(prose),
                "platform": "android",
                "app_path": "/tmp/WordPress.apk",
                "device_name": "Pixel_8",
                "udid": "emulator-5554",
                "platform_version": "15",
                "appium_url": "http://127.0.0.1:4723",
                "env_path": str(env_file),
                "keys_present": ["WP_ADMIN_USER", "WP_ADMIN_PASS"],
                "run_profile": "single",
            }
        )
        expect(main(["apply-json", "--run-dir", str(run_dir_2), "--json", fallback_json]) == 0, "apply-json fallback failed")
        expect(
            main(["provision", "--run-dir", str(run_dir_2), "--subjects-root", str(subj), "--skip-boot"]) == 0,
            "android deferred provision failed",
        )
        m2 = json.loads((run_dir_2 / "intake.json").read_text(encoding="utf-8"))
        expect(m2["provision"]["status"] == "deferred_android", "AC-1.6 violated: android status != deferred_android")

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
