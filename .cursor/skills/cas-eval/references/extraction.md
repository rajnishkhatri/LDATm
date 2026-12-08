# When a seam is inline

An inline seam (options built in a constructor, a result branch inside a
stream loop, an anonymous hook in the options literal) can't be imported and
called. There are two ways to test it. Try the first; it needs no app change.

## 1. Test it as it is: fake the SDK module

`node:test` can replace a module for one test file with `mock.module`. Replace
`@anthropic-ai/claude-agent-sdk` before importing the app, and the app's own
`query()` call gets a fake that records its options and plays back whatever
messages the test scripts. The test then reaches the inline seams through
those options (the hook callback, `canUseTool`, every option value) and
drives the stream loop with any result subtype or a thrown error. It tests the
real code, not a copy, and changes no app source. It does change app config:
the test script's flag and the `tsconfig.json` include. Propose both and wait
for the human's yes; in a repo that guards its manifests, say which check trips.

```ts
import { test, mock, before } from "node:test";
import assert from "node:assert/strict";
import type { Options, HookCallback, query as Query } from "@anthropic-ai/claude-agent-sdk";

const calls: Parameters<typeof Query>[0][] = [];
mock.module("@anthropic-ai/claude-agent-sdk", {
  namedExports: {
    query: ((args) => { calls.push(args); return (async function* () {})(); }) as typeof Query,
  },
});
// before(), not top-level await: a package without "type": "module" compiles tests as CommonJS.
before(async () => { await import("../src/agent"); }); // the module that calls query()

const options = (): Options => { assert.equal(calls.length, 1); return calls[0].options!; };
const guard = (): HookCallback => options().hooks!.PreToolUse![0].hooks[0];
// ...then the tier.md section 3 cases, calling guard()(pre(...), "t", opts)
```

Run it with the flag, which the test script must carry:

```bash
<the no-credentials prefix, SKILL.md step 3> <app>/node_modules/.bin/tsx --experimental-test-module-mocks --test '<app>/tests/**/*.test.ts'
```

Checked on a pilot app's inline `PreToolUse` guard: the app's own callback,
3 pass and 1 todo (the `..` path), `tsc` clean with the tests included.

Know its limits before choosing it:
- **Experimental.** It needs `--experimental-test-module-mocks` (check with
  `node --help | grep module-mocks`). Without the flag `mock.module` is not a
  function, so the test file throws before the app loads: it fails closed,
  never reaching the real SDK. Put the flag in the test command and say so in
  the report; if `{{eval_test_cmd}}` lacks it, propose the new value.
- **Importing runs the module's top level.** An entry file that calls
  `main()` runs it against the fake, which is fine. One that starts a server,
  exits the process or writes files at import time isn't: say so and use the
  extraction below.
- **The whole module is replaced.** Anything else the app imports from the
  SDK (`tool`, `createSdkMcpServer`) must be in `namedExports` too.
- Each test file runs in its own process, so mock once per file.

## 2. Propose an extraction to `cas-build`

When the fake can't reach a seam (side effects at import, a result branch
whose effect is only visible deep inside the app), or as the cleaner seam to
keep, propose the smallest app change that changes nothing at run time. That
change is `cas-build`'s and needs the human's yes:

- the options literal moves, unchanged, into an exported
  `buildAgentOptions()` that the constructor calls;
- the result branch moves into an exported function from result message to
  what the app sends or returns;
- the class that calls `query()` takes it as an **optional** parameter that
  defaults to the real one, so production constructs it exactly as before
  and a test passes a fake.

```ts
import { query as sdkQuery } from "@anthropic-ai/claude-agent-sdk";

export class AgentSession {
  constructor(private readonly queryFn: typeof sdkQuery = sdkQuery) {
    this.stream = this.queryFn({ prompt: this.queue, options: buildAgentOptions() });
  }
}
```

```ts
// tests: a fake query() that records the options and plays back messages.
const calls: Parameters<typeof sdkQuery>[0][] = [];
const fakeQuery = ((args) => {
  calls.push(args);
  return (async function* () { yield result("error_max_turns"); })();
}) as typeof sdkQuery;
const session = new AgentSession(fakeQuery);
```

A fake `query()` is not a live run: no model, no key, no cost. It lets a test
drive the stream loop with any subtype, a thrown error mid-stream, or a
closed input. Every test must pass the fake; one that forgets it reaches the
real SDK. Search the test files for a bare `new AgentSession()` before
reporting the tier as offline.

**Show the proposal works before asking.** You may apply it to a scratch copy
outside the repo (copy the app, link its `node_modules`), write the tests
there and run them. Report that as evidence for the proposal, labelled "on a
scratch copy", and keep it apart from the repo's result: until `cas-build`
lands the change in the app, the seam is still "untestable until extracted",
and those green tests test the copy. After it lands, point the same tests at
the app's exported functions and run them there.

A test that would fail against today's behavior (a chat that goes silent
after one error, a `close()` that never wakes a waiting reader) is written
the same way as any finding: kept, marked `todo` with its owner, or left
failing if the human prefers (tier.md section 7).
