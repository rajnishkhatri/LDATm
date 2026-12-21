"""The publisher: a run's console rows in memory, the cursor, the poll and the stream's frames (spec ldatm-console, AC-CN1.8 to 1.14; ADR 0032).

Standard library and the console's own modules only. Nothing is kept on disk and nothing is written: a run's rows
are worked out again from its folder, and a page's cursor is a count into what was published since the server
started (the plan's section 1, choice 1).

For each run a page asks about, the publisher keeps the list of what it published, the rows by key as they last
were, and what the folder's files looked like at the last read. One step of the poll looks at the files' names,
sizes and change times, and asks each form's page again whether it answers. Only when one of those differs is the
folder read again. Then each row whose content differs is published again under its key, and each key that is no
longer there is published as gone.

The clock is handed in, so a test steps the poll by hand.
"""
from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import re
import threading
from typing import Callable, Iterator

import limits
import project

MS = 1000
POLL_S = limits.RUN_POLL_MS / MS
# The plan's section 3: `<start mark>.<count>`, the count being how many rows were published for the run.
CURSOR = re.compile(r"([0-9a-f]+)\.([0-9]{1,18})")
# The two folders inside a run folder whose entries the projection reads or names. No other folder is looked into.
READ_INSIDE = ("asks", "sources")
RESET = {"event": "reset", "data": {}}
KEEP_ALIVE = b": keep-alive\n\n"

Clock = Callable[[], float]
Rows = Callable[[pathlib.Path, project.Answers], list]


def stamp(run_dir: pathlib.Path) -> tuple:
    """What a run folder's files look like from outside: each entry's name, size and change time. No file is opened.

    It lists the folder itself and its `asks` and `sources` folders. A folder is named and not looked into, so a
    change under `runner-checkpoint/` changes nothing here (AC-CN1.6).
    """
    found = []
    for inside in ("", *READ_INSIDE):
        try:
            with os.scandir(run_dir / inside if inside else run_dir) as entries:
                for entry in entries:
                    name = f"{inside}/{entry.name}"
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            found.append((name, -1, 0))
                        else:
                            seen = entry.stat(follow_symlinks=False)
                            found.append((name, seen.st_size, seen.st_mtime_ns))
                    except OSError:  # the entry went between the listing and the look: the next step sees the folder without it
                        continue
        except OSError:  # the folder is not there, or can't be listed: it has no entries
            continue
    return tuple(sorted(found))


@dataclasses.dataclass(frozen=True)
class Reading:
    """One read of a run folder: what its files looked like, what each page's address was said to answer, and the rows."""

    stamp: tuple
    probes: tuple[tuple[str, bool], ...]
    rows: tuple[dict, ...]


def read(run_dir: pathlib.Path, answers: project.Answers, to_rows: Rows = project.project) -> Reading:
    """Read a run folder once. The rows are a pure function of the files and of what `answers` said, and both are kept beside them."""
    said: dict[str, bool] = {}

    def asked(address: str) -> bool:
        if address not in said:
            said[address] = bool(answers(address))
        return said[address]

    before = stamp(run_dir)  # taken first: a file that changes during the read differs at the next step, and is read again
    rows = to_rows(run_dir, asked)
    return Reading(before, tuple(said.items()), tuple(rows))


def changed(reading: Reading, run_dir: pathlib.Path, answers: project.Answers) -> bool:
    """Whether a read would give other rows now: a file's name, size or change time differs, or a page answers differently."""
    return stamp(run_dir) != reading.stamp or any(bool(answers(address)) != said for address, said in reading.probes)


@dataclasses.dataclass
class Watched:
    """One run a page asked about. `base` is how many rows were published for it before it was last dropped from memory."""

    base: int
    log: list = dataclasses.field(default_factory=list)  # what was published since: {"event": "row", "data": row} or {"event": "gone", ...}
    rows: dict = dataclasses.field(default_factory=dict)  # key -> the row's last content
    reading: Reading | None = None
    looked_at: float = 0.0
    asked_at: float = 0.0


@dataclasses.dataclass(frozen=True)
class Batch:
    """What a page gets for a cursor: the events after it, the new cursor, whether more wait, and when the files are looked at next."""

    events: list
    cursor: str
    more: bool
    wait_s: float


