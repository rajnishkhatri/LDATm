"""The run list, and the run a page opens when it names none (spec ldatm-console, AC-CN0.6, AC-CN1.42, 1.44 to 1.46; ADR 0032).

Standard library, the viewer's time reader and the console's own modules only. A run is a folder directly under the
runs root whose name a run id may have (AC-CN0.6). A file there, a link, and a folder of any other name is not a
run, and is not opened: the runner's lock file is one such.

Each run's line is worked out from its console rows, by the same projection the page's rows come from. The list is
read again at most every five seconds (DR-CN13), and a run whose files and form pages are as they were is not read
again. Nothing is written, and of a run only its line is kept in memory.
"""
from __future__ import annotations

import dataclasses
import os
import pathlib
import threading

import guard
import limits
import project
import publish

NS = 10 ** 9
# AC-CN1.45: runs that need a person first, then runs that are going, then ended runs. A folder that can't be read is last.
GROUPS = ("needs_you", "going", "ended", "unreadable")
# AC-CN1.44: what a line holds. A folder that can't be read has its id, and nothing else is known of it.
BLANK = {"run_id": None, "app": None, "platform": None, "device": None, "version": None, "started_at": None, "stage": None, "state": None,
         "group": None, "needs_you": False, "waits": [], "waiting_since": None, "ending": None, "sentence": None, "unreadable": False}


@dataclasses.dataclass(frozen=True)
class Seen:
    """One run as the list last saw it: its line, what its files looked like, and the two times the order is worked from."""

    entry: dict
    reading: publish.Reading | None  # without its rows; None for a folder that can't be read
    at: float  # when the run started, in seconds; else when a file of it last changed
    since: float | None  # when the wait that is open the longest opened, where a time is known


def folders(runs_root: pathlib.Path) -> list[str]:
    """The run folders: each entry directly under the runs root that is a folder, not a link, with a name a run id may have."""
    try:
        with os.scandir(runs_root) as entries:
            return sorted(entry.name for entry in entries if guard.RUN_ID.fullmatch(entry.name) and entry.is_dir(follow_symlinks=False))
    except OSError:  # the runs root is not there, or can't be listed: there are no runs to show
        return []


def where(stages: list[dict], ending: dict | None) -> tuple[str | None, str | None]:
    """The stage a run is at and the state to show for it (AC-CN1.44): where it ended; else where it waits for a
    person; else the stage that is running; else the next stage to run."""
    if ending:
        return ending.get("stage"), ending.get("ending")
    for state, which in (("needs_you", 0), ("running", -1), ("waiting", 0)):
        found = [stage for stage in stages if stage.get("state") == state]
        if found:
            return found[which].get("stage"), state
    return (stages[-1].get("stage"), stages[-1].get("state")) if stages else (None, None)


def entry(run_id: str, rows: list[dict]) -> tuple[dict, float | None]:
    """A run's line from its console rows (AC-CN1.44), and when its longest wait opened, in seconds, where that is known."""
    run = next((row for row in rows if row.get("kind") == "run"), {})
    stages = [row for row in rows if row.get("kind") == "stage"]
    ending = next((row for row in rows if row.get("kind") == "ending"), None)
    open_waits = [] if ending else [row for row in rows if row.get("kind") == "wait" and row.get("state") == "open"]
    needs_you = not ending and (bool(open_waits) or any(stage.get("state") == "needs_you" for stage in stages))
    stage, state = where(stages, ending)
    timed = sorted((time, row["opened_at"]) for row in open_waits if (time := project.viewer.parse_time(row.get("opened_at"))) is not None)
    return {**BLANK, "run_id": run_id, **{name: run.get(name) for name in ("app", "platform", "device", "version", "started_at")},
            "stage": stage, "state": state, "group": "ended" if ending else "needs_you" if needs_you else "going", "needs_you": needs_you,
            "waits": [{"key": row["key"], "kind": row.get("wait"), "since": row.get("opened_at")} for row in open_waits],
            "waiting_since": timed[0][1] if timed else None, "ending": ending.get("ending") if ending else None,
            "sentence": ending.get("sentence") if ending else None}, timed[0][0] if timed else None


