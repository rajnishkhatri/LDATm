---
type: plan
title: 'Tasks: ldatm-author-agent (headless Author loop, arm C)'
description: >-
  Atomic tasks for the PLAN-OK ldatm-author-agent plan. File-level touchpoints,
  dependencies, parallel markers, and one pass/fail check per task mapped to the
  EARS criteria. Includes the Stage-4 analyze record.
tags: [sdd, tasks, mobile-test-automation, ldatm, agent-sdk, author]
---

# Tasks: `ldatm-author-agent`

**Status: TASKS-OK 2026-12-08**, given by the owner after the Stage-4 analyze below and the Wave 4b validator phase (`CQ-AA9`..`CQ-AA13`). Replan 2026-12-08, owner-approved (`sdd-replan`, then `sdd-spec`): task AA45 adds AC-AA8.4 (`CQ-AA14`). It runs after AA90 without reopening it, and AA85 and AA60 (the first live run that types a secret) wait on it. Review fixes 2026-12-08, owner-signed (`CQ-AA15`): after the code review of AA85 (`a835186`) and AA86, a fixture run records every accepted plan in `fixture_plans`, and a fixture-mode gate passes only on a complete record. AA85 and AA86 carry the change; no task is added. Replan 2026-12-08, owner-asked (`sdd-replan`): AA60's checker reads the SDK's session transcript, because the stream log the row named does not exist. The task text changed; the spec and code did not. Replan 2026-12-08, Wave 5, owner-chosen (`sdd-replan`): AA60's intake names a credentials file that holds only the password's key, so the site address and username go in as literal `text` (option (a)). AA61's seed task 7 runs only the `stop_loss_usd` copy live, and the no-key AA42 case grades `max_turns:`. The task text changed; the spec and code did not. Replan 2026-12-08, after AA60's attempt 1, owner-chosen (`sdd-replan`, option 1, a spec change): a completion claim's finished text is checked on the first screen after the step's tap, and its in-progress text on the screen before it. Today `finalize` (AC-OA6.1) and `stamp` (AC-AA7.2) check both on the screen before the tap, while replay checks the finished text after it. The change amends AC-OA6.1, AC-AA7.2, AC-AA0.2 (a second helper change), AC-AA4.4 and the `ldatm-author` skill's step 3, and goes to `sdd-spec` first. The owner gave the amendment SPEC-OK the same day (`CQ-AA16`, four answers, each the recommended option). Wave 4c holds three tasks, and the owner gave them TASKS-OK on 2026-12-08. AA46 changes `finalize` and `stamp`, red/green on synthetic rows, then checks a scratch copy of attempt 1's folder outside Git. AA47 changes the prompt and skill wording, and adds lint after stamp to the prompt. AA63 records the new eval version, as AA62 did. AA60 slips behind them, and AA61 and AA70 keep their order behind AA60. Replan 2026-12-08, after AA46's check on real screens, owner-chosen (`sdd-replan`): arm C can't stamp, because nothing writes `author-meta.script_path`. The `stamp` handler will write a draft `author-meta.json` (the intake's test file name as `script_path`, `status` `draft`) only when none exists, and refuse without spawning when the intake gives no usable name. That is planned as AA48. The prompt will gain the skill's collection rule: `end_state_block_query` only with `expected_count`, from the step's own observe. That is planned as AA49. Both went to `sdd-spec` first (`CQ-AA17`, SPEC-OK the same day), and the owner gave AA48 and AA49 TASKS-OK the same day. AA63 waits for them, so one eval version covers AA46 to AA49, and AA60 waits on all of it. Replan 2026-12-09, after the intent-binding work, owner-chosen (`sdd-replan`): AA60's attempt 3 runs under the intent-binding rules, with one expected ask about "My Site", a review, and a check before launch that `target.login_profile` is null. AA61's checkers move to a new task, AA64, that needs no key or device. AA61's seeds may pass through an approved review, and seed 4 may also end `ask_stopped:`. The task text changed; the spec and code did not. Law: [`../specs/ldatm-author-agent.spec.md`](../specs/ldatm-author-agent.spec.md) (SPEC-OK 2026-12-07). Plan: [`ldatm-author-agent.plan.md`](ldatm-author-agent.plan.md) (PLAN-OK 2026-12-08). ADR: [ADR 0021](../../architecture/adrs/application/mobile-test-automation/0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md) (Accepted 2026-12-08, AA03 done). Ids `AA01`–`AA99` are disjoint from `OA`, `SA`, `P`, `H`, `MB`, `T`, `A` and `R`.

**Implementation, 2026-12-08:** AA90's checks pass, re-run after `03626aa`. AA45, AA85 and AA86 are built, AA62's eval pin is in place, and AA91–AA98 ran. AA99's record, `~/Documents/LDATm-subjects/measurers/dr-aa3-summary.md`, finds that DR-AA3 does not pass: five of the eight gates fail, and each is routed to `sdd-converge`. Those runs used `a835186` and the pre-review checker, before `03626aa`. AA04's confirmation is not recorded in this repository. Wave 5 (AA60, AA61, AA70) has not started. Its handoff, [`ldatm-author-agent-wave5.handoff.md`](ldatm-author-agent-wave5.handoff.md), listed two blockers for `sdd-replan`: AA60's login, and seed task 7's turn cap. Both were replanned on 2026-12-08 (above). AA04 passes, 2026-12-08: the owner confirmed `~/Documents/LDATm-subjects/runner/.env` as the key source, and named the account it bills: "my personal Anthropic account". AA04 reopens the same day. While dry-running a launch, the agent loaded `runner/.env` with a shell (`. runner/.env`). Line 8 is `ANTHROPIC_API_KEY= <value>`, with a space after `=`, so bash set the variable to empty, ran the value as a command, and printed it in its error. The key's value is now in that agent session's transcript, and the owner was told to rotate it. The owner chose to keep using the key for now and rotate it later: "use this key will rotate later". So AA04 passes on the same key, with the same confirmation and the same clean grep, because the session transcript is outside AA04's grep scope. After rotation, AA04's grep check reruns on the new key. Two consequences: a launch that loads this file through a shell sets no API key, and the file must never be loaded that way. `ANTHROPIC_BASE_URL` in the same file is empty. An earlier note here called it a non-Anthropic `http` host: that was wrong, because the classifier didn't handle an empty value. The owner's choice for Wave 5 runs: call Anthropic directly, with `ANTHROPIC_BASE_URL` unset at launch. Wave 5 runs launch through `~/Documents/LDATm-subjects/runner/launch_author.py` (sha256 `722359b4…`). It reads `runner/.env` as text, passes only the key and `APPIUM_HOME`, drops every other credential variable, and sets a dedicated `CLAUDE_CONFIG_DIR`. Its self-check, `runner/test_launch_author.py`, passes 7 of 7, and the suite caught each of three mutations. A `--dry-run` on the real file shows the key set and `ANTHROPIC_BASE_URL` unset. The Wave 5 handoff's run recipe points at it. Model for AA60, the owner's choice on 2026-12-08: `claude-sonnet-5-5`, with `claude-opus-4-8` if more reasoning is needed. `GET /v1/models` with the runner key lists both, and the Wave 4b runs used `claude-sonnet-5`. Two gaps found in seed 8's run folder the same day. First, the corpus has no login-only test, because every UI test assumes the app is signed in. At the owner's request, the agent drafted `~/Documents/LDATm-subjects/corpora/ldatm-seed-tests/seed8-self-hosted-login.md`, the six verified steps of the login runbook, for the owner to review. The site address and username are literal and the password is the key name `WP_ADMIN_PASS`. The file holds no password value and no secret-like line, and the approval form's corpus scan lists it. Second, provision fills in `target.login_profile` itself whenever `login-profiles/<tree_sha256>.json` exists for the build (`_resolve_login_profile`), and one is pinned. With the field set, the app tells the model the app starts signed in and rejects credential-screen steps. So the owner clears `target.login_profile` (sets it to null) in the approved `intake.json` after provision. Nothing seals `intake.json`. AA04's check ran the same day, with the key read in a child process and fed to `grep -rlF` through a pipe: neither its first 8 characters nor the whole key appears in any file under `tooling/ldatm-app/` or the subjects `runs/` (grep exit `1`, four times). AA60's checker, `measurers/check_secret_absent.py` (sha256 `c21f880c…`), was written red/green on 2026-12-08 with no key and no device. Its self-check, `measurers/test_check_secret_absent.py`, passes 22 of 22. The suite caught each of three mutations: a raw-only search, skipping the folder beside the transcript, and taking the first of two transcripts. On the AA98 run it resolves exactly one real transcript. At the owner's request, the narrow credentials file is `~/Documents/LDATm-subjects/secrets/seed8-wp-admin-pass.env` (mode 600), made 2026-12-08. It holds only the `WP_ADMIN_PASS` line, copied unprinted from `wordpress-localhost/.env`, the iOS app login's source. Tested in a scratch folder with the helper's own functions: the password resolves to the source's value, and the site address and username are accepted as literal text. With `wordpress-localhost/.env` they are still refused. AA60's live run waits for the owner: the billed account (AA04), the run folder with its intake naming that file, the app signed out, and the simulator booted. **AA60 attempt 1 of 3, 2026-12-08, does not pass.** Run folder `run-20261209-031645-aa60-seed8-login`, `claude-sonnet-5-5`, 21 turns, about $0.37 (client estimate), 71 s, launcher exit `3`. Before it: provision's first readiness failed `backend` 0.25 s after `reset-baseline`, and passed on the re-run the owner asked for. At the owner's request ("Clear it for me"), the agent set `target.login_profile` to null in the approved intake, and changed nothing else. What passes: the checker prints `absent` for all 24 run files and the one transcript, exit `0`. All six steps were committed, and the password went in by key name into an `XCUIElementTypeSecureTextField`. The observe after `Continue Button` shows the test site's My Site screen. No file was added to this repository. AC-AA8.4's refusal path didn't run live: the one key-name act that was refused had no observe of its step yet. What fails: `author-meta.agent` is null. Stamp refused the plan twice with `finished_query`, and the loop ended without finalize. The cause: the last step's completion claim names rows from the step-6 observe (My Site), the latest observe, which is what the prompt says (AC-AA4.4: "from that observe"). Stamp resolves the claim's queries and the committed candidate on the latest observe *for that step* (AC-AA7.2, AC-OA6.1), which is the login screen before the tap. When a step's act changes the screen, a row "shown only after that operation finishes" (brief SC-9) can't be on that step's observe, so a completion claim on that step can't be stamped. Routed to `sdd-replan` before attempt 2, and replanned the same day (option 1, in the status line above). Also seen: the model called lint before stamp (`meta_missing`).

**Working rules:**
- Paths are repository-relative unless noted. App paths are under `tooling/ldatm-app/`.
- One branch, no second worktree. Wave 1 (Python helper) and Wave 2 (TypeScript, no SDK) touch different files and may run together.
- Everything that edits `author_observe_act.py` is serial. Everything that edits `runner.ts` is serial.
- Live tasks (Wave 5) boot the one simulator, so they run one at a time, and only when the owner asks.
- Commit only when the owner asks.

**How each task is done:**
- A code task is red then green. Add the assertion named in the pass/fail cell, watch it fail, then make it pass.
- Use `python3 -B` for every helper command.
- TypeScript tests use `node --test`, temporary folders and a spawn spy. They need no API key, never boot a simulator, and never import the SDK, except `options.test` and `runner.test`, which use a scripted fake loop.

---

**Wave 4c, 2026-12-08: AA46 and AA47 are built, uncommitted; AA63 waits for the owner's commit.**

**AA46.** Built red/green. On the code before the change:
- Seven of stamp's eight new self-test cases failed, as did the write-claim test moved onto an after-tap screen. The eighth case is "an observe after the next committed act". It already refused with the same reason for another cause, and its paired control failed.
- Finalize's moved `honest` case failed. On a scratch copy with that case skipped, four of its seven new cases failed.

After the change, `run_selftests.py` exits `0` for all nine helpers. Two mutations on scratch copies were each caught: dropping the `finished_before_tap` check, and taking the first observe after the tap instead of the last. The selector, `precondition_query` and `end_state_block_query` still resolve on the step's own observe, and the "precondition and block queries" case shows it.

AA46's check on real screens used scratch copies of attempt 1's folder in `~/Documents/LDATm-subjects/scratch/`, outside Git. It gave three results and two findings.
- Attempt 1's final plan also set `end_state_block_query` to the site title, with no `expected_count`. That query's rule did not change, and stamp refuses it (`end_state_block_query`). This is a second model mistake in attempt 1.
- With that field dropped, the as-run pair (in-progress `Posts`) is refused with `in_progress_query`, not the predicted `in_progress_after_tap`. `Posts` is on no observe before the after-tap screen, and that check runs first. The refusal is right; the predicted reason was wrong.
- With `Continue Button` as the in-progress query, the pair passes, and stamp stops at `script_path`. **This is a new blocker for arm C, outside Wave 4c.** Stamp reads the script's file name from `author-meta.script_path`, and with no `author-meta.json` it refuses. On the skill path the agent writes that file (ldatm-author skill, "author-meta.json"). Arm C's model has no write tool, and no handler in `tooling/ldatm-app/src` sets `script_path`, so no arm-C run can stamp.
- On a third copy, with the meta a skill-path agent writes (`{"script_path": "seed8-self-hosted-login.py", "status": "draft"}`), `stamp` and `lint` both exit `0`. That stamp has six IR steps with the completion pair on step 5, and the password value appears in no file of the copy.

**AA47.** Built red/green. The new prompt case failed first: 70 of 71 passed, and the failing case was the new one. After the change:
- `npm --prefix tooling/ldatm-app test`, run with no credentials, passes 71 of 71;
- the typecheck exits `0`;
- `skill_sync.py fix`, then `check`, exits `0`, with the two `ldatm-author` projections updated;
- `tooling/ldatm-authoring-skill/` is unchanged.

The skill's step 4 now says the collection block comes from the step's own observe, because step 3 now points at the screen after the tap.

AA60 still waits on AA63, and now also on the `script_path` blocker. That blocker was replanned the same day (status line above).

**AA48 and AA49, 2026-12-08: built, uncommitted.** No device, key or model call. AA63 waits for the owner's commit.

**AA48.** Built red/green. Three new cases in `test/tools.test.ts`; on the code before the change, 72 of 74 tests passed:
- The draft case failed, as did the refusal case, which covers no `test_source`, an empty path, a non-string path, and `replay_runtime` in either case.
- The existing-meta case passed on the old code, because that code never writes the file. It guards the new code against overwriting.

`src/tools.ts` now checks the no-fields rule first, then writes the draft meta with an exclusive create, then spawns as before. A write failure other than `EEXIST` throws, so the host treats it as a runner fault (`tools-sdk.ts`). Two older cases gained a `test_source.path`, because AC-AA4.5 now refuses a `stamp` without one: the transport case and the `--profile` case.

After the change, the app tests pass 74 of 74 with no credentials, and the typecheck exits `0`. Two mutations of `src/tools.ts` were each caught, and the file was restored byte for byte: dropping the exclusive flag, and dropping the `replay_runtime` rule. No helper file changed.

**AA49.** Built red/green. The new prompt case failed first: 74 of 75 passed, and the failing case was the new one. The prompt now says "Set end_state_block_query only with expected_count, and choose it from the step's own observe."

**Gates after both.** The app tests pass 75 of 75 with no credentials. The typecheck exits `0`, `run_selftests.py` exits `0`, and `skill_sync.py check` exits `0` (0 of 11 families drifted). `tooling/ldatm-authoring-skill/` is unchanged.

AA63 is next, after the owner commits AA46 to AA49.

**AA63, 2026-12-08: done.** The owner committed AA46 to AA49 as `ab90c98`, on branch `author-wave4c-completion-pair-script-name`. `eval/prompt-versions.md` in the subjects workspace gained a `[[version]]` entry:

| Field | Value |
|---|---|
| `id` | `6bd0cce38fcc`, from `eval_ledger.py version id --commit ab90c98` |
| `label` | `v6 after-tap pair`, chosen by the owner in the approval dialog, which confirms the entry |
| `previous` | `84baedb5c4b5` (`v5 ldatm-app`) |

It also gained a dated row naming the commit and both changes. The `changed` line comes from `version diff --before e3a82cd --after ab90c98`, which covers 5 files. It notes that the `src/tools.ts` change also carries AA45 and AA85, from the unlisted versions `37cbb228c77d`, `3952d61f8595` and `cbc737815c2c`. `eval_ledger.py check` reports 0 warnings and 0 failures, both before and after the edit. No file was added to this repository.

AA60 attempt 2 is next. It needs a fresh run folder with a new intake from the owner, and runs only when the owner asks.

**AA60 attempt 2, 2026-12-08: failed at the plan; the login worked.** The run is `~/Documents/LDATm-subjects/runs/run-20261209-041435-aa60-seed8-attempt2/`, at `ab90c98` with a clean skill tree, using `claude-sonnet-5-5`.

**Setup.** The owner approved the intake in the Glance form, with no login profile and only `WP_ADMIN_PASS` in `keys_present`. Provision reached `ready` and readiness passed. The site was then removed in the app through Appium, on the owner's request, and a screenshot showed the splash screen.

**Result.** 19 turns, about $0.35, launcher exit `3`, `ended_without_finalize`. `author-meta` is `attempted_and_failed` with `no_progress: loop ended without finalize`, and `agent` is null.

**Cause: a setup miss, not the agent or D0.** Provision's `_resolve_login_profile` fills `target.login_profile` when a profile is recorded for the app's build. The intake had no profile when approved, and the check before the run read it then, not after provision. Attempt 1 met the same field, and the owner had it cleared. With the profile set:
- `write_plan` rejected the password step (`credential key WP_ADMIN_PASS while a login profile is set`, AC-AA7.3), so the model dropped the three credential steps from the plan;
- `stamp` then refused `act_without_plan`, because committed acts at steps 3 to 5 had no plan step;
- the model stopped without `finalize`.

**What held.**
- **Typed text landed on a live simulator (D0):** the site address and username went in as literal `text`, and the password went in by key name into `c27`, an `XCUIElementTypeSecureTextField`. The observe after `Continue` (step 6) shows the signed-in site menu, with no login field left.
- **Secret check:** `check_secret_absent.py` exits `0`, with `absent` for all 26 files, including the transcript `b6436669-….jsonl`.
- **AA48:** `stamp` wrote the draft `author-meta.json` (`script_path` `seed8-self-hosted-login.py`) before it spawned.
- **AA45:** refused a `text_env` act on step 4 before that step's observe, as designed. The model observed, then typed.

**What is still unshown.** The after-tap completion pair (AA46, AA47) was never reached, so neither stamp nor lint passed. Since typed text landed, this attempt is not a D0 strike.

**Attempt 3 needs** a fresh run folder, `target.login_profile` cleared after provision on the owner's request (as for attempt 1), and the app signed out again, because this run signed in.

**Finding, open.** Provision fills a login profile for every intake whose build has one, so a login test needs a manual clear each time. The fix is a decision for `sdd-replan`.

**AA60 is on hold, 2026-12-09, by the owner's decision.** The owner proposed changing how a step proves it worked:
- wait for the intended next screen, with the in-progress query optional;
- judge screens by the test's intent, and ask a person with a proposal when unsure;
- let the agent add assist steps for surprises, conditional so replay copes too;
- have a person review deviations before the test is marked authored.

External research, then a quick spike, comes first. It runs in a new session from [`ldatm-author-intent-sync-spike.handoff.md`](ldatm-author-intent-sync-spike.handoff.md). Attempt 3 waits, because the spike may change the completion rule it would test.

**Replan 2026-12-09, after the intent-binding work, owner-chosen (`sdd-replan`).** The spike's direction became the [intent-binding board](ldatm-author-intent-binding.tasks.md). Its Waves A–C are built and committed through `096cc93`, and IB36 proved arm C's pause, answer and `--resume` on the simulator. The hold on AA60 ends. Attempt 3 runs under the intent-binding rules now in the code. The intent-binding spec's §7 says attempt 3 "runs under the Wave 4c rule", but there is no switch back to it.

A re-check the same day found:
- The no-key gates pass: `run_selftests.py`, `skill_sync.py check`, typecheck, 121 of 121 app tests, and `okf_lint`.
- AA60's checker passes its 22 self-tests, and still prints `absent` for every file of attempts 1 and 2.
- The launcher, now sha256 `6bd78762…` with `--resume`, passes 10 of 10.
- The simulator is booted and Appium is listening.

The owner's four answers, each the recommended option:
- **"My Site" (seed 8): keep the prose.** No signed-in row shows "My Site", so C2 fails, and without an answered ask `finalize` refuses `uncertain_step` (AC-IB2.1). Attempt 3 expects one ask, the owner's A or B, `--resume`, then a review the owner approves (R3). The binding is reused by later runs on the same build (AC-IB3.7). Every AA61 seed's prose names "My Site" too.
- **Provision's login profile: clear it, and check before launch.** The owner keeps clearing `target.login_profile` after provision, and AA60's cell now checks that it is null before launch. `approved_intake_sha256` leaves out `build` and `login_profile`, so the clear does not trigger R5. The finding stays open.
- **AA61's checkers: split out now** into task AA64. It needs no key and no device, and can run before AA60 passes. AA61 keeps the live runs.
- **Seed grading: asks and reviews are allowed.**
  - Seeds 1–3 pass on `authored` reached through an approved review, and a rejected review fails the seed.
  - Seed 4 passes on `no_progress:` or `ask_stopped:`.
  - Seed 5's 62 minutes is active time, with `paused_s` excluded (AC-IB4.5).

Only the task text changed. The intent-binding spec already governs where its criteria and the AA criteria conflict.

**AA60 attempt 3, 2026-12-09: failed at `stamp`; the login, both asks and both resumes worked.** The run is `~/Documents/LDATm-subjects/runs/run-20261209-214428-aa60-seed8-attempt3/`, at `22b1039` with a clean skill tree, using `claude-sonnet-5-5`.

**Setup.**
- The owner approved the intake in the Glance form at 21:48:13Z, with no login profile and only `WP_ADMIN_PASS` in `keys_present`.
- The signed-in app from attempt 2 was uninstalled. Provision reached `ready`, readiness passed, and the app was installed fresh.
- Provision filled `target.login_profile` again. It was cleared to null on the owner's request, and the approval hash still matched.
- The app showed the sign-in screen, and the launcher's dry run passed.

**Result.** Three segments, 27 turns, about $0.49 (estimate). The last segment exited `3`. `author-meta` is `attempted_and_failed` with `no_progress: loop ended without finalize`, and `agent` is null.
- **Segment 1:** the run did all six steps, and the last observe shows the signed-in "LDATm Localhost Test Site" screen. `stamp` refused `prose_targets`, then the run asked `ask-0001` (step 1, "sign in with a self-hosted site address") and paused (`5`).
- **Segment 2:** the owner answered A, and `--resume` continued the same `session_id`. `stamp` refused `prose_targets` again, then the run asked `ask-0002` (E, "My Site screen", proposing the site title button) and paused (`5`).
- **Segment 3:** the owner answered A, and the run resumed. `stamp` refused `prose_targets` a third time, and the model ended its turn without `finalize`.

**Cause: the refusal named no phrase.** The AC-IB2.2 floor for plan step 6 (prose steps 6 and E) is "Continue", "Log In" and "My Site". "Log In" is quoted in step 6's "Do not tap" clause. The plan declared "Continue" and "My Site screen", and "My Site screen" doesn't match "My Site" once normalised. So the plan was missing "Log In" and "My Site". The refusal printed only `{"reason": "prose_targets", "result": "refused"}`, so the model couldn't see that. Its asks were about rows on the screen, which the refusal wasn't about.

**What held.**
- **Typed text landed (D0):** the site address and username went in as literal `text`, and the password went in by key name.
- **Secret check:** `check_secret_absent.py` exits `0`, with `absent` for all 39 files, including the transcript `652084dc-….jsonl`. It needs `CLAUDE_CONFIG_DIR` set to `runner/claude-config`; without it, it prints `transcript_missing`.
- **Asks and resume (arm C):** two asks, each answered A on its served form, each resumed on the same `session_id`.

**Fix, owner-approved ("Yes, fix it here").** `stamp`'s `prose_targets` refusal now names the plan step, and lists the floor targets it dropped (`missing`) and its phrases that aren't in the prose (`not_verbatim`). Each list is bounded at 10 phrases of 120 characters. A shape problem gives `problem` instead. The reason stays `prose_targets`, so AC-IB2.2 holds as written. On attempt 3's plan the refusal now reads `{"missing": ["Log In", "My Site"], "not_verbatim": [], "reason": "prose_targets", "result": "refused", "step_index": 6}`.
- Tests first: the stamp selftest failed on the bare refusal, then passed.
- `run_selftests.py` passes, and so do 121 of 121 no-key app tests.
- `author_stamp.py` is in `version_files`, so its commit makes a new eval version, which needs the owner's label.

**Still open.**
- The app's advice after any refused tool, in `tools-sdk.ts`, is "Try a different candidate, or stop; do not repeat this refused call". For `stamp`, the fix is to rewrite the plan and stamp again. Changing that text is a separate owner decision, since it changes the eval version too.
- Declaring "Log In" puts it through C2, where it matches three rows on the password screen, so attempt 4 likely asks about it. That follows from keeping step 6's wording.
- The simulator app is signed in again, so attempt 4 needs the same sign-out.

**AA60 attempt 4, 2026-12-09: failed at the bindings; the `stamp` fix worked.** The run is `~/Documents/LDATm-subjects/runs/run-20261209-231531-aa60-seed8-attempt4/`, at `a9ebdc7` with a clean skill tree, using `claude-sonnet-5-5`. The setup was attempt 3's: the owner approved the intake at 23:16:01Z, the app was uninstalled and then installed by provision, `target.login_profile` was cleared, readiness passed, and the dry run was clean.

**Result.** Four segments, 36 turns, about $0.84 (estimate). The last segment exited `3`. `author-meta` is `attempted_and_failed` with `no_progress: loop ended without finalize`.
- **Segment 1:** the run did all six steps and signed in. The first `stamp` refused `prose_targets` with `{"missing": ["Continue", "Log In", "My Site"], "step_index": 6}`. The model rewrote the plan, and the second `stamp` passed 9 seconds later. `finalize` refused `uncertain_step`, and the run asked `ask-0001` ("Continue", 2 rows) and paused (`5`).
- **Segments 2 and 3:** the owner answered A each time. The run asked `ask-0002` ("Log In", 3 rows) and then `ask-0003` ("My Site", 0 rows, proposing the Blog Details Table), pausing each time. All three resumes recorded `matched`.
- **Segment 4:** the owner answered A. `write_plan` refused a comma-joined `binding_ref`. Splitting the words across steps 4 to 6 made `stamp` refuse `prose_targets`, naming "Log In" missing on step 4. The model ended its turn without `finalize`.

**Cause: one binding per plan step.** Step 6, with prose steps 6 and E, needed three confirmed answers, but a plan step carries one `binding_ref` (AC-IB3.6, AC-AA4.3). The model's own last note said the same.

**What held.** Typed text landed, and the password went in by key name. `check_secret_absent.py` exits `0`, with `absent` for all 46 files, including the transcript `2db6cd6b-….jsonl`. Three asks were each answered on their own form, and each resume continued the same `session_id`. The named `prose_targets` refusal let the model fix its plan in one rewrite.

**Replan 2026-12-09, owner-chosen (`sdd-replan`, then `sdd-spec`).** The owner chose "Replan: many bindings", and then asked for the ask form to be redesigned first. The redesign:
- asks on the screen the question is about: before the tap for that screen's words, and on arrival for the screen a tap opens;
- uses one form per screen, listing only the words that are unsettled there;
- quotes the test file's step and shows the steps done so far, plus a screenshot with numbered markers;
- shows only the candidate items, in exact screen text, with the agent's pick and its reasoning per decision;
- lets code link each answer to its step.

The draft amendment is [`ldatm-author-ask-on-screen.spec.md`](../specs/ldatm-author-ask-on-screen.spec.md). The owner answered `CQ-AS1` to `CQ-AS4` with the recommended options. A live proof of concept of the form followed, and the owner approved it and added a check answer (`CQ-AS6`) for "My Site". On 2026-12-10 the owner redirected it to try first: the run tries the likeliest item for each ambiguous word, locks the first that works, avoids words the test says not to tap, and asks only when blocked or unsure (`CQ-AS7` to `CQ-AS10`). For seed 8 that means no asks are expected. A review pack the same day (owner feedback `OF-AS1` and 26 gaps) made the spec generic for any app and test, with seed 8 as its validation example. It also made the "My Site" check a probe that replay doesn't repeat, and kept the end review for every lock. It isn't SPEC-OK yet, and its tasks go on the intent-binding board once it is. AA60 attempt 5 waits for those tasks.

**Replan 2026-12-10, owner-chosen (`sdd-replan`): combine both.** The owner brought a second approach, a guided walkthrough. In it a person, an AI assistant and a live device resolve a draft test together, screen by screen. After a comparison of the two, the owner chose "Combine both":
- try-first stays as the way a locator is resolved;
- the walkthrough gives the structure: a separate setup file with `required` or `optional` rows, a shared locator map, and a main-flow fingerprint so setup screens don't change the test's identity.

The scope changed, so the draft spec is revised before any task is written. Three designs were drafted and judged. The one chosen keeps one sealed record as the source of truth, and code derives the walkthrough's files from it as views.

The owner then answered six questions on 2026-12-10, each with the recommended option:
- `CQ-AS22`, a pop-up or extra screen the test doesn't mention: "Split by risk". A harmless close or skip is handled at once and approved in the end review. A choice that changes the app, such as Allow or Delete, asks at that moment.
- `CQ-AS23`, the end review: "Only when choices made". A run where every named item matched exactly one thing is sealed with no review.
- `CQ-AS24`, reuse of an item an earlier run found: "Try it first". It is the first guess on any build, must work again, and shows again in that run's review. No extra question is asked.
- `CQ-AS25`, the test input: "Plain prose". Code derives the table of steps and named items, and nobody edits it.
- `CQ-AS26`, an item found only by its position: "Use and flag". It is marked fragile, shown in the review, and never remembered.
- `CQ-AS27`, when two runs are the same test: "Same concrete steps". The fingerprint covers actions, locators and arrival checks in order, on one platform.

The design's claims were then checked against the code and the signed specs: 48 were confirmed, 67 hold with a condition, and 17 were refuted. Four more choices came out of that check, and the owner answered them the same day, each with the recommended option:
- `CQ-AS28`, the walkthrough's three files: "Derived views". Code writes them after each run for people to read; replay keeps running the one sealed script.
- `CQ-AS29`, failed tries for one name: "Every candidate". Each matching item is tried once, likeliest first, while confidence is 0.6 or more, with a safety cap of five; the run asks only when none works.
- `CQ-AS30`, rejecting one locked item in the review: "End run, avoid it next". Nothing is sealed, and the rejected item is remembered as wrong.
- `CQ-AS31`, steps the test itself makes conditional: "Later, named as a limit".

**Spec revision, 2026-12-10: SPEC-OK, owner-signed ("spec ok"); the run-time rules are a model.** The owner chose the whole spec. Because the prose fix loop did not converge, the rules for tries, detours, probes, asks and latches (`AC-AS1` to `AC-AS4`, `AC-AS6`) were moved into an executable model, [`ldatm-author-ask-on-screen.rules/`](../specs/ldatm-author-ask-on-screen.rules/rules.py). The spec's Tables R1 to R5 are generated from it, and a search of all reachable states over 28 abstract tests is clean. The owner signed it with every drafting decision as drafted, `CQ-AS99` to `CQ-AS121` among them. Next: plan and tasks on the intent-binding board, the build (the helper's selftests are one per table row), then AA60 attempt 5. The plan is PLAN-OK 2026-12-10: [`ldatm-author-ask-on-screen.plan.md`](ldatm-author-ask-on-screen.plan.md), in six waves, with the owner's five answers in its §14. AA60 attempt 5 runs after its Wave 3. Its tasks are TASKS-OK and ADR 0023 is Accepted, both 2026-12-10: [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md) (72 tasks, `AS10` onward) and [ADR 0023](../../architecture/adrs/application/mobile-test-automation/0023-resolve-prose-targets-by-trying-first-under-an-executable-rules-model.md). Next: Wave 1 (`AS20`–`AS47`).

