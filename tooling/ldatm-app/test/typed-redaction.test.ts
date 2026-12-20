import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { redactTyped } from "../src/typed-redaction.js";

// LL22 (spec ldatm-author-lean-loop, L16 and AC-LL7.3): the typed-text redaction moved out of the Claude adapter's
// `loop.ts` into one neutral function, so both model loops write `[typed]` by one rule. The Claude loop's own
// redaction tests (`claude-loop.test.ts` CA35, `review-fixes.test.ts` CAF5) still run it through the adapter.

const SRC = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src");

test("LL22 AC-LL7.3: each typed value in a text becomes [typed], as a whole value only", () => {
  assert.equal(redactTyped("I will type hunter-two into the field.", new Set(["hunter-two"])), "I will type [typed] into the field.");
  // A short value is found only where it stands alone: a typed `e` is not found inside "the".
  assert.equal(redactTyped("I typed e and hello, and now I will tap the result.", new Set(["e", "hello"])), "I typed [typed] and [typed], and now I will tap the result.");
  // The longest value first, so a value is never matched inside a marker already placed, nor inside a longer value.
  assert.equal(redactTyped("typed and typed-text", new Set(["typed", "typed-text"])), "[typed] and [typed]");
  // A value that starts or ends with a sign may touch a letter there.
  assert.equal(redactTyped("pin:#42!x", new Set(["#42!"])), "pin:[typed]x");
  // Characters that mean something in a pattern are read as themselves.
  assert.equal(redactTyped("a.c and abc", new Set(["a.c"])), "[typed] and abc");
  assert.equal(redactTyped("cost (1+1)*2 now", new Set(["(1+1)*2"])), "cost [typed] now");
  // Letters of any script count as letters.
  assert.equal(redactTyped("é and née", new Set(["é"])), "[typed] and née");
});

test("LL22: nothing typed, or an empty typed value, leaves the text as it was", () => {
  assert.equal(redactTyped("nothing was typed", new Set()), "nothing was typed");
  assert.equal(redactTyped("an empty value", new Set([""])), "an empty value");
  assert.equal(redactTyped("", new Set(["x"])), "");
});

test("LL22: the Claude loop imports the one function and holds no copy of it, and the neutral file imports nothing", () => {
  const loop = fs.readFileSync(path.join(SRC, "adapters/claude-sdk/loop.ts"), "utf8");
  assert.match(loop, /import \{ redactTyped \} from "\.\.\/\.\.\/typed-redaction\.js";/);
  assert.equal(/function redactTyped\b/.test(loop), false);
  assert.equal(/^\s*import\b/m.test(fs.readFileSync(path.join(SRC, "typed-redaction.ts"), "utf8")), false);
});
