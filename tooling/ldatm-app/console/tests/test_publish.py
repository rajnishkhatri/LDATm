#!/usr/bin/env python3
"""The publisher: a run's rows in memory, the cursor and the poll (spec ldatm-console, AC-CN1.8, 1.10 to 1.13; ADR 0032).

Standard library only: python3 -B test_publish.py. Every test works on a copy of a fixture folder in a temporary
runs root, and steps a clock it hands in: none waits on a real one.
"""
from __future__ import annotations

import json
import os
import pathlib
import tempfile
import unittest

import bench

import limits
import project
import publish
import server as srv

MARK = "3fa9c210"
POLL_S = limits.RUN_POLL_MS / 1000
RUNNING = "app-author-running"
A_NEW_TURN = {"schema": 1, "run_id": RUNNING, "seq": 16, "at": "2026-12-20T09:01:20.000Z", "type": "model_turn", "stage": "author", "segment": 1,
              "part": "author", "turn": 4, "text": "The title is typed. I save the note.", "cut": False, "stop_reason": "tool_use"}


class Clock:
    """A clock a test steps by hand."""

    def __init__(self) -> None:
        self.now = 5000.0

    def __call__(self) -> float:
        return self.now

    def step(self, seconds: float) -> None:
        self.now += seconds


class Probe:
    """A stand-in for the page probe: it says what the test set, and keeps what it was asked."""

    def __init__(self, says: bool = True) -> None:
        self.says, self.asked = says, []

    def __call__(self, address: str) -> bool:
        self.asked.append(address)
        return self.says


class Counted:
    """The projection, with its calls counted."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, run_dir: pathlib.Path, answers) -> list[dict]:
        self.calls += 1
        return project.project(run_dir, answers)


def append_line(path: pathlib.Path, row: dict) -> None:
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")


def fold(state: dict[str, dict], events: list[dict]) -> dict[str, dict]:
    """What a page holds after a reply's events: rows by key, a `reset` first dropping what it held."""
    for event in events:
        if event["event"] == "reset":
            state.clear()
        elif event["event"] == "gone":
            state.pop(event["data"]["key"], None)
        else:
            state[event["data"]["key"]] = event["data"]
    return state


def shown(state: dict[str, dict]) -> list[dict]:
    return sorted(state.values(), key=lambda row: (row["order"], row["key"]))


def rows_of(events: list[dict]) -> list[dict]:
    return [event["data"] for event in events if event["event"] == "row"]


