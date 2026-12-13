#!/usr/bin/env python3
"""Derived views of an Author run, and the main-flow fingerprint (AC-AS13).

Code writes three JSON files from the run's records, for people to read: the main-flow view, the
setup-and-arrival view and the locator map. It also writes `main_flow_sha256` into author-meta.json.
Nothing reads a view or the fingerprint as input: they are outside the seal, and deleting them changes
no later result. A view that cannot be written leaves no file and is listed `unavailable`.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

from author_stamp import canonical_bytes

MAIN_FLOW = "author-main-flow.json"
SETUP_ARRIVAL = "author-setup-arrival.json"
LOCATOR_MAP = "author-locator-map.json"
VIEW_FILES = (MAIN_FLOW, SETUP_ARRIVAL, LOCATOR_MAP)
FINGERPRINT = "main_flow_sha256"
# AC-AS13.7: the IR step fields that change what replay does, then what it checks, in the table's order.
MAIN_FIELDS = (
    "gesture", "selector", "text", "text_env",
    "precondition_query", "arrival_query", "completion_claim", "finished_query", "in_progress_query",
    "expected_count", "end_state_block_query", "write_claim", "server_check",
)
MAIN_KEYS = ("prose_ref", "prose", *MAIN_FIELDS)
MAIN_NEVER_NULL = ("prose_ref", "prose", "gesture")
QUERY_FIELDS = ("precondition_query", "arrival_query", "finished_query", "in_progress_query", "end_state_block_query")
FRAGILE_RUNG = "offset+under-tap"
# AC-AS13.6 and AC-AS13.8: each row's keys, in order.
SETUP_KEYS = ("row", "state", "walked", "gesture", "selector", "detail")
LOCATOR_KEYS = ("step", "selector", "rung", "source", "fragile", "asserted_by", "replayed")
_BARE_CANDIDATE = re.compile(r"c\d+")


def _ir_steps(ir) -> list[dict]:
    steps = ir.get("steps") if isinstance(ir, dict) else None
    return [step for step in steps if isinstance(step, dict)] if isinstance(steps, list) else []


def main_steps(ir) -> list[dict]:
    """The IR steps a prose step names that are neither a helper step nor an assist, in order (spec §2)."""
    return [
        step for step in _ir_steps(ir)
        if isinstance(step.get("prose_ref"), list) and step["prose_ref"]
        and not step.get("helper_kind") and step.get("kind") != "assist"
    ]


def _selector_kind(step: dict):
    selector = step.get("selector")
    return selector.get("kind") if isinstance(selector, dict) else None


def _bare_candidate(step: dict) -> bool:
    return any(isinstance(step.get(key), str) and _BARE_CANDIDATE.fullmatch(step[key]) for key in QUERY_FIELDS)


def fingerprint(platform, ir) -> tuple[str | None, str | None]:
    """AC-AS13.7 and AC-AS13.2: (`main_flow_sha256`, None), or (None, `main_flow_reason`).

    The hash is over `canonical_bytes` of the platform and the main steps, each cut to the fields marked in.
    A field the step carries as null is left out, so absent and null hash the same. (None, None) means the
    platform is not known: that is no cause AC-AS13.2 names, so the caller lists the fingerprint `unavailable`.
    """
    if not any("prose_ref" in step for step in _ir_steps(ir)):
        return None, "legacy_ir"
    mains = main_steps(ir)
    causes = (
        ("candidate_id_query", _bare_candidate),
        ("vision_crop_selector", lambda step: _selector_kind(step) == "vision_crop"),
        ("positional_selector", lambda step: _selector_kind(step) == FRAGILE_RUNG),
    )
    for reason, holds in causes:
        if any(holds(step) for step in mains):
            return None, reason
    if not isinstance(platform, str) or platform == "":
        return None, None
    cut = [{key: step[key] for key in MAIN_FIELDS if step.get(key) is not None} for step in mains]
    return hashlib.sha256(canonical_bytes({"platform": platform, "steps": cut})).hexdigest(), None


def main_flow_view(platform, ir) -> dict:
    """AC-AS13.5: the main steps in order, each with its prose and every fingerprint field, null when not carried."""
    sha, _reason = fingerprint(platform, ir)
    rows = [{key: step.get(key) for key in MAIN_KEYS} for step in main_steps(ir)]
    return {"platform": platform, FINGERPRINT: sha, "rows": rows}


def _launch_detail(intake):
    """The app id, build and device, as the intake holds them; None when the intake names no target."""
    target = intake.get("target") if isinstance(intake, dict) else None
    if not isinstance(target, dict):
        return None
    build = target.get("build") if isinstance(target.get("build"), dict) else {}
    return {
        "app_id": build.get("bundle_id"),
        "build": {key: build.get(key) for key in ("version", "build_number", "tree_sha256")},
        "device": {key: target.get(key) for key in ("device_name", "platform_version", "udid")},
    }


def setup_arrival_view(ir, intake, meta, arrival_observe) -> dict:
    """AC-AS13.6: the launch, the setup rows, one row per helper step, then the arrival.

    A helper row is `may appear` when the IR keeps its step as an assist, `required` when an approved review
    kept it as an ordinary step, and `pending` until then. A step that names no prose step is a helper step,
    with a `helper_kind` or without one; an IR from before `prose_ref` names none anywhere and gets no such
    row. `arrival_observe` is the file name of the observe the first main step's act was taken on.
    """
    def row(kind, state, walked, step, detail) -> dict:
        return {"row": kind, "state": state, "walked": walked, "gesture": step.get("gesture"), "selector": step.get("selector"),
                "detail": detail}

    reviewed = isinstance(meta, dict) and isinstance(meta.get("review"), dict)
    rows = [row("launch", "required", True, {}, _launch_detail(intake))]
    setup = ir.get("setup_steps") if isinstance(ir, dict) and isinstance(ir.get("setup_steps"), list) else []
    for step in setup:
        if isinstance(step, dict):
            rows.append(row("setup", "required", False, step, step.get("prose")))
    named = bool(main_steps(ir))
    for step in _ir_steps(ir):
        if step.get("kind") == "assist":
            rows.append(row("helper", "may appear", True, step, step.get("prose")))
        elif step.get("helper_kind") or (named and not step.get("prose_ref")):
            rows.append(row("helper", "required" if reviewed else "pending", True, step, step.get("prose")))
    rows.append(row("arrival", None, True, {}, arrival_observe))
    return {"rows": rows}


def _effect(lines: list, act_line) -> str | None:
    """`leave` or `stay`: the effect a trial's act declared, its own or the one its prose step's acts declared,
    read as the walk reads it."""
    from author_walk import effect_of

    if type(act_line) is not int or not 1 <= act_line <= len(lines):
        return None
    act = lines[act_line - 1]
    declared = None
    for row in lines[:act_line]:
        if row.get("phase") == "act" and row.get("prose_ref") == act.get("prose_ref") and row.get("expect") in ("leave", "stay"):
            declared = row["expect"]
    return effect_of(act.get("expect"), declared)


def locator_map_view(ir, lines, table, page) -> dict:
    """AC-AS13.8: one row per lock and per main step whose word exactly one row matched, by normalised word.

    `lines` are the author-steps.jsonl records, `table` the start record's word table, and `page(observe)`
    returns an observe line's page source. A lock's row holds a selector only when a main step of its prose
    step acted on its row; a probe's lock and a `shown` lock never do. A word with no lock gets a row when
    it is an own word of the step's prose step, is neither a don't-tap word nor a typed word, and matched
    exactly one row of the act's observe, the row the step acts on.
    """
    from author_stamp import _act_observe, _norm, word_view
    from author_walk import step_acts

    acts: dict = {}
    for act in step_acts(lines):
        acts[act.get("step_index")] = act
    mains = [(step, acts.get(step.get("step_index"))) for step in main_steps(ir)]
    names: dict[str, list] = {}

    def refs_of(step: dict, act: dict) -> list:
        ref = act.get("prose_ref")
        return [ref] if type(ref) is int else list(step.get("prose_ref") or [])

    def row(ref, step, source, asserted) -> dict:
        rung = step.get("authored_rung") if step else None
        return {"step": ref, "selector": step.get("selector") if step else None, "rung": rung, "source": source,
                "fragile": rung == FRAGILE_RUNG, "asserted_by": asserted, "replayed": step is not None}

    locked = set()
    locks = ir.get("locks") if isinstance(ir, dict) and isinstance(ir.get("locks"), list) else []
    for lock in locks:
        if not isinstance(lock, dict):
            continue
        ref, word, source, identity = lock.get("prose_ref"), lock.get("word"), lock.get("source"), lock.get("row_identity")
        locked.add((str(ref), _norm(word)))
        acted = None
        if source not in ("probe", "shown") and identity is not None:
            acted = next((step for step, act in mains if act is not None and act.get("row_identity") == identity
                          and any(str(item) == str(ref) for item in refs_of(step, act))), None)
        evidence = lock.get("evidence") if isinstance(lock.get("evidence"), dict) else {}
        if source in ("trial", "memory"):
            asserted = _effect(lines, evidence.get("act_line"))
        else:
            asserted = {"probe": "probe", "shown": "shown", "person": "answer"}.get(source)
        names.setdefault(_norm(word), []).append(row(ref, acted, source, asserted))
    typed = {act.get("typed_word") for _step, act in mains if act is not None and type(act.get("typed_word")) is int}
    by_ref = {str(item.get("prose_ref")): item for item in table or [] if isinstance(item, dict)}
    for step, act in mains:
        observe = _act_observe(lines, act) if act is not None else None
        xml = page(observe) if observe is not None else None
        if not isinstance(xml, str):
            continue
        for ref in refs_of(step, act):
            table_row = by_ref.get(str(ref))
            if table_row is None:
                continue
            position = {target.get("normalised"): target.get("position") for target in table_row.get("targets") or []}
            for entry in word_view(table_row, xml):
                word = entry["normalised"]
                if entry["role"] != "own" or entry["dont_tap"] or (str(ref), word) in locked or position.get(word) in typed:
                    continue
                found = entry["candidates"]
                if len(found) == 1 and found[0]["candidate_id"] == act.get("candidate_id"):
                    names.setdefault(word, []).append(
                        row(ref, step, "match", "arrival_query" if step.get("arrival_query") is not None else "none"))
    return {"names": names}


def _rows_reason(rows, keys: tuple, nullable) -> str | None:
    """Each row holds every key of `keys`, in that order, and no other; `nullable(row)` names the keys that may be null."""
    if not isinstance(rows, list):
        return "shape: rows"
    for at, row in enumerate(rows):
        if not isinstance(row, dict) or tuple(row) != keys:
            return f"shape: row {at} keys"
        allowed = nullable(row)
        for key in keys:
            if row[key] is None and key not in allowed:
                return f"shape: row {at} {key} is null"
    return None


def shape_reason(name: str, view) -> str | None:
    """AC-AS13.1: None when each row holds its view's keys in order and a null only where one is allowed."""
    if not isinstance(view, dict):
        return "shape: view"
    if name == MAIN_FLOW:
        if tuple(view) != ("platform", FINGERPRINT, "rows"):
            return "shape: keys"
        if not isinstance(view["platform"], str) or view["platform"] == "":
            return "shape: platform"
        return _rows_reason(view["rows"], MAIN_KEYS, lambda row: set(MAIN_FIELDS) - set(MAIN_NEVER_NULL))
    if name == SETUP_ARRIVAL:
        if tuple(view) != ("rows",):
            return "shape: keys"
        may_be_null = {"arrival": {"state", "gesture", "selector"}, "launch": {"gesture", "selector"}}
        return _rows_reason(view["rows"], SETUP_KEYS, lambda row: may_be_null.get(row["row"], set()))
    if name == LOCATOR_MAP:
        if tuple(view) != ("names",) or not isinstance(view["names"], dict):
            return "shape: keys"
        for word, rows in view["names"].items():
            # AC-AS13.8: selector and rung are null only on a row whose lock no IR step acts on.
            reason = _rows_reason(rows, LOCATOR_KEYS, lambda row: {"selector", "rung"} if row["replayed"] is False else set())
            if reason is None and not rows:
                reason = "shape: rows"
            if reason:
                return f"{reason} of {word!r}"
        return None
    return "shape: unknown view"


