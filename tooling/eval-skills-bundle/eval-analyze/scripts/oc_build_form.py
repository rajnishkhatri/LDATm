#!/usr/bin/env python3
"""Build the open-coding form for one set and round (AC-N3, AC-N8 to AC-N11 of the wave-1 spec).

Usage:  python3 oc_build_form.py --set SET [--round 1] [--profile generic|ldatm] [--binding PATH] [--out FILE]

One command builds the page straight from the set's trace folders. The set and the round
are parameters, and no path in the code names a set (W55 problem 1). It reads:
  - the binding (found by walking up from the working directory, or --binding);
  - sample.csv of the set (only included traces, in its order);
  - each included trace's folder under trace_source, through the host profile, skipping
    every excluded file and never following a field that names one (AC-T1);
  - prompt-versions.md, for each clean version's label.
It writes `<evidence_home>/sets/<set>/open-coding-form-r<round>.html` (or --out) and nothing else.

The page holds four data blocks, then the form's code (assets/oc_form.src.html):
  data          each trace in reading order: agent_under_test, the query in full, each
                [chain] stage's outputs in stage order, then the host tags (AC-N3);
  repeats       a fingerprint per part of each authored script, so a part shown before is
                marked "same as trace N";
  walkthrough   the host profile's plain-English layer: values from the trace's files only;
  profile       the stage names and each stage's one-line role.
No block holds a model's words about a trace. The builder refuses to write a walkthrough
that holds a statement about a trace (headline, root cause, "Worked", "FAILED", ...).

--profile names how the host's run folders are read: `generic` (the default) shows each
[chain.outputs] file as the binding names it; `ldatm` is the wave-1 pilot host's profile.
Rebuilding mid-round is safe: the record is the log, which the page reads back on load
(AC-X13 holds for this form in the same way).
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True
if (_here := __import__("os").path.dirname(__import__("os").path.abspath(__file__))) not in sys.path:
    sys.path.insert(0, _here)  # the sibling scripts import under python -I (or -P) too

import argparse
import hashlib
import json
import pathlib
import tempfile

import oc_log
from reading import PROFILES, core, load_profile

HERE = pathlib.Path(__file__).resolve().parent
SOURCE = HERE.parent / "assets" / "oc_form.src.html"
MARKERS = ("<!--DATA-->", "<!--REPEATS-->", "<!--WALKTHROUGH-->", "<!--PROFILE-->")


def build(binding_path: pathlib.Path, set_name: str, round_n: int, profile: str) -> tuple[str, dict]:
    """The built page's text and its data block, for one set and round."""
    ctx = core.Context(binding_path, set_name, round_n)
    prof = load_profile(profile)(ctx)
    with tempfile.TemporaryDirectory() as frames:
        data = core.build_data(ctx, prof, frames_dir=pathlib.Path(frames))
    walk = prof.walkthrough(data)
    blocks = {
        "<!--DATA-->": core.data_block(data),
        "<!--REPEATS-->": core.repeats_block(data),
        "<!--WALKTHROUGH-->": core.walkthrough_block(walk),
        "<!--PROFILE-->": core.profile_block(prof, data),
    }
    src = SOURCE.read_text(encoding="utf-8")
    for marker in MARKERS:
        if src.count(marker) != 1:
            raise core.SetupError(f"{SOURCE.name} needs exactly one {marker}")
    out = src
    for marker in MARKERS:
        out = out.replace(marker, blocks[marker])
    return out, data


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the open-coding form for one set and round")
    ap.add_argument("--set", required=True)
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--profile", default="generic", choices=PROFILES)
    ap.add_argument("--binding", default="", help="path to .eval/binding.toml (default: found from the working directory)")
    ap.add_argument("--out", default="", help="write here instead of the set's folder (a scratch copy, say)")
    args = ap.parse_args()
    try:
        binding_path = pathlib.Path(args.binding) if args.binding else oc_log.find_binding()
        info = oc_log.SetInfo(oc_log.load_binding(binding_path), args.set)
        page, data = build(binding_path, args.set, args.round, args.profile)
    except (oc_log.SetupError, core.SetupError) as exc:
        print(f"oc_build_form: {exc}", file=sys.stderr)
        return 2
    ids = [t["trace_id"] for t in data["traces"]]
    if ids != info.trace_ids:
        print(f"oc_build_form: the page's {len(ids)} traces are not sample.csv's {len(info.trace_ids)} included traces in order", file=sys.stderr)
        return 1
    if data["sample_sha256"] != info.sample_sha256:
        print("oc_build_form: the page was built from another sample.csv", file=sys.stderr)
        return 1
    target = pathlib.Path(args.out) if args.out else info.dir / f"open-coding-form-r{args.round}.html"
    target.write_text(page, encoding="utf-8")
    raw = page.encode("utf-8")  # the size in bytes, as on disk: len(page) counts characters
    digest = hashlib.sha256(raw).hexdigest()
    print(f"wrote {target}: {len(raw):,} bytes, sha256 {digest[:12]}…, {len(ids)} traces, profile {args.profile}")
    print(f"serve it with: python3 {HERE / 'oc_serve.py'} --set {info.name} --round {args.round}"
          + (f" --binding {binding_path}" if args.binding else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
