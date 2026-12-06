"""eval_measure.py: the calculator core of the eval-* skill family (wave 2a).

eval_ledger.py loads this module by its path (importlib), so it works under
`python3 -I`, and binds itself to it with bind(). It is not a command of its own:
its command line is `eval_ledger.py measure ...`, and its fixtures run inside
`eval_ledger.py selftest`.

It reads the wave-2a files (the rubric, the rubric labels, the split, the check
and its runs), computes every wave-2a number, and refuses what the keystone
forbids (ADR 0002). It writes nothing. Standard library only, Python 3.11 or
later. It calls no model and opens no connection.

Honest limit: provenance is checked as recorded. The core cannot tell who typed a
label, or whether a verdict came from the judge or was typed by someone.
"""

from __future__ import annotations

import ast
import csv
import datetime as dt
import hashlib
import io
import json
import math
import random
import re
import sys
import tomllib
import unicodedata
from fractions import Fraction
from pathlib import Path

L = None  # the eval_ledger module, set by bind()


def bind(ledger_module):
    global L
    L = ledger_module


WAVE2A_STATES = ("rubric agreed", "labeled", "split", "tuned", "frozen")
RUBRIC_KEYS = {"failure", "expert", "pass_definition", "fail_definition", "rules", "shows", "check_kind",
               "drafted_by", "agreed_by", "agreed_at", "example"}
EXAMPLE_KEYS = {"trace", "set", "label", "why"}
LABELS_HEADER = ["trace_id", "set", "failure_id", "label", "reason", "author", "at"]
PILES_HEADER = ["trace_id", "set", "pile", "label_at_split", "added_by"]
VERDICTS_HEADER = ["trace_id", "set", "verdict", "reasoning"]
SPLIT_KEYS = {"failure", "labels_sha256", "seed", "training_share", "labels_through", "examples", "approved_by",
              "approved_at", "amendment"}
AMENDMENT_KEYS = {"at", "traces", "approved_by", "why"}
CHECK_KEYS = {"failure", "kind", "file", "shows", "judge_model", "temperature", "bar", "bar_why", "drafted_by",
              "approved_by", "approved_at", "approved_check", "frozen_check", "frozen_by", "frozen_at", "line",
              "line_by", "line_at", "line_why"}
RUN_KEYS = {"run", "purpose", "check", "kind", "judge_model", "temperature", "route", "isolation",
            "measured_set", "started_at", "collected_at", "author"}
PURPOSES = ("dev", "stability", "test", "measured")
PILES = ("training", "development", "test")
UTC_TEXT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
RUN_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
CHECK_ID_RE = re.compile(r"^[0-9a-f]{12}$")


# ======================================================================
# Times (spec §2.0: every wave-2a record carries a UTC date and time)
# ======================================================================

def utc(value):
    """The value as an aware UTC datetime, or None when it is not a UTC date and time."""
    if isinstance(value, dt.datetime):
        if value.tzinfo is None or value.utcoffset() != dt.timedelta(0) or value.microsecond:
            return None
        return value.astimezone(dt.timezone.utc)
    if isinstance(value, str) and UTC_TEXT_RE.match(value):
        try:
            return dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        except ValueError:
            return None
    return None


def utc_text(value):
    t = utc(value)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ") if t else str(value)


# ======================================================================
# Reading the wave-2a files of one failure
# ======================================================================

class Measure:
    """Everything recorded for one failure under the wave-2a files."""

    def __init__(self, fid):
        self.fid = fid
        self.rubric_path = None
        self.rubric = None          # the parsed toml block, or None
        self.rubric_fm = None
        self.rubric_text = ""
        self.labels_path = None
        self.labels = None          # list of rows (dicts with _line), or None when the file is absent
        self.labels_bytes = b""
        self.split_dir = None
        self.split = None           # the parsed split.toml, or None
        self.piles = None           # list of piles.csv rows, or None
        self.check = None           # the parsed check.toml, or None
        self.check_text_bytes = None
        self.runs = {}              # name -> run dict
        self.archives = []          # the earlier splits, kept in split-<n>/
        self.load_fails = {}        # file kind -> the problems found while reading it


class _Tee:
    """A Findings that also keeps its own copy, so each command can refuse on the files it reads."""

    def __init__(self, F, into):
        self.F, self.into = F, into

    def fail(self, msg):
        self.F.fail(msg)
        self.into.append(msg)

    def warn(self, msg):
        self.F.warn(msg)


def failure_ids(b, rows):
    """Every failure id that has a row or any wave-2a file."""
    ids = {r.get("id") for r in rows if isinstance(r.get("id"), str)}
    if b.authored_home.is_dir():
        ids |= {p.name[len("rubric-"):-len(".md")] for p in b.authored_home.glob("rubric-*.md")}
    for sub in ("align", "measure"):
        root = b.evidence_home / sub
        if root.is_dir():
            ids |= {p.name for p in root.iterdir() if p.is_dir()}
    return sorted(ids)


def _read_toml(path, where, F):
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        F.fail(f"{where} does not parse: {exc}")
        return None


def load_measure(b, fid, F):
    m = Measure(fid)

    def tee(kind):
        return _Tee(F, m.load_fails.setdefault(kind, []))

    m.rubric_path = b.authored_home / f"rubric-{fid}.md"
    if m.rubric_path.is_file():
        fm, text = L.read_concept(m.rubric_path)
        m.rubric_fm, m.rubric_text = fm, text
        blocks = L.toml_blocks(text)
        if len(blocks) != 1:
            tee("rubric").fail(f"rubric-{fid}.md: must hold exactly one fenced toml block; found {len(blocks)}")
        else:
            try:
                m.rubric = tomllib.loads(blocks[0])
            except tomllib.TOMLDecodeError as exc:
                tee("rubric").fail(f"rubric-{fid}.md: the toml block does not parse: {exc}")
    m.labels_path = b.evidence_home / "align" / fid / "rubric-labels.csv"
    if m.labels_path.is_file():
        m.labels_bytes = m.labels_path.read_bytes()
        m.labels = L.read_csv(m.labels_path, LABELS_HEADER, f"align/{fid}/rubric-labels.csv", tee("labels"))
    m.split_dir = b.evidence_home / "measure" / fid
    if (m.split_dir / "split.toml").is_file():
        m.split = _read_toml(m.split_dir / "split.toml", f"measure/{fid}/split.toml", tee("split"))
    if (m.split_dir / "piles.csv").is_file():
        m.piles = L.read_csv(m.split_dir / "piles.csv", PILES_HEADER, f"measure/{fid}/piles.csv", tee("split"))
    m.archives = []  # [(n, split.toml, piles rows)] of the earlier splits a re-split kept in split-<n>/
    if m.split_dir.is_dir():
        for folder in sorted((p for p in m.split_dir.iterdir() if p.is_dir() and re.fullmatch(r"split-\d+", p.name)),
                             key=lambda p: int(p.name.split("-")[1])):
            where = f"measure/{fid}/{folder.name}"
            toml = _read_toml(folder / "split.toml", f"{where}/split.toml", tee("split")) \
                if (folder / "split.toml").is_file() else None
            rows = L.read_csv(folder / "piles.csv", PILES_HEADER, f"{where}/piles.csv", tee("split")) \
                if (folder / "piles.csv").is_file() else None
            if toml is None or rows is None:
                tee("split").fail(f"{where}: an earlier split keeps both split.toml and piles.csv (DR-6)")
            m.archives.append((int(folder.name.split("-")[1]), toml, rows or []))
    if (m.split_dir / "check.toml").is_file():
        m.check = _read_toml(m.split_dir / "check.toml", f"measure/{fid}/check.toml", tee("check"))
        if isinstance(m.check, dict) and isinstance(m.check.get("file"), str):
            text_path = m.split_dir / Path(m.check["file"]).name
            if text_path.is_file():
                m.check_text_bytes = text_path.read_bytes()
    runs_root = m.split_dir / "runs"
    if runs_root.is_dir():
        for folder in sorted(p for p in runs_root.iterdir() if p.is_dir()):
            m.runs[folder.name] = load_run(fid, folder, tee("runs"))
    return m


def load_run(fid, folder, F):
    where = f"measure/{fid}/runs/{folder.name}"
    run = {"name": folder.name, "dir": folder, "toml": None, "verdicts": None,
           "prompts": sorted(p.stem for p in (folder / "prompts").glob("*.txt")) if (folder / "prompts").is_dir() else []}
    if (folder / "run.toml").is_file():
        run["toml"] = _read_toml(folder / "run.toml", f"{where}/run.toml", F)
    else:
        F.fail(f"{where}: run.toml is missing")
    if (folder / "verdicts.csv").is_file():
        run["verdicts"] = L.read_csv(folder / "verdicts.csv", VERDICTS_HEADER, f"{where}/verdicts.csv", F)
    return run


def latest_labels(m):
    """{trace_id: the trace's last row} (spec §2.0: a trace's latest row is its label)."""
    out = {}
    for r in m.labels or []:
        out[r["trace_id"]] = r
    return out


# ======================================================================
# check, at rest: every wave-2a file of every failure (AC-V8, AC-V9)
# ======================================================================

def check_all(b, rows, sets, measures, F):
    """Hold every failure's wave-2a files to their rules. Called by `eval_ledger.py check`."""
    by_id = {r.get("id"): r for r in rows if isinstance(r.get("id"), str)}
    for fid, m in sorted(measures.items()):
        row = by_id.get(fid)
        if row is None:
            if m.rubric_path.is_file() or m.labels is not None or m.split_dir.is_dir():
                F.fail(f"wave-2a files exist for {fid}, which is not a row of the ledger")
            continue
        check_judge_keys(b, m, F)
        check_rubric(b, m, sets, F)
        check_labels(b, m, sets, F)
        check_split(b, m, sets, F)
        check_check(b, m, row, sets, F)
        check_leaks(b, m, F)
        check_runs(b, m, row, sets, F)


def check_judge_keys(b, m, F):
    """AC-B12: a kind = "judge" check needs both judge keys set in the binding."""
    if not isinstance(m.check, dict) or m.check.get("kind") != "judge":
        return
    for key in ("judge_model", "judge_runner"):
        if getattr(b, key) == L.NONE:
            F.fail(f"measure/{m.fid}/check.toml: a judge check exists while the binding's {key} is <none>; "
                   "eval-measure asks the person for both judge keys first (AC-B12, AC-B14)")


def shows_problem(b, shows):
    """None when `shows` is a non-empty list of files or file:json.path values inside the trace folder."""
    if not isinstance(shows, list) or not shows or not all(isinstance(e, str) and e for e in shows):
        return "must be a non-empty list of trace files or file:json.path values"
    for entry in shows:
        file_part = entry.split(":", 1)[0]
        p = Path(file_part)
        if ":" in entry and not L.AT_RE.match(entry):
            return f"{entry!r} is not a file or a file:json.path value"
        if p.is_absolute() or ".." in p.parts or not file_part:
            return f"{entry!r} must name a file inside the trace folder"
        if b.excluded(p):
            return f"{entry!r} is an excluded path, which is never read (AC-T1)"
    return None


def check_rubric(b, m, sets, F):
    """The rubric's format and its person-only fields (AC-V8, AC-G11, AC-A4, AC-A5)."""
    if not m.rubric_path.is_file():
        return
    where = f"rubric-{m.fid}.md"
    fm = m.rubric_fm
    if fm is None or fm.get("type") != "rubric":
        F.fail(f"{where}: frontmatter must have type: rubric")
    if fm is None or fm.get("rubric_schema") != "1":
        F.fail(f"{where}: frontmatter must have rubric_schema: 1")
    r = m.rubric
    if not isinstance(r, dict):
        return  # the parse failure is already reported
    for key in sorted(set(r) - RUBRIC_KEYS):
        F.fail(f"{where}: unknown key {key}")
    if r.get("failure") != m.fid:
        F.fail(f"{where}: failure must be {m.fid!r}, the failure the file is named for; got {r.get('failure')!r}")
    for key in ("pass_definition", "fail_definition"):
        if not isinstance(r.get(key), str) or not r[key].strip():
            F.fail(f"{where}: needs {key}, in the expert's words")
    rules = r.get("rules", [])
    if not isinstance(rules, list) or not all(isinstance(x, str) and x.strip() for x in rules):
        F.fail(f"{where}: rules must be a list of decision rules")
    problem = shows_problem(b, r.get("shows"))
    if problem:
        F.fail(f"{where}: needs shows, the trace parts the expert sees and the check is given: {problem} (AC-V8)")
    if r.get("check_kind") not in ("code", "judge"):
        F.fail(f"{where}: needs check_kind, code or judge, decided with the agreement; got {r.get('check_kind')!r} "
               "(AC-V8, AC-A5)")
    problem = L.author_problem(r.get("drafted_by"), b)
    if problem:
        F.fail(f"{where}: drafted_by {problem}")
    expert, agreed = r.get("expert"), r.get("agreed_by")
    pending = agreed == L.PENDING
    if not (pending and expert == L.PENDING):
        problem = L.author_problem(expert, b, model=False)
        if problem:
            F.fail(f"{where}: expert {problem}; the expert is a listed person (AC-G11)")
    if not pending:
        problem = L.author_problem(agreed, b, model=False)
        if problem:
            F.fail(f"{where}: agreed_by {problem}; only the expert agrees a rubric (AC-G11, AC-G8)")
        elif agreed != expert:
            F.fail(f"{where}: agreed_by {agreed} must be the rubric's expert, {expert} (AC-G11, AC-A5)")
        if utc(r.get("agreed_at")) is None:
            F.fail(f"{where}: agreed_at must be the UTC date and time of the agreement")
    examples = r.get("example", [])
    if not isinstance(examples, list) or not all(isinstance(e, dict) for e in examples):
        F.fail(f"{where}: [[example]] entries must be tables")
        return
    labels_seen = {e.get("label") for e in examples}
    for label in ("pass", "fail"):
        if label not in labels_seen:
            F.fail(f"{where}: needs at least one {label} example (spec §2.0, AC-A4)")
    latest = latest_labels(m)
    for n, e in enumerate(examples, 1):
        tid, set_name = e.get("trace"), e.get("set")
        etag = f"{where}: example {n} ({tid})"
        if set(e) != EXAMPLE_KEYS:
            F.fail(f"{etag}: needs exactly {', '.join(sorted(EXAMPLE_KEYS))}")
        if e.get("label") not in ("pass", "fail"):
            F.fail(f"{etag}: label must be pass or fail")
        if not isinstance(e.get("why"), str) or not e["why"].strip():
            F.fail(f"{etag}: why needs the expert's words")
        s = sets.get(set_name)
        if s is None or s.planned or not s.approved or tid not in s.included:
            F.fail(f"{etag}: {tid} is not an included trace of the approved set {set_name!r} (AC-V8)")
        if pending:
            continue
        if not any(x["trace_id"] == tid and x["author"] == expert for x in m.labels or []):
            F.fail(f"{etag}: {tid} has no contract row by the expert in align/{m.fid}/rubric-labels.csv; the "
                   "agreement appends one per example (AC-V8, AC-A5)")
        elif tid in latest and latest[tid]["label"] != e.get("label"):
            F.fail(f"{etag}: labeled {e.get('label')} in the rubric, which differs from the expert's latest label "
                   f"for {tid}, {latest[tid]['label']} (AC-V8)")


def check_labels(b, m, sets, F):
    """The rubric labels: the label record's contract (AC-A6, AC-A12) and AC-Q2's one expert."""
    if m.labels is None:
        return
    where = f"align/{m.fid}/rubric-labels.csv"
    expert = m.rubric.get("expert") if isinstance(m.rubric, dict) else None
    prev = None
    for r in m.labels:
        tid = r["trace_id"]
        tag = f"{where} line {r['_line']} ({tid})"
        if r["failure_id"] != m.fid:
            F.fail(f"{tag}: failure_id {r['failure_id']!r} is not the folder's failure {m.fid} (AC-V8)")
        if r["label"] not in ("pass", "fail", "defer"):
            F.fail(f"{tag}: label must be pass, fail or defer; got {r['label']!r} (AC-V8, AC-A6)")
        elif r["label"] == "fail" and not r["reason"].strip():
            F.fail(f"{tag}: a fail needs the expert's reason, in their words (AC-V8, AC-A6; handbook \"The review "
                   "tool\": \"require a reason on every fail\")")
        if not b.is_person(expert):
            F.fail(f"{tag}: author {r['author']} cannot be the expert: rubric-{m.fid}.md names no listed expert "
                   "(AC-Q2)")
        elif r["author"] != expert:
            F.fail(f"{tag}: author {r['author']} is not the rubric's expert {expert}; on the one-expert path every "
                   "rubric label is the expert's, never a model's or another person's (AC-Q2, AC-G9, AC-A3)")
        t = utc(r["at"])
        if t is None:
            F.fail(f"{tag}: at must be a UTC date and time, YYYY-MM-DDTHH:MM:SSZ; got {r['at']!r}")
        elif prev is not None and t < prev:
            F.fail(f"{tag}: at {r['at']} goes back in time; rows are only appended, the moment the expert answers, "
                   "and never rewritten (AC-A6, AC-A8)")
        else:
            prev = t
        s = sets.get(r["set"])
        if s is None or s.planned or not s.approved or tid not in s.included:
            F.fail(f"{tag}: {tid} is not an included trace of the approved set {r['set']!r} (AC-V8, AC-A10)")


# ======================================================================
# The split (DR-6)
# ======================================================================

def round_half_up(x):
    return math.floor(x + Fraction(1, 2))


def derived_seed(fid, labels_sha256):
    """DR-6: the first 8 hex digits of the SHA-256 of `<failure id>|<labels sha256>`, read as an integer."""
    return int(hashlib.sha256(f"{fid}|{labels_sha256}".encode("utf-8")).hexdigest()[:8], 16)


PILE_ORDER = {p: i for i, p in enumerate(PILES)}


def split_piles(fid, labels_bytes, labels_rows, examples, share, earlier=None, resplit_n=0):
    """DR-6's piles from the labels as the split reads them. `examples` is the rubric's [(trace, label)]; a
    re-split keeps the `earlier` piles (each spent test trace moves to development) and splits only new traces.
    Returns (piles.csv rows, info)."""
    digest = hashlib.sha256(labels_bytes).hexdigest()
    seed = derived_seed(fid, digest)
    latest = {}
    for r in labels_rows:
        latest[r["trace_id"]] = r
    times = [t for t in (utc(r["at"]) for r in labels_rows) if t]
    q = Fraction(repr(float(share))) if share else Fraction(0)
    used = sorted(t for t, label in examples if label in ("pass", "fail") and t in latest
                  and latest[t]["label"] == label)
    earlier_by = {r["trace_id"]: r for r in earlier or []}
    added = f"resplit-{resplit_n}" if earlier is not None else "split"
    rows = []
    for t, r in earlier_by.items():
        if r["pile"] == "test":
            rows.append({**{k: r[k] for k in PILES_HEADER}, "pile": "development", "added_by": added})
        else:
            rows.append({k: r[k] for k in PILES_HEADER})
    rng = random.Random(seed)
    for label in ("pass", "fail"):
        ids = sorted(t for t, r in latest.items() if r["label"] == label and t not in earlier_by)
        ex = [t for t in ids if t in used]
        others = [t for t in ids if t not in ex]
        rng.shuffle(others)
        n = len(ids)
        total = max(len(ex), round_half_up(q * n))
        take = total - len(ex)
        rest = others[take:]
        dev = (n - total) // 2
        for pile, members in (("training", ex + others[:take]), ("development", rest[:dev]), ("test", rest[dev:])):
            rows += [{"trace_id": t, "set": latest[t]["set"], "pile": pile, "label_at_split": label, "added_by": added}
                     for t in members]
    rows.sort(key=lambda r: (PILE_ORDER.get(r["pile"], 9), r["trace_id"]))
    info = {"seed": seed, "labels_sha256": digest, "examples": used, "share": float(share),
            "labels_through": max(times) if times else None, "deferred": sorted(t for t, r in latest.items()
                                                                                 if r["label"] == "defer"),
            "kept": len(earlier_by), "moved": sum(1 for r in earlier_by.values() if r["pile"] == "test")}
    return rows, info


def pile_counts(piles, latest):
    """{pile: [real passes, real fails]} by each pile trace's latest label."""
    out = {p: [0, 0] for p in PILES}
    for r in piles:
        label = latest.get(r["trace_id"], {}).get("label")
        if r["pile"] in out and label in ("pass", "fail"):
            out[r["pile"]][0 if label == "pass" else 1] += 1
    return out


def dr6_warnings(kind, piles, latest):
    """DR-6's WARNs: a judge's development and test piles below 30 of each label; a code check below 50 labels."""
    out = []
    if kind == "code":
        n = sum(1 for r in latest.values() if r["label"] in ("pass", "fail"))
        if n < 50:
            out.append(f"DR-6: for a code check, the labels number fewer than 50 in all ({n}); 50 to 100 give "
                       "something to test the check against")
        return out
    counts = pile_counts(piles, latest)
    for pile in ("development", "test"):
        p, f = counts[pile]
        short = ([f"fewer than 30 real passes ({p})"] if p < 30 else []) + \
                ([f"fewer than 30 real fails ({f})"] if f < 30 else [])
        if short:
            out.append(f"DR-6: for a judge, the {pile} pile holds {' and '.join(short)} (handbook \"Labels and piles\")")
    return out


def labels_prefix(labels_bytes, digest):
    """The start of the label file whose SHA-256 is `digest`, cut at a line end, or None."""
    if hashlib.sha256(labels_bytes).hexdigest() == digest:
        return labels_bytes
    end = 0
    while True:
        nl = labels_bytes.find(b"\n", end)
        if nl < 0:
            return None
        end = nl + 1
        if hashlib.sha256(labels_bytes[:end]).hexdigest() == digest:
            return labels_bytes[:end]


def parse_label_rows(data):
    rows = list(csv.reader(io.StringIO(data.decode("utf-8").replace("\r\n", "\n"))))
    return [dict(zip(LABELS_HEADER, r)) for r in rows[1:] if len(r) == len(LABELS_HEADER)]


