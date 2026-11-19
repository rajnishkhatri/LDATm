---
name: ldatm-intake
type: skill
description: >-
  LDATm Stage 1 — Intake (Preflight + Internal-Browser 1-Click Glance Gate +
  Device Provisioning). Scans the subjects workspace to prefill test prose, app
  binary, simulator, .env keys, and run policy; opens the HTML Glance Form in
  Cursor's or Claude's internal browser; blocks with zero LLM calls until the
  human clicks Approve; then verifies pins and boots a warm Appium session.
---

# LDATm Stage 1 — Intake (`ldatm-intake`)

> **Workspace binding.** Resolve `{{placeholder}}` tokens from `.ldatm/binding.toml`
> (or run `FIRST_RUN.md` auto-adapt if missing).

## Non-negotiable invariants

1. **Pre-registration before Provision (AC-1.1):** NEVER boot a simulator or start an
   Appium session before `intake.json` has been HITL-approved and written to disk.
2. **HITL integrity (AC-0.3):** NEVER click **Approve & Start** or `POST /submit` on
   the human's behalf via `browser_click`, CDP, curl, or Preview auto-verify. The
   Glance Gate exists so the human visually confirms target, `.env`, and run profile
   before spending device minutes.
3. **Secret isolation (AC-1.5 / ADR 0018 G3):** `.env` files live only in
   `{{subjects_root}}` with `0600` permissions. Never print or copy raw secret values
   into chat, skill files, or `intake.json`.

## Procedure

### Step 1 — Preflight discovery (0 clicks, ~1 s)

Unless the user passed `--resume <path-to-approved-intake.json>`, run preflight:

```bash
{{python_cmd}} {{helpers_dir}}/intake_form.py preflight \
  --subjects-root "{{subjects_root}}" \
  --runs-dir "{{runs_dir}}" \
  --platform "{{default_platform}}" \
  --profile "{{default_run_profile}}"
```

Pass `--test <path>`, `--app <path>`, or `--env <path>` if the user named them in
their message so the HTML form opens with their exact choices preselected. Note the
printed `run_dir`.

### Step 2 — Open the HTML Glance Form in the IDE internal browser

Detect your host surface:

- **Cursor (`cursor-ide-browser` MCP available):**
  1. Start the background loopback server:
     ```bash
     {{python_cmd}} {{helpers_dir}}/intake_form.py start --run-dir "<run_dir>"
     ```
  2. Read `"url"` from stdout (`http://127.0.0.1:<port>/` — no query string) and call
     `browser_navigate` on `cursor-ide-browser` to open that URL beside chat. Do NOT
     click any form element.
- **Claude Desktop (`preview_start` MCP available):**
  1. Call `preview_start` with `"name": "ldatm-hitl"` (configured in
     `.claude/launch.json` with `"autoPort": true` and `"autoVerify": false`).
- **Headless CLI fallback (neither internal browser available):**
  1. Run `{{python_cmd}} {{helpers_dir}}/intake_form.py start --run-dir "<run_dir>" --open-os-browser`.

### Step 3 — Blocking wait for 1-click HITL approval (0 LLM calls)

Immediately run one blocking shell wait:

```bash
{{python_cmd}} {{helpers_dir}}/intake_form.py wait --run-dir "<run_dir>" --timeout 900
```

- When the human clicks **Approve & Start**, `intake_form.py` updates `.env` (`0600`)
  on disk if edited, writes `intake.json`, shuts down the listener, and exits `0`.
- **Fallback (AC-1.2):** If loopback `POST` was blocked and the human pasted the JSON
  from **[Copy JSON for Chat]** into chat instead, apply it via:
  ```bash
  {{python_cmd}} {{helpers_dir}}/intake_form.py apply-json --run-dir "<run_dir>" --json '<pasted-json>'
  ```
  The pasted JSON must still carry the form's `csrf_token`. `apply-json` rejects a
  payload that does not match the token minted when the Glance form was served.
  Do not invent that token.

### Step 4 — Provision (verify pins & warm Appium session)

Only after `intake.json` exists and validates:

```bash
{{python_cmd}} {{helpers_dir}}/intake_form.py provision \
  --run-dir "<run_dir>" \
  --subjects-root "{{subjects_root}}"
```

- If `provision.status == "ready"`: Stage 1 is complete. Hand `<run_dir>/intake.json`
  to `ldatm-resolve` (if `want_resolve_walkthrough == true`) or `ldatm-author` (when
  running under `ldatm-lifecycle`).
- If `provision.status == "deferred_android"`: report the clean Phase-1 deferral and stop.
  Phase 1 records that status for every Android intake, including when
  `appium-uiautomator2-driver` is installed and when `--skip-boot` is passed. It does
  not run the iOS pin check or an XCUITest boot.
- If `provision.status == "failed"`: report the recorded failure note without swapping
  the target app (AC-1.3). When `policies.on_subject_unreachable` is `ask`, a one-click
  page offers **Retry boot once** or **Stop**; do not click it for the human.
  A readiness failure is not that page: it returns non-zero and authoring does not start.

## Build identity, skill tree, and readiness (AC-MB2, AC-MB3)

The helper, never the model, records `target.build`, `provision.reset_script_sha256`,
and `provision.skill_tree` (`head`, `dirty`) on every provision write (AC-MB2.2,
AC-MB2.3, AC-MB2.4). If the app bundle cannot be read, `target.build.identity_status`
is `"unavailable"` with a reason and null identity fields, and the provision outcome
does not change (AC-MB2.1, AC-MB2.6). Nothing in AC-MB2 refuses a run.

Readiness runs through that same writer on every path that reaches `ready`, after
boot and under `--skip-boot` (AC-MB3.4). `finished_at` is stamped after the last
check (AC-MB3.7). `provision.readiness.status` is `passed`, `failed`, `invalid`, or
`not_configured`. `not_configured` is not a pass (AC-MB3.3). A check that exits
non-zero or times out sets `provision.status` to `failed`, records the failing
check id and its declared cause, skips the remaining checks, and returns non-zero,
so authoring does not start (AC-MB3.1). A malformed manifest or a secret-like check
id or argv item is `invalid` and runs no check (AC-MB3.2). Check stdout and stderr
are not written to `intake.json` (AC-MB3.5). A readiness failure does not serve the
retry page.
