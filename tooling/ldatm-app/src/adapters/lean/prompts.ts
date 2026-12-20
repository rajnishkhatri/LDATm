import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

/**
 * The prompt a segment that starts from a pause opens with (spec ldatm-author-lean-loop, AC-LL6.5, AC-LL6.6; plan §1,
 * choice 8): the Claude path's own two files under `prompts/`, unchanged, each with its one slot filled with the
 * paused call's id. Neither holds a person's answer: that reaches the model as the `ask` tool's result.
 */

const SLOT = "{{tool_use_id}}";

/** The app's `prompts/` folder, four levels up from the built file in `dist/src/adapters/lean/`. From `src/adapters/lean/` the same steps end above the app. */
const fromFile = (name: string): string => fs.readFileSync(path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../../prompts", name), "utf8");

/** The recall prompt for a `resume` start, the read prompt for a `read` start. The id goes in as it is. */
export function startPrompt(kind: "resume" | "read", callId: string, read: (name: string) => string = fromFile): string {
  const name = kind === "read" ? "resume-read.md" : "resume-recall.md";
  const parts = read(name).trimEnd().split(SLOT);
  // A file that lost its slot fills no prompt. The loop reports the throw as a fault, with no model call.
  if (parts.length !== 2) throw new Error(`prompts/${name} must hold ${SLOT} exactly once`);
  return parts.join(callId);
}
