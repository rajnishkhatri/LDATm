#!/usr/bin/env python3
"""The locator memory (AC-AS9): the kept locks of an app's sealed runs, and the rows a reviewer rejected.

One append-only file per app, `<subjects_root>/locator-memory/<app id>.jsonl`, outside every run folder
and outside Git. This module reads hits for one word (AC-AS9.2) and appends one line (AC-AS9.3, AC-AS9.6).
It decides no rank: a hit only names the candidate to try first, and `author_walk`'s `memory_first` and
`memory_rejected` rows do the refusing. It never holds a field's value or typed text (AC-AS9.4(c)).
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import fcntl
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from schema_check import _looks_secret

STORE = "locator-memory"
FRAGILE_RUNG = "offset+under-tap"  # spec §2: the rung that finds an item only by its position
STATUSES = ("kept", "rejected")
# AC-AS9.5(b): a probe is evidence only, and a `shown` lock names no single row.
WRITTEN_SOURCES = ("trial", "person")
BARRED_SOURCES = ("probe", "shown")
# AC-AS9.3(a): one line's keys, in the order they are written.
LINE_KEYS = (
    "app_id", "platform", "build", "word", "row_identity", "source", "confidence", "from_memory",
    "run_id", "seal_manifest_sha256", "status", "locked_at",
)
_APP_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# A file name holds 255 bytes, and the longest name made from an app id is its lock file's.
_APP_ID_MAX = 255 - len(".jsonl.lock")


def _norm(text) -> str:
    """C2's normalisation and nothing more: casefold, then collapse whitespace (spec §2)."""
    return " ".join(text.casefold().split()) if isinstance(text, str) else ""


def _when(stamp) -> float:
    """A `locked_at` as a time. One that cannot be read sorts as the oldest."""
    try:
        moment = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return float("-inf")
    return moment.timestamp() if moment.tzinfo is not None else float("-inf")


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def _line_reason(line) -> str | None:
    """Why a line is not one of AC-AS9.3(a)'s, or None."""
    if not isinstance(line, dict) or set(line) != set(LINE_KEYS):
        return "shape: keys"
    if line["source"] in BARRED_SOURCES:
        return f"barred: {line['source']}"
    if store_path("", line["app_id"]) is None:
        return "shape: app_id"
    for key in ("platform", "word", "run_id"):
        if not isinstance(line[key], str) or line[key].strip() == "":
            return f"shape: {key}"
    if line["word"] != _norm(line["word"]):
        return "shape: word"
    if identity_of(line["row_identity"]) is None or len(line["row_identity"]) != 3:
        return "shape: row_identity"
    if line["source"] not in WRITTEN_SOURCES:
        return "shape: source"
    if line["status"] not in STATUSES:
        return "shape: status"
    # AC-AS9.6(a): a rejected run has no seal, so its seal field is null; a kept line names its seal.
    sealed = isinstance(line["seal_manifest_sha256"], str) and line["seal_manifest_sha256"] != ""
    if sealed != (line["status"] == "kept") or not (sealed or line["seal_manifest_sha256"] is None):
        return "shape: seal_manifest_sha256"
    if _when(line["locked_at"]) == float("-inf"):
        return "shape: locked_at"
    if line["build"] is not None and not isinstance(line["build"], dict):
        return "shape: build"
    confidence = line["confidence"]
    if confidence is not None and (isinstance(confidence, bool) or not isinstance(confidence, (int, float))):
        return "shape: confidence"
    if not isinstance(line["from_memory"], bool):
        return "shape: from_memory"
    return None


def identity_of(value) -> tuple | None:
    """A row identity: element type, name and label. A row with an empty name and an empty label has none."""
    if not isinstance(value, (list, tuple)) or len(value) < 3:
        return None
    kind, name, label = value[0], value[1], value[2]
    if not isinstance(kind, str) or any(item is not None and not isinstance(item, str) for item in (name, label)):
        return None
    if not name and not label:
        return None
    return (kind, name or "", label or "")


