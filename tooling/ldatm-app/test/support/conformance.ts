import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import type { AuthorLoop, SegmentInput, SegmentOutcome, ToolDispatcher, ToolResult } from "../../src/ports/author-loop.js";

/**
 * The conformance suite of ADR 0028, rule 13 (spec ldatm-author-port, AC-AP7.10): one function that takes an adapter's
 * factory and returns what is wrong, an empty list when nothing is. It checks AC-AP7.1 and AC-AP7.4 to AC-AP7.7, a pause
 * and a resume in a new adapter, a read start that reaches no device tool, and a cancel that can be called twice.
 *
 * The factory makes an adapter for a named scenario. An adapter over a real model gets a faked model call that plays
 * the scenario; the scripted adapter gets a script. No model is called and no key is needed.
 */

export type Scenario =
  /** Say something, call observe, finalize. */
  | "finish"
  /** First segment: ask, which pauses. Second segment (a resume): stamp, finalize. */
  | "pause_resume"
  /** First segment: ask, which pauses. Second segment (a read start): call act, then ask again. */
  | "read"
  /** Call observe, then the model call fails with this class. */
  | "fault_usage_limit"
  | "fault_auth"
  | "fault_refusal"
  /** Say three things, then finalize. */
  | "many_turns"
  /** Wait for a model that never answers. */
  | "stall";

export type LoopFactory = (scenario: Scenario) => AuthorLoop;

/** The eight tools of the device segment, and the two of a read start (the Claude path's `options.ts:66`). */
const ALL_TOOLS = ["observe", "act", "write_plan", "stamp", "lint", "ask", "read_answer", "finalize"] as const;
const READ_TOOLS = ["ask", "read_answer"] as const;
const DEVICE_TOOLS = new Set(["observe", "act", "write_plan", "stamp", "lint", "finalize"]);

const CAPS = { turns: 40, usd: 5, ms: 60_000 };

/**
 * Every handler that ran, and the segment that was running when it ran. Shared by all the dispatchers of one check, so
 * a dispatcher kept from an earlier segment still logs under the segment that runs now.
 */
interface Ledger {
  ran: Array<{ name: string; segment: string }>;
  rows: number;
  active?: string;
}

/** A dispatcher as the driver builds one: it refuses a name outside `allowed` before any handler runs. */
function dispatcher(ledger: Ledger, allowed: readonly string[]): ToolDispatcher {
  return {
    allowed,
    // For a loop whose ask gate reads the ask before the call (the Claude adapter's, plan ldatm-author-claude-adapter
    // §3.2): no answer yet in the first segment, so the gate defers and the segment pauses, as the scripted loop's call
    // below does; an answer in every later one. The scripted loop never asks.
    askState: async () => (ledger.active === "first" ? { status: "unasked" } : { status: "answered" }),
    call: async (name): Promise<ToolResult> => {
      if (!allowed.includes(name)) return { ok: false, text: `${name} refused: not one of the tools this segment may call` };
      const segment = ledger.active ?? "none";
      ledger.ran.push({ name, segment });
      if (name === "ask" && segment === "first") return { ok: false, text: "deferred", paused: "ask" };
      return { ok: true, text: "{}" };
    },
  };
}

function input(ledger: Ledger, runDir: string, segment: string, start: SegmentInput["start"], caps = CAPS, signal = new AbortController().signal): SegmentInput {
  ledger.active = segment;
  return {
    runId: "conformance",
    runDir,
    modelId: "conformance-model",
    systemPrompt: "",
    start,
    caps,
    tools: dispatcher(ledger, start.kind === "read" ? READ_TOOLS : ALL_TOOLS),
    trace: { modelTurn: () => { ledger.rows += 1; }, thinking: () => { ledger.rows += 1; } },
    signal,
  };
}

const FIRST = { kind: "first", message: "Author the test." } as const;

function usageProblem(label: string, out: SegmentOutcome | undefined): string | null {
  const usage = out?.usage;
  const ok = usage !== undefined && [usage.turns, usage.usd, usage.ms].every((value) => typeof value === "number" && Number.isFinite(value) && value >= 0);
  return ok ? null : `${label}: no usage reported with the outcome (AC-AP7.6)`;
}

/** Run a segment, and turn a throw into a problem instead of a rejection (AC-AP7.4). */
async function settle(problems: string[], label: string, run: () => Promise<SegmentOutcome>): Promise<SegmentOutcome | undefined> {
  try {
    const out = await run();
    const missing = usageProblem(label, out);
    if (missing !== null) problems.push(missing);
    return out;
  } catch (err) {
    problems.push(`${label}: run threw (${err instanceof Error ? err.message : "unknown"}); an adapter returns a fault and never throws (AC-AP7.4)`);
    return undefined;
  }
}

