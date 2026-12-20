#!/usr/bin/env python3
"""Merge-gate runner for the _ldatm helper selftests.

Exit 0 only when every helper in HELPERS exits 0. Stdlib only; bytecode disabled.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HELPERS = (
    "schema_check.py",
    "intake_form.py",
    "ladder_index.py",
    "resolve_studio.py",
    "report_build.py",
    "replay_runtime.py",
    "author_observe_act.py",
    "author_stamp.py",
    "author_carry.py",
    "author_forms.py",
    "author_reading.py",
    "author_walk.py",
    "author_views.py",
    "author_memory.py",
    "stage_tally.py",
    "stage_contract.py",
)


def main() -> int:
    here = Path(__file__).resolve().parent
    failed = 0
    for name in HELPERS:
        proc = subprocess.run([sys.executable, "-B", str(here / name), "selftest"])
        if proc.returncode != 0:
            failed += 1
            print(f"[FAIL] {name} exited {proc.returncode}", file=sys.stderr)
    if failed:
        print(f"selftests: FAIL ({failed} helper(s))", file=sys.stderr)
        return 2
    print("selftests: PASS (" + ", ".join(HELPERS) + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())