def store_path(subjects_root, app_id) -> Path | None:
    """The app's memory file, or None when the app id cannot name a file."""
    if not isinstance(app_id, str) or not _APP_ID.fullmatch(app_id) or ".." in app_id or len(app_id) > _APP_ID_MAX:
        return None
    return Path(subjects_root) / STORE / f"{app_id}.jsonl"


def read_records(subjects_root, app_id) -> list[dict] | None:
    """Every line of the app's file that parses, in file order. None when the store is missing or
    unreadable (AC-AS9.1(a)). A store with no file for this app has no record."""
    path = store_path(subjects_root, app_id)
    if path is None:
        return None
    try:
        # A folder that cannot be read raises here. is_dir and exists may call its files missing instead.
        if path.name not in os.listdir(path.parent):
            return []
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    records = []
    for raw in text.splitlines():
        try:
            record = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict):
            records.append(record)
    return records


def hits_in(records, platform, word, candidates) -> dict:
    """AC-AS9.2 over records already read. See `read_hits`."""
    want = _norm(word)
    newest: dict = {}
    for order, record in enumerate(records or []):
        if record.get("platform") != platform or _norm(record.get("word")) != want or record.get("status") not in STATUSES:
            continue
        identity = identity_of(record.get("row_identity"))
        if identity is None:
            continue
        age = (_when(record.get("locked_at")), order)
        if identity not in newest or age >= newest[identity][0]:
            newest[identity] = (age, record)
    shown: dict = {}
    for candidate in candidates or []:
        if isinstance(candidate, dict):
            shown.setdefault(identity_of(candidate.get("row_identity")), []).append(candidate)
    hits, rejected = [], []
    for identity, group in shown.items():
        # (b) no identity; (c) two candidates share it, so the record cannot say which one it means.
        if identity is None or len(group) != 1 or identity not in newest:
            continue
        age, record = newest[identity]
        found = (age, {"candidate_id": group[0].get("candidate_id"), "record": record})
        if record["status"] == "rejected":
            rejected.append(found)
        elif group[0].get("strongest_unique") not in (None, FRAGILE_RUNG):
            # (a), (f), AC-AS2.12(a): only a tappable candidate whose unique rung is not the fragile one.
            hits.append(found)
    hit = max(hits, key=lambda item: item[0])[1] if hits else None
    return {"unavailable": False, "hit": hit,
            "rejected": [item for _age, item in sorted(rejected, key=lambda entry: entry[0], reverse=True)]}


def read_hits(subjects_root, app_id, platform, word, candidates) -> dict:
    """AC-AS9.2: the memory's hit for one word on one screen, and the candidates it holds as rejected.

    `candidates` are the word's candidates on the observe: `{candidate_id, row_identity, strongest_unique}`.
    Returns `{"unavailable", "hit", "rejected"}`. `hit` is None or `{candidate_id, record}`; `rejected` is a
    list of the same, newest first. For one word and row the newest record by `locked_at` decides.
    """
    records = read_records(subjects_root, app_id)
    if records is None:
        return {"unavailable": True, "hit": None, "rejected": []}
    return hits_in(records, platform, word, candidates)


def lock_line(lock, *, app_id, platform, build, run_id, seal_manifest_sha256, status) -> tuple[dict | None, str | None]:
    """One memory line for a lock, or `(None, why)` when AC-AS9.5(b) bars it: a probe or `shown` lock, a lock
    whose step is on the fragile rung, or a row with no identity.

    `lock` holds `word`, `row_identity`, `source`, `confidence`, `from_memory`, `locked_at` and `rung`.
    """
    source = lock.get("source") if isinstance(lock, dict) else None
    if source in BARRED_SOURCES:
        return None, f"barred: {source}"
    if lock.get("rung") == FRAGILE_RUNG:
        return None, "barred: fragile"
    identity = identity_of(lock.get("row_identity"))
    if identity is None:
        return None, "barred: no_identity"
    return {
        "app_id": app_id, "platform": platform, "build": build, "word": _norm(lock.get("word")),
        "row_identity": list(identity), "source": source, "confidence": lock.get("confidence"),
        "from_memory": lock.get("from_memory") is True, "run_id": run_id,
        "seal_manifest_sha256": seal_manifest_sha256, "status": status, "locked_at": lock.get("locked_at"),
    }, None


