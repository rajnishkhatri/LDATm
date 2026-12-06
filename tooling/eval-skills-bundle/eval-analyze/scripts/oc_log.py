#!/usr/bin/env python3
"""The open-coding session log and observations, for AC-N7 to AC-N12 of the wave-1 spec.

Usage (the binding is found by walking up from the working directory, or given by --binding):

  python3 oc_log.py check  --set SET                    the log and observations.csv are sound
  python3 oc_log.py state  --set SET [--round N]        one line per trace: status and counts
  python3 oc_log.py export --set SET [--round N] [--out FILE]
                                                        the export JSON, built from the log on disk
  python3 oc_log.py record --set SET [--round N] [--write]
                                                        notes.csv and observations.csv from the log
  python3 oc_log.py selftest                            run the fixtures (no workspace needed)

The log is `<evidence_home>/sets/<set>/open-coding-events.jsonl`. Only oc_serve.py appends
to it, and nothing edits or removes a line. Each line is one JSON object. The server writes
schema `eval.open_coding.event/2`; `check` reads `/1` lines (the pilot's) too. The latest
`answer_saved` line for a trace is that trace's current answer. Browser storage is a cache,
never the record.

Who a line names (AC-N12): an `answer_saved` line holds a decision, so it carries the
binding's `human:<id>`. Every other line (session start or end, trace opened, export) holds
no decision, and the server cannot tell who has the page open, so a `/2` line carries
`author = "unattributed"`. A `/1` line may carry `human:<id>`, since no line is edited. A
`model:` author fails on every line.

`check` also checks observations.csv against notes.csv (AC-N7): the fields of spec §2.0,
human authors, binding stages, at most one `first` and one `separate` per trace, and the
picked observation's text equal byte for byte to the note it fills.

`record` copies the reader's words byte for byte (AC-N4, AC-N7). Without `--write` it only
prints what it would do. With `--write` it:
  - appends a notes.csv row for a ready trace with no row yet in this round;
  - fills a cell that reads `PENDING HUMAN` from the reader's answer;
  - appends each typed observation not already in observations.csv, and fills an empty
    `picked` cell;
  - never changes a cell the reader already filled: a difference is listed as a conflict for
    the scribe to take to the reader, and that trace is left alone;
  - copies both files to `.record-backups/<stamp>/` first, then runs `eval_ledger.py check`
    and this script's own observations check.
A trace that is not ready (no pass or fail, "later", or a fail still missing a piece) is
listed with what it still needs.

This script writes no note, label or stage of its own. It reads no trace file.
Exit codes: 0 sound, 1 a problem was found (check) or a conflict blocked a trace (record),
2 the binding or the set is missing.
"""
from __future__ import annotations

import argparse
import collections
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
import sys
import tempfile
import tomllib

sys.dont_write_bytecode = True
if (_here := __import__("os").path.dirname(__import__("os").path.abspath(__file__))) not in sys.path:
    sys.path.insert(0, _here)  # the sibling scripts import under python -I (or -P) too

HERE = pathlib.Path(__file__).resolve().parent
LEDGER = HERE.parent.parent / "eval-lifecycle" / "scripts" / "eval_ledger.py"

SCHEMA_V1 = "eval.open_coding.event/1"
SCHEMA = "eval.open_coding.event/2"
SCHEMAS = (SCHEMA_V1, SCHEMA)
LOG_NAME = "open-coding-events.jsonl"
EVENTS = ("session_started", "trace_opened", "answer_saved", "exported", "session_ended")
DECISIONS = ("answer_saved",)
TRACE_EVENTS = ("trace_opened", "answer_saved")
UNATTRIBUTED = "unattributed"
HUMAN = re.compile(r"^human:[A-Za-z0-9._-]+$")
PENDING = "PENDING HUMAN"
NOTES_HEADER = ["trace_id", "round", "reader_label", "note", "second_note",
                "first_bad_stage", "last_good_stage", "author", "at"]
OBS_HEADER = ["trace_id", "round", "stage", "anchor", "text", "picked", "author", "at"]
# The page's own pattern for a citation pointer, so "words" means the same here as on the page.
CITE_RE = re.compile(r"\[(?:(?:test |setup )?step \d+[^\]\n]*|same as [^\]\n]+|[^\]\n]+ (?:row|line) \d+|[^\]\n]+:[^\]\n]+)\]")


# ---------------------------------------------------------------- binding and set

