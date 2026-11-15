# Handoff — LDATm MVP capability rehearsal, remainder after partial R06

**Date:** 2026-11-14. **Start here in a fresh session.** Law: [`mobile-test-automation-mvp-rehearsal.spec.md`](../specs/mobile-test-automation-mvp-rehearsal.spec.md). Tasks: [`mobile-test-automation-mvp-rehearsal.tasks.md`](mobile-test-automation-mvp-rehearsal.tasks.md). Results: [`../../research/mobile-test-automation-mvp-results.md`](../../research/mobile-test-automation-mvp-results.md).

Wave B is on `main`. Nothing has been pushed. Every number that lands in the results doc is indicative and is never ADR 0018 gate-2 evidence. Do not start the ADR 0018 bank-app spike. Do not send bank-app manual-test text, screenshots, UI trees, logs, or authored flows to a model.

## Ask once, before any capture

The Books look and the blank-page create-sheet tap path are stopped. The fresh session asks which remainder to run, and waits for one answer:

1. **Continue the other screens.** Record flow 1 from More through the confirmation screen as prerequisite not met: the custom-post-type entry is not visible on My Site in WordPress iOS 25.4.2. Then capture the blank-page confirmation and flows 3–5. Leave the kept captures in place.
2. **Stop wave C.** Do not drive more screens. The wave writer records the shortfall in results §2, including the R07 shrink note and the prerequisite-not-met line, and does not fill §3 from the partial corpus.

A bare yes is not an answer. Do not choose between these two inside the session.

## What is already done

The spec is signed. CQ1–CQ5 were answered individually on 2026-11-14 and are recorded under spec §8. CQ1 is the in-repo member-less skill family. CQ2 is the ten Bitwarden screens in §0.b. CQ3 is at least ⌈2n/3⌉ of n authored tests reaching three consecutive green replays; the registered selection sets n = 5, so the arithmetic is 4 of those 5, tagged `[estimate]`. CQ4 is 60 human-minutes or 25 US dollars per test, both `[estimate]`. CQ5 is at least 50 touched controls per app, `[estimate]`.

| Id | State | Where it lives |
|---|---|---|
| R01–R04 | Done | Results §0 and §1. |
| R05 | Closed, vault list unmet | §1. Last session `f834f5aa-2d83-4c85-8918-96bc6c00a782`. Do not retry the Bitwarden UI unless the human reopens R05. |
| R06 | Partial | Subjects captures below. Pass cell unmet. `R06-COMPLETE.json` is absent. §2 is empty. |
| R07 | Evidence only | `~/Documents/LDATm-subjects/captures/r06-wordpress/R07-SCOPE-SHRINK.md`. The shrink is not yet in §2. Do not drive Bitwarden. |
| R08 | Not started | Blocked until the human answers the question above and the kept-or-stopped capture set is closed. |
| R09 | Partial | `~/Documents/LDATm-subjects/corpora/r09-wordpress-vision/`. 55 crops (icon 26, text 26, disabled 3). One consumed More path is missing because that directory was moved. No look-alike crops and no dark-mode crops. |
| R10–R17 | Not started | R10 waits for a closed R06 capture set. R11 waits for R10. R12 waits for the device worktree after R07. R13 waits until wave C has merged. |

UiAutomator2 8.7.3 stays uninstalled. §2–§6 are empty.

## Captures to keep

Under `~/Documents/LDATm-subjects/captures/r06-wordpress/`. Lossless WebDriver PNGs, `screenshotQuality` 0, iPhone 16 / iOS 18.0, UDID `55642314-E93F-45CA-AD8C-0690A988F927`.

| Screen | State |
|---|---|
| `01-custom-post-preserve-publish-statuses/01-my-site` | Kept |
| `02-create-blank-page/01-my-site` | Kept |
| `02-create-blank-page/02-create-content-sheet-page` | Kept |
| `02-create-blank-page/03-template-picker-blank-page` | Recorded absent. The picker did not appear. |
| `02-create-blank-page/04-page-title` | Kept |
| `02-create-blank-page/05-publish` | Kept |
| `02-create-blank-page/06-pre-publish-confirmation` | Kept |

`_pre-cpt/` and `_false-absent-2026-11-14/` stay on disk as evidence of earlier passes. Do not promote them into the kept set. The false-absent tree includes a More capture whose page source does not contain Books, and a burst of `appeared: false` files for screens that were not opened. Do not write `R06-COMPLETE.json` from those files.

## Stopped paths

- **Blank-page create sheet.** Three failures. The app showed "An error occured / Something went wrong" and the sheet did not open again. Sessions include `b9c89cf1-662c-4adc-9fa4-208c92fdd1ab` and `a497338d-dabf-4501-a082-765d0853b357`. Do not repeat that tap path.
- **Books on More.** The local site has public REST post type `book` (label Books, rest base `books`), left registered. WordPress iOS 25.4.2 (`CFBundleShortVersionString` 25.4.2, source tag `25.4.2`) builds More in `BlogDetailsViewController` from `postsRow`, `pagesRow`, `mediaRow`, and `commentsRow`. `blog.postTypes` is not read there. One pull-to-refresh, session `40846e54-ed19-4f28-b3af-8292e450f1d3`, still showed Posts, Pages, Media, Comments, and Site Settings. The tunnel for that refresh was already down (HTTP 530), so the app did not re-read types. There is no site setting to apply. Do not open More again to look for Books.

