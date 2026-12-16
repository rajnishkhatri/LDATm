---
type: specification
title: 'Spec: try the likeliest item, lock what works, ask on the screen only when blocked, and write the result as a main flow, a setup-and-arrival view and a locator map'
description: >-
  EARS amendment to the intent-binding spec: a general Author-stage way to
  resolve the targets a prose test names, for any app and any test. The run
  walks the test step by step while a person can watch the device. For a target
  that more than one item matches, it tries the likeliest item first: one a
  person-approved run of the same app locked, else one the test's words single
  out, else the agent's ranking. It locks the first that code confirms and
  moves on. It never taps what the test says not to tap. It finds an expected
  word that no item shows with one probe, and asks, on the screen, only when
  blocked or below a confidence threshold. The form shows the real screenshot
  with code-drawn markers and steps to reproduce. Every lock goes to the end
  review. Code then derives the guided walkthrough's structure as views: a main
  flow, a setup-and-arrival view, a locator map and a main-flow fingerprint.
  Replay keeps running the one sealed script. OSS subject, pre-gate-1,
  indicative only. SPEC-OK 2026-12-10.
tags: [sdd, specification, mobile-test-automation, ldatm, author, human-in-the-loop]
---

# Spec: try the likeliest item, lock what works, ask on the screen only when blocked, and write the result as a main flow, a setup-and-arrival view and a locator map

**Status:** **SPEC-OK 2026-12-10** by the owner, who answered "spec ok" when asked to sign this spec, with every drafting decision in §9 as drafted (`CQ-AS32` onward, `CQ-AS99` to `CQ-AS121` included). Agent-drafted.

| Date | Change |
|---|---|
| 2026-12-09 | Drafted. The owner answered `CQ-AS1` to `CQ-AS4` and `CQ-AS6`. The owner held SPEC-OK for a live proof of concept (§12) and approved it with "Looks right, go on". |
| 2026-12-10 | Rewritten for the owner's try-first direction, with `CQ-AS7` to `CQ-AS10` answered. |
| 2026-12-10 | Revised after the review pack: owner feedback `OF-AS1` and gaps G1 to G26 (§10 maps each gap to its criterion). The owner answered `CQ-AS14` to `CQ-AS17` the same day. |
| 2026-12-10 | Revised to combine both directions. The owner chose "Combine both": keep try-first, and take the guided walkthrough's structure. Three designs were judged and one was chosen. Its claims were checked against the code and the recorded runs. The owner answered `CQ-AS22` to `CQ-AS31` (§9). §13 maps the walkthrough proposal to this spec, §14 proposes a build order, and §15 holds the as-built notes. A review of the revision then led to fixes the same day. Each new rule among them is a drafting decision to confirm (`CQ-AS58` onward, §9). |
| 2026-12-10 | The run-time rules now follow an executable model, approved by the owner: §4.0 holds Tables R1 to R5, generated from it, AC-AS1 to AC-AS4 and AC-AS6 point at them, and the drafting decisions the model changes are `CQ-AS99` onward (§9). The prose and the model were then aligned in one review round (`CQ-AS121`). |
| 2026-12-10 | SPEC-OK by the owner ("spec ok"). The drafting decisions in §9 are confirmed as drafted. |
| 2026-12-13 | Two amendments after the first three live tests, approved by the owner ("Approve both"). The resume check names a row only when exactly one row carries the name and, for an arrival anchor, only from an accepted stamp (`CQ-AS122`; §3.1, the AC-IB4.2 row). A step's act that says it stays and whose tapped row is gone is a failed step act, and is taken back like a failed trial (`CQ-AS123`; §2, AC-AS1.5, AC-AS2.15, AC-AS4.1, AC-AS8.3, Table R3). The model and its cases changed with it. |
| 2026-12-14 | One amendment, chosen by the owner after the seventh AA61 run ("Let's go straight to making the changes. Our intention is to have minimal interruptions."), recorded as [ADR 0025](../../architecture/adrs/application/mobile-test-automation/0025-fall-back-to-the-tapped-element-and-leave-deviations-to-the-end-review.md). At `finalize`, a named target that nothing covers is a deviation for the end review, not an `uncertain_step` refusal and a late ask (AC-AS8.12, AC-AS6.5, AC-AS8.3). The model and its checks changed with it. |
| 2026-12-13 | One amendment, approved by the owner ("Scroll without the flag"). Replay now makes a scroll (AC-OA5.6), so the text no longer says it misses one. A scroll still raises no `fragile_rung` (AC-AS8.7, `CQ-AS55`, §7). |

The drafting decisions in §9 were confirmed at SPEC-OK, 2026-12-10.

**Direction:**
- **2026-12-09.** The owner chose "Replan: many bindings". On the form, the owner asked to:
  - "remove the type column";
  - "show only rows for which we need the decisions and alternatives for each decision";
  - "add a column with synthesize reasoning";
  - "ask for only ambiguous decisions";
  - "copy the exact text from screen, so that htil can refer";
  - "ask the question on the same screen", "keep the context" and "refer the step from test.md".
- **2026-12-10, after the proof of concept:**
  - "use real screenshot with annotation, everytime creating a mock up will be token costly";
  - "assume the hitl is already seeing the simulator/emulator or device while authoring is going on";
  - "think of it a walkthrough. step by step resolving the locator";
  - "if model reasoning doesn't work or have low score then ask hitl, right there";
  - "don't be afraid for some trial and error";
  - "only in case if none of the options are working and there is a blocker issue, then only ask".
- **2026-12-10, `OF-AS1` (review pack):** the solution must be generic and not specific to the current task. The problem, goal, decision rules and criteria are stated for any app and any test. AA60's seed 8 appears only as a validation example (§11).
- **2026-12-10, "Combine both":** the owner brought a second approach, a guided walkthrough, and chose to combine the two. Try-first stays for resolving locators. The walkthrough gives the structure: a separate setup file with required or optional rows, a shared locator map, and a main-flow fingerprint, so setup screens do not change the test's identity. By `CQ-AS28` these are views that code derives, and replay keeps running the one sealed script.

**Predecessor, amended by reference (§3), never edited:** [`ldatm-author-intent-binding.spec.md`](ldatm-author-intent-binding.spec.md) (SPEC-OK 2026-12-09).

§3 also amends, by reference, the `act` row and AC-AA4.4 of [`ldatm-author-agent.spec.md`](ldatm-author-agent.spec.md), AC-SA1.1 and AC-SA5.1 of [`ldatm-author-seam-a-carry-forward.spec.md`](ldatm-author-seam-a-carry-forward.spec.md), and AC-NS2.1 of [`ldatm-author-navigation-settle.spec.md`](ldatm-author-navigation-settle.spec.md). None of these files is edited.

---

## 1. Problem and goal

**Problem.** Under the signed intent-binding rules, the Author run resolves the targets a prose test names in four costly ways:
- **It pauses too often.** It pauses for a person whenever a named target matches zero visible items or more than one, even when acting on the likeliest item would settle it.
- **It checks too late.** It checks those targets at `finalize`, after the app has left the screen they are about, so the person can't compare the question with the device.
- **It keeps one binding per step.** A plan step carries one `binding_ref`, while one prose step can name several targets.
- **Its forms are noisy.** A form lists every row of the screen, with element types and internal ids.

The validation example showed all four (§11).

**A second problem: the result has no readable structure.** A run leaves one script and one sealed record. Nothing sets setup and pop-ups handled by a helper step apart from the test's main flow, lists the locators by name, or says whether two runs walk the same main flow.

**Goal.** A general way for the Author stage to resolve named targets, for any app and any prose test:
- **Walk the test.** The run goes step by step while a person can watch the device.
- **Try the likeliest item.** For each target that does not match exactly one item, the run tries the likeliest item first, locks the first one code confirms, and moves on.
- **Keep the test's instructions.** It never taps what the test says not to tap.
- **Probe for expected words.** It finds an expected word that no item shows with one probe.
- **Ask only when needed.** It asks on the screen the problem is on, and only when it is blocked or its confidence is below a threshold.
- **Learn per app.** Locks from person-approved runs are remembered per app, and later tests try them first.
- **Give the result a structure.** Code derives three views for people to read and compare: the main flow, setup and arrival, and a locator map. A main-flow fingerprint says when two runs walk the same main flow. Setup screens and pop-ups handled by a helper step do not change it. Replay keeps running the one sealed script.

## 2. Definitions

- **Named target:** a phrase of a prose step that the `CQ-IB8` floor extracts (AC-IB2.2).
- **Listed phrase:** a `prose_targets` phrase of a plan step that the floor does not extract (intent-binding §2). It is in no word table, and it is never tried, probed, or marked typed, don't-tap or conflicting. C2 still checks it, as signed. AC-AS6.5 says how it is settled.
- **Normalised word:** C2's normalisation and nothing more: casefold, then collapse whitespace.
- **Row identity:** a row's element type, name and label. A row with an empty name and an empty label has no identity.
- **Don't-tap clause:** the text of a prose step from "Do not", "Don't" or "Never" (any case) at a sentence start, or after a comma or semicolon, up to the first `.`, `;`, `:`, `!` or `?`, or the end of the step. A mark inside a quoted phrase never ends a clause.
- **Don't-tap word:** a named target of a prose step whose every floor match in that step starts inside a don't-tap clause. It need not be quoted. Matches are counted before the floor drops repeats, and compared as normalised words.
- **Avoided row:** a visible row that matches a don't-tap word of the step in question (AC-AS2.1).
- **Conflicting word:** a named target with one floor match that starts inside a don't-tap clause and another that starts outside one, in the same prose step. It is not a don't-tap word: its rows are candidates. Code never tries it before a person picks its row (the first act on a person's pick is judged as a trial, §2 Trial), and only a person's answer locks it (AC-AS1.4).
- **Typed word:** a named target that is the literal text a step's act types. It is not an item on the screen (AC-AS2.11).
- **Candidate:** a visible row of the current observe that matches a named target by C2's matching, minus the avoided rows of the same prose step. A keyboard row is a candidate like any other. For a listed phrase, in a late ask only, the same rule reads the cited observe.
- **Same candidate:** two rows, on one observe or on two, are the same candidate of a word when they have the same row identity and the same position among the word's candidates that share it, in the observe's row order. Two candidates that share a row identity are two candidates.
- **Tappable candidate:** a candidate with a unique rung on its observe (`strongest_unique` is not null, AC-OA4.3). An untappable candidate still counts for C2, but is never a trial target (AC-AS2.12). The `vision_crop` rung is no way round: replay always misses it (AC-AS8.7).
- **Settled word, unsettled word:** a named target with exactly one candidate is settled, as C2 says, and is never tried. One with zero or several is unsettled. A conflicting word is unsettled whatever its count. A word is recorded as settled, and then stays settled, in three ways only:
  - an act with `prose_ref` settles every own word of its prose step that has exactly one candidate on the act's observe, is not a conflicting word and holds no lock, not only the word whose row it taps (`do_act` in the model);
  - an arrival observe settles an arrival word of its step that has exactly one candidate there (AC-AS1.2(b));
  - when the last numbered step names `expect: stay` and an act of it was taken, `finalize` counts an arrival word of that step, a word of `E` included, as covered when `finalize`'s observe shows exactly one candidate of it and it has no `ask_due` (`evaluate_finalize` in the model; AC-AS8.2).

  When a settled own word's one candidate is not tappable, no act can tap it, and the agent asks about it on its screen (AC-AS6.1). The model does not model AC-OA4.4's refusal of an act that is not a trial on a row with no unique rung: such an act is still refused by AC-OA4.4 as signed (AC-AS2.12(b)).
- **Own word, arrival word (`CQ-AS1`):**
  - an own word is checked on the screen the step acts on: the quoted phrases, and the capitalised runs before *button, field, tab, menu, row, link, sheet, dialog* or *alert*;
  - an arrival word is checked on the screen the step opens: the capitalised runs before *screen* or *page*, and every named target of the Expected block;
  - at `write_plan`, `prose_targets[].on` still names the observe, for a listed phrase only (AC-AS8.2, `CQ-AS97`);
  - the Expected block is prose step `E`, as signed, and has no act. Its named targets are arrival words of the last numbered prose step, checked on that step's arrival observe, and their word-table row, `arrival_pending` entry and lock carry `E`. The signed text checks them on "the terminal step's after-tap observe", which C2 in `route` still reads; the two can differ (§8). When the last numbered step has no arrival observe, its arrival words and step `E`'s are checked only at `finalize`, on `finalize`'s observe (Settled word, above), and one that is not covered ends in a late ask (AC-AS6.5).
- **Screen changed:** two observes show different screens when their sets of row identities differ.
- **An act's prose step:** an act's `prose_ref` is one prose step number from 1 that is a row of the start record's word table. It is never a list and never `E`. A plan step's `prose_ref` stays the signed list of prose step numbers or `E`. A decision's `prose_ref` is one prose step number or `E`.
- **An act's observe:** the latest observe line in `author-steps.jsonl` when the act is called. Table R1 refuses a call when no observe follows the latest act (`stale_observe`), so this is also the last observe line before the act's line. The act's row is chosen from it.
- **Calls in Tables R1 to R5:** "act" is an act with `prose_ref`; "probe" an act with `helper: probe`; "return" an act with `helper: return`; "dismiss" an act with `helper` `dismiss`, `unplanned_screen` or `wait`; "ask" an ask on either form (Table R2 lists the decision form's own refusals); "finalize" is `stamp` and `finalize` alike.
- **Trial:** an act with `prose_ref` on a candidate of an unsettled own word of its prose step that holds no lock. The first act on the row of a person's lock for an own word of the act's step is a trial too (Table R5, `pick`).
- **Judging observe:** the first observe after a trial, a probe, or a step's act that is not a trial, that shows no alert or sheet the test does not name. It first waits for a steady screen (AC-AS2.14). Its one line carries the result and any lock (AC-AS1.5).
- **Arrival observe:** the judging observe of a step's act that names `expect: leave` and works (AC-AS2.6) or, for a step's act that is not a trial, shows that the screen changed. A newer one of the same prose step replaces it. It checks the arrival words of that act's own prose step, even when an earlier act named a later step (AC-AS1.2). An observe after an act that names `expect: stay` is never one. As built, a new screen that shows a row the act's locator still finds settles `present`, so the settle outcome alone does not say that the screen changed.
- **Failed trial:** a trial whose gesture was performed and whose declared effect code did not confirm (AC-AS2.6), or a trial lock the person called wrong (`wrong_tap`, Table R5). Both bar their row (AC-AS2.2) and count toward `TRIAL_CAP`. A refusal is not a trial.
- **Failed step act:** a step's act that is not a trial, names `expect: stay`, and whose `settle_outcome` is `departed`. It is a detour. It is not a trial: it counts toward no cap, bars no row and sets no word's `ask_due`.
- **Lock:** the helper's record that a word is resolved for a prose step. It is keyed by prose step (a number, or `E`) and normalised word, never by an index, and a prose step and word hold at most one. Its prose step is the act's `prose_ref` for a trial, the probed entry's for a probe, the word-table row's for a lock with source `shown`, and the decision's `prose_ref` for a person's answer. It holds the row identity (for `shown`, that of every candidate, AC-AS1.7), the source (`trial`, `probe`, `shown` or `person`) and the evidence.
- **Probe:** an act with `helper: probe`, recorded with `probe` true, as AC-IB5.4 defines it: evidence only, kept out of the plan, the replay script and rebuild, and raising R2.
- **Return tap:** an act with `helper: return`. It takes the device back to the screen a detour started from.
- **Detour:** a gesture that is not a step: a failed trial's or a failed step act's gesture, a probe tap, a return tap, or a helper act (`dismiss`, `unplanned_screen` or `wait`) whose line lies after the act of a failed trial, a failed step act or a probe and before the observe that closes that detour. That observe is the judging observe when the screen did not change; otherwise it is the observe on which `off_path` clears. A detour that never closes keeps every later helper act inside it. In the review, a probe tap, its return tap and the helper acts inside it are one item (AC-AS8.3). A detour's word is the prose step and word it was for. A failed step act was for no word, so its detour's word is its prose step N and the text `step N`.
- **Step's act:** a committed act row that is not a detour. Code tells both from `author-steps.jsonl` alone, so steps' acts exist during the walk, before any plan. Once a plan is written, each plan step has exactly one step's act, the one at its `step_index` (AC-AS8.8; AC-SA1.1 as §3.1 amends it). An act row is a detour when its `probe` is true; or its `helper` is `return`; or a later line names it by `act_line` (AC-AS1.5) in a `trial_result` of `failed`, in an `act_result` of `failed` or in a `lock_withdrawn`; or its `helper` is `dismiss`, `unplanned_screen` or `wait` and its line lies inside a detour. A failed trial may carry the same `step_index` as the act that later works.
- **Return check:** the step's screen is back when the checked observe shows the same set of row identities as the observe the detour started from: the act's observe of the detour's first act or, after a `wrong_tap` answer, of the act that answer made a detour (`CQ-AS114`). No anchor is used, so the probed row alone never passes it.
- **Rebuild:** the helper resets the app and replays every step's act in order, inside one observe call, after a return check fails (AC-AS4.2). It replays no detour.
- **Anchor-based return check (retired 2026-12-10).** Replaced by the row-set return check above (`CQ-AS114`).
- **`return_pending` (retired 2026-12-10).** Replaced by `off_path` and `judge_pending` (`CQ-AS99`, `CQ-AS113`).
- **Failed return (retired 2026-12-10).** Replaced by the device's `ask_due` after a failed rebuild (`CQ-AS100`).
- **`judge_pending`:** a latch set when the observe after a trial or a probe shows an alert or sheet the test does not name, so the act is not judged yet. It clears on the first later observe with no such alert, which judges the act (Table R3).
- **`off_path`:** a latch that says a detour is open: a failed trial, a failed step act or a probe left the screen it started from, or a `wrong_tap` answer made the step's act a detour. It holds the detour's start observe and whether its one return tap is taken, and clears when a return check passes, after a rebuild or a `back` answer (Table R3).
- **`arrival_pending`:** a latch per prose step and arrival word that its arrival observe showed with no candidate and no lock (AC-AS1.2, Table R3).
- **`ask_due`:** a latch per prose step and word, or for the device after a failed rebuild. The events of Table R3 set it; only an answer clears it (`CQ-AS105`). A condition that is still true after an answer does not set it again; only a new event does.
- **Device ask:** an ask that holds the device's `ask_due`. Its decision's cause is `device_off_path`, and it offers back or stop (AC-AS6.13). Table R1 refuses acts and probes with the same name, `device_off_path`. It is not AC-AS5's unreachable device (`no_progress: device_lost`).
- **Refusal record:** the one line the helper appends when it refuses a call before the gesture (Table R1), or refuses `finalize` with `uncertain_step` (AC-AS6.5). Its `phase` is `refusal`. It holds the cause and the next move. It is not an act row (AC-AS1.6).
- **Late ask:** an ask whose record carries `late: true` (AC-AS6.5(c)).
- **Reached step:** the walk has reached prose step N when every prose step M below N is passed. M is passed when its row of the word table holds no own word other than a don't-tap word; or an act row or a refusal record has carried a `prose_ref` of M or later; or each such own word of M is covered by a lock or settled on the observe an ask cites (`CQ-AS92`).
- **Confidence:** the agent's number from 0 to 1, on each trial, each probe and each decision that has a pick, that the item is the one the test means or, for a probe, that the row leads to the word. An act with `prose_ref` that is not a trial carries it too, for the review only. A decision with no pick carries none.
- **`CONFIDENCE_MIN`:** 0.6, recorded in each run's `author-meta.json`.
- **`TRIAL_CAP`:** 5 failed trials per prose step and word (`CQ-AS29`), plus one after a note answer (Table R5). `TRIAL_CAP` and `trial_repeat` count the failed trials since the word's last note answer: a note on an own word whose every tappable candidate failed clears its failed trials, so each candidate may be tried once more (`answer` in the model, `CQ-AS109`).
- **Decision form:** an ask given as a list of decisions (AC-AS6, AC-AS7). A decision's `step_index` is the `step_index` of the cited observe: an integer from 0, like that of `observe` and `act`.
- **Signed form:** an ask in the signed shape: one proposal, a reason, proposed rows and the choices A to D (AC-IB3.1, AC-IB3.5).
- **Trigger (T1 to T5):** the signed `ask` record's trigger. As built, T1 is a named target with no matching row, T2 an alert or sheet, T3 a prose step to skip or reorder, T4 the agent's own doubt, and T5 anything else.
- **Device reachable:** the run's simulator, emulator or device is booted or attached, and an automation session can be opened on it.
- **Locator memory:** the kept locks of the sealed runs of one app, and the rows a reviewer rejected. It is kept per app and platform, outside every run folder and outside Git.
- **Fragile rung:** the rung that finds an item only by its position on the screen (as built, `offset+under-tap`).
- **Screen text:** what a person reads for an item: its label, else its value. A text field shows its value. An accessibility name is never screen text.
- **Kind:** a short name a person recognises, derived by code from the row's type and its container, such as "button", "text", "text field", "back button, top left", "screen title", "keyboard key" or "list". Any other row is named by its element type, in words ("switch", "image").
- **Main step:** an IR step that a prose step names and that is neither a helper step nor an assist.
- **May appear:** the state of a helper step that a reviewer kept as an approved assist (AC-IB9), within the signed limits of AC-IB9.2 and the one this spec adds (AC-AS14.1).
- **Start record:** the pinned copy of the prose, its sha256 and the code-derived word table, written before the first model call (AC-AS12.4).
- **Derived view:** a file that code writes from the run's records for people to read: the main-flow view, the setup-and-arrival view and the locator-map view. Nothing reads a view as input (AC-AS13.4).
- **Main-flow fingerprint (`main_flow_sha256`):** one hash over the main steps, in order, on one platform (AC-AS13.7).
- **`subjects_root`:** the run folder's grandparent, the same root the helper already uses for toolchains.

## 3. Amendments by reference

The signed text of each criterion below is not edited. Once this spec is SPEC-OK, the amendment named here governs where the two conflict. Every other signed criterion holds as written.

### 3.1 Signed criteria this spec changes

A criterion with no spec named is in the intent-binding spec. "Adds" means that no signed word is removed.

| Criterion | Signed words that change | What replaces them | By |
|---|---|---|---|
| AC-IB2.1 lead | "IF any authored step fails one of C1, C2 or C3, and no answered ask (AC-IB3) with that `step_index` resolves it" | Adds a reading, and one condition. Only an ask on the signed form (AC-IB3.5), answered A or B, with the step's `step_index`, resolves a condition, and it resolves C3 only. A decision's answer resolves no condition: it is a lock, and covers only its own prose step and word under C2. Nothing resolves C1. An ask on the signed form, answered A or B, whose `step_index` is that of a helper act inside a detour, also resolves C3 for the step that AC-AS8.8 reads that detour for. Adds, after "C1, C2 or C3": "or the `dont_tap` condition of AC-AS8.5", which nothing resolves. | AC-AS8.5, AC-AS8.8, AC-AS8.11 |
| AC-IB2.1 C2 | "or is covered by a confirmed binding", and "on the observe it names (`on: own` or `on: after`)" | "or is covered by a lock for its prose step and normalised word, or is a don't-tap word of its prose step, or is a typed word of its prose step (AC-AS2.11)". For a named target, C2 is read for each prose step the plan step names, on the observe signed C2 reads for `on: after` when the word is an arrival word of that step or the step is `E`, and for `on: own` otherwise; `prose_targets[].on` governs a listed phrase only (`CQ-AS97`). A conflicting word is covered only by a lock with source `person`. A prose step may hold any number of locks, and a prose step split over several plan steps is covered by the same lock. When several plan steps name prose step N, a named target W of N that exactly one visible row meets on the observe this row names for one of them is covered under N for all of them, unless W is a conflicting word (`CQ-AS96`). When the last numbered step names `expect: stay`, an arrival word of that step, a word of `E` included, is also covered when `finalize`'s observe shows exactly one candidate of it and it has no `ask_due` (§2, Settled word). The matching rule is unchanged. | AC-AS8.2, AC-AS1.7 |
| AC-IB2.1 C3 | "the step's span holds no helper step" | "the step's span holds no helper step other than a detour". The alert and sheet clause still reads the screens a detour opened. It gains one case: an alert or sheet counts as named when a helper act inside a detour (§2) acted inside it. An observe inside a detour is read for the step whose `step_index` the detour's first act carries. IF that alert or sheet holds more than one action, THEN that step stays uncertain under C3 until an ask on the signed form, answered A or B, carries that step's `step_index` or that of the helper act that acted inside it. | AC-AS8.8, AC-AS8.11 |
| AC-IB2.2 | Adds, after "The code floor extracts: …" | The floor also marks each extracted target as a don't-tap word, a conflicting word, or neither (§2). `stamp` still requires every extracted target in `prose_targets`. A listed phrase (§2) is still accepted by `stamp` and still checked by C2, as signed; AC-AS6.5 says how it is settled. | AC-AS1.4, AC-AS2.1, AC-AS6.5, AC-AS12.4 |
| AC-IB2.3 | "The agent MAY ask at any step (T4)". The words "no plan or tool field overrides C1–C3" stand, with a reading. | "The agent MAY ask at any step (T4), except about a don't-tap word, a typed word, a prose step and word that already hold a lock (other than the device's decision, AC-AS6.13), or an own word of a prose step its walk has not reached (§2)" (AC-AS6.2, `CQ-AS10`, `CQ-AS92`). The reading: code still decides certainty. A lock is written only when code confirms a trial or a probe, when code finds an arrival word shown by more than one row on its arrival observe, or when a person answers. `confidence` can only cause a refusal: it never feeds C1 to C3 or a trial's result. `expect` names the effect that code must confirm. | AC-AS1.7, AC-AS2.4, AC-AS2.6, AC-AS6.2 |
| AC-IB3.1 | "no proposal sentence, no reason, or names a row that is not on the observe it cites" | For an ask on the decision form: "has no decisions, or a decision fails a check that AC-AS6.2 lists". `ask_shape` then names the decision and the field. A decision names only candidate rows. A decision for a word with no candidate names no row, and the person binds that word by typing the item's exact screen text (AC-AS6.6), which may match any one row of the cited observe that is not an avoided row and, for an own word, is tappable. For an ask on the signed form, the signed words stand. | AC-AS6.2 |
| AC-IB3.2 | "names no answered ask, or an ask whose choice was not A or B" | "names neither an answered ask on the signed form whose choice was A or B, nor an answered decision for that prose step whose answer is a row". `binding_ref` stays accepted as signed and is no longer required. | AC-AS8.1 |
| AC-IB3.3 | "IF the person answers C (wrong screen, stop)" and "`ask_stopped: <step_index>`" | On the decision form, any stop in a submit binds nothing, and the run ends `ask_stopped:` with the lowest `step_index` set to stop. On the signed form, answer C stops as signed. | AC-AS6.7 |
| AC-IB3.5 | "`step_index`, trigger T1–T5, the prose step, the proposal sentence and reason, the proposed rows" in the `ask` record, and "the cited observe's distinguishing rows, rendered by code from the page source, with the proposed rows highlighted; and four choices" | For an ask on the decision form, the record holds the ask id, `observe_path` and `step_index` at its top level, the token's sha256, `late` when AC-AS6.5 applies, and one entry per decision: `phrase`, `prose_ref`, `step_index`, `rows`, `pick`, `reasoning`, `confidence`, and the `cause` and trigger that code writes (AC-AS6.9). Its form shows the test step, steps to reproduce, the real screenshot with markers, and one line per candidate, with the answers of AC-AS7.7 (for the device's decision, back and stop and no candidate line, AC-AS6.13), and the word table (AC-AS12.6). For an ask on the signed form, the signed record, the signed form and the choices A to D stand. | AC-AS6.2, AC-AS6.9, AC-AS6.13, AC-AS7, AC-AS12.6 |
| AC-IB3.6 | "the plan step that uses it MUST carry `binding_ref`", and "a binding record: the prose phrase, the rows, the ask id, the token's sha256, the answer time" | `binding_ref` is optional. `stamp` writes one binding record per lock in a top-level `locks` list, keyed by prose step and word. A lock with source `trial`, `probe` or `shown` holds its judging observe (for `shown`, its arrival observe) in place of the ask id, the token and the answer time. Such a lock is a binding for C2 and R3 only: it confirms no terminal anchor (AC-IB1.7), and no `binding_ref` names it. | AC-AS1.7, AC-AS8.1, AC-AS8.9 |
| AC-IB4.2 | "the last observe's arrival anchor (or, before any navigation, its act's row) as a unique visible row", and a reading of "replaying the committed steps" | The signed check stands where it names a row. It names a row only when both hold: (a) exactly one row of the last observe before the pause carries the name; and (b) where the name is an arrival anchor, it comes from the steps an accepted stamp wrote (`author-ir.json`), never from a plan alone. Where it names none (no step's act yet, the last step's act left its screen and no accepted step names its arrival anchor, or the name is on no row or on several), the check is that the resume observe shows the same set of row identities as the open ask's cited observe or, for a late ask, as the last observe before the pause. On a resume after a `back` answer, the check is against the detour's start observe (AC-AS6.13(d)). Resume never records `matched` or `rebuilt` without a check. The committed steps are the steps' acts (§2): a rebuild replays no detour. A rebuild that cannot finish is not started (AC-AS6.12). `resume_blocked: screen_mismatch` is unchanged. | AC-AS6.11, AC-AS6.12, AC-AS6.13, AC-AS8.8 |
| AC-IB3.7 | "`route` MAY treat that phrase as covered under C2 and MUST record the reuse (source run, ask id) in the step's binding record. A different or missing `tree_sha256` never reuses." | Retired (`CQ-AS24`, which replaces `CQ-IB4` on this point). `route` never treats a phrase as covered because another run confirmed it. Reuse becomes the locator memory: a remembered row is tried first on any build, locks only by working again, and raises R3 in that run. | AC-AS8.10, AC-AS9 |
| AC-IB5.2 | Adds, after "the plan MUST record that act as a helper step (`prose_ref` empty, `helper_kind` `dismiss`), which raises R2" | "unless the act lies inside a detour (§2)". Such a dismissal is a detour: it is in no plan, no replay script and no rebuild, and the review shows it as AC-AS8.3 says: inside its probe's R2 item, or with its failed trial (`CQ-AS86`). | AC-AS1.1, AC-AS8.3, AC-AS8.8 |
| AC-IB5.4 | "WHERE the agent takes a probe step to gather evidence for a proposal" | "WHERE the agent takes a probe for an arrival word that `arrival_pending` holds (AC-AS3.2)". A probe for any other purpose is refused (AC-AS1.1, AC-AS3.5). The recording rules stand: `probe` true, out of the plan, the replay script and rebuild, and R2. | AC-AS3.2, AC-AS3.5 |
| AC-IB6.1 R2 | "a dismissed alert, a handled unplanned screen" | Adds "outside a detour". A dismissal or handled unplanned screen inside a detour (§2) raises no R2 of its own: it is shown in its probe's R2 item, or with its failed trial (AC-AS8.3). It also adds, to the list of R2 causes: "or the failed trials of a prose step and word that ends the run with no lock" (`CQ-AS93`). Such a run ends `awaiting_review` even when no other trigger holds. | AC-AS8.3, AC-AS8.8 |
| AC-IB6.1 R4 | Adds, after "or `terminal_anchor_unproven`" | "or a step authored on a fragile rung (reason `fragile_rung`)" (`CQ-AS26`). | AC-AS8.7 |
| AC-IB6.2 | Adds, after "the reason MUST be non-empty" | A rejection may name the locks it rejects. The outcome is unchanged. The named rows are written to the locator memory as rejected (`CQ-AS30`), other than those AC-AS9.4 and AC-AS9.5 bar (AC-AS9.6, `CQ-AS91`). | AC-AS8.6, AC-AS9.6 |
| AC-IB6.4 | Adds, after "reject the test" | For each lock, the reviewer chooses keep or reject; a lock set to reject needs the whole-test reject (AC-AS8.6). The approved-assist choice is not offered for a step that AC-AS14.1 bars. | AC-AS8.6, AC-AS14.1 |
| AC-IB6.6 | Adds, after "any ask and answer" | For each lock, the form also shows what AC-AS8.3 lists. The form also shows the word table (AC-AS12.6). | AC-AS8.3, AC-AS12.6 |
| AC-IB9.2 | Adds, to the list of limits | "or answers an alert or sheet that holds more than one action, or is a helper step at whose `step_index` an ask with trigger T2 was answered". | AC-AS14.1 |
| AC-IB4.6 (arm C policy, `plans/ldatm-author-intent-binding.permission-policy.md`: the row `mcp__ldatm__ask`, the capability's input line, and the threat row's "the choices are fixed") | "`defer` when no answer is bound to this exact input, `allow` when one is"; "Input: `step_index`, trigger (T1–T5), proposal sentence, reason, proposed rows"; "the choices are fixed" | An answer is bound to an input only as AC-AS6.10 allows: `ask-status --input` reports `unasked` for an input that AC-AS6.10 treats as unasked, and the gate defers. On the decision form the input is AC-AS10.1's, and the answers are those of Tables R4 and R5 and AC-AS7.7. The signed shape and the choices A to D stand for an ask on the signed form. The skip-on-resume switch and the recall prompt are unchanged. The code changes in four places: the ask schema the gate parses takes the decision form (AC-AS10.1); the gate denies a refusal of Table R2 as it denies `ask_shape` (AC-AS6.14, AC-AS10.6); `ask-status --input` applies AC-AS6.10; and for an ask on the decision form, `ask-open` and `ask-status --input` accept a `step_index` of 0 (AC-AS10.1(i)). The owner re-approves these policy rows with those changes (`CQ-AS94`). | AC-AS6.10, AC-AS10.1, AC-AS10.6 |
| AC-IB10.1 | "when to ask and how to wait for an answer" | "when to try, when to probe and when to ask (AC-AS10.2), and how to wait for an answer". The skill prose also says that a refusal record's next move is followed. | AC-AS10.2 |
| AC-IB10.2 | Adds | `act` and `ask` take the shapes of AC-AS10.1. The system prompt states the rules of AC-AS10.2. | AC-AS10.1, AC-AS10.2 |
| AC-AA4, tool table, `act` row (author-agent spec) | "`step_index`, `candidate_id`, `rung`, one `gesture`, an optional key name, the completion fields the CLI already accepts" | Adds exactly one of `prose_ref` and `helper`; `probe_for` and `confidence` with a probe; and `expect`, `confidence`, `reason` and `instruction` with `prose_ref`. `reason` and `instruction` travel on stdin, not on argv (AC-AS10.4). | AC-AS10.1, AC-AS10.4 |
| AC-AA4.4 (author-agent spec) | Adds, to the contract the prompt states | The prompt states the try-first rules of AC-AS10.2. A sentence of the prompt that tells the model to ask where this spec says try or probe is changed with it. | AC-AS10.2 |
| AC-SA1.1 (stamp seam spec) | "a plan step has no committed `act` with the same `step_index`, or a committed `act` has no plan step" | "a plan step has no step's act (§2), or a committed `act` that is not a detour has no plan step". `stamp` drops detours before it compares indexes, so a failed trial may share its step's index. Two committed acts that are not detours on one index still refuse `step_index`. As built, `stamp` drops only rows with `probe` true, then refuses `step_index`, `plan_without_act` or `act_without_plan`. | AC-AS8.8 |
| AC-SA5.1 (stamp seam spec) | Adds, to the causes of `login_profile_miss:` | "or a profile row carries `kind`". | AC-AS14.2 |
| AC-NS2.1 (navigation-settle spec) | "the only committed act for a step" | "the step's act (§2)". Adds a reading of "that step's pre-tap observe": the step's act's observe (§2), the last observe line before the line of the step's act. | AC-AS8.8 |

### 3.2 Signed criteria relied on unchanged

- **AC-IB5.4: probes.** Its recording rules hold unchanged: a probe is evidence only, it stays out of the plan, the replay script and rebuild, and it raises R2 (`CQ-AS14`). When a probe may be taken is amended in §3.1. It covers probes only. A failed trial's gesture, a return tap and a helper act inside a detour are kept out by AC-AS8.8, through the amendments to AC-SA1.1 and AC-IB4.2 (§3.1).
- **AC-IB5.1, and AC-IB5.2 outside a detour: alerts.** An alert or sheet whose actions change app state asks (T2). An alert with a single dismiss action may be dismissed as a helper step, which raises R2. §3.1 amends AC-IB5.2 for a dismissal inside a detour only. As built, code counts an alert or sheet that holds more than one button as state-changing. Whether a single action changes app state rests on the agent's reading and the R2 review (`CQ-AS22`).
- **AC-IB6.1 R1, R2, R3 and R5, AC-IB6.3, AC-IB6.5 and AC-IB6.7: the review.** AC-IB6.4 gains choices (§3.1). The trigger texts stand, except two changes to R2 (§3.1): its alert and unplanned-screen words do not count inside a detour, and it gains the failed trials of a word that ends with no lock. A run with no trigger is sealed with no review (`CQ-AS23`). What this spec changes is how items are counted, which the signed text does not fix (AC-AS8.3).
- **AC-IB1, with AC-IB1.7: arrival.** Only a person's answer confirms a terminal anchor (AC-AS8.9).
- **AC-IB3.4: the one-time token.**
- **AC-IB4.1, AC-IB4.3 to AC-IB4.5, AC-IB4.7 and AC-IB4.8: pause and resume.** AC-IB4.6's arm C policy rows are amended in §3.1. AC-IB4.2 is amended in §3.1: its screen check gains one case, and its rebuild replays no detour. As built, the rebuild runs the pinned reset script when the intake names one, then the login profile's setup rows when the app comes up where they start, then the steps. It takes a typed step's literal text from the plan only, so before `write_plan` it stops with `rebuild_text_unknown` at the first step that typed literal text, and `resume` keeps the run paused with `resume_blocked: screen_mismatch`. It also stops, after the reset, with `rebuild_unsupported: <kind>` at the first setup row or step whose selector is of a kind other than `id`, `text` or `offset+under-tap` (AC-AS6.12).
- **AC-OA3.5 (observe/act spec), AC-SA1.4 (stamp seam spec) and AC-AA8.2 (author-agent spec): secrets.** Unchanged. A secret-like argv item is still refused, `stamp` still refuses any secret-looking plan or IR string, and `stamp` never reads `credentials.env_path`. The free text of an act travels on stdin, is checked against the env file's credential values, and is withheld when it looks secret (AC-AS10.4). It reaches no IR or script string (AC-AS8.1).
- **AC-OA4.4 and AC-OA4.5: the selector check** (observe/act spec). An act on a row with no unique rung is still refused as signed. A trial on such a row is refused earlier, with `untappable` (AC-AS2.12).
- **AC-IB7: the seal.** Its scope stays as built: the replay script, `author-ir.json`, `replay_runtime.py`, `intake.json`, the login profile when one is set, and the prose file. Locks are sealed because they sit in `author-ir.json`. The derived views, the fingerprint, the start record and the locator memory are outside the seal.
- **AC-IB9.1 and AC-IB9.3 to AC-IB9.5: assists,** and AC-SA1.5 for every other step.
- **AC-OA1.1 to AC-OA1.6 and AC-NS0.3: the breakers** (observe/act spec, navigation-settle spec). The counting in `enforce_breaker` stays as built:
  - any act row with `committed` false is a strike;
  - a step's clock ends at the first committed act for its index, and never restarts;
  - time paused for a person is counted by neither clock.

  One consequence: a failed trial whose gesture settled is a committed act row, so it resets the strikes and ends that index's clock. `TRIAL_CAP` and the stage caps are what bound tries. This spec asks for no value of the unlocated-step policy (AC-OA1.4).
- **AC-AA4's lead (author-agent spec).** The result of `observe` and `act` carries "the one `author-steps.jsonl` line that call appended". As built, the app accepts no line or one line per call, and returns an error for more, or for a line over 64 KiB. This spec never needs a second line in one call (AC-AS1.5). `write_plan` spawns no CLI, as signed; as built its handler writes `author-plan.json` itself. This spec adds no refusal there: `stamp` and `finalize` are what stop a run while a word is open (AC-AS1.2, AC-AS6.1).
- **AC-SA2.4: lint** (stamp seam spec). The fingerprint never makes `lint` exit non-zero (AC-AS13.2).
- **AC-SA5.2 to AC-SA5.4 and AC-AA7.1: the login profile.** As built, provision writes `target.login_profile` after the Glance approval, and that key is outside the approved hash.
- **Replay.** No replay code changes (`CQ-AS28`, AC-AS11.3).

## 4. Acceptance criteria (EARS, failure paths first)

### 4.0 Run-time rules (generated from the model)

Tables R1 to R5 are generated by [`ldatm-author-ask-on-screen.rules/tables.py`](ldatm-author-ask-on-screen.rules/tables.py) from [`rules.py`](ldatm-author-ask-on-screen.rules/rules.py) in the same folder, which is normative for these rules. Where prose in this spec and the model disagree, the model wins and the prose is a defect.

<!-- generated by ldatm-author-ask-on-screen.rules/tables.py from rules.py; do not edit by hand -->

**Table R1. Refusals, in the order the helper checks them.** The first that holds gives the one reason and the one refusal record. A refusal record is not an act row and not a breaker strike.

| # | Cause | Refuses | Holds when | Sets `ask_due` with cause | Next move |
|---|---|---|---|---|---|
| 1 | `stale_observe` | act, probe, return, dismiss, ask, finalize | No observe line follows the latest act. Every call that acts or asks is chosen from a fresh observe. | — | Observe. |
| 2 | `step_unnamed` | act, probe | The call is malformed: an act names neither a prose step nor a helper role, or both; its prose step is not a row of the word table; a probe names no arrival word; or a prose step's act is on a row inside an alert or sheet the test does not name. (An argument check: the model only makes well-formed calls.) | — | Repeat the call with the field put right. |
| 3 | `judge_pending` | act, probe | A trial or probe is not judged yet, because the observe after it showed an alert the test does not name. | — | Observe. |
| 4 | `off_path` | act, probe | A detour is open: a failed trial, a failed step act or a probe left the screen it started from, or the person called a tap wrong. | — | Take the one return tap, or observe so the helper rebuilds. |
| 5 | `return_limit` | return | No detour is open, its one return tap is already taken, or the device is lost. | — | Observe. |
| 6 | `dont_tap` | act, probe, return, dismiss | The row is an avoided row: it matches a word the test says not to tap in the act's step (for a helper act, the walk's current step). A refused dismissal's next move is always an ask on the signed form, where the person answers the alert. | — | Pick another row. |
| 7 | `device_off_path` | act, probe | A detour's return check and its rebuild both failed: the device is lost. | — | Ask now, on this screen. |
| 8 | `ask_first` | act, probe | `ask_due` is set for a word. | — | Ask now, on this screen. |
| 9 | `conflicting` | act | The row is a candidate of a conflicting word of the step, and no person lock covers it. | `conflicting` | Ask now, on this screen. |
| 10 | `low_confidence` | act, probe | A trial's confidence, or a probe's for a word with `arrival_pending`, is below CONFIDENCE_MIN. | `low_confidence` | Ask now, on this screen. |
| 11 | `trial_cap` | act | The word already holds TRIAL_CAP failed trials (plus one after a note answer). | `trial_cap` | Ask now, on this screen. |
| 12 | `probe_not_pending` | probe | The probed word has no `arrival_pending` entry. | — | Go on with the step; the word needs no probe. |
| 13 | `probe_limit` | probe | The word already had its one probe (plus one after a note answer). | `probe_failed` | Ask now, on this screen. |
| 14 | `probe_repeat` | probe | This row was already probed for this word. | — | Pick another row. |
| 15 | `arrival_pending` | act, finalize | An arrival word of an earlier step is pending, and this act names a later step, or this is finalize. | — | Probe once for each pending word, or ask. |
| 16 | `step_done` | act | Every own word of the act's step is covered, and the row is a candidate of an uncovered own word of a later step. | — | Name the later step in `prose_ref`. |
| 17 | `word_locked` | act | The word is locked to another row, and that row is on this screen. | — | Use the locked row, or go on. |
| 18 | `trial_repeat` | act | This candidate already failed a trial for this word. | — | Pick another row. |
| 19 | `untappable` | act | The candidate has no unique rung, so it is never a trial target. | — | Pick another row. |
| 20 | `memory_first` | act | The locator memory holds a lock for this word, its row is a tappable candidate here and untried, and this is another row. | — | Pick another row. |
| 21 | `memory_rejected` | act | A reviewer rejected this row for this word before, and another untried tappable candidate exists. | — | Pick another row. |
| 22 | `stay_unchecked` | act | A trial declares `expect: stay`, its gesture is not a tap, and it declares no check. (An argument check: the model only makes well-formed calls.) | — | Repeat the call with the field put right. |