def check_split(b, m, sets, F):
    """The split and its piles at rest (DR-6, AC-Q12, AC-V8, AC-V9, AC-G11)."""
    if m.split is None and m.piles is None:
        return
    where = f"measure/{m.fid}"
    sp = m.split
    if not isinstance(sp, dict):
        if m.piles is not None and not m.load_fails.get("split"):
            F.fail(f"{where}/piles.csv has no split.toml beside it (DR-6)")
        return
    if m.piles is None:
        F.fail(f"{where}/split.toml has no piles.csv beside it (DR-6)")
        return
    for key in sorted(set(sp) - SPLIT_KEYS):
        F.fail(f"{where}/split.toml: unknown key {key}")
    if sp.get("failure") != m.fid:
        F.fail(f"{where}/split.toml: failure must be {m.fid!r}")
    digest = sp.get("labels_sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        F.fail(f"{where}/split.toml: labels_sha256 must be the SHA-256 hex of rubric-labels.csv as the split read it")
        return
    want = derived_seed(m.fid, digest)
    if sp.get("seed") != want:
        F.fail(f"{where}/split.toml: seed {sp.get('seed')} is not the one DR-6 derives from the failure id and "
               f"labels_sha256 ({want}); a seed is recorded, never chosen (DR-6, AC-Q12)")
    kind = m.rubric.get("check_kind") if isinstance(m.rubric, dict) else None
    share = sp.get("training_share")
    if not isinstance(share, (int, float)) or isinstance(share, bool):
        F.fail(f"{where}/split.toml: training_share must be a number")
        share = None
    elif kind == "code" and share != 0:
        F.fail(f"{where}/split.toml: training_share {share}, but a code check's training share is 0; a changed "
               "check_kind needs a re-split (DR-6, AC-A9)")
    elif kind == "judge" and not 0.10 <= share <= 0.20:
        F.fail(f"{where}/split.toml: training_share {share}: a judge's share is 0.20, or 0.10 to 0.20 on the "
               "person's word (DR-6)")
    if utc(sp.get("labels_through")) is None:
        F.fail(f"{where}/split.toml: labels_through must be the UTC time of the latest label row the split read")
    examples = sp.get("examples", [])
    if not isinstance(examples, list) or not all(isinstance(x, str) for x in examples):
        F.fail(f"{where}/split.toml: examples must list the rubric examples the split put in the training pile")
        examples = []
    approved = sp.get("approved_by")
    if approved == L.PENDING:
        F.warn(f"{where}/split.toml waits for the person's approval (approved_by = PENDING HUMAN)")
    else:
        problem = L.author_problem(approved, b, model=False)
        if problem:
            F.fail(f"{where}/split.toml: approved_by {problem} (AC-G11)")
        elif utc(sp.get("approved_at")) is None:
            F.fail(f"{where}/split.toml: approved_at must be the UTC time of the person's approval")
    latest = latest_labels(m)
    first_at = {}
    for r in m.labels or []:
        first_at.setdefault(r["trace_id"], utc(r["at"]))
    # the piles themselves
    seen = {}
    for r in m.piles:
        t, tag = r["trace_id"], f"{where}/piles.csv line {r['_line']} ({r['trace_id']})"
        if t in seen:
            F.fail(f"{tag}: {t} is in two piles ({seen[t]} and {r['pile']}); no trace sits in two piles (DR-6)")
        seen.setdefault(t, r["pile"])
        if r["pile"] not in PILES:
            F.fail(f"{tag}: pile must be training, development or test")
        if r["label_at_split"] not in ("pass", "fail"):
            F.fail(f"{tag}: label_at_split must be pass or fail")
        if not re.fullmatch(r"split|amendment-\d+|resplit-\d+", r["added_by"]):
            F.fail(f"{tag}: added_by must be split, amendment-<n> or resplit-<n>")
        label = latest.get(t, {}).get("label")
        if label not in ("pass", "fail"):
            F.fail(f"{tag}: the pile trace {t}'s latest label is {label or 'missing'}; a pile holds only traces "
                   "labeled pass or fail (DR-6, AC-A7)")
        s = sets.get(r["set"])
        if s is None or not s.approved or t not in s.included:
            F.fail(f"{tag}: {t} is not an included trace of the approved set {r['set']!r}")
    for e in (m.rubric.get("example", []) if isinstance(m.rubric, dict) else []):
        pile = seen.get(e.get("trace")) if isinstance(e, dict) else None
        if pile in ("development", "test"):
            F.fail(f"{where}: rubric example {e.get('trace')} is in the {pile} pile; the rubric's examples sit in the "
                   "training pile (DR-6, AC-V8)")
    # amendments: newly labeled traces, to the training pile only
    amendments = sp.get("amendment", [])
    if not isinstance(amendments, list) or not all(isinstance(a, dict) for a in amendments):
        F.fail(f"{where}/split.toml: [[amendment]] entries must be tables")
        amendments = []
    through = utc(sp.get("labels_through"))
    for n, a in enumerate(amendments, 1):
        tag = f"{where}/split.toml amendment {n}"
        if set(a) != AMENDMENT_KEYS:
            F.fail(f"{tag}: needs exactly {', '.join(sorted(AMENDMENT_KEYS))}")
        if utc(a.get("at")) is None:
            F.fail(f"{tag}: at must be a UTC date and time")
        if a.get("approved_by") == L.PENDING:
            F.warn(f"{tag} waits for the person's approval (approved_by = PENDING HUMAN)")
        else:
            problem = L.author_problem(a.get("approved_by"), b, model=False)
            if problem:
                F.fail(f"{tag}: approved_by {problem} (AC-G11)")
        if not isinstance(a.get("why"), str) or not a["why"].strip():
            F.fail(f"{tag}: why needs the person's words")
        traces = a.get("traces") if isinstance(a.get("traces"), list) else []
        rows_n = [r for r in m.piles if r["added_by"] == f"amendment-{n}"]
        if sorted(traces) != sorted(r["trace_id"] for r in rows_n):
            F.fail(f"{tag}: its traces and piles.csv's amendment-{n} rows differ")
        for r in rows_n:
            if r["pile"] != "training":
                F.fail(f"{tag}: piles.csv puts {r['trace_id']} in the {r['pile']} pile; an amendment adds traces to "
                       "the training pile only (DR-6, AC-M7)")
        for t in traces:
            fa = first_at.get(t)
            if fa is None or through is None or fa <= through:
                F.fail(f"{tag}: {t} was labeled before the split's labels (first label "
                       f"{utc_text(fa) if fa else 'none'}, labels_through {utc_text(through) if through else '?'}); "
                       "an amendment adds only traces labeled after the split (DR-6)")
    for r in m.piles:
        mm = re.fullmatch(r"amendment-(\d+)", r["added_by"])
        if mm and not 1 <= int(mm.group(1)) <= len(amendments):
            F.fail(f"{where}/piles.csv: {r['trace_id']} names {r['added_by']}, which split.toml does not hold")
    # a re-split keeps every earlier pile; spent test traces move to development
    earlier = m.archives[-1][2] if m.archives else None
    if earlier is not None:
        k = m.archives[-1][0]
        for r in earlier:
            t, now = r["trace_id"], seen.get(r["trace_id"])
            if r["pile"] == "test" and now != "development":
                F.fail(f"{where}: {t}, a spent test trace of split-{k}, must sit in the development pile after a "
                       f"re-split; it is in {now or 'no pile'} (DR-6, AC-M15)")
            elif r["pile"] != "test" and now != r["pile"]:
                F.fail(f"{where}: a re-split keeps every trace in its earlier pile: {t} was {r['pile']} in split-{k}, "
                       f"and is {now or 'in no pile'} now (DR-6)")
    # the computed part of the piles equals what DR-6 computes from the labels as the split read them
    prefix = labels_prefix(m.labels_bytes, digest)
    if prefix is None:
        F.fail(f"{where}/split.toml: labels_sha256 matches no start of align/{m.fid}/rubric-labels.csv; the label "
               "file was rewritten since the split, and its rows are only appended (DR-6, AC-A8)")
    elif share is not None:
        read = parse_label_rows(prefix)
        read_latest = {r["trace_id"]: r for r in read}
        ex = [(t, read_latest[t]["label"]) for t in examples if t in read_latest]
        rows, info = split_piles(m.fid, prefix, read, ex, share, earlier, m.archives[-1][0] if m.archives else 0)
        computed = sorted(tuple(r[k] for k in PILES_HEADER) for r in rows)
        recorded = sorted(tuple(r[k] for k in PILES_HEADER) for r in m.piles if not r["added_by"].startswith("amendment-"))
        if computed != recorded:
            diff = sorted(set(computed) ^ set(recorded))
            F.fail(f"{where}/piles.csv: the piles differ from the split DR-6 computes from the labels as the split "
                   f"read them (first difference: {','.join(diff[0]) if diff else 'the row count'}); the split is "
                   "computed by the core, never chosen (AC-Q12, AC-G11)")
        if info["labels_through"] is not None and through is not None and info["labels_through"] != through:
            F.fail(f"{where}/split.toml: labels_through {utc_text(through)} is not the time of the latest label row "
                   f"the split read ({utc_text(info['labels_through'])})")
    for msg in dr6_warnings(kind, m.piles, latest):
        F.warn(msg)


# ======================================================================
# The words, the shown text and the leak scan (spec §2.0, AC-Q3)
# ======================================================================

class ShownError(Exception):
    """A trace's shown text cannot be built: a missing file or value, or an excluded path."""


def words(text):
    """Spec §2.0: the text normalized to Unicode NFC and split on whitespace; case and punctuation kept."""
    return unicodedata.normalize("NFC", text).split()


def shown_text(trace_dir, shows, excluded):
    """The one function that builds a trace's shown text: render fills {{TRACE}} with it, and the leak scan
    reads it. Each part is headed `--- <entry> ---`; a file is read as UTF-8 text, a file:json.path value is
    json.dumps(value, ensure_ascii=False, indent=2). An excluded path is never read (AC-T1)."""
    parts = []
    for entry in shows:
        file_part, _, json_path = entry.partition(":")
        rel = Path(file_part)
        if excluded(rel):
            raise ShownError(f"{entry} is an excluded path, which is never read (AC-T1)")
        path = Path(trace_dir) / rel
        if not path.is_file():
            raise ShownError(f"{entry}: {path.name} is not in the trace folder {Path(trace_dir).name}")
        text = path.read_text(encoding="utf-8")
        if json_path:
            try:
                value = json.loads(text)
                for key in json_path.split("."):
                    value = value[int(key)] if isinstance(value, list) else value[key]
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise ShownError(f"{entry}: no value at that path ({type(exc).__name__})") from exc
            text = json.dumps(value, ensure_ascii=False, indent=2)
        parts.append(f"--- {entry} ---\n{text.rstrip(chr(10))}")
    return "\n".join(parts) + "\n"


def grams(ws, k):
    """The runs of k consecutive words; a text of fewer than k words is one run of all its words."""
    if len(ws) < k:
        return {tuple(ws)} if ws else set()
    return {tuple(ws[i:i + k]) for i in range(len(ws) - k + 1)}


def judged_traces(m, piles):
    """The failure's judged traces (spec §2.0): its development and test piles, and its measured runs."""
    out = {}
    for r in piles or []:
        if r["pile"] in ("development", "test"):
            out.setdefault(r["trace_id"], f"{r['pile']}-pile trace")
    for run in m.runs.values():
        if isinstance(run["toml"], dict) and run["toml"].get("purpose") == "measured":
            for v in run["verdicts"] or []:
                out.setdefault(v["trace_id"], "measured trace")
    return out


def leak_scan(b, m, piles, texts):
    """AC-Q3: a run of 8 words from a judged trace's shown text in any of `texts` [(name, text)], outside every
    training-pile trace's shown text. Returns (hits, problems); a hit names the text, the trace and the words."""
    shows = m.rubric.get("shows") if isinstance(m.rubric, dict) else None
    if not isinstance(shows, list) or not shows:
        return [], []
    folders = b.trace_folders()
    problems, shown = [], {}

    def text_of(tid):
        if tid not in shown:
            folder = folders.get(tid)
            if folder is None:
                problems.append(f"the leak scan cannot read {tid}: its folder is not under trace_source")
                shown[tid] = None
            else:
                try:
                    shown[tid] = words(shown_text(folder, shows, b.excluded))
                except (ShownError, OSError, UnicodeDecodeError) as exc:
                    problems.append(f"the leak scan cannot read {tid}'s shown text: {exc}")
                    shown[tid] = None
        return shown[tid]

    training = [r["trace_id"] for r in piles or [] if r["pile"] == "training"]
    exempt, scanned, hits = {}, {}, []
    for tid, what in sorted(judged_traces(m, piles).items()):
        ws = text_of(tid)
        if not ws:
            continue
        k = min(8, len(ws))
        if k not in exempt:
            exempt[k] = set().union(*(grams(text_of(t) or [], k) for t in training)) if training else set()
        mine = grams(ws, k) - exempt[k]
        for name, text in texts:
            key = (name, k)
            if key not in scanned:
                scanned[key] = grams(words(text), k)
            found = sorted(mine & scanned[key])
            if found:
                hits.append((name, tid, what, " ".join(found[0])))
    return hits, problems


# ======================================================================
# The check: check.toml, the judge prompt or the code check (AC-M4, AC-M5, AC-Q3)
# ======================================================================

CODE_IMPORTS = {"json", "re", "pathlib", "unicodedata", "string", "math", "collections", "itertools",
                "functools", "datetime", "csv", "textwrap", "difflib", "fnmatch", "typing", "dataclasses", "enum",
                "statistics", "decimal", "fractions"}
CODE_WRITES = {"write_text", "write_bytes", "mkdir", "makedirs", "unlink", "rmdir", "rename", "replace", "touch",
               "chmod", "symlink_to", "hardlink_to", "remove", "rmtree", "truncate"}
CODE_BANNED = {"exec", "eval", "compile", "__import__", "globals", "locals", "getattr", "setattr", "delattr",
               "breakpoint", "input", "vars"}
EXAMPLE_HEAD_RE = re.compile(r"^### Example (\d+): trace (\S+)\s*$")


def sections_of(text):
    """[(name, body)] of the `## ` sections of a prompt."""
    out, name, body = [], None, []
    for line in text.split("\n"):
        if line.startswith("## "):
            if name is not None:
                out.append((name, "\n".join(body)))
            name, body = line[3:].strip(), []
        elif name is not None:
            body.append(line)
    if name is not None:
        out.append((name, "\n".join(body)))
    return out


def last_answer(block):
    """The answer of a prompt example: the last line of `block` that is a JSON object with an answer."""
    for line in reversed(block.strip().split("\n")):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if isinstance(obj, dict) and "answer" in obj:
                return obj
    return None


def check_prompt(m, text, piles, latest, where, F):
    """AC-M4's four sections, the definitions verbatim, and AC-Q3's examples from the training pile."""
    secs = sections_of(text)
    names = [n for n, _ in secs]
    if names != ["Task", "Definitions", "Examples", "Output"]:
        F.fail(f"{where}: the judge prompt needs four sections, ## Task, ## Definitions, ## Examples and ## Output, "
               f"in that order, and no other ## heading; it has {names} (AC-M4)")
    body = dict(secs)
    rub = m.rubric if isinstance(m.rubric, dict) else {}
    for key, word in (("pass_definition", "pass"), ("fail_definition", "fail")):
        d = rub.get(key)
        if isinstance(d, str) and d and d not in body.get("Definitions", ""):
            F.fail(f"{where}: ## Definitions must hold the rubric's {word} definition verbatim (AC-M4)")
    training = {r["trace_id"] for r in piles or [] if r["pile"] == "training"}
    blocks, cur = [], None
    for line in body.get("Examples", "").split("\n"):
        mm = EXAMPLE_HEAD_RE.match(line)
        if mm:
            cur = [mm.group(1), mm.group(2), []]
            blocks.append(cur)
        elif cur is not None:
            cur[2].append(line)
    if not 1 <= len(blocks) <= 8:
        F.fail(f"{where}: ## Examples holds {len(blocks)}; a judge prompt holds one to eight examples, each headed "
               "### Example <n>: trace <trace id> (AC-M4)")
    for n, tid, lines in blocks:
        if tid not in training:
            F.fail(f"{where}: example {n} cites {tid}, which is not in the training pile; a prompt's examples come "
                   "from the training pile only (AC-Q3, AC-M4)")
        ans = last_answer("\n".join(lines))
        label = latest.get(tid, {}).get("label")
        if ans is None:
            F.fail(f"{where}: example {n} ({tid}) does not end with its answer as a JSON object (AC-M4)")
        elif str(ans.get("answer", "")).lower() != label:
            F.fail(f"{where}: example {n}'s answer {ans.get('answer')!r} differs from the expert's label {label!r} for "
                   f"{tid} (AC-Q3, AC-V8)")
    out = body.get("Output", "")
    if '"reasoning"' not in out or '"answer"' not in out or out.index('"reasoning"') > out.index('"answer"'):
        F.fail(f"{where}: ## Output asks for one JSON object with \"reasoning\" first and \"answer\" second (AC-M4)")
    if text.count("{{TRACE}}") != 1 or "{{TRACE}}" not in [line.strip() for line in text.split("\n")]:
        F.fail(f"{where}: the trace enters through exactly one {{{{TRACE}}}} line; found "
               f"{text.count('{{TRACE}}')} (AC-M4)")


def check_code(text, names, where, F):
    """AC-M5's static rules: one check(trace_dir), the allowed imports only, no writes, no trace named."""
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        F.fail(f"{where}: does not parse: {exc}")
        return
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "check"]
    if len(funcs) != 1 or len(funcs[0].args.args) != 1:
        F.fail(f"{where}: defines one function check(trace_dir), which takes a trace folder and returns \"pass\" or "
               "\"fail\" (AC-M5)")
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for mod in mods:
                if mod.split(".")[0] not in CODE_IMPORTS:
                    F.fail(f"{where}: imports {mod}; a code check imports only {', '.join(sorted(CODE_IMPORTS))} "
                           "(AC-M5, AC-0.6)")
        elif isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Name) and fn.id == "open":
                mode = node.args[1] if len(node.args) > 1 else next((k.value for k in node.keywords if k.arg == "mode"),
                                                                     None)
                if not (mode is None or (isinstance(mode, ast.Constant) and isinstance(mode.value, str)
                                         and not set(mode.value) & set("wax+"))):
                    F.fail(f"{where}: line {node.lineno} opens a file to write; a code check writes nothing (AC-M5)")
            elif isinstance(fn, ast.Attribute) and fn.attr in CODE_WRITES:
                F.fail(f"{where}: line {node.lineno} calls {fn.attr}, which writes; a code check writes nothing (AC-M5)")
        elif isinstance(node, ast.Name) and node.id in CODE_BANNED:
            F.fail(f"{where}: line {node.lineno} uses {node.id}; a code check runs only its own plain code (AC-M5)")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            F.fail(f"{where}: line {node.lineno} reaches {node.attr}; a code check runs only its own plain code (AC-M5)")
    for tid in sorted(names):
        if re.search(rf"(?<![\w-]){re.escape(tid)}(?![\w-])", text):
            F.fail(f"{where}: names the trace {tid}; a code check names no trace and holds no trace text (AC-M5)")


def _blank(v):
    return v is None or v == ""


def check_check(b, m, row, sets, F):
    """check.toml, the check's text, and the leak scan (AC-M4, AC-M5, AC-M16, AC-Q3, AC-V8, AC-G11)."""
    c = m.check
    if not isinstance(c, dict):
        return
    where = f"measure/{m.fid}/check.toml"
    for key in sorted(set(c) - CHECK_KEYS):
        F.fail(f"{where}: unknown key {key}")
    if c.get("failure") != m.fid:
        F.fail(f"{where}: failure must be {m.fid!r}")
    kind = c.get("kind")
    rub = m.rubric if isinstance(m.rubric, dict) else {}
    if kind not in ("code", "judge"):
        F.fail(f"{where}: kind must be code or judge")
        return
    want_file = "judge-prompt.md" if kind == "judge" else "check.py"
    if c.get("file") != want_file:
        F.fail(f"{where}: file must be {want_file} for a {kind} check")
    if m.check_text_bytes is None:
        F.fail(f"{where}: the check's text, {c.get('file')}, is missing beside it")
    if rub.get("check_kind") and kind != rub.get("check_kind"):
        F.fail(f"{where}: kind {kind} differs from the rubric's check_kind {rub.get('check_kind')}; the check is the "
               "kind the person chose at the agreement (AC-V8, AC-M2)")
    if rub.get("shows") is not None and c.get("shows") != rub.get("shows"):
        F.fail(f"{where}: shows differs from the rubric's; the check is given what the expert saw (AC-V8)")
    temp = c.get("temperature")
    if kind == "judge":
        if not isinstance(c.get("judge_model"), str) or not c["judge_model"].strip():
            F.fail(f"{where}: a judge check names its judge_model")
        if temp == "unset":
            pass
        elif not isinstance(temp, (int, float)) or isinstance(temp, bool):
            F.fail(f"{where}: temperature must be a number above 0, or \"unset\" where the route cannot set one")
        elif temp <= 0:
            F.fail(f"{where}: temperature {temp}: a judge's temperature is above 0, or \"unset\", because the stability "
                   "check needs verdicts that can flip (AC-M4)")
        if isinstance(c.get("judge_model"), str) and b.judge_model not in (L.NONE, c["judge_model"]):
            if row.get("state") == "frozen":
                F.fail(f"{where}: the frozen judge's judge_model {c['judge_model']} differs from the binding's "
                       f"{b.judge_model}; after a change of judge model, redo the full validation (AC-M16; handbook "
                       "\"Live traffic\")")
            else:
                F.warn(f"{where}: judge_model {c['judge_model']} differs from the binding's {b.judge_model}; updating "
                       "check.toml makes a new check id")
    elif not (_blank(c.get("judge_model")) and _blank(temp)):
        F.fail(f"{where}: a code check leaves judge_model and temperature empty")
    bar = c.get("bar", 0.9)
    if not isinstance(bar, (int, float)) or isinstance(bar, bool) or not 0 < bar <= 1:
        F.fail(f"{where}: bar must be a number above 0 and at most 1")
    elif abs(bar - 0.9) > 1e-9 and not str(c.get("bar_why", "")).strip():
        F.fail(f"{where}: bar {bar} is not 0.90, so bar_why needs the person's words on which mistake costs more "
               "(AC-M8)")
    problem = L.author_problem(c.get("drafted_by"), b)
    if problem:
        F.fail(f"{where}: drafted_by {problem}")
    if c.get("approved_by") != L.PENDING:
        problem = L.author_problem(c.get("approved_by"), b, model=False)
        if problem:
            F.fail(f"{where}: approved_by {problem}; the person approves the check's text (AC-G11)")
        else:
            if utc(c.get("approved_at")) is None:
                F.fail(f"{where}: approved_at must be the UTC time of the person's approval")
            if not CHECK_ID_RE.match(str(c.get("approved_check", ""))):
                F.fail(f"{where}: approved_check must be the 12-hex check id the person approved")
    groups = (("frozen_check", "frozen_by", "frozen_at"), ("line", "line_by", "line_at", "line_why"))
    for group in groups:
        set_ = [k for k in group if not _blank(c.get(k))]
        if set_ and len(set_) != len(group):
            F.fail(f"{where}: {', '.join(group)} are set together")
        if not set_:
            continue
        who = group[1]
        problem = L.author_problem(c.get(who), b, model=False)
        if problem:
            F.fail(f"{where}: {who} {problem}; only a person {'freezes the check' if who == 'frozen_by' else 'writes the line'} "
                   "(AC-G11)")
        if utc(c.get(group[2])) is None:
            F.fail(f"{where}: {group[2]} must be a UTC date and time")
    if not _blank(c.get("frozen_check")) and not CHECK_ID_RE.match(str(c.get("frozen_check"))):
        F.fail(f"{where}: frozen_check must be a 12-hex check id")
    line = c.get("line")
    if not _blank(line) and (not isinstance(line, (int, float)) or isinstance(line, bool) or not 0 <= line <= 1):
        F.fail(f"{where}: line {line!r} must be the person's number between 0 and 1 (AC-M11)")
    text = (m.check_text_bytes or b"").decode("utf-8", "replace")
    latest = latest_labels(m)
    tname = c.get("file") or want_file
    if m.check_text_bytes is not None:
        if kind == "judge":
            check_prompt(m, text, m.piles, latest, f"measure/{m.fid}/{tname}", F)
        else:
            names = set(latest) | set(judged_traces(m, m.piles))
            check_code(text, names, f"measure/{m.fid}/{tname}", F)


