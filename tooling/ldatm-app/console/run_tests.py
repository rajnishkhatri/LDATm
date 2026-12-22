#!/usr/bin/env python3
"""Run every test of the console: the Python tests, then the page's tests under Node.

Standard library only. No key, no device, no browser:

    python3 -B tooling/ldatm-app/console/run_tests.py

The Python tests are tests/test_*.py. The page's tests are tests/*.test.mjs, run by `node --test`; they import the
page's modules as they are, with no build step. Exit 0 only when both halves pass.
"""
from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TESTS = HERE / "tests"


def python_half() -> tuple[bool, int]:
    suite = unittest.TestLoader().discover(str(TESTS), pattern="test_*.py", top_level_dir=str(TESTS))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return result.wasSuccessful(), result.testsRun


def page_half() -> tuple[bool, int]:
    files = sorted(TESTS.glob("*.test.mjs"))
    if not files:
        return True, 0
    node = shutil.which("node")
    if node is None:
        print("run_tests: node was not found, and the page's tests need it", file=sys.stderr)
        return False, len(files)
    done = subprocess.run([node, "--test", *(str(f) for f in files)], cwd=HERE)
    return done.returncode == 0, len(files)


def main() -> int:
    python_ok, python_count = python_half()
    page_ok, page_files = page_half()
    verdict = "PASS" if python_ok and page_ok else "FAIL"
    print(f"console tests: {verdict} ({python_count} Python tests {'ok' if python_ok else 'failed'}; {page_files} page test files {'ok' if page_ok else 'failed'})")
    return 0 if python_ok and page_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