class SetupError(Exception):
    pass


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
    chain = b.get("chain", {})
    stages = [s for s in chain.get("stages", []) if s]
    if not top.get("evidence_home") or not stages:
        raise SetupError(f"{path} needs [binding].evidence_home and [chain].stages")

    def home(v):
        p = pathlib.Path(os.path.expanduser(str(v)))
        return p if p.is_absolute() else workspace / p

    labelers = [x for x in top.get("labelers", []) if HUMAN.match(str(x))]
    return {
        "path": path,
        "workspace": workspace,
        "evidence_home": home(top["evidence_home"]),
        "labelers": labelers,
        "stages": stages,
        "fails_when": dict(chain.get("fails_when", {})),
    }


class SetInfo:
    """One approved set: its folder, its included traces in reading order, and its log."""

    def __init__(self, binding: dict, set_name: str):
        self.name = set_name
        self.binding = binding
        self.binding_path = binding["path"]
        self.workspace = binding["workspace"]
        self.dir = binding["evidence_home"] / "sets" / set_name
        self.stages = binding["stages"]
        self.labelers = binding["labelers"]
        self.sample = self.dir / "sample.csv"
        if not self.sample.is_file():
            raise SetupError(f"no sample.csv in {self.dir}")
        raw = self.sample.read_bytes()
        self.sample_sha256 = hashlib.sha256(raw).hexdigest()
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")))
        inc = [r for r in rows if str(r.get("included", "")).strip() in ("1", "true", "yes")]
        inc.sort(key=lambda r: int(r.get("order") or 0))
        self.trace_ids = [r["trace_id"] for r in inc]
        self.all_ids = {r["trace_id"] for r in rows}
        self.log = self.dir / LOG_NAME
        self.notes = self.dir / "notes.csv"
        self.observations = self.dir / "observations.csv"


# ---------------------------------------------------------------- reading the log

def read_lines(path: pathlib.Path) -> list[tuple[int, dict | None, str]]:
    """(line number, object or None, error) for every non-empty line."""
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
            if not isinstance(obj, dict):
                out.append((n, None, "not a JSON object"))
                continue
            out.append((n, obj, ""))
    return out


def answer_problems(ans, stages: list[str]) -> list[str]:
    """What is wrong with one saved answer's shape. Empty when it is sound."""
    if not isinstance(ans, dict):
        return ["data.answer is not an object"]
    p = []
    if ans.get("reader_label", "") not in ("", "pass", "fail"):
        p.append(f"reader_label {ans.get('reader_label')!r} is not pass, fail or empty")
    if not isinstance(ans.get("defer", False), bool):
        p.append("defer is not true or false")
    obs = ans.get("obs", [])
    if not isinstance(obs, list):
        return p + ["obs is not a list"]
    ids = set()
    for i, o in enumerate(obs):
        if not isinstance(o, dict):
            p.append(f"obs[{i}] is not an object")
            continue
        for k in ("id", "stage", "text"):
            if not isinstance(o.get(k), str):
                p.append(f"obs[{i}].{k} is missing or not text")
        if o.get("stage") not in stages:
            p.append(f"obs[{i}].stage {o.get('stage')!r} is not a binding stage")
        if not isinstance(o.get("anchor", ""), str):
            p.append(f"obs[{i}].anchor is not text")
        if o.get("id") in ids:
            p.append(f"obs[{i}].id {o.get('id')!r} repeats")
        ids.add(o.get("id"))
    for k in ("first", "separate"):
        if not isinstance(ans.get(k, ""), str):
            p.append(f"{k} is not text")
    # A pick that names a removed observation is allowed: the page then treats it as no pick.
    lg = ans.get("last_good_stage", "")
    if lg and lg not in stages:
        p.append(f"last_good_stage {lg!r} is not a binding stage")
    return p


def author_problem(obj: dict, labelers: list[str]) -> str:
    """AC-N10, AC-N12: who a line may name, by its schema and event. Empty when sound."""
    author, ev, schema = str(obj.get("author", "")), obj.get("event"), obj.get("schema")
    if author.startswith("model:"):
        return f"author {author!r} is a model; only a person writes this log (AC-N10)"
    if ev in DECISIONS:
        if not HUMAN.match(author):
            return f"author {author!r} is not human:<id>; a decision line names the binding's person (AC-N8)"
        if labelers and author not in labelers:
            return f"author {author} is not in the binding's labelers"
        return ""
    if schema == SCHEMA:
        return "" if author == UNATTRIBUTED else (
            f"author {author!r} on a line with no decision; under {SCHEMA} it must be {UNATTRIBUTED!r} (AC-N12)")
    return "" if HUMAN.match(author) or author == UNATTRIBUTED else f"author {author!r} is not human:<id>"


