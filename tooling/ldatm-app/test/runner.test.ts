import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

import { invokePreToolUseHook, registeredPreToolUseHooks, SKIP_DEFERRED_ON_RESUME } from "../src/adapters/claude-sdk/options.js";
import { readPrompt, recallPrompt } from "../src/adapters/claude-sdk/resume.js";
import { loopEvents, type LoopEvent, type QueryFn, type QueryInput, type TimerFn } from "../src/adapters/claude-sdk/stream.js";
import { parseAuthorArgs } from "../src/args.js";
import type { RunPorts } from "../src/cli.js";
import { runClaude } from "./support/claude-run.js";
import type { ExecFileFn } from "../src/tools.js";
import { classifyApiError, type ApiFaultClass } from "../src/api-error.js";

// These tests drive the real tool handlers the runner registers, through a scripted query,
// the same path a live run takes. No model is called and no key is needed.

const PROSE = "Open the editor.\nAdd a gallery block.\n";

interface World {
  root: string;
  subjects: string;
  run: string;
  intakeBytes: Buffer;
}

function world(): World {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "aa-runner-"));
  const subjects = path.join(root, "subjects");
  const app = path.join(subjects, "binaries", "ios", "WordPress.app");
  fs.mkdirSync(app, { recursive: true });
  const run = path.join(subjects, "runs", "run-1");
  fs.mkdirSync(run, { recursive: true });
  const prose = path.join(subjects, "prose", "case.md");
  fs.mkdirSync(path.dirname(prose), { recursive: true });
  fs.writeFileSync(prose, PROSE);
  const intake = {
    schema_version: "1.0",
    run_id: "run-20261208-aa",
    started_at: "2026-12-08T00:00:00Z",
    finished_at: "2026-12-08T00:00:01Z",
    duration_s: 1,
    test_source: { kind: "prose", path: prose },
    target: {
      platform: "ios",
      app_path: app,
      device_name: "iPhone 16",
      udid: "SIM-UDID-1",
      platform_version: "18.0",
      appium_url: "http://127.0.0.1:4723",
      login_profile: null,
    },
    credentials: { env_path: "/tmp/.env", keys_present: ["WP_ADMIN_PASS"] },
    run_profile: "single",
    policies: {
      on_subject_unreachable: "stop",
      on_unlocated_step: "resolve_studio",
      on_weaker_rung: "amber_continue",
      stop_loss_minutes: 60,
      stop_loss_usd: 25,
    },
    approval: { approved_by: "hitl", approved_at: "2026-12-08T00:00:00Z", channel: "http_post" },
    provision: { status: "ready", pins_verified: true, pin_deviations: [], session_boot_s: 1 },
  };
  fs.writeFileSync(path.join(run, "intake.json"), `${JSON.stringify(intake)}\n`);
  return { root, subjects, run, intakeBytes: fs.readFileSync(path.join(run, "intake.json")) };
}

type Reply = { code: number; stdout?: string };
type Responder = Reply | ((options: { signal?: AbortSignal }) => Promise<Reply>);

/** A fake Python helper. `schema_check` always passes; other subcommands answer from the script. */
function helpers(script: Record<string, Responder> = {}): {
  execFile: ExecFileFn;
  spawned: Array<{ sub: string; signal?: AbortSignal; args: readonly string[]; input?: string }>;
} {
  const spawned: Array<{ sub: string; signal?: AbortSignal; args: readonly string[]; input?: string }> = [];
  const execFile: ExecFileFn = async (_file, args, options) => {
    const at = args.findIndex((arg) => arg.endsWith(".py"));
    if (path.basename(args[at] ?? "") === "schema_check.py") return { code: 0, stdout: "OK intake\n", stderr: "" };
    const sub = args[at + 1] ?? "";
    spawned.push({ sub, signal: options.signal, args: args.slice(at + 1), ...(options.input !== undefined ? { input: options.input } : {}) });
    const entry = script[sub] ?? { code: 0 };
    const reply = typeof entry === "function" ? await entry(options) : entry;
    return { code: reply.code, stdout: reply.stdout ?? "", stderr: "" };
  };
  return { execFile, spawned };
}

type Call = (name: string, args?: Record<string, unknown>) => Promise<{ isError: boolean; text: string }>;

/** A scripted query: `body` calls the registered handlers and yields what the SDK would. */
function scripted(body: (call: Call, input: QueryInput) => AsyncGenerator<LoopEvent>): {
  query: QueryFn;
  seen: QueryInput[];
} {
  const seen: QueryInput[] = [];
  const query: QueryFn = (input) => {
    seen.push(input);
    const call: Call = async (name, args = {}) => {
      const def = input.tools.find((item) => item.name === name);
      assert.ok(def, `no registered tool ${name}`);
      const out = await def.handler(args, {});
      const text = out.content.map((block) => (block.type === "text" ? block.text : "")).join("");
      return { isError: out.isError === true, text };
    };
    return body(call, input);
  };
  return { query, seen };
}

/** What the SDK does once its abort controller fires: the iteration rejects. */
function throwIfAborted(input: QueryInput): void {
  if (input.options.abortController?.signal.aborted) {
    const err = new Error("Claude Code process aborted by user");
    err.name = "AbortError";
    throw err;
  }
}

function result(
  subtype: Extract<LoopEvent, { type: "result" }>["subtype"],
  extra: Partial<Extract<LoopEvent, { type: "result" }>> = {},
): LoopEvent {
  return { type: "result", subtype, session_id: "sess-1", num_turns: 4, total_cost_usd: 1.5, is_error: false, ...extra };
}

/** A timer the test fires by hand. */
function handTimer(): { timer: TimerFn; fire: () => void; ms: number[]; cancelled: number } {
  const state = { fire: (): void => {}, ms: [] as number[], cancelled: 0 };
  const timer: TimerFn = (fire, ms) => {
    state.fire = fire;
    state.ms.push(ms);
    return () => {
      state.cancelled += 1;
    };
  };
  return {
    timer,
    fire: () => state.fire(),
    get ms() {
      return state.ms;
    },
    get cancelled() {
      return state.cancelled;
    },
  };
}

function meta(run: string): { status?: string; failure_reason?: string } {
  const file = path.join(run, "author-meta.json");
  if (!fs.existsSync(file)) return {};
  return JSON.parse(fs.readFileSync(file, "utf8")) as { status?: string; failure_reason?: string };
}

interface SessionRecord {
  session_id?: string;
  turn_count?: number;
  spend_usd?: number;
  ended_by?: string;
  active_s?: number;
  tool_calls?: Array<{ name: string; exit_code: number }>;
}

function session(run: string): SessionRecord {
  return JSON.parse(fs.readFileSync(path.join(run, "agent-session.json"), "utf8")) as SessionRecord;
}

async function run(box: World, ports: RunPorts, fixtureSource?: string, resume = false): Promise<number> {
  const logs: string[] = [];
  const code = await runClaude(
    {
      runDir: box.run,
      subjectsRoot: box.subjects,
      model: "model-m",
      ...(fixtureSource !== undefined ? { fixtureSource } : {}),
      ...(resume ? { resume: true } : {}),
    },
    { timer: handTimer().timer, log: (line) => logs.push(line), ...ports },
  );
  // AC-AA5.1: intake.json stays byte-identical on every ending.
  assert.deepEqual(fs.readFileSync(path.join(box.run, "intake.json")), box.intakeBytes);
  return code;
}

async function inWorld(body: (box: World) => Promise<void>): Promise<void> {
  const box = world();
  try {
    await body(box);
  } finally {
    fs.rmSync(box.root, { recursive: true, force: true });
  }
}

const ACT = { step_index: 0, candidate_id: "c1", rung: "id", gesture: "tap", prose_ref: 1, expect: "leave", confidence: 0.9, reason: "the label" };

test("start-record runs after the gate and before the first model call (AC-AS12.4)", async () => {
  await inWorld(async (box) => {
    const helper = helpers();
    const fake = scripted(async function* () {
      yield result("success");
    });
    await run(box, { execFile: helper.execFile, query: fake.query });
    assert.equal(fake.seen.length, 1);
    assert.equal(helper.spawned[0]?.sub, "start-record");
    assert.ok(helper.spawned[0]?.args.includes(box.run));
  });
});

test("a failing start-record ends start_record_unavailable with zero model calls (AC-AS12.2)", async () => {
  await inWorld(async (box) => {
    const helper = helpers({ "start-record": { code: 2, stdout: `${JSON.stringify({ failure_reason: "start_record_unavailable" })}\n` } });
    const fake = scripted(async function* () {
      yield result("success");
    });
    const code = await run(box, { execFile: helper.execFile, query: fake.query });
    assert.equal(code, 3);
    assert.equal(fake.seen.length, 0);
    assert.equal(meta(box.run).status, "attempted_and_failed");
    assert.equal(meta(box.run).failure_reason, "start_record_unavailable");
    assert.equal(fs.existsSync(path.join(box.run, "agent-session.json")), false);
  });
});

test("parseArgs takes run-dir, subjects-root and model", () => {
  assert.deepEqual(parseAuthorArgs(["--run-dir", "/r", "--subjects-root", "/s", "--model", "m"]), {
    runDir: "/r",
    subjectsRoot: "/s",
    model: "m",
  });
  assert.deepEqual(
    parseAuthorArgs(["--run-dir", "/r", "--subjects-root", "/s", "--model", "m", "--fixture-source", "/f"]),
    { runDir: "/r", subjectsRoot: "/s", model: "m", fixtureSource: "/f" },
  );
});

test("a refused gate exits 2 with no query, at most one schema_check, and the reason logged", async () => {
  await inWorld(async (box) => {
    const helper = helpers();
    const fake = scripted(async function* () {});
    const logs: string[] = [];
    const code = await run(box, {
      execFile: helper.execFile,
      allowlistPath: path.join(box.root, "missing-allowlist.txt"),
      query: fake.query,
      log: (line) => logs.push(line),
    });
    assert.equal(code, 2);
    assert.equal(fake.seen.length, 0);
    assert.equal(helper.spawned.length, 0);
    assert.equal(fs.existsSync(path.join(box.run, "agent-session.json")), false);
    assert.match(logs.join("\n"), /^refused before any model call: allowlist missing/m);
  });
});

test("the user prompt carries the prose, the run and the key names, not the system prompt", async () => {
  await inWorld(async (box) => {
    const fake = scripted(async function* () {
      yield result("success");
    });
    await run(box, { execFile: helpers().execFile, query: fake.query });
    const input = fake.seen[0];
    assert.ok(input);
    assert.notEqual(input.prompt, input.options.systemPrompt);
    assert.equal(input.options.env?.[SKIP_DEFERRED_ON_RESUME], undefined, "only a resume skips a deferred call");
    const prompt = input.prompt;
    assert.equal(typeof prompt, "string", "a first run sends one string prompt");
    if (typeof prompt !== "string") return;
    assert.ok(prompt.includes(PROSE.trimEnd()));
    assert.ok(prompt.includes("run-20261208-aa"));
    assert.ok(prompt.includes("WP_ADMIN_PASS"));
    for (const hidden of [box.run, "--run-dir", "--profile", "--model", "--agent"]) {
      assert.equal(prompt.includes(hidden), false, hidden);
    }
  });
});

test("an authored run exits 0, writes no meta, and records the ordered tool calls", async () => {
  await inWorld(async (box) => {
    const fake = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-a" };
      assert.equal((await call("observe", { step_index: 0 })).isError, false);
      assert.equal((await call("finalize")).isError, false);
      yield result("success", { session_id: "sess-a", num_turns: 6, total_cost_usd: 2.25 });
    });
    const code = await run(box, { execFile: helpers().execFile, query: fake.query });
    assert.equal(code, 0);
    assert.equal(fs.existsSync(path.join(box.run, "author-meta.json")), false);
    // IB31: every record carries the active time the wall clock counted, paused time excluded.
    const { active_s: active, ...record } = session(box.run);
    assert.equal(typeof active, "number");
    assert.ok((active as number) >= 0);
    assert.deepEqual(record, {
      session_id: "sess-a",
      model_id: "model-m",
      turn_count: 6,
      spend_usd: 2.25,
      spend_label: "estimate",
      ended_by: "authored",
      tool_calls: [
        { name: "observe", exit_code: 0 },
        { name: "finalize", exit_code: 0 },
      ],
    });
  });
});

