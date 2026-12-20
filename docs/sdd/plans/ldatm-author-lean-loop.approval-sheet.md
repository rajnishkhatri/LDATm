---
type: plan
title: 'Approval sheet: track A, step 2 — the lean loop'
description: >-
  One page for the owner's sitting on unit A2, the lean non-Claude Author
  loop. 26 items, each with an id, a recommendation and its trade-off: the
  five documents, the package question, the files the eval binding names and
  the eval version that follows, the owner's files with their exact proposed
  text, every clarify default taken, and what stays unproven. The owner
  answered all 26 on 2026-12-20, and each row holds the answer in the
  owner's words. No default was changed. The build has not started.
tags: [sdd, plan, approval, mobile-test-automation, ldatm, author, model-neutral]
---

# Approval sheet: track A, step 2 — the lean loop

**The owner answered all 26 items on 2026-12-20.** Each item was put as its own choice question and answered on screen by choosing an option. The last column of each table holds the option the owner chose, word for word. The questions were asked in the session that ran the sitting, whose transcript holds each question and answer; they were relayed to the session that wrote this sheet, which recorded them here.

**No default was changed,** so no criterion, task or number changed. **The build has not started.** Whether and when it starts is decided with the other two units.

**In one paragraph.** The unit adds a third Author loop: our own turn loop over an OpenAI-compatible endpoint, with no new package, behind the unchanged port. No provider or model is named. The build proves it on written responses only, with no key and no device. Its first wave fixes open readings 1 and 10 of step 1.

## A. The documents

| Id | Item | Recommendation | Trade-off | Owner's answer, 2026-12-20 |
|---|---|---|---|---|
| S1 | [The spec](../specs/ldatm-author-lean-loop.spec.md) | Accept | 11 criteria groups, failure paths first. It reads two accepted rules by reference (C3, C8) | "Accept the spec" |
| S2 | [The plan](ldatm-author-lean-loop.plan.md) | Accept | One new folder; the port and the driver don't change. One new seam, the model client | "Accept the plan" |
| S3 | [The task list](ldatm-author-lean-loop.tasks.md) | Accept | Six waves, 43 tasks, then one review session and one fix session. About six build sessions | First "Walk me through it"; after the walk-through of the six waves, the limits and what is left to the owner, asked again: "Accept the tasks" |
| S4 | [ADR 0030](../../architecture/adrs/application/mobile-test-automation/0030-run-our-own-author-loop-over-an-openai-compatible-endpoint.md), Proposed when asked | Accept | We own a loop: no streaming, no context trimming, an estimated spend cap. In return: no package, no pinned provider | "Accept ADR 0030" |
| S5 | [The permission policy](ldatm-author-lean-loop.permission-policy.md), not approved when asked | Approve | One layer of tool rules where Claude has two. Everything the model reads goes to the endpoint a row names | "Approve the policy" |

## B. Packages

| Id | Item | Recommendation | Trade-off | Owner's answer, 2026-12-20 |
|---|---|---|---|---|
| P1 | New packages: **none.** The two runtime packages stay `@anthropic-ai/claude-agent-sdk` 0.3.337 and `zod` 4.6.7 | Confirm | HTTP by Node's own `fetch`. We write retries and parsing ourselves | "Confirm: none" |

## C. Files the eval binding names, and the eval version