def check_log(info: SetInfo) -> tuple[list[str], list[str]]:
    """(failures, warnings) for the whole log."""
    fails, warns = [], []
    seen_pair, seen_id = {}, {}
    last_ts = ""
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
        ev = obj.get("event")
        if ev not in EVENTS:
            fails.append(f"{where}: unknown event {ev!r}")
        prob = author_problem(obj, info.labelers)
        if prob:
            fails.append(f"{where}: {prob}")
        if obj.get("set") not in ("", None) and obj.get("set") != info.name:
            fails.append(f"{where}: set {obj.get('set')!r} is not {info.name!r}")
        pair = (obj.get("session_id"), obj.get("seq"))
        if pair in seen_pair:
            fails.append(f"{where}: session {pair[0]} seq {pair[1]} already logged at line {seen_pair[pair]}")
        else:
            seen_pair[pair] = n
        eid = obj.get("event_id")
        if eid in seen_id:
            fails.append(f"{where}: event_id repeats line {seen_id[eid]}")
        else:
            seen_id[eid] = n
        if ev in TRACE_EVENTS:
            tid = obj.get("trace_id")
            if tid not in info.trace_ids:
                fails.append(f"{where}: trace_id {tid!r} is not an included trace of {info.name}")
        if ev == "answer_saved":
            data = obj.get("data") if isinstance(obj.get("data"), dict) else {}
            for prob in answer_problems(data.get("answer"), info.stages):
                fails.append(f"{where}: {prob}")
        ts = str(obj.get("ts", ""))
        if ts and last_ts and ts < last_ts:
            warns.append(f"{where}: ts {ts} is earlier than the line before ({last_ts}); the file's order still decides")
        last_ts = max(last_ts, ts)
    if info.sample_sha256 and info.log.exists():
        for n, obj, _ in read_lines(info.log):
            if obj and obj.get("sample_sha256") not in (None, "", info.sample_sha256):
                warns.append(f"{info.log.name}:{n}: written against another sample.csv ({str(obj.get('sample_sha256'))[:12]}…)")
                break
    return fails, warns


def latest_answers(info: SetInfo, round_n: int) -> dict[str, dict]:
    """trace_id -> {"answer", "author", "ts", "line"} from the last answer_saved line in file order."""
    out = {}
    for n, obj, _ in read_lines(info.log):
        if not obj or obj.get("event") != "answer_saved" or obj.get("round") != round_n:
            continue
        data = obj.get("data") if isinstance(obj.get("data"), dict) else {}
        ans = data.get("answer")
        if not isinstance(ans, dict) or obj.get("trace_id") not in info.trace_ids:
            continue
        out[obj["trace_id"]] = {"answer": ans, "author": obj.get("author", ""), "ts": obj.get("ts", ""), "line": n}
    return out


# ---------------------------------------------------------------- observations.csv (AC-N7)

def read_any_csv(path: pathlib.Path) -> tuple[list[str], list[dict]]:
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        header = next(reader, [])
        rows = [dict(zip(header, r)) for r in reader if any(c.strip() for c in r)]
    return header, rows


def observation_problems(info: SetInfo) -> tuple[list[str], str]:
    """(problems, summary) for observations.csv against notes.csv. Reads; writes nothing."""
    bad: list[str] = []
    notes_path, obs_path = info.notes, info.observations
    if not notes_path.exists() and not obs_path.exists():
        return [], "nothing recorded yet: no notes.csv and no observations.csv"
    notes_rows: list[dict] = []
    if notes_path.exists():
        header, notes_rows = read_any_csv(notes_path)
        if header != NOTES_HEADER:
            bad.append(f"notes.csv header is {header}, expected {NOTES_HEADER}")
    else:
        bad.append("observations.csv exists but notes.csv does not")
    obs_rows: list[dict] = []
    if obs_path.exists():
        header, obs_rows = read_any_csv(obs_path)
        if header != OBS_HEADER:
            bad.append(f"observations.csv header is {header}, expected {OBS_HEADER}")
    picks: dict[tuple[str, str, str], int] = collections.Counter()
    for i, o in enumerate(obs_rows, 2):
        where = f"observations.csv line {i} ({o.get('trace_id', '?')})"
        if not o.get("author", "").startswith("human:"):
            bad.append(f"{where}: author is {o.get('author')!r}; only a person may write an observation")
        if o.get("stage") not in info.stages:
            bad.append(f"{where}: stage {o.get('stage')!r} is not one of {info.stages}")
        if o.get("picked", "") not in ("first", "separate", ""):
            bad.append(f"{where}: picked is {o.get('picked')!r}")
        if not o.get("text", "").strip():
            bad.append(f"{where}: an observation with no words was recorded")
        if o.get("trace_id") not in info.all_ids:
            bad.append(f"{where}: this trace is not in sample.csv")
        if o.get("picked"):
            picks[(o.get("trace_id", ""), o.get("round", ""), o["picked"])] += 1
    for (tid, rnd, which), n in picks.items():
        if n > 1:
            bad.append(f"{tid} round {rnd}: {n} observations are picked as {which}; at most one is allowed")
    by_trace: dict[tuple[str, str], dict[str, str]] = {}
    for o in obs_rows:
        if o.get("picked"):
            by_trace.setdefault((o.get("trace_id", ""), o.get("round", "")), {})[o["picked"]] = o.get("text", "")
    for i, n in enumerate(notes_rows, 2):
        key = (n.get("trace_id", ""), n.get("round", ""))
        where = f"notes.csv line {i} ({key[0]})"
        if not n.get("author", "").startswith("human:"):
            bad.append(f"{where}: author is {n.get('author')!r}; only a person may write a note")
        marked = by_trace.get(key, {})
        if n.get("reader_label") == "fail" and obs_rows:
            if "first" not in marked and n.get("note") != PENDING:
                bad.append(f"{where}: a fail with no observation picked as first")
            elif "first" in marked and marked["first"] != n.get("note"):
                bad.append(f"{where}: note is not the picked observation byte for byte")
        if marked.get("separate") and marked["separate"] != n.get("second_note"):
            bad.append(f"{where}: second_note is not the observation picked as separate")
    return bad, f"{len(notes_rows)} notes, {len(obs_rows)} observations, {len(bad)} problem(s)"


