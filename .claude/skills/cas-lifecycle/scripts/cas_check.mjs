#!/usr/bin/env node
// cas_check.mjs: structural checker for the cas-* skill family.
//
// Zero dependencies (Node 18.14+ built-ins only). Checks file presence,
// frontmatter, size limits, that every {{placeholder}} is a binding-schema key,
// that every `mirror:<page>.md#<heading-slug>` citation resolves, that the
// Cursor copies are byte-identical, and that no skill file names a path that
// exists only in one workspace.
//
// Usage:
//   node cas_check.mjs [--skills-root DIR] [--mirror DIR] [--cursor-root DIR]
//                      [--binding FILE] [--bundle DIR]
// Defaults: --skills-root is the directory that holds this skill. --mirror is
// `sdk_docs_mirror` from the binding. The binding is --binding, else
// .cas/binding.toml found from the current directory upward, else
// <bundle>/binding.reference.toml. --bundle is the install bundle's `_cas/`
// directory (the master binding files); without it the skills' copies are
// compared with each other. --cursor-root is checked only when given.
// Exit codes: 0 all checks pass, 1 a check failed, 2 cannot check (no mirror).
//
// Citation slugs: heading text lowercased, everything except letters, digits,
// spaces, "_" and "-" removed, runs of spaces turned into one "-". Headings in
// fenced code blocks don't count. `mirror:<page>.md:<line>` is also accepted.

import { readFileSync, readdirSync, statSync, existsSync } from "node:fs";
import { join, resolve, relative, dirname, basename, isAbsolute, sep } from "node:path";
import { fileURLToPath } from "node:url";

