# mobile-test-automation-mvp-rehearsal — Tasks

**Status: SIGNED 2026-11-14 — Wave B is on main. Wave C is partial: R06 has kept captures and two stopped paths, and §2 is still empty** of [`mobile-test-automation-mvp-rehearsal.spec.md`](../specs/mobile-test-automation-mvp-rehearsal.spec.md) (light spec, throwaway carve-out; no separate plan document). Task IDs are `R01…R17`; the held boards (`T01–T43`, `A01–A45`) stay untouched and nothing here starts them.

**Fresh-session handoff (remainder after partial R06):** [`mobile-test-automation-mvp-rehearsal.handoff.md`](mobile-test-automation-mvp-rehearsal.handoff.md). R01–R04 are done. R05 is closed with the vault list unmet. R06 is not complete. Do not restart it from an empty capture tree.

**Order:** R01 (pre-registration, strictly first after sign-off) → R02–R05 (toolchain) → {R06–R08 (M2 census) ∥ R09–R12 (M3 vision)} → R13–R16 (M1 funnel) → R17 (results close). M3's corpus task R09 consumes R06/R07 captures as they land; M1 needs only R02 (and R13) — it is independent of M2/M3 *results*. The Order line outranks a Depends cell that lists fewer prerequisites: R06 lists only R02, and R13 lists only sign-off, and neither cell authorizes an earlier start. Data independence of M1 from M2/M3 results is a measurement fact, and the sequence above is the schedule.

**Standing rules on every task:** all code, captures, templates, builds and credentials stay in `~/Documents/LDATm-subjects/` (AC-0.4/AC-0.5); every measured number lands in the results doc with an ADR 0018 honesty tag (AC-R.1); nothing reusable is built — flat throwaway scripts only (ADR 0018 E4 rule). `check_gate` (`python3 tooling/skill-sync/skill_sync.py check`) stays green at every repo commit.

### Execution model (replan 2026-11-14)

sdd-replan Stage 5, execution vehicle only. Task order, EARS names, and pass/fail cells are unchanged. The light spec is unchanged. This section is the durable schedule a later supervisor runs after sign-off. No worktree is created by this replan.

The results document is one evidence aggregate. AC-R.1 fails when an M-section is filled before its §0 list exists, or when a measured value has no honesty tag. One writer per wave is the invariant. A git worktree isolates one checkout of this repository. It does not isolate `~/Documents/LDATm-subjects/`, the iOS simulator, Appium, or Docker. Those stay one shared machine. Parallel agents that need the same one of them run one after another on that machine.

**Supervisor.** The parent agent assigns slices, checks each slice's pass/fail evidence, and merges. It does not implement task bodies. An implementing agent that fails the same task three times stops; the supervisor returns that task to sdd-replan and does not accept a fourth variation.

**Worktrees.** After sign-off, each implementing agent gets one worktree created with `git worktree add` outside this working tree (parent directory `../LDATm-worktrees/`). Cut it from the integration branch after the previous wave has merged. Branch names: `rehearsal/<task-id>-<short-slug>` when that agent is the only writer of its repo paths; `rehearsal/wave-<name>` when the wave shares the results document. A subjects-only agent still gets a worktree so it stays out of the primary checkout. If that worktree's repo diff is empty, or if it touches the results document, `tooling/skill-sync/manifest.toml`, or a skill projection, the supervisor discards the branch and does not merge it. Evidence from that agent is the pasted command output plus files left in the subjects workspace.

**Single writer.** For each wave below, only the mergeable branch may commit `docs/research/mobile-test-automation-mvp-results.md`. Measurement agents return evidence; the wave writer commits the section. A task's pass/fail cell is met only when both the subjects evidence and the results line exist. §0, once merged at R01, blocks §1–§4 until that merge is the base of the next worktree.

| Wave | Starts when | Mergeable branch | Results writer | Other worktrees (no results-doc commit) |
|---|---|---|---|---|
| A | Spec signed and CQ1–CQ5 answered individually | `rehearsal/r01-preregistration` | that agent, §0 only | none |
| B | A merged | `rehearsal/wave-toolchain` | that agent, §1 only | `rehearsal/r03-vision-venv` may overlap the simulator work; it installs the vision venv under the subjects workspace and commits nothing here |
| C | B merged, including a recorded R05 success or a recorded scope shrink | `rehearsal/wave-m2-m3` | that agent performs R08 and is the only committer of §2 and §3; §3 figures come from the other two worktrees | `rehearsal/r06-device-captures` runs R06, then R07, then R12; `rehearsal/r09-vision-corpus` runs R09, then R10, then R11, starting R09 when the first R06/R07 captures are on disk |
| D1 | C merged | `rehearsal/r13-authoring-skill` | none (skill files only) | none |
| D2 | D1 merged, so the skill commit the results will cite is already on the integration branch | `rehearsal/wave-m1` | that agent, §4 | none — R14, R15, R16 stay on this one worktree |
| E | D2 merged, and §2/§3 already contain R08, R11, and R12 | `rehearsal/r17-results-close` | that agent, §5 and §6 | none |