test("finalize seals onto the ledger under --subjects-root (AC-IB7.3)", async () => {
  await inWorld(async (box) => {
    const helper = helpers();
    const finalizeArgs: string[][] = [];
    const execFile: ExecFileFn = async (file, args, options) => {
      if (args.includes("finalize")) finalizeArgs.push([...args]);
      return helper.execFile(file, args, options);
    };
    const fake = scripted(async function* (call) {
      assert.equal((await call("finalize")).isError, false);
      yield result("success");
    });
    assert.equal(await run(box, { execFile, query: fake.query }), 0);
    assert.equal(finalizeArgs.length, 1);
    const at = finalizeArgs[0].indexOf("--ledger");
    assert.equal(finalizeArgs[0][at + 1], path.join(box.subjects, "ledger", "authored.jsonl"));
  });
});

test("resolve_studio from a handler aborts the query, refuses the next call, and keeps its reason", async () => {
  await inWorld(async (box) => {
    const helper = helpers({ observe: { code: 4, stdout: "resolve_studio: blind control\n" } });
    let abortedAfterTerminal = false;
    let second = { isError: false, text: "" };
    const fake = scripted(async function* (call, input) {
      await call("observe", { step_index: 0 });
      abortedAfterTerminal = input.options.abortController?.signal.aborted === true;
      second = await call("act", ACT);
      // Even if a result still arrives, the terminal ending stands.
      yield result("success");
    });
    const code = await run(box, { execFile: helper.execFile, query: fake.query });
    assert.equal(code, 3);
    assert.equal(abortedAfterTerminal, true);
    assert.equal(second.isError, true);
    assert.match(second.text, /was not run: the run already ended/);
    assert.deepEqual(
      helper.spawned.map((item) => item.sub),
      ["start-record", "observe"],
    );
    assert.equal(meta(box.run).failure_reason, "resolve_studio: blind control");
    assert.equal(meta(box.run).status, "attempted_and_failed");
    assert.equal(session(box.run).ended_by, "resolve_studio");
    assert.deepEqual(session(box.run).tool_calls, [
      { name: "observe", exit_code: 4 },
      { name: "act", exit_code: 2 },
    ]);
  });
});

test("login_profile_miss from stamp aborts and the SDK's abort rejection does not replace it", async () => {
  await inWorld(async (box) => {
    const stdout = `${JSON.stringify({ reason: "login_profile_miss: steps", result: "refused" })}\n`;
    const helper = helpers({ stamp: { code: 2, stdout } });
    const fake = scripted(async function* (call, input) {
      await call("stamp");
      await call("finalize");
      throwIfAborted(input);
      yield result("success");
    });
    const code = await run(box, { execFile: helper.execFile, query: fake.query });
    assert.equal(code, 3);
    assert.deepEqual(
      helper.spawned.map((item) => item.sub),
      ["start-record", "stamp"],
    );
    assert.equal(meta(box.run).failure_reason, "login_profile_miss: steps");
    assert.equal(session(box.run).ended_by, "login_profile_miss");
  });
});

test("no_progress from the helper's meta ends the run and leaves the meta as the helper wrote it", async () => {
  await inWorld(async (box) => {
    const written = `${JSON.stringify({ status: "attempted_and_failed", failure_reason: "no_progress: breaker" })}\n`;
    const helper = helpers({
      act: async () => {
        fs.writeFileSync(path.join(box.run, "author-meta.json"), written);
        return { code: 3 };
      },
    });
    const fake = scripted(async function* (call, input) {
      await call("act", ACT);
      throwIfAborted(input);
    });
    const code = await run(box, { execFile: helper.execFile, query: fake.query });
    assert.equal(code, 3);
    assert.equal(fs.readFileSync(path.join(box.run, "author-meta.json"), "utf8"), written);
    assert.equal(session(box.run).ended_by, "no_progress");
  });
});

test("each result subtype maps to its plan §4 ending", async () => {
  const cases: Array<{ name: string; event: LoopEvent; code: number; ended: string; reason: string }> = [
    { name: "max_turns", event: result("error_max_turns", { num_turns: 150 }), code: 3, ended: "max_turns", reason: "max_turns: 150" },
    {
      name: "stop_loss_usd",
      event: result("error_max_budget_usd", { total_cost_usd: 24 }),
      code: 3,
      ended: "stop_loss_usd",
      reason: "stop_loss_usd: 24 of 24",
    },
    {
      name: "success without finalize",
      event: result("success"),
      code: 3,
      ended: "ended_without_finalize",
      reason: "no_progress: loop ended without finalize",
    },
    {
      name: "success with is_error",
      event: result("success", { is_error: true }),
      code: 1,
      ended: "runner_error",
      reason: "no_progress: runner_error SDKResult",
    },
    {
      // Changed by AP21 (spec AC-AP2.1): this event exited 1 as a runner error until 2026-12-19.
      name: "success with is_error and the API's own text (2026-12-15, a usage limit)",
      event: result("success", { is_error: true, api_error: "unknown", api_error_text: "API Error: 400 You have reached your specified API usage limits." }),
      code: 4,
      ended: "api_usage_limit",
      reason: "api_usage_limit: unknown: API Error: 400 You have reached your specified API usage limits.",
    },
    {
      name: "success with is_error and an unknown code with other text stays a runner error",
      event: result("success", { is_error: true, api_error: "unknown", api_error_text: "API Error: 400 usage limits" }),
      code: 1,
      ended: "runner_error",
      reason: "no_progress: runner_error SDKResult (unknown: API Error: 400 usage limits)",
    },
    {
      name: "refusal",
      event: result("success", { stop_reason: "refusal" }),
      code: 1,
      ended: "runner_error",
      reason: "no_progress: runner_error refusal",
    },
    {
      name: "error_during_execution",
      event: result("error_during_execution", { is_error: true }),
      code: 1,
      ended: "runner_error",
      reason: "no_progress: runner_error error_during_execution",
    },
    {
      name: "structured output retries",
      event: result("error_max_structured_output_retries", { is_error: true }),
      code: 3,
      ended: "ended_without_finalize",
      reason: "no_progress: loop ended without finalize",
    },
  ];
  for (const item of cases) {
    await inWorld(async (box) => {
      const fake = scripted(async function* () {
        yield item.event;
      });
      const code = await run(box, { execFile: helpers().execFile, query: fake.query });
      assert.equal(code, item.code, item.name);
      assert.equal(session(box.run).ended_by, item.ended, item.name);
      assert.equal(meta(box.run).failure_reason, item.reason, item.name);
      assert.equal(meta(box.run).status, "attempted_and_failed", item.name);
    });
  }
});

test("a finalize that exited 0 makes the run authored whatever result follows", async () => {
  for (const after of [result("error_max_turns", { num_turns: 150 }), result("success", { is_error: true })]) {
    await inWorld(async (box) => {
      const fake = scripted(async function* (call) {
        await call("finalize");
        yield after;
      });
      const code = await run(box, { execFile: helpers().execFile, query: fake.query });
      assert.equal(code, 0, after.type === "result" ? after.subtype : "");
      assert.equal(session(box.run).ended_by, "authored");
      assert.equal(fs.existsSync(path.join(box.run, "author-meta.json")), false);
    });
  }
});

test("the wall-clock timer is set at stop_loss_minutes + 2, aborts a running loop, and is cancelled", async () => {
  await inWorld(async (box) => {
    const clock = handTimer();
    let minute = 0;
    let abortedByTimer = false;
    const fake = scripted(async function* (call, input) {
      yield { type: "session", session_id: "sess-clock" };
      await call("observe", { step_index: 0 });
      minute = 62;
      clock.fire();
      abortedByTimer = input.options.abortController?.signal.aborted === true;
      throwIfAborted(input);
      yield result("success");
    });
    const code = await run(box, {
      execFile: helpers().execFile,
      query: fake.query,
      timer: clock.timer,
      now: () => minute * 60_000,
    });
    assert.deepEqual(clock.ms, [62 * 60_000]);
    assert.equal(abortedByTimer, true);
    assert.equal(clock.cancelled, 1);
    assert.equal(code, 3);
    assert.equal(meta(box.run).failure_reason, "stop_loss_minutes: 62");
    assert.equal(session(box.run).ended_by, "stop_loss_minutes");
    assert.equal(session(box.run).session_id, "sess-clock");
  });
});

test("the wall clock keeps a helper's no_progress reason", async () => {
  await inWorld(async (box) => {
    const original = `${JSON.stringify({ status: "attempted_and_failed", failure_reason: "no_progress: helper" })}\n`;
    fs.writeFileSync(path.join(box.run, "author-meta.json"), original);
    const clock = handTimer();
    const fake = scripted(async function* (_call, input) {
      clock.fire();
      throwIfAborted(input);
    });
    const code = await run(box, { execFile: helpers().execFile, query: fake.query, timer: clock.timer });
    assert.equal(code, 3);
    assert.equal(fs.readFileSync(path.join(box.run, "author-meta.json"), "utf8"), original);
    assert.equal(session(box.run).ended_by, "stop_loss_minutes");
  });
});

test("a helper that hangs is killed through the run's abort signal when the clock fires", async () => {
  await inWorld(async (box) => {
    const clock = handTimer();
    const helper = helpers({
      act: (options) =>
        new Promise<Reply>((_resolve, reject) => {
          const signal = options.signal;
          if (!signal) {
            reject(new Error("the helper got no abort signal"));
            return;
          }
          signal.addEventListener("abort", () => reject(Object.assign(new Error("killed"), { name: "AbortError" })), {
            once: true,
          });
        }),
    });
    let out = { isError: false, text: "" };
    const fake = scripted(async function* (call, input) {
      const pending = call("act", ACT);
      await new Promise((resolve) => setImmediate(resolve));
      clock.fire();
      out = await pending;
      throwIfAborted(input);
    });
    const code = await run(box, { execFile: helper.execFile, query: fake.query, timer: clock.timer });
    assert.equal(code, 3);
    assert.equal(out.isError, true);
    assert.equal(helper.spawned[0]?.signal?.aborted, true);
    assert.equal(session(box.run).ended_by, "stop_loss_minutes");
    assert.deepEqual(session(box.run).tool_calls, [{ name: "act", exit_code: 1 }]);
  });
});

test("a helper that cannot spawn is a runner fault: exit 1 and the query is aborted", async () => {
  await inWorld(async (box) => {
    const helper = helpers({
      observe: async () => {
        throw Object.assign(new Error("spawn /venv/bin/python ENOENT"), { code: "ENOENT" });
      },
    });
    let out = { isError: false, text: "" };
    let aborted = false;
    const fake = scripted(async function* (call, input) {
      out = await call("observe", { step_index: 0 });
      aborted = input.options.abortController?.signal.aborted === true;
      throwIfAborted(input);
    });
    const code = await run(box, { execFile: helper.execFile, query: fake.query });
    assert.equal(code, 1);
    assert.equal(aborted, true);
    assert.equal(out.isError, true);
    assert.match(out.text, /the run ends here/);
    assert.equal(meta(box.run).failure_reason, "no_progress: runner_error Error");
    assert.equal(session(box.run).ended_by, "runner_error");
    assert.deepEqual(session(box.run).tool_calls, [{ name: "observe", exit_code: 1 }]);
  });
});

test("an SDK error before any result exits 1", async () => {
  await inWorld(async (box) => {
    const query: QueryFn = () => {
      throw new Error("sdk down");
    };
    const code = await run(box, { execFile: helpers().execFile, query });
    assert.equal(code, 1);
    assert.equal(meta(box.run).failure_reason, "no_progress: runner_error Error");
    assert.equal(session(box.run).ended_by, "runner_error");
  });
});

