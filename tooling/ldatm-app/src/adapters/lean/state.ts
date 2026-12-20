import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import type { ChatMessage } from "./client.js";
import { isRecord } from "./faults.js";

/**
 * The saved conversation of a paused run (spec ldatm-author-lean-loop, AC-LL6.7, DR-LL4; plan §3.3): its shape, the
 * store the loop saves and loads it through, and the hash that ties a pause token to one saved text. The text holds
 * what the model was sent and what it said, in clear, and no key. It is written only at a pause.
 */

export const STATE_FILE = "lean-conversation.json";

/** One conversation per run, so no name is passed. The composition root builds the store; the loop opens no file. */
export type LeanStateStore = { save(text: string): void; load(): string | undefined };

/** DR-LL4. `paused_call` is the call the run paused on, by the loop's own id: the one a resume or read prompt names. */
export type Saved = { schema: 1; label: string; model: string; messages: ChatMessage[]; paused_call: { id: string; name: string } };

/** A store that lives as long as the process: for a test, and for a pause and its resume by two adapter objects. */
export function memoryStore(): LeanStateStore {
  let kept: string | undefined;
  return { save: (text) => { kept = text; }, load: () => kept };
}

/** AC-LL6.7: one file in the run folder, written whole by a temporary file and a rename, readable by its owner only. */
export function fileStore(runDir: string): LeanStateStore {
  const file = path.join(runDir, STATE_FILE);
  return {
    save: (text) => {
      // What a save that broke off left behind is removed first, so the temporary file is always made with this mode.
      fs.rmSync(`${file}.tmp`, { force: true });
      fs.writeFileSync(`${file}.tmp`, text, { mode: 0o600 });
      fs.renameSync(`${file}.tmp`, file);
    },
    load: () => (fs.existsSync(file) ? fs.readFileSync(file, "utf8") : undefined),
  };
}

/** DR-LL4, AC-LL6.9: a token's `opaque` is the file's name and the sha256 of the saved text. It holds none of the text. */
export const opaqueOf = (text: string): string => `${STATE_FILE}#${createHash("sha256").update(text).digest("hex")}`;

/** AC-LL6.2: the saved conversation a token names. Undefined when it is missing, can't be read, isn't the text the token's hash names, isn't JSON, or isn't schema 1 under `label`. */
export function loadSaved(store: LeanStateStore, opaque: string, label: string): Saved | undefined {
  try {
    const text = store.load();
    const value: unknown = text === undefined || opaqueOf(text) !== opaque ? undefined : JSON.parse(text);
    const call = isRecord(value) ? value.paused_call : undefined;
    const ok = isRecord(value) && value.schema === 1 && value.label === label && typeof value.model === "string" && Array.isArray(value.messages) && isRecord(call) && typeof call.id === "string" && typeof call.name === "string";
    return ok ? (value as Saved) : undefined;
  } catch {
    return undefined;
  }
}
