"""The projection: a run folder's files to console rows (spec ldatm-console, AC-CN1.1 to 1.7 and DR-CN4; ADR 0032).

Standard library and the viewer's readers only. `project` is one pure function of a run folder's files and of what
the handed-in `answers` says about a page's address: the same files give the same rows, keys and order. It writes
nothing, and a file that is missing or damaged leaves rows out and raises nothing.

What it reads: the events file, the step file, the intake and its approval mark, the Author's meta and pause files,
an ask's and a review's request, answer and state files, the replay log, the verdict, the walkthrough's trace, and
the state files of the intake form, the resolve studio and the retry page. What it never reads: a token file,
anything under `runner-checkpoint/`, a `.env` file, anything under a `secrets` folder, or a screen's bytes. A screen
is named in a row and looked for by name; it is not opened. Of a screen's page source it has `screens.py` read the
head, for the screen's size alone: a row holds a target's box in percent, and nothing of the source.
"""
from __future__ import annotations

import dataclasses
import os
import pathlib
import re
import socket
import sys
from typing import Callable

HERE = pathlib.Path(__file__).resolve().parent
# Isolated mode (-I) leaves the script's folder off the import path, so this module adds its own and the viewer's.
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(HERE.parent / "viewer") not in sys.path:
    sys.path.append(str(HERE.parent / "viewer"))

import build_viewer as viewer  # noqa: E402
import limits  # noqa: E402
import screens  # noqa: E402
import stage_state  # noqa: E402
import words  # noqa: E402

EVENTS_FILE = "run-events.jsonl"
STEPS_FILE = "author-steps.jsonl"
STAGES = ("intake", "resolve", "author", "replay", "report")
STAGE_ROW_TYPES = ("stage_started", "stage_ended", "paused", "resumed")
DEVICE_PHASES = ("observe", "act")
EVENT_KINDS = {"model_turn": "turn", "thinking": "thinking", "tool_refused": "refusal"}
STAMPED = ("authored", "awaiting_review")
# A saved screen's name as the observe helper writes it: a picture directly in the run's `sources` folder.
SCREEN = re.compile(r"sources/([A-Za-z0-9][A-Za-z0-9_.-]*\.png)")
FIELD_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}")
GESTURE = re.compile(r"[a-z_]{1,24}")
SENTENCE_END = re.compile(r"[.!?]+(?=\s|$)")
TYPED = "[typed]"
ASK_ID = re.compile(r"ask-[0-9]{4,}")
VERDICT = re.compile(r"[A-Z][A-Z_]{0,39}")
PLAIN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
ASK_KINDS = ("ask", "unavailable")
NEXT_FORMS = ("ask_back", "confirm")
# AC-CN1.37: a page's address is one of these two, a port, and one slash. Nothing else is shown or asked.
LOOPBACK = ("http://127.0.0.1:", "http://localhost:")
HIGHEST_PORT = 0xFFFF
MS = 1000
ASK_FILE = re.compile(r"(ask-[0-9]{4,})(?:\.t([0-9]+))?\.(json|answer\.json|server\.json)")
# Where a row sorts among rows of the same time: the run first, the ending last. A row with no time of its own
# sorts after every row that has one, by its stage and then by its kind (see `in_order`).
RANKS = {"run": 0, "stage": 1, "turn": 2, "thinking": 2, "refusal": 2, "step": 3, "wait": 4, "answer": 5, "file": 6, "replay": 7, "note": 8, "ending": 9}
LATE = max(RANKS.values()) + 1
# A character of text is at most four bytes, so a text this long always fits a row's largest value.
VALUE_CHARS = limits.ROW_VALUE_BYTES // 4
CUT_MARK = " […]"

Answers = Callable[[str], bool]