# ---------------------------------------------------------------- the page's rules, in Python

def words(s) -> str:
    return re.sub(r"\s+", " ", CITE_RE.sub("", str(s or ""))).strip()


def obs_by_id(a: dict, oid: str):
    return next((o for o in a.get("obs", []) if o.get("id") == oid), None)


def chosen_first(a: dict):
    if a.get("reader_label") != "fail":
        return None
    picked = obs_by_id(a, a.get("first", ""))
    if picked:
        return picked
    filled = [o for o in a.get("obs", []) if words(o.get("text"))]
    return filled[0] if len(filled) == 1 else None


def missing(a: dict, stages: list[str]) -> list[str]:
    out = []
    if not a.get("reader_label") and not a.get("defer"):
        return ["choose pass, fail, or later"]
    if a.get("defer") and not a.get("reader_label"):
        return out
    if a.get("reader_label") != "fail":
        return out
    fo = chosen_first(a)
    if not fo:
        out.append("say which note is the first thing that went wrong")
    elif not words(fo.get("text")):
        out.append("the note picked as first has no words of yours yet")
    if fo and fo.get("stage") in stages and stages.index(fo["stage"]) > 0 and not a.get("last_good_stage"):
        out.append("choose the last stage that still worked")
    return out


def status_of(a: dict, stages: list[str]) -> str:
    if a.get("defer") and not a.get("reader_label"):
        return "later"
    if a.get("reader_label") == "pass":
        return "pass"
    if a.get("reader_label") == "fail":
        return "fail" if not missing(a, stages) else "fail, still missing a piece"
    if any(words(o.get("text")) for o in a.get("obs", [])):
        return "no pass or fail yet"
    return ""


def is_ready(a: dict, stages: list[str]) -> bool:
    return a.get("reader_label") == "pass" or (a.get("reader_label") == "fail" and not missing(a, stages))


def typed_obs(a: dict) -> list[dict]:
    return [o for o in a.get("obs", []) if str(o.get("text", "")).strip()]


def picked_of(a: dict, o: dict, fo) -> str:
    if a.get("reader_label") != "fail":
        return ""
    if fo and fo.get("id") == o.get("id"):
        return "first"
    if a.get("first") == o.get("id"):
        return "first"
    if a.get("separate") == o.get("id"):
        return "separate"
    return ""


def notes_row(tid: str, round_n: int, a: dict, author: str, ts: str, stages: list[str]) -> dict:
    fo = chosen_first(a)
    so = obs_by_id(a, a.get("separate", "")) if a.get("reader_label") == "fail" else None
    fail = a.get("reader_label") == "fail"
    return {
        "trace_id": tid, "round": str(round_n), "reader_label": a.get("reader_label", ""),
        "note": (fo["text"] if fo and words(fo.get("text")) else PENDING) if fail else "",
        "second_note": so["text"] if so and so.get("text") else "",
        "first_bad_stage": fo["stage"] if fail and fo else "",
        "last_good_stage": a.get("last_good_stage", "") if fail and fo and stages.index(fo["stage"]) > 0 else "",
        "author": author, "at": a.get("updated") or ts,
    }