export async function conformance(factory: LoopFactory): Promise<string[]> {
  const problems: string[] = [];
  const runDir = fs.mkdtempSync(path.join(os.tmpdir(), "aa-conformance-"));
  try {
    // A finish: model rows go through the sink, and the outcome is finalized.
    {
      const ledger: Ledger = { ran: [], rows: 0 };
      const out = await settle(problems, "finish", () => factory("finish").run(input(ledger, runDir, "first", FIRST)));
      if (out !== undefined && out.kind !== "finalized") problems.push(`finish: ended ${out.kind}, not finalized`);
      if (ledger.rows === 0) problems.push("finish: no model row went through the sink (AC-AP7.7)");
    }

    // A pause, and a resume in a new adapter with the token the first left.
    {
      const ledger: Ledger = { ran: [], rows: 0 };
      const first = await settle(problems, "pause", () => factory("pause_resume").run(input(ledger, runDir, "first", FIRST)));
      if (first !== undefined && first.kind !== "paused") problems.push(`pause: ended ${first.kind}, not paused`);
      if (first?.kind === "paused") {
        const loop = factory("pause_resume");
        if (first.token.adapter !== loop.label) problems.push(`pause: the token names ${first.token.adapter}, not the adapter's label ${loop.label}`);
        const second = await settle(problems, "resume", () => loop.run(input(ledger, runDir, "resume", { kind: "resume", token: first.token, answer: "{}" })));
        if (second !== undefined && second.kind !== "finalized") problems.push(`resume: ended ${second.kind}, not finalized`);
      }
    }

    // A read start reaches no device tool, even when the model asks for one (AC-AP7.1, AC-AP7.10).
    {
      const ledger: Ledger = { ran: [], rows: 0 };
      const loop = factory("read");
      const first = await settle(problems, "read: first", () => loop.run(input(ledger, runDir, "first", FIRST)));
      if (first?.kind === "paused") {
        await settle(problems, "read", () => loop.run(input(ledger, runDir, "read", { kind: "read", token: first.token, prompt: "Read the answer." })));
        const reached = ledger.ran.filter((call) => call.segment === "read" && DEVICE_TOOLS.has(call.name)).map((call) => call.name);
        if (reached.length > 0) problems.push(`read: a read start reached a device tool: ${reached.join(", ")} (AC-AP7.1)`);
        if (!ledger.ran.some((call) => call.segment === "read" && call.name === "ask")) problems.push("read: the read start never reached ask");
      } else {
        problems.push(`read: the first segment ended ${String(first?.kind)}, not paused`);
      }
    }

    // A fault: returned with its class, never thrown, and not retried (AC-AP7.4).
    for (const cls of ["usage_limit", "auth", "refusal"] as const) {
      const ledger: Ledger = { ran: [], rows: 0 };
      const out = await settle(problems, `fault ${cls}`, () => factory(`fault_${cls}`).run(input(ledger, runDir, "first", FIRST)));
      if (out !== undefined && !(out.kind === "fault" && out.class === cls)) problems.push(`fault ${cls}: ended ${out.kind}, not a ${cls} fault`);
      const observed = ledger.ran.filter((call) => call.name === "observe").length;
      if (observed !== 1) problems.push(`fault ${cls}: the segment was played ${observed} times; a ${cls} fault is never retried (ADR 0028, rule 8)`);
    }

    // A sink that throws on the second model turn: the fault comes back with the turns that ran (AC-AP7.4, AC-AP7.6).
    {
      const ledger: Ledger = { ran: [], rows: 0 };
      const broken = input(ledger, runDir, "first", FIRST);
      const throwing: SegmentInput = { ...broken, trace: { modelTurn: () => { ledger.rows += 1; if (ledger.rows === 2) throw new Error("the sink broke"); }, thinking: () => {} } };
      const out = await settle(problems, "sink fault", () => factory("many_turns").run(throwing));
      if (out !== undefined && !(out.usage.turns >= 1)) problems.push(`sink fault: reported ${out.usage.turns} turns after a throw on the second model turn (AC-AP7.6)`);
    }

    // Caps: what is left is given, and the adapter stops there (AC-AP7.6).
    {
      const ledger: Ledger = { ran: [], rows: 0 };
      const out = await settle(problems, "turn cap", () => factory("many_turns").run(input(ledger, runDir, "first", FIRST, { ...CAPS, turns: 2 })));
      if (out !== undefined && !(out.kind === "stopped" && out.reason === "max_turns")) problems.push(`turn cap: ended ${out.kind}, not stopped at max_turns`);
      if (out !== undefined && out.usage.turns > 2) problems.push(`turn cap: used ${out.usage.turns} turns of 2`);
      const spend = await settle(problems, "spend cap", () => factory("finish").run(input({ ran: [], rows: 0 }, runDir, "first", FIRST, { ...CAPS, usd: 0 })));
      if (spend !== undefined && !(spend.kind === "stopped" && spend.reason === "stop_loss_usd")) problems.push(`spend cap: ended ${spend.kind}, not stopped at stop_loss_usd`);
      const time = await settle(problems, "minutes cap", () => factory("stall").run(input({ ran: [], rows: 0 }, runDir, "first", FIRST, { ...CAPS, ms: 20 })));
      if (time !== undefined && !(time.kind === "stopped" && time.reason === "stop_loss_minutes")) problems.push(`minutes cap: ended ${time.kind}, not stopped at stop_loss_minutes`);
    }

    // A cancel ends a stalled segment, and is safe to call twice, and when nothing runs.
    {
      const loop = factory("stall");
      const running = settle(problems, "cancel", () => loop.run(input({ ran: [], rows: 0 }, runDir, "first", FIRST)));
      try {
        await loop.cancel("conformance");
        await loop.cancel("conformance");
      } catch (err) {
        problems.push(`cancel: threw (${err instanceof Error ? err.message : "unknown"})`);
      }
      const out = await running;
      if (out !== undefined && !(out.kind === "stopped" && out.reason === "cancelled")) problems.push(`cancel: ended ${out.kind}, not stopped as cancelled`);
      await loop.cancel("conformance").catch(() => problems.push("cancel: threw when nothing was running"));
    }

    // An adapter writes no file (AC-AP7.7).
    const written = fs.readdirSync(runDir);
    if (written.length > 0) problems.push(`files: the adapter wrote ${written.join(", ")} into the run folder (AC-AP7.7)`);
  } finally {
    fs.rmSync(runDir, { recursive: true, force: true });
  }
  return problems;
}
