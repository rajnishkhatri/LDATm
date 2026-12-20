import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import type { LoopEvent, QueryFn, QueryInput, TimerFn } from "../../src/adapters/claude-sdk/stream.js";
import type { ExecFileFn } from "../../src/tools.js";

// A run folder under a made-up subjects root, a fake helper and a scripted query, as runner.test.ts builds them.
// Everything here is written by hand; nothing comes from a run. No model is called and no key is needed.

export const PROSE = "Open the editor.\nAdd a gallery block.\n";

export interface World {
  root: string;
  subjects: string;
  run: string;
  allowlist: string;
}

export function world(): World {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "aa-stage-"));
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
    run_id: "run-20261219-st",
    started_at: "2026-12-19T00:00:00Z",
    finished_at: "2026-12-19T00:00:01Z",
    duration_s: 1,
    test_source: { kind: "prose", path: prose },
    target: { platform: "ios", app_path: app, device_name: "iPhone 16", udid: "SIM-UDID-1", platform_version: "18.0", appium_url: "http://127.0.0.1:4723", login_profile: null },
    credentials: { env_path: "/tmp/.env", keys_present: ["WP_ADMIN_PASS"] },
    run_profile: "single",
    policies: { on_subject_unreachable: "stop", on_unlocated_step: "resolve_studio", on_weaker_rung: "amber_continue", stop_loss_minutes: 60, stop_loss_usd: 25 },
    approval: { approved_by: "hitl", approved_at: "2026-12-19T00:00:00Z", channel: "http_post" },
    provision: { status: "ready", pins_verified: true, pin_deviations: [], session_boot_s: 1, skill_tree: { head: "abc123", dirty: false } },
  };
  fs.writeFileSync(path.join(run, "intake.json"), `${JSON.stringify(intake)}\n`);
  const allowlist = path.join(root, "allowlist.txt");
  fs.writeFileSync(allowlist, "binaries/ios/\n");
  return { root, subjects, run, allowlist };
}

export async function inWorld(body: (box: World) => Promise<void>): Promise<void> {
  const box = world();
  try {
    await body(box);
  } finally {
    fs.rmSync(box.root, { recursive: true, force: true });
  }
}

type Reply = { code: number; stdout?: string };

/** A fake Python helper. `schema_check` passes unless told; other subcommands answer from the script. */
export function helpers(script: Record<string, Reply> = {}): { execFile: ExecFileFn; spawned: string[] } {
  const spawned: string[] = [];
  const execFile: ExecFileFn = async (_file, args) => {
    const at = args.findIndex((arg) => arg.endsWith(".py"));
    const name = path.basename(args[at] ?? "");
    const sub = name === "schema_check.py" ? "schema_check" : (args[at + 1] ?? "");
    spawned.push(sub);
    const reply = script[sub] ?? (sub === "schema_check" ? { code: 0, stdout: "OK intake\n" } : { code: 0 });
    return { code: reply.code, stdout: reply.stdout ?? "", stderr: "" };
  };
  return { execFile, spawned };
}

export type Call = (name: string, args?: Record<string, unknown>) => Promise<{ isError: boolean; text: string }>;

/** A scripted query: `body` calls the registered handlers and yields what the SDK would. */
export function scripted(body: (call: Call, input: QueryInput) => AsyncGenerator<LoopEvent>): { query: QueryFn; seen: QueryInput[] } {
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

export function result(subtype: Extract<LoopEvent, { type: "result" }>["subtype"], extra: Partial<Extract<LoopEvent, { type: "result" }>> = {}): LoopEvent {
  return { type: "result", subtype, session_id: "sess-1", num_turns: 4, total_cost_usd: 1.5, is_error: false, ...extra };
}

/** A timer that never fires unless the test fires it. */
export function handTimer(): { timer: TimerFn; fire: () => void } {
  const state = { fire: (): void => {} };
  return {
    timer: (fire) => {
      state.fire = fire;
      return () => {};
    },
    fire: () => state.fire(),
  };
}

/** The rows of the run's events file, or null when there is none. */
export function eventRows(run: string): Array<Record<string, unknown>> | null {
  const file = path.join(run, "run-events.jsonl");
  if (!fs.existsSync(file)) return null;
  return fs.readFileSync(file, "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as Record<string, unknown>);
}

export function argv(box: World, ...more: string[]): string[] {
  return ["--run-dir", box.run, "--subjects-root", box.subjects, "--model", "model-m", "--no-intake", ...more];
}