def obs_rows(tid: str, round_n: int, a: dict, author: str) -> list[dict]:
    fo = chosen_first(a)
    return [{
        "trace_id": tid, "round": str(round_n), "stage": o["stage"], "anchor": o.get("anchor") or "",
        "text": o["text"], "picked": picked_of(a, o, fo), "author": author, "at": o.get("at", ""),
    } for o in typed_obs(a)]


# ---------------------------------------------------------------- export

def build_export(info: SetInfo, round_n: int) -> dict:
    latest = latest_answers(info, round_n)
    notes, obs, not_ready = [], [], []
    for tid in info.trace_ids:
        if tid not in latest:
            continue
        a, author, ts = latest[tid]["answer"], latest[tid]["author"], latest[tid]["ts"]
        if not a.get("reader_label") and not a.get("defer") and not typed_obs(a):
            continue
        if is_ready(a, info.stages):
            notes.append(notes_row(tid, round_n, a, author, ts, info.stages))
            obs.extend(obs_rows(tid, round_n, a, author))
        else:
            fo = chosen_first(a)
            status = status_of(a, info.stages) or "no pass or fail yet"
            need = ["choose pass or fail"] if a.get("defer") and not a.get("reader_label") else missing(a, info.stages)
            not_ready.append({
                "trace_id": tid, "round": str(round_n), "status": status, "reader_label": a.get("reader_label", ""),
                "still_needed": need, "last_good_stage": a.get("last_good_stage", ""),
                "observations": [{"stage": o["stage"], "anchor": o.get("anchor") or "", "text": o["text"],
                                  "picked": picked_of(a, o, fo), "at": o.get("at", "")} for o in typed_obs(a)],
                "author": author, "at": a.get("updated") or ts,
            })
    raw = info.log.read_bytes() if info.log.exists() else b""
    return {
        "source": "log",
        "log": str(info.log),
        "log_lines": raw.count(b"\n"),
        "log_sha256": hashlib.sha256(raw).hexdigest(),
        "set": info.name,
        "sample_sha256": info.sample_sha256,
        "round": round_n,
        "exported_at": now_iso(),
        "notes": notes,
        "observations": obs,
        "not_ready": not_ready,
    }


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


# ---------------------------------------------------------------- record

def read_csv(path: pathlib.Path, header: list[str]) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        r = csv.reader(fh)
        got = next(r, [])
        if got != header:
            raise SetupError(f"{path.name} header is {got}, not {header}")
        return [dict(zip(header, row)) for row in r if any(c.strip() for c in row)]


def write_csv(path: pathlib.Path, header: list[str], rows: list[dict]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=header)
        w.writeheader()
        w.writerows(rows)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def obs_key(r: dict) -> tuple:
    return (r["trace_id"], r["round"], r["stage"], r["anchor"], r["text"])


def plan_record(info: SetInfo, round_n: int) -> dict:
    latest = latest_answers(info, round_n)
    notes = read_csv(info.notes, NOTES_HEADER)
    observations = read_csv(info.observations, OBS_HEADER)
    obs_index = {}
    for i, r in enumerate(observations):
        obs_index.setdefault(obs_key(r), i)
    plan = {"append_notes": [], "fill_notes": [], "append_obs": [], "fill_picked": [],
            "conflicts": [], "not_ready": [], "already": [], "no_answer": []}
    for tid in info.trace_ids:
        if tid not in latest:
            plan["no_answer"].append(tid)
            continue
        a, author = latest[tid]["answer"], latest[tid]["author"]
        if not is_ready(a, info.stages):
            need = ["choose pass or fail"] if a.get("defer") and not a.get("reader_label") else missing(a, info.stages)
            if a.get("reader_label") or a.get("defer") or typed_obs(a):
                plan["not_ready"].append((tid, need))
            else:
                plan["no_answer"].append(tid)
            continue
        new = notes_row(tid, round_n, a, author, latest[tid]["ts"], info.stages)
        mine = [i for i, r in enumerate(notes) if r["trace_id"] == tid and r["round"] == str(round_n)]
        trace_conflicts, fills = [], []
        if len(mine) > 1:
            trace_conflicts.append(f"notes.csv has {len(mine)} rows for this trace in round {round_n}")
        elif mine:
            old = notes[mine[0]]
            for k in ("reader_label", "note", "second_note", "first_bad_stage", "last_good_stage"):
                if old[k] == new[k]:
                    continue
                if old[k] == PENDING and new[k] != PENDING:
                    fills.append((mine[0], k, new[k]))
                else:
                    trace_conflicts.append(f"notes.csv {k}: recorded {old[k]!r}, the form now says {new[k]!r}")
        obs_new, picked_fill = [], []
        for r in obs_rows(tid, round_n, a, author):
            k = obs_key(r)
            if k not in obs_index:
                obs_new.append(r)
                continue
            old = observations[obs_index[k]]
            if old["picked"] == r["picked"]:
                continue
            if old["picked"] == "":
                picked_fill.append((obs_index[k], r["picked"]))
            else:
                trace_conflicts.append(f"observations.csv picked for {r['text'][:40]!r}: recorded {old['picked']!r}, the form now says {r['picked']!r}")
        if trace_conflicts:
            plan["conflicts"].append((tid, trace_conflicts))
            continue
        if not mine:
            plan["append_notes"].append(new)
        plan["fill_notes"].extend(fills)
        plan["append_obs"].extend(obs_new)
        plan["fill_picked"].extend(picked_fill)
        if mine and not fills and not obs_new and not picked_fill:
            plan["already"].append(tid)
    plan["_notes"], plan["_obs"] = notes, observations
    return plan


