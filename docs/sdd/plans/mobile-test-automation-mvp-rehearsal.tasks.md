# mobile-test-automation-mvp-rehearsal — Tasks

**Status: SPEC GATE OPEN — no task runs before sign-off** of [`mobile-test-automation-mvp-rehearsal.spec.md`](../specs/mobile-test-automation-mvp-rehearsal.spec.md) (light spec, throwaway carve-out; no separate plan document). Task IDs are `R01…R17`; the held boards (`T01–T43` spine, `A01–A45` ash) stay untouched and nothing here starts them.

**Order:** R01 (pre-registration, strictly first after sign-off) → R02–R05 (toolchain) → {R06–R08 (M2 census) ∥ R09–R12 (M3 vision)} → R13–R16 (M1 funnel) → R17 (results close). M3's corpus task R09 consumes R06/R07 captures as they land; M1 needs only R02 (and R13) — it is independent of M2/M3 *results*.

**Standing rules on every task:** all code, captures, templates, builds and credentials stay in `~/Documents/LDATm-subjects/` (AC-0.4/AC-0.5); every measured number lands in the results doc with an ADR 0018 honesty tag (AC-R.1); nothing reusable is built — flat throwaway scripts only (ADR 0018 E4 rule). `check_gate` (`python3 tooling/skill-sync/skill_sync.py check`) stays green at every repo commit.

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