def _load(path: Path):
    """The file's JSON object, or a reason: `missing` or `unreadable`."""
    if not path.is_file():
        return None, "missing"
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, "unreadable"
    if not isinstance(loaded, dict):
        return None, "unreadable"
    return loaded, None


def _write_atomic(path: Path, data: bytes) -> None:
    """Write to a temporary name, then rename, so a failed write leaves no partial file (AC-AS13.1(a))."""
    scratch = path.with_name(path.name + ".tmp")
    try:
        scratch.write_bytes(data)
        os.replace(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)


def _platform(intake) -> str | None:
    target = intake.get("target") if isinstance(intake, dict) else None
    platform = target.get("platform") if isinstance(target, dict) else None
    return platform if isinstance(platform, str) and platform != "" else None


class _Unavailable(Exception):
    """A record a view is derived from is missing or unreadable. Its text is the view's reason."""


def _need(run_dir: Path, name: str) -> dict:
    loaded, reason = _load(run_dir / name)
    if reason:
        raise _Unavailable(f"{name} {reason}")
    return loaded


def _lines(run_dir: Path) -> list[dict]:
    path = run_dir / "author-steps.jsonl"
    if not path.is_file():
        raise _Unavailable("author-steps.jsonl missing")
    try:
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise _Unavailable("author-steps.jsonl unreadable") from None
    return [row if isinstance(row, dict) else {} for row in rows]


def _build_setup_arrival(run_dir: Path, ir: dict) -> dict:
    from author_stamp import _act_observe
    from author_walk import step_acts

    intake = _need(run_dir, "intake.json")
    meta, _reason = _load(run_dir / "author-meta.json")
    lines = _lines(run_dir)
    mains = main_steps(ir)
    if not mains:
        raise _Unavailable("no main step")
    act = next((row for row in step_acts(lines) if row.get("step_index") == mains[0].get("step_index")), None)
    observe = _act_observe(lines, act) if act is not None else None
    source = observe.get("page_source_path") if isinstance(observe, dict) else None
    if not isinstance(source, str) or source == "":
        raise _Unavailable("arrival observe unknown")
    return setup_arrival_view(ir, intake, meta, Path(source).name)