def apply_record(info: SetInfo, plan: dict) -> pathlib.Path:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = info.dir / ".record-backups" / stamp
    backup.mkdir(parents=True, exist_ok=True)
    for p in (info.notes, info.observations):
        if p.exists():
            shutil.copy2(p, backup / p.name)
    notes = [dict(r) for r in plan["_notes"]]
    for i, k, v in plan["fill_notes"]:
        assert notes[i][k] == PENDING
        notes[i][k] = v
    notes.extend(plan["append_notes"])
    observations = [dict(r) for r in plan["_obs"]]
    for i, v in plan["fill_picked"]:
        assert observations[i]["picked"] == ""
        observations[i]["picked"] = v
    observations.extend(plan["append_obs"])
    write_csv(info.notes, NOTES_HEADER, notes)
    write_csv(info.observations, OBS_HEADER, observations)
    return backup


def run_checks(info: SetInfo) -> list[tuple[str, int, str]]:
    out = []
    if LEDGER.is_file():
        res = subprocess.run([sys.executable, "-B", str(LEDGER), "check", "--binding", str(info.binding_path)],
                             cwd=str(info.workspace), capture_output=True, text=True)
        out.append(("eval_ledger.py check", res.returncode, (res.stdout + res.stderr).strip()))
    else:
        out.append(("eval_ledger.py check", 2, f"not found at {LEDGER}; run it from the router's skill folder"))
    bad, summary = observation_problems(info)
    out.append(("oc_log.py observations", 1 if bad else 0, "\n".join(["FAIL " + b for b in bad] + [summary])))
    return out


# ---------------------------------------------------------------- CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "state", "export", "record"):
        sp = sub.add_parser(name)
        sp.add_argument("--set", required=True, help="the set's folder name under <evidence_home>/sets/")
        sp.add_argument("--binding", default="", help="path to .eval/binding.toml (default: found from the working directory)")
        sp.add_argument("--round", type=int, default=1,
                        help="the round (check accepts it for symmetry; it checks the whole log, every round)" if name == "check" else "the round")
        if name == "export":
            sp.add_argument("--out", default="")
        if name == "record":
            sp.add_argument("--write", action="store_true", help="write the files; without it, only show the plan")
    sub.add_parser("selftest")
    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    try:
        info = SetInfo(load_binding(pathlib.Path(args.binding) if args.binding else None), args.set)
    except SetupError as exc:
        print(f"oc_log: {exc}", file=sys.stderr)
        return 2

    if args.cmd == "check":
        fails, warns = check_log(info)
        n = len(read_lines(info.log))
        for w in warns:
            print("WARN", w)
        for f in fails:
            print("FAIL", f)
        print(f"oc_log check: {info.log} · {n} lines · {len(fails)} failures · {len(warns)} warnings")
        obad, summary = observation_problems(info)
        for b in obad:
            print("FAIL", b)
        print(f"oc_log check: observations · {summary}")
        return 1 if fails or obad else 0

    if args.cmd == "state":
        latest = latest_answers(info, args.round)
        for i, tid in enumerate(info.trace_ids, 1):
            if tid not in latest:
                print(f"#{i:<2} {tid}  (nothing saved)")
                continue
            a = latest[tid]["answer"]
            st = status_of(a, info.stages) or "nothing chosen"
            print(f"#{i:<2} {tid}  {st} · {len(typed_obs(a))} notes · saved {latest[tid]['ts']} (line {latest[tid]['line']})")
        return 0

    if args.cmd == "export":
        blob = json.dumps(build_export(info, args.round), indent=2, ensure_ascii=False)
        if args.out:
            pathlib.Path(args.out).write_text(blob + "\n", encoding="utf-8")
            print(f"wrote {args.out}")
        else:
            print(blob)
        return 0

    # record
    try:
        plan = plan_record(info, args.round)
    except SetupError as exc:
        print(f"oc_log: {exc}", file=sys.stderr)
        return 2
    print(f"record from {info.log.name}, round {args.round}:")
    for r in plan["append_notes"]:
        print(f"  append notes.csv      {r['trace_id']}  reader label {r['reader_label']}")
    for i, k, _ in plan["fill_notes"]:
        print(f"  fill PENDING HUMAN    {plan['_notes'][i]['trace_id']}  {k}")
    print(f"  append observations   {len(plan['append_obs'])}")
    for i, v in plan["fill_picked"]:
        print(f"  fill picked           {plan['_obs'][i]['trace_id']}  {v}")
    for tid in plan["already"]:
        print(f"  already recorded      {tid}")
    for tid, need in plan["not_ready"]:
        print(f"  not ready             {tid}  still needs: {'; '.join(need)}")
    for tid, why in plan["conflicts"]:
        print(f"  CONFLICT, left alone  {tid}")
        for w in why:
            print(f"      {w}")
    if plan["no_answer"]:
        print(f"  nothing saved yet     {len(plan['no_answer'])} traces")
    changes = plan["append_notes"] or plan["fill_notes"] or plan["append_obs"] or plan["fill_picked"]
    if not args.write:
        print("dry run: nothing written. Add --write to write." if changes else "nothing to write.")
        return 1 if plan["conflicts"] else 0
    if changes:
        backup = apply_record(info, plan)
        print(f"wrote notes.csv and observations.csv (backup in {backup})")
        for label, code, text in run_checks(info):
            print(f"  {label}: exit {code}")
            for line in text.splitlines()[-4:]:
                print(f"      {line}")
    else:
        print("nothing to write.")
    return 1 if plan["conflicts"] else 0