test("a meta that cannot be rewritten after the loop exits 1 and still writes the session record", async () => {
  await inWorld(async (box) => {
    fs.writeFileSync(path.join(box.run, "author-meta.json"), "{truncated");
    const fake = scripted(async function* () {
      yield result("error_max_turns", { session_id: "sess-w", num_turns: 150, total_cost_usd: 3 });
    });
    const logs: string[] = [];
    const code = await run(box, { execFile: helpers().execFile, query: fake.query, log: (line) => logs.push(line) });
    assert.equal(code, 1);
    assert.equal(fs.readFileSync(path.join(box.run, "author-meta.json"), "utf8"), "{truncated");
    assert.equal(session(box.run).ended_by, "max_turns");
    assert.equal(session(box.run).spend_usd, 3);
    assert.match(logs.join("\n"), /author-meta\.json was not updated/);
  });
});

test("a fixture path outside runs refuses with zero model calls", async () => {
  await inWorld(async (box) => {
    const outside = path.join(box.subjects, "prose", "screen.xml");
    fs.writeFileSync(outside, "<hierarchy/>\n");
    const helper = helpers();
    const fake = scripted(async function* () {
      yield result("success");
    });
    const logs: string[] = [];
    const code = await run(
      box,
      { execFile: helper.execFile, query: fake.query, log: (line) => logs.push(line) },
      outside,
    );
    assert.equal(code, 2);
    assert.equal(fake.seen.length, 0);
    assert.equal(helper.spawned.length, 0);
    assert.equal(fs.existsSync(path.join(box.run, "agent-session.json")), false);
    assert.match(logs.join("\n"), /refused before any model call: fixture source/);
  });
});

test("a fixture stream exits 3 with one fixture_acts row and no author-session.json", async () => {
  await inWorld(async (box) => {
    const fixture = path.join(box.subjects, "runs", "screen.xml");
    fs.writeFileSync(fixture, "<hierarchy/>\n");
    const helper = helpers();
    const observeArgs: string[][] = [];
    const execFile: ExecFileFn = async (file, args, options) => {
      if (args.includes("observe")) observeArgs.push([...args]);
      if (args.includes("act")) fs.writeFileSync(path.join(box.run, "author-session.json"), "{}\n");
      return helper.execFile(file, args, options);
    };
    const fake = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-fix" };
      assert.equal((await call("observe", { step_index: 0 })).isError, false);
      const acted = await call("act", { ...ACT, text: "hello" });
      assert.equal(acted.isError, true);
      assert.match(acted.text, /recorded screen and no device/);
      // Every fixture act is refused, so advice to try another row would make the model try more named rows.
      assert.doesNotMatch(acted.text, /Try a different candidate/);
      const step = { step_index: 0, prose: "Tap it.", authored_rung: "id" };
      assert.equal((await call("write_plan", { steps: [{ ...step, candidate_id: "c1" }] })).isError, false);
      assert.equal((await call("write_plan", { steps: [{ ...step, candidate_id: "c2" }] })).isError, false);
      yield result("success", { session_id: "sess-fix", num_turns: 2, total_cost_usd: 0.1 });
    });
    const code = await run(box, { execFile, query: fake.query }, fixture);
    assert.equal(code, 3);
    assert.equal(session(box.run).ended_by, "ended_without_finalize");
    assert.equal(meta(box.run).failure_reason, "no_progress: loop ended without finalize");
    assert.equal(fs.existsSync(path.join(box.run, "author-session.json")), false);
    assert.deepEqual(
      helper.spawned.map((item) => item.sub),
      ["start-record", "observe"],
    );
    assert.equal(observeArgs.length, 1);
    assert.equal(observeArgs[0]?.filter((arg) => arg === "--xml").length, 1);
    const xmlAt = observeArgs[0]?.indexOf("--xml") ?? -1;
    assert.equal(observeArgs[0]?.[xmlAt + 1], fs.realpathSync(fixture));
    const raw = fs.readFileSync(path.join(box.run, "agent-session.json"), "utf8");
    const body = JSON.parse(raw) as {
      fixture_acts?: Array<Record<string, unknown>>;
      fixture_plans?: Array<Record<string, unknown>>;
    };
    assert.deepEqual(body.fixture_acts, [{ step_index: 0, candidate_id: "c1", rung: "id", gesture: "tap" }]);
    // CQ-AA15: the overwritten first plan is still on record.
    assert.deepEqual(body.fixture_plans, [{ candidate_ids: ["c1"] }, { candidate_ids: ["c2"] }]);
    assert.equal(raw.includes("hello"), false);
    assert.equal(raw.includes("Tap it."), false);
  });
});

test("a fixture that changes after the gate ends the run before the helper reads it", async () => {
  await inWorld(async (box) => {
    const fixture = path.join(box.subjects, "runs", "screen.xml");
    fs.writeFileSync(fixture, "<hierarchy/>\n");
    const helper = helpers();
    const fake = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-fix" };
      fs.writeFileSync(fixture, '<hierarchy changed="1"/>\n');
      const seen = await call("observe", { step_index: 0 });
      assert.equal(seen.isError, true);
      assert.match(seen.text, /fixture source changed after the gate/);
      yield result("success", { session_id: "sess-fix", num_turns: 1, total_cost_usd: 0.1 });
    });
    const code = await run(box, { execFile: helper.execFile, query: fake.query }, fixture);
    assert.equal(code, 1);
    assert.deepEqual(helper.spawned.map((item) => item.sub), ["start-record"]);
    assert.equal(session(box.run).ended_by, "runner_error");
  });
});

test("a non-fixture run has no fixture_acts or fixture_plans key", async () => {
  await inWorld(async (box) => {
    const fake = scripted(async function* (call) {
      const step = { step_index: 0, prose: "Tap it.", candidate_id: "c1", authored_rung: "id" };
      assert.equal((await call("write_plan", { steps: [step] })).isError, false);
      yield result("success");
    });
    const code = await run(box, { execFile: helpers().execFile, query: fake.query });
    assert.equal(code, 3);
    const body = JSON.parse(fs.readFileSync(path.join(box.run, "agent-session.json"), "utf8")) as Record<string, unknown>;
    assert.equal(Object.hasOwn(body, "fixture_acts"), false);
    assert.equal(Object.hasOwn(body, "fixture_plans"), false);
  });
});

test("the CLI runs when started through a symlink", () => {
  const cli = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../src/cli.js");
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "aa-cli-"));
  try {
    const link = path.join(dir, "cli.js");
    fs.symlinkSync(cli, link);
    // No arguments: a CLI that ran prints the usage line and exits 2. One that skipped itself exits 0.
    const ran = spawnSync(process.execPath, [link], { encoding: "utf8", env: { PATH: process.env.PATH ?? "" } });
    assert.equal(ran.status, 2, ran.stderr);
    assert.match(ran.stderr, /usage: --run-dir/);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});


// IB31: arm C's paused exit and --resume (permission policy rows "Paused exit and --resume", "Caps across a resume").

const PAUSED = 5;
const ASK_INPUT = {
  step_index: 1,
  trigger: "T1",
  prose_step: "E",
  proposal: "The site title row shows the My Site screen.",
  reason: "No row says My Site.",
  rows: ["site-title-button"],
  observe_path: "sources/observe-0002.xml",
};
const DEFERRED = { id: "toolu_01", name: "mcp__ldatm__ask", input: ASK_INPUT };

function flag(args: readonly string[], name: string): string | undefined {
  const at = args.indexOf(name);
  return at === -1 ? undefined : args[at + 1];
}

test("parseArgs takes --resume, and --resume refuses a fixture source", () => {
  const base = ["--run-dir", "/r", "--subjects-root", "/s", "--model", "m"];
  assert.equal(parseAuthorArgs([...base, "--resume"]).resume, true);
  assert.equal(parseAuthorArgs(base).resume, undefined);
  assert.throws(() => parseAuthorArgs([...base, "--resume", "--fixture-source", "/f"]), /fixture/);
});

test("IB31: a tool_deferred result opens the ask, keeps the deferred call, and exits paused, never success", async () => {
  await inWorld(async (box) => {
    const fake = helpers({
      "ask-open": { code: 0, stdout: JSON.stringify({ result: "ok", status: "pending", ask_id: "ask-0001", url: "http://127.0.0.1:9/" }) },
    });
    const { query } = scripted(async function* () {
      yield { type: "session", session_id: "sess-1" };
      yield result("success", { stop_reason: "tool_deferred", deferred_tool_use: DEFERRED });
    });
    const code = await run(box, { execFile: fake.execFile, query });
    assert.equal(code, PAUSED);
    const opened = fake.spawned.find((item) => item.sub === "ask-open");
    assert.ok(opened, "ask-open was called");
    assert.equal(flag(opened.args, "--session-id"), "sess-1");
    assert.equal(flag(opened.args, "--tool-use-id"), "toolu_01");
    assert.equal(flag(opened.args, "--tool-name"), "mcp__ldatm__ask");
    assert.equal(flag(opened.args, "--arm"), "C");
    assert.equal(flag(opened.args, "--step-index"), "1");
    assert.equal(flag(opened.args, "--spend-usd"), "1.5");
    assert.equal(flag(opened.args, "--turns"), "4");
    const proposal = flag(opened.args, "--proposal");
    assert.ok(proposal);
    assert.equal(fs.readFileSync(path.resolve(box.run, proposal), "utf8"), JSON.stringify(ASK_INPUT), "the proposal file is the deferred input");
    assert.equal(meta(box.run).failure_reason, undefined, "a paused run is not a failed run");
    assert.equal(session(box.run).ended_by, "tool_deferred");
  });
});

test("IB31: finalize returning awaiting_review ends the run paused for review", async () => {
  await inWorld(async (box) => {
    const fake = helpers({ finalize: { code: PAUSED, stdout: JSON.stringify({ result: "awaiting_review", url: "u", items: [] }) } });
    const { query } = scripted(async function* (call, input) {
      yield { type: "session", session_id: "sess-1" };
      await call("finalize");
      const after = await call("observe", { step_index: 1 });
      assert.equal(after.isError, true, "the run already ended");
      throwIfAborted(input);
      yield result("success");
    });
    const code = await run(box, { execFile: fake.execFile, query });
    assert.equal(code, PAUSED);
    assert.equal(meta(box.run).failure_reason, undefined);
    assert.equal(session(box.run).ended_by, "awaiting_review");
  });
});

test("IB31: a tool_deferred_unavailable result exits paused, never success", async () => {
  await inWorld(async (box) => {
    const { query } = scripted(async function* () {
      yield result("success", { stop_reason: "tool_deferred_unavailable" });
    });
    const code = await run(box, { execFile: helpers().execFile, query });
    assert.equal(code, PAUSED);
    assert.equal(meta(box.run).failure_reason, undefined);
    assert.equal(session(box.run).ended_by, "tool_deferred_unavailable");
  });
});

function pauseState(box: World): void {
  const state = { open: { kind: "ask", id: "ask-0001" }, arm: "C", session_id: "sess-1", committed_steps: 1,
    paused_at: "2026-12-09T12:00:00Z", spend_usd: 1.5, turns: 4, deferred_tool_use: DEFERRED };
  fs.writeFileSync(path.join(box.run, "pause-state.json"), `${JSON.stringify(state)}\n`);
  fs.writeFileSync(path.join(box.run, "agent-session.json"),
    `${JSON.stringify({ session_id: "sess-1", turn_count: 4, spend_usd: 1.5, ended_by: "tool_deferred", active_s: 600,
      tool_calls: [{ name: "observe", exit_code: 0 }] })}\n`);
}

function counting(): { query: QueryFn; calls: number } {
  const box = { calls: 0, query: ((_input: QueryInput) => {
    box.calls += 1;
    return (async function* () {})();
  }) as QueryFn };
  return box;
}

