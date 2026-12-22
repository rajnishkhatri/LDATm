import assert from "node:assert/strict";
import fs from "node:fs";
import { builtinModules } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import ts from "typescript";

import { DEVICE_WORDS, LEAN_ADAPTER_MAX_LINES, VENDOR_IMPORT_EXCEPTIONS, VENDOR_PACKAGES, VENDOR_WORD_READERS, VENDOR_WORDS } from "../src/wire/limits.js";

// The import rules of ADR 0028 (FF-28.1 to FF-28.3), read with the TypeScript compiler the app already has, so
// `import type`, re-exports, `import x = require()` and dynamic `import()` are all seen. Each rule is a pure function
// over a list of files, so each can be shown a made-up bad file.

/** One source file under `src/`: its path from `src/`, with `/`, and every module it names. */
export interface Source {
  file: string;
  imports: string[];
  text?: string;
}

const SRC = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src");

export function importsOf(fileName: string, text: string): string[] {
  const sf = ts.createSourceFile(fileName, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
  const found: string[] = [];
  const visit = (node: ts.Node): void => {
    if ((ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) && node.moduleSpecifier && ts.isStringLiteral(node.moduleSpecifier)) {
      found.push(node.moduleSpecifier.text);
    } else if (ts.isImportEqualsDeclaration(node) && ts.isExternalModuleReference(node.moduleReference) && ts.isStringLiteral(node.moduleReference.expression)) {
      found.push(node.moduleReference.expression.text);
    } else if (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword) {
      const arg = node.arguments[0];
      found.push(arg !== undefined && ts.isStringLiteralLike(arg) ? arg.text : "<dynamic>");
    } else if (ts.isImportTypeNode(node) && ts.isLiteralTypeNode(node.argument) && ts.isStringLiteral(node.argument.literal)) {
      found.push(node.argument.literal.text);
    }
    ts.forEachChild(node, visit);
  };
  visit(sf);
  return found;
}

/** Every `.ts` file under `src/`, read now. */
export function readTree(root = SRC): Source[] {
  const out: Source[] = [];
  const walk = (dir: string): void => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.name.endsWith(".ts")) {
        const text = fs.readFileSync(full, "utf8");
        out.push({ file: path.relative(root, full).split(path.sep).join("/"), imports: importsOf(full, text), text });
      }
    }
  };
  walk(root);
  return out.sort((a, b) => a.file.localeCompare(b.file));
}

/** A relative import as a path from `src/` (`.js` read as `.ts`); null for a package or a built-in. */
export function target(from: string, spec: string): string | null {
  if (!spec.startsWith(".")) return null;
  return path.posix.normalize(path.posix.join(path.posix.dirname(from), spec)).replace(/\.js$/, ".ts");
}

function isVendor(spec: string, vendors: readonly string[]): boolean {
  return vendors.some((name) => spec === name || spec.startsWith(`${name}/`));
}

function isBuiltin(spec: string): boolean {
  return spec.startsWith("node:") || builtinModules.includes(spec);
}

function under(file: string, folder: string): boolean {
  return file.startsWith(`${folder}/`);
}

/** FF-28.1: a vendor package only under `adapters/`, apart from the listed exceptions; an exception that no longer imports one is stale. */
export function vendorRule(files: readonly Source[], vendors: readonly string[], exceptions: readonly string[]): string[] {
  const out: string[] = [];
  for (const source of files) {
    if (under(source.file, "adapters") || exceptions.includes(source.file)) continue;
    for (const spec of source.imports) if (isVendor(spec, vendors)) out.push(`${source.file} imports ${spec} outside src/adapters/`);
  }
  for (const file of exceptions) {
    const source = files.find((item) => item.file === file);
    if (source === undefined || !source.imports.some((spec) => isVendor(spec, vendors))) out.push(`${file} is a stale exception: it imports no vendor package`);
  }
  return out;
}

/** FF-28.2: `ports/` and `wire/` import only each other and Node's own modules. */
export function portsWireRule(files: readonly Source[]): string[] {
  const out: string[] = [];
  for (const source of files) {
    if (!under(source.file, "ports") && !under(source.file, "wire")) continue;
    for (const spec of source.imports) {
      const to = target(source.file, spec);
      const ok = to === null ? isBuiltin(spec) : under(to, "ports") || under(to, "wire");
      if (!ok) out.push(`${source.file} imports ${spec}`);
    }
  }
  return out;
}

/** FF-28.3: only `cli.ts` imports from `adapters/` (an adapter may import its own folder); `stages/` imports no adapter and no vendor package. */
export function compositionRule(files: readonly Source[], vendors: readonly string[]): string[] {
  const out: string[] = [];
  for (const source of files) {
    const own = under(source.file, "adapters") ? source.file.split("/").slice(0, 2).join("/") : null;
    for (const spec of source.imports) {
      const to = target(source.file, spec);
      if (to !== null && under(to, "adapters") && source.file !== "cli.ts" && !(own !== null && under(to, own))) {
        out.push(`${source.file} imports the adapter ${spec}; only cli.ts may`);
      }
      if (under(source.file, "stages") && to === null && isVendor(spec, vendors)) out.push(`${source.file} is a stage and imports ${spec}`);
    }
  }
  return out;
}

const EXCEPTIONS = VENDOR_IMPORT_EXCEPTIONS.map((item) => item.file);
const SDK = "@anthropic-ai/claude-agent-sdk";

test("ADR 0028 FF-28.1: a vendor package is imported only under src/adapters/, over an empty exception list, and no exception is stale", () => {
  const tree = readTree();
  assert.ok(tree.length > 20, "the tree was read");
  assert.deepEqual(vendorRule(tree, VENDOR_PACKAGES, EXCEPTIONS), []);
  assert.deepEqual(EXCEPTIONS, []);
  for (const item of VENDOR_IMPORT_EXCEPTIONS) assert.ok(item.since === "2026-12-19" && item.endsWith.startsWith("track A"), item.file);

  // Bad examples: a made-up file outside adapters/ that imports the SDK, in each form the compiler sees.
  for (const text of [`import { query } from "${SDK}";`, `import type { Options } from "${SDK}";`, `export * from "${SDK}";`, `const m = await import("${SDK}");`, `type T = import("${SDK}").Options;`]) {
    const bad = [...tree, { file: "stages/made-up.ts", imports: importsOf("made-up.ts", text) }];
    assert.deepEqual(vendorRule(bad, VENDOR_PACKAGES, EXCEPTIONS), [`stages/made-up.ts imports ${SDK} outside src/adapters/`], text);
  }
  // The same file under adapters/ passes.
  assert.deepEqual(vendorRule([...tree, { file: "adapters/x/loop.ts", imports: [SDK] }], VENDOR_PACKAGES, EXCEPTIONS), []);
  // A sixth, stale entry fails.
  assert.deepEqual(vendorRule(tree, VENDOR_PACKAGES, [...EXCEPTIONS, "gate.ts"]), ["gate.ts is a stale exception: it imports no vendor package"]);
});

