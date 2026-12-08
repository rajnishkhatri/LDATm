#!/usr/bin/env node
// cas_guard_check.mjs: deterministic permission-policy checks for TypeScript
// Claude Agent SDK apps (cas-guard, rules GR-1 to GR-10).
//
//   node cas_guard_check.mjs [--mirror DIR] <file-or-dir>...
//
// Zero dependencies, Node 18.14+. Works on a comment- and string-aware scan of
// each file, not a type-checked AST, and reads one file at a time: a callback
// defined in another file is not followed.
//
// Mirror: --mirror DIR, else `sdk_docs_mirror` from the nearest
// .cas/binding.toml above the first target (resolved against that repo root).
// Each rule quotes a phrase from its mirror page; a missing phrase makes the
// rule STALE and the run exit 2.
//
// Exit: 0 clean (warnings allowed) · 1 errors · 2 couldn't verify (no mirror,
// a STALE rule, no TS/JS file scanned, an internal error).
//
// Suppress one finding with a line comment directly above it:
//   // cas-guard-allow GR-n: <reason>
// A suppression with no reason is itself an error.

import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, extname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const EXTS = new Set([".ts", ".tsx", ".mts", ".cts", ".mjs", ".cjs", ".js", ".jsx"]);
const SKIP_DIRS = new Set(["node_modules", "dist", "build", ".git", "fixtures"]);
const FILE_TOOLS = new Set(["Write", "Edit", "NotebookEdit", "MultiEdit"]);

// An offline probe or a test file (SKILL.md step 7): it builds wrong options on
// purpose to prove a check rejects them, so cross-file GR-10 doesn't judge it.
export function isProbeOrTest(p) {
  const parts = p.split(/[\\/]/);
  const base = parts.pop() ?? "";
  if (parts.some((d) => /^(tests?|__tests__|probes?)$/i.test(d))) return true;
  return /(^|[-_.])(probe|test|spec)([-_.]|$)/i.test(base.replace(/\.[cm]?[jt]sx?$/, ""))
    || /\.(test|spec)\.[cm]?[jt]sx?$/i.test(base);
}

export const RULES = {
  "GR-1": { severity: "error", cite: "permissions.md#bypass-permissions-mode-bypasspermissions",
    needles: [["permissions.md", "doesn't constrain this mode"]] },
  "GR-2": { severity: "error", cite: "hooks.md#block-the-action-when-a-callback-fails",
    needles: [["hooks.md", 'To block the action instead, set `onFailure: "block"`']] },
  "GR-3": { severity: "error", cite: "hooks.md#block-the-action-when-a-callback-fails",
    needles: [["hooks.md", "A callback that catches its own error and returns `{}` isn't failing"]] },
  "GR-4": { severity: "error", cite: "permissions.md#how-permissions-are-evaluated",
    needles: [["permissions.md", "In `dontAsk` mode, this step is skipped and the tool is denied"],
              ["permissions.md", "canUseTool will not be invoked: permissionMode 'bypassPermissions'"]] },
  "GR-5": { severity: "error", cite: "permissions.md#path-patterns-in-rules",
    needles: [["permissions.md", "If you write a path rule as `Write(path)` or `NotebookEdit(path)`"]] },
  "GR-6": { severity: "error", cite: "typescript.md#sandboxsettings",
    needles: [["typescript.md", "the model can set `dangerouslyDisableSandbox` in tool input"],
              ["typescript.md", "Set `false` to fall back to unsandboxed execution"]] },
  "GR-7": { severity: "warn", cite: "hooks.md#how-hooks-work",
    needles: [["hooks.md", "If Claude writes `.env` with a Bash command, the hook doesn't run."]] },
  "GR-8": { severity: "warn", cite: "user-input.md#handle-tool-approval-requests",
    needles: [["user-input.md", "Your callback returns one of two response types"]] },
  "GR-9": { severity: "error", cite: "permissions.md#dont-ask-mode-dontask",
    needles: [["permissions.md", "In `dontAsk` mode Claude Code denies those calls"],
              ["permissions.md", "a call to a tool marked `always_ask`, the call is still denied"]] },
  "GR-10": { severity: "warn", cite: "permissions.md#how-permissions-are-evaluated",
    needles: [["permissions.md", "If an ask rule matches, the call falls through to your"],
              ["permissions.md", "In `dontAsk` mode, this step is skipped and the tool is denied"]] },
};