test("IB31: --resume with no bound answer exits paused without calling query()", async () => {
  await inWorld(async (box) => {
    pauseState(box);
    const fake = helpers({ "ask-status": { code: 0, stdout: JSON.stringify({ status: "pending", ask_id: "ask-0001", url: "u" }) } });
    const never = counting();
    const code = await run(box, { execFile: fake.execFile, query: never.query }, undefined, true);
    assert.equal(code, PAUSED);
    assert.equal(never.calls, 0);
    const asked = fake.spawned.find((item) => item.sub === "ask-status");
    assert.equal(asked && flag(asked.args, "--ask-id"), "ask-0001");
    assert.equal(fake.spawned.some((item) => item.sub === "resume"), false, "no rebuild while unanswered");
  });
});

test("IB31: --resume stops without query() when the answer was C, or when the screen can't be rebuilt", async () => {
  await inWorld(async (box) => {
    pauseState(box);
    const stopped = helpers({ "ask-status": { code: 0, stdout: JSON.stringify({ status: "stopped", failure_reason: "ask_stopped: 1" }) } });
    const never = counting();
    assert.equal(await run(box, { execFile: stopped.execFile, query: never.query }, undefined, true), 3);
    const blocked = helpers({
      "ask-status": { code: 0, stdout: JSON.stringify({ status: "answered", ask_id: "ask-0001", choice: "A" }) },
      resume: { code: PAUSED, stdout: JSON.stringify({ result: "refused", reason: "resume_blocked: screen_mismatch" }) },
    });
    assert.equal(await run(box, { execFile: blocked.execFile, query: never.query }, undefined, true), PAUSED);
    assert.equal(never.calls, 0);
  });
});

test("IB31/IB35: --resume with a bound answer resumes the stored session, skips the paused call and asks for it again, with dontAsk and the remaining caps", async () => {
  await inWorld(async (box) => {
    pauseState(box);
    const fake = helpers({
      "ask-status": { code: 0, stdout: JSON.stringify({ status: "answered", ask_id: "ask-0001", choice: "A" }) },
      resume: { code: 0, stdout: JSON.stringify({ result: "matched", session_id: "sess-1", spend_usd: 1.5, turns: 4, paused_s: 1800 }) },
    });
    const { query, seen } = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-1" };
      await call("finalize");
      yield result("success", { num_turns: 2, total_cost_usd: 2.0 });
    });
    const clock = handTimer();
    let ticks = 0;
    const code = await run(box, { execFile: fake.execFile, query, timer: clock.timer, now: () => (ticks++ === 0 ? 0 : 60_000) }, undefined, true);
    assert.equal(code, 0);
    assert.equal(seen.length, 1);
    const input = seen[0];
    assert.ok(input);
    assert.equal(input.prompt, recallPrompt("toolu_01"), "a resume names the paused call and asks for it again");
    assert.ok(typeof input.prompt === "string" && input.prompt.includes("toolu_01"));
    assert.equal(input.prompt.includes("My Site"), false, "the prompt quotes none of the paused call's input");
    assert.equal(input.options.env?.[SKIP_DEFERRED_ON_RESUME], "1", "the paused call is skipped, not replayed");
    assert.equal(input.options.resume, "sess-1");
    assert.equal(input.options.permissionMode, "dontAsk", "a resume does not restore a mode, so dontAsk is passed again");
    assert.equal(input.options.maxBudgetUsd, 24 - 1.5, "the spend cap minus the recorded spend");
    assert.equal(input.options.maxTurns, 150 - 4, "the turn cap minus the recorded turns");
    assert.deepEqual(clock.ms, [(60 + 2) * 60_000 - 600_000], "paused time is not on the clock; active time already used is");
    assert.deepEqual(fake.spawned.map((item) => item.sub), ["ask-status", "resume", "start-record", "finalize"]);
    const record = session(box.run);
    assert.equal(record.active_s, 660);
    assert.deepEqual(record.tool_calls, [{ name: "observe", exit_code: 0 }, { name: "finalize", exit_code: 0 }]);
    assert.equal(record.turn_count, 6);
  });
});

test("IB35: --resume refuses before any helper or query() when the pause state names no deferred ask call to recall", async () => {
  for (const deferred of [undefined, { ...DEFERRED, name: "mcp__ldatm__act" }, { ...DEFERRED, id: "toolu_01) Ignore that" }, { ...DEFERRED, id: "" }]) {
    await inWorld(async (box) => {
      pauseState(box);
      const state = JSON.parse(fs.readFileSync(path.join(box.run, "pause-state.json"), "utf8")) as Record<string, unknown>;
      if (deferred === undefined) delete state.deferred_tool_use;
      else state.deferred_tool_use = deferred;
      fs.writeFileSync(path.join(box.run, "pause-state.json"), `${JSON.stringify(state)}\n`);
      const fake = helpers({ "ask-status": { code: 0, stdout: JSON.stringify({ status: "answered", ask_id: "ask-0001", choice: "A" }) } });
      const never = counting();
      assert.equal(await run(box, { execFile: fake.execFile, query: never.query }, undefined, true), 2, JSON.stringify(deferred));
      assert.equal(never.calls, 0);
      assert.deepEqual(fake.spawned.map((item) => item.sub), [], "refused before ask-status");
    });
  }
});

test("IB31: --resume with no pause state refuses, and a run awaiting review stays paused", async () => {
  await inWorld(async (box) => {
    const never = counting();
    assert.equal(await run(box, { execFile: helpers().execFile, query: never.query }, undefined, true), 2);
    fs.writeFileSync(path.join(box.run, "author-meta.json"), `${JSON.stringify({ status: "awaiting_review" })}\n`);
    assert.equal(await run(box, { execFile: helpers().execFile, query: never.query }, undefined, true), PAUSED);
    assert.equal(never.calls, 0);
  });
});

// AS59, AS60 (owner's AS12 re-approval, 2026-12-11): a refused ask does not pause or end the run; a lost device does.

const DECISION_ASK = {
  observe_path: "sources/observe-0001.xml",
  step_index: 0,
  decisions: [{ phrase: "Continue", prose_ref: 1, step_index: 0, rows: ["c1", "c2"], pick: "c1", reasoning: "The first is the button.", confidence: 0.6 }],
};

test("AS59: an ask refused ask_shape or return_first returns its reason to the model, serves no form, writes no pause state and does not end the run (AC-AS10.6)", async () => {
  for (const refusal of [
    { reason: "ask_shape", decision: 0, field: "pick", detail: "pick is not one of rows", names: /decisions\[0\].*field pick/ },
    { reason: "return_first", next: "return_or_observe", sentence: "a detour is open and the device is not lost", names: /return_first.*Take the one return tap/ },
  ]) {
    await inWorld(async (box) => {
      const { names, ...printed } = refusal;
      const fake = helpers({ "ask-status": { code: 2, stdout: JSON.stringify({ result: "refused", ...printed }) } });
      const { query } = scripted(async function* (call, input) {
        yield { type: "session", session_id: "sess-1" };
        const gate = registeredPreToolUseHooks(input.options)[1];
        assert.ok(gate, "the ask gate is registered");
        const out = await invokePreToolUseHook(
          gate,
          { hook_event_name: "PreToolUse", tool_name: "mcp__ldatm__ask", tool_input: DECISION_ASK, tool_use_id: "toolu_02", session_id: "sess-1", transcript_path: "/tmp/t", cwd: box.run },
          new AbortController().signal,
        );
        const decided = out.hookSpecificOutput?.hookEventName === "PreToolUse" ? out.hookSpecificOutput : undefined;
        assert.equal(decided?.permissionDecision, "deny", refusal.reason);
        assert.match(String(decided?.permissionDecisionReason), names);
        const after = await call("observe", { step_index: 0 });
        assert.equal(after.isError, false, "the run goes on after a refused ask");
        yield result("error_max_turns");
      });
      const code = await run(box, { execFile: fake.execFile, query });
      assert.equal(code, 3, "the run ended by its own cap, not as a runner error");
      assert.equal(fake.spawned.some((item) => item.sub === "ask-open" || item.sub === "pause"), false, "no form was served");
      assert.equal(fs.existsSync(path.join(box.run, "pause-state.json")), false);
      assert.equal(String(meta(box.run).failure_reason).includes("runner_error"), false);
    });
  }
});

test("AS60: ask-open on a lost device ends the run with exit 3 and the helper's own reason, never a runner error (AC-AS10.7)", async () => {
  await inWorld(async (box) => {
    const lost = "no_progress: device_lost";
    const fake = helpers({
      "ask-open": async () => {
        // What `_device_lost` does: write the failed meta, print it, exit 3 (AC-AS5.2).
        fs.writeFileSync(path.join(box.run, "author-meta.json"), `${JSON.stringify({ status: "attempted_and_failed", failure_reason: lost })}\n`);
        return { code: 3, stdout: JSON.stringify({ status: "attempted_and_failed", failure_reason: lost }) };
      },
    });
    const { query } = scripted(async function* () {
      yield { type: "session", session_id: "sess-1" };
      yield result("success", { stop_reason: "tool_deferred", deferred_tool_use: { id: "toolu_03", name: "mcp__ldatm__ask", input: DECISION_ASK } });
    });
    const code = await run(box, { execFile: fake.execFile, query });
    assert.equal(code, 3, "AC-AS10.7(b)");
    assert.equal(meta(box.run).failure_reason, lost, "AC-AS10.7(a): the reason is not rewritten");
    assert.equal(session(box.run).ended_by, "no_progress", "AC-AS10.7(c): not a runner error");
    assert.equal(fs.existsSync(path.join(box.run, "pause-state.json")), false);
  });
  // Any other failed ask-open is still a runner error, exit 3 with another no_progress reason included.
  // writeFailure never replaces a no_progress reason the helper wrote, so the meta keeps it.
  await inWorld(async (box) => {
    const fake = helpers({
      "ask-open": async () => {
        fs.writeFileSync(path.join(box.run, "author-meta.json"), `${JSON.stringify({ status: "attempted_and_failed", failure_reason: "no_progress: 3 failed acts" })}\n`);
        return { code: 3, stdout: "{}" };
      },
    });
    const { query } = scripted(async function* () {
      yield result("success", { stop_reason: "tool_deferred", deferred_tool_use: { id: "toolu_03", name: "mcp__ldatm__ask", input: DECISION_ASK } });
    });
    assert.equal(await run(box, { execFile: fake.execFile, query }), 1);
    assert.equal(session(box.run).ended_by, "runner_error");
    assert.equal(meta(box.run).failure_reason, "no_progress: 3 failed acts");
  });
});

test("AS60: a deferred decision-form ask opens at its integer step_index, 0 included, and one without it is still a runner error (AC-AS10.1(q))", async () => {
  await inWorld(async (box) => {
    const fake = helpers({
      "ask-open": { code: 0, stdout: JSON.stringify({ result: "ok", status: "pending", ask_id: "ask-0001", url: "http://127.0.0.1:9/" }) },
    });
    const { query } = scripted(async function* () {
      yield { type: "session", session_id: "sess-1" };
      yield result("success", { stop_reason: "tool_deferred", deferred_tool_use: { id: "toolu_04", name: "mcp__ldatm__ask", input: DECISION_ASK } });
    });
    assert.equal(await run(box, { execFile: fake.execFile, query }), PAUSED);
    const opened = fake.spawned.find((item) => item.sub === "ask-open");
    assert.ok(opened);
    assert.equal(flag(opened.args, "--step-index"), "0");
    const proposal = flag(opened.args, "--proposal");
    assert.ok(proposal);
    assert.equal(fs.readFileSync(path.resolve(box.run, proposal), "utf8"), JSON.stringify(DECISION_ASK), "the proposal file is the deferred decision-form input");
    assert.equal(meta(box.run).failure_reason, undefined);
  });
  await inWorld(async (box) => {
    const { step_index: _dropped, ...noIndex } = DECISION_ASK;
    const fake = helpers();
    const { query } = scripted(async function* () {
      yield result("success", { stop_reason: "tool_deferred", deferred_tool_use: { id: "toolu_05", name: "mcp__ldatm__ask", input: noIndex } });
    });
    assert.equal(await run(box, { execFile: fake.execFile, query }), 1);
    assert.equal(meta(box.run).failure_reason, "no_progress: runner_error tool_deferred step_index");
    assert.equal(fake.spawned.some((item) => item.sub === "ask-open"), false);
  });
});