class Bench(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.runs = pathlib.Path(self.temp.name).resolve() / "runs"
        self.runs.mkdir()
        self.clock, self.probe, self.counted = Clock(), Probe(), Counted()
        self.publisher = publish.Publisher(self.runs, MARK, self.clock, self.probe, self.counted)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def copy(self, name: str) -> pathlib.Path:
        return bench.copy_of(name, self.runs)

    def poll(self, run_id: str, cursor: str | None) -> publish.Batch:
        """One step of the poll: the clock moves on by the poll's time, and the page asks again."""
        self.clock.step(POLL_S)
        return self.publisher.after(run_id, cursor)


class Cursor(Bench):
    def test_every_row_from_the_start(self) -> None:
        """AC-CN1.12 (ADR 0032): a page with no cursor gets `reset` and every row of the run, in order, each with the cursor after it as its id."""
        run_dir = self.copy(RUNNING)
        batch = self.publisher.after(RUNNING, None)
        expected = project.project(run_dir, lambda address: True)
        self.assertEqual(batch.events[0], {"event": "reset", "data": {}})
        self.assertEqual(rows_of(batch.events), expected)
        self.assertEqual([event["id"] for event in batch.events[1:]], [f"{MARK}.{n}" for n in range(1, len(expected) + 1)])
        self.assertEqual((batch.cursor, batch.more), (f"{MARK}.{len(expected)}", False))

    def test_a_cursor_from_another_start(self) -> None:
        """AC-CN1.8 (ADR 0032): a cursor whose start mark is not the server's gets `reset` and then every row, not the rows after its count."""
        self.copy(RUNNING)
        whole = self.publisher.after(RUNNING, None)
        self.assertGreater(len(whole.events), 6)
        for cursor in ("deadbeef.5", "deadbeef.0", f"{MARK}.9999", f"{MARK}.-1", f"{MARK}.x", f"{MARK}", "5", "", f"{MARK}.5.5", f" {MARK}.5", f"{MARK.upper()}.5"):
            batch = self.publisher.after(RUNNING, cursor)
            self.assertEqual(batch.events, whole.events, cursor)
            self.assertEqual(batch.cursor, whole.cursor, cursor)

    def test_a_cursor_of_this_start(self) -> None:
        """AC-CN1.10 (ADR 0032): a cursor of this start gets only what was published after it, and no `reset`."""
        self.copy(RUNNING)
        whole = self.publisher.after(RUNNING, None)
        self.assertEqual(self.publisher.after(RUNNING, whole.cursor).events, [])
        self.assertEqual(self.publisher.after(RUNNING, whole.cursor).cursor, whole.cursor)
        later = self.publisher.after(RUNNING, f"{MARK}.5")
        self.assertEqual(later.events, whole.events[6:])
        self.assertEqual(later.cursor, whole.cursor)

    def test_a_second_page_shows_what_the_first_shows(self) -> None:
        """AC-CN1.12 (ADR 0032): a page opened in the middle of a run folds to the rows, in the order, of a page open from the start."""
        run_dir = self.copy(RUNNING)
        first: dict[str, dict] = {}
        batch = self.publisher.after(RUNNING, None)
        fold(first, batch.events)
        append_line(run_dir / project.EVENTS_FILE, A_NEW_TURN)
        batch = self.poll(RUNNING, batch.cursor)
        self.assertNotIn("reset", [event["event"] for event in batch.events])
        fold(first, batch.events)
        second = fold({}, self.publisher.after(RUNNING, None).events)
        self.assertEqual(shown(second), shown(first))
        self.assertEqual(shown(first), project.project(run_dir, lambda address: True))
        self.assertIn("turn:16", second)

    def test_at_most_two_thousand_in_a_reply(self) -> None:
        """DR-CN1 (ADR 0032): a reply holds at most 2,000 rows and says there are more; the cursor it gives leads to the next ones."""
        many = [{"key": f"turn:{n}", "order": [float(n), 2, n], "kind": "turn", "at": None, "stage": "author", "src": "events"} for n in range(1, 4502)]
        publisher = publish.Publisher(self.runs, MARK, self.clock, self.probe, lambda run_dir, answers: many)
        (self.runs / "many").mkdir()
        got, cursor, sizes = [], None, []
        while True:
            batch = publisher.after("many", cursor)
            got += rows_of(batch.events)
            sizes.append(len(rows_of(batch.events)))
            cursor = batch.cursor
            if not batch.more:
                break
        self.assertEqual(sizes, [limits.ROWS_PER_REPLY, limits.ROWS_PER_REPLY, 501])
        self.assertEqual(got, many)
        self.assertEqual(cursor, f"{MARK}.4501")


class Poll(Bench):
    def test_an_appended_line_is_published_within_one_step(self) -> None:
        """AC-CN1.13 (ADR 0032): a line appended to the events file is published at the next step of the poll, with a handed-in clock."""
        run_dir = self.copy(RUNNING)
        cursor = self.publisher.after(RUNNING, None).cursor
        append_line(run_dir / project.EVENTS_FILE, A_NEW_TURN)
        self.assertEqual(self.publisher.after(RUNNING, cursor).events, [], "the files are looked at once in each step, not at every request")
        batch = self.poll(RUNNING, cursor)
        new = [row for row in rows_of(batch.events) if row["key"] == "turn:16"]
        self.assertEqual(len(new), 1)
        self.assertEqual((new[0]["text"], new[0]["turn"]), ("The title is typed. I save the note.", 4))

    def test_an_unchanged_folder_publishes_nothing(self) -> None:
        """AC-CN1.11 (ADR 0032): while no file of a run changes, nothing is published and the folder is not read again."""
        self.copy(RUNNING)
        cursor = self.publisher.after(RUNNING, None).cursor
        for _ in range(40):
            batch = self.poll(RUNNING, cursor)
            self.assertEqual((batch.events, batch.cursor), ([], cursor))
        self.assertEqual(self.counted.calls, 1)

    def test_a_changed_row_is_published_again_under_its_key(self) -> None:
        """AC-CN1.11 (ADR 0032): a row whose content changed is published again under its key, and a row that did not change is not."""
        run_dir = self.copy(RUNNING)
        whole = self.publisher.after(RUNNING, None)
        before = fold({}, whole.events)
        append_line(run_dir / project.EVENTS_FILE, A_NEW_TURN)
        batch = self.poll(RUNNING, whole.cursor)
        again = {row["key"]: row for row in rows_of(batch.events)}
        # The two waiting stages have no time of their own: each takes the newest time before it, so each moved.
        self.assertEqual(sorted(again), ["stage:replay", "stage:report", "turn:16"])
        for key in ("stage:replay", "stage:report"):
            self.assertGreater(again[key]["order"], before[key]["order"])
            self.assertEqual({k: v for k, v in again[key].items() if k != "order"}, {k: v for k, v in before[key].items() if k != "order"})
        self.assertEqual(batch.cursor, f"{MARK}.{len(whole.events) - 1 + 3}")

    def test_a_vanished_row_is_removed(self) -> None:
        """AC-CN1.11 (ADR 0032): a row that is no longer in the run is taken away by key, with no file changed: the retry wait, when its page stops answering."""
        self.copy("retry-waiting")
        key = "wait:retry_choice:retry:1"
        whole = self.publisher.after("retry-waiting", None)
        page = fold({}, whole.events)
        self.assertEqual((page[key]["served"], page["stage:intake"]["state"]), (True, "needs_you"))
        self.probe.says = False
        batch = self.poll("retry-waiting", whole.cursor)
        self.assertIn({"id": f"{MARK}.{len(whole.events)}", "event": "gone", "data": {"key": key}}, batch.events)
        fold(page, batch.events)
        self.assertNotIn(key, page)
        self.assertEqual(page["stage:intake"]["state"], "running")
        self.probe.says = True
        fold(page, self.poll("retry-waiting", batch.cursor).events)
        self.assertEqual(page[key]["served"], True)
        self.assertEqual(shown(page), shown(fold({}, self.publisher.after("retry-waiting", None).events)))

    def test_an_open_wait_is_asked_about_again(self) -> None:
        """AC-CN1.38 (ADR 0032): a run with an open wait has its form's page asked at each step, and is projected again only when the answer changed."""
        self.copy("app-ask-open")
        key = "wait:ask:ask-0001:1"
        whole = self.publisher.after("app-ask-open", None)
        self.assertEqual(fold({}, whole.events)[key]["served"], True)
        asked = len(self.probe.asked)
        self.assertEqual(self.poll("app-ask-open", whole.cursor).events, [])
        self.assertGreater(len(self.probe.asked), asked)
        self.assertEqual(self.counted.calls, 1)
        self.probe.says = False
        batch = self.poll("app-ask-open", whole.cursor)
        self.assertEqual([(row["key"], row["served"], row["state"]) for row in rows_of(batch.events)], [(key, False, "open")])
        self.assertEqual(self.counted.calls, 2)

    def test_only_a_file_the_rows_come_from_brings_a_read(self) -> None:
        """AC-CN1.6 (ADR 0032): a change under `runner-checkpoint/` brings no read, and a file touched with nothing new in it publishes nothing."""
        run_dir = self.copy("runner-made")
        cursor = self.publisher.after("runner-made", None).cursor
        (run_dir / "runner-checkpoint" / "state.json").write_text('{"changed": true}', encoding="utf-8")
        (run_dir / "runner-checkpoint" / "another.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.poll("runner-made", cursor).events, [])
        self.assertEqual(self.counted.calls, 1)
        os.utime(run_dir / project.EVENTS_FILE, ns=(1, 1))
        self.assertEqual(self.poll("runner-made", cursor).events, [])
        self.assertEqual(self.counted.calls, 2)

    def test_a_run_nobody_watches_is_dropped(self) -> None:
        """The plan's section 3 (ADR 0032): a run nobody asked about for five minutes is dropped from memory; a page that comes back gets `reset`, every row, and ids that go on."""
        self.copy(RUNNING)
        self.copy("app-pass")
        whole = self.publisher.after(RUNNING, None)
        count = len(whole.events) - 1
        self.clock.step(limits.UNWATCHED_RUN_S - 1)
        self.publisher.after("app-pass", None)
        self.assertIn(RUNNING, self.publisher.runs)
        self.clock.step(2)
        self.publisher.after("app-pass", None)
        self.assertEqual(sorted(self.publisher.runs), ["app-pass"])
        back = self.publisher.after(RUNNING, whole.cursor)
        self.assertEqual(back.events[0], {"event": "reset", "data": {}})
        self.assertEqual(rows_of(back.events), rows_of(whole.events))
        self.assertEqual([event["id"] for event in back.events[1:]], [f"{MARK}.{n}" for n in range(count + 1, 2 * count + 1)])
        self.assertEqual(self.publisher.after(RUNNING, back.cursor).events, [])

    def test_the_rows_as_last_read(self) -> None:
        """DR-CN4 (ADR 0032): the publisher gives a run's rows as it last read them, for the route that serves a screen a row names."""
        run_dir = self.copy(RUNNING)
        self.assertEqual(self.publisher.rows(RUNNING), project.project(run_dir, lambda address: True))


def served(**parts) -> bench.Served:
    return bench.Served(srv, routes=srv.C0_ROUTES + srv.C1_ROUTES, **parts)


class RowsRoute(unittest.TestCase):
    def test_the_rows_route(self) -> None:
        """DR-CN1 (ADR 0032): GET /api/runs/<run>/rows gives the start mark, the events, the new cursor and whether there are more."""
        with served() as s:
            run_dir = bench.copy_of(RUNNING, s.root / "runs")
            reply = s.ask("GET", f"/api/runs/{RUNNING}/rows")
            self.assertEqual((reply.status, reply.header("Content-Type")), (200, "application/json; charset=utf-8"))
            body = reply.json()
            expected = project.project(run_dir, lambda address: True)
            self.assertEqual(sorted(body), ["cursor", "events", "more", "start"])
            self.assertEqual((body["start"], body["more"], body["cursor"]), (s.server.start_mark, False, f"{s.server.start_mark}.{len(expected)}"))
            self.assertEqual(body["events"][0], {"event": "reset", "data": {}})
            self.assertEqual(rows_of(body["events"]), expected)
            after = s.ask("GET", f"/api/runs/{RUNNING}/rows?after={body['cursor']}").json()
            self.assertEqual((after["events"], after["cursor"]), ([], body["cursor"]))

    def test_the_rows_route_with_another_starts_cursor(self) -> None:
        """AC-CN1.8 (ADR 0032): over the wire, a cursor from another start gets `reset` and then every row."""
        with served() as s:
            bench.copy_of(RUNNING, s.root / "runs")
            whole = s.ask("GET", f"/api/runs/{RUNNING}/rows").json()
            for query in ("after=deadbeef.5", "after=", "after=5", f"after={s.server.start_mark}.5&after=deadbeef.5", "after=%64eadbeef.5"):
                self.assertEqual(s.ask("GET", f"/api/runs/{RUNNING}/rows?{query}").json()["events"], whole["events"], query)
            part = s.ask("GET", f"/api/runs/{RUNNING}/rows?x=1&after={s.server.start_mark}.5").json()
            self.assertEqual(part["events"], whole["events"][6:])

    def test_the_rows_route_refuses_a_run_that_is_not_one(self) -> None:
        """AC-CN0.6 (ADR 0032): the rows route answers 404 run_unknown for a name that is not a folder directly under the runs root."""
        with served() as s:
            bench.copy_of(RUNNING, s.root / "runs")
            (s.root / "runs" / "runner.lock").write_text("{}", encoding="utf-8")
            os.symlink(s.root / "runs" / RUNNING, s.root / "runs" / "linked")
            for name in ("no-such-run", "runner.lock", "linked", "..", "%2e%2e", RUNNING.upper(), f"{RUNNING}%2Fsources", "a" * (limits.RUN_ID_MAX_CHARS + 1)):
                reply = s.ask("GET", f"/api/runs/{name}/rows")
                self.assertEqual((reply.status, reply.json()), (404, {"error": "run_unknown"}), name)


if __name__ == "__main__":
    unittest.main()