// ---------------------------------------------------------------- mirror ---

function findUp(start, rel) {
  let d = resolve(start);
  if (existsSync(d) && statSync(d).isFile()) d = dirname(d);
  for (;;) {
    if (existsSync(join(d, rel))) return d;
    const p = dirname(d);
    if (p === d) return null;
    d = p;
  }
}

export function resolveMirror(arg, firstTarget) {
  if (arg) return resolve(arg);
  const root = findUp(firstTarget ?? process.cwd(), join(".cas", "binding.toml"));
  if (!root) return null;
  const m = readFileSync(join(root, ".cas", "binding.toml"), "utf8").match(/^\s*sdk_docs_mirror\s*=\s*"([^"]+)"/m);
  return m ? resolve(root, m[1]) : null;
}

const norm = (s) => s.replace(/\s+/g, " ");

export function staleRules(mirror) {
  const stale = [];
  for (const [id, r] of Object.entries(RULES)) {
    for (const [page, phrase] of r.needles) {
      const p = join(mirror, page);
      if (!existsSync(p) || !norm(readFileSync(p, "utf8")).includes(norm(phrase))) {
        stale.push({ id, page, phrase });
      }
    }
  }
  return stale;
}

// --------------------------------------------------------------- scanner ---
// Returns `code` (comments blanked) and `skel` (comments and string, template
// and regex contents blanked), both the same length as the source, plus the
// comments. Newlines are kept so offsets map to the same lines.

const REGEX_AFTER = new Set("( , = : [ ! & | ? { } ; + - * % ~ ^".split(" "));
const REGEX_WORDS = new Set(["return", "typeof", "instanceof", "in", "of", "new", "delete", "void", "throw", "case", "do", "else", "yield", "await"]);

export function scan(src) {
  const n = src.length;
  const code = src.split("");
  const skel = src.split("");
  const comments = [];
  const blank = (arr, a, b) => { for (let k = a; k < b; k++) if (arr[k] !== "\n") arr[k] = " "; };
  let prev = "";        // last significant char
  let word = "";        // last identifier/keyword
  const tmpl = [];      // brace depths at which a template ${ } closes
  let depth = 0;
  let i = 0;

  const scanTemplate = (start) => {   // start = index after ` or after }
    let j = start;
    while (j < n) {
      if (src[j] === "\\") { j += 2; continue; }
      if (src[j] === "`") { blank(skel, start, j); return { end: j + 1, open: false }; }
      if (src[j] === "$" && src[j + 1] === "{") { blank(skel, start, j); return { end: j + 2, open: true }; }
      j++;
    }
    blank(skel, start, n);
    return { end: n, open: false };
  };

  while (i < n) {
    const c = src[i], d = src[i + 1];
    if (c === "/" && d === "/") {
      const e = src.indexOf("\n", i); const end = e < 0 ? n : e;
      comments.push({ start: i, text: src.slice(i, end) });
      blank(code, i, end); blank(skel, i, end); i = end; continue;
    }
    if (c === "/" && d === "*") {
      const e = src.indexOf("*/", i + 2); const end = e < 0 ? n : e + 2;
      comments.push({ start: i, text: src.slice(i, end) });
      blank(code, i, end); blank(skel, i, end); i = end; continue;
    }
    if (c === '"' || c === "'") {
      let j = i + 1;
      while (j < n && src[j] !== c && src[j] !== "\n") j += src[j] === "\\" ? 2 : 1;
      blank(skel, i + 1, Math.min(j, n)); i = j + 1; prev = '"'; word = ""; continue;
    }
    if (c === "`") {
      const r = scanTemplate(i + 1);
      if (r.open) { tmpl.push(depth); depth++; }
      i = r.end; prev = '"'; word = ""; continue;
    }
    if (c === "/" && (prev === "" || REGEX_AFTER.has(prev) || REGEX_WORDS.has(word))) {
      let j = i + 1, cls = false;
      while (j < n && src[j] !== "\n") {
        if (src[j] === "\\") { j += 2; continue; }
        if (src[j] === "[") cls = true; else if (src[j] === "]") cls = false;
        else if (src[j] === "/" && !cls) break;
        j++;
      }
      if (j < n && src[j] === "/") {
        blank(skel, i + 1, j); j++;
        while (j < n && /[a-z]/i.test(src[j])) j++;
        i = j; prev = '"'; word = ""; continue;
      }
    }
    if (c === "{" ) depth++;
    if (c === "}") {
      depth--;
      if (tmpl.length && tmpl[tmpl.length - 1] === depth) {
        tmpl.pop();
        const r = scanTemplate(i + 1);
        if (r.open) { tmpl.push(depth); depth++; }
        i = r.end; prev = '"'; word = ""; continue;
      }
    }
    if (/[A-Za-z_$]/.test(c)) {
      let j = i; while (j < n && /[\w$]/.test(src[j])) j++;
      word = src.slice(i, j); prev = "a"; i = j; continue;
    }
    if (!/\s/.test(c)) { prev = c; word = ""; }
    i++;
  }
  return { code: code.join(""), skel: skel.join(""), comments };
}

