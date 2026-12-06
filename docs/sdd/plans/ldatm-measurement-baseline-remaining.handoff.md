# Handoff — measurement baseline, what remains

**Date:** 2026-11-20. **Start the next session here.** Law: [`../specs/ldatm-measurement-baseline.spec.md`](../specs/ldatm-measurement-baseline.spec.md). Board: [`ldatm-measurement-baseline.tasks.md`](ldatm-measurement-baseline.tasks.md). Earlier handoff for the publish failure and the readiness commands: [`ldatm-mb31-mb32.handoff.md`](ldatm-mb31-mb32.handoff.md).

Governance: OSS subject only, under `~/Documents/LDATm-subjects/` (no Git remote). No ADR 0018 spike. Indicative, never gate-2 evidence. `tooling/ldatm-authoring-skill/` stays byte-frozen. Do not print `.env`. Do not run `scripts/r18-serverwrite.py`; it truncates `captures/r18-serverwrite/r18-publish.log`.

`HEAD` on `main` is `d5d4d7c`. Two files are **uncommitted** and are the first thing to look at:

- `docs/research/mobile-test-automation-ldatm-measurement-baseline-results.md` — MB52 filled the batch tables
- `docs/sdd/plans/ldatm-measurement-baseline.tasks.md` — board claims MB52 done

This handoff is uncommitted too, until the owner asks for a commit.

## Implemented this session

| Id | Standing | Where it lives |
|---|---|---|
| MB00 | Done. Cursor hook probe removed, route not tested | committed with `654c005` |
| MB01 | Done. Hardening wave and pending documents | `654c005` |
| MB02, MB10–MB16, MB40, MB41 | Done. Fail-closed oracle, identity, readiness, authoring window, portable-script prose. Merged, worktree removed | lane `531c65e`, merge `1984599`, board `2ce4f82` |
| MB31 | **FAIL, class app.** Publish never leaves the device | `~/Documents/LDATm-subjects/captures/mb31-serverwrite/` |
| MB32 | Done. Readiness manifest and commands, outside Git | `~/Documents/LDATm-subjects/readiness/` |
| MB42 | Done. Induced category and media failures, permanent Users failure, write canary, gallery ready after restore. Used `provision --skip-boot` | `captures/mb42-readiness/results.json`. Board commit `3a0ae78` |
| MB43 | Done. Three 2026-11-18 passes stay `PASS` with empty gaps. Two pre-hardening passes turn `FAIL` | `captures/mb43-oracle/` |
| MB50 | Done. Empty results note committed before the batch | `b5035bc` |
| MB51 | Done. One Glance approval, `single`, Cursor / grok-4.7, skill tree clean at `b5035bc` | `runs/batch-20261120-011126/`. Board commit `d5d4d7c` |
| MB52 | Done on disk, **not committed** | script and note below |

## Batch `batch-20261120-011126`

Approved 2026-11-20T01:11:26Z. Ten intakes, one `approval.gate_token_sha256`, `run_profile` `single`, `provision.skill_tree.head` `b5035bc`, `dirty` false, `target.build` present.

| Tests | What happened |
|---|---|
| 01, 02, 03, 06, 07 | Readiness `failed`, check `write-canary`, cause `app`. No script |
| 09 users-screen-loads | Readiness `failed`, check `users-menu`, cause `app`. No script |
| 04 gallery-block | Authored, 11 steps. Replay `pass`. Verdict `PASS`, `evidence_gaps: []`, window `ok` 1650 s, `script_portable` true |
| 05 image-optimization | Authored, 4 steps. Replay `pass`. Verdict `PASS`, window `ok` 2120 s |
| 08 undo-redo | Authored, 12 steps. Replay `pass`. Verdict `PASS`, window `ok` 2977 s |
| 10 view-site | Authored, 3 steps. Replay `pass`. Verdict `PASS`, window `ok` 3566 s |

No replay needed a repeat. No contract miss. No dirty or unstamped run. The four authoring windows include the wait between provision and the later authoring session. That is what AC-MB4 measures. Do not treat them as stopwatch time at the keyboard.

Figures, from `~/Documents/LDATm-subjects/runs/batch-20261120-011126/measure_batch.py`, sha256 `8be4ea8a0b5f65031d4ddce853c8d6942c784ad7846bee1f0790dae301f47c20`:

- Earned PASS: **4**
- Readiness-blocked: **6** runs, **313.42** s
- DR-2: **not evaluated** (4 valid windows; the rule needs 5)
- DR-3: **4**, a record. Tests 04, 05, and 10 stayed `PASS`
- DR-4: not evaluated

The results note already contains these figures and still says tokens and cost for Cursor-authored runs are **not recoverable**.

## Why MB31 failed (do not re-litigate it)

Login on `accessing-accuracy-stunning-treating.trycloudflare.com` worked (`POST /xmlrpc.php`). Publish then showed "An error occured" / "Something went wrong". The phone logged `post-coordinator-post-publish-failed: remoteAPIUnavailable`. Apache saw no later app request. `wp_posts` stayed at the two seeded posts. The dead site had already been removed, and App Transport Security allows arbitrary loads, so those are not the cause. `PostRepository` throws that error when `forBlog` does not return a client the publish path accepts. Detail: `captures/mb31-serverwrite/NOTES.md`.

The write canary in `readiness/bin/ldatm_readiness.py` exits 1 because of that recorded failure. It does not tap Publish again. The Users check exits 1 because WordPress iOS 25.4.2 hides People on a self-hosted site.

## Do not start Wave 4

MB60–MB64 are the drift wave. The spec already closed it for this batch: MB31 failed, at most four scripts are green, and the gate is five. DR-4 stays "not evaluated". Running the control arm would not open the gate.

The owner's recorded branch is: the batch was an instrument shake-down and decides nothing. The next step is the owner's call.

## Remaining work

1. **Commit the uncommitted MB52 files** when the owner asks. Do not commit `~/Documents/LDATm-subjects/`. That tree has no remote. Do not commit `.env`, captures, or `__pycache__`.
2. **Record the drift gate stop** on the board: Wave 4 did not start; earned PASS is 4 against a gate of 5; DR-4 is not evaluated. That recorded stop is what MB70 is allowed to depend on.
3. **MB70 — close.** From `main`: `run_selftests.py`, `skill_sync.py check`, and `okf_lint.py` exit 0. `git diff tooling/ldatm-authoring-skill/` is empty. No capture, `.env`, or `__pycache__` is tracked. Mark the board `DONE` with the date. Because drift did not run, the next spec is **undecided — owner's call**, not a Tier-B name chosen by the agent.

MB60 is not the next task unless the owner explicitly overrides the gate. An override is a replan (`sdd-replan`), not a silent start of the control arm.

## Do not redo

- Do not click Glance again for `batch-20261120-011126`.
- Do not re-author the four scripts. They are in their run folders and are portable.
- Do not point a copied script at a new folder until `tunnel-host.txt` in that folder is a live host. Quick-tunnel names die when `cloudflared` exits. `ldatm_readiness.py tunnel-up` rewrites the host file for the run directory it is given.
- `runs/.active-run` was put back on `run-20261118-121627-10-view-site-from-my-site` after MB42. Check it before a new lifecycle run.
