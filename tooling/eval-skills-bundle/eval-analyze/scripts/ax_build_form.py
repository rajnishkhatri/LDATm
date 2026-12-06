#!/usr/bin/env python3
"""Build the axial-coding form for one set and round (AC-X10, AC-X12, AC-X14).

Usage:  python3 ax_build_form.py --set SET [--round 1] [--binding PATH] [--out FILE]

It writes `<evidence_home>/sets/<set>/axial-coding-form-r<round>.html` from
assets/ax_form.src.html, embedding, as data only:
  - each included trace in reading order (#k), with its group, the pinned flag, the host's
    pipeline verdict (a host word), and its notes.csv row for the round, verbatim;
  - from proposals-r<round>.md: the draft groups and the notes the draft could not place
    (AC-X14), each with its draft hash, and the draft class reasons (AC-X6), all model drafts.
Rows, marks and decisions are not embedded: the page reads them live from ax_serve.py, so it
never holds a stale copy of the ledger or labels.csv. It opens no trace file.

It refuses to build when a draft group cites no member note (AC-X2), names a trace outside
the set, or is not marked as a model's draft. Rebuilding mid-round is safe (AC-X13): the
record is the log, and the page reads it back on load.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True
if (_here := __import__("os").path.dirname(__import__("os").path.abspath(__file__))) not in sys.path:
    sys.path.insert(0, _here)  # the sibling scripts import under python -I (or -P) too

import argparse
import json
import pathlib
import re
import tomllib

import ax_log

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE.parent / "assets" / "ax_form.src.html"
PLACEHOLDER = "__AX_DATA__"


def host_verdict(tags: str) -> str:
    m = re.search(r"verdict\.json:verdict=([A-Z_]+)", tags or "")
    return m.group(1) if m else ""


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the axial-coding form")
    ap.add_argument("--set", required=True)
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--binding", default="", help="path to .eval/binding.toml (default: found from the working directory)")
    ap.add_argument("--out", default="", help="write here instead of the set's folder (a scratch copy, say)")
    a = ap.parse_args()
    try:
        info = ax_log.SetInfo(ax_log.load_binding(pathlib.Path(a.binding) if a.binding else None), a.set)
    except ax_log.SetupError as exc:
        print(f"ax_build_form: {exc}", file=sys.stderr)
        return 2
    st = tomllib.loads(info.set_toml.read_text(encoding="utf-8")) if info.set_toml.is_file() else {}
    pin = st.get("pin", {})
    pinned_group = f"{pin.get('agent')}|{pin.get('model')}|{pin.get('version')}" if pin else ""
    notes = ax_log.read_notes(info, a.round)
    traces = []
    for k, r in enumerate(info.sample_rows, 1):
        n = notes.get(r["trace_id"], {})
        traces.append({
            "k": k,
            "trace_id": r["trace_id"],
            "group": r.get("group", ""),
            "pinned": bool(pinned_group) and r.get("group") == pinned_group and r.get("version_status") == "clean",
            "host_verdict": host_verdict(r.get("host_tags", "")),
            "reader_label": n.get("reader_label", ""),
            "note": n.get("note", ""),
            "second_note": n.get("second_note", ""),
            "first_bad_stage": n.get("first_bad_stage", ""),
            "last_good_stage": n.get("last_good_stage", ""),
        })
    missing = [t["trace_id"] for t in traces if not t["reader_label"]]
    if missing:
        print(f"ax_build_form: {len(missing)} included trace(s) have no round-{a.round} note row: {', '.join(missing[:3])}. "
              "Axial coding starts once every included trace is read and noted (AC-X1).", file=sys.stderr)
        return 1
    prop = ax_log.load_proposals(info, a.round)
    probs = ax_log.proposals_problems(info, prop, notes)
    if probs:
        for p in probs:
            print(f"ax_build_form: {prop['path'].name}: {p}", file=sys.stderr)
        return 1
    groups = [{**it, "draft_sha256": ax_log.draft_sha(it)} for it in prop["items"]]
    data = {
        "set": info.name,
        "round": a.round,
        "built_at": ax_log.now_iso(),
        "stages": info.binding["stages"],
        "pinned_group": pinned_group,
        "traces": traces,
        "reasons": prop["reasons"],
        "reasons_from": prop["path"].name if prop["reasons"] else "",
        "groups": groups,
        "groups_drafted_by": prop["drafted_by"],
        "groups_from": prop["path"].name if groups else "",
    }
    raw = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    src = SRC.read_text(encoding="utf-8")
    if src.count(PLACEHOLDER) != 1:
        print(f"ax_build_form: {SRC.name} must hold the data placeholder exactly once", file=sys.stderr)
        return 2
    out = pathlib.Path(a.out) if a.out else info.dir / f"axial-coding-form-r{a.round}.html"
    out.write_text(src.replace(PLACEHOLDER, raw), encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size} bytes): {len(traces)} traces, {len(groups)} draft group(s) and unplaced note(s), "
          f"draft reasons for {len(prop['reasons'])} row(s) or group(s)")
    print(f"serve it with: python3 {HERE / 'ax_serve.py'} --set {info.name} --round {a.round}"
          + (f" --binding {a.binding}" if a.binding else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
