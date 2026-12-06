#!/usr/bin/env python3
"""The axial-coding decision log, for AC-X3 and AC-X9 to AC-X14 of the wave-1 spec.

Usage (the binding is found by walking up from the working directory, or given by --binding):

  python3 ax_log.py check  --set SET                    the log is well formed
  python3 ax_log.py state  --set SET [--round N]        the latest decision per item
  python3 ax_log.py export --set SET [--round N] [--out FILE]
                                                        the export JSON, built from the log on disk
  python3 ax_log.py record --set SET [--round N] [--write] [--marks-by model:<id>]
                                                        apply the latest decisions to the ledger and labels.csv
  python3 ax_log.py selftest                            run the fixtures (no workspace needed)

The log is `<evidence_home>/sets/<set>/axial-coding-events.jsonl`. Only ax_serve.py appends
to it, and nothing edits or removes a line. The server writes schema
`eval.axial_coding.event/2`; `check` reads the pilot's `/1` lines too. The latest decision
line for an item is that item's current decision. An item is a row's wording, a row's class,
one trace's mark for one row, a draft group, or the round's close.

Who a line names (AC-N12): a decision line carries the binding's `human:<id>`. Every other
line (session start or end, export) holds no decision, so a `/2` line carries
`author = "unattributed"`. A `model:` author fails on every line.

Draft groups (AC-X14) come from the `json` block of `proposals-r<N>.md` that has "groups":
each draft group (id P1, P2, ...) and each note the draft could not place (id U<k>). The
person decides each one in the form: accept, edit, merge, split or reject. `record` applies
group decisions only once every draft group and unplaced note has one, so the new rows' ids
follow the draft's order and the same log always yields the same ids:
  - accept or edit: one new row in `named` (the next unused id), its members as `examples`,
    with a `created` history entry;
  - merge into a draft group: its members join that group's row, with an `examples` entry;
    merge into a counted row: that row's `examples` grow, with an `examples` entry;
  - split: one new row per part, each with `created` and `split` entries;
  - reject: no change.
Every entry's `why` names the draft group and quotes the person's words, or the option they
picked. A decision made on a draft that has changed since is a conflict, and so is a merge into
a group that was rejected or split, or a loop of merges: then no group decision is applied.
With `--marks-by model:<id>`, `record` also drafts every missing mark of the round, for every
counted row: present 1 for the row's examples and 0 elsewhere, authored by that model and
unchecked, so the person checks each one in the form (AC-X5).

Every other decision carries `seen`, the value the form showed. `record` applies it only when
the file still holds that value; a value changed outside the form is a conflict and is left
alone (AC-X11). Without `--write` it only prints what it would do. With `--write` it backs up
the ledger and labels.csv, writes them, adds one line to `<authored_home>/log.md` when the
ledger changed, then runs `eval_ledger.py report --write` and `eval_ledger.py check`.

This script writes no mark, class, wording or group of its own: only a person's logged
decision, and with --marks-by the model's draft marks, which stay unchecked. It reads no
trace file. The round's close is only reported: the scribe writes set.toml and rounds.md from
`report` (AC-X8). Exit codes: 0 sound, 1 a problem was found (check) or a conflict was listed
(record), 2 the binding, the set or the ledger is missing.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True
if (_here := __import__("os").path.dirname(__import__("os").path.abspath(__file__))) not in sys.path:
    sys.path.insert(0, _here)  # the sibling scripts import under python -I (or -P) too

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import tomllib

HERE = pathlib.Path(__file__).resolve().parent
LEDGER_SCRIPT = HERE.parent.parent / "eval-lifecycle" / "scripts" / "eval_ledger.py"

SCHEMA_V1 = "eval.axial_coding.event/1"
SCHEMA = "eval.axial_coding.event/2"
SCHEMAS = (SCHEMA_V1, SCHEMA)
PROPOSALS_SCHEMA = "eval.axial_coding.proposals/1"
LOG_NAME = "axial-coding-events.jsonl"
EVENTS = ("session_started", "row_worded", "row_sorted", "mark_checked", "group_decided", "round_close", "exported", "session_ended")
DECISIONS = ("row_worded", "row_sorted", "mark_checked", "group_decided", "round_close")
GROUP_DECISIONS = ("accept", "edit", "merge", "split", "reject")
UNATTRIBUTED = "unattributed"
CLASSES = ("specification", "generalization")
WAVE2A = ("rubric agreed", "labeled", "split", "tuned", "frozen")  # ledger schema 2
COUNTED = ("named", "classified", "fixed") + WAVE2A  # AC-L17: a row in a wave-2a state counts as a classified row
HUMAN = re.compile(r"^human:[A-Za-z0-9._-]+$")
MODEL = re.compile(r"^model:[A-Za-z0-9._-]+$")
LABELS_HEADER = ["trace_id", "round", "failure_id", "present", "author", "checked_by"]
ROW_KEYS = ["id", "name", "definition", "examples", "state", "class", "priority", "priority_reason",
            "retired_into", "retired_reason", "fix", "drafted_by"]
HIST_KEYS = ["at", "event", "to", "by", "why"]
TOML_BLOCK = re.compile(r"```toml\n(.*?)```", re.S)
JSON_BLOCK = re.compile(r"```json\n(.*?)```", re.S)
MARKER = re.compile(r"draft group (\S+) \((\S+) round (\d+)\)")
MAX_TEXT = 2000


class SetupError(Exception):
    pass


# ---------------------------------------------------------------- binding, set, ledger, proposals

def find_binding(start: pathlib.Path | None = None) -> pathlib.Path:
    """`.eval/binding.toml` in the working directory or a parent folder, as the router resolves it."""
    here = (start or pathlib.Path.cwd()).resolve()
    for folder in (here, *here.parents):
        cand = folder / ".eval" / "binding.toml"
        if cand.is_file():
            return cand
    raise SetupError(f"no .eval/binding.toml in {here} or a parent folder; the router's first run comes first, or pass --binding")


def load_binding(path: pathlib.Path | None = None) -> dict:
    path = path or find_binding()
    try:
        with path.open("rb") as fh:
            b = tomllib.load(fh)
    except FileNotFoundError:
        raise SetupError(f"no binding at {path}")
    except tomllib.TOMLDecodeError as exc:
        raise SetupError(f"{path} does not parse: {exc}")
    workspace = path.resolve().parent.parent
    top = b.get("binding", {})
    stages = [s for s in b.get("chain", {}).get("stages", []) if s]
    if not top.get("evidence_home") or not top.get("authored_home"):
        raise SetupError(f"{path} needs [binding].evidence_home and authored_home")

    def home(v):
        p = pathlib.Path(os.path.expanduser(str(v)))
        return p if p.is_absolute() else workspace / p

    return {
        "path": path,
        "workspace": workspace,
        "evidence_home": home(top["evidence_home"]),
        "authored_home": home(top["authored_home"]),
        "labelers": [x for x in top.get("labelers", []) if HUMAN.match(str(x))],
        "stages": stages,
    }


class SetInfo:
    """One set: its folder, its included traces in reading order, its log, labels and ledger."""

    def __init__(self, binding: dict, set_name: str):
        self.name = set_name
        self.binding = binding
        self.dir = binding["evidence_home"] / "sets" / set_name
        sample = self.dir / "sample.csv"
        if not sample.is_file():
            raise SetupError(f"no sample.csv in {self.dir}")
        rows = list(csv.DictReader(io.StringIO(sample.read_text(encoding="utf-8"), newline="")))
        inc = [r for r in rows if str(r.get("included", "")).strip() == "1"]
        inc.sort(key=lambda r: int(r.get("order") or 0))
        self.sample_rows = inc
        self.trace_ids = [r["trace_id"] for r in inc]
        self.log = self.dir / LOG_NAME
        self.labels = self.dir / "labels.csv"
        self.notes = self.dir / "notes.csv"
        self.set_toml = self.dir / "set.toml"
        self.ledger = binding["authored_home"] / "failure-list.md"
        self.log_md = binding["authored_home"] / "log.md"

    def proposals_path(self, round_n: int) -> pathlib.Path:
        return self.dir / f"proposals-r{round_n}.md"


def load_ledger(path: pathlib.Path) -> dict:
    """The ledger file's text, its one toml block, the block's leading comments, and its rows."""
    if not path.is_file():
        raise SetupError(f"no ledger at {path}")
    text = path.read_text(encoding="utf-8")
    blocks = list(TOML_BLOCK.finditer(text))
    if len(blocks) != 1:
        raise SetupError(f"{path} must hold exactly one ```toml block; it holds {len(blocks)}")
    body = blocks[0].group(1)
    try:
        rows = tomllib.loads(body).get("failure", [])
    except tomllib.TOMLDecodeError as exc:
        raise SetupError(f"{path}: the toml block does not parse: {exc}")
    comments = []
    for line in body.splitlines():
        if line.startswith("[["):
            break
        comments.append(line)
    while comments and not comments[-1].strip():
        comments.pop()
    return {"text": text, "match": blocks[0], "comments": comments, "rows": rows}


def load_proposals(info: SetInfo, round_n: int) -> dict:
    """The round's draft groups and unplaced notes (AC-X14), and the draft class reasons.

    A `json` block with "groups" holds the draft; any other `json` block is draft class
    reasons keyed by row or group id (the pilot's format). Later blocks win.
    """
    out = {"path": info.proposals_path(round_n), "drafted_by": "", "items": [], "reasons": {}, "problems": []}
    p = out["path"]
    if not p.is_file():
        return out
    for raw in JSON_BLOCK.findall(p.read_text(encoding="utf-8")):
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            out["problems"].append(f"{p.name}: a json block does not parse: {exc}")
            continue
        if not isinstance(obj, dict):
            continue
        if "groups" in obj:
            out["drafted_by"] = str(obj.get("drafted_by", ""))
            items = []
            for g in obj.get("groups") or []:
                items.append({"id": str(g.get("id", "")), "kind": "group", "name": str(g.get("name", "")),
                              "definition": str(g.get("definition", "")), "members": [str(x) for x in g.get("members") or []],
                              "why": str(g.get("why", ""))})
            for u in obj.get("unplaced") or []:
                items.append({"id": str(u.get("id", "")), "kind": "note", "name": str(u.get("name", "")),
                              "definition": str(u.get("definition", "")), "members": [str(u.get("trace_id", ""))],
                              "why": str(u.get("why", ""))})
            out["items"] = items
            out["reasons"].update(obj.get("reasons") or {})
        else:
            out["reasons"].update(obj)
    return out


def draft_sha(item: dict) -> str:
    """The hash a group decision carries as `seen`, so a later edit of the draft is caught."""
    core = {k: item.get(k) for k in ("id", "kind", "name", "definition", "members", "why")}
    return hashlib.sha256(json.dumps(core, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def read_notes(info: SetInfo, round_n: int) -> dict:
    out = {}
    if info.notes.is_file():
        for r in csv.DictReader(io.StringIO(info.notes.read_text(encoding="utf-8"), newline="")):
            if r.get("round") == str(round_n):
                out[r["trace_id"]] = r
    return out


def proposals_problems(info: SetInfo, prop: dict, notes: dict) -> list[str]:
    """AC-X2 and the draft's shape: each group cites member notes of included traces; ids are unique."""
    p = list(prop["problems"])
    seen = set()
    if prop["items"] and not MODEL.match(prop["drafted_by"]):
        p.append(f"drafted_by {prop['drafted_by']!r} is not model:<id>: a draft group is a model's draft, marked DRAFT")
    for it in prop["items"]:
        if not re.match(r"^[A-Za-z0-9_-]{1,16}$", it["id"]):
            p.append(f"draft group id {it['id']!r} is not 1 to 16 letters, digits, - or _")
        if it["id"] in seen:
            p.append(f"draft group id {it['id']} repeats")
        seen.add(it["id"])
        if not it["members"]:
            p.append(f"{it['id']} names no member trace (AC-X2)")
        for tid in it["members"]:
            if tid not in info.trace_ids:
                p.append(f"{it['id']}: {tid} is not an included trace of {info.name}")
            elif not (notes.get(tid, {}).get("note") or notes.get(tid, {}).get("second_note")):
                p.append(f"{it['id']}: {tid} has no note in notes.csv this round, so the group cites no member note (AC-X2)")
        if it["kind"] == "group" and not (it["name"] and it["definition"]):
            p.append(f"{it['id']} needs a draft name and a one-line definition")
    return p


def toml_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int,)):
        return str(v)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(toml_value(x) for x in v) + "]"
    raise ValueError(f"cannot write {type(v).__name__} to the ledger")


