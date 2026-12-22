#!/usr/bin/env python3
"""The eighteen fixture run folders (spec ldatm-console, AC-CN5.28; the plan's section 3; ADR 0032).

Standard library only: python3 -B test_fixtures.py. Every file under fixtures/runs/ is made up. The helpers' own
checker accepts each folder's intake, meta, verdict and trace files, and the rules of `validateRow`, read from
src/wire/events.ts, hold for every events row but the damaged folder's.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

import bench
import pictures

APP = bench.CONSOLE.parent
EVENTS_TS = APP / "src" / "wire" / "events.ts"
CHECKER = APP.parent / "ldatm-skills-bundle" / "_ldatm" / "schema_check.py"
CHECKED = {"intake.json": "intake", "author-meta.json": "author-meta", "verdict.json": "verdict", "navigation-trace.json": "navigation-trace"}
MADE_UP_MODELS = {"model-x", "model-y", "none", None}
PNG_HEAD = b"\x89PNG\r\n\x1a\n"


def names_in(text: str, constant: str) -> list[str]:
    """The strings of `export const <constant> = [ ... ] as const` in the app's events module."""
    found = re.search(rf"export const {constant} = \[(.*?)\] as const", text, re.S)
    assert found is not None, constant
    return re.findall(r'"([^"]+)"', found.group(1))


def row_fields(text: str) -> dict[str, tuple[list[str], list[str]]]:
    """Each row type's required and optional fields, from `ROW_FIELDS`."""
    body = text[text.index("export const ROW_FIELDS"):]
    body = body[: body.index("\n};")]
    out = {}
    for kind, required, optional in re.findall(r"^\s+(\w+): \{ required: \[(.*?)\], optional: \[(.*?)\] \},$", body, re.M):
        out[kind] = (re.findall(r'"([^"]+)"', required), re.findall(r'"([^"]+)"', optional))
    return out


class Rules:
    """`validateRow` of src/wire/events.ts, with its lists read from that file."""

    def __init__(self) -> None:
        text = EVENTS_TS.read_text(encoding="utf-8")
        self.types, self.common, self.stages = names_in(text, "ROW_TYPES"), names_in(text, "COMMON_FIELDS"), names_in(text, "STAGE_NAMES")
        self.fields = row_fields(text)
        self.schema = int(re.search(r"export const EVENTS_SCHEMA = (\d+);", text).group(1))

    def problems(self, row: object) -> list[str]:
        if not isinstance(row, dict):
            return ["a row is a JSON object"]
        whole = lambda value, least: isinstance(value, int) and not isinstance(value, bool) and value >= least  # noqa: E731
        out = []
        if row.get("schema") != self.schema:
            out.append(f"schema is not {self.schema}")
        if not isinstance(row.get("run_id"), str) or row.get("run_id") == "":
            out.append("run_id is missing or not a non-empty string")
        if not whole(row.get("seq"), 1):
            out.append("seq is not an integer from 1")
        if not isinstance(row.get("at"), str) or row.get("at") == "":
            out.append("at is missing")
        if row.get("stage") not in self.stages:
            out.append("stage is not one of the five")
        if not whole(row.get("segment"), 1):
            out.append("segment is not an integer from 1")
        if row.get("type") not in self.types:
            return out + [f"type {row.get('type')} is not one of the ten"]
        required, optional = self.fields[row["type"]]
        out += [f"{row['type']} lacks {key}" for key in required if key not in row]
        known = {*self.common, *required, *optional}
        return out + [f"{row['type']} has no field {key}" for key in row if key not in known]


def files_of(name: str) -> list[pathlib.Path]:
    return sorted(p for p in (bench.RUNS / name).rglob("*") if p.is_file())