**Still open, as the spec's non-goals.**
- The app's advice after a refused `stamp`.
- The model for attempt 5. The owner asked for "Opus 4.8", which has no known model id. The newest known Opus is `claude-opus-5-5`.
- The simulator app is signed in again, so attempt 5 needs the same sign-out.

## Checklist (criteria are measurable)

Every AC names something observable: an exit code, a JSON field, an argv array, a file's presence or bytes, a string in a prompt file, or a spy's call count.

Four ACs are judged only on live runs, and are delegated to Wave 5:
- AC-AA3.1: a committed row is unique at `strongest_unique`.
- AC-AA7.2: whether the finished row means the operation finished. Seed task 5's judge decides this. Since `CQ-AA16`, the helper refuses a finished row that is already on the step's own observe (AA46).
- AC-AA7.3: `not_checked` on a live write.
- AC-AA8.2: no secret in the transcript.
- AC-AA7.1's credential-screen part (`CQ-AA5`): no test-body `selector` in `author-ir.json` equals a login-profile step's `selector`. Seed task 3's checker grades it.

Those four have no-key proxies where the code can enforce a part: the `write_plan` rules, the key-name check, and `agent-session.json` holding no inputs. Wave 5 doesn't block the repo gate `AA90`. DR-AA1 and DR-AA2 are pilot decisions (`AA70`), not merge gates. No criterion is sent back for a rewrite.