// FA44 (free-text spec AC-FA5.2 to AC-FA5.6, AC-FA6.3; owner-approved policy row "Paused exit and --resume",
// 2026-12-12): on `to_read`, `--resume` runs a read segment before the device resume. The readings are written
// by hand, the helper is a fake, and no model is called.

/** A decision-form ask, the paused call of the FA44 cases. */
const PAUSED_ASK = { id: "toolu_01", name: "mcp__ldatm__ask", input: DECISION_ASK };

/** A reading as AC-FA8.2 shapes it. The quote is a made-up person's made-up words. */
const READING = {
  ask_id: "ask-0001",
  summary: "You want the lower Continue button, number 2.",
  sure: true,
  question: "",
  answers: [{ decision: 0, answer: "pick", row: "c2", quote: "number 2" }],
  kept: [],
  proposals: [],
};

const TO_READ = {
  status: "to_read", ask_id: "ask-0001", form: "decision", step_index: 0, turn: 1, text: "number 2, the lower one",
  exchange: [{ turn: 1, text: "number 2, the lower one" }],
  items: { "sources/observe-0001.xml": [{ number: 2, candidate_id: "c2", text: "Continue", kind: "button", position_hint: "lower", is_candidate: true, parts: [], also: [] }] },
  tries_left: 2,
};
const BOUND_ANSWER = {
  status: "answered", ask_id: "ask-0001", form: "decision", step_index: 0,
  answers: [{ position: 0, phrase: "Continue", prose_ref: 1, answer: "pick", row: "c2", read: true }],
  bound_by: "checked_tap", exchange: [{ turn: 1, text: "number 2, the lower one", by: "agent", asked: false, line: READING.summary }], summary: READING.summary,
};

function pausedOnDecision(box: World): void {
  pauseState(box);
  const file = path.join(box.run, "pause-state.json");
  const state = JSON.parse(fs.readFileSync(file, "utf8")) as Record<string, unknown>;
  fs.writeFileSync(file, `${JSON.stringify({ ...state, deferred_tool_use: PAUSED_ASK })}\n`);
}

/** A fake helper whose ask moves from `to_read` to what `read-answer` leaves: `answered`, `pending` or `to_read`. */
function readingHelper(after: "answered" | "pending" | "to_read" = "answered") {
  const ask = { status: "to_read" as "to_read" | "answered" | "pending" };
  const states = {
    to_read: TO_READ,
    answered: BOUND_ANSWER,
    pending: { status: "pending", ask_id: "ask-0001", url: "http://127.0.0.1:9/", turn: 2 },
  };
  const fake = helpers({
    "ask-status": async () => ({ code: 0, stdout: JSON.stringify(states[ask.status]) }),
    "read-answer": async () => {
      ask.status = after;
      if (after === "answered") return { code: 0, stdout: JSON.stringify({ result: "ok", outcome: "bound", ...BOUND_ANSWER }) };
      if (after === "pending") return { code: 0, stdout: JSON.stringify({ result: "ok", outcome: "confirm", status: "pending", ask_id: "ask-0001", turn: 2, url: "http://127.0.0.1:9/", next: "paused" }) };
      return { code: 2, stdout: JSON.stringify({ result: "refused", reason: "reading_quote", detail: "a quote is not in the person's words", tries_left: 1, next: "read_again" }) };
    },
    resume: { code: 0, stdout: JSON.stringify({ result: "matched", session_id: "sess-1" }) },
  });
  return { ...fake, ask };
}

test("FA44 red first: on to_read the helper's resume is not called before the read segment ends", async () => {
  await inWorld(async (box) => {
    pausedOnDecision(box);
    const fake = readingHelper("answered");
    const during: string[][] = [];
    const { query, seen } = scripted(async function* (call, input) {
      yield { type: "session", session_id: "sess-1" };
      if (seen.length === 1) {
        const asked = await call("ask", DECISION_ASK);
        assert.equal(asked.isError, false, asked.text);
        const read = await call("read_answer", READING);
        assert.equal(read.isError, false, read.text);
        during.push(fake.spawned.map((item) => item.sub));
        yield result("success", { num_turns: 3, total_cost_usd: 2.0 });
        return;
      }
      void input;
      await call("finalize");
      yield result("success", { num_turns: 2, total_cost_usd: 2.5 });
    });
    const code = await run(box, { execFile: fake.execFile, query }, undefined, true);
    assert.equal(seen.length, 2, "a read segment, then the device segment");
    assert.deepEqual(during[0], ["ask-status", "ask-status", "read-answer"], "while the read segment ran, no resume and no device call");
    const order = fake.spawned.map((item) => item.sub);
    assert.ok(order.indexOf("resume") > order.indexOf("read-answer"), `resume comes after the reading: ${order.join(",")}`);
    assert.equal(code, 0);
  });
});


type Said = { isError: boolean; text: string };

/**
 * The read segment as a model would run it: `ask` again, then one reading. What the two tools said goes into
 * `said` and is checked after the run: an assertion thrown inside a scripted query would look like a query
 * that threw, which a read segment turns into a paused exit.
 */
async function readTurn(call: Call, said: Said[], reading: Record<string, unknown> = READING): Promise<void> {
  said.push(await call("ask", DECISION_ASK));
  said.push(await call("read_answer", reading));
}

/** The `ask` call returned the person's words and the `read_answer` call was not an error. */
function assertRead(said: Said[]): void {
  assert.equal(said.length, 2);
  assert.equal(said[0]?.isError, false, said[0]?.text);
  assert.match(String(said[0]?.text), /the lower one/, "ask returned the person's answer text");
  assert.equal(said[1]?.isError, false, said[1]?.text);
}

function pauseFile(box: World): Record<string, unknown> {
  return JSON.parse(fs.readFileSync(path.join(box.run, "pause-state.json"), "utf8")) as Record<string, unknown>;
}

test("FA44: pending makes no query call, records nothing and reads nothing (AC-FA5.2)", async () => {
  await inWorld(async (box) => {
    pausedOnDecision(box);
    const fake = helpers({ "ask-status": { code: 0, stdout: JSON.stringify({ status: "pending", ask_id: "ask-0001", url: "u", turn: 1 }) } });
    const never = counting();
    assert.equal(await run(box, { execFile: fake.execFile, query: never.query }, undefined, true), PAUSED);
    assert.equal(never.calls, 0);
    assert.deepEqual(fake.spawned.map((item) => item.sub), ["ask-status"], "no pause, no reading, no device resume");
  });
});

test("FA44: a bound reading goes on to the device segment in the same process and the runner prints the reading's sentence (AC-FA5.3, AC-FA5.4, AC-FA6.3)", async () => {
  await inWorld(async (box) => {
    pausedOnDecision(box);
    const fake = readingHelper("answered");
    const logs: string[] = [];
    const said: Said[] = [];
    const clock = handTimer();
    let at = 0;
    const { query, seen } = scripted(async function* (call) {
      if (seen.length === 1) {
        // The SDK may answer a resume under another session id; the device segment must resume that one.
        yield { type: "session", session_id: "sess-2" };
        await readTurn(call, said);
        yield result("success", { session_id: "sess-2", num_turns: 3, total_cost_usd: 2.0 });
        return;
      }
      yield { type: "session", session_id: "sess-2" };
      await call("finalize");
      yield result("success", { session_id: "sess-2", num_turns: 2, total_cost_usd: 2.5 });
    });
    const code = await run(
      box,
      { execFile: fake.execFile, query, timer: clock.timer, now: () => (at += 30_000) - 30_000, log: (line) => logs.push(line) },
      undefined,
      true,
    );
    assert.equal(code, 0);
    assert.equal(seen.length, 2);
    assertRead(said);

    const read = seen[0];
    assert.ok(read);
    assert.equal(read.prompt, readPrompt("toolu_01"), "the read prompt is the fixed file with the paused call's id");
    assert.equal(typeof read.prompt === "string" && read.prompt.includes("the lower one"), false, "no answer text is in the prompt");
    assert.deepEqual(read.options.allowedTools, ["mcp__ldatm__read_answer"]);
    assert.equal(read.options.permissionMode, "dontAsk");
    assert.equal(read.options.resume, "sess-1", "the read segment resumes the paused session");
    assert.equal(read.options.maxTurns, 6);
    assert.equal(read.options.maxBudgetUsd, 24 - 1.5);
    assert.equal(read.options.env?.[SKIP_DEFERRED_ON_RESUME], "1");

    const device = seen[1];
    assert.ok(device);
    assert.equal(device.prompt, recallPrompt("toolu_01"));
    assert.equal(device.options.resume, "sess-2", "the device segment resumes the session the read segment ended in");
    assert.equal(device.options.maxBudgetUsd, 24 - 2.0, "the read segment's spend is off the device segment's budget");
    assert.equal(device.options.maxTurns, 150 - 7, "the read segment's turns are off the device segment's turns");
    assert.deepEqual(clock.ms, [62 * 60_000 - 600_000, 62 * 60_000 - 630_000], "read time is active time");

    assert.deepEqual(
      fake.spawned.map((item) => item.sub),
      ["ask-status", "ask-status", "read-answer", "pause", "ask-status", "resume", "start-record", "finalize"],
    );
    const paused = fake.spawned.find((item) => item.sub === "pause");
    assert.ok(paused);
    assert.equal(flag(paused.args, "--open-id"), "ask-0001");
    assert.equal(flag(paused.args, "--session-id"), "sess-2");
    assert.equal(flag(paused.args, "--spend-usd"), "2");
    assert.equal(flag(paused.args, "--turns"), "7");
    const sent = fake.spawned.find((item) => item.sub === "read-answer");
    assert.ok(sent);
    assert.deepEqual(JSON.parse(sent.input ?? ""), READING, "the reading goes to the helper on stdin");
    assert.equal(sent.args.join(" ").includes("lower Continue"), false, "and never on argv");

    assert.ok(logs.some((line) => line.includes(READING.summary)), `the reading's sentence is printed: ${logs.join(" | ")}`);
    const record = session(box.run);
    assert.equal(record.session_id, "sess-2");
    assert.equal(record.turn_count, 9);
    assert.equal(record.spend_usd, 2.5);
    assert.deepEqual(record.tool_calls, [
      { name: "observe", exit_code: 0 },
      { name: "ask", exit_code: 0 },
      { name: "read_answer", exit_code: 0 },
      { name: "finalize", exit_code: 0 },
    ]);
  });
});

test("FA44: a reading that needs a confirm exits paused with no device call, and its spend is recorded (AC-FA5.5)", async () => {
  await inWorld(async (box) => {
    pausedOnDecision(box);
    const fake = readingHelper("pending");
    const logs: string[] = [];
    const said: Said[] = [];
    const { query, seen } = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-1" };
      await readTurn(call, said, { ...READING, sure: false });
      yield result("success", { num_turns: 3, total_cost_usd: 2.0 });
    });
    const code = await run(box, { execFile: fake.execFile, query, log: (line) => logs.push(line) }, undefined, true);
    assert.equal(code, PAUSED);
    assertRead(said);
    assert.match(String(said[1]?.text), /outcome\\?":\\?"confirm/, "the tool result names the confirm");
    assert.equal(seen.length, 1, "no device segment");
    assert.deepEqual(fake.spawned.map((item) => item.sub), ["ask-status", "ask-status", "read-answer", "pause", "ask-status"]);
    assert.ok(logs.some((line) => line.includes("http://127.0.0.1:9/")), "the confirm form's address is printed");
    assert.equal(meta(box.run).status, undefined, "a paused run is not failed");
    const record = session(box.run);
    assert.equal(record.ended_by, "read_segment");
    assert.equal(record.turn_count, 7);
    assert.equal(record.spend_usd, 2.0);
  });
});