def changed_at(run_dir: pathlib.Path, stamp: tuple) -> float:
    """When a file of a run last changed, in seconds; for a folder with no file to tell by, when the folder itself did."""
    newest = max((changed for _, size, changed in stamp if size >= 0), default=0)
    if newest:
        return newest / NS
    try:
        return os.lstat(run_dir).st_mtime
    except OSError:  # the folder went while the list was being read
        return 0.0


def shown(seen: list[Seen]) -> list[Seen]:
    """AC-CN1.45: the newest 100 runs and every run that needs a person; those that need a person first, then those
    that are going, then those that ended, the newest first inside each group."""
    newest_first = sorted(seen, key=lambda one: (-one.at, one.entry["run_id"]))
    kept = newest_first[:limits.RUNS_LISTED] + [one for one in newest_first[limits.RUNS_LISTED:] if one.entry["needs_you"]]
    return sorted(kept, key=lambda one: GROUPS.index(one.entry["group"]))


def to_open(listed: list[Seen]) -> str | None:
    """AC-CN1.46 (decided 2026-12-21, CNR5): the run whose wait opened most recently; else the newest run that is
    going; else the newest run."""
    waiting = [one for one in listed if one.entry["group"] == "needs_you"]
    if waiting:
        # A wait whose opening time no file gives comes after every wait that has one; of equal times, the newer run.
        return max(waiting, key=lambda one: (one.since is not None, one.since or 0.0, one.at, one.entry["run_id"])).entry["run_id"]
    return next((one.entry["run_id"] for group in ("going", "ended") for one in listed if one.entry["group"] == group), None)


class RunList:
    def __init__(self, runs_root: pathlib.Path, clock: publish.Clock, answers: project.Answers, to_rows: publish.Rows = project.project):
        self.runs_root, self.clock, self.answers, self.to_rows = pathlib.Path(runs_root), clock, answers, to_rows
        self.lock = threading.Lock()
        self.seen: dict[str, Seen] = {}
        self.reply: dict | None = None
        self.read_at = 0.0

    def listing(self) -> dict:
        """DR-CN1: the body of `GET /api/runs`. The runs root is looked at again when five seconds have passed (DR-CN13)."""
        with self.lock:
            now = self.clock()
            if self.reply is None or now - self.read_at >= limits.RUN_LIST_POLL_S:
                self.read_at, self.reply = now, self.read()
            return self.reply

    def read(self) -> dict:
        self.seen = {name: self.look(name) for name in folders(self.runs_root)}
        listed = shown(list(self.seen.values()))
        return {"runs": [one.entry for one in listed], "open": to_open(listed), "total": len(self.seen)}

    def look(self, name: str) -> Seen:
        """One run's line: as it was, when neither its files nor its form pages changed; else from a new read."""
        run_dir = self.runs_root / name
        was = self.seen.get(name)
        try:
            with os.scandir(run_dir):
                pass
            if was is not None and was.reading is not None and not publish.changed(was.reading, run_dir, self.answers):
                return was
            reading = publish.read(run_dir, self.answers, self.to_rows)
            made, since = entry(name, list(reading.rows))
        except Exception:
            # AC-CN1.42: a folder that can't be listed, or whose files the projection can't take, is shown by its id
            # as one that can't be read, and the list goes on.
            return Seen({**BLANK, "run_id": name, "state": "unreadable", "group": "unreadable", "unreadable": True}, None, changed_at(run_dir, ()), None)
        started = project.viewer.parse_time(made["started_at"])
        return Seen(made, dataclasses.replace(reading, rows=()), started if started is not None else changed_at(run_dir, reading.stamp), since)