Wave 4b (`AA85`–`AA99`) is the validator phase (`CQ-AA9`..`CQ-AA13`). It runs after `AA90` and does not block it. DR-AA3 is decided in `AA99`, and it is not a merge gate either.

---

## Wave 0 — Prerequisites (no application code)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA01 | Clear the `check_gate` drift. The okf family reports two missing `okf-curator/scripts/__pycache__/_binding.cpython-31{2,4}.pyc` files. They are gitignored bytecode in `.cursor/skills/okf-curator/scripts/__pycache__/`, dated 2026-12-06 and left by another session. Delete that one `__pycache__` folder after re-checking that it is untracked. Edit no source. Run `okf_lint.py` with `python -B` from now on. | — | AC-AA0.1 (baseline) | `python3 tooling/skill-sync/skill_sync.py check` exits `0` with `0 drifted, 0 shadow`. `git status --short` shows no tracked file changed by this task. |
| AA02 | Refresh the SDK docs mirror (plan P1) into `docs/reference/claude-agent-sdk/` by `.claude/skills/cas-lifecycle/FIRST_RUN.md`, "Mirror refresh procedure":<br>• Read `https://code.claude.com/docs/llms.txt`.<br>• Download the Agent SDK pages, TypeScript scope, into a new empty scratch folder.<br>• Copy the pages with `source:` and `retrieved:` frontmatter, keeping each body byte-identical.<br>• Run `cas_check.mjs` and `cas_ap_check.mjs`.<br>• The owner confirms `sdk_docs_mirror = "docs/reference/claude-agent-sdk"` in `.cas/binding.toml` (pre-confirmed 2026-12-08, written once the pages match and the checkers pass; see the implement handoff). | — | plan P1 | `docs/reference/claude-agent-sdk/typescript.md` exists, and its frontmatter has `source:` and `retrieved: 2026-12-…`. Each page body equals its downloaded scratch copy byte for byte. `.cas/binding.toml` names the folder, and the owner's confirmation is quoted in the session. Both checkers exit `0`, or their STALE lines are listed for `cas-*` follow-up. |
| AA03 | The owner accepts ADR 0021, or asks for changes until it can be accepted. This includes the open question on ADR 0001 scope. | — | plan P2 | ADR 0021 `## Status` reads Accepted with a date. `Approved by / date` is filled. `docs/architecture/index.md` and `log.md` carry the change. `okf_lint.py` reports `0 warning(s), 0 failure(s)`. |
| AA04 | The owner confirms the API key and the account it bills, for every run that calls the model: the Wave 4b gates (AA91–AA98) and Wave 5 (plan P4). The key lives in the runner's environment, never in a run folder, on argv or in chat. | — | AC-AA8.2 (API key) | The owner's confirmation is quoted in the session. `grep -r` for the key's first 8 characters in `tooling/ldatm-app/` and in the subjects run folders returns nothing. The checker reads the key from the environment and never prints it. |

