// Tests for cas_ap_check.mjs. Run: node --test <path to this file>
// Zero dependencies: node:test, node:assert, node:child_process, node:fs.
//
// The rule fixtures run against fixtures/mirror-min, a tiny synthetic mirror
// that carries each rule's source phrase, so these tests work in any
// workspace. Set CAS_MIRROR to a real mirror to also check that no rule's
// source phrase has gone missing upstream (the workspace gate does this).
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readdirSync, readFileSync, mkdtempSync, writeFileSync, mkdirSync, symlinkSync } from "node:fs";
import { join, dirname } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const CHECKER = join(HERE, "cas_ap_check.mjs");
const FIX = join(HERE, "fixtures");
const MIRROR = join(FIX, "mirror-min");
const STALE = join(FIX, "mirror-stale");
const LINE_RE = /^AP-(\d+) (.+):(\d+) .+ \(mirror: [\w.-]+\.md:\d+(, [\w.-]+\.md:\d+)*\)$/;
// One fixture directory per rule (ap-1 … ap-8), plus cross-cutting ones
// (tokenizer, scope, spread). Every source file is a flag* or clean* fixture.
const RULE_COUNT = 8;
const SRC_RE = /\.(ts|tsx|mts|cts|js|jsx|mjs|cjs)$/;
const FIXTURE_DIRS = readdirSync(FIX).filter((d) => !d.startsWith("mirror-")).sort();

function run(args, opts = {}) {
  const r = spawnSync(process.execPath, [CHECKER, ...args], { encoding: "utf8", ...opts });
  return { code: r.status, out: r.stdout ?? "", err: r.stderr ?? "" };
}

function findings(out) {
  return out
    .split("\n")
    .filter((l) => /^AP-\d+ /.test(l))
    .map((l) => {
      const m = l.match(LINE_RE);
      assert.ok(m, `finding line has the documented format: ${l}`);
      return { rule: Number(m[1]), file: m[2], line: Number(m[3]), text: l };
    });
}

function expectedMarks(file) {
  const marks = [];
  readFileSync(file, "utf8")
    .split("\n")
    .forEach((text, i) => {
      // "expect: AP-1" or "expect: AP-1, AP-4, AP-6" (several rules on one line).
      const at = text.indexOf("expect:");
      if (at >= 0) for (const m of text.slice(at).matchAll(/AP-(\d+)/g)) marks.push({ rule: Number(m[1]), line: i + 1 });
    });
  return marks;
}

for (let n = 1; n <= RULE_COUNT; n++) {
  test(`AP-${n} has at least one flag and one clean fixture`, () => {
    const files = readdirSync(join(FIX, `ap-${n}`)).filter((f) => SRC_RE.test(f));
    assert.ok(files.some((f) => f.startsWith("flag")), "a flag* fixture");
    assert.ok(files.some((f) => f.startsWith("clean")), "a clean* fixture");
  });
}

for (const d of FIXTURE_DIRS) {
  const files = readdirSync(join(FIX, d)).filter((f) => SRC_RE.test(f));
  test(`${d}: every fixture is named flag* or clean*`, () => {
    for (const f of files) assert.match(f, /^(flag|clean)/, `fixtures/${d}/${f}`);
  });

  for (const f of files.filter((f) => f.startsWith("flag"))) {
    test(`${d}: flags ${f} exactly at its expect markers, and nothing else`, () => {
      const path = join(FIX, d, f);
      const r = run(["--mirror", MIRROR, path]);
      assert.equal(r.code, 1, `exit 1 on findings\n${r.out}${r.err}`);
      const got = findings(r.out).map((x) => `AP-${x.rule}@${x.line}`).sort();
      const want = expectedMarks(path).map((x) => `AP-${x.rule}@${x.line}`).sort();
      assert.ok(want.length > 0, "fixture has expect markers");
      assert.deepEqual(got, want, r.out);
    });
  }

  for (const f of files.filter((f) => f.startsWith("clean"))) {
    test(`${d}: leaves ${f} clean (exit 0)`, () => {
      const r = run(["--mirror", MIRROR, join(FIX, d, f)]);
      assert.equal(r.code, 0, `exit 0 on clean code\n${r.out}${r.err}`);
      assert.deepEqual(findings(r.out), []);
    });
  }
}

test("tokenizer: comments, strings, template literals and regex literals are skipped", () => {
  const r = run(["--mirror", MIRROR, join(FIX, "tokenizer", "clean-tricky.ts")]);
  assert.equal(r.code, 0, r.out + r.err);
  assert.deepEqual(findings(r.out), []);
});

