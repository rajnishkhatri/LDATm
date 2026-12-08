// Tests for cas_check.mjs. Run: node --test <path to this file>
// Each test builds a throwaway skill tree in a temp dir: a GOOD tree that must
// pass every check, then one bad variant per check that must fail it.
// Paths and names here are made up, so this file carries no workspace paths.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, cpSync, rmSync, appendFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";

const CHECKER = join(dirname(fileURLToPath(import.meta.url)), "cas_check.mjs");

const SCHEMA = `# schema

| Key (\`{{placeholder}}\`) | Abstracts | This-workspace reference value | First-run fill-prompt |
|---|---|---|---|
| \`sdk_docs_mirror\` | mirror dir | \`my-mirror/sdk-docs\` | "Which directory holds the mirror?" |
| \`sdk_docs_index_url\` | index | \`https://example.invalid/llms.txt\` | "Which index?" |
| \`mirror_max_age_days\` | age | \`30\` | "How many days?" |
| \`app_roots\` | apps | \`["demo-app", "other-app"]\` | "Which apps?" |
| \`typecheck_cmd\` | typecheck | \`tsc -p {app}\` | "Which command?" |
| \`pilot_apps\` | pilots | \`["demo-app"]\` | "Which pilots?" |
| \`brief_home\` | briefs | \`notes/\` | "Where do briefs go?" |
| \`sdd_skills\` | sdd | \`<none>\` | "Where are sdd-* skills?" |
`;
const TEMPLATE_TOML = `[binding]\nsdk_docs_mirror = "<fill>"\n`;
const FIRST_RUN = `# First run\n\ninspect, propose, confirm, persist\n`;
const BINDING = `[binding]\nsdk_docs_mirror = "MIRROR"\napp_roots = ["demo-app", "other-app"]\n`;

const MIRROR_PAGES = {
  "overview.md": "---\nretrieved: 2026-01-01\n---\n\n# Overview\n\n## Compare the Agent SDK to other Claude tools\n\ntext\n\n```bash\n# not a heading\n```\n",
  "agent-loop.md": "# How the agent loop works\n\n## Turns and messages\n\ntext\n",
  "subagents.md": "# Subagents\n\n## Cap subagent depth, concurrency, and spend\n\ntext\n",
  "streaming-vs-single-mode.md": "# Streaming\n\n## Streaming input mode\n\ntext\n",
  "typescript.md": "# TS\n\n### `Options`\n\ntext\n",
};

const fm = (name, desc, extra = "") => `---\nname: ${name}\ntype: skill\ndescription: >-\n  ${desc}\n${extra}---\n\n`;

function routerBody() {
  const rows = [
    ["cas-lifecycle", "available", "overview.md#compare-the-agent-sdk-to-other-claude-tools"],
    ["cas-frame", "available", "agent-loop.md#turns-and-messages"],
    ["cas-build", "available", "typescript.md#options"],
    ["cas-guard", "planned", "overview.md"],
    ["cas-eval", "planned", "overview.md"],
    ["cas-ship", "planned", "overview.md"],
    ["cas-upgrade", "planned", "overview.md"],
  ];
  return [
    "# Router",
    "",
    "Before you start: resolve {{sdk_docs_mirror}} and {{sdd_skills}}.",
    "",
    "| Skill | Stage | Question | Status | Mirror pages |",
    "|---|---|---|---|---|",
    ...rows.map(([n, s, p]) => `| \`${n}\` | S | Q? | ${s} | mirror:${p} |`),
    "",
    "`sdd-*` owns the process gates; `cas-*` owns the SDK content. Review goes to the existing code-review skill.",
    "",
    "| Verify failure | Route to |",
    "|---|---|",
    "| Missing information | `cas-build` (context) or `cas-frame` (scope) |",
    "| Missing check | `cas-eval` |",
    "| A rule that isn't enforced | `cas-guard` |",
    "| A wrong default | `cas-build` |",
    "",
  ].join("\n");
}

