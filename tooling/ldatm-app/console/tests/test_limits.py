#!/usr/bin/env python3
"""FF-32.17 (ADR 0032): the console's numbers are in one place. Standard library only: python3 -B test_limits.py"""
from __future__ import annotations

import ast
import pathlib
import re
import unittest

import bench

PY = bench.CONSOLE / "limits.py"
MJS = bench.STATIC / "limits.mjs"
# DR-CN13's rows, by the name each has in the two files. A name dropped from a file fails the test.
TABLE = (
    "COMMAND_BODY_BYTES", "OPEN_STREAMS", "ROWS_PER_REPLY", "RUN_POLL_MS", "RUN_LIST_POLL_S", "STREAM_COMMENT_S",
    "RECONNECTING_AFTER_S", "NO_SIGNAL_AFTER_S", "FALLBACK_REQUEST_S", "QUIET_S", "RUNS_LISTED", "LIVE_VIEWERS",
    "FOLLOW_THRESHOLD_PX", "ANNOUNCE_EVERY_S", "COMMAND_FIRST_ANSWER_S", "RUN_WAIT_S", "STOP_CONFIRM_S", "OLD_FORM_STOPS_WITHIN_S",
)
PAGE_LINE = re.compile(r"export const ([A-Z][A-Z0-9_]*) = (\d+(?:\.\d+)?);")
PAGE_NUMBER = re.compile(r"(?<![\w.$])(\d+(?:\.\d+)?)(?![\w.])")
PAGE_CONSTANT = re.compile(r"\bconst\s+[A-Z][A-Z0-9_]*\s*=\s*(\d+(?:\.\d+)?)\s*;")
# A keyword argument with one of these words in its name is a limit, whatever its size.
LIMIT_WORDS = ("timeout", "interval", "every", "seconds", "delay", "cap", "max", "limit", "wait")


def python_limits(path: pathlib.Path) -> tuple[dict[str, float], list[str]]:
    """The names and numbers of a limits module, and what in it is not one name and one plain number."""
    values: dict[str, float] = {}
    problems: list[str] = []
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue  # the docstring
        plain = isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Constant)
        if not plain or isinstance(node.value.value, bool) or not isinstance(node.value.value, (int, float)):
            problems.append(f"{path.name}:{node.lineno} is not one name and one plain number")
            continue
        if node.targets[0].id in values:
            problems.append(f"{path.name}:{node.lineno} names {node.targets[0].id} twice")
        values[node.targets[0].id] = node.value.value
    return values, problems


def page_limits(path: pathlib.Path) -> tuple[dict[str, float], list[str]]:
    values: dict[str, float] = {}
    problems: list[str] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("//"):
            continue
        match = PAGE_LINE.fullmatch(line)
        if match is None:
            problems.append(f"{path.name}:{number} is not one name and one plain number")
            continue
        if match.group(1) in values:
            problems.append(f"{path.name}:{number} names {match.group(1)} twice")
        values[match.group(1)] = float(match.group(2))
    return values, problems


def parity_problems(py: pathlib.Path, mjs: pathlib.Path) -> list[str]:
    """What keeps the two limits files from being equal: an empty list when they are."""
    ours, problems = python_limits(py)
    theirs, more = page_limits(mjs)
    problems += more
    for name in sorted(set(ours) | set(theirs)):
        if name not in ours or name not in theirs:
            problems.append(f"{name} is in one limits file only")
        elif float(ours[name]) != theirs[name]:
            problems.append(f"{name} is {ours[name]} in {py.name} and {theirs[name]:g} in {mjs.name}")
    problems += [f"{name}, a row of DR-CN13, is missing" for name in TABLE if name not in ours]
    return problems


def forms(limits: dict[str, float]) -> tuple[set[float], set[float]]:
    """The values a literal must not repeat: (the ones of two digits or more, in each unit a file might write; the single digits)."""
    wide: set[float] = set()
    for name, value in limits.items():
        wide.add(float(value))
        if name.endswith("_S"):
            wide.add(float(value) * 1000)
        if name.endswith("_MS"):
            wide.add(float(value) / 1000)
        if name.endswith("_BYTES"):
            wide.add(float(value) / 1024)
    small = {value for value in wide if value == int(value) and 0 < value < 10}
    return wide - small, small


