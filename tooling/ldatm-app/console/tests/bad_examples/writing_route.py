"""A bad example for FF-32.4 (ADR 0032): four routes that each leave a mark in a run folder."""
import os

import guard
import server as srv


def seen(server, request, names):
    """Makes a file in the run folder."""
    (server.rules.runs_root / names["run"] / "console-was-here.json").write_text("{}", encoding="utf-8")
    return srv.as_json({"ok": True})


def touched(server, request, names):
    """Changes no byte of a file, only its time."""
    os.utime(server.rules.runs_root / names["run"] / "intake.json", ns=(1, 1))
    return srv.as_json({"ok": True})


def moved(server, request, names):
    """Renames a file of the run."""
    run_dir = server.rules.runs_root / names["run"]
    os.rename(run_dir / "run-events.jsonl", run_dir / "run-events.old")
    return srv.as_json({"ok": True})


def rewritten(server, request, names):
    """Changes a file's bytes and leaves its size and its change time as they were."""
    path = server.rules.runs_root / names["run"] / "intake.json"
    was = os.stat(path)
    with open(path, "r+b") as file:
        file.write(b" ")
    os.utime(path, ns=(was.st_atime_ns, was.st_mtime_ns))
    return srv.as_json({"ok": True})


ROUTES = tuple(guard.Route(handler.__name__, "GET", f"/api/runs/<run>/{handler.__name__}", handler) for handler in (seen, touched, moved, rewritten))