**Serial, because the graph or the Order line says so.** R01 before every other task. R04 after R03. The whole of wave B before R06. R08 after R06 and R07. R10 after R09. R11 after R10 (R04 is already merged). R13 only in D1, after wave C, even though its Depends cell says sign-off. R14 after R13. R15 after R14. R16 after R15. R17 after R08, R11, R12, and R16.

**Parallel, and no wider.** Inside B, R03 may overlap R02. R05 is marked `[parallel R02]` and shares the iOS simulator and Xcode with R02; on this one Mac the device agent runs R02, then R05, unless the supervisor has two simulators. R04 may follow R03 while the simulator is busy; if Docker starves the simulator, the supervisor finishes the simulator task first. Inside C, R09 may overlap the rest of the dumps; R10/R11 may overlap R12 once R10's inputs exist; R06 and R07 are marked parallel and share one simulator, so the device worktree runs R06 then R07. R12 uses that same capture path, so it follows R07 on the device worktree and may overlap the corpus worktree's R10/R11.

**Merge.** Order is A, B, C, D1, D2, E. The supervisor resolves conflicts. Two branches in one wave that both edit the results document, or both edit `tooling/skill-sync/manifest.toml` or a skill projection, are a stop: discard the extra branch and replan, and do not hand-merge those files. Before each merge, from that worktree's repo root: `python3 tooling/skill-sync/skill_sync.py check` exits 0. `.sdd/binding.toml` sets `test_gate = <none>`, so there is no test command to run for this markdown and subjects work; `check_gate` guards projection drift and does not judge honesty tags. On D1 the same check is also R13's pass cell: both projections byte-identical to `tooling/ldatm-authoring-skill/`. Read the diff against AC-0.4 and reject harness code, screenshots, UI trees, templates, expected-text corpora, and credentials. UiAutomator2 8.7.3 stays uninstalled (results §1).

**Red/green, when implementation is later allowed.** For each task, paste the pass/fail check failing before the change and the same check passing after. The check is the cell in this file (a command, a grep, or the still-empty results slot). Assertion scripts and captures stay in the subjects workspace. A check that never failed is not evidence. Three failures on one task stop that slice and return here.

**R06 status (reviewed 2026-11-14).** Pass cell unmet. `R06-COMPLETE.json` does not exist. Results §2 is empty. Kept captures, all `appeared: true` unless noted, under `LDATm-subjects/captures/r06-wordpress/`: flow 1 My Site; flow 2 My Site, create-content sheet, page title, Publish, and pre-publish confirmation. Flow 2 template picker is recorded absent. Flow 1 from More through confirmation, the blank-page confirmation, and flows 3–5 are not kept captures. Directories `_pre-cpt/` and `_false-absent-2026-11-14/` are evidence of earlier passes, including a burst of `appeared: false` stamps that were not navigated. Two paths are stopped: the blank-page create sheet after three failures on the dialog "An error occured / Something went wrong", and another look for Books on More. Books is registered (`book`, REST base `books`). WordPress iOS 25.4.2 builds More from fixed rows in `BlogDetailsViewController` and does not list `blog.postTypes` there, so no site setting adds that row. The registered screen list is unchanged. R07's shrink note is in the captures tree and is not yet in §2. R09's corpus is partial (55 crops; one provenance path for More is missing because that directory was moved). R10 has not run. `rehearsal/r06-device-captures` and `rehearsal/r09-vision-corpus` had empty repository diffs and were not merged. R08 and every later wave stay blocked. The next session asks the human before driving again; the question is in the handoff.

**Hard stop.** R01 stays unstarted until the human signs the spec and writes each CQ answer under spec §8. A bare yes is not multi-option consent. The waves above assume CQ1 stays on the recommended in-repo family. If the human chooses prose kept only in the subjects workspace, stop and route that placement change to sdd-spec before R13. CQ2–CQ5 numeric amendments are recorded at R01 as signed; they do not reorder these waves.