const REQUIRED = ["cas-lifecycle", "cas-frame", "cas-build"];
const FAMILY = ["cas-lifecycle", "cas-frame", "cas-build", "cas-guard", "cas-eval", "cas-ship", "cas-upgrade"];
const BINDING_FILES = ["binding.schema.md", "binding.template.toml", "FIRST_RUN.md"];
const SCHEMA_KEYS = ["sdk_docs_mirror", "sdk_docs_index_url", "mirror_max_age_days", "app_roots", "typecheck_cmd", "pilot_apps", "brief_home", "sdd_skills"];
const BUILD_SUBAREAS = ["harness.md", "tools.md", "io-state.md", "recovery.md"];
const BRIEF_SECTIONS = [
  ["job to be done", /^job to be done/],
  ["complexity-ladder verdict", /^complexity[- ]ladder/],
  ["SDK choice", /^sdk choice/],
  ["topology", /^topology/],
  ["loop shape", /^loop shape/],
  ["human-in-the-loop points", /^human[- ]in[- ]the[- ]loop/],
  ["success criteria", /^success criteria/],
  ["budgets", /^budgets/],
  ["five pre-run answers", /pre-run answers/],
  ["seed eval tasks", /^seed eval tasks/],
  ["open risks", /^open risks/],
];
const ROUTES = [
  ["missing information", /missing information/, ["cas-build", "cas-frame"]],
  ["missing check", /missing check/, ["cas-eval"]],
  ["rule not enforced", /(not|n't) enforced/, ["cas-guard"]],
  ["wrong default", /wrong default/, ["cas-build"]],
];

// ---------------------------------------------------------------- arguments
function parseArgs(argv) {
  const here = dirname(fileURLToPath(import.meta.url));
  const a = { skillsRoot: resolve(here, "..", ".."), mirror: null, cursorRoot: null, binding: null, bundle: null };
  for (let i = 0; i < argv.length; i++) {
    const v = argv[i];
    if (v === "--skills-root") a.skillsRoot = resolve(argv[++i]);
    else if (v === "--mirror") a.mirror = resolve(argv[++i]);
    else if (v === "--cursor-root") a.cursorRoot = resolve(argv[++i]);
    else if (v === "--binding") a.binding = resolve(argv[++i]);
    else if (v === "--bundle") a.bundle = resolve(argv[++i]);
    else if (v === "-h" || v === "--help") a.help = true;
    else a.unknown = v;
  }
  return a;
}

function findUp(start, rel) {
  let d = resolve(start);
  for (;;) {
    const p = join(d, rel);
    if (existsSync(p)) return p;
    const up = dirname(d);
    if (up === d) return null;
    d = up;
  }
}

function readBinding(file) {
  const text = readFileSync(file, "utf8");
  const str = (k) => (text.match(new RegExp(`^\\s*${k}\\s*=\\s*"([^"]*)"`, "m")) || [])[1];
  const list = (k) => {
    const m = text.match(new RegExp(`^\\s*${k}\\s*=\\s*\\[([^\\]]*)\\]`, "m"));
    return m ? [...m[1].matchAll(/"([^"]*)"/g)].map((x) => x[1]) : [];
  };
  return { mirror: str("sdk_docs_mirror"), appRoots: list("app_roots") };
}

// ---------------------------------------------------------------- helpers
const read = (p) => readFileSync(p, "utf8");
const lines = (t) => t.split("\n").length - (t.endsWith("\n") ? 1 : 0);

function walk(dir, acc = []) {
  if (!existsSync(dir)) return acc;
  for (const e of readdirSync(dir).sort()) {
    const p = join(dir, e);
    if (statSync(p).isDirectory()) walk(p, acc);
    else acc.push(p);
  }
  return acc;
}

function frontmatter(text) {
  if (!text.startsWith("---\n")) return null;
  const end = text.indexOf("\n---", 3);
  if (end < 0) return null;
  const ls = text.slice(4, end).split("\n");
  const fm = {};
  for (let i = 0; i < ls.length; i++) {
    const m = ls[i].match(/^([A-Za-z_][\w-]*):\s*(.*)$/);
    if (!m) continue;
    let v = m[2].trim();
    if (/^[>|][-+]?$/.test(v)) {
      const folded = v.startsWith(">");
      const block = [];
      while (i + 1 < ls.length && (/^\s+\S/.test(ls[i + 1]) || ls[i + 1].trim() === "")) block.push(ls[++i].trim());
      v = folded ? block.join(" ").replace(/\s+/g, " ").trim() : block.join("\n").trim();
    } else if (/^'.*'$/.test(v)) v = v.slice(1, -1).replace(/''/g, "'");
    else if (/^".*"$/.test(v)) v = v.slice(1, -1).replace(/\\"/g, '"');
    else if (!/^['"[{]/.test(v)) {
      // A plain scalar may continue on indented lines; YAML folds them with
      // one space (a blank line becomes a newline).
      while (i + 1 < ls.length && (/^\s+\S/.test(ls[i + 1]) || (ls[i + 1].trim() === "" && /^\s+\S/.test(ls[i + 2] ?? "")))) {
        const x = ls[++i].trim();
        v = x === "" ? `${v}\n` : v === "" || v.endsWith("\n") ? v + x : `${v} ${x}`;
      }
    }
    fm[m[1]] = v;
  }
  return fm;
}

const slug = (h) => h.toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu, "").trim().replace(/\s+/g, "-");

const headingCache = new Map();
function pageInfo(mirror, page) {
  if (!headingCache.has(page)) {
    const p = join(mirror, page);
    if (!existsSync(p)) headingCache.set(page, null);
    else {
      const text = read(p);
      const slugs = new Set();
      let fence = false;
      for (const l of text.split("\n")) {
        if (/^\s*(```|~~~)/.test(l)) fence = !fence;
        else if (!fence) {
          const m = l.match(/^#{1,6}\s+(.*?)\s*#*\s*$/);
          if (m) slugs.add(slug(m[1]));
        }
      }
      headingCache.set(page, { slugs, nLines: lines(text) });
    }
  }
  return headingCache.get(page);
}

function sections(text) {
  // "## Heading" -> body text until the next "## ".
  const out = [];
  let cur = null;
  for (const l of text.split("\n")) {
    const m = l.match(/^##\s+(.*)$/);
    if (m) {
      cur = { title: m[1].trim(), body: [] };
      out.push(cur);
    } else if (cur) cur.body.push(l);
  }
  return out.map((s) => ({ title: s.title, body: s.body.join("\n") }));
}

// ---------------------------------------------------------------- main
function main() {
  const a = parseArgs(process.argv.slice(2));
  if (a.help || a.unknown) {
    console.log("usage: node cas_check.mjs [--skills-root DIR] [--mirror DIR] [--cursor-root DIR] [--binding FILE] [--bundle DIR]");
    return a.help ? 0 : 2;
  }
  const fails = [];
  const oks = [];
  const fail = (id, where, msg) => fails.push(`FAIL ${id} ${where}: ${msg}`);
  const ok = (id, msg) => oks.push(`ok   ${id} ${msg}`);
  const show = (p) => {
    const r = relative(process.cwd(), p);
    return r && !r.startsWith(".." + sep) ? r : p;
  };

  // Binding: for the mirror path (if not given) and the B-6 forbidden list.
  let bindingFile = a.binding;
  let base = process.cwd();
  if (!bindingFile) {
    bindingFile = findUp(process.cwd(), join(".cas", "binding.toml"));
    if (bindingFile) base = dirname(dirname(bindingFile));
    else if (a.bundle && existsSync(join(a.bundle, "binding.reference.toml"))) bindingFile = join(a.bundle, "binding.reference.toml");
  }
  const binding = bindingFile && existsSync(bindingFile) ? readBinding(bindingFile) : null;
  let mirror = a.mirror;
  if (!mirror && binding && binding.mirror && !binding.mirror.startsWith("<"))
    mirror = isAbsolute(binding.mirror) ? binding.mirror : resolve(base, binding.mirror);
  if (!mirror || !existsSync(join(mirror, "typescript.md"))) {
    console.log(`cas_check: cannot check citations: the SDK docs mirror does not resolve (${mirror ?? "no --mirror and no binding"}). It needs a typescript.md page.`);
    return 2;
  }

  // Skills present.
  const present = existsSync(a.skillsRoot)
    ? readdirSync(a.skillsRoot).filter((d) => /^cas-/.test(d) && existsSync(join(a.skillsRoot, d, "SKILL.md"))).sort()
    : [];
  for (const r of REQUIRED) if (!present.includes(r)) fail("B-1", show(join(a.skillsRoot, r)), `required skill ${r} is missing (no SKILL.md)`);

  // Forbidden workspace-only path tokens (B-6): the mirror path and app roots,
  // bare or written as ./x, ../x or /x. A deeper segment (a/x, a URL's /x) is
  // not this workspace's path, so it doesn't count.
  const forbidden = binding ? [binding.mirror, ...binding.appRoots].filter((v) => v && !v.startsWith("<")) : [];
  const forbiddenRes = forbidden.map((v) => ({
    v,
    re: new RegExp(`(^|[^A-Za-z0-9_.\\-/])(?:\\.{1,2}/|/)?${v.replace(/^\.\//, "").replace(/\/+$/, "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![A-Za-z0-9_\\-])`, "m"),
  }));
  if (!binding) ok("B-6", "skipped: no binding to read workspace-only paths from");

  // Master binding files.
  const master = {};
  for (const f of BINDING_FILES) {
    if (a.bundle && existsSync(join(a.bundle, f))) master[f] = read(join(a.bundle, f));
    else if (a.bundle) fail("B-1", show(join(a.bundle, f)), "master binding file missing from the bundle");
  }

  for (const s of present) {
    const dir = join(a.skillsRoot, s);
    const skillMd = join(dir, "SKILL.md");
    const text = read(skillMd);

    // N-3, N-2: frontmatter.
    const fm = frontmatter(text);
    if (!fm) fail("N-3", show(skillMd), "no YAML frontmatter");
    else {
      if (fm.name !== s) fail("N-3", show(skillMd), `name "${fm.name}" does not equal the directory name "${s}"`);
      if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(fm.name || "") || (fm.name || "").length > 64) fail("N-3", show(skillMd), "name must be kebab-case and at most 64 characters");
      if (fm.type !== "skill") fail("N-3", show(skillMd), "frontmatter must carry type: skill");
      const d = fm.description || "";
      if (!d) fail("N-3", show(skillMd), "description missing");
      if (d.length > 1024) fail("N-2", show(skillMd), `description is ${d.length} characters (max 1024)`);
      const listing = d.length + (fm.when_to_use || "").length;
      if (listing > 1536) fail("N-2", show(skillMd), `description + when_to_use is ${listing} characters (max 1536)`);
    }
    // N-1
    if (lines(text) > 500) fail("N-1", show(skillMd), `${lines(text)} lines (max 500)`);

    // N-4: reference sizes.
    const refs = walk(join(dir, "references")).filter((p) => p.endsWith(".md"));
    for (const r of refs) if (lines(read(r)) > 300) fail("N-4", show(r), `${lines(read(r))} lines (max 300)`);

    // B-1: binding files present and identical.
    for (const f of BINDING_FILES) {
      const p = join(dir, f);
      if (!existsSync(p)) fail("B-1", show(p), "binding file missing");
      else if (master[f] !== undefined && read(p) !== master[f]) fail("B-1", show(p), "differs from the bundle master copy");
      else if (master[f] === undefined && a.bundle === null) master[f] = read(p); // compare later copies with the first
    }

    // B-3: schema keys, each with a reference value and a fill-prompt.
    const schemaPath = join(dir, "binding.schema.md");
    const keys = new Set();
    if (existsSync(schemaPath)) {
      for (const l of read(schemaPath).split("\n")) {
        const m = l.match(/^\|\s*`([a-z_]+)`\s*\|(.*)\|\s*$/);
        if (!m) continue;
        const cells = m[2].split("|").map((c) => c.trim());
        keys.add(m[1]);
        if (cells.length < 3 || !cells[1] || !cells[2]) fail("B-3", show(schemaPath), `key ${m[1]} needs a reference value and a fill-prompt`);
      }
      for (const k of SCHEMA_KEYS) if (!keys.has(k)) fail("B-3", show(schemaPath), `schema is missing key ${k}`);
    }

    // Files whose contents are checked for placeholders, citations and paths.
    const bodyFiles = [skillMd, ...refs];
    const scriptFiles = walk(join(dir, "scripts"));
    for (const p of bodyFiles) {
      const t = read(p);
      // B-2
      for (const m of t.matchAll(/\{\{\s*([^}\s]+)\s*\}\}/g))
        if (!keys.has(m[1])) fail("B-2", show(p), `placeholder {{${m[1]}}} is not a key in binding.schema.md`);
      // BD-10 / FR-3: citations resolve.
      for (const m of t.matchAll(/mirror:([\w.-]+\.md)(?:#([\w-]+)|:(\d+))?/g)) {
        const info = pageInfo(mirror, m[1]);
        if (!info) fail("BD-10", show(p), `mirror:${m[1]}: no such page in the mirror`);
        else if (m[2] && !info.slugs.has(m[2])) fail("BD-10", show(p), `mirror:${m[1]}#${m[2]}: no heading with that slug`);
        else if (m[3] && (Number(m[3]) < 1 || Number(m[3]) > info.nLines)) fail("BD-10", show(p), `mirror:${m[1]}:${m[3]}: past the end of the page`);
      }
    }
    // B-6
    for (const p of [...bodyFiles, ...scriptFiles]) {
      const t = read(p);
      for (const { v, re } of forbiddenRes) if (re.test(t)) fail("B-6", show(p), `contains the workspace-only path "${v}"; use a {{placeholder}}`);
    }
  }

  // Router: L-1, L-3, L-4.
  if (present.includes("cas-lifecycle")) {
    const p = join(a.skillsRoot, "cas-lifecycle", "SKILL.md");
    const t = read(p);
    const rows = t.split("\n").filter((l) => l.startsWith("|"));
    for (const name of FAMILY) {
      const row = rows.find((l) => l.includes(`\`${name}\``) && /\b(available|planned)\b/.test(l));
      if (!row) {
        fail("L-1", show(p), `no stage-table row for ${name} with a status (available or planned)`);
        continue;
      }
      const status = row.match(/\b(available|planned)\b/)[1];
      const installed = present.includes(name);
      if ((status === "available") !== installed) fail("L-1", show(p), `${name} is marked ${status} but is ${installed ? "" : "not "}installed`);
      if (!/mirror:[\w.-]+\.md/.test(row)) fail("L-1", show(p), `the row for ${name} lists no mirror page`);
    }
    for (const [phrase, re, targets] of ROUTES) {
      const row = rows.find((l) => re.test(l.toLowerCase()) && targets.every((x) => l.includes(x)));
      if (!row) fail("L-3", show(p), `no Verify-failure routing row "${phrase}" -> ${targets.join(" / ")}`);
    }
    for (const phrase of ["owns the process gates", "owns the SDK content", "code-review"])
      if (!t.includes(phrase)) fail("L-4", show(p), `the A3 split is missing "${phrase}"`);
  }

  // Brief template: FR-1, FR-3, FR-4, FR-7.
  if (present.includes("cas-frame")) {
    const p = join(a.skillsRoot, "cas-frame", "references", "brief-template.md");
    if (!existsSync(p)) fail("FR-1", show(p), "brief template missing");
    else {
      const t = read(p);
      const secs = sections(t);
      const find = (re) => secs.find((s) => re.test(s.title.toLowerCase()));
      for (const [label, re] of BRIEF_SECTIONS) if (!find(re)) fail("FR-1", show(p), `no "## ${label}" section`);
      for (const [label, re] of [["topology", /^topology/], ["loop shape", /^loop shape/]]) {
        const s = find(re);
        if (s && !/mirror:[\w.-]+\.md/.test(s.body)) fail("FR-3", show(p), `the ${label} section has no mirror: citation`);
      }
      const seed = find(/^seed eval tasks/);
      if (seed) {
        const rows = seed.body.split("\n").filter((l) => /^\|/.test(l));
        const header = (rows[0] || "").toLowerCase();
        const data = rows.slice(1).filter((l) => !/^\|\s*:?-/.test(l));
        if (data.length < 5) fail("FR-4", show(p), `${data.length} seed-task rows (need at least 5)`);
        for (const col of ["input", "expected", "grader"]) if (!header.includes(col)) fail("FR-4", show(p), `seed table has no "${col}" column`);
      }
      const fm = frontmatter(t);
      if (!fm || fm.type !== "specification") fail("FR-7", show(p), "frontmatter must carry type: specification");
      if (!fm || !/\bagent-brief\b/.test(fm.tags || "")) fail("FR-7", show(p), "tags must include agent-brief");
    }
  }

  // cas-build: N-4 layout, BD-8, AP table.
  if (present.includes("cas-build")) {
    const dir = join(a.skillsRoot, "cas-build");
    for (const f of BUILD_SUBAREAS) if (!existsSync(join(dir, "references", f))) fail("N-4", show(join(dir, "references", f)), "cas-build sub-area reference missing");
    const t = read(join(dir, "SKILL.md"));
    if (!t.includes('permissionDecision: "deny"')) fail("BD-8", show(join(dir, "SKILL.md")), 'must state the baseline guard: `permissionDecision: "deny"`');
    if (!t.includes("cas-guard")) fail("BD-8", show(join(dir, "SKILL.md")), "must say that cas-guard owns the full permission policy");
    const apDoc = join(dir, "references", "anti-patterns.md");
    const apJs = join(dir, "scripts", "cas_ap_check.mjs");
    if (existsSync(apDoc) && existsSync(apJs)) {
      const docIds = new Set([...read(apDoc).matchAll(/^##\s+AP-(\d+)\b/gm)].map((m) => m[1]));
      const block = (read(apJs).match(/const RULES = \{([\s\S]*?)\n\};/) || [])[1] || "";
      const jsIds = new Set([...block.matchAll(/^\s{2}(\d+):/gm)].map((m) => m[1]));
      const same = docIds.size === jsIds.size && [...docIds].every((x) => jsIds.has(x));
      if (!same) fail("AP-table", show(apDoc), `rule ids differ: anti-patterns.md has [${[...docIds]}], cas_ap_check.mjs has [${[...jsIds]}]`);
    } else fail("AP-table", show(apDoc), "anti-patterns.md or scripts/cas_ap_check.mjs missing");
  }

  // B-5: Cursor copies byte-identical.
  if (a.cursorRoot) {
    for (const s of present) {
      const src = join(a.skillsRoot, s);
      const dst = join(a.cursorRoot, s);
      const files = walk(src).map((p) => relative(src, p));
      const other = new Set(walk(dst).map((p) => relative(dst, p)));
      for (const f of files) {
        if (!other.has(f)) fail("B-5", show(join(dst, f)), "missing from the Cursor copy");
        else if (!readFileSync(join(src, f)).equals(readFileSync(join(dst, f)))) fail("B-5", show(join(dst, f)), "differs from the Claude Code copy");
        other.delete(f);
      }
      for (const f of other) fail("B-5", show(join(dst, f)), "extra file in the Cursor copy");
    }
  }

  for (const id of ["N-1", "N-2", "N-3", "N-4", "B-1", "B-2", "B-3", "B-5", "B-6", "BD-8", "BD-10", "L-1", "L-3", "L-4", "FR-1", "FR-3", "FR-4", "FR-7", "AP-table"]) {
    if (id === "B-5" && !a.cursorRoot) continue;
    if (id === "B-6" && !binding) continue;
    if (!fails.some((f) => f.startsWith(`FAIL ${id} `))) ok(id, "passes");
  }
  for (const l of oks) console.log(l);
  for (const l of fails) console.log(l);
  console.log(`cas_check: ${fails.length} failure(s) across ${present.length} skill(s) [${present.join(", ")}]; mirror ${show(mirror)}`);
  return fails.length ? 1 : 0;
}

process.exitCode = main();
