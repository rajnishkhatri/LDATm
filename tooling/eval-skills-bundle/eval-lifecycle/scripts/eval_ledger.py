#!/usr/bin/env python3
"""eval_ledger.py: the validator and counter of the eval-* skill family (waves 1 and 2a).

Subcommands:

  check          hold the ledger (schema 1 or 2), the version list and the
                 evidence, the wave-2a files included, to
                 references/ledger.schema.md; exit 1 when any FAIL fires
  report         print counts per failure and group, the stage tally, the stop
                 rule, the recounts and the wave-2a rows; --write refreshes the
                 generated block in failure-list.md, the only write this script
                 ever makes
  version id     the content id over version_files at one commit
  version diff   the files and lines that changed within version_files between
                 two commits
  measure ...    labels, split, plan, rates, stability, correct: the wave-2a
                 numbers, computed by the calculator core scripts/eval_measure.py,
                 which this script loads by its path; they refuse what the
                 keystone forbids (ADR 0002) and write nothing
  selftest       build fixtures in a temporary folder and prove every rule fires,
                 the core's fixtures and known answers included

Binding: --binding PATH, else .eval/binding.toml found by walking up from
--root (default: the current directory). The folder that holds .eval/ is the
workspace; relative paths in the binding resolve against it.

Exit codes: 0 sound (WARN lines allowed); 1 a FAIL rule fired; 2 the binding is
missing, malformed or incomplete, or a pattern scope is wrong (AC-D2). Problem
lines start with WARN or FAIL. The script runs no command taken from the
binding; its only external command is `git ls-tree` and `git diff` in
agent_repo (selftest also builds a throwaway repository in its own temporary
folder). Standard library only, Python 3.11 or later.

Honest limit: provenance is checked as recorded. The script cannot tell who
typed a value.
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import copy
import csv
import datetime as dt
import fnmatch
import glob
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

NONE = "<none>"
PENDING = "PENDING HUMAN"
MARK_BEGIN = "<!-- eval_ledger:report:begin -->"
MARK_END = "<!-- eval_ledger:report:end -->"
DEFAULT_EXCLUDE = (
    ".env", ".env.*", "*.env", "*.token", "*.pem", "*.key", "*.p12",
    "id_rsa*", "id_ed25519*", "*secret*", "*credential*",
)
SHAPES = {"single", "chat", "retrieval", "tools", "multimodal"}
WAVE1_STATES = ("observed", "named", "classified", "fixed", "retired")
WAVE2A_STATES = ("rubric agreed", "labeled", "split", "tuned", "frozen")  # schema 2 (AC-L11)
RESERVED_STATES = ("gated", "monitored")  # wave 3
STATES = WAVE1_STATES + WAVE2A_STATES
COUNTED_STATES = ("named", "classified", "fixed") + WAVE2A_STATES  # AC-L17
LEDGER_SCHEMAS = ("1", "2")
CLASSES = ("", "specification", "generalization")
ROW_KEYS = {
    "id", "name", "definition", "examples", "state", "class", "priority",
    "priority_reason", "retired_into", "retired_reason", "fix", "drafted_by", "history",
}
HIST_KEYS = {"at", "event", "to", "by", "why"}
# event -> (states it may leave, state it enters); None means "the first event"
STATE_EVENTS = {
    "named": ({"observed"}, "named"),
    "classified": ({"named"}, "classified"),
    "fixed": ({"classified"}, "fixed"),
    "reopened": ({"fixed"}, "classified"),
    "retired": ({"observed", "named", "classified", *WAVE2A_STATES}, "retired"),
    # schema 2 (AC-L12)
    "rubric_agreed": ({"classified"}, "rubric agreed"),
    "labeled": ({"rubric agreed"}, "labeled"),
    "piles_split": ({"labeled"}, "split"),
    "tuned": ({"split"}, "tuned"),
    "frozen": ({"tuned"}, "frozen"),
    "unfrozen": ({"frozen"}, "tuned"),
    "untuned": ({"tuned"}, "split"),
    "unsplit": ({"split"}, "labeled"),
    "reclassified": (set(WAVE2A_STATES), "classified"),
}
SAME_STATE_EVENTS = {"renamed", "redefined", "examples", "prioritized", "resorted", "merged", "split",
                     "rubric_revised", "piles_amended"}
WAVE2A_EVENTS = {"rubric_agreed", "labeled", "piles_split", "tuned", "frozen", "unfrozen", "untuned", "unsplit",
                 "reclassified", "rubric_revised", "piles_amended"}
VERSION_KEYS = {"id", "label", "commits", "previous", "changed", "drafted_by", "confirmed_by"}
SET_KEYS = {"set", "created_at", "seed", "approved_by", "pin", "round"}
RECOUNT_KEYS = {"failure", "fix_approved_by", "decision", "decided_by", "before", "after"}
GROUP_KEYS = {"set", "agent", "model", "version", "commit", "traces"}
SAMPLE_HEADER = [
    "trace_id", "order", "included", "exclude_reason", "agent", "model", "commit",
    "version", "version_status", "group", "host_tags", "query",
]
NOTES_HEADER = [
    "trace_id", "round", "reader_label", "note", "second_note",
    "first_bad_stage", "last_good_stage", "author", "at",
]
LABELS_HEADER = ["trace_id", "round", "failure_id", "present", "author", "checked_by"]
NOTE_PERSON_FIELDS = ("reader_label", "note", "second_note", "first_bad_stage", "last_good_stage")
STOP_FAILS = 20  # DR-2: at least 20 reader-fail traces, and a round with no new failure type



class _Self:
    """This module as the calculator core sees it: names resolve at call time, so the order of
    definitions below does not matter, and no sys.modules entry is needed under python3 -I."""

    def __getattr__(self, name):
        try:
            return globals()[name]
        except KeyError:
            raise AttributeError(name) from None


def _load_core():
    """The calculator core, scripts/eval_measure.py beside this file, loaded by its path (ADR 0002)."""
    path = Path(__file__).resolve().with_name("eval_measure.py")
    if not path.is_file():
        raise SystemExit(f"eval_ledger: the calculator core {path} is missing; it ships beside this script (ADR 0002)")
    spec = importlib.util.spec_from_file_location("eval_measure", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.bind(_Self())
    return module


CORE = _load_core()

ID_RE = re.compile(r"^F(\d{2,})$")
VERSION_RE = re.compile(r"^[0-9a-f]{12}$")
AT_RE = re.compile(r"^(?P<file>[^:\s][^:]*):(?P<path>[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)$")
HUMAN_RE = re.compile(r"^human:[A-Za-z0-9._-]+$")
MODEL_RE = re.compile(r"^model:\S+$")
REF_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._/~^@{}-]{0,255}$")


# ======================================================================
# The binding (AC-B2, AC-B6, AC-B7, AC-V1)
# ======================================================================

class BindingError(Exception):
    """The binding is missing, malformed or incomplete, or a pattern scope is wrong (exit 2)."""


class GitError(Exception):
    """git ls-tree or git diff failed, for example on a commit that does not exist."""


_TABLE_KEYS = {
    "binding": {
        "methodology_source", "agent_under_test", "agent_shape", "trace_source", "trace_export",
        "agent_runner", "runner_cost", "agent_repo", "prompt_files", "version_files", "authored_home",
        "evidence_home", "evidence_in_git", "labelers", "adr_home", "breadth_read_tool", "judge_model",
        "judge_runner", "judge_cost", "embedding_model", "ci_gate", "monitor_surface",
    },
    "pin": {"agent", "model", "version", "agent_at", "model_at", "commit_at", "dirty_at"},
    "trace": {"query_at", "finished_when", "tags_at", "exclude"},
    "chain": {"stages", "optional", "outputs", "fails_when"},
}


class Binding:
    """The parsed .eval/binding.toml. Every problem raises BindingError, which exits 2."""

    def __init__(self, path, workspace, data):
        self.path, self.ws = path, workspace
        unknown = sorted(set(data) - {"binding", "pin", "trace", "chain", "host_terms"})
        if unknown:
            self._bad(f"[{unknown[0]}]", "unknown table")
        for table in ("binding", "pin", "trace"):
            if not isinstance(data.get(table), dict):
                self._bad(f"[{table}]", "required table is missing (see binding.schema.md)")
        for table, allowed in _TABLE_KEYS.items():
            if isinstance(data.get(table), dict):
                extra = sorted(set(data[table]) - allowed)
                if extra:
                    self._bad(self._name(table, extra[0]), "unknown key; is it a typo? (see binding.schema.md)")
        b, pin, tr = data["binding"], data["pin"], data["trace"]

        self.agent_under_test = self._str("binding", b, "agent_under_test", allow_none=False)
        self.trace_source = self._str("binding", b, "trace_source", allow_none=False)
        self.agent_runner = self._str("binding", b, "agent_runner")
        self.agent_repo_raw = self._str("binding", b, "agent_repo")
        self.authored_home_raw = self._str("binding", b, "authored_home", allow_none=False)
        self.evidence_home_raw = self._str("binding", b, "evidence_home", allow_none=False)
        for key in ("methodology_source", "runner_cost", "adr_home", "breadth_read_tool",
                    "trace_export", "ci_gate", "monitor_surface", "embedding_model"):
            self._str("binding", b, key, required=False)
        # Wave 2a (AC-B12): the judge keys are live; each is <none> until the person confirms it.
        self.judge_model = self._str("binding", b, "judge_model", required=False)
        self.judge_runner = self._str("binding", b, "judge_runner", required=False)
        self.judge_cost = self._str("binding", b, "judge_cost", required=False)
        shapes = self._str_list("binding", b, "agent_shape", nonempty=True)
        odd = [s for s in shapes if s not in SHAPES]
        if odd:
            self._bad("agent_shape", f"unknown shape {odd[0]!r}; use {', '.join(sorted(SHAPES))}")
        self.labelers = self._str_list("binding", b, "labelers", nonempty=True)
        for lab in self.labelers:
            if not HUMAN_RE.match(lab):
                self._bad("labelers", f"{lab!r} is not human:<id>")
        self.labeler_set = set(self.labelers)
        self.evidence_in_git = b.get("evidence_in_git", False)
        if not isinstance(self.evidence_in_git, bool):
            self._bad("evidence_in_git", "must be true or false")
        has_repo = self.agent_repo_raw != NONE
        self.prompt_files = self._str_list("binding", b, "prompt_files", required=has_repo, nonempty=has_repo)
        self.version_files = self._str_list("binding", b, "version_files", required=has_repo, nonempty=has_repo)

        self.pin_agent = self._str("pin", pin, "agent", allow_none=False)
        self.pin_model = self._str("pin", pin, "model", allow_none=False)
        self.pin_version = self._str("pin", pin, "version")
        if self.pin_version != NONE and not VERSION_RE.match(self.pin_version):
            self._bad("pin.version", "must be a 12-hex id from `eval_ledger.py version id`, "
                                     f"or <none> until it is computed; got {self.pin_version!r}")
        self.agent_at = self._at("pin", pin, "agent_at")
        self.model_at = self._at("pin", pin, "model_at")
        self.commit_at = self._at("pin", pin, "commit_at", allow_none=True)
        self.dirty_at = self._at("pin", pin, "dirty_at", allow_none=True)

        self.query_at = self._at("trace", tr, "query_at")
        self.finished_when = self._str("trace", tr, "finished_when", allow_none=False)
        fw = Path(self.finished_when)
        if fw.is_absolute() or ".." in fw.parts:
            self._bad("trace.finished_when", "must be a file name inside the trace folder")
        tags = tr.get("tags_at", [])
        if not isinstance(tags, list):
            self._bad("trace.tags_at", "must be a list of file:json.path values")
        for tag in tags:
            self._check_at("trace.tags_at", tag)
        self.tags_at = tags
        self.exclude = DEFAULT_EXCLUDE + tuple(self._str_list("trace", tr, "exclude", required=False))

        self.chain = None
        ch = data.get("chain")
        if ch is not None:
            if not isinstance(ch, dict):
                self._bad("[chain]", "must be a table")
            stages = self._str_list("chain", ch, "stages", nonempty=True)
            if len(set(stages)) != len(stages):
                self._bad("chain.stages", "names a stage twice")
            optional = self._str_list("chain", ch, "optional", required=False)
            if set(optional) - set(stages):
                self._bad("chain.optional", f"{sorted(set(optional) - set(stages))[0]!r} is not in chain.stages")
            outputs = ch.get("outputs")
            if (not isinstance(outputs, dict) or set(outputs) != set(stages)
                    or not all(isinstance(v, list) and all(isinstance(x, str) and x for x in v)
                               for v in outputs.values())):
                self._bad("chain.outputs", "needs one list of output files for each stage")
            fails = ch.get("fails_when")
            if (not isinstance(fails, dict) or set(fails) != set(stages)
                    or not all(isinstance(v, str) and v.strip() and "\n" not in v for v in fails.values())):
                self._bad("chain.fails_when", "needs one line for each stage, confirmed by the person (AC-C4)")
            self.chain = {"stages": stages, "optional": optional, "outputs": outputs, "fails_when": fails}

        self.host_terms = data.get("host_terms", {})
        if not isinstance(self.host_terms, dict) or not all(isinstance(v, str) for v in self.host_terms.values()):
            self._bad("[host_terms]", "must map each word to its host meaning")

    def _bad(self, key, problem):
        raise BindingError(f"{self.path}: {key}: {problem}")

    @staticmethod
    def _name(table, key):
        return key if table == "binding" else f"{table}.{key}"

    def _str(self, table, data, key, required=True, allow_none=True):
        if key not in data:
            if required:
                self._bad(self._name(table, key), "required key is missing (see binding.schema.md)")
            return NONE
        value = data[key]
        if not isinstance(value, str) or not value.strip():
            self._bad(self._name(table, key), f"must be a non-empty string, got {value!r}")
        if value == NONE and not allow_none:
            self._bad(self._name(table, key), "cannot be <none>")
        return value

    def _str_list(self, table, data, key, required=True, nonempty=False):
        if key not in data:
            if required:
                self._bad(self._name(table, key), "required key is missing (see binding.schema.md)")
            return []
        value = data[key]
        if not isinstance(value, list) or not all(isinstance(x, str) and x for x in value):
            self._bad(self._name(table, key), f"must be a list of strings (did you forget the brackets?), got {value!r}")
        if nonempty and not value:
            self._bad(self._name(table, key), "needs at least one entry")
        return value

    def _check_at(self, name, value):
        m = AT_RE.match(value) if isinstance(value, str) else None
        if not m or Path(m.group("file")).is_absolute() or ".." in Path(m.group("file")).parts:
            self._bad(name, "must be file:json.path inside the trace folder, such as "
                            f"verdict.json:provenance.agent; got {value!r}")

    def _at(self, table, data, key, allow_none=False):
        if key not in data:
            self._bad(self._name(table, key), "required key is missing (see binding.schema.md)")
        value = data[key]
        if allow_none and value == NONE:
            return NONE
        self._check_at(self._name(table, key), value)
        return value

    def resolve(self, value):
        p = Path(value).expanduser()
        return p if p.is_absolute() else self.ws / p

    @property
    def authored_home(self):
        return self.resolve(self.authored_home_raw)

    @property
    def evidence_home(self):
        return self.resolve(self.evidence_home_raw)

    def repo_ok(self):
        return self.agent_repo_raw != NONE and (self.resolve(self.agent_repo_raw) / ".git").exists()

    def trace_folders(self):
        pattern = os.path.expanduser(self.trace_source)
        if not os.path.isabs(pattern):
            pattern = str(self.ws / pattern)
        return {Path(p).name: Path(p) for p in sorted(glob.glob(pattern)) if os.path.isdir(p)}

    def excluded(self, rel):
        for pattern in self.exclude:
            if fnmatch.fnmatchcase(rel.name, pattern) or fnmatch.fnmatchcase(rel.as_posix(), pattern):
                return pattern
        return None

    def is_person(self, value):
        return isinstance(value, str) and value in self.labeler_set


def load_binding(explicit, root):
    root = Path(root).expanduser().resolve()
    if explicit:
        path = Path(explicit).expanduser()
        path = (path if path.is_absolute() else Path.cwd() / path).resolve()
        if not path.is_file():
            raise BindingError(f"binding file does not exist: {path}")
        workspace = path.parent.parent if path.parent.name == ".eval" else root
    else:
        path = workspace = None
        for folder in (root, *root.parents):
            if (folder / ".eval" / "binding.toml").is_file():
                path, workspace = folder / ".eval" / "binding.toml", folder
                break
        if path is None:
            raise BindingError(f"no .eval/binding.toml in {root} or any parent: run the eval-lifecycle router's "
                               "first run (FIRST_RUN.md). Refusing to work on a guessed binding.")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise BindingError(f"{path}: malformed TOML: {exc}") from exc
    return Binding(path, workspace, data)


# ======================================================================
# Reading files
# ======================================================================

class Findings:
    def __init__(self):
        self.warns, self.fails = [], []

    def warn(self, msg):
        self.warns.append(msg)

    def fail(self, msg):
        self.fails.append(msg)


_FM_RE = re.compile(r"\A---\n(.*?)\n---[ \t]*(?:\n|\Z)", re.S)


def read_concept(path):
    """(the frontmatter as a flat dict of text values, or None; the whole text)."""
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = _FM_RE.match(text)
    if not m:
        return None, text
    fm = {}
    for line in m.group(1).split("\n"):
        mm = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*?)\s*$", line)
        if mm:
            value = mm.group(2)
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            fm[mm.group(1)] = value
    return fm, text


def toml_blocks(text):
    """The bodies of the fenced ```toml blocks in a Markdown text."""
    blocks, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        m = re.match(r"^ {0,3}(`{3,}|~{3,})[ \t]*([^\s`]*)", lines[i])
        if not m:
            i += 1
            continue
        fence, info = m.group(1), m.group(2).lower()
        close = re.compile(r"^ {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}[ \t]*$")
        j, body = i + 1, []
        while j < len(lines) and not close.match(lines[j]):
            body.append(lines[j])
            j += 1
        if info == "toml":
            blocks.append("\n".join(body))
        i = j + 1
    return blocks


def read_csv(path, header, where, F):
    rows = list(csv.reader(io.StringIO(path.read_text(encoding="utf-8").replace("\r\n", "\n"))))
    if not rows or rows[0] != header:
        F.fail(f"{where}: the header must be {','.join(header)}; got {','.join(rows[0]) if rows else 'nothing'}")
        return []
    out = []
    for n, r in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in r):
            continue
        if len(r) != len(header):
            F.fail(f"{where} line {n}: {len(r)} fields, expected {len(header)}")
            continue
        d = dict(zip(header, r))
        d["_line"] = n
        out.append(d)
    return out


def is_date(value):
    if isinstance(value, (dt.date, dt.datetime)):
        return True
    if isinstance(value, str):
        for parse in (dt.date.fromisoformat, dt.datetime.fromisoformat):
            try:
                parse(value)
                return True
            except ValueError:
                pass
    return False


def is_count_text(value):
    return isinstance(value, str) and value.isdigit() and int(value) >= 1


def author_problem(value, b, model=True, pending=False, empty=False):
    """None when value is an acceptable author here, else what is wrong with it (AC-G5, AC-G6)."""
    if value is None or value == "":
        return None if empty else "is empty"
    if not isinstance(value, str):
        return f"{value!r} is not human:<id> or model:<id>"
    if value == PENDING:
        return None if pending else "is PENDING HUMAN"
    if HUMAN_RE.match(value):
        return None if value in b.labeler_set else f"{value} is not listed in labelers"
    if MODEL_RE.match(value):
        return None if model else f"is {value}, but a person must write it"
    return f"{value!r} is not human:<id> or model:<id>"


def git_root_above(path):
    path = Path(os.path.abspath(path))
    for folder in (path, *path.parents):
        if (folder / ".git").exists():
            return folder
    return None


# ======================================================================
# The ledger and the version list (AC-L, AC-D5)
# ======================================================================

def load_ledger(b, F):
    path = b.authored_home / "failure-list.md"
    led = {"path": path, "rows": [], "ok": False, "text": "", "schema": "1"}
    if not path.is_file():
        F.fail(f"{path}: failure-list.md is missing (AC-L4); the first run creates it")
        return led
    fm, text = read_concept(path)
    led["text"] = text
    if fm is None or fm.get("type") != "failure-taxonomy":
        F.fail(f"{path.name}: frontmatter must have type: failure-taxonomy (AC-L4)")
    schema = (fm or {}).get("ledger_schema")
    if schema not in LEDGER_SCHEMAS:
        F.fail(f"{path.name}: frontmatter must have ledger_schema: 1 or ledger_schema: 2, got "
               f"{schema if schema is not None else 'nothing'!r} (AC-L4, AC-L10)")
    else:
        led["schema"] = schema
    blocks = toml_blocks(text)
    if len(blocks) != 1:
        F.fail(f"{path.name}: must hold exactly one fenced toml block of [[failure]] rows; found {len(blocks)} (AC-L4)")
        return led
    try:
        data = tomllib.loads(blocks[0])
    except tomllib.TOMLDecodeError as exc:
        F.fail(f"{path.name}: the toml block does not parse: {exc}")
        return led
    if set(data) - {"failure"}:
        F.fail(f"{path.name}: the toml block may hold only [[failure]] rows; found {', '.join(sorted(set(data) - {'failure'}))}")
    rows = data.get("failure", [])
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        F.fail(f"{path.name}: [[failure]] rows must be tables")
        return led
    led["rows"], led["ok"] = rows, True
    return led


def check_rows(b, rows, F, schema="1"):
    ids = []
    for i, row in enumerate(rows, 1):
        rid = row.get("id")
        m = ID_RE.match(rid) if isinstance(rid, str) else None
        if not m or rid != f"F{int(m.group(1)):02d}":
            F.fail(f"ledger row {i}: id must be F01, F02, ...; got {rid!r}")
            continue
        ids.append(rid)
        tag = f"ledger {rid}"
        unknown = sorted(set(row) - ROW_KEYS)
        if unknown:
            F.fail(f"{tag}: unknown field {', '.join(unknown)}; counts and rates are never typed into the ledger "
                   "(AC-L7), and a new field needs a ledger_schema bump")
        state = row.get("state")
        if state in RESERVED_STATES:
            F.fail(f"{tag}: state {state!r} is reserved for wave 3 (gated, monitored); no wave-2a skill writes it")
            continue
        if state in WAVE2A_STATES and schema != "2":
            F.fail(f"{tag}: state {state!r} is not a wave-1 state, and this ledger is ledger_schema: 1; eval-align "
                   "raises it to ledger_schema: 2 before the first wave-2a write (AC-L10)")
            continue
        if state not in STATES:
            F.fail(f"{tag}: state {state!r} is not a wave-1 state (observed, named, classified, fixed, retired) "
                   "or a wave-2a one (rubric agreed, labeled, split, tuned, frozen)")
            continue
        cls = row.get("class", "")
        if cls not in CLASSES:
            F.fail(f"{tag}: class must be \"\", specification or generalization; got {cls!r}")
        elif state in WAVE2A_STATES and cls != "generalization":
            F.fail(f"{tag}: a {state} row must be class generalization (AC-L11)")
        elif state in ("observed", "named") and cls:
            F.fail(f"{tag}: class is set while the row is {state}; the sort moves it to classified (AC-L6)")
        elif state == "classified" and not cls:
            F.fail(f"{tag}: a classified row needs its class (AC-L5)")
        elif state == "fixed" and cls != "specification":
            F.fail(f"{tag}: a fixed row must be class specification (AC-L5)")
        problem = author_problem(row.get("drafted_by"), b)
        if problem:
            F.fail(f"{tag}: drafted_by {problem} (AC-L5, AC-G5)")
        if state in COUNTED_STATES:
            name, definition, examples = row.get("name", ""), row.get("definition", ""), row.get("examples", [])
            if not isinstance(name, str) or not name.strip():
                F.fail(f"{tag}: a {state} row needs a name (AC-L5)")
            if not isinstance(definition, str) or not definition.strip() or "\n" in definition:
                F.fail(f"{tag}: a {state} row needs a one-line definition (AC-L5)")
            if not isinstance(examples, list) or not examples or not all(isinstance(x, str) and x for x in examples):
                F.fail(f"{tag}: a {state} row needs at least one example trace (AC-L5)")
        prio = row.get("priority", 0)
        if not isinstance(prio, int) or isinstance(prio, bool) or prio < 0:
            F.fail(f"{tag}: priority must be a whole number, 0 or more")
        elif prio > 0 and not str(row.get("priority_reason", "")).strip():
            F.fail(f"{tag}: priority {prio} needs a priority_reason (AC-L5, AC-X7)")
        into, reason = row.get("retired_into", []), str(row.get("retired_reason", ""))
        if not isinstance(into, list) or not all(isinstance(x, str) for x in into):
            F.fail(f"{tag}: retired_into must be a list of ids")
        elif state == "retired" and not into and not reason.strip():
            F.fail(f"{tag}: a retired row needs retired_into or a retired_reason (AC-L3)")
        elif state != "retired" and (into or reason.strip()):
            F.fail(f"{tag}: retired_into and retired_reason belong only on a retired row")
        fix = row.get("fix", "")
        if state == "fixed" and not fix:
            F.fail(f"{tag}: a fixed row must name its recount in fix (AC-L5)")
        elif fix and not (b.evidence_home / "recounts" / str(fix) / "recount.toml").is_file():
            F.fail(f"{tag}: fix names recount {fix!r}, but recounts/{fix}/recount.toml does not exist")
        _check_history(b, row, tag, state, F, schema)
    dups = sorted({x for x in ids if ids.count(x) > 1})
    if dups:
        F.fail(f"ledger: duplicate id {', '.join(dups)}; an id is never reused (AC-L3)")
    nums = {int(x[1:]) for x in ids}
    gaps = [f"F{n:02d}" for n in range(1, max(nums, default=0) + 1) if n not in nums]
    if gaps:
        F.fail(f"ledger: ids must run from F01 with no gap; missing {', '.join(gaps)} "
               "(a row is retired, never deleted, so no id is reused; AC-L3)")
    known = set(ids)
    for row in rows:
        if row.get("state") == "retired" and isinstance(row.get("retired_into"), list):
            for target in row["retired_into"]:
                if target not in known or target == row.get("id"):
                    F.fail(f"ledger {row.get('id')}: retired into {target}, which is not another row of the ledger (AC-L3)")


def _check_history(b, row, tag, state, F, schema="1"):
    hist = row.get("history")
    if not isinstance(hist, list) or not hist or not all(isinstance(h, dict) for h in hist):
        F.fail(f"{tag}: needs at least one [[failure.history]] entry (AC-L5)")
        return
    cur = None
    for n, h in enumerate(hist, 1):
        htag = f"{tag} history entry {n}"
        missing, extra = sorted(HIST_KEYS - set(h)), sorted(set(h) - HIST_KEYS)
        if missing:
            F.fail(f"{htag}: missing {', '.join(missing)}")
        if extra:
            F.fail(f"{htag}: unknown field {', '.join(extra)}")
        event, to = h.get("event"), h.get("to")
        if event in WAVE2A_EVENTS:
            if "at" in h and CORE.utc(h["at"]) is None:
                F.fail(f"{htag}: a wave-2a event ({event}) needs a UTC date and time, such as 2026-12-01T10:00:00Z "
                       "(spec §2.0, Times)")
        elif "at" in h and not is_date(h["at"]):
            F.fail(f"{htag}: at must be a date")
        problem = author_problem(h.get("by"), b, model=False)
        if problem:
            F.fail(f"{htag}: by {problem}; every event is a person's decision (AC-L6, AC-G6, AC-G11)")
        if not isinstance(h.get("why"), str) or not h["why"].strip():
            F.fail(f"{htag}: why needs the person's reason")
        if to in WAVE2A_STATES and schema != "2":
            F.fail(f"{htag}: to {to!r} is not a wave-1 state, and this ledger is ledger_schema: 1 (AC-L10)")
            return
        if to not in STATES:
            F.fail(f"{htag}: to {to!r} is not a wave-1 or wave-2a state")
            return
        if n == 1:
            if event != "created" or to not in ("observed", "named"):
                F.fail(f"{htag}: the first event must be created, into observed or named (AC-L6)")
        elif event == "created":
            F.fail(f"{htag}: created may only be the first event")
        elif event in STATE_EVENTS:
            sources, target = STATE_EVENTS[event]
            if cur not in sources or to != target:
                F.fail(f"{htag}: {event} moves {cur} → {to}, which AC-L6 and AC-L12 do not allow")
            elif event == "rubric_agreed" and row.get("class") != "generalization":
                F.fail(f"{htag}: rubric_agreed applies only to a row classified generalization (AC-L12)")
        elif event in SAME_STATE_EVENTS:
            if to != cur:
                F.fail(f"{htag}: {event} moves {cur} → {to}, which AC-L6 and AC-L12 do not allow")
            elif event == "resorted" and cur != "classified":
                F.fail(f"{htag}: resorted applies only to a classified row")
            elif event == "rubric_revised" and cur not in WAVE2A_STATES:
                F.fail(f"{htag}: rubric_revised applies only to a row in a wave-2a state (AC-L12)")
            elif event == "piles_amended" and cur != "split":
                F.fail(f"{htag}: piles_amended applies only to a split row (AC-L12, DR-6)")
        else:
            F.fail(f"{htag}: unknown event {event!r}")
        cur = to
    if cur != state:
        F.fail(f"{tag}: the history ends in {cur}, but state is {state}")


def check_requirements(b, rows, measures, F):
    """AC-L13: each wave-2a state carries what the states before it need, plus its own."""
    for row in rows:
        state, fid = row.get("state"), row.get("id")
        if state not in WAVE2A_STATES or not isinstance(fid, str):
            continue
        reach = WAVE2A_STATES.index(state)
        m = measures.get(fid)
        tag = f"ledger {fid} is {state}, so it"
        rub = m.rubric if m else None
        expert = rub.get("expert") if isinstance(rub, dict) else None
        # from rubric agreed
        if not isinstance(rub, dict):
            F.fail(f"{tag} needs rubric-{fid}.md, which is missing or does not parse (AC-L13)")
        else:
            if not b.is_person(expert) or rub.get("agreed_by") != expert:
                F.fail(f"{tag} needs an agreed rubric: its agreed_by must be its expert, a listed person "
                       f"(agreed_by {rub.get('agreed_by')!r}, expert {expert!r}) (AC-L13, AC-A5)")
            for key in ("shows", "check_kind"):
                if not rub.get(key):
                    F.fail(f"{tag}: its rubric must name {key} (AC-L13)")
            # each example's contract row (AC-A5) is a rule of every agreed rubric: CORE.check_rubric
        latest = CORE.latest_labels(m) if m else {}
        if reach >= WAVE2A_STATES.index("labeled"):
            have = {r["label"] for r in latest.values() if r["author"] == expert}
            if "pass" not in have or "fail" not in have:
                F.fail(f"{tag} needs at least one pass and one fail by the expert in rubric-labels.csv (AC-L13)")
        if reach >= WAVE2A_STATES.index("split"):
            if not isinstance(m.split, dict) or not b.is_person(m.split.get("approved_by")):
                F.fail(f"{tag}: split.toml must carry a person's approved_by (AC-L13, AC-G11)")
            if not m.piles:
                F.fail(f"{tag}: piles.csv must hold the split (AC-L13)")
        cid = CORE.current_check_id(m) if m else None
        if reach >= WAVE2A_STATES.index("tuned"):
            c = m.check if isinstance(m.check, dict) else {}
            if not b.is_person(c.get("approved_by")):
                F.fail(f"{tag}: check.toml must carry a person's approved_by (AC-L13, AC-G11)")
            if cid is None:
                F.fail(f"{tag} needs its check: check.toml and the text file it names, so the current check id "
                       "can be computed (AC-L13)")
            else:
                if c.get("approved_check") != cid:
                    F.fail(f"{tag}: the person's approved check {c.get('approved_check')!r} is not the current "
                           f"check id {cid}; each new check text needs the person's approval (DR-7, AC-M7)")
                mine = [r for r in m.runs.values() if isinstance(r["toml"], dict) and r["toml"].get("check") == cid]
                dev = [r for r in mine if r["toml"].get("purpose") == "dev"]
                stab = [r for r in mine if r["toml"].get("purpose") == "stability"]
                if not dev:
                    F.fail(f"{tag}: the current check id {cid} has no development run (AC-L13, DR-7)")
                if c.get("kind") == "judge" and not 3 <= len(stab) <= 5:
                    F.fail(f"{tag}: a judge needs 3 to 5 stability runs on the current check id {cid}; it has "
                           f"{len(stab)} (AC-L13, DR-7)")
        if state == "frozen":
            c = m.check if isinstance(m.check, dict) else {}
            if cid is None or c.get("frozen_check") != cid:
                F.fail(f"{tag}: frozen_check must equal the current check id {cid} (it is "
                       f"{c.get('frozen_check')!r}); a frozen check's text and verdict fields do not change "
                       "(AC-L13, AC-M10)")


def load_versions(b, F):
    """The ids with a confirmed entry in prompt-versions.md (AC-D1, AC-D5)."""
    path = b.authored_home / "prompt-versions.md"
    if not path.is_file():
        F.fail(f"{path}: prompt-versions.md is missing (AC-D5); the first run creates it empty")
        return set()
    fm, text = read_concept(path)
    if fm is None or fm.get("type") != "reference":
        F.fail(f"{path.name}: frontmatter must have type: reference (AC-D5)")
    if fm is None or fm.get("version_list_schema") != "1":
        F.fail(f"{path.name}: frontmatter must have version_list_schema: 1 (AC-D5)")
    blocks = toml_blocks(text)
    if len(blocks) != 1:
        F.fail(f"{path.name}: must hold exactly one fenced toml block of [[version]] entries; found {len(blocks)} (AC-D5)")
        return set()
    try:
        data = tomllib.loads(blocks[0])
    except tomllib.TOMLDecodeError as exc:
        F.fail(f"{path.name}: the toml block does not parse: {exc}")
        return set()
    if set(data) - {"version"}:
        F.fail(f"{path.name}: the toml block may hold only [[version]] entries")
    entries = data.get("version", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        F.fail(f"{path.name}: [[version]] entries must be tables")
        return set()
    confirmed, ids, labels = set(), set(), {}
    for e in entries:
        vid = e.get("id")
        tag = f"{path.name}: version {vid}"
        if set(e) != VERSION_KEYS:
            F.fail(f"{tag}: needs exactly {', '.join(sorted(VERSION_KEYS))} (AC-D5)")
        if not isinstance(vid, str) or not VERSION_RE.match(vid) or vid in ids:
            F.fail(f"{tag}: id must be a unique 12-hex version id (AC-D4)")
            continue
        ids.add(vid)
        label, confirmed_by = e.get("label"), e.get("confirmed_by")
        if not isinstance(label, str) or not label.strip():
            F.fail(f"{tag}: needs a label")
        commits = e.get("commits")
        if not isinstance(commits, list) or not commits or not all(isinstance(c, str) and c for c in commits):
            F.fail(f"{tag}: commits must list the commits seen with this id")
        changed = e.get("changed")
        if not isinstance(changed, str) or not changed.strip() or "\n" in changed:
            F.fail(f"{tag}: changed must be one line on what changed")
        if not isinstance(e.get("previous", ""), str):
            F.fail(f"{tag}: previous must be \"\" or another entry's id")
        problem = author_problem(e.get("drafted_by"), b)
        if problem:
            F.fail(f"{tag}: drafted_by {problem}")
        if confirmed_by == PENDING:
            # AC-D5: confirmed_by is human:. A drafted entry fails until the person
            # labels and confirms it, and it does not count as listed (AC-D1).
            F.fail(f"{tag} waits for a person's label and confirmation (confirmed_by must be human:, AC-D5); "
                   "it does not count as listed until then (AC-D1)")
            continue
        problem = author_problem(confirmed_by, b, model=False)
        if problem:
            F.fail(f"{tag}: confirmed_by {problem} (AC-D5)")
            continue
        if label == PENDING:
            F.fail(f"{tag}: confirmed without the person's label")
            continue
        if label in labels:
            F.fail(f"{path.name}: duplicate label {label!r} on {labels[label]} and {vid} (AC-D5)")
        labels[label] = vid
        confirmed.add(vid)
    for e in entries:
        prev = e.get("previous", "")
        if isinstance(prev, str) and prev and prev not in ids:
            F.fail(f"{path.name}: version {e.get('id')}: previous {prev} is not in the list")
    return confirmed


# ======================================================================
# Evidence: sets and recounts (AC-T, AC-N, AC-X, AC-G6)
# ======================================================================

class EvSet:
    def __init__(self, name, folder):
        self.name, self.dir = name, folder
        self.planned = False  # only predictions.md so far: the runs come first, then the set
        self.toml, self.pin, self.approved = None, None, False
        self.closed = {}  # round -> (closed_at, closed_by)
        self.sample, self.by_id, self.included = [], {}, []
        self.notes, self.labels = [], []
        self.rounds_md = None

    @property
    def pinned_group(self):
        if self.pin and VERSION_RE.match(str(self.pin.get("version", ""))):
            return f"{self.pin['agent']}|{self.pin['model']}|{self.pin['version']}"
        return None


def check_predictions(b, folder, where, F):
    path = folder / "predictions.md"
    if not path.is_file():
        return
    fm, _ = read_concept(path)
    author = (fm or {}).get("author")
    if not author:
        F.fail(f"{where}/predictions.md needs frontmatter author: human:<id> (AC-G6)")
        return
    problem = author_problem(author, b, model=False, pending=True)
    if problem:
        F.fail(f"{where}/predictions.md: author {problem} (AC-G6)")


def load_sets(b, F, ledger_ids):
    root = b.evidence_home / "sets"
    sets = {}
    if not root.is_dir():
        return sets
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        s, where = EvSet(folder.name, folder), f"sets/{folder.name}"
        check_predictions(b, folder, where, F)
        has = {n: (folder / n).is_file() for n in ("set.toml", "sample.csv", "notes.csv", "labels.csv")}
        if not any(has.values()):
            s.planned = True
            sets[s.name] = s
            continue
        _load_set_toml(b, s, where, F, has["set.toml"])
        if has["sample.csv"]:
            s.sample = read_csv(folder / "sample.csv", SAMPLE_HEADER, f"{where}/sample.csv", F)
            _check_sample(s, where, F)
        else:
            F.fail(f"{where}: sample.csv is missing (AC-T5)")
        if has["notes.csv"]:
            s.notes = read_csv(folder / "notes.csv", NOTES_HEADER, f"{where}/notes.csv", F)
            _check_notes(b, s, where, F)
        if has["labels.csv"]:
            s.labels = read_csv(folder / "labels.csv", LABELS_HEADER, f"{where}/labels.csv", F)
            _check_labels(b, s, where, F, ledger_ids)
        if (folder / "rounds.md").is_file():
            s.rounds_md = (folder / "rounds.md").read_text(encoding="utf-8")
        sets[s.name] = s
    return sets


def _load_set_toml(b, s, where, F, present):
    if not present:
        F.fail(f"{where}: set.toml is missing (AC-T5)")
        return
    try:
        t = tomllib.loads((s.dir / "set.toml").read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        F.fail(f"{where}/set.toml does not parse: {exc}")
        return
    s.toml = t
    tag = f"{where}/set.toml"
    if set(t) - SET_KEYS:
        F.fail(f"{tag}: unknown key {', '.join(sorted(set(t) - SET_KEYS))}")
    if t.get("set") != s.name:
        F.fail(f"{tag}: set must be the folder name {s.name!r}")
    if not is_date(t.get("created_at")):
        F.fail(f"{tag}: created_at must be a date")
    seed = t.get("seed")
    if not isinstance(seed, int) or isinstance(seed, bool):
        F.fail(f"{tag}: seed is missing or not a whole number; the shuffle must be repeatable (AC-T5)")
    if "approved_by" not in t:
        F.fail(f"{tag}: approved_by is missing; write PENDING HUMAN until a person approves the set (AC-T5)")
    else:
        problem = author_problem(t["approved_by"], b, model=False, pending=True)
        if problem:
            F.fail(f"{tag}: approved_by {problem} (AC-G6)")
    s.approved = b.is_person(t.get("approved_by"))
    pin = t.get("pin")
    if not isinstance(pin, dict) or not all(isinstance(pin.get(k), str) and pin.get(k) for k in ("agent", "model", "version")):
        F.fail(f"{tag}: [pin] needs agent, model and version, a snapshot of the binding's [pin]")
    else:
        s.pin = pin
    rounds = t.get("round", [])
    if not isinstance(rounds, list) or not all(isinstance(r, dict) for r in rounds):
        F.fail(f"{tag}: [[round]] entries must be tables")
        return
    seen = set()
    for r in rounds:
        n = r.get("n")
        if not isinstance(n, int) or isinstance(n, bool) or n < 1 or n in seen:
            F.fail(f"{tag}: each [[round]] needs a unique whole number n, 1 or more")
            continue
        seen.add(n)
        if set(r) - {"n", "closed_at", "closed_by"}:
            F.fail(f"{tag}: round {n}: unknown key {', '.join(sorted(set(r) - {'n', 'closed_at', 'closed_by'}))}")
        if ("closed_at" in r) != ("closed_by" in r):
            F.fail(f"{tag}: round {n}: closed_at and closed_by are set together (AC-X8)")
            continue
        if "closed_at" not in r:
            continue
        if not is_date(r["closed_at"]):
            F.fail(f"{tag}: round {n}: closed_at must be a date")
        problem = author_problem(r["closed_by"], b, model=False)
        if problem:
            F.fail(f"{tag}: round {n}: closed_by {problem} (AC-G6)")
            continue
        s.closed[n] = (r["closed_at"], r["closed_by"])


def _check_sample(s, where, F):
    seen, orders = set(), set()
    for r in s.sample:
        tid, tag = r["trace_id"], f"{where}/sample.csv line {r['_line']}"
        if not tid or tid in seen:
            F.fail(f"{tag}: trace_id must be unique and non-empty")
            continue
        seen.add(tid)
        s.by_id[tid] = r
        if not is_count_text(r["order"]) or r["order"] in orders:
            F.fail(f"{tag}: order must be a unique whole number from 1 (the shuffled position)")
        orders.add(r["order"])
        if r["included"] not in ("0", "1"):
            F.fail(f"{tag}: included must be 1 or 0")
            continue
        if r["included"] == "0":
            if not r["exclude_reason"]:
                F.fail(f"{tag}: an excluded trace needs an exclude_reason, such as unfinished (AC-T2)")
            continue
        s.included.append(tid)
        if r["exclude_reason"]:
            F.fail(f"{tag}: an included trace has no exclude_reason")
        if not r["agent"] or not r["model"]:
            F.fail(f"{tag}: an included trace needs agent and model (unknown when the trace does not record one)")
        status, version = r["version_status"], r["version"]
        if status == "clean":
            if not VERSION_RE.match(version):
                F.fail(f"{tag}: a clean trace needs a 12-hex version id")
        elif status == "uncertain":
            if version:
                F.fail(f"{tag}: an uncertain trace has no version id (AC-T3)")
        else:
            F.fail(f"{tag}: version_status must be clean or uncertain; got {status!r} (AC-T3)")
            continue
        want = f"{r['agent']}|{r['model']}|{version if status == 'clean' else 'uncertain'}"
        if r["group"] != want:
            F.fail(f"{tag}: group must be {want!r}")


def _check_notes(b, s, where, F):
    seen = set()
    stages = b.chain["stages"] if b.chain else None
    for r in s.notes:
        tid, rnd = r["trace_id"], r["round"]
        tag = f"{where}/notes.csv {tid} round {rnd}"
        if tid not in s.included:
            F.fail(f"{tag}: not an included trace of the set")
        if not is_count_text(rnd):
            F.fail(f"{tag}: round must be a whole number from 1")
            continue
        if (tid, rnd) in seen:
            F.fail(f"{tag}: one row per trace and round")
        seen.add((tid, rnd))
        label = r["reader_label"]
        if label not in ("pass", "fail", PENDING):
            F.fail(f"{tag}: reader_label must be pass, fail or PENDING HUMAN; got {label!r}")
        person_written = any(r[f] not in ("", PENDING) for f in NOTE_PERSON_FIELDS)
        problem = author_problem(r["author"], b, model=not person_written)
        if problem:
            if person_written and MODEL_RE.match(r["author"]):
                F.fail(f"{tag}: person-only fields are written by {r['author']}; only a listed person writes them (AC-G6)")
            else:
                F.fail(f"{tag}: author {problem} (AC-G5)")
        if not is_date(r["at"]):
            F.fail(f"{tag}: at must be a date or a date and time")
        if label == "fail" and not r["note"]:
            F.fail(f"{tag}: a reader fail needs a note, or PENDING HUMAN until the reader gives one (AC-N1)")
        first_bad, last_good = r["first_bad_stage"], r["last_good_stage"]
        if stages is None:
            if first_bad or last_good:
                F.fail(f"{tag}: a stage is named, but the binding has no [chain] (AC-C1)")
            continue
        for value in (first_bad, last_good):
            if value not in ("", PENDING) and value not in stages:
                F.fail(f"{tag}: stage {value!r} is not in [chain].stages (AC-C2)")
        if label == "fail" and not first_bad:
            F.fail(f"{tag}: a reader fail needs first_bad_stage while [chain] is set (AC-N2, AC-V2)")
        if label == "pass" and (first_bad or last_good):
            F.fail(f"{tag}: a reader pass names no stage")
        if first_bad in stages and last_good in stages and stages.index(last_good) >= stages.index(first_bad):
            F.fail(f"{tag}: the last good stage {last_good} does not come before the first bad stage {first_bad} (AC-C2)")
        if first_bad in stages and last_good == "" and stages.index(first_bad) != 0:
            F.fail(f"{tag}: last_good_stage is empty, but the first bad stage {first_bad} is not the first stage (AC-N2)")


def _check_labels(b, s, where, F, ledger_ids):
    seen = set()
    for r in s.labels:
        tid, rnd, fid = r["trace_id"], r["round"], r["failure_id"]
        tag = f"{where}/labels.csv {tid} round {rnd} {fid}"
        if tid not in s.included:
            F.fail(f"{tag}: not an included trace of the set")
        if not is_count_text(rnd):
            F.fail(f"{tag}: round must be a whole number from 1")
            continue
        if ledger_ids is not None and fid not in ledger_ids:
            F.fail(f"{tag}: failure {fid} is not a row of the ledger")
        if (tid, rnd, fid) in seen:
            F.fail(f"{tag}: one row per trace, round and failure")
        seen.add((tid, rnd, fid))
        if r["present"] not in ("0", "1"):
            F.fail(f"{tag}: present must be 1 or 0")
        problem = author_problem(r["author"], b)
        if problem:
            F.fail(f"{tag}: author {problem} (AC-G5)")
        problem = author_problem(r["checked_by"], b, model=False, pending=True, empty=True)
        if problem:
            F.fail(f"{tag}: checked_by {problem} (AC-G6)")


def counted_at(row, day):
    """True when the row is in named, classified or fixed both before `day` and at its end.
    Dates carry no time, so an event on the closing day may come before or after the close: a
    row named that day, or retired (merged, split) that day, is required only if the round marks
    it. The round's own marks and the example check (AC-V2) cover that day instead."""
    before = end = None
    day = str(day)[:10]
    for h in row.get("history") or []:
        if not isinstance(h, dict):
            continue
        at = str(h.get("at", ""))[:10]
        if at < day:
            before = h.get("to", before)
        if at <= day:
            end = h.get("to", end)
    return before in COUNTED_STATES and end in COUNTED_STATES


def check_sets(b, sets, confirmed, F, rows=None):
    folders = b.trace_folders()
    for s in sets.values():
        if s.planned:
            continue
        where = f"sets/{s.name}"
        if (s.notes or s.labels) and not s.approved:
            F.fail(f"{where}: notes or labels were recorded before a person approved the set (AC-T5)")
        unreachable = [t for t in s.included if t not in folders]
        if unreachable:
            F.warn(f"{where}: {len(unreachable)} trace(s) cannot be reached under trace_source: {', '.join(unreachable[:5])}")
        clean = [t for t in s.included if s.by_id[t]["version_status"] == "clean"]
        if clean and not b.repo_ok():
            F.fail(f"{where}: {', '.join(clean[:3])} marked clean, but agent_repo is <none> or not a Git "
                   "repository, so every trace is uncertain (AC-D3)")
        if s.approved:
            unlisted = collections.defaultdict(list)
            for t in clean:
                v = s.by_id[t]["version"]
                if VERSION_RE.match(v) and v not in confirmed:
                    unlisted[v].append(t)
            for v, ts in sorted(unlisted.items()):
                F.fail(f"{where}: version {v} of clean trace(s) {', '.join(ts[:3])} has no confirmed entry in "
                       "prompt-versions.md (AC-D1)")
        rounds = {int(r["round"]) for r in s.notes + s.labels if is_count_text(r["round"])} | set(s.closed)
        open_pending, open_rounds = 0, []
        for n in sorted(rounds):
            notes = [r for r in s.notes if r["round"] == str(n)]
            labels = [r for r in s.labels if r["round"] == str(n)]
            pending = (sum(1 for r in notes for f in NOTE_PERSON_FIELDS if r[f] == PENDING)
                       + sum(1 for r in labels if r["checked_by"] == PENDING))
            if n in s.closed:
                _check_closed_round(b, s, where, n, notes, labels, pending, F, rows)
            elif pending:
                open_pending += pending
                open_rounds.append(str(n))
        if open_pending:
            F.warn(f"{where}: {open_pending} PENDING HUMAN cell(s) in open round {', '.join(open_rounds)}; "
                   "a person fills them before the round closes")


def _check_closed_round(b, s, where, n, notes, labels, pending, F, rows=None):
    tag = f"{where}: round {n} is closed"
    read = {r["trace_id"] for r in notes if r["reader_label"] in ("pass", "fail")}
    for t in s.included:
        if t not in read:
            F.fail(f"{tag} but {t} has no reader label (AC-N6, AC-P3)")
    if pending:
        F.fail(f"{tag} but still has PENDING HUMAN cells ({pending}) (AC-V2)")
    # AC-X5: the grid covers every row that was counted when the round closed, not only the
    # rows that already have a mark in it.
    closed_at = s.closed[n][0]
    required = {r.get("id") for r in rows or [] if isinstance(r.get("id"), str) and counted_at(r, closed_at)}
    fids = sorted({r["failure_id"] for r in labels} | required)
    have = {(r["trace_id"], r["failure_id"]) for r in labels}
    gaps = [f"{t}/{f}" for t in s.included for f in fids if (t, f) not in have]
    if gaps:
        F.fail(f"{tag} with missing labels: {', '.join(gaps[:5])}{' …' if len(gaps) > 5 else ''} (AC-X5, AC-V2)")
    unchecked = [r for r in labels if not b.is_person(r["checked_by"])]
    if unchecked:
        F.fail(f"{tag}, and {len(unchecked)} label(s) would be counted without checked_by (AC-V2)")
    section = re.search(rf"(?ms)^##[ \t]+Round[ \t]+{n}\b(.*?)(?=^##[ \t]|\Z)", s.rounds_md or "")
    if not section or "stop rule" not in section.group(1).lower():
        F.fail(f"{tag}, but rounds.md has no '## Round {n}' section that records the stop-rule status (AC-X8)")


def scan_excluded(b, F):
    root = b.evidence_home
    if not root.is_dir():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root)
        for name in sorted(dirnames + filenames):
            pattern = b.excluded(rel_dir / name)
            if pattern:
                F.fail(f"evidence_home: {(rel_dir / name).as_posix()} matches the excluded pattern {pattern!r}; "
                       "excluded files are never opened or copied into evidence (AC-T1)")
        dirnames[:] = [d for d in dirnames if not b.excluded(rel_dir / d)]


def check_examples(rows, sets, F):
    for row in rows:
        if row.get("state") not in COUNTED_STATES or not isinstance(row.get("examples"), list):
            continue
        for tid in row["examples"]:
            homes = [s for _, s in sorted(sets.items()) if tid in s.included]
            if not homes:
                F.fail(f"ledger {row['id']}: example {tid} is not an included trace of any set (AC-V2)")
                continue
            latest = None
            for s in homes:
                rounds = [int(r["round"]) for r in s.labels if r["trace_id"] == tid and is_count_text(r["round"])]
                if rounds:
                    latest = (s, max(rounds))
            if latest is None:
                F.fail(f"ledger {row['id']}: example {tid} has no marks yet, so it is not labeled present (AC-V2)")
                continue
            s, n = latest
            mark = next((r for r in s.labels if r["trace_id"] == tid and r["round"] == str(n)
                         and r["failure_id"] == row["id"]), None)
            if mark is None or mark["present"] != "1":
                F.fail(f"ledger {row['id']}: example {tid} is not labeled present in its latest round "
                       f"({s.name} round {n}) (AC-V2)")


def load_recounts(b, F):
    root = b.evidence_home / "recounts"
    out = {}
    if not root.is_dir():
        return out
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        where = f"recounts/{folder.name}"
        check_predictions(b, folder, where, F)
        path = folder / "recount.toml"
        if not path.is_file():
            F.fail(f"{where}: recount.toml is missing")
            continue
        try:
            d = tomllib.loads(path.read_text(encoding="utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
            F.fail(f"{where}/recount.toml does not parse: {exc}")
            continue
        tag = f"{where}/recount.toml"
        if set(d) - RECOUNT_KEYS:
            F.fail(f"{tag}: unknown key {', '.join(sorted(set(d) - RECOUNT_KEYS))}")
        if not isinstance(d.get("failure"), str) or not ID_RE.match(d["failure"]):
            F.fail(f"{tag}: failure must name a row id such as F01")
        for key in ("fix_approved_by", "decided_by"):
            if key not in d:
                F.fail(f"{tag}: {key} is missing; write PENDING HUMAN until a person decides")
                continue
            problem = author_problem(d[key], b, model=False, pending=True)
            if problem:
                F.fail(f"{tag}: {key} {problem} (AC-G6)")
        if d.get("decision") not in ("fixed", "not-fixed", PENDING):
            F.fail(f"{tag}: decision must be fixed, not-fixed or PENDING HUMAN")
        for side in ("before", "after"):
            g = d.get(side)
            if g is None:
                if side == "before":
                    F.fail(f"{tag}: [before] is missing")
                continue  # [after] is added once the fresh runs exist
            if not isinstance(g, dict) or set(g) != GROUP_KEYS:
                F.fail(f"{tag}: [{side}] needs exactly {', '.join(sorted(GROUP_KEYS))}")
            elif not isinstance(g["traces"], list) or not all(isinstance(t, str) for t in g["traces"]):
                F.fail(f"{tag}: [{side}] traces must be a list of trace ids")
        out[folder.name] = {"name": folder.name, "dir": folder, "data": d}
    return out


_HUNK_RE = re.compile(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")


def _diff_path(raw):
    p = raw.split("\t", 1)[0].strip()
    if len(p) > 1 and p[0] == p[-1] == '"':
        p = p[1:-1]
    if p != "/dev/null" and p.startswith(("a/", "b/")):
        p = p[2:]
    return p


def parse_unified_diff(text):
    """{path: (added, removed)}: the multiset of added and removed lines per file, whitespace ignored."""
    files, pending, cur = {}, None, None
    lines = text.replace("\r\n", "\n").split("\n")

    def register(path):
        files.setdefault(path, (collections.Counter(), collections.Counter()))
        return path

    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("diff --git "):
            if pending is not None:
                register(pending)
            m = re.match(r"diff --git a/(.+) b/(.+)$", line)
            pending, cur = (m.group(2) if m else None), None
            i += 1
            continue
        if line.startswith("--- ") and i + 1 < len(lines) and lines[i + 1].startswith("+++ "):
            old, new = _diff_path(line[4:]), _diff_path(lines[i + 1][4:])
            cur = register(new if new != "/dev/null" else old)
            pending = None
            i += 2
            continue
        m = _HUNK_RE.match(line)
        if m and cur is not None:
            old_left = int(m.group(1)) if m.group(1) is not None else 1
            new_left = int(m.group(2)) if m.group(2) is not None else 1
            added, removed = files[cur]
            i += 1
            while i < len(lines) and (old_left > 0 or new_left > 0):
                body = lines[i]
                if body.startswith("\\"):
                    pass
                elif body.startswith("+"):
                    new_left -= 1
                    key = "".join(body[1:].split())
                    if key:
                        added[key] += 1
                elif body.startswith("-"):
                    old_left -= 1
                    key = "".join(body[1:].split())
                    if key:
                        removed[key] += 1
                elif body.startswith(" ") or body == "":
                    old_left -= 1
                    new_left -= 1
                else:
                    break
                i += 1
            continue
        i += 1
    if pending is not None:
        register(pending)
    return {p: (dict(a), dict(r)) for p, (a, r) in files.items()}


def _diff_problems(rc, before, after):
    fix_path, vd_path = rc["dir"] / "fix.diff", rc["dir"] / "version-diff.txt"
    if not fix_path.is_file() or not vd_path.is_file():
        return ["fix.diff and version-diff.txt are both needed to judge DR-1 (3)"]
    vd_text = vd_path.read_text(encoding="utf-8")
    problems = []
    hb = re.search(r"(?m)^before: \S+ version ([0-9a-f]{12})$", vd_text)
    ha = re.search(r"(?m)^after: \S+ version ([0-9a-f]{12})$", vd_text)
    if not hb or not ha or (hb.group(1), ha.group(1)) != (before.get("version"), after.get("version")):
        problems.append("version-diff.txt must be `eval_ledger.py version diff` output from version "
                        f"{before.get('version')} to {after.get('version')}")
    v, f = parse_unified_diff(vd_text), parse_unified_diff(fix_path.read_text(encoding="utf-8"))
    only_v, only_f = sorted(set(v) - set(f)), sorted(set(f) - set(v))
    if only_v:
        problems.append(f"files changed between the versions but not in fix.diff: {', '.join(only_v)} (DR-1 (3), AC-I4)")
    if only_f:
        problems.append(f"files in fix.diff that the versions do not change: {', '.join(only_f)} (DR-1 (3), AC-I4)")
    for path in sorted(set(v) & set(f)):
        if v[path] != f[path]:
            problems.append(f"added and removed lines differ from fix.diff in {path} (DR-1 (3), AC-I4)")
    return problems


def evaluate_recount(b, rc, sets, listed=None):
    """({side: (present, read)}, DR-1 problems). Each trace counts its latest checked mark for the target, on the
    queries both groups cover (DR-1 (4), as amended); every other trace goes to `listed` as (side, trace, query,
    mark)."""
    d, problems, rates = rc["data"], [], {}
    listed = [] if listed is None else listed
    fid = d.get("failure")
    groups = {side: d.get(side) if isinstance(d.get(side), dict) else None for side in ("before", "after")}
    if None in groups.values():
        problems.append("the recount needs both [before] and [after] groups (DR-1)")
    before, after = groups["before"], groups["after"]
    if before and after and (before.get("agent"), before.get("model")) != (after.get("agent"), after.get("model")):
        problems.append("the before and after groups must have the same agent and model (DR-1 (1), AC-I4)")
    queries = {}
    for side, g in groups.items():
        s = sets.get(g.get("set")) if g else None
        if s is not None and not s.planned:
            queries[side] = {s.by_id[t]["query"] for t in g.get("traces") or []
                             if t in s.by_id and s.by_id[t]["included"] == "1"}
    shared = queries.get("before", set()) & queries.get("after", set()) if len(queries) == 2 else None
    for side, g in groups.items():
        if not g:
            continue
        s = sets.get(g.get("set"))
        if s is None or s.planned:
            problems.append(f"the {side} set {g.get('set')!r} does not exist")
            continue
        present = read = 0
        unmarked = []
        for tid in g.get("traces") or []:
            r = s.by_id.get(tid)
            if r is None or r["included"] != "1":
                problems.append(f"the {side} trace {tid} is not an included trace of {s.name}")
                continue
            if (r["version_status"] != "clean" or r["version"] != g.get("version")
                    or r["agent"] != g.get("agent") or r["model"] != g.get("model")):
                problems.append(f"the {side} trace {tid} is not clean in the {side} group "
                                f"{g.get('agent')}|{g.get('model')}|{g.get('version')} (DR-1 (2), AC-I4)")
            marks = [m for m in s.labels if m["trace_id"] == tid and m["failure_id"] == fid
                     and b.is_person(m["checked_by"]) and is_count_text(m["round"])]
            mark = (("present" if max(marks, key=lambda m: int(m["round"]))["present"] == "1" else "absent")
                    if marks else "no checked mark")
            if shared is not None and r["query"] not in shared:
                listed.append((side, tid, r["query"], f"{fid} {mark}"))
                continue
            if not marks:
                unmarked.append(tid)
                continue
            read += 1
            present += mark == "present"
        if unmarked:
            problems.append(f"the {side} trace(s) {', '.join(unmarked)} have no checked mark for {fid}")
        rates[side] = (present, read)
    if shared is not None and not shared and before and after:
        problems.append("no query is in both groups, so DR-1 (4) cannot hold: the rates count only the queries both "
                        "groups cover (DR-1 (4), as amended)")
    elif "before" in rates and "after" in rates:
        (kb, nb), (ka, na) = rates["before"], rates["after"]
        if nb == 0 or na == 0:
            problems.append("each side needs at least one checked trace to give a rate (DR-1 (4))")
        elif ka * nb >= kb * na:
            problems.append(f"the after rate {ka} of {na} is not lower than the before rate {kb} of {nb}, on the "
                            "queries both groups cover (DR-1 (4), AC-I5)")
    if before and after:
        problems += _diff_problems(rc, before, after)
    if d.get("decision") != "fixed" or not b.is_person(d.get("decided_by")):
        problems.append("no person has accepted it: decision must be fixed, decided_by a listed person (DR-1 (5))")
    if not b.is_person(d.get("fix_approved_by")):
        problems.append("fix_approved_by must name the person who approved the diff (AC-G6)")
    return rates, problems


def check_fixed(b, rows, recounts, sets, F):
    for row in rows:
        if row.get("state") != "fixed":
            continue
        rc = recounts.get(row.get("fix"))
        if rc is None:
            continue  # the row rules already report a missing recount
        if rc["data"].get("failure") != row["id"]:
            F.fail(f"ledger {row['id']}: recount {rc['name']} is for {rc['data'].get('failure')!r}, not {row['id']}")
        for problem in evaluate_recount(b, rc, sets)[1]:
            F.fail(f"ledger {row['id']} is fixed, but recount {rc['name']} breaks DR-1: {problem}")


def check_recount_versions(recounts, confirmed, F):
    for rc in recounts.values():
        for side in ("before", "after"):
            g = rc["data"].get(side)
            if isinstance(g, dict) and VERSION_RE.match(str(g.get("version", ""))) and g["version"] not in confirmed:
                F.fail(f"recounts/{rc['name']}: the {side} version {g['version']} has no confirmed entry in "
                       "prompt-versions.md (AC-D1)")


# ======================================================================
# Counting: report and the generated table (AC-V4, AC-C3, DR-2, DR-3)
# ======================================================================

def latest_checked_round(b, s):
    rounds = [int(r["round"]) for r in s.labels if is_count_text(r["round"]) and b.is_person(r["checked_by"])]
    return max(rounds) if rounds else None


def latest_notes_round(s):
    rounds = [int(r["round"]) for r in s.notes if is_count_text(r["round"])]
    return max(rounds) if rounds else None


def choose_set(sets, set_name):
    if set_name:
        return sets.get(set_name)
    approved = [s for _, s in sorted(sets.items()) if s.approved]
    return approved[-1] if approved else None


def group_list(s):
    """[(group, status, traces included)]: the pinned group, then other clean groups, then uncertain ones."""
    info = {}
    for t in s.included:
        r = s.by_id[t]
        info.setdefault(r["group"], [r["version_status"], 0])[1] += 1
    pinned = s.pinned_group

    def key(g):
        return (0 if g == pinned else 1 if info[g][0] == "clean" else 2, g)

    return [(g, info[g][0], info[g][1]) for g in sorted(info, key=key)]


def compute_counts(b, rows, s):
    data = {"set": s, "round": None, "groups": [], "pinned": None, "lines": [], "per": {}, "unchecked": 0}
    per = data["per"]
    if s is not None:
        data["groups"], data["pinned"] = group_list(s), s.pinned_group
        data["round"] = r = latest_checked_round(b, s)
        if r is not None:
            group_of = {t: s.by_id[t]["group"] for t in s.included}
            for m in s.labels:
                if m["round"] != str(r) or m["trace_id"] not in group_of:
                    continue
                if not b.is_person(m["checked_by"]):
                    data["unchecked"] += 1
                    continue
                key = (m["failure_id"], group_of[m["trace_id"]])
                present, read = per.get(key, (0, 0))
                per[key] = (present + (m["present"] == "1"), read + 1)

    def order(row):
        prio = row.get("priority", 0) if isinstance(row.get("priority", 0), int) else 0
        v = per.get((row["id"], data["pinned"]))
        rate = v[0] / v[1] if v and v[1] else None
        return (0 if prio > 0 else 1, prio, -rate if rate is not None else 1, row["id"])

    counted = [r for r in rows if r.get("state") in COUNTED_STATES and isinstance(r.get("id"), str)]
    for row in sorted(counted, key=order):
        lines = [(row, g, *per[(row["id"], g)]) for g, _, _ in data["groups"]
                 if per.get((row["id"], g), (0, 0))[1] > 0]
        data["lines"] += lines or [(row, None, None, None)]
    return data


def _cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_table(data):
    s, r = data["set"], data["round"]
    if s is None:
        head = "Generated by eval_ledger.py report --write; no approved set yet. Do not edit by hand."
    elif r is None:
        head = f"Generated by eval_ledger.py report --write from {s.name}; no checked marks yet. Do not edit by hand."
    else:
        head = f"Generated by eval_ledger.py report --write from {s.name}, round {r}. Do not edit by hand."
    out = [head, "", "| id | name | state | class | group | present | read | rate |", "|---|---|---|---|---|---|---|---|"]
    for row, g, p, n in data["lines"]:
        group = "—" if g is None else g + (" (pinned)" if g == data["pinned"] else "")
        cells = (row["id"], row.get("name", ""), row.get("state", ""), row.get("class") or "—", group,
                 "—" if p is None else p, "—" if n is None else n, f"{p / n:.2f}" if n else "—")
        out.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    return "\n".join(out)


def _norm(text):
    return "\n".join(line.rstrip() for line in text.strip("\n").split("\n"))


def render_block(b, data, rows, sets, measures):
    """The generated block: wave 1's table, then, while some row is in a wave-2a state, the checks table
    (AC-V10). With no wave-2a row it is byte for byte wave 1's block."""
    checks = CORE.checks_table(b, rows, sets, measures)
    return render_table(data) + ("\n\n" + checks if checks else "")


def load_measures(b, rows):
    return {fid: CORE.load_measure(b, fid, Findings()) for fid in CORE.failure_ids(b, rows)}


def check_table(b, led, rows, sets, F, measures=None):
    text, name = led["text"], led["path"].name
    if text.count(MARK_BEGIN) != 1 or text.count(MARK_END) != 1 or text.index(MARK_BEGIN) > text.index(MARK_END):
        F.fail(f"{name}: the generated table needs exactly one pair of markers {MARK_BEGIN} and {MARK_END} (AC-L7)")
        return
    inner = text[text.index(MARK_BEGIN) + len(MARK_BEGIN):text.index(MARK_END)]
    m = re.search(r"from (\S+?)(?:, round \d+\.|; no checked marks yet\.)", inner)
    if m and m.group(1) not in sets:
        F.fail(f"{name}: the generated table names set {m.group(1)}, which does not exist; run `eval_ledger.py report --write`")
        return
    s = sets[m.group(1)] if m else choose_set(sets, None)
    measures = load_measures(b, rows) if measures is None else measures
    if _norm(inner) != _norm(render_block(b, compute_counts(b, rows, s), rows, sets, measures)):
        F.fail(f"{name}: the generated table differs from a fresh report; run `eval_ledger.py report --write` (AC-L7, AC-V2)")


def stage_tally(b, s, r):
    stages, optional, outputs = b.chain["stages"], set(b.chain["optional"]), b.chain["outputs"]
    folders = b.trace_folders()
    pairs, passed = collections.Counter(), {st: 0 for st in stages}
    tally = {"pairs": pairs, "passed": passed, "whole": 0, "pending": 0, "unreachable": set()}

    def went_through(tid, stage):
        if stage not in optional:
            return True
        folder = folders.get(tid)
        if folder is None:
            tally["unreachable"].add(tid)
            return False
        names = (entry.split(":", 1)[0] for entry in outputs.get(stage, []))
        return any(not b.excluded(Path(n)) and (folder / n).exists() for n in names)

    for note in s.notes:
        if note["round"] != str(r) or note["trace_id"] not in s.included:
            continue
        label, first_bad = note["reader_label"], note["first_bad_stage"]
        if label == "pass":
            tally["whole"] += 1
            reached = stages
        elif label == "fail" and first_bad in stages:
            last_good = note["last_good_stage"] if note["last_good_stage"] in stages else "(none)"
            pairs[(last_good, first_bad)] += 1
            reached = stages[:stages.index(first_bad)]
        else:
            tally["pending"] += 1
            continue
        for st in reached:
            if went_through(note["trace_id"], st):
                passed[st] += 1
    return tally


def render_tally(b, s, r):
    t = stage_tally(b, s, r)
    out = [f"stage tally, {s.name} round {r}: reader-fail traces by last good stage -> first bad stage"]
    top = max(t["pairs"].values(), default=0)
    for (last_good, first_bad), c in sorted(t["pairs"].items(), key=lambda kv: (-kv[1], kv[0])):
        mark = "   <- where to start reading, not who is at fault" if c == top else ""
        out.append(f"  {last_good} -> {first_bad}: {c}{mark}")
    if not t["pairs"]:
        out.append("  no reader-fail trace with a first bad stage yet")
    out.append("traces that passed each stage without failing there")
    for st in b.chain["stages"]:
        out.append(f"  {st}{' (optional)' if st in b.chain['optional'] else ''}: {t['passed'][st]}")
    out.append(f"whole-chain reader passes: {t['whole']}")
    if t["pending"]:
        out.append(f"not counted: {t['pending']} trace(s) with a pending label or stage")
    if t["unreachable"]:
        out.append(f"optional stages not counted for {len(t['unreachable'])} trace(s) whose folder cannot be reached")
    return out


def stop_rule(rows, s, sets):
    """DR-2 for the set's latest round with notes. A failure type is new in that round when the round marks it
    and no earlier round of the set, nor any round of a set before it in name order, marked it."""
    r = latest_notes_round(s)
    if r is None:
        return "stop rule (DR-2): not reached: no round has been read yet"
    fails = sum(1 for n in s.notes
                if n["round"] == str(r) and n["trace_id"] in s.included and n["reader_label"] == "fail")
    count = f"{fails} reader-fail trace{'' if fails == 1 else 's'} of {STOP_FAILS}"

    now = {m["failure_id"] for m in s.labels if m["round"] == str(r)}
    if not now and any(row.get("state") in COUNTED_STATES for row in rows):
        return f"stop rule (DR-2): not reached: {count}; round {r} is not relabeled yet"
    known = {m["failure_id"] for m in s.labels if is_count_text(m["round"]) and int(m["round"]) < r}
    for name, other in sets.items():
        if name < s.name:
            known |= {m["failure_id"] for m in other.labels}
    new = sorted(now - known)
    added = ("added no new failure type" if not new
             else f"added {len(new)} new failure type{'s' if len(new) > 1 else ''}: {', '.join(new)}")
    reached = fails >= STOP_FAILS and not new
    return f"stop rule (DR-2): {'reached' if reached else 'not reached'}: {count}; round {r} {added}"


def progress_line(s):
    """Traces read out of traces included, and reader fails so far, in the latest round with notes (AC-N5)."""
    r, n = latest_notes_round(s), len(s.included)
    if r is None:
        return f"reading progress: no trace read yet ({n} included)"
    notes = [x for x in s.notes if x["round"] == str(r) and x["trace_id"] in s.included]
    read = sum(1 for x in notes if x["reader_label"] in ("pass", "fail"))
    fails = sum(1 for x in notes if x["reader_label"] == "fail")
    return (f"reading progress, round {r}: {read} of {n} included traces read; "
            f"{fails} reader fail{'' if fails == 1 else 's'} so far (the stop rule needs {STOP_FAILS})")


def compare_versions(data):
    by_agent_model = collections.defaultdict(list)
    for g, status, _ in data["groups"]:
        if status == "clean":
            agent, model, _ = g.rsplit("|", 2)
            by_agent_model[(agent, model)].append(g)
    several = {am: gs for am, gs in by_agent_model.items() if len(gs) > 1}
    if not several:
        return ["across versions: nothing to compare in this set (one clean version per agent and model); "
                "uncertain groups are never compared (DR-3)"]
    out = ["across versions (clean groups only, pinned first; DR-3):"]
    ids = list(dict.fromkeys(row["id"] for row, *_ in data["lines"]))
    for _, gs in sorted(several.items()):
        gs = sorted(gs, key=lambda g: (g != data["pinned"], g))
        for fid in ids:
            parts = []
            for g in gs:
                p, n = data["per"].get((fid, g), (0, 0))
                if n:
                    parts.append(f"{g}{' (pinned)' if g == data['pinned'] else ''} {p} of {n} = {p / n:.2f}")
            if len(parts) > 1:
                out.append(f"  {fid}: " + "; ".join(parts))
    return out


def render_report(b, rows, sets, recounts, s, data):
    out = ["eval_ledger report"]
    if s is None:
        out.append("no approved set yet: build one in eval-analyze traces mode, then have a person approve it")
    else:
        state = "approved" if s.approved else "not approved by a person yet"
        source = f"round {data['round']}" if data["round"] else "no checked marks yet"
        out += [f"set {s.name} ({state}); counts from {source}", "groups (included traces):"]
        out += [f"  {g}  {status}  {n}{'  (pinned)' if g == data['pinned'] else ''}" for g, status, n in data["groups"]]
        out.append(progress_line(s))
    out += ["", "rate = traces with the failure present / traces read, from checked marks only", render_table(data)]
    if data["unchecked"]:
        out.append(f"waiting: {data['unchecked']} mark(s) in round {data['round']} are not checked by a person yet; "
                   "they are not counted")
    others = [r for r in rows if r.get("state") not in COUNTED_STATES]
    if others:
        out += ["", "not counted:"]
        out += [f"  {r.get('id')} {r.get('state')}"
                + (f" into {', '.join(r['retired_into'])}" if r.get("retired_into") else "") for r in others]
    if s is not None:
        out += [""] + compare_versions(data)
        r = latest_notes_round(s)
        if b.chain and r is not None:
            out += [""] + render_tally(b, s, r)
        out += ["", stop_rule(rows, s, sets)]
    out.append("")
    if not recounts:
        out.append("recounts: none")
    for name, rc in sorted(recounts.items()):
        listed = []
        rates, problems = evaluate_recount(b, rc, sets, listed)
        kb, nb = rates.get("before", (0, 0))
        after = f"after {rates['after'][0]} of {rates['after'][1]}" if "after" in rates else "after: no fresh runs yet"
        status = ("DR-1 holds" if not problems
                  else f"DR-1 does not hold: {problems[0]}" + (f" (and {len(problems) - 1} more)" if len(problems) > 1 else ""))
        out.append(f"recount {name} ({rc['data'].get('failure')}), on the queries both groups cover: before {kb} of "
                   f"{nb}, {after}; {status}; indicative: no range (a recount's range waits for wave 2b)")
        if listed:
            out.append("  not counted, since only one group covers the query (DR-1 (4)):")
            out += [f"    {side} {tid} (query {query}; {mark})" for side, tid, query, mark in listed]
    return "\n".join(out)


def write_table(path, table):
    raw = path.read_bytes().decode("utf-8")
    if raw.count(MARK_BEGIN) != 1 or raw.count(MARK_END) != 1 or raw.index(MARK_BEGIN) > raw.index(MARK_END):
        print(f"FAIL  {path}: needs exactly one pair of markers {MARK_BEGIN} and {MARK_END}; nothing written")
        return 1
    start, end = raw.index(MARK_BEGIN) + len(MARK_BEGIN), raw.index(MARK_END)
    new = raw[:start] + "\n" + table + "\n" + raw[end:]
    if new == raw:
        print(f"\nthe generated table in {path.name} is already fresh; nothing written")
        return 0
    path.write_bytes(new.encode("utf-8"))
    print(f"\nwrote the generated table in {path}")
    return 0


# ======================================================================
# Subcommands
# ======================================================================

def cmd_check(b):
    F = Findings()
    repo_root = git_root_above(b.evidence_home)
    if repo_root is not None and not b.evidence_in_git:
        F.warn(f"evidence_home {b.evidence_home} is inside a Git work tree at {repo_root}: move it out, "
               "or set evidence_in_git = true (R6, AC-B3)")
    if b.agent_repo_raw != NONE and b.pin_version == NONE:
        F.warn("pin.version is <none>: compute it with `eval_ledger.py version id --commit <pinned commit>` "
               "and have the person confirm it; until then no group is pinned")
    led = load_ledger(b, F)
    rows = led["rows"]
    if led["ok"]:
        check_rows(b, rows, F, led["schema"])
    confirmed = load_versions(b, F)
    sets = load_sets(b, F, {r.get("id") for r in rows} if led["ok"] else None)
    recounts = load_recounts(b, F)
    check_sets(b, sets, confirmed, F, rows if led["ok"] else None)
    check_recount_versions(recounts, confirmed, F)
    measures = {fid: CORE.load_measure(b, fid, F) for fid in CORE.failure_ids(b, rows)}
    if led["ok"]:
        CORE.check_all(b, rows, sets, measures, F)
        check_requirements(b, rows, measures, F)
        check_examples(rows, sets, F)
        check_fixed(b, rows, recounts, sets, F)
        check_table(b, led, rows, sets, F, measures)
    scan_excluded(b, F)
    for msg in F.warns:
        print(f"WARN  {msg}")
    for msg in F.fails:
        print(f"FAIL  {msg}")
    print(f"\neval_ledger check: {len(F.warns)} warning(s), {len(F.fails)} failure(s)")
    return 1 if F.fails else 0


def cmd_report(b, set_name, write):
    F = Findings()
    led = load_ledger(b, F)
    if not led["ok"]:
        for msg in F.fails:
            print(f"FAIL  {msg}")
        return 1
    rows = led["rows"]
    sets = load_sets(b, Findings(), {r.get("id") for r in rows})
    recounts = load_recounts(b, Findings())
    if set_name and (set_name not in sets or sets[set_name].planned):
        print(f"FAIL  no set named {set_name} under {b.evidence_home / 'sets'}")
        return 1
    s = choose_set(sets, set_name)
    data = compute_counts(b, rows, s)
    measures = load_measures(b, rows)
    print(render_report(b, rows, sets, recounts, s, data))
    lines = CORE.report_lines(b, rows, sets, measures)
    if lines:
        print("\n".join(lines))
        checks = CORE.checks_table(b, rows, sets, measures)
        if checks:
            print("\n" + checks)
    return write_table(led["path"], render_block(b, data, rows, sets, measures)) if write else 0


def _git(repo, args):
    if args[0] not in ("ls-tree", "diff"):
        raise AssertionError("eval_ledger runs only git ls-tree and git diff (AC-D6)")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_LITERAL_PATHSPECS="1", LC_ALL="C")
    return subprocess.run(["git", "-C", str(repo), "-c", "core.fsmonitor=false", "-c", "core.quotepath=off", *args],
                          capture_output=True, env=env)


def require_repo(b):
    if b.agent_repo_raw == NONE:
        raise BindingError(f"{b.path}: agent_repo: is <none>, so no version id can be computed and every trace "
                           "is uncertain (AC-D3)")
    repo = b.resolve(b.agent_repo_raw)
    if not (repo / ".git").exists():
        raise BindingError(f"{b.path}: agent_repo: {repo} is not a Git repository, so every trace is uncertain (AC-D3)")
    return repo


def ls_tree(repo, ref):
    if not REF_RE.match(ref):
        raise GitError(f"{ref!r} is not a commit reference")
    r = _git(repo, ["ls-tree", "-r", "-z", "--full-tree", ref])
    if r.returncode != 0:
        raise GitError(f"commit {ref} not found in {repo}: {r.stderr.decode('utf-8', 'replace').strip()}")
    entries = []
    for rec in r.stdout.split(b"\0"):
        meta, _, path = rec.partition(b"\t")
        parts = meta.split(b" ")
        if len(parts) == 3 and parts[1] == b"blob":
            entries.append((path.decode("utf-8", "surrogateescape"), parts[2].decode()))
    return entries


def matched_files(b, entries, ref):
    """{path: blob id} for the files in version_files; exit 2 when a prompt file is outside them (AC-D2)."""
    matched = {}
    for path, oid in entries:
        in_version = any(fnmatch.fnmatchcase(path, p) for p in b.version_files)
        if not in_version and any(fnmatch.fnmatchcase(path, p) for p in b.prompt_files):
            raise BindingError(f"{b.path}: prompt_files: {path} at {ref} matches prompt_files but no version_files "
                               "pattern; widen version_files so a prompt change always changes the version id (AC-D2)")
        if in_version:
            matched[path] = oid
    return matched


def version_id_of(matched):
    lines = "".join(f"{p} {matched[p]}\n" for p in sorted(matched))
    return hashlib.sha256(lines.encode("utf-8", "surrogateescape")).hexdigest()[:12]


def cmd_version_id(b, ref):
    repo = require_repo(b)
    try:
        matched = matched_files(b, ls_tree(repo, ref), ref)
    except GitError as exc:
        print(f"FAIL  {exc}")
        return 1
    print(version_id_of(matched))
    return 0


def cmd_version_diff(b, before, after):
    repo = require_repo(b)
    try:
        mb = matched_files(b, ls_tree(repo, before), before)
        ma = matched_files(b, ls_tree(repo, after), after)
    except GitError as exc:
        print(f"FAIL  {exc}")
        return 1
    changed = []
    for p in sorted(set(mb) | set(ma)):
        if p not in mb:
            changed.append(("A", p))
        elif p not in ma:
            changed.append(("D", p))
        elif mb[p] != ma[p]:
            changed.append(("M", p))
    # AC-T1: a changed file that matches an exclude pattern is named, never shown. It keeps a
    # header-only entry, so DR-1 (3) still sees it as changed (and fix.diff never holds it).
    hidden = [p for _, p in changed if b.excluded(Path(p))]
    shown = [p for _, p in changed if p not in hidden]
    out = ["eval_ledger version diff", f"before: {before} version {version_id_of(mb)}",
           f"after: {after} version {version_id_of(ma)}", f"changed files within version_files: {len(changed)}"]
    out += [f"{status} {p}" + ("  (excluded path: lines not shown, AC-T1)" if p in hidden else "")
            for status, p in changed]
    out.append("")
    if shown:
        r = _git(repo, ["diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "-U3",
                        before, after, "--", *shown])
        if r.returncode != 0:
            print(f"FAIL  git diff failed in {repo}: {r.stderr.decode('utf-8', 'replace').strip()}")
            return 1
        out.append(r.stdout.decode("utf-8", "replace").rstrip("\n"))
    for p in hidden:
        out += [f"diff --git a/{p} b/{p}", "excluded path: lines not shown (AC-T1)"]
    print("\n".join(out))
    return 0


# ======================================================================
# selftest: fixtures in a temporary folder (AC-V5, AC-V6)
# ======================================================================

_FXM = "model:fixture-model"
_D = dt.date
_KNOWN_ID_C1 = "01f3e42b384f"  # version id of the selftest repository's first commit
_KNOWN_ID_C3 = "0bc2702c3542"  # ... after its helper change
_FX_SECRET_LINE = "fixture-secret-value-never-shown"  # in an excluded file of the selftest repository

_FIX_DIFF = """diff --git a/prompts/agent.md b/prompts/agent.md
--- a/prompts/agent.md
+++ b/prompts/agent.md
@@ -1 +1,2 @@
 Check the result after every step.
+After an undo or redo, check that the editor changed back.
"""

_FIX_DIFF_EXTRA_LINE = """diff --git a/prompts/agent.md b/prompts/agent.md
--- a/prompts/agent.md
+++ b/prompts/agent.md
@@ -1 +1,3 @@
 Check the result after every step.
+After an undo or redo, check that the editor changed back.
+Also take a screenshot.
"""

_VERSION_DIFF = """eval_ledger version diff
before: c1 version 111111111111
after: c2 version 222222222222
changed files within version_files: 1
M prompts/agent.md

diff --git a/prompts/agent.md b/prompts/agent.md
index 1111111..2222222 100644
--- a/prompts/agent.md
+++ b/prompts/agent.md
@@ -1 +1,2 @@
 Check the result after every step.
+After an undo or redo,  check that the editor  changed back.
"""

_VERSION_DIFF_EXTRA_FILE = _VERSION_DIFF.replace(
    "changed files within version_files: 1\nM prompts/agent.md\n",
    "changed files within version_files: 2\nM prompts/agent.md\nM tools/helper.py\n",
) + """diff --git a/tools/helper.py b/tools/helper.py
index 3333333..4444444 100644
--- a/tools/helper.py
+++ b/tools/helper.py
@@ -1,2 +1,2 @@
 def run():
-    return 1
+    return 2
"""

_FX_TABLE_SET01 = "\n".join([
    "Generated by eval_ledger.py report --write from set-01, round 1. Do not edit by hand.",
    "",
    "| id | name | state | class | group | present | read | rate |",
    "|---|---|---|---|---|---|---|---|",
    "| F01 | Undo result never verified | fixed | specification | cursor\\|m-1\\|111111111111 (pinned) | 2 | 3 | 0.67 |",
    "| F01 | Undo result never verified | fixed | specification | cursor\\|m-1\\|uncertain | 0 | 2 | 0.00 |",
    "| F01 | Undo result never verified | fixed | specification | other\\|m-2\\|uncertain | 0 | 1 | 0.00 |",
    "| F02 | Stale locator | classified | generalization | cursor\\|m-1\\|111111111111 (pinned) | 0 | 3 | 0.00 |",
    "| F02 | Stale locator | classified | generalization | cursor\\|m-1\\|uncertain | 1 | 2 | 0.50 |",
    "| F02 | Stale locator | classified | generalization | other\\|m-2\\|uncertain | 0 | 1 | 0.00 |",
])

_FX_REPORT_LINES = [
    _FX_TABLE_SET01,
    "reading progress, round 1: 6 of 6 included traces read; 3 reader fails so far (the stop rule needs 20)",
    "  intake: 5",
    "  resolve (optional): 1",
    "  author: 4",
    "  replay: 3",
    "whole-chain reader passes: 3",
    "where to start reading, not who is at fault",
    "stop rule (DR-2): not reached: 3 reader-fail traces of 20; round 1 added 2 new failure types: F01, F02",
    "recount F01-1 (F01), on the queries both groups cover: before 2 of 3, after 0 of 3; DR-1 holds; indicative: "
    "no range (a recount's range waits for wave 2b)",
]


def _toml_key(k):
    return k if re.fullmatch(r"[A-Za-z0-9_-]+", k) else json.dumps(k)


def _toml_val(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(_toml_val(x) for x in v) + "]"
    raise TypeError(f"cannot write {v!r} as TOML")


def _is_aot(v):
    return isinstance(v, list) and bool(v) and all(isinstance(x, dict) for x in v)


def _toml(d, prefix="", out=None):
    top = out is None
    out = [] if top else out
    for k, v in d.items():
        if not isinstance(v, dict) and not _is_aot(v):
            out.append(f"{_toml_key(k)} = {_toml_val(v)}")
    for k, v in d.items():
        name = f"{prefix}.{_toml_key(k)}" if prefix else _toml_key(k)
        if isinstance(v, dict):
            out += ["", f"[{name}]"]
            _toml(v, name, out)
        elif _is_aot(v):
            for item in v:
                out += ["", f"[[{name}]]"]
                _toml(item, name, out)
    return "\n".join(out).strip("\n") + "\n" if top else out


def _csv(header, rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=header, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def _fx_trace(agent, model, head, verdict="PASS", extra=()):
    files = {
        "intake.json": json.dumps({"query": {"path": "tests/case.md"}, "tree": {"head": head, "dirty": False}}),
        "meta.json": json.dumps({"script_path": "script.py"}),
    }
    if verdict is not None:
        files["verdict.json"] = json.dumps({"verdict": verdict, "provenance": {"agent": agent, "model": model}})
    for name in extra:
        files[name] = "{}"
    return files


def _fx_srow(tid, order, agent="cursor", model="m-1", commit="c1", version="111111111111", included=True):
    if not included:
        return {"trace_id": tid, "order": str(order), "included": "0", "exclude_reason": "unfinished",
                "agent": "", "model": "", "commit": "", "version": "", "version_status": "",
                "group": "", "host_tags": "", "query": "tests/case.md"}
    clean = bool(version)
    return {"trace_id": tid, "order": str(order), "included": "1", "exclude_reason": "",
            "agent": agent, "model": model, "commit": commit, "version": version,
            "version_status": "clean" if clean else "uncertain",
            "group": f"{agent}|{model}|{version if clean else 'uncertain'}",
            "host_tags": "verdict=PASS", "query": "tests/case.md"}


def _fx_note(tid, label, note="", first_bad="", last_good="", rnd=1, author="human:ana", at="2026-12-02"):
    return {"trace_id": tid, "round": str(rnd), "reader_label": label, "note": note, "second_note": "",
            "first_bad_stage": first_bad, "last_good_stage": last_good, "author": author, "at": at}


def _fx_labels(traces, present, rnd=1, author=_FXM, checked="human:ana", failures=("F01", "F02")):
    return [{"trace_id": t, "round": str(rnd), "failure_id": f, "present": "1" if (t, f) in present else "0",
             "author": author, "checked_by": checked} for t in traces for f in failures]


def _h(at, event, to, by="human:ana", why="The person's reason, in their words."):
    return {"at": at, "event": event, "to": to, "by": by, "why": why}


def _fx_row(fid, state, name="", definition="", examples=(), cls="", history=(), **kw):
    row = {"id": fid, "name": name, "definition": definition, "examples": list(examples), "state": state,
           "class": cls, "priority": 0, "priority_reason": "", "retired_into": [], "retired_reason": "",
           "fix": "", "drafted_by": _FXM, "history": list(history)}
    row.update(kw)
    return row


def _fx_base():
    """A complete workspace that passes check: four rows, two sets, one fixed recount."""
    s1 = ["run-01", "run-02", "run-03", "run-04", "run-05", "run-06"]
    s2 = ["run-11", "run-12", "run-13"]
    return {
        "binding": {
            "binding": {
                "methodology_source": NONE,
                "agent_under_test": "The fixture agent that turns a prose test into a script",
                "agent_shape": ["tools"],
                "trace_source": "runs/run-*",
                "trace_export": NONE,
                "agent_runner": NONE,
                "runner_cost": NONE,
                "agent_repo": "agentrepo",
                "prompt_files": ["prompts/*"],
                "version_files": ["prompts/*", "tools/*"],
                "authored_home": "eval",
                "evidence_home": "eval/evidence",
                "evidence_in_git": False,
                "labelers": ["human:ana", "human:ben"],
                "adr_home": NONE,
                "breadth_read_tool": "explore subagent",
                "judge_model": NONE,
                "ci_gate": NONE,
                "monitor_surface": NONE,
            },
            "pin": {
                "agent": "cursor", "model": "m-1", "version": "111111111111",
                "agent_at": "verdict.json:provenance.agent", "model_at": "verdict.json:provenance.model",
                "commit_at": "intake.json:tree.head", "dirty_at": "intake.json:tree.dirty",
            },
            "trace": {
                "query_at": "intake.json:query.path", "finished_when": "verdict.json",
                "tags_at": ["verdict.json:verdict"], "exclude": ["vault-*"],
            },
            "chain": {
                "stages": ["intake", "resolve", "author", "replay"],
                "optional": ["resolve"],
                "outputs": {"intake": ["intake.json"], "resolve": ["nav.json"],
                            "author": ["meta.json", "meta.json:script_path"], "replay": ["verdict.json"]},
                "fails_when": {"intake": "The request was not read as written.",
                               "resolve": "The screens the request names were not found.",
                               "author": "The script does not do what the request asks.",
                               "replay": "The script ran but did not prove the result."},
            },
            "host_terms": {"verdict": "the pipeline's own PASS or FAIL for a replay"},
        },
        "ledger": [
            _fx_row("F01", "fixed", "Undo result never verified",
                    "The script performs an undo or redo but never checks that the editor changed back.",
                    ["run-01"], "specification",
                    [_h(_D(2026, 12, 3), "created", "named"), _h(_D(2026, 12, 3), "classified", "classified"),
                     _h(_D(2026, 12, 9), "fixed", "fixed", by="human:ben")], fix="F01-1"),
            _fx_row("F02", "classified", "Stale locator",
                    "The script targets an element by a locator the app no longer shows.",
                    ["run-04"], "generalization",
                    [_h(_D(2026, 12, 3), "created", "named"), _h(_D(2026, 12, 3), "classified", "classified")]),
            _fx_row("F03", "retired", "Old button id", "The script uses a button id from an older app build.",
                    ["run-04"], "",
                    [_h(_D(2026, 12, 3), "created", "named"), _h(_D(2026, 12, 3), "retired", "retired")],
                    retired_into=["F02"]),
            _fx_row("F04", "observed", history=[_h(_D(2026, 12, 3), "created", "observed")]),
        ],
        "versions": [
            {"id": "111111111111", "label": "v1 baseline", "commits": ["c1"], "previous": "",
             "changed": "First listed version.", "drafted_by": _FXM, "confirmed_by": "human:ana"},
            {"id": "222222222222", "label": "v2 verify undo", "commits": ["c2"], "previous": "111111111111",
             "changed": "The author prompt asks to check the editor after an undo or redo.",
             "drafted_by": _FXM, "confirmed_by": "human:ana"},
        ],
        "sets": {
            "set-01": {
                "toml": {"set": "set-01", "created_at": _D(2026, 12, 1), "seed": 20261201, "approved_by": "human:ana",
                         "pin": {"agent": "cursor", "model": "m-1", "version": "111111111111"},
                         "round": [{"n": 1, "closed_at": _D(2026, 12, 3), "closed_by": "human:ana"}]},
                "sample": [
                    _fx_srow("run-03", 1), _fx_srow("run-01", 2),
                    _fx_srow("run-06", 3, agent="other", model="m-2", commit="", version=""),
                    _fx_srow("run-04", 4, commit="", version=""), _fx_srow("run-07", 5, included=False),
                    _fx_srow("run-02", 6), _fx_srow("run-05", 7, commit="", version=""),
                ],
                "notes": [
                    _fx_note("run-01", "fail", "Undo is pressed, but the script never checks that the text came back.",
                             "author", "intake"),
                    _fx_note("run-02", "fail", "The request asks for a redo; the intake read it as an undo.", "intake", ""),
                    _fx_note("run-03", "pass"),
                    _fx_note("run-04", "fail", "The locator points at a button the app no longer shows.", "replay", "author"),
                    _fx_note("run-05", "pass"),
                    _fx_note("run-06", "pass"),
                ],
                "labels": _fx_labels(s1, {("run-01", "F01"), ("run-02", "F01"), ("run-04", "F02")}),
                "rounds_md": ("# Rounds: set-01\n\n## Round 1\n\n- Traces read: every included trace\n"
                              "- Failure types: added F01, F02 and F03; F03 merged into F02\n"
                              "- Stop rule (DR-2): not reached\n"),
            },
            "set-02": {
                "toml": {"set": "set-02", "created_at": _D(2026, 12, 7), "seed": 20261207, "approved_by": "human:ben",
                         "pin": {"agent": "cursor", "model": "m-1", "version": "111111111111"},
                         "round": [{"n": 1, "closed_at": _D(2026, 12, 8), "closed_by": "human:ben"}]},
                "sample": [_fx_srow(t, i, commit="c2", version="222222222222") for i, t in enumerate(s2, 1)],
                "notes": [_fx_note(t, "pass", author="human:ben", at="2026-12-08") for t in s2],
                "labels": _fx_labels(s2, set(), author="human:ben", checked="human:ben"),
                "rounds_md": ("# Rounds: set-02\n\n## Round 1\n\n- Traces read: every included trace\n"
                              "- Failure types: none added\n- Stop rule (DR-2): not reached\n"),
            },
        },
        "recounts": {
            "F01-1": {
                "toml": {"failure": "F01", "fix_approved_by": "human:ben", "decision": "fixed", "decided_by": "human:ben",
                         "before": {"set": "set-01", "agent": "cursor", "model": "m-1", "version": "111111111111",
                                    "commit": "c1", "traces": ["run-01", "run-02", "run-03"]},
                         "after": {"set": "set-02", "agent": "cursor", "model": "m-1", "version": "222222222222",
                                   "commit": "c2", "traces": s2}},
                "fix_diff": _FIX_DIFF,
                "version_diff": _VERSION_DIFF,
            },
        },
        "traces": {
            "run-01": _fx_trace("cursor", "m-1", "c1", "FAIL"),
            "run-02": _fx_trace("cursor", "m-1", "c1", "FAIL"),
            "run-03": _fx_trace("cursor", "m-1", "c1", extra=("nav.json",)),
            "run-04": _fx_trace("cursor", "m-1", "", "FAIL"),
            "run-05": _fx_trace("cursor", "m-1", ""),
            "run-06": _fx_trace("other", "m-2", ""),
            "run-07": _fx_trace("cursor", "m-1", "c1", verdict=None),
            "run-11": _fx_trace("cursor", "m-1", "c2"),
            "run-12": _fx_trace("cursor", "m-1", "c2"),
            "run-13": _fx_trace("cursor", "m-1", "c2"),
        },
        "dirs": ["agentrepo/.git"],
        "extra": {},
    }


def _fx_ledger_md(rows, schema="1"):
    block = _toml({"failure": rows}) if rows else "# [[failure]] rows\n"
    return ("---\ntype: failure-taxonomy\nledger_schema: " + schema + "\ntitle: 'Failure list'\n"
            "description: 'Selftest fixture.'\ntags: [llm-eval, failure-taxonomy]\n---\n\n"
            "# Failure list\n\n```toml\n" + block + "```\n\n" + MARK_BEGIN + "\n" + MARK_END + "\n")


def _fx_versions_md(entries):
    block = _toml({"version": entries}) if entries else "# [[version]] entries\n"
    return ("---\ntype: reference\nversion_list_schema: 1\ntitle: 'Prompt versions'\n"
            "description: 'Selftest fixture.'\ntags: [llm-eval]\n---\n\n# Prompt versions\n\n```toml\n"
            + block + "```\n")


def _fx_render(fx):
    files = {".eval/binding.toml": "# confirmed 2026-12-01\n# eval-* workspace binding (selftest fixture)\n"
                                   + _toml(fx["binding"]),
             "eval/failure-list.md": _fx_ledger_md(fx["ledger"], fx.get("schema", "1")),
             "eval/prompt-versions.md": _fx_versions_md(fx["versions"])}
    for name, s in fx["sets"].items():
        base = f"eval/evidence/sets/{name}/"
        files[base + "set.toml"] = _toml(s["toml"])
        files[base + "sample.csv"] = _csv(SAMPLE_HEADER, s["sample"])
        files[base + "notes.csv"] = _csv(NOTES_HEADER, s["notes"])
        files[base + "labels.csv"] = _csv(LABELS_HEADER, s["labels"])
        if s.get("rounds_md") is not None:
            files[base + "rounds.md"] = s["rounds_md"]
        files[base + "tracing-audit.md"] = "# Tracing audit\n\nSelftest fixture.\n"
    for name, r in fx["recounts"].items():
        base = f"eval/evidence/recounts/{name}/"
        files[base + "recount.toml"] = _toml(r["toml"])
        files[base + "fix.diff"] = r["fix_diff"]
        files[base + "version-diff.txt"] = r["version_diff"]
    for name, tfiles in fx["traces"].items():
        for fname, content in tfiles.items():
            files[f"runs/{name}/{fname}"] = content
    files.update(fx["extra"])
    return files


def _fx_write(root, files, dirs=()):
    for rel, content in files.items():
        if content is None:
            continue
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    for d in dirs:
        (root / d).mkdir(parents=True, exist_ok=True)


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 2
        except Exception as exc:  # a crash is a selftest failure, reported as such
            print(f"CRASH {type(exc).__name__}: {exc}", file=sys.stderr)
            code = 99
    return code, out.getvalue(), err.getvalue()


def _fx_case(tmp, name, mutate=None, post=None, after=None, refresh=True):
    fx = _fx_base()
    if mutate:
        mutate(fx)
    files = _fx_render(fx)
    if post:
        post(files)
    root = tmp / re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    _fx_write(root, files, fx["dirs"])
    if refresh:
        _run(["report", "--write", "--root", str(root)])
    if after:
        after(root)
    return root


def _snapshot(root):
    snap = {}
    for p in sorted(root.rglob("*")):
        st = p.lstat()
        digest = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir"
        snap[str(p.relative_to(root))] = (st.st_size if p.is_file() else 0, st.st_mtime_ns, digest)
    return snap


def _first_problem(text):
    for line in text.splitlines():
        if line.startswith(("FAIL", "WARN", "CRASH", "eval_ledger:")):
            return line[:200]
    return (text.strip().splitlines() or ["(no output)"])[0][:200]


def _row(fx, fid):
    return next(r for r in fx["ledger"] if r["id"] == fid)


def _note(fx, set_name, tid, rnd=1):
    return next(n for n in fx["sets"][set_name]["notes"] if n["trace_id"] == tid and n["round"] == str(rnd))


def _label(fx, set_name, tid, fid, rnd=1):
    return next(lab for lab in fx["sets"][set_name]["labels"]
                if lab["trace_id"] == tid and lab["failure_id"] == fid and lab["round"] == str(rnd))


def _replace(files, rel, old, new):
    assert old in files[rel], (rel, old)
    files[rel] = files[rel].replace(old, new, 1)


def _git_fixture_repo(repo):
    """Selftest only: a throwaway repository with three commits (first, docs-only, helper change)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=str(repo.parent), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="selftest", GIT_AUTHOR_EMAIL="selftest@example.invalid",
               GIT_COMMITTER_NAME="selftest", GIT_COMMITTER_EMAIL="selftest@example.invalid",
               GIT_AUTHOR_DATE="2026-01-01T00:00:00Z", GIT_COMMITTER_DATE="2026-01-01T00:00:00Z")

    def g(*args):
        r = subprocess.run(["git", "-C", str(repo), "-c", "commit.gpgsign=false",
                            "-c", f"core.hooksPath={os.devnull}", *args], env=env, capture_output=True, check=True)
        return r.stdout.decode().strip()

    repo.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], env=env, capture_output=True, check=True)
    files = {"prompts/agent.md": "Check the result after every step.\n",
             "tools/helper.py": "def run():\n    return 1\n",
             "docs/readme.md": "Docs.\n"}
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    commits = []
    for change in (None, ("docs/readme.md", "Docs, edited.\n"), ("tools/helper.py", "def run():\n    return 2\n"),
                   ("tools/secret_settings.py", f"TOKEN = '{_FX_SECRET_LINE}'\n")):
        if change:
            (repo / change[0]).parent.mkdir(parents=True, exist_ok=True)
            (repo / change[0]).write_text(change[1], encoding="utf-8")
        g("add", "-A")
        g("commit", "-q", "-m", "fixture")
        commits.append(g("rev-parse", "HEAD"))
    return commits


def _add_after_trace(fx, tid, query, present):
    """2A-18: one more after trace in set-02, on its own query, marked for F01."""
    s2 = fx["sets"]["set-02"]
    row = _fx_srow(tid, len(s2["sample"]) + 1, commit="c2", version="222222222222")
    row["query"] = query
    s2["sample"].append(row)
    s2["notes"].append(_fx_note(tid, "fail" if present else "pass", "The upload was not finished." if present else "",
                                "replay" if present else "", "author" if present else "", author="human:ben",
                                at="2026-12-08"))
    s2["labels"] += _fx_labels([tid], {(tid, "F01")} if present else set(), author="human:ben", checked="human:ben")
    fx["recounts"]["F01-1"]["toml"]["after"]["traces"].append(tid)
    fx["traces"][tid] = _fx_trace("cursor", "m-1", "c2", "FAIL" if present else "PASS")


def _selftest_fixtures():
    """(group, name, mutate, post, after, expected exit, needle, absent)."""
    def drop(rel):
        return lambda files: files.__setitem__(rel, None)

    def set_ledger(fid, **kw):
        return lambda fx: _row(fx, fid).update(kw)

    def no_chain(fx):
        del fx["binding"]["chain"]

    def no_chain_no_stages(fx):
        no_chain(fx)
        for s in fx["sets"].values():
            for n in s["notes"]:
                n["first_bad_stage"] = n["last_good_stage"] = ""

    def illegal_transition(fx):
        _row(fx, "F02")["history"][0]["to"] = "observed"

    def remove_f03(fx):
        fx["ledger"] = [r for r in fx["ledger"] if r["id"] != "F03"]

    def dup_id(fx):
        _row(fx, "F04")["id"] = "F03"

    def remove_note(set_name, tid):
        return lambda fx: fx["sets"][set_name]["notes"].remove(_note(fx, set_name, tid))

    def remove_label(set_name, tid, fid):
        return lambda fx: fx["sets"][set_name]["labels"].remove(_label(fx, set_name, tid, fid))

    def pending_open_round(fx):
        fx["sets"]["set-01"]["notes"].append(
            _fx_note("run-01", PENDING, PENDING, PENDING, PENDING, rnd=2, author=_FXM, at="2026-12-10"))

    def rate_not_dropped(fx):
        for t in ("run-11", "run-12"):
            _label(fx, "set-02", t, "F01")["present"] = "1"

    def uncertain_after(fx):
        r = next(x for x in fx["sets"]["set-02"]["sample"] if x["trace_id"] == "run-11")
        r.update(version="", version_status="uncertain", group="cursor|m-1|uncertain")

    def model_differs(fx):
        fx["recounts"]["F01-1"]["toml"]["after"]["model"] = "m-2"

    def after_has_other_query(fx):
        # six after traces on queries the before group lacks, all with F01 present: counted, they would make the
        # after rate 6 of 9, not lower than 2 of 3; on the shared queries it is 0 of 3
        for n in range(14, 20):
            _add_after_trace(fx, f"run-{n}", f"tests/other-{n}.md", present=True)

    def no_shared_query(fx):
        for r in fx["sets"]["set-02"]["sample"]:
            r["query"] = "tests/other.md"

    def r6(fx):
        fx["dirs"].append(".git")

    def r6_silenced(fx):
        fx["dirs"].append(".git")
        fx["binding"]["binding"]["evidence_in_git"] = True

    def drop_trace(name):
        def post(files):
            for rel in [k for k in files if k.startswith(f"runs/{name}/")]:
                files[rel] = None
        return post

    def stale_table(root):
        p = root / "eval" / "failure-list.md"
        p.write_text(p.read_text(encoding="utf-8").replace("| 0 | 3 | 0.00 |", "| 1 | 3 | 0.33 |", 1), encoding="utf-8")

    def first_stage_failed(fx):
        _note(fx, "set-01", "run-04").update(first_bad_stage="intake", last_good_stage="")

    def judge_keys(model=NONE, runner=NONE, cost=NONE):
        # 2A-09: the wave-2a binding keys (AC-B12, AC-B13)
        def mutate(fx):
            fx["binding"]["binding"].update(judge_model=model, judge_runner=runner, judge_cost=cost,
                                            embedding_model=NONE)
        return mutate

    def judge_check(model, runner):
        def mutate(fx):
            judge_keys(model, runner)(fx)
            fx["extra"]["eval/evidence/measure/F02/check.toml"] = (
                'failure = "F02"\nkind = "judge"\nfile = "judge-prompt.md"\n')
        return mutate

    L = "eval/failure-list.md"
    V = "eval/prompt-versions.md"
    S1 = "eval/evidence/sets/set-01/"
    fixtures = [
        ("pass", "a complete workspace with a clean fixed recount passes", None, None, None, 0, None, "FAIL"),
        ("pass", "an empty last good stage when the first stage failed passes", first_stage_failed, None, None, 0, None, "FAIL"),
        # W12: ledger rules
        ("ledger", "the ledger is missing", None, drop(L), None, 1, "failure-list.md is missing", None),
        ("ledger", "frontmatter type is not failure-taxonomy", None,
         lambda f: _replace(f, L, "type: failure-taxonomy", "type: notes"), None, 1, "type: failure-taxonomy", None),
        ("ledger", "ledger_schema is neither 1 nor 2 (AC-L4, AC-L10)", None,
         lambda f: _replace(f, L, "ledger_schema: 1", "ledger_schema: 7"), None, 1, "ledger_schema", None),
        ("ledger", "two toml blocks", None,
         lambda f: f.__setitem__(L, f[L] + "\n```toml\nx = 1\n```\n"), None, 1, "exactly one fenced toml block", None),
        ("ledger", "the toml block does not parse", None,
         lambda f: _replace(f, L, "[[failure]]", "[[failure"), None, 1, "does not parse", None),
        ("ledger", "a classified row without a definition", set_ledger("F02", definition=""), None, None, 1,
         "one-line definition", None),
        ("ledger", "a typed count in a row", set_ledger("F01", count=3), None, None, 1, "unknown field", None),
        ("ledger", "a later-wave state", set_ledger("F02", state="frozen"), None, None, 1, "not a wave-1 state", None),
        ("ledger", "an illegal transition", illegal_transition, None, None, 1, "observed → classified", None),
        ("ledger", "a fixed row that is not a specification failure", set_ledger("F01", **{"class": "generalization"}),
         None, None, 1, "must be class specification", None),
        ("ledger", "a priority without a reason", set_ledger("F02", priority=2), None, None, 1, "priority_reason", None),
        ("ledger", "a duplicate id", dup_id, None, None, 1, "duplicate id", None),
        ("ledger", "a deleted row leaves an id gap", remove_f03, None, None, 1, "missing F03", None),
        ("ledger", "a retired row points at a missing target", set_ledger("F03", retired_into=["F09"]), None, None, 1,
         "F09", None),
        ("ledger", "a history event decided by a model",
         lambda fx: _row(fx, "F02")["history"][1].update(by=_FXM), None, None, 1, "history entry 2: by", None),
        ("ledger", "a history event by an unlisted person",
         lambda fx: _row(fx, "F02")["history"][0].update(by="human:zed"), None, None, 1, "human:zed", None),
        ("ledger", "a stale generated table", None, None, stale_table, 1, "generated table differs", None),
        ("ledger", "the table markers are missing", None,
         lambda f: _replace(f, L, MARK_BEGIN + "\n", ""), None, 1, "markers", None),
        # W13: evidence rules
        ("evidence", "sample.csv with an invalid version_status",
         lambda fx: fx["sets"]["set-01"]["sample"][0].update(version_status="maybe"), None, None, 1, "version_status", None),
        ("evidence", "sample.csv with a wrong header", None,
         lambda f: _replace(f, S1 + "sample.csv", "host_tags,query", "host_tags"), None, 1, "header", None),
        ("evidence", "notes.csv: a reader label written by a model",
         lambda fx: _note(fx, "set-01", "run-01").update(author=_FXM), None, None, 1, "person-only", None),
        ("evidence", "notes.csv: an unlisted person",
         lambda fx: _note(fx, "set-01", "run-01").update(author="human:zed"), None, None, 1, "human:zed", None),
        ("evidence", "labels.csv: checked by a model",
         lambda fx: _label(fx, "set-01", "run-01", "F01").update(checked_by=_FXM), None, None, 1, "checked_by is model", None),
        ("evidence", "set.toml: approved by a model",
         lambda fx: fx["sets"]["set-01"]["toml"].update(approved_by=_FXM), None, None, 1, "approved_by", None),
        ("evidence", "set.toml: a round closed by a model",
         lambda fx: fx["sets"]["set-01"]["toml"]["round"][0].update(closed_by=_FXM), None, None, 1, "closed_by", None),
        ("evidence", "set.toml without a seed",
         lambda fx: fx["sets"]["set-01"]["toml"].pop("seed"), None, None, 1, "seed", None),
        ("evidence", "predictions.md written by a model",
         lambda fx: fx["extra"].__setitem__(S1 + "predictions.md", f"---\nauthor: {_FXM}\nat: 2026-12-01\n---\n\nno prediction\n"),
         None, None, 1, "predictions.md", None),
        ("evidence", "a label counted without checked_by",
         lambda fx: _label(fx, "set-01", "run-03", "F01").update(checked_by=""), None, None, 1, "without checked_by", None),
        ("evidence", "a stage that is not in [chain].stages",
         lambda fx: _note(fx, "set-01", "run-01").update(first_bad_stage="deploy"), None, None, 1, "deploy", None),
        ("evidence", "a last good stage that does not come before the first bad stage",
         lambda fx: _note(fx, "set-01", "run-04").update(first_bad_stage="author", last_good_stage="replay"),
         None, None, 1, "does not come before", None),
        ("evidence", "a reader fail without a first bad stage",
         lambda fx: _note(fx, "set-01", "run-01").update(first_bad_stage=""), None, None, 1, "first_bad_stage", None),
        ("evidence", "a stage named while the binding has no [chain]", no_chain, None, None, 1, "[chain]", None),
        ("evidence", "a closed round with PENDING HUMAN cells",
         lambda fx: _note(fx, "set-01", "run-03").update(second_note=PENDING), None, None, 1,
         "closed but still has PENDING HUMAN", None),
        ("evidence", "a closed round with no marks for a row named before its close",
         lambda fx: fx["sets"]["set-02"].update(labels=[r for r in fx["sets"]["set-02"]["labels"]
                                                        if r["failure_id"] != "F02"]),
         None, None, 1, "missing labels: run-11/F02", None),
        ("evidence", "a closed round with no label rows at all",
         lambda fx: fx["sets"]["set-02"].update(labels=[]), None, None, 1, "missing labels", None),
        ("evidence", "a closed round with a missing label", remove_label("set-01", "run-05", "F02"), None, None, 1,
         "missing label", None),
        ("evidence", "a closed round with an unread trace", remove_note("set-01", "run-06"), None, None, 1,
         "run-06 has no reader label", None),
        ("evidence", "a closed round without its rounds.md section",
         lambda fx: fx["sets"]["set-01"].update(rounds_md=None), None, None, 1, "rounds.md", None),
        ("evidence", "an excluded file under evidence_home",
         lambda fx: fx["extra"].__setitem__(S1 + ".env", "TOKEN=x\n"), None, None, 1, ".env", None),
        ("evidence", "an example trace that is in no set", set_ledger("F02", examples=["run-99"]), None, None, 1,
         "run-99", None),
        ("evidence", "an example trace that is not labeled present", set_ledger("F02", examples=["run-05"]), None, None, 1,
         "not labeled present", None),
        ("evidence", "notes recorded before a person approved the set",
         lambda fx: fx["sets"]["set-01"]["toml"].update(approved_by=PENDING), None, None, 1, "before a person approved", None),
        ("evidence", "a clean trace while agent_repo is <none>",
         lambda fx: fx["binding"]["binding"].update(agent_repo=NONE), None, None, 1, "AC-D3", None),
        # W13: warnings, exit 0
        ("warn", "evidence_home inside a Git work tree (R6)", r6, None, None, 0, "inside a Git work tree", None),
        ("warn", "evidence_in_git = true silences R6", r6_silenced, None, None, 0, None, "inside a Git work tree"),
        ("warn", "a trace path that cannot be reached", None, drop_trace("run-05"), None, 0, "cannot be reached", None),
        ("warn", "PENDING HUMAN in an open round", pending_open_round, None, None, 0, "PENDING HUMAN cell", None),
        # W14: versions and recounts
        ("versions", "a version id with no entry in the list",
         lambda fx: fx["versions"].pop(1), None, None, 1, "AC-D1", None),
        ("versions", "a version entry confirmed by a model",
         lambda fx: fx["versions"][1].update(confirmed_by=_FXM), None, None, 1, "confirmed_by", None),
        ("versions", "the version list is missing", None, drop(V), None, 1, "prompt-versions.md is missing", None),
        ("versions", "a duplicate version label",
         lambda fx: fx["versions"][1].update(label="v1 baseline"), None, None, 1, "duplicate label", None),
        ("versions", "a drafted entry still waiting for the person (no set holds it)",
         lambda fx: fx["versions"].append(
             {"id": "333333333333", "label": PENDING, "commits": ["c3"], "previous": "222222222222",
              "changed": "Drafted from version diff.", "drafted_by": _FXM, "confirmed_by": PENDING}),
         None, None, 1, "waits for a person's label", None),
        ("recount", "fix.diff with an extra change",
         lambda fx: fx["recounts"]["F01-1"].update(fix_diff=_FIX_DIFF_EXTRA_LINE), None, None, 1, "lines differ", None),
        ("recount", "an extra changed file between the versions",
         lambda fx: fx["recounts"]["F01-1"].update(version_diff=_VERSION_DIFF_EXTRA_FILE), None, None, 1,
         "not in fix.diff", None),
        ("recount", "an after rate that did not drop", rate_not_dropped, None, None, 1, "not lower", None),
        ("recount", "a decision by a model",
         lambda fx: fx["recounts"]["F01-1"]["toml"].update(decided_by=_FXM), None, None, 1, "decided_by", None),
        ("recount", "before and after differ in model", model_differs, None, None, 1, "same agent and model", None),
        ("recount", "an uncertain after group", uncertain_after, None, None, 1, "not clean", None),
        ("recount", "version-diff.txt for other versions",
         lambda fx: fx["recounts"]["F01-1"].update(version_diff=_VERSION_DIFF.replace("222222222222", "333333333333")),
         None, None, 1, "version-diff.txt", None),
        # 2A-18: DR-1 as amended (S3-A): the rates count only the queries both groups cover
        ("recount", "an after trace whose query the before group lacks is left out of the rates (DR-1 (4))",
         after_has_other_query, None, None, 0, None, "FAIL"),
        ("recount", "with no query in both groups, DR-1 (4) cannot hold", no_shared_query, None, None, 1,
         "no query is in both groups", None),
        # 2A-09: the judge keys (AC-B12, AC-B13)
        ("binding", "a binding holding judge_runner, judge_cost and embedding_model passes",
         judge_keys("judge-model-1", "subagents", "about $0.01 per call"), None, None, 0, None, "FAIL"),
        ("binding", "a judge check while judge_model is <none> fails", judge_check(NONE, "subagents"), None, None, 1,
         "judge_model is <none>", None),
        ("binding", "a judge check while judge_runner is <none> fails", judge_check("judge-model-1", NONE), None, None,
         1, "judge_runner is <none>", None),
    ]
    return fixtures, no_chain_no_stages


def _fx2_case(tmp, name, mutate=None, post=None, after=None, refresh=True):
    """A wave-2a fixture: the calculator core's workspace (F02 frozen, with its files), mutated."""
    fx = CORE.fx2_base()
    if mutate:
        mutate(fx)
    files = CORE.fx2_render(fx)
    if post:
        post(files)
    root = tmp / ("w2-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"))[:120]
    _fx_write(root, files, fx["dirs"])
    if refresh:
        _run(["report", "--write", "--root", str(root)])
    if after:
        after(root)
    return root


