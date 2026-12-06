# Handoff — one Glance, one approval, 142 WordPress TC prose tests

**Date:** 2026-12-04. **Start the next session with `/ldatm-lifecycle`.** Do not implement. Open one Glance. Do not open a second one after the human approves it.

Governance: OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**. Do not print `.env` or credential values. Do not write run artifacts, page source, screenshots, or captures into this Git repository.

## What is already on disk

Prepared 2026-12-04. Nothing in this queue has been approved. No `intake.json` exists for these prose files.

| Piece | Path |
|---|---|
| Prose, one file per case | `~/Documents/LDATm-subjects/corpora/wordpress-tc-export/tests/` (142 files) |
| Queue, status `not_approved` | `~/Documents/LDATm-subjects/corpora/wordpress-tc-export/batch-plan.json` |
| Glance driver | `~/Documents/LDATm-subjects/runs/batch_glance_tc142.py` |
| Exporter | `~/Documents/LDATm-subjects/scripts/export_wordpress_tc_prose.py` |

The queue is the `wordpress-mobile/test-cases` corpus at `05d6615b03c6d7c6806a5c450bae50729be42909`, split into the intake shape (title, prerequisites, steps, expected outcome). Order is corpus path order, then case order inside each file. The first row is `001-gutenberg-audio-tc001.md` (upload an audio file from the device library).

Counts on the plan: **142** tests, **119** `self_hosted`, **23** `remote_site`. The 23 name a WordPress.com, Jetpack, or Atomic site: embed TC001, all 8 mentions, all 4 synced patterns, unsupported-block TC001–TC005, and all 5 VideoPress cases. Unsupported-block TC006 stays `self_hosted` (own username and password).

This is not the ten-test AgentTests batch and not the stamp measurement. Do not reuse `batch-20261203-204043` or any earlier `batch-202611*` / `batch-20261203-*` folder. Do not record DR-SA1 or DR-SA2 from this queue.

A Glance listener was started in the authoring session and **closed without approval**. Do not browse `http://127.0.0.1:53585/`. That token died with the process.

## One form, one approval

The intake port is still one `intake.json` per run. The Glance driver is the adapter: one HTML form, one human click, then one `intake.json` per checked row, written by `intake_form.build_intake_manifest` with `channel` `http_post` and `approved_by` `hitl`.

Start only this process:

```bash
python3 ~/Documents/LDATm-subjects/runs/batch_glance_tc142.py
```

Read `url` from the `BATCH_GLANCE_READY` line. Open that URL once in the IDE internal browser. Do not click any control. Do not `POST /submit`. Do not call `intake_form.py apply-json`.

Do not also run `intake_form.py preflight` or `intake_form.py start`. That path is one test, one form, one approval. Do not run `runs/_batch_glance.py`. That form is the ten AgentTests.

The human may clear rows before clicking. Accept the batch only when `BATCH_APPROVED` names a new `batch-<stamp>` and `batch.json` lists the same count as the checked rows. The driver writes `runs/.batch-active` only on that POST.

Profile on the form: Single (1×). Resolve walkthrough off. If a control cannot be located, abort that test and continue. If the subject cannot boot, stop that test. If replay uses a weaker rung, amber and continue. Stop-loss **60 min / $25 per test**.

## After the click

Do not open another Glance. Walk `batch.json` `tests` in order, one simulator, one test at a time:

1. `intake_form.py provision --run-dir <run_dir> --subjects-root ~/Documents/LDATm-subjects`
2. Enter `ldatm-author` only when `provision.status` is `ready`. A readiness `failed` or `invalid` stops that run before authoring. Continue with the next row.
3. `ldatm-replay`, then `ldatm-report`.
4. Skip a row that already has `verdict.json`.

Follow `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md`: `author_observe_act.py` for observe, act, and finalize; `author_stamp.py stamp` is the only writer of `<slug>.py`. Do not type `author-meta.json` clocks yourself.

For a `remote_site` row the human left checked: do not invent a WordPress.com or Jetpack login, and do not swap the app. The prose already says the local site is not that site. Record the result and continue.

## Do not

- Do not approve the Glance.
- Do not open a second form.
- Do not commit during the run.
- Do not put page source, screenshots, `.env`, or credentials into this repository or into the session report.

---

**Next session first message (copy-paste):**

```text
/ldatm-lifecycle

Handoff: docs/sdd/plans/ldatm-tc142-one-glance.handoff.md
Open one Glance with runs/batch_glance_tc142.py for the 142 exported WordPress TC prose tests. I will click Approve & Start once. Do not click it. Do not open intake_form.py preflight and do not open the ten-test Glance. After BATCH_APPROVED, provision, author, replay, and report one test at a time, in batch.json order. Do not open a second Glance.
```