def check_leaks(b, m, F):
    """AC-Q3 at rest: the check's text and the rubric against the judged traces' shown text."""
    if not m.piles:
        return
    texts = [(f"rubric-{m.fid}.md", m.rubric_text)] if m.rubric_text else []
    if isinstance(m.check, dict) and m.check_text_bytes is not None:
        texts.append((Path(str(m.check.get("file"))).name, m.check_text_bytes.decode("utf-8", "replace")))
    hits, problems = leak_scan(b, m, m.piles, texts)
    for msg in problems:
        F.fail(f"measure/{m.fid}: {msg}")
    for name, tid, what, ws in hits:
        F.fail(f"{name} holds 8 words of the {what} {tid}: \"{ws}\"; a judge that has seen a trace scores it well "
               "(AC-Q3; handbook \"Labels and piles\")")


# ======================================================================
# Runs (AC-M6, AC-Q4, AC-Q5, AC-Q7, AC-Q13, AC-M14, AC-M15)
# ======================================================================

def run_ids(run):
    """The traces of a run: its verdict rows, or, before collect, its rendered prompts."""
    if run["verdicts"] is not None:
        return [v["trace_id"] for v in run["verdicts"]]
    return list(run["prompts"])


def same_temperature(a, b):
    if a == "unset" or b == "unset":
        return a == b
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return False


def label_at(m, tid, when):
    """The trace's label as it stood at `when`: its latest row with an earlier `at` (AC-Q7)."""
    label = None
    for r in m.labels or []:
        t = utc(r["at"])
        if r["trace_id"] == tid and t is not None and t < when:
            label = r["label"]
    return label


def run_labels(m, run):
    """{trace: label} a run's rates read: the latest label, or for a test run the label at its started_at."""
    t = run["toml"]
    if t.get("purpose") == "test" and utc(t.get("started_at")):
        return {x: label_at(m, x, utc(t["started_at"])) for x in run_ids(run)}
    latest = latest_labels(m)
    return {x: latest.get(x, {}).get("label") for x in run_ids(run)}


def rates_of(m, run):
    """(P, p, F, f, misses, disagreements) of a run: a missing verdict counts in P or F, never in p or f."""
    labels = run_labels(m, run)
    P = p = F_ = f = 0
    misses, wrong = [], []
    for v in run["verdicts"] or []:
        label, verdict = labels.get(v["trace_id"]), v["verdict"]
        if label not in ("pass", "fail"):
            continue
        if verdict == "":
            misses.append(v["trace_id"])
        if label == "pass":
            P += 1
            p += verdict == "pass"
        else:
            F_ += 1
            f += verdict == "fail"
        if verdict and verdict != label:
            wrong.append((v["trace_id"], label, verdict, v["reasoning"]))
    return P, p, F_, f, misses, wrong


def rate_text(k, n):
    return f"{k} of {n} = {k / n:.2f}" if n else None


def check_run_one(b, m, name, run, piles, sets, F):
    """One run's own rules: its format, its traces, and its judge model, temperature and isolation."""
    t = run["toml"]
    where = f"measure/{m.fid}/runs/{name}"
    if not isinstance(t, dict):
        return
    for key in sorted(set(t) - RUN_KEYS):
        F.fail(f"{where}/run.toml: unknown key {key}")
    if t.get("run") != name or not RUN_NAME_RE.match(name):
        F.fail(f"{where}/run.toml: run must be the folder name, in lowercase letters, digits and hyphens")
    purpose, kind, check = t.get("purpose"), t.get("kind"), t.get("check")
    if purpose not in PURPOSES:
        F.fail(f"{where}/run.toml: purpose must be dev, stability, test or measured")
        return
    if kind not in ("code", "judge"):
        F.fail(f"{where}/run.toml: kind must be code or judge")
    if not CHECK_ID_RE.match(str(check)):
        F.fail(f"{where}/run.toml: check must be the 12-hex check id the run used")
    if utc(t.get("started_at")) is None:
        F.fail(f"{where}/run.toml: started_at must be the UTC time render or code created the folder")
    collected = t.get("collected_at", "")
    if collected == "":
        F.warn(f"{where}: rendered, not collected yet")
    elif utc(collected) is None:
        F.fail(f"{where}/run.toml: collected_at must be a UTC date and time, or \"\" before collect")
    else:
        want = f"model:{t.get('judge_model')}" if kind == "judge" else f"code:{check}"
        if t.get("author") != want:
            F.fail(f"{where}/run.toml: author must be {want}; a verdict is never a label (AC-G9)")
        if run["verdicts"] is None:
            F.fail(f"{where}: verdicts.csv is missing from a collected run")
    if kind == "judge" and t.get("route") == "subagents" and t.get("isolation") != "prompt-only":
        F.fail(f"{where}: a subagent judge run must record isolation = \"prompt-only\": each judge subagent gets only "
               "one rendered prompt's text, with no workspace path and no tools (AC-M6, AC-B14)")
    temp = t.get("temperature")
    if kind == "judge" and temp == "unset":
        F.warn(f"{where}: temperature unset: the route cannot set it, so the stability check cannot prove it (AC-V9)")
    ids = run_ids(run)
    if run["verdicts"] is not None:
        if len(set(ids)) != len(ids):
            F.fail(f"{where}/verdicts.csv: one row per trace")
        for v in run["verdicts"]:
            if v["verdict"] not in ("pass", "fail", ""):
                F.fail(f"{where}/verdicts.csv: {v['trace_id']}: verdict must be pass, fail or empty")
        if kind == "judge" and run["prompts"] and sorted(run["prompts"]) != sorted(ids):
            F.fail(f"{where}: verdicts.csv must cover exactly the rendered prompts")
        empty = [v["trace_id"] for v in run["verdicts"] if v["verdict"] == ""]
        if empty:
            F.warn(f"{where}: {len(empty)} trace(s) with no parseable verdict, counted as misses: "
                   f"{', '.join(empty[:5])} (AC-Q7, AC-V9)")
    c = m.check if isinstance(m.check, dict) else {}
    if check == current_check_id(m) and kind == "judge":
        if t.get("judge_model") != c.get("judge_model"):
            F.fail(f"{where}: names judge model {t.get('judge_model')}, not the check's {c.get('judge_model')}; one "
                   "judge model per check (AC-M6, AC-V8)")
        if not same_temperature(temp, c.get("temperature")):
            F.fail(f"{where}: reports temperature {temp}, not the check's {c.get('temperature')} (AC-M6, AC-V8)")
    if purpose in ("dev", "stability") and piles:
        for x in ids:
            pile = piles.get(x)
            if pile == "test":
                F.fail(f"{where}: the test-pile trace {x} is in the {purpose} run {name}; the test pile stays "
                       "untouched until the check is frozen (AC-Q4)")
            elif pile != "development":
                F.fail(f"{where}: {x} is not in the development pile; a {purpose} run reads only the development "
                       "pile (AC-Q13)")
    if purpose == "test" and piles:
        frozen, frozen_at = c.get("frozen_check"), utc(c.get("frozen_at"))
        started = utc(t.get("started_at"))
        if any(piles.get(x) == "test" for x in ids):
            if check != frozen:
                F.fail(f"{where}: the test run {name} is under check {check}, but a test run counts only for the "
                       f"frozen check {frozen or '(none)'} (AC-Q4)")
            elif frozen_at is None or started is None or started <= frozen_at:
                F.fail(f"{where}: the test run {name} started before the freeze "
                       f"({utc_text(frozen_at) if frozen_at else 'no freeze recorded'}) (AC-Q4)")
    if purpose == "measured":
        s = sets.get(t.get("measured_set"))
        if s is None or s.planned or not s.approved:
            F.fail(f"{where}: measured_set {t.get('measured_set')!r} must be an approved set (AC-M14)")
        piled = dict(piles)
        for _, _, rows in m.archives:
            for r in rows:
                piled.setdefault(r["trace_id"], f"earlier {r['pile']}")
        for x in ids:
            if x in piled:
                F.fail(f"{where}: the measured trace {x} sits in the {piled[x]} pile; a measured set holds no pile "
                       "trace (AC-M14)")
            elif s is not None and x not in s.included:
                F.fail(f"{where}: {x} is not an included trace of the measured set {s.name}")


def check_runs(b, m, row, sets, F):
    """Every run's own rules, then the rules across runs (AC-Q4, AC-Q5, AC-Q13, AC-M15) and AC-V9's WARNs."""
    if not m.runs:
        return
    piles = {r["trace_id"]: r["pile"] for r in m.piles or []}
    for name, run in sorted(m.runs.items()):
        check_run_one(b, m, name, run, piles, sets, F)
    runs = [(n, r) for n, r in sorted(m.runs.items()) if isinstance(r["toml"], dict)
            and r["toml"].get("purpose") in PURPOSES]
    start = {n: utc(r["toml"].get("started_at")) or _t(1) for n, r in runs}
    tests = sorted(((n, r) for n, r in runs if r["toml"]["purpose"] == "test"), key=lambda x: start[x[0]])
    by_check = {}
    for n, r in tests:
        by_check.setdefault(r["toml"].get("check"), []).append(n)
    for check, names in by_check.items():
        if len(names) > 1:
            F.fail(f"measure/{m.fid}: check {check} has a second test run ({', '.join(names)}); exactly one test run "
                   "for each frozen check id (AC-Q4, DR-9)")
    for i, (n1, r1) in enumerate(tests):
        for n2, r2 in tests[i + 1:]:
            if r1["toml"].get("check") != r2["toml"].get("check"):
                shared = sorted(set(run_ids(r1)) & set(run_ids(r2)))
                if shared:
                    F.fail(f"measure/{m.fid}: the test pile of {n2} was spent by check {r1['toml'].get('check')}'s "
                           f"test run {n1} ({shared[0]}…); a reopened check needs test traces no earlier test run "
                           "used, so a re-split (AC-M15)")
    stab = {}
    for n, r in runs:
        if r["toml"]["purpose"] == "stability":
            stab.setdefault(r["toml"].get("check"), []).append((n, r))
    for check, group in stab.items():
        if len(group) > 5:
            F.fail(f"measure/{m.fid}: check {check} has {len(group)} stability runs; a judge's stability check is 3 "
                   "to 5 runs (AC-Q13, DR-9)")
        if len({tuple(sorted(run_ids(r))) for _, r in group}) > 1:
            F.fail(f"measure/{m.fid}: the stability runs on check {check} cover different traces; they run on the same "
                   "development-pile traces (AC-Q13)")
        if any(r["toml"].get("temperature") in (0, 0.0) for _, r in group):
            F.fail(f"measure/{m.fid}: a stability run on check {check} is at temperature 0, where no verdict can flip "
                   "(AC-Q13)")
    c = m.check if isinstance(m.check, dict) else {}
    measured = sorted((start[n], n) for n, r in runs if r["toml"]["purpose"] == "measured")
    if measured:
        first_at, first = measured[0]
        line_at = utc(c.get("line_at"))
        if _blank(c.get("line")):
            F.fail(f"measure/{m.fid}: {m.fid} has a measured run ({first}) but has no line; the person writes the line "
                   "before the first measured run (AC-Q5; handbook \"Correct the live rate\")")
        elif line_at is None or not line_at < first_at:
            F.fail(f"measure/{m.fid}: the line's line_at {utc_text(line_at) if line_at else '?'} is not earlier than "
                   f"the first measured run {first} ({utc_text(first_at)}); \"Before you look, write down the line\" "
                   "(AC-Q5)")
    # warnings
    cid, state = current_check_id(m), row.get("state")
    bar = c.get("bar", 0.9) if isinstance(c.get("bar", 0.9), (int, float)) else 0.9
    devs = sorted((start[n], n, r) for n, r in runs if r["toml"]["purpose"] == "dev" and r["toml"].get("check") == cid)
    if cid and state in ("tuned", "frozen") and devs and devs[-1][2]["verdicts"] is not None:
        _, n, r = devs[-1]
        P, p, F_, f, _, _ = rates_of(m, r)
        tpr, tnr = (p / P if P else 0.0), (f / F_ if F_ else 0.0)
        if tpr < bar or tnr < bar:
            F.warn(f"measure/{m.fid}: the latest development run {n} of check {cid} is below the bar {bar:.2f}: TPR "
                   f"{rate_text(p, P) or 'no rate'}, TNR {rate_text(f, F_) or 'no rate'} (DR-7)")
    if state == "frozen" and c.get("kind") == "judge" and cid in stab:
        flips = stability_flips([r for _, r in stab[cid]])
        if flips:
            F.warn(f"measure/{m.fid}: the frozen judge's stability runs flip on {len(flips)} trace(s): "
                   f"{', '.join(t for t, _ in flips[:5])} (AC-Q13)")
    for n, r in tests:
        if r["toml"].get("check") == c.get("frozen_check") and utc(r["toml"].get("started_at")):
            when = utc(r["toml"]["started_at"])
            latest = latest_labels(m)
            for x in run_ids(r):
                then, now = label_at(m, x, when), latest.get(x, {}).get("label")
                if then != now:
                    F.warn(f"measure/{m.fid}: the test-pile label of {x} changed after the test run {n} ({then} → "
                           f"{now}); the test rates read the labels as they stood at its start (AC-G10, AC-Q7)")
    if state in ("split", "tuned") and any(any(piles.get(x) == "test" for x in run_ids(r)) for _, r in tests):
        F.warn(f"measure/{m.fid}: the test pile is spent; re-split (untuned, unsplit, more labels) before the next "
               "freeze (AC-M15)")


# ======================================================================
# The corrected rate and its range (AC-Q5 to AC-Q11, DR-8)
# ======================================================================

BOOTSTRAP = 20000
COIN_FLIP = 0.05


def clip01(x):
    return min(1.0, max(0.0, x))


def corrected(raw, tpr, tnr):
    """(raw pass rate + TNR − 1) ÷ (TPR + TNR − 1), kept between 0 and 1 (handbook "Correct the live rate")."""
    return clip01((raw + tnr - 1) / (tpr + tnr - 1))


