import path from "node:path";
import { fileURLToPath } from "node:url";

import { parseAuthorArgs, runAuthor } from "./runner.js";

const isMain = process.argv[1] !== undefined && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);

if (isMain) {
  try {
    const code = await runAuthor(parseAuthorArgs(process.argv.slice(2)));
    process.exit(code);
  } catch (err) {
    const message = err instanceof Error ? err.message : "runner failed";
    console.error(message);
    process.exit(2);
  }
}