def _schema2_fixtures():
    """2A-10: ledger schema 2 (AC-L10 to AC-L13, AC-L17). (group, name, mutate, post, after, exit, needle, absent)."""
    W2 = "eval/rubric-F02.md"

    def f02(fx):
        return _row(fx, "F02")

    def w(fx):
        return fx["w2"]["F02"]

    to_state = CORE.fx_to_state

    def unfreeze(fx):
        f02(fx)["state"] = "tuned"
        f02(fx)["history"].append(_h(CORE._t(16, 10), "unfrozen", "tuned", why="The test showed a blind spot."))

    def skip_rubric_agreed(fx):
        f02(fx)["history"] = [h for h in f02(fx)["history"] if h["event"] != "rubric_agreed"]

    def add_event(event, state=None):
        def mutate(fx):
            if state:
                to_state(state)(fx)
            row = f02(fx)
            row["history"].append(_h(CORE._t(17, 10), event, row["state"], why="The person's words."))
        return mutate

    def date_only(fx):
        next(h for h in f02(fx)["history"] if h["event"] == "rubric_agreed")["at"] = _D(2026, 12, 10)

    def drop_label_rows(tid):
        return lambda fx: w(fx).__setitem__("labels", [r for r in w(fx)["labels"] if r["trace_id"] != tid])

    def no_fail_labels(fx):
        to_state("labeled")(fx)
        for r in w(fx)["labels"]:
            if r["label"] == "fail":
                r.update(label="defer", reason="")

    def set_rubric(**kw):
        return lambda fx: w(fx)["rubric"].update(kw)

    def del_rubric(key):
        return lambda fx: w(fx)["rubric"].pop(key)

    def set_split(**kw):
        return lambda fx: w(fx)["split"]["toml"].update(kw)

    def set_check(**kw):
        return lambda fx: w(fx)["check"]["toml"].update(kw)

    def drop_run(name):
        return lambda fx: w(fx)["runs"].pop(name)

    return [
        ("schema 2", "a frozen row with its rubric, labels, split, check and runs passes", None, None, None, 0, None,
         "FAIL"),
        ("schema 2", "a row in rubric agreed with only its rubric and labels passes", to_state("rubric agreed"), None,
         None, 0, None, "FAIL"),
        ("schema 2", "a reopen (frozen → tuned, unfrozen) passes", unfreeze, None, None, 0, None, "FAIL"),
        ("schema 2", "a wave-2a state in a schema-1 ledger fails (AC-L10)", lambda fx: fx.update(schema="1"), None,
         None, 1, "ledger_schema: 1", None),
        ("schema 2", "ledger_schema 3 fails (AC-L10)", lambda fx: fx.update(schema="3"), None, None, 1,
         "ledger_schema: 1 or ledger_schema: 2", None),
        ("schema 2", "a wave-2a state whose class is not generalization fails (AC-L11)",
         lambda fx: f02(fx).update(**{"class": "specification"}), None, None, 1, "must be class generalization", None),
        ("schema 2", "a transition AC-L12 does not allow fails", skip_rubric_agreed, None, None, 1,
         "labeled moves classified → labeled", None),
        ("schema 2", "piles_amended on a row that is not split fails", add_event("piles_amended"), None, None, 1,
         "piles_amended applies only to a split row", None),
        ("schema 2", "rubric_revised on a classified row fails", add_event("rubric_revised", "classified"), None, None,
         1, "rubric_revised applies only to a row in a wave-2a state", None),
        ("schema 2", "a wave-2a event with a date and no time fails", date_only, None, None, 1, "UTC date and time",
         None),
        ("schema 2", "a reserved wave-3 state fails", lambda fx: f02(fx).update(state="gated"), None, None, 1,
         "reserved for wave 3", None),
        ("schema 2", "a row in a wave-2a state is counted: its examples are checked (AC-L17)",
         lambda fx: f02(fx).update(examples=["run-05"]), None, None, 1, "not labeled present", None),
        ("requirements", "rubric agreed without its rubric fails (AC-L13)", None,
         lambda f: f.__setitem__(W2, None), None, 1, "needs rubric-F02.md", None),
        ("requirements", "a rubric whose agreed_by is not its expert fails (AC-L13)", set_rubric(agreed_by="human:ben"),
         None, None, 1, "agreed_by must be its expert", None),
        ("requirements", "a rubric without shows fails (AC-L13)", del_rubric("shows"), None, None, 1,
         "must name shows", None),
        ("requirements", "a rubric without check_kind fails (AC-L13)", del_rubric("check_kind"), None, None, 1,
         "must name check_kind", None),
        ("requirements", "an example with no contract row fails (AC-L13, AC-A5)", drop_label_rows("run-21"), None, None,
         1, "no contract row", None),
        ("requirements", "labeled without a fail by the expert fails (AC-L13)", no_fail_labels, None, None, 1,
         "at least one pass and one fail", None),
        ("requirements", "split without a person's approval fails (AC-L13)", set_split(approved_by=PENDING), None,
         None, 1, "split.toml must carry a person's approved_by", None),
        ("requirements", "split without piles.csv fails (AC-L13)",
         lambda fx: w(fx)["split"].update(piles_csv=False), None, None, 1, "piles.csv must hold the split", None),
        ("requirements", "tuned without a person's approval of the check fails (AC-L13)",
         set_check(approved_by=PENDING), None, None, 1, "check.toml must carry a person's approved_by", None),
        ("requirements", "tuned on check text the person did not approve fails (DR-7)",
         set_check(approved_check="000000000000"), None, None, 1,
         "approved check '000000000000' is not the current check id", None),
        ("requirements", "tuned without a development run fails (AC-L13, DR-7)", drop_run("dev-01"), None, None, 1,
         "has no development run", None),
        ("requirements", "a judge tuned with 2 stability runs fails (AC-L13, DR-7)", drop_run("stab-03"), None, None,
         1, "3 to 5 stability runs", None),
        ("requirements", "frozen on a check id that is not the current one fails (AC-L13)",
         set_check(frozen_check="000000000000"), None, None, 1, "frozen_check must equal the current check id", None),
    ]