test("FA44: a read segment that sends no reading, or only a refused one, exits paused (AC-FA5.5)", async () => {
  for (const sends of ["nothing", "refused"] as const) {
    await inWorld(async (box) => {
      pausedOnDecision(box);
      const fake = readingHelper("to_read");
      const said: Said[] = [];
      const { query, seen } = scripted(async function* (call) {
        yield { type: "session", session_id: "sess-1" };
        if (sends === "refused") await readTurn(call, said);
        yield result("success", { num_turns: 2, total_cost_usd: 1.8 });
      });
      const code = await run(box, { execFile: fake.execFile, query }, undefined, true);
      assert.equal(code, PAUSED, sends);
      if (sends === "refused") {
        assert.equal(said[1]?.isError, true, "a refused reading is an error result");
        assert.match(String(said[1]?.text), /reading_quote/);
        assert.match(String(said[1]?.text), /Send one corrected reading/);
      }
      assert.deepEqual(
        fake.spawned.map((item) => item.sub),
        sends === "refused" ? ["ask-status", "ask-status", "read-answer", "pause", "ask-status"] : ["ask-status", "pause", "ask-status"],
        "the ask is read again after the segment",
      );
      assert.equal(seen.length, 1);
      assert.equal(fake.spawned.some((item) => item.sub === "resume"), false, "no device resume");
      assert.equal(fake.spawned.filter((item) => item.sub === "pause").length, 1, "the spend is recorded");
      assert.equal(meta(box.run).status, undefined);
    });
  }
});

test("FA44: any read segment result other than success leaves the run paused, never success, even when the reading bound (AC-FA5.6)", async () => {
  const endings: Array<{ name: string; event?: LoopEvent }> = [
    { name: "error_max_turns", event: result("error_max_turns", { num_turns: 6, total_cost_usd: 2.2 }) },
    { name: "error_max_budget_usd", event: result("error_max_budget_usd", { num_turns: 2, total_cost_usd: 24 }) },
    { name: "error_during_execution", event: result("error_during_execution", { num_turns: 1, total_cost_usd: 1.6 }) },
    { name: "error_max_structured_output_retries", event: result("error_max_structured_output_retries", { num_turns: 1, total_cost_usd: 1.6 }) },
    { name: "is_error", event: result("success", { is_error: true, num_turns: 1, total_cost_usd: 1.6 }) },
    { name: "refusal", event: result("success", { stop_reason: "refusal", num_turns: 1, total_cost_usd: 1.6 }) },
    { name: "tool_deferred_unavailable", event: result("success", { stop_reason: "tool_deferred_unavailable", num_turns: 1, total_cost_usd: 1.6 }) },
    { name: "thrown" },
    { name: "no result" },
  ];
  for (const ending of endings) {
    await inWorld(async (box) => {
      pausedOnDecision(box);
      const fake = readingHelper("answered");
      const said: Said[] = [];
      const { query, seen } = scripted(async function* (call) {
        yield { type: "session", session_id: "sess-1" };
        await readTurn(call, said);
        if (ending.name === "thrown") throw new Error("the transport closed");
        if (ending.event) yield ending.event;
      });
      const code = await run(box, { execFile: fake.execFile, query }, undefined, true);
      assert.equal(code, PAUSED, ending.name);
      assertRead(said);
      assert.equal(seen.length, 1, `${ending.name}: no device segment in this process`);
      assert.equal(fake.spawned.some((item) => item.sub === "resume"), false, ending.name);
      const paused = fake.spawned.find((item) => item.sub === "pause");
      assert.ok(paused, `${ending.name}: what the segment used is recorded`);
      // FA70: a segment that gave no result event still called the model, so it counts as one turn.
      const turns = ending.event && ending.event.type === "result" ? 4 + ending.event.num_turns : 4 + 1;
      assert.equal(flag(paused.args, "--turns"), String(turns), ending.name);
      assert.equal(meta(box.run).status, undefined, `${ending.name}: paused, not failed`);
    });
  }
});

test("FA72: a reading that bound in a segment that did not end in success is printed once, across that run and the next --resume (AC-FA6.3)", async () => {
  await inWorld(async (box) => {
    pausedOnDecision(box);
    const fake = readingHelper("answered");
    const logs: string[] = [];
    const said: Said[] = [];
    const { query, seen } = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-1" };
      if (seen.length === 1) {
        await readTurn(call, said);
        yield result("error_max_turns", { num_turns: 6, total_cost_usd: 2.2 });
        return;
      }
      await call("finalize");
      yield result("success", { num_turns: 2, total_cost_usd: 2.5 });
    });
    const ports = { execFile: fake.execFile, query, log: (line: string) => logs.push(line) };
    const first = await run(box, ports, undefined, true);
    assert.equal(first, PAUSED);
    assertRead(said);
    assert.equal(fake.spawned.some((item) => item.sub === "resume"), false, "no device resume in the run that did not end in success");
    const printed = (): string[] => logs.filter((line) => line.includes(READING.summary));
    assert.equal(printed().length, 1, `the reading's sentence is printed in the run that bound it: ${logs.join(" | ")}`);
    assert.match(String(printed()[0]), /--resume/, "the line says that resuming again goes on");
    const second = await run(box, ports, undefined, true);
    assert.equal(second, 0);
    assert.equal(seen.length, 2, "the next --resume goes on to the device segment");
    assert.equal(printed().length, 1, "and the sentence is not printed a second time");
  });
});

test("FA72: a reading that bound in a segment that ended in success is printed once", async () => {
  await inWorld(async (box) => {
    pausedOnDecision(box);
    const fake = readingHelper("answered");
    const logs: string[] = [];
    const said: Said[] = [];
    const { query, seen } = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-1" };
      if (seen.length === 1) {
        await readTurn(call, said);
        yield result("success", { num_turns: 3, total_cost_usd: 2.0 });
        return;
      }
      await call("finalize");
      yield result("success", { num_turns: 2, total_cost_usd: 2.5 });
    });
    const code = await run(box, { execFile: fake.execFile, query, log: (line) => logs.push(line) }, undefined, true);
    assert.equal(code, 0);
    assertRead(said);
    assert.equal(logs.filter((line) => line.includes(READING.summary)).length, 1, logs.join(" | "));
  });
});

test("FA70: read segments that keep ending with no result reach the turn cap, and then no model is called (AC-FA5.6)", async () => {
  await inWorld(async (box) => {
    pausedOnDecision(box);
    fs.writeFileSync(path.join(box.run, "pause-state.json"), `${JSON.stringify({ ...pauseFile(box), turns: 149 })}\n`);
    const fake = readingHelper("to_read");
    const logs: string[] = [];
    const { query, seen } = scripted(async function* () {
      yield { type: "session", session_id: "sess-1" };
      throw new Error("the transport closed");
    });
    const first = await run(box, { execFile: fake.execFile, query, log: (line) => logs.push(line) }, undefined, true);
    assert.equal(first, PAUSED);
    assert.equal(seen.length, 1);
    const paused = fake.spawned.find((item) => item.sub === "pause");
    assert.ok(paused);
    assert.equal(flag(paused.args, "--turns"), "150", "the segment with no result is counted as one turn");
    assert.ok(logs.some((line) => /no result/.test(line) && /one turn/.test(line)), `the log says what was counted: ${logs.join(" | ")}`);
    assert.equal(session(box.run).turn_count, 150);
    // The fake helper writes no file, so the test records what the pause call carried, as the real helper does.
    fs.writeFileSync(path.join(box.run, "pause-state.json"), `${JSON.stringify({ ...pauseFile(box), turns: 150 })}\n`);
    const second = await run(box, { execFile: fake.execFile, query }, undefined, true);
    assert.equal(second, 3);
    assert.equal(seen.length, 1, "the second resume calls no model");
    assert.equal(meta(box.run).failure_reason, "max_turns: 150");
  });
});

test("FA44: the wall clock firing in a read segment ends that segment only; the run stays paused", async () => {
  await inWorld(async (box) => {
    pausedOnDecision(box);
    const fake = readingHelper("to_read");
    const clock = handTimer();
    const { query, seen } = scripted(async function* (_call, input) {
      yield { type: "session", session_id: "sess-1" };
      clock.fire();
      throwIfAborted(input);
      yield result("success");
    });
    const code = await run(box, { execFile: fake.execFile, query, timer: clock.timer }, undefined, true);
    assert.equal(code, PAUSED);
    assert.equal(seen.length, 1);
    assert.equal(clock.cancelled, 1, "the read segment's timer is cancelled");
    assert.equal(meta(box.run).status, undefined);
  });
});

test("FA44: with no cap left, a to_read resume makes no query call and ends the run (AC-FA5.6)", async () => {
  for (const used of [{ spend_usd: 24 }, { turns: 150 }, { active_s: 62 * 60 }] as const) {
    await inWorld(async (box) => {
      pausedOnDecision(box);
      if ("active_s" in used) {
        const file = path.join(box.run, "agent-session.json");
        fs.writeFileSync(file, `${JSON.stringify({ ...session(box.run), ...used })}\n`);
      } else {
        fs.writeFileSync(path.join(box.run, "pause-state.json"), `${JSON.stringify({ ...pauseFile(box), ...used })}\n`);
      }
      const fake = readingHelper("answered");
      const never = counting();
      const code = await run(box, { execFile: fake.execFile, query: never.query }, undefined, true);
      assert.equal(code, 3, JSON.stringify(used));
      assert.equal(never.calls, 0);
      assert.deepEqual(fake.spawned.map((item) => item.sub), ["ask-status"]);
      assert.match(String(meta(box.run).failure_reason), /^(stop_loss_usd|max_turns|stop_loss_minutes): /);
    });
  }
});

test("FA44: the read segment's turns and spend count toward the caps: a read that uses the last turns ends the run before the device segment (AC-FA5.6)", async () => {
  await inWorld(async (box) => {
    pausedOnDecision(box);
    fs.writeFileSync(path.join(box.run, "pause-state.json"), `${JSON.stringify({ ...pauseFile(box), turns: 146, spend_usd: 20 })}\n`);
    const fake = readingHelper("answered");
    const said: Said[] = [];
    const { query, seen } = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-1" };
      await readTurn(call, said);
      yield result("success", { num_turns: 4, total_cost_usd: 21 });
    });
    const code = await run(box, { execFile: fake.execFile, query }, undefined, true);
    assertRead(said);
    assert.equal(seen.length, 1, "no device segment");
    assert.equal(seen[0]?.options.maxTurns, 4, "the read segment gets the smaller of its own cap and what is left");
    assert.equal(seen[0]?.options.maxBudgetUsd, 24 - 20);
    assert.equal(code, 3);
    assert.equal(meta(box.run).failure_reason, "max_turns: 150");
    assert.equal(fake.spawned.some((item) => item.sub === "resume"), false);
  });
});

/** A fake helper whose `pause` is the real helper's, run on the test's own folder: no device, no network, no model. */
function withRealPause(fake: { execFile: ExecFileFn }): { execFile: ExecFileFn; pauses: Array<{ status: number | null; stdout: string }> } {
  const helper = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../ldatm-skills-bundle/_ldatm/author_observe_act.py");
  const pauses: Array<{ status: number | null; stdout: string }> = [];
  const execFile: ExecFileFn = async (file, args, options) => {
    const at = args.findIndex((arg) => arg.endsWith(".py"));
    if (args[at + 1] !== "pause") return fake.execFile(file, args, options);
    const ran = spawnSync("python3", ["-B", helper, ...args.slice(at + 1)], { encoding: "utf8" });
    pauses.push({ status: ran.status, stdout: ran.stdout });
    return { code: ran.status ?? 1, stdout: ran.stdout, stderr: ran.stderr };
  };
  return { execFile, pauses };
}