test("an options object with a spread prints an info line instead of AP-6/AP-7", () => {
  const r = run(["--mirror", MIRROR, join(FIX, "ap-6", "clean-spread.ts")]);
  assert.equal(r.code, 0, r.out + r.err);
  assert.match(r.out, /^info .*clean-spread\.ts:\d+ .*spread/m);
});

test("AP-8 reports one finding per options root and names every missing BD-2 key", () => {
  const a = run(["--mirror", MIRROR, join(FIX, "ap-8", "flag.ts")]);
  const fa = findings(a.out).filter((x) => x.rule === 8);
  assert.equal(fa.length, 1, a.out);
  for (const k of ["model", "cwd", "systemPrompt", "permissionMode"]) assert.match(fa[0].text, new RegExp(`\\b${k}\\b`), fa[0].text);
  assert.doesNotMatch(fa[0].text, /allowedTools/, "tools is set, so the tool-policy part is satisfied");
  const b = run(["--mirror", MIRROR, join(FIX, "ap-8", "flag-no-tools.ts")]);
  const fb = findings(b.out).filter((x) => x.rule === 8);
  assert.equal(fb.length, 1, b.out);
  assert.match(fb[0].text, /allowedTools.*tools.*disallowedTools/, fb[0].text);
  for (const k of ["model", "cwd", "systemPrompt", "permissionMode"]) assert.doesNotMatch(fb[0].text.split("(mirror:")[0], new RegExp(`\\b${k}\\b`));
});

test("AP-8 cites the four typescript.md rows its source phrases are on", () => {
  const r = run(["--mirror", MIRROR, join(FIX, "ap-8", "flag.ts")]);
  const lines = readFileSync(join(MIRROR, "typescript.md"), "utf8").split("\n");
  const at = (needle) => lines.findIndex((l) => l.includes(needle)) + 1;
  const want = [
    "`process.cwd()` | Current working directory",
    "Default from CLI | Claude model alias or full model name",
    "If you omit it and nothing else sets a permission mode",
    "`undefined` (minimal prompt)",
  ].map((n) => `typescript.md:${at(n)}`);
  assert.ok(want.every((w) => !w.endsWith(":0")), "every source phrase is in mirror-min");
  assert.match(r.out, new RegExp(`^AP-8 .*\\(mirror: ${want.join(", ").replace(/\./g, "\\.")}\\)$`, "m"), r.out);
});

test("an unseen spread prints one info line naming the rules it skipped (SA-10)", () => {
  const r = run(["--mirror", MIRROR, join(FIX, "spread", "clean-unseen-after.ts")]);
  assert.equal(r.code, 0, r.out + r.err);
  assert.match(r.out, /^info .*clean-unseen-after\.ts:\d+ .*overrides.*AP-1.*AP-6.*AP-7/m, r.out);
  const b = run(["--mirror", MIRROR, join(FIX, "spread", "flag-unseen-before.ts")]);
  assert.match(b.out, /^info .*flag-unseen-before\.ts:\d+ .*base.*AP-6.*AP-7.*AP-8/m, b.out);
});

test("scanning a directory walks every fixture and skips node_modules", () => {
  const tmp = mkdtempSync(join(tmpdir(), "cas-ap-"));
  mkdirSync(join(tmp, "src"));
  mkdirSync(join(tmp, "node_modules", "pkg"), { recursive: true });
  writeFileSync(join(tmp, "src", "a.ts"), readFileSync(join(FIX, "ap-6", "flag.ts")));
  writeFileSync(join(tmp, "node_modules", "pkg", "b.ts"), readFileSync(join(FIX, "ap-7", "flag.ts")));
  const r = run(["--mirror", MIRROR, tmp]);
  assert.equal(r.code, 1);
  const f = findings(r.out);
  assert.deepEqual(f.map((x) => x.rule), [6]);
  assert.match(f[0].file, /src[\\/]a\.ts$/);
});

test("exit 2 with a message when a scanned path can't be read (dangling symlink)", () => {
  const tmp = mkdtempSync(join(tmpdir(), "cas-ap-dangling-"));
  writeFileSync(join(tmp, "a.ts"), readFileSync(join(FIX, "ap-6", "clean.ts")));
  symlinkSync(join(tmp, "no-such-target.ts"), join(tmp, "zz-dangling.ts"));
  const r = run(["--mirror", MIRROR, tmp]);
  assert.equal(r.code, 2, r.out + r.err);
  assert.match(r.out + r.err, /cas_ap_check: cannot verify: .*zz-dangling\.ts/, r.out + r.err);
});