def cmd_selftest():
    results = []

    def record(group, name, ok, detail):
        results.append((ok, group, name, detail))

    with tempfile.TemporaryDirectory(prefix="eval_ledger_selftest_") as tmpname:
        tmp = Path(tmpname)
        fixtures, no_chain_no_stages = _selftest_fixtures()

        # W10: the binding (exit 2)
        root = tmp / "binding-missing"
        root.mkdir()
        code, out, err = _run(["check", "--root", str(root)])
        record("binding", "no binding exits 2", code == 2 and "no .eval/binding.toml" in err, f"exit {code}")
        for name, edit, needle in (
            ("a malformed binding exits 2", lambda t: t.replace("[binding]", "[binding", 1), "malformed"),
            ("an incomplete binding (no labelers) exits 2",
             lambda t: re.sub(r"(?m)^labelers = .*\n", "", t), "labelers"),
            ("a bad *_at value exits 2",
             lambda t: t.replace('agent_at = "verdict.json:provenance.agent"', 'agent_at = "verdict.json"'), "agent_at"),
            ("an unknown key exits 2", lambda t: t.replace("[pin]\n", "[pin]\nagnet = \"x\"\n", 1), "agnet"),
        ):
            root = _fx_case(tmp, "binding " + name, refresh=False)
            bpath = root / ".eval" / "binding.toml"
            bpath.write_text(edit(bpath.read_text(encoding="utf-8")), encoding="utf-8")
            code, out, err = _run(["check", "--root", str(root)])
            record("binding", name, code == 2 and needle in err, f"exit {code}: {_first_problem(err + out)}")

        # W12-W14: one fixture per rule
        for group, name, mutate, post, after, want, needle, absent in fixtures:
            root = _fx_case(tmp, f"{group} {name}", mutate, post, after)
            code, out, err = _run(["check", "--root", str(root)])
            text = out + err
            ok = code == want and (needle is None or needle in text) and (absent is None or absent not in text)
            detail = f"exit {code}" if ok else f"exit {code}, wanted {want} with {needle!r}: {_first_problem(text)}"
            record(group, name, ok, detail)

        # 2A-10: ledger schema 2; then the calculator core's own fixtures (eval_measure.py)
        for group, name, mutate, post, after, want, needle, absent in _schema2_fixtures() + CORE.selftest_fixtures():
            root = _fx2_case(tmp, f"{group} {name}", mutate, post, after)
            code, out, err = _run(["check", "--root", str(root)])
            text = out + err
            ok = code == want and (needle is None or needle in text) and (absent is None or absent not in text)
            detail = f"exit {code}" if ok else f"exit {code}, wanted {want} with {needle!r}: {_first_problem(text)}"
            record(group, name, ok, detail)

        CORE.selftest_commands(tmp, _fx2_case, _run, record)
        CORE.selftest_report(tmp, _fx2_case, _fx_case, _run, record)
        CORE.selftest_read_only(tmp, _fx2_case, _run, record)

        # 2A-18: the recount line on the shared queries, with the rest listed
        def other_queries(fx):
            for n in range(14, 20):
                _add_after_trace(fx, f"run-{n}", f"tests/other-{n}.md", present=True)
        root = _fx_case(tmp, "report recount shared queries", other_queries)
        code, out, _ = _run(["report", "--set", "set-01", "--root", str(root)])
        line = next((x for x in out.splitlines() if x.startswith("recount F01-1")), "")
        ok = (code == 0 and "on the queries both groups cover: before 2 of 3, after 0 of 3; DR-1 holds" in line
              and "after run-14 (query tests/other-14.md; F01 present)" in out)
        record("recount", "report gives the recount's rates on the shared queries and lists the rest (DR-1, AC-I13)",
               ok, f"exit {code}: {line[:120]}")

        # W15: report
        root = _fx_case(tmp, "report known counts")
        code, out, err = _run(["report", "--set", "set-01", "--root", str(root)])
        missing = [n for n in _FX_REPORT_LINES if n not in out]
        record("report", "known counts, tally, stop rule and recount for set-01", code == 0 and not missing,
               f"exit {code}" + (f"; missing {missing[0][:80]!r}" if missing else ""))

        ledger = root / "eval" / "failure-list.md"
        first = ledger.read_bytes()
        code, _, _ = _run(["report", "--write", "--root", str(root)])
        record("report", "a second --write changes nothing", code == 0 and ledger.read_bytes() == first, f"exit {code}")

        root = _fx_case(tmp, "report write markers", refresh=False)
        ledger = root / "eval" / "failure-list.md"
        before = ledger.read_bytes().decode()
        code, _, _ = _run(["report", "--write", "--root", str(root)])
        after_text = ledger.read_bytes().decode()

        def outside(t):
            return t.split(MARK_BEGIN)[0], t.split(MARK_END)[-1]

        ok = code == 0 and before != after_text and MARK_BEGIN in after_text and outside(before) == outside(after_text)
        record("report", "--write replaces only the marked block", ok, f"exit {code}")

        root = _fx_case(tmp, "report no chain", no_chain_no_stages)
        code, out, _ = _run(["report", "--set", "set-01", "--root", str(root)])
        ccode, cout, _ = _run(["check", "--root", str(root)])
        record("report", "no [chain]: no stage tally, and check passes",
               code == 0 and "stage tally" not in out and ccode == 0, f"report exit {code}, check exit {ccode}")

        # DR-2 on a later set: a failure type is new in a round only when no earlier round of the set,
        # and no set before it in name order, marked it
        def later_set_names_f05(fx):
            fx["ledger"].append(_fx_row("F05", "named", "Upload never confirmed",
                                        "The script moves on before the upload it started has finished.", ["run-11"],
                                        history=[_h(_D(2026, 12, 8), "created", "named", by="human:ben")]))
            s2 = fx["sets"]["set-02"]
            s2["labels"] += _fx_labels([r["trace_id"] for r in s2["sample"]], {("run-11", "F05")},
                                       author="human:ben", checked="human:ben", failures=("F05",))
            s2["rounds_md"] = s2["rounds_md"].replace("- Failure types: none added", "- Failure types: added F05")

        def stop_line(tree, set_name):
            code, out, _ = _run(["report", "--set", set_name, "--root", str(tree)])
            return code, next((x for x in out.splitlines() if x.startswith("stop rule")), "(no stop-rule line)")

        base = _fx_case(tmp, "report stop rule on a later set, nothing new")
        root = _fx_case(tmp, "report stop rule on a later set, one new row", later_set_names_f05)
        ccode, cout, _ = _run(["check", "--root", str(root)])
        stop = "stop rule (DR-2): not reached: "
        wanted = [((base, "set-02"), stop + "0 reader-fail traces of 20; round 1 added no new failure type"),
                  ((root, "set-02"), stop + "0 reader-fail traces of 20; round 1 added 1 new failure type: F05"),
                  ((root, "set-01"), stop + "3 reader-fail traces of 20; round 1 added 2 new failure types: F01, F02")]
        bad = [f"{s}: {got!r}" for (tree, s), want in wanted for got in [stop_line(tree, s)] if got != (0, want)]
        record("report", "a later set's round adds as new only the rows no earlier round or set marked (DR-2)",
               not bad and ccode == 0,
               f"check exit {ccode}" + (f"; {bad[0][:120]}" if bad else "") + ("" if ccode == 0 else f"; {_first_problem(cout)}"))

        # W11: version id and version diff in a temporary Git repository
        vroot = tmp / "version"
        try:
            c1, c2, c3, c4 = _git_fixture_repo(vroot / "repo")
            git_ok = True
        except (OSError, subprocess.CalledProcessError) as exc:
            git_ok = False
            record("version", "git is available to build the fixture repository", False, str(exc)[:120])
        if git_ok:
            fx = _fx_base()
            fx["binding"]["binding"]["agent_repo"] = "repo"
            _fx_write(vroot, {".eval/binding.toml": _toml(fx["binding"])})
            for name, ref, want in (("the known answer at the first commit", c1, _KNOWN_ID_C1),
                                    ("a docs-only commit keeps the id", c2, _KNOWN_ID_C1),
                                    ("a helper change gives a new id", c3, _KNOWN_ID_C3)):
                code, out, err = _run(["version", "id", "--commit", ref, "--root", str(vroot)])
                record("version", name, code == 0 and out.strip() == want, f"exit {code}, got {out.strip() or err.strip()[:80]}")
            code, out, err = _run(["version", "diff", "--before", c2, "--after", c3, "--root", str(vroot)])
            ok = (code == 0 and "M tools/helper.py" in out and "+    return 2" in out
                  and f"before: {c2} version {_KNOWN_ID_C1}" in out and "changed files within version_files: 1" in out)
            record("version", "version diff lists the changed file and its lines", ok, f"exit {code}")
            code, out, err = _run(["version", "diff", "--before", c3, "--after", c4, "--root", str(vroot)])
            ok = (code == 0 and "A tools/secret_settings.py" in out and "lines not shown" in out
                  and "diff --git a/tools/secret_settings.py b/tools/secret_settings.py" in out
                  and _FX_SECRET_LINE not in out and _FX_SECRET_LINE not in err)
            record("version", "version diff names an excluded file but never shows its lines (AC-T1)", ok,
                   f"exit {code}")
            vd = parse_unified_diff(out)
            record("version", "an excluded file still counts as changed for DR-1 (3)",
                   vd.get("tools/secret_settings.py") == ({}, {}), f"parsed {sorted(vd)}")
            code, out, err = _run(["version", "id", "--commit", "deadbeef", "--root", str(vroot)])
            record("version", "a commit that is not found exits 1", code == 1 and "not found" in out, f"exit {code}")

            snap = _snapshot(vroot)
            _run(["version", "id", "--commit", c1, "--root", str(vroot)])
            _run(["version", "diff", "--before", c1, "--after", c3, "--root", str(vroot)])
            record("read-only", "version id and version diff write nothing", _snapshot(vroot) == snap, "tree unchanged")

            scope = tmp / "version-scope"
            fx["binding"]["binding"]["agent_repo"] = str(vroot / "repo")
            fx["binding"]["binding"]["prompt_files"] = ["prompts/*", "docs/*"]
            _fx_write(scope, {".eval/binding.toml": _toml(fx["binding"])})
            code, out, err = _run(["version", "id", "--commit", c1, "--root", str(scope)])
            record("version", "a prompt file outside version_files exits 2", code == 2 and "docs/readme.md" in err,
                   f"exit {code}: {_first_problem(err + out)}")

        # A closed round's grid: dates carry no time, so a row named on the closing day may come
        # after the close; only rows counted on an earlier day are required of the round.
        named_close_day = {"id": "F09", "history": [_h(_D(2026, 12, 3), "created", "observed"),
                                                    _h(_D(2026, 12, 8), "named", "named")]}
        record("evidence", "a row named on the day a round closes is not required of that round",
               not counted_at(named_close_day, _D(2026, 12, 8)) and counted_at(named_close_day, _D(2026, 12, 9)),
               "counted_at on the closing day and the day after")
        retired_close_day = {"id": "F09", "history": [_h(_D(2026, 12, 1), "created", "named"),
                                                      _h(_D(2026, 12, 8), "retired", "retired")]}
        fixed_close_day = {"id": "F09", "history": [_h(_D(2026, 12, 1), "created", "named"),
                                                    _h(_D(2026, 12, 2), "classified", "classified"),
                                                    _h(_D(2026, 12, 8), "fixed", "fixed")]}
        record("evidence", "a row retired on the day a round closes is not required; one fixed that day is",
               not counted_at(retired_close_day, _D(2026, 12, 8)) and counted_at(retired_close_day, _D(2026, 12, 7))
               and counted_at(fixed_close_day, _D(2026, 12, 8)),
               "counted_at for a merge and a fix on the closing day")

        # W16: check and plain report write nothing
        root = _fx_case(tmp, "read only")
        snap = _snapshot(root)
        _run(["check", "--root", str(root)])
        record("read-only", "check writes nothing", _snapshot(root) == snap, "tree unchanged")
        _run(["report", "--set", "set-01", "--root", str(root)])
        _run(["report", "--root", str(root)])
        record("read-only", "report without --write writes nothing", _snapshot(root) == snap, "tree unchanged")

    width = max(len(f"{g}: {n}") for _, g, n, _ in results)
    for ok, group, name, detail in results:
        print(f"{'ok  ' if ok else 'FAIL'}  {f'{group}: {name}':<{width}}  {detail}")
    bad = sum(1 for r in results if not r[0])
    print(f"\neval_ledger selftest: {len(results) - bad} of {len(results)} fixtures as expected")
    return 1 if bad else 0