Ask once:

1. **CQ1 — skill-prose placement.** Recommended: this repository, member-less skill-sync family, source `tooling/ldatm-authoring-skill/`, projections `.claude/skills/ldatm-authoring/` and `.cursor/skills/ldatm-authoring/`. The other option in the question is to keep the prose in `LDATm-subjects/` with the throwaway harness.
2. **CQ2 — Bitwarden census screens.** Recommended list of about ten: self-hosted server setup, login (masked field + reveal toggle), PIN setup, PIN/biometric unlock, vault list, item detail (masked password + copy), item edit, TOTP view (countdown ring), generator, settings/autofill.
3. **CQ3 — funnel pass line.** Recommended: at least ⌈2n/3⌉ of the n authored tests reach three consecutive green replays.
4. **CQ4 — per-test stop-loss.** Recommended: 60 human-minutes or 25 US dollars, both estimates, taken from ADR 0018 §1.
5. **CQ5 — census floor.** Recommended: at least 50 touched controls per app.

**Out of scope for every agent.** The ADR 0018 bank-app spike and experiments E1–E8. Any bank-app manual-test text, screenshot, UI tree, log, or authored flow sent to a model or coding agent. Installing the backlogged Android toolchain. A commit or a push unless the human asks. A worktree created before the hard stop lifts.

---

### WP-R0 — Pre-registration + toolchain (wave 0)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| R01 | Write the three pre-registered lists into the results doc **before any labelling or authoring**: (a) WordPress test selection (3–5 from `TC###`/AgentTests, in corpus order) and the screens they touch; (b) Bitwarden screen list per CQ2; (c) the funnel pass line, stop-loss figures and census floor as signed off (CQ3–CQ5) | sign-off | AC-2.5, AC-1.4, AC-R.1 | Lists present in `docs/research/mobile-test-automation-mvp-results.md` §0 with a date; no M-section filled before its list |
| R02 | Appium toolchain in `LDATm-subjects/`: Appium server 3.9.0 + XCUITest driver 12.12.4 (npm, local prefix), `Appium-Python-Client` 6.1.6 in a venv; prebuild WebDriverAgent once; boot one session against `binaries/ios/WordPress.app` on an iPhone 16 / iOS 18 simulator; record first + warm session starts | R01 | AC-0.1, AC-0.6 | `appium driver list` + `pip freeze` show the exact pins (deviations recorded before measurement); one session boots and quits clean; both session-start times in results §1 |
| R03 | Vision venv at ADR 0019 pins: `rapidocr` 3.10.0 (recognition-only), `numpy` 2.5.4, `Pillow` 13.0.0, `onnxruntime` 1.32.0 (or 1.31.1, recorded), `opencv-python-headless` 4.14.0.94; startup assertion: effective intra-op/inter-op threads == 1, `cv2` < 5 | R01 `[parallel R02]` | AC-0.1, AC-0.2 | Assertion script exits 0; a deliberately mis-pinned env makes it exit non-zero (then removed); recognition-only smoke read on one crop succeeds |
| R04 | Docker `linux/amd64` vision container with the same pins + the same startup assertion (the M3 cross-host arm) | R03 | AC-0.1, AC-0.2, AC-3.4 | `uname -m` in-container reports `x86_64`; assertion exits 0; results §1 states "x86_64 userland, CPU emulated on Apple silicon, not bare-metal" |
| R05 | Bitwarden iOS subject: zero-secret `Scripts/update_test_local_config.sh` + `xcodebuild` simulator build; local `vaultwarden` container + file-swap reset; one synthetic account; app connects via the Self-hosted URL selector. **Timebox: half a day** | R01 `[parallel R02]` | AC-0.3, AC-0.5 | App reaches vault list against local `vaultwarden`; reset swap verified; **on timebox failure:** failure recorded in results §1 and M2/M3 shrink to WordPress (recorded, not silent) |

### WP-R2 — M2 blind-spot census (wave 1a, ∥ WP-R3)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| R06 | Drive WordPress iOS to each pre-registered screen; dump tree (page source) + lossless screenshot per screen at the R02 pins; name tool, driver version and settings in results §2 | R02 | AC-2.3 | One dump + one lossless capture per listed screen in `LDATm-subjects/`; tool/settings named; no screen swapped |
| R07 | Same for the Bitwarden screen list (or record the R05 scope shrink) | R02, R05 `[parallel R06]` | AC-2.3, AC-0.3 | As R06, per Bitwarden screen |
| R08 | Hand-label every touched control: reachable / offset-only (+ located-parent note) / blind (+ text-or-icon, glyph px, smaller-located-parent note); compute shares per control/screen/app + binomial interval on blind share; write results §2 incl. the ≤5% headline check | R06, R07 | AC-2.1, AC-2.2, AC-2.4 | Every touched control carries exactly one label; sample ≥ census floor per app (or shortfall recorded with interval); §2 complete with tags |

