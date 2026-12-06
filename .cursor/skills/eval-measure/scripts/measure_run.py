#!/usr/bin/env python3
"""measure_run.py: eval-measure's one writing script (wave 2a).

Subcommands:

  split     write split.toml and piles.csv from the core's DR-6 split, with
            approved_by = "PENDING HUMAN" (--resplit keeps the earlier split in
            split-<n>/); --amend adds newly labeled traces to the training pile
  render    create a judge run's folder, record started_at, and write one rendered
            prompt per trace into prompts/ ({{TRACE}} filled by the core's one
            shown-text function); the route the binding names writes answers/
  collect   parse each answer into verdicts.csv and complete run.toml with the
            model, the temperature and the isolation the route reports
  code      create a code check's run folder, run check.py over the traces, and
            write the same two files, with verdicts authored code:<check id>
  selftest  prove every command on fixtures in a temporary folder

It loads eval_ledger.py by its path (../../eval-lifecycle/scripts/eval_ledger.py
beside this skill's folder), and through it the calculator core, eval_measure.py.
It asks the core for the split, every refusal and the shown text, and computes
none of them itself. Without --write each command prints its plan and writes
nothing. It writes only under <evidence_home>/measure/<F>/, then runs
`eval_ledger.py check`. It calls no model and opens no connection: a judge's calls
go through the route that judge_runner names. Standard library only, Python 3.11 or
later.

Honest limit: provenance is checked as recorded. The script cannot tell whether an
answer came from the judge or was typed by someone.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import importlib.util
import io
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path


def _load_ledger():
    path = Path(__file__).resolve().parent.parent.parent / "eval-lifecycle" / "scripts" / "eval_ledger.py"
    if not path.is_file():
        raise SystemExit(f"measure_run: eval_ledger.py is not at {path}; the router's skill folder sits beside this one")
    spec = importlib.util.spec_from_file_location("eval_ledger", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


L = _load_ledger()
C = L.CORE


def now_utc():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def refuse(lines):
    for line in lines:
        print(f"FAIL  {line}")
    print("\nrefused: nothing was written")
    return 1


def context(args):
    b = L.load_binding(args.binding, Path(args.root))
    fid = args.failure
    if not isinstance(fid, str) or not L.ID_RE.match(fid):
        raise L.BindingError(f"--failure must be a row id such as F06; got {fid!r}")
    return b, C.Ctx(b, fid)


def run_check(b):
    """`eval_ledger.py check` after every write; its last line is shown, and its exit code returned."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = L.main(["check", "--binding", str(b.path)])
    lines = out.getvalue().strip().splitlines()
    for line in lines:
        if line.startswith("FAIL"):
            print(line)
    print(f"after the write: {lines[-1] if lines else 'eval_ledger check printed nothing'} (exit {code})")
    return code


def toml_text(d):
    return L._toml(d)


# ----------------------------------------------------------------------
# split
# ----------------------------------------------------------------------

def cmd_split(args):
    b, c = context(args)
    if c.row is None:
        return refuse([f"{c.fid} is not a row of the ledger"])
    if args.amend:
        return cmd_amend(args, b, c)
    fails, rows, info = C.compute_split(c, args.training_share, args.resplit)
    if fails:
        return refuse(fails)
    folder = c.m.split_dir
    split = {"failure": c.fid, "labels_sha256": info["labels_sha256"], "seed": info["seed"],
             "training_share": info["share"], "labels_through": info["labels_through"],
             "examples": info["examples"], "approved_by": L.PENDING, "approved_at": ""}
    counts = C.pile_counts(rows, C.latest_labels(c.m))
    print(f"split for {c.fid}: seed {info['seed']}; " + "; ".join(
        f"{p} {counts[p][0]} pass, {counts[p][1]} fail" for p in C.PILES))
    archive = folder / f"split-{info['resplit']}" if args.resplit else None
    print(f"would write: {folder / 'split.toml'} (approved_by = \"PENDING HUMAN\") and {folder / 'piles.csv'} "
          f"({len(rows)} rows)" + (f"; the earlier split moves to {archive}" if archive else ""))
    if not args.write:
        print("\nnothing written: add --write to write these files")
        return 0
    folder.mkdir(parents=True, exist_ok=True)
    if archive is not None:
        if archive.exists():
            return refuse([f"{archive} exists already"])
        archive.mkdir()
        for name in ("split.toml", "piles.csv"):
            shutil.move(str(folder / name), str(archive / name))
    (folder / "split.toml").write_text(toml_text(split), encoding="utf-8")
    (folder / "piles.csv").write_text(L._csv(C.PILES_HEADER, rows), encoding="utf-8")
    print(f"wrote {folder / 'split.toml'} and {folder / 'piles.csv'}")
    return run_check(b)


