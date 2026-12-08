// Tests for cas_guard_check.mjs: one flagged and one clean fixture per rule,
// edge cases, suppressions, STALE detection and exit codes.
//   node --test cas_guard_check.test.mjs
// Set CAS_MIRROR to also check that no rule is STALE against the real mirror.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, mkdtempSync, writeFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import { checkFile, staleRules, scan, isProbeOrTest } from "./cas_guard_check.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const fx = (p) => join(here, "fixtures", p);
const run = (p) => checkFile(fx(p), readFileSync(fx(p), "utf8"));
const ids = (p) => run(p).findings.map((x) => x.id);
const cli = (...args) => spawnSync(process.execPath, [join(here, "cas_guard_check.mjs"), ...args], { encoding: "utf8" });

const cases = {
  "gr-1/flag.ts": ["GR-1", "GR-1"],
  "gr-1/clean.ts": [],
  "gr-2/flag.ts": ["GR-2"],
  "gr-2/flag-inline.ts": ["GR-2"],
  "gr-2/clean.ts": [],
  "gr-3/flag.ts": ["GR-3"],
  "gr-3/clean.ts": [],
  "gr-4/flag.ts": ["GR-4", "GR-4"],
  "gr-4/clean.ts": [],
  "gr-5/flag.ts": ["GR-5", "GR-5"],
  "gr-5/clean.ts": [],
  "gr-6/flag.ts": ["GR-6", "GR-6"],
  "gr-6/clean.ts": [],
  "gr-7/flag.ts": ["GR-7"],
  "gr-7/clean-removed.ts": [],
  "gr-7/clean-sandbox.ts": [],
  "gr-8/flag.ts": ["GR-8"],
  "gr-8/clean.ts": [],
  "gr-8/flag-factory.ts": ["GR-8"],
  "gr-8/clean-factory.ts": [],
  "gr-8/clean-imported-factory.ts": [],
  "gr-9/flag.ts": ["GR-9"],
  "gr-9/clean.ts": [],
  "suppress/ok.ts": [],
  "suppress/no-reason.ts": ["GR-1", "SUPPRESS"],
  "tricky/clean.tsx": [],
};

for (const [p, want] of Object.entries(cases)) {
  test(`${p} → ${want.length ? want.join(", ") : "clean"}`, () => {
    assert.deepEqual(ids(p).sort(), [...want].sort());
  });
}

test("every rule has a flagged fixture and a clean fixture", () => {
  for (let n = 1; n <= 9; n++) {
    const id = `GR-${n}`;
    const flagged = Object.entries(cases).some(([p, w]) => p.startsWith(`gr-${n}/flag`) && w.includes(id));
    const clean = Object.entries(cases).some(([p, w]) => p.startsWith(`gr-${n}/clean`) && !w.includes(id));
    assert.ok(flagged && clean, id);
  }
});

test("a suppression with a reason is listed, not counted", () => {
  const r = run("suppress/ok.ts");
  assert.equal(r.findings.length, 0);
  assert.equal(r.suppressed.length, 1);
  assert.match(r.suppressed[0].reason, /throwaway CI/);
});

test("findings carry the right line", () => {
  const r = run("gr-2/flag.ts");
  assert.equal(r.findings[0].line, 10);
});

test("GR-7 and GR-8 are warnings, the rest errors", () => {
  assert.equal(run("gr-7/flag.ts").findings[0].severity, "warn");
  assert.equal(run("gr-8/flag.ts").findings[0].severity, "warn");
  assert.equal(run("gr-1/flag.ts").findings[0].severity, "error");
});

test("scan keeps offsets and blanks comments, strings, templates and regexes", () => {
  const src = readFileSync(fx("tricky/clean.tsx"), "utf8");
  const s = scan(src);
  assert.equal(s.code.length, src.length);
  assert.equal(s.skel.length, src.length);
  assert.ok(!/bypassPermissions/.test(s.skel));
  assert.equal(s.code.split("\n").length, src.split("\n").length);
});

test("no rule is STALE against mirror-min; the stale mirror is caught", () => {
  assert.deepEqual(staleRules(fx("mirror-min")), []);
  assert.deepEqual(staleRules(fx("mirror-stale")).map((s) => s.id), ["GR-2"]);
});

test("no rule is STALE against the real mirror (CAS_MIRROR)", { skip: !process.env.CAS_MIRROR }, () => {
  assert.deepEqual(staleRules(process.env.CAS_MIRROR), []);
});

test("exit codes: 0 clean, 1 errors, 0 warnings-only, 2 stale, 2 no mirror, 2 nothing to scan", () => {
  assert.equal(cli("--mirror", fx("mirror-min"), fx("gr-1/clean.ts")).status, 0);
  assert.equal(cli("--mirror", fx("mirror-min"), fx("gr-1/flag.ts")).status, 1);
  assert.equal(cli("--mirror", fx("mirror-min"), fx("gr-8/flag.ts")).status, 0);
  assert.equal(cli("--mirror", fx("mirror-stale"), fx("gr-1/clean.ts")).status, 2);
  assert.equal(cli("--mirror", fx("no-such-mirror"), fx("gr-1/clean.ts")).status, 2);
  const empty = mkdtempSync(join(tmpdir(), "gc-"));
  writeFileSync(join(empty, "README.md"), "x");
  assert.equal(cli("--mirror", fx("mirror-min"), empty).status, 2);
});

test("GR-10 reads ask rules from .claude/settings.json under the target", () => {
  const flagged = cli("--mirror", fx("mirror-min"), fx("gr-10/app"));
  assert.equal(flagged.status, 0); // warning only
  assert.match(flagged.stdout, /^GR-10 warn .*worker\.ts:1 .*mcp__email__send_email/m);
  const clean = cli("--mirror", fx("mirror-min"), fx("gr-10/clean-app"));
  assert.doesNotMatch(clean.stdout, /GR-10/);
});

test("GR-10 skips an offline probe that sets dontAsk on purpose, not the worker beside it", () => {
  const out = cli("--mirror", fx("mirror-min"), fx("gr-10/probe-app")).stdout;
  assert.match(out, /^GR-10 warn .*worker\.ts:1 /m);
  assert.doesNotMatch(out, /guard-probe\.ts/);
});

test("probe and test files are recognized by name or directory", () => {
  for (const p of ["app/guard-probe.ts", "app/probe.ts", "app/options.test.ts", "app/x.spec.mts", "app/test/worker.ts", "app/__tests__/w.ts", "app/probes/a.ts"])
    assert.equal(isProbeOrTest(p), true, p);
  for (const p of ["app/worker.ts", "app/probability.ts", "app/latest.ts", "app/testing-utils/x.ts"])
    assert.equal(isProbeOrTest(p), false, p);
});

test("output prints rule, severity, file:line and mirror citation", () => {
  const out = cli("--mirror", fx("mirror-min"), fx("gr-1/flag.ts")).stdout;
  assert.match(out, /^GR-1 error .*flag\.ts:3 .*\[mirror:permissions\.md#bypass-permissions-mode-bypasspermissions\]/m);
});