// --------------------------------------------------------------- helpers ---

const OPEN = { "{": "}", "[": "]", "(": ")" };
const CLOSE = new Set(["}", "]", ")"]);

function matchClose(skel, open) {
  let d = 0;
  for (let i = open; i < skel.length; i++) {
    const c = skel[i];
    if (OPEN[c]) d++;
    else if (CLOSE.has(c)) { d--; if (d === 0) return i; }
  }
  return skel.length - 1;
}

// End of the value that starts at `start`: the first `,` `;` or unmatched
// closer at depth 0, or a newline at depth 0 followed by a new statement.
function valueEnd(skel, start) {
  let d = 0;
  for (let i = start; i < skel.length; i++) {
    const c = skel[i];
    if (OPEN[c]) d++;
    else if (CLOSE.has(c)) { if (d === 0) return i; d--; }
    else if (d === 0 && (c === "," || c === ";")) return i;
    else if (d === 0 && c === "\n" && /^\s*(const|let|var|function|export|import|class|type|interface)\b/.test(skel.slice(i + 1, i + 40))) return i;
  }
  return skel.length;
}

// The text of [a, b) with everything nested deeper than the first level blanked.
function topLevel(skel, a, b) {
  const out = skel.slice(a, b).split("");
  let d = 0;
  for (let k = 0; k < out.length; k++) {
    const c = out[k];
    if (OPEN[c]) { d++; if (d > 1) out[k] = " "; continue; }
    if (CLOSE.has(c)) { if (d > 1) out[k] = " "; d--; continue; }
    if (d > 1 && c !== "\n") out[k] = " ";
  }
  return out.join("");
}

// Top-level `key: value` inside the object/array [open, close]; returns
// { keyAt, start, end } or null. `key` may be a shorthand property.
function topKey(f, open, close, key) {
  const top = topLevel(f.skel, open, close + 1);
  const re = new RegExp(`(^|[{,\\s])${key}\\s*(:|,|}|\\n)`, "g");
  let m;
  while ((m = re.exec(top))) {
    const keyAt = open + m.index + m[1].length;
    if (m[2] === ":") {
      const start = open + m.index + m[0].length;
      return { keyAt, start, end: valueEnd(f.skel, start), shorthand: false };
    }
    return { keyAt, start: keyAt, end: keyAt + key.length, shorthand: true };
  }
  return null;
}

const firstNonWs = (s, i) => { while (i < s.length && /\s/.test(s[i])) i++; return i; };

