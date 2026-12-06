# Handoff — failed TC142 WordPress tests

**Date:** 2026-12-04. **Snapshot:** 2026-12-04 9:02 PM CT. Open this file in a fresh session. Do not provision, author, replay, or open a Glance from the session that is reading it.

Governance: OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**. Do not print `.env` or credential values. Do not write run artifacts, page source, screenshots, or captures into this Git repository.

The approval handoff is [`ldatm-tc142-one-glance.handoff.md`](ldatm-tc142-one-glance.handoff.md). That Glance is already approved. This file is only the failure record.

## Snapshot

Read of `~/Documents/LDATm-subjects/runs/batch-20261205-020614/batch.json` and each run directory at 2026-12-04 9:02 PM CT. The last `verdict.json` `finished_at` is `2026-12-05T02:59:19Z` (order 142). The batch may still be flushing files after that stamp. This document classifies only the artifacts present at the snapshot. Re-read a run directory before treating a newer file as part of this set.

| | |
|---|---|
| Batch | `batch-20261205-020614` — 142 exported WordPress TC prose tests, one Glance |
| Approval | `2026-12-05T02:06:14Z`, channel `http_post`, `approved_by` `hitl` |
| Profile | Single. `on_unlocated_step` **abort**. `on_subject_unreachable` stop. `on_weaker_rung` amber_continue |
| Classified | **142 / 142** |
| Order 1 | `provision.status` `failed`. No `author-meta.json`. No `verdict.json`. Not retried |
| Orders 2–142 | `provision.status` `ready`. `author-meta.json` `attempted_and_failed`, `steps_authored` 0, `script_path` null. No replay script. `verdict.json` schema `1.0`, **FAIL**, `runs_executed` 0 |
| Replay cause | `cause_breakdown` is zero on all seven counts (runner, test, data, environment, infra, app, session_crash). The report projection schema-checks a verdict before it writes `verdict.json`. The blocker text is `failure_reason` |
| Skill tree on orders 2–142 | `a810980c27b07900a74a78fc833dc3172471093a` |

`reset-baseline` exited 0 on the ready runs, and the next run's first observe is often the previous run's last sheet. Orders 29–142 share one first page source (sha256 prefix `663dd2a8bf97`). That source is order 28's last observe: the text-color palette.

| Blocker | Orders | Tests |
|---|---|---|
| Host unreachable | 1 | 1 |
| Empty media library | 2 | 1 |
| No Choose from device | 3–4 | 2 |
| No Recents | 5 | 1 |
| Empty audio block | 6 | 1 |
| Align not unique after the gesture | 7 | 1 |
| Alignment sheet left open | 8 | 1 |
| Buttons not a unique row | 9–19, 25–27 | 14 |
| No control opens Gutenberg on the web | 20–24 | 5 |
| Color palette | 28–31 | 4 |
| Text-color palette left open | 32–142 | 111 |
| Prose names a site the local subject is not | 50, 101–108, 110–118, 138–142 | 23, already inside the 111 |

The 111 palette-left-open rows are one screen, not 111 missing blocks. Cover, device-image, Gallery, Group, File, and the later families were not observed on their own screens.

## Host unreachable — order 1 (1 test)

**Representative run:** `run-20261205-020614-001-001-gutenberg-audio-tc001`. Audio TC001, upload from the device library.

`provision.status` is `failed`. Pins verified. The readiness check `stable-host` exited 1, `cause_on_fail` `infra`, detail `host_unreachable`. Intake notes: "Readiness did not pass." Policy `on_subject_unreachable` is stop. The run has no author-meta and no verdict, and nothing in the directory is a second attempt.

Orders 2–142 record `provision.status` `ready`. The outage is the record for order 1. It is not a fixture change.

## Empty media library — order 2 (1 test)

**Representative run:** `run-20261205-020614-002-002-gutenberg-audio-tc002`. Audio TC002, step 2, "Tap option WordPress Media Library and choose an audio file."

