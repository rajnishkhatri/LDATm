---
name: ldatm-lifecycle
type: skill
description: >-
  Router for the Phase-1 LDATm mobile test-automation pipeline (ldatm-*). Use
  whenever the user asks to "run the LDATm pipeline", "automate and run this
  mobile test", "what stage is my LDATm run in", or kicks off an end-to-end
  mobile test run without naming a single stage. Routes across ldatm-intake ->
  [optional ldatm-resolve] -> ldatm-author -> ldatm-replay -> ldatm-report,
  pausing for human input ONLY at the 1-click Intake Glance Gate (and policy
  interrupts). Do NOT use when the user already named a single stage skill
  (invoke that ldatm-* sibling directly) or for SDD/architecture workflows.
---

# LDATm Lifecycle — the self-driven pipeline router

> **Workspace binding.** Resolve each `{{placeholder}}` from `.ldatm/binding.toml`
> at the workspace root. If `.ldatm/binding.toml` is missing, run **first-run
> auto-adapt** (`FIRST_RUN.md`): inspect, propose values, require human
> confirmation before running any device or gate command, and persist
> `.ldatm/binding.toml`.

> **Governance boundary (`AGENTS.md` / ADR 0018 G1 & G3).** Phase-1 operates on
> open-source / synthetic subjects in `{{subjects_root}}` only. Never send
> APP-1 / bank manual-test text, screenshots, UI trees, logs, or credentials to
> a model pre–gate 1, and never write run artifacts, `.env` files, or captures
> into this Git repository.

## Stage ownership & artifact state machine

Inspect `{{runs_dir}}/.active-run` (or create a new run via `ldatm-intake`) and
route by artifact presence inside `<run-dir>/`:

| Stage | Owner skill | Entry condition | Exit artifact | HITL interaction |
|---|---|---|---|---|
| 1. Intake | **ldatm-intake** | New run, or `intake.json` missing / `provision.status != "ready"` | `intake.json` (`approval.approved_by == "hitl"`, `provision.status == "ready"` after readiness) | **1-click Glance Approval** in IDE internal browser (mandatory unless `--resume`) |
| 2. Resolve *(optional)* | **ldatm-resolve** | `intake.want_resolve_walkthrough == true`, OR `ldatm-author` escalated an unlocated control under `on_unlocated_step == "resolve_studio"` | `navigation-trace.json` | Interactive screen-tap studio in IDE internal browser; **skipped by default** |
| 3. Author | **ldatm-author** | `intake.json` ready and `author-meta.json` missing | `author-meta.json` + `<test-slug>.py` | **0 clicks** (self-driven within `60 min / $25` stop-loss), unless an ask or a review form opens: the run stays paused until the person answers |
| 4. Replay | **ldatm-replay** | `<test-slug>.py` exists and `replay-log.jsonl` incomplete for `run_profile` | `replay-log.jsonl` | **0 clicks** (logs `pass / amber / fail` + cause class) |
| 5. Report | **ldatm-report** | `replay-log.jsonl` complete (or `attempted_and_failed` recorded) and `verdict.json` missing | `verdict.json` + `verdict.md` + `verdict.html` | **0 clicks** (presents analytical verdict & stage durations) |

**Intake exit (AC-MB3.1, AC-MB3.3).** The router enters authoring only when
`provision.status == "ready"`. A readiness result of `failed` or `invalid` leaves
provision failed and stops before `ldatm-author`. `not_configured` is not a pass;
a run with no readiness manifest may still be `ready`.

## Router execution rules

1. **Direct-stage bypass (AC-L.1):** If the user explicitly invoked a single sibling
   (`/ldatm-intake`, `/ldatm-resolve`, `/ldatm-author`, `/ldatm-replay`, `/ldatm-report`),
   execute that sibling directly and stop when its exit artifact is written.
2. **Self-driven continuation (AC-L.3):** When invoked as `/ldatm-lifecycle`, pause at
   Stage 1 (`ldatm-intake`) for the human's **1-click Glance Approval**. Once
   `intake.json` is approved and `provision.status == "ready"`, automatically chain
   `[ldatm-resolve if requested] → ldatm-author → ldatm-replay → ldatm-report`
   to completion without asking between stages unless a configured policy interrupt
   (`on_subject_unreachable == "ask"` or `on_unlocated_step == "resolve_studio"`) fires,
   or the author stage pauses on an ask or a review (rule 5).
3. **Deferred platform short-circuit (AC-1.6):** If `intake.json` records
   `provision.status == "deferred_android"`, report the clean deferral and stop
   without entering `ldatm-author`.
4. **Never approve on the human's behalf (AC-0.3):** Only the human may submit the
   Intake Glance Form. Never invoke `browser_click`, CDP click, or synthetic HTTP
   `POST /submit` to bypass the Glance Gate. The same holds for the ask and review
   forms.
5. **A paused run (AC-IB4.1, AC-IB4.7):** A run whose `pause-state.json` names an
   open ask, or whose `author-meta.json` status is `awaiting_review`, is paused:
   neither authored nor failed. Give the person the form's URL and end the turn;
   no timeout ends it, and nothing is assumed approved. On the person's next
   message, continue where it paused: `ask-wait`, then `resume`, for an ask
   (`ldatm-author`, "Waiting for an answer"); `review-status --ledger ...` for a
   review, which the helper applies. Don't route a paused run to `ldatm-replay`:
   replay refuses a run that is not `authored` (`not_authored: <status>`), and the
   report shows it as not authored.
6. **Parking a paused test in a batch (AC-IB4.8, `CQ-IB2`):** When a test pauses
   inside a batch, park it and go on to the next test. Its pause has already
   written `pause-state.json` and closed the Appium session, leaving the
   simulator booted; don't hold the device for it. A parked test resumes later
   through `resume`, which checks its screen and rebuilds it when it moved.