@dataclasses.dataclass(frozen=True)
class Facts:
    """What one read of a run folder found. Every part is empty when its file is missing or can't be read."""

    run_dir: pathlib.Path
    name: str
    names: frozenset[str]  # the entries directly in the folder
    sources: frozenset[str]  # the entries of its `sources` folder, by name; none is opened
    asks: dict  # ask id -> turn -> {"json": name, "answer.json": name, "server.json": name}
    events: tuple[dict, ...]
    skipped: dict
    steps: tuple[dict, ...]  # each with its place in the step file under "_line", from 1
    intake: dict
    meta: dict
    pause: dict
    trace: dict
    verdict: dict
    replay: tuple[dict, ...]

    def has(self, name: str) -> bool:
        return name in self.names

    def read(self, name: str) -> dict:
        """A JSON object directly in the folder, or `{}`. Only a name the folder's own listing holds is opened."""
        return viewer.read_json(self.run_dir / name) if name in self.names else {}

    def read_ask(self, ask_id: str, turn: int, part: str) -> dict:
        name = self.asks.get(ask_id, {}).get(turn, {}).get(part)
        return viewer.read_json(self.run_dir / "asks" / name) if name else {}

    @property
    def approved(self) -> bool:
        """An intake a person approved through the form, as the stage runner's routing reads it (DR-SR1, row 3)."""
        return self.has("intake.json") and self.has("intake-approved.sha256")

    def stage_rows(self, stage: str) -> list[dict]:
        return [row for row in self.events if row.get("stage") == stage and row.get("type") in STAGE_ROW_TYPES]

    def device_lines(self) -> list[dict]:
        return [line for line in self.steps if line.get("phase") in DEVICE_PHASES]


def listing(folder: pathlib.Path) -> frozenset[str]:
    """The names directly in a folder. None when the folder isn't there or can't be listed (AC-CN1.2)."""
    try:
        return frozenset(entry.name for entry in os.scandir(folder))
    except OSError:
        return frozenset()


def ask_files(run_dir: pathlib.Path, names: frozenset[str]) -> dict:
    """The asks folder's request, answer and state files, by ask id and turn. A token file's name matches nothing here."""
    found: dict = {}
    for name in sorted(listing(run_dir / "asks")) if "asks" in names else []:
        match = ASK_FILE.fullmatch(name)
        if match:
            found.setdefault(match.group(1), {}).setdefault(int(match.group(2) or 1), {})[match.group(3)] = name
    return found


def read(run_dir: pathlib.Path) -> Facts:
    run_dir = pathlib.Path(run_dir)
    names = listing(run_dir)
    events, skipped = viewer.read_events(run_dir / EVENTS_FILE) if EVENTS_FILE in names else ([], {"type": 0, "schema": 0, "parse": 0})
    steps = [dict(line, _line=number) for number, line in enumerate(viewer.read_lines(run_dir / STEPS_FILE), 1)] if STEPS_FILE in names else []

    def one(name: str) -> dict:
        return viewer.read_json(run_dir / name) if name in names else {}

    return Facts(
        run_dir=run_dir, name=run_dir.name, names=names, sources=listing(run_dir / "sources") if "sources" in names else frozenset(),
        asks=ask_files(run_dir, names), events=tuple(events), skipped=skipped, steps=tuple(steps),
        intake=one("intake.json"), meta=one("author-meta.json"), pause=one("pause-state.json"),
        trace=one("navigation-trace.json"), verdict=one("verdict.json"),
        # The replay log as the report reads it: one line for each replay run, a line marked `replay: false` left out.
        replay=tuple(line for line in viewer.read_lines(run_dir / "replay-log.jsonl") if line.get("replay") is not False)
        if "replay-log.jsonl" in names else (),
    )


def text_of(value: object) -> str | None:
    return value if isinstance(value, str) else None