The media library screen's unique id is "You don't have any media." No audio-file control is present on the id, text, or structural rungs. `failure_reason` records that the attachment list is empty after reset-baseline. Policy: `on_unlocated_step` abort. No script was stamped.

**Change:** seed an audio attachment into the baseline that reset-baseline restores. Until that file is in the library, this test aborts on the same screen.

## No Choose from device — orders 3–4 (2 tests)

**Representative run:** `run-20261205-020614-003-003-gutenberg-audio-tc003`. Audio TC003 and TC004. The step names "Choose from device."

The chooser's unique controls are WordPress Media Library, Insert from URL, Other Apps, and Cancel. No control is named Choose from device. Policy: `on_unlocated_step` abort.

Order 3's first observe was still the empty library from order 2; it opened this chooser and aborted there. Order 4 started on the chooser (`run-20261205-020614-004-004-gutenberg-audio-tc004`).

**Change:** the chooser needs a unique control named Choose from device. Other Apps is a separate control already on the screen. Seeding the media library removes order 2's blocker and leaves this one in place.

## No Recents — order 5 (1 test)

**Representative run:** `run-20261205-020614-005-005-gutenberg-audio-tc005`. Audio TC005. The step inserts an audio file from the device.

Other Apps opened the document picker on Recents. The unique text is "No Recents" and "Recently opened documents will appear here." No audio-file control is on the id, text, or structural rungs. Policy: `on_unlocated_step` abort.

**Change:** put an audio file on the simulator where this picker can list it. That is device fixture data. It is separate from the WordPress media library in order 2.

## Empty audio block — order 6 (1 test)

**Representative run:** `run-20261205-020614-006-006-gutenberg-audio-tc006`. Audio TC006, "Replace the selected files." The step taps an existing Audio block that has a file.

The editor shows "Audio block. Empty" and an empty post title. No filename, and no filled audio-file control, is unique on the id, text, or structural rungs. Policy: `on_unlocated_step` abort.

**Change:** the baseline needs a post that already contains an audio file. An empty Audio block does not satisfy this step.

## Align not unique after the gesture — order 7 (1 test)

**Representative run:** `run-20261205-020614-007-007-gutenberg-audio-tc007`. Audio TC007. The step presses the Alignment toolbar button.

Align was located on the structural rung. The tap opened a sheet whose unique rows are None, Align left, Align center, Align right, Wide width, and Full width. The act did not commit (`committed` false, `deadline_hit` true, deadline 15s). `failure_reason` begins `uncommitted:` and says Align was not unique after the gesture. `author-meta` status is still `attempted_and_failed`. The reason ends with `on_unlocated_step` abort. No script was stamped.

**Change:** Align has to be one unique control at commit time. The sheet is already on screen. Re-authoring while Align stays non-unique after the gesture repeats this abort.

## Alignment sheet left open — order 8 (1 test)

**Representative run:** `run-20261205-020614-008-008-gutenberg-audio-tc010`. Audio TC010. The step inserts an audio file from the device.

The first observe is order 7's alignment sheet (same page source, sha256 prefix `c311f74420`). Unique rows are None, Align left, Align center, Align right, Wide width, and Full width. No audio-file control is on that sheet. Policy: `on_unlocated_step` abort. The `failure_reason` also says the device document picker shows No Recents. That picker is order 5's observe; order 8's observe is the sheet.

**Change:** dismiss the alignment sheet so the first observe is the editor again. The device audio file from the No Recents blocker still has to be present before this step can choose one.

## Buttons not a unique row — orders 9–19 and 25–27 (14 tests)

**Representative run:** `run-20261205-020614-009-009-gutenberg-buttons-tc001`. Buttons TC001–TC011 and TC017–TC019. Each aborted on step 1, "Add Buttons block."