# ---------------------------------------------------------------- selftest

def _fixture(root: pathlib.Path) -> SetInfo:
    """A throwaway workspace: a binding, one set of three traces, no trace folders."""
    (root / ".eval").mkdir(parents=True)
    (root / ".eval" / "binding.toml").write_text(
        '[binding]\nevidence_home = "eval/evidence"\nauthored_home = "eval"\ntrace_source = "runs/run-*"\n'
        'labelers = ["human:reader"]\n\n[chain]\nstages = ["intake", "author", "replay"]\n', encoding="utf-8")
    d = root / "eval" / "evidence" / "sets" / "set-x"
    d.mkdir(parents=True)
    (d / "sample.csv").write_text("trace_id,order,included,exclude_reason\nrun-a,2,1,\nrun-b,1,1,\nrun-c,3,0,unfinished\nrun-d,4,1,\n", encoding="utf-8")
    return SetInfo(load_binding(root / ".eval" / "binding.toml"), "set-x")


def _line(seq, event, author, trace_id=None, data=None, schema=SCHEMA, session="sess-0001"):
    return json.dumps({"schema": schema, "event_id": f"e{session}{seq}", "ts": f"2026-01-01T00:00:{seq:02d}.000Z",
                       "session_id": session, "seq": seq, "event": event, "set": "set-x", "round": 1,
                       "sample_sha256": "", "trace_id": trace_id, "author": author, "data": data or {}})


def _answer(label="", obs=(), first="", separate="", lgs="", defer=False):
    return {"reader_label": label, "defer": defer, "obs": list(obs), "first": first, "separate": separate,
            "last_good_stage": lgs, "updated": "2026-01-01T00:00:00Z"}


