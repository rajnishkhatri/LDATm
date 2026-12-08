import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export interface Binding {
  appium_python: string;
  python_cmd: string;
  helpers_dir: string;
}

const REQUIRED = ["appium_python", "python_cmd", "helpers_dir"] as const;

/** Split an interpreter value into argv. Refuses a shell metacharacter so the value cannot be a command. */
export function argvPrefix(value: string): string[] {
  if (typeof value !== "string") {
    throw new Error("argv prefix is not a string");
  }
  if (/[|;$'"`]/.test(value)) {
    throw new Error(`argv prefix contains a shell metacharacter (| ; $ or a quote): ${JSON.stringify(value)}`);
  }
  const parts = value.split(" ").filter((part) => part.length > 0);
  if (parts.length === 0) {
    throw new Error("argv prefix is empty");
  }
  return parts;
}

export function repositoryRoot(appDir: string): string {
  const root = path.resolve(appDir, "../..");
  const bindingPath = path.join(root, ".ldatm", "binding.toml");
  if (!fs.existsSync(bindingPath) || !fs.statSync(bindingPath).isFile()) {
    throw new Error(`repository root ${root} has no .ldatm/binding.toml`);
  }
  return root;
}

function appDirFromHere(): string {
  let dir = path.dirname(fileURLToPath(import.meta.url));
  for (let hop = 0; hop < 8; hop += 1) {
    const pkgPath = path.join(dir, "package.json");
    if (fs.existsSync(pkgPath)) {
      const pkg = JSON.parse(fs.readFileSync(pkgPath, "utf8")) as { name?: string };
      if (pkg.name === "ldatm-app") return dir;
    }
    const parent = path.dirname(dir);
    if (parent === dir) break;
    dir = parent;
  }
  throw new Error("ldatm-app package.json was not found while resolving the repository root");
}

export function readBinding(appDir = appDirFromHere()): Binding {
  const root = repositoryRoot(appDir);
  const text = fs.readFileSync(path.join(root, ".ldatm", "binding.toml"), "utf8");
  const parsed = parseBinding(text);
  const picked: Record<string, string> = {};
  for (const key of REQUIRED) {
    const value = parsed[key];
    if (typeof value !== "string") {
      throw new Error(`binding missing ${key}`);
    }
    picked[key] = value;
  }
  const helpersDir = path.resolve(root, picked.helpers_dir);
  if (!fs.existsSync(helpersDir) || !fs.statSync(helpersDir).isDirectory()) {
    throw new Error(`helpers_dir does not exist: ${helpersDir}`);
  }
  return {
    appium_python: picked.appium_python,
    python_cmd: picked.python_cmd,
    helpers_dir: helpersDir,
  };
}

function parseBinding(text: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (line === "" || line.startsWith("#") || line === "[binding]") continue;
    const match = /^([A-Za-z0-9_]+)\s*=\s*"([^"]*)"\s*$/.exec(line);
    if (!match) {
      throw new Error(`binding line is not key = "string": ${line}`);
    }
    out[match[1]] = match[2];
  }
  return out;
}
