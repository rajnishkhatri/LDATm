import fs from "node:fs";
import path from "node:path";

import type { ExecFileFn } from "../../src/tools.js";

/**
 * Fake Python helpers for the driver over the port (plan §2.1). Each call is recorded with its whole argv and stdin.
 * A reply may write what the real helper writes, so a pause leaves a pause state and a resume removes it. Written by
 * hand; nothing here comes from a run. No device, no model, no key.
 */

export interface FakeCall {
  sub: string;
  args: string[];
  stdin?: string;
}

export type FakeReply = { code: number; stdout?: string };
export type FakeScript = Record<string, FakeReply | ((call: FakeCall) => FakeReply)>;

/** The value after a flag in a recorded argv. */
export function flag(args: readonly string[], name: string): string | undefined {
  const at = args.indexOf(name);
  return at === -1 ? undefined : args[at + 1];
}

export function fakeHelpers(script: FakeScript = {}): { execFile: ExecFileFn; calls: FakeCall[]; subs: () => string[] } {
  const calls: FakeCall[] = [];
  const execFile: ExecFileFn = async (_file, args, options) => {
    const at = args.findIndex((arg) => arg.endsWith(".py"));
    const name = path.basename(args[at] ?? "");
    const sub = name === "schema_check.py" ? "schema_check" : (args[at + 1] ?? "");
    const call: FakeCall = { sub, args: [...args.slice(at + 1)], ...(options.input !== undefined ? { stdin: options.input } : {}) };
    calls.push(call);
    const entry = script[sub];
    const reply = typeof entry === "function" ? entry(call) : (entry ?? (sub === "schema_check" ? { code: 0, stdout: "OK intake\n" } : { code: 0, stdout: "{}" }));
    return { code: reply.code, stdout: reply.stdout ?? "", stderr: "" };
  };
  return { execFile, calls, subs: () => calls.map((call) => call.sub) };
}

/** `ask-open`, as the helper does it: the pause state names the open ask, with the session id and spend it was given. */
export function askOpens(id = "ask-0001"): (call: FakeCall) => FakeReply {
  return (call) => {
    const runDir = flag(call.args, "--run-dir") ?? "";
    const proposal = flag(call.args, "--proposal");
    const input = proposal !== undefined ? (JSON.parse(fs.readFileSync(path.join(runDir, proposal), "utf8")) as unknown) : null;
    const state = {
      open: { kind: "ask", id },
      arm: flag(call.args, "--arm"),
      session_id: flag(call.args, "--session-id"),
      spend_usd: Number(flag(call.args, "--spend-usd")),
      turns: Number(flag(call.args, "--turns")),
      paused_at: "2026-12-19T12:00:00Z",
      deferred_tool_use: { id: flag(call.args, "--tool-use-id"), name: flag(call.args, "--tool-name"), input },
    };
    fs.writeFileSync(path.join(runDir, "pause-state.json"), `${JSON.stringify(state)}\n`);
    return { code: 0, stdout: JSON.stringify({ result: "ok", status: "pending", ask_id: id, url: "http://127.0.0.1:9/" }) };
  };
}

/** `pause`, as the helper does it: the open ask stays, and the session id, spend and turns are recorded again. */
export function pausesAgain(): (call: FakeCall) => FakeReply {
  return (call) => {
    const file = path.join(flag(call.args, "--run-dir") ?? "", "pause-state.json");
    const state = fs.existsSync(file) ? (JSON.parse(fs.readFileSync(file, "utf8")) as Record<string, unknown>) : {};
    const next = { ...state, open: { kind: flag(call.args, "--open-kind"), id: flag(call.args, "--open-id") }, arm: flag(call.args, "--arm"), session_id: flag(call.args, "--session-id"), spend_usd: Number(flag(call.args, "--spend-usd")), turns: Number(flag(call.args, "--turns")) };
    fs.writeFileSync(file, `${JSON.stringify(next)}\n`);
    return { code: 0, stdout: JSON.stringify({ result: "ok" }) };
  };
}

/** `resume`, as the helper does it when the device rebuilt: the pause state goes. */
export function resumes(): (call: FakeCall) => FakeReply {
  return (call) => {
    fs.rmSync(path.join(flag(call.args, "--run-dir") ?? "", "pause-state.json"), { force: true });
    return { code: 0, stdout: JSON.stringify({ result: "matched" }) };
  };
}

/** `ask-status`: the input form (`--input -`) and the id form (`--ask-id`) each answer with their own status. */
export function askStatus(byInput: string, byId = "answered"): (call: FakeCall) => FakeReply {
  return (call) => ({ code: 0, stdout: JSON.stringify({ status: call.args.includes("--ask-id") ? byId : byInput }) });
}
