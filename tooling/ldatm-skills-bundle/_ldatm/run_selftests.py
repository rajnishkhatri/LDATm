#!/usr/bin/env python3
"""Merge-gate runner for the four _ldatm helper selftests.

Exit 0 only when schema_check, intake_form, resolve_studio, and report_build
each exit 0. Stdlib only; bytecode disabled.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HELPERS = ("schema_check.py", "intake_form.py", "resolve_studio.py", "report_build.py", "replay_runtime.py")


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
    print("selftests: PASS (schema_check, intake_form, resolve_studio, report_build, replay_runtime)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
