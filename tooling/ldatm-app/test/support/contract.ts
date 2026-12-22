import { execFileSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { contractCheck, type ContractCheck } from "../../src/stages/contract.js";

/** The helpers' folder, from `dist/test/support/`. */
export const HELPERS_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../../ldatm-skills-bundle/_ldatm");

/** The real checker, spawned as the composition root spawns it. */
export const realCheck = (): ContractCheck => contractCheck({ python: ["python3", "-B"], helpersDir: HELPERS_DIR });

/** A check that blocks and warns nothing, for tests about something other than the contract. */
export const passAll: ContractCheck = async (request) => ({
  kind: "answer",
  answer: { stage: "author", side: request.side, state: "none", blocked: [], warned: [], not_checked: [] },
});

/** The checker's own good example of a state, laid down in an empty folder (plan §3.2, `example`). */
export function example(state: "fresh" | "authored" | "paused" | "failed" | "replayed" | "reported", runDir: string, ledger?: string): void {
  const args = ["-B", path.join(HELPERS_DIR, "stage_contract.py"), "example", state, "--run-dir", runDir];
  if (ledger !== undefined) args.push("--ledger", ledger);
  execFileSync("python3", args, { stdio: ["ignore", "ignore", "pipe"] });
}