def cmd_amend(args, b, c):
    """DR-6, AC-M7: an amendment adds only newly labeled traces, and only to the training pile."""
    m = c.m
    fails = C.labels_refusals(c)
    if c.row.get("state") != "split":
        fails.append(f"{c.fid} is {c.row.get('state')}; an amendment of the split is made on a split row (DR-6)")
    if not isinstance(m.split, dict) or not m.piles:
        fails.append(f"measure/{c.fid} holds no split to amend")
    if not args.why or not args.why.strip():
        fails.append("--why needs the person's words for the amendment")
    if fails:
        return refuse(fails)
    latest = C.latest_labels(m)
    first = {}
    for r in m.labels or []:
        first.setdefault(r["trace_id"], C.utc(r["at"]))
    through = C.utc(m.split.get("labels_through"))
    piled = {r["trace_id"] for r in m.piles} | {r["trace_id"] for _, _, rows in m.archives for r in rows}
    for t in args.amend:
        if latest.get(t, {}).get("label") not in ("pass", "fail"):
            fails.append(f"{t} has no pass or fail label by the expert")
        elif first.get(t) is None or through is None or first[t] <= through:
            fails.append(f"{t} was labeled before the split's labels; an amendment adds only traces labeled after the "
                         "split (DR-6)")
        if t in piled:
            fails.append(f"{t} sits in a pile already")
    if fails:
        return refuse(fails)
    n = len(m.split.get("amendment", [])) + 1
    entry = {"at": now_utc(), "traces": list(args.amend), "approved_by": L.PENDING, "why": args.why}
    rows = [{"trace_id": t, "set": latest[t]["set"], "pile": "training", "label_at_split": latest[t]["label"],
             "added_by": f"amendment-{n}"} for t in args.amend]
    print(f"amendment {n} of {c.fid}'s split: {', '.join(args.amend)} to the training pile, approved_by = "
          "\"PENDING HUMAN\" until the person approves")
    if not args.write:
        print("\nnothing written: add --write to append the amendment")
        return 0
    folder = m.split_dir
    with open(folder / "split.toml", "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(toml_text({"amendment": [entry]}).splitlines()) + "\n")
    with open(folder / "piles.csv", "a", encoding="utf-8") as fh:
        fh.write(L._csv(C.PILES_HEADER, rows).split("\n", 1)[1])
    print(f"appended amendment {n} to {folder / 'split.toml'} and {folder / 'piles.csv'}")
    return run_check(b)


# ----------------------------------------------------------------------
# render, collect, code
# ----------------------------------------------------------------------

def fill_trace(text, shown):
    """The prompt with its one {{TRACE}} line replaced by the shown text, exactly as the core builds it."""
    lines = text.split("\n")
    at = next(i for i, line in enumerate(lines) if line.strip() == "{{TRACE}}")
    before = "\n".join(lines[:at]) + ("\n" if at else "")
    after = "\n".join(lines[at + 1:])
    return before + shown + after


def new_run(c, args, info, kind):
    """Refusals for a new run's folder, before anything is written."""
    fails = []
    if not C.RUN_NAME_RE.match(args.run or ""):
        fails.append(f"--run {args.run!r}: a run name is lowercase letters, digits and hyphens, such as dev-03")
    elif (c.m.split_dir / "runs" / args.run).exists():
        fails.append(f"the run {args.run} exists already; a run is written once")
    if info["kind"] != kind:
        fails.append(f"the check is a {info['kind']} check; " + ("`render` is for a judge" if kind == "judge" else
                                                                "`code` is for a code check"))
    return fails


def cmd_render(args):
    b, c = context(args)
    if c.row is None:
        return refuse([f"{c.fid} is not a row of the ledger"])
    fails, info = C.compute_plan(c, args.purpose, args.set_name)
    if fails:
        return refuse(fails)
    fails = new_run(c, args, info, "judge")
    if fails:
        return refuse(fails)
    folders = b.trace_folders()
    shows = c.m.rubric["shows"]
    text = c.m.check_text_bytes.decode("utf-8")
    prompts = {}
    for s, t in info["traces"]:
        if t not in folders:
            fails.append(f"{t}'s folder is not under trace_source")
            continue
        try:
            prompts[t] = fill_trace(text, C.shown_text(folders[t], shows, b.excluded))
        except C.ShownError as exc:
            fails.append(f"{t}: {exc}")
    if fails:
        return refuse(fails)
    folder = c.m.split_dir / "runs" / args.run
    print(f"render {args.run}: a {args.purpose} run of check {info['check']}, {len(prompts)} prompts into "
          f"{folder / 'prompts'}; the route ({b.judge_runner}) writes {folder / 'answers'}")
    print(f"calls: {len(prompts)}; judge_cost: {b.judge_cost}")
    if not args.write:
        print("\nnothing written: add --write to create the run")
        return 0
    (folder / "prompts").mkdir(parents=True)
    (folder / "answers").mkdir()
    toml = {"run": args.run, "purpose": args.purpose, "check": info["check"], "kind": "judge",
            "judge_model": info["judge_model"], "temperature": info["temperature"], "route": b.judge_runner,
            "isolation": "", "measured_set": info["set"] if args.purpose == "measured" else "",
            "started_at": now_utc(), "collected_at": "", "author": ""}
    (folder / "run.toml").write_text(toml_text(toml), encoding="utf-8")
    for t, prompt in prompts.items():
        (folder / "prompts" / f"{t}.txt").write_text(prompt, encoding="utf-8")
    print(f"wrote {folder / 'run.toml'} (started_at {C.utc_text(toml['started_at'])}) and {len(prompts)} prompts")
    return run_check(b)


def parse_answer(raw):
    """(verdict, reasoning) from a judge's whole reply: a JSON object with reasoning and answer; else ("", why)."""
    text = raw.strip()
    fence = re.match(r"^```(?:json)?\s*\n(.*)\n```$", text, re.S)
    if fence:
        text = fence.group(1).strip()
    candidates = [text] + [m.group(0) for m in re.finditer(r"\{[^{}]*\}", raw)][::-1]
    for cand in candidates:
        try:
            obj = json.loads(cand)
        except ValueError:
            continue
        if isinstance(obj, dict) and "answer" in obj:
            answer = str(obj.get("answer", "")).strip().lower()
            if answer in ("pass", "fail"):
                return answer, str(obj.get("reasoning", ""))
    return "", "no parseable answer"


def cmd_collect(args):
    b, c = context(args)
    if c.row is None:
        return refuse([f"{c.fid} is not a row of the ledger"])
    run = c.m.runs.get(args.run)
    if run is None or not isinstance(run["toml"], dict):
        return refuse([f"no run {args.run!r} under measure/{c.fid}/runs/"])
    t = run["toml"]
    fails = []
    if t.get("kind") != "judge":
        fails.append(f"{args.run} is a {t.get('kind')} run; collect reads a judge's answers")
    if t.get("collected_at") != "":
        fails.append(f"{args.run} is collected already; a run is collected once")
    if not run["prompts"]:
        fails.append(f"{args.run} has no rendered prompts")
    if fails:
        return refuse(fails)
    sets = {r["trace_id"]: r["set"] for r in c.m.piles or []}
    answers_dir = run["dir"] / "answers"
    verdicts, missing, models, temps, isolations = [], [], set(), set(), set()
    for tid in run["prompts"]:
        path = answers_dir / f"{tid}.json"
        verdict, why = "", "no answer from the route"
        if path.is_file():
            try:
                ans = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                ans = None
            if not isinstance(ans, dict) or ans.get("trace_id") != tid:
                why = "the answer file is not {trace_id, model, temperature, raw} for this trace"
            else:
                if ans.get("model"):
                    models.add(str(ans["model"]))
                if "temperature" in ans:
                    temps.add(json.dumps(ans["temperature"]))
                if ans.get("isolation"):
                    isolations.add(str(ans["isolation"]))
                verdict, why = parse_answer(str(ans.get("raw", "")))
        if verdict == "":
            missing.append(tid)
        verdicts.append({"trace_id": tid, "set": t.get("measured_set") or sets.get(tid, ""), "verdict": verdict,
                         "reasoning": why})
    if args.isolation:
        isolations.add(args.isolation)
    if len(models) > 1:
        fails.append(f"the answers report more than one model ({', '.join(sorted(models))}); one judge model per run")
    if len(temps) > 1:
        fails.append(f"the answers report more than one temperature ({', '.join(sorted(temps))})")
    if len(isolations) > 1:
        fails.append(f"the isolation reported differs between answers ({', '.join(sorted(isolations))})")
    if t.get("route") == "subagents" and isolations != {"prompt-only"}:
        fails.append("the subagents route must report isolation prompt-only: each judge subagent got only one rendered "
                     "prompt's text, with no path and no tools (AC-M6); pass --isolation prompt-only only if it did")
    if not models:
        fails.append("no answer reports the model; the run records the judge model as the route reports it")
    if fails:
        return refuse(fails)
    model = models.pop()
    temp = json.loads(temps.pop()) if temps else t.get("temperature")
    print(f"collect {args.run}: {len(verdicts) - len(missing)} verdicts; no parseable verdict: {len(missing)}"
          + (f" ({', '.join(missing)})" if missing else "") + f"; model {model}, temperature {temp}, isolation "
          f"{next(iter(isolations), '') or '(none)'}")
    if not args.write:
        print("\nnothing written: add --write to write verdicts.csv and complete run.toml")
        return 0
    t.update(judge_model=model, temperature=temp, isolation=next(iter(isolations), ""), collected_at=now_utc(),
             author=f"model:{model}")
    (run["dir"] / "verdicts.csv").write_text(L._csv(C.VERDICTS_HEADER, verdicts), encoding="utf-8")
    (run["dir"] / "run.toml").write_text(toml_text(t), encoding="utf-8")
    print(f"wrote {run['dir'] / 'verdicts.csv'} and completed {run['dir'] / 'run.toml'}")
    return run_check(b)


def cmd_code(args):
    b, c = context(args)
    if c.row is None:
        return refuse([f"{c.fid} is not a row of the ledger"])
    fails, info = C.compute_plan(c, args.purpose, args.set_name)
    if fails:
        return refuse(fails)
    fails = new_run(c, args, info, "code")
    folders = b.trace_folders()
    fails += [f"{t}'s folder is not under trace_source" for _, t in info["traces"] if t not in folders]
    if fails:
        return refuse(fails)
    folder = c.m.split_dir / "runs" / args.run
    print(f"code {args.run}: a {args.purpose} run of check {info['check']} (check.py) on {len(info['traces'])} traces")
    if not args.write:
        print("\nnothing written: add --write to run check.py and write the run")
        return 0
    started = now_utc()
    folder.mkdir(parents=True)
    spec = importlib.util.spec_from_file_location(f"eval_check_{c.fid}", c.m.split_dir / "check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    verdicts = []
    for s, t in info["traces"]:
        try:
            got = module.check(folders[t])
            verdict, why = (got, "") if got in ("pass", "fail") else ("", f"check returned {got!r}")
        except Exception as exc:  # a broken check gives no verdict, and says why
            verdict, why = "", f"check raised {type(exc).__name__}: {exc}"
        verdicts.append({"trace_id": t, "set": s, "verdict": verdict, "reasoning": why})
    toml = {"run": args.run, "purpose": args.purpose, "check": info["check"], "kind": "code", "judge_model": "",
            "temperature": "", "route": "code", "isolation": "",
            "measured_set": info["set"] if args.purpose == "measured" else "", "started_at": started,
            "collected_at": now_utc(), "author": f"code:{info['check']}"}
    (folder / "run.toml").write_text(toml_text(toml), encoding="utf-8")
    (folder / "verdicts.csv").write_text(L._csv(C.VERDICTS_HEADER, verdicts), encoding="utf-8")
    print(f"wrote {folder / 'run.toml'} and {folder / 'verdicts.csv'}")
    return run_check(b)


# ----------------------------------------------------------------------
# selftest
# ----------------------------------------------------------------------

def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 2
        except Exception as exc:  # a crash is a selftest failure, reported as such
            print(f"CRASH {type(exc).__name__}: {exc}", file=sys.stderr)
            code = 99
    return code, out.getvalue() + err.getvalue()


def _workspace(tmp, name, *mutations):
    fx = C.fx2_base()
    for mutate in mutations:
        mutate(fx)
    root = tmp / name
    L._fx_write(root, C.fx2_render(fx), fx["dirs"])
    L._run(["report", "--write", "--root", str(root)])
    return root


def cmd_selftest():
    results = []

    def record(name, ok, detail):
        results.append((bool(ok), name, detail))

    with tempfile.TemporaryDirectory(prefix="measure_run_selftest_") as tmpname:
        tmp = Path(tmpname)
        F = ["--failure", "F02"]
        # split --write writes exactly measure split --csv's rows, with approved_by PENDING HUMAN
        root = _workspace(tmp, "split", C.fx_to_state("labeled"))
        _, want = L._run(["measure", "split", *F, "--csv", "--root", str(root)])[:2]
        snap = L._snapshot(root)
        code, text = _run(["split", *F, "--root", str(root)])
        record("split without --write writes nothing", code == 0 and L._snapshot(root) == snap, f"exit {code}")
        code, text = _run(["split", *F, "--write", "--root", str(root)])
        folder = root / "eval" / "evidence" / "measure" / "F02"
        piles = (folder / "piles.csv").read_text(encoding="utf-8") if (folder / "piles.csv").is_file() else ""
        split = (folder / "split.toml").read_text(encoding="utf-8") if (folder / "split.toml").is_file() else ""
        record("split --write writes exactly measure split --csv's rows, approved_by PENDING HUMAN (AC-Q12)",
               code == 0 and piles == want and 'approved_by = "PENDING HUMAN"' in split, f"exit {code}")
        record("check runs after each write", "after the write: eval_ledger check:" in text, "check line shown")
        # render refuses what the plan refuses, and then writes nothing
        root = _workspace(tmp, "render-refused")
        snap = L._snapshot(root)
        code, text = _run(["render", *F, "--purpose", "test", "--run", "test-02", "--write", "--root", str(root)])
        record("render refuses what measure plan refuses, and then writes nothing (AC-Q4)",
               code == 1 and "a second test run" in text and L._snapshot(root) == snap, f"exit {code}")
        # render records started_at and fills {{TRACE}} with the core's shown text, byte for byte
        root = _workspace(tmp, "render")
        snap = L._snapshot(root)
        code, _ = _run(["render", *F, "--purpose", "dev", "--run", "dev-02", "--root", str(root)])
        record("render without --write writes nothing", code == 0 and L._snapshot(root) == snap, f"exit {code}")
        before = now_utc()
        code, text = _run(["render", *F, "--purpose", "dev", "--run", "dev-02", "--write", "--root", str(root)])
        b = L.load_binding(None, root)
        m = C.load_measure(b, "F02", L.Findings())
        run = m.runs.get("dev-02")
        prompt_text = m.check_text_bytes.decode("utf-8")
        folders = b.trace_folders()
        exact = bool(run and run["prompts"]) and all(
            (run["dir"] / "prompts" / f"{t}.txt").read_text(encoding="utf-8")
            == fill_trace(prompt_text, C.shown_text(folders[t], m.rubric["shows"], b.excluded))
            and C.shown_text(folders[t], m.rubric["shows"], b.excluded)
            in (run["dir"] / "prompts" / f"{t}.txt").read_text(encoding="utf-8") for t in run["prompts"])
        started = C.utc(run["toml"].get("started_at")) if run else None
        record("render records started_at and fills {{TRACE}} with the core's shown text, byte for byte (AC-M6, AC-Q3)",
               code == 0 and exact and started is not None and before <= started <= now_utc(), f"exit {code}")
        # collect: good answers parsed, a bad one listed with no verdict; the model and temperature the route reports
        bad = run["prompts"][0]
        for t in run["prompts"]:
            raw = ("I cannot tell." if t == bad else
                   json.dumps({"reasoning": f"Checked {t}.", "answer": "Pass" if t in C.FX2_PASS else "Fail"}))
            (run["dir"] / "answers" / f"{t}.json").write_text(json.dumps(
                {"trace_id": t, "model": "judge-model-1", "temperature": 1.0, "raw": raw}), encoding="utf-8")
        snap = L._snapshot(root)
        code, _ = _run(["collect", *F, "--run", "dev-02", "--root", str(root)])
        record("collect without --write writes nothing", code == 0 and L._snapshot(root) == snap, f"exit {code}")
        code, text = _run(["collect", *F, "--run", "dev-02", "--write", "--root", str(root)])
        m = C.load_measure(b, "F02", L.Findings())
        run = m.runs.get("dev-02")
        verdicts = {v["trace_id"]: v for v in run["verdicts"] or []}
        ok = (code == 0 and verdicts.get(bad, {}).get("verdict") == "" and f"no parseable verdict: 1 ({bad})" in text
              and all(v["verdict"] in ("pass", "fail") for t, v in verdicts.items() if t != bad)
              and run["toml"].get("judge_model") == "judge-model-1" and run["toml"].get("temperature") == 1.0
              and run["toml"].get("author") == "model:judge-model-1")
        record("collect parses good answers, lists a bad one with no verdict, and records the reported model and "
               "temperature (AC-M6)", ok, f"exit {code}")
        # the subagents route: isolation as reported; refused without it
        root = _workspace(tmp, "subagents", C.fx_subagents)
        _run(["render", *F, "--purpose", "dev", "--run", "dev-02", "--write", "--root", str(root)])
        b = L.load_binding(None, root)
        run = C.load_measure(b, "F02", L.Findings()).runs["dev-02"]
        for t in run["prompts"]:
            (run["dir"] / "answers" / f"{t}.json").write_text(json.dumps(
                {"trace_id": t, "model": "judge-model-1", "temperature": "unset",
                 "raw": json.dumps({"reasoning": "x", "answer": "Pass"})}), encoding="utf-8")
        code1, text1 = _run(["collect", *F, "--run", "dev-02", "--write", "--root", str(root)])
        code2, text2 = _run(["collect", *F, "--run", "dev-02", "--isolation", "prompt-only", "--write",
                             "--root", str(root)])
        run = C.load_measure(b, "F02", L.Findings()).runs["dev-02"]
        record("collect records the isolation the subagents route reports, and refuses without it (AC-M6)",
               code1 == 1 and "isolation prompt-only" in text1 and code2 == 0
               and run["toml"].get("isolation") == "prompt-only", f"exit {code1}, then {code2}")
        # code runs a fixture check.py
        root = _workspace(tmp, "code", C.fx_code_check)
        snap = L._snapshot(root)
        code, _ = _run(["code", *F, "--purpose", "dev", "--run", "dev-02", "--root", str(root)])
        record("code without --write writes nothing", code == 0 and L._snapshot(root) == snap, f"exit {code}")
        code, text = _run(["code", *F, "--purpose", "dev", "--run", "dev-02", "--write", "--root", str(root)])
        b = L.load_binding(None, root)
        run = C.load_measure(b, "F02", L.Findings()).runs.get("dev-02")
        ok = (code == 0 and run is not None and run["verdicts"]
              and all(v["verdict"] in ("pass", "fail") for v in run["verdicts"])
              and run["toml"].get("author") == f"code:{run['toml'].get('check')}")
        record("code runs check.py over the traces, with verdicts authored code:<check id> (AC-M6)", ok, f"exit {code}")
        code, text = _run(["render", *F, "--purpose", "dev", "--run", "dev-03", "--write", "--root", str(root)])
        record("render refuses a code check", code == 1 and "`render` is for a judge" in text, f"exit {code}")
        # an amendment: a newly labeled trace to the training pile
        root = _workspace(tmp, "amend", C.fx_to_state("split"), lambda fx: C.fw(fx)["labels"].append(
            C.fx_new_label("run-47", "pass", C._tt(12, 11, 20))))
        code, text = _run(["split", *F, "--amend", "run-47", "--why", "One more clear pass.", "--write",
                           "--root", str(root)])
        piles = (root / "eval/evidence/measure/F02/piles.csv").read_text(encoding="utf-8")
        record("split --amend appends a newly labeled trace to the training pile (DR-6)",
               code == 0 and "run-47,set-03,training,pass,amendment-1" in piles, f"exit {code}")
        code, text = _run(["split", *F, "--amend", "run-23", "--why", "x", "--write", "--root", str(root)])
        record("split --amend refuses a trace labeled before the split", code == 1 and "labeled before" in text,
               f"exit {code}")

    for ok, name, detail in results:
        print(f"{'ok  ' if ok else 'FAIL'}  {name:<112}  {detail}")
    bad = sum(1 for ok, _, _ in results if not ok)
    print(f"\nmeasure_run selftest: {len(results) - bad} of {len(results)} fixtures as expected")
    return 1 if bad else 0


# ----------------------------------------------------------------------
# Command line
# ----------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(prog="measure_run.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)

    def common(sp, run=False, purpose=False):
        sp.add_argument("--binding", help="path to the binding (default: .eval/binding.toml, walking up from --root)")
        sp.add_argument("--root", default=".", help="where to start looking for .eval/")
        sp.add_argument("--failure", required=True)
        sp.add_argument("--write", action="store_true", help="write; without it, print the plan and write nothing")
        if purpose:
            sp.add_argument("--purpose", required=True, choices=["dev", "stability", "test", "measured"])
            sp.add_argument("--set", dest="set_name", help="the measured set, for --purpose measured")
        if run:
            sp.add_argument("--run", required=True, help="the run's folder name, such as dev-03")

    sp = sub.add_parser("split", help="write the core's DR-6 split, or an amendment")
    common(sp)
    sp.add_argument("--training-share", type=float, dest="training_share")
    sp.add_argument("--resplit", action="store_true")
    sp.add_argument("--amend", nargs="+", help="newly labeled traces to add to the training pile")
    sp.add_argument("--why", help="the person's words for the amendment")
    common(sub.add_parser("render", help="a judge run's folder and rendered prompts"), run=True, purpose=True)
    cp = sub.add_parser("collect", help="the route's answers into verdicts.csv")
    common(cp, run=True)
    cp.add_argument("--isolation", help="how the route isolated each judge, as it reports it, such as prompt-only")
    common(sub.add_parser("code", help="a code check's run"), run=True, purpose=True)
    sub.add_parser("selftest", help="prove every command on fixtures in a temporary folder")
    args = parser.parse_args(argv)
    if args.cmd == "selftest":
        return cmd_selftest()
    try:
        return {"split": cmd_split, "render": cmd_render, "collect": cmd_collect, "code": cmd_code}[args.cmd](args)
    except L.BindingError as exc:
        print(f"measure_run: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
