# Runbook — pin the WordPress login profile (replay starting-state fix)

## Why this exists

Replay resets the app (the `single` profile does a clean install + `target.reset_script`),
so it starts on the **logged-out splash screen**. The authored test body begins on the
signed-in **My Site** screen. The bridge between them is a **login profile**: a once-captured
launch → login → My Site flow that `author_stamp.py` expands into the script's `SETUP_STEPS`,
which replay runs *before* the test body.

Diagnosis of record (2026-12-05): run `run-20261205-230959` authored audio-tc001's 8 steps
cleanly, then replay failed with all 8 steps `missed` because `SETUP_STEPS` was empty
(`login_profile_sha256: null`) and the app was on the splash screen
(`failure-sources/run-1.xml` shows `splashLogo` / "Write, edit, and publish from anywhere.").

## What's already wired (this change)

- `intake.schema.json`: `target.login_profile` (string | null).
- `intake_form.py`: at provision, `target.login_profile` is auto-resolved to
  `<subjects_root>/login-profiles/<build.tree_sha256>.json` **if that file exists**, else null.
  (Recording only — a missing profile never changes provision status.)
- `ldatm-author/SKILL.md`: when `intake.target.login_profile` is set, the author **must** stamp
  with `--profile <that path>` on every run, even when the prose never mentions signing in.

So once a profile is pinned at the build-keyed path, the whole pipeline (single runs **and**
batches) picks it up automatically. Your one manual job is to pin it.

## Constants for the current build

| Thing | Value |
|---|---|
| subjects_root | `/Users/rajnishkhatri/Documents/LDATm-subjects` |
| app | `.../binaries/ios/WordPress.app` (v25.4.2, build 25.4.2.20241030) |
| build `tree_sha256` | `754f0bb365b0ac203f28dcdf11f7cc379a6a2ff7dc229806382a74e9786caca4` |
| profile destination | `.../login-profiles/754f0bb365b0ac203f28dcdf11f7cc379a6a2ff7dc229806382a74e9786caca4.json` |
| site address (env) | `WP_SITE_ADDRESS` = `http://ldatm-wp.localhost` in `.../wordpress-localhost/.env` |
| login creds (env) | `WP_ADMIN_USER`, `WP_ADMIN_PASS` in `.../wordpress-localhost/.env` (admin, because the corpus posts are authored by `ldatm_admin`) |

> The profile is keyed to this exact build hash. **Rebuild WordPress.app → the hash changes →
> re-pin.** A stale pin is refused at stamp time (`login_profile_miss: tree_sha256`), never
> silently replayed.

## Step 1 — capture the login flow (needs the device)

Start from a **logged-out** app (reset state), then drive the observe/act loop
(`author_observe_act.py observe` / `act`) from launch through login to the My Site screen,
committing one act per screen transition — the same way the author stage works, but the
"test" here is just "sign in". Credential fields are **`type` steps that reference env keys,
never literal text**:

```json
{"authored_rung":"id","candidate_id":"cNN","deadline_s":15,"gesture":"type","min_polls":2,
 "prose":"Enter the username.","selector":{"kind":"id","node_id":"usernameField"},
 "step_index":1,"text_env":"WP_EDITOR_USER"}
```

`pin-login` refuses any step that carries a literal `text` on a `type` gesture, or anything
that looks like a secret — so credentials stay in `.env`, not in the profile.

End state: a JSON **list** of the committed login steps (same shape as `author-ir.json`'s
`steps` array). If you captured it as a run, extract the array:

```bash
python3 -I -c "import json,sys;json.dump(json.load(open(sys.argv[1]))['steps'],open(sys.argv[2],'w'))" <login-run>/author-ir.json /tmp/login-steps.json
```

## Step 2 — pin it

```bash
python3 -B tooling/ldatm-skills-bundle/_ldatm/author_stamp.py pin-login --destination /Users/rajnishkhatri/Documents/LDATm-subjects/login-profiles/754f0bb365b0ac203f28dcdf11f7cc379a6a2ff7dc229806382a74e9786caca4.json --tree-sha256 754f0bb365b0ac203f28dcdf11f7cc379a6a2ff7dc229806382a74e9786caca4 --steps /tmp/login-steps.json --subjects-root /Users/rajnishkhatri/Documents/LDATm-subjects
```

Expect `{"result": "ok"}`. The destination must be under `subjects_root` and outside the git
checkout (the helper refuses otherwise).

## Step 3 — re-run one test end to end

Re-run `audio-tc001` (provision → author → replay). At provision, `intake.json` should now show
`target.login_profile` = the path above; the author stamp will attach it as `SETUP_STEPS`.

## Step 4 — verify the bridge fired

```bash
python3 -I -c "import json;m=json.load(open('<run_dir>/author-meta.json'));print('login_profile_sha256:',m['login_profile_sha256'])"
```

- `author-meta.json` → `login_profile_sha256` is **non-null**.
- `replay-log.jsonl` → `setup_steps` is **non-empty** and its steps are not `missed`.
- `failure-sources/run-1.xml` (if it still fails) should now show the My Site screen, not the splash.

If `setup_steps` runs but later misses, that's a *different* finding (the login flow itself, or a
test-body locator) — bring it back and we diagnose from the fresh trace.

## Notes

- None of today's Gutenberg-corpus failures are eval failure-list rows yet; this is pipeline
  repair, not an `/eval-improve` recount.
- The agent repo is still dirty / past the eval pin (`b5035bc` / `61eec3d65291`) — these wiring
  edits move it further. If you later want a clean eval before/after, that has to be settled first.

## Verified pin (2026-12-05, iPhone 16 sim, build `754f0bb3…`)

The profile pinned at the destination above holds these six steps, all on the `id` rung:

| # | gesture | node_id (accessibility id) | text_env |
|---|---|---|---|
| 1 | tap  | `Prologue Self Hosted Button` | — |
| 2 | type | `Site address`               | `WP_SITE_ADDRESS` |
| 3 | tap  | `Site Address Next Button`    | — |
| 4 | type | `Username`                    | `WP_ADMIN_USER` |
| 5 | type | `Password`                    | `WP_ADMIN_PASS` |
| 6 | tap  | `Continue Button`             | — |

> **Submit is `Continue Button`, not `Log In`.** The self-hosted credential screen also has an
> enabled `Log In` button (the WordPress.com cross-link) that navigates *back* to the site-address
> screen. `Continue Button` (label "Continue") stays disabled until both fields are non-empty, then
> submits. Replay fills username → password → taps `Continue Button`.

**Result of record:** a full replay of `audio-tc001` with this profile (`verify-login-profile-20261206`)
returned `result: pass`, `cause: null`, with all **14** step records (6 setup + 8 body) `missed: false`.
Clean reinstall → prologue → login → My Site → audio post published. This resolves the logged-out-splash
replay failure the diagnosis above recorded.

> **Capture gotcha.** The interactive author loop's own `type` transport
> (`author_observe_act.py` `AppiumTransport.perform`) sends W3C key actions that race the focusing
> tap, so typed text never lands — the profile here was captured with a one-shot Appium drive using
> `element.send_keys` (what replay itself uses). Replay is unaffected; fixing the author-loop `type`
> is a separate task.
>
> **Update 2026-12-07 (D0 of the [Agent SDK port brainstorm](../research/mobile-test-automation-ldatm-agent-sdk-port-brainstorm.md)):**
> `perform` no longer sends keys in the tap's actions request. A typed step on the `id` or `text`
> rung looks the element up the way replay does and sets its value. Other rungs tap first, then
> set the value of the focused element. Checked by the helper selftest only; **not yet verified on a
> live simulator.**