# ======================================================================
# Command line
# ======================================================================

def main(argv=None):
    parser = argparse.ArgumentParser(prog="eval_ledger.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--binding", help="path to the binding (default: .eval/binding.toml, walking up from --root)")
        sp.add_argument("--root", default=".", help="where to start looking for .eval/ (default: the current directory)")

    common(sub.add_parser("check", help="validate the ledger, the version list and the evidence"))
    rp = sub.add_parser("report", help="print counts, the stage tally, the stop rule and recounts")
    common(rp)
    rp.add_argument("--set", dest="set_name", help="the set to count (default: the latest approved set)")
    rp.add_argument("--write", action="store_true", help="refresh the generated table in failure-list.md")
    vp = sub.add_parser("version", help="version ids over version_files (git ls-tree and git diff only)")
    vsub = vp.add_subparsers(dest="vcmd", required=True)
    vi = vsub.add_parser("id", help="the version id at one commit")
    common(vi)
    vi.add_argument("--commit", required=True)
    vd = vsub.add_parser("diff", help="what changed within version_files between two commits")
    common(vd)
    vd.add_argument("--before", required=True)
    vd.add_argument("--after", required=True)
    sub.add_parser("selftest", help="prove every rule on fixtures in a temporary folder")
    mp = sub.add_parser("measure", help="the wave-2a numbers, from the calculator core (eval_measure.py); "
                                        "they refuse what the keystone forbids and write nothing")
    msub = mp.add_subparsers(dest="mcmd", required=True)
    ml = msub.add_parser("labels", help="the expert's rubric labels against the target for the rubric's kind")
    common(ml)
    ml.add_argument("--failure", required=True)
    ms = msub.add_parser("split", help="the piles by DR-6, with the derived seed (it takes no seed)")
    common(ms)
    ms.add_argument("--failure", required=True)
    ms.add_argument("--training-share", type=float, dest="training_share",
                    help="a judge's training share, 0.10 to 0.20 (default 0.20; a code check's is 0)")
    ms.add_argument("--resplit", action="store_true", help="a re-split after unsplit: keep every earlier pile")
    ms.add_argument("--csv", action="store_true", help="print piles.csv's rows exactly")
    mpl = msub.add_parser("plan", help="a run's traces and number of calls, or its refusals")
    common(mpl)
    mpl.add_argument("--failure", required=True)
    mpl.add_argument("--purpose", required=True, choices=["dev", "stability", "test", "measured"])
    mpl.add_argument("--set", dest="set_name", help="the measured set, for --purpose measured")
    mr = msub.add_parser("rates", help="TPR and TNR on one run, with its misses")
    common(mr)
    mr.add_argument("--failure", required=True)
    mr.add_argument("--run", required=True)
    mst = msub.add_parser("stability", help="the flips between a judge's 3 to 5 stability runs")
    common(mst)
    mst.add_argument("--failure", required=True)
    mst.add_argument("--check", help="the check id (default: the current one)")
    mst.add_argument("--run", action="append", help="a stability run to read (repeat; default: every one of the check)")
    msh = msub.add_parser("shown", help="the expert's view of one trace while labeling: the core's shown text")
    common(msh)
    msh.add_argument("--failure", required=True)
    msh.add_argument("--trace", required=True)
    mc = msub.add_parser("correct", help="the corrected rate per group, its 95% range and its reading (DR-8)")
    common(mc)
    mc.add_argument("--failure", required=True)
    mc.add_argument("--run", required=True, help="a measured run")
    args = parser.parse_args(argv)

    if args.cmd == "selftest":
        return cmd_selftest()
    try:
        b = load_binding(args.binding, Path(args.root))
        if args.cmd == "check":
            return cmd_check(b)
        if args.cmd == "report":
            return cmd_report(b, args.set_name, args.write)
        if args.cmd == "measure":
            return CORE.cmd_measure(b, args)
        if args.vcmd == "id":
            return cmd_version_id(b, args.commit)
        return cmd_version_diff(b, args.before, args.after)
    except BindingError as exc:
        print(f"eval_ledger: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
