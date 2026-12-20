import { ReplayExhausted, isRecord } from "./faults.js";
import type { Profile } from "./profiles.js";

/**
 * The replay stand-in (spec ldatm-author-lean-loop, DR-LL5, AC-LL9.1, AC-LL9.5; plan §1, choice 3): written HTTP
 * answers played in order in place of the network. It stands in for the client's request function, not for the
 * client, so a replayed run still goes through the request builder, the retries and the reply parser. It opens no
 * connection and reads no key.
 */

export type ReplayReply = { status: number; headers: Record<string, string>; body: unknown };

/** The profile of a replayed run (plan §3.5, `CQ-LL11`): the model is `replay`, it costs nothing, and it names no key variable. Its address is never called. */
export const REPLAY_PROFILE: Profile = { name: "replay", model: "replay", base_url: "http://localhost/replay", usd_per_mtok_in: 0, usd_per_mtok_out: 0 };

/** A replay file's replies, or why it isn't one (DR-LL5). */
export function parseReplay(text: string): { ok: true; replies: ReplayReply[] } | { ok: false; problem: string } {
  const refuse = (problem: string): { ok: false; problem: string } => ({ ok: false, problem });
  const shape = "the replay file is a JSON object with schema 1 and a replies list";
  let file: unknown;
  try {
    file = JSON.parse(text);
  } catch {
    return refuse("the replay file is not JSON");
  }
  if (!isRecord(file)) return refuse(shape);
  if (file.schema !== 1) return refuse("the replay file is not schema 1");
  if (!Array.isArray(file.replies)) return refuse(shape);
  const extra = Object.keys(file).find((key) => key !== "schema" && key !== "replies");
  if (extra !== undefined) return refuse(`the replay file has no field ${extra}`);
  for (const [at, reply] of (file.replies as unknown[]).entries()) {
    if (!isRecord(reply) || Object.keys(reply).sort().join() !== "body,headers,status") return refuse(`replies[${at}] is not an object with status, headers and body`);
    if (!Number.isInteger(reply.status) || (reply.status as number) < 200 || (reply.status as number) > 599) return refuse(`replies[${at}].status is not a whole number from 200 to 599`);
    if (!isRecord(reply.headers) || !Object.values(reply.headers).every((value) => typeof value === "string")) return refuse(`replies[${at}].headers is not an object of texts`);
  }
  return { ok: true, replies: file.replies as ReplayReply[] };
}

/** A stand-in for the client's request function: each call gives the next reply, and a call past the last throws `ReplayExhausted`. */
export function replayFetch(replies: readonly ReplayReply[]): typeof fetch {
  let next = 0;
  return async () => {
    const reply = replies[next];
    if (reply === undefined) throw new ReplayExhausted();
    next += 1;
    // A status that carries no body can't be built with one.
    const empty = reply.status === 204 || reply.status === 205 || reply.status === 304;
    return new Response(empty ? null : JSON.stringify(reply.body), { status: reply.status, headers: reply.headers });
  };
}
