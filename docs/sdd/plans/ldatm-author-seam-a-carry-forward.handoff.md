# Handoff — `ldatm-author` Seam A + carry-forward (Dir-D2 + Dir-D3)

**Date:** 2026-12-03. **Start the next session here with `/sdd-spec`.** Do **not** implement until Stages 2–4 are signed off.

Governance (unchanged): OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data, no held task. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**. `tooling/ldatm-authoring-skill/` stays byte-frozen. The `tooling/ldatm-skills-bundle/ldatm-*` skills and `_ldatm/` helpers are in scope. Do not print `.env`.

Predecessor package (Dir-D0 + Dir-D1 + Dir-D4): [`../specs/ldatm-author-observe-act.spec.md`](../specs/ldatm-author-observe-act.spec.md), plan/tasks under `ldatm-author-observe-act.*`, helpers landed at `232a962`. OA61 evidence: [`../../research/mobile-test-automation-ldatm-oa61-observe-act-results.md`](../../research/mobile-test-automation-ldatm-oa61-observe-act-results.md). Prior Stage-1 framing: [`ldatm-author-observe-act.handoff.md`](ldatm-author-observe-act.handoff.md).

`HEAD` at handoff write: `232a962` on `main` (observe/act land). Unrelated dirty/untracked trees may exist; do not fold them in unless the owner asks.

## Why this work exists (from OA61, not from hope)

Dir-D1 made observe/act available. OA61 (`batch-20261203-164918`) showed:

1. **When the agent uses the helper, it works** (tests 01–02: multi-observe/act, settle polls, deadline hits, committed rows, helper stamps).
2. **Most of the batch did not use it as the authoring path.** Seven authored runs: one observe, **zero** committed acts, **3–7 s** AC-MB4 windows, yet **699–1175 LOC** scripts that replay many steps. `undo-redo` is **byte-identical** to the 201141 script. That is informal prior-script reuse with no `carried_from` and no hash gate.
3. **`replay_imports_author_helper` is false on every run.** Emitted flat Python is still the bulk cost Dir-D1 never claimed to remove.
4. **DR-OA1 is not a speed-win claim.** Enough `ok` windows exist to *record* the rule (earned PASS = 7, `no_progress:` = 0), but the after-column is dominated by copy-shaped windows. Do not open Dir-D5 on this batch.
5. **DR-OA2 gap codes are 0/0** on projected `evidence_gaps`. That does not prove finished-state pairs were rebuilt; most scripts were not stamped from helper commits. Dir-D4 law stays in force for any new stamp path.

So the next package is exactly what Stage-1 sequenced after D1: **Dir-D2 (Seam A compiler)** to cut emit, and **Dir-D3 (hash-pinned login + exact carry-forward)** to make the reuse OA61 already practiced **honest, gated, and credential-safe**.

## Naming (same two id spaces)

| Space | Ids | Meaning |
|---|---|---|
| **Stage-1 directions** | Dir-D2, Dir-D3 | This package |
| **MECE leaves** | Leaf-P1, Leaf-D7, Leaf-D8 (Dir-D2); Leaf-R1, Leaf-R2 (Dir-D3) | Pyramid slices |

CQ-H1 stays: flat portable `<slug>.py` + one `replay_runtime` import. **Seam A** (IR → stamp flat script) — not Seam B / Dir-D5 shared step engine. No POM / Screenplay emit. No session-blob restore. No semantic accept for carry-forward.

## Problem statement for `/sdd-spec`

Given helper-owned `author-steps.jsonl` (and finished-state fields from Dir-D4), specify:

1. **Dir-D2 — Seam A:** a reason-then-serialize path where the model (or a single structured parse) produces a grounded **author-plan / step IR**, and a **deterministic stamp CLI** emits the flat `<slug>.py` + conforms to portable-script / oracle wiring — so authoring stops hand-emitting 700–1100 LOC of resolver boilerplate.
2. **Dir-D3 — reuse:** (a) **hash-pinned login** (and only later go-to-screen) as an out-of-Git, build-bound setup artifact the agent does not re-probe for credentials; (b) **exact carry-forward** that copies a prior green script into a new run only when agreed hashes match, records `carried_from`, and treats **replay on the target build** as the sole validity gate.

Keep Dir-D0/D1/D4 instruments and lints; extend measurement so stamp LOC, carry hits/misses, and login reuse are helper-owned.

## In-scope outcomes

### Dir-D2 — Seam A (Leaf-P1, Leaf-D7 fields, Leaf-D8)

