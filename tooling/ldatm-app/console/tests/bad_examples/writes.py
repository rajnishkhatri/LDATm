"""A bad example for FF-32.5 (ADR 0032): a server module that writes, each way the rule knows."""
import os
import pathlib
import shutil
import tempfile


def keep(run_dir: pathlib.Path, rows: list, mode: str) -> None:
    with open(run_dir / "console-rows.json", "w", encoding="utf-8") as file:
        file.write(str(rows))
    with open(run_dir / "console.log", mode) as log:
        log.writelines(["seen\n"])
    (run_dir / "seen").touch()
    (run_dir / "console").mkdir(exist_ok=True)
    (run_dir / "console" / "state.json").write_text("{}", encoding="utf-8")
    fd = os.open(run_dir / "lock", os.O_WRONLY | os.O_CREAT)
    os.close(fd)
    os.replace(run_dir / "run-events.jsonl", run_dir / "run-events.old")
    os.remove(run_dir / "pause-state.json")
    (run_dir / "intake.json").unlink()
    shutil.rmtree(run_dir / "sources")
    with (run_dir / "author-meta.json").open(mode="a") as meta:
        meta.write("\n")
    with tempfile.NamedTemporaryFile(dir=run_dir) as scratch:
        scratch.write(b"")
    os.utime(run_dir)


def read(run_dir: pathlib.Path, rows: list) -> str:
    """What the rule lets through: reading, and the names `replace` and `remove` on what is not a file."""
    rows.remove(rows[0])
    with open(run_dir / "intake.json", encoding="utf-8") as file, open(run_dir / "verdict.json", "rb") as other:
        other.read()
        return file.read().replace("a", "b")
