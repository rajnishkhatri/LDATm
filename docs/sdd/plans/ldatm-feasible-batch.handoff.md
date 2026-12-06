# Handoff — one Glance, 83 feasible WordPress TC tests

**Date:** 2026-12-05. **Start the next session with `/ldatm-lifecycle`.** Do not implement in the session that is reading this file. Open one Glance. Do not open a second one after the human approves it.

Governance: OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**. Do not print `.env` or credential values. Do not write run artifacts, page source, screenshots, or captures into this Git repository.

## What this batch is

83 of the 142 exported WordPress TC prose tests. A case is in this queue when its stated prerequisite is already true on the local subject. The eight audio cases are included. The simulator has the tones, and the media library has them too.

Corpus order is kept. The first row is still audio TC001. Missing numbers are the 59 cases left in the 142 plan.

| Piece | Path |
|---|---|
| This queue, status `not_approved` | `~/Documents/LDATm-subjects/corpora/wordpress-tc-export/batch-plan-feasible.json` |
| Full 142 queue, do not open it | `~/Documents/LDATm-subjects/corpora/wordpress-tc-export/batch-plan.json` |
| Glance driver | `~/Documents/LDATm-subjects/runs/batch_glance_tc142.py` |
| Prose | `~/Documents/LDATm-subjects/corpora/wordpress-tc-export/tests/` |

Counts: **83** tests, **83** `self_hosted`, **0** `remote_site`. Parent plan `wordpress-tc-142`, corpus `05d6615b03c6d7c6806a5c450bae50729be42909`.

| Source | Tests |
|---|---|
| `gutenberg/audio.md` | 8 (orders 1–8) |
| `gutenberg/buttons.md` | 19 |
| `gutenberg/color-settings.md` | 4 (orders 28–31) |
| `gutenberg/cover.md` | 8 (order 35, video background, stays out) |
| `gutenberg/drag-and-drop-blocks.md` | 2 |
| `gutenberg/editor-theme.md` | 7 |
| `gutenberg/embed.md` | 1 (TC002; TC001 stays out) |
| `gutenberg/file.md` | 12 |
| `gutenberg/group.md` | 6 |
| `gutenberg/inserter.md` | 1 |
| `gutenberg/shortcode.md` | 1 |
| `gutenberg/unsupported-block-editing.md` | 1 (TC006 only) |
| `gutenberg/verse.md` | 4 |
| `gutenberg/writing-flow/` | 9 |

## Already on the subject

Do not rebuild `baseline.sql`. `reset-state.sh` restores the seeded snapshot.

- Local site `http://ldatm-wp.test`, signed in as `ldatm_admin`.
- Media library: `ldatm-tone-a.m4a`, `ldatm-tone-b.m4a`, `ldatm-image.png`, `ldatm-file.txt`.
- Published post **Seeded Audio File**, containing the `ldatm-tone-a` audio block.
- iPhone 16 `55642314-E93F-45CA-AD8C-0690A988F927`: both tones are under Files → On My iPhone. `ldatm-tone-a` is in Recents. The booted iPad does not have these files. The Glance driver picks the booted iPhone 16. If that phone is not booted, stop. Do not run this batch on the iPad.
- Themes installed and not activated: Blask (`blask-wpcom`), Seedlet, TT1 Blocks. Twenty Twenty-Five stays active.

## Left in the 142 plan

59 cases. Their prerequisite is a WordPress.com, Jetpack, or Atomic site, or a Premium or Business plan: gallery, image, video, media-text, mentions, synced patterns, VideoPress, embed TC001, Cover's video-background case, and unsupported-block TC001–TC005. Do not add them to this form.

## Controls this batch still does not have

Record the abort and continue. Do not invent the control, a login, or a plan.

- The audio chooser has WordPress Media Library, Insert from URL, Other Apps, and Cancel. It has no control named Choose from device.
- Buttons is inside one combined inserter label after Row. It is not its own row.
- On the text-color palette, blue, purple, Custom, and Gradient are not unique controls.
- After Align is tapped, Align is no longer unique, so that step does not commit.

## One form, one approval

Start only this process:

```bash
python3 ~/Documents/LDATm-subjects/runs/batch_glance_tc142.py \
  --plan ~/Documents/LDATm-subjects/corpora/wordpress-tc-export/batch-plan-feasible.json
```

Read `url` from the `BATCH_GLANCE_READY` line. It must say `"tests": 83`. Open that URL once in the IDE internal browser. Do not click any control. Do not `POST /submit`. Do not call `intake_form.py apply-json`.

Do not run the driver without `--plan`. That opens the 142-test form. Do not run `intake_form.py preflight` or `intake_form.py start`. Do not run `runs/_batch_glance.py`.

The human may clear rows before clicking. Accept the batch only when `BATCH_APPROVED` names a new `batch-<stamp>` and `batch.json` lists the same count as the checked rows. The driver writes `runs/.batch-active` only on that POST.

Profile on the form: Single (1×). Resolve walkthrough off. If a control cannot be located, abort that test and continue. If the subject cannot boot, stop that test. If replay uses a weaker rung, amber and continue. Stop-loss **60 min / $25 per test**.

## After the click

Do not open another Glance. Do not reuse `batch-20261205-020614` or any earlier batch folder. Walk the new `batch.json` `tests` in order, one simulator, one test at a time:

1. `intake_form.py provision --run-dir <run_dir> --subjects-root ~/Documents/LDATm-subjects`
2. Enter `ldatm-author` only when `provision.status` is `ready`. A readiness `failed` or `invalid` stops that run before authoring. Continue with the next row.
3. `ldatm-replay`, then `ldatm-report`.
4. Skip a row that already has `verdict.json`.

Follow `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md`: `author_observe_act.py` for observe, act, and finalize; `author_stamp.py stamp` is the only writer of `<slug>.py`. Do not type `author-meta.json` clocks yourself.

## Do not

- Do not approve the Glance.
- Do not open a second form.
- Do not commit during the run.
- Do not put page source, screenshots, `.env`, or credentials into this repository or into the session report.

---

**Next session first message (copy-paste):**

```text
/ldatm-lifecycle

Handoff: docs/sdd/plans/ldatm-feasible-batch.handoff.md
Open one Glance with batch_glance_tc142.py --plan batch-plan-feasible.json for the 83 feasible WordPress TC tests, including the eight audio cases. I will click Approve & Start once. Do not click it. Do not open the 142-test plan. After BATCH_APPROVED, provision, author, replay, and report one test at a time. Do not open a second Glance.
```