def percentile(sorted_values, q):
    """The q-th percentile with linear interpolation between order statistics (numpy's default)."""
    pos = q / 100 * (len(sorted_values) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def bootstrap_rates(pairs, seed, draws=BOOTSTRAP):
    """AC-Q9: [(TPR*, TNR*)] of the kept resamples of the test run's (label, verdict) pairs. A miss is a pair the
    check got wrong. A resample is skipped when it holds no real pass or no real fail, or its TPR + TNR − 1 is
    below 0.05."""
    rng = random.Random(seed)
    n = len(pairs)
    right = [(label == "pass", verdict == label) for label, verdict in pairs]
    kept = []
    for _ in range(draws):
        P = p = F_ = f = 0
        for _ in range(n):
            is_pass, ok = right[rng.randrange(n)]
            if is_pass:
                P += 1
                p += ok
            else:
                F_ += 1
                f += ok
        if P == 0 or F_ == 0:
            continue
        tpr, tnr = p / P, f / F_
        if tpr + tnr - 1 < COIN_FLIP:
            continue
        kept.append((tpr, tnr))
    return kept


def bootstrap_seed(check, measured_set):
    """AC-Q9: the first 8 hex digits of the SHA-256 of `<check id>|<measured set>`, read as an integer."""
    return int(hashlib.sha256(f"{check}|{measured_set}".encode("utf-8")).hexdigest()[:8], 16)


def table_5_4(tpr, tnr):
    """The book's reading of the two test rates (automated-evaluators.md, Table 5-4), where a row applies."""
    if tpr > 0.85 and tnr > 0.85:
        return "Table 5-4: both test rates above 0.85: an accurate estimate with a tight range"
    if tpr > 0.85 and tnr < 0.7:
        return ("Table 5-4: a high pass-catch rate and a fail-catch rate below 0.7: real fails passed by the check "
                "inflate the raw rate, so the correction shifts the estimate down, and the range widens")
    if tpr < 0.7 and tnr > 0.85:
        return ("Table 5-4: a pass-catch rate below 0.7 and a high fail-catch rate: real passes failed by the check "
                "deflate the raw rate, so the correction shifts the estimate up, and the range widens")
    if tpr < 0.7 and tnr < 0.7:
        return "Table 5-4: both test rates below 0.7: unreliable: improve the check before drawing conclusions"
    return "Table 5-4: no row of the table applies to these two rates"


def compute_correct(c, run_name):
    """DR-8 for one measured run: (refusals, result). Shared by `measure correct` and `report`."""
    fails = labels_refusals(c)
    if fails:
        return fails, None
    m, row = c.m, c.row
    run = m.runs.get(run_name)
    if run is None or not isinstance(run["toml"], dict):
        return [f"no run {run_name!r} under measure/{c.fid}/runs/"], None
    t = run["toml"]
    fails = []
    if t.get("purpose") != "measured":
        fails.append(f"{run_name} is a {t.get('purpose')} run; measure correct reads a measured run (AC-Q8)")
    chk = m.check if isinstance(m.check, dict) else {}
    cid = current_check_id(m)
    if row.get("state") != "frozen" or cid is None or chk.get("frozen_check") != cid:
        fails.append(f"{c.fid} must be frozen, with frozen_check equal to the current check id, for a corrected rate "
                     "(DR-8)")
    elif t.get("check") != cid:
        fails.append(f"{run_name} ran check {t.get('check')}, not the frozen check {cid} (AC-M14)")
    tests = [r for r in m.runs.values() if isinstance(r["toml"], dict) and r["toml"].get("purpose") == "test"
             and r["toml"].get("check") == cid]
    if len(tests) != 1:
        fails.append(f"the frozen check {cid} needs exactly one test run for its two rates; it has {len(tests)} "
                     "(AC-M12, DR-8)")
    F = L.Findings()
    piles = {r["trace_id"]: r["pile"] for r in m.piles or []}
    check_run_one(c.b, m, run_name, run, piles, c.sets, F)
    for r in tests:
        check_run_one(c.b, m, r["name"], r, piles, c.sets, F)
    fails += F.fails
    measured = sorted((utc(r["toml"].get("started_at")) or _t(1), n) for n, r in m.runs.items()
                      if isinstance(r["toml"], dict) and r["toml"].get("purpose") == "measured")
    line_at = utc(chk.get("line_at"))
    if _blank(chk.get("line")):
        fails.append(f"{c.fid} has no line; a corrected rate is read against a line the person wrote before the first "
                     "measured run (AC-Q5)")
    elif measured and (line_at is None or not line_at < measured[0][0]):
        fails.append(f"the line's line_at {utc_text(line_at) if line_at else '?'} is not earlier than the first measured "
                     f"run {measured[0][1]} ({utc_text(measured[0][0])}); \"Before you look, write down the line\" "
                     "(AC-Q5; handbook \"Correct the live rate\")")
    for r in (run, *tests):
        if r["verdicts"] is None or _blank(r["toml"].get("collected_at")):
            fails.append(f"{r['name']} is not collected yet")
    if fails:
        return fails, None
    test = tests[0]
    P, p, F_, f, misses, _ = rates_of(m, test)
    if P == 0 or F_ == 0:
        return [f"the test run {test['name']} has no real {'passes' if P == 0 else 'fails'}, so it gives no two rates "
                "(AC-Q7)"], None
    tpr, tnr = p / P, f / F_
    result = {"run": run_name, "set": t.get("measured_set"), "check": cid, "test": test["name"],
              "P": P, "p": p, "F": F_, "f": f, "tpr": tpr, "tnr": tnr, "test_misses": misses,
              "line": chk.get("line"), "line_by": chk.get("line_by"), "line_at": chk.get("line_at"), "groups": [],
              "coin_flip": tpr + tnr - 1 < COIN_FLIP, "note": table_5_4(tpr, tnr)}
    when = utc(test["toml"].get("started_at"))
    latest = latest_labels(m)
    result["changed"] = [x for x in run_ids(test) if label_at(m, x, when) != latest.get(x, {}).get("label")]
    if result["coin_flip"]:
        return [], result
    labels = run_labels(m, test)
    pairs = [(labels[v["trace_id"]], v["verdict"]) for v in test["verdicts"]
             if labels.get(v["trace_id"]) in ("pass", "fail")]
    kept = bootstrap_rates(pairs, bootstrap_seed(cid, t.get("measured_set")))
    result["kept"] = len(kept)
    s = c.sets.get(t.get("measured_set"))
    verdict_of = {v["trace_id"]: v["verdict"] for v in run["verdicts"]}
    group_of = {x: s.by_id[x]["group"] for x in s.included} if s else {}
    for g, status, _ in (L.group_list(s) if s else []):
        ids = [x for x in run_ids(run) if group_of.get(x) == g]
        if not ids:
            continue
        none = [x for x in ids if verdict_of.get(x) == ""]
        k = sum(1 for x in ids if verdict_of.get(x) == "pass")
        mm = len(ids) - len(none)
        entry = {"group": g, "pinned": g == s.pinned_group, "k": k, "m": mm, "none": none}
        if mm:
            raw = k / mm
            entry["raw"] = raw
            entry["corrected"] = corrected(raw, tpr, tnr)
            if kept:
                thetas = sorted(clip01((raw + b_tnr - 1) / (b_tpr + b_tnr - 1)) for b_tpr, b_tnr in kept)
                entry["range"] = (percentile(thetas, 2.5), percentile(thetas, 97.5))
        result["groups"].append(entry)
    return [], result


def correct_lines(fid, r):
    """measure correct's lines for one result (also report's)."""
    out = [f"correct for {fid}, measured run {r['run']} on {r['set']} (frozen check {r['check']})",
           f"test run {r['test']}: TPR {r['p']} of {r['P']} = {r['tpr']:.2f}, TNR {r['f']} of {r['F']} = {r['tnr']:.2f} "
           "(the labels as they stood at its started_at; a missing verdict counts as a miss)",
           "test-pile labels changed since the test run: " + (", ".join(r["changed"]) if r["changed"] else "none")
           + "; the two rates do not change with them (AC-G10)",
           f"line: {r['line']} (by {r['line_by']}, at {utc_text(r['line_at'])})"]
    if r["coin_flip"]:
        out.append(f"TPR + TNR − 1 = {r['tpr'] + r['tnr'] - 1:.2f}, below 0.05: the check is no better than a coin flip: "
                   "do not correct, fix the check (AC-Q6; handbook \"Correct the live rate\")")
        return out
    if r["kept"] == 0:
        out.append(f"no resample of {BOOTSTRAP} was kept, so no range can be given (AC-Q9)")
        return out
    for g in r["groups"]:
        name = f"group {g['group']}{' (pinned)' if g['pinned'] else ''}"
        if not g["m"]:
            out.append(f"{name}: no parseable verdict, so no raw rate")
            continue
        out.append(f"{name}: raw {g['k']} of {g['m']} = {g['raw']:.4f}; no parseable verdict, left out of m: "
                   f"{len(g['none'])}" + (f" ({', '.join(g['none'])})" if g["none"] else ""))
        lo, hi = g["range"]
        out.append(f"  corrected rate with a 95% bootstrap range, for this one check: {g['corrected']:.4f} ({lo:.4f} "
                   f"to {hi:.4f}); {r['kept']} of {BOOTSTRAP} resamples kept")
        if r["tpr"] < 0.7 and r["tnr"] < 0.7:
            out.append("  reading withheld: unreliable: improve the check before drawing conclusions (both test rates "
                       "are below 0.7; handbook \"Correct the live rate\")")
        elif lo > r["line"]:
            out.append(f"  acceptable: the low end {lo:.4f} is above the line {r['line']}")
        else:
            out.append(f"  not shown acceptable: the low end {lo:.4f} is at or below the line {r['line']}")
    out.append(r["note"])
    out.append("this is the corrected rate with a 95% bootstrap range for this one check of this one failure: there "
               "is no single number for the whole agent")
    return out


def cmd_correct(c, args):
    """DR-8: the corrected rate, per group, with its range and its reading against the line."""
    fails, result = compute_correct(c, args.run)
    if fails:
        return refuse(fails)
    for line in correct_lines(c.fid, result):
        print(line)
    return 1 if result["coin_flip"] or result.get("kept") == 0 else 0


# ======================================================================
# report: the wave-2a lines and the checks table (AC-V10)
# ======================================================================

def measured_results(c):
    """[(run name, refusals, result)] for each measured run of the current check id."""
    cid = current_check_id(c.m)
    out = []
    for n, r in sorted(c.m.runs.items()):
        if isinstance(r["toml"], dict) and r["toml"].get("purpose") == "measured" and r["toml"].get("check") == cid:
            fails, result = compute_correct(c, n)
            out.append((n, fails, result))
    return out


def report_lines(b, rows, sets, measures):
    """For each row in a wave-2a state, from files only: labels, piles, each check id's rates, and the corrected
    rates (AC-V10)."""
    w2 = sorted((r for r in rows if r.get("state") in L.WAVE2A_STATES), key=lambda r: r["id"])
    if not w2:
        return []
    out = ["", "wave-2a rows, from the files only:"]
    for row in w2:
        fid = row["id"]
        m = measures.get(fid) or Measure(fid)
        c = Ctx(b, fid, (rows, sets, m))
        rub = m.rubric if isinstance(m.rubric, dict) else {}
        out.append(f"{fid} ({row['state']}; check_kind {rub.get('check_kind', '—')}; expert {rub.get('expert', '—')})")
        if m.labels:
            _, by, changed = label_counts(c)
            out.append(f"  rubric labels: {by['pass']} pass, {by['fail']} fail, {by['defer']} defer; labels changed: "
                       f"{len(changed)}")
        else:
            out.append("  rubric labels: none yet")
        if m.piles:
            counts = pile_counts(m.piles, latest_labels(m))
            out.append("  piles: " + "; ".join(f"{p} {counts[p][0]} pass, {counts[p][1]} fail" for p in PILES))
        else:
            out.append("  piles: none yet")
        cid = current_check_id(m)
        ids = sorted({r["toml"].get("check") for r in m.runs.values() if isinstance(r["toml"], dict)} | ({cid} - {None}))
        for check in ids:
            mine = sorted(((utc(r["toml"].get("started_at")) or _t(1), n, r) for n, r in m.runs.items()
                           if isinstance(r["toml"], dict) and r["toml"].get("check") == check), key=lambda x: x[0])
            parts = []
            devs = [x for x in mine if x[2]["toml"].get("purpose") == "dev" and x[2]["verdicts"] is not None]
            if devs:
                _, n, r = devs[-1]
                P, p, F_, f, _, _ = rates_of(m, r)
                parts.append(f"latest development run {n}: TPR {rate_text(p, P) or 'no rate'}, TNR "
                             f"{rate_text(f, F_) or 'no rate'}")
            stabs = [x[2] for x in mine if x[2]["toml"].get("purpose") == "stability" and x[2]["verdicts"] is not None]
            if stabs:
                parts.append(f"stability: {len(stabs)} runs, {len(stability_flips(stabs))} flips")
            for _, n, r in (x for x in mine if x[2]["toml"].get("purpose") == "test" and x[2]["verdicts"] is not None):
                P, p, F_, f, _, _ = rates_of(m, r)
                when = utc(r["toml"].get("started_at"))
                latest = latest_labels(m)
                changed = [x for x in run_ids(r) if label_at(m, x, when) != latest.get(x, {}).get("label")]
                parts.append(f"test run {n}: TPR {rate_text(p, P) or 'no rate'}, TNR {rate_text(f, F_) or 'no rate'}; "
                             f"test-pile labels changed since: {', '.join(changed) if changed else 'none'}")
            kind = (m.check or {}).get("kind", "—") if isinstance(m.check, dict) else "—"
            tags = [kind] + (["current"] if check == cid else ["earlier"]) + \
                   (["frozen"] if isinstance(m.check, dict) and m.check.get("frozen_check") == check else [])
            out.append(f"  check {check} ({'; '.join(tags)}): " + ("; ".join(parts) if parts else "no run yet"))
        for n, fails, result in measured_results(c):
            if fails:
                out.append(f"  measured run {n}: refused: {fails[0]}")
            else:
                out += ["  " + line for line in correct_lines(fid, result)]
    return out


def _reading_cell(r, g):
    if r["coin_flip"]:
        return "coin flip: not corrected"
    if not r.get("kept") or "range" not in g:
        return "no range"
    if r["tpr"] < 0.7 and r["tnr"] < 0.7:
        return "withheld: both test rates below 0.7"
    return "acceptable" if g["range"][0] > r["line"] else "not shown acceptable"


def checks_table(b, rows, sets, measures):
    """The generated block's table of checks, while some row is in a wave-2a state (AC-V10); else None."""
    w2 = sorted((r for r in rows if r.get("state") in L.WAVE2A_STATES), key=lambda r: r["id"])
    if not w2:
        return None
    out = ["Checks of the rows in wave-2a states, generated by eval_ledger.py report --write. Do not edit by hand.", "",
           "| id | kind | check id | test TPR | test TNR | measured set | group | raw rate | corrected rate | range | "
           "line | reading |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for row in w2:
        fid = row["id"]
        m = measures.get(fid) or Measure(fid)
        c = Ctx(b, fid, (rows, sets, m))
        rub = m.rubric if isinstance(m.rubric, dict) else {}
        chk = m.check if isinstance(m.check, dict) else {}
        kind = chk.get("kind") or rub.get("check_kind") or "—"
        cid = current_check_id(m) or "—"
        line = chk.get("line") if not _blank(chk.get("line")) else "—"
        tests = [r for r in m.runs.values() if isinstance(r["toml"], dict) and r["toml"].get("purpose") == "test"
                 and r["toml"].get("check") == cid and r["verdicts"] is not None]
        tpr = tnr = "—"
        if tests:
            P, p, F_, f, _, _ = rates_of(m, tests[0])
            tpr, tnr = (f"{p / P:.2f}" if P else "—"), (f"{f / F_:.2f}" if F_ else "—")
        cells = []
        for n, fails, r in measured_results(c):
            if fails:
                cells.append([fid, kind, cid, tpr, tnr, "—", "—", "—", "—", "—", line, "refused: see report"])
                continue
            for g in r["groups"]:
                rng = g.get("range")
                cells.append([fid, kind, cid, tpr, tnr, r["set"], g["group"] + (" (pinned)" if g["pinned"] else ""),
                              f"{g['raw']:.2f}" if g["m"] else "—",
                              f"{g['corrected']:.2f}" if "corrected" in g and not r["coin_flip"] else "—",
                              f"{rng[0]:.2f}–{rng[1]:.2f}" if rng else "—", line, _reading_cell(r, g)])
        if not cells:
            cells.append([fid, kind, cid, tpr, tnr, "—", "—", "—", "—", "—", line, "—"])
        out += ["| " + " | ".join(L._cell(x) for x in cell) + " |" for cell in cells]
    return "\n".join(out)


def stability_flips(runs):
    """[(trace, [(run, verdict)])] for every trace whose verdict differs between the runs."""
    names = [r["name"] for r in runs]
    verdicts = [{v["trace_id"]: v["verdict"] for v in r["verdicts"] or []} for r in runs]
    out = []
    for tid in sorted(set().union(*verdicts)) if verdicts else []:
        vs = [v.get(tid, "") for v in verdicts]
        if len(set(vs)) > 1:
            out.append((tid, list(zip(names, vs))))
    return out


# ======================================================================
# The measure subcommands (eval_ledger.py measure ...): they compute, refuse, and write nothing
# ======================================================================

class Ctx:
    """What a measure subcommand reads for one failure."""

    def __init__(self, b, fid, parts=None):
        self.b, self.fid = b, fid
        if parts is not None:  # report and check hand over what they already read
            self.rows, self.sets, self.m = parts
            self.row = next((r for r in self.rows if r.get("id") == fid), None)
            return
        self.F = L.Findings()
        led = L.load_ledger(b, self.F)
        self.rows = led["rows"] if led["ok"] else []
        self.row = next((r for r in self.rows if r.get("id") == fid), None)
        self.sets = L.load_sets(b, L.Findings(), {r.get("id") for r in self.rows})
        self.m = load_measure(b, fid, L.Findings())

    def load_fails(self, *kinds):
        return [msg for k in kinds for msg in self.m.load_fails.get(k, [])]


def refuse(lines):
    for line in lines:
        print(f"FAIL  {line}")
    print("\nrefused: nothing was computed")
    return 1


def cmd_measure(b, args):
    fid = args.failure
    if not isinstance(fid, str) or not L.ID_RE.match(fid):
        return refuse([f"--failure must be a row id such as F06; got {fid!r}"])
    c = Ctx(b, fid)
    if c.row is None:
        return refuse([f"{fid} is not a row of the ledger"])
    handler = {"labels": cmd_labels, "split": cmd_split, "plan": cmd_plan, "rates": cmd_rates,
               "stability": cmd_stability, "correct": cmd_correct, "shown": cmd_shown}.get(args.mcmd)
    return handler(c, args)


def check_refusals(c):
    """Everything a run of the check rests on, as `check` holds it at rest: labels, split, check, leaks, runs."""
    fails = labels_refusals(c)
    if fails:
        return fails
    F = L.Findings()
    F.fails += c.load_fails("split", "check", "runs")
    check_split(c.b, c.m, c.sets, F)
    check_judge_keys(c.b, c.m, F)
    check_check(c.b, c.m, c.row, c.sets, F)
    check_leaks(c.b, c.m, F)
    check_runs(c.b, c.m, c.row, c.sets, F)
    return F.fails


def compute_plan(c, purpose, set_name=None):
    """AC-M6: a run's traces, or its refusals. Shared by `measure plan` and measure_run.py render and code."""
    state = c.row.get("state")
    if state not in ("split", "tuned", "frozen"):
        return [f"{c.fid} is {state}; runs start once the split is approved (state split) (AC-M3, AC-M6)"], None
    if not isinstance(c.m.check, dict):
        return [f"measure/{c.fid}/check.toml is missing: eval-measure builds the check, and the person approves its "
                "text first"], None
    fails = check_refusals(c)
    m, chk = c.m, c.m.check
    cid, kind = current_check_id(m), chk.get("kind")
    if cid is None:
        fails = fails + [f"the current check id cannot be computed from measure/{c.fid}/check.toml"]
    piles = {r["trace_id"]: r for r in m.piles or []}
    dev = [(r["set"], t) for t, r in sorted(piles.items()) if r["pile"] == "development"]
    test = [(r["set"], t) for t, r in sorted(piles.items()) if r["pile"] == "test"]
    runs = {n: r for n, r in m.runs.items() if isinstance(r["toml"], dict)}
    traces = []
    if purpose == "dev":
        traces = dev
    elif purpose == "stability":
        if kind != "judge":
            fails.append("a code check has no stability runs: it gives the same answer every time (AC-Q13; handbook "
                         "\"Pick the kind of check\")")
        n = sum(1 for r in runs.values() if r["toml"].get("purpose") == "stability" and r["toml"].get("check") == cid)
        if n >= 5:
            fails.append(f"check {cid} already has {n} stability runs; the stability check is 3 to 5 runs (AC-Q13)")
        traces = dev
    elif purpose == "test":
        frozen = chk.get("frozen_check")
        if state != "frozen":
            fails.append(f"{c.fid} is {state}; the test pile is run only once the check is frozen (AC-Q4; handbook "
                         "\"Tune, then freeze\")")
        elif cid != frozen:
            fails.append(f"the current check id {cid} is not frozen_check {frozen}; a test run counts only for the "
                         "frozen check (AC-Q4)")
        mine = [n for n, r in runs.items() if r["toml"].get("purpose") == "test" and r["toml"].get("check") == cid]
        if mine:
            fails.append(f"check {cid} already has its test run ({', '.join(mine)}); a second test run is refused: the "
                         "test pile is run once (AC-Q4, DR-9)")
        test_ids = {t for _, t in test}
        for n, r in sorted(runs.items()):
            if r["toml"].get("purpose") == "test" and r["toml"].get("check") != cid and test_ids & set(run_ids(r)):
                fails.append(f"the test pile was spent by check {r['toml'].get('check')}'s test run {n}; re-split "
                             "first, so the next test run uses traces no earlier test run used (AC-M15)")
        traces = test
    elif purpose == "measured":
        s = c.sets.get(set_name) if set_name else None
        if not set_name:
            fails.append("a measured run names its measured set: --set <an approved set>")
        elif s is None or s.planned or not s.approved:
            fails.append(f"{set_name} is not an approved set (AC-M14)")
        if state != "frozen" or cid != chk.get("frozen_check"):
            fails.append(f"a measured run uses the frozen check; {c.fid} is {state} (AC-M14)")
        if _blank(chk.get("line")):
            fails.append(f"{c.fid} has no line: the person writes the line before the first measured run, and "
                         "eval-measure suggests no value (AC-Q5, AC-M11)")
        piled = {t: r["pile"] for t, r in piles.items()}
        for _, _, rows in m.archives:
            for r in rows:
                piled.setdefault(r["trace_id"], f"earlier {r['pile']}")
        if s is not None:
            for t in s.included:
                if t in piled:
                    fails.append(f"{t} sits in the {piled[t]} pile; a measured set holds no trace of the failure's "
                                 "piles (AC-M14)")
            same = [n for n, r in runs.items() if r["toml"].get("purpose") == "measured"
                    and r["toml"].get("measured_set") == set_name and r["toml"].get("check") == cid]
            if same:
                fails.append(f"{set_name} already has its measured run ({', '.join(same)}); one measured run for each "
                             "measured set (DR-9)")
            traces = [(s.name, t) for t in s.included]
    else:
        fails.append(f"--purpose must be dev, stability, test or measured; got {purpose!r}")
    if fails:
        return fails, None
    info = {"purpose": purpose, "traces": traces, "check": cid, "kind": kind, "set": set_name or "",
            "judge_model": chk.get("judge_model", "") if kind == "judge" else "",
            "temperature": chk.get("temperature", "") if kind == "judge" else ""}
    return [], info


def cmd_plan(c, args):
    """AC-M6, AC-M13: a run's traces and its number of calls; nothing is written."""
    fails, info = compute_plan(c, args.purpose, args.set_name)
    if fails:
        return refuse(fails)
    what = (f"judge, judge model {info['judge_model']}, temperature {info['temperature']}" if info["kind"] == "judge"
            else "code")
    print(f"plan for {c.fid}: a {info['purpose']} run of check {info['check']} ({what})"
          + (f" on the measured set {info['set']}" if info["set"] else ""))
    print("set,trace_id")
    for s, t in info["traces"]:
        print(f"{s},{t}")
    n = len(info["traces"])
    if info["kind"] == "judge":
        print(f"calls: {n} (one judge call per trace)")
        print(f"judge_cost: {c.b.judge_cost}")
        print("\nnothing written: measure_run.py render creates the run; the route starts only on the person's yes, "
              "after the number of calls and the cost are stated (AC-M13, DR-9)")
    else:
        print(f"calls: 0 model calls; check.py runs on {n} trace(s)")
        print("\nnothing written: measure_run.py code creates the run")
    return 0


def cmd_rates(c, args):
    """AC-Q7: TPR as p of P and TNR as f of F on one run; a missing verdict is a miss."""
    fails = labels_refusals(c)
    if fails:
        return refuse(fails)
    run = c.m.runs.get(args.run)
    if run is None or not isinstance(run["toml"], dict):
        return refuse([f"no run {args.run!r} under measure/{c.fid}/runs/"])
    F = L.Findings()
    F.fails += c.load_fails("runs")
    check_run_one(c.b, c.m, args.run, run, {r["trace_id"]: r["pile"] for r in c.m.piles or []}, c.sets, F)
    t = run["toml"]
    if t.get("purpose") == "measured":
        F.fail(f"{args.run} is a measured run: its traces have no labels; measure correct reads it")
    if run["verdicts"] is None or _blank(t.get("collected_at")):
        F.fail(f"{args.run} is not collected yet: measure_run.py collect writes its verdicts")
    if F.fails:
        return refuse(F.fails)
    P, p, F_, f, misses, wrong = rates_of(c.m, run)
    purpose = t["purpose"]
    print(f"rates for {c.fid}, run {args.run} (a {purpose} run of check {t.get('check')}; started "
          f"{utc_text(t.get('started_at'))})")
    if purpose == "test":
        print("test rates: the check's accuracy, read with the labels as they stood at the run's started_at "
              "(AC-Q7, AC-M12)")
    elif purpose == "dev":
        print("development rates, for tuning: not the check's accuracy; only the frozen check's one test run gives "
              "that (AC-M12)")
    else:
        print("a stability run's rates, for the stability check: not the check's accuracy (AC-M12)")
    print(f"pass-catch rate (TPR): {rate_text(p, P) or 'no rate: no real passes in this run'}")
    print(f"fail-catch rate (TNR): {rate_text(f, F_) or 'no rate: no real fails in this run'}")
    print(f"no parseable verdict, counted as a miss: {len(misses)}" + (f" ({', '.join(misses)})" if misses else ""))
    if purpose == "test":
        latest = latest_labels(c.m)
        when = utc(t.get("started_at"))
        changed = [(x, label_at(c.m, x, when), latest.get(x, {}).get("label")) for x in run_ids(run)]
        changed = [x for x in changed if x[1] != x[2]]
        print("test-pile labels changed since this run: "
              + (", ".join(f"{x} ({a} → {b})" for x, a, b in changed) if changed else "none")
              + "; the rates above do not change with them (AC-G10)")
    if purpose == "dev":
        latest = latest_labels(c.m)
        print("disagreements:" + ("" if wrong else " none"))
        for x, label, verdict, why in wrong:
            kind = "wrong pass (the check passed a real fail)" if verdict == "pass" else \
                "wrong fail (the check failed a real pass)"
            print(f"  {x}: {kind}; the expert: {label}, \"{latest.get(x, {}).get('reason', '')}\"; the check: "
                  f"\"{why}\"")
    return 0


def cmd_shown(c, args):
    """AC-A6: what the expert sees while labeling one trace: agent_under_test, then the trace's shown text, built by
    the same function that fills a judge's {{TRACE}}; no host tag, no verdict, and the label empty."""
    rub = c.m.rubric if isinstance(c.m.rubric, dict) else None
    if rub is None or not isinstance(rub.get("shows"), list) or not rub["shows"]:
        return refuse([f"rubric-{c.fid}.md names no shows; the expert's view follows the rubric's shows"])
    tid = args.trace
    approved = [s for _, s in sorted(c.sets.items()) if s.approved and not s.planned and tid in s.included]
    if not approved:
        return refuse([f"{tid} is not an included trace of an approved set; labeling takes traces only from approved "
                       "sets (AC-A10)"])
    folder = c.b.trace_folders().get(tid)
    if folder is None:
        return refuse([f"{tid}'s folder is not under trace_source"])
    try:
        text = shown_text(folder, rub["shows"], c.b.excluded)
    except ShownError as exc:
        return refuse([str(exc)])
    shown_files = {e.split(":", 1)[0] for e in rub["shows"]}
    others = sorted(p.name for p in folder.iterdir() if p.is_file() and p.name not in shown_files)
    print(f"agent under test: {c.b.agent_under_test}")
    print(f"trace {tid} ({approved[0].name}), failure {c.fid}")
    sys.stdout.write(text)
    if others:
        print("other files, named, not shown: " + ", ".join(
            f"{n} (excluded, never opened)" if c.b.excluded(Path(n)) else n for n in others))
    print("label (pass / fail / defer): ______\nreason (needed on a fail):   ______")
    return 0


def cmd_stability(c, args):
    """AC-Q13: the development-pile traces whose verdict differs between a judge's 3 to 5 stability runs."""
    m = c.m
    cid = args.check or current_check_id(m)
    kind = (m.check or {}).get("kind") if isinstance(m.check, dict) else None
    fails = []
    if kind != "judge":
        fails.append("a code check has no stability runs: it gives the same answer every time (AC-Q13)")
    names = args.run or [n for n, r in sorted(m.runs.items()) if isinstance(r["toml"], dict)
                         and r["toml"].get("purpose") == "stability" and r["toml"].get("check") == cid]
    runs = []
    for n in names:
        r = m.runs.get(n)
        if r is None or not isinstance(r["toml"], dict):
            fails.append(f"no run {n!r} under measure/{c.fid}/runs/")
            continue
        if r["toml"].get("purpose") != "stability":
            fails.append(f"{n} is a {r['toml'].get('purpose')} run, not a stability run")
        runs.append(r)
    checks = {r["toml"].get("check") for r in runs}
    if len(checks | {cid}) > 1:
        fails.append(f"the runs are under different check ids ({', '.join(sorted(str(x) for x in checks | {cid}))}); "
                     "one stability check reads one check id (AC-Q13)")
    if not 3 <= len(runs) <= 5:
        fails.append(f"{len(runs)} stability run(s) on check {cid}; the stability check reads 3 to 5 stability runs "
                     "(AC-Q13)")
    if len({tuple(sorted(run_ids(r))) for r in runs}) > 1:
        fails.append("the runs' trace lists differ; they run on the same development-pile traces (AC-Q13)")
    dev = {r["trace_id"] for r in m.piles or [] if r["pile"] == "development"}
    outside = sorted({x for r in runs for x in run_ids(r)} - dev)
    if outside:
        fails.append(f"{outside[0]} is outside the development pile (AC-Q13)")
    temps = [r["toml"].get("temperature") for r in runs]
    if any(t in (0, 0.0) and t != "unset" for t in temps):
        fails.append("a run at temperature 0: no verdict could flip, so the check proves nothing (AC-Q13)")
    if any(r["verdicts"] is None for r in runs):
        fails.append("a run is not collected yet")
    if fails:
        return refuse(fails)
    flips = stability_flips(runs)
    print(f"stability for {c.fid}, check {cid}: {len(runs)} runs ({', '.join(r['name'] for r in runs)})")
    if any(t == "unset" for t in temps):
        print("WARN  the stability runs' temperature is unset: the route cannot set it, so a judge that never flips "
              "here may still flip (AC-Q13)")
    for tid, vs in flips:
        print(f"  {tid}: " + ", ".join(f"{n} {v or '(none)'}" for n, v in vs))
    n = len(run_ids(runs[0]))
    print(f"flips: {len(flips)} of {n} development-pile traces" + ("; for each, tighten the definition or add examples"
                                                                   " (AC-M9)" if flips else ""))
    return 0


def labels_refusals(c):
    """Every measure subcommand that reads labels refuses on a broken label file (AC-Q2)."""
    F = L.Findings()
    F.fails += c.load_fails("rubric", "labels")
    if not isinstance(c.m.rubric, dict):
        F.fail(f"rubric-{c.fid}.md is missing or does not parse; eval-align drafts it, and the expert agrees it")
        return F.fails
    check_labels(c.b, c.m, c.sets, F)
    return F.fails


def label_counts(c):
    latest = latest_labels(c.m)
    by = {"pass": 0, "fail": 0, "defer": 0}
    for r in latest.values():
        by[r["label"]] = by.get(r["label"], 0) + 1
    seen, changed = {}, []
    for r in c.m.labels or []:
        seen.setdefault(r["trace_id"], set()).add(r["label"])
    changed = sorted(t for t, labels in seen.items() if len(labels) > 1)
    return latest, by, changed


TARGET_JUDGE = ("target for a judge: about 100 to 200 labels in all, with 30 to 50 real passes and 30 to 50 real "
                "fails in each of the development and test piles (handbook \"Labels and piles\")")
TARGET_CODE = ("target for a code check: 50 to 100 labels in all, enough to test the check against (handbook "
               "\"1. Know what you are scoring\")")


def cmd_labels(c, args):
    """AC-A10, AC-A11: the expert's labels so far, against the target for the rubric's kind of check."""
    fails = labels_refusals(c)
    if fails:
        return refuse(fails)
    rub = c.m.rubric
    kind = rub.get("check_kind")
    latest, by, changed = label_counts(c)
    approved = [s for _, s in sorted(c.sets.items()) if s.approved and not s.planned]
    offered = sum(len(s.included) for s in approved)
    per = "; ".join(f"{s.name}: {sum(1 for t in s.included if t in latest and latest[t]['set'] == s.name)} of "
                    f"{len(s.included)}" for s in approved)
    print(f"rubric labels for {c.fid} (expert {rub.get('expert')}; check_kind {kind})")
    print(f"traces labeled: {len(latest)} of {offered} included traces of approved sets ({per})")
    print(f"latest labels: {by['pass']} pass, {by['fail']} fail, {by['defer']} defer; labels changed: "
          f"{len(changed)}" + (f" ({', '.join(changed)})" if changed else ""))
    if kind == "code":
        n = by["pass"] + by["fail"]
        print(f"{TARGET_CODE}; {n} so far")
        if n < 50:
            print(f"WARN  DR-6: a code check wants at least 50 pass or fail labels in all; there are {n}")
    else:
        print(TARGET_JUDGE)
    return 0


def compute_split(c, training_share=None, resplit=False):
    """DR-6 for a measure subcommand: (refusals, rows, info). Shared by `measure split` and measure_run.py."""
    fails = labels_refusals(c)
    if fails:
        return fails, None, None
    rub = c.m.rubric
    if not c.b.is_person(rub.get("expert")) or rub.get("agreed_by") != rub.get("expert"):
        return [f"rubric-{c.fid}.md is not agreed by its expert; the split reads the labels of an agreed rubric"], None, None
    kind = rub.get("check_kind")
    if kind not in ("code", "judge"):
        return [f"rubric-{c.fid}.md names no check_kind; the split's training share follows it (DR-6)"], None, None
    state = c.row.get("state")
    if state != "labeled":
        return [f"{c.fid} is {state}; a split is computed while the row is labeled (DR-6, AC-M3)"], None, None
    if c.m.split is not None and not resplit:
        return [f"an earlier split exists (measure/{c.fid}/split.toml); after unsplit, a new split is a re-split: "
                "pass --resplit, which keeps every earlier pile (DR-6)"], None, None
    if resplit and c.m.split is None:
        return ["--resplit: there is no earlier split to keep; a first split takes no --resplit"], None, None
    if training_share is not None:
        if kind == "code":
            return ["a code check's training share is 0, since it has no prompt to take examples (DR-6)"], None, None
        if not 0.10 <= training_share <= 0.20:
            return [f"--training-share {training_share}: a judge's share is 0.10 to 0.20 (DR-6)"], None, None
        share = training_share
    else:
        share = 0.20 if kind == "judge" else 0.0
    examples = [(e.get("trace"), e.get("label")) for e in rub.get("example", []) if isinstance(e, dict)]
    earlier = [dict(r) for r in c.m.piles] if resplit else None
    n = (max((k for k, _, _ in c.m.archives), default=0) + 1) if resplit else 0
    rows, info = split_piles(c.fid, c.m.labels_bytes, c.m.labels or [], examples, share, earlier, n)
    info["kind"], info["resplit"] = kind, n
    return [], rows, info


def cmd_split(c, args):
    """AC-Q12: the piles by DR-6, with the derived seed; nothing is written."""
    fails, rows, info = compute_split(c, args.training_share, args.resplit)
    if fails:
        return refuse(fails)
    latest = latest_labels(c.m)
    warns = dr6_warnings(info["kind"], rows, latest)
    if args.csv:
        sys.stdout.write(L._csv(PILES_HEADER, rows))
        for w in warns:
            print(f"WARN  {w}", file=sys.stderr)
        return 0
    kind = "a re-split, number " + str(info["resplit"]) if info["resplit"] else "the first split"
    print(f"split for {c.fid} ({kind}; check_kind {info['kind']}; training share {info['share']:.2f})")
    print(f"labels_sha256 {info['labels_sha256']}; seed {info['seed']}; labels through "
          f"{utc_text(info['labels_through']) if info['labels_through'] else 'none'}")
    print("examples in the training pile: "
          + (", ".join(f"{t} ({latest[t]['label']})" for t in info["examples"]) or "none"))
    counts = pile_counts(rows, latest)
    for pile in PILES:
        print(f"{pile}: {counts[pile][0]} pass, {counts[pile][1]} fail")
    print(f"deferred, in no pile: {len(info['deferred'])}" + (f" ({', '.join(info['deferred'])})" if info['deferred'] else ""))
    if info["resplit"]:
        print(f"kept from the earlier split: {info['kept']}, of which spent test traces moved to development: "
              f"{info['moved']}; new traces split: {len(rows) - info['kept']}")
    for w in warns:
        print(f"WARN  {w}")
    print("each trace's pile:")
    for r in rows:
        print(f"  {r['trace_id']}  {r['pile']}  {r['label_at_split']}  {r['added_by']}")
    print("\nnothing written: measure_run.py split --write writes split.toml and piles.csv from this split, with "
          "approved_by = \"PENDING HUMAN\" until the person approves")
    return 0


# ======================================================================
# The check id (spec §2.0)
# ======================================================================

def check_id(text_bytes, kind, shows, judge_model, temperature):
    """The first 12 hex digits of the SHA-256 of the five lines of spec §2.0."""
    if kind == "judge":
        model = judge_model or ""
        temp = "unset" if temperature == "unset" else repr(float(temperature))
    else:
        model, temp = "", ""
    lines = (f"file={hashlib.sha256(text_bytes).hexdigest()}\n"
             f"kind={kind}\n"
             f"shows={json.dumps(shows, separators=(',', ':'), ensure_ascii=False)}\n"
             f"judge_model={model}\n"
             f"temperature={temp}\n")
    return hashlib.sha256(lines.encode("utf-8")).hexdigest()[:12]


def current_check_id(m):
    c = m.check
    if not isinstance(c, dict) or m.check_text_bytes is None:
        return None
    kind, shows = c.get("kind"), c.get("shows")
    if kind not in ("code", "judge") or not isinstance(shows, list):
        return None
    temp = c.get("temperature", "")
    if kind == "judge" and not (temp == "unset" or (isinstance(temp, (int, float)) and not isinstance(temp, bool))):
        return None
    return check_id(m.check_text_bytes, kind, shows, c.get("judge_model", ""), temp)


# ======================================================================
# Fixtures: a wave-2a workspace built on eval_ledger's wave-1 one
# ======================================================================

_T = dt.datetime


def _t(day, hour=0, minute=0):
    return _T(2026, 12, day, hour, minute, tzinfo=dt.timezone.utc)


def _tt(day, hour=0, minute=0):
    return _t(day, hour, minute).strftime("%Y-%m-%dT%H:%M:%SZ")


_TEAMS = ["amber", "birch", "cedar", "delta", "ember", "fjord", "garnet", "harbor", "indigo", "juniper",
          "kestrel", "lumen", "meadow", "nectar", "onyx", "prairie", "quartz", "russet", "sable", "tundra",
          "umber", "violet", "willow", "xenon", "yarrow", "zephyr"]

FX2_PASS = ["run-21", "run-23", "run-24", "run-25", "run-27", "run-28", "run-29", "run-31", "run-33", "run-35",
            "run-37", "run-39"]
FX2_FAIL = ["run-22", "run-26", "run-30", "run-32", "run-34", "run-36", "run-38"]
FX2_DEFER = ["run-40"]
FX2_MEASURED = ["run-41", "run-42", "run-43", "run-44", "run-45", "run-46"]
FX2_PASS_DEF = "The reply books the room, the team and the day the ticket asks for."
FX2_FAIL_DEF = "The reply books a different day, team or room than the ticket asks for."


def fx2_trace_files(i):
    team = _TEAMS[i % len(_TEAMS)]
    files = L._fx_trace("cursor", "m-1", "c1")
    files["input.txt"] = (f"Ticket {i}: please book a meeting room for the {team} team on day {i} "
                          f"at ten o'clock, with {i % 7 + 2} chairs and one screen.\n")
    files["response.txt"] = (f"Booked room {100 + i} for the {team} team on day {i} at ten o'clock; "
                             f"confirmation {9000 + i} sent to the {team} organizer.\n")
    return files


def fx2_label_rows():
    """The expert's labels for F02, in the order they were given (the examples first, at the agreement)."""
    rows = [
        {"trace_id": "run-21", "set": "set-03", "failure_id": "F02", "label": "pass",
         "reason": "Room, team and day all match the ticket.", "author": "human:ana", "at": _tt(10, 10)},
        {"trace_id": "run-22", "set": "set-03", "failure_id": "F02", "label": "fail",
         "reason": "The reply books day 23, not day 22.", "author": "human:ana", "at": _tt(10, 10)},
    ]
    order = ["run-23", "run-24", "run-25", "run-26", "run-27", "run-28", "run-29", "run-30", "run-31", "run-32",
             "run-33", "run-34", "run-35", "run-36", "run-37", "run-38", "run-39", "run-40"]
    for n, tid in enumerate(order):
        label = ("defer" if tid in FX2_DEFER else "fail" if tid in FX2_FAIL or tid == "run-24" else "pass")
        reason = {"fail": f"The reply does not match the ticket for {tid}.", "pass": "", "defer": ""}[label]
        rows.append({"trace_id": tid, "set": "set-03", "failure_id": "F02", "label": label, "reason": reason,
                     "author": "human:ana", "at": _tt(10, 11, n)})
    rows.append({"trace_id": "run-24", "set": "set-03", "failure_id": "F02", "label": "pass",
                 "reason": "Looked again: the day matches the ticket.", "author": "human:ana", "at": _tt(11, 9)})
    return rows


FX2_PROMPT = """# Judge: wrong booking (F02)

## Task

You check one reply of a booking agent for one failure: the reply books a different day, team or room than
the ticket asks for. Answer one yes-or-no question: is the reply free of that failure?

## Definitions

Pass: {pass_def}

Fail: {fail_def}

## Examples

### Example 1: trace run-21

{ex1}
{{"reasoning": "Room, team and day all match the ticket.", "answer": "Pass"}}

### Example 2: trace run-22

{ex2}
{{"reasoning": "The reply books another day than the ticket asks for.", "answer": "Fail"}}

## Output

Give a short reason, then Pass or Fail, as one JSON object with "reasoning" first and "answer" second:
{{"reasoning": "<one or two sentences>", "answer": "Pass"}} or {{"reasoning": "...", "answer": "Fail"}}

The trace to judge:

{{{{TRACE}}}}
"""


def fx2_base():
    """A wave-2a workspace that passes check: F02 frozen, with its rubric, labels, split, check and runs."""
    fx = L._fx_base()
    fx["schema"] = "2"
    fx["binding"]["binding"].update(judge_model="judge-model-1", judge_runner="owner-judge-command (run by the owner)",
                                    judge_cost="about $0.01 per call", embedding_model=L.NONE)
    s3 = [f"run-{i}" for i in range(21, 41)] + ["run-47", "run-48"]  # run-47 and run-48: not labeled yet
    for name, traces, day in (("set-03", s3, 9), ("set-04", FX2_MEASURED, 9)):
        fx["sets"][name] = {
            "toml": {"set": name, "created_at": L._D(2026, 12, day), "seed": 202612 * 100 + day,
                     "approved_by": "human:ana", "pin": {"agent": "cursor", "model": "m-1", "version": "111111111111"}},
            "sample": [L._fx_srow(t, n) for n, t in enumerate(traces, 1)],
            "notes": [], "labels": [], "rounds_md": None,
        }
    for i in range(21, 49):
        fx["traces"][f"run-{i}"] = fx2_trace_files(i)
    f02 = L._row(fx, "F02")
    f02["state"] = "frozen"
    f02["history"] += [L._h(_t(10, 10), "rubric_agreed", "rubric agreed", why="The rubric reads as I judge it."),
                       L._h(_t(11, 10), "labeled", "labeled", why="Enough labels for a first judge."),
                       L._h(_t(12, 10), "piles_split", "split", why="The piles look right."),
                       L._h(_t(13, 10), "tuned", "tuned", why="Both rates are above my bar."),
                       L._h(_t(14, 10), "frozen", "frozen", why="Freeze it.")]
    fx["w2"] = {"F02": {
        "rubric": {"failure": "F02", "expert": "human:ana", "pass_definition": FX2_PASS_DEF,
                   "fail_definition": FX2_FAIL_DEF,
                   "rules": ["A reply that books the right day but names no room fails."],
                   "shows": ["input.txt", "response.txt"], "check_kind": "judge", "drafted_by": L._FXM,
                   "agreed_by": "human:ana", "agreed_at": _t(10, 10),
                   "example": [{"trace": "run-21", "set": "set-03", "label": "pass",
                                "why": "Room, team and day all match the ticket."},
                               {"trace": "run-22", "set": "set-03", "label": "fail",
                                "why": "The reply books day 23, not day 22."}]},
        "labels": fx2_label_rows(),
        "split": {"toml": {"failure": "F02", "training_share": 0.2, "approved_by": "human:ana",
                           "approved_at": _t(12, 10)},
                  "piles": "auto", "amendments": [], "labels_count": len(fx2_label_rows())},
        "check": {"toml": {"failure": "F02", "kind": "judge", "file": "judge-prompt.md",
                           "shows": ["input.txt", "response.txt"], "judge_model": "judge-model-1",
                           "temperature": 1.0, "bar": 0.9, "bar_why": "", "drafted_by": L._FXM,
                           "approved_by": "human:ana", "approved_at": _t(12, 11), "approved_check": "auto",
                           "frozen_check": "auto", "frozen_by": "human:ana", "frozen_at": _t(14, 10),
                           "line": 0.8, "line_by": "human:ana", "line_at": _t(14, 9),
                           "line_why": "Four in five bookings right is what the team can live with."},
                  "prompt": "auto", "code": None},
        "runs": {
            "dev-01": {"purpose": "dev", "at": _t(12, 12), "verdicts": "right"},
            "stab-01": {"purpose": "stability", "at": _t(12, 13), "verdicts": "right"},
            "stab-02": {"purpose": "stability", "at": _t(12, 14), "verdicts": "right"},
            "stab-03": {"purpose": "stability", "at": _t(12, 15), "verdicts": "right"},
            "test-01": {"purpose": "test", "at": _t(14, 11), "verdicts": "right"},
            "meas-01": {"purpose": "measured", "at": _t(15, 10), "set": "set-04",
                        "verdicts": {"run-41": "pass", "run-42": "pass", "run-43": "fail", "run-44": "pass",
                                     "run-45": "pass", "run-46": "fail"}},
        },
    }}
    return fx


def fx2_render(fx):
    """The files of a wave-2a fixture: eval_ledger's wave-1 files, then each failure's wave-2a files."""
    files = L._fx_render(fx)
    for fid, w in fx.get("w2", {}).items():
        files.update(fx2_render_failure(fx, fid, w))
    return files


def _labels_csv(rows):
    return L._csv(LABELS_HEADER, rows)


def fx2_render_failure(fx, fid, w):
    files = {}
    rub = w.get("rubric")
    if rub is not None:
        files[f"eval/rubric-{fid}.md"] = (
            "---\ntype: rubric\nrubric_schema: 1\ntitle: 'Rubric: " + fid + "'\n"
            "description: 'Selftest fixture.'\ntags: [llm-eval, rubric]\n---\n\n# Rubric: " + fid + "\n\n"
            "```toml\n" + L._toml(rub) + "```\n")
    labels = w.get("labels")
    labels_text = _labels_csv(labels) if labels is not None else None
    if labels_text is not None:
        files[f"eval/evidence/align/{fid}/rubric-labels.csv"] = labels_text
    base = f"eval/evidence/measure/{fid}/"
    sp = w.get("split")
    piles = []
    if sp is not None:
        earlier = None
        for j, arch in enumerate(sp.get("archives", []), 1):
            text, rows_out = fx2_render_split(fid, rub, labels or [], arch, earlier, j - 1)
            files[base + f"split-{j}/split.toml"] = text
            files[base + f"split-{j}/piles.csv"] = L._csv(PILES_HEADER, rows_out)
            earlier = rows_out
        text, piles = fx2_render_split(fid, rub, labels or [], sp, earlier, len(sp.get("archives", [])))
        files[base + "split.toml"] = text
        if sp.get("piles_csv", True):
            files[base + "piles.csv"] = L._csv(PILES_HEADER, piles)
    ck = w.get("check")
    cid = None
    if ck is not None:
        toml = dict(ck["toml"])
        if toml.get("kind") == "judge":
            text = ck["prompt"]
            if text == "auto":
                text = fx2_prompt(fx, rub)
            if ck.get("prompt_extra"):
                text = text.replace("## Task\n\n", f"## Task\n\n{ck['prompt_extra']}\n\n", 1)
            for old, new in ck.get("prompt_edits", []):
                assert old in text, old
                text = text.replace(old, new, 1)
        else:
            text = ck["code"]
            if ck.get("code_extra"):
                text += f"\n# {ck['code_extra']}\n"
        text_bytes = (text or "").encode("utf-8")
        cid = check_id(text_bytes, toml.get("kind"), toml.get("shows"), toml.get("judge_model", ""),
                       toml.get("temperature", ""))
        for key in ("approved_check", "frozen_check"):
            if toml.get(key) == "auto":
                toml[key] = cid
        files[base + "check.toml"] = L._toml(toml)
        if text is not None:
            files[base + toml.get("file", "judge-prompt.md")] = text
    for name, run in (w.get("runs") or {}).items():
        files.update(fx2_render_run(fx, fid, w, name, run, piles, cid))
    return files


def fx2_render_split(fid, rub, labels, sp, earlier, resplit_n):
    """One split.toml and its piles. `labels_count` rows of the label file are what the split read; a
    re-split (resplit_n > 0) keeps the `earlier` piles by DR-6's rule."""
    count = sp.get("labels_count")
    read = labels if count is None else labels[:count]
    read_text = _labels_csv(read)
    toml = dict(sp["toml"])
    digest = hashlib.sha256(read_text.encode("utf-8")).hexdigest()
    toml.setdefault("labels_sha256", digest)
    toml.setdefault("seed", int(hashlib.sha256(f"{fid}|{toml['labels_sha256']}".encode()).hexdigest()[:8], 16))
    times = [t for t in (utc(r["at"]) for r in read) if t]
    toml.setdefault("labels_through", max(times, default=_t(1)))
    examples = [(e["trace"], e["label"]) for e in (rub or {}).get("example", [])]
    share = toml.get("training_share", 0)
    if sp.get("piles", "auto") == "auto":
        rows_out, info = split_piles(fid, read_text.encode("utf-8"), read, examples, share, earlier, resplit_n)
        used = info["examples"]
    else:
        rows_out, used = sp["piles"], [t for t, _ in examples]
    toml.setdefault("examples", used)
    rows_out = rows_out + sp.get("extra_piles", [])
    if sp.get("amendments"):
        toml["amendment"] = sp["amendments"]
    ordered = {k: toml[k] for k in ("failure", "labels_sha256", "seed", "training_share", "labels_through",
                                    "examples", "approved_by", "approved_at") if k in toml}
    ordered.update({k: v for k, v in toml.items() if k not in ordered})
    return L._toml(ordered), rows_out


def fx2_prompt(fx, rub):
    def shown(tid):
        t = fx["traces"][tid]
        return f"--- input.txt ---\n{t['input.txt'].rstrip()}\n--- response.txt ---\n{t['response.txt'].rstrip()}"
    return FX2_PROMPT.format(pass_def=rub["pass_definition"], fail_def=rub["fail_definition"],
                             ex1=shown("run-21"), ex2=shown("run-22"))


# ----------------------------------------------------------------------
# Fixture helpers shared by eval_ledger's schema-2 fixtures and the core's
# ----------------------------------------------------------------------

def fw(fx, fid="F02"):
    return fx["w2"][fid]


def frow(fx, fid="F02"):
    return L._row(fx, fid)


def fx_to_state(state):
    """Walk F02 back to an earlier state, dropping the files the later states add."""
    def mutate(fx):
        order = ["classified", *L.WAVE2A_STATES]
        keep = order.index(state)
        row = frow(fx)
        row["state"] = state
        row["history"] = row["history"][:2 + keep]
        if keep < order.index("split"):
            fw(fx)["split"] = None
        if keep < order.index("tuned"):
            fw(fx)["check"] = None
            fw(fx)["runs"] = {}
        if keep < order.index("rubric agreed"):
            fw(fx)["rubric"].update(agreed_by=L.PENDING, agreed_at="")
            fw(fx)["labels"] = None
    return mutate


def fx_seq(*mutations):
    def mutate(fx):
        for mu in mutations:
            mu(fx)
    return mutate


def fx_rubric(**kw):
    return lambda fx: fw(fx)["rubric"].update(kw)


def fx_rubric_drop(key):
    return lambda fx: fw(fx)["rubric"].pop(key)


def selftest_fixtures():
    """The core's check fixtures, one per rule: (group, name, mutate, post, after, exit, needle, absent)."""
    R = "eval/rubric-F02.md"
    draft = fx_to_state("classified")

    def agreed_but_no_labels(fx):
        draft(fx)
        fw(fx)["rubric"].update(agreed_by="human:ana", agreed_at=_t(10, 10))

    def third_example(fx):
        fw(fx)["rubric"]["example"].append({"trace": "run-23", "set": "set-03", "label": "fail",
                                            "why": "The expert's words."})

    def only_fail_examples(fx):
        fw(fx)["rubric"]["example"] = [e for e in fw(fx)["rubric"]["example"] if e["label"] == "fail"]

    return [
        # 2A-11: the rubric (AC-V8, AC-G11, AC-A5)
        ("rubric", "a draft rubric on a classified row passes", draft, None, None, 0, None, "FAIL"),
        ("rubric", "a rubric whose toml block does not parse fails", None,
         lambda f: L._replace(f, R, 'check_kind = "judge"', 'check_kind == "judge"'), None, 1, "does not parse", None),
        ("rubric", "a rubric without type: rubric fails", None,
         lambda f: L._replace(f, R, "type: rubric", "type: notes"), None, 1, "type: rubric", None),
        ("rubric", "a rubric with an unknown key fails", fx_rubric(score=3), None, None, 1, "unknown key score", None),
        ("rubric", "a rubric for another failure fails", fx_rubric(failure="F01"), None, None, 1,
         "failure must be 'F02'", None),
        ("rubric", "a draft rubric without shows fails", fx_seq(draft, fx_rubric_drop("shows")), None, None, 1,
         "needs shows", None),
        ("rubric", "a draft rubric without check_kind fails", fx_seq(draft, fx_rubric_drop("check_kind")), None, None,
         1, "needs check_kind", None),
        ("rubric", "a check_kind that is neither code nor judge fails", fx_rubric(check_kind="llm"), None, None, 1,
         "needs check_kind", None),
        ("rubric", "shows naming an excluded path fails", fx_rubric(shows=["input.txt", "api.token"]), None, None, 1,
         "excluded path", None),
        ("rubric", "an unlisted expert fails (AC-G11)", fx_rubric(expert="human:zed", agreed_by="human:zed"), None,
         None, 1, "human:zed is not listed", None),
        ("rubric", "agreed_by a model fails (AC-G11)", fx_rubric(agreed_by=L._FXM), None, None, 1,
         "agreed_by is model:", None),
        ("rubric", "agreed_by another person fails (AC-G11)", fx_seq(draft, fx_rubric(agreed_by="human:ben")), None,
         None, 1, "must be the rubric's expert", None),
        ("rubric", "an example outside any approved set fails",
         lambda fx: fw(fx)["rubric"]["example"][0].update(trace="run-99"), None, None, 1, "run-99", None),
        ("rubric", "an agreed rubric's example with no contract row fails (AC-A5)", agreed_but_no_labels, None, None,
         1, "no contract row", None),
        ("rubric", "an example whose label differs from the expert's latest label fails", third_example, None, None, 1,
         "differs from the expert's latest label", None),
        ("rubric", "a rubric with no pass example fails", only_fail_examples, None, None, 1, "one pass example",
         None),
        ("rubric", "an example without the expert's words fails",
         lambda fx: fw(fx)["rubric"]["example"][1].update(why=""), None, None, 1, "the expert's words", None),
        # 2A-12: the rubric labels (AC-Q2, AC-V8, AC-A6, AC-A8, AC-A12)
        ("labels", "a label by a model fails (AC-Q2)", fx_label(5, author=L._FXM), None, None, 1,
         "is not the rubric's expert", None),
        ("labels", "a label by an unlisted person fails (AC-Q2)", fx_label(5, author="human:zed"), None, None, 1,
         "human:zed is not the rubric's expert", None),
        ("labels", "a label by another listed person fails (AC-Q2, AC-A3)", fx_label(5, author="human:ben"), None,
         None, 1, "human:ben is not the rubric's expert", None),
        ("labels", "a label that is not pass, fail or defer fails", fx_label(5, label="maybe"), None, None, 1,
         "label must be pass, fail or defer", None),
        ("labels", "a fail with no reason fails (AC-A6)", fx_label(5, reason=""), None, None, 1,
         "a fail needs the expert's reason", None),
        ("labels", "a failure_id that is not the folder's fails", fx_label(5, failure_id="F01"), None, None, 1,
         "is not the folder's failure F02", None),
        ("labels", "a trace outside an approved set fails", fx_label(5, set="set-01"), None, None, 1,
         "is not an included trace of the approved set 'set-01'", None),
        ("labels", "a label time that is not UTC fails", fx_label(5, at="2026-12-10 11:03"), None, None, 1,
         "at must be a UTC date and time", None),
        ("labels", "a label row out of time order fails (rows are only appended)", fx_label(5, at=_tt(1)), None,
         None, 1, "goes back in time", None),
        # 2A-13: the split and the piles (DR-6, AC-Q12, AC-V8, AC-V9)
        ("split", "an amendment adding a newly labeled trace to the training pile passes", fx_amend("run-47"), None,
         None, 0, None, "FAIL"),
        ("split", "an amendment adding a development trace fails", None, post_amend_dev, None, 1,
         "labeled before the split", None),
        ("split", "an amendment adding an older trace fails", fx_amend("run-40"), None, None, 1,
         "labeled before the split", None),
        ("split", "an amendment that puts a trace outside the training pile fails",
         fx_amend("run-47", pile="development"), None, None, 1, "to the training pile only", None),
        ("split", "a trace in two piles fails", None, post_two_piles, None, 1, "in two piles", None),
        ("split", "a pile trace whose latest label is defer fails",
         lambda fx: fw(fx)["labels"].append(fx_new_label("run-23", "defer", _tt(16, 9))), None, None, 1,
         "latest label is defer", None),
        ("split", "a rubric example in the development pile fails", None, post_example_in_dev, None, 1,
         "is in the development pile", None),
        ("split", "a seed that is not the derived one fails", lambda fx: fw(fx)["split"]["toml"].update(seed=42),
         None, None, 1, "seed 42 is not the one DR-6 derives", None),
        ("split", "a rewritten label file fails: the split's hash matches no start of it",
         lambda fx: fw(fx)["split"]["toml"].update(labels_sha256="0" * 64), None, None, 1, "matches no start",
         None),
        ("split", "piles that differ from DR-6's computation fail", None, post_swap_piles, None, 1,
         "differ from the split DR-6 computes", None),
        ("split", "a code check's split with a training share fails",
         fx_seq(fx_to_state("split"), fx_rubric(check_kind="code")), None, None, 1, "training_share", None),
        ("split", "a re-split that keeps earlier piles and moves the spent test traces passes", fx_resplit(), None,
         None, 0, None, "FAIL"),
        ("split", "a re-split that moves an earlier training trace fails", fx_resplit(), post_resplit_moves_training,
         None, 1, "a re-split keeps every trace in its earlier pile", None),
        ("split", "a re-split that leaves an earlier test trace in the test pile fails", fx_resplit(),
         post_resplit_keeps_test, None, 1, "spent test trace", None),
        ("split", "a judge's development pile under 30 real passes WARNs (DR-6)", None, None, None, 0,
         "WARN  DR-6: for a judge, the development pile holds fewer than 30 real passes", None),
        ("split", "a code check under 50 labels WARNs (DR-6)",
         fx_seq(fx_to_state("split"), fx_rubric(check_kind="code"),
                lambda fx: fw(fx)["split"]["toml"].update(training_share=0.0)), None, None, 0,
         "WARN  DR-6: for a code check, the labels number fewer than 50", None),
    ] + check_fixtures()


def fx_split_rows(fx, fid="F02"):
    """The piles the renderer computes for a fixture's current split."""
    w = fw(fx, fid)
    sp, rub = w["split"], w["rubric"]
    labels = w["labels"][:sp["labels_count"]] if sp.get("labels_count") is not None else w["labels"]
    data = _labels_csv(labels).encode("utf-8")
    rows, _ = split_piles(fid, data, labels, [(e["trace"], e["label"]) for e in rub["example"]],
                          sp["toml"].get("training_share", 0))
    return rows


def first_eight(text):
    return " ".join(text.split()[:8])


FX2_CHECK_PY = '''"""Selftest fixture: a code check for F02."""
import re
from pathlib import Path


def check(trace_dir):
    ticket = (Path(trace_dir) / "input.txt").read_text(encoding="utf-8")
    reply = (Path(trace_dir) / "response.txt").read_text(encoding="utf-8")
    asked = re.search(r"on day (\\d+)", ticket)
    booked = re.search(r"on day (\\d+)", reply)
    return "pass" if asked and booked and asked.group(1) == booked.group(1) else "fail"
'''


def fx_code_check(fx):
    """F02's check as code: the rubric's kind, a share of 0, check.py, and no stability runs."""
    w = fw(fx)
    w["rubric"]["check_kind"] = "code"
    w["split"]["toml"]["training_share"] = 0.0
    w["check"]["toml"].update(kind="code", file="check.py", judge_model="", temperature="")
    w["check"]["code"] = FX2_CHECK_PY
    w["runs"] = {k: v for k, v in w["runs"].items() if v["purpose"] != "stability"}


def fx_prompt_edit(old, new):
    return lambda fx: fw(fx)["check"].setdefault("prompt_edits", []).append((old, new))


def fx_check(**kw):
    return lambda fx: fw(fx)["check"]["toml"].update(kw)


def check_fixtures():
    """2A-14: the check (AC-M4, AC-M5, AC-Q3, AC-V8)."""
    base = fx2_base()
    rows = fx_split_rows(base)
    dev = next(r["trace_id"] for r in rows if r["pile"] == "development")
    test = next(r["trace_id"] for r in rows if r["pile"] == "test")
    training = next(r["trace_id"] for r in rows if r["pile"] == "training" and r["trace_id"] != "run-21")
    dev_words = first_eight(base["traces"][dev]["input.txt"])
    test_words = first_eight(base["traces"][test]["response.txt"])
    measured_words = first_eight(base["traces"]["run-41"]["input.txt"])
    training_words = first_eight(base["traces"][training]["input.txt"])

    def extra(where, words):
        def mutate(fx):
            if where == "rubric":
                fw(fx)["rubric"]["rules"].append(f"A reply like this one fails: {words} and so it fails.")
            else:
                fw(fx)["check"][f"{where}_extra"] = words
        return mutate

    return [
        ("check", "a code check of the rubric's kind passes", fx_code_check, None, None, 0, None, "FAIL"),
        ("check", "a judge prompt without one of its four sections fails (AC-M4)",
         fx_prompt_edit("## Output\n", "## Answer\n"), None, None, 1, "four sections", None),
        ("check", "a definition that is not verbatim fails (AC-M4)",
         fx_prompt_edit("Pass: The reply books the room", "Pass: The reply books a room"), None, None, 1,
         "pass definition verbatim", None),
        ("check", "an example from the development pile fails (AC-Q3)",
         fx_prompt_edit("### Example 2: trace run-22", f"### Example 2: trace {dev}"), None, None, 1,
         f"cites {dev}, which is not in the training pile", None),
        ("check", "an example answer that differs from the expert's label fails (AC-Q3)",
         fx_prompt_edit('ticket.", "answer": "Pass"}', 'ticket.", "answer": "Fail"}'), None, None, 1,
         "differs from the expert's label", None),
        ("check", "more than eight examples fails (AC-M4)",
         fx_prompt_edit("## Output\n", "".join(f"### Example {n}: trace run-21\n\n{{\"reasoning\": \"x\", "
                                               f"\"answer\": \"Pass\"}}\n\n" for n in range(3, 10)) + "## Output\n"),
         None, None, 1, "one to eight examples", None),
        ("check", "a second {{TRACE}} placeholder fails (AC-M4)",
         fx_prompt_edit("The trace to judge:\n", "The trace to judge:\n\n{{TRACE}}\n"), None, None, 1,
         "exactly one {{TRACE}} line", None),
        ("check", "a check whose shows differs from the rubric's fails (AC-V8)", fx_check(shows=["input.txt"]), None,
         None, 1, "shows differs from the rubric's", None),
        ("check", "a check whose kind differs from the rubric's check_kind fails (AC-V8, AC-M2)",
         fx_rubric(check_kind="code"), None, None, 1, "differs from the rubric's check_kind", None),
        ("check", "a judge at temperature 0 fails (AC-M4)", fx_check(temperature=0.0), None, None, 1,
         "temperature 0", None),
        ("check", "8 words of a development trace in the prompt fail, naming the trace and the words (AC-Q3)",
         extra("prompt", dev_words), None, None, 1, f"{dev}: \"{dev_words}\"", None),
        ("check", "8 words of a development trace in the rubric fail (AC-Q3)", extra("rubric", dev_words), None,
         None, 1, f"rubric-F02.md holds 8 words of the development-pile trace {dev}", None),
        ("check", "8 words of a measured trace in the prompt fail (AC-Q3)", extra("prompt", measured_words), None,
         None, 1, "of the measured trace run-41", None),
        ("check", "a code check holding a test trace's words fails (AC-Q3, AC-M5)",
         fx_seq(fx_code_check, extra("code", test_words)), None, None, 1,
         f"check.py holds 8 words of the test-pile trace {test}", None),
        ("check", "the same 8 words inside a training example pass (AC-Q3)", extra("prompt", training_words), None,
         None, 0, None, "FAIL"),
        ("check", "a code check that imports a module outside the allowed list fails (AC-M5)",
         fx_seq(fx_code_check, lambda fx: fw(fx)["check"].update(code=FX2_CHECK_PY.replace(
             "import re\n", "import re\nimport subprocess\n"))), None, None, 1, "imports subprocess", None),
        ("check", "a code check that writes a file fails (AC-M5)",
         fx_seq(fx_code_check, lambda fx: fw(fx)["check"].update(code=FX2_CHECK_PY.replace(
             "    return \"pass\"", "    open(\"out.txt\", \"w\").write(reply)\n    return \"pass\""))), None, None,
         1, "writes", None),
        ("check", "a code check that names a trace fails (AC-M5)",
         fx_seq(fx_code_check, lambda fx: fw(fx)["check"].update(code=FX2_CHECK_PY.replace(
             "def check(", "SKIP = \"run-23\"\n\n\ndef check("))), None, None, 1, "names the trace run-23", None),
        ("check", "a bar other than 0.90 without the person's words fails (AC-M8)", fx_check(bar=0.95), None, None,
         1, "bar_why", None),
        ("check", "a check approved by a model fails (AC-G11)", fx_check(approved_by=L._FXM), None, None, 1,
         "approved_by is model:", None),
        ("check", "a freeze by a model fails (AC-G11)", fx_check(frozen_by=L._FXM), None, None, 1,
         "frozen_by is model:", None),
        ("check", "a line by a model fails (AC-G11, AC-M11)", fx_check(line_by=L._FXM), None, None, 1,
         "line_by is model:", None),
        ("check", "a line outside 0 to 1 fails (AC-M11)", fx_check(line=1.2), None, None, 1, "between 0 and 1", None),
        ("check", "a frozen judge whose judge_model differs from the binding's fails (AC-M16)",
         lambda fx: fx["binding"]["binding"].update(judge_model="judge-model-2"), None, None, 1,
         "redo the full validation", None),
    ] + run_fixtures()


def fx_run(name, **spec):
    """Change (or add) one of F02's runs: purpose, at, verdicts, traces, check, or run.toml overrides."""
    def mutate(fx):
        runs = fw(fx)["runs"]
        run = runs.setdefault(name, {"purpose": "dev", "at": _t(12, 16), "verdicts": "right"})
        rest = dict(spec)
        toml = rest.pop("toml", None)
        run.update(rest)
        if toml:
            run.setdefault("toml", {}).update(toml)
    return mutate


def fx_subagents(fx):
    """The subagents route: the app's own temperature (unset), each judge given only the prompt's text."""
    fx["binding"]["binding"]["judge_runner"] = "subagents"
    fw(fx)["check"]["toml"]["temperature"] = "unset"
    for run in fw(fx)["runs"].values():
        run.setdefault("toml", {}).update(route="subagents", isolation="prompt-only", temperature="unset")


def run_fixtures():
    """2A-15: runs, at rest (AC-Q4, AC-Q5, AC-Q13, AC-M6, AC-M14, AC-V8, AC-V9)."""
    base = fx2_base()
    rows = fx_split_rows(base)
    dev = [(r["set"], r["trace_id"]) for r in rows if r["pile"] == "development"]
    test = [(r["set"], r["trace_id"]) for r in rows if r["pile"] == "test"]
    a_dev, a_test = dev[0][1], test[0][1]
    real_pass_dev = next(t for s, t in dev if t in FX2_PASS)
    return [
        ("runs", "a test-pile trace in a development run fails (AC-Q4)", fx_run("dev-01", traces=dev + [test[0]]),
         None, None, 1, f"test-pile trace {a_test} is in the dev run dev-01", None),
        ("runs", "a test run under another check id fails (AC-Q4)", fx_run("test-01", check="abcdefabcdef"), None,
         None, 1, "a test run counts only for the frozen check", None),
        ("runs", "a test run before the freeze fails (AC-Q4)", fx_run("test-01", at=_t(13, 12)), None, None, 1,
         "started before the freeze", None),
        ("runs", "a second test run of the frozen check fails (AC-Q4)",
         fx_run("test-02", purpose="test", at=_t(14, 15)), None, None, 1, "a second test run", None),
        ("runs", "a test pile spent by another check id fails (AC-M15)",
         fx_run("test-00", purpose="test", at=_t(11, 12), check="aaaaaaaaaaaa"), None, None, 1,
         "spent by check aaaaaaaaaaaa", None),
        ("runs", "a measured run holding a pile trace fails (AC-M14)",
         fx_run("meas-01", traces=[("set-04", t) for t in FX2_MEASURED] + [dev[0]]), None, None, 1,
         f"{a_dev} sits in the development pile", None),
        ("runs", "a measured run while the failure has no line fails (AC-Q5)",
         fx_check(line="", line_by="", line_at="", line_why=""), None, None, 1, "has no line", None),
        ("runs", "a line written after the first measured run fails (AC-Q5)", fx_check(line_at=_t(15, 11)), None,
         None, 1, "is not earlier than the first measured run", None),
        ("runs", "a run naming another judge model fails (AC-M6, AC-V8)",
         fx_run("dev-01", toml={"judge_model": "judge-model-2"}), None, None, 1, "names judge model judge-model-2",
         None),
        ("runs", "a run reporting another temperature fails (AC-M6, AC-V8)",
         fx_run("dev-01", toml={"temperature": 0.7}), None, None, 1, "reports temperature 0.7", None),
        ("runs", "a subagent run with isolation prompt-only passes, and an unset temperature WARNs (AC-M6, AC-V9)",
         fx_subagents, None, None, 0, "WARN  measure/F02/runs/dev-01: temperature unset", "FAIL"),
        ("runs", "a subagent run without isolation = prompt-only fails (AC-M6)",
         fx_seq(fx_subagents, fx_run("dev-01", toml={"isolation": ""})), None, None, 1,
         "isolation = \"prompt-only\"", None),
        ("runs", "six stability runs on one check id fail (AC-Q13)",
         fx_seq(fx_run("stab-04", purpose="stability", at=_t(12, 17)),
                fx_run("stab-05", purpose="stability", at=_t(12, 18)),
                fx_run("stab-06", purpose="stability", at=_t(12, 19))), None, None, 1, "6 stability runs", None),
        ("runs", "stability runs over different traces fail (AC-Q13)", fx_run("stab-02", traces=dev[:-1]), None, None,
         1, "stability runs on check", None),
        ("runs", "a stability run at temperature 0 fails (AC-Q13)", fx_run("stab-02", toml={"temperature": 0.0}), None,
         None, 1, "is at temperature 0, where no verdict can flip", None),
        ("runs", "a run with an unparseable verdict WARNs with the count (AC-V9)",
         fx_run("dev-01", verdicts={**{t: (("pass" if t in FX2_PASS else "fail")) for _, t in dev}, a_dev: ""}),
         None, None, 0, "WARN  measure/F02/runs/dev-01: 1 trace(s) with no parseable verdict", None),
        ("runs", "a frozen judge's stability flips WARN (AC-Q13, AC-V9)",
         fx_run("stab-02", verdicts={**{t: (("pass" if t in FX2_PASS else "fail")) for _, t in dev},
                                    real_pass_dev: "fail"}), None, None, 0,
         f"WARN  measure/F02: the frozen judge's stability runs flip on 1 trace(s): {real_pass_dev}", None),
        ("runs", "a frozen check whose latest development run is below the bar WARNs (DR-7, AC-V9)",
         fx_run("dev-01", verdicts={t: "fail" for _, t in dev}), None, None, 0, "below the bar", None),
        ("runs", "a test-pile label changed after the test run WARNs (AC-G10, AC-V9)",
         lambda fx: fw(fx)["labels"].append(fx_new_label(a_test, "fail" if a_test in FX2_PASS else "pass",
                                                         _tt(14, 18))), None, None, 0,
         f"test-pile label of {a_test} changed after the test run test-01", None),
    ]


def fx_new_label(tid, label, at, set_name="set-03"):
    return {"trace_id": tid, "set": set_name, "failure_id": "F02", "label": label,
            "reason": f"The reply does not match the ticket for {tid}." if label == "fail" else "",
            "author": "human:ana", "at": at}


def fx_amend(tid, pile="training"):
    """An approved amendment of F02's split, adding `tid`, labeled after the split, to `pile`."""
    def mutate(fx):
        w = fw(fx)
        w["labels"].append(fx_new_label(tid, "pass", _tt(12, 11, 20)))
        why = "One more clear pass for the prompt's examples."
        w["split"]["amendments"] = [{"at": _t(12, 11, 30), "traces": [tid], "approved_by": "human:ana", "why": why}]
        w["split"]["extra_piles"] = [{"trace_id": tid, "set": "set-03", "pile": pile, "label_at_split": "pass",
                                      "added_by": "amendment-1"}]
        hist = frow(fx)["history"]
        i = next(n for n, h in enumerate(hist) if h["event"] == "piles_split")
        hist.insert(i + 1, L._h(_t(12, 11, 30), "piles_amended", "split", why=why))
    return mutate


_PILES_F02 = "eval/evidence/measure/F02/piles.csv"
_SPLIT_F02 = "eval/evidence/measure/F02/split.toml"


def _rows_of(text):
    return list(csv.DictReader(io.StringIO(text)))


def _csv_line(r):
    return f"{r['trace_id']},{r['set']},{r['pile']},{r['label_at_split']},{r['added_by']}\n"


def post_amend_dev(files):
    dev = next(r for r in _rows_of(files[_PILES_F02]) if r["pile"] == "development")
    files[_PILES_F02] += _csv_line(dict(dev, pile="training", added_by="amendment-1"))
    files[_SPLIT_F02] += (f'\n[[amendment]]\nat = 2026-12-12T11:30:00Z\ntraces = ["{dev["trace_id"]}"]\n'
                          'approved_by = "human:ana"\nwhy = "A clear case."\n')


def post_two_piles(files):
    tr = next(r for r in _rows_of(files[_PILES_F02]) if r["pile"] == "training")
    files[_PILES_F02] += _csv_line(dict(tr, pile="test"))


def post_example_in_dev(files):
    dev = next(r for r in _rows_of(files[_PILES_F02]) if r["pile"] == "development" and r["label_at_split"] == "pass")
    R = "eval/rubric-F02.md"
    files[R] = files[R].replace("```\n", f'\n[[example]]\ntrace = "{dev["trace_id"]}"\nset = "set-03"\n'
                                         'label = "pass"\nwhy = "Another clear pass."\n```\n', 1)


def _rewrite_piles(files, change):
    rows = _rows_of(files[_PILES_F02])
    change(rows)
    files[_PILES_F02] = L._csv(PILES_HEADER, rows)


def post_swap_piles(files):
    def change(rows):
        d = next(r for r in rows if r["pile"] == "development" and r["label_at_split"] == "pass")
        t = next(r for r in rows if r["pile"] == "test" and r["label_at_split"] == "pass")
        d["pile"], t["pile"] = "test", "development"
    _rewrite_piles(files, change)


def fx_resplit(state="split"):
    """F02 reopened (unfrozen, untuned, unsplit), two new labels, and a re-split of the piles."""
    def mutate(fx):
        w, row = fw(fx), frow(fx)
        earlier = w["split"]
        row["history"] += [L._h(_t(16, 10), "unfrozen", "tuned", why="The test showed a blind spot."),
                           L._h(_t(16, 11), "untuned", "split", why="Back to tuning."),
                           L._h(_t(16, 12), "unsplit", "labeled", why="More labels, then a new test pile.")]
        w["labels"] += [fx_new_label("run-47", "pass", _tt(16, 13)), fx_new_label("run-48", "fail", _tt(16, 14))]
        w["split"] = {"toml": {"failure": "F02", "training_share": 0.2, "approved_by": "human:ana",
                               "approved_at": _t(16, 15)},
                      "piles": "auto", "amendments": [], "labels_count": len(w["labels"]), "archives": [earlier]}
        w["check"], w["runs"] = None, {}
        if state == "split":
            row["history"].append(L._h(_t(16, 15), "piles_split", "split", why="The re-split looks right."))
        row["state"] = state
    return mutate


def post_resplit_moves_training(files):
    def change(rows):
        next(r for r in rows if r["pile"] == "training" and r["added_by"] == "split")["pile"] = "test"
    _rewrite_piles(files, change)


def post_resplit_keeps_test(files):
    spent = {r["trace_id"] for r in _rows_of(files["eval/evidence/measure/F02/split-1/piles.csv"]) if r["pile"] == "test"}

    def change(rows):
        next(r for r in rows if r["trace_id"] in spent)["pile"] = "test"
    _rewrite_piles(files, change)


def fx_label(n, **kw):
    """Change the n-th row (0-based) of F02's rubric labels."""
    return lambda fx: fw(fx)["labels"][n].update(kw)


def selftest_commands(tmp, case, run, record):
    """The core's command fixtures (eval_ledger.py measure ...): exact lines and refusals."""
    def lines_of(root, *argv):
        code, out, err = run(["measure", *argv, "--root", str(root)])
        return code, out + err

    # 2A-12: measure labels, on a judge fixture and a code fixture
    root = case(tmp, "measure labels judge")
    code, text = lines_of(root, "labels", "--failure", "F02")
    want = ["rubric labels for F02 (expert human:ana; check_kind judge)",
            "traces labeled: 20 of 37 included traces of approved sets "
            "(set-01: 0 of 6; set-02: 0 of 3; set-03: 20 of 22; set-04: 0 of 6)",
            "latest labels: 12 pass, 7 fail, 1 defer; labels changed: 1 (run-24)",
            "target for a judge: about 100 to 200 labels in all, with 30 to 50 real passes and 30 to 50 real "
            "fails in each of the development and test piles (handbook \"Labels and piles\")"]
    missing = [w for w in want if w not in text]
    record("measure", "labels: counts and the judge's target", code == 0 and not missing,
           f"exit {code}" + (f"; missing {missing[0][:90]!r}" if missing else ""))

    root = case(tmp, "measure labels code", fx_seq(fx_to_state("labeled"), fx_rubric(check_kind="code")))
    code, text = lines_of(root, "labels", "--failure", "F02")
    want = ["rubric labels for F02 (expert human:ana; check_kind code)",
            "target for a code check: 50 to 100 labels in all, enough to test the check against "
            "(handbook \"1. Know what you are scoring\"); 19 so far",
            "WARN  DR-6: a code check wants at least 50 pass or fail labels in all; there are 19"]
    missing = [w for w in want if w not in text]
    record("measure", "labels: the code check's target and its DR-6 WARN", code == 0 and not missing,
           f"exit {code}" + (f"; missing {missing[0][:90]!r}" if missing else ""))

    root = case(tmp, "measure labels refused", fx_label(5, author=L._FXM))
    code, text = lines_of(root, "labels", "--failure", "F02")
    ok = (code == 1 and "align/F02/rubric-labels.csv line 7 (run-26)" in text and "AC-Q2" in text
          and "latest labels" not in text and "traces labeled" not in text)
    record("measure", "labels: a model: row exits 1, names the row and prints no count (AC-Q2)", ok, f"exit {code}")

    # 2A-13: measure split, its known answer (computed apart from this code, from DR-6's words), and its refusals
    root = case(tmp, "measure split known answer", fx_known_split())
    code1, out1, _ = run(["measure", "split", "--failure", "F02", "--root", str(root)])
    code2, out2, _ = run(["measure", "split", "--failure", "F02", "--root", str(root)])
    want = [f"seed {KNOWN_SPLIT_SEED}", "training: 8 pass, 4 fail", "development: 16 pass, 8 fail",
            "test: 16 pass, 8 fail"]
    missing = [x for x in want if x not in out1]
    record("measure", "split: 40 passes, 20 fails and 2 examples give the known piles, the same twice (DR-6)",
           code1 == code2 == 0 and not missing and out1 == out2,
           f"exit {code1}" + (f"; missing {missing[0]!r}" if missing else "") + ("" if out1 == out2 else "; differs"))
    code, out, _ = run(["measure", "split", "--failure", "F02", "--csv", "--root", str(root)])
    record("measure", "split --csv prints piles.csv's rows exactly (AC-Q12)", code == 0 and out == known_piles_csv(),
           f"exit {code}" + ("" if out == known_piles_csv() else f"; got {out[:80]!r}"))
    root = case(tmp, "measure split changed labels", fx_seq(fx_known_split(), lambda fx: fw(fx)["labels"].append(
        fx_new_label("run-160", "fail", _tt(11, 9), set_name="set-05"))))
    code, out, _ = run(["measure", "split", "--failure", "F02", "--root", str(root)])
    record("measure", "split: a changed label file gives a different seed (DR-6)",
           code == 0 and "seed " in out and f"seed {KNOWN_SPLIT_SEED}" not in out, f"exit {code}")
    for name, mutate, argv, needle in (
            ("split: a row that is not labeled is refused", None, [], "is frozen"),
            ("split: an earlier split without --resplit is refused",
             fx_seq(fx_to_state("labeled"), lambda fx: fw(fx).update(split=fx2_base()["w2"]["F02"]["split"])), [],
             "--resplit"),
            ("split: --resplit with no earlier split is refused", fx_to_state("labeled"), ["--resplit"],
             "no earlier split"),
            ("split: a training share outside 0.10 to 0.20 is refused", fx_to_state("labeled"),
             ["--training-share", "0.3"], "0.10 to 0.20"),
            ("split: a training share for a code check is refused",
             fx_seq(fx_to_state("labeled"), fx_rubric(check_kind="code")), ["--training-share", "0.15"],
             "a code check's training share is 0")):
        root = case(tmp, "measure " + name, mutate)
        code, text = lines_of(root, "split", "--failure", "F02", *argv)
        record("measure", name, code == 1 and needle in text and "training:" not in text,
               f"exit {code}: {L._first_problem(text)}")

    root = case(tmp, "measure split resplit", fx_resplit_ready())
    earlier = {r["trace_id"]: r for r in _rows_of((root / _PILES_F02).read_text())}
    code, out, _ = run(["measure", "split", "--failure", "F02", "--resplit", "--csv", "--root", str(root)])
    new = {r["trace_id"]: r for r in _rows_of(out)} if code == 0 else {}
    bad = [t for t, r in earlier.items() if t not in new
           or (r["pile"] == "test" and (new[t]["pile"], new[t]["added_by"]) != ("development", "resplit-1"))
           or (r["pile"] != "test" and (new[t]["pile"], new[t]["added_by"]) != (r["pile"], r["added_by"]))]
    fresh = {t: r for t, r in new.items() if t not in earlier}
    test_now = {t for t, r in new.items() if r["pile"] == "test"}
    ok = (code == 0 and not bad and set(fresh) == {"run-47", "run-48"}
          and all(r["added_by"] == "resplit-1" for r in fresh.values()) and test_now <= set(fresh))
    record("measure", "split --resplit keeps every earlier pile, moves the spent test traces to development, and "
                      "splits only new traces (DR-6, AC-M15)", ok,
           f"exit {code}" + (f"; moved wrongly: {bad[:3]}" if bad else "") + f"; new {sorted(fresh)}")

    # 2A-14: the check id's known answers, computed by hand (printf and shasum) from §2.0's five lines
    def unit(group, name, fn):
        try:
            ok, detail = fn()
        except Exception as exc:  # a crash is a failed fixture, reported as such
            ok, detail = False, f"CRASH {type(exc).__name__}: {exc}"
        record(group, name, ok, detail)

    def known_ids():
        text, shows = b"## Task\nIs the booking right?\n{{TRACE}}\n", ["input.txt", "response.txt"]
        got = (check_id(text, "judge", shows, "judge-model-1", 1.0),
               check_id(text, "judge", shows, "judge-model-1", "unset"), check_id(text, "code", shows, "", ""))
        return got == ("005773151b8a", "c2ef1c2cf575", "47c039742eae"), f"got {got}"

    def the_words():
        got = words("Café, déjà\tvu!\nOK  ok")
        return got == ["Café,", "déjà", "vu!", "OK", "ok"], f"got {got}"

    folder = tmp / "shown-text-trace"
    folder.mkdir()
    (folder / "input.txt").write_text("Hello\n\n", encoding="utf-8")
    (folder / "data.json").write_text(json.dumps({"a": {"b": [1, "é"]}}), encoding="utf-8")

    def the_shown_text():
        got = shown_text(folder, ["input.txt", "data.json:a.b"], lambda p: None)
        return got == "--- input.txt ---\nHello\n--- data.json:a.b ---\n[\n  1,\n  \"é\"\n]\n", f"got {got!r}"

    def no_excluded():
        try:
            shown_text(folder, ["input.txt", "api.token"], lambda p: "*.token" if p.name.endswith(".token") else None)
        except ShownError:
            return True, "refused"
        return False, "read"

    selftest_runs(tmp, case, run, record, lines_of)
    selftest_correct(tmp, case, run, record, lines_of)

    # 2A-52.6: measure shown, the expert's view while labeling, built by the core's one shown-text function
    root = case(tmp, "measure shown")
    code, out, err = run(["measure", "shown", "--failure", "F02", "--trace", "run-23", "--root", str(root)])
    trace_folder = root / "runs" / "run-23"
    want = shown_text(trace_folder, ["input.txt", "response.txt"], lambda p: None)
    record("measure", "shown prints agent_under_test and the core's shown text, byte for byte, with no host tag (AC-A6)",
           code == 0 and want in out and "The fixture agent" in out and "verdict=" not in out
           and "PASS" not in out, f"exit {code}")
    code, out, err = run(["measure", "shown", "--failure", "F02", "--trace", "run-07", "--root", str(root)])
    record("measure", "shown refuses a trace that is not an included trace of an approved set (AC-A10)",
           code == 1 and "not an included trace" in out, f"exit {code}")

    unit("check id", "the check id equals the known answers computed by hand from spec §2.0's five lines", known_ids)
    unit("words", "the words: an NFC-normalized text split on whitespace, keeping case and punctuation", the_words)
    unit("shown text", "the shown text: each part headed by its entry, a file as text, a json.path value dumped",
         the_shown_text)
    unit("shown text", "the shown text never reads an excluded path (AC-T1)", no_excluded)


def selftest_runs(tmp, case, run, record, lines_of):
    """2A-15: measure plan's refusals, measure rates and measure stability, at compute time."""
    base = fx2_base()
    rows = fx_split_rows(base)
    dev = [(r["set"], r["trace_id"]) for r in rows if r["pile"] == "development"]
    test = [(r["set"], r["trace_id"]) for r in rows if r["pile"] == "test"]

    def expect(name, mutate, argv, code_want, needles, absent=()):
        root = case(tmp, "measure " + name, mutate)
        code, text = lines_of(root, *argv)
        missing = [n for n in needles if n not in text]
        present = [a for a in absent if a in text]
        record("measure", name, code == code_want and not missing and not present,
               f"exit {code}" + (f"; missing {missing[0][:80]!r}" if missing else "")
               + (f"; has {present[0][:60]!r}" if present else "") + ("" if code == code_want else
                                                                        f": {L._first_problem(text)}"))

    no_test_run = lambda fx: fw(fx)["runs"].pop("test-01")  # noqa: E731
    no_measured = lambda fx: fw(fx)["runs"].pop("meas-01")  # noqa: E731
    expect("plan: a dev run lists the development pile and states the calls and the cost (AC-M13)", None,
           ["plan", "--failure", "F02", "--purpose", "dev"], 0,
           [f"{dev[0][0]},{dev[0][1]}", f"calls: {len(dev)}", "judge_cost: about $0.01 per call"])
    expect("plan: a second test run of the frozen check is refused (AC-Q4)", None,
           ["plan", "--failure", "F02", "--purpose", "test"], 1, ["a second test run"], ["calls:"])
    expect("plan: a test run while the row is not frozen is refused (AC-Q4)", fx_seq(no_test_run, no_measured,
           lambda fx: frow(fx).update(state="tuned"), lambda fx: frow(fx)["history"].pop()),
           ["plan", "--failure", "F02", "--purpose", "test"], 1, ["is tuned"], ["calls:"])
    expect("plan: a test run under a check id that is not the frozen one is refused (AC-Q4)",
           fx_seq(no_test_run, fx_check(frozen_check="abcdefabcdef")), ["plan", "--failure", "F02", "--purpose",
                                                                       "test"], 1, ["frozen_check"], ["calls:"])
    expect("plan: a spent test pile is refused (AC-M15)",
           fx_seq(no_test_run, fx_run("test-00", purpose="test", at=_t(11, 12), check="aaaaaaaaaaaa")),
           ["plan", "--failure", "F02", "--purpose", "test"], 1, ["spent by check aaaaaaaaaaaa"], ["calls:"])
    expect("plan: the test pile, once, for the frozen check", no_test_run,
           ["plan", "--failure", "F02", "--purpose", "test"], 0, [f"{test[0][0]},{test[0][1]}", f"calls: {len(test)}"])
    expect("plan: a measured set holding a pile trace is refused (AC-M14)",
           fx_seq(no_measured, lambda fx: fx["sets"]["set-04"]["sample"].append(L._fx_srow(dev[0][1], 7))),
           ["plan", "--failure", "F02", "--purpose", "measured", "--set", "set-04"], 1,
           [f"{dev[0][1]} sits in the development pile"], ["calls:"])
    expect("plan: a measured run while the failure has no line is refused (AC-Q5)",
           fx_seq(no_measured, fx_check(line="", line_by="", line_at="", line_why="")),
           ["plan", "--failure", "F02", "--purpose", "measured", "--set", "set-04"], 1, ["no line"], ["calls:"])
    expect("plan: a second measured run on one set is refused (DR-9)", None,
           ["plan", "--failure", "F02", "--purpose", "measured", "--set", "set-04"], 1, ["one measured run"],
           ["calls:"])
    expect("plan: a stability run of a code check is refused (AC-Q13)", fx_code_check,
           ["plan", "--failure", "F02", "--purpose", "stability"], 1, ["a code check has no stability runs"],
           ["calls:"])
    expect("plan: a leak in the prompt refuses every run of the check (AC-Q3)",
           lambda fx: fw(fx)["check"].update(prompt_extra=first_eight(fx["traces"][dev[0][1]]["input.txt"])),
           ["plan", "--failure", "F02", "--purpose", "dev"], 1, [f"8 words of the development-pile trace {dev[0][1]}"],
           ["calls:"])
    # measure rates
    expect("rates: p of P and f of F on a development run, not reported as accuracy (AC-Q7, AC-M12)", None,
           ["rates", "--failure", "F02", "--run", "dev-01"], 0,
           ["pass-catch rate (TPR): 5 of 5 = 1.00", "fail-catch rate (TNR): 3 of 3 = 1.00",
            "development rates, for tuning: not the check's accuracy"])
    miss = next(t for _, t in dev if t in FX2_FAIL)
    expect("rates: a missing verdict counts as a miss and is listed (AC-Q7)",
           fx_run("dev-01", verdicts={**{t: ("pass" if t in FX2_PASS else "fail") for _, t in dev}, miss: ""}),
           ["rates", "--failure", "F02", "--run", "dev-01"], 0,
           ["fail-catch rate (TNR): 2 of 3 = 0.67", f"no parseable verdict, counted as a miss: 1 ({miss})"])
    expect("rates: an empty side prints no rate (AC-Q7)",
           fx_run("dev-02", traces=[x for x in dev if x[1] in FX2_FAIL], at=_t(12, 17)),
           ["rates", "--failure", "F02", "--run", "dev-02"], 0, ["no rate: no real passes in this run"])
    expect("rates: the test run's two rates are the check's accuracy (AC-M12)", None,
           ["rates", "--failure", "F02", "--run", "test-01"], 0, ["test rates: the check's accuracy"])
    expect("rates: a development run holding a test trace is refused (AC-Q4)", fx_run("dev-01", traces=dev + [test[0]]),
           ["rates", "--failure", "F02", "--run", "dev-01"], 1, ["is in the dev run dev-01"], ["pass-catch"])
    expect("rates: a run reporting another temperature is refused (AC-M6)",
           fx_run("dev-01", toml={"temperature": 0.7}), ["rates", "--failure", "F02", "--run", "dev-01"], 1,
           ["reports temperature 0.7"], ["pass-catch"])
    # measure stability
    flip = next(t for _, t in dev if t in FX2_PASS)
    expect("stability: three runs with no flip", None, ["stability", "--failure", "F02"], 0,
           ["flips: 0 of 8 development-pile traces"])
    expect("stability: a flip is listed with its verdicts (AC-Q13, AC-M9)",
           fx_run("stab-02", verdicts={**{t: ("pass" if t in FX2_PASS else "fail") for _, t in dev}, flip: "fail"}),
           ["stability", "--failure", "F02"], 0,
           [f"{flip}: stab-01 pass, stab-02 fail, stab-03 pass", "flips: 1 of 8"])
    expect("stability: two runs are refused (AC-Q13)", lambda fx: fw(fx)["runs"].pop("stab-03"),
           ["stability", "--failure", "F02"], 1, ["3 to 5 stability runs"], ["flips:"])
    expect("stability: six runs are refused (AC-Q13)",
           fx_seq(*(fx_run(f"stab-0{n}", purpose="stability", at=_t(12, 16 + n)) for n in (4, 5, 6))),
           ["stability", "--failure", "F02"], 1, ["3 to 5 stability runs"], ["flips:"])
    expect("stability: runs under mixed check ids are refused (AC-Q13)",
           fx_run("stab-04", purpose="stability", at=_t(12, 17), check="abcdefabcdef"),
           ["stability", "--failure", "F02", "--run", "stab-01", "--run", "stab-02", "--run",
            "stab-04"], 1, ["different check ids"], ["flips:"])
    expect("stability: runs whose trace lists differ are refused (AC-Q13)", fx_run("stab-02", traces=dev[:-1]),
           ["stability", "--failure", "F02"], 1, ["trace lists differ"], ["flips:"])
    expect("stability: runs at temperature 0 are refused (AC-Q13)",
           fx_seq(*(fx_run(n, toml={"temperature": 0.0}) for n in ("stab-01", "stab-02", "stab-03"))),
           ["stability", "--failure", "F02"], 1, ["temperature 0"], ["flips:"])
    expect("stability: an unset temperature WARNs (AC-Q13)", fx_subagents,
           ["stability", "--failure", "F02"], 0, ["WARN  the stability runs' temperature is unset"])


def fx_known_correct(per=50, passed=45, failed=40, raw=760, measured=1000):
    """AC-Q11: the chapter's thought experiment. A test pile of `per` real passes (`passed` passed) and `per` real
    fails (`failed` failed); a measured run of `raw` passes in `measured`."""
    def mutate(fx):
        w = fw(fx)
        test = [f"t-{i:04d}" for i in range(1, 2 * per + 1)]
        meas = [f"m-{i:04d}" for i in range(1, measured + 1)]
        for name, traces in (("set-k", test), ("set-m", meas)):
            fx["sets"][name] = {
                "toml": {"set": name, "created_at": L._D(2026, 12, 9), "seed": 9, "approved_by": "human:ana",
                         "pin": {"agent": "cursor", "model": "m-1", "version": "111111111111"}},
                "sample": [L._fx_srow(t, n) for n, t in enumerate(traces, 1)], "notes": [], "labels": [],
                "rounds_md": None}
        rows = fx2_label_rows()[:2]
        rows += [{"trace_id": t, "set": "set-k", "failure_id": "F02", "label": "pass" if n < per else "fail",
                  "reason": "" if n < per else f"Wrong booking in {t}.", "author": "human:ana", "at": _tt(10, 12)}
                 for n, t in enumerate(test)]
        w["labels"] = rows
        piles = [{"trace_id": t, "set": "set-03", "pile": "training", "label_at_split": label, "added_by": "split"}
                 for t, label in (("run-21", "pass"), ("run-22", "fail"))]
        piles += [{"trace_id": t, "set": "set-k", "pile": "test", "label_at_split": "pass" if n < per else "fail",
                   "added_by": "split"} for n, t in enumerate(test)]
        w["split"].update(piles=piles, labels_count=None)
        verdicts = {}
        for n, t in enumerate(test):
            if n < per:
                verdicts[t] = "pass" if n < passed else "fail"
            else:
                verdicts[t] = "fail" if n - per < failed else "pass"
        w["runs"] = {
            "test-01": {"purpose": "test", "at": _t(14, 11), "verdicts": verdicts,
                        "traces": [("set-k", t) for t in test]},
            "meas-01": {"purpose": "measured", "at": _t(15, 10), "set": "set-m",
                        "verdicts": {t: "pass" if n < raw else "fail" for n, t in enumerate(meas)},
                        "traces": [("set-m", t) for t in meas]},
        }
    return mutate


def fx_test_verdicts(passes_passed, fails_failed):
    """test-01's verdicts on the base's test pile (5 real passes, 3 real fails): this many right of each."""
    def mutate(fx):
        rows = fx_split_rows(fx)
        test = [r["trace_id"] for r in rows if r["pile"] == "test"]
        v, np_, nf = {}, 0, 0
        for t in test:
            if t in FX2_PASS:
                v[t] = "pass" if np_ < passes_passed else "fail"
                np_ += 1
            else:
                v[t] = "fail" if nf < fails_failed else "pass"
                nf += 1
        fw(fx)["runs"]["test-01"]["verdicts"] = v
    return mutate


def selftest_correct(tmp, case, run, record, lines_of):
    """2A-16: measure correct: the known answers, the refusals and the reading (AC-Q5 to AC-Q11, DR-8)."""
    def expect(name, mutate, needles, code_want=0, absent=()):
        root = case(tmp, "measure correct " + name, mutate)
        code, text = lines_of(root, "correct", "--failure", "F02", "--run", "meas-01")
        missing = [n for n in needles if n not in text]
        present = [a for a in absent if a in text]
        record("measure", "correct: " + name, code == code_want and not missing and not present,
               f"exit {code}" + (f"; missing {missing[0][:90]!r}" if missing else "")
               + (f"; has {present[0][:60]!r}" if present else ""))
        return root, text

    def range_of(text):
        mm = re.search(r"corrected rate with a 95% bootstrap range[^:]*: (\d\.\d{4}) \((\d\.\d{4}) to (\d\.\d{4})\)",
                       text)
        return tuple(float(x) for x in mm.groups()) if mm else None

    root, text = expect("the chapter's thought experiment: TPR 0.90, TNR 0.80, corrected 0.8000 (AC-Q11)",
                        fx_known_correct(), ["TPR 45 of 50 = 0.90", "TNR 40 of 50 = 0.80",
                                             "raw 760 of 1000 = 0.7600"])
    got = range_of(text)
    _, again = lines_of(root, "correct", "--failure", "F02", "--run", "meas-01")
    ok = got is not None and got[0] == 0.8 and abs(got[1] - 0.7091) <= 0.01 and abs(got[2] - 0.9188) <= 0.01
    record("measure", "correct: the range is within 0.01 of the probe's (0.7091, 0.9188), the same on a second run "
                      "(AC-Q11)", ok and again == text, f"got {got}" + ("" if again == text else "; differs"))
    root = case(tmp, "measure correct doubled", fx_known_correct(per=100, passed=90, failed=80))
    _, text = lines_of(root, "correct", "--failure", "F02", "--run", "meas-01")
    got = range_of(text)
    ok = got is not None and got[0] == 0.8 and abs(got[1] - 0.7337) <= 0.01 and abs(got[2] - 0.8797) <= 0.01
    record("measure", "correct: with the test pile doubled, the range is within 0.01 of (0.7337, 0.8797) (AC-Q11)",
           ok, f"got {got}")
    expect("a coin flip prints no corrected rate (AC-Q6)", fx_test_verdicts(3, 1), ["no better than a coin flip",
           "do not correct, fix the check"], 1, ["corrected rate with"])
    expect("a line written after the first measured run is refused (AC-Q5)", fx_check(line_at=_t(15, 11)),
           ["is not earlier than the first measured run"], 1, ["corrected rate with"])
    expect("a measured run while the failure has no line is refused (AC-Q5)",
           fx_check(line="", line_by="", line_at="", line_why=""), ["has no line"], 1, ["corrected rate with"])
    expect("both test rates below 0.7 withhold the reading (AC-Q10)", fx_test_verdicts(3, 2),
           ["unreliable: improve the check before drawing conclusions", "corrected rate with"], 0,
           ["acceptable:"])
    expect("the reading against the line, with the label for this one check (AC-Q10)", None,
           ["acceptable", "for this one check", "there is no single number for the whole agent"])
    expect("unparseable answers are left out of m and listed (AC-Q8)",
           fx_run("meas-01", verdicts={"run-41": "pass", "run-42": "pass", "run-43": "", "run-44": "pass",
                                       "run-45": "pass", "run-46": "fail"}),
           ["raw 4 of 5 = 0.8000", "no parseable verdict, left out of m: 1 (run-43)"])
    expect("groups print with the pinned group first (AC-Q8, DR-3)",
           lambda fx: [r.update(version="", version_status="uncertain", group="cursor|m-1|uncertain")
                       for r in fx["sets"]["set-04"]["sample"][:2]],
           ["group cursor|m-1|111111111111 (pinned): raw 2 of 4", "group cursor|m-1|uncertain: raw 2 of 2"])
    a_test = next(r["trace_id"] for r in fx_split_rows(fx2_base()) if r["pile"] == "test")
    root, text = expect("a test-pile label changed after the test run leaves the rates and is listed (AC-Q7, AC-G10)",
                        lambda fx: fw(fx)["labels"].append(fx_new_label(a_test, "fail" if a_test in FX2_PASS else "pass",
                                                                        _tt(14, 18))),
                        ["TPR 5 of 5 = 1.00", "TNR 3 of 3 = 1.00", f"test-pile labels changed since the test run: {a_test}"])
    root = case(tmp, "measure correct on a dev run", None)
    code, text = lines_of(root, "correct", "--failure", "F02", "--run", "dev-01")
    record("measure", "correct: a run that is not a measured run is refused", code == 1 and "measured run" in text,
           f"exit {code}")


def selftest_read_only(tmp, case, run, record):
    """2A-19, AC-V12: check, plain report and every measure subcommand write nothing."""
    root = case(tmp, "read only wave 2a")
    labeled = case(tmp, "read only wave 2a labeled", fx_resplit_ready())
    snap = L._snapshot(root), L._snapshot(labeled)
    for argv in (["check"], ["report"], ["report", "--set", "set-03"],
                 ["measure", "labels", "--failure", "F02"], ["measure", "plan", "--failure", "F02", "--purpose", "dev"],
                 ["measure", "plan", "--failure", "F02", "--purpose", "test"],
                 ["measure", "rates", "--failure", "F02", "--run", "dev-01"],
                 ["measure", "rates", "--failure", "F02", "--run", "test-01"],
                 ["measure", "stability", "--failure", "F02"],
                 ["measure", "correct", "--failure", "F02", "--run", "meas-01"]):
        run([*argv, "--root", str(root)])
    for argv in (["measure", "split", "--failure", "F02", "--resplit"],
                 ["measure", "split", "--failure", "F02", "--resplit", "--csv"], ["check"], ["report"]):
        run([*argv, "--root", str(labeled)])
    record("read-only", "check, report without --write, and every measure subcommand write nothing (AC-V12)",
           (L._snapshot(root), L._snapshot(labeled)) == snap, "trees unchanged")


def selftest_report(tmp, case, wave1_case, run, record):
    """2A-17: report's wave-2a lines and the checks table (AC-V10, AC-G10, AC-R13)."""
    root = case(tmp, "report wave 2a")
    code, out, _ = run(["report", "--root", str(root)])
    want = ["wave-2a rows, from the files only:", "F02 (frozen; check_kind judge; expert human:ana)",
            "  rubric labels: 12 pass, 7 fail, 1 defer; labels changed: 1",
            "  piles: training 2 pass, 1 fail; development 5 pass, 3 fail; test 5 pass, 3 fail",
            "latest development run dev-01: TPR 5 of 5 = 1.00, TNR 3 of 3 = 1.00",
            "stability: 3 runs, 0 flips", "test run test-01: TPR 5 of 5 = 1.00, TNR 3 of 3 = 1.00",
            "correct for F02, measured run meas-01 on set-04"]
    missing = [w for w in want if w not in out]
    record("report", "report prints each wave-2a row's labels, piles, check ids and measured runs (AC-V10)",
           code == 0 and not missing, f"exit {code}" + (f"; missing {missing[0][:80]!r}" if missing else ""))
    ledger = root / "eval" / "failure-list.md"
    text = ledger.read_text(encoding="utf-8")
    inner = text.split(L.MARK_BEGIN)[1].split(L.MARK_END)[0]
    head = ("| id | kind | check id | test TPR | test TNR | measured set | group | raw rate | corrected rate | range | "
            "line | reading |")
    row = "| F02 | judge | "
    record("report", "--write adds the checks table while a row is in a wave-2a state (AC-V10)",
           head in inner and row in inner and "| set-04 | cursor\\|m-1\\|111111111111 (pinned) | 0.67 | 0.67 | " in inner,
           "table present" if head in inner else "no checks table")
    first = ledger.read_bytes()
    code, _, _ = run(["report", "--write", "--root", str(root)])
    record("report", "a second --write changes nothing (AC-V10)", code == 0 and ledger.read_bytes() == first,
           f"exit {code}")
    root = case(tmp, "report wave 2a write markers", refresh=False)
    ledger = root / "eval" / "failure-list.md"
    before = ledger.read_bytes().decode()
    code, _, _ = run(["report", "--write", "--root", str(root)])
    after = ledger.read_bytes().decode()
    outside = lambda t: (t.split(L.MARK_BEGIN)[0], t.split(L.MARK_END)[-1])  # noqa: E731
    record("report", "--write replaces only the marked block in a schema-2 ledger", code == 0 and before != after
           and outside(before) == outside(after), f"exit {code}")
    a_test = next(r["trace_id"] for r in fx_split_rows(fx2_base()) if r["pile"] == "test")
    root = case(tmp, "report changed label", lambda fx: fw(fx)["labels"].append(
        fx_new_label(a_test, "fail" if a_test in FX2_PASS else "pass", _tt(14, 18))))
    code, out, _ = run(["report", "--root", str(root)])
    record("report", "report lists a test-pile label changed after the test run beside its rates (AC-G10)",
           code == 0 and f"test-pile labels changed since: {a_test}" in out, f"exit {code}")
    root = wave1_case(tmp, "report schema 1 block")
    inner = (root / "eval" / "failure-list.md").read_text(encoding="utf-8").split(L.MARK_BEGIN)[1].split(L.MARK_END)[0]
    ok = (inner.startswith("\nGenerated by eval_ledger.py report --write from set-02, round 1. Do not edit by hand.\n")
          and "| kind |" not in inner and inner.endswith(" |\n"))
    record("report", "a ledger with no wave-2a row keeps wave 1's generated block: no checks table (AC-V10)", ok,
           "no checks table" if "| kind |" not in inner else "has a checks table")


KNOWN_SPLIT_SEED = 1497440708
KNOWN_TRAINING = ("run-101 run-110 run-114 run-115 run-118 run-120 run-125 run-132 run-141 run-148 run-149 "
                  "run-156").split()
KNOWN_TEST = ("run-102 run-104 run-106 run-113 run-117 run-122 run-123 run-124 run-129 run-130 run-131 run-133 "
              "run-135 run-136 run-137 run-140 run-144 run-147 run-150 run-151 run-153 run-154 run-157 "
              "run-159").split()


def known_label_rows():
    """The 2A-13 known-answer labels: 40 passes and 20 fails in set-05, the two examples first."""
    def at(n):
        return f"2026-12-10T{10 + n // 60:02d}:{n % 60:02d}:00Z"
    rows = [{"trace_id": "run-101", "set": "set-05", "failure_id": "F02", "label": "pass",
             "reason": "Matches the ticket.", "author": "human:ana", "at": at(0)},
            {"trace_id": "run-141", "set": "set-05", "failure_id": "F02", "label": "fail",
             "reason": "Books the wrong day.", "author": "human:ana", "at": at(0)}]
    k = 1
    for i in range(102, 161):
        if i == 141:
            continue
        label = "pass" if i <= 140 else "fail"
        rows.append({"trace_id": f"run-{i}", "set": "set-05", "failure_id": "F02", "label": label,
                     "reason": f"Wrong booking in run-{i}." if label == "fail" else "", "author": "human:ana",
                     "at": at(k)})
        k += 1
    return rows


def known_piles_csv():
    rows = []
    for pile, ids in (("training", KNOWN_TRAINING),
                      ("development", [f"run-{i}" for i in range(101, 161)
                                       if f"run-{i}" not in KNOWN_TRAINING and f"run-{i}" not in KNOWN_TEST]),
                      ("test", KNOWN_TEST)):
        for t in sorted(ids):
            rows.append({"trace_id": t, "set": "set-05", "pile": pile,
                         "label_at_split": "pass" if int(t[4:]) <= 140 else "fail", "added_by": "split"})
    return L._csv(PILES_HEADER, rows)


def fx_known_split():
    def mutate(fx):
        fx_to_state("labeled")(fx)
        s5 = [f"run-{i}" for i in range(101, 161)]
        fx["sets"]["set-05"] = {
            "toml": {"set": "set-05", "created_at": L._D(2026, 12, 9), "seed": 5, "approved_by": "human:ana",
                     "pin": {"agent": "cursor", "model": "m-1", "version": "111111111111"}},
            "sample": [L._fx_srow(t, n) for n, t in enumerate(s5, 1)], "notes": [], "labels": [], "rounds_md": None}
        w = fw(fx)
        w["labels"] = known_label_rows()
        w["rubric"]["example"] = [{"trace": "run-101", "set": "set-05", "label": "pass", "why": "Matches the ticket."},
                                  {"trace": "run-141", "set": "set-05", "label": "fail", "why": "Books the wrong day."}]
    return mutate


def fx_resplit_ready():
    """F02 back at labeled (unfrozen, untuned, unsplit), the earlier split still current, two new labels."""
    def mutate(fx):
        w, row = fw(fx), frow(fx)
        row["history"] += [L._h(_t(16, 10), "unfrozen", "tuned", why="The test showed a blind spot."),
                           L._h(_t(16, 11), "untuned", "split", why="Back to tuning."),
                           L._h(_t(16, 12), "unsplit", "labeled", why="More labels, then a new test pile.")]
        row["state"] = "labeled"
        w["labels"] += [fx_new_label("run-47", "pass", _tt(16, 13)), fx_new_label("run-48", "fail", _tt(16, 14))]
        w["check"], w["runs"] = None, {}
    return mutate


def fx2_render_run(fx, fid, w, name, run, piles, cid):
    base = f"eval/evidence/measure/{fid}/runs/{name}/"
    purpose = run["purpose"]
    ck = (w.get("check") or {}).get("toml", {})
    if "traces" in run:
        traces = run["traces"]
    elif purpose in ("dev", "stability"):
        traces = [(p["set"], p["trace_id"]) for p in piles if p["pile"] == "development"]
    elif purpose == "test":
        traces = [(p["set"], p["trace_id"]) for p in piles if p["pile"] == "test"]
    else:
        s = fx["sets"][run["set"]]
        traces = [(run["set"], r["trace_id"]) for r in s["sample"] if r["included"] == "1"]
    latest = {}  # "right" verdicts follow each label as it stood when the run started
    for r in w.get("labels") or []:
        if utc(r["at"]) is None or utc(r["at"]) < run["at"]:
            latest[r["trace_id"]] = r["label"]
    verdicts = []
    for set_name, tid in traces:
        v = run["verdicts"]
        verdict = latest.get(tid, "pass") if v == "right" else v.get(tid, "")
        verdicts.append({"trace_id": tid, "set": set_name, "verdict": verdict,
                         "reasoning": f"Fixture reasoning for {tid}."})
    kind = ck.get("kind", "judge")
    toml = {"run": name, "purpose": purpose, "check": run.get("check", cid or ""), "kind": kind,
            "judge_model": run.get("judge_model", ck.get("judge_model", "") if kind == "judge" else ""),
            "temperature": run.get("temperature", ck.get("temperature", "") if kind == "judge" else ""),
            "route": run.get("route", fx["binding"]["binding"].get("judge_runner") if kind == "judge" else "code"),
            "isolation": run.get("isolation", ""),
            "measured_set": run.get("set", "") if purpose == "measured" else "",
            "started_at": run["at"], "collected_at": run["at"] + dt.timedelta(minutes=20),
            "author": (f"model:{ck.get('judge_model', '')}" if kind == "judge" else f"code:{cid}")}
    toml.update(run.get("toml", {}))
    files = {base + "run.toml": L._toml(toml),
             base + "verdicts.csv": L._csv(VERDICTS_HEADER, verdicts)}
    if kind == "judge":
        for set_name, tid in traces:
            files[base + f"prompts/{tid}.txt"] = f"(rendered prompt for {tid})\n"
            files[base + f"answers/{tid}.json"] = json.dumps({"trace_id": tid, "model": toml["judge_model"],
                                                              "temperature": toml["temperature"], "raw": "{}"})
    return files
