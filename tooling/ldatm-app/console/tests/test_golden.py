#!/usr/bin/env python3
"""The golden rows, and what a row never holds (spec ldatm-console, AC-CN1.5, AC-CN1.7 and DR-CN4; FF-32.9 of ADR 0032).

Standard library only: python3 -B test_golden.py. Each file under fixtures/golden/ was written by hand from the spec
and the fixture folder it is named for: the rows the projection must give for that folder, in order, when every
page's address answers. A test here never writes a golden file.
"""
from __future__ import annotations

import json
import pathlib
import unittest

import bench
import limits
import project

KINDS = ("run", "stage", "turn", "thinking", "step", "refusal", "wait", "answer", "file", "replay", "ending", "note")
COMMON = ("key", "order", "kind", "at", "stage", "src")
# DR-CN4, "What a row never holds": a credential or a form token, under any name; a tool call's input, where a typed value could be.
NEVER_KEYS = ("token", "secret", "password", "credential", "csrf", "cookie", "authorization", "api_key", "input")
# ... and a screen's bytes or a page source, which start like this.
NEVER_STARTS = ("\x89PNG", "iVBORw0KGgo", "data:image", "<?xml", "<XCUIElementType", "<hierarchy")


def yes(address: str) -> bool:
    return True


def golden(name: str, folder: pathlib.Path = bench.GOLDEN) -> list[dict]:
    return json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))


def golden_problems(rows: list[dict], expected: list[dict]) -> list[str]:
    """Where a folder's rows differ from its golden rows: a row missing, a row not expected, a field that differs, the order."""
    got, want = {row["key"]: row for row in rows}, {row["key"]: row for row in expected}
    problems = [f"{key} is missing" for key in want if key not in got] + [f"{key} is not in the golden rows" for key in got if key not in want]
    for key in want:
        for field in sorted(set(want[key]) | set(got.get(key, want[key]))):
            if key in got and got[key].get(field, "(no field)") != want[key].get(field, "(no field)"):
                problems.append(f"{key}.{field} is {got[key].get(field, '(no field)')!r}, not {want[key].get(field, '(no field)')!r}")
    if not problems and [row["key"] for row in rows] != [row["key"] for row in expected]:
        problems.append(f"the order is {[row['key'] for row in rows]}")
    return problems


def values(value: object, path: str):
    """Every key and every leaf value in a row, with where it is."""
    if isinstance(value, dict):
        for key, inner in value.items():
            yield f"{path}.{key}", key, None
            yield from values(inner, f"{path}.{key}")
    elif isinstance(value, list):
        for index, inner in enumerate(value):
            yield from values(inner, f"{path}[{index}]")
    else:
        yield path, None, value


def row_problems(rows: list[dict]) -> list[str]:
    """AC-CN1.7 and DR-CN4: every row has the common fields and a kind of the list, and holds nothing a row never holds."""
    problems = []
    for row in rows:
        name = str(row.get("key"))
        if tuple(row)[:len(COMMON)] != COMMON:
            problems.append(f"{name} doesn't start with the fields {', '.join(COMMON)}")
        if row.get("kind") not in KINDS:
            problems.append(f"{name} has the kind {row.get('kind')!r}")
        for path, key, value in values(row, name):
            if key is not None and any(word in key.lower() for word in NEVER_KEYS):
                problems.append(f"{path} is a key a row never holds")
            if isinstance(value, (bytes, bytearray)):
                problems.append(f"{path} holds bytes")
            if isinstance(value, str) and len(value.encode("utf-8")) > limits.ROW_VALUE_BYTES:
                problems.append(f"{path} holds a value of {len(value.encode('utf-8'))} bytes")
            if isinstance(value, str) and value.startswith(NEVER_STARTS):
                problems.append(f"{path} holds a screen's bytes or a page source")
    return problems


class Golden(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.copies = bench.Copies()
        cls.runs = cls.copies.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.copies.__exit__(None, None, None)

    def test_the_golden_rows(self) -> None:
        """FF-32.9 (ADR 0032): each fixture run folder's projection equals its hand-written golden rows: an app run, a skill-path run, an iOS and an Android folder (AC-CN1.5, AC-CN1.7)."""
        self.assertEqual(sorted(path.stem for path in bench.GOLDEN.iterdir()), sorted(bench.FOLDERS))
        for name in bench.FOLDERS:
            rows = project.project(self.runs / name, yes)
            self.assertEqual(golden_problems(rows, golden(name)), [], name)
            self.assertEqual(json.loads(json.dumps(rows)), golden(name), name)
        kinds = {row["kind"] for name in bench.FOLDERS for row in golden(name)}
        self.assertEqual(kinds, set(KINDS), "a row kind of DR-CN4 that no golden file holds")
        self.assertEqual({golden(name)[0]["platform"] for name in bench.FOLDERS}, {"ios", "android", None})
        self.assertEqual({golden(name)[0]["src"] for name in bench.FOLDERS}, {"events", "files"})

    def test_the_golden_rows_bad_example(self) -> None:
        """FF-32.9 (ADR 0032): the golden rule fails on its bad example, a golden file with a changed state, a row too many and a row too few."""
        rows = project.project(self.runs / "intake-waiting", yes)
        self.assertEqual(golden_problems(rows, json.loads((bench.BAD / "golden_drift.json").read_text(encoding="utf-8"))), [
            "wait:approval:glance:2 is missing",
            "wait:approval:glance:1 is not in the golden rows",
            "stage:intake.state is 'needs_you', not 'running'",
        ])

    def test_what_a_row_never_holds(self) -> None:
        """AC-CN1.7 (ADR 0032): every row of every fixture folder has DR-CN4's common fields and a kind of its list, and holds no token, no credential, no screen's bytes and no value over 64 KB."""
        for name in bench.FOLDERS:
            rows = project.project(self.runs / name, yes)
            self.assertEqual(row_problems(rows), [], name)
            self.assertEqual(row_problems(golden(name)), [], name)
            text = json.dumps(rows)
            for token in sorted((self.runs / name).rglob("*.token")):
                self.assertNotIn(token.read_text(encoding="utf-8").strip(), text, token.name)
            self.assertNotIn("sha256", text, name)

    def test_what_a_row_never_holds_bad_example(self) -> None:
        """AC-CN1.7 (ADR 0032): the row rule fails on its bad example: a row with a token key, a value over 64 KB, a screen's bytes, a kind outside the list and no common fields."""
        rows = json.loads((bench.BAD / "row_holds.json").read_text(encoding="utf-8"))
        self.assertEqual(row_problems(rows), [
            "wait:ask:ask-0001:1.token is a key a row never holds",
            "wait:ask:ask-0001:1.form.csrf_token is a key a row never holds",
            "turn:4.text holds a value of 66000 bytes",
            "step:1.before holds a screen's bytes or a page source",
            "cost:1 has the kind 'cost'",
            "None doesn't start with the fields key, order, kind, at, stage, src",
            "None has the kind None",
        ])


if __name__ == "__main__":
    unittest.main()
