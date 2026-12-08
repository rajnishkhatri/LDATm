import fs from "node:fs";
import { fileURLToPath } from "node:url";

import { parseAuthorArgs, runAuthor } from "./runner.js";

/** Compare real paths: node runs a symlinked entry from its real path, and argv[1] keeps the link. */
function invokedDirectly(): boolean {
  const entry = process.argv[1];
  if (entry === undefined) return false;
  try {
    return fs.realpathSync(entry) === fs.realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
}

if (invokedDirectly()) {
  try {
    const code = await runAuthor(parseAuthorArgs(process.argv.slice(2)));
    process.exit(code);
  } catch (err) {
    // runAuthor throws only before the first model call, so this is a refusal (exit 2).
    const message = err instanceof Error ? err.message : "runner failed";
    console.error(message);
    process.exit(2);
  }
}