test("exit 2 when there is no TS/JS file to check", () => {
  const tmp = mkdtempSync(join(tmpdir(), "cas-ap-empty-"));
  writeFileSync(join(tmp, "main.py"), "print(1)\n");
  const r = run(["--mirror", MIRROR, tmp]);
  assert.equal(r.code, 2, r.out + r.err);
  assert.match(r.out + r.err, /nothing to check/, r.out + r.err);
});

test("exit 2 when the mirror does not resolve (F-2)", () => {
  const r = run(["--mirror", join(FIX, "no-such-mirror"), join(FIX, "ap-6", "clean.ts")]);
  assert.equal(r.code, 2, r.out + r.err);
  assert.match(r.out + r.err, /mirror/i);
});

test("exit 2 when no --mirror is given and no binding resolves", () => {
  const tmp = mkdtempSync(join(tmpdir(), "cas-ap-nobind-"));
  const r = run([join(FIX, "ap-6", "clean.ts")], { cwd: tmp });
  assert.equal(r.code, 2, r.out + r.err);
});

test("the mirror path is read from a binding file's sdk_docs_mirror line", () => {
  const tmp = mkdtempSync(join(tmpdir(), "cas-ap-bind-"));
  mkdirSync(join(tmp, ".cas"));
  writeFileSync(join(tmp, ".cas", "binding.toml"), `[binding]\nsdk_docs_mirror = "${MIRROR}"\n`);
  const r = run([join(FIX, "ap-6", "flag.ts")], { cwd: tmp });
  assert.equal(r.code, 1, r.out + r.err);
  assert.deepEqual(findings(r.out).map((x) => x.rule), [6]);
});

test("a rule whose source phrase is gone is STALE: skipped, other findings still printed, exit 2", () => {
  const tmp = mkdtempSync(join(tmpdir(), "cas-ap-stale-"));
  // One file with an AP-2 pattern and an AP-6 pattern.
  writeFileSync(join(tmp, "a.ts"), readFileSync(join(FIX, "ap-2", "flag.ts")));
  writeFileSync(join(tmp, "b.ts"), readFileSync(join(FIX, "ap-6", "flag.ts")));
  const r = run(["--mirror", STALE, tmp]);
  assert.equal(r.code, 2, r.out + r.err);
  assert.match(r.out + r.err, /STALE AP-2/);
  const rules = findings(r.out).map((x) => x.rule);
  assert.ok(!rules.includes(2), "the stale rule is skipped");
  assert.ok(rules.includes(6), "other rules still report");
});

test("citations are resolved from the mirror at run time (page:line of the source phrase)", () => {
  const r = run(["--mirror", MIRROR, join(FIX, "ap-6", "flag.ts")]);
  const line = readFileSync(join(MIRROR, "typescript.md"), "utf8")
    .split("\n")
    .findIndex((l) => l.includes("Stop the query when the client-side cost estimate")) + 1;
  assert.ok(line > 0);
  assert.match(r.out, new RegExp(`\\(mirror: typescript\\.md:${line}`));
});

test("AP-4 reads valid keys from the mirror's Options table and drops rows marked 'Not an Options field'", () => {
  const r = run(["--mirror", MIRROR, "--list-option-keys"]);
  assert.equal(r.code, 0, r.out + r.err);
  const keys = r.out.trim().split(/\s+/);
  assert.ok(keys.includes("maxBudgetUsd"));
  assert.ok(keys.includes("settingSources"));
  assert.ok(!keys.includes("outputStyle"));
  assert.ok(!keys.includes("appendSystemPrompt"));
});

test("zero dependencies: every import is a node: built-in", () => {
  const src = readFileSync(CHECKER, "utf8");
  const specs = [...src.matchAll(/^\s*import[^"'`]*["']([^"']+)["']/gm)].map((m) => m[1]);
  assert.ok(specs.length > 0);
  for (const s of specs) assert.match(s, /^node:/, `non-builtin import: ${s}`);
});

test("CAS_MIRROR (optional): no rule is STALE against a real mirror", { skip: !process.env.CAS_MIRROR }, () => {
  const r = run(["--mirror", process.env.CAS_MIRROR, join(FIX, "ap-6", "clean.ts")]);
  assert.equal(r.code, 0, r.out + r.err);
  assert.doesNotMatch(r.out + r.err, /STALE/);
});
