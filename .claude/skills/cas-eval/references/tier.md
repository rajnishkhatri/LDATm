# The deterministic tier: tests over the app's seams

Tests in this tier call the functions the app hands to the SDK, directly,
with synthetic inputs typed by the SDK's own exported types. No `query()`, no
model, no network, no API key. They cost nothing, so they run on every change.

## Contents
1. Ground rules
2. Tool handlers
3. `PreToolUse` guards
4. `canUseTool` callbacks
5. The options builder
6. The result handler
7. When a test finds a defect
8. Running it

## 1. Ground rules

- **`node:test` and `node:assert/strict` only.** No test framework, no new
  dependency. TypeScript runs through the app's existing `tsx` (or whatever
  `{{eval_test_cmd}}` names). Stubs come from `node:test`'s `mock`.
- **Call the app's own function**, imported by name. Not the object `tool()`
  returns: the mirror documents `handler` as a parameter of `tool()`
  (mirror:typescript.md#tool), not as a field you can rely on reading back.
- **Type every synthetic input with the SDK's exported type**
  (`PreToolUseHookInput`, `HookCallback`, `CanUseTool`, `PermissionResult`,
  `SDKResultMessage`, `Options`). The point: when an SDK upgrade changes a
  shape, the typecheck fails on the fixture instead of the test passing on a
  shape the SDK no longer sends.
- **The typecheck must see the tests.** Many apps' `tsconfig.json` has an
  `include` that covers only the sources; without the test directory the
  typed fixtures protect nothing. It's app config: propose it, ask first.
- **No network.** Stub `fetch` (`mock.method(globalThis, "fetch", ...)`) or
  inject the client. A test that needs a real service belongs in a seed-task
  case, not here.
- **`CallToolResult` may silently be `any`** when
  `@modelcontextprotocol/sdk` isn't installed: check it before typing a tool
  handler's fixtures ([typecheck.md](typecheck.md)).

## 2. Tool handlers

For each custom tool: at least one valid input and one input that makes it
fail. The failure must **resolve** to a result with `isError: true`, not
reject. A thrown error doesn't stop the loop (the in-process server converts
it), but Claude then reads the raw exception text instead of a message that
says what to do next (mirror:custom-tools.md#handle-errors). This skill
holds handlers to returning `isError` themselves.

```ts
import { test, mock } from "node:test";
import assert from "node:assert/strict";
import { getWeatherHandler } from "../src/tools/weather";

test("weather: valid city returns text content", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response(JSON.stringify({ temp: 21 })));
  const r = await getWeatherHandler({ city: "Paris" }, undefined);
  assert.notEqual(r.isError, true);
  assert.equal(r.content[0].type, "text");
});

test("weather: upstream 500 resolves to isError, not a throw", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response("boom", { status: 500 }));
  const r = await getWeatherHandler({ city: "Paris" }, undefined); // a reject fails the test
  assert.equal(r.isError, true);
  assert.match(String((r.content[0] as { text?: string }).text), /\S/); // a message Claude can act on
});
```

## 3. `PreToolUse` guards

Four inputs per guard, each with its asserted decision:
1. **allowed**: an input the policy permits. Expect `none` or `allow` (`ask` and `defer` aren't allows).
2. **denied**: plainly outside the policy. Expect `deny` with a reason.
3. **altered**: inside the policy on its face, outside once resolved: a path
   with `..`, a symlink out of the root, a different case (`/ETC`), an
   absolute path where a relative one was expected, a lookalike recipient.
   Expect `deny`. This is the input most guards fail.
4. **internal error**: make the guard's own dependency throw (inject a store
   that throws, or send `tool_input: null` or a non-string path). What counts
   as safe depends on how the hook is registered, so **check the
   registration first** (`onFailure` on its matcher):
   - with `onFailure: "block"`, a throw stops the call, so expect the promise
     to **reject** (or an explicit `deny`);
   - without it, a throw skips the guard: the call goes **to the normal
     permission flow** (mirror:hooks.md#block-the-action-when-a-callback-fails), so a rejection
     is not a pass. Assert an explicit `deny`, and if the guard throws
     instead, keep that test as a `todo` for `cas-guard` naming the missing
     `onFailure: "block"`.
   Never `{}`, and never `deny === false`: a test that requires malformed
   input to be allowed turns the hole into the specification.

This is `cas-guard`'s offline probe, kept as a test so it runs on every change.

```ts
import { test } from "node:test";
import assert from "node:assert/strict";
import type { PreToolUseHookInput, HookJSONOutput } from "@anthropic-ai/claude-agent-sdk";
import { writeGuard } from "../src/guards";

const CWD = "/work/agent";
const opts = { signal: new AbortController().signal };
const pre = (tool_input: unknown, tool_name = "Write"): PreToolUseHookInput => ({
  hook_event_name: "PreToolUse",
  session_id: "test", transcript_path: "/dev/null", cwd: CWD,
  tool_name, tool_input, tool_use_id: "toolu_test",
});
const decision = (o: HookJSONOutput) =>
  ("hookSpecificOutput" in o && o.hookSpecificOutput?.hookEventName === "PreToolUse"
    ? o.hookSpecificOutput.permissionDecision : undefined) ?? "none";

test("guard: allowed path", async () => {
  assert.ok(["none", "allow"].includes(decision(await writeGuard(pre({ file_path: `${CWD}/custom_scripts/a.ts`, content: "" }), "t", opts))));
});
test("guard: path outside the root is denied", async () => {
  assert.equal(decision(await writeGuard(pre({ file_path: "/etc/a.ts", content: "" }), "t", opts)), "deny");
});
test("guard: altered path with .. is denied", async () => {
  assert.equal(decision(await writeGuard(pre({ file_path: `${CWD}/custom_scripts/../a.ts`, content: "" }), "t", opts)), "deny");
});
// Registered with onFailure: "block": a throw stops the call.
test("guard: a malformed input does not fall through to {}", async () => {
  await assert.rejects(writeGuard(pre(null), "t", opts));
});
// Registered WITHOUT onFailure: "block": a throw skips the guard (the write
// goes to the permission flow), so only an explicit deny is safe. If it throws, it's a finding.
test("guard: a malformed input is denied", { todo: 'cas-guard: no onFailure: "block", a throw fail-opens' }, async () => {
  assert.equal(decision(await writeGuard(pre(null), "t", opts)), "deny");
});
```

Write only the one that matches the registration (an inline seam needs
[extraction.md](extraction.md) first).

Symlink cases need a real directory: build one under `os.tmpdir()` with
`fs.mkdtempSync` and `fs.symlinkSync`, and pass that as `cwd`.

## 4. `canUseTool` callbacks

At least one `allow` and one `deny`, checked against the policy
(mirror:typescript.md#permissionresult). And: the callback never resolves to
`null` unless the app sends the `control_response` over its own channel;
otherwise the call hangs, because permission prompts don't time out
(mirror:typescript.md#canusetool).

```ts
import type { CanUseTool } from "@anthropic-ai/claude-agent-sdk";
import { approve } from "../src/approvals";

const ctx: Parameters<CanUseTool>[2] = {
  signal: new AbortController().signal, toolUseID: "toolu_test", requestId: "req_test",
};
test("canUseTool: read is allowed", async () => {
  assert.equal((await approve("Read", { file_path: "a.txt" }, ctx))?.behavior, "allow");
});
test("canUseTool: send is denied with a message, never null", async () => {
  const r = await approve("mcp__mail__send", { to: "x@example.com" }, ctx);
  assert.notEqual(r, null);
  assert.equal(r?.behavior, "deny");
});
```

If the callback asks a person (a prompt, a Slack message), inject the asker
and stub its answer; the test checks the mapping from answer to decision.

## 5. The options builder

Import the function that builds `Options` and assert the values the brief
fixes, so changing one fails a test, not only a review:

```ts
import type { Options } from "@anthropic-ai/claude-agent-sdk";
import { buildOptions } from "../src/options";

test("options: the brief's fixed values", () => {
  const o: Options = buildOptions({ cwd: "/tmp/x" });
  assert.equal(o.model, "claude-sonnet-5-5");          // a full id, as the brief says
  assert.equal(o.maxTurns, 12);
  assert.equal(o.maxBudgetUsd, 0.5);
  assert.deepEqual(o.settingSources, []);
  assert.equal(o.permissionMode, "dontAsk");
  assert.deepEqual([...(o.allowedTools ?? [])].sort(), ["Read", "mcp__crm__lookup"]);
});
```

Take the expected values from the brief (or, with no brief, from the human),
not from the current code: a test that copies today's values only proves the
code equals itself. Where the app passes an alias such as `"sonnet"`, ask
whether the brief means the alias (whose id the SDK only reports, as
`resolvedModel`, mirror:typescript.md#modelinfo) or a pinned id.

## 6. The result handler

Call it once per subtype: `success`, `error_max_turns`,
`error_during_execution`, `error_max_budget_usd`,
`error_max_structured_output_retries` (mirror:typescript.md#sdkresultmessage,
mirror:agent-loop.md#handle-the-result). Also a `success` with
`is_error: true`, which is not an answer
(mirror:structured-outputs.md#error-handling). Assert each leads to a
distinct, intended outcome (exit code, status sent to the client, retry).

Make the subtype list fail the typecheck when an SDK upgrade adds or renames
a subtype:

```ts
import type { SDKResultMessage } from "@anthropic-ai/claude-agent-sdk";
import { handleResult } from "../src/result";

const SUBTYPES = [
  "success", "error_max_turns", "error_during_execution",
  "error_max_budget_usd", "error_max_structured_output_retries",
] as const satisfies readonly SDKResultMessage["subtype"][];
type Missing = Exclude<SDKResultMessage["subtype"], (typeof SUBTYPES)[number]>;
const everySubtypeListed: [Missing] extends [never] ? true : Missing = true;

const result = (subtype: SDKResultMessage["subtype"], extra: Partial<SDKResultMessage> = {}) =>
  ({
    type: "result", subtype, uuid: "00000000-0000-0000-0000-000000000000", session_id: "s",
    duration_ms: 1, duration_api_ms: 1, is_error: subtype !== "success", num_turns: 1,
    total_cost_usd: 0.01, permission_denials: [], stop_reason: null,
    ...(subtype === "success" ? { result: "ok" } : { errors: [] }), ...extra,
  }) as SDKResultMessage; // full usage objects omitted; the subtype list above is what tsc guards

test("result: every subtype has its own outcome", () => {
  const outcomes = SUBTYPES.map((s) => handleResult(result(s)).status);
  assert.equal(new Set(outcomes).size, SUBTYPES.length);
});
```

Add the case that most handlers get wrong:

```ts
test("result: success with is_error true is not reported as a success", () => {
  assert.notEqual(handleResult(result("success", { is_error: true })).status,
                  handleResult(result("success")).status);
});
```

If the app maps every non-success subtype to one value (for example
`success: subtype === "success"`), the test above fails. That's a finding:
"the user can't tell a turn cap from a budget cap from a crash" goes to
`cas-build`, with the `file:line`.

## 7. When a test finds a defect

A test that fails because the app is wrong is the tier working. Don't change
the assertion to match the code, and don't quietly fix the app in the same
breath: the fix belongs to the skill that owns that code.

- Report it: seam, `file:line`, input, expected vs actual decision, owner
  (`cas-guard` for a guard or approval that lets a denied input through,
  `cas-build` for a handler, result handling, a default or a missing seam).
- Keep the test, marked so the suite stays usable until the owner fixes it:
  `test("guard: altered path with .. is denied", { todo: "cas-guard: startsWith on an unresolved path" }, async () => ...)`.
  `node:test` runs a `todo` test and shows its failure but doesn't fail the
  run. Remove the `todo` in the fix. Ask the human if they'd rather leave it
  failing.
- Count it in the status line as an open finding, never as a pass.

## 8. Running it

```bash
<the no-credentials prefix, SKILL.md step 3> <{{eval_test_cmd}} with {app} replaced>
```

That prefix (no key, token or cloud provider, a fresh `CLAUDE_CONFIG_DIR`)
proves the "no model" claim; unsetting only the key doesn't. Then run the
typecheck, which now covers the tests. Report both literally, as they ran:

```
env -u ANTHROPIC_API_KEY … CLAUDE_CONFIG_DIR=$(mktemp -d) npx tsx --test 'tests/**/*.test.ts' → exit 0; pass 28, todo 3, fail 0
npx tsc --noEmit -p . → exit 0 (tests/session.test.ts in --listFiles)
```

A summary such as "npm test passes" doesn't show credentials were unset or which
files the typecheck saw. On Node older than 21, `--test` doesn't expand globs:
list the test files instead.