test("ADR 0028 FF-28.2: src/ports/ and src/wire/ import only each other and Node's own modules", () => {
  const tree = readTree();
  assert.ok(tree.some((item) => item.file === "wire/limits.ts"));
  assert.deepEqual(portsWireRule(tree), []);
  const good = { file: "ports/made-up.ts", imports: ["../wire/limits.js", "./other.js", "node:fs", "path"] };
  assert.deepEqual(portsWireRule([...tree, good]), []);
  // Bad examples: a made-up port that imports a flat module, and one that imports a package.
  assert.deepEqual(portsWireRule([...tree, { file: "ports/made-up.ts", imports: importsOf("x.ts", 'import { callTool } from "../tools.js";') }]), ["ports/made-up.ts imports ../tools.js"]);
  assert.deepEqual(portsWireRule([...tree, { file: "wire/made-up.ts", imports: ["zod"] }]), ["wire/made-up.ts imports zod"]);
});

test("ADR 0028 FF-28.3: only src/cli.ts imports from src/adapters/, and src/stages/ imports no adapter and no vendor package", () => {
  const tree = readTree();
  assert.deepEqual(compositionRule(tree, VENDOR_PACKAGES), []);
  const ok = [
    { file: "cli.ts", imports: ["./adapters/claude-sdk/legacy-run.js"] },
    { file: "adapters/events-file/writer.ts", imports: ["./rows.js", "../../wire/events.js"] },
  ];
  assert.deepEqual(compositionRule([...tree, ...ok], VENDOR_PACKAGES), []);
  // Bad examples: a made-up stage that imports an adapter; a made-up flat file that does; a stage that imports the SDK;
  // an adapter that imports another adapter.
  assert.deepEqual(compositionRule([{ file: "stages/made-up.ts", imports: ["../adapters/scripted/loop.js"] }], VENDOR_PACKAGES), [
    "stages/made-up.ts imports the adapter ../adapters/scripted/loop.js; only cli.ts may",
  ]);
  assert.deepEqual(compositionRule([{ file: "made-up.ts", imports: ["./adapters/events-file/writer.js"] }], VENDOR_PACKAGES), [
    "made-up.ts imports the adapter ./adapters/events-file/writer.js; only cli.ts may",
  ]);
  assert.deepEqual(compositionRule([{ file: "stages/made-up.ts", imports: [SDK] }], VENDOR_PACKAGES), [`stages/made-up.ts is a stage and imports ${SDK}`]);
  assert.deepEqual(compositionRule([{ file: "adapters/scripted/loop.ts", imports: ["../events-file/writer.js"] }], VENDOR_PACKAGES), [
    "adapters/scripted/loop.ts imports the adapter ../events-file/writer.js; only cli.ts may",
  ]);
});