| Id | Item | Recommendation | Trade-off | Owner's answer, 2026-12-20 |
|---|---|---|---|---|
| E1 | `adapters/claude-sdk/tools-sdk.ts` changes: the tool input shapes and the result wording move to `src/tool-shapes.ts` and `src/tool-text.ts`, which both model loops import (`CQ-LL6`) | Accept | One copy, so the second model gets Claude's schemas and refusal words and they can't drift. Cost: it touches a Claude file and starts an eval version, though nothing Claude reads changes (step 1's parity record holds that). The other way: a hand-written copy in the lean folder, about 250 more lines, no Claude file touched | "Accept the move" |
| E2 | The stage contract table gains one name, `lean-conversation.json` (`CQ-LL7`). It is a data file in the helpers bundle | Accept | The table stays the full list of what the author stage may leave. Cost: any change under the helpers bundle starts an eval version. The other way: leave the table, and let the lean probe's own folder check allow that name | "Accept the new name" |
| E3 | **One eval version, cut once by the owner after the run.** It starts from E1, E2 and F2 together | Accept | One version instead of three. Until it is cut, runs made on the new code have no version of their own. Adding paths to `version_files` may by itself change the version id | "One version, after the run" |

## D. The owner's files, with the exact proposed text

| Id | File | Recommendation | Exact text, and trade-off | Owner's answer, 2026-12-20 |
|---|---|---|---|---|
| F1 | `.ldatm/model-profiles.json`, new | Create as written | `{"schema": 1, "profiles": []}` and a final newline. An empty table: no provider is named. A row is the owner's later edit | "Create it as written" |
| F2 | The subjects workspace's `.eval/binding.toml`, lines 15 and 16 | Accept, applied in the last wave | Below. Three paths are added to each line. Without them, a change to what the second model reads would start no version | "Accept, in the last wave" |
| F3 | `.sdd/binding.toml` | No change | The gates stay as they are | "Confirm: no change" |
| F4 | The CI workflow | No change | CI still doesn't run the viewer's tests; `test_gate` does. Adding them to CI is offered and not taken | "Confirm: no change". The other option, adding the viewer's tests to CI, was not taken |

**F2, line 15:**

```toml
prompt_files = ["tooling/ldatm-skills-bundle/ldatm-*/*", "AGENTS.md", ".cursor/rules/architecture-principles.mdc", "tooling/ldatm-app/prompts/*", "tooling/ldatm-app/src/tools.ts", "tooling/ldatm-app/src/adapters/claude-sdk/tools-sdk.ts", "tooling/ldatm-app/src/plan-schema.ts", "tooling/ldatm-app/src/tool-shapes.ts", "tooling/ldatm-app/src/tool-text.ts", "tooling/ldatm-app/src/adapters/lean/tool-defs.ts"]
```

**F2, line 16:**

```toml
version_files = ["tooling/ldatm-skills-bundle/*", "AGENTS.md", ".cursor/rules/architecture-principles.mdc", ".ldatm/binding.toml", "tooling/ldatm-app/prompts/*", "tooling/ldatm-app/src/tools.ts", "tooling/ldatm-app/src/adapters/claude-sdk/tools-sdk.ts", "tooling/ldatm-app/src/plan-schema.ts", "tooling/ldatm-app/src/tool-shapes.ts", "tooling/ldatm-app/src/tool-text.ts", "tooling/ldatm-app/src/adapters/lean/tool-defs.ts"]
```

## E. Clarify defaults taken

Each was taken so the documents could be finished. `CQ-LL6` is E1 and `CQ-LL7` is E2. The owner kept every one.

| Id | Default taken | Trade-off, and the other choice | Owner's answer, 2026-12-20 |
|---|---|---|---|
| C1 | The loop is named `lean`, label `ldatm-app/lean` (`CQ-LL1`) | A name only. It appears in every lean run's record, so it is cheap to change now and costly later | "Keep 'lean'" |
| C2 | The profile table lives in this repository, shipped empty (`CQ-LL2`) | Git shows who added a provider and when. The address and the key's variable name are not secrets. Other: the subjects workspace, with no review history | "In this repository" |
| C3 | A paused conversation is one file in the run folder, written through a store. "An adapter writes no file" (AC-AP7.7) is read as "opens no file itself" (`CQ-LL3`) | The run folder stays the whole record of a paused run. It holds screen text in clear, as `sources/` already does. Other: a folder outside the run | "One file in the run folder" |
| C4 | A reply with no token counts ends the run (`CQ-LL4`) | A run is never uncapped. A provider that reports no usage can't be used. Other: estimate from the text's length and go on | "End the run" |
| C5 | A profile row runs on fixtures only unless it says `device_runs: true` (`CQ-LL5`) | A new provider can't drive a device by default. One more field to set for a device run | "Fixtures only by default" |
| C8 | Reading 1 is fixed in the viewer: a call with no partner by id is paired by segment, part, name and input (`CQ-LL8`) | No change to the Claude path or its approved policy. One of step 1's viewer tests changes its assertions on the doubled call. Other: carry the SDK's id through the Claude adapter, which changes SDK options | "In the viewer" |
| C9 | No recorder for replay files now (`CQ-LL9`) | Nothing to record until a provider is named. The owner's first live probe isn't saved for replay | "No recorder now" |
| C10 | The numbers: 3 attempts, 120 s an attempt, 60 s longest wait, 4 MB a reply, 4 096 output tokens, 900 lines for the folder, which was 700 when this row was answered (`CQ-LL10`) | First guesses. The brainstorm said "under 400 lines" for the loop alone; 700 covers the whole folder | "Accept the numbers". Then, 2026-12-20, during the build, asked what the folder's line limit should be: "Raise it to 900 (Recommended)" |
| C11 | With `--replay`, the model must be `replay` (`CQ-LL11`) | A replayed run is never counted with a real model's runs | "Yes, always 'replay'" |
| C12 | A row for a host off this machine needs the date the owner accepted the provider's data terms (`CQ-LL12`) | The app records the owner's yes; it can't check the terms. A loopback host needs none | "Yes, require the date" |

## F. What stays unproven

| Id | Item | Recommendation | Trade-off | Owner's answer, 2026-12-20 |
|---|---|---|---|---|
| U1 | **H9: that a non-Claude model can author a test.** The build shows the loop on written responses only | Acknowledge | Proving it needs a named provider, a key and a paid run, which are the owner's after the build. The last wave leaves a runbook | "Acknowledged" |
| U2 | That a real endpoint accepts the request: the generated tool schemas, the output-limit field, the one-call-per-reply flag | Acknowledge | "OpenAI-compatible" differs between providers. Found only in a live probe | "Acknowledged" |
| U3 | That the spend estimate is close to a bill, and that a model follows the resume prompt written for Claude | Acknowledge | Both are measured only on a live run. The turn cap and the time cap don't depend on either | "Acknowledged" |

**Not on this sheet, because nothing here builds on them:** T4, T7-c, T8-e and T9-d stay open. Step 1's other open readings stay carried.