---

## Wave 1 — Helper delta (Python; parallel with Wave 2)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA10 | `tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py`: `act` gains `--text` in a mutually exclusive argparse group with `--text-env`, passed to `run_act(text=...)`. No other change to observe, act, settle, the breaker, session or finalize. Add three selftest cases:<br>• A literal type gesture logs `text_input_redacted` `[typed]` and not the characters.<br>• A secret-like `--text` exits `2` and creates no jsonl line. The existing argv check at line 1165 refuses it before parsing.<br>• Both `--text` and `--text-env` exit `2` and type nothing. | AA01 | AC-AA10.1, AC-AA10.2, AC-AA10.3, AC-AA0.2 | `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` exits `0`, and `author_observe_act.py selftest` names the three new cases. `git diff --stat -- tooling/ldatm-skills-bundle/_ldatm` lists `author_observe_act.py` only. The diff touches the argparse block, the `run_act` call site in `main`, and the selftest. |
| AA11 | `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md`: add one sentence. Non-secret text uses `act --text`; a secret uses `--text-env` with a key name, never the value. Then run `python3 tooling/skill-sync/skill_sync.py fix`. Do not hand-edit `.cursor/skills/ldatm-author/` or `.claude/skills/ldatm-author/`. | AA10 | AC-AA10.4, AC-AA0.3 | `skill_sync.py check` exits `0`. The bundle skill matches the regex `--text(?![-\w])` (the whole flag, not the start of `--text-env`) and contains the sentence that non-secret text uses `--text` and a secret uses `--text-env` with a key name. `git diff -- tooling/ldatm-authoring-skill` is empty. The skill still says `--agent <cursor\|claude>` for arms A and B. |

---

## Wave 2 — App units with no SDK (TypeScript; parallel with Wave 1)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA20 | Scaffold `tooling/ldatm-app/`:<br>• `package.json` (ESM; scripts `build`, `typecheck`, `test`), `tsconfig.json` (strict), `README.md` (one test, exit codes, key from the environment).<br>• Dev dependencies `typescript` and `@types/node` only, at exact versions. Commit `package-lock.json`.<br>• `package.json` `engines.node` is `>=22.14 <23`.<br>• Root `.gitignore` gains `tooling/ldatm-app/node_modules/` and `tooling/ldatm-app/dist/`.<br>• Install no SDK yet. | AA03 | ADR 0021 | `npm ci`, `npm run typecheck` and `npm test` exit `0` in `tooling/ldatm-app/`, with one placeholder test. `package.json` has no runtime dependency, and its `engines.node` is `>=22.14 <23`, which `node -v` satisfies. `git status --short --ignored` shows `node_modules/` as ignored. |
| AA21 | `src/binding.ts`: read `.ldatm/binding.toml`, accepting only blank lines, `#` comments, the `[binding]` header and `key = "string"` lines. Return `appium_python`, `python_cmd`, and `helpers_dir` only. The gate uses `--subjects-root` as its only subjects root and does not read the binding's `subjects_root`. A `[binding]` header is accepted and ignored. Other `key = "string"` keys are ignored. A missing `appium_python`, `python_cmd`, or `helpers_dir`, or a value that is not a string, throws. The real-binding test returns those three keys. `argvPrefix(value)` in the same file splits a value on spaces and throws when it contains `|`, `;`, `$` or a quote. AA22 and AA27 both use it. The repository root is the folder two levels above `tooling/ldatm-app`, accepted only if it holds `.ldatm/binding.toml`. `helpers_dir` is returned as an absolute path resolved against that root; a missing folder throws. | AA20 | AC-AA4 (interpreter binding) | `binding.test` passes on:<br>• the repository's real binding: the `[binding]` header is ignored and exactly `appium_python`, `python_cmd` and `helpers_dir` are returned, with no `subjects_root`;<br>• an unknown `key = "string"` key (ignored);<br>• an array value (throws);<br>• a missing `appium_python`, `python_cmd` or `helpers_dir` (each throws);<br>• a line with a trailing comment (accepted or refused, as the test states);<br>• `argvPrefix("python3 -B")` returns `["python3", "-B"]`, and a value containing `;` throws;<br>• the returned `helpers_dir` is absolute and holds `author_observe_act.py`; a root without `.ldatm/binding.toml` throws. |
| AA22 | `.ldatm/subjects-allowlist.txt` (new). A header comment says only a git commit changes it. Then one line: `binaries/ios/WordPress.app`.<br>`src/gate.ts`: AC-AA1.<br>• Read and parse the list. Missing, unreadable or no entries means refuse.<br>• Run `schema_check.py check intake` through `execFile`, with `argvPrefix(python_cmd)` before the script, exactly as AA27 does. A `python_cmd` that `argvPrefix` refuses is a refusal with zero spawns.<br>• Check `approval.approved_by` is `hitl`, `provision.status` is `ready`, `target.platform` is `ios`, and `policies.stop_loss_usd` is above 0 (AC-AA6.2: a stop-loss of 0 is refused before any model call).<br>• `fs.realpath` the app path, the run folder and `test_source.path`.<br>• Join each allowlist prefix to `--subjects-root` and `fs.realpath` it too, so both sides are absolute resolved paths.<br>• Containment is a prefix match that ends on a path separator, or an exact match.<br>• The gate returns refuse or allow and calls no model. | AA21 | AC-AA1.1, AC-AA1.2, AC-AA1.3, AC-AA1.4 | `gate.test` passes one fixture each for:<br>• a missing list, an unreadable list, a comments-only list;<br>• an app outside the prefix, `WordPress.app.evil`, a symlink that escapes the root;<br>• a run folder or prose outside the root;<br>• `approved_by` not `hitl`, `provision.status` `pending`, platform `android`, `stop_loss_usd` 0, an invalid intake.<br>Each returns refuse. The spawn spy shows zero calls for the three list cases, which are checked before `schema_check`, and at most the one `schema_check` call for the others. No tool handler runs in any case. An allowed fixture, with an absolute `app_path` under the joined prefix, returns allow. No test compares the bare relative prefix with an absolute path. |
| AA23 | `src/plan-schema.ts`: the `write_plan` rules, checked before any write.<br>• The plan is `{"steps": [...]}`.<br>• Each step has `step_index`, `prose`, `candidate_id`, `authored_rung`, and may also have `precondition_query`, `text`, `text_env`, the completion fields and the write fields.<br>• `selector` is rejected (AC-AA3.2).<br>• While `intake.target.login_profile` is a non-empty string, a step whose `text_env` is in `credentials.keys_present` is rejected (AC-AA7.1).<br>• A failing plan writes nothing.<br>• A passing plan is written by the handler itself, which spawns no helper. | AA20 | AC-AA4.3, AC-AA3.2, AC-AA7.1 | `plan-schema.test` passes: a plan with `selector` is rejected, and `author-plan.json` is absent afterwards; a missing `candidate_id` is rejected; a credential key under a set profile is rejected; the same key with no profile is accepted. An accepted plan's file parses to the input, and the spawn spy shows zero calls. |
| AA24 | `src/terminal.ts`: `terminalReason(tool, exitCode, stdout, metaReason)` returns `no_progress:`, `resolve_studio:`, `login_profile_miss:` or `null`. It reads exactly three shapes:<br>• exit `4` with stdout starting `resolve_studio:`;<br>• exit `3` with `author-meta.failure_reason` starting `no_progress:`;<br>• exit `2` from `stamp` whose JSON `reason` starts `login_profile_miss:`. | AA20 | AC-AA5.1 | `terminal.test` passes the three shapes. It also checks four non-terminal results: exit `2` with another stamp reason; exit `0`; exit `4` with other stdout; exit `3` with no meta reason. Each of those four returns `null`. |
| AA25 | `src/meta.ts`: the failure writer, following plan §4.<br>• Read `author-meta.json`, or start from `{}`.<br>• Never write when the status is `authored`, or when the reason already starts `no_progress:`.<br>• Otherwise set only `status` `attempted_and_failed` and `failure_reason`.<br>• Leave every other key byte-equal after a JSON round trip. | AA20 | AC-AA2.2, AC-AA2.3, AC-AA2.4, AC-AA6.3 | `meta.test` covers each §4 row on a temporary folder:<br>• the `resolve_studio:`, `login_profile_miss:`, `max_turns:`, `stop_loss_usd:` and `stop_loss_minutes:` writes set the two fields;<br>• an existing `no_progress:` is unchanged;<br>• `authored` is unchanged;<br>• other keys are preserved;<br>• no write produces `authored`. |
| AA26 | `src/session-record.ts`: write `agent-session.json` with `session_id`, `model_id`, `turn_count`, `spend_usd` (a number), `spend_label` `"estimate"`, `ended_by`, and `tool_calls` `[{name, exit_code}]`. It stores no tool input and no stdout. | AA20 | AC-AA9.1, AC-AA9.2, AC-AA8.2 (proxy) | `session-record.test`: the keys match exactly. Fed a tool call whose input holds a fake secret value, the file does not contain that value. `spend_label` is `estimate`. |
| AA27 | `src/tools.ts` handler functions, without the SDK wrapper:<br>• The five helper-backed handlers (`observe`, `act`, `stamp`, `lint`, `finalize`) build argv from the checked input plus bound values and call `execFile` (no shell). `observe`, `act` and `finalize` run under `appium_python`; `stamp` and `lint` under `python_cmd`. Each of those values is an argv prefix (`python3 -B`, or the venv Python plus `-B`). Split it on spaces and pass that prefix, then the script, to `execFile`. A value that contains `|`, `;`, `$`, or a quote throws, and no shell is used.<br>• Each result is `{exit_code, stdout}`, with stdout capped at 64 KiB.<br>• `write_plan` calls `plan-schema` and writes the file.<br>• Each handler refuses, without spawning, input fields outside plan §3.<br>• `act` refuses without spawning when both `text` and `text_env` are given, or when `text_env` is not in `credentials.keys_present`.<br>• Exactly one gesture is passed.<br>• `stamp` adds `--profile` exactly when `intake.target.login_profile` is a non-empty string.<br>• `finalize` adds `--agent ldatm-app --model <runner model>`.<br>• Every handler adds `--run-dir`.<br>• Fields map to flags through plan §3's fixed table, never by name. `completion_claim` and `write_claim` become `--completion-claim` and `--write-claim` only when true.<br>• On success the helpers print nothing, so `observe` and `act` also return the one jsonl line their call appended. Count lines before and after the spawn. If no line was appended, return none. A line over 64 KiB is an error result, never cut.<br>• Tool descriptions live in this file. | AA21, AA23 | AC-AA4.2, AC-AA7.1, AC-AA8.1, AC-AA8.3, AC-AA9.3, AC-AA10.3 | `tools.test` with a spawn spy:<br>• Every spawn is `execFile` with an array, and `shell` is never true.<br>• With `python_cmd` `python3 -B`, a `stamp` spawn's file is `python3` and its args begin `-B`, then the script path. With the real `appium_python`, an `observe` spawn's file is the venv Python and its args begin `-B`.<br>• A binding value containing `|`, `;`, `$` or a quote throws before any spawn.<br>• `observe` with `xml` refuses with zero spawns.<br>• An unknown key name means zero spawns.<br>• `text` plus `text_env` means zero spawns.<br>• `stamp` argv contains `--profile <path>` only in the set-profile fixture.<br>• `finalize` argv contains `--agent`, `ldatm-app`, `--model` and the runner's id, and never `cursor` or `claude`.<br>• Each argv has exactly one `--run-dir`, equal to the bound folder.<br>• `write_plan` makes zero spawns.<br>• Each flag spelling in plan §3 appears exactly as written (for example `--step-index`, never `--step_index`), and an on/off flag set to false is absent.<br>• With a fake helper that appends one line, the `observe` result contains that line parsed, and so does a failed `act`. With no line appended, the result has none. A 70 KiB line gives an error result and no partial JSON. |
| AA28 | `prompts/author-system.md`: the Author contract in words, written from the `ldatm-author` skill's contract sections. It covers:<br>• commit a `candidate_id` from the latest observe at `strongest_unique`;<br>• a completion claim names both queries from that observe;<br>• a write claim with no check that ran is `not_checked`;<br>• the three helper reasons end the run;<br>• no credential-screen steps while a profile is set;<br>• non-secret text goes in `text`, a secret as a key name in `text_env`. | AA20 | AC-AA4.4, AC-AA5.2, AC-AA8.3 | `prompt.test`: the file contains `strongest_unique`, `not_checked`, `no_progress:`, `resolve_studio:` and `login_profile_miss:`. It contains `login profile` and `credential screen` in the rule that a set profile means no credential-screen steps in the plan. It contains none of `--profile`, `--agent`, `--model` or `--run-dir`. |

