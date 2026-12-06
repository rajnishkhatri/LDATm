"""The reading page's trace data, for open-coding mode (AC-N3 of the wave-1 spec).

For one set and round, this builds what the reading form shows for each included trace,
in sample.csv's order: agent_under_test, the query in full, each [chain] stage's outputs in
stage order (excluded files named as omitted, never opened), then the host tags. Every value
is copied or computed from the trace's own files. Nothing here writes a word about a trace:
no summary, no verdict, no hint.

A host profile (profile_generic.py, profile_ldatm.py) supplies what depends on the host's
file shapes: who wrote each file, the per-stage views, and the plain-English walkthrough.
This module holds everything else, and takes the binding, the set and the round as input,
so no path or set name is fixed in the code (W55 problem 1).
"""
from __future__ import annotations

import ast
import csv
import fnmatch
import glob
import hashlib
import io
import json
import os
import re
import tomllib
from collections import defaultdict
from datetime import date
from pathlib import Path

DEFAULT_EXCLUDE = [".env", ".env.*", "*.env", "*.token", "*.pem", "*.key", "*.p12", "id_rsa*", "id_ed25519*",
                   "*secret*", "*credential*"]
LIST_LIMIT = 8          # kv tables: a list longer than this is shown as a count
BUILT_BY = "eval-analyze oc_build_form.py (layout code only; no model-written text about any trace)"
TOML_BLOCK = re.compile(r"```toml\n(.*?)```", re.S)


class SetupError(Exception):
    pass


# ---------------------------------------------------------------- the context: binding, set, folders

