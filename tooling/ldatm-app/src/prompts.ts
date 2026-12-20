import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

/**
 * The prompt file the driver's composition needs (plan ldatm-author-claude-adapter §2.1, task CA40): the author's system
 * prompt, read from `prompts/`, as `runner.ts` read it. The recall and read prompts are the Claude adapter's
 * (`adapters/claude-sdk/resume.ts`). The files under `prompts/` don't change: the eval binding names them by path.
 */

/** The app's `prompts/` folder, from `dist/src/` or `src/`. */
function promptsDir(): string {
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts");
}

export function promptPath(): string {
  return path.join(promptsDir(), "author-system.md");
}

/** The author's system prompt, read when a run starts. */
export function systemPrompt(): string {
  return fs.readFileSync(promptPath(), "utf8");
}