The screen is the block inserter. Unique block rows: Paragraph, Heading, More, Image, Video, Page Break, Separator, List, Quote, Media & Text, Preformatted, Gallery. The software keyboard's letter keys are unique on the same screen. Buttons is not its own row. The page source holds Buttons inside one combined label with the blocks past Gallery ("Buttons block Latest Posts block Verse block Cover block …"). Order 9's `failure_reason` says no search field is present; the unique id on that observe is the combined label "Search blocks Cancel search." Policy: `on_unlocated_step` abort.

Order 9 reached this inserter from the alignment sheet. Orders 10–19 and 25–27 started on that same inserter page source (sha256 prefix `f4eaeebe0ac4`). Orders 20–24 used the same screen and are the next blocker.

**Change:** the inserter has to expose Buttons as its own unique row. The combined label is one node. Seeding media or dismissing the palette does not add that row.

## No control opens Gutenberg on the web — orders 20–24 (5 tests)

**Representative run:** `run-20261205-020614-020-020-gutenberg-buttons-tc012`. Buttons TC012–TC016. Step 1 is "Open gutenberg web, add Buttons block."

The screen is the same mobile inserter as the Buttons rows above. No unique control on it opens Gutenberg on the web. Policy: `on_unlocated_step` abort.

**Change:** this screen needs a unique control that opens Gutenberg on the web. The inserter's block rows do not include one. Leave these five aborted until that control exists.

## Color palette — orders 28–31 (4 tests)

**Representative run:** `run-20261205-020614-028-028-gutenberg-color-settings-tc002`. Color-settings TC002, TC003, TC005, TC006.

Order 28 started on the inserter and ended on the text-color palette. Orders 29–31 started on that palette. Policy: `on_unlocated_step` abort.

Unique named rows on the palette: Default, Black, Cyan bluish gray, White, Pale pink, Vivid red, Luminous vivid orange, Luminous vivid amber. Orders 28 and 29 record the unique swatches as `#000000`, `#abb8c3`, `#ffffff`, `#f78da7`, `#cf2e2e`, `#ff6900`, and `#fcb900`.

The same page source contains one combined label that continues through "Pale cyan blue Vivid cyan blue Vivid purple Custom" and "Vertical scroll bar, 3 pages." Blue and purple are not unique rows (order 28, "Select one of the last solid colors (blue or purple)"). Custom is not a unique button (orders 29 and 31, "Press Custom color picker"). The word Gradient does not occur on this source (order 30, `run-20261205-020614-030-030-gutenberg-color-settings-tc005`, "Select gradient segment").

**Change:** Custom, the blue swatches, and Vivid purple have to be their own unique controls. Gradient has to be a control on this palette; the source has no Gradient string. That is palette or theme fixture. The combined label and the three-page scroll bar are already on the screen.

## Text-color palette left open — orders 32–142 (111 tests)

**Representative run:** `run-20261205-020614-032-032-gutenberg-cover-tc001`.

The first observe of every run from order 29 through order 142 is one page source (sha256 prefix `663dd2a8bf97`), order 28's palette. Orders 29–31 are the color-palette blocker above, because their step asks for a swatch on that palette. Orders 32–142 ask for something else and abort on step 1. `failure_reason` lists the seven hex swatches as the visible unique buttons and ends with `on_unlocated_step` abort. `reset-baseline` had exited 0. No script was stamped. `runs_executed` is 0.

Cover orders 32–40 are this sheet. Their `failure_reason` text says Cover is not a unique button (32, 35–36), that no control opens the web editor (33–34, 37–38), or that Choose from device is missing and the device picker previously showed No Recents (39–40). The observe is the palette. The words "Cover block" appear in order 9's inserter label. These nine runs did not open that inserter.

Families whose first observe is this palette:

| Orders | Tests | Source |
|---|---|---|
| 32–40 | 9 | `gutenberg/cover.md` |
| 41–42 | 2 | `gutenberg/drag-and-drop-blocks.md` |
| 43–49 | 7 | `gutenberg/editor-theme.md` |
| 50–51 | 2 | `gutenberg/embed.md` |
| 52–63 | 12 | `gutenberg/file.md` |
| 64–73 | 10 | `gutenberg/gallery.md` |
| 74–79 | 6 | `gutenberg/group.md` |
| 80–87 | 8 | `gutenberg/image.md` |
| 88 | 1 | `gutenberg/inserter.md` |
| 89 | 1 | `gutenberg/media-interaction.md` |
| 90–100 | 11 | `gutenberg/media-text.md` |
| 101–108 | 8 | `gutenberg/mentions.md` |
| 109 | 1 | `gutenberg/shortcode.md` |
| 110–113 | 4 | `gutenberg/synced-patterns.md` |
| 114–119 | 6 | `gutenberg/unsupported-block-editing.md` |
| 120–123 | 4 | `gutenberg/verse.md` |
| 124–128 | 5 | `gutenberg/video.md` |
| 129 | 1 | `gutenberg/writing-flow/block-insertion.md` |
| 130–132 | 3 | `gutenberg/writing-flow/rich-text-formatting.md` |
| 133–137 | 5 | `gutenberg/writing-flow/splitting-merging.md` |
| 138–142 | 5 | `jetpack/videopress.md` |

The baseline reset and the simulator sheet are separate states. `reset-baseline` exits 0 and leaves the sheet up, so the next test's first observe is coupled to the previous test's last screen.

**Change:** dismiss the text-color palette, or relaunch so it is not the first screen, before any of these 111 tests are authored again. Re-authoring while this page source is the first observe repeats the abort. A per-block fixture is a later question, after a run actually observes that block's screen.

## Prose names a site the local subject is not — 23 tests inside the palette set

**Representative run:** `run-20261205-020614-050-050-gutenberg-embed-tc001`.

On these rows `failure_reason` starts with "The prose names a site the local subject is not." and then aborts on the palette, the same way as the rest of orders 32–142. `subject_fit` is `remote_site`. Policy: `on_unlocated_step` abort.

| Orders | Source |
|---|---|
| 50 | `gutenberg/embed.md` TC001 |
| 101–108 | `gutenberg/mentions.md` TC0001–TC0008 |
| 110–113 | `gutenberg/synced-patterns.md` TC001–TC004 |
| 114–118 | `gutenberg/unsupported-block-editing.md` TC001–TC005 |
| 138–142 | `jetpack/videopress.md` TC001, TC003–TC006 |

Order 119, unsupported-block-editing TC006, is `self_hosted` and does not carry that prefix. It sits only in the palette-left-open section (`run-20261205-020614-119-119-gutenberg-unsupported-block-editing-tc006`).

**Change:** dismissing the palette leaves this second blocker. The local subject is not the site the prose names. Do not invent a login and do not swap the app. No media fixture, device file, or unique row on the local subject removes it. Leave the 23 recorded.

## Do not redo

- The approved Glance. `batch-20261205-020614` is the approved batch. Do not open a second form.
- Order 1's host outage as if the host were still down. Orders 2–142 reached `provision.status` `ready` after that failure. Keep order 1 as the outage record.
- A test whose blocker above is unchanged. Empty library, missing Choose from device, No Recents, empty Audio block, non-unique Align, the alignment sheet, Buttons as a combined label, no web-Gutenberg control, the palette's missing unique swatches and missing Gradient, the palette left open, and the 23 remote-site rows.
- The locator ladder. A second Glance. A replay of this batch in the session that is removing a blocker.

## Fresh session start

Open `docs/sdd/plans/ldatm-tc142-failed-tests.handoff.md`. The batch run `~/Documents/LDATm-subjects/runs/batch-20261205-020614/` is the evidence: `author-meta.json` `failure_reason`, `verdict.json`, and order 1's `stable-host.detail`. Removing a blocker is a change to subject data, a device fixture, or a missing unique control. That change is separate from re-authoring. Re-author only the rows whose screen would be different after the change, in a later session.
