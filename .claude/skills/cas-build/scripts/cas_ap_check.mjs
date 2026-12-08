#!/usr/bin/env node
// cas_ap_check.mjs: anti-pattern checker (rules AP-1 to AP-8) for TypeScript
// apps built on @anthropic-ai/claude-agent-sdk.
//
// Zero dependencies (Node 18.14+ built-ins only). Works at the token level: a
// small tokenizer skips comments, strings, template literals and regex
// literals (JSX closing tags are not regex literals), matches brackets, and
// finds SDK options objects ("options roots") at these entry points:
//   1. query({ ..., options: <object | name | this.name | fn()> })
//   2. const x: Options = { ... }  /  { ... } satisfies Options
//   3. the object a function returns when its declared return type is Options
// A name resolves to its nearest enclosing declaration (or parameter), not to
// any same-named object in the file. Each root's TOP-LEVEL keys are read.
//
// Spreads (plan §4.1, SA-10): keys resolve in JavaScript order, so a later key
// or spread wins. A spread of an object literal in the same file is followed.
// A spread the checker can't see may supply any key, so the missing-key rules
// (AP-1's permission-mode check, AP-6, AP-7, AP-8) are skipped with an info
// line; a visible unsafe value is still judged unless a later unseen spread
// could override it.
//
// Every rule cites the docs mirror. At start-up each rule's source phrase is
// looked up in the mirror and printed as page:line. If a phrase is missing,
// the upstream source changed: the rule is reported STALE, skipped, and the
// run exits 2 after printing the other findings.
//
// Usage:
//   node cas_ap_check.mjs [--mirror DIR] [--binding FILE] <path>...
//   node cas_ap_check.mjs --mirror DIR --list-option-keys
// Mirror lookup: --mirror, else `sdk_docs_mirror` in --binding FILE, else in
// .cas/binding.toml found from the current directory upward. Relative mirror
// paths resolve against the directory that holds `.cas/` (or the current
// directory for --binding).
// Exit codes: 0 clean, 1 findings, 2 cannot verify (no mirror, stale rule,
// bad arguments, no TS/JS file to check, or an unreadable path).

import { readFileSync, readdirSync, statSync, existsSync } from "node:fs";
import { join, resolve, relative, extname, dirname, isAbsolute, sep } from "node:path";

const SDK = "@anthropic-ai/claude-agent-sdk";
const EXTS = new Set([".ts", ".tsx", ".mts", ".cts", ".mjs", ".cjs", ".js", ".jsx"]);
const JSX_EXTS = new Set([".tsx", ".jsx"]);
const SKIP_DIRS = new Set(["node_modules", "dist", "build", ".git"]);

// Each rule's authority: a short exact phrase in a mirror page. The phrase's
// current line becomes the printed citation.
const RULES = {
  1: [
    { file: "typescript.md", needle: "This does not restrict Claude to only these tools" },
    { file: "permissions.md", needle: 'pair `allowedTools` with `permissionMode: "dontAsk"`' },
  ],
  2: [{ file: "hooks.md", needle: "determines whether the agent keeps running after this hook" }],
  3: [{ file: "typescript-v2-preview.md", needle: "0.3.142 removes `unstable_v2_createSession`" }],
  4: [{ file: "typescript.md", needle: "Configuration object for the `query()` function." }],
  5: [
    { file: "todo-tracking.md", needle: "`TodoWrite` instead when you set `CLAUDE_CODE_ENABLE_TASKS=0`" },
    { file: "skills.md", needle: "the SDK adds the skills you enable to `allowedTools` automatically" },
  ],
  6: [{ file: "typescript.md", needle: "Stop the query when the client-side cost estimate reaches this USD value" }],
  7: [
    {
      file: "claude-code-features.md",
      needle: "When you omit `settingSources`, `query()` reads the same filesystem settings as the Claude Code CLI",
    },
  ],
  8: [
    { file: "typescript.md", needle: "`process.cwd()` | Current working directory" },
    { file: "typescript.md", needle: "Default from CLI | Claude model alias or full model name" },
    { file: "typescript.md", needle: "If you omit it and nothing else sets a permission mode" },
    { file: "typescript.md", needle: "`undefined` (minimal prompt)" },
  ],
};

// BD-2 keys that AP-8 requires (spec §4.6, SA-7), and the tool-policy keys of
// which it requires at least one.
const BD2_KEYS = ["model", "cwd", "systemPrompt", "permissionMode"];
const TOOL_KEYS = ["allowedTools", "tools", "disallowedTools"];

// ---------------------------------------------------------------- arguments
function parseArgs(argv) {
  const a = { mirror: null, binding: null, listKeys: false, paths: [], help: false };
  for (let i = 0; i < argv.length; i++) {
    const v = argv[i];
    if (v === "--mirror") a.mirror = argv[++i];
    else if (v === "--binding") a.binding = argv[++i];
    else if (v === "--list-option-keys") a.listKeys = true;
    else if (v === "-h" || v === "--help") a.help = true;
    else a.paths.push(v);
  }
  return a;
}

