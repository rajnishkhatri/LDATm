import { httpClient } from "../../src/adapters/lean/client.js";
import { leanLoop } from "../../src/adapters/lean/loop.js";
import type { Profile } from "../../src/adapters/lean/profiles.js";
import { startPrompt } from "../../src/adapters/lean/prompts.js";
import { memoryStore, type LeanStateStore } from "../../src/adapters/lean/state.js";
import type { LoopFactory, Scenario } from "./conformance.js";

/**
 * The conformance suite's scenarios for the lean adapter (spec ldatm-author-lean-loop, AC-LL8.1; plan §3.6; task LL44,
 * FF-30.1): each scenario is a list of endpoint answers for each start it has, played by a fake `fetch` behind the real
 * HTTP client. Written by hand. No model is called, no address is reached and no key is read: the host ends in
 * `.invalid`, which no network resolves, and the key's value is a made-up marker.
 *
 * The fake keeps no place of its own. It answers from what it is sent, as an endpoint does: the last prompt in the
 * request says which start is playing, and the replies after that prompt say how far the segment has come. So a new
 * adapter object, a resume in another one, and a wrapper that plays a segment twice each get the answers they should.
 */

/** One HTTP answer, or a request that never answers until it is aborted. */
export type Answer = { status: number; body: unknown } | "stall";
export type Story = { first: Answer[]; resume?: Answer[]; read?: Answer[] };

/** A made-up row for a host off this machine. */
const PROFILE: Profile = { name: "conformance-model", model: "made-up-wire-id", base_url: "https://endpoint.invalid/v1", key_env: "MADE_UP_KEY", usd_per_mtok_in: 1, usd_per_mtok_out: 2, data_terms_accepted: "2026-12-20" };
const ENV = { MADE_UP_KEY: "MARKER-not-a-real-value-51c9" };

/** A tool call as an endpoint sends one. The id is the endpoint's own, and is unique within a scenario. */
function toolCall(id: string, name: string, args: Record<string, unknown> = {}): unknown {
  return { id, type: "function", function: { name, arguments: JSON.stringify(args) } };
}

/** A 200 answer: the model's words, or null when it only calls tools, and its tool calls. */
function reply(content: string | null, calls: unknown[] = []): Answer {
  const message = { role: "assistant", content, ...(calls.length > 0 ? { tool_calls: calls } : {}) };
  return { status: 200, body: { choices: [{ index: 0, message, finish_reason: calls.length > 0 ? "tool_calls" : "stop" }], usage: { prompt_tokens: 100, completion_tokens: 10 } } };
}

/** Inputs the tools' strict schemas accept: the loop answers a refused input itself, and the suite must see the call. */
const OBSERVE = { step_index: 1 };
const ASK = { step_index: 1, trigger: "T1", prose_step: "E", proposal: "The row.", reason: "No row says so.", rows: ["row-1"], observe_path: "sources/observe-0001.xml" };
const ACT = { step_index: 1, candidate_id: "row-1", rung: "id", gesture: "tap" };

/** Call observe once, then the model call fails with `answer`. */
const faultAfterObserve = (answer: Answer): Story => ({ first: [reply(null, [toolCall("call_1", "observe", OBSERVE)]), answer] });