/** FF-27.1: the source files that name the events file and call a file-writing function. Pure over the files' text. */
export function eventsWriters(files: readonly Source[]): string[] {
  const names = /run-events\.jsonl|\bEVENTS_FILE\b/;
  const writes = /\b(appendFileSync|appendFile|writeFileSync|writeFile|openSync|createWriteStream|open)\s*\(/;
  return files.filter((source) => source.text !== undefined && names.test(source.text) && writes.test(source.text)).map((source) => source.file);
}

test("ADR 0027 FF-27.1: exactly one source file opens run-events.jsonl for writing, under src/adapters/events-file/", () => {
  const tree = readTree();
  assert.deepEqual(eventsWriters(tree), ["adapters/events-file/writer.ts"]);
  // Bad example: a made-up second module that appends to the file.
  const second = { file: "stages/made-up.ts", imports: ["node:fs"], text: 'import fs from "node:fs";\nfs.appendFileSync(path.join(runDir, "run-events.jsonl"), line);\n' };
  assert.deepEqual(eventsWriters([...tree, second]), ["adapters/events-file/writer.ts", "stages/made-up.ts"]);
});

/** The tokens of a file outside its comments, in order. A leaf token's own text holds no comment; JSDoc nodes are skipped. */
function codeTokens(sf: ts.SourceFile): ts.Node[] {
  const out: ts.Node[] = [];
  const visit = (node: ts.Node): void => {
    if (node.kind >= ts.SyntaxKind.FirstJSDocNode && node.kind <= ts.SyntaxKind.LastJSDocNode) return;
    const kids = node.getChildren(sf);
    if (kids.length === 0) out.push(node);
    else kids.forEach(visit);
  };
  visit(sf);
  return out;
}

/**
 * FF-28.11: no vendor word of DR-CA2 in `stages/` or `ports/` outside a comment, apart from inside a listed reader
 * function. A word that ends in `(` is a call of that name. `session_id` written as an object literal's key is the
 * app's own record field, not an SDK field; read, or declared in a type, it counts.
 */
export function vendorWordsRule(files: readonly Source[], words: readonly string[], readers: ReadonlyArray<{ file: string; fn: string }>): string[] {
  const out = new Set<string>();
  for (const source of files) {
    if ((!under(source.file, "stages") && !under(source.file, "ports")) || source.text === undefined) continue;
    const sf = ts.createSourceFile(source.file, source.text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
    const listed = readers.filter((item) => item.file === source.file).map((item) => item.fn);
    const spans: Array<[number, number]> = [];
    const find = (node: ts.Node): void => {
      if (ts.isFunctionDeclaration(node) && node.name !== undefined && listed.includes(node.name.text)) spans.push([node.getStart(sf), node.getEnd()]);
      ts.forEachChild(node, find);
    };
    find(sf);
    const tokens = codeTokens(sf);
    tokens.forEach((token, at) => {
      const start = token.getStart(sf);
      if (spans.some(([from, to]) => start >= from && start < to)) return;
      const text = token.getText(sf);
      for (const word of words) {
        const hit = word.endsWith("(") ? text === word.slice(0, -1) && tokens[at + 1]?.getText(sf) === "(" : text.includes(word);
        if (!hit) continue;
        if (word === "session_id" && ts.isPropertyAssignment(token.parent) && token.parent.name === token) continue;
        out.add(`${source.file} holds ${word} outside a comment`);
      }
    });
  }
  return [...out];
}

test("ADR 0028 FF-28.11: no vendor word of DR-CA2 in src/stages/ or src/ports/ outside a comment, apart from the one listed reader in drive.ts", () => {
  const tree = readTree();
  assert.deepEqual(VENDOR_WORD_READERS, [{ file: "stages/drive.ts", fn: "prepareResume" }]);
  assert.deepEqual(vendorWordsRule(tree, VENDOR_WORDS, VENDOR_WORD_READERS), []);
  // Without its listed reader, drive.ts's reading of pause-state.json is found. Since CA42 that reader also takes the
  // paused call from the file's deferred_tool_use, as DR-CA3 says.
  assert.deepEqual(vendorWordsRule(tree, VENDOR_WORDS, []), ["stages/drive.ts holds session_id outside a comment", "stages/drive.ts holds deferred_tool_use outside a comment"]);

  const one = (file: string, text: string): string[] => vendorWordsRule([{ file, imports: [], text }], VENDOR_WORDS, VENDOR_WORD_READERS);
  // Bad examples: a made-up stage or port that holds a vendor word in code.
  assert.deepEqual(one("stages/made-up.ts", "const call = state.deferred_tool_use;\n"), ["stages/made-up.ts holds deferred_tool_use outside a comment"]);
  assert.deepEqual(one("stages/made-up.ts", "const events = query({ prompt, options });\n"), ["stages/made-up.ts holds query( outside a comment"]);
  assert.deepEqual(one("stages/made-up.ts", 'const name = "mcp__ldatm__ask";\n'), ["stages/made-up.ts holds mcp__ outside a comment"]);
  assert.deepEqual(one("stages/made-up.ts", "const dir = process.env.CLAUDE_CONFIG_DIR;\n"), ["stages/made-up.ts holds CLAUDE_ outside a comment"]);
  assert.deepEqual(one("ports/made-up.ts", "export interface Paused { session_id: string; tool_use_id: string }\n"), [
    "ports/made-up.ts holds session_id outside a comment",
    "ports/made-up.ts holds tool_use_id outside a comment",
  ]);
  assert.deepEqual(one("stages/made-up.ts", "type M = SDKResultMessage | SDKMessage;\nconst usd = m.total_cost_usd;\n"), [
    "stages/made-up.ts holds SDKResultMessage outside a comment",
    "stages/made-up.ts holds SDKMessage outside a comment",
    "stages/made-up.ts holds total_cost_usd outside a comment",
  ]);
  // The same words in comments, a name that only contains a call's name, and the app's own record key pass.
  assert.deepEqual(one("stages/made-up.ts", "// reads deferred_tool_use and session_id\n/** query( SDKMessage */\nconst requery = (x: number) => x;\nrequery(1);\n/* mcp__ */\nwrite({ session_id: id });\n"), []);
  // The listed reader may hold them; another function in the same file may not.
  assert.deepEqual(one("stages/drive.ts", "function prepareResume() { return state.deferred_tool_use; }\n"), []);
  assert.deepEqual(one("stages/drive.ts", "function other() { return state.deferred_tool_use; }\n"), ["stages/drive.ts holds deferred_tool_use outside a comment"]);
  // Outside stages/ and ports/, the rule doesn't look.
  assert.deepEqual(one("adapters/claude-sdk/loop.ts", "const events = query({ prompt });\n"), []);
});

/**
 * FF-28.10: one driver. The runner's driver and its shim are gone, and outside `adapters/` and `ports/` only
 * `stages/drive.ts` names an `AuthorLoop`: every loop, the Claude loop included, is driven there.
 */
export function oneDriverRule(files: readonly Source[]): string[] {
  const out: string[] = [];
  for (const gone of ["runner.ts", "adapters/claude-sdk/legacy-run.ts"]) {
    if (files.some((source) => source.file === gone)) out.push(`${gone} is a second driver: one driver drives every loop`);
  }
  for (const source of files) {
    if (under(source.file, "adapters") || under(source.file, "ports") || source.file === "stages/drive.ts" || source.text === undefined) continue;
    if (/\bAuthorLoop\b/.test(source.text)) out.push(`${source.file} names an AuthorLoop; only stages/drive.ts drives one`);
  }
  return out;
}

test("ADR 0028 FF-28.10: one driver: runner.ts and legacy-run.ts are gone, and only stages/drive.ts drives an AuthorLoop", () => {
  const tree = readTree();
  assert.deepEqual(oneDriverRule(tree), []);
  // The rule finds a second driver, and a flat file that drives a loop.
  assert.deepEqual(oneDriverRule([...tree, { file: "runner.ts", imports: [], text: "" }]), ["runner.ts is a second driver: one driver drives every loop"]);
  assert.deepEqual(oneDriverRule([...tree, { file: "stages/other.ts", imports: [], text: "const loop: AuthorLoop = made;" }]), ["stages/other.ts names an AuthorLoop; only stages/drive.ts drives one"]);
});

// --- ADR 0030 (spec ldatm-author-lean-loop, §9; task LL55): the source-reading rules of the lean loop. ---

const LEAN = "adapters/lean";

/** Node's own modules that open a connection. A file that imports one could call an address with no `fetch`. */
const NETWORK_MODULES: readonly string[] = ["http", "https", "http2", "net", "tls", "dgram"];

/** Names that open a connection, or load one of Node's modules, with no `fetch` and no import at the head of the file. */
const NETWORK_NAMES: readonly string[] = ["WebSocket", "EventSource", "createRequire", "getBuiltinModule"];

/** Whether a name is written inside a type, where it is no value: `typeof fetch`, or a member of a type. */
function inType(node: ts.Node): boolean {
  for (let at: ts.Node | undefined = node.parent; at !== undefined; at = at.parent) {
    // `extends` on a class is a type node to the compiler, and names a value.
    if ((ts.isTypeNode(at) && !ts.isExpressionWithTypeArguments(at)) || ts.isInterfaceDeclaration(at) || ts.isTypeAliasDeclaration(at)) return true;
  }
  return false;
}

/** Whether a value is only handed on under the name `fetch`: `{ fetch: <it> }`, with brackets or `??` between. */
function handedOn(value: ts.Node): boolean {
  let at = value;
  while (ts.isParenthesizedExpression(at.parent) || (ts.isBinaryExpression(at.parent) && at.parent.operatorToken.kind === ts.SyntaxKind.QuestionQuestionToken)) at = at.parent;
  const to = at.parent;
  return ts.isPropertyAssignment(to) && to.initializer === at && ts.isIdentifier(to.name) && to.name.text === "fetch";
}

/**
 * FF-30.3: the source files that call `fetch`, by any way of writing the call, or import one of Node's network
 * modules. Handing the name on under its own name is not a call: the composition root does that, and the client calls
 * it. Review finding LLR6: any other use of the name as a value is found, since the call it leads to is written with
 * another name (`const go = fetch`, `.then(fetch)`, `fetch.call(…)`), and so are the other names that open a
 * connection or load a module, and an import whose module is computed. In each file: the names, then the value, then the call.
 */
export function networkRule(files: readonly Source[]): string[] {
  const out: string[] = [];
  for (const source of files) {
    for (const spec of source.imports) {
      if (NETWORK_MODULES.includes(spec.replace(/^node:/, ""))) out.push(`${source.file} imports ${spec}`);
      if (spec === "<dynamic>") out.push(`${source.file} imports a module by a computed name`);
    }
    if (source.text === undefined) continue;
    const sf = ts.createSourceFile(source.file, source.text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
    let calls = false;
    let value = false;
    const names = new Set<string>();
    const isCallee = (node: ts.Node): boolean => ts.isCallExpression(node.parent) && node.parent.expression === node;
    const visit = (node: ts.Node): void => {
      if (ts.isCallExpression(node)) {
        const callee = node.expression;
        const name = ts.isIdentifier(callee) ? callee.text : ts.isPropertyAccessExpression(callee) ? callee.name.text : ts.isElementAccessExpression(callee) && ts.isStringLiteralLike(callee.argumentExpression) ? callee.argumentExpression.text : "";
        if (name === "fetch") calls = true;
      }
      if (ts.isIdentifier(node) && !inType(node)) {
        if (NETWORK_NAMES.includes(node.text)) names.add(node.text);
        const to = node.parent;
        // `x.fetch` is read as a whole; the name alone is the function itself.
        const whole = ts.isPropertyAccessExpression(to) && to.name === node ? to : node;
        const key = ts.isPropertyAssignment(to) && to.name === node;
        if (node.text === "fetch" && !key && !ts.isShorthandPropertyAssignment(to) && !isCallee(whole) && !handedOn(whole)) value = true;
      }
      // The name as a text reaches the function too: `globalThis["fetch"]`, `Reflect.get(globalThis, "fetch")`.
      if (ts.isStringLiteralLike(node) && node.text === "fetch" && !(ts.isElementAccessExpression(node.parent) && isCallee(node.parent))) value = true;
      ts.forEachChild(node, visit);
    };
    visit(sf);
    for (const name of [...names].sort()) out.push(`${source.file} names ${name}`);
    if (value) out.push(`${source.file} uses fetch as a value`);
    if (calls) out.push(`${source.file} calls fetch`);
  }
  return out;
}

/** FF-30.4: a file under `adapters/lean/` imports no vendor package and nothing from another adapter's folder. */
export function leanImportsRule(files: readonly Source[], vendors: readonly string[]): string[] {
  const out: string[] = [];
  for (const source of files) {
    if (!under(source.file, LEAN)) continue;
    for (const spec of source.imports) {
      const to = target(source.file, spec);
      if (to === null && isVendor(spec, vendors)) out.push(`${source.file} imports the vendor package ${spec}`);
      if (to !== null && under(to, "adapters") && !under(to, LEAN)) out.push(`${source.file} imports the adapter ${spec}`);
    }
  }
  return out;
}

/**
 * The words in a piece of code, in lower case: each run of letters whole, and each part of it that a capital letter
 * starts. So `iosDevice` holds `ios`, `IOS_ONLY` holds `ios`, and `scenarios` holds neither `ios` nor `scenario`.
 */
function wordsIn(text: string): Set<string> {
  const out = new Set<string>();
  for (const run of text.match(/[A-Za-z]+/g) ?? []) {
    out.add(run.toLowerCase());
    for (const part of run.match(/[A-Z]?[a-z]+|[A-Z]+(?![a-z])/g) ?? []) out.add(part.toLowerCase());
  }
  return out;
}

/** FF-30.6: no word of the list in a file under `adapters/lean/` outside a comment. A whole word, never a part of one. */
export function deviceWordsRule(files: readonly Source[], words: readonly string[]): string[] {
  const out = new Set<string>();
  for (const source of files) {
    if (!under(source.file, LEAN) || source.text === undefined) continue;
    const sf = ts.createSourceFile(source.file, source.text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
    for (const token of codeTokens(sf)) {
      const held = wordsIn(token.getText(sf));
      for (const word of words) if (held.has(word)) out.add(`${source.file} holds ${word} outside a comment`);
    }
  }
  return [...out];
}

/** A text's lines, as `wc -l` counts them, with a last line that has no line break counted too. */
export function lineCount(text: string): number {
  if (text === "") return 0;
  return text.split("\n").length - (text.endsWith("\n") ? 1 : 0);
}

/** FF-30.7: every line of every file under `adapters/lean/`, together, against the limit. */
export function leanSizeRule(files: readonly Source[], max: number): string[] {
  const total = files.filter((source) => under(source.file, LEAN)).reduce((sum, source) => sum + lineCount(source.text ?? ""), 0);
  return total > max ? [`src/adapters/lean/ holds ${total} lines, over the limit of ${max}`] : [];
}

const madeUp = (file: string, text: string): Source => ({ file, imports: importsOf(file, text), text });

test("ADR 0030 FF-30.3: exactly one source file under src/ calls fetch, and it is src/adapters/lean/client.ts; none imports one of Node's network modules", () => {
  const tree = readTree();
  assert.deepEqual(networkRule(tree), ["adapters/lean/client.ts calls fetch"]);

  // Bad examples: a made-up second file that calls fetch, in each form a call takes, or imports a network module.
  for (const text of ["const res = await fetch(url, { method: \"POST\" });\n", "const res = await globalThis.fetch(url);\n", "const res = await deps.fetch(url);\n", "const res = await ports[\"fetch\"](url);\n", "const res = await fetch?.(url);\n"]) {
    assert.deepEqual(networkRule([...tree, madeUp("stages/made-up.ts", text)]), ["adapters/lean/client.ts calls fetch", "stages/made-up.ts calls fetch"], text);
  }
  // A second file inside the lean folder is found too: the one place is one file, not one folder.
  assert.deepEqual(networkRule([...tree, madeUp("adapters/lean/made-up.ts", "await fetch(url);\n")]), ["adapters/lean/client.ts calls fetch", "adapters/lean/made-up.ts calls fetch"]);
  for (const spec of ["node:https", "node:http", "http2", "node:net", "tls", "node:dgram"]) {
    assert.deepEqual(networkRule([madeUp("stages/made-up.ts", `import net from "${spec}";\n`)]), [`stages/made-up.ts imports ${spec}`], spec);
  }
  // Review finding LLR6: the ways of reaching an address that are not a call written `fetch(`. The first seven are the
  // review's; each gave an empty result before. A name is found once for a file, however often the file uses it.
  const value = "stages/made-up.ts uses fetch as a value";
  const sly: Array<[text: string, found: string[]]> = [
    ["const go = fetch;\nawait go(url);\n", [value]],
    ["const { fetch: go } = deps;\nawait go(url);\n", [value]],
    ["await fetch.call(globalThis, url);\n", [value]],
    ["await Reflect.apply(fetch, undefined, [url]);\n", [value]],
    ["await Promise.resolve(url).then(fetch);\n", [value]],
    ["const socket = new WebSocket(url);\n", ["stages/made-up.ts names WebSocket"]],
    ["import { createRequire } from \"node:module\";\nconst https = createRequire(import.meta.url)(\"node:https\");\n", ["stages/made-up.ts names createRequire"]],
    // More of the same kind, found while fixing.
    ["const go = deps.fetch;\nawait go(url);\n", [value]],
    ["const go = fetch.bind(globalThis);\n", [value]],
    ["const go = Reflect.get(globalThis, \"fetch\");\n", [value]],
    ["const go = globalThis[\"fetch\"];\n", [value]],
    ["const { fetch } = deps;\n", [value]],
    ["run(url, fetch);\n", [value]],
    ["const deps = { request: fetch };\n", [value]],
    ["const deps = { fetch: other, request: ports.fetch };\n", [value]],
    ["class Mine extends WebSocket {}\n", ["stages/made-up.ts names WebSocket"]],
    ["const events = new EventSource(url);\nconst more = new globalThis.EventSource(url);\n", ["stages/made-up.ts names EventSource"]],
    ["const https = process.getBuiltinModule(\"node:https\");\n", ["stages/made-up.ts names getBuiltinModule"]],
    ["const https = await import(name);\n", ["stages/made-up.ts imports a module by a computed name"]],
    ["const go = fetch;\nconst socket = new WebSocket(url);\nawait fetch(url);\n", ["stages/made-up.ts names WebSocket", value, "stages/made-up.ts calls fetch"]],
  ];
  for (const [text, found] of sly) assert.deepEqual(networkRule([madeUp("stages/made-up.ts", text)]), found, text);
  // The one file that calls it, and the composition root, are held to the same rule: neither may hand it on under another name.
  for (const file of ["adapters/lean/client.ts", "cli.ts"]) assert.deepEqual(networkRule([madeUp(file, "const go = deps.fetch;\n")]), [`${file} uses fetch as a value`]);
  // What still passes: the name in a type, a member of that name in a type, and the name handed on under its own name.
  const typed = ["export function stand(): typeof fetch {\n  return made as typeof fetch;\n}\n", "type Deps = { fetch: typeof fetch; socket?: WebSocket };\ninterface Ports {\n  fetch?: typeof fetch;\n}\n", "const deps = { fetch };\nconst more = { fetch: (start.fetch) ?? fetch };\nhttpClient(profile, { fetch: start.fetch, env });\n", "const made = { fetch: replayFetch(replies) };\n"];
  for (const text of typed) assert.deepEqual(networkRule([madeUp("stages/made-up.ts", text)]), [], text);
  // What passes: the name handed on as a value and never called, as the composition root does; the word in a comment
  // or a text; another function whose name only holds it; and a module of Node's that opens no connection.
  const fine = ["const start = { fetch: ports.fetch ?? fetch };\n", "// calls fetch(url) once\n/** fetch( */\nconst note = \"fetch(url)\";\n", "const rows = prefetch(url);\nconst more = replayFetch(replies);\n", "import fs from \"node:fs\";\nimport { createHash } from \"node:crypto\";\n"];
  for (const text of fine) assert.deepEqual(networkRule([madeUp("stages/made-up.ts", text)]), [], text);
});

test("ADR 0030 FF-30.4: no file under src/adapters/lean/ imports a vendor package or another adapter", () => {
  const tree = readTree();
  assert.ok(tree.filter((item) => under(item.file, LEAN)).length >= 8, "the lean folder was read");
  assert.deepEqual(leanImportsRule(tree, VENDOR_PACKAGES), []);

  // Bad examples: a made-up lean file that imports the vendor SDK, in each form the compiler sees, or another adapter.
  for (const text of [`import { query } from "${SDK}";`, `import type { Options } from "${SDK}";`, `export * from "${SDK}/sdk-tools";`, `const m = await import("${SDK}");`, `type T = import("${SDK}").Options;`]) {
    assert.deepEqual(leanImportsRule([...tree, madeUp("adapters/lean/made-up.ts", text)], VENDOR_PACKAGES).length, 1, text);
  }
  assert.deepEqual(leanImportsRule([madeUp("adapters/lean/made-up.ts", `import { query } from "${SDK}";`)], VENDOR_PACKAGES), [`adapters/lean/made-up.ts imports the vendor package ${SDK}`]);
  assert.deepEqual(leanImportsRule([madeUp("adapters/lean/made-up.ts", 'import { TURN_CAP } from "../claude-sdk/options.js";')], VENDOR_PACKAGES), ["adapters/lean/made-up.ts imports the adapter ../claude-sdk/options.js"]);
  assert.deepEqual(leanImportsRule([madeUp("adapters/lean/made-up.ts", 'import { scriptedLoop } from "../scripted/loop.js";')], VENDOR_PACKAGES), ["adapters/lean/made-up.ts imports the adapter ../scripted/loop.js"]);
  // What passes: its own folder, the ports, the neutral modules and Node's own. The same SDK import in the Claude
  // adapter's folder is that adapter's, and this rule doesn't look there.
  assert.deepEqual(leanImportsRule([madeUp("adapters/lean/made-up.ts", 'import { httpClient } from "./client.js";\nimport type { AuthorLoop } from "../../ports/author-loop.js";\nimport { toolShapes } from "../../tool-shapes.js";\nimport fs from "node:fs";')], VENDOR_PACKAGES), []);
  assert.deepEqual(leanImportsRule([madeUp("adapters/claude-sdk/made-up.ts", `import { query } from "${SDK}";`)], VENDOR_PACKAGES), []);
});

test("ADR 0030 FF-30.6: no file under src/adapters/lean/ holds a word of DEVICE_WORDS outside a comment", () => {
  const tree = readTree();
  assert.deepEqual(deviceWordsRule(tree, DEVICE_WORDS), []);

  const one = (text: string, file = "adapters/lean/made-up.ts"): string[] => deviceWordsRule([{ file, imports: [], text }], DEVICE_WORDS);
  // Bad examples: a made-up lean file that names a platform, a device or a device driver in code: as a text, as a
  // name, as part of a name written in camel case or with underscores, and in a template.
  assert.deepEqual(one('const platform = "android";\n'), ["adapters/lean/made-up.ts holds android outside a comment"]);
  assert.deepEqual(one("if (isSimulator) wait();\n"), ["adapters/lean/made-up.ts holds simulator outside a comment"]);
  assert.deepEqual(one("const IOS_ONLY = 1;\nconst iosDevice = 2;\nconst iOS = 3;\n"), ["adapters/lean/made-up.ts holds ios outside a comment"]);
  assert.deepEqual(one("const cmd = `adb -s ${serial} shell`;\n"), ["adapters/lean/made-up.ts holds adb outside a comment"]);
  assert.deepEqual(one('type Driver = "XCUITest" | "UiAutomator2";\nconst kind: Driver = pick(session.appium);\n'), [
    "adapters/lean/made-up.ts holds xcuitest outside a comment",
    "adapters/lean/made-up.ts holds uiautomator outside a comment",
    "adapters/lean/made-up.ts holds appium outside a comment",
  ]);
  // Every word of the list is found.
  for (const word of DEVICE_WORDS) assert.deepEqual(one(`const made = { ${word}: 1 };\n`), [`adapters/lean/made-up.ts holds ${word} outside a comment`], word);
  // The same words in comments pass, and so does a word that only holds one of them: `scenarios` holds `ios`,
  // `radbx` holds `adb`, and `device_runs` is the spec's own field.
  assert.deepEqual(one("// android and ios, on a simulator\n/** appium, through adb */\nconst scenarios = radbx(studios); /* espresso */\nconst row = { device_runs: true };\n"), []);
  // Outside the lean folder the rule doesn't look.
  assert.deepEqual(one('const platform = "android";\n', "stages/made-up.ts"), []);
});

test("ADR 0030 FF-30.7: the source files under src/adapters/lean/ hold no more than LEAN_ADAPTER_MAX_LINES lines together", () => {
  const tree = readTree();
  const lean = tree.filter((item) => under(item.file, LEAN));
  const total = lean.reduce((sum, item) => sum + lineCount(item.text ?? ""), 0);
  // Every line counts: code, comments and blank lines, as `wc -l` counts them.
  assert.deepEqual(["", "a\n", "a\nb\n", "a\nb", "\n\n"].map(lineCount), [0, 1, 2, 2, 2]);
  assert.ok(total > 500 && total <= LEAN_ADAPTER_MAX_LINES, `the folder holds ${total} lines`);
  assert.deepEqual(leanSizeRule(tree, LEAN_ADAPTER_MAX_LINES), []);

  // Bad example: a made-up file that takes the folder one line over the limit. One line fewer, and it passes.
  const lines = (count: number): Source => ({ file: "adapters/lean/made-up.ts", imports: [], text: "// made up\n".repeat(count) });
  const room = LEAN_ADAPTER_MAX_LINES - total;
  assert.deepEqual(leanSizeRule([...tree, lines(room + 1)], LEAN_ADAPTER_MAX_LINES), [`src/adapters/lean/ holds ${LEAN_ADAPTER_MAX_LINES + 1} lines, over the limit of ${LEAN_ADAPTER_MAX_LINES}`]);
  assert.deepEqual(leanSizeRule([...tree, lines(room)], LEAN_ADAPTER_MAX_LINES), []);
  // A file outside the folder doesn't count.
  assert.deepEqual(leanSizeRule([...tree, { ...lines(room + 1), file: "adapters/scripted/made-up.ts" }], LEAN_ADAPTER_MAX_LINES), []);
});

// --- ADR 0031 (spec ldatm-stage-runner, §9; task SR46): the source-reading rules of the stage runner's engine. ---
// FF-31.1 has a third part, the composition root importing the LangGraph adapter only inside its own branch. It is
// checked where that branch is written (task SR54).

const LANGGRAPH = "adapters/langgraph";
const LANGCHAIN = "@langchain/";
const TRACING_OFF = `${LANGGRAPH}/tracing-off.ts`;

/** FF-31.1, first part (AC-SR10.3): a package whose name starts with `@langchain/` is imported only under `adapters/langgraph/`. */
export function langchainRule(files: readonly Source[]): string[] {
  const out: string[] = [];
  for (const source of files) {
    if (under(source.file, LANGGRAPH)) continue;
    for (const spec of source.imports) if (spec.startsWith(LANGCHAIN)) out.push(`${source.file} imports ${spec} outside src/${LANGGRAPH}/`);
  }
  return out;
}

/** FF-31.1, second part (AC-SR10.5): no file under `runner/` or `ports/` imports an adapter. */
export function runnerPortsRule(files: readonly Source[]): string[] {
  const out: string[] = [];
  for (const source of files) {
    if (!under(source.file, "runner") && !under(source.file, "ports")) continue;
    for (const spec of source.imports) {
      const to = target(source.file, spec);
      if (to !== null && under(to, "adapters")) out.push(`${source.file} imports the adapter ${spec}`);
    }
  }
  return out;
}

/**
 * AC-SR10.2: the module that switches tracing off is imported before any LangChain module. A file of the adapter that
 * imports one has the switch as its first import, so no order of loading the adapter's files gets past it; and the
 * switch itself imports nothing.
 */
export function tracingFirstRule(files: readonly Source[]): string[] {
  const out: string[] = [];
  for (const source of files) {
    if (!under(source.file, LANGGRAPH)) continue;
    if (source.file === TRACING_OFF) {
      if (source.imports.length > 0) out.push(`${source.file} imports ${source.imports[0]}: the switch imports nothing`);
    } else if (source.imports.some((spec) => spec.startsWith(LANGCHAIN)) && (source.imports[0] === undefined || target(source.file, source.imports[0]) !== TRACING_OFF)) {
      out.push(`${source.file} imports a LangChain module before the tracing switch`);
    }
  }
  return out;
}

test("ADR 0031 FF-31.1 (AC-SR10.3): only files under src/adapters/langgraph/ import a package whose name starts with @langchain/", () => {
  const tree = readTree();
  const engine = tree.filter((item) => under(item.file, LANGGRAPH));
  assert.deepEqual(engine.map((item) => item.file), ["adapters/langgraph/engine.ts", "adapters/langgraph/graph.ts", "adapters/langgraph/saver.ts", TRACING_OFF]);
  assert.deepEqual([...new Set(engine.flatMap((item) => item.imports).filter((spec) => spec.startsWith(LANGCHAIN)))].sort(), ["@langchain/core/runnables", "@langchain/langgraph", "@langchain/langgraph-checkpoint"], "the folder does import them");
  assert.deepEqual(langchainRule(tree), []);

  // Bad examples: a made-up file outside the folder that imports one of the three, in each form the compiler sees.
  for (const text of ['import { StateGraph } from "@langchain/langgraph";', 'import type { RunnableConfig } from "@langchain/core/runnables";', 'export * from "@langchain/langgraph-checkpoint";', 'const m = await import("@langchain/langgraph");', 'type T = import("@langchain/langgraph-checkpoint").Checkpoint;']) {
    const spec = /"(@langchain\/[^"]+)"/.exec(text)?.[1];
    assert.deepEqual(langchainRule([...tree, madeUp("runner/made-up.ts", text)]), [`runner/made-up.ts imports ${spec} outside src/adapters/langgraph/`], text);
  }
  // Every place outside the folder is held to it: the root, a port, a stage, and the other adapters, the plain loop
  // and the checkpoint's files among them.
  for (const file of ["cli.ts", "ports/made-up.ts", "stages/made-up.ts", "adapters/plain-loop/made-up.ts", "adapters/checkpoint-file/made-up.ts", "adapters/langgraph.ts"]) {
    assert.deepEqual(langchainRule([madeUp(file, 'import { MemorySaver } from "@langchain/langgraph";')]), [`${file} imports @langchain/langgraph outside src/adapters/langgraph/`]);
  }
  // The same import inside the folder passes, and so does a package that only holds the word.
  assert.deepEqual(langchainRule([madeUp("adapters/langgraph/made-up.ts", 'import { StateGraph } from "@langchain/langgraph";')]), []);
  assert.deepEqual(langchainRule([madeUp("runner/made-up.ts", 'import { x } from "./langchain.js";\nimport { y } from "langchain-like";')]), []);
});

test("ADR 0031 FF-31.1 (AC-SR10.5): no file under src/runner/ or src/ports/ imports an adapter", () => {
  const tree = readTree();
  assert.ok(tree.filter((item) => under(item.file, "runner")).length >= 5 && tree.filter((item) => under(item.file, "ports")).length >= 5, "both folders were read");
  assert.deepEqual(runnerPortsRule(tree), []);

  // Bad examples: a made-up file of the runner that imports an engine or the events writer, in each form, and a port
  // that imports the checkpoint's files.
  for (const text of ['import { langGraphEngine } from "../adapters/langgraph/engine.js";', 'import type { FileSaver } from "../adapters/langgraph/saver.js";', 'const { plainLoop } = await import("../adapters/plain-loop/engine.js");', 'export { EventsWriter } from "../adapters/events-file/writer.js";']) {
    const spec = /"(\.\.\/adapters\/[^"]+)"/.exec(text)?.[1];
    assert.deepEqual(runnerPortsRule([...tree, madeUp("runner/made-up.ts", text)]), [`runner/made-up.ts imports the adapter ${spec}`], text);
  }
  assert.deepEqual(runnerPortsRule([madeUp("runner/stages/made-up.ts", 'import { checkpointFiles } from "../../adapters/checkpoint-file/files.js";')]), ["runner/stages/made-up.ts imports the adapter ../../adapters/checkpoint-file/files.js"]);
  assert.deepEqual(runnerPortsRule([madeUp("ports/made-up.ts", 'import type { CheckpointRefused } from "../adapters/checkpoint-file/files.js";')]), ["ports/made-up.ts imports the adapter ../adapters/checkpoint-file/files.js"]);
  // What passes: the ports, the neutral modules, the stages and its own folder. The root is the one file that
  // imports an adapter, and this rule doesn't look at it.
  assert.deepEqual(runnerPortsRule([madeUp("runner/made-up.ts", 'import type { StageEngine } from "../ports/engine.js";\nimport { REASONS } from "../wire/reasons.js";\nimport { checkContract } from "../stages/contract.js";\nimport { routing } from "./route.js";\nimport fs from "node:fs";')]), []);
  assert.deepEqual(runnerPortsRule([madeUp("cli.ts", 'const { langGraphEngine } = await import("./adapters/langgraph/engine.js");')]), []);
});