class Context:
    """The binding, the set and the round one page is built for."""

    def __init__(self, binding_path: Path, set_name: str, round_n: int):
        try:
            self.B = tomllib.loads(binding_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise SetupError(f"no binding at {binding_path}")
        except tomllib.TOMLDecodeError as exc:
            raise SetupError(f"{binding_path} does not parse: {exc}")
        self.binding_path = binding_path.resolve()
        self.workspace = self.binding_path.parent.parent
        top, chain, trace = self.B.get("binding", {}), self.B.get("chain", {}), self.B.get("trace", {})
        for key in ("evidence_home", "authored_home", "trace_source"):
            if not top.get(key):
                raise SetupError(f"{binding_path} needs [binding].{key}")
        self.top, self.chain, self.trace = top, chain, trace
        self.evidence_home = self.path(top["evidence_home"])
        self.authored_home = self.path(top["authored_home"])
        self.set_name, self.round = set_name, round_n
        self.set_dir = self.evidence_home / "sets" / set_name
        self.stages = [s for s in chain.get("stages", []) if s]
        if not self.stages:
            raise SetupError(f"{binding_path} needs [chain].stages: the reading page shows a trace stage by stage")
        self.optional = list(chain.get("optional", []))
        self.outputs = {s: list(chain.get("outputs", {}).get(s, [])) for s in self.stages}
        self.exclude = DEFAULT_EXCLUDE + list(trace.get("exclude", []))
        sample = self.set_dir / "sample.csv"
        if not sample.is_file():
            raise SetupError(f"no sample.csv in {self.set_dir}")
        self.sample_bytes = sample.read_bytes()
        rows = list(csv.DictReader(io.StringIO(self.sample_bytes.decode("utf-8"), newline="")))
        inc = [r for r in rows if str(r.get("included", "")).strip() == "1"]
        inc.sort(key=lambda r: int(r.get("order") or 0))
        self.rows = inc
        pattern = self.path(top["trace_source"])
        self.folders = {Path(p).name: Path(p) for p in glob.glob(str(pattern)) if Path(p).is_dir()}
        missing = [r["trace_id"] for r in inc if r["trace_id"] not in self.folders]
        if missing:
            raise SetupError(f"{len(missing)} included trace(s) have no folder under trace_source: {', '.join(missing[:3])}")
        self.versions = load_version_labels(self.authored_home / "prompt-versions.md")

    def path(self, value: str) -> Path:
        p = Path(os.path.expanduser(str(value)))
        return p if p.is_absolute() else self.workspace / p

    def rel(self, p: Path) -> str:
        try:
            return p.resolve().relative_to(self.workspace).as_posix()
        except ValueError:
            return str(p)

    # ---- exclusion (AC-T1): never opened, never shown, never followed
    def excluded_file(self, p: Path) -> bool:
        return any(part == "secrets" or any(fnmatch.fnmatchcase(part, e) for e in self.exclude) for part in Path(p).parts)

    def names_excluded(self, s) -> bool:
        if not isinstance(s, str):
            return False
        for tok in re.split(r"[\s'\"=,;()]+", s):
            segs = [x for x in tok.split("/") if x]
            if not segs:
                continue
            if any(x == "secrets" for x in segs[:-1]) or tok.startswith("secrets/"):
                return True
            if any(fnmatch.fnmatchcase(x, e) for x in segs for e in self.exclude):
                return True
        return False


def load_version_labels(path: Path) -> dict[str, str]:
    """version id -> the label a person gave it in prompt-versions.md (AC-D5)."""
    if not path.is_file():
        return {}
    m = TOML_BLOCK.search(path.read_text(encoding="utf-8"))
    if not m:
        return {}
    try:
        entries = tomllib.loads(m.group(1)).get("version", [])
    except tomllib.TOMLDecodeError:
        return {}
    return {str(e.get("id")): str(e.get("label", "")) for e in entries if e.get("id")}


# ---------------------------------------------------------------- values and files

def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def fmt(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return v
    if isinstance(v, (int, float)):
        return json.dumps(v)
    return json.dumps(v, ensure_ascii=False)


def flatten(v, prefix="", out=None):
    out = [] if out is None else out
    if isinstance(v, dict):
        if not v:
            out.append([prefix, "{}"])
        for k, x in v.items():
            flatten(x, f"{prefix}.{k}" if prefix else k, out)
    elif isinstance(v, list):
        if not v:
            out.append([prefix, "[]"])
        elif len(v) > LIST_LIMIT:
            out.append([prefix, f"[{len(v)} items: in the raw file below]"])
        elif all(not isinstance(i, (dict, list)) for i in v):
            out.append([prefix, "; ".join(fmt(i) for i in v)])
        else:
            out.append([prefix, fmt(v)])
    else:
        out.append([prefix, fmt(v)])
    return out


def at_path(value, dotted: str):
    for key in dotted.split("."):
        if isinstance(value, dict) and key in value:
            value = value[key]
        elif isinstance(value, list) and key.isdigit() and int(key) < len(value):
            value = value[int(key)]
        else:
            return None
    return value


class Scrubber:
    """Replaces values that name an excluded path, and keys the profile leaves out, with a marker."""

    def __init__(self, ctx: Context, left_out_keys: dict, left_out_rx=None):
        self.ctx, self.keys, self.rx = ctx, left_out_keys, left_out_rx

    def __call__(self, v, path, left):
        if isinstance(v, dict):
            out = {}
            for k, x in v.items():
                p = f"{path}.{k}" if path else k
                marker = self.keys.get(k)
                if marker is None and self.rx is not None and self.rx.search(k):
                    marker = "[left out by the presenter: this key may hold a secret; not shown, not followed]"
                if marker is not None:
                    out[k] = marker
                    left.append(p)
                elif isinstance(x, list) and any(self.ctx.names_excluded(i) for i in x):
                    out[k] = "[left out by the presenter: this list names excluded paths; not shown, not followed]"
                    left.append(p)
                elif self.ctx.names_excluded(x):
                    out[k] = "[left out by the presenter: names an excluded path; not followed]"
                    left.append(p)
                else:
                    out[k] = self(x, p, left)
            return out
        if isinstance(v, list):
            return [self(x, f"{path}[{i}]", left) for i, x in enumerate(v)]
        return v


def file_entry(ctx: Context, prof, stage, label, p, key, missing_note=None):
    """One raw file of a stage, as the page folds it: its text, scrubbed, or why it is absent."""
    who, what = prof.who(key)
    e = {"stage": stage, "label": label, "who": who, "what": what, "path": str(p) if p else "", "present": False}
    if p is None:
        e["absent"] = missing_note or "not recorded"
        return e
    if ctx.excluded_file(p):
        e["absent"] = "omitted: an excluded file, not opened"
        return e
    if not p.is_file():
        e["absent"] = "not in this trace's folder" + (f" ({stage} is optional)" if stage in ctx.optional else "")
        return e
    text = p.read_text(encoding="utf-8", errors="replace")
    left = []
    if p.suffix == ".json":
        text = json.dumps(prof.scrub(json.loads(text), "", left), indent=2, ensure_ascii=False)
        e["format"] = "json"
    elif p.suffix == ".jsonl":
        lines = [ln for ln in text.splitlines() if ln.strip()]
        text = "\n\n".join(f"// line {i} of {len(lines)}\n" + json.dumps(prof.scrub(json.loads(ln), f"line{i}", left), indent=2, ensure_ascii=False)
                           for i, ln in enumerate(lines, 1))
        e["format"] = "jsonl"
    else:
        e["format"] = "text"
    e.update(present=True, text=text, left_out=left, lines=text.count("\n") + 1, bytes=p.stat().st_size)
    return e


def host_tags(ctx: Context, folder: Path):
    out = []
    for spec in ctx.trace.get("tags_at", []):
        name, _, key = spec.partition(":")
        f = folder / name
        v = None
        if f.is_file() and not ctx.excluded_file(f):
            v = load_json(f)
            for k in key.split("."):
                v = v.get(k) if isinstance(v, dict) else None
        out.append({"field": spec, "value": "<absent>" if v is None else (json.dumps(v, sort_keys=True) if isinstance(v, (dict, list)) else str(v))})
    return out


def status_text(ctx: Context, row: dict) -> str:
    """What the trace's version status means for its counts (AC-T3, DR-3). Facts only."""
    pin = ctx.B.get("pin", {})
    if row.get("version_status") == "clean":
        label = ctx.versions.get(row.get("version", ""), "")
        where = ctx.rel(ctx.authored_home / "prompt-versions.md")
        named = f" (\"{label}\" in {where})" if label else f" (no label in {where} yet)"
        pinned_group = f"{pin.get('agent')}|{pin.get('model')}|{pin.get('version')}"
        if row.get("group") == pinned_group:
            tail = " This is the pinned group: its counts can serve as a before or after count."
        else:
            tail = (f" This is not the pinned group (version {pin.get('version')}); it is a clean group of its own, "
                    "and its counts compare with another clean group of the same agent and model (DR-3).")
        return (f"Version clean: the host stamped commit {row.get('commit', '')[:7]} with dirty = false, and eval_ledger.py version id gives "
                f"{row.get('version', '')}{named}.{tail}")
    stamp = os.path.commonprefix([pin.get("commit_at", ""), pin.get("dirty_at", "")]).rstrip(".")
    where = stamp if ":" in stamp else f"{pin.get('commit_at', '')}, {pin.get('dirty_at', '')}"
    return (f"Version uncertain: this trace has no host commit stamp with a dirty flag ({where}), so nobody can say which prompt it ran. "
            "It is read and noted like any other trace, sits in its own group, and is never used as a before or after count.")


# ---------------------------------------------------------------- authored scripts (Python)

STD_STEP_KEYS = ["name", "phase", "kind", "authored_rung", "id", "text", "structural", "timeout"]
HIDDEN_STEP_KEYS = {"offset", "id_type", "text_type"}      # in the raw STEPS part, not in the table
RESULT_RE = re.compile(r"""(return|=|==|!=|in)\s*[\(\[]?\s*["'](pass|fail|amber)["']|outcome_of\(""")


def is_steps(node):
    return isinstance(node, (ast.Assign, ast.AnnAssign)) and any(
        getattr(t, "id", None) == "STEPS" for t in (node.targets if isinstance(node, ast.Assign) else [node.target]))


def module_consts(tree):
    out = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                out[n.targets[0].id] = ast.literal_eval(n.value)
            except Exception:
                pass
    return out


def lit(node, consts):
    """A literal's value; any other expression is shown as its source in angle quotes (and a constant's value)."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Dict):
        return {fmt(lit(k, consts)): lit(v, consts) for k, v in zip(node.keys, node.values)}
    if isinstance(node, (ast.List, ast.Tuple)):
        return [lit(x, consts) for x in node.elts]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
        return -node.operand.value
    if isinstance(node, ast.Name) and node.id in consts and not isinstance(consts[node.id], (dict, list)):
        return f"⟨{node.id}⟩ = {fmt(consts[node.id])}"
    return f"⟨{ast.unparse(node)}⟩"


def steps_table(tree):
    """A table of the script's top-level STEPS list, or None when it declares none."""
    consts = module_consts(tree)
    node = next((n for n in tree.body if is_steps(n)), None)
    if node is None:
        return None
    steps = lit(node.value, consts)
    rows = []
    for i, s in enumerate(steps if isinstance(steps, list) else [], 1):
        if not isinstance(s, dict):
            rows.append([str(i), fmt(s), "", "", "", "", "", ""])
            continue
        target = "\n".join(f"{k}: {fmt(s[k])}" for k in ("id", "text", "structural") if s.get(k) is not None)
        other = "\n".join(f"{k}: {fmt(v)}" for k, v in s.items() if k not in STD_STEP_KEYS and k not in HIDDEN_STEP_KEYS and v is not None)
        rows.append([str(i), fmt(s.get("name")), fmt(s.get("phase")), fmt(s.get("kind")), fmt(s.get("authored_rung")),
                     target, other, fmt(s.get("timeout"))])
    return {"type": "table", "title": f"The steps the script declares (STEPS, lines {node.lineno}–{node.end_lineno})",
            "who": "agent",
            "note": "One row per entry of the STEPS list, values copied from the script. An expression that is not a plain value is shown as its source in ⟨ ⟩ (with the constant's value when it is one). offset, id_type and text_type are left to the raw STEPS part below.",
            "cols": ["#", "name", "phase", "kind", "authored rung", "how it finds the element", "other fields", "timeout"],
            "rows": rows}


def extra_step_defs(tree):
    """Dict literals with both "name" and "kind" keys outside STEPS: step definitions made elsewhere."""
    steps_node = next((n for n in tree.body if is_steps(n)), None)
    inside = set()
    if steps_node is not None:
        inside = {id(x) for x in ast.walk(steps_node)}
    lines = []
    for x in ast.walk(tree):
        if isinstance(x, ast.Dict) and id(x) not in inside:
            keys = {k.value for k in x.keys if isinstance(k, ast.Constant)}
            if {"name", "kind"} <= keys:
                lines.append(x.lineno)
    return sorted(set(lines))


def script_view(path: Path, fp_counts, name_counts, vid, who="agent"):
    src = path.read_text(encoding="utf-8")
    lines = src.splitlines()
    tree = ast.parse(src)
    result_lines = [i for i, ln in enumerate(lines, 1) if RESULT_RE.search(ln)]
    extra = extra_step_defs(tree)
    marked = sorted(set(result_lines) | set(extra))
    groups, cur = [], 1
    for node in tree.body:
        a = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
        kind = "def" if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else ("steps" if is_steps(node) else "mod")
        if groups and kind == "mod" and groups[-1]["kind"] == "mod":
            groups[-1]["b"] = node.end_lineno
        else:
            groups.append({"kind": kind, "node": node, "a": cur, "b": node.end_lineno, "start": a})
        cur = node.end_lineno + 1
    if groups and cur <= len(lines):
        groups[-1]["b"] = len(lines)
    parts = []
    for g in groups:
        a, b, node = g["a"], g["b"], g["node"]
        if g["kind"] == "def":
            word = "class" if isinstance(node, ast.ClassDef) else "def"
            label = f"{word} {node.name}"
            same = fp_counts[(node.name, ast.dump(node))] - 1
            named = name_counts[node.name] - 1
            if same > 0:
                tag = f"same code in {same} other script{'s' if same != 1 else ''} of this set"
            elif named > 0:
                tag = f"differs from the function of the same name in {named} other script{'s' if named != 1 else ''}"
            else:
                tag = "no other script in this set has a function of this name"
        elif g["kind"] == "steps":
            label, tag = "STEPS = [...]", "shown as the table above"
        else:
            label, tag = "top-level statements", ""
        hl = [m for m in marked if a <= m <= b]
        why = []
        if any(a <= m <= b for m in result_lines):
            why.append("has a result value ('pass', 'fail', 'amber') or an outcome_of call")
        if any(a <= m <= b for m in extra):
            why.append("defines a step outside STEPS")
        parts.append({"a": a, "b": b, "label": label, "tag": tag, "open": bool(hl), "hl": hl, "why": "; ".join(why),
                      "text": "\n".join(lines[a - 1:b])})
    return {"type": "code", "id": vid, "title": f"{path.name}, in parts, in file order", "who": who,
            "path": str(path), "lines": len(lines), "bytes": path.stat().st_size, "parts": parts,
            "note": (f"All {len(lines)} lines of the script, cut at each top-level function. Nothing is removed: a folded part opens with a click. "
                     "Open from the start, with the marked lines highlighted: the parts that hold a result value ('pass', 'fail', 'amber') or an outcome_of call, "
                     "and any step defined outside STEPS. A long part opens on the lines around each mark. The tag on each part comes from comparing its code "
                     "with the other scripts in this set; it says nothing about whether the code is right.")}, lines


def field_lines(script_lines, key):
    if not script_lines:
        return []
    pat = re.compile(r"""["']%s["']""" % re.escape(key))
    return [i for i, ln in enumerate(script_lines, 1) if pat.search(ln)]


def script_output(ctx: Context):
    """The (stage, 'file:json.path') output that names the authored script, or None."""
    for st in ctx.stages:
        for o in ctx.outputs[st]:
            if ":" in o:
                return st, o
    return None


def script_of(ctx: Context, folder: Path):
    """The file a trace's 'file:json.path' output names, or None. A field naming an excluded path is never followed."""
    so = script_output(ctx)
    if not so:
        return None
    name, _, key = so[1].partition(":")
    f = folder / name
    if not f.is_file() or ctx.excluded_file(f):
        return None
    sp = at_path(load_json(f), key)
    if not isinstance(sp, str) or not sp or ctx.names_excluded(sp):
        return None
    return Path(sp) if sp.startswith("/") else folder / sp


# ---------------------------------------------------------------- the data block

def build_data(ctx: Context, prof, built_by: str = BUILT_BY, frames_dir: Path | None = None) -> dict:
    by_id = {r["trace_id"]: r for r in ctx.rows}
    scripts = {r["trace_id"]: script_of(ctx, ctx.folders[r["trace_id"]]) for r in ctx.rows}
    # compare function code across the distinct script files of the set
    fp_counts, name_counts = defaultdict(int), defaultdict(int)
    for path in sorted({str(p.resolve()) for p in scripts.values() if p and p.is_file() and not ctx.excluded_file(p)}):
        try:
            tree = ast.parse(Path(path).read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        fns = [x for x in tree.body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        for key in {(x.name, ast.dump(x)) for x in fns}:
            fp_counts[key] += 1
        for name in {x.name for x in fns}:
            name_counts[name] += 1
    so = script_output(ctx)
    traces = []
    for n, r in enumerate(ctx.rows, 1):
        folder = ctx.folders[r["trace_id"]]
        notes, raw = [], {s: [] for s in ctx.stages}
        script_path = scripts[r["trace_id"]]
        for st in ctx.stages:
            for o in ctx.outputs[st]:
                if ":" in o:
                    name, _, key = o.partition(":")
                    if script_path is None:
                        f = folder / name
                        meta = load_json(f) if f.is_file() and not ctx.excluded_file(f) else {}
                        value = at_path(meta, key) if isinstance(meta, dict) else None
                        raw[st].append(file_entry(ctx, prof, st, f"the file named by {o}", None, "script",
                                                  f"{name} has no {key} (value: {json.dumps(value)})"))
                        continue
                    if script_path.parent.resolve() != folder.resolve():
                        own = folder / script_path.name
                        other = script_path.parent.name
                        other_order = by_id.get(other, {}).get("order")
                        msg = (f"{o} names {script_path}, a file in another trace's folder ({other}"
                               + (f", #{other_order} in this reading order" if other_order else "") + "). That is the file shown here.")
                        if own.is_file() and script_path.is_file():
                            msg += (f" This trace's own folder also holds a {script_path.name} ({own}), not shown here; its bytes are "
                                    + ("identical to" if sha(own) == sha(script_path) else "different from") + " the file shown.")
                        notes.append(msg)
                else:
                    raw[st].append(file_entry(ctx, prof, st, o, folder / o, o))
        notes.extend(prof.recording_notes(ctx, folder))
        views = prof.stage_views(ctx, folder, script_path, fp_counts, name_counts, n, frames_dir, so)
        stages = {s: {"views": views.get(s, []), "raw": raw[s]} for s in ctx.stages}
        traces.append({
            "n": n, "order": int(r["order"]), "trace_id": r["trace_id"], "agent": r.get("agent", ""), "model": r.get("model", ""),
            "group": r.get("group", ""), "version_status": r.get("version_status", ""), "version": r.get("version", ""),
            "commit": r.get("commit", ""), "folder": str(folder), "status_text": status_text(ctx, r),
            "recording_notes": notes,
            "query": file_entry(ctx, prof, "query", Path(r["query"]).name, ctx.path(r["query"]), "query") if r.get("query")
            else file_entry(ctx, prof, "query", "the query", None, "query", "sample.csv names no query file"),
            "stages": stages, "host_tags": host_tags(ctx, folder),
        })
    groups = {}
    for t in traces:
        groups[t["group"]] = groups.get(t["group"], 0) + 1
    return {
        "set": ctx.set_name, "round": ctx.round, "layout": 2, "built": date.today().isoformat(), "built_by": built_by,
        "sample_sha256": hashlib.sha256(ctx.sample_bytes).hexdigest(),
        "agent_under_test": ctx.top.get("agent_under_test", ""),
        "stages": ctx.stages, "optional": ctx.optional, "fails_when": dict(ctx.chain.get("fails_when", {})),
        "outputs": ctx.chain.get("outputs", {}),
        "host_terms": ctx.B.get("host_terms", {}), "pin": ctx.B.get("pin", {}), "groups": groups,
        "labelers": ctx.top.get("labelers", []),
        "traces": traces,
    }


def data_block(data: dict) -> str:
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\u0021--")
    return '<script id="data" type="application/json">' + blob + "</script>"


# ---------------------------------------------------------------- repeats: one fingerprint per script part

def part_fingerprint(part):
    """The page's notion of "same code": a def or class by its name and ast.dump, other code by ast.dump."""
    if part["label"].startswith("STEPS"):
        return None
    try:
        tree = ast.parse(part["text"])
    except SyntaxError:
        return None
    defs = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    if part["label"].startswith(("def ", "class ")) and defs:
        key = ("def", defs[-1].name, ast.dump(defs[-1]))
    else:
        key = ("mod", ast.dump(tree))
    return hashlib.sha1(repr(key).encode("utf-8")).hexdigest()[:12]


def repeats_block(data: dict) -> str:
    out = {}
    for t in data["traces"]:
        for st in data["stages"]:
            for v in t["stages"][st]["views"]:
                if v["type"] == "code":
                    out[t["trace_id"]] = [part_fingerprint(p) for p in v["parts"]]
    return '<script id="repeats" type="application/json">' + json.dumps(out, separators=(",", ":")) + "</script>"


# ---------------------------------------------------------------- the walkthrough layer

BANNED = ("root_cause", "what_happened", "your_call", "headline", "Worked", "FAILED")


def walkthrough_block(walk: dict) -> str:
    blob = json.dumps(walk, separators=(",", ":"))
    for banned in BANNED:
        if banned in blob:
            raise SetupError(f"the walkthrough layer holds {banned!r}, a statement about a trace; refusing to build")
    return f'<script id="walkthrough" type="application/json">{blob}</script>'


def profile_block(prof, data: dict) -> str:
    """What the page needs from the host profile: the stage names, each stage's one-line role, and the helper text."""
    blob = json.dumps(prof.page_profile(data), ensure_ascii=False).replace("</", "<\\/")
    return f'<script id="profile" type="application/json">{blob}</script>'