The simulator reaches the local site only through a temporary tunnel to `http://127.0.0.1:8888`. `localhost` from the app was rejected. Any tunnel from this session is down. Start a new one before a tap, and do not reuse a dead host.

## What the fresh session implements, after the answer

If the answer is **continue the other screens**: the device worktree captures `02-create-blank-page/07-confirmation-screen` only when the error dialog is absent, then flows 3, 4, and 5 in §0.a order. Conditional screens that do not appear are recorded absent. No screen is swapped. Flow 1 from More onward is the prerequisite-not-met record, not a new drive. Then R09 consumes the new appeared screens, R10 runs only after `R06-COMPLETE.json` lists every registered screen as kept, recorded absent, or prerequisite not met, and R12 runs on the device worktree after that capture pass. R08's writer then fills §2 and §3. R11 runs in the R04 container after R10, and only when the device worktree is not using the simulator.

If the answer is **stop wave C**: no new captures, no R10, no R11, no R12. The wave writer fills §2 with the R07 shrink, the kept-capture inventory, both stopped paths, and the unmet census, and leaves §3 as the partial-corpus counts or an explicit not-measured line. R13 still waits until that §2 commit is on `main`.

## How to run it

One supervisor. It assigns slices, checks each slice's red-then-green evidence, and merges. It does not implement task bodies. Three failures of the same step stop that slice and return to sdd-replan.

Cut new worktrees from `main` with `git worktree add` under `/Users/rajnishkhatri/Documents/LDATm-worktrees/`. Do not reuse `rehearsal/r06-device-captures`, `rehearsal/r09-vision-corpus`, or the older rehearsal worktrees. Those branches had empty repository diffs and were not merged. Subjects evidence is the captures and the corpus, not a git commit.

| Wave | Branch that merges | Writes | Other worktrees |
|---|---|---|---|
| C, if continued or closed | `rehearsal/wave-m2-m3` | Results §2 and, if captures were closed, §3. This agent performs R08 and is the only committer of those sections. | A new device worktree and a new vision worktree. They do not commit the results doc. |
| D1 | `rehearsal/r13-authoring-skill` | Skill source, manifest, both projections. No results section. | none |
| D2 | `rehearsal/wave-m1` | Results §4. R14, R15, R16 stay on this one worktree. | none |
| E | `rehearsal/r17-results-close` | Results §5 and §6. | none |

Before each merge, `python3 tooling/skill-sync/skill_sync.py check` exits 0. `test_gate` is `<none>`. Reject any diff that puts harness code, screenshots, UI trees, templates, expected-text corpora, or credentials into this repository. Do not push unless the human asks.

## Machine facts already on this Mac

Do not reinstall these. Record a deviation in §1 before any new measurement if a pin is no longer true.

- Node `v22.14.0`. Xcode 16.0 (build 16A242d). WordPress.app `25.4.2`.
- Appium prefix: `~/Documents/LDATm-subjects/toolchains/appium`. `APPIUM_HOME` is `.../toolchains/appium/home`. Python venv: `.../toolchains/appium-venv` (Python 3.14.7).
- WebDriverAgent derived data: `.../toolchains/appium/wda-derived`. Product `WebDriverAgentRunner-Runner.app`. The successful prebuild passed `OTHER_CODE_SIGN_FLAGS=--strip-disallowed-xattrs` after codesign rejected `com.apple.provenance`. The prebuild used destination id `55642314-E93F-45CA-AD8C-0690A988F927`.
- WordPress app: `~/Documents/LDATm-subjects/binaries/ios/WordPress.app`. Local site: `~/Documents/LDATm-subjects/wordpress-localhost/` on `127.0.0.1:8888`, title "LDATm Localhost Test Site".
- Vision venv: `~/Documents/LDATm-subjects/toolchains/vision-venv`. Container name `ldatm-vision-amd64`, image `ldatm-vision-amd64:r04`.
- cloudflared binary: `~/Documents/LDATm-subjects/toolchains/cloudflared/cloudflared`. No tunnel is left running.
- Bitwarden checkout `~/Documents/LDATm-subjects/src/bitwarden-ios` at `59f98219ad9299b63cbe4493e065710eb4235b29`. Leave this tree alone unless R05 is reopened.
- Container `ldatm-vaultwarden` is `vaultwarden/server` 1.37.5. Synthetic account file: `~/Documents/LDATm-subjects/secrets/bitwarden.env`, mode 600. Never print that file, and never copy a password, token, or recovery code into this repository or into a prompt.
- Check free space before a capture wave. `git status` and `git diff` hang on this checkout while files are iCloud-evicted (`ls -lO` shows `dataless`). Download with `brctl download` before a full status. `git rev-parse` and `git log` do not need that download.

## Fresh-session prompt

Read `docs/sdd/plans/mobile-test-automation-mvp-rehearsal.handoff.md` and ask the one remainder question before any capture. Act as supervisor. One new git worktree per implementing agent, cut from `main`. Do not reuse the empty R06 and R09 branches. Merge only `rehearsal/wave-m2-m3` for the results sections. Do not retry R05, the blank-page create-sheet taps, or a Books row on More. Do not push.