def serialize_rows(comments: list[str], rows: list[dict]) -> str:
    out = list(comments) + [""]
    for r in rows:
        out.append("[[failure]]")
        for k in ROW_KEYS + sorted(set(r) - set(ROW_KEYS) - {"history"}):
            if k in r:
                out.append(f"{k} = {toml_value(r[k])}")
        out.append("")
        for h in r.get("history", []):
            out.append("[[failure.history]]")
            for k in HIST_KEYS + sorted(set(h) - set(HIST_KEYS)):
                if k in h:
                    out.append(f"{k} = {toml_value(h[k])}")
            out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def read_labels(path: pathlib.Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != LABELS_HEADER:
            raise SetupError(f"{path}: header must be {','.join(LABELS_HEADER)}")
        return list(rd)


def write_labels(path: pathlib.Path, rows: list[dict]) -> None:
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=LABELS_HEADER)
    w.writeheader()
    w.writerows(rows)
    path.write_text(buf.getvalue(), encoding="utf-8", newline="")


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def local_date(ts: str) -> dt.date:
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().date()
    except ValueError:
        return dt.date.today()


# ---------------------------------------------------------------- reading and checking the log

def read_lines(path: pathlib.Path) -> list[tuple[int, dict | None, str]]:
    out = []
    if not path.exists():
        return out
    with path.open(encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                out.append((n, None, f"not JSON: {exc}"))
                continue
            out.append((n, obj, "") if isinstance(obj, dict) else (n, None, "not a JSON object"))
    return out


def short_text(v, field: str, required: bool, one_line: bool = False) -> str:
    if not isinstance(v, str):
        return f"{field} is not text"
    if required and not v.strip():
        return f"{field} is empty"
    if len(v) > MAX_TEXT:
        return f"{field} is over {MAX_TEXT} characters"
    if one_line and ("\n" in v or "\r" in v):
        return f"{field} must be one line"
    return ""


def members_problems(v, info: SetInfo, field: str) -> list[str]:
    if not isinstance(v, list) or not v:
        return [f"{field} must list at least one trace"]
    p = [f"{field}: {x!r} is not an included trace of {info.name}" for x in v if x not in info.trace_ids]
    if len(set(map(str, v))) != len(v):
        p.append(f"{field} names a trace twice")
    return p


def data_problems(event: str, data, info: SetInfo, row_ids: set[str], groups: dict | None = None) -> list[str]:
    """What is wrong with one event's data. Empty when it is sound."""
    if not isinstance(data, dict):
        return ["data is not an object"]
    groups = groups or {}
    p = []
    if event in ("row_worded", "row_sorted", "mark_checked"):
        if data.get("failure_id") not in row_ids:
            p.append(f"failure_id {data.get('failure_id')!r} is not a named, classified or fixed row of the ledger")
        if not isinstance(data.get("seen"), dict):
            p.append("seen (what the form showed) is missing")
    if event in ("row_worded", "row_sorted", "round_close", "group_decided"):
        e = short_text(data.get("why", ""), "why", False)
        if e:
            p.append(e)
    if event == "row_worded":
        for k in ("name", "definition"):
            e = short_text(data.get(k), k, True, one_line=True)
            if e:
                p.append(e)
    elif event == "row_sorted":
        if data.get("class") not in CLASSES:
            p.append(f"class {data.get('class')!r} is not specification or generalization")
    elif event == "mark_checked":
        if data.get("trace_id") not in info.trace_ids:
            p.append(f"trace_id {data.get('trace_id')!r} is not an included trace of {info.name}")
        if data.get("present") not in (0, 1):
            p.append("present must be 1 or 0")
    elif event == "round_close":
        if not isinstance(data.get("round"), int) or data.get("round") < 1:
            p.append("round must be a whole number from 1")
    elif event == "group_decided":
        gid, dec = data.get("group"), data.get("decision")
        item = groups.get(gid)
        if item is None:
            p.append(f"group {gid!r} is not a draft group or unplaced note of this round's proposals")
        if dec not in GROUP_DECISIONS:
            p.append(f"decision {dec!r} is not one of {', '.join(GROUP_DECISIONS)}")
        if not isinstance(data.get("seen"), dict) or not isinstance(data["seen"].get("draft_sha256"), str):
            p.append("seen.draft_sha256 (the draft the form showed) is missing")
        if dec == "accept" and item is not None and not (item["name"] and item["definition"]):
            p.append(f"{gid} has no draft name and definition to accept; edit it to give them")
        elif dec == "edit":
            for k in ("name", "definition"):
                e = short_text(data.get(k), k, True, one_line=True)
                if e:
                    p.append(e)
            p.extend(members_problems(data.get("members"), info, "members"))
        elif dec == "merge":
            into = data.get("into")
            if into == gid:
                p.append("a group cannot merge into itself")
            elif into not in groups and into not in row_ids:
                p.append(f"into {into!r} is not another draft group or a counted row")
        elif dec == "split":
            parts = data.get("parts")
            if not isinstance(parts, list) or len(parts) < 2:
                p.append("a split needs at least two parts")
            else:
                for i, part in enumerate(parts, 1):
                    if not isinstance(part, dict):
                        p.append(f"part {i} is not an object")
                        continue
                    for k in ("name", "definition"):
                        e = short_text(part.get(k), f"part {i} {k}", True, one_line=True)
                        if e:
                            p.append(e)
                    p.extend(members_problems(part.get("members"), info, f"part {i} members"))
    return p


def author_problem(obj: dict, labelers: list[str]) -> str:
    """AC-X9, AC-N12: who a line may name, by its schema and event. Empty when sound."""
    author, ev, schema = str(obj.get("author", "")), obj.get("event"), obj.get("schema")
    if author.startswith("model:"):
        return f"author {author!r} is a model; a model never authors a decision (AC-X9)"
    if ev in DECISIONS or schema != SCHEMA:
        if not HUMAN.match(author):
            return f"author {author!r} is not human:<id> (AC-X9; a model never authors a decision)"
        if author not in labelers:
            return f"author {author} is not in the binding's labelers"
        return ""
    if author != UNATTRIBUTED:
        return f"author {author!r} on a line with no decision; under {SCHEMA} it must be {UNATTRIBUTED!r} (AC-N12)"
    return ""


def check_log(info: SetInfo) -> tuple[list[str], list[str]]:
    """(failures, warnings) for the whole log."""
    fails, warns = [], []
    seen_pair, seen_id = {}, {}
    for n, obj, err in read_lines(info.log):
        where = f"{info.log.name}:{n}"
        if obj is None:
            fails.append(f"{where}: {err}")
            continue
        if obj.get("schema") not in SCHEMAS:
            fails.append(f"{where}: schema is {obj.get('schema')!r}, not one of {', '.join(SCHEMAS)}")
        for k in ("event_id", "ts", "session_id", "event", "set", "author"):
            if not isinstance(obj.get(k), str) or not obj.get(k):
                fails.append(f"{where}: {k} is missing or empty")
        if not isinstance(obj.get("seq"), int) or obj.get("seq", 0) < 1:
            fails.append(f"{where}: seq is not a whole number from 1")
        if not isinstance(obj.get("round"), int) or obj.get("round", 0) < 1:
            fails.append(f"{where}: round is not a whole number from 1")
        if obj.get("event") not in EVENTS:
            fails.append(f"{where}: unknown event {obj.get('event')!r}")
        prob = author_problem(obj, info.binding["labelers"])
        if prob:
            fails.append(f"{where}: {prob}")
        if obj.get("set") != info.name:
            fails.append(f"{where}: set is {obj.get('set')!r}, not {info.name!r}")
        pair = (obj.get("session_id"), obj.get("seq"))
        if pair in seen_pair:
            fails.append(f"{where}: (session, seq) {pair[0]}:{pair[1]} repeats line {seen_pair[pair]}")
        seen_pair.setdefault(pair, n)
        eid = obj.get("event_id")
        if eid in seen_id:
            fails.append(f"{where}: event_id repeats line {seen_id[eid]}")
        seen_id.setdefault(eid, n)
        if obj.get("event") in DECISIONS and not isinstance(obj.get("data"), dict):
            fails.append(f"{where}: a decision needs a data object")
    return fails, warns


def item_key(event: str, data: dict) -> tuple:
    if event == "mark_checked":
        return ("mark", data.get("trace_id"), data.get("failure_id"))
    if event == "round_close":
        return ("round_close", data.get("round"))
    if event == "group_decided":
        return ("group", data.get("group"))
    return (event, data.get("failure_id"))


def latest_decisions(info: SetInfo, round_n: int) -> dict[tuple, dict]:
    out = {}
    for n, obj, _ in read_lines(info.log):
        if not obj or obj.get("round") != round_n or obj.get("event") not in DECISIONS:
            continue
        data = obj.get("data") if isinstance(obj.get("data"), dict) else {}
        out[item_key(obj["event"], data)] = {"event": obj["event"], "data": data, "ts": obj.get("ts", ""),
                                             "author": obj.get("author", ""), "line": n}
    return out


# ---------------------------------------------------------------- group decisions (AC-X14)

def marker(gid: str, info: SetInfo, round_n: int) -> str:
    return f"draft group {gid} ({info.name} round {round_n})"


def group_why(gid: str, d: dict, info: SetInfo, round_n: int) -> str:
    typed = (d["data"].get("why") or "").strip()
    head = f"In the axial-coding form, {marker(gid, info, round_n)}"
    return f'{head}: "{typed}"' if typed else f'{head}: the option "{d["data"]["decision"]}".'


def applied_groups(rows: list[dict], info: SetInfo, round_n: int) -> dict[str, list[str]]:
    """draft group id -> the rows whose history records it, from the markers record writes."""
    out: dict[str, list[str]] = {}
    for r in rows:
        for h in r.get("history", []):
            m = MARKER.search(str(h.get("why", "")))
            if m and m.group(2) == info.name and int(m.group(3)) == round_n:
                out.setdefault(m.group(1), [])
                if r.get("id") not in out[m.group(1)]:
                    out[m.group(1)].append(r.get("id"))
    return out


def next_id(rows: list[dict], taken: set[str]) -> str:
    nums = [int(r["id"][1:]) for r in rows if re.match(r"^F\d+$", str(r.get("id", "")))]
    nums += [int(x[1:]) for x in taken]
    return f"F{(max(nums) if nums else 0) + 1:02d}"


def plan_groups(info: SetInfo, round_n: int, rows: list[dict], latest: dict) -> dict:
    """What record would do with the round's group decisions: ops in the draft's order, or why it waits."""
    prop = load_proposals(info, round_n)
    items = {it["id"]: it for it in prop["items"]}
    order = [it["id"] for it in prop["items"]]
    out = {"ops": [], "waiting": [], "conflicts": [], "rejected": [], "noop": [], "drafted_by": prop["drafted_by"],
           "items": len(items)}
    if not items:
        return out
    dec = {key[1]: d for key, d in latest.items() if key[0] == "group"}
    counted = {r.get("id"): r for r in rows if r.get("state") in COUNTED}
    applied = applied_groups(rows, info, round_n)
    for gid, d in dec.items():
        if gid not in items:
            out["conflicts"].append({"group": gid, "why": "not a draft group or unplaced note of this round's proposals"})
        elif (d["data"].get("seen") or {}).get("draft_sha256") != draft_sha(items[gid]):
            out["conflicts"].append({"group": gid, "why": f"the draft of {gid} changed after this decision; decide it again in the form"})
    for gid in order:
        if gid in applied:
            d = dec.get(gid)
            if d and d["data"]["decision"] == "reject":
                out["conflicts"].append({"group": gid, "why": f"already recorded as {', '.join(applied[gid])}; a reject now needs a chat decision to retire it"})
            else:
                out["noop"].append({"group": gid, "rows": applied[gid]})
    todo = [g for g in order if g not in applied]
    out["waiting"] = [g for g in todo if g not in dec]
    if out["waiting"] or out["conflicts"]:
        return out

    def target_of(gid):
        seen, x = {gid}, gid
        while dec[x]["data"]["decision"] == "merge":
            t = dec[x]["data"].get("into")
            if t in counted:
                return ("row", t)
            if t not in items:
                raise ValueError(f"{gid} merges into {t}, which is neither a draft group nor a counted row")
            if t in seen:
                raise ValueError(f"{gid}'s merges loop back on themselves ({' → '.join(sorted(seen))})")
            seen.add(t)
            x = t
            if x in applied:
                if len(applied[x]) != 1:
                    raise ValueError(f"{gid} merges into {x}, which was recorded as {len(applied[x])} rows")
                return ("row", applied[x][0])
            if x not in dec:
                raise ValueError(f"{gid} merges into {x}, which has no decision")
        final = dec[x]["data"]["decision"]
        if final == "reject":
            raise ValueError(f"{gid} merges into {x}, which was rejected")
        if final == "split":
            raise ValueError(f"{gid} merges into {x}, which was split; merge it into a row instead")
        return ("group", x)

    targets = {}
    for gid in todo:
        if dec[gid]["data"]["decision"] != "merge":
            targets[gid] = ("group", gid)
            continue
        try:
            targets[gid] = target_of(gid)
        except ValueError as exc:
            out["conflicts"].append({"group": gid, "why": str(exc)})
    if out["conflicts"]:
        return out

    taken: set[str] = set()
    for gid in todo:
        d = dec[gid]
        decision, data, item = d["data"]["decision"], d["data"], items[gid]
        why = group_why(gid, d, info, round_n)
        if decision == "reject":
            out["rejected"].append(gid)
            continue
        if decision == "merge":
            kind, tgt = targets[gid]
            if kind == "row":
                out["ops"].append({"op": "examples", "group": gid, "row": tgt, "members": list(item["members"]), "decision": d, "why": why})
            continue   # merged into a draft group: written with that group's new row
        merged_in = [{"group": g, "members": list(items[g]["members"]), "decision": dec[g], "why": group_why(g, dec[g], info, round_n)}
                     for g in todo if g != gid and targets.get(g) == ("group", gid)]
        if decision in ("accept", "edit"):
            src = item if decision == "accept" else data
            fid = next_id(rows, taken)
            taken.add(fid)
            out["ops"].append({"op": "create", "group": gid, "id": fid, "name": src["name"], "definition": src["definition"],
                               "members": list(src["members"]), "draft_text": (src["name"], src["definition"]) == (item["name"], item["definition"]),
                               "decision": d, "why": why, "merged_in": merged_in})
        elif decision == "split":
            for i, part in enumerate(data["parts"], 1):
                fid = next_id(rows, taken)
                taken.add(fid)
                out["ops"].append({"op": "create", "group": gid, "part": i, "id": fid, "name": part["name"],
                                   "definition": part["definition"], "members": list(part["members"]),
                                   "draft_text": (part["name"], part["definition"]) == (item["name"], item["definition"]),
                                   "decision": d, "why": why, "merged_in": []})
    return out


def plan_marks(info: SetInfo, round_n: int, rows: list[dict], groups: dict, labels: list[dict], marks_by: str) -> dict:
    """The draft marks --marks-by would add, and the marks a merge leaves for the person."""
    examples = {r.get("id"): list(r.get("examples") or []) for r in rows if r.get("state") in COUNTED}
    for op in groups["ops"]:
        if op["op"] == "create":
            examples[op["id"]] = list(dict.fromkeys(op["members"] + [t for m in op["merged_in"] for t in m["members"]]))
        elif op["op"] == "examples":
            examples[op["row"]] = list(dict.fromkeys(examples.get(op["row"], []) + op["members"]))
    have = {(r["trace_id"], r["failure_id"]): r for r in labels if r["round"] == str(round_n)}
    add, redraft, held = [], [], []
    for op in groups["ops"]:
        if op["op"] != "examples":
            continue
        for tid in op["members"]:
            lab = have.get((tid, op["row"]))
            if lab is None or lab["present"] == "1":
                continue
            if HUMAN.match(lab["checked_by"] or ""):
                held.append(f"{op['row']} / {tid}: the person checked 0; the merge of {op['group']} makes it an example, so check it again in the Grid")
            else:
                redraft.append((tid, op["row"]))
    missing = [(tid, fid) for fid in examples for tid in info.trace_ids if (tid, fid) not in have]
    if marks_by:
        for tid in info.trace_ids:
            for fid in examples:
                if (tid, fid) not in have:
                    add.append({"trace_id": tid, "round": str(round_n), "failure_id": fid,
                                "present": "1" if tid in examples[fid] else "0", "author": marks_by, "checked_by": ""})
    return {"add": add, "redraft": redraft if marks_by else [], "held": held,
            "missing_without_author": [] if marks_by else missing}


# ---------------------------------------------------------------- record

def plan_record(info: SetInfo, round_n: int, marks_by: str = "") -> dict:
    """What `record` would do: each latest decision is applied, already in the files, or a conflict."""
    led = load_ledger(info.ledger)
    rows = {r.get("id"): r for r in led["rows"]}
    labels = read_labels(info.labels)
    by_key = {(r["trace_id"], r["round"], r["failure_id"]): r for r in labels}
    latest = latest_decisions(info, round_n)
    plan = {"round": round_n, "apply": [], "noop": [], "conflicts": [], "close": None,
            "groups": plan_groups(info, round_n, led["rows"], latest), "marks_by": marks_by}
    for key, d in sorted(latest.items(), key=lambda kv: kv[1]["line"]):
        ev, data, who = d["event"], d["data"], d["author"]
        seen = data.get("seen") or {}
        item = {"event": ev, "key": list(key), "ts": d["ts"], "author": who, "data": data, "round": round_n}
        if ev == "round_close":
            plan["close"] = item
            continue
        if ev == "group_decided":
            continue
        row = rows.get(data.get("failure_id"))
        if row is None or row.get("state") not in COUNTED:
            plan["conflicts"].append({**item, "why": f"row {data.get('failure_id')} is not a counted row of the ledger"})
            continue
        if ev == "mark_checked":
            lab = by_key.get((data["trace_id"], str(round_n), data["failure_id"]))
            if lab is None:
                plan["conflicts"].append({**item, "why": "labels.csv has no mark for this trace and row"})
                continue
            want = str(data["present"])
            if lab["checked_by"] == who and lab["present"] == want:
                plan["noop"].append(item)
            elif lab["present"] == str(seen.get("present")) and lab["checked_by"] == str(seen.get("checked_by", "")):
                plan["apply"].append(item)
            else:
                plan["conflicts"].append({**item, "why": f"labels.csv now holds present={lab['present']} "
                                          f"checked_by={lab['checked_by']!r}, not what the form showed"})
        elif ev == "row_worded":
            same = row.get("name") == data["name"] and row.get("definition") == data["definition"]
            if same:
                plan["noop"].append(item)
            elif row.get("name") == seen.get("name") and row.get("definition") == seen.get("definition"):
                plan["apply"].append(item)
            else:
                plan["conflicts"].append({**item, "why": "the row's name or definition changed outside the form"})
        elif ev == "row_sorted" and row.get("state") in WAVE2A:
            plan["conflicts"].append({**item, "why": f"a row in {row.get('state')} is re-sorted only in chat, as the "
                                      "person's decision, recorded as reclassified (AC-L17)"})
        elif ev == "row_sorted":
            if row.get("state") in ("classified", "fixed") and row.get("class") == data["class"]:
                plan["noop"].append(item)     # already in the files (a fixed row keeps its class)
            elif row.get("state") == "fixed":
                plan["conflicts"].append({**item, "why": "a fixed row is re-sorted only by eval-improve's reopen"})
            elif row.get("state") == seen.get("state") and row.get("class", "") == seen.get("class", ""):
                plan["apply"].append(item)
            else:
                plan["conflicts"].append({**item, "why": "the row's state or class changed outside the form"})
    for c in plan["groups"]["conflicts"]:
        plan["conflicts"].append({"event": "group_decided", "key": ["group", c["group"]], "why": c["why"]})
    plan["marks"] = plan_marks(info, round_n, led["rows"], plan["groups"], labels, marks_by)
    return plan


def why_of(item: dict, default: str) -> str:
    typed = (item["data"].get("why") or "").strip()
    return f'In the axial-coding form: "{typed}"' if typed else default


def apply_record(info: SetInfo, plan: dict) -> dict:
    """Write the planned decisions. Returns what changed and where the backups are."""
    led = load_ledger(info.ledger)
    rows = {r.get("id"): r for r in led["rows"]}
    labels = read_labels(info.labels)
    by_key = {(r["trace_id"], r["round"], r["failure_id"]): r for r in labels}
    ledger_changed, marks = [], 0
    for item in plan["apply"]:
        ev, data, who = item["event"], item["data"], item["author"]
        at = local_date(item["ts"])
        if ev == "mark_checked":
            lab = by_key[(data["trace_id"], str(item["round"]), data["failure_id"])]
            if lab["present"] != str(data["present"]):
                lab["present"] = str(data["present"])
                lab["author"] = who
            lab["checked_by"] = who
            marks += 1
            continue
        row = rows[data["failure_id"]]
        hist = row.setdefault("history", [])
        if ev == "row_worded":
            if row.get("name") != data["name"]:
                row["name"] = data["name"]
                hist.append({"at": at, "event": "renamed", "to": row["state"], "by": who,
                             "why": why_of(item, f'In the axial-coding form, the name set to "{data["name"]}".')})
                ledger_changed.append(f"{row['id']} renamed")
            if row.get("definition") != data["definition"]:
                row["definition"] = data["definition"]
                hist.append({"at": at, "event": "redefined", "to": row["state"], "by": who,
                             "why": why_of(item, f'In the axial-coding form, the definition set to "{data["definition"]}".')})
                ledger_changed.append(f"{row['id']} redefined")
        elif ev == "row_sorted":
            event = "classified" if row["state"] == "named" else "resorted"
            row["state"] = "classified"
            row["class"] = data["class"]
            hist.append({"at": at, "event": event, "to": "classified", "by": who,
                         "why": why_of(item, f'In the axial-coding form, the class: "{data["class"]}".')})
            ledger_changed.append(f"{row['id']} {event} {data['class']}")
    groups = plan["groups"]
    for op in groups["ops"]:
        d = op["decision"]
        who, at = d["author"], local_date(d["ts"])
        if op["op"] == "create":
            row = {"id": op["id"], "name": op["name"], "definition": op["definition"],
                   "examples": list(dict.fromkeys(op["members"] + [t for m in op["merged_in"] for t in m["members"]])),
                   "state": "named", "class": "", "priority": 0, "priority_reason": "", "retired_into": [], "retired_reason": "",
                   "fix": "", "drafted_by": groups["drafted_by"] if op["draft_text"] else who,
                   "history": [{"at": at, "event": "created", "to": "named", "by": who, "why": op["why"]}]}
            if op.get("part"):
                row["history"].append({"at": at, "event": "split", "to": "named", "by": who,
                                       "why": f"{op['why']} Part {op['part']} of the split."})
            for m in op["merged_in"]:
                row["history"].append({"at": local_date(m["decision"]["ts"]), "event": "examples", "to": "named",
                                       "by": m["decision"]["author"], "why": m["why"]})
            led["rows"].append(row)
            rows[row["id"]] = row
            ledger_changed.append(f"{row['id']} created from {op['group']}" + (f" (part {op['part']})" if op.get("part") else ""))
        elif op["op"] == "examples":
            row = rows[op["row"]]
            new = [t for t in op["members"] if t not in (row.get("examples") or [])]
            row["examples"] = list(row.get("examples") or []) + new
            row.setdefault("history", []).append({"at": at, "event": "examples", "to": row["state"], "by": who, "why": op["why"]})
            ledger_changed.append(f"{row['id']} examples from {op['group']}")
    mk = plan["marks"]
    for tid, fid in mk["redraft"]:
        for lab in labels:
            if lab["trace_id"] == tid and lab["failure_id"] == fid and lab["round"] == str(plan["round"]):
                lab["present"], lab["author"], lab["checked_by"] = "1", plan["marks_by"], ""
                marks += 1
    if mk["add"]:
        labels.extend(mk["add"])
        marks += len(mk["add"])
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = info.dir / ".record-backups" / f"ax-{stamp}"
    backup.mkdir(parents=True, exist_ok=True)
    shutil.copy2(info.ledger, backup / info.ledger.name)
    if info.labels.is_file():
        shutil.copy2(info.labels, backup / info.labels.name)
    if marks:
        write_labels(info.labels, labels)
    if ledger_changed:
        m = led["match"]
        block = serialize_rows(led["comments"], led["rows"])
        if tomllib.loads(block).get("failure") != led["rows"]:
            raise SetupError("the rewritten ledger block does not parse back to the same rows; nothing written")
        text = led["text"][:m.start(1)] + block + led["text"][m.end(1):]
        info.ledger.write_text(text, encoding="utf-8")
        add_log_line(info, ledger_changed)
    return {"marks": marks, "ledger": ledger_changed, "backup": str(backup)}


def add_log_line(info: SetInfo, changes: list[str]) -> None:
    """One newest-first line in <authored_home>/log.md for each ledger change (AC-D7)."""
    if not info.log_md.is_file():
        return
    s = info.log_md.read_text(encoding="utf-8")
    anchor = "Chronological history, newest first (ISO-8601).\n\n"
    line = (f"- {dt.date.today().isoformat()} — Updated failure taxonomy — Failure list: "
            f"{'; '.join(changes)}, from human decisions in the axial-coding form "
            f"({info.name}, `ax_log.py record --write`); the generated table refreshed by `report --write`.\n")
    if anchor in s:
        s = s.replace(anchor, anchor + line, 1)
    else:
        s = s.rstrip("\n") + "\n\n" + line
    info.log_md.write_text(s, encoding="utf-8")


def run_checks(info: SetInfo) -> list[tuple[str, int, str]]:
    out = []
    if not LEDGER_SCRIPT.is_file():
        return [("eval_ledger", 2, f"not found at {LEDGER_SCRIPT}; run it from the router's skill folder")]
    b = ["--binding", str(info.binding["path"])]
    for name, args in (("eval_ledger report --write", ["report", "--write", "--set", info.name]), ("eval_ledger check", ["check"])):
        r = subprocess.run([sys.executable, "-B", str(LEDGER_SCRIPT), *args, *b], capture_output=True, text=True,
                           cwd=str(info.binding["workspace"]))
        last = ((r.stdout + r.stderr).strip().splitlines() or [""])[-1]
        out.append((name, r.returncode, last))
    return out


# ---------------------------------------------------------------- state and export

def build_state(info: SetInfo, round_n: int) -> dict:
    led = load_ledger(info.ledger)
    counted = [r for r in led["rows"] if r.get("state") in COUNTED]
    labels = [r for r in read_labels(info.labels) if r["round"] == str(round_n)]
    latest = latest_decisions(info, round_n)
    closed = False
    if info.set_toml.is_file():
        st = tomllib.loads(info.set_toml.read_text(encoding="utf-8"))
        closed = any(r.get("n") == round_n and "closed_at" in r for r in st.get("round", []))
    plan = plan_record(info, round_n)
    g = plan["groups"]
    return {
        "set": info.name,
        "round": round_n,
        "rows": [{k: r.get(k) for k in ("id", "name", "definition", "state", "class", "examples")} for r in counted],
        "labels": labels,
        "decisions": [{"event": d["event"], "data": d["data"], "ts": d["ts"], "author": d["author"]}
                      for d in latest.values()],
        "groups": {"items": g["items"], "applied": applied_groups(led["rows"], info, round_n), "waiting": g["waiting"],
                   "to_record": [op.get("id", op.get("row")) for op in g["ops"]], "conflicts": g["conflicts"]},
        "round_closed_in_set_toml": closed,
        "not_yet_recorded": len(plan["apply"]) + len(g["ops"]),
        "conflicts": [{"key": c["key"], "why": c["why"]} for c in plan["conflicts"]],
        "labels_sha256": sha256(info.labels),
        "ledger_sha256": sha256(info.ledger),
    }


def build_export(info: SetInfo, round_n: int) -> dict:
    st = build_state(info, round_n)
    return {"schema": "eval.axial_coding.export/2", "exported_at": now_iso(), "log": str(info.log),
            "built_from": "the log on disk, the ledger and labels.csv", **st}


# ---------------------------------------------------------------- main

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="The axial-coding decision log")
    ap.add_argument("cmd", choices=("check", "state", "export", "record", "selftest"))
    ap.add_argument("--set", default="")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--binding", default="", help="path to .eval/binding.toml (default: found from the working directory)")
    ap.add_argument("--out")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--marks-by", default="", help="model:<id> to author the draft marks record adds (AC-X5: unchecked until a person checks them)")
    a = ap.parse_args(argv)
    if a.cmd == "selftest":
        return selftest()
    if not a.set:
        ap.error("--set is required")
    if a.marks_by and not MODEL.match(a.marks_by):
        print("ax_log: --marks-by must be model:<id>: draft marks are a model's, checked later by a person", file=sys.stderr)
        return 2
    try:
        info = SetInfo(load_binding(pathlib.Path(a.binding) if a.binding else None), a.set)
        if a.cmd == "check":
            fails, warns = check_log(info)
            for f in fails:
                print("FAIL", f)
            for w in warns:
                print("WARN", w)
            print(f"ax_log check: {info.log} · {len(read_lines(info.log))} lines · {len(fails)} failures · {len(warns)} warnings")
            return 1 if fails else 0
        if a.cmd in ("state", "export"):
            payload = build_export(info, a.round) if a.cmd == "export" else build_state(info, a.round)
            text = json.dumps(payload, ensure_ascii=False, indent=2, default=str)
            if a.out:
                pathlib.Path(a.out).write_text(text + "\n", encoding="utf-8")
                print(f"wrote {a.out}")
            else:
                print(text)
            return 0
        fails, _ = check_log(info)
        if fails:
            print(f"record: the log has {len(fails)} problems; run ax_log.py check first")
            return 1
        plan = plan_record(info, a.round, a.marks_by)
        g, mk = plan["groups"], plan["marks"]
        print(f"record {info.name} round {a.round}: {len(plan['apply'])} to apply, {len(plan['noop'])} already in the files, "
              f"{len(g['ops'])} group change(s), {len(plan['conflicts'])} conflicts")
        for it in plan["apply"]:
            print("  apply   ", it["event"], "/".join(str(x) for x in it["key"][1:]), json.dumps(
                {k: v for k, v in it["data"].items() if k != "seen"}, ensure_ascii=False))
        for op in g["ops"]:
            if op["op"] == "create":
                extra = "".join(f" + {m['group']}" for m in op["merged_in"])
                n = len(dict.fromkeys(op["members"] + [t for m in op["merged_in"] for t in m["members"]]))
                print(f"  group    {op['group']}{extra} → new row {op['id']} \"{op['name']}\" ({n} example{'s' if n != 1 else ''})"
                      + (f", part {op['part']} of the split" if op.get("part") else ""))
            else:
                print(f"  group    {op['group']} → examples of {op['row']}: {', '.join(op['members'])}")
        for gid in g["rejected"]:
            print(f"  group    {gid} rejected: no change")
        for n in g["noop"]:
            print(f"  group    {n['group']} already recorded as {', '.join(n['rows'])}")
        if g["waiting"]:
            print(f"  waiting  no group decision is applied until every draft group has one; undecided: {', '.join(g['waiting'])}")
        for it in plan["conflicts"]:
            print("  CONFLICT", it["event"], "/".join(str(x) for x in it["key"][1:]), "-", it["why"])
        if mk["add"]:
            print(f"  marks    {len(mk['add'])} draft mark(s) by {a.marks_by}, unchecked until the person checks them")
        for tid, fid in mk["redraft"]:
            print(f"  marks    redraft {fid} / {tid} to 1 (an example now, by the person's merge), unchecked")
        for h in mk["held"]:
            print(f"  marks    {h}")
        if mk["missing_without_author"]:
            print(f"  marks    {len(mk['missing_without_author'])} mark(s) of this round are missing; add --marks-by model:<id> to draft them, "
                  "or eval_ledger check fails until they exist")
        if plan["close"]:
            c = plan["close"]
            print(f"  round close decided by {c['author']} at {c['ts']}: the scribe now writes set.toml and rounds.md "
                  "from `eval_ledger.py report` (AC-X8)")
        if not a.write:
            print("(dry run: nothing written; add --write to apply)")
            return 1 if plan["conflicts"] else 0
        if plan["apply"] or g["ops"] or mk["add"] or mk["redraft"]:
            done = apply_record(info, plan)
            print(f"wrote: {done['marks']} mark(s) in labels.csv; ledger: {', '.join(done['ledger']) or 'no change'}; "
                  f"backup {done['backup']}")
            for name, code, last in run_checks(info):
                print(f"  {name}: exit {code} · {last}")
        else:
            print("nothing to write")
        return 1 if plan["conflicts"] else 0
    except SetupError as exc:
        print(f"ax_log: {exc}", file=sys.stderr)
        return 2