const BRIEF_TEMPLATE = `---
type: specification
title: 'Agent brief: <name>'
description: '<one line>'
tags: [agent-brief, cas]
---

# Agent brief: <name>

## Job to be done
x
## Complexity-ladder verdict
x
## SDK choice
x (mirror:overview.md#compare-the-agent-sdk-to-other-claude-tools)
## Topology
x (mirror:subagents.md#cap-subagent-depth-concurrency-and-spend)
## Loop shape
x (mirror:streaming-vs-single-mode.md#streaming-input-mode)
## Human-in-the-loop points
x
## Success criteria
x
## Budgets
x
## Five pre-run answers
x
## Seed eval tasks

| # | Input | Expected outcome | Grader type | Covers |
|---|---|---|---|---|
| 1 | a | b | code-based | SC-1 |
| 2 | a | b | code-based | SC-1 |
| 3 | a | b | LLM judge | SC-2 |
| 4 | a | b | structured-output check | SC-2 |
| 5 | a | b | code-based | SC-3 |

## Open risks
x
`;

const AP_STUB = `const RULES = {\n  1: [],\n  2: [],\n  3: [],\n  4: [],\n  5: [],\n  6: [],\n  7: [],\n  8: [],\n};\n`;
const AP_DOC = "# Anti-patterns\n\n" + [1, 2, 3, 4, 5, 6, 7, 8].map((n) => `## AP-${n}\n\nx (mirror:typescript.md#options)\n`).join("\n");

// Build the good tree. Returns paths and a run() helper.
function goodTree() {
  const root = mkdtempSync(join(tmpdir(), "cas-check-"));
  const skills = join(root, "skills");
  const bundle = join(root, "bundle", "_cas");
  const mirror = join(root, "mirror");
  mkdirSync(bundle, { recursive: true });
  mkdirSync(mirror);
  for (const [p, t] of Object.entries(MIRROR_PAGES)) writeFileSync(join(mirror, p), t);
  writeFileSync(join(bundle, "binding.schema.md"), SCHEMA);
  writeFileSync(join(bundle, "binding.template.toml"), TEMPLATE_TOML);
  writeFileSync(join(bundle, "FIRST_RUN.md"), FIRST_RUN);
  writeFileSync(join(bundle, "binding.reference.toml"), BINDING.replace("MIRROR", "my-mirror/sdk-docs"));

  const files = {
    "cas-lifecycle/SKILL.md": fm("cas-lifecycle", "Route Claude Agent SDK work.") + routerBody(),
    "cas-frame/SKILL.md": fm("cas-frame", "Frame an agent.") + "# Frame\n\nWrite to {{brief_home}}. See mirror:agent-loop.md#turns-and-messages.\n",
    "cas-frame/references/brief-template.md": BRIEF_TEMPLATE,
    "cas-frame/references/topology.md":
      "# Topology\n\nmirror:overview.md#compare-the-agent-sdk-to-other-claude-tools mirror:agent-loop.md#turns-and-messages mirror:subagents.md#cap-subagent-depth-concurrency-and-spend mirror:streaming-vs-single-mode.md#streaming-input-mode\n",
    "cas-build/SKILL.md":
      fm("cas-build", "Build an agent harness.") +
      '# Build\n\nRun {{typecheck_cmd}}. Guards return `permissionDecision: "deny"`. `cas-guard` (planned) owns the full policy. mirror:typescript.md#options\n',
    "cas-build/references/harness.md": "# Harness\n\nmirror:typescript.md#options\n",
    "cas-build/references/tools.md": "# Tools\n",
    "cas-build/references/io-state.md": "# I/O\n",
    "cas-build/references/recovery.md": "# Recovery\n",
    "cas-build/references/anti-patterns.md": AP_DOC,
    "cas-build/scripts/cas_ap_check.mjs": AP_STUB,
  };
  for (const [p, t] of Object.entries(files)) {
    mkdirSync(dirname(join(skills, p)), { recursive: true });
    writeFileSync(join(skills, p), t);
  }
  for (const s of ["cas-lifecycle", "cas-frame", "cas-build"])
    for (const f of ["binding.schema.md", "binding.template.toml", "FIRST_RUN.md"]) cpSync(join(bundle, f), join(skills, s, f));
  const cursor = join(root, "cursor");
  cpSync(skills, cursor, { recursive: true });

  // run(extra, { binding: false }) leaves out --binding, so the checker
  // resolves the binding itself (.cas/binding.toml, else the bundle's reference).
  const run = (extra = [], { binding = true, cwd = root } = {}) => {
    const r = spawnSync(
      process.execPath,
      [CHECKER, "--skills-root", skills, "--mirror", mirror, "--bundle", bundle, ...(binding ? ["--binding", join(bundle, "binding.reference.toml")] : []), "--cursor-root", cursor, ...extra],
      { encoding: "utf8", cwd },
    );
    return { code: r.status, out: (r.stdout ?? "") + (r.stderr ?? "") };
  };
  const edit = (rel, fn, base = skills) => {
    const p = join(base, rel);
    writeFileSync(p, fn(readFileSync(p, "utf8")));
  };
  const both = (rel, fn) => {
    edit(rel, fn, skills);
    edit(rel, fn, cursor);
  };
  return { root, skills, bundle, mirror, cursor, run, edit, both };
}