def append(subjects_root, line, *, is_secret=None) -> str | None:
    """AC-AS9.3(b), (d): append one line, whole, under an exclusive lock file, and flush it. None when written.

    Otherwise the reason, and nothing is written: `shape: <key>`, `barred: <source>` (AC-AS9.5(b)), `secret`
    (AC-AS9.4: a string that looks secret by schema_check's rule, or that `is_secret` names), or
    `unwritable: <error>` (AC-AS9.1(b)). No line is ever edited or removed.
    """
    reason = _line_reason(line)
    if reason:
        return reason
    if any(_looks_secret(text) or (is_secret is not None and is_secret(text)) for text in _strings(line)):
        return "secret"
    path = store_path(subjects_root, line["app_id"])
    data = (json.dumps({key: line[key] for key in LINE_KEYS}) + "\n").encode("utf-8")
    try:
        # The store folder is made here; the subjects root is not, so a wrong root writes nothing.
        path.parent.mkdir(exist_ok=True)
        lock = os.open(str(path) + ".lock", os.O_CREAT | os.O_RDWR, 0o644)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX)
            handle = os.open(str(path), os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o644)
            try:
                size = os.fstat(handle).st_size
                if size and os.pread(handle, 1, size - 1) != b"\n":
                    # A writer died mid-line. Its stub stays; this line starts on a line of its own.
                    data = b"\n" + data
                written = 0
                while written < len(data):
                    written += os.write(handle, data[written:])
                os.fsync(handle)
            finally:
                os.close(handle)
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            os.close(lock)
    except OSError as exc:
        return f"unwritable: {type(exc).__name__}"
    return None


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw[:1] == ["selftest"]:
        return selftest()
    print(json.dumps({"refused": "usage: author_memory.py selftest"}))
    return 2