1. **Author-plan IR** (schema TBD at clarify): ordered steps with ladder slots / candidate-backed locators, optional guards, finished-state pair, collection count, server_check honesty — derived from prose + observe/act records, not free-form Python as the source of truth.
2. **Stamp CLI** under `_ldatm/`: IR → portable `<slug>.py` importing vendored `replay_runtime` only; wires oracle / cause / failure-sources in the CQ-H1 shape; refuses IR that fails Dir-D4 finalize rules (completion pair, etc.).
3. **Conformance lint** on stamped output (AC-MB5.1/.2 portable paths/secrets; STEPS/oracle shape; no `author_observe_act` import in the replay script — AC-OA2.5 stays).
4. **Skill prose:** model reasons and fills IR (or chooses candidates into IR); model does **not** author the bulk resolver body when the stamp path is used.
5. **Measurement:** stamped `script_loc`, whether script was stamp-produced, IR sha256 beside `steps_sha256` / `runtime_sha256`.

### Dir-D3 — login + carry-forward (Leaf-R1, Leaf-R2)

1. **Login setup profile** out of Git (subjects workspace), hash-bound to build (and runtime as required), UI-driven on every run — agent off the credential screen (ADR 0013 / AC-H5). Interim form may be a helper-stamped, hash-linted login block or vendored sub-script; full shared engine stays Dir-D5.
2. **Carry-forward CLI:** copy prior green script (+ runtime + meta marker) into a new run folder **only when** the pin set matches (recommend clarify default: `prose_sha256` + `runtime_sha256` + prior `script_sha256`; build hash is a **validity stamp after replay**, not a lookup key — per authoring-intelligence brainstorm B3/B4).
3. **`carried_from`** required on meta for carried runs; AC-MB4 window stays `"carried"` (null seconds) — OA61’s 3–7 s “authored” copies must become either real stamp authorings or honest carries.
4. **Validity:** replay on the target build is the only promotion gate; amber/fail does not silently promote. No semantic similarity accept.
5. **Measurement:** carry attempt / hit / miss / hash-mismatch counts; login profile hit; official windows split authored vs carried.

### Explicitly out of scope

| Item | Why |
|---|---|
| **Dir-D5** shared versioned step engine | Still needs ADR relating 0016/0020; Seam A is the interim |
| **Dir-D6** local ranker | Recall risk; only after clean Dir-D1 baseline |
| Session-blob / logged-in restore | Breaks fresh-install profiles |
| Semantic / embedding carry accept | Non-reproducible; rejected in Stage-1 |
| Token/USD telemetry | Owner dropped 2026-11-19 |
| Re-litigating OA61 test 02 verdict anomaly or Users readiness | Separate triage unless owner folds in |
| Editing `tooling/ldatm-authoring-skill/` | Byte-frozen |

## Constraints the spec must not violate