# ---------------------------------------------------------------- selftest

LEDGER_HEAD = """---
type: failure-taxonomy
ledger_schema: 1
title: 'Failure list'
description: 'fixture'
tags: [llm-eval]
---

# Failure list

```toml
# [[failure]] rows. Format: eval-lifecycle references/ledger.schema.md
"""

LEDGER_ROW = """
[[failure]]
id = "F01"
name = "Old row"
definition = "An earlier failure."
examples = ["run-a"]
state = "named"
class = ""
priority = 0
priority_reason = ""
retired_into = []
retired_reason = ""
fix = ""
drafted_by = "model:m"

[[failure.history]]
at = 2026-01-01
event = "created"
to = "named"
by = "human:reader"
why = "fixture"
```
"""


def _fixture(root: pathlib.Path, proposals: dict | None = None) -> SetInfo:
    """A throwaway workspace: a binding, a ledger with one named row, one set of four traces with notes."""
    (root / ".eval").mkdir(parents=True)
    (root / ".eval" / "binding.toml").write_text(
        '[binding]\nevidence_home = "eval/evidence"\nauthored_home = "eval"\ntrace_source = "runs/run-*"\n'
        'labelers = ["human:reader"]\n\n[chain]\nstages = ["intake", "author", "replay"]\n', encoding="utf-8")
    (root / "eval").mkdir()
    (root / "eval" / "failure-list.md").write_text(LEDGER_HEAD + LEDGER_ROW, encoding="utf-8")
    (root / "eval" / "log.md").write_text("# Log\n\nChronological history, newest first (ISO-8601).\n\n", encoding="utf-8")
    d = root / "eval" / "evidence" / "sets" / "set-x"
    d.mkdir(parents=True)
    (d / "sample.csv").write_text("trace_id,order,included\nrun-a,1,1\nrun-b,2,1\nrun-c,3,1\nrun-d,4,1\nrun-e,5,0\n", encoding="utf-8")
    (d / "notes.csv").write_text(
        "trace_id,round,reader_label,note,second_note,first_bad_stage,last_good_stage,author,at\n"
        "run-a,1,fail,tapped the wrong row,,author,intake,human:reader,t\n"
        "run-b,1,fail,the check never ran,,replay,author,human:reader,t\n"
        "run-c,1,fail,wrong row again,,author,intake,human:reader,t\n"
        "run-d,1,pass,,,,,human:reader,t\n", encoding="utf-8")
    (d / "labels.csv").write_text("trace_id,round,failure_id,present,author,checked_by\n"
                                  + "".join(f"run-{k},1,F01,{1 if k == 'a' else 0},model:m,\n" for k in "abcd"), encoding="utf-8")
    if proposals is not None:
        (d / "proposals-r1.md").write_text("# DRAFT\n\n```json\n" + json.dumps(proposals, indent=1) + "\n```\n", encoding="utf-8")
    return SetInfo(load_binding(root / ".eval" / "binding.toml"), "set-x")