// Every `function NAME` and `const|let|var NAME = …` definition: name → range.
function definitions(f) {
  const defs = new Map();
  for (const m of f.skel.matchAll(/\bfunction\s+([\w$]+)\s*\(/g)) {
    const p = matchClose(f.skel, m.index + m[0].length - 1);
    const b = f.skel.indexOf("{", p);
    if (b >= 0) defs.set(m[1], { start: m.index, end: matchClose(f.skel, b) + 1 });
  }
  for (const m of f.skel.matchAll(/\b(?:const|let|var)\s+([\w$]+)\s*(?::[^=;]*?)?=(?![=>])/g)) {
    const start = m.index + m[0].length;
    defs.set(m[1], { start, end: valueEnd(f.skel, start) });
  }
  return defs;
}

const DENY_RE = /permissionDecision\s*:\s*["'`]deny["'`]/;

// Function names whose body returns a deny decision, directly or by calling
// another such function in the same file.
function denyingNames(f) {
  const names = new Set();
  let grew = true;
  while (grew) {
    grew = false;
    for (const [name, r] of f.defs) {
      if (names.has(name)) continue;
      const body = f.code.slice(r.start, r.end);
      if (DENY_RE.test(body) || [...names].some((n) => new RegExp(`\\b${n}\\s*\\(`).test(body))) {
        names.add(name); grew = true;
      }
    }
  }
  return names;
}

const denies = (f, text) => DENY_RE.test(text) || [...f.denyNames].some((n) => new RegExp(`\\b${n}\\s*\\(`).test(text));

// Split the top level of an array [open, close] into element ranges.
function elements(skel, open, close) {
  const out = [];
  let d = 0, s = open + 1;
  for (let i = open + 1; i < close; i++) {
    const c = skel[i];
    if (OPEN[c]) d++;
    else if (CLOSE.has(c)) d--;
    else if (c === "," && d === 0) { out.push([s, i]); s = i + 1; }
  }
  out.push([s, close]);
  return out.map(([a, b]) => [firstNonWs(skel, a), b]).filter(([a, b]) => skel.slice(a, b).trim() !== "");
}

// Resolve an expression range to the text it stands for: an identifier
// resolves to its definition in this file.
function resolveExpr(f, a, b) {
  const t = f.skel.slice(a, b).trim();
  if (/^[\w$]+$/.test(t) && f.defs.has(t)) { const r = f.defs.get(t); return { ...r, name: t }; }
  return { start: a, end: b };
}

// --------------------------------------------------------------- rules -----

function lineOf(f, idx) {
  let lo = 0, hi = f.lines.length - 1;
  while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (f.lines[mid] <= idx) lo = mid; else hi = mid - 1; }
  return lo + 1;
}

function preToolUseMatchers(f) {
  const out = [];
  for (const m of f.skel.matchAll(/\bPreToolUse\s*:\s*\[/g)) {
    const open = m.index + m[0].length - 1;
    const close = matchClose(f.skel, open);
    for (const [a, b] of elements(f.skel, open, close)) {
      const r = resolveExpr(f, a, b);
      const o = firstNonWs(f.skel, r.start);
      if (f.skel[o] !== "{") continue;
      const oc = matchClose(f.skel, o);
      out.push({ open: o, close: oc, at: a });
    }
  }
  return out;
}

function matcherCallbacks(f, mo) {
  const hk = topKey(f, mo.open, mo.close, "hooks");
  if (!hk || hk.shorthand) return [];
  const ao = firstNonWs(f.skel, hk.start);
  if (f.skel[ao] !== "[") return [];
  return elements(f.skel, ao, matchClose(f.skel, ao)).map(([a, b]) => resolveExpr(f, a, b));
}

function checkFile(path, src, ctx = {}) {
  const sc = scan(src);
  const f = { path, src, code: sc.code, skel: sc.skel, comments: sc.comments, lines: [0] };
  for (let i = 0; i < src.length; i++) if (src[i] === "\n") f.lines.push(i + 1);
  f.defs = definitions(f);
  f.denyNames = denyingNames(f);
  const found = [];
  const add = (id, idx, msg) => found.push({ id, severity: RULES[id].severity, line: lineOf(f, idx), msg });

  // GR-1
  // Find the key in the skeleton (outside strings and comments), read the value from the code.
  for (const m of f.skel.matchAll(/\bpermissionMode\s*:\s*|\bsetPermissionMode\s*\(\s*/g)) {
    const v = f.code.slice(m.index + m[0].length, m.index + m[0].length + 20);
    if (/^["'`]bypassPermissions["'`]/.test(v))
      add("GR-1", m.index, "bypassPermissions: allowedTools doesn't constrain this mode, subagents inherit it, and canUseTool is shadowed");
  }
  for (const m of f.skel.matchAll(/\ballowDangerouslySkipPermissions\s*:\s*true\b/g))
    add("GR-1", m.index, "allowDangerouslySkipPermissions: true lets the session switch to bypassPermissions");

  // GR-2, GR-7
  const matchers = preToolUseMatchers(f);
  const bashRemoved = [...f.skel.matchAll(/\bdisallowedTools\s*:\s*\[/g)].some((m) => {
      const o = m.index + m[0].length - 1; return /["'`]Bash["'`]/.test(f.code.slice(o, matchClose(f.skel, o)));
    }) || [...f.skel.matchAll(/\btools\s*:\s*\[/g)].some((m) => {
      const o = m.index + m[0].length - 1; const c = matchClose(f.skel, o);
      const els = elements(f.skel, o, c).map(([a, b]) => f.code.slice(a, b).trim());
      return els.length > 0 && els.every((e) => /^["'`][\w*]+["'`]$/.test(e)) && !els.some((e) => /^["'`]Bash["'`]$/.test(e));
    });
  const sandboxOn = [...f.skel.matchAll(/\bsandbox\s*:\s*\{/g)].some((m) => {
    const o = m.index + m[0].length - 1; const k = topKey(f, o, matchClose(f.skel, o), "enabled");
    return k && !k.shorthand && /^\s*true\b/.test(f.code.slice(k.start, k.end));
  });
  for (const mo of matchers) {
    const cbs = matcherCallbacks(f, mo);
    const denying = cbs.some((r) => denies(f, f.code.slice(r.start, r.end)));
    if (!denying) continue;
    const of = topKey(f, mo.open, mo.close, "onFailure");
    const block = of && !of.shorthand && /^\s*["'`]block["'`]/.test(f.code.slice(of.start, of.end));
    if (!block) add("GR-2", mo.open, 'PreToolUse guard returns "deny" but its matcher has no onFailure: "block", so a crash lets the call through');
    const mk = topKey(f, mo.open, mo.close, "matcher");
    const mv = mk && !mk.shorthand ? f.code.slice(mk.start, mk.end).trim().match(/^["'`]([^"'`]*)["'`]$/) : null;
    if (mv && mv[1].split("|").every((t) => FILE_TOOLS.has(t.trim())) && !bashRemoved && !sandboxOn)
      add("GR-7", mo.open, `path guard on "${mv[1]}" only, while Bash is neither removed nor sandboxed: a script can write anywhere`);
  }

  // GR-3: a denying function with a catch that returns {} or continue: true
  const ranges = new Map();
  for (const n of f.denyNames) ranges.set(`${f.defs.get(n).start}`, f.defs.get(n));
  for (const mo of matchers) for (const r of matcherCallbacks(f, mo))
    if (denies(f, f.code.slice(r.start, r.end))) ranges.set(`${r.start}`, r);
  for (const r of ranges.values()) {
    const body = f.skel.slice(r.start, r.end);
    for (const m of body.matchAll(/\bcatch\b\s*(\([^)]*\))?\s*\{/g)) {
      const o = r.start + m.index + m[0].length - 1;
      const t = f.code.slice(o, matchClose(f.skel, o) + 1);
      if (/return\s*\{\s*\}|return\s*\{\s*continue\s*:\s*true\s*\}/.test(t))
        add("GR-3", o, "guard catches its own error and returns no decision, so onFailure: \"block\" never fires");
    }
    for (const m of f.code.slice(r.start, r.end).matchAll(/\.catch\(\s*(?:\([^)]*\)|[\w$]+)\s*=>\s*\(\s*\{\s*\}\s*\)\s*\)/g))
      add("GR-3", r.start + m.index, "guard swallows a rejection into {}, so onFailure: \"block\" never fires");
  }

  // GR-4, GR-8: canUseTool
  for (const m of f.skel.matchAll(/\bcanUseTool\b/g)) {
    const after = f.skel.slice(m.index + 10, m.index + 40);
    if (!/^\s*[:,}\n]/.test(after)) continue;
    // enclosing object
    let d = 0, o = -1;
    for (let i = m.index - 1; i >= 0; i--) {
      const c = f.skel[i];
      if (CLOSE.has(c)) d++;
      else if (OPEN[c]) { if (d === 0) { o = i; break; } d--; }
    }
    if (o < 0 || f.skel[o] !== "{") continue;
    const oc = matchClose(f.skel, o);
    const ck = topKey(f, o, oc, "canUseTool");
    if (!ck || ck.keyAt !== m.index) continue;
    const pm = topKey(f, o, oc, "permissionMode");
    const mode = pm && !pm.shorthand ? (f.code.slice(pm.start, pm.end).match(/^\s*["'`](\w+)["'`]/) || [])[1] : undefined;
    if (mode === "dontAsk") add("GR-4", m.index, 'canUseTool with permissionMode "dontAsk": the callback is never called; every call that would reach it is denied');
    if (mode === "bypassPermissions") add("GR-4", m.index, 'canUseTool with permissionMode "bypassPermissions": calls are approved before the callback is consulted');
    const r = ck.shorthand ? resolveExpr(f, ck.start, ck.end) : resolveExpr(f, firstNonWs(f.skel, ck.start), ck.end);
    const expr = f.skel.slice(r.start, r.end).trim();
    const bareUnknown = !r.name && /^[\w$.]+$/.test(expr);   // imported: not followed
    // A factory call, `canUseTool: makeApprover(x)`: follow a factory defined in
    // this file one level to its body; one defined elsewhere isn't judged.
    const a0 = firstNonWs(f.skel, r.start);
    let e0 = r.end; while (e0 > a0 && /\s/.test(f.skel[e0 - 1])) e0--;
    const call = !r.name && f.skel.slice(a0, e0).match(/^(?!(?:async|function|new|await)\b)([\w$]+)\s*\(/);
    const isCall = call && matchClose(f.skel, a0 + call[0].length - 1) === e0 - 1;
    const factory = isCall ? f.defs.get(call[1]) : undefined;
    const unseen = bareUnknown || (isCall && !factory);
    const body = factory ? f.code.slice(factory.start, factory.end) : f.code.slice(r.start, r.end);
    if (!unseen && !/["'`]deny["'`]/.test(body))
      add("GR-8", m.index, "canUseTool never returns deny: an approval that can't say no approves everything");
  }

  // GR-5
  for (const m of f.skel.matchAll(/\b(?:allowedTools|disallowedTools)\s*:\s*\[/g)) {
    const o = m.index + m[0].length - 1; const c = matchClose(f.skel, o);
    for (const w of f.code.slice(o, c).matchAll(/["'`](Write|NotebookEdit)\(/g))
      add("GR-5", o + w.index, `${w[1]}(path) matches no call; write path rules as Edit(path)`);
  }

  // GR-6
  for (const m of f.skel.matchAll(/\bsandbox\s*:\s*\{/g)) {
    const o = m.index + m[0].length - 1; const c = matchClose(f.skel, o);
    const en = topKey(f, o, c, "enabled");
    if (!en || en.shorthand || !/^\s*true\b/.test(f.code.slice(en.start, en.end))) continue;
    const fi = topKey(f, o, c, "failIfUnavailable");
    if (fi && !fi.shorthand && /^\s*false\b/.test(f.code.slice(fi.start, fi.end)))
      add("GR-6", fi.keyAt, "failIfUnavailable: false falls back to unsandboxed execution when the sandbox can't start");
    const au = topKey(f, o, c, "allowUnsandboxedCommands");
    if (!au || au.shorthand || !/^\s*false\b/.test(f.code.slice(au.start, au.end)))
      add("GR-6", o, "sandbox enabled but allowUnsandboxedCommands isn't false: the model can ask to leave the sandbox");
  }

  // GR-9, GR-10: what dontAsk denies even after a hook allow
  const dontAsk = [...f.skel.matchAll(/\bpermissionMode\s*:/g)]
    .map((m) => ({ at: m.index, mode: (f.code.slice(m.index + m[0].length, m.index + m[0].length + 40).match(/^\s*["'`](\w+)["'`]/) || [])[1] }))
    .filter((x) => x.mode === "dontAsk");
  if (dontAsk.length) {
    for (const m of f.code.matchAll(/\bpermission_policy\s*:\s*["'`]always_ask["'`]/g))
      add("GR-9", m.index, 'always_ask tool in a file that sets permissionMode "dontAsk": its calls are denied, even after a PreToolUse hook returns allow');
    const ss = f.code.match(/\bsettingSources\s*:\s*\[([^\]]*)\]/);
    const loadsSettings = !ss || /["'`](project|local)["'`]/.test(ss[1]);
    if (loadsSettings && !isProbeOrTest(path)) for (const a of ctx.askRules ?? [])
      add("GR-10", dontAsk[0].at, `permissionMode "dontAsk" while ${a.file} has ask rule(s) ${a.rules.join(", ")}: a matching call is denied, even after a PreToolUse hook returns allow`);
  }

  // Suppressions
  const sup = new Map();   // line -> { id, reason }
  const errors = [];
  for (const cm of f.comments) {
    const s = cm.text.match(/cas-guard-allow\s+(GR-\d+)\s*(?::\s*(.*))?$/);
    if (!s) continue;
    const line = lineOf(f, cm.start);
    if (!s[2] || !s[2].trim()) errors.push({ id: "SUPPRESS", severity: "error", line, msg: `cas-guard-allow ${s[1]} has no reason` });
    else sup.set(line, { id: s[1], reason: s[2].trim() });
  }
  const srcLines = src.split("\n");
  const prevLine = (line) => { let l = line - 1; while (l >= 1 && srcLines[l - 1].trim() === "") l--; return l; };
  const kept = [], suppressed = [];
  const seen = new Set();
  for (const x of found) {
    const key = `${x.id}:${x.line}:${x.msg}`;
    if (seen.has(key)) continue; seen.add(key);
    const s = sup.get(prevLine(x.line)) ?? sup.get(x.line);
    if (s && s.id === x.id) suppressed.push({ ...x, reason: s.reason }); else kept.push(x);
  }
  return { findings: [...kept, ...errors].sort((a, b) => a.line - b.line), suppressed };
}

export { checkFile };

// ---------------------------------------------------------------- main -----

function collect(p, acc) {
  if (!existsSync(p)) return;
  const st = statSync(p);
  if (st.isDirectory()) {
    for (const e of readdirSync(p)) if (!SKIP_DIRS.has(e) && !e.startsWith(".")) collect(join(p, e), acc);
  } else if (EXTS.has(extname(p)) && !p.endsWith(".d.ts")) acc.push(p);
}

// .claude/settings.json and settings.local.json under a target, with non-empty permissions.ask
function settingsAskRules(target) {
  const out = [];
  const walk = (d, depth) => {
    if (depth > 6 || !existsSync(d) || !statSync(d).isDirectory()) return;
    for (const e of readdirSync(d)) {
      if (e === ".claude") {
        for (const n of ["settings.json", "settings.local.json"]) {
          const p = join(d, e, n);
          if (!existsSync(p)) continue;
          try {
            const ask = JSON.parse(readFileSync(p, "utf8"))?.permissions?.ask;
            if (Array.isArray(ask) && ask.length) out.push({ file: relative(process.cwd(), p) || p, rules: ask.map(String) });
          } catch { /* unreadable settings: not this rule's job */ }
        }
      } else if (!SKIP_DIRS.has(e) && !e.startsWith(".")) walk(join(d, e), depth + 1);
    }
  };
  walk(target, 0);
  return out;
}

function main(argv) {
  let mirrorArg = null; const targets = [];
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--mirror") mirrorArg = argv[++i];
    else if (argv[i] === "-h" || argv[i] === "--help") { console.log("usage: node cas_guard_check.mjs [--mirror DIR] <file-or-dir>..."); return 0; }
    else targets.push(argv[i]);
  }
  if (targets.length === 0) { console.error("cas_guard_check: no target given"); return 2; }
  const mirror = resolveMirror(mirrorArg, targets[0]);
  if (!mirror || !existsSync(join(mirror, "permissions.md"))) {
    console.error(`cas_guard_check: no usable mirror (${mirror ?? "none resolved"}); SDK facts can't be verified`);
    return 2;
  }
  const stale = staleRules(mirror);
  for (const s of stale) console.log(`STALE ${s.id} ${s.page}: phrase not found: "${s.phrase}"`);
  const files = [];
  for (const t of targets) collect(resolve(t), files);
  if (files.length === 0) { console.error("cas_guard_check: no TS or JS file to scan"); return 2; }
  const askRules = targets.flatMap((t) => settingsAskRules(resolve(t)));
  let errors = 0, warns = 0;
  for (const p of files) {
    const { findings, suppressed } = checkFile(p, readFileSync(p, "utf8"), { askRules });
    const shown = relative(process.cwd(), p) || p;
    for (const x of findings) {
      if (x.severity === "error") errors++; else warns++;
      const cite = RULES[x.id] ? `  [mirror:${RULES[x.id].cite}]` : "";
      console.log(`${x.id} ${x.severity} ${shown}:${x.line}  ${x.msg}${cite}`);
    }
    for (const x of suppressed) console.log(`${x.id} suppressed ${shown}:${x.line}  reason: ${x.reason}`);
  }
  console.log(`cas_guard_check: ${files.length} file(s), ${errors} error(s), ${warns} warning(s)${stale.length ? `, ${stale.length} STALE` : ""}`);
  if (stale.length) return 2;
  return errors ? 1 : 0;
}

const isMain = process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  try { process.exitCode = main(process.argv.slice(2)); }
  catch (e) { console.error(`cas_guard_check: internal error: ${e?.stack ?? e}`); process.exitCode = 2; }
}