### WP-R3 — M3 vision-tier calibration (wave 1a, ∥ WP-R2)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| R09 | Build the template/crop corpus from R06/R07 captures (real app pixels only): icon templates, text crops, look-alikes, disabled states, dark mode variants; record provenance per crop | R03, partial R06/R07 | AC-3.3 | Corpus in `LDATm-subjects/`; every crop traceable to a named screen capture; zero synthetic images |
| R10 | Calibrate per-template thresholds on the macOS host (~15 targets), **separate thresholds for text recognition and icon matching**; record threshold + guard band per template | R09 | AC-3.3 | Per-template thresholds recorded in results §3; no shared/global threshold |
| R11 | Evaluate held-out targets in the R04 container: fresh captures per target + 30 look-alikes + disabled/dark-mode; count per target; exact-read stratum on tight crops vs expected strings with glyph height; misread rate above/below the 20 px floor; zero model calls, zero egress throughout WP-R3 | R04, R10 | AC-3.1, AC-3.4, AC-3.5, AC-3.6 | Any look-alike match or missed held-out target = that template fails (counted per target); exact-read + glyph-floor tables in results §3 with counts and intervals |
| R12 | Settle probe: time a two-frame pixel diff on the pinned capture path (lossless WebDriver frame, system-chrome bands excluded) — or record "pixel settle: unmeasured" | R02, R03 `[parallel R10]` | AC-3.2, AC-1.7 | Results §3 has either the timing distribution or the explicit unmeasured line |

### WP-R1 — M1 authoring + locator-ladder funnel (wave 1b)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| R13 | Author the **authoring skill prose** per spec §5 / CQ1: source `tooling/ldatm-authoring-skill/`, projections `.claude/skills/ldatm-authoring/` + `.cursor/skills/ldatm-authoring/`, new member-less family in `tooling/skill-sync/manifest.toml`; frontmatter marks it capability-rehearsal-scoped. Skill content: author one test from manual prose against a live Appium session into a flat throwaway script with ladder locators (id → text → structural → offset+under-tap), recording the authored rung per step; no app data in the skill | sign-off (CQ1) | AC-1.4, spec §5 | `skill_sync.py check` exit 0 with the new family; both projections byte-identical to source; grep of skill files finds no credential, screen content or APP-1 reference |
| R14 | Author the 3–5 pre-registered tests by a coding agent executing the skill against a live Appium session (WordPress iOS); enforce the per-test stop-loss; record agent + model + skill git commit per test; attempted-and-failed recorded, never swapped | R02, R13 | AC-1.1, AC-1.4 | Per-test provenance row (agent, model, skill commit, human minutes, model spend) in results §4; any stop-loss stop recorded as funnel failure |
| R15 | Replay each authored test 20× from fresh install + `reset-state.sh` SQL snapshot reset; record per step the resolving rung; per run pass/**amber**/fail + cause class (runner/test/data/environment/app); capture rule: one lossless WebDriver source, chrome bands excluded; record per-step latency, page-source cost, screenshot cost, session starts, WebDriverAgent stalls | R14 | AC-1.2, AC-1.3, AC-1.5, AC-1.6, AC-1.7 | 20 runs × n tests logged in `LDATm-subjects/`; amber never counted as pass; every failure classified before rates computed |
| R16 | Write results §4: funnel yield vs the pre-registered pass line (⌈2n/3⌉ three-consecutive-green, or as signed off), demand-side share (steps needing more than structural locators, with raw counts), latency/cost/stall tables | R15 | AC-1.8 | §4 complete; pass line applied as pre-registered; demand-side share present with counts |

### Close (wave 2)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| R17 | Close the results doc: every HV1–HV7 and H-analog row holds a value, a "not measured, because …" line, or a scope-shrink note; honesty-tag sweep; headline findings written; final hygiene check (repo diff has no capture/build/credential; G3-style search clean; `check_gate` green) | R08, R11, R12, R16 | AC-R.1, AC-R.3, AC-0.4 | No empty row, no untagged number; hygiene search finds nothing; this board updated to DONE with date |