def selftest() -> int:
    results = []

    def case(name, ok):
        results.append((name, bool(ok)))

    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        info = _fixture(root)
        case("reading order follows sample.csv's order, included only", info.trace_ids == ["run-b", "run-a", "run-d"])
        o1 = {"id": "o1", "stage": "author", "anchor": "[step 2: tap]", "text": "it tapped the wrong row", "at": "t"}
        o2 = {"id": "o2", "stage": "replay", "anchor": "", "text": "and the check never ran", "at": "t"}
        clean = [
            _line(1, "session_started", UNATTRIBUTED),
            _line(2, "trace_opened", UNATTRIBUTED, "run-b", {"n": 1}),
            _line(3, "answer_saved", "human:reader", "run-b", {"answer": _answer("pass")}),
            _line(4, "answer_saved", "human:reader", "run-a", {"answer": _answer("fail", [o1, o2], "o1", "o2", "intake")}),
            _line(5, "answer_saved", "human:reader", "run-d", {"answer": _answer("fail", [o2])}),
            _line(6, "exported", UNATTRIBUTED, None, {"from": "page"}),
            _line(1, "session_started", "human:reader", schema=SCHEMA_V1, session="sess-old1"),
        ]

        def check_with(lines):
            info.log.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return check_log(info)[0]

        case("a clean log passes: /2 visits unattributed, decisions human, an old /1 visit human", check_with(clean) == [])
        case("a model author fails", any("is a model" in f for f in check_with(clean + [_line(7, "trace_opened", "model:x", "run-a")])))
        case("a model author on a decision fails", any("is a model" in f for f in check_with(clean + [_line(7, "answer_saved", "model:x", "run-a", {"answer": _answer("pass")})])))
        case("a repeated (session, seq) fails", any("already logged" in f for f in check_with(clean + [_line(2, "trace_opened", UNATTRIBUTED, "run-a")])))
        case("an unknown event fails", any("unknown event" in f for f in check_with(clean + [_line(8, "label_guessed", UNATTRIBUTED)])))
        case("a line that is not JSON fails", any("not JSON" in f for f in check_with(clean + ["{not json"])))
        case("AC-N12: a /2 visit line naming a person fails", any("AC-N12" in f for f in check_with(clean + [_line(9, "session_ended", "human:reader")])))
        case("AC-N12: an unattributed decision line fails", any("decision line" in f for f in check_with(clean + [_line(9, "answer_saved", UNATTRIBUTED, "run-b", {"answer": _answer("pass")})])))
        case("a person outside labelers fails", any("labelers" in f for f in check_with(clean + [_line(9, "answer_saved", "human:other", "run-b", {"answer": _answer("pass")})])))
        case("a trace that is not included fails", any("not an included trace" in f for f in check_with(clean + [_line(9, "trace_opened", UNATTRIBUTED, "run-c")])))
        case("a stage outside the binding fails", any("not a binding stage" in f for f in check_with(clean + [_line(9, "answer_saved", "human:reader", "run-b", {"answer": _answer("fail", [dict(o1, stage="deploy")], "o1")})])))

        check_with(clean)
        ex = build_export(info, 1)
        case("export: ready traces become notes rows", [r["trace_id"] for r in ex["notes"]] == ["run-b", "run-a"])
        case("export: a fail still missing a piece keeps its typed words", ex["not_ready"] and ex["not_ready"][0]["observations"][0]["text"] == o2["text"]
             and "choose the last stage that still worked" in ex["not_ready"][0]["still_needed"])

        plan = plan_record(info, 1)
        case("record dry run plans two notes rows and writes nothing", len(plan["append_notes"]) == 2 and not info.notes.exists())
        apply_record(info, plan)
        rows = read_csv(info.notes, NOTES_HEADER)
        a_row = next(r for r in rows if r["trace_id"] == "run-a")
        case("record copies the picked note byte for byte, with stages", a_row["note"] == o1["text"] and a_row["second_note"] == o2["text"]
             and a_row["first_bad_stage"] == "author" and a_row["last_good_stage"] == "intake" and a_row["author"] == "human:reader")
        case("observations check passes after record", observation_problems(info)[0] == [])
        plan2 = plan_record(info, 1)
        case("a second record writes nothing", not (plan2["append_notes"] or plan2["fill_notes"] or plan2["append_obs"] or plan2["fill_picked"]))
        before = info.notes.read_bytes()
        info.log.write_text(info.log.read_text() + _line(10, "answer_saved", "human:reader", "run-a",
                            {"answer": _answer("fail", [dict(o1, text="reworded"), o2], "o1", "o2", "intake")}) + "\n", encoding="utf-8")
        plan3 = plan_record(info, 1)
        case("a reworded note is a conflict, and that trace is left alone", plan3["conflicts"] and plan3["conflicts"][0][0] == "run-a"
             and not plan3["append_notes"] and info.notes.read_bytes() == before)

        obs = read_csv(info.observations, OBS_HEADER)
        obs[0]["text"] = obs[0]["text"] + " (tidied)"
        write_csv(info.observations, OBS_HEADER, obs)
        case("observations check: a picked note that differs from notes.csv fails", any("byte for byte" in b for b in observation_problems(info)[0]))
        obs[0]["author"] = "model:x"
        write_csv(info.observations, OBS_HEADER, obs)
        case("observations check: a model author fails", any("only a person" in b for b in observation_problems(info)[0]))

    # the server: stamps, refusals, a resent queue written once
    try:
        import oc_serve
        results.extend(oc_serve.selftest_server())
    except Exception as exc:  # report, do not hide
        results.append((f"server fixtures ran ({exc!r})", False))

    for name, ok in results:
        print(("ok    " if ok else "FAIL  ") + name)
    failed = [n for n, ok in results if not ok]
    print(f"oc_log selftest: {len(results) - len(failed)} of {len(results)} fixtures as expected")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