function expectFail(t, id) {
  const r = t.run();
  assert.equal(r.code, 1, `exit 1 expected\n${r.out}`);
  assert.match(r.out, new RegExp(`^FAIL ${id.replace("-", "\\-")}\\b`, "m"), r.out);
}

test("the good tree passes every check", () => {
  const t = goodTree();
  const r = t.run();
  assert.equal(r.code, 0, r.out);
  assert.doesNotMatch(r.out, /^FAIL/m);
});

// ---- B-1 binding files
test("B-1: a skill missing a binding file fails", () => {
  const t = goodTree();
  rmSync(join(t.skills, "cas-frame", "FIRST_RUN.md"));
  rmSync(join(t.cursor, "cas-frame", "FIRST_RUN.md"));
  expectFail(t, "B-1");
});
test("B-1: a binding file that differs from the bundle master fails", () => {
  const t = goodTree();
  t.both("cas-build/binding.template.toml", (s) => s + "# drift\n");
  expectFail(t, "B-1");
});

// ---- B-2, B-3 placeholders and schema
test("B-2: a placeholder that is not a schema key fails", () => {
  const t = goodTree();
  t.both("cas-frame/SKILL.md", (s) => s + "\nUse {{not_a_key}}.\n");
  expectFail(t, "B-2");
});
test("B-2: placeholders in reference files are checked too", () => {
  const t = goodTree();
  t.both("cas-build/references/tools.md", (s) => s + "\n{{mystery}}\n");
  expectFail(t, "B-2");
});
test("B-3: a schema missing one of the 8 keys fails", () => {
  const t = goodTree();
  const cut = (s) => s.replace(/^\| `pilot_apps`.*\n/m, "");
  t.edit("binding.schema.md", cut, t.bundle);
  for (const s of ["cas-lifecycle", "cas-frame", "cas-build"]) t.both(`${s}/binding.schema.md`, cut);
  expectFail(t, "B-3");
});
test("B-3: a schema row without a fill-prompt fails", () => {
  const t = goodTree();
  const cut = (s) => s.replace('"How many days?"', "");
  t.edit("binding.schema.md", cut, t.bundle);
  for (const s of ["cas-lifecycle", "cas-frame", "cas-build"]) t.both(`${s}/binding.schema.md`, cut);
  expectFail(t, "B-3");
});

// ---- B-5 cursor mirror
test("B-5: a Cursor copy that differs fails", () => {
  const t = goodTree();
  t.edit("cas-build/SKILL.md", (s) => s + "\nextra\n", t.cursor);
  expectFail(t, "B-5");
});
test("B-5: a Cursor copy missing a file fails", () => {
  const t = goodTree();
  rmSync(join(t.cursor, "cas-build", "references", "tools.md"));
  expectFail(t, "B-5");
});

