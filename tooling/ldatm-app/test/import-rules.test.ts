import assert from "node:assert/strict";
import fs from "node:fs";
import { builtinModules } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import ts from "typescript";

import { VENDOR_IMPORT_EXCEPTIONS, VENDOR_PACKAGES } from "../src/wire/limits.js";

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

test("ADR 0028 FF-28.1: a vendor package is imported only under src/adapters/, apart from the five dated exceptions, and no exception is stale", () => {
  const tree = readTree();
  assert.ok(tree.length > 20, "the tree was read");
  assert.deepEqual(vendorRule(tree, VENDOR_PACKAGES, EXCEPTIONS), []);
  assert.equal(EXCEPTIONS.length, 5);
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
