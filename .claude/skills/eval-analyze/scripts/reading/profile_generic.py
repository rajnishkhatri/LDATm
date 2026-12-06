"""Host profile `generic`: the reading page for any host with one folder per trace.

It knows nothing about the host's file shapes beyond the binding. For each [chain] stage, in
stage order, it shows each output the binding names:
  - a `.json` file as a table of every field (nested keys joined with dots);
  - each line of a `.jsonl` file as a table of its fields, linked to the script lines that
    name each field;
  - the file a `file:json.path` output names (the authored script, say): a Python file in
    parts cut at each top-level function, with a table of a top-level STEPS list if it has one;
    any other file as its text, in the raw section.
Every raw file is also on the page, folded. The walkthrough layer holds only the query's own
parts when the query is markdown with "Steps", "Prerequisites" or "Expected" headings, and the
other traces that ran the same query. Values only: it writes nothing about a trace.
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from . import core
from .core import flatten, load_json
from .profile_ldatm import parse_markdown_test

NAME = "generic"
SECRET_KEY = re.compile(r"(credential|secret|token|password|passwd|api[_-]?key|private[_-]?key)", re.I)


class Profile:
    name = NAME

    def __init__(self, ctx: core.Context):
        self.ctx = ctx
        self.scrub = core.Scrubber(ctx, {}, SECRET_KEY)

    def who(self, key):
        if key == "query":
            return ("host", f"The query: the input this trace ran, read from {self.ctx.trace.get('query_at', 'the binding')}. It is the file's text today.")
        if key == "script":
            return ("agent", "The file a 'file:json.path' output names.")
        return ("trace file", "One of this stage's outputs, as the binding's [chain.outputs] names it.")

    def recording_notes(self, ctx, folder):
        return []

    def stage_views(self, ctx, folder, script_path, fp_counts, name_counts, n, frames_dir, script_output):
        views = {s: [] for s in ctx.stages}
        script_lines, script_views = None, []
        if script_output and script_path is not None and script_path.is_file() and not ctx.excluded_file(script_path) \
                and script_path.suffix == ".py":
            try:
                tree = ast.parse(script_path.read_text(encoding="utf-8"))
            except SyntaxError:
                tree = None
            if tree is not None:
                st = core.steps_table(tree)
                if st:
                    script_views.append(st)
                cv, script_lines = core.script_view(script_path, fp_counts, name_counts, f"code-{n}")
                script_views.append(cv)
        for s in ctx.stages:            # in the binding's order: stage by stage, output by output
            for o in ctx.outputs[s]:
                if ":" in o:
                    if script_output and o == script_output[1]:
                        views[s].extend(script_views)
                    continue
                p = folder / o
                if not p.is_file() or ctx.excluded_file(p):
                    continue
                if p.suffix == ".json":
                    left = []
                    try:
                        d = self.scrub(load_json(p), "", left)
                    except json.JSONDecodeError:
                        continue
                    views[s].append({"type": "kv", "title": f"{o}, as a table", "who": "trace file", "rows": flatten(d),
                                     "note": "Every field, nested keys joined with dots. Left out by the presenter: " + (", ".join(left) or "nothing")})
                elif p.suffix == ".jsonl":
                    lines = [ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
                    for i, ln in enumerate(lines, 1):
                        left = []
                        try:
                            rec = self.scrub(json.loads(ln), f"line{i}", left)
                        except json.JSONDecodeError:
                            continue
                        if not isinstance(rec, dict):
                            continue
                        rows = [[k, core.fmt(x), core.field_lines(script_lines, k)] for k, x in rec.items()]
                        views[s].append({"type": "fields", "title": f"{o}, line {i} of {len(lines)}: every field, in the file's order",
                                         "who": "trace file", "code": f"code-{n}" if script_lines else None,
                                         "note": "Values copied from the file. The last column links to the lines of the script where the field's name appears in quotes." + (" Left out by the presenter: " + ", ".join(left) if left else ""),
                                         "rows": rows})
        return views

    def walkthrough(self, data):
        out = {}
        for t in data["traces"]:
            md = parse_markdown_test(t["query"].get("text", ""), t["query"]["label"])
            twins = [{"n": x["n"], "order": x["order"], "trace_id": x["trace_id"]}
                     for x in data["traces"] if x["query"]["label"] == t["query"]["label"] and x["n"] != t["n"]]
            out[t["trace_id"]] = {
                "input": {"test_title": md["title"], "prereqs": md["prereqs"], "goal_steps": md["goal_steps"],
                          "expected": md["expected"], "twins": twins},
                "steps": {"setup_steps": [], "try_steps": [], "screen_menus": []},
            }
        return out

    def page_profile(self, data):
        fails = data.get("fails_when", {})
        return {"profile": NAME, "stage_names": {s: s for s in data["stages"]},
                "gets": {s: fails.get(s, "") for s in data["stages"]}, "simulator": False, "simulator_note": ""}