class Publisher:
    def __init__(self, runs_root: pathlib.Path, start_mark: str, clock: Clock, answers: project.Answers, to_rows: Rows = project.project):
        self.runs_root, self.start_mark, self.clock, self.answers, self.to_rows = pathlib.Path(runs_root), start_mark, clock, answers, to_rows
        self.lock = threading.Lock()
        self.runs: dict[str, Watched] = {}
        self.published: dict[str, int] = {}  # for a run dropped from memory: how many rows it had published

    def count_in(self, cursor: str | None) -> int | None:
        """The count of a cursor of this start, else None."""
        found = CURSOR.fullmatch(cursor) if isinstance(cursor, str) else None
        return int(found.group(2)) if found and found.group(1) == self.start_mark else None

    def after(self, run_id: str, cursor: str | None) -> Batch:
        """The events after a cursor, at most 2,000 (DR-CN1).

        A cursor of this start that points into what is in memory gets what was published after it (AC-CN1.10).
        No cursor, or any other one, gets `reset` and then the whole run from its first row (AC-CN1.8).
        """
        with self.lock:
            now = self.clock()
            watched = self.look(run_id, now)
            end = watched.base + len(watched.log)
            count = self.count_in(cursor)
            start = count if count is not None and watched.base < count <= end else watched.base
            items = watched.log[start - watched.base:][:limits.ROWS_PER_REPLY]
            events = [dict(id=f"{self.start_mark}.{start + n}", **item) for n, item in enumerate(items, 1)]
            reached = start + len(items)
            return Batch(([RESET] if start == watched.base else []) + events, f"{self.start_mark}.{reached}", reached < end,
                         max(0.0, POLL_S - (now - watched.looked_at)))

    def rows(self, run_id: str) -> list[dict]:
        """A run's rows as last read, in order. A read is made first when one is due."""
        with self.lock:
            return list(self.look(run_id, self.clock()).reading.rows)

    def look(self, run_id: str, now: float) -> Watched:
        """One step of the poll for a run, when a step is due (AC-CN1.13): the files are looked at, and read again if they changed."""
        self.forget(now, run_id)
        watched = self.runs.get(run_id)
        if watched is None:
            watched = self.runs[run_id] = Watched(base=self.published.pop(run_id, 0))
        watched.asked_at = now
        if watched.reading is None or now - watched.looked_at >= POLL_S:
            watched.looked_at = now
            run_dir = self.runs_root / run_id
            if watched.reading is None or changed(watched.reading, run_dir, self.answers):
                watched.reading = read(run_dir, self.answers, self.to_rows)
                self.publish(watched)
        return watched

    def publish(self, watched: Watched) -> None:
        """Put what differs from the rows as they last were on the list: a key that went, then each new or changed row (AC-CN1.11)."""
        new = {row["key"]: row for row in watched.reading.rows}
        watched.log += [{"event": "gone", "data": {"key": key}} for key in watched.rows if key not in new]
        watched.log += [{"event": "row", "data": row} for key, row in new.items() if watched.rows.get(key) != row]
        watched.rows = new

    def forget(self, now: float, keep: str) -> None:
        """Drop each run nobody asked about for five minutes (the plan's section 3). Its count is kept, so its ids go on."""
        for run_id in [name for name, watched in self.runs.items() if name != keep and now - watched.asked_at > limits.UNWATCHED_RUN_S]:
            gone = self.runs.pop(run_id)
            self.published[run_id] = gone.base + len(gone.log)

    def reply(self, run_id: str, cursor: str | None) -> dict:
        """DR-CN1: the body of `GET /api/runs/<run>/rows`."""
        batch = self.after(run_id, cursor)
        return {"start": self.start_mark, "cursor": batch.cursor, "more": batch.more, "events": batch.events}


def frame(event: dict) -> bytes:
    """One server-sent event (the plan's section 3). Its id is the cursor after it; `reset` has none."""
    lines = [f"id: {event['id']}"] if "id" in event else []
    lines += [f"event: {event['event']}", "data: " + json.dumps(event["data"], ensure_ascii=False, separators=(",", ":"))]
    return ("\n".join(lines) + "\n\n").encode("utf-8")


def frames(publisher: Publisher, run_id: str, cursor: str | None, clock: Clock, pause: Callable[[float], bool]) -> Iterator[bytes]:
    """A stream's frames (AC-CN1.10, 1.14): the events after a cursor, then each new one as the poll finds it.

    A comment line is sent when nothing else was for 15 seconds. `pause` waits until the files are looked at next
    and says whether the stream goes on; the stream ends when it says no.
    """
    said_at = clock()
    while True:
        batch = publisher.after(run_id, cursor)
        for event in batch.events:
            yield frame(event)
        now, cursor = clock(), batch.cursor
        if batch.events:
            said_at = now
        elif now - said_at >= limits.STREAM_COMMENT_S:
            yield KEEP_ALIVE
            said_at = now
        if not batch.more and not pause(batch.wait_s):
            return