test("ADR 0031 FF-31.7 (AC-SR10.2): every file of the LangGraph adapter that imports a LangChain module imports the tracing switch first, and the switch imports nothing", () => {
  const tree = readTree();
  assert.deepEqual(tracingFirstRule(tree), []);
  assert.equal(tree.filter((item) => under(item.file, LANGGRAPH) && item.imports.some((spec) => spec.startsWith(LANGCHAIN))).length, 3, "three files of the folder import a LangChain module");

  // Bad examples: the switch second, the switch missing, and a switch that loads a module of its own.
  const second = 'import { StateGraph } from "@langchain/langgraph";\nimport "./tracing-off.js";\n';
  assert.deepEqual(tracingFirstRule([madeUp("adapters/langgraph/made-up.ts", second)]), ["adapters/langgraph/made-up.ts imports a LangChain module before the tracing switch"]);
  assert.deepEqual(tracingFirstRule([madeUp("adapters/langgraph/made-up.ts", 'import fs from "node:fs";\nimport "./tracing-off.js";\nimport { StateGraph } from "@langchain/langgraph";\n')]), ["adapters/langgraph/made-up.ts imports a LangChain module before the tracing switch"]);
  assert.deepEqual(tracingFirstRule([madeUp("adapters/langgraph/made-up.ts", 'import type { Checkpoint } from "@langchain/langgraph-checkpoint";\n')]), ["adapters/langgraph/made-up.ts imports a LangChain module before the tracing switch"]);
  assert.deepEqual(tracingFirstRule([madeUp(TRACING_OFF, 'import { isTracingEnabled } from "@langchain/core/utils/callbacks";\n')]), [`${TRACING_OFF} imports @langchain/core/utils/callbacks: the switch imports nothing`]);
  // What passes: the switch first; and a file of the folder that imports no LangChain module needs no switch.
  assert.deepEqual(tracingFirstRule([madeUp("adapters/langgraph/made-up.ts", 'import "./tracing-off.js";\nimport { StateGraph } from "@langchain/langgraph";\n')]), []);
  assert.deepEqual(tracingFirstRule([madeUp("adapters/langgraph/made-up.ts", 'import type { StageEngine } from "../../ports/engine.js";\n')]), []);
});