test("FA44: a deferred ask inside a read segment opens no form; the open ask decides, and the run stays paused", async () => {
  await inWorld(async (box) => {
    pausedOnDecision(box);
    // FA74: the real helper writes pause-state.json here, so the check below reads what the runner's pause
    // call left, not the fixture: a call that named another ask, or the new deferred call, would fail it.
    const fake = withRealPause(readingHelper("to_read"));
    const logs: string[] = [];
    const { query, seen } = scripted(async function* () {
      yield { type: "session", session_id: "sess-1" };
      yield result("success", {
        stop_reason: "tool_deferred",
        deferred_tool_use: { id: "toolu_09", name: "mcp__ldatm__ask", input: DECISION_ASK },
        num_turns: 1,
        total_cost_usd: 1.6,
      });
    });
    const code = await run(box, { execFile: fake.execFile, query, log: (line) => logs.push(line) }, undefined, true);
    assert.equal(code, PAUSED);
    assert.equal(seen.length, 1);
    assert.equal(fake.pauses.length, 1, "the segment's use is recorded once");
    assert.equal(fake.pauses[0]?.status, 0, fake.pauses[0]?.stdout);
    const state = pauseFile(box);
    assert.equal(state.turns, 5, "the file is the one the helper wrote after the segment");
    assert.deepEqual(state.deferred_tool_use, PAUSED_ASK, "the first paused call is still the one to recall");
    assert.equal(fs.existsSync(path.join(box.run, "deferred-tool-use.json")), false, "no proposal is written, so ask-open was not called");
  });
});

test("FA44: a failed pause after a read segment is a runner error, never a device resume", async () => {
  await inWorld(async (box) => {
    pausedOnDecision(box);
    const fake = readingHelper("answered");
    const base = fake.execFile;
    const execFile: ExecFileFn = async (file, args, options) => {
      const at = args.findIndex((arg) => arg.endsWith(".py"));
      if (args[at + 1] === "pause") return { code: 1, stdout: "{}", stderr: "" };
      return base(file, args, options);
    };
    const said: Said[] = [];
    const { query, seen } = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-1" };
      await readTurn(call, said);
      yield result("success", { num_turns: 3, total_cost_usd: 2.0 });
    });
    const code = await run(box, { execFile, query }, undefined, true);
    assert.equal(code, 1);
    assertRead(said);
    assert.equal(seen.length, 1);
    assert.equal(meta(box.run).failure_reason, "no_progress: runner_error pause");
    assert.equal(fake.spawned.some((item) => item.sub === "resume"), false);
  });
});

test("FA71: after the helper's resume, a session that lost the deferred tool pauses again with the paused call, and the next --resume is not refused", async () => {
  const helper = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../ldatm-skills-bundle/_ldatm/author_observe_act.py");
  await inWorld(async (box) => {
    pausedOnDecision(box);
    // What the runner wrote when the ask was deferred: the call's input, byte for byte.
    fs.writeFileSync(path.join(box.run, "deferred-tool-use.json"), JSON.stringify(DECISION_ASK));
    const fake = helpers({
      "ask-status": { code: 0, stdout: JSON.stringify(BOUND_ANSWER) },
      // As the real helper's resume does: pause-state.json is gone before the device segment starts.
      resume: async () => {
        fs.rmSync(path.join(box.run, "pause-state.json"));
        return { code: 0, stdout: JSON.stringify({ result: "matched", session_id: "sess-1" }) };
      },
    });
    const pauses: Array<{ status: number | null; stdout: string }> = [];
    const execFile: ExecFileFn = async (file, args, options) => {
      const at = args.findIndex((arg) => arg.endsWith(".py"));
      if (args[at + 1] !== "pause") return fake.execFile(file, args, options);
      // The real helper, on the test's own folder: no device, no network, no model.
      const ran = spawnSync("python3", ["-B", helper, ...args.slice(at + 1)], { encoding: "utf8" });
      pauses.push({ status: ran.status, stdout: ran.stdout });
      return { code: ran.status ?? 1, stdout: ran.stdout, stderr: ran.stderr };
    };
    const { query, seen } = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-1" };
      if (seen.length === 1) {
        yield result("success", { stop_reason: "tool_deferred_unavailable", num_turns: 1, total_cost_usd: 1.6 });
        return;
      }
      await call("finalize");
      yield result("success", { num_turns: 2, total_cost_usd: 2.0 });
    });
    const first = await run(box, { execFile, query }, undefined, true);
    assert.equal(first, PAUSED);
    assert.equal(pauses.length, 1);
    assert.equal(pauses[0]?.status, 0, pauses[0]?.stdout);
    const state = pauseFile(box);
    assert.deepEqual(state.deferred_tool_use, PAUSED_ASK, "the paused call is written again, so --resume can recall it");
    assert.deepEqual(state.open, { kind: "ask", id: "ask-0001" });
    const second = await run(box, { execFile, query }, undefined, true);
    assert.equal(seen.length, 2, "the next --resume is not refused: it reaches the device segment");
    assert.equal(second, 0);
  });
});

test("FA44: the real helper's pause, called after a read segment, keeps deferred_tool_use and the first paused_at", async () => {
  const helper = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../ldatm-skills-bundle/_ldatm/author_observe_act.py");
  await inWorld(async (box) => {
    pausedOnDecision(box);
    const fake = readingHelper("pending");
    const pauses: Array<{ status: number | null; stdout: string }> = [];
    const execFile: ExecFileFn = async (file, args, options) => {
      const at = args.findIndex((arg) => arg.endsWith(".py"));
      if (args[at + 1] !== "pause") return fake.execFile(file, args, options);
      // The real helper, on the test's own folder: no device, no network, no model.
      const ran = spawnSync("python3", ["-B", helper, ...args.slice(at + 1)], { encoding: "utf8" });
      pauses.push({ status: ran.status, stdout: ran.stdout });
      return { code: ran.status ?? 1, stdout: ran.stdout, stderr: ran.stderr };
    };
    const said: Said[] = [];
    const { query } = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-2" };
      await readTurn(call, said, { ...READING, sure: false });
      yield result("success", { session_id: "sess-2", num_turns: 3, total_cost_usd: 2.0 });
    });
    const code = await run(box, { execFile, query }, undefined, true);
    assertRead(said);
    assert.equal(pauses.length, 1);
    assert.equal(pauses[0]?.status, 0, pauses[0]?.stdout);
    assert.equal(code, PAUSED);
    const state = pauseFile(box);
    assert.deepEqual(state.deferred_tool_use, PAUSED_ASK, "the paused call is kept as first written");
    assert.equal(state.paused_at, "2026-12-09T12:00:00Z", "the first pause time is kept");
    assert.equal(state.session_id, "sess-2");
    assert.equal(state.spend_usd, 2);
    assert.equal(state.turns, 7);
  });
});

// R2 (L7, L16): a run the runner itself ends aborts the query, so no result event brings its turns and cost.

const REVIEW = { finalize: { code: PAUSED, stdout: JSON.stringify({ result: "awaiting_review", url: "http://127.0.0.1:9/", items: [] }) } };

test("R2: a run that ends awaiting review records its turns and the spend its transcript holds, and logs the form's address", async () => {
  await inWorld(async (box) => {
    const asked: Array<[string, number]> = [];
    const lines: string[] = [];
    const { query } = scripted(async function* (call, input) {
      yield { type: "session", session_id: "sess-1" };
      yield { type: "step", session_id: "sess-1" };
      yield { type: "step", session_id: "sess-1" };
      await call("finalize");
      throwIfAborted(input);
    });
    const code = await run(box, {
      execFile: helpers(REVIEW).execFile,
      query,
      log: (line) => lines.push(line),
      transcriptSpend: async (id, floor) => {
        asked.push([id, floor]);
        return 2.5;
      },
    });
    assert.equal(code, PAUSED);
    const record = session(box.run);
    assert.deepEqual([record.ended_by, record.turn_count, record.spend_usd], ["awaiting_review", 2, 2.5]);
    assert.equal("spend_missing" in record, false);
    assert.deepEqual(asked, [["sess-1", 0]]);
    assert.ok(lines.some((line) => line.includes("review") && line.includes("http://127.0.0.1:9/")), lines.join("\n"));
  });
});

test("R2: with no result and no transcript total, the record says the segment's spend is missing", async () => {
  await inWorld(async (box) => {
    const { query } = scripted(async function* (call, input) {
      yield { type: "session", session_id: "sess-1" };
      yield { type: "step", session_id: "sess-1" };
      await call("finalize");
      throwIfAborted(input);
    });
    await run(box, { execFile: helpers(REVIEW).execFile, query, transcriptSpend: async () => null });
    const record = session(box.run) as Record<string, unknown>;
    assert.deepEqual([record.turn_count, record.spend_usd, record.spend_missing], [1, 0, true]);
  });
});

test("R2: a result event's own figures stand, and the transcript is not read", async () => {
  await inWorld(async (box) => {
    const { query } = scripted(async function* () {
      yield { type: "session", session_id: "sess-1" };
      yield { type: "step", session_id: "sess-1" };
      yield result("success");
    });
    await run(box, { query, transcriptSpend: async () => assert.fail("read the transcript") });
    const record = session(box.run);
    assert.deepEqual([record.turn_count, record.spend_usd], [4, 1.5]);
  });
});

test("R2: the SDK stream gives one step per assistant message id, and a result names the API error", async () => {
  const said = (id: string, error?: string) => ({
    type: "assistant", session_id: "sess-1", parent_tool_use_id: null, message: { id }, ...(error ? { error } : {}),
  });
  async function* stream(): AsyncGenerator<never> {
    for (const message of [
      { type: "system", session_id: "sess-1" },
      said("m1"), said("m1"), said("m2", "billing_error"),
      { type: "result", subtype: "success", session_id: "sess-1", num_turns: 2, total_cost_usd: 0.5, is_error: true, stop_reason: "stop_sequence", result: "x" },
    ]) yield message as never;
  }
  const events: LoopEvent[] = [];
  for await (const event of loopEvents(stream())) events.push(event);
  assert.deepEqual(events.map((event) => event.type), ["session", "step", "step", "result"]);
  const last = events.at(-1);
  assert.equal(last?.type === "result" && last.api_error, "billing_error");
  assert.equal(last?.type === "result" && last.api_error_text, undefined, "no content, no text");
});

test("2026-12-15: a result carries the API's own error text beside the SDK's code, and only while the last message had an error", async () => {
  const said = (id: string, error?: string, text?: string) => ({
    type: "assistant", session_id: "s", parent_tool_use_id: null,
    message: { id, content: text === undefined ? [] : [{ type: "text", text }] }, ...(error ? { error } : {}),
  });
  const end = { type: "result", subtype: "success", session_id: "s", num_turns: 1, total_cost_usd: 0, is_error: true, stop_reason: null, result: "x" };
  async function* stream(messages: unknown[]): AsyncGenerator<never> {
    for (const message of messages) yield message as never;
  }
  const lastOf = async (messages: unknown[]) => {
    let last: LoopEvent | undefined;
    for await (const event of loopEvents(stream(messages))) last = event;
    return last?.type === "result" ? last : undefined;
  };
  const limited = await lastOf([said("m1", "unknown", "API Error: 400 You have reached\n your specified API usage limits."), end]);
  assert.deepEqual([limited?.api_error, limited?.api_error_text], ["unknown", "API Error: 400 You have reached your specified API usage limits."]);
  const recovered = await lastOf([said("m1", "unknown", "API Error: 500"), said("m2", undefined, "a normal reply"), end]);
  assert.deepEqual([recovered?.api_error, recovered?.api_error_text], [undefined, undefined]);
});

test("helper trace: a run logs each helper the app starts, and a refused run folder is left alone", async () => {
  await inWorld(async (box) => {
    const { execFile } = helpers();
    const { query } = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-1" };
      await call("lint");
      yield result("success");
    });
    await run(box, { query, execFile });
    const file = path.join(box.run, "helper-calls.jsonl");
    const logged = fs.readFileSync(file, "utf8").trimEnd().split("\n").map((line) => (JSON.parse(line) as { command: string }).command);
    assert.deepEqual(logged, ["start-record", "lint"]);
  });
  await inWorld(async (box) => {
    assert.equal(await run(box, { execFile: helpers().execFile, allowlistPath: path.join(box.root, "none.txt") }), 2);
    assert.ok(!fs.existsSync(path.join(box.run, "helper-calls.jsonl")));
  });
});