// ---- B-6 workspace-only paths
test("B-6: the mirror path in a skill body fails", () => {
  const t = goodTree();
  t.both("cas-build/references/harness.md", (s) => s + "\nRead my-mirror/sdk-docs/typescript.md\n");
  expectFail(t, "B-6");
});
test("B-6: an app root name in a skill body fails", () => {
  const t = goodTree();
  t.both("cas-frame/SKILL.md", (s) => s + "\nLike other-app does.\n");
  expectFail(t, "B-6");
});
test("B-6: a longer name that merely contains an app root is not a path token", () => {
  const t = goodTree();
  t.both("cas-frame/SKILL.md", (s) => s + "\nA demo-application is fine.\n");
  const r = t.run();
  assert.equal(r.code, 0, r.out);
});

test("B-6: a path written as ./<mirror path>/page.md fails", () => {
  const t = goodTree();
  t.both("cas-build/references/harness.md", (s) => s + "\nRead ./my-mirror/sdk-docs/typescript.md first.\n");
  expectFail(t, "B-6");
});
test("B-6: an app root written as `../<app>` fails", () => {
  const t = goodTree();
  t.both("cas-frame/SKILL.md", (s) => s + "\nCompare with `../other-app`.\n");
  expectFail(t, "B-6");
});
test("B-6: an app root written as /<app>/ fails", () => {
  const t = goodTree();
  t.both("cas-build/references/tools.md", (s) => s + "\nSee /demo-app/src.\n");
  expectFail(t, "B-6");
});
test("B-6: a deeper path segment or URL segment that equals an app root is not a workspace path", () => {
  const t = goodTree();
  t.both("cas-frame/SKILL.md", (s) => s + "\nUpstream: https://example.invalid/demos/tree/main/demo-app and vendor/other-app.\n");
  const r = t.run();
  assert.equal(r.code, 0, r.out);
});

// ---- binding resolution (SA-6): --binding, else .cas/binding.toml, else the bundle reference
const CAS_BINDING = `[binding]\nsdk_docs_mirror = "my-mirror/sdk-docs"\napp_roots = ["cas-only-app"]\n`;
test("binding: --binding wins over .cas/binding.toml", () => {
  const t = goodTree();
  mkdirSync(join(t.root, ".cas"));
  writeFileSync(join(t.root, ".cas", "binding.toml"), CAS_BINDING);
  t.both("cas-frame/SKILL.md", (s) => s + "\nLike cas-only-app does.\n");
  const r = t.run();
  assert.equal(r.code, 0, r.out);
  t.both("cas-frame/SKILL.md", (s) => s + "\nLike other-app does.\n");
  expectFail(t, "B-6");
});
test("binding: without --binding, .cas/binding.toml (found from the current directory upward) is used before the bundle reference", () => {
  const t = goodTree();
  mkdirSync(join(t.root, ".cas"));
  writeFileSync(join(t.root, ".cas", "binding.toml"), CAS_BINDING);
  mkdirSync(join(t.root, "sub"));
  t.both("cas-frame/SKILL.md", (s) => s + "\nLike other-app does.\n");
  let r = t.run([], { binding: false, cwd: join(t.root, "sub") });
  assert.equal(r.code, 0, `other-app is only in the bundle reference, which must not be read\n${r.out}`);
  t.both("cas-frame/SKILL.md", (s) => s + "\nLike cas-only-app does.\n");
  r = t.run([], { binding: false, cwd: join(t.root, "sub") });
  assert.equal(r.code, 1, r.out);
  assert.match(r.out, /^FAIL B-6 .*cas-only-app/m, r.out);
});
test("binding: without --binding or .cas/binding.toml, the bundle's binding.reference.toml is used", () => {
  const t = goodTree();
  t.both("cas-frame/SKILL.md", (s) => s + "\nLike other-app does.\n");
  const r = t.run([], { binding: false });
  assert.equal(r.code, 1, r.out);
  assert.match(r.out, /^FAIL B-6 .*other-app/m, r.out);
});