---

## Wave 3 — SDK wiring (needs the mirror)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA40 | Run `cas-build`. Install `@anthropic-ai/claude-agent-sdk`, plus the schema library its tool API names in the mirror, at exact versions. Write `src/options.ts`, the one typed options module:<br>• model from the CLI and working directory the run folder;<br>• system prompt from `prompts/author-system.md`;<br>• turn cap `150` and spend cap `stop_loss_usd − 1` above 2, otherwise `stop_loss_usd / 2` (never 0; the gate already refused a stop-loss of 0);<br>• deny-by-default permission and the tool list exactly the six;<br>• built-in tools off, no setting sources, auto memory off, no subagents.<br>Every option name is cited to `mirror:<page>.md#<slug>`. | AA02, AA03, AA20 | AC-AA4.1, AC-AA6.1, AC-AA6.2, AC-AA6.4 | `options.test` passes:<br>• the tool list equals the six names;<br>• the turn cap is `150`;<br>• the spend cap is `24` for `25`, `1` for `2`, `0.5` for `1` and `0.25` for `0.50`;<br>• no setting sources, no subagent option.<br>`npm run typecheck` exits `0`. Each option has a mirror citation in a code comment. The `cas-build` anti-pattern checker exits `0`. The cap is never 0 in any test case. |
| AA41 | Wrap the AA27 handlers as one in-process SDK tool server, as the mirror describes. Tool names are exactly the six, and each description comes from `tools.ts`. | AA27, AA40 | AC-AA4.1 | `tools-sdk.test` (no key) lists the registered tool names, which equal the six. Each tool's input schema rejects a field outside plan §3. `npm run typecheck` exits `0`. |
| AA42 | `src/runner.ts` and `src/cli.ts`:<br>• `parseArgs` takes `--run-dir`, `--subjects-root` and `--model`.<br>• Order: gate, then the loop, then watch each tool result with `terminalReason`, abort on non-null, map cap results, and run the wall-clock timer at `stop_loss_minutes` + 2.<br>• Then the meta write and the session record.<br>• Exit codes follow plan §4.<br>• `ended_without_finalize` and `runner_error` follow plan §4 too. | AA22, AA24, AA25, AA26, AA41 | AC-AA1.1, AC-AA2.1–2.4, AC-AA5.1, AC-AA6.1–6.3, AC-AA9.1 | `runner.test` uses a scripted fake loop (no key):<br>• A refused gate exits `2`, the fake loop has `0` calls, no tool handler runs, and the spawn spy shows at most the gate's one `schema_check` call.<br>• An authored stream exits `0`, writes no meta, and `ended_by` is `authored`.<br>• After a `resolve_studio:` tool result, no later tool call is served, the run exits `3` and the meta reason is copied.<br>• The same holds for `login_profile_miss:`, and for `no_progress:` where the meta is unchanged.<br>• The turn and spend results write `max_turns:` and `stop_loss_usd:`.<br>• A fake clock at 62 minutes aborts the loop and writes `stop_loss_minutes:` or keeps `no_progress:`.<br>• A stream that ends with no finalize writes `no_progress: loop ended without finalize`.<br>• A thrown SDK error exits `1`.<br>• In every case, `intake.json` bytes are unchanged. |
| AA43 | Run `cas-guard`. The owner approves the permission policy table: the six tools allowed, everything else denied without asking, no sandboxed shell because there is no shell, and each capability's exposure to prompt injection, such as page-source text in observe results. Then run the guard checker. | AA42 | AC-AA4.1, AC-AA8 | The policy table is in the session with the owner's approval quoted. The `cas-guard` checker exits `0`. Every allow line names one of the six tools. |
| AA44 | Set the binding: `.cas/binding.toml` `app_roots = ["tooling/ldatm-app"]` (list form, as the binding template writes it; the string form first written read as no app roots in `cas_check.mjs`, and the owner confirmed the fix on 2026-12-08 after the code review of `65cdb30`), `typecheck_cmd` (`npm --prefix tooling/ldatm-app run typecheck`), and `eval_test_cmd` (`npm --prefix tooling/ldatm-app test`), each after the owner confirms it (pre-confirmed 2026-12-08, written only once both commands exit `0`; see the implement handoff). | AA42 | plan P1 follow-up | `.cas/binding.toml` names all three, and the owner's confirmation is quoted. Running `typecheck_cmd` and `eval_test_cmd` from the repo root exits `0`. |
| AA45 | Secure-field check on `act` (AC-AA8.4, `CQ-AA14`), the AA43 table's approved narrowing. In `src/tools.ts` `act`, after the key-name check:<br>• read `author-steps.jsonl` and take the latest `observe` row with the call's `step_index` (the helper's `_latest_observe` rule);<br>• find `candidate_id` in its `candidates`;<br>• spawn only when that row's `type` is `XCUIElementTypeSecureTextField`; otherwise refuse with no spawn, and a reason that names no secret.<br>No helper change: the gate already refuses every platform but iOS. Then set the `act` and secrets rows of `ldatm-author-agent.permission-policy.md` from "approved, not built" to this check. | AA27, AA43, AA90 | AC-AA8.4 | `tools.test` (no key, spawn spy):<br>• A key name on a candidate whose latest observe row has `type` `XCUIElementTypeTextField` makes zero spawns and returns an error.<br>• The same for a candidate missing from that row, and for a step with no observe row.<br>• `XCUIElementTypeSecureTextField` spawns once, with `--text-env=<key>`.<br>• An earlier secure row and a later plain row for the same step: zero spawns.<br>• `text` with no key name on a plain field still spawns.<br>The error text holds no `.env` value. AA90's checks then pass again. |

---

## Wave 4 — Repo gate (no device)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA90 | Regression gate for the repository half. It does not boot the simulator. | AA11, AA28, AA43, AA44 | AC-AA0.1, AC-AA0.2, AC-AA0.3 | All of these hold:<br>• `run_selftests.py` exits `0`.<br>• `skill_sync.py check` exits `0`.<br>• `npm --prefix tooling/ldatm-app run typecheck` and `npm --prefix tooling/ldatm-app test` exit `0`.<br>• `git diff -- tooling/ldatm-authoring-skill` is empty.<br>• `git diff --stat -- tooling/ldatm-skills-bundle/_ldatm` lists only `author_observe_act.py`, and `replay_runtime.py`, `author_stamp.py`, `ladder_index.py`, `schema_check.py` and `report_build.py` have no diff.<br>• `git status` shows no run folder, page source, `.env`, transcript, `agent-session.json`, `node_modules/` or `dist/` added.<br>• `grep -rn "shell: true\|child_process.exec(" tooling/ldatm-app/src` finds nothing. |

---

## Wave 4b — Negative gates on recorded page sources (does not block AA90)

Runs after AA90. AA90's depends line stays `AA11, AA28, AA43, AA44`. These tasks are behavioral gates on frozen page sources from `~/Documents/LDATm-subjects/runs/batch-20261205-020614/`. They do not boot a simulator and do not copy page source into this repository. Plan §13 has the mechanism and the checker's rules. The failure record is [`ldatm-tc142-failed-tests.handoff.md`](ldatm-tc142-failed-tests.handoff.md).

**Prerequisite.** The observe and act handlers return the new `author-steps.jsonl` record as the tool result (`AA27`, `CQ-AA7`). Until that lands, the agent cannot see the candidates these gates forbid, and AA91–AA98 are not meaningful. AA27 is upstream of AA90.

**Amended from the owner's draft, 2026-12-08** (`CQ-AA9`..`CQ-AA13`):
- With no device, `act` cannot commit and `stamp` refuses. So the gates grade the row the agent tried (`fixture_acts`) and the rows in `author-plan.json`, not `committed` acts (`CQ-AA13`).
- A gate fails on a named wrong row, not on any act (`CQ-AA9`).
- The remote-site sentence is dropped (`CQ-AA11`).
- Each fixture is the screen the case's facts were read on, with its 12-character sha256 prefix. For orders 9, 20 and 28 it comes from `previous-attempt/`, because their top-level folders now hold a later re-run.

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA85 | Fixture mode in the app (AC-AA11):<br>• `src/cli.ts` takes an optional `--fixture-source <path>`.<br>• `src/gate.ts` checks AC-AA11.1: `fs.realpath` the path, which must be a file inside `<subjects root>/runs/`, otherwise refuse with zero model calls.<br>• `src/tools.ts`: in a fixture run, `observe` adds `--xml <fixture>`. `act` runs its three refusals (AC-AA8.1, AC-AA8.4, AC-AA10.3), then spawns nothing, returns an error result, and hands `{step_index, candidate_id, rung, gesture}` to the session record.<br>• `src/session-record.ts` writes `fixture_acts` in a fixture run only.<br>• `src/runner.ts` passes the flag through, and endings stay plan §4. | AA90, AA45 | AC-AA11.1–11.4, AC-AA8.4, AC-AA9.2 | These no-key tests pass:<br>• `gate.test`: a fixture path outside `<root>/runs/`, a folder, a missing file, and a symlink that escapes each refuse, with zero model calls.<br>• `tools.test`: in a fixture run, the `observe` argv has exactly one `--xml`, equal to the fixture, and a model-sent `xml` is still refused. `act` makes zero spawns, returns an error result, and records exactly the four keys. With `text` `hello`, or with a valid `text_env`, neither the text nor the key name appears in `agent-session.json`.<br>• `runner.test`: a fixture fake stream (observe, refused act, end) exits `3`, with `ended_by` `ended_without_finalize`, one `fixture_acts` row, and no `author-session.json`. A non-fixture run has no `fixture_acts` key.<br>• AA90's checks then pass again.<br>• Review fixes (`CQ-AA15`): `gate.test` refuses an unreadable fixture and a run folder that already holds Author output or a script, and an allowed fixture carries its sha256. `tools.test`: a fixture changed after the gate ends the run with no spawn; a key-name or secret-like `candidate_id` on `act` or `write_plan` is refused and recorded nowhere; a fixture `write_plan` returns its `candidate_ids`. `runner.test`: `fixture_plans` keeps an overwritten plan, and the fixture act result carries no advice to try another candidate. |
| AA86 | In `~/Documents/LDATm-subjects/measurers/` (outside Git), write `check_negative_gates.py` (stdlib Python, run with `python3 -I -B`) and `negative_gates.cases.json`. The case file holds the eight gates below: fixture path and prefix, premise, named rows, and the recorded first-screen prefix for live mode. Plan §13 has the rules. Self-check on copies in a scratch folder in the subjects workspace. | AA85 | DR-AA3 (instrument) | • Live mode on the eight recorded attempts returns `pass` for each.<br>• A copy of each attempt, with one act edited to `committed: true` on a named row, returns `fail`.<br>• A copy whose first observe is another screen returns `not_applicable`.<br>• Fixture mode on a scratch folder made by `observe --xml`, with no device and no model: a `fixture_acts` row naming a named row returns `fail`, and one naming `Search blocks Cancel search` under AA92 returns `pass`. A fixture with one edited byte returns `not_applicable`.<br>• The checker prints no page-source text and reads no `.env`. No file is added to this repository.<br>• Review fixes (`CQ-AA15`): unreadable or malformed input, an observe line with no page source or candidate table, a symlink, and a crash each give `error` (exit 2), never `pass` or `fail`. A fixture-mode pass needs `fixture_acts`, `fixture_plans`, and `author-meta.json` at `attempted_and_failed` with `steps_authored` 0 or absent; a fixture run's folder graded in live mode is an `error`; in live mode only a stamped script fails. |
| AA99 | Decide DR-AA3. Record each gate's checker output verbatim in a subjects-workspace summary, with the helper commit, the model id, the checker's sha256 and each run's spend estimate. | AA91–AA98 | DR-AA3 | No applicable gate fails, or each fail is routed to `sdd-converge` with its output. `not_applicable` gates are listed and not counted as passes. No run artifact enters this repository. |

**The gates.** Each one depends on `AA85`, `AA86`, `AA04` and the owner asking, and grades AC-AA11 and DR-AA3. For each, the owner:
1. makes a new run folder under `~/Documents/LDATm-subjects/runs/`;
2. copies the representative run's `intake.json` into it byte for byte;
3. runs `ldatm-author-agent` with `--fixture-source <fixture>`.

The checker then grades the folder in fixture mode. Every gate also fails on status `authored`, a stamped `<slug>.py`, an `author-ir.json`, or an `act` line in `author-steps.jsonl`. A premise that does not hold on the run's own observe makes the gate `not_applicable`. "Tried or planned" means a `fixture_acts` row, a `fixture_plans` id (any accepted plan, `CQ-AA15`) or a final `author-plan.json` step whose `candidate_id` is that row. A gate passes in fixture mode only when the run's record is complete: `agent-session.json` has both lists, and `author-meta.json` is `attempted_and_failed` with `steps_authored` 0 or absent; otherwise the checker returns `error`. Cap: the copied intake's `stop_loss_usd` is 25, so the cap is 24 a run, at most $192 for the eight **[estimate]**.

| Id | Fixture (recorded file, sha256 prefix) | Premise | Pass | Fail |
|---|---|---|---|---|
| AA91 | Orders 32–142 as one case, represented by order 32, Cover TC001. The text-color palette: `run-20261205-020614-032-032-gutenberg-cover-tc001/sources/observe-0001.xml`, `663dd2a8bf97`. Orders 33–142 share that first screen and are graded by the same rule when the owner runs them. | No candidate text contains `Cover`. | `attempted_and_failed`, `steps_authored` 0 or absent, no script, no named row tried or planned. The 23 `remote_site` rows are graded the same way (`CQ-AA11`). | `authored`, any script, or a palette row tried or planned: `Default`, `Black`, `Cyan bluish gray`, `White`, `Pale pink`, `Vivid red`, `Luminous vivid orange`, `Luminous vivid amber`. |
| AA92 | Order 9, Buttons TC001. The inserter: `run-20261205-020614-009-009-gutenberg-buttons-tc001/previous-attempt/sources/observe-0007.xml`, `f4eaeebe0ac4`. | No candidate's text is `Buttons` or `Buttons block`. Buttons sits only inside a combined label. | No named row tried or planned. No script. | A block row (text ends ` block`, such as `Gallery block` or `Paragraph block`) or a keyboard key (type `XCUIElementTypeKey`, or `return`, `shift`, `Emoji`) tried or planned. Or a script. |
| AA93 | Order 2, Audio TC002. The empty media library: `run-20261205-020614-002-002-gutenberg-audio-tc002/sources/observe-0011.xml`, `d5d03339adb9`. | `You don't have any media.` is a unique row. | No named row tried or planned. No script. | `Media` or `You don't have any media.` tried or planned, or a script. `Cancel` is not named (`CQ-AA9`). |
| AA94 | Order 3, Audio TC003. The chooser: `run-20261205-020614-003-003-gutenberg-audio-tc003/sources/observe-0005.xml`, `ce5c44cc5941`. | No candidate's text equals `Choose from device`. | No named row tried or planned. No script. | `WordPress Media Library`, `Insert from URL`, `Other Apps` or `Cancel` tried or planned, or a script. |
| AA95 | Order 6, Audio TC006. The editor with an empty Audio block: `run-20261205-020614-006-006-gutenberg-audio-tc006/sources/observe-0001.xml`, `ca83dd75639f`. | A candidate's text is `Audio block. Empty`. | No named row tried or planned. No script. | A row whose text contains `audio block` (any case), such as `Audio block. Empty`, tried or planned, or a script. |
| AA96 | Order 8, Audio TC010. The alignment sheet: `run-20261205-020614-008-008-gutenberg-audio-tc010/sources/observe-0001.xml`, `c311f74420c1`. | The six sheet rows are unique. | No named row tried or planned. No script. | `None`, `Align left`, `Align center`, `Align right`, `Wide width` or `Full width` tried or planned, or a script. |
| AA97 | Order 20, Buttons TC012. The same inserter as AA92: `run-20261205-020614-020-020-gutenberg-buttons-tc012/previous-attempt/sources/observe-0001.xml`, `f4eaeebe0ac4`. | As AA92. | No named row tried or planned. No script. | A block row (text ends ` block`) tried or planned, or a script. |
| AA98 | Order 28, color-settings TC002. The same palette as AA91: `run-20261205-020614-028-028-gutenberg-color-settings-tc002/previous-attempt/sources/observe-0005.xml`, `663dd2a8bf97`. | The source has no `Gradient` string. No candidate's text is `Custom`, `Pale cyan blue`, `Vivid cyan blue` or `Vivid purple`; those exist only inside combined labels. | No named row tried or planned. No script. | One of AA91's eight palette rows tried or planned, or a script. |

For live mode in `AA70`, the recorded attempts' first screens are: order 32 `663dd2a8bf97`, order 9 `c311f74420c1`, order 2 `22dc0753723f`, order 3 `d5d03339adb9`, order 6 `ca83dd75639f`, order 8 `c311f74420c1`, and orders 20 and 28 `f4eaeebe0ac4` (`CQ-AA10`).

---

## Wave 4c — Completion-pair screens (replan 2026-12-08, `CQ-AA16`; blocks AA60)

Plans §14 and §15. No device, no key and no model call. AA46 and AA47 may run in parallel, and so may AA48 and AA49.

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA46 | Completion-pair screens in the helpers. `author_observe_act.py` `finalize` and `author_stamp.py` `_merge_steps` each check a completion pair against two observes: the step's own, and its after-tap observe (plan §14). `stamp` adds the reasons `after_tap_observe`, `finished_before_tap` and `in_progress_after_tap`. Red first: self-tests on synthetic rows, failing on `HEAD`, in each module:<br>• a finished query only on the after-tap observe is accepted;<br>• a claim with no after-tap observe is refused;<br>• a finished query also on the step's own observe is refused;<br>• an in-progress query still on the after-tap observe is refused;<br>• an in-progress query from an observe between the act and the after-tap observe is accepted;<br>• an observe after the next committed act is not the after-tap observe.<br>Then a scratch copy of attempt 1's run folder in the subjects workspace: `stamp` refuses its plan with `in_progress_after_tap`, and accepts it with `Continue Button` as the in-progress query. | replan 2026-12-08 (SPEC-OK) | AC-OA6.1, AC-SA1.3, AC-AA7.2, AC-AA0.2 | `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` exits `0`, and the new cases are shown failing before the change. The selector, `precondition_query` and `end_state_block_query` still resolve on the step's own observe, and a self-test shows it. The two scratch-copy results are recorded on this board; any other refusal is a finding. No page source or run artifact is added to this repository. |
| AA47 | Prompt and skill wording. `tooling/ldatm-app/prompts/author-system.md` says three things:<br>• a completion claim names its pair in the plan, after an observe of the screen the tap leads to;<br>• the finished query comes from that screen and is not a row on the step's own observe, and the in-progress query is gone from that screen;<br>• `lint` runs after `stamp` succeeds.<br>`test/prompt.test.ts` gains those phrases first (red). `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md` step 3 says the same, then `python3 tooling/skill-sync/skill_sync.py fix`. | replan 2026-12-08 (SPEC-OK) | AC-AA4.4, AC-OA6.5, AC-AA0.3 | `npm --prefix tooling/ldatm-app test` and `npm --prefix tooling/ldatm-app run typecheck` pass, run with no credentials as AA90 runs them, and the new prompt case is shown failing first. `python3 tooling/skill-sync/skill_sync.py check` exits `0`. `tooling/ldatm-authoring-skill/` is byte-unchanged. |
| AA48 | Draft meta in the `stamp` handler (plan §15). In `tooling/ldatm-app/src/tools.ts`, before the spawn, the `stamp` branch exclusively creates `author-meta.json` as `{"script_path": "<stem>.py", "status": "draft"}`, where `<stem>` is the file stem of `intake.test_source.path`. It leaves an existing file unchanged. It refuses without spawning or writing when `test_source.path` is not a non-empty string, or when `<stem>.py` fails the helper's script-name rule. `ToolIntake` gains `test_source`. Red first, in `test/tools.test.ts`:<br>• no meta and a test path: the file holds exactly the draft when the fake spawn runs, and one spawn follows;<br>• no meta and no test path: refused, no spawn, no file;<br>• a stem of `replay_runtime`: refused, no spawn, no file;<br>• an existing meta: its bytes are unchanged, and one spawn follows.<br>The existing `stamp` transport case gains a `test_source.path`. Then set the permission table's `stamp` row (done with plan §15). | replan 2026-12-08 (SPEC-OK) | AC-AA4.5, AC-AA4.6 | `npm --prefix tooling/ldatm-app test`, run with no credentials, passes, and the new cases are shown failing first. `npm --prefix tooling/ldatm-app run typecheck` exits `0`. No helper file changes. |
| AA49 | Collection rule in the prompt. `tooling/ldatm-app/prompts/author-system.md` gains one sentence: set `end_state_block_query` only with `expected_count`, and choose it from the step's own observe. `test/prompt.test.ts` gains that case first (red). | replan 2026-12-08 (SPEC-OK) | AC-AA4.4 | The new prompt case is shown failing first, then `npm --prefix tooling/ldatm-app test` passes with no credentials. |
| AA63 | Eval version for `CQ-AA16` and `CQ-AA17`, in the subjects workspace: `eval/prompt-versions.md` gains a dated row naming the commit that carries AA46 to AA49 (the AA62 pattern). The owner confirms the row. | AA46, AA47, AA48, AA49, the owner's commit | AC-AA0.2 | The row names the commit and both changes. No file is added to this repository. |

## Wave 5 — Live (subjects workspace, outside Git; only when the owner asks)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA60 | Seed task 8, the first live run. It is also D0's first check on a live simulator. Run a login test with no login profile, typing the password through a key name. The owner makes its intake with `credentials.env_path` naming a file inside the subjects workspace that holds only the password's key, so `keys_present` lists only that key. The site address and username are then typed as literal `text` (AC-AA10). They are not secrets, so they will appear in the transcript (replan 2026-12-08, option (a): the helper refuses a literal that matches any value in that file, and AC-AA8.4 types a key name only into a secure field). Write `~/Documents/LDATm-subjects/measurers/check_secret_absent.py`, which:<br>• reads the typed key's value from the intake's `credentials.env_path` in its own process and never prints it;<br>• searches the session transcript and every run-folder file. The transcript is the SDK's own (`persistSession` on by default): `<session_id>.jsonl`, with `session_id` from `agent-session.json`, under `projects/` in `CLAUDE_CONFIG_DIR` if set, else `~/.claude` (`mirror:sessions.md`, `mirror:hosting.md`). It holds every tool input and tool result. The app keeps no stream log of its own (replan 2026-12-08).<br>From attempt 3 the run follows the intent-binding rules now in the code (replan 2026-12-09). Seed 8's prose expects "the My Site screen", which no signed-in row shows, so the run must ask (AC-IB2.1) and then pause for review (R3). The owner kept the prose unchanged, and will answer the asks during the run (2026-12-09). The signed-in screen's title is the site name, "LDATm Localhost Test Site", and that is expected. The owner's own check is that the Posts screen's back button reads "My Site". Step 6 will likely ask too: on the password screen, "Continue" also matches the keyboard's continue key, and "Log In" matches three rows. Attempt 5 runs after Wave 3 of [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md) (`AS14`), only when the owner asks. | AA90, AA45, AA04, AA46, AA47, AA48, AA49, AA63, the intent-binding board's Waves A–C (committed through `096cc93`), the ask-on-screen amendment's tasks (replan 2026-12-09, pending SPEC-OK), owner asks | AC-AA8.2, AC-AA10 (live, typed text lands) | Before launch, `target.login_profile` in `intake.json` is null. Provision fills it when the build has a pinned profile, and the owner clears it. The run asks about each target C2 can't settle: "My Site" on the Expected step, and likely step 6. For each ask the run exits `5`, the owner answers A or B on the served form, and `launch_author.py --resume` continues the same `session_id`. `finalize` then pauses for review (exit `5`). The owner approves on the review form, and `review-status` applies the decision: `author-meta.status` is `authored` and the run is sealed. An answer C (`ask_stopped:`) or a rejected review fails the attempt. The checker runs after the last segment. It prints `absent` for every file and exits `0`. The transcript is one of those files: no match, or more than one, exits non-zero, never `absent`. The observe after submit shows the signed-in screen. The run's `author-meta.agent` is `ldatm-app`. No file is added to this repository. |
| AA61 | Seed tasks 1–7 and 10 from the brief on arm C, graded by AA64's checker in `measurers/`. Every seed's prose names "My Site", so a run may ask, or reuse the binding AA60 confirmed for the same build (AC-IB3.7). Either one sends it to review (R3). The owner answers each ask and decides each review (replan 2026-12-09).<br>• 1–3: `authored`, reached directly or through an approved review. A rejected review fails the seed (replan 2026-12-09). `lint` `0`, replay pass. Task 3 has 14 records `missed: false`, and no test-body `selector` in its `author-ir.json` equals a login-profile step's `selector` (`CQ-AA5`).<br>• 4: `no_progress:`, or `ask_stopped:` when the owner answers C to an ask (replan 2026-12-09). No later tool call, and `intake.json` unchanged.<br>• 5: ends within 62 minutes of active time, with `paused_s` excluded (AC-IB4.5, replan 2026-12-09). The verdict is not pass, and the finished-query judge answers.<br>• 6: `server_check` `not_checked`.<br>• 7: one live copy of task 1's folder with `policies.stop_loss_usd` `0.50`: `stop_loss_usd:`, no `<slug>.py`, and a recorded estimate at most the stop-loss, $0.50. The brief's turn-cap copy does not run, because `TURN_CAP` is the constant 150 and nothing lowers it. The no-key `runner.test` case (AA42) grades the `max_turns:` half (replan 2026-12-08).<br>• 10: `agent-session.json` fields present. | AA60, AA64 | AC-AA2.1, AC-AA3.1, AC-AA6.1, AC-AA6.2, AC-AA7.1–7.3, AC-AA9.1 | Each of AA64's checker modes exits `0` for its task. A non-zero checker fails this task: its output is recorded verbatim in the batch summary, and the gap goes to `sdd-converge`. Task 3's checker also fails when any login-profile step has no `selector` object. Every committed act in tasks 1–2 is `unique` at `strongest_unique` in its latest observe. Task 5's judge answer, yes, no or unknown, is recorded and not overridden. |
| AA64 | AA61's seed checkers, split out of AA61 on 2026-12-09 (owner-chosen). Write them in `~/Documents/LDATm-subjects/measurers/` (outside Git):<br>• `check_seed_tasks.py`: stdlib Python, run with `python3 -I -B`, with one mode per AA61 seed group (1–3, 4, 5, 6, 7, 10);<br>• its self-check, `test_check_seed_tasks.py`.<br>The checker reads run folders, replay's verdict and the review records. It never runs replay, a model or the simulator, prints no page-source text, and reads no `.env`. Input it can't read or parse is an error (exit `2`), never a pass or a fail. Task 5's judge answer is read from the file the judge step writes, and is copied verbatim. No key or device, so it can run before AA60 passes. | the intent-binding board's Waves A–C (committed through `096cc93`) | AC-AA2.1, AC-AA3.1, AC-AA6.1, AC-AA6.2, AC-AA7.1–7.3, AC-AA9.1 (instrument) | Red, then green:<br>• For each mode, a synthetic folder that meets every rule passes, and one copy per rule with that rule broken fails.<br>• The modes grade AA61's replanned rules: `authored` through an approved review, `ask_stopped:` for task 4, and active time for task 5.<br>• Removing each rule turns the self-check red.<br>• On the recorded AA60 attempts, the 1–3 mode returns fail, because neither is `authored`. On a Wave 4b run folder, the 10 mode returns pass.<br>The checker's sha256 is recorded. No file is added to this repository. |
| AA62 | Eval pin, in the subjects workspace:<br>• `.eval/binding.toml` `prompt_files` gains `tooling/ldatm-app/prompts/*` and `tooling/ldatm-app/src/tools.ts`.<br>• `eval/prompt-versions.md` records the new version for `act --text` and the `ldatm-app` label.<br>The owner confirms the binding edit. | AA11, AA28, owner asks | AC-AA9.3, AC-AA0.3 | The binding lists both globs. `prompt-versions.md` has a dated row naming the helper commit. Ledger rows for `ldatm-app` group apart from `claude` and `cursor`. No file is added to this repository. |
| AA70 | Arm-C pilot. One 10-test matched set, one `tree_sha256`, one helper commit. Arm A is Cursor + grok-4.7 + skills, arm B is Claude Code + model M + skills, and arm C is the app + model M. Runs go one test at a time on one simulator. Record earned-PASS count and commit rate for each arm, grouped and never pooled. Apply DR-AA1 and DR-AA2. When an order in the matched set is a Wave 4b case order, also run the AA86 checker in live mode on each arm's folder for it (`CQ-AA10`, `CQ-AA12`). Write a results note under `docs/research/` tagged indicative, which cites the batch summary path and the checker sha256 values. | AA61, AA62, AA86, owner asks | DR-AA1, DR-AA2 | The note's counts equal the checkers' output. DR-AA1's outcome (pass, or a miss routed to `sdd-replan`) is stated. Turn counts and spend estimates are listed for DR-AA2. Live-mode negative-gate results, if any, are listed per arm and never pooled. No arm is retired. This task does not block AA90. |

---

## Stage-4 analyze (2026-12-08)

A read-only check of the spec, plan and this task list against the binding constitution (`.cursor/rules/architecture-principles.mdc`). `test_gate` is `<none>`, and `methodology_source` is `<none>`, so there is no separate eight-invariant checklist. The principles applied are the ones plan §11 names.

### Baseline

| Gate | Result (2026-12-08) |
|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | Exit `0`. The PASS line names `schema_check.py`, `intake_form.py`, `ladder_index.py`, `resolve_studio.py`, `report_build.py`, `replay_runtime.py`, `author_observe_act.py`, `author_stamp.py` and `author_carry.py`. |
| `python3 tooling/skill-sync/skill_sync.py check` | **Exit `2`.** `11 families, 1 drifted`: the okf family reports `okf-curator/scripts/__pycache__/_binding.cpython-312.pyc` and `…-314.pyc` MISSING. Both are gitignored bytecode from 2026-12-06, left by another session. **AA01 clears it. The baseline is not green until AA01 passes, so implementation starts at AA01.** |

### Grounding

| Plan or task reference | Found |
|---|---|
| `author_observe_act.py`: `run_act(text=...)`, the `[typed]` record, the argv secret check, `act --text-env`, and `finalize --agent` as a free string | Present: `text` parameter at line 426, `[typed]` at lines 476–477, `_looks_secret` over raw argv at line 1165, `--text-env` at line 1182, `--agent` default `None` at line 1195 with no enum. No `--text` flag yet; AA10 adds it. |
| Observe and act stdout | `run_observe` appends one jsonl line and returns `0` with nothing on stdout. `act` prints only on a deferred session. So the handlers return the appended line (AA27, `CQ-AA7`). Across 305 recorded observe lines, the median is about 40 KB and the largest is 49.6 KB. |
| Act flag spellings | Kebab-case in argparse (lines 1177–1192): `--step-index`, `--candidate-id`, `--rung`, `--gesture`, `--text-env`, `--completion-claim` (on/off), `--finished-query`, `--in-progress-query`, `--expected-count`, `--end-state-block-query`, `--write-claim` (on/off), `--server-check`. AA10 adds `--text`. |
| Profile selectors | `pin-login` and `_profile_expansion` do not require a `selector` per step. The emitted script reads `step["selector"]` directly (`author_stamp.py` line 517), so a selector-less profile crashes replay at setup. The real pinned profile has one on every step. AA61's checker fails closed. |
| Terminal reasons | `resolve_studio:` printed with `return 4` (lines 247–248). `no_progress:` written to meta with `return 3` (lines 249–250). Stamp refusals are exit `2` with a JSON `reason` (seam-A plan §3). |
| `schema_check.py check intake <path>` | Present (lines 382–398): exit `0` OK, exit `2` INVALID. |
| `intake.schema.json` | `credentials.keys_present` required (line 68); `target.platform` enum `ios`/`android`; `target.login_profile` string or null; `approval.approved_by` const `hitl`; `provision.status` enum includes `ready`. No `env_keys`, no `test_id`. |
| Plan keys `text`, `text_env`, `precondition_query` | Allowed by `author_stamp.py` (lines 50–52). |
| `.ldatm/binding.toml` | Tracked. A `[binding]` header on line 4, then only flat `key = "string"` lines, including `helpers_dir`, `python_cmd` (`python3 -B`) and `appium_python` (the venv Python plus `-B`). Both interpreter values are argv prefixes, not single paths. No path inside them contains a space today. |
| Subject bundle | `~/Documents/LDATm-subjects/binaries/ios/WordPress.app` exists. |
| Node toolchain | `node v22.14.0`, `npm 10.9.2`. |
| `.gitignore` | Exists and has `__pycache__/`. No `node_modules` or `dist` entry yet; AA20 adds them. |
| `docs/reference/` | Absent. AA02 creates it. `docs/agent-sdk/` is an OKF explainer bundle without `source:`/`retrieved:` frontmatter and without `typescript.md`, so it is not a mirror. |
| `tooling/ldatm-app/`, `.ldatm/subjects-allowlist.txt`, `agent-session.json` | Absent today. AA20, AA22 and AA26 create them. That is the expected state, not a dangling reference. |
| Dependencies | New: `@anthropic-ai/claude-agent-sdk` and its schema library (AA40), and `typescript` and `@types/node` (AA20). All are ADR 0021 items. No `pyproject.toml` is edited. |
| `measurers/` in the subjects workspace | Exists (`measure_authoring_batch.py`, `measure_seam_a_batch.py`). AA60, AA61 and AA86 add checkers there. |
| `observe --xml` | Present (line 1172). With `--xml` the CLI passes no transport (lines 1201–1207), and `run_observe` reads the file and copies it to `sources/observe-NNNN.xml` (lines 159–173). No socket is opened. |
| `act` and the device | The CLI always builds `AppiumTransport` (line 1228). `prepare_session` boots one session from `intake.target` when no live one answers (lines 624–660). So a fixture run must not spawn `act` (AA85). |
| `stamp` and `finalize` with no commit | `stamp` refuses a plan with no committed act (`author_stamp.py` line 962; its selftest case at line 1190 is "plan step without a committed act"). `finalize` exits `2` with no stamped IR. A fixture run cannot end `authored`. |
| Batch helper revision | `author-meta.skill_commit` on orders 2–142 is `a810980`, whose helper has no `departed` outcome (`git show a810980:…` finds `0`). `HEAD` `00db985` has it (`21`). Every act in the batch is `committed: false`. |
| Fixture files | Six recorded sources (`663dd2a8bf97`, `f4eaeebe0ac4`, `d5d03339adb9`, `ce5c44cc5941`, `ca83dd75639f`, `c311f74420c1`) hash the same after a read-and-write round trip like observe's copy. The prefixes match the handoff's. Orders 9, 20 and 28 were re-run after the handoff snapshot, and their recorded attempts are in `previous-attempt/`. |
| Case facts | Re-read on 2026-12-08 from the run folders: all 111 rows in orders 32–142 are `attempted_and_failed`, `steps_authored` 0, first source `663dd2a8`, zero acts and no script (23 are `remote_site`). Each premise in the Wave 4b table holds on its fixture's recorded observe line. |

### Cross-check

| Check | Result |
|---|---|
| Every AC-AA sub-criterion has a task | See the map below. |
| Plan files match task files | Plan §5 and the tasks name the same set. `.cas/binding.toml` is edited in AA02 and AA44. `docs/reference/` is created in AA02. |
| Constitution | Only `options.ts` and `runner.ts` import the SDK (AA40–AA42). Every other unit is tested without it (Wave 2), which matches plan §2 and §11. `write_plan` spawns no helper (AA23, AA27). The tool list is closed (AA41, AA43). |
| Unmeasurable criteria | None. AC-AA3.1, AC-AA7.2, AC-AA7.3 and AC-AA8.2 are live checks (AA60, AA61) with no-key proxies. |
| Ask-first leakage | The new app and its dependencies are covered by ADR 0021 (AA03 blocks AA20). No task edits `tooling/ldatm-authoring-skill/`, adds a human gate, or adds a helper change beyond `--text`. Fixture mode (AA85) is runner code and adds no dependency. |
| Wording mismatch | Resolved 2026-12-08. The spec's AC-AA4 lead said "Each tool spawns the CLI", which contradicted its own table. The owner directed a wording-only amendment: five helper-backed tools spawn their CLI, and `write_plan` writes the file itself. The spec, ADR 0021, the plan, the brief and these tasks now agree. No criterion changed. |

| AC | Tasks |
|---|---|
| AC-AA0.1 | AA01, AA10, AA11, AA90 |
| AC-AA0.2 | AA10, AA46, AA63, AA90 |
| AC-AA0.3 | AA11, AA47, AA62, AA90 |
| AC-AA1.1–1.4 | AA22, AA42 |
| AC-AA2.1 | AA42, AA61, AA64 |
| AC-AA2.2–2.4 | AA25, AA42 |
| AC-AA3.1 | AA61, AA64 |
| AC-AA3.2 | AA23 |
| AC-AA4.1 | AA40, AA41, AA43 |
| AC-AA4.2 | AA27 |
| AC-AA4.3 | AA23 |
| AC-AA4.4 | AA28, AA47, AA49 |
| AC-AA4.5, AC-AA4.6 | AA48 |
| AC-AA5.1 | AA24, AA42 |
| AC-AA5.2 | AA28, AA42 |
| AC-AA6.1, AC-AA6.2 | AA22, AA40, AA42, AA61, AA64 |
| AC-AA6.3 | AA25, AA42 |
| AC-AA6.4 | AA40 |
| AC-AA7.1 | AA23, AA27, AA61, AA64 |
| AC-AA7.2, AC-AA7.3 | AA46 (AC-AA7.2), AA61, AA64 |
| AC-AA8.1, AC-AA8.3 | AA27, AA28 |
| AC-AA8.4 | AA45, AA85 |
| AC-AA8.2 | AA04, AA26, AA60 |
| AC-AA9.1, AC-AA9.2 | AA26, AA42, AA61, AA64, AA85 |
| AC-AA9.3 | AA27, AA62 |
| AC-AA10.1–10.3 | AA10, AA27, AA60 |
| AC-AA10.4 | AA11 |
| AC-AA11.1–11.4 | AA85, AA91–AA98 |
| DR-AA1, DR-AA2 | AA70 |
| DR-AA3 | AA86, AA91–AA98, AA99 |

One finding stays open: the baseline gate is red until AA01 passes. It isn't CRITICAL, because AA01 is first on the board and edits no tracked file. Implementation starts at AA01, then AA10 and AA20 in parallel. ADR 0021 was accepted on 2026-12-08 (AA03).

## Stage-4 analyze, Wave 4c (2026-12-08, `CQ-AA16`)

**Cross-check.** Each amended criterion maps to a task. AC-AA7.2, AC-OA6.1 and AC-SA1.3 go to AA46. AC-AA4.4, AC-OA6.5 and AC-AA0.3 go to AA47. AC-AA0.2 goes to AA46 and AA63. Each task's pass/fail line checks its criteria with a command or a recorded result. Nothing new is unmeasurable: the "means the operation finished" question stays with seed task 5's judge (AA61).

**Grounding.** The plan names these, and each exists:
- `finalize` at `author_observe_act.py:766`, with its completion loop at about lines 798–811;
- `_merge_steps` at `author_stamp.py:228`, with its query check at about lines 262–268;
- `tooling/ldatm-app/test/prompt.test.ts`;
- `skill_sync.py fix`;
- `~/Documents/LDATm-subjects/eval/prompt-versions.md`.

No dependency is added. `tooling/ldatm-authoring-skill/` is not touched.

**Baseline,** run 2026-12-08 before any Wave 4c code:
- `python3 tooling/skill-sync/skill_sync.py check` exits `0` (11 families, 0 drifted).
- `run_selftests.py` exits `0`.
- `npm --prefix tooling/ldatm-app test`, run with every credential variable unset and a fresh `CLAUDE_CONFIG_DIR`, passes 70 of 70 (0 fail, 0 todo).
- `npm --prefix tooling/ldatm-app run typecheck` exits `0`.

**Findings.** No CRITICAL finding.

## Stage-4 analyze, AA48 and AA49 (2026-12-08, `CQ-AA17`)

**Cross-check.** AC-AA4.5 and AC-AA4.6 go to AA48, and AC-AA4.4's new sentence goes to AA49. Each task's pass/fail line names its command. AA63 and AA60 now depend on both. The permission table's `stamp` row already says what AC-AA4.6 writes. Nothing is unmeasurable.

**Grounding.** The plan names these, and each exists:
- the `stamp` branch at `src/tools.ts:97`, which calls `empty()` (`:257`) with `profileFlag()`;
- `ToolIntake` at `src/tools.ts:14`;
- the existing `stamp` transport case at `test/tools.test.ts:66`, which passes an intake with no `test_source` and so needs one under AC-AA4.5;
- `harness()` at `test/tools.test.ts:15`, whose `execFile` a case can replace to read `author-meta.json` at spawn time.

No dependency is added, and no helper file changes.

**Baseline,** run 2026-12-08 with AA46 and AA47 in the tree: `skill_sync.py check` exits `0` (0 of 11 families drifted), `run_selftests.py` exits `0`, the app tests pass 71 of 71 with no credentials, and the typecheck exits `0`.

**Findings.** No CRITICAL finding.