- Black-box; zero-model replay; Amber via `_ldatm/replay_runtime`.
- CQ-H1 flat script; stamp may widen **shared emit template** — if the plan treats that as “widened shared code,” raise ADR or keep template + lint inside the already-accepted runtime boundary (brainstorm contradiction #1). Clarify must pick: stamp-as-codegen over committed template vs copy-paste body — **recommend** single stamp CLI + lint, no second resolver implementation.
- Ladder uniqueness rules from observe/act unchanged.
- Fail-closed oracle + finished-state (AC-H1 / AC-OA6*) on stamped output.
- Helpers under `tooling/ldatm-skills-bundle/_ldatm/`; `python3 -B`; `skill_sync.py check` green.
- No secrets in argv / scripts / IR literals; credentials via child env / `env_path` only.

## Evidence to read before specifying

| Artifact | Use |
|---|---|
| This handoff | Chosen Dir-D2 + Dir-D3 + OA61-driven scope |
| [`../../research/mobile-test-automation-ldatm-oa61-observe-act-results.md`](../../research/mobile-test-automation-ldatm-oa61-observe-act-results.md) | After-batch facts, DR-OA1/DR-OA2 standing |
| [`../specs/ldatm-author-observe-act.spec.md`](../specs/ldatm-author-observe-act.spec.md) | AC-OA* still in force; out-of-scope list this package reopens in part |
| [`../specs/ldatm-measurement-baseline.spec.md`](../specs/ldatm-measurement-baseline.spec.md) | AC-MB4 carried window; AC-MB5 portable; AC-MB8 manual carry protocol to replace |
| [`../specs/ldatm-pipeline-hardening.spec.md`](../specs/ldatm-pipeline-hardening.spec.md) | AC-H1 / secrets |
| [`../../research/mobile-test-automation-authoring-intelligence-brainstorm.md`](../../research/mobile-test-automation-authoring-intelligence-brainstorm.md) | Tier B1–B4; B2/B3/B4 map to Dir-D2/D3 |
| `_ldatm/author_observe_act.py`, `replay_runtime.py`, `ldatm-author/SKILL.md` | Current contracts |
| Subjects: `runs/batch-20261203-164918`, `measurers/measure_authoring_batch.py` | Live evidence (outside Git) |

Suggested light-spec name: `ldatm-author-seam-a-carry-forward.spec.md`.

## Suggested clarify questions (≤5; recommend defaults)

1. **IR source of truth** — Model writes `author-plan.json` directly vs helper projects IR from committed `author-steps.jsonl` + model fills only semantic gaps? **Recommend:** helper projects locator/settle facts from jsonl; model supplies prose binding, guards, and finished-state pair choices; stamp reads the merged IR only.
2. **Stamp vs hand-edit** — After stamp, may the agent edit `<slug>.py`? **Recommend:** no — re-stamp only; lint fails if script sha ≠ stamp output sha recorded in meta.
3. **Carry pin set** — `prose_sha256 + runtime_sha256 + script_sha256` (exact) vs also requiring build `tree_sha256` in the lookup key? **Recommend:** exact prose+runtime+script for copy eligibility; build hash recorded and verified at replay, not used as the cache key (debug rebuilds).
4. **Login artifact shape** — Vendored flat login steps inside IR/stamp vs separate hashed setup script invoked by the stamped script? **Recommend:** separate out-of-Git hashed setup profile invoked as a setup phase the runtime/oracle already understands (or explicit setup steps in IR that stamp expands) — clarify against AC-H5 and fresh-install.
5. **OA61 silent copies** — Grandfather existing scripts with a one-shot `carried_from` backfill tool vs require re-stamp before any new batch Δ? **Recommend:** carry CLI may adopt a prior green script when pins match; no silent copy without `carried_from`; OA61 folders stay as historical evidence, not rewritten.

## Wave sketch (plan fodder only)

| Wave | Direction | Likely writes | Depends |
|---|---|---|---|
| W0 | IR schema + selftest fixtures | `_ldatm/` schema module / fixtures | observe/act green |
| W1 | Stamp CLI + conformance lint | `_ldatm/author_stamp.py` (name TBD), skill prose | W0 |
| W2 | Carry-forward CLI + `carried_from` meta | `_ldatm/` carry helper; report window already knows carried | W0; can parallel W1 after clarify |
| W3 | Login setup profile pin | subjects-side profile store + skill/runtime wiring | W1 or W2 |
| W4 | Measurement rollup + fresh batch note | extend measurer; OSS indicative batch | W1–W3 |

Dir-D5/D6 stay off the board.

## Do not do in the `/sdd-spec` session

- Do not implement stamp/carry helpers beyond Stage 2–4 artifacts.
- Do not treat OA61 3–7 s windows as Dir-D1 proof of speedup.
- Do not open Dir-D5 “while stamping.”
- Do not put bank-app materials or secrets in the IR examples.
- Do not convert research % emit cuts into hard acceptance thresholds without a measurable batch claim.

## Definition of ready for `/sdd-implement`

- Spec with EARS for Dir-D2 + Dir-D3 + measurement extensions.
- CQ-* signed (especially stamp immutability and carry pin set).
- Plan + tasks with file-level touchpoints; 1:1 AC mapping.
- Stage-4 analyze clean; paths grounded; selftests / skill_sync baseline green.
- Any widened shared engine beyond stamp+lint → ADR or rejected.

## Owner decision log

| When | Decision |
|---|---|
| 2026-12-03 | Dir-D0 → Dir-D1 + Dir-D4 specified and implemented (`232a962`) |
| 2026-12-03 | OA61 after-batch run; results note recorded |
| 2026-12-03 | Next package **Dir-D2 + Dir-D3** (Seam A + hash-pinned login/carry-forward), driven by OA61 script_loc and informal reuse |
| 2026-12-03 | Spec deferred to a **new session** via `/sdd-spec` using this handoff |
| 2026-12-03 | `CQ-SA1` signed as recommended: helper facts plus model plan. AC-SA1 stands. `CQ-SA2`..`CQ-SA5` still open |
| 2026-12-03 | `CQ-SA2` signed as recommended: no hand-edit of `<slug>.py`; repair is a re-stamp. AC-SA2 stands |
| 2026-12-03 | `CQ-SA3` signed as recommended: carry pin is prose + runtime + script. Build hash is recorded for replay, not used as the lookup key |
| 2026-12-03 | `CQ-SA4` signed as recommended: out-of-Git login profile, expanded into `SETUP_STEPS`. AC-SA5 stands |
| 2026-12-03 | `CQ-SA5` signed as recommended: carry may adopt a prior green script with no IR; OA61 folders stay unrewritten. SPEC-OK |
| 2026-12-03 | PLAN-OK as written, including the four plan readings (carry wins `script_produced_by`, shared `pin_miss`, login hash split, empty IR refused). Tasks `SA10`–`SA90` written. Implementation has not started |

---

**Next session first message (copy-paste):**

```text
/sdd-spec

Handoff: docs/sdd/plans/ldatm-author-seam-a-carry-forward.handoff.md
Evidence: docs/research/mobile-test-automation-ldatm-oa61-observe-act-results.md
Chosen direction: Dir-D2 + Dir-D3 (Seam A stamp compiler + hash-pinned login/carry-forward).
Out of scope: Dir-D5, Dir-D6, session-blob restore, semantic carry accept.
Write the light spec, clarify, plan, and tasks — do not implement.
```