The next move a refusal record names is the first that applies: observe, while no observe follows the latest act or a trial or probe is not judged; return or observe, while a detour is open; ask, while `ask_due` is set; otherwise the cause's own move in the table.

**Table R2. Refusals of an ask on the decision form.**

| Cause | Holds when | Next move |
|---|---|---|
| `stale_observe` | no observe line follows the latest act | Observe. |
| `judge_first` | a trial or probe is not judged yet | Observe. |
| `return_first` | a detour is open and the device is not lost | Take the one return tap, or observe so the helper rebuilds. |

**Table R3. Latches.**

| Latch | Set by | Cleared by | Refuses |
|---|---|---|---|
| `judge_pending` | a trial or probe whose next observe shows an alert the test does not name | the first later observe with no such alert: it judges the act | acts and probes (`judge_pending`); not a dismiss, an ask on the signed form, an observe or finalize |
| `off_path` | a judging observe on which a failed trial, a failed step act or a probe left the screen it started from; an answer that calls a leave lock wrong | an observe whose return check passes; a rebuild whose check passes; a person's "back" answer whose resume check passes | acts and probes (`off_path`); an ask is refused `return_first` |
| `arrival_pending` | an arrival observe on which an arrival word of the step has no candidate and no lock | a later arrival observe of the step with exactly one candidate (settled) or several (a `shown` lock); a probe lock; an answer | an act of a later step and finalize (`arrival_pending`) |
| `ask_due` | a refusal whose cause sets it (Table R1); a judging observe on which every tappable candidate of the word has failed, or a person-picked row failed; a failed probe when the word has no probe left; a conflicting arrival word that its arrival observe or a probe shows; a lost device (key `device`). An `uncertain_step` refusal at finalize sets nothing: its record names the open words, and the agent may ask about them | only an answer | every act and probe (`ask_first`, or `device_off_path` for the device) |

**Table R4. An ask decision's cause.** Code writes it; the first row that holds gives it.

| Cause | Holds when | Trigger | Answers offered |
|---|---|---|---|
| `device_off_path` | a detour's return and its rebuild failed | T5 | back, stop |
| `conflicting` | the word is a conflicting word | T5 | pick, typed, stop |
| `answer_failed` | the act on a person's pick did not work | T5 | pick, typed, stop |
| `trial_cap` | a trial was refused `trial_cap` | T5 | pick, typed, note, stop |
| `all_failed` | every tappable candidate failed a trial | T5 | pick, typed, note, stop |
| `untappable` | the word has candidates on the cited observe and none is tappable | T5 | pick, typed, stop |
| `probe_failed` | the arrival word's probe failed, or a probe was refused `probe_limit` | T1 | pick, typed, note, wrong_tap, stop |
| `low_confidence` | a trial or probe for the word was refused for a low score | T4 | pick, typed, note, stop |
| `no_candidate` | the word has no candidate on the cited observe | T1 | pick, typed, note, wrong_tap, stop |
| `untried` | a late ask, and the word has a candidate that was not tried | T5 | pick, typed, stop |
| `agent_choice` | no row above holds | T4 | pick, typed, note, stop |

**Table R5. Answers.**

| Answer | Offered for | Effect |
|---|---|---|
| `pick` | a row of the cited observe that is a candidate of the word | a lock with source `person`. For an own word, the next act on that row is judged as a trial; if it fails, the lock is withdrawn, the row barred and `ask_due` set again (`answer_failed`) |
| `typed` | the item's exact screen text, matched by code on the cited observe | as `pick` for the one row it matches; with no match or several, the form says so and stays open (the model treats it as `pick`) |
| `note` | once per word, not for `conflicting`, `answer_failed`, `untappable`, `untried` or a device ask | clears `ask_due` and the low-score mark; an own word whose every candidate failed may have each candidate tried once more, and its cap rises by one; an arrival word gets one more probe |
| `wrong_tap` | a decision for an arrival word whose step's last `leave` act holds a lock with source `trial` | the lock becomes a failed trial (row barred, counts toward TRIAL_CAP); that act becomes a detour; `off_path` is set from its observe; the step's arrival words lose `arrival_pending`; `ask_due` is set for the own word when every tappable candidate has now failed |
| `go_on` | a decision whose word has no `ask_due` (an ask the agent chose to open, or after an `uncertain_step` refusal) | nothing changes for that word; the run goes on |
| `back` | a device ask only | the resume check compares the screen with the detour's start; passed clears the device `ask_due` and `off_path` |
| `stop` | always | ends the run `attempted_and_failed` |

### AC-AS1 — The walk: what each act may do, and in what order

- **AC-AS1.1 (IF-THEN, an act that names no step; G6).** IF an `act` carries neither `prose_ref` nor `helper` (`dismiss`, `unplanned_screen`, `wait`, `probe` or `return`), or carries both, or carries a `prose_ref` that is not a row of the start record's word table, or is a probe whose `probe_for` names no arrival word, or carries a `prose_ref` while its row lies inside an alert or sheet the test does not name, THEN the helper MUST refuse it with `step_unnamed` (Table R1 row 2) and MUST NOT perform the gesture. Whether or not it fires:
  - (a) `dismiss`, `unplanned_screen` and `wait` are the signed helper kinds. Such an act is a helper step's act, whose plan step carries the same `helper_kind` and an empty `prose_ref`, unless it lies inside a detour (§2): then it is a detour, with no plan step;
  - (b) `probe` and `return` are detours and never plan steps;
  - (c) the act that carries out a person's answer to an alert or sheet ask (AC-IB5.1) always carries `helper: unplanned_screen` (`CQ-AS111`). Outside a detour its plan step is a helper step: it raises R2, is not a main step, and is never an assist (AC-AS14.1). The ask, the observe it cites and the act carry one `step_index`, which no earlier act row carries (AC-AS8.8).