def _build_locator_map(run_dir: Path, ir: dict) -> dict:
    from author_stamp import _page_xml

    lines = _lines(run_dir)
    table = _need(run_dir, "author-start.json").get("word_table")
    if not isinstance(table, list):
        raise _Unavailable("author-start.json unreadable")
    return locator_map_view(ir, lines, table, lambda observe: _page_xml(run_dir, observe)[0])


def _builders(run_dir: Path, ir: dict, intake) -> tuple:
    return (
        (MAIN_FLOW, lambda: main_flow_view(_platform(intake), ir)),
        (SETUP_ARRIVAL, lambda: _build_setup_arrival(run_dir, ir)),
        (LOCATOR_MAP, lambda: _build_locator_map(run_dir, ir)),
    )


def _write_view(run_dir: Path, name: str, build, gap: str | None) -> str | None:
    """Build, check and write one view. Returns None, or the reason it is unavailable; then no file is left."""
    reason = gap
    if reason is None:
        try:
            view = build()
            reason = shape_reason(name, view)
            if reason is None:
                _write_atomic(run_dir / name, (json.dumps(view, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        except _Unavailable as exc:
            reason = str(exc)
        except Exception as exc:  # AC-AS13.1: a view that cannot be built or written is listed, and the run's status stands.
            reason = f"error: {type(exc).__name__}"
    if reason is not None:
        (run_dir / name).unlink(missing_ok=True)
    return reason


def write_views(run_dir) -> dict:
    """Write the views and the fingerprint from the run's records. Returns what was written and what was not.

    author-meta.json gains `views` (the files written), `main_flow_sha256`, `main_flow_reason`, and one
    `unavailable` entry `{name, reason}` for each view, or the fingerprint, that could not be written.
    Entries of `unavailable` for other records are kept.
    """
    run_dir = Path(run_dir)
    ir, ir_reason = _load(run_dir / "author-ir.json")
    intake, _intake_reason = _load(run_dir / "intake.json")
    gap = f"author-ir.json {ir_reason}" if ir_reason else None
    written: list[str] = []
    unavailable: list[dict] = []
    for name, build in _builders(run_dir, ir, intake):
        reason = _write_view(run_dir, name, build, gap)
        if reason is None:
            written.append(name)
        else:
            unavailable.append({"name": name, "reason": reason})
    sha, why = (None, None) if gap else fingerprint(_platform(intake), ir)
    if sha is None and why is None:
        unavailable.append({"name": FINGERPRINT, "reason": gap or "platform unknown"})
    meta_path = run_dir / "author-meta.json"
    meta, meta_reason = _load(meta_path)
    if meta_reason == "unreadable":
        raise ValueError("author-meta.json is unreadable")
    meta = meta or {}
    own = {*VIEW_FILES, FINGERPRINT}
    kept = [item for item in meta.get("unavailable") or [] if not (isinstance(item, dict) and item.get("name") in own)]
    meta.update({"views": written, "unavailable": kept + unavailable, FINGERPRINT: sha, "main_flow_reason": why})
    _write_atomic(meta_path, (json.dumps(meta) + "\n").encode("utf-8"))
    return {"views": written, "unavailable": unavailable, FINGERPRINT: sha, "main_flow_reason": why}


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw[:1] == ["selftest"]:
        return selftest()
    print(json.dumps({"refused": "usage: author_views.py selftest"}))
    return 2


def _expect(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def _step(index: int, refs, **extra) -> dict:
    step = {
        "step_index": index, "prose": f"tap item {index}", "prose_ref": refs, "candidate_id": f"c{index}",
        "authored_rung": "id", "gesture": "tap", "selector": {"kind": "id", "node_id": f"item{index}"},
        "match_count": 1, "min_polls": 2, "deadline_s": 15,
    }
    step.update(extra)
    return step


def _ir(*steps, **extra) -> dict:
    document = {"setup_steps": [], "steps": list(steps)}
    document.update(extra)
    return document


def _plain_ir() -> dict:
    return _ir(
        _step(1, [1], arrival_query="secondTitle"),
        _step(2, [2], gesture="type", text_env="FIXTURE_USER", selector={"kind": "text", "text": "Name"}),
    )


def _write(path: Path, obj) -> None:
    path.write_text(json.dumps(obj) + "\n", encoding="utf-8")


def _run(folder: Path, ir: dict, *, platform: str | None = "ios") -> Path:
    run = folder / "run"
    run.mkdir()
    (run / "author-ir.json").write_bytes(canonical_bytes(ir))
    _write(run / "author-meta.json", {"script_path": "flow.py", "ir_sha256": "0" * 64})
    if platform is not None:
        _write(run / "intake.json", {"target": {
            "platform": platform, "device_name": "fixture phone", "platform_version": "1.0", "udid": "FIXTURE-1",
            "build": {"bundle_id": "example.fixture.app", "version": "1.0", "build_number": "1", "tree_sha256": "a" * 64},
        }})
    return run


# AC-AS13.5(b) and AC-AS13.7(b), written out from the spec and not from MAIN_FIELDS, which the builder uses.
_SPEC_IN = ("gesture", "selector", "text", "text_env", "precondition_query", "arrival_query", "completion_claim", "finished_query",
            "in_progress_query", "expected_count", "end_state_block_query", "write_claim", "server_check")
_SPEC_ROW = ("prose_ref", "prose", *_SPEC_IN)


def _selftest_main_flow_rows() -> None:
    """AC-AS13.5: the main steps in order, each key in its listed order, null for a field not carried."""
    helper = _step(2, [], helper_kind="dismiss", prose="dismiss the notice")
    assist = _step(3, [], helper_kind="dismiss", kind="assist", assist="dismiss")
    ir = _ir(_step(1, [1], arrival_query="secondTitle"), helper, assist, _step(4, [2, 3], text=None))
    view = main_flow_view("ios", ir)
    _expect(list(view) == ["platform", "main_flow_sha256", "rows"], f"AC-AS13.5(d): the view names the platform, the fingerprint and the rows, got {list(view)}")
    _expect(view.get("platform") == "ios" and isinstance(view.get("main_flow_sha256"), str),
            f"AC-AS13.5(d): the platform and the fingerprint, got {view.get('platform')!r} {view.get('main_flow_sha256')!r}")
    rows = view.get("rows") or []
    _expect([row.get("prose_ref") for row in rows] == [[1], [2, 3]],
            f"AC-AS13.5(a): only the main steps, in order, got {[row.get('prose_ref') for row in rows]}")
    for row in rows:
        _expect(tuple(row) == _SPEC_ROW, f"AC-AS13.5(b): each row holds the keys in the spec's order, got {list(row)}")
    first = rows[0]
    _expect(first["prose"] == "tap item 1" and first["gesture"] == "tap" and first["selector"] == {"kind": "id", "node_id": "item1"}
            and first["arrival_query"] == "secondTitle", f"AC-AS13.5(b): a carried field holds the IR step's value, got {first}")
    absent = [key for key in MAIN_KEYS if key not in ("prose_ref", "prose", "gesture", "selector", "arrival_query")]
    _expect(all(first[key] is None for key in absent), f"AC-AS13.5(c): a field the step does not carry is null, got {first}")
    _expect(shape_reason(MAIN_FLOW, view) is None, f"AC-AS13.5(c): a null for a field not carried passes the shape check, got {shape_reason(MAIN_FLOW, view)!r}")


def _selftest_null_reasons() -> None:
    """AC-AS13.2: each cause of a null fingerprint is named."""
    cases = (
        ("candidate_id_query", _ir(_step(1, [1], arrival_query="c7"))),
        ("candidate_id_query", _ir(_step(1, [1]), _step(2, [2], precondition_query="c0"))),
        ("vision_crop_selector", _ir(_step(1, [1], selector={"kind": "vision_crop", "path": "crops/one.png"}, authored_rung="vision_crop"))),
        ("positional_selector", _ir(_step(1, [1], selector={"kind": FRAGILE_RUNG, "bounds": {"x": 1, "y": 2, "width": 3, "height": 4}},
                                          authored_rung=FRAGILE_RUNG))),
        ("legacy_ir", _ir({key: value for key, value in _step(1, [1]).items() if key != "prose_ref"})),
    )
    for reason, ir in cases:
        got = fingerprint("ios", ir)
        _expect(got == (None, reason), f"AC-AS13.2: a null fingerprint with reason {reason}, got {got}")
    # A helper step's query and selector are not a main step's, so they null nothing.
    aside = _ir(_step(1, [1]), _step(2, [], helper_kind="dismiss", arrival_query="c3",
                                     selector={"kind": FRAGILE_RUNG, "bounds": {}}))
    sha, reason = fingerprint("ios", aside)
    _expect(isinstance(sha, str) and len(sha) == 64 and reason is None,
            f"AC-AS13.2: only a main step's query or selector nulls the fingerprint, got {(sha, reason)}")
    # A label that only looks like a query is not a bare candidate id.
    sha, reason = fingerprint("ios", _ir(_step(1, [1], arrival_query="c7 items")))
    _expect(isinstance(sha, str) and reason is None, f"AC-AS13.2: a label is not a bare candidate id, got {(sha, reason)}")


def _selftest_fingerprint() -> None:
    """AC-AS13.7: bookkeeping, helper steps, assists and setup rows are out; what replay does or checks is in."""
    base = _plain_ir()
    sha, reason = fingerprint("ios", base)
    _expect(isinstance(sha, str) and len(sha) == 64 and reason is None, f"AC-AS13.7: a fingerprint for a plain IR, got {(sha, reason)}")
    cut = [{"gesture": "tap", "selector": {"kind": "id", "node_id": "item1"}, "arrival_query": "secondTitle"},
           {"gesture": "type", "selector": {"kind": "text", "text": "Name"}, "text_env": "FIXTURE_USER"}]
    wanted = hashlib.sha256(canonical_bytes({"platform": "ios", "steps": cut})).hexdigest()
    _expect(sha == wanted, "AC-AS13.7: the sha256 of canonical_bytes over the platform and the main steps cut to the fields marked in")

    def moved(change) -> str | None:
        document = json.loads(json.dumps(base))
        change(document)
        return fingerprint("ios", document)[0]

    def renumber(document):
        for step in document["steps"]:
            step["step_index"] += 10

    def bookkeeping(document):
        document["steps"][0].update(prose="tap the first item", prose_targets=[{"phrase": "First", "on": "own"}], candidate_id="c9",
                                    authored_rung="text", match_count=2, min_polls=3, deadline_s=30, low_confidence=True,
                                    binding={"ask_id": "ask-0001"})
        document["steps"][1]["prose_ref"] = [2, 3]

    same = {
        "a new step_index": renumber,
        "a helper step": lambda document: document["steps"].insert(1, _step(9, [], helper_kind="dismiss")),
        "an assist": lambda document: document["steps"].insert(1, _step(9, [], helper_kind="dismiss", kind="assist", assist="dismiss",
                                                                        trigger={"type": "Alert", "label": "Notice"}, max_firings=1,
                                                                        before_step=2)),
        "a setup row": lambda document: document["setup_steps"].append(_step(1, [1])),
        "the locks list and setup_covers": lambda document: document.update(locks=[{"prose_ref": 1, "word": "Go"}], setup_covers=[1]),
        "a null field": lambda document: document["steps"][0].update(text=None, finished_query=None, server_check=None),
        "bookkeeping fields": bookkeeping,
    }
    for label, change in same.items():
        _expect(moved(change) == sha, f"AC-AS13.7: the fingerprint is unchanged by {label}")
    differs = {
        "a new selector": lambda document: document["steps"][0].update(selector={"kind": "id", "node_id": "renamed"}),
        "a new arrival query": lambda document: document["steps"][0].update(arrival_query="thirdTitle"),
        "a new gesture": lambda document: document["steps"][0].update(gesture="long_press"),
        "another text_env key": lambda document: document["steps"][1].update(text_env="FIXTURE_OTHER"),
        "a write claim": lambda document: document["steps"][1].update(write_claim=True),
        "the order of the main steps": lambda document: document["steps"].reverse(),
    }
    for label, change in differs.items():
        got = moved(change)
        _expect(isinstance(got, str) and got != sha, f"AC-AS13.7: the fingerprint changes with {label}")
    # Every field the spec's table marks as in moves the fingerprint, each on its own.
    values = {"gesture": ("scroll", "long_press"), "selector": ({"kind": "id", "node_id": "a"}, {"kind": "id", "node_id": "b"}),
              "completion_claim": (True, False), "write_claim": (True, False), "expected_count": (2, 3)}
    _expect(set(values) <= set(_SPEC_IN), "the sample values name fields of the spec's table")
    for field in _SPEC_IN:
        one, two = values.get(field, (f"{field} one", f"{field} two"))
        first_hash = moved(lambda document: document["steps"][0].update({field: one}))
        second_hash = moved(lambda document: document["steps"][0].update({field: two}))
        absent = moved(lambda document: document["steps"][0].pop(field, None))
        _expect(all(isinstance(item, str) for item in (first_hash, second_hash, absent)) and len({first_hash, second_hash, absent}) == 3,
                f"AC-AS13.7(b): {field} is in: each value of it, and its absence, gives another fingerprint")
    other = fingerprint("android", base)[0]
    _expect(isinstance(other, str) and other != sha, "AC-AS13.7: the fingerprint is for one platform")


def _selftest_main_flow_file() -> None:
    """AC-AS13.5, AC-AS13.2: the file and author-meta.json agree, and no temporary file is left."""
    with tempfile.TemporaryDirectory() as tmp:
        run = _run(Path(tmp), _plain_ir())
        result = write_views(run)
        path = run / MAIN_FLOW
        _expect(path.is_file(), f"AC-AS13.5: write_views writes {MAIN_FLOW}, got {result}")
        view = json.loads(path.read_text(encoding="utf-8"))
        _expect(shape_reason(MAIN_FLOW, view) is None and [tuple(row) for row in view["rows"]] == [_SPEC_ROW, _SPEC_ROW],
                "AC-AS13.5: the file's rows keep the listed key order")
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        sha = fingerprint("ios", _plain_ir())[0]
        _expect(meta.get(FINGERPRINT) == sha == view.get(FINGERPRINT) and "main_flow_reason" in meta and meta["main_flow_reason"] is None,
                f"AC-AS13.7: author-meta.json holds the fingerprint the view names, got {meta.get(FINGERPRINT)!r} {meta.get('main_flow_reason')!r}")
        _expect(MAIN_FLOW in (meta.get("views") or []) and meta.get("script_path") == "flow.py" and meta.get("ir_sha256") == "0" * 64,
                f"the meta names the view as written and keeps its other keys, got {meta}")
        _expect(not [item.name for item in run.iterdir() if item.name.endswith(".tmp")], "a view is written to a temporary name, then renamed: none is left")
    with tempfile.TemporaryDirectory() as tmp:
        run = _run(Path(tmp), _ir(_step(1, [1], arrival_query="c7")))
        write_views(run)
        view = json.loads((run / MAIN_FLOW).read_text(encoding="utf-8"))
        meta = json.loads((run / "author-meta.json").read_text(encoding="utf-8"))
        _expect(view.get(FINGERPRINT) is None and meta.get(FINGERPRINT) is None and meta.get("main_flow_reason") == "candidate_id_query"
                and MAIN_FLOW in (meta.get("views") or []),
                f"AC-AS13.2: a null fingerprint keeps the view and names its reason, got {meta}")


def _setup_ir(*, assist: bool = False) -> dict:
    first = _step(2, [], helper_kind="dismiss", prose="dismiss the notice", selector={"kind": "text", "text": "Not now"})
    if assist:
        first.update(kind="assist", assist="dismiss", trigger={"type": "XCUIElementTypeAlert", "label": "Notice"}, max_firings=1,
                     before_step=3)
    return _ir(
        _step(1, [1]), first, _step(3, [2]), _step(4, [], helper_kind="unplanned_screen", prose="skip the tour"), _step(5, [3]),
        setup_steps=[
            _step(1, [1], prose="open the sign-in page"),
            _step(2, [2], prose="type the user name", gesture="type", text_env="FIXTURE_USER"),
        ],
    )


_INTAKE = {"target": {
    "platform": "ios", "device_name": "fixture phone", "platform_version": "1.0", "udid": "FIXTURE-1",
    "build": {"bundle_id": "example.fixture.app", "version": "1.0", "build_number": "1", "tree_sha256": "a" * 64},
}}


def _selftest_setup_arrival_rows() -> None:
    """AC-AS13.6: the launch first, setup rows required, helper rows by review state, then the arrival."""
    waiting = {"status": "awaiting_review", "review_items": [
        {"id": "R2-1", "trigger": "R2", "step_index": 2, "helper": True}, {"id": "R2-2", "trigger": "R2", "step_index": 4, "helper": True}]}
    view = setup_arrival_view(_setup_ir(), _INTAKE, waiting, "observe-0003.xml")
    rows = view.get("rows") or []
    _expect(list(view) == ["rows"] and [row.get("row") for row in rows] == ["launch", "setup", "setup", "helper", "helper", "arrival"],
            f"AC-AS13.6: the launch, the setup rows, the helper rows, then the arrival, got {[row.get('row') for row in rows]}")
    for row in rows:
        _expect(tuple(row) == SETUP_KEYS, f"AC-AS13.6: each row holds the keys in the listed order, got {list(row)}")
    launch, setup, typed, helper, tour, arrival = rows
    _expect(launch["state"] == "required" and launch["walked"] is True and launch["gesture"] is None and launch["selector"] is None,
            f"AC-AS13.6: the launch row is first and required, with no gesture or selector, got {launch}")
    detail = launch["detail"]
    _expect(isinstance(detail, dict) and detail.get("app_id") == "example.fixture.app"
            and detail.get("build") == {"version": "1.0", "build_number": "1", "tree_sha256": "a" * 64}
            and detail.get("device") == {"device_name": "fixture phone", "platform_version": "1.0", "udid": "FIXTURE-1"},
            f"AC-AS13.6: the launch row's detail is the app id, build and device, got {detail}")
    _expect(setup["state"] == typed["state"] == "required" and setup["walked"] is False and typed["walked"] is False
            and setup["detail"] == "open the sign-in page" and typed["gesture"] == "type" and typed["selector"] == {"kind": "id", "node_id": "item2"},
            f"AC-AS13.6: a setup row is required, not walked, and holds its gesture, selector and prose, got {setup} {typed}")
    _expect(helper["state"] == tour["state"] == "pending" and helper["walked"] is True and helper["detail"] == "dismiss the notice"
            and helper["gesture"] == "tap" and helper["selector"] == {"kind": "text", "text": "Not now"},
            f"AC-AS13.6: a helper row is pending before the review, got {helper} {tour}")
    _expect(arrival == {"row": "arrival", "state": None, "walked": True, "gesture": None, "selector": None, "detail": "observe-0003.xml"},
            f"AC-AS13.6: the arrival row names the observe of the first main step's act, got {arrival}")
    _expect(shape_reason(SETUP_ARRIVAL, view) is None, f"AC-AS13.6: the view passes its shape check, got {shape_reason(SETUP_ARRIVAL, view)!r}")
    reviewed = {"status": "authored", "review": {"reviewer": "fixture reviewer", "decisions": {"R2-1": "approved_assist", "R2-2": "keep"}}}
    after = setup_arrival_view(_setup_ir(assist=True), _INTAKE, reviewed, "observe-0003.xml").get("rows") or []
    _expect([row.get("state") for row in after if row.get("row") == "helper"] == ["may appear", "required"],
            f"AC-AS13.6: after the review a helper row is `may appear` (an approved assist) or `required`, got {[row.get('state') for row in after]}")
    bare = setup_arrival_view(_ir(_step(1, [1])), _INTAKE, {}, "observe-0001.xml").get("rows") or []
    _expect([row.get("row") for row in bare] == ["launch", "arrival"], f"AC-AS13.6: no login profile and no helper step: the launch and the arrival, got {bare}")
    # F32: a step no prose step names is a helper step (AC-IB2's definition), also with no helper_kind.
    unnamed = {key: value for key, value in _step(3, []).items() if key != "prose_ref"}
    for meta, state in ((waiting, "pending"), (reviewed, "required")):
        rows = setup_arrival_view(_ir(_step(1, [1]), _step(2, []), unnamed), _INTAKE, meta, "observe-0001.xml").get("rows") or []
        _expect([(row.get("row"), row.get("state"), row.get("detail")) for row in rows[1:-1]]
                == [("helper", state, "tap item 2"), ("helper", state, "tap item 3")],
                f"AC-AS13.6: an added step has one helper row, {state} here, got {rows[1:-1]}")
    legacy = {key: value for key, value in _step(1, [1]).items() if key != "prose_ref"}
    rows = setup_arrival_view(_ir(legacy), _INTAKE, {}, "observe-0001.xml").get("rows") or []
    _expect([row.get("row") for row in rows] == ["launch", "arrival"],
            f"an IR from before prose_ref names no prose step at all, and gets no helper row, got {rows}")


_MAP_PROSE = """1. Tap "Go".
2. Tap "Save".
3. Tap "More" to open the Settings screen.
4. Tap "Toggle".
5. Type "hello" into the "Name" field. Do not tap "Cancel".
6. Tap "Go".

Expected: the "Home" screen shows "Items".
"""
_MAP_ITEMS = (("Button", "goButton", "Go"), ("Button", "saveButton", "Save"), ("Button", "moreButton", "More"),
              ("Switch", "toggleSwitch", "Toggle"), ("TextField", "nameField", "Name"), ("Button", "cancelButton", "Cancel"),
              ("StaticText", "itemOne", "Items"), ("StaticText", "itemTwo", "Items"))


def _map_xml() -> str:
    body = "".join(
        f'<XCUIElementType{kind} type="XCUIElementType{kind}" name="{name}" label="{label}" x="16" y="{100 + 50 * at}"'
        f' width="200" height="40" visible="true"/>'
        for at, (kind, name, label) in enumerate(_MAP_ITEMS))
    return ('<?xml version="1.0" encoding="UTF-8"?><XCUIElementTypeApplication type="XCUIElementTypeApplication" name="fixture"'
            f' x="0" y="0" width="393" height="852" visible="true">{body}</XCUIElementTypeApplication>')


def _map_run(folder: Path) -> tuple[Path, dict]:
    """A run folder with a hand-written walk over one synthetic screen: its IR, its lines and its start record."""
    from author_stamp import page_rows, word_table

    xml = _map_xml()
    cid = {row["name"]: row["candidate_id"] for row in page_rows(xml)}
    rid = {name: [f"XCUIElementType{kind}", name, label, 0] for kind, name, label in _MAP_ITEMS}
    table = word_table(_MAP_PROSE)
    hello = next(target["position"] for row in table for target in row["targets"] if target["word"] == "hello")
    taps = (  # prose step, tapped item, authored rung, extra act fields
        (1, "goButton", "id", {"expect": "leave", "trial_for": [1, "Go"]}),
        (2, "saveButton", "id", {"expect": "leave"}),
        (3, "moreButton", "text", {}),
        (4, "toggleSwitch", "id", {"expect": "stay", "trial_for": [4, "Toggle"]}),
        (5, "nameField", "id", {"gesture": "type", "typed_word": hello}),
        (6, "goButton", "id", {"expect": "leave", "trial_for": [6, "Go"]}),
    )
    lines, steps = [], []
    run = _run(folder, _ir())  # the IR is written below, once the lines give each step its candidate id
    (run / "sources").mkdir()
    for ref, name, rung, extra in taps:
        source = f"sources/observe-{len(lines) + 1:04d}.xml"
        (run / source).write_text(xml, encoding="utf-8")
        lines.append({"phase": "observe", "step_index": ref, "page_source_path": source})
        act = {"phase": "act", "committed": True, "step_index": ref, "prose_ref": ref, "candidate_id": cid[name],
               "row_identity": rid[name], "authored_rung": rung, "gesture": "tap"}
        act.update(extra)
        lines.append(act)
        selector = {"kind": "id", "node_id": name} if rung == "id" else {"kind": "text", "text": dict((n, l) for _k, n, l in _MAP_ITEMS)[name]}
        step = _step(ref, [ref], candidate_id=cid[name], authored_rung=rung, selector=selector, gesture=act["gesture"])
        if ref == 2:
            step["arrival_query"] = "homeTitle"
        if ref == 5:
            step["text"] = "hello"
        steps.append(step)
    lines.append({"phase": "observe", "step_index": 6, "page_source_path": "sources/observe-0001.xml"})
    locks = [
        {"prose_ref": 1, "word": "Go", "row_identity": rid["goButton"], "source": "trial", "evidence": {"act_line": 2, "observe_line": 3}},
        {"prose_ref": 3, "word": "Settings", "row_identity": ["XCUIElementTypeStaticText", "settingsTitle", "Settings", 0],
         "source": "probe", "evidence": {"probe_line": None, "observe_line": 7}},
        {"prose_ref": 4, "word": "Toggle", "row_identity": rid["toggleSwitch"], "source": "trial", "evidence": {"act_line": 8, "observe_line": 9}},
        {"prose_ref": 6, "word": "Go", "row_identity": rid["goButton"], "source": "person", "evidence": {"ask_id": "ask-0001", "answer_line": 11}},
        {"prose_ref": "E", "word": "Home", "row_identity": ["XCUIElementTypeStaticText", "homeTitle", "Home", 0], "source": "person",
         "evidence": {"ask_id": "ask-0002", "answer_line": 13}},
        {"prose_ref": "E", "word": "Items", "row_identity": [rid["itemOne"], rid["itemTwo"]], "source": "shown", "evidence": {"observe_line": 13}},
    ]
    ir = _ir(*steps, locks=locks)
    (run / "author-ir.json").write_bytes(canonical_bytes(ir))
    (run / "author-steps.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    _write(run / "author-start.json", {"prose_path": "fixture.md", "prose_sha256": "0" * 64, "word_table": table})
    return run, {"ir": ir, "lines": lines, "table": table, "xml": xml}


def _selftest_locator_map() -> None:
    """AC-AS13.8: names by normalised word, one row per lock and per matched word, and each asserted_by string."""
    with tempfile.TemporaryDirectory() as tmp:
        _run_dir, parts = _map_run(Path(tmp))
        view = locator_map_view(parts["ir"], parts["lines"], parts["table"], lambda observe: parts["xml"])
    names = view.get("names") or {}
    _expect(list(view) == ["names"] and set(names) == {"go", "save", "more", "settings", "toggle", "name", "home", "items"},
            f"AC-AS13.8(a)(c): names are normalised words, with none for a don't-tap word (Cancel) or a typed word (hello), got {sorted(names)}")
    for rows in names.values():
        for row in rows:
            _expect(tuple(row) == LOCATOR_KEYS, f"AC-AS13.8: each row holds the keys in the listed order, got {list(row)}")
    id_of = lambda name: {"kind": "id", "node_id": name}
    wanted = {
        "go": [
            {"step": 1, "selector": id_of("goButton"), "rung": "id", "source": "trial", "fragile": False, "asserted_by": "leave", "replayed": True},
            {"step": 6, "selector": id_of("goButton"), "rung": "id", "source": "person", "fragile": False, "asserted_by": "answer", "replayed": True},
        ],
        "save": [{"step": 2, "selector": id_of("saveButton"), "rung": "id", "source": "match", "fragile": False,
                  "asserted_by": "arrival_query", "replayed": True}],
        "more": [{"step": 3, "selector": {"kind": "text", "text": "More"}, "rung": "text", "source": "match", "fragile": False,
                  "asserted_by": "none", "replayed": True}],
        "settings": [{"step": 3, "selector": None, "rung": None, "source": "probe", "fragile": False, "asserted_by": "probe", "replayed": False}],
        "toggle": [{"step": 4, "selector": id_of("toggleSwitch"), "rung": "id", "source": "trial", "fragile": False,
                    "asserted_by": "stay", "replayed": True}],
        "name": [{"step": 5, "selector": id_of("nameField"), "rung": "id", "source": "match", "fragile": False,
                  "asserted_by": "none", "replayed": True}],
        "home": [{"step": "E", "selector": None, "rung": None, "source": "person", "fragile": False, "asserted_by": "answer", "replayed": False}],
        "items": [{"step": "E", "selector": None, "rung": None, "source": "shown", "fragile": False, "asserted_by": "shown", "replayed": False}],
    }
    for word, rows in wanted.items():
        _expect(names.get(word) == rows, f"AC-AS13.8: the rows of {word!r}, got {names.get(word)}")
    seen = {row["asserted_by"] for rows in names.values() for row in rows}
    _expect(seen == {"leave", "stay", "probe", "shown", "answer", "arrival_query", "none"}, f"AC-AS13.8: each asserted_by string, got {sorted(seen)}")
    _expect(shape_reason(LOCATOR_MAP, view) is None, f"AC-AS13.8: the view passes its shape check, got {shape_reason(LOCATOR_MAP, view)!r}")


def _selftest_locator_map_limits() -> None:
    """F40, AC-AS13.8: no name for a typed word even when a row shows it, a match only where the step acts on the
    matched row, and the effect of a `memory` lock and of an act that declared none itself."""
    import copy

    with tempfile.TemporaryDirectory() as tmp:
        _run_dir, parts = _map_run(Path(tmp))
    prefilled = parts["xml"].replace('name="nameField" label="Name"', 'name="nameField" label="Name" value="hello"')
    _expect(prefilled != parts["xml"], "the fixture's field is prefilled with the word the step types")
    names = locator_map_view(parts["ir"], parts["lines"], parts["table"], lambda observe: prefilled)["names"]
    _expect("hello" not in names and len(names.get("name") or []) == 1,
            f"AC-AS13.8(c): a typed word has no name, though its own field shows it, got {names.get('hello')}")
    # Step 2 acts on another row than the one its word matched: the word names no locator of that step.
    lines = copy.deepcopy(parts["lines"])
    act = next(line for line in lines if line.get("phase") == "act" and line.get("prose_ref") == 2)
    act["candidate_id"] = next(line for line in lines if line.get("phase") == "act" and line.get("prose_ref") == 3)["candidate_id"]
    names = locator_map_view(parts["ir"], lines, parts["table"], lambda observe: parts["xml"])["names"]
    _expect("save" not in names and "more" in names,
            f"AC-AS13.8(b): a match is the row the step acts on, got {names.get('save')}")
    # A lock a memory hit ranked is asserted by its trial's effect, as a trial's lock is.
    ir = copy.deepcopy(parts["ir"])
    ir["locks"][0]["source"] = "memory"
    row = locator_map_view(ir, parts["lines"], parts["table"], lambda observe: parts["xml"])["names"]["go"][0]
    _expect((row["source"], row["asserted_by"], row["replayed"]) == ("memory", "leave", True),
            f"AC-AS13.8: a memory lock is asserted by the effect its trial declared, got {row}")
    # The latest effect the prose step declared stands for an act that declares none (AC-AS1.1).
    lines = copy.deepcopy(parts["lines"])
    toggle = next(at for at, line in enumerate(lines) if line.get("phase") == "act" and line.get("prose_ref") == 4)
    earlier = dict(lines[toggle], committed=False)
    del lines[toggle]["expect"]
    lines.insert(toggle - 1, earlier)
    ir = copy.deepcopy(parts["ir"])
    for lock in ir["locks"]:
        for key in ("act_line", "observe_line"):
            if isinstance(lock["evidence"].get(key), int) and lock["evidence"][key] >= toggle:
                lock["evidence"][key] += 1
    row = locator_map_view(ir, lines, parts["table"], lambda observe: parts["xml"])["names"]["toggle"][0]
    _expect(row["asserted_by"] == "stay", f"AC-AS13.8: the effect the prose step's earlier act declared stands, got {row}")


def _selftest_fragile_row() -> None:
    """AC-AS8.7, AC-AS13.8: a row whose step is authored on the fragile rung is marked fragile, whether a lock
    or a match made it; a `vision_crop` selector and every other rung are not."""
    import copy

    with tempfile.TemporaryDirectory() as tmp:
        _run_dir, parts = _map_run(Path(tmp))
    ir = copy.deepcopy(parts["ir"])
    by_index = {step["step_index"]: step for step in ir["steps"]}
    spot = {"kind": FRAGILE_RUNG, "bounds": {"x": 16, "y": 100, "width": 200, "height": 40}}
    by_index[1].update(authored_rung=FRAGILE_RUNG, selector=dict(spot))   # the trial lock of "Go"
    by_index[2].update(authored_rung=FRAGILE_RUNG, selector=dict(spot))   # the one row "Save" matched
    by_index[3].update(authored_rung="vision_crop", selector={"kind": "vision_crop", "path": "crops/more.png"})
    view = locator_map_view(ir, parts["lines"], parts["table"], lambda observe: parts["xml"])
    names = view.get("names") or {}
    marks = {(word, row["step"]): (row["rung"], row["fragile"]) for word, rows in names.items() for row in rows}
    _expect(marks.get(("go", 1)) == (FRAGILE_RUNG, True) and marks.get(("save", 2)) == (FRAGILE_RUNG, True),
            f"AC-AS8.7: a lock's row and a match's row on the fragile rung have `fragile` true, got {marks}")
    _expect(names["go"][0]["selector"] == spot and names["go"][0]["replayed"] is True,
            f"AC-AS8.7: the fragile row is used: it holds its position selector and is replayed, got {names['go'][0]}")
    _expect(marks.get(("more", 3)) == ("vision_crop", False),
            f"AC-AS8.7: a vision_crop selector is not marked fragile, got {marks.get(('more', 3))}")
    others = {key: value for key, value in marks.items() if key not in (("go", 1), ("save", 2))}
    _expect(all(fragile is False for _rung, fragile in others.values()),
            f"AC-AS8.7: no other row is marked fragile, got {others}")
    _expect(shape_reason(LOCATOR_MAP, view) is None,
            f"AC-AS13.8: the view with fragile rows passes its shape check, got {shape_reason(LOCATOR_MAP, view)!r}")


def _selftest_shape() -> None:
    """AC-AS13.1: a missing key, another key, another order and a null where none is allowed each fail."""
    main = main_flow_view("ios", _plain_ir())
    setup = setup_arrival_view(_setup_ir(), _INTAKE, {}, "observe-0001.xml")
    with tempfile.TemporaryDirectory() as tmp:
        _run_dir, parts = _map_run(Path(tmp))
        located = locator_map_view(parts["ir"], parts["lines"], parts["table"], lambda observe: parts["xml"])
    rows_of = {MAIN_FLOW: lambda view: view["rows"], SETUP_ARRIVAL: lambda view: view["rows"],
               LOCATOR_MAP: lambda view: view["names"]["go"]}
    for name, view in ((MAIN_FLOW, main), (SETUP_ARRIVAL, setup), (LOCATOR_MAP, located)):
        _expect(shape_reason(name, view) is None, f"AC-AS13.1: {name} as built passes, got {shape_reason(name, view)!r}")

        def broken(change) -> str | None:
            copy = json.loads(json.dumps(view))
            change(rows_of[name](copy))
            return shape_reason(name, copy)

        def drop(rows):
            rows[0].pop(next(reversed(rows[0])))

        def reorder(rows):
            rows[0] = dict(reversed(list(rows[0].items())))

        for label, change in (("a missing key", drop), ("another key", lambda rows: rows[0].update(note="x")), ("another key order", reorder)):
            _expect(isinstance(broken(change), str), f"AC-AS13.1: {label} fails the shape check of {name}")
    nulls = (
        (MAIN_FLOW, main, lambda view: view["rows"][0].update(prose=None)),
        (MAIN_FLOW, main, lambda view: view["rows"][0].update(prose_ref=None)),
        (MAIN_FLOW, main, lambda view: view["rows"][0].update(gesture=None)),
        (MAIN_FLOW, main, lambda view: view.update(platform=None)),
        (SETUP_ARRIVAL, setup, lambda view: view["rows"][0].update(detail=None)),
        (SETUP_ARRIVAL, setup, lambda view: view["rows"][0].update(state=None)),
        (SETUP_ARRIVAL, setup, lambda view: view["rows"][1].update(selector=None)),
        (SETUP_ARRIVAL, setup, lambda view: view["rows"][3].update(gesture=None)),
        (SETUP_ARRIVAL, setup, lambda view: view["rows"][-1].update(detail=None)),
        (LOCATOR_MAP, located, lambda view: view["names"]["go"][0].update(selector=None)),
        (LOCATOR_MAP, located, lambda view: view["names"]["go"][0].update(source=None)),
        (LOCATOR_MAP, located, lambda view: view["names"]["items"][0].update(asserted_by=None)),
        (LOCATOR_MAP, located, lambda view: view["names"]["items"][0].update(step=None)),
    )
    for name, view, change in nulls:
        copy = json.loads(json.dumps(view))
        change(copy)
        _expect(isinstance(shape_reason(name, copy), str), f"AC-AS13.1: a null where none is allowed fails the shape check of {name}: {copy}")
    allowed = json.loads(json.dumps(main))
    allowed.update({FINGERPRINT: None})
    _expect(shape_reason(MAIN_FLOW, allowed) is None, "AC-AS13.2: a null fingerprint is not a shape failure")


def _meta(run: Path) -> dict:
    return json.loads((run / "author-meta.json").read_text(encoding="utf-8"))


def _selftest_unavailable() -> None:
    """AC-AS13.1: a view that fails its shape check, or cannot be written, leaves no file and is listed unavailable."""
    with tempfile.TemporaryDirectory() as tmp:
        run, parts = _map_run(Path(tmp))
        meta = _meta(run)
        meta.update(status="awaiting_review", unavailable=[{"name": "replay-log.jsonl", "reason": "kept from another record"}])
        _write(run / "author-meta.json", meta)
        result = write_views(run)
        _expect(result["views"] == list(VIEW_FILES) and all((run / name).is_file() for name in VIEW_FILES) and result["unavailable"] == [],
                f"AC-AS13.3: the three views are written from the run's records, got {result}")
        _expect(_meta(run).get("views") == list(VIEW_FILES) and _meta(run)["unavailable"] == [{"name": "replay-log.jsonl", "reason": "kept from another record"}],
                f"the meta names the three views and keeps another record's unavailable entry, got {_meta(run)}")
        on_disk = json.loads((run / SETUP_ARRIVAL).read_text(encoding="utf-8"))
        _expect(on_disk["rows"][-1]["detail"] == "observe-0001.xml" and on_disk["rows"][0]["row"] == "launch",
                f"AC-AS13.6: the arrival row names the observe of the first main step's act, got {on_disk['rows'][-1]}")
        # A shape failure: the first main step loses its prose. The earlier file must go, and the others stand.
        ir = json.loads(json.dumps(parts["ir"]))
        del ir["steps"][0]["prose"]
        (run / "author-ir.json").write_bytes(canonical_bytes(ir))
        result = write_views(run)
        meta = _meta(run)
        _expect(not (run / MAIN_FLOW).exists() and (run / SETUP_ARRIVAL).is_file() and (run / LOCATOR_MAP).is_file(),
                "AC-AS13.1(a): a view that fails its shape check leaves no file, an earlier one included")
        _expect({"name": MAIN_FLOW, "reason": "shape: row 0 prose is null"} in meta["unavailable"] and MAIN_FLOW not in meta["views"]
                and meta["views"] == [SETUP_ARRIVAL, LOCATOR_MAP],
                f"AC-AS13.1(b): the view is listed unavailable with its reason and not as written, got {meta}")
        _expect(meta.get("status") == "awaiting_review" and isinstance(meta.get(FINGERPRINT), str),
                f"AC-AS13.1(c): the run's status stands, and the fingerprint does not need the view, got {meta.get('status')!r}")
        # A view that cannot be written: the rename fails for one file.
        (run / "author-ir.json").write_bytes(canonical_bytes(parts["ir"]))
        real = os.replace

        def failing(src, dst, *args, **kwargs):
            if str(dst).endswith(LOCATOR_MAP):
                raise OSError("fixture: the rename fails")
            return real(src, dst, *args, **kwargs)

        os.replace = failing
        try:
            result = write_views(run)
        finally:
            os.replace = real
        meta = _meta(run)
        _expect(not (run / LOCATOR_MAP).exists() and not [item.name for item in run.iterdir() if item.name.endswith(".tmp")],
                "AC-AS13.1(a): a view that cannot be written leaves no file and no temporary file")
        other = {"name": "replay-log.jsonl", "reason": "kept from another record"}
        _expect(meta["unavailable"] == [other, {"name": LOCATOR_MAP, "reason": "error: OSError"}],
                f"F40, AC-AS13.1(b): the list holds this writing's entries only: {MAIN_FLOW} was written, so its old entry is gone, got {meta}")
        _expect(write_views(run)["unavailable"] == [] and _meta(run)["unavailable"] == [other],
                f"F40: once every view is written, no view is listed unavailable, got {_meta(run)['unavailable']}")
        _expect({"name": LOCATOR_MAP, "reason": "error: OSError"} in meta["unavailable"] and meta["views"] == [MAIN_FLOW, SETUP_ARRIVAL]
                and meta.get("status") == "awaiting_review", f"AC-AS13.1(b)(c): it is listed unavailable and the status stands, got {meta}")
        # Records the views need and the folder lacks: each view names what is missing.
        (run / "author-steps.jsonl").unlink()
        result = write_views(run)
        reasons = {item["name"]: item["reason"] for item in result["unavailable"]}
        _expect(result["views"] == [MAIN_FLOW] and reasons == {SETUP_ARRIVAL: "author-steps.jsonl missing", LOCATOR_MAP: "author-steps.jsonl missing"}
                and not (run / SETUP_ARRIVAL).exists(), f"a view whose record is missing is unavailable and names the record, got {result}")
        (run / "author-ir.json").unlink()
        result = write_views(run)
        _expect(result["views"] == [] and {item["name"] for item in result["unavailable"]} == {*VIEW_FILES, FINGERPRINT}
                and all(item["reason"] == "author-ir.json missing" for item in result["unavailable"])
                and not any((run / name).exists() for name in VIEW_FILES) and _meta(run).get(FINGERPRINT) is None,
                f"with no IR every view and the fingerprint are unavailable, got {result}")


CASES = (
    _selftest_main_flow_rows,
    _selftest_null_reasons,
    _selftest_fingerprint,
    _selftest_main_flow_file,
    _selftest_setup_arrival_rows,
    _selftest_locator_map,
    _selftest_locator_map_limits,
    _selftest_fragile_row,
    _selftest_shape,
    _selftest_unavailable,
)


def selftest() -> int:
    failed = 0
    for case in CASES:
        try:
            case()
        except AssertionError as exc:
            failed += 1
            print(f"[FAIL] {case.__name__}: {exc}", file=sys.stderr)
    if failed:
        print(f"selftest: FAIL (author_views, {failed} of {len(CASES)} cases)", file=sys.stderr)
        return 1
    print(f"selftest: PASS (author_views, {len(CASES)} cases)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