FIXTURE_PROPOSALS = {
    "schema": PROPOSALS_SCHEMA, "drafted_by": "model:m",
    "groups": [
        {"id": "P1", "name": "Wrong row tapped", "definition": "The script taps a row the query does not name.", "members": ["run-a", "run-c"], "why": "same locator"},
        {"id": "P2", "name": "Check skipped", "definition": "The final check never runs.", "members": ["run-b"], "why": "same oracle"},
        {"id": "P3", "name": "Two in one", "definition": "Both.", "members": ["run-a", "run-b"], "why": "maybe"},
    ],
    "unplaced": [{"id": "U4", "trace_id": "run-c", "name": "", "definition": "", "why": ""}],
}


def _ev(seq, event, data, author="human:reader", session="sess-0001"):
    return json.dumps({"schema": SCHEMA, "event_id": f"e{session}{seq}", "ts": f"2026-01-02T00:00:{seq:02d}.000Z", "session_id": session,
                       "seq": seq, "event": event, "set": "set-x", "round": 1, "labels_sha256": "",
                       "author": author if event in DECISIONS else UNATTRIBUTED, "data": data})


def selftest() -> int:
    results = []

    def case(name, ok):
        results.append((name, bool(ok)))

    with tempfile.TemporaryDirectory() as tmp:
        info = _fixture(pathlib.Path(tmp) / "a", FIXTURE_PROPOSALS)
        prop = load_proposals(info, 1)
        items = {it["id"]: it for it in prop["items"]}
        case("proposals: the json block's groups and unplaced notes load in order", [i["id"] for i in prop["items"]] == ["P1", "P2", "P3", "U4"])
        case("proposals: a sound draft has no problems (AC-X2)", proposals_problems(info, prop, read_notes(info, 1)) == [])
        bad = dict(prop, items=[{"id": "P9", "kind": "group", "name": "n", "definition": "d", "members": ["run-d"], "why": ""}])
        case("proposals: a group whose member has no note is refused (AC-X2)",
             any("cites no member note" in p for p in proposals_problems(info, bad, read_notes(info, 1))))
        sha = {g: draft_sha(items[g]) for g in items}
        rows = {"F01"}
        case("data: accept of a sound draft passes", data_problems("group_decided", {"group": "P1", "decision": "accept", "seen": {"draft_sha256": sha["P1"]}}, info, rows, items) == [])
        case("data: accept of an unnamed note is refused", data_problems("group_decided", {"group": "U4", "decision": "accept", "seen": {"draft_sha256": sha["U4"]}}, info, rows, items) != [])
        case("data: an edit naming a trace outside the set is refused", data_problems("group_decided", {"group": "P1", "decision": "edit", "name": "n", "definition": "d", "members": ["run-e"], "seen": {"draft_sha256": "x"}}, info, rows, items) != [])
        case("data: a one-part split is refused", data_problems("group_decided", {"group": "P3", "decision": "split", "parts": [{"name": "a", "definition": "b", "members": ["run-a"]}], "seen": {"draft_sha256": "x"}}, info, rows, items) != [])
        case("data: a merge into an unknown target is refused", data_problems("group_decided", {"group": "P2", "decision": "merge", "into": "F09", "seen": {"draft_sha256": "x"}}, info, rows, items) != [])
        case("data: an unknown group is refused", data_problems("group_decided", {"group": "P7", "decision": "reject", "seen": {"draft_sha256": "x"}}, info, rows, items) != [])

        lines = [
            _ev(1, "session_started", {}),
            _ev(2, "group_decided", {"group": "P1", "decision": "accept", "why": "", "seen": {"draft_sha256": sha["P1"]}}),
            _ev(3, "group_decided", {"group": "P2", "decision": "edit", "name": "Final check skipped", "definition": "The script ends before its final check runs.", "members": ["run-b"], "why": "sharper", "seen": {"draft_sha256": sha["P2"]}}),
            _ev(4, "group_decided", {"group": "P3", "decision": "split", "parts": [
                {"name": "Row part", "definition": "Part about rows.", "members": ["run-a"]},
                {"name": "Check part", "definition": "Part about checks.", "members": ["run-b"]}], "why": "", "seen": {"draft_sha256": sha["P3"]}}),
        ]
        info.log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        case("check: a /2 log with group decisions passes", check_log(info)[0] == [])
        plan = plan_record(info, 1, "model:m")
        case("record waits while a draft group has no decision", plan["groups"]["waiting"] == ["U4"] and not plan["groups"]["ops"])
        lines.append(_ev(5, "group_decided", {"group": "U4", "decision": "merge", "into": "P1", "why": "same as P1", "seen": {"draft_sha256": sha["U4"]}}))
        info.log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        led_before = info.ledger.read_text()
        plan = plan_record(info, 1, "model:m")
        ops = plan["groups"]["ops"]
        case("record plans new rows in the draft's order, ids after the ledger's", [op["id"] for op in ops] == ["F02", "F03", "F04", "F05"])
        case("planning writes nothing", info.ledger.read_text() == led_before)
        apply_record(info, plan)
        led = load_ledger(info.ledger)
        new = {r["id"]: r for r in led["rows"]}
        case("accept: F02 holds the draft's words, drafted_by the model, and the merged note's trace",
             new["F02"]["name"] == "Wrong row tapped" and new["F02"]["drafted_by"] == "model:m" and new["F02"]["examples"] == ["run-a", "run-c"])
        case("edit: F03 holds the person's words, drafted_by the person", new["F03"]["name"] == "Final check skipped" and new["F03"]["drafted_by"] == "human:reader")
        case("split: F04 and F05 each have created and split entries", [h["event"] for h in new["F04"]["history"]] == ["created", "split"])
        case("every new history entry is by the person and names its draft group",
             all(h["by"] == "human:reader" and "draft group" in h["why"] for fid in ("F02", "F03", "F04", "F05") for h in new[fid]["history"]))
        case("the merged note is recorded as an examples entry quoting the person", any(h["event"] == "examples" and '"same as P1"' in h["why"] for h in new["F02"]["history"]))
        case("a typed reason is quoted word for word", '"sharper"' in new["F03"]["history"][0]["why"])
        labs = read_labels(info.labels)
        f02 = {r["trace_id"]: r for r in labs if r["failure_id"] == "F02"}
        case("--marks-by drafts every mark of each new row: 1 for examples, 0 elsewhere, unchecked",
             len(labs) == 4 + 4 * 4 and f02["run-a"]["present"] == "1" and f02["run-d"]["present"] == "0"
             and f02["run-a"]["author"] == "model:m" and f02["run-a"]["checked_by"] == "")
        case("log.md gains one line for the ledger change", "F02 created from P1" in info.log_md.read_text())
        plan2 = plan_record(info, 1, "model:m")
        case("a second record writes nothing", not plan2["groups"]["ops"] and not plan2["marks"]["add"] and not plan2["apply"]
             and {n["group"] for n in plan2["groups"]["noop"]} == {"P1", "P2", "P3", "U4"})
        info.log.write_text("\n".join(lines + [_ev(6, "group_decided", {"group": "P1", "decision": "reject", "why": "", "seen": {"draft_sha256": sha["P1"]}})]) + "\n", encoding="utf-8")
        p = plan_record(info, 1, "model:m")
        case("a reject of a group already recorded is a conflict", any(c["group"] == "P1" and "already recorded as F02" in c["why"] for c in p["groups"]["conflicts"])
             and not p["groups"]["ops"])

        info2 = _fixture(pathlib.Path(tmp) / "b", FIXTURE_PROPOSALS)
        info2.log.write_text(_ev(1, "group_decided", {"group": "P1", "decision": "reject", "seen": {"draft_sha256": "stale"}}) + "\n", encoding="utf-8")
        p = plan_record(info2, 1)
        case("a decision on a changed draft is a conflict, and no group is applied", p["groups"]["conflicts"] and not p["groups"]["ops"])
        lines = [_ev(1, "group_decided", {"group": "P1", "decision": "reject", "seen": {"draft_sha256": sha["P1"]}}),
                 _ev(2, "group_decided", {"group": "P2", "decision": "merge", "into": "P1", "seen": {"draft_sha256": sha["P2"]}}),
                 _ev(3, "group_decided", {"group": "P3", "decision": "reject", "seen": {"draft_sha256": sha["P3"]}}),
                 _ev(4, "group_decided", {"group": "U4", "decision": "merge", "into": "F01", "seen": {"draft_sha256": sha["U4"]}})]
        info2.log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        p = plan_record(info2, 1)
        case("a merge into a rejected group is a conflict", any("was rejected" in c["why"] for c in p["groups"]["conflicts"]))
        lines[1] = _ev(2, "group_decided", {"group": "P2", "decision": "reject", "seen": {"draft_sha256": sha["P2"]}})
        info2.log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        p = plan_record(info2, 1, "model:m")
        case("a merge into a counted row grows its examples; rejects change nothing",
             [op["op"] for op in p["groups"]["ops"]] == ["examples"] and p["groups"]["rejected"] == ["P1", "P2", "P3"])
        case("the merged trace's unchecked 0 mark is redrafted to 1", p["marks"]["redraft"] == [("run-c", "F01")])
        apply_record(info2, p)
        f01 = next(r for r in load_ledger(info2.ledger)["rows"] if r["id"] == "F01")
        case("F01 gains the example and an examples entry", f01["examples"] == ["run-a", "run-c"] and f01["history"][-1]["event"] == "examples")

        info4 = _fixture(pathlib.Path(tmp) / "d", FIXTURE_PROPOSALS)
        info4.log.write_text("\n".join([
            _ev(1, "group_decided", {"group": "P1", "decision": "merge", "into": "P2", "seen": {"draft_sha256": sha["P1"]}}),
            _ev(2, "group_decided", {"group": "P2", "decision": "merge", "into": "P1", "seen": {"draft_sha256": sha["P2"]}}),
            _ev(3, "group_decided", {"group": "P3", "decision": "reject", "seen": {"draft_sha256": sha["P3"]}}),
            _ev(4, "group_decided", {"group": "U4", "decision": "reject", "seen": {"draft_sha256": sha["U4"]}})]) + "\n", encoding="utf-8")
        p = plan_record(info4, 1, "model:m")
        case("a loop of merges is a conflict, and no group is applied", any("loop back" in c["why"] for c in p["groups"]["conflicts"]) and not p["groups"]["ops"])

        info3 = _fixture(pathlib.Path(tmp) / "c")
        good = [_ev(1, "session_started", {}),
                json.dumps({"schema": SCHEMA_V1, "event_id": "old1", "ts": "t", "session_id": "old-session", "seq": 1, "event": "session_started",
                            "set": "set-x", "round": 1, "author": "human:reader", "data": {}})]

        def fails_with(extra):
            info3.log.write_text("\n".join(good + extra) + "\n", encoding="utf-8")
            return check_log(info3)[0]

        case("check: /2 visits unattributed and an old /1 visit by a person pass", fails_with([]) == [])
        case("check: a /2 visit naming a person fails (AC-N12)", any("AC-N12" in f for f in fails_with([
            json.dumps({"schema": SCHEMA, "event_id": "x1", "ts": "t", "session_id": "sess-0002", "seq": 1, "event": "session_ended",
                        "set": "set-x", "round": 1, "author": "human:reader", "data": {}})])))
        case("check: a model author fails", any("is a model" in f for f in fails_with([_ev(5, "mark_checked", {"trace_id": "run-a"}, author="model:m")])))
        case("check: an unattributed decision fails", any("not human" in f for f in fails_with([
            json.dumps({"schema": SCHEMA, "event_id": "x2", "ts": "t", "session_id": "sess-0003", "seq": 1, "event": "row_sorted",
                        "set": "set-x", "round": 1, "author": UNATTRIBUTED, "data": {}})])))
        case("check: a repeated (session, seq) fails", any("repeats line" in f for f in fails_with([_ev(1, "session_ended", {})])))
        case("check: an unknown event fails", any("unknown event" in f for f in fails_with([_ev(7, "groups_guessed", {})])))
        case("check: a line that is not JSON fails", any("not JSON" in f for f in fails_with(["{nope"])))

        # wave 2a (AC-L17): a row in a new state counts as a classified row does
        info5 = _fixture(pathlib.Path(tmp) / "e")
        info5.ledger.write_text(info5.ledger.read_text().replace("ledger_schema: 1", "ledger_schema: 2")
                                .replace('state = "named"\nclass = ""', 'state = "labeled"\nclass = "generalization"'),
                                encoding="utf-8")
        info5.labels.write_text("trace_id,round,failure_id,present,author,checked_by\n", encoding="utf-8")
        p = plan_record(info5, 1, "model:m")
        drafted = {(r["trace_id"], r["present"]) for r in p["marks"]["add"] if r["failure_id"] == "F01"}
        case("a labeled row gets its marks drafted like a classified row's: 1 for examples, 0 elsewhere (AC-L17)",
             drafted == {("run-a", "1"), ("run-b", "0"), ("run-c", "0"), ("run-d", "0")})
        apply_record(info5, p)
        info5.log.write_text("\n".join([
            _ev(1, "mark_checked", {"trace_id": "run-b", "failure_id": "F01", "present": 0,
                                    "seen": {"present": "0", "checked_by": ""}}),
            _ev(2, "row_sorted", {"failure_id": "F01", "class": "specification", "why": "",
                                  "seen": {"state": "labeled", "class": "generalization"}})]) + "\n", encoding="utf-8")
        led_before = info5.ledger.read_text()
        p = plan_record(info5, 1)
        case("a labeled row's mark is checked like a classified row's (AC-L17)",
             [i["event"] for i in p["apply"]] == ["mark_checked"])
        case("a class decision from the form on a labeled row is a conflict, left alone (AC-L17)",
             any(c["event"] == "row_sorted" and "re-sorted only in chat" in c["why"] for c in p["conflicts"]))
        apply_record(info5, p)
        row = next(r for r in load_ledger(info5.ledger)["rows"] if r["id"] == "F01")
        case("the conflict changes nothing: the row stays labeled, generalization", info5.ledger.read_text() == led_before
             and row["state"] == "labeled" and row["class"] == "generalization")

    try:
        import ax_serve
        results.extend(ax_serve.selftest_server())
    except Exception as exc:  # report, do not hide
        results.append((f"server fixtures ran ({exc!r})", False))

    for name, ok in results:
        print(("ok    " if ok else "FAIL  ") + name)
    failed = [n for n, ok in results if not ok]
    print(f"ax_log selftest: {len(results) - len(failed)} of {len(results)} fixtures as expected")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