// ---- L-1, L-3, L-4 router
test("L-1: a router missing one of the seven skills fails", () => {
  const t = goodTree();
  t.both("cas-lifecycle/SKILL.md", (s) => s.replace(/^\| `cas-ship`.*\n/m, ""));
  expectFail(t, "L-1");
});
test("L-1: a status that contradicts what is installed fails", () => {
  const t = goodTree();
  t.both("cas-lifecycle/SKILL.md", (s) => s.replace("| `cas-frame` | S | Q? | available", "| `cas-frame` | S | Q? | planned"));
  expectFail(t, "L-1");
});
test("L-1: a skill row with no mirror page fails", () => {
  const t = goodTree();
  t.both("cas-lifecycle/SKILL.md", (s) => s.replace("| planned | mirror:overview.md |\n| `cas-eval`", "| planned | none |\n| `cas-eval`"));
  expectFail(t, "L-1");
});
test("L-3: a router missing a Verify-failure routing row fails", () => {
  const t = goodTree();
  t.both("cas-lifecycle/SKILL.md", (s) => s.replace(/^\| A wrong default.*\n/m, ""));
  expectFail(t, "L-3");
});
test("L-4: a router without the A3 split fails", () => {
  const t = goodTree();
  t.both("cas-lifecycle/SKILL.md", (s) => s.replace("owns the process gates", "does process"));
  expectFail(t, "L-4");
});

// ---- FR-1, FR-3, FR-4, FR-7 brief template
test("FR-1: a brief template missing a section fails", () => {
  const t = goodTree();
  t.both("cas-frame/references/brief-template.md", (s) => s.replace("## Budgets\nx\n", ""));
  expectFail(t, "FR-1");
});
test("FR-4: a brief template with fewer than 5 seed rows fails", () => {
  const t = goodTree();
  t.both("cas-frame/references/brief-template.md", (s) => s.replace(/^\| 5 \|.*\n/m, ""));
  expectFail(t, "FR-4");
});
test("FR-7: a brief template without the agent-brief tag fails", () => {
  const t = goodTree();
  t.both("cas-frame/references/brief-template.md", (s) => s.replace("agent-brief, ", ""));
  expectFail(t, "FR-7");
});
test("FR-3: a Loop shape section with no mirror citation fails", () => {
  const t = goodTree();
  t.both("cas-frame/references/brief-template.md", (s) => s.replace("x (mirror:streaming-vs-single-mode.md#streaming-input-mode)", "x"));
  expectFail(t, "FR-3");
});

// ---- BD-10 citations
test("BD-10: a citation to a page the mirror lacks fails", () => {
  const t = goodTree();
  t.both("cas-build/references/tools.md", (s) => s + "\nmirror:no-such-page.md#x\n");
  expectFail(t, "BD-10");
});
test("BD-10: a citation to a heading the page lacks fails", () => {
  const t = goodTree();
  t.both("cas-build/references/tools.md", (s) => s + "\nmirror:subagents.md#no-such-heading\n");
  expectFail(t, "BD-10");
});
test("BD-10: a heading inside a code fence does not count", () => {
  const t = goodTree();
  t.both("cas-build/references/tools.md", (s) => s + "\nmirror:overview.md#not-a-heading\n");
  expectFail(t, "BD-10");
});
test("BD-10: a line citation past the end of the page fails", () => {
  const t = goodTree();
  t.both("cas-build/references/tools.md", (s) => s + "\nmirror:agent-loop.md:9999\n");
  expectFail(t, "BD-10");
});
test("exit 2 when the mirror does not resolve (citations can't be checked)", () => {
  const t = goodTree();
  const r = t.run(["--mirror", join(t.root, "nowhere")]);
  assert.equal(r.code, 2, r.out);
});

// ---- BD-8
test("BD-8: cas-build without the deny baseline fails", () => {
  const t = goodTree();
  t.both("cas-build/SKILL.md", (s) => s.replace('`permissionDecision: "deny"`', "a deny"));
  expectFail(t, "BD-8");
});
test("BD-8: cas-build that never refers to cas-guard fails", () => {
  const t = goodTree();
  t.both("cas-build/SKILL.md", (s) => s.replace("`cas-guard` (planned)", "a later skill"));
  expectFail(t, "BD-8");
});