- **AC-AS1.2 (WHEN, an arrival observe; G8, G17).** WHEN a step's act's arrival observe is taken, the helper MUST check each arrival word of that act's own prose step (even when an earlier act named a later step) that holds no lock, is not settled and has no `ask_due` (`evaluate_arrival` in the model):
  - (a) a conflicting word: `ask_due` with cause `conflicting` when the observe shows a candidate of it; otherwise `arrival_pending`, as for any arrival word (`CQ-AS110`);
  - (b) exactly one candidate: the word is settled and its `arrival_pending` is cleared, with no lock;
  - (c) more than one candidate: a lock with source `shown` (AC-AS1.7), and its `arrival_pending` is cleared;
  - (d) no candidate: `arrival_pending` is set for the prose step and word (`E` for a word of the Expected block).

  `arrival_pending` refuses only what Table R1 row 15 says. `write_plan` is never refused: its handler spawns no helper (AC-AA4's lead), and a plan written while a word is open is never stamped.
- **AC-AS1.3 (Ubiquitous, what an observe lists, and which step an act is for; G8).** Every observe result MUST list each named target of the test that no lock covers, with the prose step that names it, its candidates on this screen with each one's kind and whether it is tappable, its avoided rows, and whether it is a don't-tap or a conflicting word; and the latches of Table R3 that are set. `observe` takes no new input: code derives the word table from the prose (AC-AS12.4).
  - (a) An act is a trial for at most one word: an own word of the step it names (§2, Trial). An own word that no act matches stays open until `finalize` (AC-AS6.5).
  - (b) An act that names a step whose own words are all covered, other than by a person's pick not yet acted on, on a candidate of an uncovered own word of a later step, is refused `step_done` (Table R1 row 16, `CQ-AS108`).
- **AC-AS1.4 (IF-THEN, a conflicting word; G7).** IF an act's row is a candidate of a conflicting word of its step that no lock covers, THEN the helper MUST refuse it with `conflicting` and set `ask_due` (Table R1 row 9). An act of the step on a row that is not a candidate of the word is let through, so the step can reach the word's screen. Code never tries a conflicting word before a person picks its row (the first act on a person's pick is judged as a trial, §2 Trial), and never writes a `probe` or `shown` lock for it (AC-AS1.2(a), AC-AS3.3(b)); only a person's answer locks it (Table R5). The act on the picked row is not refused `dont_tap`, because the word's rows are not avoided rows.
- **AC-AS1.5 (Ubiquitous, one line per call).** Each `observe` call and each `act` call MUST append at most one line to `author-steps.jsonl`. What code learns about an earlier act is written as fields of a later line:
  - `trial_result`: `worked` or `failed` on a judging observe's line, and `alert` on the line of an earlier observe that shows an alert or sheet the test does not name. With `failed`, `trial_outcome` is `screen_unchanged` (a leave whose screen did not change), `left_screen` (a stay whose settle outcome is not `present`) or `check_failed` (a stay whose check did not pass);
  - `probe_result`: `found` or `failed`, with the number of rows that matched, or `alert` as for `trial_result`;
  - `act_result`: `failed`, with `act_outcome` `left_screen` and `act_line`, on the judging observe's line of a failed step act; `alert` as for `trial_result`;
  - `lock`: a list of locks, each with the prose step, the normalised word, the row identity and the source, and for a trial also `rank`, `reason`, confidence, the candidates not tried, the memory record that gave the rank and any rejected memory record for its row (AC-AS2.7, AC-AS9.6). Source `trial` or `probe`: on its judging observe's line. Source `shown`: on its arrival observe's line. Source `person`: the `ask_answer` record is the lock;
  - `lock_withdrawn`: the prose step, the word and the reason, on the judging observe's line of a failed act on a person's pick, or on the `ask_answer` record of a `wrong_tap` answer (Table R5);
  - `return_check` (`passed` or `failed`) on the line of each observe taken while `off_path` is set, and `rebuild` (`rebuilt`, `blocked` or `not_started`), with `rebuild_detail` when the rebuild stopped early or did not start, on the observe that rebuilt or could not (AC-AS4.2);
  - `judge_wait_s` and `judge_deadline_hit` on a judging observe's line (AC-AS2.14).

  Also:
  - (a) each `trial_result`, `probe_result`, `act_result`, `lock` with source `trial` or `probe`, and `lock_withdrawn` MUST carry `act_line`: the 1-based line number in `author-steps.jsonl` of the act it is about. The file is append-only, so the number is stable;
  - (b) an act with no settle outcome, or one the device did not confirm, gets none of these fields;
  - (c) these fields name rows by candidate id, and give a kind only for a row that matches a word, so a line stays under the app's limit of 64 KiB.
- **AC-AS1.6 (IF-THEN, a refusal; `CQ-AS67`, `CQ-AS112`).** IF a call meets a condition of Table R1, THEN the helper MUST refuse it as Table R1 says, before the gesture:
  - (a) the first row that holds, in the table's order, gives the one cause; a row that is not the first match writes nothing and sets nothing;
  - (b) for an act, a probe, a return tap or a helper act, the helper MUST append one refusal record and no act row. An ask is refused as AC-AS6.14 says; `stamp` and `finalize` refuse with the cause, and a `finalize` refused `uncertain_step` appends the record of AC-AS6.5;
  - (c) the record holds `phase: "refusal"`, the cause, the prose step or helper role, the word and the row where the cause names them, and `next`: the first move that applies by the rule under Table R1 (`next_move` in the model), with one exception that comes before that rule: a dismissal refused `dont_tap` always names an ask on the signed form, where the person answers the alert (`refusal` in the model, AC-AS2.1). An `arrival_pending` record names every pending entry, as prose step and word;
  - (d) the record is not a trial and not a breaker strike. As built, a refusal for a bad argument writes no line, and any other refusal appends an act row with `committed` false, a strike;
  - (e) at `finalize`, `prose_changed` is checked before every row of Table R1 (AC-AS12.1), and `uncertain_step` after all of them (AC-AS6.5).

  One selftest per row of Table R1.
- **AC-AS1.7 (WHEN, an arrival word that several rows show; `CQ-AS71`).** WHEN AC-AS1.2(c) locks an arrival word with source `shown`:
  - (a) the lock is an entry of the `lock` list on that arrival observe's one line, and holds the row identity of every candidate;
  - (b) the run does not try, probe or ask the word;
  - (c) the lock raises one R3 (AC-AS8.3), does not clear `terminal_anchor_unproven` (AC-AS8.9) and is never written to the locator memory (AC-AS9.5). Code confirms only that the arrival screen shows the word; which row the test means is for the review;
  - (d) when the last numbered step and `E` both hold the word as an arrival word, each entry gets its own `shown` lock on that line, and each raises one R3.
- **AC-AS1.8 (IF-THEN, a call with no fresh observe; `CQ-AS102`).** IF an act, a probe, a return tap, a helper act, an ask or `finalize` is called while no observe line follows the latest act, THEN the helper MUST refuse it with `stale_observe` (Table R1 row 1, Table R2) and MUST NOT perform the gesture. The `step_index` of the call and of the latest observe are not compared.
- **AC-AS1.9 (Ubiquitous, the latches; `CQ-AS113`).** The helper MUST keep the latches `judge_pending`, `off_path`, `arrival_pending` and `ask_due` (§2), and set them, clear them and refuse with them as Table R3 says. One selftest per row of Table R3.

### AC-AS2 — Trying candidates

- **AC-AS2.1 (IF-THEN, an avoided row; G5, G6, `CQ-AS10`, `CQ-AS13`).** IF an act, a probe, a return tap or a dismissal is on an avoided row of its step (for a helper act, the walk's current step), THEN the helper MUST refuse it with `dont_tap`, naming the word (Table R1 row 6). A refused dismissal's next move is an ask on the signed form, where the person answers the alert (`CQ-AS120`).
  - (a) An act's step is its `prose_ref`. A probe's step is the prose step of the entry its `probe_for` names, and for a word of `E` the step a return tap uses. A return tap's step is the highest prose step that a step's act has named, or the first prose step before any.
  - (b) A return tap refused `dont_tap` leaves the detour open, and the next observe rebuilds (AC-AS4.2).
  - (c) Avoided rows are never candidates, so no rank picks one, and a refused act is not a trial. The run never asks about a don't-tap word. A conflicting word is not a don't-tap word (AC-AS1.4).
  - (d) Which item a warning means, when that is not the literal word, rests on the agent's reasoning, which is recorded for the review.
- **AC-AS2.2 (IF-THEN, a repeated trial; G11, `CQ-AS75`).** IF a trial is on a candidate that already failed a trial for the same prose step and word (the same candidate, §2), THEN the helper MUST refuse it with `trial_repeat` (Table R1 row 18). Two candidates that share a row identity may each be tried once (`CQ-AS29`). An act with no settle outcome is not a trial. After a note answer on a word whose every candidate failed, each may be tried once more (Table R5, `CQ-AS109`).
- **AC-AS2.3 (IF-THEN, skipping the remembered row; G9).** IF the observe named a memory hit for a word (AC-AS9.2), the word has no failed trial yet, and a trial is on another row, THEN the helper MUST refuse it with `memory_first` (Table R1 row 20). The exceptions:
  - (a) an act whose `instruction` is a verbatim substring of its prose step, checked by code. That quote is how an explicit instruction in the test wins over the memory, for a hit and for a rejected row (AC-AS9.6);
  - (b) the act on the row of a person's lock (Table R5).
- **AC-AS2.4 (IF-THEN, a low score; G9, `CQ-AS15`, `CQ-AS78`).** IF a trial's `confidence` is below `CONFIDENCE_MIN`, and the row is not a person's pick, THEN the helper MUST refuse it with `low_confidence` and set `ask_due` for the word (Table R1 row 10), so the run asks on the screen the act was for. On an act that is neither a trial nor a probe, `confidence` is recorded for the review and refuses nothing. `confidence` never feeds C1 to C3 or a trial's result.
- **AC-AS2.5 (IF-THEN, a trial whose effect cannot be confirmed; G12).** IF a trial names `expect: stay`, its gesture is not a tap, and it declares no check (typed text through `text` or `text_env`, or `finished_query`), THEN the helper MUST refuse it with `stay_unchecked` (Table R1 row 22). A `stay` tap that declares no check is not refused: its check is the tapped row's value (AC-AS2.6).
- **AC-AS2.6 (Ubiquitous, how a trial is judged; G12, G13, `CQ-AS12`).** Code confirms only the effect the act declared, on the judging observe, never on the settle outcome alone (`observe` in the model).
  - (a) **Leave works** when the act names `expect: leave` and the judging observe, after the wait of AC-AS2.14, shows that the screen changed. The test names an alert or sheet when a named target matches its name or label.
  - (b) **Stay works** when the act names `expect: stay`, its `settle_outcome` is `present`, and its check passes on the judging observe. The check is the one the act declares or, for a tap that declares none, the value check. It passes:
    - for `text`, when the act's line records `typed_word` (AC-AS2.11(b)), when the typed row's value on that observe contains that word-table target, by C2's normalisation; otherwise as for `text_env`. Code never compares or records the typed text itself (`CQ-AS98`);
    - for `text_env`, when the typed row's value on that observe is not empty and differs from its value on the act's observe. Code compares the two observed values only, and never compares or records the key's value;
    - for `finished_query`, as the signed completion check reads it: the query names a unique row on that observe, and no row on the act's observe;
    - for the value check, when the tapped row (the same candidate, §2) is on that observe and its `value` differs from its value on the act's observe. A switch, a checkbox and a stepper change this way.
  - (c) **An alert waits.** An observe that shows an alert or sheet the test does not name judges nothing: its line carries `trial_result: alert`, and `judge_pending` holds (Table R3). The agent handles the alert by AC-IB5.1 (ask) or AC-IB5.2 (dismiss, as a helper act).
  - (d) **No outcome is no result.** An act with no settle outcome is not a trial and has no result. It stays an act row whose `committed` is false, as today, and its row may be tried again.
  - (e) **A trial that works** locks the word with source `trial` (AC-AS2.7) or, on a person's pick, keeps the person's lock. When it names `expect: leave`, its judging observe is the step's arrival observe (AC-AS1.2).
  - (f) **Anything else fails**, recorded with `trial_result: failed` and its `trial_outcome`. The row is barred (AC-AS2.2) and the gesture is a detour (AC-AS8.8). On a person's pick, the lock is withdrawn and `ask_due` is set (`answer_failed`). Otherwise `ask_due` is set (`all_failed`) only when every tappable candidate of the word on the trial's observe has now failed. When the screen changed, `off_path` is set from the trial's observe (AC-AS4.1).
  - (g) Code cannot tell a wrong item that leaves the screen from the right one. The guards are the step's arrival words, the don't-tap words, the `wrong_tap` answer (Table R5) and the review of every lock (AC-AS8.3).
- **AC-AS2.7 (WHEN, a trial works; `CQ-AS7`).** WHEN a trial works, the helper MUST lock the word for that prose step with source `trial`.
  - (a) The lock holds:
    - the row identity, the act, the judging observe, and the confidence;
    - `rank`, which code derives and the agent does not supply: `memory` when the row is the memory hit the observe named, else `instruction` when the act's `instruction` is a verbatim substring of its prose step, else `agent`;
    - the act's `reason` and `instruction`, as the act row recorded them. A text that looked secret is held as `[withheld]` (AC-AS10.4);
    - the memory record that gave the rank, if any;
    - the candidates not tried.
  - (b) A lock with source `trial` changes only by a person's `wrong_tap` answer (Table R5, `CQ-AS101`).
- **AC-AS2.8 (Ubiquitous, greedy order; `CQ-AS7`).** The greedy order is:
  1. the memory hit;
  2. else, the row an instruction in the test singles out, quoted in `instruction`;
  3. else, the agent's own ranking.

  - (a) A row the memory holds as rejected comes last, unless an instruction in the test singles it out and the act quotes it in `instruction`.
  - (b) Code checks rank 1 (`memory_first`, AC-AS2.3) and the rejected row (`memory_rejected`, AC-AS9.6), and records the rank (AC-AS2.7).
  - (c) Rank 2 over rank 3 is the agent's reasoning, because code cannot tell which item a sentence singles out. It is the prompt's contract (AC-AS10.2), and the review shows each lock's `reason` and `instruction` (AC-AS8.3).
  - (d) Each trial's `reason` says why the agent chose the row, in one line. It names items by screen text, kind and, when texts repeat, position.
- **AC-AS2.9 (IF-THEN, the cap; `CQ-AS29`).** IF a prose step and word already hold `TRIAL_CAP` failed trials (plus one after a note answer), counted since the word's last note answer as §2 `TRIAL_CAP` says, THEN the helper MUST refuse a further trial with `trial_cap` and set `ask_due` (Table R1 row 11). A refusal and an act with no settle outcome are not counted; a lock the person called wrong is (§2, Failed trial).
- **AC-AS2.10 (WHILE, tries remain; `CQ-AS29`).** WHILE a word has an untried tappable candidate, a failed trial, other than an act on a person's pick (AC-AS2.6(f)), MUST NOT set `ask_due` for it (Table R3). Each candidate is tried at most once per prose step and word since the word's last note answer, likeliest first (§2, `TRIAL_CAP`).
- **AC-AS2.11 (Ubiquitous, a typed word).** A named target that equals, by C2's normalisation, the literal text a step's act types (`text`, never `text_env`) MUST count as covered for its prose step (AC-AS8.2).
  - (a) The helper MUST NOT try it, accept a probe for it, or set `ask_due` for it.
  - (b) The act's line records `typed_word`, the target's position in the start record's word table, and never the text.
- **AC-AS2.12 (IF-THEN, a candidate that cannot be tapped; `CQ-AS62`).** IF a trial is on a candidate that is not tappable (§2), THEN the helper MUST refuse it with `untappable` (Table R1 row 19).
  - (a) The helper MUST NOT count such a candidate as untried and MUST NOT name it as a memory hit.
  - (b) An act on a row with no unique rung that is not a trial is refused by AC-OA4.4 as signed, with an act row whose `committed` is false.
- **AC-AS2.13 (IF-THEN, another candidate of a locked word; `CQ-AS70`).** IF an act is on a candidate of an own word of its step that is locked to another row, and that row is on the act's observe, THEN the helper MUST refuse it with `word_locked` (Table R1 row 17), naming the word and the locked row. An act on any row of a locked word is not a trial, other than the first act on a person's pick (§2, Trial).
- **AC-AS2.14 (WHILE, the new screen is not drawn yet; `CQ-AS74`).** WHILE the judging observe of a trial with `expect: leave`, or of a probe, reads the same set of row identities as the act's observe, or reads two sets in a row that differ, the helper MUST read the page source again and MUST NOT judge.
  - (a) The wait ends when two reads in a row show the same set and that set differs from the act's observe, or when the act's `deadline_s` has passed. It is counted from the latest of the act's `started_at`, the `started_at` of any later act before the judging observe (such as a dismissal or an answered act, AC-AS2.6(c)), and the `resumed_at` of any later `resume` record, so time spent on an alert or paused for a person never uses up the wait. `judge_wait_s` is measured from the same point.
  - (b) The helper then judges the last read by AC-AS2.6 or AC-AS3.3.
  - (c) The observe appends one line, for the last read, with `judge_wait_s` and `judge_deadline_hit`.
  - (d) A `leave` trial fails for an unchanged screen only when `judge_deadline_hit` is true.
  - (e) A row that does nothing therefore costs up to `deadline_s` per failed trial, at most `TRIAL_CAP` times per word per note round (plus one after a note answer, §2 `TRIAL_CAP`).
- **AC-AS2.15 (WHEN, a step's act that should stay left its screen; `CQ-AS123`).** WHEN the judging observe of a failed step act (§2) is taken, the helper MUST record `act_result`, set `off_path` from the act's observe (AC-AS4.1), and remove each own word that this act settled, so the step waits for an act that works.

### AC-AS3 — Probing for an expected word (`CQ-AS6`, `CQ-AS14`)

- **AC-AS3.1 (IF-THEN, a probe past its limit; G4).** IF a probe is taken for a word that already had its one probe (plus one after a note answer), THEN the helper MUST refuse it with `probe_limit` and set `ask_due` with cause `probe_failed` (Table R1 row 13). A refused probe is not counted.
- **AC-AS3.2 (WHERE, an arrival word with no candidate; G1, G2, G3).** WHERE `arrival_pending` is set for an arrival word, the agent MAY take one probe for it: a tap on one row of the current screen that is not an avoided row, then an observe of the screen it opens, which judges it (AC-AS3.3). Every probe:
  - (a) is recorded as AC-IB5.4 says (§3.1), stays out of the plan, the replay script and rebuild, needs no arrival anchor, and raises R2;
  - (b) is a detour, so C3 does not fail its step for it (AC-AS8.8);
  - (c) sets `off_path` when its judging observe shows that the screen changed, and the return follows AC-AS4.

  A probe for a word that is not pending is refused `probe_not_pending` (Table R1 row 12), and one on a row already probed for the word is refused `probe_repeat` (row 14, `CQ-AS107`). A step's own word is never probed: with no candidate, it is asked on its own screen (AC-AS6.1(a)).
- **AC-AS3.3 (WHEN, a probe is judged; G4).** WHEN a probe's judging observe is taken (after the wait of AC-AS2.14, never on its settle outcome), the helper MUST judge it (`observe` in the model):
  - (a) exactly one candidate of the word, which is not a conflicting word: a lock with source `probe` under the prose step of the `arrival_pending` entry `probe_for` names, recording the probed and the found rows, and that entry is cleared;
  - (b) a conflicting word with a candidate: `ask_due` with cause `conflicting`, the entry cleared, and no lock. The probe leaves as any probe does: when the screen changed, `off_path` is set and the run returns as usual (AC-AS4) before it asks. The ask's decision for the word shows this judging observe, with its rows, not the screen the ask cites (AC-AS6.2(f), `offered` in the model, `CQ-AS121`);
  - (c) otherwise the probe failed, and `ask_due` is set with cause `probe_failed` only when the word has no probe left (`CQ-AS106`);
  - (d) the lock stands even if the return then fails (AC-AS4.2);
  - (e) a probe with no settle outcome has no result and is not counted.

  One probe counts for every `arrival_pending` entry of the same word, as when the last numbered step and `E` both hold it: (a) writes one lock for each such entry that has no `ask_due`.
- **AC-AS3.4 (IF-THEN, a probe on a low score).** IF a probe's `confidence` is below `CONFIDENCE_MIN` and its word has `arrival_pending`, THEN the helper MUST refuse it with `low_confidence` and set `ask_due` for the word (Table R1 row 10). A probe for a word with no `arrival_pending` is refused `probe_not_pending` instead, whatever its score (Table R1 row 12, AC-AS3.5). A refused probe is not counted.
- **AC-AS3.5 (IF-THEN, a probe for a word that is not pending; `CQ-AS70`).** IF a probe names in `probe_for` an arrival word whose `arrival_pending` is not set (it has a candidate, a lock covers it, or no act of its step has left the screen yet), THEN the helper MUST refuse it with `probe_not_pending`, naming the word (Table R1 row 12). A probe that names no arrival word is refused `step_unnamed` (AC-AS1.1).

### AC-AS4 — Returning after a failed trial, a failed step act or a probe (G10)

- **AC-AS4.1 (WHEN, the step's screen was left; `CQ-AS99`, `CQ-AS114`).** WHEN the judging observe of a failed trial, a failed step act or a probe shows that the screen changed from the detour's start, the helper MUST set `off_path` (Table R3). Acts and probes are refused `off_path` (Table R1 row 4) until it clears. The agent then takes the one return tap and observes, or observes at once.
  - (a) On each later observe while `off_path` is set, after a wait for a steady screen as AC-AS2.14 makes with the return tap as its act, the helper MUST run the return check (§2) and record `return_check` on the line.
  - (b) IF it passes, THEN `off_path` clears.
  - (c) IF it fails, THEN the helper rebuilds in that same call (AC-AS4.2). No second return tap and no second observe are taken.
  - (d) `off_path` refuses no return tap, helper act, observe or `finalize`; an ask on the decision form is refused `return_first` (Table R2).
- **AC-AS4.2 (IF-THEN, the return check fails; `CQ-AS100`).** IF the return check fails on an observe while `off_path` is set, THEN, inside that observe call (`return_check` and `replay_screen` in the model):
  - (a) **a rebuild can run** (AC-AS6.12): the helper MUST rebuild by the rebuild steps of AC-IB4.2 as amended (§3.1), replaying every step's act and no detour, read the screen again and run the return check again. IF it passes, THEN `off_path` clears;
  - (b) **no rebuild can run, it stops early, or its check fails:** the helper MUST set `ask_due` for the device, with cause `device_off_path` (Tables R3, R4). Acts and probes are then refused `device_off_path` (Table R1 row 7) and a return tap `return_limit`, and the agent asks at once (AC-AS6.13);
  - (c) the line holds the page source and rows read last, `return_check` for the last check, `rebuild` (`rebuilt`, `blocked` or `not_started`), and `rebuild_detail` when the rebuild stopped early or did not start. The call appends one line and no `resume` record (AC-AS1.5);
  - (d) a lock the detour's word holds stands.
- **AC-AS4.3 (retired 2026-12-10).** Replaced by the `wrong_tap` answer (Table R5, AC-AS6.6): the agent can no longer withdraw its own `leave` lock (`CQ-AS101`).
- **AC-AS4.4 (IF-THEN, a return tap past the limit; `CQ-AS99`).** IF a return tap is called when no detour is open, when the detour's one return tap is already taken, or when the device's `ask_due` is set, THEN the helper MUST refuse it with `return_limit` (Table R1 row 5).
- **AC-AS4.5 (retired 2026-12-10).** Replaced by the `off_path` latch (AC-AS4.1) and the `judge_pending` latch (Table R3): `return_pending` and its judging window are gone (`CQ-AS99`, `CQ-AS113`).

### AC-AS5 — A device that isn't there (G16)

- **AC-AS5.1 (IF-THEN, the device is lost; `CQ-AS60`).** IF an observe or an act can't reach the device, THEN:
  - (a) the helper MUST open a new session once, as AC-IB4.4 does, and repeat the observe;
  - (b) it MUST NOT repeat an act. An act it couldn't confirm has no result (AC-AS2.6) and is not judged.

  IF the device is still unreachable, THEN:
  - (c) the helper MUST end the run;
  - (d) it MUST write `status` `attempted_and_failed` and `failure_reason` `no_progress: device_lost` to `author-meta.json`, and exit 3;
  - (e) it MUST append no line beyond the call's own one line (AC-AS1.5);
  - (f) it MUST write no lock and no trial result;
  - (g) it MUST NOT write `pause-state.json`. The run does not pause: no ask or review waits, so AC-IB4 does not apply.
  - (h) AC-AS12.3 holds for this stop.
- **AC-AS5.2 (IF-THEN, an ask on a lost device).** IF the device can't be reached for the check of AC-AS6.4 when an ask is opened, after one new session, THEN the helper:
  - (a) MUST serve no form;
  - (b) MUST append no `ask` record and no `pause` record;
  - (c) MUST end the run as AC-AS5.1 does, with `no_progress: device_lost`.

  A review form needs no device and is served as signed.

### AC-AS6 — Asking only when blocked or unsure

- **AC-AS6.1 (IF-THEN, a blocked word; G17, G18, `CQ-AS8`, `CQ-AS105`).** IF an event of Table R3's `ask_due` row happens, THEN the helper MUST set `ask_due` for that word, or for the device, on the line that shows the event: the refusal record, the judging observe, the arrival observe or the observe that tried to rebuild. Only an answer clears it, and code never writes a lock for a word whose `ask_due` is set. While it is set, acts and probes are refused (Table R1 rows 7 and 8), and while the device's is set, a return tap too (row 5). A helper act, an observe, `write_plan` and `finalize` are not refused for it. Also:
  - (a) an own word with no candidate, or with no tappable candidate, on the screen where its step acts on it is asked by the agent directly, on that screen, and is never probed. One that a later act of the same step may still reach stays open until then (AC-AS1.3);
  - (b) an arrival word with no candidate, for which the agent won't probe, is asked by the agent directly;
  - (c) these asks, and an ask after a failed probe, hold a decision with no pick (AC-AS6.2);
  - (d) with `ask_due` set and a detour open, the agent closes the detour before it asks (Table R2).
- **AC-AS6.2 (IF-THEN, a malformed ask; G18, G21).** IF any of the following holds for an ask on the decision form, THEN the helper MUST refuse the ask with `ask_shape`, naming the decision and the field, and serve no form:
  - the ask lacks `observe_path` or `step_index`, or `observe_path` names no observe this run recorded;
  - the ask holds an empty `decisions` list, or its `step_index` is not the lowest of its decisions';
  - a decision lacks `phrase`, `prose_ref`, `step_index`, `rows` or `reasoning`, or its `step_index` is not the cited observe's;
  - a decision names a row that isn't a candidate on the cited observe;
  - a decision's `pick` is not null and is not one of its `rows`, or is, for an own word, a candidate that is not tappable;
  - a decision's `pick` is null while its word is not a conflicting word and has a candidate on the cited observe that has not failed a trial and, for an own word, is tappable;
  - one of a decision's `pick` and `confidence` is null and the other is not;
  - a decision names a typed word or a don't-tap word, or two decisions name the same word and prose step;
  - a decision names a prose step and word that already hold a lock, other than the device's decision (`CQ-AS92`);
  - a decision names an own word of a prose step the walk has not reached (§2), the word has no `ask_due`, and no `uncertain_step` refusal record names it (`CQ-AS92`);
  - an `ask_due` word of the cited observe, or the device's `ask_due`, has no decision.

  How the checks read:
  - (a) the cited observe is the one the ask's `observe_path` names. One ask cites one observe, other than (f);
  - (b) a decision for a word with no candidate on the cited observe carries an empty `rows`, a null `pick` and a null `confidence`. Its `reasoning` says what the agent looked for, and names its best guess, if any, by screen text;
  - (c) a `pick` may also be null when every candidate has failed a trial or, for an own word, none is tappable, and for a conflicting word. A conflicting word's `reasoning` says which item the agent thinks the warning means, by screen text;
  - (d) the device's decision names the detour's word in `phrase` and `prose_ref`, with an empty `rows` and a null `pick` and `confidence`; no other check applies to it (AC-AS6.13);
  - (e) an ask on the signed form is checked by AC-IB3.1 as signed;
  - (f) for a decision whose word a probe found conflicting (AC-AS3.3(b)), the cited observe of these checks, of the typed match (AC-AS6.6(b)) and of the form (AC-AS7) is that probe's judging observe, not the ask's; AC-AS6.4 does not compare its rows (`CQ-AS121`).
- **AC-AS6.3 (WHEN, an ask is opened).** WHEN the agent asks on the decision form, one ask MUST hold every `ask_due` word of the cited observe, and the device's `ask_due` when it is set, and the run MUST pause once for that screen.
- **AC-AS6.4 (IF-THEN, the screen changed before the form opened; G14).** IF, when the ask is opened, the device is reachable, and the rows the decisions name differ in identity or bounds from the cited observe, THEN the form MUST be served as late, with the cited observe's screenshot, and the record carries `late: true` (AC-AS6.5(c)). The device's decision names no rows, so it never makes an ask late, and neither does a decision whose rows AC-AS6.2(f) reads on a probe's judging observe.
- **AC-AS6.5 (IF-THEN, a late ask; G19, G20, `CQ-AS2`, `CQ-AS103`).** IF `stamp` passes Table R1 and finds a named target that is not covered (AC-AS8.2), or `stamp` or `finalize` finds a listed phrase that fails C2, THEN (amended 2026-12-14: at `finalize`, a named target that is not covered is a deviation, AC-AS8.12, and no late ask):
  - (a) it MUST refuse with `uncertain_step` (AC-IB2.1, as §3.1 amends its lead), and append one refusal record with `next: ask` and a `failing` list that names, for each such word (several on one prose step included), the prose step, the word and the `observe_path` it was checked on. The record is not an act row, not a trial and not a breaker strike;
  - (b) it MUST set no latch and open no form. The agent may then ask about those words, citing that observe.

  Rules that go with a late ask:
  - (c) code sets `late: true`, not the agent, when a decision names a prose step and word that an `uncertain_step` record names (its `phrase` compared as a normalised word), or when AC-AS6.4 serves the form late. Code runs AC-AS6.4's check before it writes the causes (AC-AS6.9). The form says the app has moved on, unless the cited observe is the run's latest observe and AC-AS6.4 found no difference;
  - (d) a listed phrase is asked only this way;
  - (e) a late answer to an ask that an `uncertain_step` refusal called for only locks: the run never acts on it. A decision for a word with no `ask_due` offers `go_on` (Table R5);
  - (f) a late answer to an ask that AC-AS6.4 served late, before `finalize`, is acted on as if it were not late.
- **AC-AS6.6 (WHEN, the answer; `CQ-AS16`, `CQ-AS20`).** WHEN the person answers, each decision's answer MUST have the effect Table R5 gives it (`answer` in the model), and the form MUST offer only what Table R4 lists for the decision's cause, as Table R5's "Offered for" column narrows it (`offered` in the model): no `pick` of a row that already failed a trial, or that is not tappable, for an own word, no note once the word's note is used, and `go_on` only for a word with no `ask_due`. One selftest per row of Tables R4 and R5. Also:
  - (a) after a `pick` or `typed` answer for an own word, the agent acts on that row after resume, once the resume check passes (AC-AS6.11), unless AC-AS6.5(e) says the answer only locks;
  - (b) typed text is the exact screen text of the item the person found. IF code matches it to exactly one row of the cited observe that is not an avoided row and, for an own word, is tappable, THEN it locks as a `pick`, with `typed: true`. IF it matches zero rows, several, an avoided row or, for an own word, a row that is not tappable, THEN the form MUST refuse that submit, say why, bind nothing, keep the token unused and leave `ask_due` set;
  - (c) the note is sent to the agent verbatim and binds nothing;
  - (d) IF a submit carries an answer the form does not offer for a decision, THEN the form MUST refuse it, bind nothing, keep the token unused and leave `ask_due` set.
- **AC-AS6.7 (IF-THEN, a stop; G22).** IF any decision in a submit on the decision form is set to stop, THEN:
  - (a) the submit MUST bind nothing;
  - (b) the run ends `attempted_and_failed` with `ask_stopped: <the lowest step_index set to stop>`;
  - (c) the `ask` record keeps every decision's answer.

  On the signed form, answer C stops the run as signed (AC-IB3.3).
- **AC-AS6.8 (WHILE, paused).** WHILE the run is paused:
  - (a) it does not touch the device (AC-IB4.3);
  - (b) the person may use the device, for example to follow the steps to reproduce.

  On resume, the helper checks the screen (AC-IB4.2 as amended, AC-AS6.11), and rebuilds when it has moved and a rebuild can run (AC-AS6.12).
- **AC-AS6.9 (WHEN, an ask is recorded: its cause and trigger).** WHEN the helper records an ask on the decision form, code MUST write each decision's `cause` and trigger as Table R4 says, from the first row that holds (`cause_of` in the model). The agent supplies neither. How the rows read:
  - (a) `trial_cap`, `probe_failed` and `answer_failed` hold when `ask_due` was set with that cause; `all_failed` also when it was set with it, and otherwise is read on the cited observe, as `untappable` and `no_candidate` are; `low_confidence` when a trial or probe for the word was refused for a low score and no note followed; `untried` needs a late ask;
  - (b) `agent_choice` marks an ask that no event of Table R3 and no low score called for. The helper does not refuse it for its cause; AC-AS6.2 still applies, and DR-AS1 counts it;
  - (c) an ask on the signed form keeps the trigger it carries. Its `ask_shape` rule, its record and its choices A to D are the signed ones (AC-IB3.1, AC-IB3.3, AC-IB3.5);
  - (d) an ask about an `ask_due` word is on the decision form (AC-AS6.3);
  - (e) the signed form carries every ask that is not about a named target: an alert or sheet that asks under AC-IB5.1 (T2); a deviation (T3, AC-IB5.3); the agent's own doubt where no named target is in question (T4, AC-IB2.3); and a step with no qualifying arrival anchor (the signed §8 residual). As built, nothing resolves C1, so the useful answers to the last are C and D.
- **AC-AS6.10 (IF-THEN, the same ask again; `CQ-AS63`).** IF an `ask` call's input equals the input of an earlier ask that is answered, and `author-steps.jsonl` holds an `observe` line, an `act` line or a refusal record after that ask's `ask_answer` record, THEN:
  - (a) the helper MUST treat the call as unasked: it opens a new ask with a new `ask_id`, and the run pauses;
  - (b) it MUST NOT return the earlier answer;
  - (c) where a `resume` record ended that ask's pause, an `observe` line after that `resume` record does not count; only an `act` line or a refusal record does. The screen read a `resume` makes is not an `observe` line: its result is on the `resume` record (AC-AS6.11(b)).
- **AC-AS6.11 (IF-THEN, resume with no row to check; `CQ-AS72`).** On resume, the helper MUST check the screen before any act, by AC-IB4.2 as amended (§3.1).
  - (a) IF the signed check names no row, THEN the helper MUST compare the resume observe's set of row identities with that of the open ask's cited observe or, for a late ask, of the last observe before the pause. After a `back` answer, it compares with the detour's start observe (AC-AS6.13).
  - (b) The `resume` record's `anchor` MUST name what was checked: a row, or `row_set` with that observe's path.
  - (c) The helper MUST NOT record `matched` or `rebuilt` unless a check passed.
  - (d) IF the check fails, THEN the helper rebuilds once, when a rebuild can run (AC-AS6.12), and checks again. After a `back` answer it does not rebuild.
  - (e) IF the screen still does not match, THEN the run MUST stay paused with `resume_blocked: screen_mismatch`, as signed. The bound answer is kept, no form is served again, and each later resume runs the same check. The helper tells the person to bring the app back to the screen in the form's picture and resume again.
- **AC-AS6.12 (IF-THEN, a rebuild that cannot run; `CQ-AS72`).** IF a rebuild is called for, on resume or by AC-AS4.2, and a step's act typed literal text that no plan step holds, or a step's act or a setup row has a selector of a kind other than `id`, `text` or `offset+under-tap`, such as `structural` or `vision_crop` (`rebuild_unsupported: <kind>`), THEN code decides this before any reset, relaunch or gesture, and:
  - (a) the helper MUST NOT run the reset script, relaunch the app or perform a gesture;
  - (b) on resume it MUST append `resume` with `result: blocked` and `detail: rebuild_text_unknown` or `rebuild_unsupported: <kind>`, stay paused with `resume_blocked: screen_mismatch`, and tell the person to bring the app back to the screen in the form's picture and resume again;
  - (c) by AC-AS4.2, it records `rebuild: not_started` with that detail and sets the device's `ask_due`.
- **AC-AS6.13 (IF-THEN, a device ask; `CQ-AS100`).** IF the device's `ask_due` is set (AC-AS4.2(b)), THEN the agent MUST ask at once, on the decision form:
  - (a) the device's decision is shaped as AC-AS6.2(d) says; AC-AS6.4 does not apply to it;
  - (b) the form shows the screenshot of the observe the detour started from and the steps to reproduce (AC-AS7.4), and says the device is not on that screen and must be put back on it;
  - (c) it offers `back` and `stop` only (Table R4). `back` binds nothing and changes no lock;
  - (d) on resume after `back`, the helper MUST observe and run the return check against the detour's start observe. IF it passes, THEN the device's `ask_due` and `off_path` clear (Table R5). IF it fails, THEN AC-AS6.11(e) applies;
  - (e) the answered ask raises one R3 (AC-AS8.3).
- **AC-AS6.14 (IF-THEN, an ask before a fresh observe, a judgment or a return; `CQ-AS113`).** IF an ask on the decision form is opened while a cause of Table R2 holds, THEN `ask-status --input -` and `ask-open` MUST refuse it with that cause (exit 2, as for `ask_shape`), `ask-status` before it reports `unasked`, and the arm C gate MUST deny it as it denies `ask_shape`. No form is served, the run does not pause, and the model gets the reason and the next move (AC-AS10.6). An ask on the signed form is refused only `stale_observe` (Table R1 row 1). This refusal is about timing only; it judges nothing about the ask's words. One selftest per row of Table R2.

### AC-AS7 — The question form

- **AC-AS7.1 (IF-THEN, an item with no screen text).** IF a candidate has no screen text, THEN the form MUST describe it by its kind and the first texts it holds ("list holding Inbox, Sent, Drafts, …"), else by its kind and position ("unlabelled button, top left"). It MUST NOT show an accessibility name or an internal id.
- **AC-AS7.2 (IF-THEN, no picture or no marker; G15).** The form MUST NOT draw a stand-in screen, by model or by code.
  - (a) IF the cited observe has `screenshot: null`, or drawing fails, THEN the form MUST show the choices without a picture and say why.
  - (b) IF a candidate has no bounds, or bounds outside the image, THEN the form MUST list it without a marker and say so.
- **AC-AS7.3 (Ubiquitous, the test step).** The form:
  - (a) MUST quote the step's text exactly as the test file has it, read by code;
  - (b) MUST name the test file;
  - (c) MUST give the step's number of the total ("step 3 of 7").
- **AC-AS7.4 (Ubiquitous, steps to reproduce; `CQ-AS16`).** The form MUST list numbered steps to reproduce on the device, written by code from the run's records with no model text:
  - each prose step done so far, with the item it locked (screen text and kind) and how;
  - then this step's trials and probes, with their outcomes, such as "tapped the button "Next": stayed on this screen".

  The form also says:
  - (a) that the person may try them on the device;
  - (b) WHERE a rebuild can run (AC-AS6.12), that the run rebuilds this screen on resume if it moved;
  - (c) otherwise, that the run cannot rebuild this screen, and that the app must be back on this screen before the run resumes;
  - (d) what happens after the answer. That line follows the choices as the person changes them, and says the run stops while any decision is set to stop.

  A line written by code from the run's records says one of the two things, (b) or (c); it comes after (a).
- **AC-AS7.5 (Ubiquitous, the screen; G14, `CQ-AS9`).** The form:
  - (a) MUST show the cited observe's real screenshot and, for a decision that AC-AS6.2(f) reads on a probe's judging observe, that observe's screenshot and rows;
  - (b) MUST show code-drawn markers on each candidate and probed row, kept inside the picture;
  - (c) MUST highlight a choice's item when the person points at the choice.

  A page opens only to ask; none shows progress between asks.
- **AC-AS7.6 (Ubiquitous, one line per candidate row; G23, G24).** Each decision MUST show:
  - (a) the word as the test writes it, and whether the step taps it or expects it;
  - (b) one line per candidate row, even when texts are equal, with its screen text, kind, marker number and trial result (failed, untried or cannot be tapped);
  - (c) when texts repeat, a position hint on the line ("2nd of 3", or its container's text);
  - (d) the agent's pick, marked, and its confidence, when the decision has a pick;
  - (e) its reasoning, verbatim.

  Also:
  - (f) For a word with no candidate on the cited observe, the decision MUST show no row line, no pick and no confidence, and MUST say, in code-written words, that no item on this screen shows the word.
  - (g) For a decision that has rows and no pick, the decision says that the agent picked none.
  - (h) The form MUST NOT show a type column, accessibility names, internal ids, or rows that are not candidates.
  - (i) The device's decision shows no candidate line (AC-AS6.13).
- **AC-AS7.7 (Ubiquitous, answers and token).** Each decision other than the device's MUST offer:
  - (a) one choice per candidate row, and none when the word has no candidate. For an own word, a candidate that is not tappable, or one that already failed a trial, is listed with no choice (AC-AS6.6);
  - (b) "The item isn't listed: type its exact screen text", where Table R4 lists `typed`. The model does not emit `typed` as an answer of its own: it folds it into `pick` (Table R5). The helper still offers it;
  - (c) "Try again with my note", once per word, and only where Table R5 offers it;
  - (d) "None of these: stop the run";
  - (e) the other answers Table R5 offers it, each with a code-written label: `go_on` and `wrong_tap`. The device's decision offers `back` and stop only, with code-written labels (AC-AS6.13).

  Also:
  - (f) The form MUST offer one optional note, recorded verbatim.
  - (g) AC-IB3.4's one-time token holds for the whole form, so one submit binds every decision, or none.

### AC-AS8 — Locks, bindings and the review

- **AC-AS8.1 (WHEN, stamping; G21, `CQ-AS3`).** WHEN `stamp` runs, it MUST rebuild the locks from `author-steps.jsonl` and the answered asks alone, and write one binding record per lock into a top-level `locks` list of `author-ir.json`, keyed by prose step and normalised word. A record holds:
  - the prose step, the word, the row identity and the source;
  - the evidence: the trial's act and judging observe, or the probe's rows, or the arrival observe for source `shown`, or the ask id, the token sha256 and, on the decision form, the decision position;
  - the confidence, the lock time and the build's `tree_sha256`.

  A record names an act and an observe by their lines in `author-steps.jsonl`. It holds no `reason` text and no `instruction` text: the review reads those from `author-steps.jsonl` (AC-AS8.3). `stamp` writes the list only when a lock exists, and its secret scan covers it. The agent's free text cannot trip `stamp`'s scans, because a secret-looking `reason` or `instruction` is recorded as `[withheld]` (AC-AS10.4). Any other lock string that looks secret, such as a row label, still refuses `secret`, as signed (AC-SA1.4). A second `stamp` over the same records MUST write a byte-identical list. As built, the replay script reads only `setup_steps` and `steps` (`render_script` in `author_stamp.py`), so replay does not read the list. As built, `stamp` also scans every string of each committed act row and refuses `secret`.

  `binding_ref` is optional. When present, it MUST name either an answered decision for that prose step whose answer is a row, or an answered ask on the signed form whose choice was A or B (AC-IB3.2). Otherwise `stamp` refuses `binding_unconfirmed`.
- **AC-AS8.2 (WHEN, C2 coverage).** WHEN `route` or `finalize` checks C2 for a plan step that names prose step N and word W, the target MUST count as covered when any of the following holds:
  - exactly one visible row matches W, as signed;
  - a lock for N and W exists;
  - W is a don't-tap word of N;
  - W is a typed word of N: the literal text that an act of prose step N typed (AC-AS2.11).

  C2 is checked once for each entry N of the plan step's `prose_ref` list whose text holds W, on the observe that §3.1's C2 row names for N and W. Each N needs its own cover: a lock under one prose step never covers the same word under another. When several plan steps name prose step N, a named target W of N that exactly one visible row meets on that observe for one of them is covered under N for all of them, unless W is a conflicting word (`CQ-AS96`). For a word of the Expected block, N is `E`. W is any `prose_targets` phrase of the plan step, a listed phrase included. A listed phrase is covered only by the first two bullets, and its lock always has source `person`. A conflicting word counts as covered only by a lock with source `person`. A prose step split over several plan steps is covered by the same lock, and a typed word is covered for every plan step that names its prose step. A person's answer is a lock for its prose step and phrase, with or without `binding_ref`. An answered ask on the signed form whose choice was A or B, and that names a phrase, counts the same way.
- **AC-AS8.3 (Ubiquitous, the review; G26, `CQ-AS17`, `CQ-AS23`).** Every lock is a binding, so AC-IB6.1's R3 holds unchanged: every run with a lock, and every run with an answered ask, ends in the review. A run with no review trigger is sealed with no review, as signed (AC-IB6.5); the R2 for a word that ends with no lock (below) is such a trigger (§3.1). The review's items are counted as follows:
  - one R3 per lock, whatever its source. A person's answer that locks raises one R3, not one for the ask and one for the lock;
  - one R3 per answered ask that made no lock that still stands: an ask on the signed form that names no phrase (AC-AS6.9), an ask whose every decision was answered with the note or `go_on`, an ask answered `wrong_tap`, an ask whose person lock was withdrawn (AC-AS2.6(f)), or an answered device ask (AC-AS6.13). The item shows the ask and its answer, as signed (AC-IB6.6). An ask that ends the run with a stop raises none, because no review runs;
  - one R2 per helper step, and one R2 per probe with its return taps and the helper acts inside it (§2);
  - R1, R4 and R5 as signed, with AC-AS8.7's reason;
  - one R2 per deviation (AC-AS8.12).

  A failed trial, with its return taps and the helper acts inside it (§2), raises no item of its own: the review shows them under its word's lock. IF a prose step and word end the run with no lock, THEN their failed trials, with their return taps and the helper acts inside them, raise one R2 for that prose step and word, which shows, for each failed trial, its row, reason, confidence, `trial_outcome` and the marked screenshot when a capture exists (`CQ-AS93`). For each lock, the review MUST show:
  - its source, rank, reason and confidence. A reason that was withheld is shown as withheld (AC-AS10.4);
  - its candidate rows, the row chosen and the rows not tried;
  - its trials with outcomes;
  - for a lock on an own word, whether a step's act of its prose step tapped the locked row. A lock whose row no step's act tapped is shown as "not acted on: replay does not tap this row" (AC-AS6.5(e));
  - the memory record that ranked it, if any, and any rejected memory record for the row chosen;
  - the screenshot with code-drawn markers, when the lock's observe has a capture.

  For a lock with source `shown`, the review shows every row that shows the word, with markers, and no chosen row.

  The review shows a failed step act (§2) with its prose step, as a failed act that was taken back. It raises no item of its own.
- **AC-AS8.4 (IF-THEN, a plan step under another prose step).** IF the `prose_ref` of a plan step's act (the step's act, §2) is not a member of that plan step's `prose_ref` list, or a plan step with a non-empty `prose_ref` has an act that carries none, THEN `stamp` MUST refuse with `prose_ref_mismatch`, naming the step. A plan step may list more prose steps than its act names, such as `[6, "E"]` for an act that names 6. A lock made under one prose step therefore never covers a plan step that does not name it. As built, a plan step's `prose_ref` is a list of prose step numbers or `E` (`routeReason` in `plan-schema.ts`).
- **AC-AS8.5 (IF-THEN, a step that tapped an avoided row).** IF the row a step's act tapped is an avoided row of any prose step the plan step's `prose_ref` names, THEN `route` MUST report the step as not certain with condition `dont_tap`, naming the word and the row, and `finalize` MUST refuse with `uncertain_step` (AC-IB2.1, as §3.1 amends its lead). `dont_tap` is a condition of its own, beside C1 to C3. No plan field, no lock and no answered ask clears it. Naming another prose step on the act therefore does not get past a warning.
- **AC-AS8.6 (IF-THEN, the reviewer rejects a lock; `CQ-AS30`).** The review form MUST offer keep or reject on each lock.
  - (a) IF an answer with `decision` `approve` sets any lock to `reject`, THEN the helper MUST refuse it with `decisions`, and the run stays `awaiting_review` (AC-IB6.3).
  - (b) IF an answer with `decision` `reject` and a non-empty reason sets one or more locks to `reject`, THEN the run MUST end `attempted_and_failed` with `review_rejected: <reason>` (AC-IB6.2), and nothing is sealed.
  - (c) The `review_decision` record in `author-steps.jsonl` MUST carry `rejected_locks`, a list naming each lock set to `reject`. The list is empty when none is set.
- **AC-AS8.7 (WHERE, a fragile rung; `CQ-AS26`).** WHERE a step is authored on a fragile rung, the step is used, the review MUST raise R4 with reason `fragile_rung`, and the locator map marks it fragile (AC-AS13.8). This covers a tap. A scroll step is not covered: it names a whole list, not one item. A `vision_crop` selector is not covered: as built, replay reports a miss for it (`perform_step` in the script template of `author_stamp.py`).
- **AC-AS8.8 (Ubiquitous, a detour is never a step; `CQ-AS59`).** A detour is never a step:
  - `stamp` MUST drop every detour (§2) before it compares act indexes with plan indexes. It MUST write no detour into the IR or the replay script, and MUST NOT refuse `step_index`, `plan_without_act` or `act_without_plan` because of one. IF two committed acts that are not detours share a `step_index`, THEN `stamp` MUST refuse `step_index`, as built;
  - a rebuild MUST NOT replay one;
  - `route` MUST NOT fail C3 for a step because a detour sits in its span;
  - a detour before the first step's act is allowed.

  One function decides which act rows are detours, as §2 defines them. It takes the whole row list, and `stamp` and the helper both call it. Each of these MUST read steps' acts only:
  - in `author_stamp.py`, `stamp`: its `step_index` conflict check, `plan_without_act`, `act_without_plan`, the pairing of a plan step with its act, and `_merge_steps`;
  - in `author_observe_act.py`: `_accepted_ir` (the count it compares with the IR's steps), `_arrival_reasons`, `_step_spans`, `_terminal_anchor_rows`, `finalize` (rung counts and completion checks), `pause` (`committed_steps`), `_resume_anchor` and `_rebuild_items`;
  - in the app, `arrivalReason` in `plan-schema.ts`, a copy kept by hand. A no-key app test MUST show that it and the helper's function pick the same steps' acts from one recorded log.

  `_step_spans` MUST keep a probe apart from a failed trial and a return tap, so the review counts items as AC-AS8.3 says. Three places stay as built on purpose: `enforce_breaker` (AC-AS11.3), `measure_authoring`, and both copies of `_observes_after_act`, which end a step's after-tap observes at any committed act, a detour included.

  The `step_index` each row carries: a retry carries the `step_index` of its step, the same as the failed trial it follows. A probe tap and a return tap carry the `step_index` of the observe that lists their row. The act's row is read from the act's observe (§2), the last observe line before the act's line, whatever its `step_index` (`CQ-AS102`). As built, `run_act` in `author_observe_act.py` reads the latest observe at the act's own index, and MUST read the act's observe instead. The act that carries out a person's answer to an alert or sheet ask, the ask and the observe it cites carry one `step_index`, which no earlier act row carries (AC-AS1.1(c)). A step's pre-tap observe (signed AC-NS2.1's words) is its act's observe. `_merge_steps` and the assist-trigger check (`_assist_limits`) in `author_stamp.py` MUST read that observe. As built, both read the latest observe at that index anywhere in the log (`_latest_observe` in `author_stamp.py`), so an observe taken after the step's act can give the selector of another row. As built, `_resume_anchor` and `_rebuild_items` in `author_observe_act.py` read the latest one before the act.

  C3's alert and sheet clause still reads every observe of the span. It MUST count an alert or sheet as named when a helper act inside a detour (§2) acted inside it, and reads an observe inside a detour for the step whose `step_index` the detour's first act carries. IF that alert or sheet holds more than one action, THEN the step stays uncertain under C3 until an ask on the signed form for that step, or for the helper act that acted inside it, is answered A or B (AC-AS8.11), as for a helper step. As built, a step is any committed act that is not marked `probe` (`_step_act` in `author_observe_act.py`; `stamp` in `author_stamp.py` applies the same test inline). That is a one-row test, so it cannot see a failed trial. Four places follow from it: `route_steps` fails C3 with "a probe act in the step's span"; `_step_spans` files every committed act that is not a step under the span's probes; `_rebuild_items` would replay a failed trial's gesture and a return tap; and `stamp` would refuse `step_index` for a failed trial that shares its step's index (`_index_conflict`), or `act_without_plan` for a detour that no plan step names.
- **AC-AS8.9 (Ubiquitous, the terminal anchor).** A lock with source `trial`, `probe` or `shown` MUST NOT clear `terminal_anchor_unproven`. Only a lock with source `person` does, as AC-IB1.7 says. A test whose last expected word a probe found therefore still raises R4.
- **AC-AS8.10 (Ubiquitous, no pass without a try; `CQ-AS24`).** `route` MUST NOT count a named target as covered because another run confirmed it, and the helper MUST NOT read another run's `author-ir.json` to cover one. As built, `route_steps` calls `_reusable_bindings` on every route, and it returns nothing only while no sibling run on the build is sealed.
- **AC-AS8.11 (Ubiquitous, what an answered ask resolves; `CQ-AS61`).** A decision's answer MUST NOT resolve C1, C3 or `dont_tap` for any step: `route` counts it only as a lock under C2, for its own prose step and word (AC-AS8.2). An ask on the signed form, answered A or B, with the step's `step_index`, resolves C3 for that step, as signed. Nothing resolves C1. A step whose span shows an alert or sheet the plan does not name therefore stays uncertain under C3 until an ask on the signed form for that step is answered (AC-IB5.1, AC-AS14.3), whatever decisions were answered at that index. As built, `route_steps` in `author_observe_act.py` resolves C3 from every answered ask whose choice is A or B, by the ask's `step_index`.
- **AC-AS8.12 (IF-THEN, a deviation; ADR 0025, amended 2026-12-14).** IF `finalize` passes Table R1 and a named target W of prose step N is not covered (AC-AS8.2), THEN `finalize` MUST NOT refuse `uncertain_step` for W, and MUST record one deviation for N and W:
  - (a) kind `element` when a step's act names N and is not a detour (§2): the deviation names the last such act's line, its row's screen text, its id and its rung. That act's row is the element the script taps for the step;
  - (b) kind `missing` when no such act names N: the step was skipped, or only a helper act did it;
  - (c) each deviation raises one R2 item of the review (AC-AS8.3), which shows N, W, the kind and, for `element`, the row's screen text and id. The run goes to the review, as for any R2;
  - (d) an approval of the review accepts every deviation: the run is `authored`, and `author-meta.json` records `deviations` and `passed_with_deviations: true`. A rejection of a deviation item leaves the run unauthored, as signed (AC-AS8.6), and the person reruns or fails it;
  - (e) a deviation is not a lock, not an answered ask and not a trial. It is never offered to a later run as a memory record.

### AC-AS9 — The locator memory (G25, G26)

- **AC-AS9.1 (IF-THEN, memory unavailable).** Two failures of `<subjects_root>/locator-memory/`:
  - (a) IF it is missing or unreadable, THEN the observe result MUST report `memory: unavailable` and name no hit.
  - (b) IF it is unwritable when a run is sealed or rejected, THEN the helper MUST record `memory_write_failed` in `author-meta.json`. The run's outcome stands.
- **AC-AS9.2 (WHEN, reading).** WHEN an observe lists an unsettled own word, the helper MUST read `<subjects_root>/locator-memory/<app id>.jsonl`. The app id is the iOS bundle id, or the Android package name. The lookup:
  - (a) **Matching.** A record hits a tappable candidate whose `strongest_unique` is not the fragile rung when it has the same platform, the same normalised word and the same row identity, and the newest record for that word and row has `status` `kept`.
  - (b) **Ignored.** A record with no identity is ignored. A line that doesn't parse is skipped.
  - (c) **Ambiguous.** IF two candidates share a row identity, THEN no hit is named.
  - (d) **Several hits.** IF several records hit different candidates, THEN the newest by `locked_at` is named.
  - (e) **What is named.** The named hit gives its source run and build, flagged when the build differs. A hit is the first guess on any build of the app.
  - (f) **Fragile rows.** A candidate that is unique only on the fragile rung is never named as a hit, even when an older `kept` record names its row: a lock on it can be neither kept nor rejected in the memory (AC-AS9.5(b), AC-AS9.6). It stays a tappable candidate the agent may try.
- **AC-AS9.3 (WHEN, writing; `CQ-AS24`).** WHEN a run is sealed, the helper MUST append one line per lock the review kept, other than those AC-AS9.5 bars.
  - (a) Each line holds the app id, the platform, the build, the normalised word, the row identity, the source, the confidence, `from_memory` when a hit ranked it, the run id, the seal manifest's sha256, `status` `kept` and `locked_at`.
  - (b) Each line is written whole under an exclusive file lock and flushed.
  - (c) A run that is neither sealed nor rejected writes nothing.
  - (d) The memory is append-only.
- **AC-AS9.4 (IF-THEN, a secret in a record).** IF any field of a record equals or contains a credential value from the intake's env file, or looks secret by `schema_check`'s rule, THEN:
  - (a) The helper MUST NOT write that record.
  - (b) The helper records `memory_skipped: secret` in `author-meta.json`.
  - (c) In every case, records never hold a field's value or typed text.
- **AC-AS9.5 (Ubiquitous, what the memory is, and is not; `CQ-AS24`, `CQ-AS26`).** The memory:
  - (a) Its key is the app id and the platform. Device class is not a key.
  - (b) The helper MUST NOT write a lock with source `probe` or `shown`, or a lock whose step is on a fragile rung.
  - (c) A lock with source `shown` names no single row to try first.
  - (d) A hit only ranks a candidate (AC-AS2.3). It never covers a word.
  - (e) A hit locks only when its trial works in this run (AC-AS2.6).
  - (f) That lock raises R3 in this run.
  - (g) No question about the memory is put to a person before or during a run.
- **AC-AS9.6 (WHEN, a lock is rejected; `CQ-AS30`).** WHEN a review's `rejected_locks` names a lock (AC-AS8.6), the helper MUST append one line for it with `status` `rejected`, in AC-AS9.3's shape and under AC-AS9.4 and AC-AS9.5. So a rejected lock with source `probe` or `shown`, or on a fragile rung, writes no line (`CQ-AS26`, `CQ-AS91`), and a later run does not rank its row last.
  - (a) A rejected run has no seal, so the line's seal field is null.
  - (b) For one word and row, the newest record by `locked_at` decides the status.
  - (c) IF a trial's row is rejected in the memory, and the word has an untried tappable candidate that is not, THEN the helper MUST refuse the trial with `memory_rejected`.
  - (d) The exceptions to the `memory_rejected` refusal are the ones AC-AS2.3 has: an act whose `instruction` is a verbatim substring of its prose step, checked by code, and the act on a row a person's answer locked (AC-AS6.6).
  - (e) An explicit instruction in the test wins over a rejection too (`CQ-AS7`).
  - (f) A lock made on a rejected row under either exception records the rejected memory record.
  - (g) The review shows that record (AC-AS8.3).
  - (h) That lock still raises R3.

### AC-AS10 — Tool schemas, prompt, skill and screenshots

- **AC-AS10.1 (Ubiquitous, tool schemas).** The tool schemas MUST change as follows:
  - **`act`:**
    - (a) It takes exactly one of `prose_ref` and `helper` (`dismiss`, `unplanned_screen`, `wait`, `probe` or `return`).
    - (b) `prose_ref` is one prose step number from 1: never a list and never `E`, which has no act.
    - (c) An act names the prose step it carries out. A row that also matches a word of another prose step does not change that: the act is a trial only for an own word of the step it names (§2). A step whose own words are all covered cannot name an act on a later step's uncovered word (`step_done`, AC-AS1.3(b)).
    - (d) With `prose_ref` it requires `expect` (`leave` or `stay`), `confidence` and a one-line `reason`, and takes an optional `instruction`.
    - (e) On an act that carries `prose_ref` and is not a trial, `confidence` is recorded for the review and refuses nothing (AC-AS2.4).
    - (f) With `helper: probe` it requires `probe_for`, the arrival word, and `confidence`.
  - **`ask`:**
    - (g) It takes `observe_path`, `step_index` and `decisions`.
    - (h) `observe_path` names the one observe the ask cites.
    - (i) `step_index` is the lowest `step_index` among the decisions, an integer from 0, as for `observe` and `act`. The ask checks of `ask-status --input -` and `ask-open` also accept 0.
    - (j) `decisions` is a list of `{phrase, prose_ref, step_index, rows, pick, reasoning, confidence}`.
    - (k) A decision's `prose_ref` is one prose step number or `E`.
    - (l) `rows` names candidates of the word on the cited observe, and `pick` is one of them.
    - (m) `rows` is empty, and `pick` and `confidence` are null, when the word has no candidate (AC-AS6.2).
    - (n) Code adds each decision's cause and trigger (AC-AS6.9), and the record's `late` (AC-AS6.5(c)). The input has no `late` field.
    - (o) The `ask` record keeps `observe_path` and `step_index` at its top level, beside the decisions.
    - (p) The signed shape stays accepted as signed (AC-IB3.1). It is the form for an ask that is not about a named target (AC-AS6.9).
    - (q) With the top-level `step_index` kept, two checks stay as they are: `openAsk` in `runner.ts` ends the run as a runner error (`tool_deferred step_index`) when the deferred input has no integer `step_index`, and `ask-open` requires `--step-index`.
    - (r) `_review_request` and `_resume_anchor` in `author_observe_act.py` read the record's top-level `rows`, `proposal` and `reason` today. For an ask on the decision form they MUST read the decisions.
  - **`observe`:**
    - (s) It takes no new input.
    - (t) Its result lists what AC-AS1.3 names, each candidate's kind and `tappable` (false when its `strongest_unique` is null), memory hits, and the latches of Table R3 that are set (AC-AS1.3).
- **AC-AS10.2 (Ubiquitous, prompt and skill).** The system prompt and the `ldatm-author` skill prose (through `skill_sync`) MUST say:
  - (a) name the step on every act: the prose step the act carries out, even when its row also matches a word of another prose step (AC-AS10.1);
  - (b) try candidates in AC-AS2.8's order, each at most once, and lock and move on when one works;
  - (c) quote the test's words in `instruction` when they single out an item;
  - (d) never tap an avoided row, and never act on a row listed with `tappable` false;
  - (e) probe once for an expected word that no item shows, through a row that opens a further screen, and return;
  - (f) never withdraw a lock: when a step's arrival screen shows none of the step's expected words, probe, or ask; the person may answer that the tap was wrong (`wrong_tap`, Table R5);
  - (g) an expected word that several rows show on its arrival observe is locked by code: do not probe or ask for it (AC-AS1.7). Where the last step leaves no arrival observe (§2), such a word is asked after `finalize` refuses (AC-AS6.5);
  - (h) ask on its own screen for a step's own word that no item shows where the step would act on it, unless it is the text the step types. Never ask about a word that holds a lock (except in the device's decision) or about an own word of a step the walk has not reached (AC-AS6.2);
  - (i) a quoted value that the step types is not an item: type it, and never try, probe or ask for it (AC-AS2.11);
  - (j) list in `prose_targets` every named target the observe result lists for the step's prose steps. Add a phrase beyond them only when it reads on a visible row exactly as the prose writes it, and never the text a step types;
  - (k) give an honest confidence;
  - (l) follow a refusal record's next move (Tables R1 and R2, and the rule under Table R1); after `uncertain_step`, ask about the words it names, citing the observe the record names (AC-AS6.5); after `ask_shape`, fix the decision and field it names, and ask again; after a failed rebuild, ask at once with the device's decision (AC-AS6.13);
  - (m) name items by screen text;
  - (n) write no plan step for a detour: a probe, a return tap, a failed trial's tap, a failed step act's tap, or a helper act taken inside one (§2);
  - (o) carry out a person's answer to an alert or sheet ask with `helper: unplanned_screen` at a fresh `step_index`, and give that act's step no `assist_trigger` (AC-AS1.1(c), AC-AS14.1);
  - (p) on a trial with `expect: stay`, declare the check its effect needs: `text` or `text_env` for typed text, and `finished_query` for a tap whose effect is not a change of the tapped item's own value, such as a field that takes focus or a row that expands in place. A `stay` tap that declares no check is judged by the tapped item's value alone (AC-AS2.5, AC-AS2.6), which fits a switch, a checkbox or a stepper.

  A sentence of the prompt, the skill or the tool descriptions (`TOOL_DESCRIPTIONS` in `tools.ts`) that tells the model to ask where this spec says try or probe MUST change with it.
- **AC-AS10.3 (Ubiquitous, screenshots; G14, `CQ-AS4`).** Every observe MUST save the device's screenshot beside its page source (`sources/observe-NNNN.png`).
  - (a) It reads the page source, captures the screenshot, then reads the page source again.
  - (b) IF the two reads differ, THEN it retries once.
  - (c) IF they still differ, or the capture fails, THEN the observe succeeds with `screenshot: null` and a reason, such as `screen_moving`.
- **AC-AS10.4 (Ubiquitous, new fields reach the record; `CQ-AS57`).** Each new `act` field (`prose_ref`, `helper`, `probe_for`, `expect`, `confidence`, `reason` and `instruction`) MUST reach the helper's record.
  - (a) A test with no device MUST show each one in the line the helper appends.
  - (b) `reason` and `instruction` are free text. The app MUST send both to the helper on stdin, as one JSON object, and never on argv.
  - (c) So the signed argument check stands unchanged (AC-OA3.5): the helper refuses a whole call when any argument looks secret.
  - (d) The helper checks each of the two fields before the gesture.
  - (e) IF the text equals or contains a credential value from the intake's env file, THEN the helper MUST refuse the call with `free_text_credential`, perform no gesture, append no line, and write the text to no file.
  - (f) IF the text looks secret by `schema_check`'s rule and holds no credential value, THEN the helper MUST NOT refuse the act. It MUST record the field as the fixed string `[withheld]`, add `reason_withheld: secret_like` (or `instruction_withheld: secret_like`), and write the text to no file.
  - (g) The verbatim check of `instruction` (AC-AS2.3) is made on the text as sent, before it is withheld.
  - (h) The same no-device test MUST show four things: the `[withheld]` line; that `stamp` over a run holding that act row does not refuse `secret`; that the same text sent as an argv item is refused; and that a `reason` holding an env-file credential value is refused, with no file in the run folder holding it.
  - (i) `stamp`'s scans are not changed (AC-SA1.4): `stamp` refuses `secret` when any string of a plan step, a committed act row or the IR document looks secret.
- **AC-AS10.5 (Ubiquitous, the app's advice after a refusal).** The text the app returns after a refused `act`:
  - (a) MUST carry the refusal record's next move;
  - (b) MUST NOT add advice that contradicts it.

  A `free_text_credential` refusal writes no record (AC-AS10.4(e)); its move is to repeat the call with the field put right.
- **AC-AS10.6 (IF-THEN, a refused ask).** IF the helper refuses an `ask` with `ask_shape` or a cause of Table R2, THEN the app:
  - (a) MUST return the reason, and the field when one is named, to the model as the tool's result;
  - (b) MUST serve no form and MUST NOT pause;
  - (c) MUST NOT end the run as a runner error;
  - (d) for a cause of Table R2, the returned text MUST carry that row's next move (AC-AS6.14, AC-AS10.2(l)).
- **AC-AS10.7 (IF-THEN, an ask on a lost device in arm C; G16).** IF `ask-open` exits 3 having written `failure_reason` `no_progress: device_lost` (AC-AS5.2), THEN the app:
  - (a) MUST NOT rewrite `failure_reason` in `author-meta.json`;
  - (b) MUST exit 3;
  - (c) MUST NOT end the run as a runner error.

### AC-AS11 — Scope and no regression

- **AC-AS11.1 (Ubiquitous, platforms).** The definitions and criteria are platform-neutral. Phase 1 builds them on iOS (XCUITest), where the helper runs today. Android follows when its helper exists.
- **AC-AS11.2 (Ubiquitous, no regression).**
  - (a) Every existing selftest and no-key app test MUST still pass, or be changed in the same task with the criterion it now follows.
  - (b) A run whose unsettled words all work on their first trial MUST pause zero times before `finalize`.
- **AC-AS11.3 (Ubiquitous, breakers, seal and replay unchanged; `CQ-AS28`).** The work for this spec:
  - (a) MUST NOT change the counting in `enforce_breaker`;
  - (b) MUST NOT change the seal manifest's file list;
  - (c) MUST NOT change the replay script's template;
  - (d) MUST NOT change the replay functions of `replay_runtime.py`.

  For a run that holds no lock and no detour, `stamp`:
  - (e) MUST write the same `author-ir.json` bytes as before;
  - (f) MUST write the same script bytes as before.

### AC-AS12 — The start record and the evidence (`CQ-AS25`)

- **AC-AS12.1 (IF-THEN, the prose changed during the run).** IF, at `finalize`, the prose file's sha256 differs from the start record's, THEN:
  - (a) `finalize` MUST refuse with `prose_changed`, naming the file;
  - (b) the run MUST end `attempted_and_failed` with `failure_reason` `prose_changed`. No later `finalize` can pass, so nothing else would end the run.

  It is checked before every other `finalize` reason (AC-AS1.6(e)).
- **AC-AS12.2 (IF-THEN, no start record).** IF the start record cannot be written, THEN the run MUST end `attempted_and_failed` with `failure_reason` `start_record_unavailable`, before any `observe` and, in the app, before any model call.
- **AC-AS12.3 (WHEN, a run stops).** WHEN a run stops in any state other than `authored`:
  - (a) `author-meta.json` MUST name the reason;
  - (b) the run folder MUST hold every trial record written so far and the last observe's page source.

  IF a record or a view is missing or could not be written, THEN `author-meta.json`:
  - (c) MUST list it as `unavailable` with a reason;
  - (d) MUST NOT name it as written.
- **AC-AS12.4 (WHEN, a run starts).** WHEN an Author run starts, before its first `observe` and, in the app, before the first model call, code MUST write the start record.
  - (a) One file is `author-start-prose.txt`, a byte copy of the prose file.
  - (b) The other is `author-start.json`, which holds the prose file's path and sha256, and the word table.
  - (c) Code derives the word table from the prose with the signed floor.
  - (d) The word table has one row per prose step and one for the Expected block.
  - (e) Each row holds the text, the named targets, which are own words and which are arrival words, the don't-tap words and the conflicting words.
  - (f) No tool lets the model or a person change the start record.
- **AC-AS12.5 (Ubiquitous, prose is the only input).** The prose file is the only test input of a run. The helper MUST NOT read a table, a view or any other structured file as the test.
- **AC-AS12.6 (Ubiquitous, the word table is shown; `CQ-AS25`, `CQ-AS58`).** The ask form and the review form MUST show the word table as the start record holds it.
  - (a) Each form MUST show one line per prose step and one for the Expected block, each with its named targets.
  - (b) Each form MUST mark each target as an own word or an arrival word, and as a don't-tap word or a conflicting word when it is one.
  - (c) Code writes these lines with no model text.
  - (d) Neither form offers a control that changes them.
  - (e) On a run that opens no form, `author-start.json` in the run folder is where a person reads the table.
  - (f) No page opens only to show the table (AC-AS7.5).

### AC-AS13 — The derived views and the main-flow fingerprint (`CQ-AS27`, `CQ-AS28`)

- **AC-AS13.1 (IF-THEN, a view that cannot be written).** IF a view cannot be written, or fails its shape check, THEN:
  - (a) the helper MUST leave no partial file;
  - (b) it MUST list the view as `unavailable` with a reason in `author-meta.json`;
  - (c) the run's status MUST stand.

  The shape check: each row holds every key of its view's field list (AC-AS13.5, AC-AS13.6, AC-AS13.8), in that order, and no other key. A value is null only where that criterion says it may be.
- **AC-AS13.2 (IF-THEN, no fingerprint).** IF any of the following holds, THEN `main_flow_sha256` MUST be null, with `main_flow_reason` naming the cause:
  - `candidate_id_query`: a main step's query is a bare candidate id;
  - `vision_crop_selector`: a main step's selector is a `vision_crop`;
  - `positional_selector`: a main step's selector is on the fragile rung;
  - `legacy_ir`: no step of the IR carries `prose_ref`: it was written before `prose_ref` existed.

  Also:
  - (a) `lint` MAY recompute the fingerprint and report a difference;
  - (b) no command exits non-zero, and no run is refused, for a null, legacy or differing fingerprint.
- **AC-AS13.3 (WHEN, the views are written).** WHEN `stamp` succeeds, and again WHEN a review decision is applied, code MUST write the three views and the fingerprint from the run's records alone, with no model text.
- **AC-AS13.4 (Ubiquitous, a view is never input).** For the views and the fingerprint:
  - (a) no result depends on one: not that of `stamp`, `lint`, `finalize`, the seal, replay, or a later run. `lint` may read the stored fingerprint only to report a difference (AC-AS13.2);
  - (b) they are outside the seal;
  - (c) deleting them MUST change no later result.
- **AC-AS13.5 (Ubiquitous, the main-flow view).** `author-main-flow.json`:
  - (a) lists the main steps in order;
  - (b) holds in each row, in this order: `prose_ref` and `prose`, as the IR step carries them; then every field AC-AS13.7 marks as in, in the table's order: `gesture`, `selector`, `text`, `text_env`, `precondition_query`, `arrival_query`, `completion_claim`, `finished_query`, `in_progress_query`, `expected_count`, `end_state_block_query`, `write_claim`, `server_check`;
  - (c) writes as null a field the IR step does not carry. That null means "not carried", and is not a shape failure. `prose_ref`, `prose` and `gesture` are never null;
  - (d) also names the platform and `main_flow_sha256`.
- **AC-AS13.6 (Ubiquitous, the setup-and-arrival view).** `author-setup-arrival.json` is derived from `intake.json`, `author-ir.json`, `author-meta.json`, the review decisions and the observe of the first main step's act (§2). Its rows, in order:
  - **the launch**, always first;
  - **setup rows**, from the pinned login profile when one is set: each is `required`;
  - **helper rows**, one per helper step: `pending` (not yet reviewed), `may appear` (kept as an approved assist) or `required` (kept as an ordinary step);
  - **the arrival**: the screen the first main step acts on, as that act's observe shows it.

  Each row holds, in this order:
  - `row`: `launch`, `setup`, `helper` or `arrival`;
  - `state`: `required`, `pending` or `may appear`. The launch row is `required`. It is null on the arrival row;
  - `walked`: false on a setup row (not walked in this run), true on the others;
  - `gesture` and `selector`: null on the launch row and the arrival row;
  - `detail`: for the launch row, the app id, build and device; for a setup or helper row, its `prose`; for the arrival row, that observe's file name.

  Also:
  - (a) a `pending` row always has an R2 item in the review;
  - (b) a person sees the setup rows in this view, and in the review only when a setup replaced test steps (`setup_covers` is not empty, R5 as signed). They are not approved at the Glance.
- **AC-AS13.7 (Ubiquitous, the fingerprint; `CQ-AS27`).** `main_flow_sha256`, in `author-meta.json`, is the sha256 of the canonical JSON (sorted keys, UTF-8, no whitespace between tokens, the form `canonical_bytes` in `author_stamp.py` writes) of the platform and the ordered list of main steps, each cut down to the fields marked in.
  - (a) A field marked in that the step does not carry, or carries as null, is left out of that step's object before hashing, so the hash is the same whether the field is absent or null.
  - (b) A field is in when it changes what replay does or checks, and out when it is bookkeeping:

  | IR step field | In or out |
  |---|---|
  | `gesture`, `selector`, `text`, `text_env` (the key's name, never its value) | in: what replay does |
  | `precondition_query`, `arrival_query`, `completion_claim`, `finished_query`, `in_progress_query`, `expected_count`, `end_state_block_query`, `write_claim`, `server_check` | in: what replay checks |
  | `step_index`, `prose`, `prose_ref`, `prose_targets`, `candidate_id`, `authored_rung`, `match_count`, `min_polls`, `deadline_s`, `low_confidence` | out: bookkeeping |
  | `helper_kind`, `binding`, and the assist fields `kind`, `assist`, `trigger`, `max_firings`, `observed_on`, `before_step`, `assist_trigger` | out: a helper step and an assist are not main steps |

  - (c) The top-level `locks` list and `setup_steps` are out.
  - (d) Step numbers, pop-ups handled by a helper step and setup therefore do not change the fingerprint, and a renamed id in the app does.
- **AC-AS13.8 (Ubiquitous, the locator-map view).** `author-locator-map.json`:
  - (a) groups its rows by logical name, the normalised word. A name MAY hold more than one locator, when one word means different items on different screens;
  - (b) holds one row per lock, and one row per main step whose word exactly one row matched;
  - (c) holds no row for a don't-tap word or a typed word, because neither has a locator. The start record's word table lists them (AC-AS12.4).

  Each row holds:
  - `step`, `selector` and `rung`. `selector` and `rung` are null on a row whose lock no IR step acts on, such as a probe lock or a lock with source `shown`. No other field is null;
  - `source`: `match` (exactly one row matched), `trial`, `probe`, `person`, `memory` (a trial that a memory hit ranked) or `shown` (an arrival word that several rows show; the row lists them, AC-AS1.7);
  - `fragile`;
  - `asserted_by`: one of the strings `leave` or `stay` (the effect AC-AS2.6 confirmed, for source `trial` and `memory`), `probe` (AC-AS3.3), `shown` (AC-AS1.7), `answer` (source `person`), `arrival_query` (source `match`, when the step carries one) or `none` (source `match` with no arrival query);
  - `replayed`: whether the sealed script uses this locator. A probe's row and the rows of a lock with source `shown` are not replayed.

### AC-AS14 — Pop-ups, assists and setup rows (`CQ-AS22`)

- **AC-AS14.1 (IF-THEN, an assist that would answer a choice).** IF a step answers an alert or sheet that holds more than one action, THEN:
  - (a) it MUST NOT become an assist;
  - (b) `stamp` MUST refuse it as an assist with `assist_limits`;
  - (c) the review MUST NOT offer to keep it as one;
  - (d) outside a detour it stays an ordinary helper step, answered by a person's ask (AC-IB5.1, AC-AS1.1(c));
  - (e) the same holds for a helper step at whose `step_index` an ask with trigger T2 was answered.
- **AC-AS14.2 (IF-THEN, a setup row that is an assist).** IF a row of the login profile carries `kind`, THEN `stamp` MUST refuse with a reason beginning `login_profile_miss:`.
- **AC-AS14.3 (Ubiquitous, split by risk).** Signed AC-IB5.1, AC-IB9.1 and AC-IB9.3 to AC-IB9.5 stand, AC-IB5.2 stands outside a detour (§3.1), and AC-IB9.2 gains the limit of AC-AS14.1:
  - (a) an alert with a single dismiss action is handled at once as a helper step and raises R2;
  - (b) the reviewer MAY keep it as an approved assist, which replay performs only when its exact trigger is on the screen;
  - (c) an alert or sheet whose actions change app state asks a person at that moment, and its answered act is an ordinary helper step, or a detour inside one, and never an assist (AC-AS1.1(c));
  - (d) an alert or sheet that holds more than one action always counts as one whose actions change app state.

## 5. Decision rules

| Rule | Measurement | Decision |
|---|---|---|
| **DR-AS1** ask rate | Asks per unsettled word over the next live runs, each with its cause (AC-AS6.9). | Each ask's cause is recorded. A cause that recurs gets a fix proposed before more runs. |
| **DR-AS2** failed trials | Failed trials per locked word. | More than one on a word: record why, and whether AC-AS2.8's order would have chosen better. |
| **DR-AS3** review rejections | Locks a reviewer rejects, by source (`trial`, `probe`, `shown`, `person`) and by memory or not. | Any rejected memory lock is recorded, with the run that wrote it. |
| **DR-AS4** confidence | Each lock's confidence against its review outcome. | Indicative. `CONFIDENCE_MIN` changes only by the owner's decision. |
| **DR-AS5** memory hits | On later runs of an app, the share of unsettled words locked by a hit on the first trial. | Indicative. Recorded; no gate. |
| **DR-AS6** form size | Rows on a served form, against the candidate rows of its decisions. | Equal. Any extra row is a defect. |
| **DR-AS7** fingerprint stability | `main_flow_sha256` over two authored runs of one test on one build and platform. | Indicative. Equal is expected. A difference, or a null, is recorded with the field or the reason that caused it. No gate. |

## 6. Traceability

| Criterion | Evidence |
|---|---|
| Tables R1–R5 | One selftest per row of Tables R1–R5, and explore.py over tests.py reports no dead end, refused next move, wrong seal, code lock on a due word, avoided row tapped or conflicting word tried. Both run with no device. |
| AC-AS1 | Selftests.<br>**AC-AS1.1.** Each malformed act the criterion lists refuses `step_unnamed`. A dismiss inside a detour has no plan step, and one outside a detour does. An answered alert ask's act carries `helper: unplanned_screen`, and its plan step raises R2.<br>**AC-AS1.2.** Each of (a) to (d) on one arrival observe. A word of the Expected block sets `arrival_pending` under `E`. A later arrival observe that shows the word once settles it with no lock.<br>**AC-AS1.3.** Every observe lists the uncovered words and the set latches. An act that names step N on a row of step M's own word writes no `trial_result`. A word used by two steps refuses `step_done`.<br>**AC-AS1.4.** An act on a candidate of a conflicting word refuses `conflicting`; one on another row is not refused for it; a person's pick of a row is acted on with no `dont_tap`.<br>**AC-AS1.5.** No call appends two lines. The largest recorded observe stays under 64 KiB. Each `trial_result`, `probe_result`, `act_result` and `lock_withdrawn` carries `act_line`.<br>**AC-AS1.6.** The rows of Table R1. A refusal record is no breaker strike. `prose_changed` comes before Table R1 at `finalize`.<br>**AC-AS1.7.** A `shown` lock raises one R3, writes no memory line and leaves `terminal_anchor_unproven`. Two entries of one word give two `shown` locks.<br>**AC-AS1.8.** An act, a probe, a return tap, a dismiss, an ask and `finalize` with no observe after the latest act each refuse `stale_observe`. An act whose `step_index` differs from the latest observe's is not refused for it.<br>**AC-AS1.9.** The rows of Table R3. |
| AC-AS2 | Selftests with a fake transport.<br>**AC-AS2.1.** `dont_tap` for an act, a probe and a return tap, with no gesture. A word inside a negated reminder (Don't forget to tap "Save") is a don't-tap word. A refused return tap is followed by a rebuild on the next observe.<br>**AC-AS2.2.** `trial_repeat` across observes. Of two rows with one row identity, the second is tried after the first fails.<br>**AC-AS2.3.** `memory_first`, and the verbatim `instruction` exception for it and for `memory_rejected`.<br>**AC-AS2.4.** `low_confidence` below 0.6. An act that is not a trial is not refused at a low score, and its line records the score.<br>**AC-AS2.5.** `stay_unchecked`; a `stay` tap that declares no check is not refused.<br>**AC-AS2.6.** Each value of `trial_result` and `trial_outcome`. A leave whose tapped node is gone but whose screen is the same fails. The `text`, `text_env` and value checks. No settle outcome is no result. An alert defers judgment. A failed act on a person's pick withdraws the lock.<br>**AC-AS2.7.** The derived `rank` for a memory hit, a quoted instruction and neither.<br>**AC-AS2.8.** A rejected row tried first when a verbatim `instruction` quotes it. A trial with no `reason` is refused as a bad argument.<br>**AC-AS2.9.** The sixth trial refuses `trial_cap`; after a note, the seventh does. A note on a word whose every candidate failed lets each be tried once more.<br>**AC-AS2.10.** A failed trial sets no `ask_due` while an untried tappable candidate remains; a failed act on a person's pick does.<br>**AC-AS2.11.** A typed word is covered and never tried; the act's line carries `typed_word` and not the text.<br>**AC-AS2.12.** An untappable candidate is listed with `tappable` false, is not counted as untried, and a trial on it refuses `untappable`.<br>**AC-AS2.13.** An act on another candidate of a locked word refuses `word_locked` while the locked row is visible.<br>**AC-AS2.14.** A leave whose first read is unchanged and whose later reads show a steady new screen locks, with one line. An unchanged screen at the deadline fails with `judge_deadline_hit` true. Time on an alert and a pause does not count.<br>**AC-AS2.15.** A `stay` act of a step that names no word, whose row is gone, records `act_result: failed` and opens a detour; a return tap closes it, and the next act is the step's act. Words the act settled are open again. One whose row is still there records nothing. An alert defers it. |
| AC-AS3 | Selftests.<br>**AC-AS3.1.** A probe past its limit refuses `probe_limit` and sets `ask_due`; after a note, one more probe is accepted.<br>**AC-AS3.2.** A probe is out of the plan and the replay script and raises R2; a probe on a row already probed refuses `probe_repeat`.<br>**AC-AS3.3.** Each of (a) to (c). A probe that finds a conflicting word leaves, returns, and its ask shows the probe's rows. The lock takes its prose step from the probed entry, `E` for a word of the Expected block. A probe whose settle outcome is `present` is still judged on the next observe. A probe with no settle outcome is not counted.<br>**AC-AS3.4.** A probe below 0.6 for a pending word refuses `low_confidence`; one for a word that is not pending refuses `probe_not_pending`.<br>**AC-AS3.5.** A probe for a word that is not pending refuses `probe_not_pending` with no gesture. |
| AC-AS4 | Selftests.<br>**AC-AS4.1.** A failed trial, a failed step act and a probe that leave the screen set `off_path`; an act then refuses `off_path`. A return tap followed by an observe on the start screen passes and clears it. An observe on a screen with a late-loading row fails the check.<br>**AC-AS4.2.** With no return tap, the next observe rebuilds; after one return tap that misses, the next observe rebuilds. Each appends one line with `rebuild` and no `resume` record, and replays no detour. A rebuild that cannot run (unknown literal text, a `structural` selector) gives `rebuild: not_started`, no reset, and the device's `ask_due`; an act then refuses `device_off_path`.<br>**AC-AS4.3.** Retired; no test.<br>**AC-AS4.4.** A second return tap, a return tap with no detour, and one while the device's `ask_due` is set each refuse `return_limit`.<br>**AC-AS4.5.** Retired; no test. |
| AC-AS5 | Selftests.<br>**AC-AS5.1.**<br>• A dropped session reopens once.<br>• A dead device ends the run `attempted_and_failed` with `no_progress: device_lost` and exit 3, with no second line, no lock, no trial result and no `pause-state.json`.<br>**AC-AS5.2.**<br>• An ask opened on a dead device serves no form and ends the same way. |
| AC-AS6 | Selftests.<br>**AC-AS6.1.** Each event of Table R3's `ask_due` row sets it on the line named. A later code lock is never written for a due word. A step whose own word a later act may still reach sets no `ask_due` for it.<br>**AC-AS6.2, AC-AS6.3.** Each malformed ask of AC-AS6.2 refuses `ask_shape`, an ask missing a due word or the device's decision included. A decision for a word with no candidate passes with an empty `rows` and null `pick` and `confidence`. A conflicting word's decision with a null `pick` passes. A decision for a locked word, or for an own word of a step the walk has not reached, refuses; one for a word that is `ask_due` or that an `uncertain_step` record names does not.<br>**AC-AS6.4.** A changed screen at open serves late with `late: true`; a device ask is never late.<br>**AC-AS6.5.** `finalize` with two open words appends one record that names both and sets no latch. A later ask for them carries `late: true`, offers `go_on`, and its answer locks with no act. A listed phrase that matches two rows refuses `uncertain_step`, and a late ask locks it with source `person`. A late ask on the latest, unchanged observe has no "moved on" line.<br>**AC-AS6.6.** The rows of Tables R4 and R5. A typed answer with one match locks; with zero, two, an avoided row or, for an own word, an untappable row, the submit is refused. A submit with an answer not offered is refused.<br>**AC-AS6.7.** Any stop binds nothing and ends with the lowest stopped `step_index`.<br>**AC-AS6.8.** While paused, the helper makes no device call.<br>**AC-AS6.9.** Each cause of Table R4 gives its trigger. An early ask on an untried own word at 0.6 or more records `agent_choice`, not `untried`.<br>**AC-AS6.10.** A byte-identical ask after a later act line opens a new ask; after a `resume` record and an `observe` line only, it returns the earlier answer.<br>**AC-AS6.11.** A resume with no planned anchor compares row sets with the cited observe, and never records `matched` unchecked. So does one whose anchor is only in a plan no stamp accepted, or is on two rows of the last observe. A second resume on the restored screen records `matched`.<br>**AC-AS6.12.** A rebuild with unknown literal text, a `structural` selector or a setup row of an unsupported kind runs no reset and no gesture, and stays paused with its detail.<br>**AC-AS6.13.** A device ask offers only `back` and `stop`, binds nothing and keeps the lock. Its resume passes only on the return check against the detour's start, and then an act is accepted.<br>**AC-AS6.14.** The rows of Table R2, from `ask-status --input -` with exit 2 before `unasked`, and from `ask-open`. A signed-form ask while `judge_pending` is set is accepted. |
| AC-AS7 | Form selftests.<br>**AC-AS7.1.**<br>• A fallback kind.<br>**AC-AS7.1, AC-AS7.6.**<br>• No type column, accessibility name or id.<br>**AC-AS7.2.**<br>• No stand-in drawing.<br>• An unmarked row says why.<br>**AC-AS7.3.**<br>• The exact step text, file name and number.<br>**AC-AS7.4.**<br>• Code-written steps to reproduce.<br>• The form's rebuild line follows AC-AS6.12, and promises no rebuild when none can run.<br>**AC-AS7.5.**<br>• Markers on the real screenshot.<br>• Pointing at a choice highlights its item.<br>• No page is served between asks.<br>**AC-AS7.6.**<br>• Repeated texts get position hints.<br>• A decision with no candidate shows no row and says so.<br>**AC-AS7.7.**<br>• For an own word, an untappable row is listed with no choice.<br>• One token. |
| AC-AS8 | Stamp and route selftests.<br>**AC-AS8.1.**<br>• A prose step with a trial lock and a probe lock writes two records in `locks`, and a second stamp writes the same bytes.<br>• A `stamp` over a committed act whose `reason` was withheld succeeds, and `author-ir.json` holds no `reason` or `instruction` text.<br>**AC-AS8.2.**<br>• `finalize` passes C2 on a lock, a don't-tap word and a typed word.<br>• A prose step split over two plan steps passes on one lock.<br>• A plan step `[2, "E"]` whose word both entries name, with a trial lock under 2 only, is not covered for `E`.<br>• Prose step N split over plan steps P1 and P2, with W met by one row on P1's observe only, is covered for both; a conflicting W is not.<br>• An arrival word of N on a plan step whose `on` is `own` is checked on the arrival observe.<br>**AC-AS8.4.**<br>• A plan step `[6, "E"]` whose act names 6 stamps.<br>• A plan step `[5]` whose act names 6 refuses `prose_ref_mismatch`.<br>**AC-AS8.5.**<br>• A plan step `[4, 6]` whose act named 4 and tapped an avoided row of step 6 fails with `dont_tap`.<br>• A step on an avoided row is reported with condition `dont_tap`, and neither a signed-form answer at its index nor a person's lock clears it.<br>**AC-AS8.7.**<br>• A fragile rung raises R4 `fragile_rung`.<br>**AC-AS8.8.**<br>• A probe or a failed trial in a span does not fail C3, and neither is in the IR, the script or a rebuild.<br>• A failed trial and its retry share one `step_index`, and `stamp` does not refuse `step_index`.<br>• With a failed trial, a retry, and then an observe at the same index after the retry, `stamp` gives the selector of the retry's row.<br>• A return tap that no plan step names does not refuse `act_without_plan`.<br>• Two committed acts that are not detours on one index still refuse `step_index`.<br>• A leave lock's act that a `wrong_tap` answer made a detour is dropped by `act_line`, and is in neither the IR nor a rebuild.<br>• `finalize` accepts the IR when the log holds a failed trial, a probe and return taps.<br>• `pause` counts steps' acts only.<br>• The app's `arrivalReason` and the helper pick the same steps' acts from one log.<br>• A failed trial, an alert, a dismiss, then a retry that works: the IR and the script hold no dismiss step, `stamp` does not refuse `act_without_plan`, and C3 does not fail for that alert.<br>**AC-AS8.9.**<br>• A probe lock and a `shown` lock each leave `terminal_anchor_unproven`.<br>**AC-AS8.10.**<br>• A sealed sibling run covers nothing.<br>**AC-AS8.11.**<br>• A decision answered with a row at a step's index leaves that step's unnamed alert uncertain under C3, while a signed-form A or B answer at that index resolves it.<br>Review selftests.<br>**AC-AS8.3.**<br>• One R3 per lock.<br>• A person's answer that locks raises one R3, not two.<br>• An answered ask that made no lock (a signed-form T2 answer with no phrase, a note or `go_on` answer, a `wrong_tap` answer, a withdrawn person lock, an answered device ask) raises one R3.<br>• A run whose only trigger is such an ask ends `awaiting_review`.<br>• One R2 per probe with its return taps.<br>• A failed trial raises no item of its own and is shown under its word's lock.<br>• A person-answered lock that no act tapped is shown as not acted on.<br>• For each lock, the review shows its source, rank, reason and confidence, its candidate rows with the row chosen and the rows not tried, its trials with outcomes, any memory record, and the marked screenshot when a capture exists.<br>**AC-AS8.6.**<br>• A `reject` answer with a reason and one lock set to `reject` ends the run rejected, and the `review_decision` record's `rejected_locks` names it.<br>• An `approve` answer with a lock set to `reject` refuses `decisions`.<br>• The review form offers keep or reject on each lock.<br>**AC-AS8.3 (`CQ-AS93`).**<br>• A word whose trials all failed and that ends with no lock raises one R2 that shows each trial's row, reason, confidence, outcome and marked screenshot, and the run ends `awaiting_review` with no other trigger.<br>• Two prose steps with such a word raise two R2s. |
| AC-AS9 | Memory selftests.<br>**AC-AS9.1.**<br>• Unavailable and unwritable paths.<br>**AC-AS9.2, AC-AS9.3.**<br>• Read and write under a fake `subjects_root`.<br>**AC-AS9.2.**<br>• Ambiguous and empty identities.<br>• Newest record named.<br>• A partial last line skipped.<br>**AC-AS9.2, AC-AS9.5.**<br>• Another platform's record never hits.<br>**AC-AS9.2, AC-AS9.6.**<br>• An older `kept` record under a newer `rejected` one is no hit.<br>**AC-AS9.2(f).**<br>• An older `kept` record on a row that is now unique only on the fragile rung is no hit, and the row can still be tried.<br>**AC-AS9.3.**<br>• Concurrent appends kept whole.<br>• Nothing written before a seal.<br>**AC-AS9.4.**<br>• A secret-bearing record skipped.<br>**AC-AS9.5.**<br>• No probe lock, no `shown` lock and no fragile lock written.<br>**AC-AS9.6.**<br>• A review that rejects a lock appends one `rejected` line with a null seal field.<br>• A rejected lock with source `probe` or `shown`, or on a fragile rung, appends no line.<br>• A rejected row refuses `memory_rejected` while another candidate is untried.<br>• A rejected row with a verbatim `instruction`, or on a person-answered row, is not refused, and its lock records the rejected record. |
| AC-AS10 | **AC-AS10.1.**<br>• No-key app tests for the `act` and `ask` schemas.<br>• A null `pick` with empty `rows` passes the `ask` schema.<br>• A deferred ask on the decision form opens through `openAsk` with no `tool_deferred step_index` error, and the `ask` record holds top-level `observe_path` and `step_index`.<br>• An ask on the decision form at `step_index` 0 passes `ask-status --input -` and `ask-open`.<br>• The `ask` input has no `late` field, and code writes it.<br>**AC-AS10.2.**<br>• Prompt, skill and tool-description text, with the next move for each cause of Tables R1 and R2, for `uncertain_step`, and for `ask_shape`.<br>• The text names the check a `stay` tap declares.<br>• `skill_sync` check.<br>**AC-AS10.3.**<br>• The observe's source, screenshot, source sequence.<br>• Two reads that still differ after the retry, or a failed capture, give `screenshot: null` with a reason, and the observe succeeds.<br>**AC-AS10.4.**<br>• Each new `act` field in the helper's appended line, with no device.<br>• A secret-like `reason` and `instruction` sent on stdin and recorded as `[withheld]`, with `stamp` over that row not refusing `secret`.<br>• The same text on argv refused.<br>• A `reason` holding a credential value refused with no line.<br>**AC-AS10.5.**<br>• The advice after each refusal of AC-AS1.6, and after `free_text_credential`.<br>**AC-AS10.6.**<br>• A no-key app test: an ask refused `ask_shape`, and one refused `return_first`, each return the reason to the model, serve no form, write no `pause-state.json`, and do not end the run; the `return_first` text names the move.<br>**AC-AS10.7.**<br>• A no-key app test: in arm C, an `ask-open` that exits 3 with `no_progress: device_lost` leaves that `failure_reason`, and the app exits 3 with no `runner_error`. |
| AC-AS11 | **AC-AS11.1.**<br>• A scope statement. It has no test.<br>**AC-AS11.2.**<br>• The existing selftests and no-key app tests.<br>• A run whose unsettled words all work on their first trial pauses zero times before `finalize`.<br>**AC-AS11.3.**<br>• A stamp of a run with no lock and no detour gives the same IR and script bytes as before. |
| AC-AS12 | Selftests.<br>**AC-AS12.1.**<br>• A changed prose file refuses `prose_changed` and ends the run, also when `ask_due` is set.<br>**AC-AS12.2.**<br>• An unwritable start record ends `start_record_unavailable`.<br>**AC-AS12.3.**<br>• A stopped run names its reason and lists a missing record as `unavailable`.<br>• A stopped run's folder holds every trial record written so far and the last observe's page source.<br>**AC-AS12.4.**<br>• The start record is written before the first observe.<br>**AC-AS12.5.**<br>• The helper reads no table or view as the test.<br>Form selftests.<br>**AC-AS12.6.**<br>• The ask form and the review form list one line per prose step and one for the Expected block, with each named target's marks, equal to the start record's table, and with no control that changes them. |
| AC-AS13 | Selftests.<br>**AC-AS13.1.**<br>• A missing key, and a null where none is allowed, each fail.<br>• A failed shape check leaves no file and records `unavailable`.<br>**AC-AS13.2.**<br>• Each null reason.<br>• `lint` exits zero on a null fingerprint.<br>**AC-AS13.3.**<br>• The three views after stamp and after a review decision.<br>**AC-AS13.4.**<br>• Deleting the views changes no later result, `lint`'s included.<br>**AC-AS13.5.**<br>• An IR field a step does not carry is null in the main-flow view and passes.<br>**AC-AS13.5, AC-AS13.6, AC-AS13.8.**<br>• Each field of each view in its listed order.<br>**AC-AS13.6.**<br>• The launch row is first and `required`.<br>• A helper row is `pending` before the review, and `may appear` or `required` after it.<br>• Every `pending` row has an R2 item in the review.<br>**AC-AS13.7.**<br>• The fingerprint is unchanged by a new `step_index`, a helper step, an assist or a setup row.<br>• It is the same for an absent field and a null one.<br>• It is changed by a new selector or arrival query.<br>**AC-AS13.8.**<br>• No row for a don't-tap word or a typed word.<br>• Each `asserted_by` string. |
| AC-AS14 | Stamp selftests.<br>**AC-AS14.1.**<br>• An assist for an alert with two actions refuses `assist_limits`.<br>**AC-AS14.2.**<br>• A login-profile row with `kind` refuses `login_profile_miss:`.<br>Review selftest.<br>**AC-AS14.3.**<br>• A single-dismiss helper step may be kept as an assist.<br>**AC-AS14.1, AC-AS14.3.**<br>• A step that answered a two-action alert is offered no assist choice.<br>**AC-AS14.1(e).**<br>• A helper step at whose `step_index` a T2 ask was answered is refused as an assist.<br>• A T2 answer act carries `helper: unplanned_screen` (AC-AS1.1(c)) and is offered no assist choice. |
| DR-AS1–7 | The next live runs. The validation example is the first (§11). |

## 7. Non-goals

- **Backups.** The run keeps the one item that worked. Untried candidates are recorded but never used by replay (`CQ-AS7`).
- **A progress page between asks** (`CQ-AS9`).
- **Picking an item by clicking the screenshot.** The owner: "clicking the picture doesn't work. it is not good experience" (`CQ-AS16`).
- **Replaying probes.** Replay and the seal are unchanged (`CQ-AS14`, `CQ-AS28`).
- **The advice after a refused `stamp`,** and the model a run uses. The owner picks the model at launch. The advice after a refused `act` is settled for the refusals of AC-AS1.6 only (AC-AS10.5).
- **C2's matching rule,** beyond don't-tap and conflicting words.
- **Android's build,** which follows its helper (AC-AS11.1).
- **A memory shared across apps,** and editing or deleting memory records.
- **Steps the test itself makes conditional** (`CQ-AS31`), such as "If a prompt appears, tap …". This is a known limit. As built, such a step is authored as an ordinary step when the screen appears, and the run asks when it does not. §11 gives the count for the example's corpus.
- **The views as input.** Replay, the seal and every later stage read the one sealed script and IR, never a view (`CQ-AS28`).
- **A structured test input.** Prose stays the only input, and nobody edits the word table (`CQ-AS25`).
- **A question before a run.** The run never asks "reuse or walk again?". A remembered row is tried and must work again (`CQ-AS24`).
- **A review of every run.** A run with no trigger is sealed with no review (`CQ-AS23`).
- **An ask about an unclear warning** (`CQ-AS10`).
- **Device class as a memory key,** and reuse across platforms.
- **`vision_crop` selectors.** As built, replay misses them (AC-AS8.7).
- **Timing records.** No new wait kind is recorded. The signed helper kind `wait` is unchanged. The signed arrival deadlines stand.
- **Any change to the breakers, the seal or replay** (AC-AS11.3).

## 8. Residuals

- **A wrong item can change data.** A trial on the wrong item, or a probe, can change data. Trials touch only rows that read the word, avoided rows are refused, and the review shows every trial and probe.
- **Greedy may pick a different control.** The first item that works may not be the one the test's author meant. The review shows each lock with its untried candidates before it reaches the memory. Code does not check whether the agent followed an instruction in the test over its own ranking (AC-AS2.8).
- **`expect` comes from the agent.** A wrong `expect` can lock a wrong tap or fail a right one. It shows in an arrival word left open, and in the review.
- **A `stay` tap with no declared check is judged by the tapped row's value alone.** A switch, a checkbox or a stepper locks when its value changes (AC-AS2.6). Code cannot tell that the new value is the one the test wants. A tap whose effect is something else, such as a row that expands in place, fails `check_failed` after its gesture unless the act declares `finished_query` (`CQ-AS84`).
- **A wrong item that leaves the screen passes the code check.** Code confirms only that the screen changed (AC-AS2.6). Only the step's arrival words, where the step has one, and the review catch it. Only a person's `wrong_tap` answer withdraws such a lock, on a decision for an arrival word of its step (Table R5). A step with no arrival word has none: the next step's words then find no candidate, and the run can only stop, with no review. So the review never sees that lock.
- **A change on the same screen counts as leaving.** The screen changed when any row identity differs. So a spinner, an inline error or a keyboard that opens passes `expect: leave`, and a wrong row can lock. Only the step's arrival words and the review catch it.
- **A wrong tap that stays on its screen passes.** A step's act in a step that names no word is checked only for its tapped row (§2, Failed step act). A tap on the wrong photo of a grid settles `present`, and only the review catches it.
- **A failed step act has no cap.** It bars no row, so the agent may repeat the same wrong tap. The run's clock and its spend cap end such a run.
- **A row that disappears or is renamed on the same screen also settles `departed`.** A step's act on it that names `expect: stay` is then taken back, as a trial is today. The agent names `leave` on the next try.
- **Content that arrives late is read as missing.** The judging observe waits only until the screen is steady (AC-AS2.14). A list that loads after that can fail a probe or leave an arrival word open.
- **The return check and the resume check are strict.** The return check, and the resume check where no accepted step names an anchor on one row, are equality of row identities (§2, AC-AS6.11). A row that loads late, or a label that changes on its own (a time, a count), fails it.
  - After a failed return check, the run rebuilds at once, then asks the person to put the device back (AC-AS4.2, AC-AS6.13). DR-AS1 counts those asks by cause.
  - After a failed resume check where no rebuild can run, the run stays paused with `resume_blocked: screen_mismatch`. The person can bring the screen back to the asked state and resume again; otherwise the run stays paused, as signed AC-IB4.1 allows, and nothing ends it or records an outcome. No answer overrides the check (`CQ-AS83`).
- **An expected word that several rows show is not tied to one item.** Code confirms only that the arrival screen shows the word (AC-AS1.7). The review shows the rows.
- **An expected word after a last step that never leaves its screen is asked late.** When no act of the last numbered step names `expect: leave`, the step has no arrival observe (§2). A word of the Expected block that no row shows, or that several rows show, is then not locked `shown` and cannot be probed. One that `finalize`'s observe shows on exactly one row is covered (§2, Settled word). Otherwise `finalize` refuses `uncertain_step` and the word ends in a late ask (AC-AS6.5), though for a word that several rows show the run is neither blocked nor unsure (`CQ-AS85`).
- **The helper and `route` can read different observes for an expected word.** The helper reads the step's arrival observe (§2). As built, `route` reads the last observe before the next committed act. The two differ when a dismissal or a detour follows the step's act. A word the helper found once can then fail C2 at `finalize`, and ends in a late ask (AC-AS6.5). When route's observe shows no row of the word, that late ask can only stop the run (AC-AS6.6).
- **Some warnings have no word.** A warning whose control is not a named target (such as "do not tap the back arrow"), or one phrased outside the clause rule (such as "avoid …"), rests on the agent's reasoning and the review. The run does not ask about it (`CQ-AS10`).
- **The clause rule also catches sentences that are not bans.** Every clause that starts with "Do not", "Don't" or "Never" counts, whatever its verb. So a named target inside a reminder (such as: Don't forget to tap "Save") or a limit (such as: Do not tap "Undo" more than 15 times) is a don't-tap word. The rule is kept wide on purpose: a narrower rule would miss real bans, and a missed ban is a word the run may try.
  - If the word also occurs outside the clause in the same step, it is a conflicting word and is asked (AC-AS1.4).
  - If the word occurs only inside the clause, its rows are refused with `dont_tap` (AC-AS2.1), the run does not ask about it (`CQ-AS10`, AC-AS6.2), and C2 counts it as covered (AC-AS8.2). Then either the step cannot be authored and the run ends without `authored`, on the agent's stop or a signed cap, with its refusal records kept (AC-AS12.3); or the later steps still arrive and the test is authored without that tap, with no review item for it. The word table lists the word as a don't-tap word (AC-AS12.4, AC-AS12.6), and the remedy is to reword the prose step.
- **A conflicting word that is only a warning has no answer of its own.** When the mention outside the clause only describes the item (such as: Do not tap "X". "X" goes back.), the word is a conflicting word and is asked (AC-AS1.4). The form offers a row, typed text or stop (AC-AS7.7), and no answer that says the step taps none of them (`CQ-AS82`). A person who locks a row lets the run act on it (AC-AS6.6). AC-AS8.5 does not catch that, because a conflicting word's rows are not avoided rows. The remedy is to stop the run and reword the prose step.
- **A refused helper act may have no other row.**
  - A back button that carries a don't-tap word falls to the rebuild (AC-AS2.1, AC-AS4.2).
  - Table R1 checks `dont_tap` on acts, probes, return taps and dismissals. An `unplanned_screen` act that answers a two-action alert is not checked, so it may tap a row that matches a don't-tap word; the model sends such an alert to the person instead. The review shows it as a helper step (R2).
  - A warning in the next prose step does not cover a helper act taken before that step's first act. That rests on the agent's reasoning and the review.
- **An own word with no candidate is asked only because the prompt says so.** No `ask_due` is set for it (AC-AS6.1(a)). If the agent does not ask on that screen, the word stays open until `finalize` and ends in a late ask (AC-AS6.5).
- **An early ask is not refused for its cause.** An ask the agent opens for a word that still has an untried candidate, with a confidence of 0.6 or more, is served and recorded with cause `agent_choice` (AC-AS6.9), unless the word holds a lock or is an own word of a step the walk has not reached (AC-AS6.2, `CQ-AS92`). Trying first then rests on the prompt (AC-AS10.2) and on AC-AS2.10. The records show each such ask.
- **A remembered row may be stale.** It is always tried, never trusted. A stale row that still works passes the review before it is written back.
- **Some rejected locks are not remembered.** A rejected lock with source `probe` or `shown`, or on a fragile rung, writes no memory line (AC-AS9.5, AC-AS9.6, `CQ-AS91`), so a later run may try the same row again. `CQ-AS26` bars a fragile item from the memory, and the run that rejected it sealed nothing. A row that is unique only on the fragile rung is never a memory hit (AC-AS9.2(f)), so an older `kept` record of it is not tried first.
- **A late ask shows an older screen.** The person can check it only against the screenshot and the steps to reproduce.
- **Some words are never checked.** A word that the floor doesn't extract and the agent doesn't list in `prose_targets` is never checked, tried or asked. A listed phrase is checked by C2 but never tried or probed. When it matches zero rows or several, `finalize` refuses `uncertain_step`, and it ends in a late ask (AC-AS6.5).
- **The threshold is a starting value.** `CONFIDENCE_MIN` is 0.6 until DR-AS4 has data.
- **The floor extracts words that are not items.** As built, it extracts a quoted value to type, and a capitalised sentence opener that sits directly before one of its nouns. A typed word is covered (AC-AS2.11). Any other such word ends in an ask. A person sees what the floor extracted in the word table the forms show (AC-AS12.6).
- **A stored query can be a bare candidate id.** As built, `stamp` stores it unchanged and replay matches it by row position. This spec only reports it, through a null fingerprint (AC-AS13.2).
- **Sealing after a review needs a hand-run command.** As built, the app's runner only logs that a run awaits review. A person runs the helper's `review-status` with the ledger named. The memory is written at that seal.
- **The old reuse must go before it can fire.** AC-AS8.10 must be built before any second run on a build that has a sealed run. Until a run is sealed, the old reuse returns nothing.
- **Some walks cannot be rebuilt.** A walk whose step's act or setup row has a `structural` or `vision_crop` selector is never rebuilt (AC-AS6.12, `CQ-AS72`), and a failed return check over it ends in the device ask, and a failed resume check stays paused.
- **A walk that typed literal text cannot be rebuilt before its plan exists.** As built, a rebuild takes literal text from the plan, and reports `rebuild_text_unknown` without it. This is the usual case for an on-screen ask, because the plan is usually written after the walk.
  - The run then starts no rebuild and stays paused until the person brings the app back to the asked screen (AC-AS6.11, AC-AS6.12). The form promises no rebuild (AC-AS7.4).
  - `write_plan` is not refused while a word is due, so the agent may write the plan before it asks.
  - A source of literal text that needs no plan is left for later: the step log never holds typed characters (AC-OA3.5), and the word table holds named targets only.
- **A device lost while a run is paused is not covered.** As built, a new session that fails to open at `resume` leaves `pause-state.json` in place. The person can resume again once the device is back.
- **A secret-looking reason is not shown to the reviewer.** The record holds `[withheld]` in its place (AC-AS10.4). The reviewer still sees the row, the rank and the outcome.
- **A login profile with an assist row is caught late.** AC-AS14.2 refuses at `stamp`. The command that writes a login profile, `pin-login`, is not changed here.
- **The signed specs disagree on a long wait.** AC-IB1.5 says a deadline above 15 s raises R4. AC-IB6.1 lists it under R2. The code raises R4. This was found while checking, and is not amended here.
- **The eval version's file list is short.** Of the app's files, it names the prompts and `tools.ts`. It leaves out `tools-sdk.ts` and `plan-schema.ts`, which this spec's work changes. The current version id has no label. Both are for the owner.
- **The model's search is bounded.** `explore.py` searches every reachable state of 32 small abstract tests (`tests.py`), with at most 5 to 8 acts each. Every row of Tables R1 to R5 is reached except three refusals: `step_unnamed` and `stay_unchecked`, argument checks the model never breaks, and `probe_limit`, which is unreachable, because a word with no probe left already has `ask_due`, and `ask_first` comes first. Those three rows rest on their selftests. Two tests never seal, by design: one whose own word has no tappable candidate, and one whose candidates all fail. Both end in an ask.
- **Open items for the next live run** are listed in §11.

## 9. Clarify

### Answered by the owner, 2026-12-09

- **`CQ-AS1` Own words and arrival words.** Answered "Split by screen".
- **`CQ-AS2` A late ask.** Answered "Ask anyway", with a "moved on" banner and the saved screenshot.
- **`CQ-AS3` How a step finds its answers.** Answered "Code links them", by `step_index`. This now covers every lock. Code still links them. Since `CQ-AS33`, the key is the prose step and the word.
- **`CQ-AS4` When a screenshot is taken.** Answered "Every observe".
- **`CQ-AS6` A check on another screen.** Answered "Yes, one check". Since `CQ-AS14`, this is a probe.

### Answered by the owner, 2026-12-10, try-first direction

- **`CQ-AS7` Order and lock.** The owner answered: "use the greedy approach. try the high probability candidates first, as you resolve the candidates lock them and move on. if a specific instruction is mentioned in test, ensure that it is followed, otherwise greedy approach. also look in memories, if some other test script already resolved the same locator."
- **`CQ-AS8` When to ask.** Answered "Blocked or unsure".
- **`CQ-AS9` A walkthrough page.** Answered "Questions only".
- **`CQ-AS10` Don't-tap words.** The owner answered: "no. just avoid it. use the model reasoning."

### Answered by the owner, 2026-12-10, review pack

- **`CQ-AS14` The check on another screen.** Answered "Probe, not replayed". AC-IB5.4 holds unchanged, which closes G1 to G3.
- **`CQ-AS15` The score.** Answered "Number 0 to 1", asking below 0.6.
- **`CQ-AS16` When no listed item is right.** The owner answered: "clicking the picture doesn't work. it is not good experience. hitl can manually run the test on simulator and figure out. give the probable steps to reproduce."
- **`CQ-AS17` Review of trial locks.** Answered "Yes, review them". R3 holds unchanged.

### Answered by the owner, 2026-12-10, combined direction

Each answer is quoted as the owner chose it.

- **`CQ-AS22` A pop-up or extra screen the test does not mention.** Answered "Split by risk (Recommended)". A harmless close or skip is handled at once as a helper step and approved in the end review. A choice that changes the app asks at that moment, and is never an if-it-appears step (AC-AS14). The answer as offered also said that signed AC-IB5.1, AC-IB5.2 and AC-IB9.2 are unchanged. AC-IB5.1 is. AC-IB9.2 is not: as built, its limits do not refuse a label such as "Allow", so this spec adds one limit to it by reference (§3.1, AC-AS14.1). AC-IB5.2 gains one exception by reference: a dismissal inside a detour is not a helper step (§3.1). The owner confirms both at SPEC-OK (`CQ-AS47`, `CQ-AS86`).
- **`CQ-AS23` Whether every run ends with a review.** Answered "Only when choices made (Recommended)". A run where every named item matched exactly one thing is sealed with no review (AC-AS8.3).
- **`CQ-AS24` Reuse of an item an earlier run found.** Answered "Try it first (Recommended)". A remembered item is the first guess on any build, must work again, and is reviewed again. The signed pass without a try is retired (AC-AS8.10, AC-AS9). This replaces `CQ-AS11`'s "written only at `authored`".
- **`CQ-AS25` The test input.** Answered "Plain prose (Recommended)". Code derives the word table, saves it with a pinned copy of the prose, "and shows it" (AC-AS12.4, AC-AS12.6). Nobody edits the table.
- **`CQ-AS26` An item found only by its position.** Answered "Use and flag (Recommended)". It is used, marked fragile, raises R4, and is never remembered (AC-AS8.7, AC-AS9.5).
- **`CQ-AS27` When two runs count as the same test.** Answered "Same concrete steps (Recommended)". The fingerprint covers the main steps' actions, locators and arrival checks, in order, on one platform (AC-AS13.7).
- **`CQ-AS28` What replay runs from.** Answered "Derived views (Recommended)". Code writes the three views. Replay keeps running the one sealed script (AC-AS13.4, AC-AS11.3).
- **`CQ-AS29` How many failed tries before the run asks.** Answered "Every candidate (Recommended)". Each matching item is tried once while the confidence is 0.6 or more, with a cap of five failed tries per name (AC-AS2.9, AC-AS2.10). This replaces any earlier limit on tries.
- **`CQ-AS30` Rejecting one locked item in the review.** Answered "End run, avoid it next (Recommended)". The run ends rejected, nothing is sealed, and the item is remembered as wrong (AC-AS8.6, AC-AS9.6). A rejected lock the memory never holds (source `probe` or `shown`, or a fragile rung) writes no line; the owner confirms this at SPEC-OK (`CQ-AS91`).
- **`CQ-AS31` Steps the test itself makes conditional.** Answered "Later, named as a limit (Recommended)". Out of scope here (§7).

### Drafting decisions, confirmed at SPEC-OK 2026-12-10

- **`CQ-AS5` Naming the step.** Every act names its step (`prose_ref`) or its helper role. This changed on 2026-12-10 from "optional", to close G6. The roles are the signed helper kinds (`dismiss`, `unplanned_screen`, `wait`), `probe` and `return`, and a probe names its word (AC-AS1.1).
- **`CQ-AS11` The memory.** Per app, in `<subjects_root>/locator-memory/`, matched by row identity, and always tried (AC-AS9). When it is written is now the owner's answer `CQ-AS24`: at the seal.
- **`CQ-AS12` Works.** Only what code confirms (AC-AS2.6).
- **`CQ-AS13` Don't-tap enforcement.** Code refuses an act on an avoided row, on top of the model's reasoning. A helper act is checked against the prose step the latest act named, or the first prose step before any act (AC-AS2.1). Why: a helper act names no step, and a back button often carries the warned word. A dismissal is checked too; when it is refused, the person answers the alert on the signed form (`CQ-AS120`).
- **`CQ-AS18` Clauses.** The don't-tap clause runs to the first `.`, `;`, `:`, `!` or `?`. A word both inside and outside one is a conflicting word. It is not a don't-tap word: its rows are candidates, and it is asked, never tried. The clause is found by its opening words only, not by its verb, so a negated sentence that is not a ban is caught too. This is a residual (§8), kept because a missed ban is the worse error.
- **`CQ-AS19` Recovery.** At most two return taps, then one rebuild. `CQ-AS79` adds the second-observe case, and `CQ-AS73` and `CQ-AS81` say what a failed return does next. Superseded by CQ-AS99.
- **`CQ-AS20` Answers that build on the steps to reproduce.** The person may type the item's exact screen text, matched by code, or send "Try again with my note" once per word. Both follow from `CQ-AS16`. The note is offered only where a retry can proceed (AC-AS6.6).
- **`CQ-AS21` A low score.** A low score refuses the act before the gesture, so the question is asked on the screen the act was for.

### Drafting decisions of the combined revision, confirmed at SPEC-OK 2026-12-10

Each is a rule the owner has not answered, with one line of why.

**Decisions that change what a person sees, or depart from an earlier answer, the brief or a signed criterion**

- **`CQ-AS33` A lock is keyed by prose step and word** (§2, AC-AS8.1, AC-AS8.2). Why: an act, a probe and a plan step can carry different indexes for one prose step, and one prose step can be split over several plan steps. C2 is checked for each prose step that names the word, and each needs its own cover (AC-AS8.2).
  - The other way: keep `step_index` as the key, as `CQ-AS3` was answered, with one lock per plan step.
- **`CQ-AS39` A leave lock may be withdrawn once its arrival shows none of the step's words** (AC-AS4.3). Why: the step's own expected words are the only code check that a leaving item was the right one. Superseded by CQ-AS101.
  - The other way: a lock never changes, as `CQ-AS7` says ("lock them and move on"), and a wrong leave lock is left to a probe, an ask or the review.
- **`CQ-AS42` How review items are counted** (AC-AS8.3). Why: one choice should be one item. A failed trial sits under its lock, because the signed R2 text names a probe step and not a failed trial, except for a prose step and word that end with no lock (`CQ-AS93`). This departs from two things, and the owner confirms it here: as built, each committed act in a span that is not a step raises an R2 of its own, and the corrections brief counted one R2 per detour, a failed trial's gesture included. An answered ask that made no lock still raises its own R3, as signed.
  - The other way: the corrections brief's count, where a failed trial's gesture raises an R2 of its own.
- **`CQ-AS46` The review offers a reject choice per lock** (AC-AS8.6). Why: as built, only the whole test can be rejected, and the memory must know which row was wrong, so the `review_decision` record names the rejected locks in `rejected_locks` (AC-AS8.6(c)). Signed AC-IB6.4 gains that choice by reference (§3.1).
  - The other way: only the whole test can be rejected, as built, and the reviewer names the wrong item in the reason.
- **`CQ-AS47` An assist never answers a choice, and a setup row is never an assist** (AC-AS14.1, AC-AS14.2). Why: as built, the limits pass a label such as "Allow", and replay fires an assist in the setup rows that no review approved. The first rule adds one limit to signed AC-IB9.2 (§3.1), which `CQ-AS22`'s answer said was unchanged, so the owner confirms the amendment here. An alert or sheet with more than one action always counts as state-changing (AC-AS14.3), because that is the check code already makes for AC-IB5.1.
  - The other way: leave AC-IB9.2 unchanged, as `CQ-AS22`'s answer said.
- **`CQ-AS49` The views are three JSON files with fixed fields, where null means the step does not carry the field, and the fingerprint leaves such a field out** (AC-AS13.1, AC-AS13.5 to AC-AS13.8). Why: it is the simplest form code can write and check, and nothing reads them.
  - The other way: tables with fixed headers and no blank field, as the walkthrough proposal's E7 says.
- **`CQ-AS51` The locator map may hold several locators for one name** (AC-AS13.8). Why: one word can mean different items on different screens.
  - The other way: exactly one locator per name, as the walkthrough proposal's E7 says.
- **`CQ-AS52` Code derives a decision's cause and trigger, and the signed form stays for every ask that is not about a named target:** T2, T3, a T4 with no word, and a step with no arrival anchor (AC-AS6.2, AC-AS6.9, AC-AS8.1). Why: a trigger the agent chooses is one more thing it can get wrong; a decision list has no place for an alert's actions or for a question with no word; and `binding_ref` stays accepted as signed. The cause table is complete: it adds `answer_failed` and `untappable`, and an ask that no blocked or unsure case explains is recorded as `agent_choice` and is not refused for its cause. Why: AC-IB2.3 lets the agent ask at any step its walk has reached (§3.1), and DR-AS1 needs to count such asks. `CQ-AS92` departs from this for a locked word and a step the walk has not reached.
  - The other way: refuse an early ask with a named reason, which amends AC-IB2.3.
- **`CQ-AS57` New `act` fields are proved by a no-device test, and a secret-looking `reason` or `instruction` never refuses the act** (AC-AS10.4, AC-AS8.1). The two fields travel on stdin, not argv, so signed AC-OA3.5 stands. A text that looks secret is recorded as `[withheld]`; a text that holds a credential value is refused (`free_text_credential`); and the IR's lock records hold neither field. Why: as built, the app drops or refuses unknown fields, the helper refuses a whole call on one secret-looking argument, and `stamp` refuses the run on one secret-looking string in a committed act row.
  - The other way: record the text and leave it out of `stamp`'s scan. That would weaken a secret check, and is left to the owner.
- **`CQ-AS58` Where the word table is shown** (AC-AS12.6). Why: the owner's answer says code shows the table, and a page opens only to ask, so it is shown on the two forms that already open, and in the start record's file when none opens.
  - The other way: a page of its own at the start of the run, which `CQ-AS9` rules out.
- **`CQ-AS60` A lost device ends the run; it does not pause** (AC-AS5). Why: as built and as signed (AC-IB4.3, AC-IB4.4, AC-IB4.6), a pause holds an open ask or review and resumes only on a bound answer.
  - The other way: a pause with neither. It would need a new pause state, a new arm C exit and a new resume trigger, and a pause record would be a second line in the call.
- **`CQ-AS61` A decision's answer resolves no condition, and `dont_tap` is its own condition that nothing clears** (§3.1, AC-AS8.5, AC-AS8.11). Why: as built, an answered ask clears C3 for its whole step, so a word answer could clear an alert nobody was asked about; and a `dont_tap` filed under C3 could be cleared the same way.
  - The other way: keep the as-built reading, and file `dont_tap` under C3.
- **`CQ-AS62` A candidate with no unique rung is listed, never tried, and not offered as a choice for an own word** (§2, AC-AS2.12, AC-AS6.9). Why: the signed selector check refuses an act on it (AC-OA4.4). Superseded in part by CQ-AS115: the helper now refuses such a trial before acting.
  - The other way: offer it as a choice and tap it by position, which amends AC-OA4.4.
- **`CQ-AS66` A decision for a word with no candidate carries no rows, no pick and no confidence** (AC-AS6.2, AC-AS7.6, AC-AS7.7, AC-AS10.1). Why: there is no row to pick, the asks of AC-AS6.1 for a missing own word and a failed probe must pass `ask_shape`, and showing a row that does not read the word would go against AC-AS7.6 and `CQ-AS16`. The agent's guess goes in its reasoning. A pick may also be null when every candidate failed or none can be tapped.
  - The other way: list the agent's best-guess row, though it does not read the word.
- **`CQ-AS70` A locked word's other candidates are refused, and a probe is refused for a word that is not pending** (AC-AS2.13, AC-AS3.5; amends AC-IB5.4, §3.1). Why: the owner's rule is to lock the first item that works and move on, with no backups, and stamp needs one record per prose step and word. A probe is for an expected word that no item shows. This departs from signed `CQ-IB3`, which let a probe gather evidence for any proposal. `CQ-AS14`'s "unchanged" holds for AC-IB5.4's recording rules only.
  - The other way: a probe may gather evidence for any proposal, as `CQ-IB3` allows. It names the word its proposal is for, and stays evidence only (D5).
- **`CQ-AS71` An arrival word that several rows show is locked by code with source `shown`** (AC-AS1.7). Why: an expected word is not tapped, so there is nothing to try, and a screen name often shows in both the navigation bar and the title. Asking would pause a run that is neither blocked nor unsure. This adds `shown` to the lock sources and to the locator map's sources, beyond the list the corrections brief gave.
  - The other way: ask on the arrival screen.
- **`CQ-AS72` Before a plan exists, the resume check compares row sets with the ask's cited observe, and no rebuild is started when typed literal text is unknown or a step's act or setup row has a selector the rebuild cannot replay (`structural`, `vision_crop`)** (§3.1 AC-IB4.2, AC-AS6.11, AC-AS6.12, §8). Why: an on-screen ask usually comes before the plan, so no arrival anchor exists, and as built the check then falls back to the ask's first row or to nothing. The log never holds typed text, the rebuild finds only `id`, `text` and `offset+under-tap` selectors, and a rebuild that stops part-way has already reset the app. This departs from `CQ-AS19`'s "then one rebuild" for such a walk, and the form then promises no rebuild (AC-AS7.4).
  - The other way: keep typed text for a rebuild, and teach the rebuild to find a `structural` selector. This is left to the owner.
- **`CQ-AS73` A failed return asks the person to put the device back, and blocks nothing when no act is left** (AC-AS4.2, AC-AS4.3, AC-AS6.13). Why: a row choice cannot move the device, a locked word has nothing to decide, and a run with no act left is not blocked. `CQ-AS81` says how code decides that. Superseded by CQ-AS100.
  - The other way: a row choice, as for any blocked word, and a block even when no act is left.
- **`CQ-AS74` The judging observe waits for the new screen** (AC-AS2.14). Why: as built, the settle can commit before the next screen is drawn, and a result read then would bar a right row for the run or spend the one probe.
  - The other way: judge on the first read, with no wait.
- **`CQ-AS76` Five small rules.** (a) `prose_changed` ends the run (AC-AS12.1), because no later `finalize` could pass. (b) Every observe lists every uncovered word of the whole test, not only the current step's (AC-AS1.3); the draft listed the current step's own words, and `observe` takes no step. (c) A run with no lock and no detour stamps the same bytes as before (AC-AS11.3). (d) A memory hit needs the newest record for its word and row to be `kept` (AC-AS9.2). (e) A rejected memory line has a null seal field (AC-AS9.6).
  - The other way, for (a): `finalize` only refuses, and nothing else ends the run.
- **`CQ-AS77` A step's pre-tap observe is the last observe at its `step_index` before the step's act, and the observe an act is chosen from carries that act's `step_index`** (AC-AS8.8; a reading of AC-NS2.1, §3.1). Why: a retry shares its step's index and finds its row on the judging observe. As built, `stamp` reads the latest observe at that index anywhere in the log, so it could take a selector from a screen read after the tap. Superseded by CQ-AS102, for (b) and (c).
  - (a) The other way: keep the as-built reading, and give a retry a `step_index` of its own.
  - (b) An act whose `step_index` differs from the latest observe's, or that comes before any observe, is refused `stale_observe` (AC-AS1.8). Why: an act chosen from an observe at another index can take its row from a screen that is no longer shown.
  - (c) The other way to (b): no refusal; the act reads the latest observe at its own index, as built, and the pre-tap reading of (a) does the work.
- **`CQ-AS78` Only a trial's or a probe's low score refuses** (§2, AC-AS1.6, AC-AS2.4, AC-AS10.1). Why: it is the simplest reading, and an act that is not a trial has no word in question.
  - The other way: every act below 0.6 asks, on the signed form (T4), and the next act on that row is let through.
- **`CQ-AS79` The return check runs on every observe while `return_pending` is set, after a wait for a steady screen, and a second failed observe ends the return with no second tap** (AC-AS4.1, AC-AS4.2, AC-AS4.4). Why: one read of a screen still being drawn would fail the return for good, and the only move left would be a tap that leaves the step's screen. Superseded by CQ-AS99.
  - The other way: run the check once, on the first observe after each return tap, with no wait.
- **`CQ-AS80` The `return_failed` cause belongs to the detour's word while `ask_due` is set for it, comes first in the cause table, and ends once its ask is answered and its resume check passes, which closes the failed return** (AC-AS6.9, AC-AS6.13, `CQ-AS89`). Why: the cause table takes the first row that holds, and a past event that stayed true would give the word the same two-answer form every time. A cause tied to no word would give that form to every later ask. An `ask_due` that another event set before the return failed gives the word `return_failed` while the return is open, so the agent asks at once with no act; it stays set after the failed return closes, and the word is asked again under its own cause. Superseded by CQ-AS100.
  - The other way: the cause holds for good, and the word gets that form every time.
- **`CQ-AS81` A failed return asks at once when `ask_due` is already set for its word, and otherwise only when a later act is called** (AC-AS4.2, AC-AS6.1, AC-AS1.6). Why: code cannot know during the walk whether an act is left, and a word already due needs no act to be refused. Superseded by CQ-AS100.
  - The other way: the up-front "no act is left" test and the `return_check: not_needed` value, which this replaces.
- **`CQ-AS82` A conflicting word has no answer that says the step taps none of its rows** (§8, AC-AS7.7). Why: each answer on the form binds a row or stops the run, and a word the test both bans and names needs a person's reading of the prose.
  - The other way: add that answer to the form.
- **`CQ-AS83` No answer by the person overrides a failed resume check or return check** (§8, AC-AS6.11, AC-AS6.13). Why: a step authored on a screen that code could not confirm may never be reached at replay.
  - The other way: an answer "the screen is right, go on", recorded and raised in the review.
  - A second other way: re-serve the ask's form after `resume_blocked: screen_mismatch` with only "back" and "stop", so a screen that cannot match can end `attempted_and_failed` with `ask_stopped`.
- **`CQ-AS84` A `stay` tap with no declared check is judged by the tapped row's value, and `expected_count` is no stay check** (AC-AS2.5, AC-AS2.6). Why: a tap on a switch, a checkbox or a stepper changes neither the screen's rows nor any row a query can name. Without this check its word could never lock, by a trial or by a person's answer, and each failed try would still flip it. The signed count check reads only the step's own observe, so it confirms nothing on the judging observe.
  - The other way: keep `stay_unchecked` for every `stay` trial with no declared check. A test that taps a switch whose word is unsettled then cannot be authored.
- **`CQ-AS85` After a last step that never leaves its screen, an unsettled word of the Expected block is asked late** (§2, AC-AS6.5, AC-AS10.2, §8). Why: code cannot know during the walk that a step's acts are over, so no observe can be named the arrival observe, and a `shown` lock written on an earlier screen would cover the word before the real arrival. The late form does not say the app has moved on when the cited observe is the latest one and the screen is unchanged.
  - The other way: take the latest observe after that step's last act as the arrival observe for the Expected block's words, so that a word several rows show locks `shown` with no ask.
- **`CQ-AS86` A helper act inside a detour is a detour** (§2, AC-AS1.1, AC-AS8.3, AC-AS8.8; amends AC-IB5.2 and C3's alert clause, §3.1). Why: replay does not perform the tap that raised the alert, so a dismissal kept as a helper step would miss on every replay. This departs from `CQ-AS22`'s answer, which said AC-IB5.2 is unchanged.
  - The other way: keep it as a helper step, and name the replay miss as a residual.
- **`CQ-AS87` The act that carries out a person's answer to an alert or sheet ask is a helper act** (`helper: unplanned_screen`; AC-AS1.1, AC-AS14.1, AC-AS14.3). Why: the test does not name the alert, so the act carries out no prose step. With a `prose_ref` its step would be a main step and enter the fingerprint, against `CQ-AS27`. Its plan step raises R2, beside the ask's R3. Two cases differ: inside a detour the act is a detour with no plan step, and an answer whose row is a candidate of an own word of the walk's current step, with no trial or probe awaiting judgment, no `return_pending` and no open failed return, is that step's act, with its `prose_ref`. Why that narrow: the act then carries out the step the walk is on, on the screen it was chosen from, and an act in a judging window or a return would be judged as the wrong act (AC-AS4.5(g)). The act takes a fresh `step_index`, which the ask and its cited observe carry (AC-AS1.1(f)). Superseded by CQ-AS111.
  - The other way: the act names the prose step it interrupts, and its step is a main step.
  - A second other way: any answer row that is a candidate of an own word of any prose step makes the act that step's act.
- **`CQ-AS89` A failed return stays open until its own ask's resume check passes** (§2, AC-AS4.2(h), AC-AS6.1, AC-AS6.13, AC-AS6.14). While it is open, a `prose_ref` act or a probe is refused. A refusal with `ask_first`, `trial_cap` or `probe_limit` sets `ask_due` for the detour's word; one for an earlier cause sets nothing, and the next such act is refused `ask_first`. When `ask_due` is already set for the word, the agent asks at once. The ask cites the observe the detour started from. Why: a run that went on from the wrong screen would author steps that replay never reaches, and the person needs the right screen in the picture to put the device back. Superseded by CQ-AS100.
  - The other way: `CQ-AS80` as it stood: the cause holds only after an `ask_first` refusal, and the ask may cite any observe.
- **`CQ-AS90` A conflicting word is asked on a screen that shows its candidate, or on its step's arrival screen** (AC-AS1.4). An act of the step is refused `ask_first` only when its row is a candidate of the word; a conflicting arrival word sets `ask_due` on its step's arrival observe, whether or not a row shows it, and is never probed. Why: an act of the step on another row must be let through, or the step can never reach the word's screen; an arrival word is asked on the screen it should be on (D2), not late; and a probe would read a warning word's screen with no person's answer (D4). Superseded by CQ-AS110.
  - The other way: ask at the step's first act, as `CQ-AS67` said, and let the person answer from a screen that lacks the word.
  - A second other way: leave a conflicting arrival word to C2 at `finalize`, so it ends in a late ask, and let a probe read it.
- **`CQ-AS91` A rejected lock that the memory would never hold writes no `rejected` line** (AC-AS9.6, AC-AS9.2(f), §3.1 AC-IB6.2, §8). This departs from `CQ-AS30`'s answer, which writes every named row as rejected.
  - (a) Probe and `shown` locks. Why: a rejection does not say the row is wrong to tap: a probe is evidence only, and a `shown` lock names no single row (AC-AS9.5(c)).
  - The other way to (a): write the line, so a later trial of the same word on that row is refused `memory_rejected`.
  - (b) Fragile locks. Here two answers clash: `CQ-AS26` says never write the item, and `CQ-AS30` says remember it as wrong. The spec keeps `CQ-AS26`. So the next run may try the same row, and the review shows no earlier rejection. A row unique only on the fragile rung is also never a memory hit, so an older `kept` record of it is not tried first (AC-AS9.2(f)).
  - The other way to (b): write the `rejected` line only, which ranks the row last and never as kept, and which departs from `CQ-AS26`.
- **`CQ-AS92` No decision for a word that is locked, or for an own word of a step the walk has not reached** (§2, AC-AS6.2; amends AC-IB2.3, §3.1). Why: a locked word is resolved (AC-AS2.13), and a later step's own word has no screen yet to ask on. The walk has reached a step once each earlier step is passed (§2), so a step that holds only typed or don't-tap words, or that a refusal record already passed, does not hold the walk back. A `return_failed` decision is the exception for a locked word: it binds nothing (AC-AS6.13; superseded by CQ-AS100, under which the device ask holds no word lock). A word that is `ask_due`, or that an `uncertain_step` record names, may always be asked. This departs from `CQ-AS52`, under which every such ask was served as `agent_choice`.
  - The other way: accept such a decision as `agent_choice`, as signed AC-IB2.3 lets the agent ask at any step.
- **`CQ-AS93` A prose step and word that end with no lock show their failed trials in one R2** (AC-AS8.3; amends AC-IB6.1 R2 and so AC-IB6.5, §3.1). Why: with no lock to sit under, a failed trial's taps would reach no reviewer. A run whose only trigger is this R2 ends `awaiting_review`, where signed AC-IB6.5 would seal it with no review.
  - The other way: no item, as `CQ-AS42` counts without this exception, so a failed tap on a word with no lock goes unseen. The corrections brief's count (one R2 per failed trial) is `CQ-AS42`'s other way.
- **`CQ-AS94` The arm C policy rows are re-read for the decision form** (§3.1 AC-IB4.6). Why: the gate binds an answer to an exact input, and AC-AS6.10 and the decision form change which input that is and which answers the form offers. The gate's code changes in the four places the §3.1 row names, a deny for `return_first` among them. The owner re-approves these rows before arm C code for AC-AS6.10, AC-AS6.14(a), AC-AS10.1's `ask` or AC-AS10.6 is written (signed AC-IB4.6).
  - The other way: keep the approved rows. The decision-form ask is then not allowed in arm C, and the gate allows an identical re-ask after progress, which AC-AS6.10 forbids.
- **`CQ-AS95` A lock that code writes clears `ask_due` for its word** (§2, AC-AS1.7(c), AC-AS6.1(a), AC-AS6.13(h)). A `trial`, `probe` or `shown` lock clears it, unless AC-AS4.2(h) set it and its failed return is still open. Why: a word that code has resolved has nothing left to ask, and an `ask_due` left set would refuse every act with `ask_first` while AC-AS6.2 refuses an ask about a locked word, so the run could neither act nor ask. Superseded by CQ-AS105.
  - The other way: AC-AS1.7 skips a word whose `ask_due` is set, and the word is asked.
- **`CQ-AS96` C2 pools a split prose step's plan steps** (§3.1 AC-IB2.1 C2, AC-AS8.2). When several plan steps name prose step N, a named target of N that exactly one row meets on the C2 observe of any one of them is covered for all of them, unless it is a conflicting word. Why: a word the step acts on in one plan step is not on the screen of the others, so each plan step alone would fail C2 for a word the walk did settle. This departs from signed C2, which checks each plan step on its own observe.
  - The other way: check each plan step on its own observe, as signed, and let such a word end in a late ask.
- **`CQ-AS97` C2 reads a named target on the observe its kind names, not on the plan's `on`** (§2, §3.1 AC-IB2.1 C2, AC-AS8.2). Why: code splits own words from arrival words before the first model call (`CQ-AS1`). Trials, probes, `arrival_pending` and `shown` locks all run on that split, so a plan that read the word on the other screen could pass or fail C2 on a screen the walk never judged it on. This departs from signed AC-IB2.1, which reads the observe the plan names.
  - The other way: keep the agent's `prose_targets[].on`, as signed AC-IB2.1 allowed, and accept that C2 may read a word on a different observe from the one its trials and locks were judged on.
- **`CQ-AS98` A `text` stay check compares the typed row's value with the word-table target, or else checks that the value changed** (AC-AS2.6(b), AC-AS2.11). Why: code never records or compares the typed text itself (AC-OA3.5), so the only text it can hold is a quoted value of the word table, which `typed_word` names. Without `typed_word`, the check is the same as for `text_env`.
  - The other way: the helper keeps the typed text in memory for the one check and never writes it, so every `text` check can be by content.
- **The wide clause rule** is `CQ-AS18`'s, above: the clause is found by its opening words only, so a negated sentence that is not a ban is caught too.
  - The other way: a narrower rule. It is not taken, because a missed ban is the worse error.

- **`CQ-AS99` One return tap per detour, then a rebuild, then a device ask** (AC-AS4.1, AC-AS4.2, AC-AS4.4; the model's `return_check`). Why: the rebuild restores the step's screen when one tap does not, and the model's search finds no dead end with this rule.
  - The other way: two return taps and a second observe before the rebuild, as `CQ-AS19` and `CQ-AS79` said.
- **`CQ-AS100` A failed rebuild sets `ask_due` for the device at once, with cause `device_off_path` and the answers back or stop; acts and probes are refused `device_off_path`** (§2, AC-AS4.2, AC-AS6.13). Why: a walk that goes on from a screen code could not confirm authors steps that replay never reaches, and only the person can put the device back.
  - The other way: a failed return that opens an ask only at the next act, as `CQ-AS73`, `CQ-AS80`, `CQ-AS81` and `CQ-AS89` said.
- **`CQ-AS101` The agent cannot withdraw its own `leave` lock; the person does, with the `wrong_tap` answer** (AC-AS2.7, Table R5; retires AC-AS4.3). On a decision for that step's arrival word, the lock becomes a failed trial, the act a detour, `off_path` is set, and the step's arrival words are reset, probes and note included. Why: code cannot tell a wrong leave from a right one, and the person, who sees the device, can.
  - The other way: the agent's return of AC-AS4.3 that withdraws the lock, as `CQ-AS39` said.
- **`CQ-AS102` Every act, probe, return, dismiss, ask and finalize needs an observe after the latest act (`stale_observe`)** (§2, AC-AS1.8, AC-AS8.8). Why: a call chosen from a screen read before the latest act may name a row that act removed, whatever the two `step_index` values are.
  - The other way: the `step_index` match of `CQ-AS77` (b).
- **`CQ-AS103` An `uncertain_step` refusal at `finalize` sets no latch** (AC-AS6.5). Its record names the open words; the agent may ask about them in a late ask, and those decisions offer `go_on`. Why: after `finalize` no act is left for a latch to refuse.
  - The other way: `uncertain_step` sets `ask_due` for each word it names.
- **`CQ-AS104` New answer `go_on` for a decision whose word has no `ask_due`** (Table R5, AC-AS6.6). Why: an ask the agent chose to open, or a late ask, can be about a word that needs nothing, and every other answer binds, retries or stops.
  - The other way: no such answer; the person picks a row or stops.
- **`CQ-AS105` `ask_due` is cleared only by an answer, and code never writes a lock for a word whose `ask_due` is set** (§2, AC-AS6.1). Why: a code lock that cleared a due word would settle it behind the person's back while an ask about it may be open.
  - The other way: a `trial`, `probe` or `shown` lock clears `ask_due`, as `CQ-AS95` said.
- **`CQ-AS106` A failed probe sets `ask_due` only when the word has no probe left; a `note` answer grants one more probe** (AC-AS3.3, Table R5). Why: after a note the agent may probe again, so the ask waits until no probe is left.
  - The other way: every failed probe sets `ask_due`, and the note is not offered after one.
- **`CQ-AS107` New refusal `probe_repeat`: a row already probed for the word** (AC-AS3.2, Table R1). Why: a second probe on the same row reads the same screen and spends the note's extra probe for nothing.
  - The other way: allow it, and leave it to the prompt.
- **`CQ-AS108` New refusal `step_done`** (AC-AS1.3, Table R1). The act's step has every own word covered, and the row is a candidate of an uncovered own word of a later step (a word two steps use). Why: such an act carries out the later step, and naming the done step would lock nothing for the word it taps.
  - The other way: let the act through as a step's act that is not a trial.
- **`CQ-AS109` A `note` on an own word whose every candidate failed lets each be tried once more, and raises its cap by one** (§2 `TRIAL_CAP`, AC-AS2.2, AC-AS2.9, AC-AS2.10, Table R5). The note clears the word's failed trials, so `TRIAL_CAP` and `trial_repeat` count only failed trials since that note. Why: the person's note is new evidence, and without a fresh try it would change nothing; the note is now offered for `trial_cap` and `all_failed` too.
  - The other way: the note retries only untried rows, and is not offered when every row failed.
- **`CQ-AS110` A conflicting arrival word is asked when its arrival observe or a probe shows a row of it; with no row, it is `arrival_pending` and gets one probe as any arrival word does** (AC-AS1.2, AC-AS3.3). Why: an ask about a word no row shows has nothing to pick, and the probe only reads a screen; code still never locks the word.
  - The other way: always ask on arrival and never probe, as `CQ-AS90` said.
- **`CQ-AS111` The act that answers an alert the test does not name is always a helper act (`unplanned_screen`)** (AC-AS1.1, AC-AS14.1, AC-AS14.3). Why: an alert the test does not name is no step of it, and the narrow case where the act became a step's act needed a judging window and return state to be checked.
  - The other way: the `CQ-AS87` refinement, where an answer on a candidate of the current step's own word is that step's act.
- **`CQ-AS112` A refusal's next move depends on the state** (AC-AS1.6; the rule under Table R1). It is observe first (no fresh observe, or an unjudged act), then return or observe while a detour is open, then ask while `ask_due` is set, and only then the cause's own move. Why: a move by cause alone could name a call that the next refusal would refuse.
  - The other way: one fixed next move per cause, as AC-AS1.6's earlier table gave.
- **`CQ-AS113` `judge_pending` replaces the judging window of AC-AS4.5(g)** (§2, AC-AS1.9, AC-AS6.14). Acts and probes are refused only while an alert the test does not name keeps a trial or a probe unjudged. Why: with `stale_observe`, an act cannot follow another before an observe, so the window only matters while an alert is up.
  - The other way: the window refusal from each act to its judging observe, as `CQ-AS88` said.
- **`CQ-AS114` The return check compares the set of row identities with the detour's start observe only; no anchor** (§2, AC-AS4.1). Why: during the walk no plan names an anchor, so the anchor case was never reached, and it made the check depend on which step opened the screen.
  - The other way: the arrival anchor first, then the row set, as `CQ-AS40` and §2 said.
- **`CQ-AS115` A trial on an untappable candidate is refused `untappable` before any gesture, with a refusal record** (AC-AS2.12, Table R1 row 19; amends the use of AC-OA4.4, §3.2). Why: the helper knows the candidate has no unique rung before acting, so there is nothing to try.
  - The other way: perform the act and let AC-OA4.4 refuse it with an act row whose `committed` is false.
- **`CQ-AS116` The refusal order is Table R1's** (AC-AS1.6). It puts `dont_tap` before `ask_first`, and `ask_first` refuses only acts and probes, never `stamp` or `finalize`. Why: the order is the model's, and the search checks it; an avoided row is wrong whatever is due.
  - The other way: the order AC-AS1.6(e) gave before this revision (`CQ-AS67`).
- **`CQ-AS117` A late ask is not exempt from `return_first`** (AC-AS6.14, Table R2). Why: the model refuses every ask while a detour is open and the device is not lost; a late ask is answered on the screen the walk should be on.
  - The other way: exempt a late ask after `finalize`, as AC-AS6.14 said before.
- **`CQ-AS118` A device ask's decision names the detour's word, and its form shows the detour's start screenshot** (AC-AS6.2(d), AC-AS6.13; the AC-IB2.3 row of §3.1). Why: the person puts the device back on the screen the detour started from, so that is the screen to show. The model does not decide this: its ask cites the current observe.
  - The other way: show the current screen, as other asks do (but see `CQ-AS121`).
- **`CQ-AS119` A `wrong_tap` answer is recorded on the `ask_answer` record as `lock_withdrawn`** (§2 Step's act, AC-AS1.5). Why: the withdrawal is the answer's effect, so it belongs on the answer's record.
  - The other way: a separate record line for the withdrawn lock.
- **`CQ-AS120` A dismissal on an avoided row is refused `dont_tap`, and its next move is an ask on the signed form, where the person answers the alert** (AC-AS2.1, Table R1 row 6). Why: the search found that an alert whose only button is avoided left the run with no move.
  - The other way: let the dismissal through, and let the review catch it (R2).
- **`CQ-AS121` A probe that finds a conflicting word sets `ask_due` (cause `conflicting`) and leaves like any probe; the run returns as usual, and the ask shows the probe's judging observe for that word** (AC-AS3.3(b), AC-AS6.2(f), AC-AS6.4, AC-AS7.5; `observe` and `offered` in the model). Why: the word's rows are on the screen the probe opened, and the run must close the detour before it asks; the form then lists those rows, not the current screen's.
  - The other way: ask on the probe's screen before returning, which Table R2 refuses `return_first`.

**Amendments of 2026-12-13, approved by the owner ("Approve both")**

- **`CQ-AS122` The resume check names a row only when one row carries the name, and an arrival anchor comes only from an accepted stamp** (§3.1, the AC-IB4.2 row). Why: a resume was blocked on a screen that had not moved. The row it looked for was named by a plan the stamp had refused, and two rows carried the name. On the 20 recorded resumes the rule keeps the 17 that matched, passes the 2 that were wrongly blocked, and stops 1 that had passed on a screen that had moved.
  - The cost: the row set is the stricter check. A screen whose rows change on their own blocks or rebuilds more often (§8).
- **`CQ-AS123` A step's act that says it stays and whose tapped row is gone is taken back** (§2 Failed step act, AC-AS1.5, AC-AS2.15, AC-AS4.1, AC-AS8.3). Why: such a tap opened another screen in a step that names no word. It was no trial, so nothing marked it failed and nothing could take it back. The test is the settle outcome, not "the screen changed": all 25 recorded acts that say they stay change some row identity, and only the wrong tap settled `departed`.
  - Written while building it, for the owner to see: (1) a device ask must name its detour's word (AC-AS6.2(d)), and this act was for none, so the word is the prose step N and the text `step N`; (2) the sentence of Table R1's row 4 names the failed step act too. What the row refuses does not change; (3) the prompt, the skill and the `ask` tool's description say all this to the agent, so AC-AS10.2(n) names the failed step act.

**Mechanical decisions**

- **`CQ-AS32` A typed word is covered** (AC-AS2.11). Why: a quoted value to type is not an item on the screen, so there is nothing to try or ask.
- **`CQ-AS34` One line per call, with results on the judging observe's line** (AC-AS1.5). Why: the app accepts at most one appended line per call, and a result is known only on the next observe.
- **`CQ-AS35` A refusal is a refusal record with a next move** (AC-AS1.6, AC-AS10.5). Why: as built, a refusal is an act row and a strike, and the app's fixed advice says to try another candidate even when the rule is to ask.
- **`CQ-AS36` A try is judged by whether the screen changed** (§2, AC-AS2.6). Why: as built, the settle outcome follows the tapped locator, not the screen. A new screen that shows a row the same locator finds settles `present`. The test names an alert or sheet when a named target matches its name or label; the draft said "the plan", and no plan exists during the walk.
- **`CQ-AS37` No settle outcome is no result** (AC-AS2.6). Why: such an act is already an uncommitted act and a strike. A second way to judge it adds nothing.
- **`CQ-AS38` A detour never fails C3** (AC-AS8.8). Why: as built, C3 fails on a probe, so a run that probed could never pass `finalize`.
- **`CQ-AS40` The return check needs a row the detour's screen lacks** (§2). Why: the probed row can show on both screens. Superseded by CQ-AS114.
- **`CQ-AS41` Keyboard rows are candidates** (§2). Why: hiding them in code would hide a real choice. Their kind lets the agent rank them.
- **`CQ-AS43` Only a person's lock confirms the terminal anchor** (AC-AS8.9). Why: AC-IB1.7 says so, and a probe lock is the agent's finding.
- **`CQ-AS44` The memory's key and what it never holds** (AC-AS9.5). Why: a remembered row must work again, so a narrower key such as device class buys nothing. The rejected-line case is `CQ-AS91`.
- **`CQ-AS45` A rejected row is refused while another candidate is untried, except for a verbatim `instruction` or a row a person chose** (AC-AS9.6, AC-AS2.3, AC-AS6.6). Why: "ranked last" needs a code check, as `memory_first` is one. An explicit instruction outranks the memory (`CQ-AS7`), and the memory must not refuse the row a person chose. The review shows the earlier rejection beside such a lock.
- **`CQ-AS48` The start record's files, `prose_changed` and `start_record_unavailable`** (AC-AS12). Why: the word table must come from the same bytes the run is sealed with.
- **`CQ-AS50` The fingerprint's fields and its null reasons** (AC-AS13.2, AC-AS13.7). Why: a field is in only when it changes what replay does or checks, and a locator that is a position cannot say two runs are the same.
- **`CQ-AS53` `prose_ref_mismatch` at stamp, and the `dont_tap` check at `finalize`** (AC-AS8.4, AC-AS8.5). Why: a lock keyed by prose step is safe only when the plan step names the prose step its act named. The stamp check is membership, because a plan step's `prose_ref` is a list.
- **`CQ-AS54` What counts toward `TRIAL_CAP`** (AC-AS2.9, AC-AS6.6). Why: only a performed gesture is a try, and a person's answer must not be refused by a rule about the agent's guesses.
- **`CQ-AS55` The fragile rung is the position-only rung, and scroll and `vision_crop` are left out** (§2, AC-AS8.7). Why: a scroll names a whole list, not one item, and replay always misses a `vision_crop`. Amended 2026-12-13: replay used to miss a scroll too, and now makes it (AC-OA5.6).
- **`CQ-AS56` A probe carries a confidence** (AC-AS3.4). Why: a probe is a guess too, and the owner's rule is to ask below 0.6.
- **`CQ-AS59` A detour is named by `act_line`, and `stamp` drops detours before its index checks** (§2, AC-AS1.5, AC-AS8.8; amends AC-SA1.1, AC-NS2.1 and AC-IB4.2). Why: act rows have no id, a failed trial is known only from a later observe line, and signed AC-SA1.1 refuses any committed act without a plan step. A retry carries its step's `step_index`.
- **`CQ-AS63` An ask names its observe and its lowest step at the top level, and an answer serves one ask** (AC-AS6.2, AC-AS6.10, AC-AS10.1). Why: as built, the runner and `ask-open` need a top-level `step_index`, the row check needs the observe, and an ask is found by the hash of its input.
- **`CQ-AS64` A listed phrase is checked as signed and settled only by a late ask** (§2, AC-AS6.5, AC-AS8.2). Why: the signed spec lets the agent add phrases and C2 checks them, but the word table is fixed before the first model call, so they cannot be tried.
- **`CQ-AS65` An act names one prose step, the one it carries out, even when its row also matches a word of another prose step; a step's arrival words are checked on its latest arrival observe; the Expected block's words fall due with the last numbered prose step and lock under `E`** (§2, AC-AS1.2, AC-AS3.3, AC-AS8.4, AC-AS8.5, AC-AS10.1). Why: a plan step's `prose_ref` is a list, the Expected block has no act, and one prose step can need several acts. `arrival_pending` refuses only acts of a later prose step, so a step's own second act, a dismissal and a slow screen do not deadlock, and a later observe that shows the word once clears it.
- **`CQ-AS67` The order of refusal checks, and `ask_due` as a latch set by events** (§2, AC-AS1.4, AC-AS1.6, AC-AS2.9, AC-AS6.1). Why: one act can meet several refusal rules, and a test must know the one reason to expect. A condition that stays true must not set `ask_due` again after the person answered. The cap sets `ask_due` at the refused trial. A conflicting word is asked at its step's first act on a candidate of it, or, for an arrival word, on its step's arrival observe (`CQ-AS90`), because `observe` takes no step, so an act's `prose_ref`, or the arrival observe that follows it, is the first point where code knows the step has begun. Superseded by CQ-AS110, for a conflicting arrival word. The order itself is superseded by CQ-AS116.
- **`CQ-AS68` The return is recorded and enforced: `return_check` and `rebuild` on the observe's line, `return_limit`, `return_pending` and `return_first`** (§2, AC-AS1.5, AC-AS4.1, AC-AS4.2, AC-AS4.4, AC-AS4.5, AC-AS6.1, AC-AS6.14). Why: the app accepts one line per call, as built only `resume` can rebuild, and a limit with no refusal cannot be tested. A detour is never replayed, so a step authored on a detour's screen could never be reached at replay. The ask must open on the screen the problem is on, so a return tap is accepted while `ask_due` is set, and an ask waits for the return. The return tap of AC-AS4.3 sets `return_pending` too, and a return tap with no open detour is refused `return_limit`. A refused ask is returned to the model and ends nothing (AC-AS10.6), because a refusal is a move the agent can put right. Superseded by CQ-AS99 and CQ-AS113.
- **`CQ-AS69` The result values, the code-derived rank, a required `reason`, and the stay check for typed text** (AC-AS1.5, AC-AS2.6, AC-AS2.7, AC-AS10.1). Why: a test must name the value it reads; the rank follows from the memory hit and the quoted instruction, so the agent need not state it; the review relies on the recorded reason; and as built nothing checks that typed text arrived.
- **`CQ-AS75` `trial_repeat` bars a candidate by row identity and position** (§2, AC-AS2.2). Why: `CQ-AS29` says each matching item is tried once, and two items can share a type, name and label.
- **`CQ-AS88` An act is judged before the next one** (AC-AS4.5(g)). From a probe's or a trial's act until its judging observe, an act with `prose_ref` and a probe are refused `return_pending`, and an ask on the decision form is refused `return_first` (AC-AS6.14). Why: one observe must judge one act, or a lock and a failed trial could be given to the wrong act. Superseded by CQ-AS113.
  - The other way: leave it to the prompt, and accept that one observe may judge two acts.

## 10. Review-pack closure, 2026-12-10

| Item | Closed by |
|---|---|
| `OF-AS1` generic framing | §1, §2, §5 and AC-AS11.1 are stated for any app and test. Seed 8 moved to §11. |
| G1 check vs probe rule | `CQ-AS14`: the check is a probe under AC-IB5.4, unchanged (AC-AS3.2). |
| G2 C3 and helper steps | Probes stay out of the plan (AC-AS3.2). C3 is amended, so a detour in a step's span does not fail it (§3.1, AC-AS8.8). |
| G3 the tap-back anchor | No replayed tap-back step exists (AC-AS3.2). Return is by return check (AC-AS4). |
| G4 one check, a failed back | One probe per arrival word per step (AC-AS3.1). A lock stands if the return fails (AC-AS3.3). |
| G5 don't-tap vs rank | Avoided rows are never candidates; a refusal isn't a trial (AC-AS2.1). |
| G6 optional `prose_ref` | Every act names its step or helper role (AC-AS1.1). |
| G7 clause boundary, both clauses, meant control | Clause rule and conflicting words (§2, AC-AS1.4). The meant control is a residual (§8). |
| G8 word order | AC-AS1.3 and `arrival_pending` (AC-AS1.2). |
| G9 order, instruction, score not enforced | `memory_first` with a verbatim `instruction` (AC-AS2.3), and `confidence` (AC-AS2.4). |
| G10 recovery vs rebuild | One return tap, the return check, one rebuild, then a device ask (AC-AS4.1, AC-AS4.2, AC-AS4.4, AC-AS6.13). |
| G11 trial cap | `trial_repeat` by candidate (row identity and position) across the run (AC-AS2.2), and `TRIAL_CAP` (AC-AS2.9). |
| G12 `expect`, outcomes, stay checks | AC-AS2.5 and AC-AS2.6. A wrong `expect` is a residual. |
| G13 an alert after a trial | Result `alert`, handled by AC-IB5.1 or AC-IB5.2 (AC-AS2.6). |
| G14 a stale screenshot | Source, screenshot, source capture (AC-AS10.3). A changed screen at open is served late (AC-AS6.4). |
| G15 marker failure | AC-AS7.2. |
| G16 device lost | AC-AS5, AC-AS10.7. |
| G17 `ask_due` for every blocked case | AC-AS6.1. |
| G18 unsure, missing words | A low score refuses before the gesture (AC-AS2.4). A missing due word is `ask_shape` (AC-AS6.2). |
| G19 who opens a late ask | `finalize` refuses only; the agent asks (AC-AS6.5). |
| G20 acting on a late answer | A late answer at `finalize` only locks (AC-AS6.5). A late answer for a step with no act is acted on only after the resume check (AC-AS6.6, AC-AS6.11). |
| G21 `binding_ref`, `step_index` | Per-decision `step_index` and `prose_ref` (AC-AS6.2); `binding_unconfirmed` amended for the decision form, and kept as signed for the signed form (AC-AS8.1). |
| G22 stop across steps | AC-AS6.7. |
| G23 a control not listed, equal texts | Typed screen text and a note retry (AC-AS6.6, AC-AS7.7). One line per row, with position hints (AC-AS7.6). |
| G24 closed kind list | Fallback kind from the element type (§2). |
| G25 memory details | AC-AS9.1 to AC-AS9.6, and §2's normalised word and row identity. |
| G26 a stale row that works | R3 review before any write (AC-AS8.3, AC-AS9.3). |

## 11. Validation example: AA60, seed 8

AA60 runs seed 8, a login test for the WordPress iOS app against a local self-hosted site. It is the first live check of this spec, not its definition.

**What attempts 3 and 4 showed (2026-12-09):**
- **Late asks.** Both runs did every step first, and asked only after `finalize` refused `uncertain_step`.
- **Three pauses for one step.** Attempt 4 paused three times for step 6, "Tap "Continue" to sign in. Do not tap "Log In": on this screen it goes back to the site-address screen", and for the Expected line, "shows the My Site screen".
- **Noisy forms.** Each form listed 50 to 52 rows.
- **One binding per step.** The run ended `no_progress`, because step 6 needed three bindings and a plan step carries one.

**What the code floor names (checked on the prose, 2026-12-10):**
- Step 6 names "Continue" and "Log In". The Expected block names "My Site". Steps 1 to 5 name nothing.
- The test holds no conditional step. 7 of the 10 UI tests under `corpora/wordpress-ios-agent-tests` hold one (§7, `CQ-AS31`).

**What the recorded screens show (checked on the recordings, 2026-12-10):**
- **The step-6 screen.** Two rows match "Continue": the page's button and a key inside the keyboard. Three rows match "Log In": the navigation bar, the back button and the title. All three are avoided rows.
- **The signed-in screen.** No row matches "My Site".
- **The Posts screen.** Recordings from five other run folders on the same build show exactly one "My Site" row there, a button. Those are profile-login runs, not a fresh self-hosted login.
- **Why the settle outcome is not enough.** The Posts screen also shows a text "Posts". As built, the tap on "Posts" therefore settles `present`, and the probed row alone cannot prove the return. This is why a probe is judged on its judging observe (AC-AS3.3), and why the return check needs a row the detour's screen lacks (§2).
- **What the agent did.** In attempts 3 and 4, the agent never proposed "Posts".

**What this spec expects on the next attempt:**
- **Step 3's tap names 3.** Its row also reads "Continue", but that word belongs to step 6, so the act is not a trial and writes no lock (AC-AS10.1).
- **"Continue":** two candidates. The agent ranks the page's button first, with a confidence of 0.6 or more. The next observe shows a changed screen, and the word locks with source `trial`.
- **"Log In":** a don't-tap word. Its three rows are avoided rows, never tried or asked.
- **"My Site":** an arrival word of the Expected block with no candidate, so `arrival_pending` is set under prose step `E` on step 6's arrival observe. The agent may probe through a row that opens a pushed screen, here "Posts", with a confidence of 0.6 or more. The probe finds the one "My Site" row, the word locks under `E` with source `probe`, and `off_path` is set. One return tap brings the signed-in screen back, and the next observe's return check clears it. If it does not, that observe tries a rebuild, which cannot run here (below), so the device's `ask_due` is set and the run asks the person to put the device back (AC-AS4.2, AC-AS6.13), even though no act follows.
- **A wrong "Continue" tap.** The agent cannot withdraw the "Continue" lock itself. If the probe fails and no probe is left, the ask for "My Site" (cause `probe_failed`) also offers `wrong_tap`, because step 6's last leave act holds a `trial` lock. That answer makes the "Continue" tap a failed trial and a detour, sets `off_path`, and leaves the keyboard's "Continue" key to try (Table R5), once the person has answered `back` to the device ask that follows (below). A `wrong_tap` is recorded under DR-AS2.
- **The plan.** The last plan step carries `prose_ref` `[6, "E"]` and its act names 6, so AC-AS8.4 passes.
- **Asks:** zero, if the agent probes that way with a confidence of 0.6 or more on both acts. Otherwise the ask holds a decision with no pick for "My Site", with no rows (Tables R4, R5):
  - answered by typed screen text, stop, or `go_on` (when the agent asked before any `ask_due` was set), it is the one ask;
  - answered with the note, it grants a second probe, and a second probe that fails leads to a second ask;
  - answered `wrong_tap`, it almost certainly leads to a device ask: the one return tap rarely crosses the login, and no rebuild can run, because steps 2 and 4 type literal text (AC-AS4.2(b), AC-AS6.12). The keyboard's "Continue" key is tried only after the person answers that ask `back`.
- **An ask in this example cannot rebuild.** Steps 2 and 4 type literal text (AC-AS6.12). The person leaves the app on the asked screen, or brings it back before the run resumes. The ask path therefore needs the asked screen to show the same rows at resume as on the cited observe (AC-AS6.11). A failed return check cannot rebuild either, so it asks at once (AC-AS4.2(b)). A signed-in screen whose rows change on their own keeps the run paused (§8).
- **Review items:** R3 for "Continue", R3 for "My Site", one R2 for the probe with its return tap, and R4 for the terminal anchor, which a probe lock does not confirm (AC-AS8.9).
- **Person touchpoints:** the Glance; zero asks or one, and two when a note's second probe fails or a `wrong_tap` answer leads to a device ask (Asks, above); and one review.
- **Setup actions, listed apart:** the app is signed out, and the login profile is cleared after provision.

**A no-device fixture, for the plan.** Attempt 4's recorded screens, plus a Posts screen from `run-20261205-150333` (`sources/observe-0007.xml`), kept outside Git. It proves the helper's logic. It does not prove the live Posts screen after a fresh login.

**Open items that stay open:**
- the model for the next run: "Opus 4.8" has no known model id;
- the app is signed in on the simulator;
- the owner's eval label.

DR-AS1 to DR-AS7 are measured on it.

## 12. Proof of concept, 2026-12-09

Before SPEC-OK, the owner asked for a live proof of concept "so that we can crystalize the experience with itermations". It was a throwaway form server, with nothing in Git, serving two seed-8 forms:
- a live signed-in screen, with a real screenshot and code-drawn markers;
- attempt 4's password screen, drawn from its saved layout.

Its files are in `~/Documents/LDATm-subjects/poc/ask-on-screen/`. It bound nothing. The owner approved it with "Looks right, go on". It led to:
- reasoning that names items by screen text (AC-AS7.6);
- text-less items described by their content (AC-AS7.1);
- kinds from containers (§2);
- a "what happens next" line that follows the pick (AC-AS7.4), and choices that point at the picture (AC-AS7.5);
- the probe (AC-AS3).

The drawn password screen was a stand-in that AC-AS7.2 now forbids.

## 13. How the walkthrough proposal maps to this spec

The owner's walkthrough proposal has twelve elements. Each is adopted, adapted, deferred or not taken.

| Element | Outcome | How, or why |
|---|---|---|
| **E1** Start up: a run folder; save the draft input unchanged before any decision; confirm device, app version and environment with the human. | Adopted | The run folder exists already. The start record saves the prose unchanged before the first model call (AC-AS12.4). The forms show the word table derived from it (AC-AS12.6). Device, build and environment are confirmed at the intake's Glance, which this spec does not change. |
| **E2** Walk the app once, screen by screen: capture the UI tree and a screenshot. | Adopted | Every observe saves the page source and a screenshot (AC-AS10.3). The walk follows the test's steps (AC-AS1.3). |
| **E3** Classify each screen: main flow, setup or conditional, unclear (ask; do not guess). | Adapted | Code classifies steps, not screens, from the run's records: main steps, setup rows, and helper rows that are `pending`, `may appear` or `required` (AC-AS13.6). An alert or sheet whose actions change app state asks (AC-AS14.3). A step the test itself makes conditional is a non-goal (`CQ-AS31`). |
| **E4** Resolve main-flow steps: exactly one element per logical target; stable locators first; record hints; check each expected value against the screen. | Adapted | Exactly one match is C2, unchanged. When there is not exactly one, the run tries the likeliest item, by the owner's try-first decision, and code confirms it (AC-AS2). Stable rungs come first, as signed. A position-only locator is used and flagged (`CQ-AS26`, AC-AS8.7). Expected values are the arrival words (AC-AS1.2); an expected word that several rows show is locked by code and reviewed (AC-AS1.7). Hints such as "scroll within a container" are not taken. A scroll is a step of its own, and replay makes it (AC-OA5.6). |
| **E5** Resolve setup screens: propose a row such as "tap Allow", required or optional; write it only after the human approves; stop if rejected; launch is the first setup row. | Adapted | Split by risk (`CQ-AS22`). A single-action dismissal is handled at once and approved in the end review, where it may become `may appear`. A choice such as "Allow" asks at that moment, and is never optional (AC-AS14.1). The launch is the view's first row (AC-AS13.6). A rejection ends the run (AC-IB6.2). Setup rows come from the pinned login profile: a person sees them in the view, and in the review only when a setup replaced test steps (R5). They are not approved at the Glance. |
| **E6** Timing (optional): for a slow step, record what to wait for and the kind of wait. | Deferred | To a later spec, if replay's timing needs it. Nothing new is recorded here. The signed arrival deadlines stand (§7). |
| **E7** Write three artifacts (main flow, setup and arrival, shared locator map) with fixed headers and column order; every logical name once in the locator map; no blank fields. | Adapted | Code derives three views with fixed fields (`CQ-AS28`, AC-AS13). They are not replay's input. The locator map may hold more than one locator for a name, because one word can mean different items on different screens (AC-AS13.8). A field the run has no value for is written as null where its view's criterion allows it. A missing key, or a null anywhere else, fails the shape check (AC-AS13.1). A don't-tap word and a typed word have no locator, and so no row. |
| **E8** Validate: coverage and shape; fix or flag; never fill a gap with an invented value. | Adopted | Coverage is C1 to C3 at `finalize`, as signed, with AC-AS8.2. Shape is each view's check (AC-AS13.1). A view that fails is recorded as unavailable, never patched. |
| **E9** Record evidence always, even on failure: hash and path per artifact and probe output; the AI's rationale (advisory); each human decision; "unavailable" rather than success. | Adapted | A stopped run names its reason and keeps its trial records and last observe (AC-AS12.3). Each trial keeps the agent's reason (AC-AS2.7), and each answer is in the ask record. A missing record is listed as unavailable (AC-AS12.3, AC-AS13.1). Hashes are those of the seal, as signed. The views are unsealed and carry none. |
| **E10** Hand off for review: the human confirms or corrects before the next stage uses the files. | Adapted | The review opens only when a trigger exists, and every lock is one (`CQ-AS23`, AC-AS8.3). The reviewer keeps or rejects. Rejecting a lock ends the run (`CQ-AS30`). Nobody corrects a file by hand. |
| **E11** Ground rules: fail loudly instead of guessing; the human approves conditional and setup behaviour; the AI only helps during authoring; no hidden edits; one session, one device; reuse only within a platform and only if the human says so. | Adapted | "Write nothing when there are zero or several matches" is replaced by the owner's try-first decision: try, let code confirm, review every lock. "The human approves conditional and setup behaviour" holds in part: a person approves helper steps and assists (AC-AS14.3), setup rows from the login profile are shown and not approved (AC-AS13.6), and a step the test itself makes conditional is a non-goal (`CQ-AS31`). The other rules hold. Replay uses no model (AC-AS11.3). Code writes the views and the start record (AC-AS12.4, AC-AS13.3). The memory is kept per app and platform, and a remembered row must work again instead of a person saying so (`CQ-AS24`, AC-AS9.5). |
| **E12** Multiple targets: walk the first in full; for each later target ask "reuse or walk again?" and record the answer first; a reused walk must give an identical main-flow fingerprint. | Deferred | No question is asked before a run (`CQ-AS24`), and every target is walked. The fingerprint is per platform, and it lets two runs be compared (AC-AS13.7, DR-AS7). A second target is deferred to a later spec. |

## 14. Proposed build order, for the plan

This section is not normative. The plan decides the order. The criteria hold whatever the order. [`rules.py`](ldatm-author-ask-on-screen.rules/rules.py) is the reference for the helper's run-time rules: the helper's selftests come from its tables, one per row of Tables R1 to R5, and a change to a run-time rule changes `rules.py` first, then the tables (§4.0).

1. **The helper and the tool shapes.** Enough for a test with one ambiguous word, one don't-tap word and one probed word to reach `authored`:
   - the new `act` fields, proved in the helper's record (AC-AS1.1, AC-AS10.1, AC-AS10.4);
   - the word table on every observe (AC-AS1.3), one line per call and refusal records (AC-AS1.5, AC-AS1.6, AC-AS10.5);
   - trials, the cap and locks (AC-AS2), one probe (AC-AS3), the latches and refusals of Tables R1 to R3, and a return tap with its return check (AC-AS1.6, AC-AS1.9, AC-AS4.1);
   - locks at `stamp`, `route` and the review (AC-AS8.1 to AC-AS8.5, AC-AS8.8, AC-AS8.9);
   - the old reuse retired (AC-AS8.10), because it must go before a second run on a build that has a sealed run;
   - the prompt and the skill (AC-AS10.2).

   The app holds its own copy of the step filter (`arrivalReason` in `plan-schema.ts`). It changes together with the helper's. The no-device fixture of §11 proves this step. Until step 2, an ask uses the form as built.
2. **The on-screen ask form, with captures.** Screenshots on every observe (AC-AS10.3), the ask rules (AC-AS6), the form (AC-AS7), and a lost device (AC-AS5, AC-AS10.7). Before arm C code for this step is written, the owner re-approves the arm C policy rows (§3.1 AC-IB4.6, `CQ-AS94`).
3. **The start record, the three views and the fingerprint** (AC-AS12, AC-AS13).
4. **May-appear refinements.** Assists and setup rows (AC-AS14), and the fragile rung (AC-AS8.7).
5. **The locator memory** (AC-AS9, AC-AS2.3), with the reject choice per lock (AC-AS8.6).
6. **Recovery.** The rebuild after a failed return check (AC-AS4.2), the device ask (AC-AS6.13), and the `wrong_tap` answer (Table R5).

## 15. As-built notes (not normative)

What the code does today, with the file and function read. The criteria in section 4 are the rules; these notes are evidence for the plan. Line numbers drift, so each note names a function.

### Notes for 2. Definitions

- **§2, Listed phrase.** As built, `route_steps` in `author_observe_act.py` checks every `prose_targets` phrase under C2.
- **§2, Don't-tap word.** As built, `named_targets` in `author_stamp.py` keeps each phrase once, at its first match.
- **§2, Tappable candidate.** As built, `_selector_refusal` in `author_observe_act.py` refuses an act that names, on a table rung, a candidate with no unique rung, and `run_act` appends an act row with `committed` false, a strike (AC-OA4.4, unchanged).
- **§2, An act's prose step.** As built, a plan step's `prose_ref` is a list of prose step numbers or `E` (`routeReason` in `plan-schema.ts`).
- **§2, Arrival observe.** As built, C2 for an `on: after` target, the arrival check and the terminal anchor all read the last observe after a step's act and before the next committed act (`route_steps`, `_arrival_reasons` and `_terminal_anchor_rows` in `author_observe_act.py`, each through `_observes_after_act`).
- **§2, Arrival observe.** As built, the helper's settle reports `present` when the act's locator still finds exactly one row, and `departed` when the tapped node is gone (`run_act` in `author_observe_act.py`).
- **§2, Trigger (T1 to T5).** The meanings of T1 to T5 are as built in `ASK_TRIGGERS` in `author_observe_act.py`, and in the `ask` tool's description in `tools.ts`.
- **§2, May appear.** The signed limits are as built in `_assist_limits` and `_assist_steps` in `author_stamp.py` and `fire_assist` in `replay_runtime.py`.
- **§2, Detour.** As built, a helper step that a reviewer did not keep as an assist is written to the IR and the script as an ordinary step, so replay performs it and reports a miss when its target is absent (`stamp` in `author_stamp.py`; `assist_item` in `replay_runtime.py` is the only test that sets an assist apart).

### Notes for 3. Amendments by reference

- **AC-IB2.1 lead (§3.1).** As built, `route_steps` in `author_observe_act.py` skips a step's C3 details when an answered A or B ask carries its index, and nothing else.
- **AC-IB2.1 C3 (§3.1).** As built, C3 fails on a probe: `route_steps` in `author_observe_act.py` reports "a probe act in the step's span".
- **AC-IB4.2 (§3.1).** As built, in `author_observe_act.py`: `_resume_anchor` falls back to the open ask's top-level `rows[0]`, which an ask on the decision form does not have; `resume` records `matched` when the anchor is None; and `_rebuild_items` replays every committed act that is not a probe.
- **AC-IB9.2 (§3.1).** As built, the limits do not refuse a label such as "Allow" (`_assist_limits` in `author_stamp.py`).
- **AC-SA1.1 (§3.1).** The `stamp` that drops only rows with `probe` true is in `author_stamp.py`.
- **AC-IB5.1 and AC-IB5.2 (§3.2).** The count of an alert's or sheet's buttons is read in `route_steps` in `author_observe_act.py`, on the count from `alert_nodes` in `author_stamp.py`.
- **AC-IB6.1 (§3.2).** As built, `_review_items` in `author_observe_act.py` raises one R2 for each committed act in a step's span that is not a step, and one R3 for each answered ask and each reused binding.
- **AC-IB4.1, AC-IB4.3 to AC-IB4.5, AC-IB4.7 and AC-IB4.8 (§3.2).** The rebuild's order is read from `_rebuild` in `author_observe_act.py`, and the plan-only source of a typed step's literal text from `_rebuild_items` in the same file.
- **AC-IB7 (§3.2).** The seal's scope is read from `seal_manifest` in `replay_runtime.py`.
- **AC-OA1.1 to AC-OA1.6 and AC-NS0.3 (§3.2).** `enforce_breaker` is in `author_observe_act.py`; the three counting rules are read from it.
- **AC-AA4's lead (§3.2).** The app's limit of one line and 64 KiB per call is in `runLogged` in `tools.ts`, and the `write_plan` handler is `writePlan` in `plan-schema.ts`.
- **AC-SA5.2 to AC-SA5.4 and AC-AA7.1 (§3.2).** The key and the hash are `PROVISION_OWNED_TARGET_KEYS` and `approved_intake_sha256` in `intake_form.py`.

### Notes for 8. Residuals

- **§8, the floor extracts words that are not items.** The floor's extraction is `named_targets` in `author_stamp.py`.
- **§8, sealing after a review.** `prepareResume` in `runner.ts` only logs that a run awaits review.
- **§8, a walk that typed literal text.** `_replay_item` in `author_observe_act.py` reports `rebuild_text_unknown` when a step typed literal text that no plan step holds.
- **§8, a device lost while a run is paused.** `resume` in `author_observe_act.py` opens the new session before it removes `pause-state.json`, so a failed session leaves the pause state in place.
- **§8, a login profile with an assist row.** The command that writes a login profile is `pin-login` in `author_stamp.py`.

### Notes for 9. Clarify

- **CQ-AS22.** The limits that do not refuse a label such as "Allow" are those of `_assist_limits` in `author_stamp.py`.
- **CQ-AS62.** The review counted 4,332 of 19,482 named rows in the recorded observes with no unique rung.

### Notes for AC-AS1 — The walk: what each act may do, and in what order

- **AC-AS1.1.** As built, the signed helper kinds `dismiss`, `unplanned_screen` and `wait` are the entries of `HELPER_KINDS` in `plan-schema.ts`.
- **AC-AS1.1.** As built, `route_steps` in `author_observe_act.py` asks for an answered ask only when a step with an empty `prose_ref` acts inside an alert or sheet that holds more than one button. A step with a `prose_ref` that acts there needs none.
- **AC-AS1.5.** As built, the app returns an error when a call appended more than one line, and when the line is over 64 KiB (`runLogged` in `tools.ts`).
- **AC-AS1.8.** As built, `_latest_observe` in `author_observe_act.py` returns the latest observe at the act's own `step_index`, or None; `_selector_refusal` then refuses `candidate`, and `run_act` appends an act row with `committed` false. No `stale_observe` reason exists.
- **AC-AS1.6.** As built, `run_act` in `author_observe_act.py` makes both kinds of refusal that (d) describes, and `enforce_breaker` is what counts the act row with `committed` false as a strike. `enforce_breaker` skips a row whose phase is neither `observe` nor `act`, so a refusal record is no strike under the signed breakers.

### Notes for AC-AS2 — Trying candidates

- **AC-AS2.6.** As built, the app allows `text_env` only into a secure text field (`secureFieldRefusal` in `tools.ts`).
- **AC-AS2.6.** As built, an act with no settle outcome is an act row whose `committed` is false (`run_act` in `author_observe_act.py`).
- **AC-AS2.6.** As built, a query matches a row's candidate id, node id or text, never its value (`_row_for_query` in `author_observe_act.py`; `node_text` in `ladder_index.py`), and the signed finished query must name a row the step's own observe lacks (`_completion_pair_holds`). The signed count check reads only `end_state_block_query` on the step's own observe (`finalize`). So without the value check no stay check could see a switch change.
- **AC-AS2.6.** As built, `run_act` in `author_observe_act.py` records `text_input_redacted: "[typed]"` for a typed act and never the typed text.
- **AC-AS2.14.** As built, the settle commits `present` once two polls in a row still find the tapped row (`run_act` and `DEFAULT_MIN_POLLS` in `author_observe_act.py`), which can be before the app has drawn the next screen.

### Notes for AC-AS4 — Returning after a failed trial or a probe (G10)

- **AC-AS4.2.** As built, the rebuild runs the pinned reset script when the intake names one, relaunches the app, runs the setup rows when the app comes up where they start, and replays every committed act that is not marked `probe`, each through its recorded selector (`_rebuild` and `_rebuild_items` in `author_observe_act.py`). So as built it would replay a failed trial's gesture and a return tap.
- **AC-AS4.2.** As built, `_rebuild` is called only from `resume`, which refuses `not_paused` outside a pause and appends a `resume` record, so the call from `observe` is new code.

### Notes for AC-AS5 — A device that isn't there (G16)

- **AC-AS5.1.** As built, a pause is opened only for an ask or a review, and `resume` needs a bound answer (`pause` and `resume` in `author_observe_act.py`).
- **AC-AS5.1.** As built, the app ends a run on exit 3 with a reason that starts `no_progress:` (`terminalReason` in `terminal.ts`), and the helper refuses every later call on that reason (`enforce_breaker`).

### Notes for AC-AS6 — Asking only when blocked or unsure

- **AC-AS6.5.** As built, `finalize` in `author_observe_act.py` refuses `uncertain_step` through `_refused`, which prints JSON and appends no line, and each `failing` entry holds `step_index`, `condition` and `detail`.
- **AC-AS6.9.** As built, nothing resolves C1 (`route_steps` in `author_observe_act.py`). That is why the useful answers to an ask about a step with no qualifying arrival anchor are C and D.
- **AC-AS6.10.** As built, `ask_status_input` in `author_observe_act.py` returns the latest ask whose `input_sha256` matches. So a byte-identical ask after a withdrawn lock, or after a note answer, would return the old answer with no pause.

- **AC-AS6.11.** As built, `_resume_anchor` falls back to the open ask's top-level `rows[0]`, which an ask on the decision form does not have, and `resume` records `matched` when the anchor is None (`author_observe_act.py`).
- **AC-AS6.12.** As built, the act row holds `text_input_redacted` and never the text, `_rebuild_items` reads `text` from the plan, and `_rebuild` runs the reset script and relaunches before `_replay_item` reports `rebuild_text_unknown` (`author_observe_act.py`).
- **AC-AS6.12.** As built, `_rebuild` in `author_observe_act.py` runs the reset script and opens the session before `_selector_hits` returns `rebuild_unsupported: <kind>` for a selector that is not `id`, `text` or `offset+under-tap`.

### Notes for AC-AS8 — Locks, bindings and the review

- **AC-AS8.6.** As built, `_item_choices` in `author_forms.py` gives each item that is not a helper item the choices keep and reject; `review_answer_reason` accepts a reject with any non-empty reason, and refuses an approval with `decisions` unless every item is keep or an offered assist. No record names the rejected items.

### Notes for AC-AS10 — Tool schemas, prompt, skill and screenshots

- **AC-AS10.1.** As built, `_review_request` and `_resume_anchor` in `author_observe_act.py` read the record's top-level `rows`, `proposal` and `reason`.
- **AC-AS10.1.** In attempt 4 of the validation example, the screen of prose step 3 already lists two rows that read "Continue", an own word of step 6 (the observes at lines 3 and 6 of its `author-steps.jsonl`). An act there names step 3.
- **AC-AS10.2.** As built, `prompts/author-system.md` tells the model to call `ask` for a named target that no row matches, never to work around a refusal with another act, and to list in `prose_targets` every phrase that names a control, a screen or a text.
- **AC-AS10.2.** As built, the `ask` tool's description tells the model to ask for a named target with no matching row, and to give a trigger.
- **AC-AS10.4.** As built, the app's `act` handler refuses any field outside a closed list, passes only string and number values, and sends any boolean other than `completion_claim` as `--write-claim` (`tools.ts`).
- **AC-AS10.4.** As built, the helper refuses a whole call when any argument looks secret (`main` in `author_observe_act.py`).
- **AC-AS10.4.** As built, `stamp` refuses `secret` when any string of a plan step, a committed act row or the IR document looks secret (`stamp` and `_has_secret` in `author_stamp.py`). `author-steps.jsonl` is append-only, so one such string in an act row would refuse every later `stamp`.
- **AC-AS10.4.** As built, the app already sends one tool input on stdin, for `ask-status --input -` (`readAskState` in `tools.ts`; `main` in `author_observe_act.py`), and `run_act` already refuses a literal `--text` that matches an env-file value (`_matches_env_value`). `act` reads no stdin today.
- **AC-AS10.5.** As built, `run` in `tools-sdk.ts` appends one fixed sentence to every failed live call: try a different candidate, or stop.
- **AC-AS10.1.** As built, the `ask` schema in `tools-sdk.ts`, and `ask_open` and `ask_status_input` in `author_observe_act.py`, require a `step_index` of 1 or more (`ask_status_input` refuses `ask_shape` with field `step_index`), while `observe` and `act` take 0 or more (`tools.ts`).
- **AC-AS10.6.** As built, `askDeferGate` in `tools-sdk.ts` denies a schema parse failure, denies an `ask_shape` refusal with `askShapeRefusal`, defers on `answer_unbound` and `answer_unreadable`, and throws "ask gate: ask-status refused …" for any other refusal. `openAsk` in `runner.ts` turns a failed `ask-open` into `runner_error`.
- **AC-AS10.7.** As built, `openAsk` in `runner.ts` turns a non-zero `ask-open` exit into `runner_error ask_open`, and a runner-error ending calls `writeFailure(runDir, "no_progress: runner_error <class>")`, which would replace `no_progress: device_lost`.

### Notes for AC-AS13 — The derived views and the main-flow fingerprint (`CQ-AS27`, `CQ-AS28`)

- **AC-AS13.2.** As built, `stamp` stores a query that is a bare candidate id unchanged, and replay matches it by row position.
- **AC-AS13.5.** As built, `stamp` leaves out a field a step does not carry.
- **AC-AS13.7.** As built, `canonical_bytes` in `author_stamp.py` already writes canonical JSON with sorted keys, UTF-8 and no whitespace between tokens.

### Notes for AC-AS14 — Pop-ups, assists and setup rows (`CQ-AS22`)

- **AC-AS14.1.** As built, the assist limits check the label against a list of destructive words and do not count the alert's actions (`_assist_limits` in `author_stamp.py`).
- **AC-AS14.2.** As built, the replay script fires any assist row it finds in the setup rows, while the approval check reads the steps only (`replay_once` and `main` in the script template of `author_stamp.py`).