def python_literals(path: pathlib.Path, wide: set[float], small: set[float]) -> list[str]:
    """Numbers in a Python file that repeat a limit. A single digit can't be told from a count, so it is caught only
    where it stands as a limit: the value of a constant, or of a keyword argument named like a time or a cap."""
    problems: list[str] = []
    tree = ast.parse(path.read_text(encoding="utf-8"))
    as_limit: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) and t.id.isupper() for t in node.targets):
            as_limit.add(id(node.value))
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id.isupper() and node.value is not None:
            as_limit.add(id(node.value))
        if isinstance(node, ast.keyword) and node.arg is not None and any(word in node.arg.lower() for word in LIMIT_WORDS):
            as_limit.add(id(node.value))
    numbers = [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and not isinstance(n.value, bool) and isinstance(n.value, (int, float))]
    for node in sorted(numbers, key=lambda n: (n.lineno, n.col_offset)):
        value = float(node.value)
        if value in wide or (value in small and id(node) in as_limit):
            problems.append(f"{path.name}:{node.lineno} holds {node.value}, one of the limits' numbers")
    return problems


def page_literals(path: pathlib.Path, wide: set[float], small: set[float]) -> list[str]:
    problems: list[str] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        code = line.split("//", 1)[0]
        constant = PAGE_CONSTANT.search(code)
        for found in PAGE_NUMBER.findall(code):
            if float(found) in wide or (float(found) in small and constant is not None and constant.group(1) == found):
                problems.append(f"{path.name}:{number} holds {found}, one of the limits' numbers")
    return problems


def literal_problems(python: list[pathlib.Path], page: list[pathlib.Path]) -> list[str]:
    wide, small = forms(python_limits(PY)[0])
    problems: list[str] = []
    for path in python:
        problems += python_literals(path, wide, small)
    for path in page:
        problems += page_literals(path, wide, small)
    return problems


class Limits(unittest.TestCase):
    def test_parity(self) -> None:
        """FF-32.17 (ADR 0032): limits.py and static/limits.mjs hold the same names and numbers, DR-CN13's rows among them."""
        self.assertEqual(parity_problems(PY, MJS), [])

    def test_parity_bad_example(self) -> None:
        """FF-32.17 (ADR 0032): the parity check fails on its bad example, a page file with one number changed and one name dropped."""
        problems = parity_problems(PY, bench.BAD / "limits_changed.mjs")
        self.assertIn("OPEN_STREAMS is 8 in limits.py and 9 in limits_changed.mjs", problems)
        self.assertIn("QUIET_S is in one limits file only", problems)
        self.assertIn("limits_changed.mjs:7 is not one name and one plain number", problems)

    def test_no_literal_elsewhere(self) -> None:
        """FF-32.17 (ADR 0032): no other module of the server or the page holds one of the limits' numbers as a literal."""
        python = [p for p in bench.server_code() if p != PY]
        page = [p for p in bench.page_code() if p != MJS]
        self.assertEqual(literal_problems(python, page), [])

    def test_no_literal_bad_examples(self) -> None:
        """FF-32.17 (ADR 0032): the literal check fails on its bad examples, one in Python and one for the page."""
        problems = literal_problems([bench.BAD / "limit_literal.py"], [bench.BAD / "limit_literal.mjs"])
        self.assertEqual(problems, [
            "limit_literal.py:4 holds 8, one of the limits' numbers",
            "limit_literal.py:8 holds 3600, one of the limits' numbers",
            "limit_literal.py:9 holds 5, one of the limits' numbers",
            "limit_literal.py:10 holds 0.5, one of the limits' numbers",
            "limit_literal.mjs:2 holds 8, one of the limits' numbers",
            "limit_literal.mjs:5 holds 15000, one of the limits' numbers",
        ])

    def test_a_count_is_not_a_limit(self) -> None:
        """FF-32.17 (ADR 0032): a single digit used as a count is left alone, so the rule can be kept."""
        wide, small = forms(python_limits(PY)[0])
        self.assertEqual(python_literals(bench.BAD / "limit_literal.py", wide, small)[0], "limit_literal.py:4 holds 8, one of the limits' numbers")
        self.assertNotIn("limit_literal.py:6", " ".join(python_literals(bench.BAD / "limit_literal.py", wide, small)))


if __name__ == "__main__":
    unittest.main()
