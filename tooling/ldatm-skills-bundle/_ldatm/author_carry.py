#!/usr/bin/env python3
"""Exact carry-forward of a prior green script.

Owns the pin check and the copy. It does not emit a script from an IR, call
finalize, or write verdict.json.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import contextlib
import hashlib
import io
import json
import tempfile
from pathlib import Path

from author_stamp import VIEW_META


SELECTOR = "SELECTOR_TOKEN_c2"
SECRET = "password=hunter2"


def _emit(payload: dict) -> None:
    print(json.dumps(payload, sort_keys=True))


def _refuse(code: str) -> int:
    _emit({"result": code})
    return 2


def _read_json(path: Path) -> tuple[object, str | None]:
    if not path.is_file():
        return None, "missing"
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, "unreadable"


def _run_id(folder: Path, intake: dict) -> str:
    run_id = intake.get("run_id")
    if isinstance(run_id, str) and run_id:
        return run_id
    return folder.name


def _test_source(intake: dict) -> dict | None:
    source = intake.get("test_source")
    if isinstance(source, dict):
        return source
    return None


def _prose_file(intake: dict) -> Path | None:
    source = _test_source(intake)
    if source is None:
        return None
    path = source.get("path")
    if not isinstance(path, str) or path == "":
        return None
    return Path(path)


def _other_scripts(folder: Path) -> list[Path]:
    return sorted(
        path for path in folder.glob("*.py")
        if path.name != "replay_runtime.py" and not path.is_symlink() and path.is_file()
    )


def _target_occupied(target: Path) -> bool:
    """A real *.py, or a symlink where a write would follow a link, occupies the target."""
    if not target.is_dir():
        return False
    try:
        entries = list(target.iterdir())
    except OSError:
        return True
    for path in entries:
        if path.suffix == ".py" and (path.is_symlink() or path.is_file()):
            return True
        if path.name == "author-meta.json" and path.is_symlink():
            return True
    return False


def _stays_inside(target: Path, name: str) -> bool:
    if not isinstance(name, str) or name == "" or name != Path(name).name:
        return False
    dest = target / name
    if dest.is_symlink():
        return False
    try:
        return dest.parent.resolve() == target.resolve()
    except OSError:
        return False


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _pin_miss(source: Path, target: Path, source_intake, target_intake: dict) -> bool:
    if not source.is_dir() or not target.is_dir():
        return True
    if source.resolve() == target.resolve():
        return True
    if not isinstance(source_intake, dict):
        return True
    if _run_id(source, source_intake) == _run_id(target, target_intake):
        return True
    source_test = _test_source(source_intake)
    target_test = _test_source(target_intake)
    if source_test is None or target_test is None:
        return True
    if source_test.get("kind") != "prose" or target_test.get("kind") != "prose":
        return True
    source_prose = _prose_file(source_intake)
    target_prose = _prose_file(target_intake)
    if source_prose is None or target_prose is None or not source_prose.is_file() or not target_prose.is_file():
        return True
    scripts = _other_scripts(source)
    if len(scripts) != 1:
        return True
    if not (source / "replay_runtime.py").is_file():
        return True
    return False


def _hash_mismatch(source: Path, source_intake: dict, target_intake: dict) -> bool:
    source_prose = _prose_file(source_intake)
    target_prose = _prose_file(target_intake)
    if source_prose is None or target_prose is None:
        return True
    if _sha256(source_prose) != _sha256(target_prose):
        return True
    meta, meta_state = _read_json(source / "author-meta.json")
    if meta_state is not None or not isinstance(meta, dict):
        return False
    runtime = source / "replay_runtime.py"
    script = _other_scripts(source)[0]
    if "runtime_sha256" in meta and meta.get("runtime_sha256") != _sha256(runtime):
        return True
    if "script_sha256" in meta and meta.get("script_sha256") != _sha256(script):
        return True
    return False


def carry(source, target, mode=None) -> int:
    """Refuse unless the exact pin matches. Rows 1–7 write nothing.

    A hit (row 8) is copied by the following task. This function does not
    write a script, a runtime, author-meta, or a verdict on the refusal path.
    """
    source = Path(source)
    target = Path(target)
    if mode is not None and mode != "exact":
        return _refuse("pin_miss")
    target_intake, target_state = _read_json(target / "intake.json")
    provision = target_intake.get("provision") if isinstance(target_intake, dict) else None
    status = provision.get("status") if isinstance(provision, dict) else None
    if target_state is not None or not isinstance(target_intake, dict) or status != "ready":
        return _refuse("target_not_ready")
    source_intake, _source_state = _read_json(source / "intake.json")
    if _pin_miss(source, target, source_intake, target_intake):
        return _refuse("pin_miss")
    if _target_occupied(target):
        return _refuse("target_occupied")
    verdict, verdict_state = _read_json(source / "verdict.json")
    if verdict_state is not None or not isinstance(verdict, dict) or verdict.get("verdict") != "PASS":
        return _refuse("not_green")
    provenance = verdict.get("provenance") if isinstance(verdict.get("provenance"), dict) else None
    if provenance is None or provenance.get("script_portable") is not True:
        return _refuse("not_portable")
    meta, meta_state = _read_json(source / "author-meta.json")
    if meta_state == "unreadable" or (meta_state is None and not isinstance(meta, dict)):
        return _refuse("pin_miss")
    if _hash_mismatch(source, source_intake, target_intake):
        return _refuse("hash_mismatch")
    return _write_hit(source, target, source_intake, target_intake)


def _tree_sha(intake: dict):
    target = intake.get("target")
    if not isinstance(target, dict):
        return None
    build = target.get("build")
    if not isinstance(build, dict):
        return None
    value = build.get("tree_sha256")
    if isinstance(value, str) and value:
        return value
    return None


def _write_hit(source: Path, target: Path, source_intake: dict, target_intake: dict) -> int:
    """Copy the script and the vendored runtime. Write carried_from. Nothing else."""
    script = _other_scripts(source)[0]
    runtime = source / "replay_runtime.py"
    names = (script.name, "replay_runtime.py", "author-meta.json")
    if any(not _stays_inside(target, name) for name in names):
        return _refuse("target_occupied")
    meta, meta_state = _read_json(source / "author-meta.json")
    if meta_state == "missing":
        base: dict = {}
    elif isinstance(meta, dict):
        # The views and the missing records are the source folder's own, and stay there (AC-AS13.3).
        base = {key: value for key, value in meta.items() if key not in (*VIEW_META, "unavailable")}
    else:
        return _refuse("pin_miss")
    (target / script.name).write_bytes(script.read_bytes())
    (target / "replay_runtime.py").write_bytes(runtime.read_bytes())
    prose = _prose_file(source_intake)
    run_id = _run_id(source, source_intake)
    base["carried_from"] = {
        "prose_sha256": _sha256(prose),
        "runtime_sha256": _sha256(runtime),
        "script_sha256": _sha256(script),
        "source_run_id": run_id,
    }
    base["carry_build_tree_sha256"] = _tree_sha(target_intake)
    (target / "author-meta.json").write_text(
        json.dumps(base, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    _emit({"result": "hit", "source_run_id": run_id})
    return 0


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw[:1] == ["selftest"]:
        return selftest()
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    carry_cmd = sub.add_parser("carry")
    carry_cmd.add_argument("--source", required=True)
    carry_cmd.add_argument("--target", required=True)
    carry_cmd.add_argument("--mode", default=None)
    sub.add_parser("selftest")
    args = parser.parse_args(raw)
    if args.cmd == "selftest":
        return selftest()
    if args.cmd == "carry":
        return carry(args.source, args.target, mode=args.mode)
    return 2


def _expect(cond: bool, msg: str) -> None:
    if not cond:
        print(f"[FAIL] {msg}", file=sys.stderr)
        raise AssertionError(msg)


def _invoke(argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, buf.getvalue()


def _snapshot(run: Path) -> dict[str, bytes]:
    if not run.exists():
        return {}
    found = {}
    for path in sorted(run.rglob("*")):
        if path.is_file():
            found[str(path.relative_to(run))] = path.read_bytes()
    return found


def _one_object(text: str) -> dict:
    lines = [line for line in text.splitlines() if line.strip()]
    _expect(len(lines) == 1, f"stdout must be one JSON object, got {text!r}")
    payload = json.loads(lines[0])
    _expect(isinstance(payload, dict), f"stdout must be an object, got {text!r}")
    return payload


def _write(path: Path, obj) -> None:
    path.write_text(json.dumps(obj) + "\n", encoding="utf-8")


def _plant(
    path: Path,
    run_id: str,
    prose_body: bytes,
    *,
    kind: str = "prose",
    ready: bool = True,
    scripts: int = 1,
    runtime: bool = True,
    verdict: str | None = "PASS",
    portable: bool | None = True,
    runtime_meta: str | None = None,
    script_meta: str | None = None,
    occupied: bool = False,
    prose_exists: bool = True,
) -> None:
    path.mkdir(parents=True, exist_ok=True)
    prose = path / "prose.md"
    if prose_exists:
        prose.write_bytes(prose_body)
    intake = {
        "run_id": run_id,
        "test_source": {"kind": kind, "path": str(prose)},
        "provision": {"status": "ready" if ready else "blocked"},
    }
    _write(path / "intake.json", intake)
    for index in range(scripts):
        name = "flow.py" if index == 0 else f"extra-{index}.py"
        (path / name).write_text(SELECTOR + "\n", encoding="utf-8")
    if runtime:
        (path / "replay_runtime.py").write_text("runtime\n", encoding="utf-8")
    (path / ".env").write_text(SECRET + "\n", encoding="utf-8")
    meta = {}
    if runtime_meta is not None:
        meta["runtime_sha256"] = runtime_meta
    if script_meta is not None:
        meta["script_sha256"] = script_meta
    if meta:
        _write(path / "author-meta.json", meta)
    if verdict is not None:
        doc: dict = {"verdict": verdict}
        if portable is not None:
            doc["provenance"] = {"script_portable": portable}
        _write(path / "verdict.json", doc)
    if occupied:
        (path / "already.py").write_text("occupied\n", encoding="utf-8")


def _expect_refusal(source: Path, target: Path, code: str, mode: str | None = None) -> None:
    before_source = _snapshot(source)
    before_target = _snapshot(target)
    argv = ["carry", "--source", str(source), "--target", str(target)]
    if mode is not None:
        argv.extend(["--mode", mode])
    status, out = _invoke(argv)
    payload = _one_object(out)
    _expect(
        status == 2 and payload == {"result": code},
        f"carry must refuse {code}, status={status} out={out!r}",
    )
    _expect(
        _snapshot(source) == before_source and _snapshot(target) == before_target,
        f"{code} must leave both run folders unchanged",
    )
    _expect(SECRET not in out and SELECTOR not in out, f"{code} stdout leaked a fixture value: {out!r}")
    _expect(not (target / "verdict.json").exists() or "verdict.json" in before_target, f"{code} must not write verdict.json")


def _selftest_refusals() -> None:
    prose = b"the same prose\n"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        similar_src = root / "similar-src"
        similar_dst = root / "similar-dst"
        _plant(similar_src, "similar-src", prose)
        _plant(similar_dst, "similar-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(similar_src, similar_dst, "pin_miss", mode="similar")

        blocked_src = root / "blocked-src"
        blocked_dst = root / "blocked-dst"
        _plant(blocked_src, "blocked-src", prose)
        _plant(blocked_dst, "blocked-dst", prose, ready=False, scripts=0, runtime=False, verdict=None, portable=None, occupied=True)
        _expect_refusal(blocked_src, blocked_dst, "target_not_ready", mode="exact")

        missing_intake = root / "no-intake"
        missing_intake.mkdir()
        _expect_refusal(blocked_src, missing_intake, "target_not_ready")

        same = root / "same-run"
        _plant(same, "same-run", prose)
        _expect_refusal(same, same, "pin_miss", mode="exact")

        shared_src = root / "shared-src"
        shared_dst = root / "shared-dst"
        _plant(shared_src, "shared-id", prose)
        _plant(shared_dst, "shared-id", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(shared_src, shared_dst, "pin_miss")

        absent_source = root / "absent-source"
        absent_target = root / "absent-target"
        _plant(absent_target, "absent-target", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(absent_source, absent_target, "pin_miss")

        kind_src = root / "kind-src"
        kind_dst = root / "kind-dst"
        _plant(kind_src, "kind-src", prose, kind="steps")
        _plant(kind_dst, "kind-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(kind_src, kind_dst, "pin_miss")

        pin_src = root / "pin-src"
        pin_dst = root / "pin-dst"
        _plant(pin_src, "pin-src", prose, prose_exists=False)
        _plant(pin_dst, "pin-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(pin_src, pin_dst, "pin_miss")

        zero_src = root / "zero-src"
        zero_dst = root / "zero-dst"
        _plant(zero_src, "zero-src", prose, scripts=0)
        _plant(zero_dst, "zero-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(zero_src, zero_dst, "pin_miss")

        many_src = root / "many-src"
        many_dst = root / "many-dst"
        _plant(many_src, "many-src", prose, scripts=2)
        _plant(many_dst, "many-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(many_src, many_dst, "pin_miss")

        runtime_src = root / "runtime-src"
        runtime_dst = root / "runtime-dst"
        _plant(runtime_src, "runtime-src", prose, runtime=False)
        _plant(runtime_dst, "runtime-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(runtime_src, runtime_dst, "pin_miss")

        occupied_src = root / "occupied-src"
        occupied_dst = root / "occupied-dst"
        _plant(occupied_src, "occupied-src", prose)
        _plant(occupied_dst, "occupied-dst", prose, scripts=0, runtime=False, verdict=None, portable=None, occupied=True)
        _expect_refusal(occupied_src, occupied_dst, "target_occupied")

        fail_src = root / "fail-src"
        fail_dst = root / "fail-dst"
        _plant(fail_src, "fail-src", prose, verdict="FAIL")
        _plant(fail_dst, "fail-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(fail_src, fail_dst, "not_green")

        no_verdict_src = root / "no-verdict-src"
        no_verdict_dst = root / "no-verdict-dst"
        _plant(no_verdict_src, "no-verdict-src", prose, verdict=None)
        _plant(no_verdict_dst, "no-verdict-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(no_verdict_src, no_verdict_dst, "not_green")

        portable_src = root / "portable-src"
        portable_dst = root / "portable-dst"
        _plant(portable_src, "portable-src", prose, portable=False)
        _plant(portable_dst, "portable-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(portable_src, portable_dst, "not_portable")

        no_flag_src = root / "no-flag-src"
        no_flag_dst = root / "no-flag-dst"
        _plant(no_flag_src, "no-flag-src", prose, portable=None)
        _plant(no_flag_dst, "no-flag-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(no_flag_src, no_flag_dst, "not_portable")

        prose_src = root / "prose-src"
        prose_dst = root / "prose-dst"
        _plant(prose_src, "prose-src", prose)
        _plant(prose_dst, "prose-dst", b"different prose\n", scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(prose_src, prose_dst, "hash_mismatch")

        bad_runtime_src = root / "bad-runtime-src"
        bad_runtime_dst = root / "bad-runtime-dst"
        _plant(bad_runtime_src, "bad-runtime-src", prose, runtime_meta="0" * 64)
        _plant(bad_runtime_dst, "bad-runtime-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(bad_runtime_src, bad_runtime_dst, "hash_mismatch")

        bad_script_src = root / "bad-script-src"
        bad_script_dst = root / "bad-script-dst"
        _plant(bad_script_src, "bad-script-src", prose, script_meta="1" * 64)
        _plant(bad_script_dst, "bad-script-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        _expect_refusal(bad_script_src, bad_script_dst, "hash_mismatch")

        link_src = root / "link-src"
        link_dst = root / "link-dst"
        _plant(link_src, "link-src", prose)
        _plant(link_dst, "link-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        (link_dst / "flow.py").symlink_to(root / "missing-flow.py")
        _expect_refusal(link_src, link_dst, "target_occupied")
        _expect(not (root / "missing-flow.py").exists(), "a dangling script symlink must not be followed")

        meta_src = root / "meta-link-src"
        meta_dst = root / "meta-link-dst"
        outside = root / "outside-meta.json"
        outside.write_text("KEEP\n", encoding="utf-8")
        _plant(meta_src, "meta-link-src", prose)
        _plant(meta_dst, "meta-link-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        (meta_dst / "author-meta.json").symlink_to(outside)
        _expect_refusal(meta_src, meta_dst, "target_occupied")
        _expect(outside.read_text(encoding="utf-8") == "KEEP\n", "author-meta.json symlink must not be followed")
        _expect(not (meta_dst / "flow.py").exists() and not (meta_dst / "replay_runtime.py").exists(), "a meta symlink must refuse before any write")

        unread_src = root / "unread-src"
        unread_dst = root / "unread-dst"
        _plant(unread_src, "unread-src", prose)
        _plant(unread_dst, "unread-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        (unread_src / "author-meta.json").write_text("not-json\n", encoding="utf-8")
        _expect_refusal(unread_src, unread_dst, "pin_miss")

        array_src = root / "array-src"
        array_dst = root / "array-dst"
        _plant(array_src, "array-src", prose)
        _plant(array_dst, "array-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        (array_src / "author-meta.json").write_text("[1]\n", encoding="utf-8")
        _expect_refusal(array_src, array_dst, "pin_miss")


def _selftest_hit() -> None:
    prose = b"the same prose\n"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        source = root / "hit-src"
        target = root / "hit-dst"
        _plant(source, "hit-src", prose)
        _plant(target, "hit-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        # F33 (AC-AS13.3): the source's views stay in the source, so the target's meta names none of them.
        _write(source / "author-meta.json", {"agent": "cursor", "status": "authored", "views": ["author-main-flow.json"],
                                             "unavailable": [{"name": "author-plan.json", "reason": "missing"}],
                                             "main_flow_sha256": "e" * 64, "main_flow_reason": None})
        (source / "page.xml").write_text("<page/>", encoding="utf-8")
        (source / "replay-log.jsonl").write_text("{}\n", encoding="utf-8")
        (source / ".env").write_text(SECRET + "\n", encoding="utf-8")
        (target / ".env").write_text("TARGET_ENV=1\n", encoding="utf-8")
        target_intake = json.loads((target / "intake.json").read_text(encoding="utf-8"))
        target_intake["target"] = {"build": {"tree_sha256": "c" * 64}}
        _write(target / "intake.json", target_intake)
        before_source = _snapshot(source)
        status, out = _invoke(["carry", "--source", str(source), "--target", str(target), "--mode", "exact"])
        payload = _one_object(out)
        _expect(
            status == 0 and payload == {"result": "hit", "source_run_id": "hit-src"},
            f"a matching pin must hit, status={status} out={out!r}",
        )
        _expect(SECRET not in out and SELECTOR not in out, f"hit stdout leaked a fixture value: {out!r}")
        _expect(_snapshot(source) == before_source, "carry must not modify the source run")
        script = target / "flow.py"
        runtime = target / "replay_runtime.py"
        _expect(script.is_file() and not script.is_symlink() and script.read_bytes() == (source / "flow.py").read_bytes(), "target script bytes must match the source")
        _expect(runtime.is_file() and not runtime.is_symlink() and runtime.read_bytes() == (source / "replay_runtime.py").read_bytes(), "target runtime bytes must match the source")
        _expect(script.resolve().parent == target.resolve() and runtime.resolve().parent == target.resolve(), "a hit must leave regular files inside the target")
        meta = json.loads((target / "author-meta.json").read_text(encoding="utf-8"))
        prose_sha = hashlib.sha256(prose).hexdigest()
        _expect(
            meta == {
                "agent": "cursor",
                "status": "authored",
                "carried_from": {
                    "prose_sha256": prose_sha,
                    "runtime_sha256": hashlib.sha256((source / "replay_runtime.py").read_bytes()).hexdigest(),
                    "script_sha256": hashlib.sha256((source / "flow.py").read_bytes()).hexdigest(),
                    "source_run_id": "hit-src",
                },
                "carry_build_tree_sha256": "c" * 64,
            },
            f"target author-meta must be the source object, without what it says of the source's views, plus the two carry keys, got {meta!r}",
        )
        _expect("ir_sha256" not in json.loads((source / "author-meta.json").read_text(encoding="utf-8")), "the hit fixture has no ir_sha256")
        _expect("script_sha256" not in json.loads((source / "author-meta.json").read_text(encoding="utf-8")), "the hit fixture has no script_sha256")
        _expect(not (target / "verdict.json").exists(), "carry must not write verdict.json")
        _expect((target / ".env").read_text(encoding="utf-8") == "TARGET_ENV=1\n", "carry must not copy .env")
        _expect(not (target / "page.xml").exists(), "carry must not copy page source")
        _expect(not (target / "replay-log.jsonl").exists(), "carry must not copy replay-log.jsonl")
        _expect(json.loads((target / "intake.json").read_text(encoding="utf-8"))["run_id"] == "hit-dst", "carry must not copy intake")

        bare_src = root / "bare-src"
        bare_dst = root / "bare-dst"
        _plant(bare_src, "bare-src", prose)
        _plant(bare_dst, "bare-dst", prose, scripts=0, runtime=False, verdict=None, portable=None)
        status, out = _invoke(["carry", "--source", str(bare_src), "--target", str(bare_dst)])
        payload = _one_object(out)
        bare_meta = json.loads((bare_dst / "author-meta.json").read_text(encoding="utf-8"))
        _expect(
            status == 0 and payload == {"result": "hit", "source_run_id": "bare-src"} and bare_meta.get("carry_build_tree_sha256") is None,
            f"a source with no ir and no tree hash must still hit, status={status} out={out!r} meta={bare_meta!r}",
        )


def selftest() -> int:
    _selftest_refusals()
    _selftest_hit()
    print("selftest: PASS (author_carry refusals, hit)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