class Fixtures(unittest.TestCase):
    def test_the_eighteen_folders(self) -> None:
        """AC-CN5.28 (ADR 0032): fixtures/runs/ holds the plan's eighteen folders and nothing else."""
        self.assertEqual(len(bench.FOLDERS), 18)
        self.assertEqual(sorted(p.name for p in bench.RUNS.iterdir()), sorted(bench.FOLDERS))

    def test_the_helpers_checker_accepts_each_file(self) -> None:
        """AC-CN5.28 (ADR 0032): schema_check.py accepts every fixture's intake, meta, verdict and trace file."""
        checked = 0
        for name in bench.FOLDERS:
            for path in files_of(name):
                if path.name in CHECKED and path.parent.name == name:
                    done = subprocess.run([sys.executable, "-B", str(CHECKER), "check", CHECKED[path.name], str(path)], capture_output=True, text=True)
                    self.assertEqual(done.returncode, 0, f"{name}/{path.name}: {done.stderr}")
                    checked += 1
        self.assertGreaterEqual(checked, 30)

    def test_the_rule_lists_are_read_from_the_app(self) -> None:
        """AC-CN1.6 (ADR 0032): the row rules are read from src/wire/events.ts: schema 1, ten types, five stages."""
        rules = Rules()
        self.assertEqual((rules.schema, len(rules.types), len(rules.stages), sorted(rules.fields)), (1, 10, 5, sorted(rules.types)))
        self.assertEqual(rules.problems({"schema": 1, "run_id": "r", "seq": 1, "at": "t", "type": "paused", "stage": "author", "segment": 1,
                                         "kind": "ask", "extra": 1}), ["paused lacks open_id", "paused has no field extra"])

    def test_every_events_row_is_valid(self) -> None:
        """AC-CN1.6 (ADR 0032): validateRow's rules hold for every events row of every folder but the damaged one."""
        rules, files = Rules(), 0
        for name in bench.FOLDERS:
            path = bench.RUNS / name / "run-events.jsonl"
            if name == "damaged" or not path.is_file():
                continue
            files += 1
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            for n, row in enumerate(rows, 1):
                self.assertEqual(rules.problems(row), [], f"{name} row {n}")
                self.assertEqual((row["seq"], row["run_id"]), (n, name))
        self.assertEqual(files, 12)

    def test_the_damaged_folder_is_damaged(self) -> None:
        """AC-CN1.1 (ADR 0032): the damaged folder has a cut last line, an unknown row type and a schema number of 2."""
        lines = (bench.RUNS / "damaged" / "run-events.jsonl").read_text(encoding="utf-8").splitlines()
        rules, bad = Rules(), []
        for line in lines:
            try:
                bad += rules.problems(json.loads(line))
            except ValueError:
                bad.append("a line that doesn't parse")
        self.assertEqual(bad, ["type token_usage is not one of the ten", "schema is not 1", "a line that doesn't parse"])
        self.assertFalse((bench.RUNS / "damaged" / "run-events.jsonl").read_text(encoding="utf-8").endswith("\n"))

    def test_nothing_real_is_in_a_fixture(self) -> None:
        """AC-CN5.27 (ADR 0032): no fixture file holds a path of this Mac, a secret's value or a model's real name; a token file holds a made-up value."""
        home = str(pathlib.Path.home())
        tokens = 0
        for name in bench.FOLDERS:
            for path in files_of(name):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn(home, text, path)
                self.assertNotIn("/Users/", text, path)
                self.assertNotRegex(text, r"(?i)(password|secret|api[_-]?key)\s*[=:]\s*\S", path)
                if path.suffix == ".token":
                    tokens += 1
                    self.assertRegex(text, r"^made-up-[a-z-]+-not-a-secret\n$", path)
            for file, key in (("author-meta.json", "model"),):
                path = bench.RUNS / name / file
                if path.is_file():
                    self.assertIn(json.loads(path.read_text(encoding="utf-8")).get(key), MADE_UP_MODELS, path)
        self.assertEqual(tokens, 4)

    def test_no_picture_is_committed(self) -> None:
        """AC-CN5.28 (ADR 0032): no fixture folder holds a picture; each is made by the script in a test's own copy."""
        self.assertEqual([p for p in bench.RUNS.rglob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg")], [])

    def test_the_script_makes_each_named_picture(self) -> None:
        """AC-CN5.28 (ADR 0032): the script makes every screen a fixture's step file names, but the damaged folder's missing one."""
        with tempfile.TemporaryDirectory() as temp:
            for name in bench.FOLDERS:
                run_dir = bench.copy_of(name, pathlib.Path(temp))
                steps = run_dir / "author-steps.jsonl"
                named = [json.loads(line).get("screenshot") for line in steps.read_text(encoding="utf-8").splitlines()] if steps.is_file() else []
                named = sorted(shot for shot in named if shot)
                made = sorted(str(p.relative_to(run_dir)) for p in run_dir.rglob("*.png"))
                self.assertEqual(made, [] if name == "damaged" else named, name)
                for shot in made:
                    data = (run_dir / shot).read_bytes()
                    self.assertTrue(data.startswith(PNG_HEAD), shot)
                    self.assertLess(len(data), 2048, shot)
        self.assertEqual(sorted(pictures.PICTURES), sorted(n for n in bench.FOLDERS if pictures.PICTURES.get(n)))

    def test_a_picture_has_its_shape(self) -> None:
        """AC-CN1.32 (ADR 0032): a made picture is one colour, with a phone's or a tablet's width and height in its header."""
        for shape, (width, height) in pictures.SHAPES.items():
            data = pictures.png(width, height, (10, 20, 30))
            self.assertEqual((int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")), (width, height), shape)
        self.assertLess(pictures.SHAPES["phone"][0] / pictures.SHAPES["phone"][1], pictures.SHAPES["tablet"][0] / pictures.SHAPES["tablet"][1])


if __name__ == "__main__":
    unittest.main()