def whole(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def part(value: object, key: str) -> object:
    """A key of a value that should be an object, or None."""
    return value.get(key) if isinstance(value, dict) else None


def fit(text: str) -> str:
    """A text no row's value is too long for (DR-CN4: a row never holds a value over 64 KB)."""
    return text if len(text) <= VALUE_CHARS else text[: VALUE_CHARS - len(CUT_MARK)] + CUT_MARK


def bounded(value: object) -> object:
    """A row's value with every text in it cut to a row's largest value: whatever a file holds, no row holds more."""
    if isinstance(value, str):
        return fit(value)
    if isinstance(value, dict):
        return {key: bounded(inner) for key, inner in value.items()}
    return [bounded(inner) for inner in value] if isinstance(value, list) else value


def row(key: str, kind: str, at: object, stage: str | None, src: str, line: int = 0, **own: object) -> dict:
    """A console row with DR-CN4's common fields first. Its `order` is set once every row of the run is known."""
    time = viewer.parse_time(at)
    return {"key": key, "order": [time, RANKS[kind], line], "kind": kind, "at": at if time is not None else None, "stage": stage, "src": src,
            **{name: bounded(value) for name, value in own.items()}}


def run_row(facts: Facts) -> dict:
    """DR-CN4's `run` row: from the run card, found by its type wherever it is, and the intake; else from the files."""
    card = next((r for r in facts.events if r.get("type") == "run_card"), {})
    target = part(facts.intake, "target")
    app = text_of(part(target, "app_path"))
    started = text_of(facts.intake.get("started_at")) or text_of(card.get("at"))
    return row(
        "run", "run", started, None, "events" if card else "files",
        run_id=facts.name, app=pathlib.PurePosixPath(app).name if app else None,
        platform=text_of(card.get("platform")) or text_of(part(target, "platform")), device=text_of(part(target, "device_name")),
        version=text_of(part(target, "platform_version")),
        agent=text_of(card.get("agent")) or text_of(facts.meta.get("agent")), loop=text_of(card.get("loop")),
        model=text_of(card.get("model_requested")) or text_of(facts.meta.get("model")),
        fixture=card.get("fixture") if isinstance(card.get("fixture"), bool) else None,
        started_at=started if viewer.parse_time(started) is not None else None,
    )


def count_of(number: int, one: str, many: str) -> str:
    return f"{number} {one if number == 1 else many}"


def note_rows(facts: Facts, screens_missing: int) -> list[dict]:
    """DR-CN4's `note` rows: what the reader couldn't show, with counts (AC-CN1.1), and a run with no events file (AC-CN1.3)."""
    rows = []
    counts = {"type": facts.skipped["type"], "schema": facts.skipped["schema"], "parse": facts.skipped["parse"], "screens": screens_missing}
    skipped = counts["type"] + counts["schema"] + counts["parse"]
    if skipped or screens_missing:
        said = []
        if skipped:
            why = [f"{counts['type']} of a type this page doesn't know" if counts["type"] else "",
                   f"{counts['schema']} of a schema it doesn't know" if counts["schema"] else "",
                   f"{counts['parse']} that can't be read as a row" if counts["parse"] else ""]
            said.append(f"{count_of(skipped, 'row', 'rows')} of the events file couldn't be shown: {', '.join(w for w in why if w)}.")
        if screens_missing:
            said.append(f"{count_of(screens_missing, 'saved screen is', 'saved screens are')} missing.")
        rows.append(row("note:unread", "note", None, None, "events" if skipped else "files", what="unread", counts=counts, text=" ".join(said)))
    if not facts.has(EVENTS_FILE):
        rows.append(row("note:no_events", "note", None, None, "files", what="no_events", counts={},
                        text="This run's agent wrote no model rows, so its model turns can't be shown."))
    return rows


def loopback(address: object) -> str | None:
    """AC-CN1.37: the address, when it is `http://127.0.0.1:<port>/` or `http://localhost:<port>/`; else None."""
    if not isinstance(address, str):
        return None
    for prefix in LOOPBACK:
        port = address[len(prefix):-1]
        if address.startswith(prefix) and address.endswith("/") and port.isascii() and port.isdigit() and 0 < int(port) <= HIGHEST_PORT:
            return address
    return None


def page_answers(address: str) -> bool:
    """Whether something listens at a page's port on this Mac (AC-CN1.38). Any other address is not asked."""
    if loopback(address) is None:
        return False
    port = int(address[:-1].rsplit(":", 1)[1])
    try:
        socket.create_connection(("127.0.0.1", port), timeout=limits.PAGE_PROBE_TIMEOUT_MS / MS).close()
    except OSError:
        # Nothing listens there, or it didn't answer in time: the form isn't being served.
        return False
    return True


def pauses(facts: Facts, stage: str) -> list[dict]:
    """Each `paused` row of a stage, the `resumed` row that answered it, and whether the stage still waits at it."""
    rows = facts.stage_rows(stage)
    found = []
    for index, paused in enumerate(rows):
        if paused.get("type") != "paused":
            continue
        later = rows[index + 1:]
        resumed = next((r for r in later if r.get("type") == "resumed" and r.get("open_id") == paused.get("open_id")), None)
        found.append({"row": paused, "resumed_at": text_of(resumed.get("at")) if resumed else None,
                      "waiting": all(r.get("type") == "stage_ended" and r.get("outcome") == "paused" for r in later)})
    return found


def wait_row(kind: str, wait_id: str, turn: int, stage: str, src: str, opened_at: object, asked: str, form: str | None,
             is_open: bool, page: object, answered_at: object, answers: Answers) -> dict:
    """DR-CN4's `wait` row. The page's address is given only while the wait is open and only when it is this Mac's own."""
    address = loopback(page) if is_open else None
    return row(f"wait:{kind}:{wait_id}:{turn}", "wait", opened_at, stage, src, line=turn, wait=kind, id=wait_id, turn=turn, form=form,
               opened_at=opened_at if viewer.parse_time(opened_at) is not None else None, asked=asked, address=address, served=bool(answers(address)) if address else False,
               state="open" if is_open else "answered", answered_at=None if is_open else text_of(answered_at))


def answer_row(kind: str, wait_id: str, turn: int, at: object, answer: object, said: str | None, asked_again: bool) -> dict:
    """DR-CN4's `answer` row, from a form's answer file."""
    return row(f"answer:{kind}:{wait_id}:{turn}", "answer", at, "author", "files", line=turn, wait=kind, id=wait_id, turn=turn,
               answer=text_of(answer), words=fit(said) if said else None, asked_again=asked_again)


def approval_waits(facts: Facts, answers: Answers) -> list[dict]:
    """The intake's approval: a `paused` row where the run has one; else the files, while the form is served and no intake is there."""
    found = [pause for pause in pauses(facts, "intake") if pause["row"].get("kind") == "approval"]
    if found:
        is_open = found[-1]["waiting"] and not facts.has("intake.json")
        opened, src, answered_at = found[-1]["row"].get("at"), "events", found[-1]["resumed_at"] or facts.intake.get("approved_at")
    elif not facts.has("intake.json") and facts.has("server-state.json") and not facts.stage_rows("intake"):
        is_open, opened, src, answered_at = True, None, "files", None
    else:
        return []
    page = facts.read("server-state.json").get("url") if is_open else None
    return [wait_row("approval", "glance", 1, "intake", src, opened, words.APPROVAL, None, is_open, page, answered_at, answers)]


def answer_words(answer: dict) -> str | None:
    """A person's words or choice, from an ask's answer file."""
    for key in ("text", "choice"):
        if isinstance(answer.get(key), str):
            return answer[key]
    picked = [f"{item['answer']} {item['row']}" for item in (answer["answers"] if isinstance(answer.get("answers"), list) else [])
              if isinstance(item, dict) and isinstance(item.get("answer"), str) and isinstance(item.get("row"), str)]
    return ", ".join(picked) or None


def ask_waits(facts: Facts, answers: Answers) -> list[dict]:
    """An ask's `wait` and `answer` rows: one wait for each turn of its form, and one answer for each answer file."""
    paused = {pause["row"]["open_id"]: pause for pause in pauses(facts, "author")
              if pause["row"].get("kind") in ASK_KINDS and isinstance(pause["row"].get("open_id"), str)}
    held = text_of(part(facts.pause.get("open"), "id")) if part(facts.pause.get("open"), "kind") in ASK_KINDS else None
    waiting = next((ask_id for ask_id, pause in paused.items() if pause["waiting"]), None) if facts.stage_rows("author") else held
    rows = []
    for ask_id in sorted(item for item in stage_state.ask_ids(facts) | {held, waiting} if isinstance(item, str) and ASK_ID.fullmatch(item)):
        pause = paused.get(ask_id)
        kind = pause["row"]["kind"] if pause else part(facts.pause.get("open"), "kind") if held == ask_id else "ask"
        turns = sorted(facts.asks.get(ask_id, {})) or [1]
        before: dict = {}
        for turn in turns:
            request, answer = facts.read_ask(ask_id, turn, "json"), facts.read_ask(ask_id, turn, "answer.json")
            if turn == turns[0]:
                line = next((item for item in facts.steps if item.get("phase") == "ask" and item.get("ask_id") == ask_id), {})
                opened = pause["row"].get("at") if pause else line.get("opened_at") or (facts.pause.get("paused_at") if held == ask_id else None)
            else:
                # A later turn's form opens when the helper has read the answer before it.
                opened = next((item.get("read_at") for item in facts.steps if item.get("phase") == "reading" and item.get("ask_id") == ask_id
                               and item.get("turn") == turn - 1), None) or before.get("answered_at")
            is_open = turn == turns[-1] and not answer and waiting == ask_id
            form = request.get("kind") if request.get("kind") in NEXT_FORMS else text_of(request.get("form")) or ("signed" if request else None)
            asked = words.ask(request) if kind == "ask" else f"{words.FORM_NOT_SHOWN} {words.ask(request)}"
            rows.append(wait_row(kind, ask_id, turn, "author", "events" if pause and turn == turns[0] else "files", opened, asked, form, is_open,
                                 facts.read_ask(ask_id, turn, "server.json").get("url") if is_open else None,
                                 answer.get("answered_at") or (pause["resumed_at"] if pause and turn == turns[-1] else None), answers))
            if answer:
                again = facts.read_ask(ask_id, turn + 1, "json").get("kind") == "ask_back"
                rows.append(answer_row(kind, ask_id, turn, answer.get("answered_at"), answer.get("kind"), answer_words(answer), again))
            before = answer
    return rows


def review_waits(facts: Facts, answers: Answers) -> list[dict]:
    """A review's `wait` row, and its `answer` row once the review is decided."""
    found = [pause for pause in pauses(facts, "author") if pause["row"].get("kind") == "review"]
    request, decision = facts.read("review-request.json"), facts.read("review-decision.json")
    review_id, resumed_at = "review", None
    if found:
        named = found[-1]["row"].get("open_id")
        review_id = named if isinstance(named, str) and PLAIN_ID.fullmatch(named) else review_id
        opened, src, waiting, resumed_at = found[-1]["row"].get("at"), "events", found[-1]["waiting"], found[-1]["resumed_at"]
    elif facts.meta.get("status") == "awaiting_review" or request:
        line = next((item for item in facts.steps if item.get("phase") == "review_request"), {})
        opened, src, waiting = line.get("requested_at"), "files", facts.meta.get("status") == "awaiting_review"
    else:
        return []
    is_open = waiting and not decision
    items = request.get("items") if isinstance(request.get("items"), list) else facts.meta.get("review_items")
    page = (facts.read("review-server.json").get("url") or facts.meta.get("review_url")) if is_open else None
    rows = [wait_row("review", review_id, 1, "author", src, opened, words.review(len(items) if isinstance(items, list) else 0), None, is_open, page,
                     decision.get("answered_at") or resumed_at, answers)]
    if decision:
        said = next((decision[key] for key in ("justification", "reason", "note") if isinstance(decision.get(key), str) and decision[key]), None)
        rows.append(answer_row("review", review_id, 1, decision.get("answered_at"), decision.get("decision"), said, False))
    return rows


def walkthrough_waits(facts: Facts, answers: Answers) -> list[dict]:
    """A needed walkthrough (DR-CN4): read from the files alone, open while the approved intake wants one and no trace is there."""
    if not facts.approved or facts.intake.get("want_resolve_walkthrough") is not True:
        return []
    is_open = not facts.has("navigation-trace.json")
    page = facts.read("resolve-server-state.json").get("url") if is_open else None
    return [wait_row("walkthrough_needed", "walkthrough", 1, "resolve", "files", facts.intake.get("finished_at"), words.WALKTHROUGH, None, is_open,
                     page, facts.trace.get("finished_at"), answers)]


def retry_waits(facts: Facts, answers: Answers) -> list[dict]:
    """Provisioning's retry-or-stop page (DR-CN4): read from the files alone, and a wait only while its page answers.

    The intake helper leaves `unreachable-choice.json` in the folder after the choice is made, so the file alone
    doesn't say the page is open: the page does, by answering.
    """
    status = part(facts.intake.get("provision"), "status")
    if not facts.has("unreachable-choice.json") or not facts.has("intake.json") or status in stage_state.PROVISIONED:
        return []
    made = wait_row("retry_choice", "retry", 1, "intake", "files", facts.intake.get("finished_at"), words.RETRY, None, True,
                    facts.read("unreachable-choice.json").get("url"), None, answers)
    return [made] if made["served"] else []


def stage_rows(stages: list[dict]) -> list[dict]:
    """DR-CN4's `stage` rows: one for each of the five stages, with its state of DR-CN3."""
    return [row(f"stage:{found['stage']}", "stage", found["at"], found["stage"], found["src"], line=index, state=found["state"], fact=found["fact"],
                reason=found["reason"], **{"class": found["class"]}, rules=found["rules"], ms=found["ms"], ended_at=found["ended_at"])
            for index, found in enumerate(stages, 1)]


def sentences(text: str) -> int:
    return len(SENTENCE_END.findall(text)) or (1 if text.strip() else 0)


def event_rows(facts: Facts) -> list[dict]:
    """The `turn`, `thinking` and `refusal` rows, one for each such row of the events file, keyed by its sequence number.

    A refused call's row holds the refusal and the names of the input's fields. The events file holds no value of a
    refused input, and a "name" that isn't a plain field name is left out.
    """
    rows = []
    for event in facts.events:
        kind, seq = EVENT_KINDS.get(event.get("type")), whole(event.get("seq"))
        if kind is None or seq is None:
            continue
        own: dict = {"part": text_of(event.get("part")), "turn": whole(event.get("turn")), "segment": whole(event.get("segment"))}
        if kind == "refusal":
            fields = event.get("fields") if isinstance(event.get("fields"), list) else []
            own.update(tool=text_of(event.get("name")), refusal=fit(text_of(event.get("reason")) or ""),
                       fields=[name for name in fields if isinstance(name, str) and FIELD_NAME.fullmatch(name)])
        else:
            text = text_of(event.get("text")) or ""
            own.update(text=fit(text), cut=event.get("cut") is True or len(text) > VALUE_CHARS)
            own.update({"stop_reason": text_of(event.get("stop_reason"))} if kind == "turn" else {"sentences": sentences(text)})
        rows.append(row(f"{kind}:{seq}", kind, event.get("at"), text_of(event.get("stage")), "events", line=seq, **own))
    return rows


def device_calls(facts: Facts) -> list[dict]:
    """Each observe and act call of the events file, with its result's time and the step-file line its result names."""
    results = {r["call_id"]: r for r in facts.events if r.get("type") == "tool_result" and isinstance(r.get("call_id"), str)}
    calls = []
    for call in facts.events:
        if call.get("type") != "tool_call" or call.get("name") not in DEVICE_PHASES or not isinstance(call.get("call_id"), str):
            continue
        result = results.get(call["call_id"], {})
        ref = result.get("ref")
        calls.append({"call_id": call["call_id"], "name": call["name"], "turn": whole(call.get("turn")), "from": viewer.parse_time(call.get("at")),
                      "to": viewer.parse_time(result.get("at")), "answered": bool(result),
                      "line": whole(part(ref, "line")) if part(ref, "file") == STEPS_FILE else None})
    return calls


def join(lines: list[dict], calls: list[dict]) -> dict[int, dict]:
    """A step-file line's call (AC-CN1.22): the call whose result names the line; else the call of the same tool
    whose time, from its call to its result, holds the line's. A line with neither has no call."""
    joined = {call["line"]: call for call in reversed(calls) if call["line"] is not None}
    taken = {call["call_id"] for call in joined.values()}
    for line in lines:
        at = viewer.parse_time(line.get("started_at"))
        if line["_line"] in joined or at is None:
            continue
        for call in calls:
            inside = call["from"] is not None and call["from"] <= at and (at <= call["to"] if call["to"] is not None else not call["answered"])
            if call["call_id"] not in taken and call["line"] is None and call["name"] == line.get("phase") and inside:
                joined[line["_line"]] = call
                taken.add(call["call_id"])
                break
    return joined


def screen_of(line: dict | None) -> str | None:
    """The saved screen an observe line names, when the name is a picture in the run's own `sources` folder."""
    name = line.get("screenshot") if line else None
    return name if isinstance(name, str) and SCREEN.fullmatch(name) else None


def target_of(line: dict, seen: dict | None) -> dict | None:
    """The element an act line names, with its words on the screen seen before it."""
    chosen = text_of(line.get("candidate_id"))
    if chosen is None:
        return None
    shown = seen.get("candidates") if seen and isinstance(seen.get("candidates"), list) else []
    words = next((text_of(item.get("text")) for item in shown if isinstance(item, dict) and item.get("candidate_id") == chosen), None)
    return {"id": fit(chosen), "text": fit(words) if words else None}


def target_box(facts: Facts, line: dict, seen: dict | None) -> dict | None:
    """The target's box in percent of the screen it was seen on (DR-CN4): its box from the step file, and the
    screen's size from that screen's page source. None when either is missing."""
    shown = seen.get("candidates") if seen and isinstance(seen.get("candidates"), list) else []
    bounds = next((item.get("bounds") for item in shown if isinstance(item, dict) and item.get("candidate_id") == line.get("candidate_id")), None)
    source = seen.get("page_source_path") if seen else None
    prefix = screens.FOLDER + "/"
    if bounds is None or not isinstance(source, str) or not source.startswith(prefix) or source[len(prefix):] not in facts.sources:
        return None
    return screens.percent(bounds, screens.screen_box(facts.run_dir, source[len(prefix):]))


def act_detail(line: dict, target: dict | None) -> str:
    """What an act did, in words. What was typed is never shown: the step file holds a stand-in, and so does this."""
    gesture = text_of(line.get("gesture"))
    name = (f'"{target["text"]}"' if target["text"] else target["id"]) if target else None
    if gesture is None:
        return "no gesture"
    if gesture == "type":
        return f"type {TYPED} into {name}" if name else f"type {TYPED}"
    gesture = gesture if GESTURE.fullmatch(gesture) else "gesture"
    return f"{gesture} {name}" if name else gesture


def act_result(line: dict) -> str | None:
    if line.get("committed") is False:
        return "not done"
    if line.get("committed") is not True:
        return None
    return {"departed": "done, the screen changed", "present": "done, the screen stayed"}.get(text_of(line.get("settle_outcome")), "done")


def step_rows(facts: Facts) -> tuple[list[dict], int]:
    """The `step` rows, one for each observe and act line of the step file, and how many saved screens are missing.

    An act's screen before is the screen last seen before it; its screen after is the next one seen before the
    next act. A screen is named, and looked for by name in the folder's listing; it is not opened.
    """
    lines = facts.device_lines()
    joined = join(lines, device_calls(facts))
    rows, gone, seen = [], set(), None
    for index, line in enumerate(lines):
        call = joined.get(line["_line"], {})
        own: dict = {"n": index + 1, "verb": line["phase"], "box": None}
        if line["phase"] == "observe":
            seen = line
            shown = whole(line.get("candidate_count"))
            shown = shown if shown is not None else len(line.get("candidates")) if isinstance(line.get("candidates"), list) else 0
            reason = text_of(line.get("screenshot_reason"))
            own.update(detail=f"{count_of(shown, 'element', 'elements')} seen", settle_s=None, before=screen_of(line), after=None, target=None,
                       result=f"no screen saved: {fit(reason)}" if line.get("screenshot") is None and reason else None)
        else:
            after = lines[index + 1] if index + 1 < len(lines) and lines[index + 1]["phase"] == "observe" else None
            settle = line.get("settle_wait_s")
            target = target_of(line, seen)
            own.update(detail=act_detail(line, target), result=act_result(line), before=screen_of(seen), after=screen_of(after), target=target,
                       box=target_box(facts, line, seen) if target else None,
                       settle_s=settle if isinstance(settle, (int, float)) and not isinstance(settle, bool) else None)
        missing = [side for side in ("before", "after") if own[side] and SCREEN.fullmatch(own[side]).group(1) not in facts.sources]
        gone |= {own[side] for side in missing}
        rows.append(row(f"step:{line['_line']}", "step", line.get("started_at"), "author", "files", line=line["_line"], n=own["n"], verb=own["verb"],
                        detail=own["detail"], result=own["result"], settle_s=own["settle_s"], before=own["before"], after=own["after"], missing=missing,
                        target=own["target"], box=own["box"], call_id=call.get("call_id"), turn=call.get("turn")))
    return rows, len(gone)


def file_rows(facts: Facts) -> list[dict]:
    """DR-CN4's `file` row: the stamped script, by name, with its number of steps. A draft has none."""
    script = text_of(facts.meta.get("script_path"))
    if not script or facts.meta.get("status") not in STAMPED:
        return []
    return [row("file", "file", facts.meta.get("finished_at"), "author", "files", name=fit(pathlib.PurePosixPath(script).name),
                steps=whole(facts.meta.get("steps_authored")))]


def replay_rows(facts: Facts) -> list[dict]:
    """DR-CN4's `replay` rows: one for each step of each run in the replay log.

    The log holds, for a step, the rungs it was authored and found by, and whether it was missed or amber. It holds
    no words of the step and no screen of it, so those two are empty here. The run's cause is given for a missed step.
    """
    rows = []
    for position, line in enumerate(facts.replay, 1):
        steps = [step for step in line.get("steps") or [] if isinstance(step, dict)] if isinstance(line.get("steps"), list) else []
        run = whole(line.get("run"))
        for n, step in enumerate(steps, 1):
            result = "fail" if step.get("missed") is True else "amber" if step.get("amber") is True else "pass"
            cause = text_of(line.get("cause")) if result == "fail" else None
            rows.append(row(f"replay:{position}:{n}", "replay", None, "replay", "files", line=len(rows) + 1, run=run if run is not None else position,
                            n=n, of=len(steps), words=None, result=result, cause=fit(cause) if cause else None, screen=None))
    return rows


def ending_rows(facts: Facts, stages: list[dict]) -> list[dict]:
    """DR-CN4's `ending` row (DR-CN5): the first stage the run ended in; else the report's verdict. A run still going has none."""
    ended = next((found for found in stages if found["state"] in words.ENDING_KINDS), None)
    if ended:
        kind, stage, said = ended["state"], ended["stage"], fit(words.plain(ended["reason"], ended["rules"]))
        at, src, reason, reason_class, rules = ended["ended_at"], ended["src"], ended["reason"], ended["class"], ended["rules"]
    else:
        report, verdict = stages[-1], text_of(facts.verdict.get("verdict"))
        if report["state"] != "done" or verdict is None or not VERDICT.fullmatch(verdict):
            return []
        failing = next((line for line in facts.replay if line.get("result") == "fail" and isinstance(line.get("steps"), list)), {"steps": []})
        missed = [n for n, step in enumerate(failing["steps"], 1) if isinstance(step, dict) and step.get("missed") is True]
        kind, stage, said = words.verdict(verdict, missed, len(failing["steps"]))
        at, src, reason, reason_class, rules = report["ended_at"], report["src"], None, None, []
    return [row("ending", "ending", at, stage, src, ending=kind, word=words.KIND_WORDS[kind], reason=reason, **{"class": reason_class}, rules=rules,
                words=said, sentence=fit(words.sentence(kind, stage, said)))]


def stage_index(stage: str | None) -> int:
    return STAGES.index(stage) + 1 if stage in STAGES else 0


def in_order(rows: list[dict]) -> list[dict]:
    """Set each row's order key and sort by it (DR-CN4): the time, a source rank, a line number.

    A row with no time of its own takes the latest time among the rows of its stage and of the stages before it, and
    a rank above every timed row's: its stage's place, then its kind. So it sorts after what led to it, a later
    stage's row after an earlier stage's. The run's row is always first. The ending is about the whole run: it lends its time to no other row, and
    with no time of its own it sorts last of all.
    """
    timed = [(stage_index(r["stage"]), r["order"][0]) for r in rows if r["order"][0] is not None and r["kind"] != "ending"]
    earliest = min((time for _, time in timed), default=None)
    for r in rows:
        if r["kind"] == "run" and earliest is not None and (r["order"][0] is None or r["order"][0] > earliest):
            # The run's row is first: a run whose start can't be read, or is later than a row of it, starts at its earliest row.
            r["order"][0] = earliest
    for r in rows:
        if r["order"][0] is None:
            reach = len(STAGES) if r["kind"] == "ending" else stage_index(r["stage"])
            r["order"][0] = max((time for index, time in timed if index <= reach), default=earliest or 0.0)
            r["order"][1] += LATE * (1 + reach)
        r["order"][0] = float(r["order"][0])
    return sorted(rows, key=lambda r: (r["order"], r["key"]))


def project(run_dir: pathlib.Path, answers: Answers) -> list[dict]:
    """A run folder's console rows, in order. `answers` says whether a page on this Mac answers at an address."""
    facts = read(run_dir)
    steps, screens_missing = step_rows(facts)
    retry = retry_waits(facts, answers)
    stages = stage_state.stages(facts, bool(retry))
    rows = [run_row(facts)] + stage_rows(stages) + event_rows(facts) + steps + file_rows(facts) + replay_rows(facts) + ending_rows(facts, stages)
    rows += approval_waits(facts, answers) + ask_waits(facts, answers) + review_waits(facts, answers) + walkthrough_waits(facts, answers) + retry
    rows += note_rows(facts, screens_missing)
    return in_order(rows)