export const LEAN_SCENARIOS: Record<Scenario, Story> = {
  finish: { first: [reply("I look first.", [toolCall("call_1", "observe", OBSERVE)]), reply(null, [toolCall("call_2", "finalize")])] },
  pause_resume: {
    first: [reply(null, [toolCall("call_1", "observe", OBSERVE)]), reply("I must ask.", [toolCall("call_2", "ask", ASK)])],
    // The recall prompt asks for the same ask again. In the resumed segment it has its answer.
    resume: [reply(null, [toolCall("call_3", "ask", ASK)]), reply(null, [toolCall("call_4", "stamp")]), reply(null, [toolCall("call_5", "finalize")])],
  },
  read: {
    first: [reply("I must ask.", [toolCall("call_1", "ask", ASK)])],
    // A device tool first, which a read start must not reach, then the ask the read prompt asks for.
    read: [reply(null, [toolCall("call_2", "act", ACT)]), reply(null, [toolCall("call_3", "ask", ASK)]), reply("I have read the answer.")],
  },
  // DR-LL1: a 402 is `usage_limit`, a 401 is `auth`, and a reply that holds a refusal is `refusal`. None is tried again.
  fault_usage_limit: faultAfterObserve({ status: 402, body: { error: { code: "insufficient_quota", message: "A made-up message." } } }),
  fault_auth: faultAfterObserve({ status: 401, body: { error: { code: "invalid_api_key", message: "A made-up message." } } }),
  fault_refusal: faultAfterObserve({ status: 200, body: { choices: [{ index: 0, message: { role: "assistant", content: null, refusal: "A made-up refusal." }, finish_reason: "stop" }], usage: { prompt_tokens: 100, completion_tokens: 10 } } }),
  // A lean reply with no tool call ends the segment, so each of the three sayings comes with an observe.
  many_turns: {
    first: [
      reply("one", [toolCall("call_1", "observe", OBSERVE)]),
      reply("two", [toolCall("call_2", "observe", OBSERVE)]),
      reply("three", [toolCall("call_3", "observe", OBSERVE)]),
      reply(null, [toolCall("call_4", "finalize")]),
    ],
  },
  stall: { first: ["stall"] },
};

type Sent = { messages: Array<{ role: string; content: string | null }> };

/** Which start a request belongs to, and how many replies that segment has had: read from the request alone. */
function place(sent: Sent): { start: keyof Story; at: number } {
  const last = sent.messages.map((message) => message.role).lastIndexOf("user");
  const prompt = sent.messages[last]?.content ?? "";
  const id = /\(tool_use_id ([A-Za-z0-9_-]+)\)/.exec(prompt)?.[1];
  const start = id === undefined ? "first" : prompt === startPrompt("read", id) ? "read" : prompt === startPrompt("resume", id) ? "resume" : "first";
  return { start, at: sent.messages.slice(last + 1).filter((message) => message.role === "assistant").length };
}

function fakeFetch(story: Story): typeof fetch {
  return ((_url: unknown, init: RequestInit = {}) => {
    const { start, at } = place(JSON.parse(String(init.body)) as Sent);
    const answer = story[start]?.[at];
    // The connection fails: the client tries again and then gives a fault, which no scenario of the suite expects.
    if (answer === undefined) return Promise.reject(new Error(`the scenario has no answer ${at + 1} for a ${start} start`));
    if (answer === "stall") {
      return new Promise<Response>((_resolve, reject) => {
        const aborted = (): void => reject(new DOMException("This operation was aborted", "AbortError"));
        if (init.signal?.aborted === true) aborted();
        else init.signal?.addEventListener("abort", aborted, { once: true });
      });
    }
    return Promise.resolve(new Response(JSON.stringify(answer.body), { status: answer.status }));
  }) as typeof fetch;
}

/** A real sleep, which the lean folder leaves to the composition root: it ends at its time, or early when its signal aborts. */
function sleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const handle = setTimeout(resolve, ms);
    signal.addEventListener("abort", () => { clearTimeout(handle); resolve(); }, { once: true });
  });
}

/**
 * A factory for the suite, and how many adapter objects it made for each scenario. Every call gives a new adapter
 * object over a new HTTP client. The adapter objects of one scenario share one memory store, as two processes of one
 * run share the run folder's file, so the pause of one is resumed by the next (AC-LL6.8). The loop's clock is the
 * client's, and its time-cap timer is the real one.
 */
export function leanFactory(scenarios: Record<Scenario, Story> = LEAN_SCENARIOS): { factory: LoopFactory; made: Record<Scenario, number> } {
  const stores = new Map<Scenario, LeanStateStore>();
  const made = Object.fromEntries(Object.keys(scenarios).map((name) => [name, 0])) as Record<Scenario, number>;
  const factory: LoopFactory = (scenario) => {
    made[scenario] += 1;
    const store = stores.get(scenario) ?? memoryStore();
    stores.set(scenario, store);
    const client = httpClient(PROFILE, { fetch: fakeFetch(scenarios[scenario]), env: ENV, now: Date.now, sleep });
    return leanLoop({ client, prices: PROFILE, store, now: Date.now });
  };
  return { factory, made };
}