def _expect(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


_APP = "example.fixture.app"
_BUILD = {"version": "1.0", "build_number": "1", "tree_sha256": "a" * 64}
_PAY_A = ["XCUIElementTypeButton", "payNow", "Pay"]
_PAY_B = ["XCUIElementTypeButton", "payLater", "Pay"]


def _line(**over) -> dict:
    """A synthetic memory line. Nothing here is copied from a run."""
    line = {
        "app_id": _APP, "platform": "ios", "build": dict(_BUILD), "word": "pay", "row_identity": list(_PAY_A),
        "source": "trial", "confidence": 0.8, "from_memory": False, "run_id": "run-0001",
        "seal_manifest_sha256": "b" * 64, "status": "kept", "locked_at": "2026-12-01T10:00:00+00:00",
    }
    line.update(over)
    return line


def _rejected(**over) -> dict:
    return _line(status="rejected", seal_manifest_sha256=None, **over)


def _cand(cid: str, identity, rung="id") -> dict:
    return {"candidate_id": cid, "row_identity": list(identity), "strongest_unique": rung}


def _store(root: Path, *lines, app: str = _APP, tail: str = "") -> Path:
    folder = root / STORE
    folder.mkdir(exist_ok=True)
    path = folder / f"{app}.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in lines) + tail, encoding="utf-8")
    return path


def _selftest_unavailable() -> None:
    """AC-AS9.1(a): a missing or unreadable store is `unavailable` and names no hit."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        both = [_cand("c1", _PAY_A), _cand("c2", _PAY_B)]
        got = read_hits(root, _APP, "ios", "Pay", both)
        _expect(got == {"unavailable": True, "hit": None, "rejected": []},
                f"AC-AS9.1(a): a missing store is unavailable and names no hit, got {got}")
        (root / STORE).mkdir()
        got = read_hits(root, _APP, "ios", "Pay", both)
        _expect(got == {"unavailable": False, "hit": None, "rejected": []},
                f"a store with no file for this app has no hit and is not unavailable, got {got}")
        (root / STORE / f"{_APP}.jsonl").mkdir()
        got = read_hits(root, _APP, "ios", "Pay", both)
        _expect(got["unavailable"] is True and got["hit"] is None,
                f"AC-AS9.1(a): an unreadable file is unavailable and names no hit, got {got}")
        for bad in ("", "../escape", "a/b", None, ".hidden"):
            _expect(store_path(root, bad) is None and read_hits(root, bad, "ios", "Pay", both)["unavailable"] is True,
                    f"an app id that cannot name a file ({bad!r}) reads as unavailable")
        # F37: a name no file system takes, and a store folder or a root this process may not read.
        for long in ("a" * 300, "a" * 250):
            _expect(read_hits(root, long, "ios", "Pay", both)["unavailable"] is True and append(root, _line(app_id=long)) == "shape: app_id",
                    f"AC-AS9.1: an app id of {len(long)} characters reads as unavailable and writes no line")
        longest = "a" * 244
        _expect(append(root, _line(app_id=longest)) is None and read_hits(root, longest, "ios", "Pay", both)["hit"] is not None,
                "the longest app id whose file and lock file can be named is written and read")
        if os.geteuid() != 0:
            for shut in (root / STORE, root):
                shut.chmod(0)
                try:
                    got = read_hits(root, "example.other.app", "ios", "Pay", both)
                finally:
                    shut.chmod(0o755)
                _expect(got["unavailable"] is True, f"AC-AS9.1(a): {shut.name} may not be read: unavailable, not empty, got {got}")


def _selftest_matching() -> None:
    """AC-AS9.2(a)-(e): what hits, what is ignored, and which hit is named."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        both = [_cand("c1", _PAY_A), _cand("c2", _PAY_B)]
        _store(root, _line())
        got = read_hits(root, _APP, "ios", "Pay", both)
        _expect(got["unavailable"] is False and got["hit"] is not None and got["hit"]["candidate_id"] == "c1"
                and got["hit"]["record"]["run_id"] == "run-0001" and got["hit"]["record"]["build"] == _BUILD
                and got["rejected"] == [],
                f"AC-AS9.2(a)(e): a kept record hits the candidate with its row identity and gives its run and build, got {got}")
        _expect(read_hits(root, _APP, "ios", "  PAY ", both)["hit"] is not None,
                "AC-AS9.2(a): the word is compared as a normalised word")
        _expect(read_hits(root, _APP, "ios", "Send", both)["hit"] is None, "another word never hits")
        _expect(read_hits(root, _APP, "android", "Pay", both)["hit"] is None,
                "AC-AS9.2(a), AC-AS9.5(a): another platform's record never hits")
        _expect(read_hits(root, "example.other.app", "ios", "Pay", both)["hit"] is None,
                "AC-AS9.5(a): another app's file is never read")
        # (c) Ambiguous: two candidates share the remembered row identity.
        twins = [_cand("c1", _PAY_A), _cand("c2", _PAY_A)]
        _expect(read_hits(root, _APP, "ios", "Pay", twins)["hit"] is None,
                "AC-AS9.2(c): two candidates that share the row identity name no hit")
        # (b) Ignored: a record with no identity, on a candidate with none.
        blank = ["XCUIElementTypeButton", "", ""]
        _store(root, _line(row_identity=blank), _line(row_identity=None), _line(row_identity=["XCUIElementTypeButton"]))
        _expect(read_hits(root, _APP, "ios", "Pay", [_cand("c1", blank), _cand("c2", _PAY_B)])["hit"] is None,
                "AC-AS9.2(b): a record with no identity is ignored")
        # (b) A line that does not parse is skipped: a partial last line.
        _store(root, _line(), tail='{"app_id": "example.fixture.app", "platform": "ios", "word": "pay", "row_ide')
        got = read_hits(root, _APP, "ios", "Pay", both)
        _expect(got["hit"] is not None and got["hit"]["candidate_id"] == "c1" and len(read_records(root, _APP)) == 1,
                f"AC-AS9.2(b): a partial last line is skipped and the whole lines still hit, got {got}")
        _store(root, _line(), tail="[1, 2]\nnot json\n\n")
        _expect(len(read_records(root, _APP)) == 1, "a line that is not a JSON object is skipped")
        # (d) Several hits: the newest by locked_at is named, whatever the file order.
        _store(root, _line(row_identity=_PAY_B, run_id="run-0003", locked_at="2026-12-03T10:00:00+00:00"),
               _line(run_id="run-0002", locked_at="2026-12-02T10:00:00+00:00"))
        got = read_hits(root, _APP, "ios", "Pay", both)
        _expect(got["hit"]["candidate_id"] == "c2" and got["hit"]["record"]["run_id"] == "run-0003",
                f"AC-AS9.2(d): the newest record by locked_at is named, got {got['hit']}")
        _store(root, _line(run_id="run-0002", locked_at="2026-12-02T10:00:00Z"),
               _line(row_identity=_PAY_B, run_id="run-0003", locked_at="2026-12-02T09:30:00-01:00"))
        got = read_hits(root, _APP, "ios", "Pay", both)
        _expect(got["hit"]["candidate_id"] == "c2",
                f"AC-AS9.2(d): locked_at is compared as a time, not as text, got {got['hit']}")


def _selftest_rejected_and_fragile() -> None:
    """AC-AS9.2(f), AC-AS9.6(b), AC-AS2.12(a): a newer rejection, a fragile row and an untappable row."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        both = [_cand("c1", _PAY_A), _cand("c2", _PAY_B)]
        _store(root, _line(run_id="run-0001", locked_at="2026-12-01T10:00:00+00:00"),
               _rejected(run_id="run-0002", locked_at="2026-12-02T10:00:00+00:00"))
        got = read_hits(root, _APP, "ios", "Pay", both)
        _expect(got["hit"] is None and [item["candidate_id"] for item in got["rejected"]] == ["c1"]
                and got["rejected"][0]["record"]["run_id"] == "run-0002" and got["rejected"][0]["record"]["status"] == "rejected",
                f"AC-AS9.6(b): an older kept record under a newer rejected one is no hit, and the row is named rejected, got {got}")
        _store(root, _rejected(run_id="run-0002", locked_at="2026-12-02T10:00:00+00:00"),
               _line(run_id="run-0003", locked_at="2026-12-03T10:00:00+00:00"))
        got = read_hits(root, _APP, "ios", "Pay", both)
        _expect(got["hit"] is not None and got["hit"]["record"]["run_id"] == "run-0003" and got["rejected"] == [],
                f"AC-AS9.6(b): a newer kept record over an older rejected one hits, got {got}")
        _store(root, _rejected(run_id="run-0002", locked_at="2026-12-02T10:00:00+00:00"),
               _line(run_id="run-0001", locked_at="2026-12-01T10:00:00+00:00"))
        _expect(read_hits(root, _APP, "ios", "Pay", both)["hit"] is None,
                "AC-AS9.6(b): locked_at decides the newest record, not the file order")
        _expect(read_hits(root, _APP, "ios", "Pay", [_cand("c1", _PAY_A), _cand("c2", _PAY_A)])["rejected"] == [],
                "a rejected record whose row identity two candidates share names no row")
        # (f) Fragile: an older kept record on a row that is now unique only on the fragile rung.
        _store(root, _line())
        got = read_hits(root, _APP, "ios", "Pay", [_cand("c1", _PAY_A, FRAGILE_RUNG), _cand("c2", _PAY_B)])
        _expect(got == {"unavailable": False, "hit": None, "rejected": []},
                f"AC-AS9.2(f): a candidate unique only on the fragile rung is never a hit, got {got}")
        got = read_hits(root, _APP, "ios", "Pay", [_cand("c1", _PAY_A, None), _cand("c2", _PAY_B)])
        _expect(got["hit"] is None, f"AC-AS2.12(a): an untappable candidate is never named as a hit, got {got}")
        for rung in ("id", "text", "structural"):
            _expect(read_hits(root, _APP, "ios", "Pay", [_cand("c1", _PAY_A, rung)])["hit"] is not None,
                    f"a candidate unique on {rung} can hit")


_WRITER = """
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import author_memory
for n in range(int(sys.argv[4])):
    line = author_memory._line(run_id=f"{sys.argv[3]}-{n:04d}", row_identity=["XCUIElementTypeButton", "pay" + "x" * 3000, "Pay"])
    reason = author_memory.append(sys.argv[2], line)
    if reason:
        sys.exit(reason)
"""


def _selftest_append() -> None:
    """AC-AS9.3(b), (d): a line is written whole and flushed; two processes keep every line whole; nothing
    already in the file is rewritten."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _expect(append(root, _line()) is None, "a whole line is written, and the store folder is made on the first write")
        path = root / STORE / f"{_APP}.jsonl"
        first = path.read_bytes()
        _expect(first.endswith(b"\n") and json.loads(first) == _line() and tuple(json.loads(first)) == LINE_KEYS,
                f"AC-AS9.3(a): the line holds its keys in order and ends with a newline, got {first!r}")
        _expect(not [name for name in os.listdir(root / STORE) if name.endswith(".tmp")]
                and (root / STORE / f"{_APP}.jsonl.lock").is_file(),
                "AC-AS9.3(b): the write goes straight to the file, under its lock file")
        _expect(append(root, _rejected(run_id="run-0002")) is None and path.read_bytes().startswith(first)
                and len(read_records(root, _APP)) == 2,
                "AC-AS9.3(d): a second line is appended and the first is not rewritten")
        # A writer that died mid-line: the next line starts on its own line, and the stub is not removed.
        with path.open("ab") as handle:
            handle.write(b'{"app_id": "example.fixture.app", "plat')
        before = path.read_bytes()
        _expect(append(root, _line(run_id="run-0003")) is None and path.read_bytes().startswith(before)
                and [rec["run_id"] for rec in read_records(root, _APP)] == ["run-0001", "run-0002", "run-0003"],
                "AC-AS9.3(d): a partial last line is left as it is, and the next line is still whole")
        here = str(Path(__file__).resolve().parent)
        count = 120
        procs = [subprocess.Popen([sys.executable, "-B", "-c", _WRITER, here, str(root), tag, str(count)],
                                  stderr=subprocess.PIPE) for tag in ("left", "right")]
        codes = [(proc.wait(timeout=120), proc.stderr.read().decode("utf-8", "replace")) for proc in procs]
        _expect(all(code == 0 for code, _err in codes), f"both writers exit 0, got {codes}")
        grown = path.read_bytes()
        whole = [json.loads(raw) for raw in grown[len(before):].splitlines() if raw.strip()]
        ids = [rec["run_id"] for rec in whole if rec["run_id"].startswith(("left", "right"))]
        _expect(grown.startswith(before) and len(ids) == 2 * count and len(set(ids)) == 2 * count
                and all(tuple(rec) == LINE_KEYS for rec in whole)
                and [item for item in ids if item.startswith("left")] == [f"left-{n:04d}" for n in range(count)]
                and [item for item in ids if item.startswith("right")] == [f"right-{n:04d}" for n in range(count)],
                f"AC-AS9.3(b)(d): two processes appending at once keep every line whole and in each writer's order, "
                f"got {len(ids)} lines of {2 * count}")


def _selftest_refused_lines() -> None:
    """AC-AS9.4, AC-AS9.5(b), AC-AS9.1(b): what is never written, and an unwritable store."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        path = root / STORE / f"{_APP}.jsonl"

        def nothing_written() -> bool:
            return not path.exists() or path.read_bytes() == b""

        looks = _line(row_identity=["XCUIElementTypeStaticText", "note", "password: hunter2hunter2"])
        _expect(append(root, looks) == "secret" and nothing_written(),
                "AC-AS9.4(a): a record with a field that looks secret is not written, and the reason is secret")
        named = _line(row_identity=["XCUIElementTypeStaticText", "greeting", "Signed in as fixture-user-0042"])
        _expect(append(root, named, is_secret=lambda text: "fixture-user-0042" in text) == "secret" and nothing_written(),
                "AC-AS9.4(a): a record that holds a credential value is not written")
        _expect(append(root, named) is None and len(read_records(root, _APP)) == 1,
                "the same line with no credential check is written")
        path.unlink()
        for source in BARRED_SOURCES:
            _expect(append(root, _line(source=source)) == f"barred: {source}" and nothing_written(),
                    f"AC-AS9.5(b): a {source} lock is never written")
        lock = {"word": "Pay", "row_identity": [*_PAY_A, 0], "source": "trial", "confidence": 0.8, "from_memory": True,
                "locked_at": "2026-12-01T10:00:00+00:00", "rung": "id"}
        about = {"app_id": _APP, "platform": "ios", "build": dict(_BUILD), "run_id": "run-0001",
                 "seal_manifest_sha256": "b" * 64, "status": "kept"}
        line, why = lock_line(lock, **about)
        _expect(why is None and line == _line(from_memory=True) and tuple(line) == LINE_KEYS,
                f"AC-AS9.3(a): a kept lock gives one line with the normalised word and the row identity, got {line} {why}")
        line, why = lock_line(dict(lock, source="person", confidence=None), **dict(about, status="rejected", seal_manifest_sha256=None))
        _expect(why is None and line["status"] == "rejected" and line["seal_manifest_sha256"] is None and line["source"] == "person",
                f"AC-AS9.6(a): a rejected lock's line has a null seal field, got {line} {why}")
        for change, want in (({"source": "probe"}, "barred: probe"), ({"source": "shown"}, "barred: shown"),
                             ({"rung": FRAGILE_RUNG}, "barred: fragile"),
                             ({"row_identity": ["XCUIElementTypeButton", "", "", 0]}, "barred: no_identity"),
                             ({"row_identity": [list(_PAY_A), list(_PAY_B)]}, "barred: no_identity")):
            line, why = lock_line(dict(lock, **change), **about)
            _expect(line is None and why == want, f"AC-AS9.5(b): {change} gives no line ({want}), got {line} {why}")
            line, why = lock_line(dict(lock, **change), **dict(about, status="rejected", seal_manifest_sha256=None))
            _expect(line is None and why == want, f"AC-AS9.6: a rejected lock with {change} gives no line either, got {line} {why}")
        for change, want in (({"status": "pending"}, "shape: status"), ({"seal_manifest_sha256": None}, "shape: seal_manifest_sha256"),
                             ({"status": "rejected"}, "shape: seal_manifest_sha256"), ({"word": ""}, "shape: word"),
                             ({"row_identity": ["XCUIElementTypeButton", "", ""]}, "shape: row_identity"),
                             ({"app_id": "../x"}, "shape: app_id"), ({"platform": ""}, "shape: platform"),
                             ({"run_id": ""}, "shape: run_id"), ({"locked_at": "yesterday"}, "shape: locked_at"),
                             ({"source": "match"}, "shape: source"), ({"value": "typed text"}, "shape: keys")):
            _expect(append(root, _line(**change)) == want and nothing_written(),
                    f"a line with {change} is refused {want} and not written, got {append(root, _line(**change))}")
        # AC-AS9.1(b): an unwritable store. The store's name is taken by a file, so no line can be written.
        blocked = Path(tmp) / "blocked"
        blocked.mkdir()
        (blocked / STORE).write_text("not a folder\n", encoding="utf-8")
        reason = append(blocked, _line())
        _expect(isinstance(reason, str) and reason.startswith("unwritable: "),
                f"AC-AS9.1(b): an unwritable store gives a reason and raises nothing, got {reason!r}")
        reason = append(Path(tmp) / "no-such-root", _line())
        _expect(isinstance(reason, str) and reason.startswith("unwritable: ") and not (Path(tmp) / "no-such-root").exists(),
                f"a subjects root that does not exist is not created, got {reason!r}")


def _selftest_exclusive() -> None:
    """F40, AC-AS9.3(b): a line is written only while its writer alone holds the store's lock file. Two writers
    that never overlap, or a file opened for appending, would not show it, so the lock is held here."""
    import threading

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _expect(append(root, _line()) is None, "the store and its lock file exist")
        path = root / STORE / f"{_APP}.jsonl"
        before = path.read_bytes()
        held = os.open(str(path) + ".lock", os.O_RDWR)
        result: list = []
        writer = threading.Thread(target=lambda: result.append(append(root, _line(run_id="run-0002"))), daemon=True)
        try:
            fcntl.flock(held, fcntl.LOCK_EX)
            writer.start()
            writer.join(0.5)
            waited = writer.is_alive() and path.read_bytes() == before
        finally:
            fcntl.flock(held, fcntl.LOCK_UN)
            os.close(held)
        writer.join(30)
        _expect(waited and result == [None] and [rec["run_id"] for rec in read_records(root, _APP)] == ["run-0001", "run-0002"],
                f"AC-AS9.3(b): a writer waits while another holds the lock, and writes once it is free, waited={waited} got {result}")


def _selftest_scope() -> None:
    """AC-AS9.5(g): no question about the memory is put to a person. AS84: the merge gate runs this helper."""
    import author_walk
    import run_selftests

    # F40: the causes and the answers are the spec's own (Tables R4 and R5), written out here, so a new one
    # under any name is seen, not only one whose name holds the word "memory".
    causes = ("device_off_path", "conflicting", "answer_failed", "trial_cap", "all_failed", "untappable", "probe_failed",
              "low_confidence", "no_candidate", "untried", "agent_choice")
    answers = ("pick", "typed", "note", "wrong_tap", "go_on", "back", "stop")
    _expect(tuple(row[0] for row in author_walk.CAUSES) == causes and tuple(row[0] for row in author_walk.ANSWERS) == answers,
            f"AC-AS9.5(g): the ask has the spec's causes and answers and no other, got "
            f"{[row[0] for row in author_walk.CAUSES]} {[row[0] for row in author_walk.ANSWERS]}")
    asked = [row[0] for row in (*author_walk.CAUSES, *author_walk.ANSWERS) if "memory" in str(row[0])]
    _expect(asked == [], f"AC-AS9.5(g): no ask cause and no answer names the memory, got {asked}")
    _expect("author_memory.py" in run_selftests.HELPERS, "AS84: run_selftests.py names author_memory.py")


CASES = (
    _selftest_unavailable,
    _selftest_matching,
    _selftest_rejected_and_fragile,
    _selftest_append,
    _selftest_refused_lines,
    _selftest_exclusive,
    _selftest_scope,
)


def selftest() -> int:
    failed = 0
    for case in CASES:
        try:
            case()
        except (AssertionError, NotImplementedError) as exc:
            failed += 1
            print(f"[FAIL] {case.__name__}: {type(exc).__name__} {exc}", file=sys.stderr)
    if failed:
        print(f"selftest: FAIL (author_memory, {failed} of {len(CASES)} cases)", file=sys.stderr)
        return 1
    print(f"selftest: PASS (author_memory, {len(CASES)} cases)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