// ---- N-1, N-4 sizes and layout
test("N-1: a SKILL.md over 500 lines fails", () => {
  const t = goodTree();
  t.both("cas-frame/SKILL.md", (s) => s + "line\n".repeat(500));
  expectFail(t, "N-1");
});
test("N-4: a reference file over 300 lines fails", () => {
  const t = goodTree();
  t.both("cas-build/references/tools.md", (s) => s + "line\n".repeat(300));
  expectFail(t, "N-4");
});
test("N-4: cas-build without one of the four sub-area references fails", () => {
  const t = goodTree();
  rmSync(join(t.skills, "cas-build", "references", "recovery.md"));
  rmSync(join(t.cursor, "cas-build", "references", "recovery.md"));
  expectFail(t, "N-4");
});

// ---- N-2, N-3 frontmatter
test("N-2: a description over 1,024 characters fails", () => {
  const t = goodTree();
  t.both("cas-frame/SKILL.md", (s) => s.replace("Frame an agent.", "x".repeat(1025)));
  expectFail(t, "N-2");
});
test("N-2: description plus when_to_use over 1,536 characters fails", () => {
  const t = goodTree();
  t.both("cas-frame/SKILL.md", (s) => s.replace("Frame an agent.", "x".repeat(1000)).replace("---\n\n#", `when_to_use: ${"y".repeat(600)}\n---\n\n#`));
  expectFail(t, "N-2");
});
test("N-2: a plain multi-line description is read in full (over 1,024 characters fails)", () => {
  const t = goodTree();
  const plain = `description: ${"x".repeat(600)}\n  ${"y".repeat(500)}\n`;
  t.both("cas-frame/SKILL.md", (s) => s.replace("description: >-\n  Frame an agent.\n", plain));
  assert.match(readFileSync(join(t.skills, "cas-frame", "SKILL.md"), "utf8"), /^description: x{600}\n  y{500}\n/m);
  expectFail(t, "N-2");
});
test("N-2: a plain multi-line description under the limit passes, and the next key still parses", () => {
  const t = goodTree();
  const plain = "description: Frame an agent\n  before any code.\n";
  t.both("cas-frame/SKILL.md", (s) => s.replace("description: >-\n  Frame an agent.\n", plain).replace("type: skill\n", "").replace("---\n\n#", "type: skill\n---\n\n#"));
  const r = t.run();
  assert.equal(r.code, 0, r.out);
});

test("N-3: a name that does not match the directory fails", () => {
  const t = goodTree();
  t.both("cas-frame/SKILL.md", (s) => s.replace("name: cas-frame", "name: cas-framing"));
  expectFail(t, "N-3");
});
test("N-3: a SKILL.md without type: skill fails", () => {
  const t = goodTree();
  t.both("cas-build/SKILL.md", (s) => s.replace("type: skill\n", ""));
  expectFail(t, "N-3");
});

// ---- anti-pattern table consistency
test("AP-table: anti-patterns.md and the checker's rule table must list the same rule ids", () => {
  const t = goodTree();
  t.both("cas-build/references/anti-patterns.md", (s) => s.replace(/## AP-8[\s\S]*$/, ""));
  expectFail(t, "AP-table");
});

test("a required skill that is missing fails", () => {
  const t = goodTree();
  rmSync(join(t.skills, "cas-frame"), { recursive: true });
  rmSync(join(t.cursor, "cas-frame"), { recursive: true });
  const r = t.run();
  assert.equal(r.code, 1, r.out);
  assert.match(r.out, /^FAIL \S+ .*cas-frame/m);
});

test("zero dependencies: every import is a node: built-in", () => {
  const src = readFileSync(CHECKER, "utf8");
  const specs = [...src.matchAll(/^\s*import[^"'`]*["']([^"']+)["']/gm)].map((m) => m[1]);
  assert.ok(specs.length > 0);
  for (const s of specs) assert.match(s, /^node:/, `non-builtin import: ${s}`);
});