// --- ADR 0031 FF-31.1, third part (AC-SR12.7; task SR54): the composition root loads the LangGraph adapter only
// inside its own branch. ---

/**
 * FF-31.1, third part: outside `adapters/langgraph/`, a file names a module of that folder only in an `import(…)`
 * call that sits inside the branch taken when the engine's name is `langgraph`: the `then` part of an `if` whose
 * condition compares with the text `"langgraph"` by `===`. So a process that runs another engine loads no file of the
 * adapter. A static import, a type import, a re-export, a load outside such a branch, a load in the `else` part, and
 * an `import(…)` whose target can't be read from the source are all findings. Pure: it reads the text it is handed.
 */
export function langgraphBranchRule(files: readonly Source[]): string[] {
  const out: string[] = [];
  const names = (file: string, spec: string): boolean => {
    const to = target(file, spec);
    return to !== null && under(to, LANGGRAPH);
  };
  const comparesEngine = (condition: ts.Expression): boolean =>
    ts.isBinaryExpression(condition) &&
    condition.operatorToken.kind === ts.SyntaxKind.EqualsEqualsEqualsToken &&
    [condition.left, condition.right].some((side) => ts.isStringLiteralLike(side) && side.text === "langgraph");
  /** Whether a node sits in the `then` part of an `if` on the engine's name, with no function boundary between. */
  const inBranch = (node: ts.Node): boolean => {
    for (let child: ts.Node = node, parent = node.parent; parent !== undefined; child = parent, parent = parent.parent) {
      if (ts.isIfStatement(parent) && parent.thenStatement === child && comparesEngine(parent.expression)) return true;
      if (ts.isFunctionLike(parent)) return false;
    }
    return false;
  };
  for (const source of files) {
    if (under(source.file, LANGGRAPH) || source.text === undefined) continue;
    const sf = ts.createSourceFile(source.file, source.text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
    const visit = (node: ts.Node): void => {
      if ((ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) && node.moduleSpecifier && ts.isStringLiteral(node.moduleSpecifier)) {
        if (names(source.file, node.moduleSpecifier.text)) out.push(`${source.file} names ${node.moduleSpecifier.text} in a static import`);
      } else if (ts.isImportTypeNode(node) && ts.isLiteralTypeNode(node.argument) && ts.isStringLiteral(node.argument.literal)) {
        if (names(source.file, node.argument.literal.text)) out.push(`${source.file} names ${node.argument.literal.text} in a type import`);
      } else if (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword) {
        const arg = node.arguments[0];
        if (arg === undefined || !ts.isStringLiteralLike(arg)) {
          // Only the composition root may load an adapter at all, so only there can an unread target be the engine.
          if (source.file === "cli.ts") out.push(`${source.file} loads a module whose name can't be read from the source`);
        } else if (names(source.file, arg.text) && !inBranch(node)) {
          out.push(`${source.file} loads ${arg.text} outside the branch for the engine named langgraph`);
        }
      }
      ts.forEachChild(node, visit);
    };
    visit(sf);
  }
  return out;
}

test("ADR 0031 FF-31.1 (AC-SR12.7): the composition root loads the LangGraph adapter only by import() inside the branch for the engine named langgraph, and no other file outside the adapter names it", () => {
  const tree = readTree();
  assert.deepEqual(langgraphBranchRule(tree), []);
  // The rule has something to hold: the root does load the adapter, once, and names it nowhere else.
  const root = tree.find((item) => item.file === "cli.ts");
  assert.ok(root !== undefined);
  assert.deepEqual(root.imports.filter((spec) => spec.includes("adapters/langgraph")), ["./adapters/langgraph/engine.js"]);
  assert.equal((root.text ?? "").split('await import("./adapters/langgraph/engine.js")').length, 2);

  const load = 'const { langGraphEngine } = await import("./adapters/langgraph/engine.js");';
  const outside = "cli.ts loads ./adapters/langgraph/engine.js outside the branch for the engine named langgraph";
  // Bad examples: a made-up root that names the adapter in each wrong way.
  const bad: Array<[string, string]> = [
    ['import { langGraphEngine } from "./adapters/langgraph/engine.js";\nexport const engine = langGraphEngine();', "cli.ts names ./adapters/langgraph/engine.js in a static import"],
    ['import type { FileSaver } from "./adapters/langgraph/saver.js";', "cli.ts names ./adapters/langgraph/saver.js in a static import"],
    ['export { langGraphEngine } from "./adapters/langgraph/engine.js";', "cli.ts names ./adapters/langgraph/engine.js in a static import"],
    ['let saver: import("./adapters/langgraph/saver.js").FileSaver;', "cli.ts names ./adapters/langgraph/saver.js in a type import"],
    [load, outside],
    [`async function engine(name: string) {\n  ${load}\n  return name === "langgraph" ? langGraphEngine() : plainLoop();\n}`, outside],
    [`async function engine(name: string) {\n  if (name === "langgraph") return plainLoop();\n  else {\n    ${load}\n    return langGraphEngine();\n  }\n}`, outside],
    [`async function engine(name: string) {\n  if (name === "plain") {\n    ${load}\n    return langGraphEngine();\n  }\n  return plainLoop();\n}`, outside],
    [`async function engine(name: string) {\n  if (name !== "langgraph") {\n    ${load}\n    return langGraphEngine();\n  }\n  return plainLoop();\n}`, outside],
    // A branch on the name, and the load in a function the branch only defines: it can be called from anywhere.
    [`if (name === "langgraph") {\n  later = async () => {\n    ${load}\n    return langGraphEngine();\n  };\n}`, outside],
    ['const file = "./adapters/langgraph/engine.js";\nconst loaded = await import(file);', "cli.ts loads a module whose name can't be read from the source"],
  ];
  for (const [text, found] of bad) assert.deepEqual(langgraphBranchRule([madeUp("cli.ts", text)]), [found], text);
  assert.deepEqual(langgraphBranchRule([madeUp("runner/made-up.ts", `if (name === "plain") {\n  ${load.replace("./adapters", "../adapters")}\n}`)]), ["runner/made-up.ts loads ../adapters/langgraph/engine.js outside the branch for the engine named langgraph"]);

  // What passes: the load inside the branch, in either order of the comparison; the adapter's own files; and a root
  // that loads another module any way it likes.
  for (const condition of ['name === "langgraph"', '"langgraph" === name', "name === `langgraph`"]) {
    assert.deepEqual(langgraphBranchRule([madeUp("cli.ts", `async function engine(name: string) {\n  if (${condition}) {\n    ${load}\n    return langGraphEngine();\n  }\n  return plainLoop();\n}`)]), [], condition);
  }
  assert.deepEqual(langgraphBranchRule([madeUp("adapters/langgraph/engine.ts", 'import { stageGraph } from "./graph.js";\nimport { FileSaver } from "./saver.js";')]), []);
  assert.deepEqual(langgraphBranchRule([madeUp("cli.ts", 'import { plainLoop } from "./adapters/plain-loop/engine.js";\nconst lean = await import("./adapters/lean/loop.js");')]), []);
});