/** ADR 0026: an earlier run of the same test beside the current run, with a passing verdict and a script. */
function earlierRun(box: World): void {
  const dir = path.join(path.dirname(box.run), "run-0-earlier");
  fs.mkdirSync(dir, { recursive: true });
  const prose = path.join(box.subjects, "prose", "case.md");
  fs.writeFileSync(path.join(dir, "intake.json"), JSON.stringify({ target: { platform: "ios" }, test_source: { path: prose } }));
  fs.writeFileSync(path.join(dir, "verdict.json"), JSON.stringify({ verdict: "PASS" }));
  fs.writeFileSync(path.join(dir, "case.py"), "tap(id='floatingCreateButton')\n");
}

test("ADR 0026 AC-26.1, AC-26.5, AC-26.7: a fresh run calls the intake agent first, hands its list to the author, and takes its spend off the budget", async () => {
  await inWorld(async (box) => {
    earlierRun(box);
    const helper = helpers();
    const { query, seen } = scripted(async function* (call, input) {
      if (input.tools.some((item) => item.name === "submit_list")) {
        yield { type: "session", session_id: "sess-intake" };
        await call("submit_list", {
          intent: "Open the editor and add a gallery block.",
          candidates: [{ step: "2", action: "tap", locator: "floatingCreateButton", from_run: "run-1", try_first: true, note: "the earlier run's create button" }],
          earlier_answers: [],
          open_questions: [],
        });
        yield result("success", { session_id: "sess-intake", num_turns: 3, total_cost_usd: 0.25 });
        return;
      }
      yield result("success");
    });
    await run(box, { execFile: helper.execFile, query });
    assert.equal(seen.length, 2, "the intake agent, then the author");
    const [intakeCall, author] = seen;
    assert.ok(intakeCall && author);
    assert.deepEqual(intakeCall.options.allowedTools, ["mcp__ldatm_intake__read_run_file", "mcp__ldatm_intake__submit_list"]);
    assert.equal(intakeCall.options.cwd, path.join(box.run, "intake-agent"));
    assert.ok(typeof author.prompt === "string" && author.prompt.includes("<earlier_runs>"));
    assert.ok(typeof author.prompt === "string" && author.prompt.includes('Step 2: tap "floatingCreateButton" (run-0-earlier, passed)'));
    assert.equal(author.options.maxBudgetUsd, 24 - 0.25, "the intake agent's spend is off the author's budget");
    const report = JSON.parse(fs.readFileSync(path.join(box.run, "intake-report.json"), "utf8")) as { outcome: string; cost_usd: number };
    assert.equal(report.outcome, "ready");
    assert.equal(report.cost_usd, 0.25);
    assert.equal(helper.spawned[0]?.sub, "start-record", "intake runs after start-record");
  });
});

test("ADR 0026 AC-26.8, AC-26.7: a resume makes no intake call, and the first segment's intake spend and time stay off the caps", async () => {
  await inWorld(async (box) => {
    earlierRun(box);
    pauseState(box);
    fs.writeFileSync(path.join(box.run, "intake-report.json"), JSON.stringify({ schema_version: 1, cost_usd: 0.4, duration_ms: 30_000, candidates: [], earlier_answers: [] }));
    const fake = helpers({
      "ask-status": { code: 0, stdout: JSON.stringify({ status: "answered", ask_id: "ask-0001", choice: "A" }) },
      resume: { code: 0, stdout: JSON.stringify({ result: "matched", session_id: "sess-1", spend_usd: 1.5, turns: 4, paused_s: 1800 }) },
    });
    const { query, seen } = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-1" };
      await call("finalize");
      yield result("success", { num_turns: 2, total_cost_usd: 2.0 });
    });
    const clock = handTimer();
    assert.equal(await run(box, { execFile: fake.execFile, query, timer: clock.timer }, undefined, true), 0);
    assert.equal(seen.length, 1, "no intake call on a resume");
    assert.equal(seen[0]?.options.maxBudgetUsd, 24 - 1.5 - 0.4);
    assert.deepEqual(clock.ms, [(60 + 2) * 60_000 - 30_000 - 600_000], "intake's time is off the clock too");
  });
});

test("ADR 0026: --no-intake starts the author with no list and no intake call", async () => {
  assert.equal(parseAuthorArgs(["--run-dir", "/r", "--subjects-root", "/s", "--model", "m", "--no-intake"]).intake, false);
  await inWorld(async (box) => {
    earlierRun(box);
    const { query, seen } = scripted(async function* () {
      yield result("success");
    });
    const code = await runClaude({ runDir: box.run, subjectsRoot: box.subjects, model: "model-m", intake: false }, { execFile: helpers().execFile, query, timer: handTimer().timer, log: () => {} });
    assert.equal(code, 3, "a success with no finalize ends unauthored, as without intake");
    assert.equal(seen.length, 1);
    assert.equal(fs.existsSync(path.join(box.run, "intake-report.json")), false);
  });
});

/** The event of 2026-12-15: a success result marked as an error, under the code `unknown`, with the API's own line. */
const USAGE_LIMIT_EVENT = { is_error: true, api_error: "unknown", api_error_text: "API Error: 400 You have reached your specified API usage limits. You will regain access on 2027-01-01 at 00:00 UTC." };

test("AP21 (AC-AP2.1, AC-AP2.4): the usage-limit event of 2026-12-15 ends the run with exit 4 after one model call, and the meta names api_usage_limit", async () => {
  await inWorld(async (box) => {
    const fake = scripted(async function* () {
      yield { type: "session", session_id: "sess-1" };
      yield result("success", USAGE_LIMIT_EVENT);
    });
    const code = await run(box, { execFile: helpers().execFile, query: fake.query });
    assert.equal(code, 4);
    assert.equal(fake.seen.length, 1, "one model call, and no other after it");
    assert.equal(meta(box.run).status, "attempted_and_failed");
    assert.equal(meta(box.run).failure_reason, `api_usage_limit: unknown: ${USAGE_LIMIT_EVENT.api_error_text}`);
    assert.equal(session(box.run).ended_by, "api_usage_limit");
  });
});

test("AP21 (AC-AP2.1): an auth code ends the run with exit 4 and api_auth; another code ends as today", async () => {
  await inWorld(async (box) => {
    const fake = scripted(async function* () {
      yield result("error_during_execution", { is_error: true, api_error: "authentication_failed", api_error_text: "Invalid API key" });
    });
    assert.equal(await run(box, { execFile: helpers().execFile, query: fake.query }), 4);
    assert.equal(fake.seen.length, 1);
    assert.equal(meta(box.run).failure_reason, "api_auth: authentication_failed: Invalid API key");
  });
  await inWorld(async (box) => {
    const fake = scripted(async function* () {
      yield result("success", { is_error: true, api_error: "server_error", api_error_text: "API Error: 529" });
    });
    assert.equal(await run(box, { execFile: helpers().execFile, query: fake.query }), 1, "server_error stays a runner error");
    assert.equal(meta(box.run).failure_reason, "no_progress: runner_error SDKResult (server_error: API Error: 529)");
  });
});

/** A scripted query whose intake call ends with `intakeEnd` and whose author call only counts itself. */
function intakeThen(intakeEnd: LoopEvent, submit = false): { query: QueryFn; authorCalls: () => number; intakeCalls: () => number } {
  const counts = { intake: 0, author: 0 };
  const { query } = scripted(async function* (call, input) {
    if (input.tools.some((item) => item.name === "submit_list")) {
      counts.intake += 1;
      yield { type: "session", session_id: "sess-intake" };
      if (submit) {
        await call("submit_list", { intent: "Open the editor and add a gallery block.", candidates: [], earlier_answers: [], open_questions: [] });
      }
      yield intakeEnd;
      return;
    }
    counts.author += 1;
    yield result("success");
  });
  return { query, authorCalls: () => counts.author, intakeCalls: () => counts.intake };
}

test("AP22 (AC-AP2.2): when the intake agent ends on the usage-limit event, the author loop is not started, and the run exits 4", async () => {
  await inWorld(async (box) => {
    earlierRun(box);
    const fake = intakeThen(result("success", { ...USAGE_LIMIT_EVENT, session_id: "sess-intake", total_cost_usd: 0.01 }));
    const code = await run(box, { execFile: helpers().execFile, query: fake.query });
    assert.equal(fake.intakeCalls(), 1);
    assert.equal(fake.authorCalls(), 0, "no author call after an intake usage-limit fault");
    assert.equal(code, 4);
    assert.equal(meta(box.run).failure_reason, `api_usage_limit: unknown: ${USAGE_LIMIT_EVENT.api_error_text}`);
  });
});

test("AP22 (AC-AP2.2): a list already kept doesn't start the author after an intake auth fault; another intake fault still starts it (AC-26.6)", async () => {
  await inWorld(async (box) => {
    earlierRun(box);
    const fake = intakeThen(result("success", { session_id: "sess-intake", is_error: true, api_error: "account_on_hold", api_error_text: "Your account is on hold" }), true);
    assert.equal(await run(box, { execFile: helpers().execFile, query: fake.query }), 4);
    assert.equal(fake.authorCalls(), 0);
    assert.equal(meta(box.run).failure_reason, "api_auth: account_on_hold: Your account is on hold");
  });
  await inWorld(async (box) => {
    earlierRun(box);
    const fake = intakeThen(result("success", { session_id: "sess-intake", is_error: true, api_error: "server_error", api_error_text: "API Error: 529" }));
    assert.equal(await run(box, { execFile: helpers().execFile, query: fake.query }), 3, "the author starts with no list and ends without finalize, as today");
    assert.equal(fake.authorCalls(), 1);
  });
});

/** FF-28.7's classifier cases: each with the class DR-AP1 gives it. The last three must stay `other`. */
const FF_28_7_CASES: Array<{ name: string; code: string; text: string; want: ApiFaultClass }> = [
  { name: "the recorded event of 2026-12-15", code: "unknown", text: USAGE_LIMIT_EVENT.api_error_text, want: "usage_limit" },
  { name: "a changed wording under unknown", code: "unknown", text: "API Error: 400 You have hit your monthly usage limit.", want: "other" },
  { name: "the same text under invalid_request", code: "invalid_request", text: USAGE_LIMIT_EVENT.api_error_text, want: "other" },
  { name: "a context-length error", code: "invalid_request", text: "API Error: 400 input length and max_tokens exceed context limit: 198000 + 8192 > 200000", want: "other" },
];

/** The cases a classifier gets wrong, by name. A pure function, so the test can show it a bad classifier. */
function ff287Misses(classify: (code: string, text: string) => ApiFaultClass): string[] {
  return FF_28_7_CASES.filter((item) => classify(item.code, item.text) !== item.want).map((item) => item.name);
}

test("ADR 0028 FF-28.7: the classifier and the clean stop: the recorded event is a usage limit, three near misses stay other, one model call, no author call after an intake fault", async () => {
  assert.deepEqual(ff287Misses(classifyApiError), []);
  // The bad example: a text match widened to "limit" takes the near misses for usage limits, and the group fails.
  const widened = (code: string, text: string): ApiFaultClass => (text.includes("limit") ? "usage_limit" : classifyApiError(code, text));
  assert.deepEqual(ff287Misses(widened), ["a changed wording under unknown", "the same text under invalid_request", "a context-length error"]);

  await inWorld(async (box) => {
    const fake = scripted(async function* () {
      yield result("success", USAGE_LIMIT_EVENT);
    });
    assert.equal(await run(box, { execFile: helpers().execFile, query: fake.query }), 4);
    assert.equal(fake.seen.length, 1, "one model call");
  });
  await inWorld(async (box) => {
    earlierRun(box);
    const fake = intakeThen(result("success", { ...USAGE_LIMIT_EVENT, session_id: "sess-intake" }));
    assert.equal(await run(box, { execFile: helpers().execFile, query: fake.query }), 4);
    assert.equal(fake.authorCalls(), 0, "zero author calls after an intake fault");
  });
});