function readBindingValue(file, key) {
  const m = readFileSync(file, "utf8").match(new RegExp(`^\\s*${key}\\s*=\\s*"([^"]*)"`, "m"));
  return m ? m[1] : null;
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

function resolveMirror(a) {
  if (a.mirror) return { dir: resolve(a.mirror), via: "--mirror" };
  let file = null;
  let base = process.cwd();
  if (a.binding) file = resolve(a.binding);
  else {
    file = findUp(process.cwd(), join(".cas", "binding.toml"));
    if (file) base = dirname(dirname(file));
  }
  if (!file || !existsSync(file)) return { dir: null, via: "no --mirror and no .cas/binding.toml" };
  const v = readBindingValue(file, "sdk_docs_mirror");
  if (!v || v === "<none>" || v === "<fill>") return { dir: null, via: `${file} has no sdk_docs_mirror value` };
  return { dir: isAbsolute(v) ? v : resolve(base, v), via: file };
}

// ---------------------------------------------------------------- mirror
const pageCache = new Map();
function page(mirror, file) {
  if (!pageCache.has(file)) {
    const p = join(mirror, file);
    pageCache.set(file, existsSync(p) ? readFileSync(p, "utf8").split("\n") : null);
  }
  return pageCache.get(file);
}

function resolveCitations(mirror) {
  const cites = {};
  const stale = [];
  for (const [id, sources] of Object.entries(RULES)) {
    const parts = [];
    for (const s of sources) {
      const lines = page(mirror, s.file);
      const idx = lines ? lines.findIndex((l) => l.includes(s.needle)) : -1;
      if (idx < 0) {
        stale.push({ id: Number(id), file: s.file, needle: s.needle });
        break;
      }
      parts.push(`${s.file}:${idx + 1}`);
    }
    if (parts.length === sources.length) cites[id] = parts.join(", ");
  }
  return { cites, stale };
}

function optionKeys(mirror) {
  const lines = page(mirror, "typescript.md") || [];
  const start = lines.findIndex((l) => /^###\s+`Options`\s*$/.test(l));
  const keys = new Set();
  if (start < 0) return keys;
  for (let i = start + 1; i < lines.length; i++) {
    if (/^#/.test(lines[i])) break;
    const m = lines[i].match(/^\|\s*`([A-Za-z_$][\w$]*)`\s*\|/);
    if (m && !lines[i].includes("Not an `Options` field")) keys.add(m[1]);
  }
  return keys;
}

// ---------------------------------------------------------------- tokenizer
const REGEX_AFTER_PUNCT = new Set("( , = : [ ! & | ? { } ; + - * % < > ~ ^ =>".split(" "));
const REGEX_AFTER_WORD = new Set(["return", "typeof", "instanceof", "in", "of", "new", "delete", "void", "throw", "case", "do", "else", "yield", "await"]);

// `jsx`: the file may contain JSX, where `</` and `/>` are tag punctuation.
// Line counting never skips a newline: a "regex" that reaches the end of its
// line unclosed is a division sign, and escaped newlines are counted.
function tokenize(src, jsx = false) {
  const toks = [];
  const n = src.length;
  let i = 0;
  let line = 1;
  let last = null;
  const push = (type, value, l) => {
    const t = { type, value, line: l };
    toks.push(t);
    last = t;
  };

  // Skip a template literal starting at the backtick; returns the index after it.
  function skipTemplate(j) {
    j++;
    while (j < n) {
      const ch = src[j];
      if (ch === "\\") {
        if (src[j + 1] === "\n") line++;
        j += 2;
      } else if (ch === "`") return j + 1;
      else if (ch === "$" && src[j + 1] === "{") j = skipCode(j + 2);
      else {
        if (ch === "\n") line++;
        j++;
      }
    }
    return j;
  }
  // Skip code inside ${ ... } up to and including the matching brace.
  function skipCode(j) {
    let depth = 1;
    while (j < n) {
      const ch = src[j];
      if (ch === "\n") {
        line++;
        j++;
      } else if (ch === '"' || ch === "'") j = skipString(j, ch).end;
      else if (ch === "`") j = skipTemplate(j);
      else if (ch === "/" && src[j + 1] === "/") while (j < n && src[j] !== "\n") j++;
      else if (ch === "/" && src[j + 1] === "*") j = skipBlock(j);
      else if (ch === "{") {
        depth++;
        j++;
      } else if (ch === "}") {
        depth--;
        j++;
        if (depth === 0) return j;
      } else j++;
    }
    return j;
  }
  function skipBlock(j) {
    j += 2;
    while (j < n && !(src[j] === "*" && src[j + 1] === "/")) {
      if (src[j] === "\n") line++;
      j++;
    }
    return j + 2;
  }
  // Strings stop at an unescaped newline, so a stray quote (JSX text) costs one line at most.
  function skipString(j, q) {
    let v = "";
    j++;
    while (j < n && src[j] !== q && src[j] !== "\n") {
      if (src[j] === "\\") {
        if (src[j + 1] === "\n") line++;
        v += src[j + 1] ?? "";
        j += 2;
        continue;
      }
      v += src[j++];
    }
    return { end: src[j] === q ? j + 1 : j, value: v };
  }
  // A regex literal starting at j ("/"); returns its end, or -1 when the line
  // ends first (then the "/" is a division sign).
  function regexEnd(j) {
    let inClass = false;
    for (j++; j < n; j++) {
      const ch = src[j];
      if (ch === "\n" || ch === "\r") return -1;
      if (ch === "\\") {
        if (src[j + 1] === "\n" || src[j + 1] === "\r" || j + 1 >= n) return -1;
        j++;
      } else if (ch === "[") inClass = true;
      else if (ch === "]") inClass = false;
      else if (ch === "/" && !inClass) {
        j++;
        while (j < n && /[a-z]/i.test(src[j])) j++;
        return j;
      }
    }
    return -1;
  }

  while (i < n) {
    const c = src[i];
    if (c === "\n") {
      line++;
      i++;
    } else if (c === " " || c === "\t" || c === "\r" || c === "\f" || c === "\v") i++;
    else if (c === "/" && src[i + 1] === "/") while (i < n && src[i] !== "\n") i++;
    else if (c === "/" && src[i + 1] === "*") i = skipBlock(i);
    else if (c === '"' || c === "'") {
      const l = line;
      const s = skipString(i, c);
      i = s.end;
      push("str", s.value, l);
    } else if (c === "`") {
      const l = line;
      const start = i;
      i = skipTemplate(i);
      push("tpl", src.slice(start, i), l);
    } else if (c === "/" && jsx && ((last && last.type === "punct" && last.value === "<") || src[i + 1] === ">")) {
      push("punct", "/", line); // JSX `</tag>` or `/>`
      i++;
    } else if (
      c === "/" &&
      (last === null ||
        (last.type === "punct" && REGEX_AFTER_PUNCT.has(last.value)) ||
        (last.type === "ident" && REGEX_AFTER_WORD.has(last.value)))
    ) {
      const j = regexEnd(i);
      if (j < 0) {
        push("punct", "/", line);
        i++;
      } else {
        push("regex", src.slice(i, j), line);
        i = j;
      }
    } else if (/[A-Za-z_$]/.test(c)) {
      let j = i + 1;
      while (j < n && /[\w$]/.test(src[j])) j++;
      push("ident", src.slice(i, j), line);
      i = j;
    } else if (/[0-9]/.test(c)) {
      let j = i + 1;
      while (j < n && /[\w.]/.test(src[j])) j++;
      push("num", src.slice(i, j), line);
      i = j;
    } else if (c === "." && src[i + 1] === "." && src[i + 2] === ".") {
      push("punct", "...", line);
      i += 3;
    } else if (c === "=" && src[i + 1] === ">") {
      push("punct", "=>", line);
      i += 2;
    } else if (c === "?" && src[i + 1] === ".") {
      push("punct", "?.", line);
      i += 2;
    } else {
      push("punct", c, line);
      i++;
    }
  }

  // Bracket matching.
  const match = new Array(toks.length).fill(-1);
  const stack = [];
  const pairs = { "}": "{", ")": "(", "]": "[" };
  toks.forEach((t, k) => {
    if (t.type !== "punct") return;
    if (t.value === "{" || t.value === "(" || t.value === "[") stack.push(k);
    else if (pairs[t.value]) {
      while (stack.length && toks[stack[stack.length - 1]].value !== pairs[t.value]) stack.pop();
      const o = stack.pop();
      if (o !== undefined) {
        match[o] = k;
        match[k] = o;
      }
    }
  });
  return { toks, match };
}

// ---------------------------------------------------------------- structure
const isP = (t, v) => t && t.type === "punct" && t.value === v;
const isI = (t, v) => t && t.type === "ident" && t.value === v;
const isAssign = (toks, k) => isP(toks[k], "=") && !isP(toks[k + 1], "=");

// Statement keywords that end an expression when they start a new line
// (automatic semicolon insertion).
const STMT_START = new Set(["const", "let", "var", "function", "class", "export", "import", "return", "if", "for", "while", "do", "switch", "try", "throw", "type", "interface"]);
// `kw (...) {` / `kw (...): {` is a statement or expression, not a function.
const CONTROL = new Set(["if", "for", "while", "switch", "with", "catch", "case", "return", "throw", "typeof", "await", "yield", "void", "delete", "in", "of", "new"]);
const MODIFIERS = new Set(["public", "private", "protected", "readonly", "override"]);

// Index of the token that ends the expression starting at s: the first
// `,` `;` or closing bracket at this level, or a statement keyword on a new line.
function exprEnd(toks, match, s) {
  let k = s;
  while (k < toks.length) {
    const t = toks[k];
    if (t.type === "punct") {
      if (t.value === "," || t.value === ";" || t.value === ")" || t.value === "]" || t.value === "}") return k;
      if ((t.value === "(" || t.value === "[" || t.value === "{") && match[k] > k) {
        k = match[k] + 1;
        continue;
      }
    } else if (k > s && t.type === "ident" && STMT_START.has(t.value) && t.line > toks[k - 1].line) return k;
    k++;
  }
  return k;
}

// Index of the token that ends a type annotation starting at s.
function typeEnd(toks, match, s) {
  let angle = 0;
  let k = s;
  for (; k < toks.length; k++) {
    const t = toks[k];
    if (t.type === "punct") {
      if (t.value === "<") angle++;
      else if (t.value === ">") angle--;
      else if ((t.value === "(" || t.value === "[" || t.value === "{") && match[k] > k) k = match[k];
      else if (angle <= 0 && ["=", ",", ";", ")", "]", "}"].includes(t.value)) return k;
    } else if (k > s && t.type === "ident" && STMT_START.has(t.value) && t.line > toks[k - 1].line) return k;
  }
  return k;
}

// What follows a parameter list closing at `close`: an optional return type,
// then `=> body` or `{ body }`. Returns null when it isn't a function.
function fnTail(toks, match, close) {
  let j = close + 1;
  let ret = null;
  if (isP(toks[j], ":")) {
    const s = j + 1;
    let angle = 0;
    for (j = s; j < toks.length; j++) {
      const t = toks[j];
      if (t.type !== "punct") continue;
      if (t.value === "<") angle++;
      else if (t.value === ">") angle--;
      else if (t.value === "=>" && angle <= 0) break;
      else if (t.value === "{" && angle <= 0) {
        const after = toks[match[j] + 1];
        if (match[j] > j && after && after.type === "punct" && ["{", "=>", "|", "&", "["].includes(after.value)) {
          j = match[j]; // a type literal, not the body
          continue;
        }
        break;
      } else if ((t.value === "(" || t.value === "[" || t.value === "{") && match[j] > j) j = match[j];
      else if (angle <= 0 && [";", ",", ")", "]", "}", "="].includes(t.value)) return null;
    }
    ret = [s, j];
  }
  if (isP(toks[j], "=>")) {
    if (isP(toks[j + 1], "{") && match[j + 1] > j + 1) return { ret, bodyStart: j + 1, bodyEnd: match[j + 1], block: true };
    return { ret, bodyStart: j + 1, bodyEnd: exprEnd(toks, match, j + 1), block: false };
  }
  if (isP(toks[j], "{") && match[j] > j) return { ret, bodyStart: j, bodyEnd: match[j], block: true };
  return null;
}

// Scopes, declarations and functions of one file.
//   scopes: the file, each `{}` block, and each function's parameter scope
//   decls:  const/let/var (with type and initializer ranges), function, class
//   fns:    { paramsOpen, paramsClose, ret, bodyStart, bodyEnd, block }
function analyze(toks, match) {
  const n = toks.length;
  const scopes = [{ start: -1, end: n, names: new Map() }];
  for (let k = 0; k < n; k++) if (isP(toks[k], "{") && match[k] > k) scopes.push({ start: k, end: match[k], names: new Map() });

  const fns = [];
  for (let k = 0; k < n; k++) {
    if (isP(toks[k], "(") && match[k] > k) {
      const prev = toks[k - 1];
      if (prev && prev.type === "ident" && CONTROL.has(prev.value)) continue;
      const f = fnTail(toks, match, match[k]);
      if (f) fns.push({ paramsOpen: k, paramsClose: match[k], ...f });
    } else if (toks[k].type === "ident" && isP(toks[k + 1], "=>") && !isP(toks[k - 1], ".")) {
      const f = fnTail(toks, match, k); // `x => ...`: toks[k + 1] is the arrow
      if (f) fns.push({ paramsOpen: k, paramsClose: k, single: true, ...f });
    }
  }
  // The innermost scope of every token, built on first use (once every scope
  // exists) by one sweep over the nested scope ranges; `parent` links give
  // the chain a name lookup walks.
  let scopeAt = null;
  const innermost = (at) => {
    if (!scopeAt) {
      const order = [...scopes].sort((a, b) => a.start - b.start || b.end - a.end);
      const stack = [];
      scopeAt = new Array(n);
      let q = 0;
      for (let k = -1; k < n; k++) {
        while (stack.length && stack[stack.length - 1].end < k) stack.pop();
        while (q < order.length && order[q].start === k) {
          const s = order[q++];
          s.parent = stack[stack.length - 1] || null;
          stack.push(s);
        }
        if (k >= 0) scopeAt[k] = stack[stack.length - 1];
      }
    }
    return scopeAt[at] || scopes[0];
  };
  const bindNames = (open, close, into) => {
    for (let p = open + 1; p < close; p++) {
      const t = toks[p];
      const nx = toks[p + 1];
      if (t.type === "ident" && (isP(nx, ",") || isP(nx, "}") || isP(nx, "]") || isP(nx, "=")) && !isP(toks[p - 1], ".")) into(t.value, p);
    }
  };

  // Parameters.
  for (const f of fns) {
    const scope = { start: f.paramsOpen, end: f.bodyEnd, names: new Map() };
    scopes.push(scope);
    const param = (name, idx) => scope.names.set(name, { kind: "param", name, idx });
    if (f.single) {
      param(toks[f.paramsOpen].value, f.paramsOpen);
      continue;
    }
    let q = f.paramsOpen + 1;
    while (q < f.paramsClose) {
      let e = q;
      while (e < f.paramsClose && !isP(toks[e], ",")) e = match[e] > e ? match[e] + 1 : e + 1;
      let s = q;
      while (s < e && (isP(toks[s], "...") || (toks[s].type === "ident" && MODIFIERS.has(toks[s].value) && toks[s + 1]?.type === "ident"))) s++;
      if (toks[s]?.type === "ident") param(toks[s].value, s);
      else if ((isP(toks[s], "{") || isP(toks[s], "[")) && match[s] > s) bindNames(s, match[s], param);
      q = e + 1;
    }
  }

  // Declarations.
  const decls = [];
  const declare = (d) => {
    decls.push(d);
    innermost(d.idx).names.set(d.name, d);
  };
  for (let k = 0; k < n; k++) {
    const t = toks[k];
    if (t.type !== "ident" || isP(toks[k - 1], ".")) continue;
    if ((t.value === "const" || t.value === "let" || t.value === "var") && !isI(toks[k - 1], "as")) {
      let j = k + 1;
      for (;;) {
        if (toks[j]?.type === "ident") {
          const d = { kind: "var", name: toks[j].value, idx: j };
          j++;
          if (isP(toks[j], "!")) j++;
          if (isP(toks[j], ":")) {
            const ts = j + 1;
            j = typeEnd(toks, match, ts);
            d.type = [ts, j];
          }
          if (isAssign(toks, j)) {
            d.init = [j + 1, exprEnd(toks, match, j + 1)];
            j = d.init[1];
          }
          declare(d);
        } else if ((isP(toks[j], "{") || isP(toks[j], "[")) && match[j] > j) {
          bindNames(j, match[j], (name, idx) => declare({ kind: "pattern", name, idx }));
          j = match[j] + 1;
          if (isP(toks[j], ":")) j = typeEnd(toks, match, j + 1);
          if (isAssign(toks, j)) j = exprEnd(toks, match, j + 1);
        } else break;
        if (!isP(toks[j], ",")) break;
        j++;
      }
    } else if (t.value === "function") {
      let j = k + 1;
      if (isP(toks[j], "*")) j++;
      if (toks[j]?.type !== "ident") continue;
      let p = j + 1;
      while (p < n && !isP(toks[p], "(")) p++;
      declare({ kind: "function", name: toks[j].value, idx: j, paren: p });
    } else if (t.value === "class" && toks[k + 1]?.type === "ident") declare({ kind: "class", name: toks[k + 1].value, idx: k + 1 });
  }

  // Plain assignments `name = {`, kept per name so a name can collect them.
  const assigns = new Map();
  for (let k = 0; k + 2 < n; k++) {
    const t = toks[k];
    if (t.type !== "ident" || isP(toks[k - 1], ".") || !isAssign(toks, k + 1) || !isP(toks[k + 2], "{")) continue;
    const prev = toks[k - 1];
    if (prev && prev.type === "ident" && (prev.value === "const" || prev.value === "let" || prev.value === "var")) continue;
    if (!assigns.has(t.value)) assigns.set(t.value, []);
    assigns.get(t.value).push(k);
  }

  // The nearest enclosing declaration (or parameter) of `name` at token `at`.
  const lookup = (name, at) => {
    for (let s = innermost(at); s; s = s.parent) if (s.names.has(name)) return s.names.get(name);
    return null;
  };
  const fnByParams = new Map(fns.map((f) => [f.paramsOpen, f]));
  const fnAt = (paramsOpen) => fnByParams.get(paramsOpen) || null;
  // The function a declaration names: `function f(`, `const f = (…) =>`,
  // `const f = x =>`, `const f = function (`, each optionally `async`.
  const fnOf = (d) => {
    if (!d) return null;
    if (d.kind === "function") return fnAt(d.paren);
    if (d.kind !== "var" || !d.init) return null;
    let s = d.init[0];
    if (isI(toks[s], "async")) s++;
    if (isI(toks[s], "function")) {
      while (s < d.init[1] && !isP(toks[s], "(")) s++;
    }
    const f = fnAt(s);
    return f && f.bodyEnd <= d.init[1] ? f : null;
  };
  // The innermost function whose body holds token k.
  const ownerFn = (k) => {
    let best = null;
    for (const f of fns) if (f.bodyStart <= k && k <= f.bodyEnd && (!best || f.bodyStart > best.bodyStart)) best = f;
    return best;
  };
  return { scopes, decls, fns, assigns, lookup, fnOf, ownerFn };
}

// Top-level members of the object literal whose "{" is at index `open`, in
// source order: keys and spreads.
function readObject(toks, match, open) {
  const close = match[open];
  const keys = [];
  const members = [];
  // Index of the "," (or close) ending the member that starts at k.
  const memberEnd = (k) => {
    while (k < close && !isP(toks[k], ",")) k = match[k] > k ? match[k] + 1 : k + 1;
    return k;
  };
  let k = open + 1;
  while (k < close) {
    const t = toks[k];
    if (isP(t, "...")) {
      const end = memberEnd(k);
      members.push({ kind: "spread", start: k + 1, end, line: t.line });
      k = end + 1;
      continue;
    }
    if (t.type === "ident" || t.type === "str" || t.type === "num") {
      const nx = toks[k + 1];
      if (isP(nx, ":")) {
        const end = memberEnd(k + 2);
        const key = { name: t.value, line: t.line, vStart: k + 2, vEnd: end };
        keys.push(key);
        members.push({ kind: "key", key });
        k = end + 1;
        continue;
      }
      if (t.type === "ident" && (isP(nx, ",") || k + 1 === close)) {
        const key = { name: t.value, line: t.line, vStart: k, vEnd: k + 1, shorthand: true };
        keys.push(key);
        members.push({ kind: "key", key });
        k += 2;
        continue;
      }
    }
    k = memberEnd(k) + 1;
  }
  const get = (name) => keys.find((x) => x.name === name);
  return { open, close, line: toks[open].line, keys, members, get };
}

function literalString(toks, key) {
  if (!key || key.shorthand) return undefined;
  const t = toks[key.vStart];
  if (t && t.type === "str" && (key.vEnd - key.vStart === 1 || isI(toks[key.vStart + 1], "as"))) return t.value;
  return undefined;
}

// SDK imports: local names bound to named exports, plus namespace/default names.
function sdkImports(toks) {
  const named = []; // { imported, local, line }
  const namespaces = new Set();
  for (let k = 0; k < toks.length; k++) {
    if (!isI(toks[k], "import")) continue;
    let f = k + 1;
    while (f < toks.length && !isI(toks[f], "from") && !isP(toks[f], ";") && !isI(toks[f], "import")) f++;
    if (!isI(toks[f], "from") || !(toks[f + 1] && toks[f + 1].type === "str" && toks[f + 1].value === SDK)) continue;
    for (let j = k + 1; j < f; j++) {
      const t = toks[j];
      if (isP(t, "*") && isI(toks[j + 1], "as") && toks[j + 2]?.type === "ident") {
        namespaces.add(toks[j + 2].value);
        j += 2;
      } else if (isP(t, "{")) {
        let s = j + 1;
        while (s < f && !isP(toks[s], "}")) {
          let e = s;
          while (e < f && !isP(toks[e], ",") && !isP(toks[e], "}")) e++;
          const spec = toks.slice(s, e).filter((x) => x.type === "ident");
          const parts = spec[0] && spec[0].value === "type" && spec.length > 1 ? spec.slice(1) : spec;
          if (parts.length) {
            const asIdx = parts.findIndex((x) => x.value === "as");
            const imported = parts[0];
            const local = asIdx >= 0 ? parts[asIdx + 1] : parts[0];
            named.push({ imported: imported.value, local: local ? local.value : imported.value, line: imported.line });
          }
          s = isP(toks[e], ",") ? e + 1 : e;
        }
        j = s;
      } else if (t.type === "ident" && t.value !== "type" && (j === k + 1 || isI(toks[j - 1], "type"))) {
        namespaces.add(t.value); // default import
      }
    }
  }
  const localsOf = (name) => new Set(named.filter((x) => x.imported === name).map((x) => x.local));
  return { named, namespaces, localsOf };
}

// Object literals assigned to `this.name` in this file: `this.x = {` and class
// fields `x: T = {` / `x = {`.
function thisObjects(toks, match, name) {
  const out = [];
  for (let k = 0; k < toks.length; k++) {
    if (!isI(toks[k], name)) continue;
    const prev = toks[k - 1];
    const isThis = isP(prev, ".") && isI(toks[k - 2], "this");
    if (isP(prev, ".") && !isThis) continue;
    if (prev && prev.type === "ident" && ["const", "let", "var"].includes(prev.value)) continue;
    if (!isThis && !(prev && (isP(prev, ";") || isP(prev, "{") || isP(prev, "}") || (prev.type === "ident" && MODIFIERS.has(prev.value))))) continue;
    let j = k + 1;
    if (isP(toks[j], ":")) j = typeEnd(toks, match, j + 1);
    if (isAssign(toks, j) && isP(toks[j + 1], "{")) out.push(j + 1);
  }
  return out;
}

// ---------------------------------------------------------------- rules
function checkFile(path, src, ctx) {
  const out = [];
  const infos = [];
  const { toks, match } = tokenize(src, JSX_EXTS.has(extname(path)));
  const n = toks.length;
  const seenFindings = new Set();
  const add = (rule, line, msg) => {
    const id = `${rule}:${line}:${msg}`;
    if (ctx.cites[rule] && !seenFindings.has(id)) {
      seenFindings.add(id);
      out.push({ rule, line, msg });
    }
  };
  const imp = sdkImports(toks);
  const sc = analyze(toks, match);
  const optionNames = imp.localsOf("Options");
  const text = (s, e) => toks.slice(s, e).map((t) => t.value).join("");

  // A type that is the SDK's `Options` (or `Promise<Options>`), tokens [s, e).
  const isOptionsType = (s, e) => {
    const one = (k) => (toks[k]?.type === "ident" && optionNames.has(toks[k].value) && !isP(toks[k - 1], ".")) ||
      (isI(toks[k], "Options") && isP(toks[k - 1], ".") && imp.namespaces.has(toks[k - 2]?.value));
    const nameEnd = (k) => (toks[k]?.type === "ident" && imp.namespaces.has(toks[k].value) && isP(toks[k + 1], ".") ? k + 3 : k + 1);
    if (nameEnd(s) === e && one(e - 1)) return true;
    return isI(toks[s], "Promise") && isP(toks[s + 1], "<") && isP(toks[e - 1], ">") && nameEnd(s + 2) === e - 1 && one(e - 2);
  };

  // Resolve an expression (tokens [s, e)) to the same-file object literals it
  // can evaluate to. Returns [] when the file can't see the object.
  const resolveExpr = (s, e, depth = 0) => {
    if (depth > 6 || s >= e) return [];
    for (let changed = true; changed; ) {
      changed = false;
      if (isP(toks[s], "(") && match[s] === e - 1) {
        s++;
        e--;
        changed = true;
      }
      for (let q = s; q < e; q = match[q] > q ? match[q] + 1 : q + 1)
        if (q > s && (isI(toks[q], "as") || isI(toks[q], "satisfies"))) {
          e = q;
          changed = true;
          break;
        }
      while (e > s && isP(toks[e - 1], "!")) {
        e--;
        changed = true;
      }
    }
    if (isP(toks[s], "{") && match[s] === e - 1) return [s];
    if (e - s === 1 && toks[s].type === "ident") {
      const d = sc.lookup(toks[s].value, s);
      if (!d || d.kind !== "var") return [];
      const lits = new Set(d.init ? resolveExpr(d.init[0], d.init[1], depth + 1) : []);
      for (const k of sc.assigns.get(d.name) || []) if (sc.lookup(d.name, k) === d) lits.add(k + 2);
      return [...lits];
    }
    if (e - s === 3 && isI(toks[s], "this") && isP(toks[s + 1], ".") && toks[s + 2].type === "ident") return thisObjects(toks, match, toks[s + 2].value);
    if (toks[s].type === "ident" && isP(toks[s + 1], "(") && match[s + 1] === e - 1) {
      const f = sc.fnOf(sc.lookup(toks[s].value, s));
      if (f && f.ret && isOptionsType(f.ret[0], f.ret[1])) return returned(f, depth + 1);
    }
    return [];
  };
  // Object literals a function returns.
  const returned = (f, depth) => {
    if (!f.block) return resolveExpr(f.bodyStart, f.bodyEnd, depth);
    const lits = [];
    for (let r = f.bodyStart + 1; r < f.bodyEnd; r++)
      if (isI(toks[r], "return") && sc.ownerFn(r) === f) lits.push(...resolveExpr(r + 1, exprEnd(toks, match, r + 1), depth));
    return lits;
  };

  // ---- AP-2: continue: false in a PreToolUse callback.
  const hookCbNames = imp.localsOf("HookCallback");
  const isHookCbType = (s, e) => {
    for (let k = s; k < e; k++) {
      if (toks[k].type === "ident" && hookCbNames.has(toks[k].value) && !isP(toks[k - 1], ".")) return true;
      if (isI(toks[k], "HookCallback") && isP(toks[k - 1], ".") && imp.namespaces.has(toks[k - 2]?.value)) return true;
    }
    return false;
  };
  const stops = [];
  for (let k = 0; k + 2 < n; k++) {
    const t = toks[k];
    if ((isI(t, "continue") || (t.type === "str" && t.value === "continue")) && isP(toks[k + 1], ":") && isI(toks[k + 2], "false")) stops.push(k);
  }
  if (stops.length) {
    // Value ranges of hook-event keys (PascalCase object keys): `PreToolUse: [...]`.
    const events = [];
    for (let k = 1; k + 1 < n; k++) {
      const t = toks[k];
      if ((t.type === "ident" || t.type === "str") && /^[A-Z][A-Za-z]+$/.test(t.value) && isP(toks[k + 1], ":") && (isP(toks[k - 1], "{") || isP(toks[k - 1], ",")))
        events.push({ name: t.value, start: k + 2, end: exprEnd(toks, match, k + 2) });
    }
    const inPre = (k) => events.some((e) => e.name === "PreToolUse" && e.start <= k && k < e.end);
    // Named definitions (const NAME = ..., function NAME(...) {...}) and the
    // events whose matchers refer to them.
    const defs = [];
    for (const d of sc.decls) {
      if (d.kind === "var" && d.init) defs.push({ name: d.name, idx: d.idx, start: d.init[0], end: d.init[1], hookCb: !!d.type && isHookCbType(d.type[0], d.type[1]) });
      else if (d.kind === "function") {
        const f = sc.fnOf(d);
        if (f) defs.push({ name: d.name, idx: d.idx, start: f.paramsOpen, end: f.bodyEnd + 1, hookCb: false });
      }
    }
    const refCache = new Map();
    const refEvents = (def) => {
      if (!refCache.has(def)) {
        const ev = new Set();
        for (let k = 0; k < n; k++) {
          if (k === def.idx || !isI(toks[k], def.name) || isP(toks[k - 1], ".")) continue;
          if (isP(toks[k + 1], ":") && (isP(toks[k - 1], "{") || isP(toks[k - 1], ","))) continue; // an object key
          for (const e of events) if (e.start <= k && k < e.end) ev.add(e.name);
        }
        refCache.set(def, ev);
      }
      return refCache.get(def);
    };
    const takesPreInput = (f) => toks.slice(f.paramsOpen, f.paramsClose + 1).some((t) => isI(t, "PreToolUseHookInput"));
    for (const k of stops) {
      const pre =
        inPre(k) ||
        sc.fns.some((f) => f.paramsOpen <= k && k <= f.bodyEnd && takesPreInput(f)) ||
        defs.some((d) => {
          if (k < d.start || k >= d.end) return false;
          const ev = refEvents(d);
          return ev.has("PreToolUse") || (d.hookCb && ev.size === 0);
        });
      if (pre) add(2, toks[k].line, 'continue: false stops the whole agent; to block one call return hookSpecificOutput.permissionDecision: "deny"');
    }
  }

  // ---- AP-3: removed V2 session API imported from the SDK.
  for (const x of imp.named)
    if (/^unstable_v2_/.test(x.imported)) add(3, x.line, `${x.imported} was removed; use query() with an AsyncIterable<SDKUserMessage>, or options.resume`);
  for (let k = 2; k < n; k++) {
    if (toks[k].type === "ident" && /^unstable_v2_/.test(toks[k].value) && isP(toks[k - 1], ".") && imp.namespaces.has(toks[k - 2]?.value))
      add(3, toks[k].line, `${toks[k].value} was removed; use query() with an AsyncIterable<SDKUserMessage>, or options.resume`);
  }

  // ---- AP-5 (TodoWrite): only valid with the CLAUDE_CODE_ENABLE_TASKS=0 opt-out.
  const tasksOff = toks.some((t, k) => {
    if (!((t.type === "ident" || t.type === "str") && t.value === "CLAUDE_CODE_ENABLE_TASKS")) return false;
    let j = k + 1;
    if (isP(toks[j], "]")) j++;
    if (!isP(toks[j], ":") && !isAssign(toks, j)) return false;
    const v = toks[j + 1];
    return !!v && ((v.type === "str" && v.value === "0") || (v.type === "num" && v.value === "0") || (v.type === "tpl" && v.value === "`0`"));
  });
  if (!tasksOff) {
    for (const t of toks)
      if (t.type === "str" && t.value === "TodoWrite")
        add(5, t.line, "'TodoWrite' is only provided with CLAUDE_CODE_ENABLE_TASKS=0; use the Task tools or set that env var to \"0\"");
  }

  // ---- Options roots.
  const roots = new Map(); // open -> { fromQuery }
  const addRoot = (open, fromQuery) => {
    const r = roots.get(open) || { fromQuery: false };
    r.fromQuery ||= fromQuery;
    roots.set(open, r);
  };
  const queryNames = imp.localsOf("query");
  const isSdkName = (k, locals, exported) =>
    (toks[k].type === "ident" && locals.has(toks[k].value) && !isP(toks[k - 1], ".")) ||
    (isI(toks[k], exported) && isP(toks[k - 1], ".") && toks[k - 2]?.type === "ident" && imp.namespaces.has(toks[k - 2].value));
  for (let k = 0; k < n; k++) {
    // 1. query({ ..., options: <expr> })
    if (isSdkName(k, queryNames, "query") && isP(toks[k + 1], "(") && isP(toks[k + 2], "{")) {
      const o = readObject(toks, match, k + 2).get("options");
      if (o) {
        const lits = resolveExpr(o.vStart, o.vEnd);
        if (lits.length) lits.forEach((l) => addRoot(l, true));
        else infos.push({ line: o.line, msg: "query() options are built where this file can't see them; checked only where declared as `: Options =`, `satisfies Options` or returned from a function declared to return Options" });
      }
    }
    // 2a. `: Options = {`
    if (isSdkName(k, optionNames, "Options")) {
      const colon = isP(toks[k - 1], ":") || (isP(toks[k - 1], ".") && isP(toks[k - 3], ":"));
      if (colon && isAssign(toks, k + 1) && isP(toks[k + 2], "{")) addRoot(k + 2, false);
    }
    // 2b. `{ ... } satisfies Options`
    if (isI(toks[k], "satisfies") && isP(toks[k - 1], "}") && match[k - 1] >= 0) {
      const t = toks[k + 1];
      const nsForm = t?.type === "ident" && imp.namespaces.has(t.value) && isP(toks[k + 2], ".") && isI(toks[k + 3], "Options");
      if ((t && t.type === "ident" && optionNames.has(t.value)) || nsForm) addRoot(match[k - 1], false);
    }
  }
  // 3. Functions declared to return Options.
  for (const f of sc.fns) if (f.ret && isOptionsType(f.ret[0], f.ret[1])) returned(f, 0).forEach((l) => addRoot(l, false));

  // The members of a root in JavaScript order, with visible spreads expanded.
  // An unseen spread stays as one member; `parts` collects every visible object.
  const flatten = (open, depth, seen, parts, members) => {
    seen.add(open);
    const obj = readObject(toks, match, open);
    parts.push(obj);
    for (const m of obj.members) {
      if (m.kind === "key") {
        members.push(m);
        continue;
      }
      const lits = depth < 4 ? resolveExpr(m.start, m.end) : [];
      if (lits.length === 1 && !seen.has(lits[0])) flatten(lits[0], depth + 1, seen, parts, members);
      else {
        members.push({ kind: "unseen", text: text(m.start, m.end), line: m.line });
        for (const l of lits) if (!seen.has(l)) flatten(l, depth + 1, seen, parts, []); // presence rules only
      }
    }
  };
  const comps = new Map();
  for (const r of roots.keys()) {
    const parts = [];
    const members = [];
    flatten(r, 0, new Set(), parts, members);
    comps.set(r, { parts, members });
  }
  // An object typed as Options that only serves as a spread base of another
  // root is judged as part of that root, not on its own.
  const baseOfOther = new Set();
  for (const [r, c] of comps) for (const p of c.parts) if (p.open !== r) baseOfOther.add(p.open);

  const list = (xs) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
  for (const [r, { parts, members }] of [...comps].sort((a, b) => a[0] - b[0])) {
    if (!roots.get(r).fromQuery && baseOfOther.has(r)) continue;
    const rootLine = parts[0].line;

    // Presence rules: every visible part.
    for (const o of parts) {
      for (const key of o.keys)
        if (ctx.validKeys.size && !ctx.validKeys.has(key.name)) add(4, key.line, `"${key.name}" is not in the current Options table`);
      const allowed = o.get("allowedTools");
      if (allowed && !allowed.shorthand && isP(toks[allowed.vStart], "[")) {
        const end = match[allowed.vStart];
        for (let k = allowed.vStart + 1; k < end; k++)
          if (toks[k].type === "str" && toks[k].value === "Skill")
            add(5, toks[k].line, "'Skill' in allowedTools; enable skills with the skills option, which adds them to allowedTools");
      }
    }

    // Resolve keys in order: a later key or spread wins.
    const final = new Map();
    const unseen = [];
    members.forEach((m, pos) => (m.kind === "key" ? final.set(m.key.name, { key: m.key, pos }) : unseen.push({ pos, text: m.text })));
    const overridable = (pos) => unseen.some((u) => u.pos > pos);
    const skipped = [];

    // AP-1
    const allowed = final.get("allowedTools");
    if (allowed && !final.has("tools") && !final.has("disallowedTools")) {
      const pm = final.get("permissionMode");
      const msg = 'allowedTools pre-approves tools but does not restrict Claude to them; pair it with permissionMode: "dontAsk" or use tools/disallowedTools';
      if (pm && overridable(pm.pos)) skipped.push("AP-1 (permissionMode may be overridden)");
      else if (pm) {
        const v = literalString(toks, pm.key);
        if (v === undefined) infos.push({ line: pm.key.line, msg: "permissionMode is not a string literal; AP-1 not decided" });
        else if (v !== "dontAsk") add(1, allowed.key.line, msg);
      } else if (unseen.length) skipped.push("AP-1 (permissionMode, tools or disallowedTools)");
      else add(1, allowed.key.line, msg);
    }
    // AP-6
    const caps = ["maxTurns", "maxBudgetUsd"].filter((k) => !final.has(k));
    if (caps.length) {
      if (unseen.length) skipped.push(`AP-6 (${caps.join(", ")})`);
      else add(6, rootLine, `${list(caps)} not set`);
    }
    // AP-7
    if (!final.has("settingSources")) {
      if (unseen.length) skipped.push("AP-7 (settingSources)");
      else add(7, rootLine, "settingSources not set (omitting it loads user, project and local settings)");
    }
    // AP-8
    const bd2 = BD2_KEYS.filter((k) => !final.has(k));
    const noToolPolicy = !TOOL_KEYS.some((k) => final.has(k));
    if (bd2.length || noToolPolicy) {
      if (unseen.length) skipped.push(`AP-8 (${[...bd2, ...(noToolPolicy ? ["a tool policy"] : [])].join(", ")})`);
      else {
        const what = [];
        if (bd2.length) what.push(`${list(bd2)} not set`);
        if (noToolPolicy) what.push(`none of ${list(TOOL_KEYS)} set`);
        add(8, rootLine, `${what.join("; ")}; BD-2 wants each set explicitly rather than left to defaults`);
      }
    }
    if (skipped.length)
      infos.push({
        line: rootLine,
        msg: `options object spreads ${unseen.map((u) => u.text).join(", ")}, which this file can't see and which may supply or override keys; skipped: ${skipped.join("; ")}`,
      });
  }
  return { findings: out, infos };
}

// ---------------------------------------------------------------- files
function collect(p, acc) {
  const st = statSync(p);
  if (st.isDirectory()) {
    for (const e of readdirSync(p).sort()) {
      if (SKIP_DIRS.has(e)) continue;
      collect(join(p, e), acc);
    }
  } else if (EXTS.has(extname(p)) && !p.endsWith(".d.ts")) acc.push(p);
  return acc;
}

function show(p) {
  const r = relative(process.cwd(), p);
  return r && !r.startsWith(".." + sep) && r !== ".." ? r : p;
}

function main() {
  const a = parseArgs(process.argv.slice(2));
  if (a.help) {
    console.log("usage: node cas_ap_check.mjs [--mirror DIR] [--binding FILE] <path>...");
    return 0;
  }
  const m = resolveMirror(a);
  if (!m.dir || !existsSync(join(m.dir, "typescript.md"))) {
    console.log(`cas_ap_check: cannot verify: the SDK docs mirror does not resolve (${m.dir ?? m.via}). It needs a typescript.md page. Set sdk_docs_mirror in .cas/binding.toml or pass --mirror; see FIRST_RUN.md for the refresh procedure.`);
    return 2;
  }
  const validKeys = optionKeys(m.dir);
  if (a.listKeys) {
    console.log([...validKeys].sort().join(" "));
    return 0;
  }
  if (!a.paths.length) {
    console.log("cas_ap_check: no paths given. usage: node cas_ap_check.mjs [--mirror DIR] [--binding FILE] <path>...");
    return 2;
  }
  const { cites, stale } = resolveCitations(m.dir);
  if (!validKeys.size && cites[4]) {
    stale.push({ id: 4, file: "typescript.md", needle: "the `Options` table rows" });
    delete cites[4];
  }

  const files = [];
  for (const p of a.paths) {
    if (!existsSync(p)) {
      console.log(`cas_ap_check: no such path: ${p}`);
      return 2;
    }
    collect(resolve(p), files);
  }
  if (!files.length) {
    console.log(`cas_ap_check: cannot verify: nothing to check (no ${[...EXTS].join(" ")} file under ${a.paths.join(", ")})`);
    return 2;
  }

  let nFind = 0;
  let nInfo = 0;
  for (const f of files) {
    const { findings, infos } = checkFile(f, readFileSync(f, "utf8"), { cites, validKeys });
    findings.sort((x, y) => x.line - y.line || x.rule - y.rule);
    for (const x of findings) console.log(`AP-${x.rule} ${show(f)}:${x.line} ${x.msg} (mirror: ${cites[x.rule]})`);
    for (const x of infos) console.log(`info ${show(f)}:${x.line} ${x.msg}`);
    nFind += findings.length;
    nInfo += infos.length;
  }
  for (const s of stale)
    console.log(`STALE AP-${s.id}: source phrase not found in ${s.file} ("${s.needle}"). The upstream source changed; re-check this rule against the mirror. Rule skipped.`);
  console.log(`cas_ap_check: ${nFind} finding(s), ${nInfo} info, ${stale.length} stale rule(s) in ${files.length} file(s); mirror ${show(m.dir)}`);
  return stale.length ? 2 : nFind ? 1 : 0;
}

// N-7: 0 clean, 1 findings, 2 can't verify. Any unexpected error means the
// run could not verify the code, so it exits 2, never 0.
try {
  process.exitCode = main();
} catch (e) {
  console.log(`cas_ap_check: cannot verify: ${e && e.message ? e.message : e}`);
  process.exitCode = 2;
}
