#!/usr/bin/env python3
"""Run-time rules of the Author walk. Leaf module: it imports no sibling.

Mirrors docs/sdd/specs/ldatm-author-ask-on-screen.rules/rules.py by name.
The five tables stay empty until AS21–AS26 fill them in the model's order.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

sys.dont_write_bytecode = True

CONFIDENCE_MIN = 0.6
TRIAL_CAP = 5

# (name, ...) in the model's order. AS21–AS26 fill these; the meta-check names each row.
LATCHES: list[tuple] = [
    ("judge_pending",
     "a trial or probe whose next observe shows an alert the test does not name",
     "the first later observe with no such alert: it judges the act",
     "acts and probes"),
    ("off_path",
     "a judging observe on which a failed trial, a failed step act or a probe left the screen it started from",
     "a passing return check, a passing rebuild, or a back answer whose check passes",
     "acts and probes"),
    ("arrival_pending",
     "an arrival observe on which an arrival word has no candidate and no lock",
     "a later arrival observe with one candidate or several, a probe lock, or an answer",
     "an act of a later step and finalize"),
    ("ask_due",
     "a refusal whose cause sets it; a judging observe on which every tappable candidate failed or a person's pick failed; a failed probe with none left; a conflicting word a probe shows; a lost device",
     "only an answer",
     "acts and probes"),
]
R3_ORDER = ("judge_pending", "off_path", "arrival_pending", "ask_due")
CAUSES: list[tuple] = [
    ("device_off_path", "a detour's return and its rebuild failed", "T5", "back, stop"),
    ("conflicting", "the word is a conflicting word", "T5", "pick, typed, stop"),
    ("answer_failed", "the act on a person's pick did not work", "T5", "pick, typed, stop"),
    ("trial_cap", "a trial was refused trial_cap", "T5", "pick, typed, note, stop"),
    ("all_failed", "every tappable candidate failed a trial", "T5", "pick, typed, note, stop"),
    ("untappable", "the word has candidates and none is tappable", "T5", "pick, typed, stop"),
    ("probe_failed", "the arrival word's probe failed, or a probe was refused probe_limit", "T1", "pick, typed, note, wrong_tap, stop"),
    ("low_confidence", "a trial or probe was refused for a low score", "T4", "pick, typed, note, stop"),
    ("no_candidate", "the word has no candidate on the cited observe", "T1", "pick, typed, note, wrong_tap, stop"),
    ("untried", "a late ask, and the word has a candidate that was not tried", "T5", "pick, typed, stop"),
    ("agent_choice", "no row above holds", "T4", "pick, typed, note, stop"),
]
R4_ORDER = tuple(row[0] for row in CAUSES)
ANSWERS: list[tuple] = [
    ("pick", "a row of the cited observe that is a candidate of the word",
     "a person lock; the next act on that row is a trial, and a failure withdraws it"),
    ("typed", "the item's exact screen text",
     "as pick when one row matches; nothing binds when none or several match"),
    ("note", "once per word, not for conflicting, answer_failed, untappable, untried or a device ask",
     "clears ask_due, lifts the cap by one and clears failed trials when every candidate failed; an arrival word gets one more probe"),
    ("wrong_tap", "an arrival word whose step's last leave act holds a trial lock",
     "the lock becomes a failed trial, that act a detour, off_path from its observe, arrival_pending cleared"),
    ("go_on", "a word with no ask_due", "nothing changes for that word"),
    ("back", "a device ask only", "a passing check clears the device ask_due and off_path"),
    ("stop", "always", "ends the run attempted_and_failed"),
]
R5_ORDER = tuple(row[0] for row in ANSWERS)

# Table-row name → the selftest that covers it. A name with no entry fails the meta-check.
ROW_CASES: dict[str, str] = {}

def _tables():
    """Resolved at call time: the five tables are filled further down the module."""
    return (
        ("GUARDS", GUARDS),
        ("ASK_REFUSALS", ASK_REFUSALS),
        ("LATCHES", LATCHES),
        ("CAUSES", CAUSES),
        ("ANSWERS", ANSWERS),
    )

_INSIDE_HELPERS = ("dismiss", "unplanned_screen", "wait")


def missing_cases(tables=None, cases=None) -> list[str]:
    """Table rows whose name has no entry in the case map. The selftest fails when this is not empty."""
    chosen = ROW_CASES if cases is None else cases
    rows_of = _tables() if tables is None else tables
    missing = []
    for table, rows in rows_of:
        for row in rows:
            if f"{table}:{row[0]}" not in chosen:
                missing.append(f"{table}:{row[0]}")
    return missing


def _committed_act(row) -> bool:
    return isinstance(row, dict) and row.get("phase") == "act" and row.get("committed") is True


def _act_line_named(row) -> int | None:
    """The 1-based line a later record names as a failed trial, a failed step act or a withdrawn lock."""
    if not isinstance(row, dict):
        return None
    act_line = row.get("act_line")
    if type(act_line) is not int or act_line < 1:
        return None
    if row.get("trial_result") == "failed" or row.get("act_result") == "failed" or row.get("lock_withdrawn"):
        return act_line
    return None


def _judging_mark(row, act_line: int):
    """The non-alert result that names this act, or None when the line is not that result."""
    if not isinstance(row, dict) or row.get("act_line") != act_line:
        return None
    if "alert" in (row.get("trial_result"), row.get("probe_result"), row.get("act_result")):
        return None
    if row.get("trial_result") == "failed" or row.get("act_result") == "failed" or row.get("lock_withdrawn"):
        return row
    if row.get("probe_result") in ("found", "failed"):
        return row
    return None


def _detour_close(rows: list, opener: int):
    """Index of the observe that closes the detour opened at `opener`, or None when it never closes.

    The judging line closes it when the screen did not change. Otherwise the close is the later
    line whose return check passed (the observe on which off_path clears). The screen changed when
    the judging line sets off_path, or is a wrong_tap answer line, which withdraws the lock of a
    leave that worked. A withdrawn lock alone is not a change: a person's pick that fails on its
    own screen has no return to wait for.
    """
    act_line = opener + 1
    mark = None
    for index in range(opener + 1, len(rows)):
        mark = _judging_mark(rows[index], act_line)
        if mark is not None:
            mark_at = index
            break
    else:
        return None
    changed = isinstance(mark.get("off_path_set"), dict) or mark.get("phase") == "ask_answer"
    if not changed:
        return mark_at
    for index in range(mark_at + 1, len(rows)):
        later = rows[index]
        if isinstance(later, dict) and later.get("return_check") == "passed":
            return index
    return None


def step_acts(rows):
    """Committed act rows that are not detours, in log order.

    A detour is a probe, a return tap, an act a later line names by act_line as a failed trial, a failed
    step act or a withdrawn lock, or a dismiss / unplanned_screen / wait that lies after such an act and before
    the observe that closes that detour. A detour that never closes keeps every later helper act.
    """
    if not isinstance(rows, list):
        raise TypeError("step_acts rows must be the author-steps.jsonl records")
    named = {line for line in (_act_line_named(row) for row in rows) if line is not None}
    detour = [False] * len(rows)
    openers = []
    for index, row in enumerate(rows):
        if not _committed_act(row):
            continue
        if row.get("probe") is True or row.get("helper") == "return" or (index + 1) in named:
            detour[index] = True
        if row.get("probe") is True or (index + 1) in named:
            openers.append(index)
    closes = {opener: _detour_close(rows, opener) for opener in openers}
    for index, row in enumerate(rows):
        if not _committed_act(row) or row.get("helper") not in _INSIDE_HELPERS:
            continue
        for opener, close in closes.items():
            if opener < index and (close is None or index < close):
                detour[index] = True
                break
    return [row for index, row in enumerate(rows) if _committed_act(row) and not detour[index]]


_HELPER_ROLES = ("dismiss", "unplanned_screen", "wait", "probe", "return")
_DISMISS_ROLES = ("dismiss", "unplanned_screen", "wait")

R1_ORDER = (
    "stale_observe", "step_unnamed", "judge_pending", "off_path", "return_limit", "dont_tap",
    "device_off_path", "ask_first", "conflicting", "low_confidence", "trial_cap", "probe_not_pending",
    "probe_limit", "probe_repeat", "arrival_pending", "step_done", "word_locked", "trial_repeat",
    "untappable", "memory_first", "memory_rejected", "stay_unchecked",
)


def _table_call(call) -> str:
    """Table R1's call name. A prose act that also names a helper stays an act, so step_unnamed can see both."""
    kind = call.get("call")
    if kind in _DISMISS_ROLES:
        return "dismiss"
    if kind in ("probe", "return", "ask", "finalize", "dismiss"):
        return kind
    helper = call.get("helper")
    if kind == "act" and call.get("prose_ref") is None and helper in _HELPER_ROLES:
        return "dismiss" if helper in _DISMISS_ROLES else helper
    return kind or ""


def _probe_key(call):
    raw = call.get("probe_for")
    if isinstance(raw, (list, tuple)) and len(raw) == 2:
        return (raw[0], raw[1])
    return None


def _step(state, n):
    return (state.get("word_table") or {}).get(n) or {}


def own_words(state, n):
    step = _step(state, n)
    dont = set(step.get("dont") or ())
    return [(n, word) for word in (step.get("own") or ()) if word not in dont]


def _row_by_id(state, rid):
    for row in state.get("rows") or ():
        if row.get("id") == rid:
            return row
    return None


def avoided(state, n, rid) -> bool:
    if n == "E" or rid is None:
        return False
    row = _row_by_id(state, rid)
    if row is None:
        return False
    return any(word in row.get("words", ()) for word in (_step(state, n).get("dont") or ()))


def _dont_word(state, n, rid):
    row = _row_by_id(state, rid)
    if row is None:
        return True
    for word in _step(state, n).get("dont") or ():
        if word in row.get("words", ()):
            return (n, word)
    return True


def candidates(state, key):
    _n, word = key
    found = []
    for row in state.get("rows") or ():
        if word in row.get("words", ()) and not avoided(state, key[0], row.get("id")):
            found.append(row.get("id"))
    return found


def tappable(state, rid) -> bool:
    row = _row_by_id(state, rid)
    return bool(row and row.get("tappable"))


def on_screen(state, rid) -> bool:
    return _row_by_id(state, rid) is not None


def is_conflicting(state, key) -> bool:
    n, word = key
    return n != "E" and word in (_step(state, n).get("conflict") or ())


def _is_arrival(state, key) -> bool:
    n, word = key
    step = _step(state, n)
    if word in (step.get("arrival") or ()):
        return True
    return n == "E" and word in (step.get("own") or ())


def current_n(state):
    """Highest prose step a step's act has named, or the first step before any."""
    done = []
    for act in state.get("acts") or ():
        if isinstance(act, tuple) and len(act) >= 6 and act[0] == "act" and not act[5] and type(act[1]) is int:
            done.append(act[1])
    return max(done) if done else 1


def last_n(state):
    nums = [n for n in (state.get("word_table") or {}) if type(n) is int]
    if not nums:
        raise ValueError("word table has no numbered prose step")
    return max(nums)


def person_row(state, key, rid) -> bool:
    lock = (state.get("locks") or {}).get(key)
    return bool(lock and lock[0] == "person" and lock[1] == rid and len(lock) == 2)


def _typed_key(state, call):
    """The word a typed act covers. typed_word is a word-table position, never the text."""
    pos = call.get("typed_word")
    if type(pos) is not int:
        return None
    target = (state.get("target_at") or {}).get(pos)
    if not (isinstance(target, tuple) and len(target) == 2):
        return None
    # L27: target_at holds the word as the start record folds it; a key names it as the word table spells it.
    for word in _step(state, target[0]).get("own") or ():
        if _norm(word) == _norm(target[1]):
            return (target[0], word)
    return target


def trial_key(state, call):
    """The own word an act tries, or None when the act is not a trial. A typed word is never a trial."""
    if _table_call(call) != "act" or state.get("seen") is None:
        return None
    n, rid = call.get("prose_ref"), call.get("row")
    typed = _typed_key(state, call)
    locks = state.get("locks") or {}
    for key in own_words(state, n):
        if key == typed:
            continue
        lock = locks.get(key)
        if lock and lock[0] == "person" and lock[1] == rid and len(lock) == 2:
            return key
    settled = state.get("settled") or ()
    for key in own_words(state, n):
        if key == typed or key in locks or key in settled:
            continue
        found = candidates(state, key)
        if rid in found and (len(found) != 1 or is_conflicting(state, key)):
            return key
    return None


def _quotes_step(state, call, key) -> bool:
    """AC-AS2.3: the instruction is a verbatim substring of the prose step. Absent prose is not a quote."""
    instruction = call.get("instruction")
    if not isinstance(instruction, str) or instruction == "":
        return False
    prose = (state.get("prose_text") or {}).get(key[0])
    return isinstance(prose, str) and instruction in prose


def g_stale(state, _call):
    if state.get("seen") is None:
        return True
    return None


def g_step_unnamed(state, call):
    kind = _table_call(call)
    if kind == "act":
        prose, helper = call.get("prose_ref"), call.get("helper")
        if helper not in (None, "") and prose is not None:
            return True
        if prose is None:
            return True
        if type(prose) is not int or prose not in (state.get("word_table") or {}):
            return True
        if call.get("row") in (state.get("alert_rows") or ()):
            return True
        return None
    if kind == "probe":
        key = _probe_key(call)
        if key is None or not _is_arrival(state, key):
            return True
        return None
    return None


def g_judge(state, call):
    if state.get("judge") is None:
        return None
    if _table_call(call) in ("act", "probe"):
        return True
    return None


def g_off_path(state, call):
    if state.get("off_path") is None or (state.get("due") or {}).get("device"):
        return None
    if _table_call(call) in ("act", "probe"):
        return True
    return None


def g_return_limit(state, call):
    if _table_call(call) != "return":
        return None
    off = state.get("off_path")
    if off is None or off[1] or bool((state.get("due") or {}).get("device")):
        return True
    return None


def g_dont_tap(state, call):
    kind = _table_call(call)
    rid = call.get("row")
    if kind in ("return", "dismiss"):
        if rid is None or not avoided(state, current_n(state), rid):
            return None
        return _dont_word(state, current_n(state), rid)
    if kind in ("act", "probe"):
        n = call.get("prose_ref") if kind == "act" else (_probe_key(call) or (None,))[0]
        if n == "E":
            n = current_n(state)
        if rid is None or n is None or not avoided(state, n, rid):
            return None
        return _dont_word(state, n, rid)
    return None


def g_device(state, call):
    if _table_call(call) in ("act", "probe") and (state.get("due") or {}).get("device"):
        return True
    return None


def g_due(state, call):
    if _table_call(call) not in ("act", "probe") or not state.get("due"):
        return None
    return True


def g_conflict(state, call):
    if _table_call(call) != "act":
        return None
    locks = state.get("locks") or {}
    for key in own_words(state, call.get("prose_ref")):
        if is_conflicting(state, key) and not person_row(state, key, call.get("row")) \
                and call.get("row") in candidates(state, key) and key not in locks:
            return key
    return None


def g_low(state, call):
    confidence = call.get("confidence")
    if not isinstance(confidence, (int, float)) or isinstance(confidence, bool) or confidence >= CONFIDENCE_MIN:
        return None
    if _table_call(call) == "probe":
        key = _probe_key(call)
        if key is not None and key in (state.get("arrival_pending") or ()):
            return key
        return None
    key = trial_key(state, call)
    if key and not person_row(state, key, call.get("row")):
        return key
    return None


def g_cap(state, call):
    key = trial_key(state, call)
    if key is None or person_row(state, key, call.get("row")):
        return None
    failed = (state.get("failed") or {}).get(key, ())
    extra = (state.get("extra") or {}).get(key, 0)
    if len(failed) >= TRIAL_CAP + extra:
        return key
    return None


def g_probe_not_pending(state, call):
    if _table_call(call) != "probe":
        return None
    key = _probe_key(call)
    if key is not None and key not in (state.get("arrival_pending") or ()):
        return key
    return None


def g_probe_limit(state, call):
    if _table_call(call) != "probe":
        return None
    key = _probe_key(call)
    if key is None:
        return None
    extra = (state.get("extra") or {}).get(key, 0)
    if (state.get("probes") or {}).get(key, 0) >= 1 + extra:
        return key
    return None


def g_probe_repeat(state, call):
    if _table_call(call) != "probe":
        return None
    key = _probe_key(call)
    if key is not None and call.get("row") in (state.get("probe_rows") or {}).get(key, ()):
        return key
    return None


def g_arrival(state, call):
    pending = state.get("arrival_pending") or ()
    if not pending:
        return None
    kind = _table_call(call)
    if kind == "finalize":
        return True
    if kind != "act":
        return None
    steps = set()
    for key in pending:
        step = key[0]
        steps.add(last_n(state) if step == "E" else step)
    if call.get("prose_ref") > min(steps):
        return True
    return None


def g_step_done(state, call):
    if _table_call(call) != "act":
        return None
    locks = state.get("locks") or {}
    settled = state.get("settled") or ()
    mine = own_words(state, call.get("prose_ref"))
    if not mine or any(key not in locks and key not in settled for key in mine):
        return None
    if any(locks.get(key, ("",))[0] == "person" and len(locks[key]) == 2 for key in mine):
        return None
    table = state.get("word_table") or {}
    later = sorted(n for n in table if type(n) is int and n > call.get("prose_ref"))
    for step in later:
        for key in own_words(state, step):
            if key not in locks and key not in settled and call.get("row") in candidates(state, key):
                return key
    return None


def g_word_locked(state, call):
    if _table_call(call) != "act":
        return None
    for key in own_words(state, call.get("prose_ref")):
        lock = (state.get("locks") or {}).get(key)
        if lock and lock[1] != call.get("row") and call.get("row") in candidates(state, key) and on_screen(state, lock[1]):
            return key
    return None


def g_repeat(state, call):
    key = trial_key(state, call)
    if key is None or person_row(state, key, call.get("row")):
        return None
    if call.get("row") in (state.get("failed") or {}).get(key, ()):
        return key
    return None


def g_untappable(state, call):
    key = trial_key(state, call)
    if key is None:
        return None
    if not tappable(state, call.get("row")):
        return key
    return None


def g_memory_first(state, call):
    key = trial_key(state, call)
    if key is None or person_row(state, key, call.get("row")) or (state.get("failed") or {}).get(key):
        return None
    if _quotes_step(state, call, key):
        return None
    memory = (state.get("memory") or {}).get(key)
    if not memory or memory[0] != "locked" or memory[1] == call.get("row"):
        return None
    failed = (state.get("failed") or {}).get(key, ())
    if memory[1] in candidates(state, key) and tappable(state, memory[1]) and memory[1] not in failed:
        return key
    return None


def g_memory_rejected(state, call):
    key = trial_key(state, call)
    if key is None or person_row(state, key, call.get("row")):
        return None
    if _quotes_step(state, call, key):
        return None
    memory = (state.get("memory") or {}).get(key)
    if not memory or memory[0] != "rejected" or memory[1] != call.get("row"):
        return None
    others = [
        rid for rid in candidates(state, key)
        if rid != call.get("row") and rid not in (state.get("failed") or {}).get(key, ()) and tappable(state, rid)
    ]
    if others:
        return key
    return None


def effect_of(own, declared) -> str:
    """The effect of an act that names a prose step: its own `expect`, else the one its step's acts declared
    (AC-AS10.1(d)). With neither, as in a line an older run wrote, it is `leave`: the wait, the judge, the
    fold and the locator map all read it here, so none of them treats such a tap as another kind."""
    for value in (own, declared):
        if value in ("leave", "stay"):
            return value
    return "leave"


def g_stay_unchecked(state, call):
    key = trial_key(state, call)
    if key is None:
        return None
    if effect_of(call.get("expect"), _step(state, key[0]).get("expect")) != "stay":
        return None
    if call.get("gesture", "tap") == "tap":
        return None
    if call.get("check") in ("text", "text_env", "finished_query"):
        return None
    return key


GUARDS = [
    ("stale_observe", "act, probe, return, dismiss, ask, finalize", g_stale, None, "observe",
     "No observe line follows the latest act."),
    ("step_unnamed", "act, probe", g_step_unnamed, None, "fix_call",
     "The call names neither a prose step nor a helper role, or both, or a probe names no arrival word, or the row is inside an alert the test does not name."),
    ("judge_pending", "act, probe", g_judge, None, "observe",
     "A trial or probe is not judged yet."),
    ("off_path", "act, probe", g_off_path, None, "return_or_observe",
     "A detour is open."),
    ("return_limit", "return", g_return_limit, None, "observe",
     "No detour is open, its one return tap is already taken, or the device is lost."),
    ("dont_tap", "act, probe, return, dismiss", g_dont_tap, None, "other_row",
     "The row matches a word the test says not to tap."),
    ("device_off_path", "act, probe", g_device, None, "ask",
     "A detour's return check and its rebuild both failed."),
    ("ask_first", "act, probe", g_due, None, "ask",
     "ask_due is set for a word."),
    ("conflicting", "act", g_conflict, "conflicting", "ask",
     "The row is a candidate of a conflicting word and no person lock covers it."),
    ("low_confidence", "act, probe", g_low, "low_confidence", "ask",
     "A trial's confidence, or a pending probe's, is below CONFIDENCE_MIN."),
    ("trial_cap", "act", g_cap, "trial_cap", "ask",
     "The word already holds TRIAL_CAP failed trials, plus one after a note."),
    ("probe_not_pending", "probe", g_probe_not_pending, None, "go_on",
     "The probed word has no arrival_pending entry."),
    ("probe_limit", "probe", g_probe_limit, "probe_failed", "ask",
     "The word already had its one probe, plus one after a note."),
    ("probe_repeat", "probe", g_probe_repeat, None, "other_row",
     "This row was already probed for this word."),
    ("arrival_pending", "act, finalize", g_arrival, None, "probe_or_ask",
     "An arrival word of an earlier step is pending."),
    ("step_done", "act", g_step_done, None, "later_step",
     "The act's step is covered and the row belongs to a later step."),
    ("word_locked", "act", g_word_locked, None, "locked_row",
     "The word is locked to another row that is on this screen."),
    ("trial_repeat", "act", g_repeat, None, "other_row",
     "This candidate already failed a trial for this word."),
    ("untappable", "act", g_untappable, None, "other_row",
     "The candidate has no unique rung."),
    ("memory_first", "act", g_memory_first, None, "other_row",
     "The locator memory names another tappable untried row."),
    ("memory_rejected", "act", g_memory_rejected, None, "other_row",
     "A reviewer rejected this row and another untried tappable candidate exists."),
    ("stay_unchecked", "act", g_stay_unchecked, None, "fix_call",
     "A stay trial is not a tap and declares no check."),
]


R2_ORDER = ("stale_observe", "judge_first", "return_first")

ASK_REFUSALS = [
    ("stale_observe", "no observe line follows the latest act", "observe"),
    ("judge_first", "a trial or probe is not judged yet", "observe"),
    ("return_first", "a detour is open and the device is not lost", "return_or_observe"),
]


def ask_refusal(state):
    """Table R2. None when the decision-form ask may open. The device's ask_due lifts return_first."""
    if state.get("seen") is None:
        cause = "stale_observe"
    elif state.get("judge") is not None:
        cause = "judge_first"
    elif state.get("off_path") is not None and not (state.get("due") or {}).get("device"):
        cause = "return_first"
    else:
        return None
    return (cause, dict((row[0], row[2]) for row in ASK_REFUSALS)[cause])


def next_move(state, nxt):
    """The first move that applies: observe, then return or observe, then ask, then the cause's own move."""
    due = state.get("due") or {}
    if state.get("seen") is None or state.get("judge") is not None:
        return "observe"
    if state.get("off_path") is not None and not due.get("device"):
        return "return_or_observe"
    if due and nxt not in ("ask",):
        return "ask"
    return nxt


def refusal(state, call):
    """The first Table R1 row that holds: (cause, hit, ask_due cause or None, next move)."""
    kind = _table_call(call)
    for cause, applies, pred, sets, nxt, _text in GUARDS:
        if kind not in [part.strip() for part in applies.split(",")]:
            continue
        hit = pred(state, call)
        if hit:
            if cause == "dont_tap" and kind == "dismiss":
                return (cause, hit, sets, "alert_ask")
            return (cause, hit, sets, next_move(state, nxt))
    return None


def _clone_state(state) -> dict:
    copied = dict(state)
    for key in ("due", "locks", "failed", "probes", "extra", "probe_rows", "memory", "prose_text", "lock_detail", "target_at"):
        value = state.get(key)
        if isinstance(value, dict):
            copied[key] = dict(value)
    for key in ("settled", "act_settled", "arrival_pending", "low", "notes", "answer_failed", "alert_rows"):
        value = state.get(key)
        if isinstance(value, (set, frozenset)):
            copied[key] = frozenset(value)
    return copied


def set_due(state, key, cause) -> None:
    if key not in state["due"]:
        state["due"][key] = cause


def apply_refusal(state, call, ref) -> dict:
    """The latch a refusal sets. The caller's state is left as it was."""
    cause, hit, sets, _nxt = ref
    copied = _clone_state(state)
    if "due" not in copied or not isinstance(copied["due"], dict):
        copied["due"] = {}
    if sets and isinstance(hit, tuple):
        if cause == "low_confidence":
            copied["low"] = frozenset(state.get("low") or ()) | {hit}
        set_due(copied, hit, sets)
    return copied


def _norm(text) -> str:
    return " ".join(text.casefold().split()) if isinstance(text, str) else ""


def _identity_of(row):
    if isinstance(row, dict) and "identity" in row:
        return row["identity"]
    return row.get("id") if isinstance(row, dict) else None


def _identity_set(rows) -> frozenset:
    return frozenset(_identity_of(row) for row in rows or ())


def _same_candidate(before, after, rid):
    source = _row_by_id({"rows": before}, rid)
    if source is None:
        return None
    ident = _identity_of(source)
    group = [row for row in before or () if _identity_of(row) == ident]
    try:
        pos = next(index for index, row in enumerate(group) if row.get("id") == rid)
    except StopIteration:
        return None
    matched = [row for row in after or () if _identity_of(row) == ident]
    if pos >= len(matched):
        return None
    return matched[pos]


def _query_count(rows, query) -> int:
    wanted = _norm(query)
    if wanted == "":
        return 0
    count = 0
    for row in rows or ():
        if wanted in {_norm(row.get(field)) for field in ("label", "name", "value")}:
            count += 1
    return count


def _on(state, rows) -> dict:
    view = dict(state)
    view["rows"] = rows
    return view


def _check_passes(state, call, before, after) -> bool:
    kind = call.get("check")
    rid = call.get("row")
    if kind == "text":
        target = _typed_key(state, call)
        found = _same_candidate(before, after, rid)
        if target is None or found is None:
            return False
        word = _norm(target[1])
        return word != "" and word in _norm(found.get("value"))
    if kind == "text_env":
        earlier = _row_by_id({"rows": before}, rid)
        found = _same_candidate(before, after, rid)
        if earlier is None or found is None:
            return False
        # Compare the two observed values only. The env value is never read or recorded.
        later = found.get("value")
        if not isinstance(later, str) or _norm(later) == "":
            return False
        return _norm(later) != _norm(earlier.get("value"))
    if kind == "finished_query":
        return _query_count(before, call.get("finished_query")) == 0 and _query_count(after, call.get("finished_query")) == 1
    if call.get("gesture", "tap") == "tap" and kind in (None, ""):
        earlier = _row_by_id({"rows": before}, rid)
        found = _same_candidate(before, after, rid)
        if earlier is None or found is None:
            return False
        return _norm(found.get("value")) != _norm(earlier.get("value"))
    return False


def _rank_of(state, call, key, rid) -> str:
    memory = (state.get("memory") or {}).get(key)
    if memory and memory[0] == "locked" and memory[1] == rid:
        return "memory"
    if _quotes_step(state, call, key):
        return "instruction"
    return "agent"


def _untried(state, key, chosen, before) -> list:
    view = _on(state, before)
    failed = (state.get("failed") or {}).get(key, ())
    return [rid for rid in candidates(view, key) if rid != chosen and tappable(view, rid) and rid not in failed]


def _bar(state, key, rid) -> None:
    failed = dict(state.get("failed") or {})
    failed[key] = frozenset(failed.get(key, ())) | {rid}
    state["failed"] = failed


def _all_tappable_failed(state, key, before) -> bool:
    view = _on(state, before)
    tappable_ids = [rid for rid in candidates(view, key) if tappable(view, rid)]
    if not tappable_ids:
        return False
    failed = (state.get("failed") or {}).get(key, ())
    return all(rid in failed for rid in tappable_ids)


def _undo_probe(state, key, rid) -> None:
    """A probe with no settle outcome is not counted. The count do_act added is removed."""
    probes = dict(state.get("probes") or {})
    if probes.get(key, 0) > 0:
        probes[key] = probes[key] - 1
    state["probes"] = probes
    rows = dict(state.get("probe_rows") or {})
    current = rows.get(key, frozenset())
    if rid in current:
        rows[key] = frozenset(item for item in current if item != rid)
    state["probe_rows"] = rows


def do_act(state, call) -> dict:
    """An act that passed every guard. Judgment waits for observe. A typed word is covered here."""
    copied = _clone_state(state)
    if not isinstance(copied.get("due"), dict):
        copied["due"] = {}
    if not isinstance(copied.get("settled"), frozenset):
        copied["settled"] = frozenset()
    kind = _table_call(call)
    before = list(copied.get("rows") or [])
    from_ids = _identity_set(before)
    copied["act_rows"] = before
    copied["pending_act"] = call
    if kind == "act":
        key = trial_key(copied, call)
        typed = _typed_key(copied, call)
        if typed is not None:
            copied["settled"] = copied["settled"] | {typed}
        for other in own_words(copied, call.get("prose_ref")):
            if other == key or other == typed or other in (copied.get("locks") or {}) or is_conflicting(copied, other):
                continue
            if len(candidates(copied, other)) == 1:
                copied["settled"] = copied["settled"] | {other}
        expect = effect_of(call.get("expect"), _step(copied, call.get("prose_ref")).get("expect"))
        person = bool(key and person_row(copied, key, call.get("row")))
        # screen_changed is a device fact. Absent means the gesture may have left; observe decides.
        lands = call.get("screen_changed", True)
        if key:
            copied["judge"] = ("trial", key, call.get("row"), from_ids, len(copied.get("acts") or ()), person)
        elif expect == "leave" and lands:
            copied["judge"] = ("step", None, call.get("row"), from_ids, len(copied.get("acts") or ()), False)
        elif expect == "stay" and call.get("settle_outcome") == "departed":
            # Section 2, Failed step act: the next observe judges it (AC-AS2.15).
            copied["judge"] = ("left", None, call.get("row"), from_ids, len(copied.get("acts") or ()), False)
            copied["act_settled"] = copied["settled"] - frozenset(state.get("settled") or ())
        else:
            copied["judge"] = None
        copied["seen"] = None
        return copied
    if kind == "probe":
        key = _probe_key(call)
        probes = dict(copied.get("probes") or {})
        probes[key] = probes.get(key, 0) + 1
        copied["probes"] = probes
        probed = dict(copied.get("probe_rows") or {})
        probed[key] = frozenset(probed.get(key, ())) | {call.get("row")}
        copied["probe_rows"] = probed
        copied["judge"] = ("probe", key, call.get("row"), from_ids, len(copied.get("acts") or ()), False)
        copied["seen"] = None
        copied["r2"] = 1
        return copied
    if kind == "dismiss" or call.get("call") in ("dismiss", "alert_answer"):
        copied["r2"] = 1
    copied["seen"] = None
    return copied


def _lock_trial(state, key, rid, person, call, before) -> None:
    state["locks"] = dict(state.get("locks") or {})
    state["locks"][key] = ("person", rid, "acted") if person else ("trial", rid)
    detail = dict(state.get("lock_detail") or {})
    detail[key] = {
        "rank": _rank_of(state, call, key, rid),
        "reason": call.get("reason"),
        "instruction": call.get("instruction"),
        "confidence": call.get("confidence"),
        "untried": _untried(state, key, rid, before),
    }
    state["lock_detail"] = detail


def _fail_trial(state, key, rid, person, before, changed, from_ids) -> str:
    _bar(state, key, rid)
    if person:
        locks = dict(state.get("locks") or {})
        locks.pop(key, None)
        state["locks"] = locks
        state["answer_failed"] = frozenset(state.get("answer_failed") or ()) | {key}
        set_due(state, key, "answer_failed")
    elif _all_tappable_failed(state, key, before):
        set_due(state, key, "all_failed")
    if changed:
        state["off_path"] = (from_ids, False, key)
    return "failed"


def step_word(prose_ref):
    """The word of a failed step act's detour. Such an act was for no word, so it is named by its prose step."""
    return (prose_ref, f"step {prose_ref}")


def observe(state, facts) -> dict:
    """Judge a pending trial, probe or step's act from injected facts. An alert the test does not name judges nothing."""
    copied = _clone_state(state)
    if not isinstance(copied.get("due"), dict):
        copied["due"] = {}
    if not isinstance(copied.get("arrival_pending"), frozenset):
        copied["arrival_pending"] = frozenset()
    after = facts.get("rows", copied.get("rows"))
    copied["rows"] = after
    copied["seen"] = {"step_index": facts.get("step_index", 0)}
    copied["result"] = None
    judge = copied.get("judge")
    if facts.get("alert"):
        copied["alert"] = facts["alert"]
        if judge is not None and judge[0] == "trial":
            copied["result"] = {"trial_result": "alert"}
        elif judge is not None and judge[0] == "probe":
            copied["result"] = {"probe_result": "alert"}
        elif judge is not None and judge[0] == "left":
            copied["result"] = {"act_result": "alert"}
        return copied
    copied["alert"] = None
    if judge is None:
        return copied
    kind, key, rid, from_ids, _idx, person = judge
    if facts.get("settle_outcome") is None:
        copied["judge"] = None
        if kind == "probe":
            _undo_probe(copied, key, rid)
        return copied
    call = copied.get("pending_act") or {}
    before = copied.get("act_rows") or []
    changed = _identity_set(after) != from_ids
    expect = effect_of(call.get("expect"), _step(copied, key[0]).get("expect") if kind == "trial" and key is not None else None)
    if kind == "trial" and expect == "leave" and not changed and not facts.get("judge_deadline_hit"):
        return copied
    copied["judge"] = None
    if kind == "probe":
        view = _on(copied, after)
        found = candidates(view, key)
        if len(found) == 1 and not is_conflicting(view, key):
            pending = [item for item in copied["arrival_pending"] if item[1] == key[1]] or [key]
            locks = dict(copied.get("locks") or {})
            still = set(copied["arrival_pending"])
            for entry in pending:
                if entry not in copied["due"]:
                    locks[entry] = ("probe", found[0])
                    still.discard(entry)
            copied["locks"] = locks
            copied["arrival_pending"] = frozenset(still)
            copied["result"] = {"probe_result": "found", "match_count": 1}
        elif len(found) >= 1 and is_conflicting(view, key):
            set_due(copied, key, "conflicting")
            copied["arrival_pending"] = copied["arrival_pending"] - {key}
            cite = dict(copied.get("cite") or {})
            cite[key] = after
            copied["cite"] = cite
            copied["result"] = {"probe_result": "found", "match_count": len(found)}
        else:
            copied["result"] = {"probe_result": "failed", "match_count": len(found)}
            if copied.get("probes", {}).get(key, 0) >= 1 + (copied.get("extra") or {}).get(key, 0):
                set_due(copied, key, "probe_failed")
        if changed:
            copied["off_path"] = (from_ids, False, key)
        return copied
    if kind == "left":
        # AC-AS2.15: the act is a detour, and each own word it settled waits for an act that works.
        given_back = frozenset(copied.get("act_settled") or ())
        copied["settled"] = frozenset(copied.get("settled") or ()) - given_back
        if copied.get("typed"):
            copied["typed"] = frozenset(copied["typed"]) - given_back
        copied["act_settled"] = frozenset()
        copied["result"] = {"act_result": "failed", "act_outcome": "left_screen"}
        if changed:
            copied["off_path"] = (from_ids, False, step_word(call.get("prose_ref")))
        return copied
    if kind == "step" and changed and type(call.get("prose_ref")) is int:
        return evaluate_arrival(copied, call["prose_ref"], after)
    if kind != "trial":
        return copied
    if expect == "stay":
        if facts.get("settle_outcome") != "present":
            _fail_trial(copied, key, rid, person, before, changed, from_ids)
            copied["result"] = {"trial_result": "failed", "trial_outcome": "left_screen"}
            return copied
        if not _check_passes(copied, call, before, after):
            _fail_trial(copied, key, rid, person, before, changed, from_ids)
            copied["result"] = {"trial_result": "failed", "trial_outcome": "check_failed"}
            return copied
        _lock_trial(copied, key, rid, person, call, before)
        copied["result"] = {"trial_result": "worked"}
        return copied
    if changed:
        _lock_trial(copied, key, rid, person, call, before)
        copied["result"] = {"trial_result": "worked"}
        if isinstance(key, tuple) and type(key[0]) is int:
            return evaluate_arrival(copied, key[0], after)
        return copied
    _fail_trial(copied, key, rid, person, before, False, from_ids)
    copied["result"] = {"trial_result": "failed", "trial_outcome": "screen_unchanged"}
    return copied


def _arrival_words(state, n):
    step = _step(state, n)
    found = [(n, word) for word in (step.get("arrival") or ())]
    if n == last_n(state):
        expected = _step(state, "E")
        found += [("E", word) for word in (expected.get("arrival") or ())]
    return found


def _candidate_rows(state, key, rows):
    ids = candidates(_on(state, rows), key)
    return [row for row in rows or () if row.get("id") in set(ids)]


def evaluate_arrival(state, n, rows) -> dict:
    """AC-AS1.2 and AC-AS1.7. One arrival observe checks every uncovered arrival word of step n."""
    copied = _clone_state(state)
    if not isinstance(copied.get("due"), dict):
        copied["due"] = {}
    if not isinstance(copied.get("settled"), frozenset):
        copied["settled"] = frozenset()
    if not isinstance(copied.get("arrival_pending"), frozenset):
        copied["arrival_pending"] = frozenset()
    copied["rows"] = rows
    locks = dict(copied.get("locks") or {})
    pending = set(copied["arrival_pending"])
    settled = set(copied["settled"])
    for key in _arrival_words(copied, n):
        if key in locks or key in settled or key in copied["due"]:
            continue
        matched = _candidate_rows(copied, key, rows)
        if is_conflicting(copied, key):
            if matched:
                set_due(copied, key, "conflicting")
                pending.discard(key)
            else:
                pending.add(key)
            continue
        if len(matched) == 1:
            settled.add(key)
            pending.discard(key)
        elif len(matched) > 1:
            locks[key] = ("shown", tuple(_identity_of(row) for row in matched))
            pending.discard(key)
        else:
            pending.add(key)
    copied["locks"] = locks
    copied["settled"] = frozenset(settled)
    copied["arrival_pending"] = frozenset(pending)
    return copied


def return_check(state, rows, *, first=False, rebuild_ok=True, rebuilt_rows=None) -> dict:
    """The return check's decision. A matching row set passes. Otherwise a rebuild is called for.

    A rebuild that cannot run, or that does not land on the detour's start, sets the device's ask_due.
    The judging observe (first=True) does not rebuild. Locks are left as they are.
    """
    if state.get("off_path") is None:
        raise ValueError("return_check called with no open detour")
    copied = _clone_state(state)
    if not isinstance(copied.get("due"), dict):
        copied["due"] = {}
    start = copied["off_path"][0]
    if _identity_set(rows) == start:
        copied["off_path"] = None
        copied["return_check"] = "passed"
        return copied
    copied["return_check"] = "failed"
    if first:
        return copied
    if not rebuild_ok:
        set_due(copied, "device", "device_off_path")
        copied["rebuild"] = "not_started"
        return copied
    if rebuilt_rows is None:
        copied["rebuild"] = "called"
        return copied
    if _identity_set(rebuilt_rows) == start:
        copied["off_path"] = None
        copied["rows"] = rebuilt_rows
        copied["seen"] = rebuilt_rows
        copied["return_check"] = "passed"
        copied["rebuild"] = "rebuilt"
        return copied
    set_due(copied, "device", "device_off_path")
    copied["rebuild"] = "blocked"
    return copied


def cause_of(state, word, cited, late):
    """Table R4. The first row that holds. `cited` is the observe's rows."""
    if word == "device":
        return "device_off_path"
    rows = cited if isinstance(cited, list) else (state.get("rows") or [])
    view = _on(state, rows)
    if isinstance(word, tuple) and is_conflicting(view, word):
        return "conflicting"
    due = state.get("due") or {}
    if word in (state.get("answer_failed") or ()) and due.get(word) == "answer_failed":
        return "answer_failed"
    marked = due.get(word)
    if marked == "trial_cap":
        return "trial_cap"
    if marked == "all_failed" or (isinstance(word, tuple) and word[0] != "E" and _all_tappable_failed(view, word, rows)):
        return "all_failed"
    found = candidates(view, word) if isinstance(word, tuple) else []
    if found and not any(tappable(view, rid) for rid in found):
        return "untappable"
    if marked == "probe_failed":
        return "probe_failed"
    if word in (state.get("low") or ()):
        return "low_confidence"
    if not found:
        return "no_candidate"
    failed = (state.get("failed") or {}).get(word, ())
    if late and any(rid not in failed for rid in found):
        return "untried"
    return "agent_choice"


def offered(state, word, cause, cited):
    """Table R4's answers, narrowed the way Table R5's Offered-for column says."""
    answers = next(row[3] for row in CAUSES if row[0] == cause)
    out = []
    if word != "device" and word not in (state.get("due") or {}):
        out.append(("go_on", None))
    rows = cited if isinstance(cited, list) else (state.get("rows") or [])
    cited_rows = (state.get("cite") or {}).get(word, rows)
    if not isinstance(cited_rows, list):
        cited_rows = rows
    view = _on(state, cited_rows)
    own = isinstance(word, tuple) and word[0] != "E" and word in own_words(view, word[0])
    failed = (state.get("failed") or {}).get(word, ()) if isinstance(word, tuple) else ()
    for answer in (part.strip() for part in answers.split(",")):
        if answer == "note" and word in (state.get("notes") or ()):
            continue
        if answer in ("pick", "typed"):
            if answer == "pick" and isinstance(word, tuple):
                for rid in candidates(view, word):
                    if word[0] != "E" and rid in failed:
                        continue
                    if own and not tappable(view, rid):
                        continue
                    out.append(("pick", rid))
            continue
        if answer == "wrong_tap":
            last = state.get("last_leave") or {}
            step = last_n(state) if isinstance(word, tuple) and word[0] == "E" else (word[0] if isinstance(word, tuple) else None)
            if step in last and (state.get("locks") or {}).get(last[step][1], ("",))[0] == "trial":
                out.append(("wrong_tap", None))
            continue
        out.append((answer, None))
    return out


def form_answers(state, word, cause, cited):
    """AC-AS7.7: what the form offers for a decision: `offered`, with typed where Table R4 lists it for the
    cause. The model folds typed into pick (Table R5), so `offered` never names it; the form still does."""
    out = list(offered(state, word, cause, cited))
    listed = [part.strip() for part in next(row[3] for row in CAUSES if row[0] == cause).split(",")]
    if "typed" in listed:
        at = next((index for index, (answer, _row) in enumerate(out) if answer not in ("go_on", "pick")), len(out))
        out.insert(at, ("typed", None))
    return out


def _table_word(state, n, phrase):
    """The named target of prose step n that a phrase names, compared as a normalised word, or None."""
    want = _norm(phrase)
    step = _step(state, n)
    for field in ("own", "arrival", "dont"):
        for word in step.get(field) or ():
            if _norm(word) == want:
                return word
    return None


def _named_row(rows, name):
    """The walk's row id of a row a decision names by its candidate id (or, in a state with plain ids, its id)."""
    for row in rows:
        if row.get("candidate_id") == name:
            return row.get("id")
    for row in rows:
        if row.get("id") == name:
            return name
    return None


def _passed(state, m, rows) -> bool:
    view = _on(state, rows)
    locks = state.get("locks") or {}
    settled = state.get("settled") or ()
    return all(
        key in locks or key in settled or (len(candidates(view, key)) == 1 and not is_conflicting(view, key))
        for key in own_words(state, m)
    )


def reached(state, n, rows) -> bool:
    """Spec section 2, Reached step: every prose step below n is passed. A step is passed when it holds no
    own word other than a don't-tap word, when an act row or a refusal record carried its number or a later
    one, or when each such own word is covered by a lock or settled on the cited observe (`rows`)."""
    high = state.get("ref_max") if type(state.get("ref_max")) is int else 0
    for act in state.get("acts") or ():
        if isinstance(act, tuple) and len(act) >= 2 and act[0] == "act" and type(act[1]) is int:
            high = max(high, act[1])
    for m in sorted(key for key in (state.get("word_table") or {}) if type(key) is int):
        if high < m < n and not _passed(state, m, rows):
            return False
    return True


def _is_index(value) -> bool:
    return type(value) is int and value >= 0


def _device_decision(state, decisions):
    """AC-AS6.2(d): the device's decision names the detour's word, with empty rows and a null pick and confidence."""
    off = state.get("off_path")
    word = off[2] if isinstance(off, tuple) and len(off) >= 3 else None
    if not isinstance(word, tuple) or len(word) != 2:
        return None
    for position, decision in enumerate(decisions):
        if not isinstance(decision, dict) or decision.get("rows") != []:
            continue
        if decision.get("pick") is not None or decision.get("confidence") is not None:
            continue
        if decision.get("prose_ref") == word[0] and isinstance(decision.get("phrase"), str) \
                and _norm(decision["phrase"]) == _norm(word[1]):
            return position
    return None


def ask_shape(state, ask, observes):
    """AC-AS6.2 and AC-AS6.3: the first check a decision-form ask fails, or None.

    `ask` is the tool's input: observe_path, step_index and decisions. `observes` maps each page source path
    this run recorded to {"step_index", "rows"}: that observe's step index and its walk rows. A decision
    names a row by the candidate id the observe gave it. state["cite_path"] names, for a word a probe found
    conflicting, that probe's judging observe (f). Returns (decision position or None, field, why)."""
    if not isinstance(ask, dict):
        return (None, "ask", "the ask is not an object")
    path = ask.get("observe_path")
    cited = observes.get(path) if isinstance(path, str) else None
    if not isinstance(cited, dict):
        return (None, "observe_path", "observe_path names no observe this run recorded")
    if not _is_index(ask.get("step_index")):
        return (None, "step_index", "step_index is not a whole number from 0")
    decisions = ask.get("decisions")
    if not isinstance(decisions, list) or not decisions:
        return (None, "decisions", "the ask holds no decision")
    due = state.get("due") or {}
    late = state.get("late") or ()
    locks = state.get("locks") or {}
    device_at = _device_decision(state, decisions) if due.get("device") else None
    named: dict = {}
    lowest = None
    for position, decision in enumerate(decisions):
        if position == device_at:
            # (d): no other check applies to the device's decision.
            if _is_index(decision.get("step_index")):
                lowest = decision["step_index"] if lowest is None else min(lowest, decision["step_index"])
            continue
        if not isinstance(decision, dict):
            return (position, "decision", "the decision is not an object")
        phrase, n = decision.get("phrase"), decision.get("prose_ref")
        if not isinstance(phrase, str) or phrase.strip() == "":
            return (position, "phrase", "the decision has no phrase")
        if not (n == "E" or (type(n) is int and n >= 1)):
            return (position, "prose_ref", "prose_ref is one prose step number or E")
        if not _is_index(decision.get("step_index")):
            return (position, "step_index", "the decision has no step_index")
        listed = decision.get("rows")
        if not isinstance(listed, list) or not all(isinstance(item, str) and item != "" for item in listed):
            return (position, "rows", "rows is a list of candidate ids")
        if not isinstance(decision.get("reasoning"), str) or decision["reasoning"].strip() == "":
            return (position, "reasoning", "the decision has no reasoning")
        lowest = decision["step_index"] if lowest is None else min(lowest, decision["step_index"])
        word = _table_word(state, n, phrase)
        if word is None:
            # A listed phrase is asked only after an uncertain_step record names it (AC-AS6.5(d)).
            word = next((key[1] for key in late if isinstance(key, tuple) and key[0] == n and _norm(key[1]) == _norm(phrase)), None)
            if word is None:
                return (position, "phrase", "the phrase is not a named target of that prose step")
        key = (n, word)
        if word in (_step(state, n).get("dont") or ()):
            return (position, "phrase", "a don't-tap word is never asked about")
        if any(isinstance(item, tuple) and item[0] == n and _norm(item[1]) == _norm(word) for item in state.get("typed") or ()):
            return (position, "phrase", "a typed word is never asked about")
        if key in named:
            return (position, "phrase", "two decisions name the same word and prose step")
        named[key] = position
        if key in locks:
            return (position, "phrase", "the prose step and word already hold a lock")
        own_cited = observes.get((state.get("cite_path") or {}).get(key))
        if not isinstance(own_cited, dict):
            own_cited = cited
        if decision["step_index"] != own_cited.get("step_index"):
            return (position, "step_index", "the decision's step_index is not the cited observe's")
        rows = own_cited.get("rows") or []
        view = _on(state, rows)
        own = type(n) is int and key in own_words(view, n)
        if own and key not in due and key not in late and not reached(state, n, cited.get("rows") or []):
            return (position, "prose_ref", "the walk has not reached that prose step")
        found = candidates(view, key)
        ids = [_named_row(rows, item) for item in listed]
        if any(rid is None or rid not in found for rid in ids):
            return (position, "rows", "a row is not a candidate of the word on the cited observe")
        pick, confidence = decision.get("pick"), decision.get("confidence")
        if pick is not None:
            if pick not in listed:
                return (position, "pick", "the pick is not one of the decision's rows")
            if own and not tappable(view, _named_row(rows, pick)):
                return (position, "pick", "the pick is not tappable")
        elif not is_conflicting(view, key):
            failed = (state.get("failed") or {}).get(key, ())
            if any(rid not in failed and (not own or tappable(view, rid)) for rid in found):
                return (position, "pick", "a candidate is left that the agent could pick")
        if (pick is None) != (confidence is None):
            return (position, "confidence", "pick and confidence are both null or both set")
        if confidence is not None and (isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                                       or not 0 <= confidence <= 1):
            return (position, "confidence", "confidence is a number from 0 to 1")
    if ask["step_index"] != lowest:
        return (None, "step_index", "the ask's step_index is not the lowest of its decisions'")
    for key in due:
        if key == "device":
            if device_at is None:
                return (None, "decisions", "the device's ask_due has no decision")
        elif key not in named:
            return (None, "decisions", f"the ask_due word {key[1]!r} of prose step {key[0]} has no decision")
    return None


def _typed_hits(state, key, text, rows):
    if not isinstance(key, tuple):
        return []
    wanted = _norm(text)
    if wanted == "":
        return []
    view = _on(state, rows)
    own = key[0] != "E" and key in own_words(view, key[0])
    hits = []
    for rid in candidates(view, key):
        row = _row_by_id(view, rid)
        if row is None or wanted not in {_norm(row.get(field)) for field in ("label", "name", "value")}:
            continue
        if own and not tappable(view, rid):
            continue
        hits.append(rid)
    return hits


def _apply_wrong_tap(state, key) -> None:
    if not isinstance(key, tuple):
        return
    step = last_n(state) if key[0] == "E" else key[0]
    last = (state.get("last_leave") or {}).get(step)
    if not last:
        return
    index, owned, start = last
    if (state.get("locks") or {}).get(owned, ("",))[0] != "trial":
        return
    rid = state["locks"][owned][1]
    state["locks"].pop(owned, None)
    failed = dict(state.get("failed") or {})
    failed[owned] = frozenset(failed.get(owned, ())) | {rid}
    state["failed"] = failed
    state["withdrawn_act"] = index
    state["off_path"] = (start, False, owned)
    state["seen"] = None
    pending = set(state.get("arrival_pending") or ())
    settled = set(state.get("settled") or ())
    probes = dict(state.get("probes") or {})
    extra = dict(state.get("extra") or {})
    notes = set(state.get("notes") or ())
    for arrival in _arrival_words(state, step):
        pending.discard(arrival)
        state["due"].pop(arrival, None)
        lock = state["locks"].get(arrival)
        if lock and lock[0] in ("shown", "probe"):
            state["locks"].pop(arrival, None)
        settled.discard(arrival)
        probes.pop(arrival, None)
        extra.pop(arrival, None)
        notes.discard(arrival)
    state["arrival_pending"] = frozenset(pending)
    state["settled"] = frozenset(settled)
    state["probes"] = probes
    state["extra"] = extra
    state["notes"] = frozenset(notes)
    # The model checks the act's own screen, where the failed rows were candidates.
    screen = (state.get("leave_rows") or {}).get(step)
    if _all_tappable_failed(state, owned, screen if isinstance(screen, list) else (state.get("rows") or [])):
        set_due(state, owned, "all_failed")


def answer(state, choice, *, rows=None, check_passed=True) -> dict:
    """Apply one ask's decisions. `choice` is (key, (answer, row or text)) pairs. Stop binds nothing."""
    copied = _clone_state(state)
    for field, empty in (("due", {}), ("locks", {}), ("failed", {}), ("extra", {}), ("probes", {})):
        if not isinstance(copied.get(field), dict):
            copied[field] = dict(empty)
    for field in ("settled", "arrival_pending", "low", "notes", "answer_failed"):
        if not isinstance(copied.get(field), frozenset):
            copied[field] = frozenset()
    screen = rows if isinstance(rows, list) else list(copied.get("rows") or [])
    for key, (act, _row) in choice:
        if act == "stop":
            copied["end"] = "stopped"
            copied["paused"] = None
            return copied
    for key, (act, _row) in choice:
        if act == "back" and check_passed:
            copied["due"].pop(key, None)
            copied["off_path"] = None
            copied["seen"] = None
    for key, (act, _row) in choice:
        if act == "wrong_tap":
            _apply_wrong_tap(copied, key)
    for key, (act, row) in choice:
        if act in ("back", "wrong_tap", "stop"):
            continue
        if act == "typed":
            hits = _typed_hits(copied, key, row, screen)
            if len(hits) != 1:
                copied["typed_match"] = "none" if len(hits) == 0 else "several"
                continue
            act, row = "pick", hits[0]
        copied["due"].pop(key, None)
        if act == "pick":
            copied["locks"][key] = ("person", row)
            copied["arrival_pending"] = copied["arrival_pending"] - {key}
            copied["answer_failed"] = copied["answer_failed"] - {key}
        elif act == "note":
            copied["notes"] = copied["notes"] | {key}
            copied["extra"][key] = copied["extra"].get(key, 0) + 1
            copied["low"] = copied["low"] - {key}
            if isinstance(key, tuple) and key[0] != "E" and key in own_words(copied, key[0]) \
                    and key in copied["failed"] and _all_tappable_failed(copied, key, screen):
                copied["failed"][key] = frozenset()
    copied["paused"] = None
    copied["answered"] = 1
    return copied


def _named_words(state):
    found = []
    for step in sorted(key for key in (state.get("word_table") or {}) if type(key) is int):
        found.extend(own_words(state, step))
        found.extend((step, word) for word in (_step(state, step).get("arrival") or ()))
    found.extend(("E", word) for word in (_step(state, "E").get("arrival") or ()))
    return found


def _stay_covers(state, key) -> bool:
    """A last step that stays covers an arrival word shown on exactly one row with no ask_due."""
    try:
        last = last_n(state)
    except ValueError:
        return False
    if _step(state, last).get("expect") != "stay" or state.get("seen") is None:
        return False
    acted = any(
        isinstance(act, tuple) and len(act) >= 6 and act[0] == "act" and act[1] == last and not act[5]
        for act in (state.get("acts") or ())
    ) or last in (state.get("last_leave") or {})
    if not acted or key in (state.get("due") or {}) or is_conflicting(state, key):
        return False
    if key not in _arrival_words(state, last):
        return False
    return len(candidates(state, key)) == 1


def evaluate_finalize(state, observes=None):
    """Table R1's finalize rows, then one deviation for every word still open (AC-AS8.12). A deviation sets no latch."""
    observes = observes or {}
    ref = refusal(state, {"call": "finalize"})
    if ref is not None:
        return {"outcome": "refused", "cause": ref[0], "next": ref[3], "state": apply_refusal(state, {"call": "finalize"}, ref)}
    # AC-AS8.2: a typed word of N covers W under N. "typed" names it as the start record folds it (L27).
    typed = {(item[0], _norm(item[1])) for item in state.get("typed") or () if isinstance(item, tuple) and len(item) == 2}
    open_words = [
        key for key in _named_words(state)
        if key not in (state.get("locks") or {}) and key not in (state.get("settled") or ())
        and (key[0], _norm(key[1])) not in typed and not _stay_covers(state, key)
    ]
    copied = _clone_state(state)
    if open_words:
        # AC-AS8.12 (ADR 0025): a word nothing covers is a deviation for the review, not a refusal. For an own word,
        # the element is the row the last kept act of its prose step tapped; an expected word, or no act, is missing.
        found = []
        for key in open_words:
            acts = [act for act in state.get("acts") or () if isinstance(act, tuple) and len(act) >= 6
                    and act[0] == "act" and act[1] == key[0] and not act[5]] if key in own_words(state, key[0]) else []
            item = {"prose_ref": key[0], "word": key[1], "observe_path": observes.get(key), "kind": "missing"}
            if acts:
                item.update(kind="element", row=acts[-1][2], act_line=acts[-1][4])
            found.append(item)
        return {"outcome": "review", "deviations": found, "state": copied}
    if copied.get("locks") or copied.get("answered") or copied.get("r2"):
        return {"outcome": "review", "state": copied}
    return {"outcome": "sealed", "state": copied}


def _tup(value):
    """A recorded row id or key, as the walk holds it: JSON lists become tuples, all the way down."""
    if isinstance(value, list):
        return tuple(_tup(item) for item in value)
    return value


def _key_of(prose_ref, word):
    if word is None:
        return None
    if prose_ref == "E" or (type(prose_ref) is int):
        return (prose_ref, word)
    if isinstance(prose_ref, str) and prose_ref.isdigit():
        return (int(prose_ref), word)
    return (prose_ref, word)


def _recorded_key(value):
    """A word as a line records it: [prose_ref, word] or {prose_ref, word}."""
    if isinstance(value, dict):
        return _key_of(value.get("prose_ref"), value.get("word"))
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return _key_of(value[0], value[1])
    return None


def _act_expect(state, row):
    """effect_of for an act line. None for an act that names no prose step."""
    prose = row.get("prose_ref")
    if type(prose) is not int:
        return row.get("expect") if row.get("expect") in ("leave", "stay") else None
    return effect_of(row.get("expect"), _step(state, prose).get("expect"))


def _judge_waits(state, judge, act_line) -> bool:
    """A leave trial stays open over an observe that does not name it (AC-AS2.14).

    As in `observe`: a settled leave trial whose screen has not changed is judged only at its deadline.
    The helper writes act_line on the line that judges, and on no earlier line."""
    if judge is None or judge[0] != "trial" or act_line == judge[4]:
        return False
    act = state["act_lines"].get(judge[4])
    if not isinstance(act, dict) or act.get("settle_outcome") is None:
        return False
    return _act_expect(state, act) == "leave"


def _fold_observe(state, line_no, row) -> None:
    state["seen"] = line_no
    if isinstance(row.get("alert"), dict):
        # An alert the test does not name: the open trial or probe stays unjudged (judge_pending).
        state["alert"] = row["alert"]
        return
    state["alert"] = None
    judge = state.get("judge")
    acts = state["act_lines"]
    act_line = row.get("act_line") if type(row.get("act_line")) is int else None
    if not _judge_waits(state, judge, act_line):
        state["judge"] = None
    act = acts.get(act_line)
    if row.get("trial_result") == "failed" and act is not None:
        key = _tup(act.get("trial_for"))
        rid = _tup(act.get("row_identity"))
        if isinstance(key, tuple) and rid is not None:
            failed = dict(state["failed"])
            failed[key] = frozenset(failed.get(key, ())) | {rid}
            state["failed"] = failed
        _fold_detour(state, act_line)
    if row.get("act_result") == "failed" and act is not None:
        # AC-AS2.15: the act is a detour, and the words it settled or typed are open again.
        _fold_detour(state, act_line)
        state["settled"] = state["settled"] - {_recorded_key(item) for item in act.get("settled") or []}
        if not any(other.get("typed_word") == act.get("typed_word") for line, other in acts.items() if line != act_line):
            state["typed_at"] = state["typed_at"] - {act.get("typed_word")}
    if row.get("trial_result") == "worked" and act is not None and judge is not None:
        key = _tup(act.get("trial_for"))
        if isinstance(key, tuple) and type(key[0]) is int and _act_expect(state, act) == "leave":
            last = dict(state["last_leave"])
            last[key[0]] = (act_line, key, judge[3])
            state["last_leave"] = last
    locks = dict(state["locks"])
    for item in row.get("lock_withdrawn") or []:
        key = _recorded_key(item)
        if key is None:
            continue
        held = locks.pop(key, None)
        if held and held[0] == "person":
            state["answer_failed"] = state["answer_failed"] | {key}
        if type(item.get("act_line") if isinstance(item, dict) else None) is int:
            _fold_detour(state, item["act_line"])
    for item in row.get("lock") or []:
        if not isinstance(item, dict):
            continue
        key = _recorded_key(item)
        if key is None:
            continue
        source = item.get("source") or "trial"
        rid = _tup(item.get("row_identity"))
        if source == "person":
            locks[key] = ("person", rid, "acted")
        else:
            locks[key] = (source, rid)
        state["arrival_pending"] = state["arrival_pending"] - {key}
    state["locks"] = locks
    for item in row.get("settled") or []:
        key = _recorded_key(item)
        if key is not None:
            state["settled"] = state["settled"] | {key}
            state["arrival_pending"] = state["arrival_pending"] - {key}
    for item in row.get("arrival_pending_set") or []:
        key = _recorded_key(item)
        if key is not None:
            state["arrival_pending"] = state["arrival_pending"] | {key}
    for item in row.get("arrival_pending_cleared") or []:
        key = _recorded_key(item)
        if key is not None:
            state["arrival_pending"] = state["arrival_pending"] - {key}
    _fold_due(state, row.get("ask_due_set"))
    if row.get("probe_result") == "found" and isinstance(row.get("ask_due_set"), list):
        # AC-AS6.2(f): a word a probe found conflicting is read on this, the probe's judging observe.
        for item in row["ask_due_set"]:
            if isinstance(item, (list, tuple)) and len(item) == 3 and item[2] == "conflicting":
                cite = dict(state["cite_line"])
                cite[_key_of(item[0], item[1])] = line_no
                state["cite_line"] = cite
    recorded = row.get("off_path_set")
    if isinstance(recorded, dict) and type(recorded.get("start_line")) is int:
        state["off_path"] = (recorded["start_line"], bool(recorded.get("return_taken")), _tup(recorded.get("word")))
    if row.get("return_check") == "passed":
        state["off_path"] = None


def _fold_due(state, recorded) -> None:
    due = dict(state["due"])
    if recorded == "device":
        due.setdefault("device", "device_off_path")
    elif isinstance(recorded, list):
        for item in recorded:
            if isinstance(item, (list, tuple)) and len(item) == 3:
                key = _key_of(item[0], item[1])
                if key is not None:
                    due.setdefault(key, item[2])
            elif isinstance(item, dict):
                key = _recorded_key(item)
                if key is not None and isinstance(item.get("cause"), str):
                    due.setdefault(key, item["cause"])
    state["due"] = due


def _fold_detour(state, act_line) -> None:
    acts = []
    for act in state["acts"]:
        if act[4] == act_line:
            act = (act[0], act[1], act[2], act[3], act[4], True)
        acts.append(act)
    state["acts"] = tuple(acts)


def _fold_act(state, line_no, row) -> None:
    state["seen"] = None
    if row.get("committed") is not True:
        return
    state["act_lines"][line_no] = row
    if type(row.get("typed_word")) is int:
        state["typed_at"] = state["typed_at"] | {row["typed_word"]}
    obs = state.get("observe_line")
    helper = row.get("helper")
    rid = _tup(row.get("row_identity"))
    if row.get("probe") is True or helper == "probe":
        key = _recorded_key(row.get("probe_for"))
        probes = dict(state["probes"])
        probes[key] = probes.get(key, 0) + 1
        state["probes"] = probes
        probed = dict(state["probe_rows"])
        probed[key] = frozenset(probed.get(key, ())) | {rid}
        state["probe_rows"] = probed
        state["judge"] = ("probe", key, rid, obs, line_no, False)
        state["r2"] = 1
        state["acts"] = state["acts"] + (("probe", key[0] if key else None, rid, obs, line_no, True),)
        return
    if helper == "return":
        off = state.get("off_path")
        if off is not None:
            state["off_path"] = (off[0], True, off[2])
        state["acts"] = state["acts"] + (("return", None, rid, obs, line_no, True),)
        return
    if helper in _HELPER_ROLES:
        state["r2"] = 1
        state["alert"] = None
        state["acts"] = state["acts"] + ((helper, None, rid, obs, line_no, state.get("off_path") is not None),)
        return
    prose = row.get("prose_ref")
    if type(prose) is not int:
        return
    state["acts"] = state["acts"] + (("act", prose, rid, obs, line_no, False),)
    for item in row.get("settled") or []:
        key = _recorded_key(item)
        if key is not None:
            state["settled"] = state["settled"] | {key}
    key = _tup(row.get("trial_for"))
    if isinstance(key, tuple) and len(key) == 2:
        lock = state["locks"].get(key)
        person = bool(lock and lock[0] == "person" and len(lock) == 2 and lock[1] == rid)
        state["judge"] = ("trial", key, rid, obs, line_no, person)
    elif _act_expect(state, row) == "leave" and row.get("screen_changed", True):
        state["judge"] = ("step", None, rid, obs, line_no, False)
    elif _act_expect(state, row) == "stay" and row.get("settle_outcome") == "departed":
        state["judge"] = ("left", None, rid, obs, line_no, False)
        state["act_settled"] = frozenset(_recorded_key(item) for item in row.get("settled") or [])
    else:
        state["judge"] = None


def _fold_refusal(state, row) -> None:
    key = _recorded_key(row.get("word"))
    cause = row.get("ask_due_set")
    if key is not None and isinstance(cause, str):
        due = dict(state["due"])
        due.setdefault(key, cause)
        state["due"] = due
        if row.get("cause") == "low_confidence":
            state["low"] = state["low"] | {key}
    if row.get("cause") == "uncertain_step":
        state["late"] = frozenset(
            key for key in (_recorded_key(item) for item in row.get("failing") or []) if key is not None
        )


def _fold_wrong_tap(state, key, row) -> None:
    """Table R5 wrong_tap, from the answer line and the walk's own last leave act."""
    step = last_n(state) if key[0] == "E" else key[0]
    last = state["last_leave"].get(step)
    if not last:
        return
    act_line, owned, start = last
    lock = state["locks"].get(owned)
    if not lock or lock[0] != "trial":
        return
    locks = dict(state["locks"])
    locks.pop(owned, None)
    failed = dict(state["failed"])
    failed[owned] = frozenset(failed.get(owned, ())) | {lock[1]}
    state["failed"] = failed
    _fold_detour(state, act_line)
    pending, settled = set(state["arrival_pending"]), set(state["settled"])
    probes, extra, notes = dict(state["probes"]), dict(state["extra"]), set(state["notes"])
    probed, due = dict(state["probe_rows"]), dict(state["due"])
    for arrival in _arrival_words(state, step):
        pending.discard(arrival)
        due.pop(arrival, None)
        held = locks.get(arrival)
        if held and held[0] in ("shown", "probe"):
            locks.pop(arrival, None)
        settled.discard(arrival)
        probes.pop(arrival, None)
        extra.pop(arrival, None)
        notes.discard(arrival)
        probed.pop(arrival, None)
    state.update(locks=locks, arrival_pending=frozenset(pending), settled=frozenset(settled), probes=probes,
                 extra=extra, notes=frozenset(notes), probe_rows=probed, due=due)
    state["off_path"] = state["after_back"] = (start, False, owned)
    state["seen"] = None


def _fold_answer(state, row) -> None:
    """An answered ask. The decision form's answers name their decision by position."""
    state["paused"] = None
    state["after_back"] = None
    asks = state["asks"]
    ask = asks.get(row.get("ask_id")) or {}
    decisions = ask.get("decisions") or []
    answers = []
    for item in row.get("answers") or []:
        if not isinstance(item, dict) or type(item.get("position")) is not int:
            continue
        if not 0 <= item["position"] < len(decisions):
            continue
        decision = decisions[item["position"]]
        if decision.get("cause") == "device_off_path":
            key = "device"
        else:
            # `word` is the word-table word code resolved the agent's phrase to; older lines hold the phrase only.
            key = _key_of(decision.get("prose_ref"), decision.get("word") if "word" in decision else decision.get("phrase"))
        answers.append((key, item.get("answer"), _tup(item.get("row"))))
    state["answered"] = 1
    if any(act == "stop" for _key, act, _row in answers):
        state["end"] = "stopped"
        return
    # A back answer changes nothing here: its resume check has not run yet (_fold_resume).
    for key, act, _row in answers:
        if act == "wrong_tap" and isinstance(key, tuple):
            _fold_wrong_tap(state, key, row)
    cleared = {_recorded_key(item) for item in row.get("failed_cleared") or []}
    for key, act, picked in answers:
        if act in ("back", "wrong_tap", "stop"):
            continue
        if act == "typed":
            if picked is None:
                continue
            act = "pick"
        due = dict(state["due"])
        due.pop(key, None)
        state["due"] = due
        if act == "pick":
            locks = dict(state["locks"])
            locks[key] = ("person", picked)
            state["locks"] = locks
            state["arrival_pending"] = state["arrival_pending"] - {key}
            state["answer_failed"] = state["answer_failed"] - {key}
        elif act == "note":
            state["notes"] = state["notes"] | {key}
            extra = dict(state["extra"])
            extra[key] = extra.get(key, 0) + 1
            state["extra"] = extra
            state["low"] = state["low"] - {key}
            if key in cleared:
                failed = dict(state["failed"])
                failed[key] = frozenset()
                state["failed"] = failed
    _fold_due(state, row.get("ask_due_set"))
    state["late"] = frozenset()


def _fold_resume(state, row) -> None:
    """Table R5 back: the resume after a back answer ran the return check against the detour's start. A
    pass clears the device's ask_due and that detour, and the next act needs a new observe. The detour of a
    wrong_tap in the same answer stays open: Table R5 applies back first."""
    if row.get("return_check") != "passed":
        return
    due = dict(state["due"])
    due.pop("device", None)
    state["due"] = due
    state["off_path"] = state["after_back"]
    state["seen"] = None


def fold(rows, start, memory) -> dict:
    """Rebuild the walk's state from the lines of author-steps.jsonl alone (plan §1).

    `start` is the word table ({prose_ref: {own, arrival, dont, conflict, expect}}); `memory` the locator
    memory's hits. Every change is a field on the line that shows it: the act's `trial_for`, `settled`,
    `row_identity` and `probe_for`; the observe's `trial_result`, `probe_result` and `act_result` with `act_line`, `lock`,
    `lock_withdrawn`, `settled`, `arrival_pending_set`, `arrival_pending_cleared`, `ask_due_set`,
    `off_path_set`, `return_check` and `alert`; the refusal's `word` and `ask_due_set`; the ask's decisions;
    the answer's `answers`, `failed_cleared`, `lock_withdrawn` and `ask_due_set`; the `return_check` of a
    resume after a back answer. Row ids are what the lines record. `seen`, the judge's start and the detour's start are 1-based observe line numbers.
    """
    if not isinstance(rows, list):
        raise TypeError("fold rows must be the author-steps.jsonl records")
    state = {
        "start": start, "word_table": start if isinstance(start, dict) else {}, "memory": memory or {},
        "seen": None, "alert": None, "acts": (), "judge": None, "locks": {}, "failed": {},
        "settled": frozenset(), "arrival_pending": frozenset(), "probes": {}, "probe_rows": {}, "extra": {},
        "due": {}, "late": frozenset(), "notes": frozenset(), "low": frozenset(), "answer_failed": frozenset(),
        "off_path": None, "after_back": None, "r2": 0, "answered": 0, "end": None, "paused": None, "last_leave": {},
        "observe_line": None, "act_lines": {}, "asks": {},
        "act_settled": frozenset(), "ref_max": 0, "typed_at": frozenset(), "cite_line": {}, "lock_lines": {},
    }
    for line_no, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            continue
        phase = row.get("phase")
        held = state["locks"]
        if phase in ("act", "refusal") and type(row.get("prose_ref")) is int:
            # Reached step (spec section 2): an act row or a refusal record carried this prose step.
            state["ref_max"] = max(state["ref_max"], row["prose_ref"])
        if phase == "observe":
            _fold_observe(state, line_no, row)
            state["observe_line"] = line_no
        elif phase == "act":
            _fold_act(state, line_no, row)
        elif phase == "refusal":
            _fold_refusal(state, row)
        elif phase == "ask":
            if isinstance(row.get("ask_id"), str):
                state["asks"][row["ask_id"]] = row
            state["paused"] = row.get("ask_id")
        elif phase == "ask_answer":
            _fold_answer(state, row)
        elif phase == "resume":
            _fold_resume(state, row)
        if state["locks"] != held:
            state["lock_lines"] = _lock_lines(state["lock_lines"], held, state["locks"], line_no)
    return state


def _lock_lines(lines: dict, before: dict, after: dict, line_no: int) -> dict:
    """The line that set each standing lock. A person's lock keeps its answer's line when its act works."""
    out = {key: line for key, line in lines.items() if key in after}
    for key, lock in after.items():
        old = before.get(key)
        if old is None or tuple(old[:2]) != tuple(lock[:2]):
            out[key] = line_no
    return out


def _untup(value):
    if isinstance(value, (tuple, list, frozenset, set)):
        items = [_untup(item) for item in value]
        return sorted(items, key=str) if isinstance(value, (frozenset, set)) else items
    return value


def standing_locks(state, rows) -> list[dict]:
    """The locks that stand in fold(rows, ...), in the order their lines set them (AC-AS8.2).

    One record per prose step and word: `prose_ref`, `word`, `source`, `row_identity` as the lines
    record it, `line`, the 1-based line that set the lock, and `record`, that line's own `lock` entry
    for the word. A person's pick is set by its ask_answer line, which has no `lock` entry: `record`
    is None there, and the line holds the ask id, the token's sha256 and the answer time. A withdrawn
    lock is not here; a later lock of the same word is. The helper's route and review and the stamp's
    IR all read which locks stand here, and nowhere else.
    """
    lines = state.get("lock_lines") or {}
    found = []
    for key, lock in (state.get("locks") or {}).items():
        if not (isinstance(key, tuple) and len(key) == 2):
            continue
        line = lines.get(key)
        row = rows[line - 1] if type(line) is int and 1 <= line <= len(rows) else None
        entries = row.get("lock") or [] if isinstance(row, dict) else []
        record = next((item for item in entries if isinstance(item, dict) and _recorded_key(item) == key), None)
        found.append({
            "prose_ref": key[0], "word": key[1], "source": lock[0],
            "row_identity": _untup(lock[1]) if len(lock) > 1 else None, "line": line, "record": record,
        })
    return sorted(found, key=lambda item: (item["line"] is None, item["line"] or 0, str(item["prose_ref"]), str(item["word"])))


def walk_table(start_rows) -> tuple[dict, dict, dict]:
    """The start record's word table in the walk's shape, its target positions, and each step's text."""
    table: dict = {}
    target_at: dict = {}
    prose_text: dict = {}
    for item in start_rows or []:
        if not isinstance(item, dict):
            continue
        ref = item.get("prose_ref")
        if ref == "E":
            key: int | str | None = "E"
        elif isinstance(ref, int) and not isinstance(ref, bool):
            key = ref
        elif isinstance(ref, str) and ref.isdigit():
            key = int(ref)
        else:
            key = None
        if key is None:
            continue
        own, arrival, dont, conflict = [], [], [], []
        for target in item.get("targets") or []:
            if not isinstance(target, dict):
                continue
            shown = target.get("word")
            normalised = target.get("normalised") if isinstance(target.get("normalised"), str) else shown
            if isinstance(target.get("position"), int) and isinstance(normalised, str):
                target_at[target["position"]] = (key, normalised)
            word = shown if isinstance(shown, str) else normalised
            if not isinstance(word, str):
                continue
            if target.get("dont_tap") and not target.get("conflicting"):
                dont.append(word)
                continue
            if target.get("conflicting"):
                conflict.append(word)
            if target.get("role") == "arrival" or key == "E":
                arrival.append(word)
            else:
                own.append(word)
        table[key] = {"own": own, "arrival": arrival, "dont": dont, "conflict": conflict, "expect": None}
        prose_text[key] = item.get("text") if isinstance(item.get("text"), str) else ""
    return table, target_at, prose_text


def declared_expects(table: dict, rows: list) -> None:
    """Each prose step's expect is the one its acts declare (AC-AS10.1(d)); the latest act line wins."""
    for row in rows:
        if not isinstance(row, dict) or row.get("phase") != "act":
            continue
        prose = row.get("prose_ref")
        if type(prose) is int and prose in table and row.get("expect") in ("leave", "stay"):
            table[prose]["expect"] = row["expect"]


def _as20_log() -> list[dict]:
    """A failed trial, its retry, a probe, a return tap, a dismiss inside the detour and one outside."""
    return [
        {"phase": "observe", "step_index": 0},
        {"phase": "act", "committed": True, "prose_ref": 1, "step_index": 1, "candidate_id": "a"},
        {
            "phase": "observe",
            "step_index": 1,
            "trial_result": "failed",
            "act_line": 2,
            "off_path_set": {"start_line": 1, "return_taken": False, "word": [1, "Go"]},
        },
        {"phase": "act", "committed": True, "helper": "return", "step_index": 1},
        {"phase": "act", "committed": True, "helper": "dismiss", "step_index": 1},
        {"phase": "observe", "step_index": 1, "return_check": "passed"},
        {"phase": "act", "committed": True, "prose_ref": 1, "step_index": 1, "candidate_id": "b"},
        {"phase": "observe", "step_index": 1, "trial_result": "worked", "act_line": 7},
        {"phase": "act", "committed": True, "helper": "probe", "probe": True, "step_index": 1},
        {"phase": "observe", "step_index": 1, "probe_result": "found", "act_line": 9, "match_count": 1},
        {"phase": "act", "committed": True, "helper": "dismiss", "step_index": 2},
    ]


_MISSING = object()


def _row(rid, *words, tappable=True, identity=None) -> dict:
    return {"id": rid, "words": frozenset(words), "tappable": tappable, "identity": identity if identity is not None else rid}


def _ready(**over) -> dict:
    state = {
        "seen": {"step_index": 1},
        "judge": None,
        "off_path": None,
        "due": {},
        "word_table": {1: {"own": ["Go"], "arrival": [], "dont": [], "conflict": [], "expect": "leave"}},
        "rows": [_row("a", "Go"), _row("b", "Go")],
        "alert_rows": frozenset(),
        "locks": {},
        "failed": {},
        "settled": frozenset(),
        "arrival_pending": frozenset(),
        "probes": {},
        "extra": {},
        "probe_rows": {},
        "memory": {},
        "acts": (),
        "prose_text": {1: 'Tap "Go"'},
        "low": frozenset(),
    }
    state.update(over)
    return state


def _check(state, call, cause, sets, nxt, hit=_MISSING):
    try:
        ref = refusal(state, call)
    except NotImplementedError:
        return [f"{cause}: refusal is not implemented"]
    if ref is None:
        return [f"{cause}: not refused"]
    got_cause, got_hit, got_sets, got_next = ref
    if (got_cause, got_sets, got_next) != (cause, sets, nxt):
        return [f"{cause}: got {(got_cause, got_sets, got_next)}"]
    if hit is not _MISSING and got_hit != hit:
        return [f"{cause}: hit {got_hit!r}"]
    if sets is not None and isinstance(got_hit, tuple):
        try:
            after = apply_refusal(state, call, ref)
        except NotImplementedError:
            return [f"{cause}: apply_refusal is not implemented"]
        if after.get("due", {}).get(got_hit) != sets:
            return [f"{cause}: latch not set ({after.get('due')!r})"]
        if state.get("due"):
            return [f"{cause}: refusal mutated the caller's state"]
    return []


def _allow(state, call, label):
    try:
        ref = refusal(state, call)
    except NotImplementedError:
        return [f"{label}: refusal is not implemented"]
    if ref is not None:
        return [f"{label}: refused {ref[0]}"]
    return []


def _r1_failures() -> list[str]:
    """One case per Table R1 row. Written before the guards (AS21)."""
    out: list[str] = []
    out += _check(_ready(seen=None), {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9, "step_index": 4},
                  "stale_observe", None, "observe", True)
    single = _ready(rows=[_row("only", "Go")])
    out += _allow(single, {"call": "act", "prose_ref": 1, "row": "only", "confidence": 0.1, "step_index": 9},
                  "stale_observe ignores step_index")

    out += _check(_ready(), {"call": "act"}, "step_unnamed", None, "fix_call", True)
    out += _check(_ready(), {"call": "act", "prose_ref": 1, "helper": "dismiss", "row": "a"},
                  "step_unnamed", None, "fix_call", True)
    out += _check(_ready(), {"call": "act", "prose_ref": 9, "row": "a"}, "step_unnamed", None, "fix_call", True)
    out += _check(_ready(), {"call": "probe", "row": "a", "confidence": 0.9}, "step_unnamed", None, "fix_call", True)
    out += _check(_ready(alert_rows=frozenset({"a"})), {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9},
                  "step_unnamed", None, "fix_call", True)

    out += _check(_ready(judge=("trial",)), {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9},
                  "judge_pending", None, "observe")
    out += _allow(_ready(judge=("trial",)), {"call": "dismiss", "row": "a"}, "judge_pending does not refuse a dismiss")

    out += _check(_ready(off_path=(1, False, (1, "Go"))),
                  {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9},
                  "off_path", None, "return_or_observe")

    back = _ready(
        off_path=(1, False, (1, "Go")),
        word_table={1: {"own": ["Go"], "arrival": ["Home"], "dont": ["Back"], "conflict": [], "expect": "leave"}},
        rows=[_row("a", "Go"), _row("b", "Go"), _row("bk", "Back")],
    )
    # A return that reaches dont_tap already has an open detour, so the rule under Table R1
    # names return_or_observe. The cause's own move, other_row, applies when no earlier clause does.
    out += _check(back, {"call": "return", "row": "bk"}, "dont_tap", None, "return_or_observe", (1, "Back"))
    no_detour = dict(back, off_path=None)
    out += _check(no_detour, {"call": "return", "row": "a"}, "return_limit", None, "observe")
    out += _check(dict(back, off_path=(1, True, (1, "Go"))), {"call": "return", "row": "a"},
                  "return_limit", None, "return_or_observe")
    out += _check(_ready(due={"device": "device_off_path"}, off_path=(1, False, (1, "Go"))),
                  {"call": "return", "row": "a"}, "return_limit", None, "ask")

    out += _check(no_detour, {"call": "act", "prose_ref": 1, "row": "bk", "confidence": 0.9},
                  "dont_tap", None, "other_row", (1, "Back"))
    out += _check(no_detour, {"call": "probe", "probe_for": (1, "Home"), "row": "bk", "confidence": 0.9},
                  "dont_tap", None, "other_row", (1, "Back"))
    out += _check(no_detour, {"call": "dismiss", "row": "bk"}, "dont_tap", None, "alert_ask", (1, "Back"))

    out += _check(_ready(due={"device": "device_off_path"}),
                  {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9},
                  "device_off_path", None, "ask")
    out += _check(_ready(due={(1, "Go"): "conflicting"}),
                  {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9},
                  "ask_first", None, "ask")

    conflict = _ready(
        word_table={1: {"own": ["Save", "Menu"], "arrival": [], "dont": [], "conflict": ["Save"], "expect": "leave"}},
        rows=[_row("s1", "Save"), _row("s2", "Save"), _row("m", "Menu")],
        prose_text={1: 'Do not tap "Save". "Save" goes on. Open Menu.'},
    )
    out += _check(conflict, {"call": "act", "prose_ref": 1, "row": "s1", "confidence": 0.9},
                  "conflicting", "conflicting", "ask", (1, "Save"))
    out += _allow(conflict, {"call": "act", "prose_ref": 1, "row": "m", "confidence": 0.9},
                  "conflicting lets another row through")
    both = _check(conflict, {"call": "act", "prose_ref": 1, "row": "s1", "confidence": 0.59},
                  "conflicting", "conflicting", "ask", (1, "Save"))
    out += both
    if not both:
        try:
            after = apply_refusal(conflict, {"call": "act", "prose_ref": 1, "row": "s1", "confidence": 0.59},
                                  refusal(conflict, {"call": "act", "prose_ref": 1, "row": "s1", "confidence": 0.59}))
        except NotImplementedError:
            after = None
        if after is not None and "low_confidence" in after.get("due", {}).values():
            out.append("first R1 row must not set the later latch")

    out += _check(_ready(), {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.59},
                  "low_confidence", "low_confidence", "ask", (1, "Go"))
    pending = _ready(
        word_table={1: {"own": ["Go"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"}},
        arrival_pending=frozenset({(1, "Home")}),
        rows=[_row("a", "Go"), _row("b", "Go"), _row("h", "Elsewhere")],
    )
    out += _check(pending, {"call": "probe", "probe_for": (1, "Home"), "row": "h", "confidence": 0.59},
                  "low_confidence", "low_confidence", "ask", (1, "Home"))
    out += _allow(_ready(rows=[_row("only", "Go")]),
                  {"call": "act", "prose_ref": 1, "row": "only", "confidence": 0.1},
                  "a non-trial act is not refused for a low score")

    cap_rows = [_row(f"r{i}", "Go") for i in range(7)]
    failed5 = _ready(rows=cap_rows, failed={(1, "Go"): frozenset(f"r{i}" for i in range(5))})
    out += _check(failed5, {"call": "act", "prose_ref": 1, "row": "r5", "confidence": 0.9},
                  "trial_cap", "trial_cap", "ask", (1, "Go"))
    noted = _ready(rows=cap_rows, failed={(1, "Go"): frozenset(f"r{i}" for i in range(5))}, extra={(1, "Go"): 1})
    out += _allow(noted, {"call": "act", "prose_ref": 1, "row": "r5", "confidence": 0.9},
                  "a note lets the sixth trial through")
    noted7 = _ready(rows=cap_rows, failed={(1, "Go"): frozenset(f"r{i}" for i in range(6))}, extra={(1, "Go"): 1})
    out += _check(noted7, {"call": "act", "prose_ref": 1, "row": "r6", "confidence": 0.9},
                  "trial_cap", "trial_cap", "ask", (1, "Go"))

    home = _ready(
        word_table={1: {"own": ["Go"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"}},
        rows=[_row("a", "Go"), _row("p", "Elsewhere")],
    )
    out += _check(home, {"call": "probe", "probe_for": (1, "Home"), "row": "p", "confidence": 0.1},
                  "probe_not_pending", None, "go_on", (1, "Home"))
    limited = _ready(
        word_table={1: {"own": ["Go"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"}},
        rows=[_row("p", "Elsewhere"), _row("q", "Elsewhere")],
        arrival_pending=frozenset({(1, "Home")}),
        probes={(1, "Home"): 1},
    )
    out += _check(limited, {"call": "probe", "probe_for": (1, "Home"), "row": "q", "confidence": 0.9},
                  "probe_limit", "probe_failed", "ask", (1, "Home"))
    repeated = _ready(
        word_table={1: {"own": ["Go"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"}},
        rows=[_row("p", "Elsewhere"), _row("q", "Elsewhere")],
        arrival_pending=frozenset({(1, "Home")}),
        probes={(1, "Home"): 1},
        extra={(1, "Home"): 1},
        probe_rows={(1, "Home"): frozenset({"p"})},
    )
    out += _check(repeated, {"call": "probe", "probe_for": (1, "Home"), "row": "p", "confidence": 0.9},
                  "probe_repeat", None, "other_row", (1, "Home"))

    later = _ready(
        word_table={
            1: {"own": ["Go"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"},
            2: {"own": ["Next"], "arrival": [], "dont": [], "conflict": [], "expect": "leave"},
        },
        rows=[_row("n1", "Next"), _row("n2", "Next")],
        arrival_pending=frozenset({(1, "Home")}),
    )
    out += _check(later, {"call": "act", "prose_ref": 2, "row": "n1", "confidence": 0.9},
                  "arrival_pending", None, "probe_or_ask", True)
    out += _check(later, {"call": "finalize"}, "arrival_pending", None, "probe_or_ask", True)

    done = _ready(
        word_table={
            1: {"own": ["Go"], "arrival": [], "dont": [], "conflict": [], "expect": "leave"},
            2: {"own": ["Next"], "arrival": [], "dont": [], "conflict": [], "expect": "leave"},
        },
        rows=[_row("g", "Go"), _row("n1", "Next"), _row("n2", "Next")],
        settled=frozenset({(1, "Go")}),
    )
    out += _check(done, {"call": "act", "prose_ref": 1, "row": "n1", "confidence": 0.9},
                  "step_done", None, "later_step", (2, "Next"))
    person_open = dict(done, settled=frozenset(), locks={(1, "Go"): ("person", "g")})
    out += _allow(person_open, {"call": "act", "prose_ref": 1, "row": "n1", "confidence": 0.9},
                  "a person's pick not yet acted on is not step_done")

    locked = _ready(locks={(1, "Go"): ("trial", "a")})
    out += _check(locked, {"call": "act", "prose_ref": 1, "row": "b", "confidence": 0.9},
                  "word_locked", None, "locked_row", (1, "Go"))
    off_screen = _ready(locks={(1, "Go"): ("trial", "a")}, rows=[_row("b", "Go"), _row("c", "Go")])
    out += _allow(off_screen, {"call": "act", "prose_ref": 1, "row": "b", "confidence": 0.9},
                  "word_locked does not fire when the locked row is absent")

    tried = _ready(failed={(1, "Go"): frozenset({"a"})}, rows=[_row("a", "Go", identity="same"), _row("b", "Go", identity="same")])
    out += _check(tried, {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9},
                  "trial_repeat", None, "other_row", (1, "Go"))
    out += _allow(tried, {"call": "act", "prose_ref": 1, "row": "b", "confidence": 0.9},
                  "two rows with one identity are each tried once")

    out += _check(_ready(rows=[_row("a", "Go", tappable=False), _row("b", "Go")]),
                  {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9},
                  "untappable", None, "other_row", (1, "Go"))

    remembered = _ready(memory={(1, "Go"): ("locked", "a")})
    out += _check(remembered, {"call": "act", "prose_ref": 1, "row": "b", "confidence": 0.9},
                  "memory_first", None, "other_row", (1, "Go"))
    out += _allow(remembered, {"call": "act", "prose_ref": 1, "row": "b", "confidence": 0.9, "instruction": 'Tap "Go"'},
                  "a verbatim instruction is not refused memory_first")
    person_mem = _ready(memory={(1, "Go"): ("locked", "a")}, locks={(1, "Go"): ("person", "b")})
    out += _allow(person_mem, {"call": "act", "prose_ref": 1, "row": "b", "confidence": 0.9},
                  "a person's row is not refused memory_first")

    rejected = _ready(memory={(1, "Go"): ("rejected", "a")})
    out += _check(rejected, {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9},
                  "memory_rejected", None, "other_row", (1, "Go"))
    out += _allow(rejected, {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9, "instruction": 'Tap "Go"'},
                  "a verbatim instruction is not refused memory_rejected")
    person_rej = _ready(memory={(1, "Go"): ("rejected", "b")}, locks={(1, "Go"): ("person", "b")})
    out += _allow(person_rej, {"call": "act", "prose_ref": 1, "row": "b", "confidence": 0.9},
                  "a person's row is not refused memory_rejected")

    stay = {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9, "expect": "stay", "gesture": "type"}
    out += _check(_ready(), stay, "stay_unchecked", None, "fix_call", (1, "Go"))
    out += _allow(_ready(), {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9, "expect": "stay", "gesture": "tap"},
                  "a stay tap with no check is not refused")

    kept = _ready(locks={(1, "Go"): ("trial", "a")})
    ref = None
    try:
        ref = refusal(kept, {"call": "act", "prose_ref": 1, "row": "b", "confidence": 0.9})
        after = apply_refusal(kept, {"call": "act", "prose_ref": 1, "row": "b", "confidence": 0.9}, ref) if ref else None
    except NotImplementedError:
        after = None
    if after is not None and after.get("locks") != kept["locks"]:
        out.append("a refusal withdrew a lock")
    retired = "return_" + "pending"
    if retired in Path(__file__).read_text(encoding="utf-8"):
        out.append("module names " + retired)
    return out


def _ask_ref(state):
    try:
        return ask_refusal(state), None
    except NameError as err:
        return None, f"ask_refusal is not defined ({err})"


def _r2_failures() -> list[str]:
    """One case per Table R2 row, written before ask_refusal (AS22)."""
    out = []
    stale, err = _ask_ref(_ready(seen=None))
    if err:
        return [err]
    if stale != ("stale_observe", "observe"):
        out.append(f"stale_observe ask: {stale!r}")
    judged, _err = _ask_ref(_ready(judge=("trial", (1, "Go"))))
    if judged != ("judge_first", "observe"):
        out.append(f"judge_first: {judged!r}")
    opened, _err = _ask_ref(_ready(off_path=(1, False, (1, "Go"))))
    if opened != ("return_first", "return_or_observe"):
        out.append(f"return_first: {opened!r}")
    lost, _err = _ask_ref(_ready(off_path=(1, False, (1, "Go")), due={"device": "device_off_path"}))
    if lost is not None:
        out.append(f"return_first must not fire once the device is lost: {lost!r}")
    clear, _err = _ask_ref(_ready())
    if clear is not None:
        out.append(f"an ask on a fresh observe is not refused: {clear!r}")
    return out


def _call_walk(name, *args):
    fn = globals().get(name)
    if fn is None:
        return None, f"{name} is not defined"
    return fn(*args), None


def _r3_failures() -> list[str]:
    """Table R3 judge_pending and ask_due, plus trial and probe judgment (AS23). Written before observe."""
    _sample, err = _call_walk("observe", _ready(), {"rows": [], "settle_outcome": "present"})
    if err:
        return [err]
    _acted, err = _call_walk("do_act", _ready(), {"call": "act", "prose_ref": 1, "row": "a"})
    if err:
        return [err]
    return _r3_cases()


def _ident(kind, name, label=None):
    return (kind, name, label if label is not None else name)


def _screen_row(rid, *words, identity=None, value="", tappable=True):
    row = _row(rid, *words, tappable=tappable, identity=identity if identity is not None else rid)
    row["value"] = value
    row["label"] = words[0] if words else ""
    return row


def _r3_cases() -> list[str]:
    out: list[str] = []
    acted = do_act(_ready(), {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9, "expect": "leave",
                              "reason": "the button", "instruction": "Go"})
    if acted.get("judge") is None:
        out.append("do_act did not set judge for a trial")
        return out
    held = observe(acted, {"rows": [_screen_row("al", "Discard")], "alert": {"actions": 2}, "settle_outcome": "present"})
    if held.get("judge") is None or (held.get("result") or {}).get("trial_result") != "alert":
        out.append(f"an unnamed alert did not set judge_pending: {held.get('judge')!r} {held.get('result')!r}")
    left = [
        _screen_row("h", "Home", identity=_ident("Button", "Home"), value=""),
    ]
    judged = observe(held, {"rows": left, "settle_outcome": "departed", "judge_deadline_hit": True})
    if judged.get("judge") is not None:
        out.append("the next observe did not clear judge_pending")
    if (judged.get("locks") or {}).get((1, "Go"), ("",))[0] != "trial":
        out.append(f"the cleared alert did not judge the trial: {judged.get('locks')!r}")

    # ask_due events. A later observe must not clear one.
    failed_rows = [_screen_row(f"r{i}", "Go", identity=_ident("Button", f"r{i}")) for i in range(2)]
    both_failed = do_act(_ready(rows=failed_rows, failed={(1, "Go"): frozenset({"r0"})}),
                         {"call": "act", "prose_ref": 1, "row": "r1", "confidence": 0.9, "expect": "leave"})
    all_done = observe(both_failed, {"rows": failed_rows, "settle_outcome": "present", "judge_deadline_hit": True})
    if (all_done.get("due") or {}).get((1, "Go")) != "all_failed":
        out.append(f"every tappable candidate failing did not set ask_due: {all_done.get('due')!r}")
    kept = observe(all_done, {"rows": failed_rows, "settle_outcome": "present"})
    if (kept.get("due") or {}).get((1, "Go")) != "all_failed":
        out.append("an observe cleared ask_due")

    person = do_act(_ready(locks={(1, "Go"): ("person", "a")}),
                    {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9, "expect": "leave"})
    withdrew = observe(person, {"rows": _ready()["rows"], "settle_outcome": "present", "judge_deadline_hit": True})
    if (1, "Go") in (withdrew.get("locks") or {}):
        out.append("a failed act on a person's pick did not withdraw the lock")
    if (withdrew.get("due") or {}).get((1, "Go")) != "answer_failed":
        out.append(f"a person's failed pick did not set answer_failed: {withdrew.get('due')!r}")

    start = [_screen_row("p", "Elsewhere", identity=_ident("Button", "Elsewhere"))]
    pending = _ready(
        word_table={1: {"own": ["Go"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"}},
        rows=start,
        arrival_pending=frozenset({(1, "Home")}),
    )
    probed = do_act(pending, {"call": "probe", "probe_for": (1, "Home"), "row": "p", "confidence": 0.9})
    missed = observe(probed, {"rows": start, "settle_outcome": "present"})
    if (missed.get("due") or {}).get((1, "Home")) != "probe_failed":
        out.append(f"a failed probe with none left did not set probe_failed: {missed.get('due')!r}")
    extra = do_act(dict(pending, extra={(1, "Home"): 1}, probes={(1, "Home"): 0}),
                   {"call": "probe", "probe_for": (1, "Home"), "row": "p", "confidence": 0.9})
    spared = observe(extra, {"rows": start, "settle_outcome": "present"})
    if (1, "Home") in (spared.get("due") or {}):
        out.append("a failed probe that still has a probe left set ask_due")

    conflict_rows = [_screen_row("e1", "Edit", identity=_ident("Button", "Edit")),
                     _screen_row("e2", "Edit", identity=_ident("Button", "Edit2"))]
    conflict = _ready(
        word_table={1: {"own": ["Open"], "arrival": ["Edit"], "dont": [], "conflict": ["Edit"], "expect": "leave"}},
        rows=[_screen_row("o", "Open", identity=_ident("Button", "Open"))],
        arrival_pending=frozenset({(1, "Edit")}),
        prose_text={1: 'Open. Do not tap "Edit". "Edit" continues.'},
    )
    poked = do_act(conflict, {"call": "probe", "probe_for": (1, "Edit"), "row": "o", "confidence": 0.9})
    found_conflict = observe(poked, {"rows": conflict_rows, "settle_outcome": "departed"})
    if (found_conflict.get("due") or {}).get((1, "Edit")) != "conflicting":
        out.append(f"a conflicting word a probe found did not set ask_due: {found_conflict.get('due')!r}")
    if any(lock[0] == "probe" for lock in (found_conflict.get("locks") or {}).values()):
        out.append("a conflicting word took a probe lock")

    # Leave works only when the row-identity set changes.
    before = [_screen_row("a", "Go", identity=_ident("Button", "Go"), value=""),
              _screen_row("b", "Go", identity=_ident("Button", "Other"), value="")]
    trial = do_act(_ready(rows=before), {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.8,
                                         "expect": "leave", "reason": "likeliest", "instruction": 'Tap "Go"'})
    worked = observe(trial, {"rows": [_screen_row("h", "Home", identity=_ident("Button", "Home"))],
                             "settle_outcome": "departed"})
    lock = (worked.get("locks") or {}).get((1, "Go"))
    detail = (worked.get("lock_detail") or {}).get((1, "Go")) or {}
    if lock is None or lock[0] != "trial":
        out.append(f"a leave on a changed row set did not lock: {lock!r}")
    if detail.get("rank") != "instruction":
        out.append(f"rank should be instruction: {detail!r}")
    if detail.get("untried") != ["b"]:
        out.append(f"untried candidates: {detail.get('untried')!r}")
    if (worked.get("result") or {}).get("trial_result") != "worked":
        out.append(f"leave result: {worked.get('result')!r}")

    memory_hit = do_act(_ready(rows=before, memory={(1, "Go"): ("locked", "a")}),
                        {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.8, "expect": "leave",
                         "reason": "remembered"})
    ranked = observe(memory_hit, {"rows": [_screen_row("h", "Home", identity=_ident("Button", "Home"))],
                                  "settle_outcome": "departed"})
    if ((ranked.get("lock_detail") or {}).get((1, "Go")) or {}).get("rank") != "memory":
        out.append("a memory hit did not rank the lock memory")

    withheld = do_act(_ready(rows=before),
                      {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.7, "expect": "leave",
                       "reason": "[withheld]", "instruction": "[withheld]"})
    hidden = observe(withheld, {"rows": [_screen_row("h", "Home", identity=_ident("Button", "Home"))],
                                "settle_outcome": "departed"})
    info = (hidden.get("lock_detail") or {}).get((1, "Go")) or {}
    if info.get("reason") != "[withheld]" or info.get("instruction") != "[withheld]":
        out.append(f"withheld text was not kept on the lock: {info!r}")
    if info.get("rank") != "agent":
        out.append(f"a withheld instruction is not a quote, rank {info.get('rank')!r}")

    same = do_act(_ready(rows=before), {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9, "expect": "leave"})
    waiting = observe(same, {"rows": before, "settle_outcome": "present", "judge_deadline_hit": False})
    if (waiting.get("result") or {}).get("trial_result") == "failed" or (1, "Go") in (waiting.get("failed") or {}):
        out.append("an unchanged leave before the deadline was counted as a failure")
    stalled = observe(same, {"rows": before, "settle_outcome": "present", "judge_deadline_hit": True})
    if (stalled.get("result") or {}).get("trial_outcome") != "screen_unchanged":
        out.append(f"unchanged leave outcome: {stalled.get('result')!r}")
    replaced = [
        _screen_row("a2", "Go", identity=_ident("Button", "Go"), value=""),
        _screen_row("b2", "Go", identity=_ident("Button", "Other"), value=""),
    ]
    gone = observe(same, {"rows": replaced, "settle_outcome": "departed", "judge_deadline_hit": True})
    if (gone.get("result") or {}).get("trial_outcome") != "screen_unchanged":
        out.append("a gone node with the same row identities was treated as a leave")

    stay_rows = [_screen_row("s", "Sync", identity=_ident("Switch", "Sync"), value="off"),
                 _screen_row("t", "Sync", identity=_ident("Switch", "Sync2"), value="")]
    stay = _ready(
        word_table={1: {"own": ["Sync"], "arrival": [], "dont": [], "conflict": [], "expect": "stay"}},
        rows=stay_rows,
        prose_text={1: "Turn Sync on."},
    )
    stayed = do_act(stay, {"call": "act", "prose_ref": 1, "row": "s", "confidence": 0.9, "expect": "stay", "gesture": "tap"})
    left_screen = observe(stayed, {"rows": [_screen_row("z", "Away", identity=_ident("Button", "Away"))],
                                   "settle_outcome": "departed"})
    if (left_screen.get("result") or {}).get("trial_outcome") != "left_screen":
        out.append(f"stay left_screen: {left_screen.get('result')!r}")
    unchanged_value = [_screen_row("s", "Sync", identity=_ident("Switch", "Sync"), value="off"),
                       _screen_row("t", "Sync", identity=_ident("Switch", "Sync2"), value="")]
    check_failed = observe(stayed, {"rows": unchanged_value, "settle_outcome": "present"})
    if (check_failed.get("result") or {}).get("trial_outcome") != "check_failed":
        out.append(f"stay value check: {check_failed.get('result')!r}")
    flipped = [_screen_row("s", "Sync", identity=_ident("Switch", "Sync"), value="on"),
               _screen_row("t", "Sync", identity=_ident("Switch", "Sync2"), value="")]
    value_ok = observe(stayed, {"rows": flipped, "settle_outcome": "present"})
    if (value_ok.get("locks") or {}).get((1, "Sync"), ("",))[0] != "trial":
        out.append("the value check did not lock the stay")

    typed_rows = [_screen_row("f", "Title", identity=_ident("Field", "Title"), value=""),
                  _screen_row("g", "Title", identity=_ident("Field", "Other"), value="")]
    typed_state = _ready(
        word_table={1: {"own": ["Hello"], "arrival": [], "dont": [], "conflict": [], "expect": "stay"}},
        rows=typed_rows,
        target_at={3: (1, "Hello")},
        prose_text={1: 'Type "Hello" into Title.'},
    )
    typed_act = do_act(typed_state, {"call": "act", "prose_ref": 1, "row": "f", "confidence": 0.4, "expect": "stay",
                                     "gesture": "type", "check": "text", "typed_word": 3})
    if typed_act.get("judge") is not None:
        out.append("a typed word was treated as a trial")
    if (1, "Hello") not in (typed_act.get("settled") or ()):
        out.append("a typed word was not covered")
    # L27: the start record holds a typed word folded ("hello"); the word table keeps the test's spelling.
    folded_state = _ready(
        word_table={1: {"own": ["Hello"], "arrival": [], "dont": [], "conflict": [], "expect": "stay"}},
        rows=typed_rows,
        target_at={3: (1, "hello")},
        prose_text={1: 'Type "Hello" into Title.'},
    )
    folded_act = do_act(folded_state, {"call": "act", "prose_ref": 1, "row": "f", "confidence": 0.4, "expect": "stay",
                                       "gesture": "type", "check": "text", "typed_word": 3})
    if folded_act.get("judge") is not None:
        out.append("L27: a typed word the start record folds was treated as a trial")
    if (1, "Hello") not in (folded_act.get("settled") or ()):
        out.append(f"L27: a typed word the start record folds was not covered: {folded_act.get('settled')!r}")
    typed_done = observe(folded_act, {"rows": [_screen_row("f", "Title", identity=_ident("Field", "Title"), value="Hello"),
                                               typed_rows[1]], "settle_outcome": "present"})
    if evaluate_finalize(typed_done).get("outcome") == "refused" or evaluate_finalize(typed_done).get("deviations"):
        out.append(f"L27: finalize did not count the typed word: {evaluate_finalize(typed_done)!r}")
    # A record written before the fix names the typed word folded; the helper's state carries it in "typed".
    recorded = _ready(word_table={1: {"own": ["Hello"], "arrival": [], "dont": [], "conflict": [], "expect": "stay"}},
                      rows=typed_rows, typed=frozenset({(1, "hello")}))
    if evaluate_finalize(recorded).get("outcome") == "refused" or evaluate_finalize(recorded).get("deviations"):
        out.append(f"L27: finalize did not count a typed word the record folds: {evaluate_finalize(recorded)!r}")
    elsewhere = _ready(word_table={1: {"own": ["Hello"], "arrival": [], "dont": [], "conflict": [], "expect": "stay"},
                                   2: {"own": ["Hello"], "arrival": [], "dont": [], "conflict": [], "expect": "stay"}},
                       rows=typed_rows, typed=frozenset({(1, "hello")}))
    named = {(item["prose_ref"], item["word"]) for item in evaluate_finalize(elsewhere).get("deviations") or []}
    if named != {(2, "Hello")}:
        out.append(f"L27: a word typed under step 1 must not cover step 2: {named!r}")
    # The text check still judges when the act is a trial of another word. Here the only word is the typed one.
    text_rows = [_screen_row("f", "Note", identity=_ident("Field", "Note"), value=""),
                 _screen_row("q", "Note", identity=_ident("Field", "Note2"), value="")]
    text_state = _ready(
        word_table={1: {"own": ["Note", "Hello"], "arrival": [], "dont": [], "conflict": [], "expect": "stay"}},
        rows=text_rows,
        target_at={3: (1, "Hello")},
        prose_text={1: "Fill Note."},
    )
    text_act = do_act(text_state, {"call": "act", "prose_ref": 1, "row": "f", "confidence": 0.9, "expect": "stay",
                                   "gesture": "type", "check": "text", "typed_word": 3})
    text_hit = observe(text_act, {"rows": [_screen_row("f", "Note", identity=_ident("Field", "Note"), value="Hello there"),
                                           _screen_row("q", "Note", identity=_ident("Field", "Note2"), value="")],
                                  "settle_outcome": "present"})
    if (text_hit.get("locks") or {}).get((1, "Note"), ("",))[0] != "trial":
        out.append(f"text check through typed_word did not lock Note: {text_hit.get('result')!r} {text_hit.get('locks')!r}")
    if (1, "Hello") not in (text_hit.get("settled") or ()):
        out.append("the typed word Hello was not covered on the text act")

    env_act = do_act(text_state, {"call": "act", "prose_ref": 1, "row": "f", "confidence": 0.9, "expect": "stay",
                                  "gesture": "type", "check": "text_env"})
    env_hit = observe(env_act, {"rows": [_screen_row("f", "Note", identity=_ident("Field", "Note"), value="secret-looking"),
                                         _screen_row("q", "Note", identity=_ident("Field", "Note2"), value="")],
                                "settle_outcome": "present"})
    if (env_hit.get("locks") or {}).get((1, "Note"), ("",))[0] != "trial":
        out.append(f"text_env check did not lock: {env_hit.get('result')!r}")
    if "secret-looking" in str(env_hit.get("result")):
        out.append("text_env recorded the typed value")

    query_before = [_screen_row("box", "Search", identity=_ident("Field", "Search"), value=""),
                    _screen_row("box2", "Search", identity=_ident("Field", "Search2"), value=""),
                    _screen_row("idle", "Idle", identity=_ident("Text", "Idle"), value="")]
    query_state = _ready(rows=query_before, word_table={1: {"own": ["Search"], "arrival": [], "dont": [], "conflict": [], "expect": "stay"}})
    query_act = do_act(query_state, {"call": "act", "prose_ref": 1, "row": "box", "confidence": 0.9, "expect": "stay",
                                     "gesture": "tap", "check": "finished_query", "finished_query": "Done"})
    query_after = query_before + [_screen_row("done", "Done", identity=_ident("Text", "Done"), value="Done")]
    query_hit = observe(query_act, {"rows": query_after, "settle_outcome": "present"})
    if (query_hit.get("locks") or {}).get((1, "Search"), ("",))[0] != "trial":
        out.append(f"finished_query did not lock: {query_hit.get('result')!r}")

    quiet = do_act(_ready(rows=before), {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9, "expect": "leave"})
    no_outcome = observe(quiet, {"rows": [_screen_row("h", "Home", identity=_ident("Button", "Home"))], "settle_outcome": None})
    if no_outcome.get("result") or (1, "Go") in (no_outcome.get("failed") or {}) or (1, "Go") in (no_outcome.get("locks") or {}):
        out.append(f"no settle outcome produced a result: {no_outcome.get('result')!r}")

    open_word = do_act(_ready(rows=before, failed={(1, "Go"): frozenset()}),
                       {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9, "expect": "leave"})
    one_left = observe(open_word, {"rows": before, "settle_outcome": "present", "judge_deadline_hit": True})
    if (1, "Go") in (one_left.get("due") or {}):
        out.append("a failed trial with an untried tappable candidate set ask_due")

    # One probe, two pending entries of the same word: a lock under each, including E.
    twin_rows = [_screen_row("m", "My Site", identity=_ident("Button", "My Site"))]
    twin = _ready(
        word_table={
            1: {"own": ["Open"], "arrival": ["My Site"], "dont": [], "conflict": [], "expect": "leave"},
            "E": {"own": [], "arrival": ["My Site"], "dont": [], "conflict": [], "expect": "leave"},
        },
        rows=[_screen_row("x", "Tile", identity=_ident("Cell", "Tile"))],
        arrival_pending=frozenset({(1, "My Site"), ("E", "My Site")}),
    )
    twin_act = do_act(twin, {"call": "probe", "probe_for": (1, "My Site"), "row": "x", "confidence": 0.9})
    twin_hit = observe(twin_act, {"rows": twin_rows, "settle_outcome": "departed"})
    locks = twin_hit.get("locks") or {}
    if locks.get((1, "My Site"), ("",))[0] != "probe" or locks.get(("E", "My Site"), ("",))[0] != "probe":
        out.append(f"one probe did not lock both entries: {locks!r}")
    if twin_hit.get("off_path") is None:
        out.append("a probe that changed the screen did not set off_path")
    if locks.get((1, "My Site"), ("",))[0] == "probe" and twin_hit.get("off_path") is not None:
        pass  # the lock stands beside off_path
    return out


def _r4_failures() -> list[str]:
    """Arrival and return-check decisions (AS24), written before the functions."""
    _sample, err = _call_walk("evaluate_arrival", _ready(), 1, [])
    if err:
        return [err]
    _checked, err = _call_walk("return_check", _ready(off_path=(frozenset(), False, (1, "Go"))), [])
    if err:
        return [err]
    return _r4_cases()


def _r4_cases() -> list[str]:
    out: list[str] = []
    rows = [
        _screen_row("c", "Conflict", identity=_ident("Button", "Conflict")),
        _screen_row("s", "Solo", identity=_ident("Button", "Solo")),
        _screen_row("m1", "Many", identity=_ident("Button", "Many")),
        _screen_row("m2", "Many", identity=_ident("Cell", "Many")),
    ]
    state = _ready(word_table={
        1: {"own": ["Open"], "arrival": ["Conflict", "Solo", "Many", "Missing"], "dont": [], "conflict": ["Conflict"], "expect": "leave"},
        "E": {"own": [], "arrival": ["Expected"], "dont": [], "conflict": [], "expect": "leave"},
    })
    arrived = evaluate_arrival(state, 1, rows)
    due = arrived.get("due") or {}
    locks = arrived.get("locks") or {}
    settled = arrived.get("settled") or frozenset()
    pending = arrived.get("arrival_pending") or frozenset()
    if due.get((1, "Conflict")) != "conflicting" or (1, "Conflict") in locks or (1, "Conflict") in pending:
        out.append(f"conflicting arrival: due {due!r} locks {locks!r} pending {pending!r}")
    if (1, "Solo") not in settled or (1, "Solo") in locks or (1, "Solo") in pending:
        out.append("one arrival candidate was not settled without a lock")
    shown = locks.get((1, "Many"))
    if shown is None or shown[0] != "shown" or shown[1] != (_ident("Button", "Many"), _ident("Cell", "Many")):
        out.append(f"shown lock: {shown!r}")
    if (1, "Missing") not in pending:
        out.append("a missing arrival word did not pend")
    if ("E", "Expected") not in pending:
        out.append("a word of E did not pend under E")
    later_rows = rows + [_screen_row("miss", "Missing", identity=_ident("Button", "Missing"))]
    later = evaluate_arrival(arrived, 1, later_rows)
    if (1, "Missing") not in (later.get("settled") or ()) or (1, "Missing") in (later.get("locks") or {}):
        out.append("a later arrival observe did not settle the pending word without a lock")
    if (1, "Missing") in (later.get("arrival_pending") or ()):
        out.append("settling an arrival word left it pending")

    both = _ready(word_table={
        2: {"own": ["Stay"], "arrival": ["Synced"], "dont": [], "conflict": [], "expect": "stay"},
        "E": {"own": [], "arrival": ["Synced"], "dont": [], "conflict": [], "expect": "stay"},
    })
    pair_rows = [
        _screen_row("o1", "Synced", identity=_ident("Text", "Synced")),
        _screen_row("o2", "Synced", identity=_ident("Text", "Other")),
    ]
    paired = evaluate_arrival(both, 2, pair_rows)
    pair_locks = paired.get("locks") or {}
    if pair_locks.get((2, "Synced"), ("",))[0] != "shown" or pair_locks.get(("E", "Synced"), ("",))[0] != "shown":
        out.append(f"last step and E did not each lock: {pair_locks!r}")

    start = frozenset({_ident("Button", "Home")})
    home = [_screen_row("h", "Home", identity=_ident("Button", "Home"))]
    late = home + [_screen_row("spin", "Loading", identity=_ident("Spinner", "Loading"))]
    open_path = _ready(off_path=(start, True, (1, "Go")), locks={(1, "Go"): ("trial", "a")})
    failed = return_check(open_path, late, first=False, rebuild_ok=True)
    if failed.get("return_check") != "failed" or failed.get("off_path") is None:
        out.append(f"a late-loading row did not fail the return check: {failed.get('return_check')!r}")
    passed = return_check(open_path, home, first=False)
    if passed.get("off_path") is not None or passed.get("return_check") != "passed":
        out.append("a matching row set did not clear off_path")
    rebuilt = return_check(open_path, late, first=False, rebuild_ok=True, rebuilt_rows=home)
    if rebuilt.get("off_path") is not None or rebuilt.get("rebuild") != "rebuilt":
        out.append(f"a passing rebuild did not clear off_path: {rebuilt.get('rebuild')!r}")
    blocked = return_check(open_path, late, first=False, rebuild_ok=False)
    if (blocked.get("due") or {}).get("device") != "device_off_path":
        out.append(f"a rebuild that cannot run did not set the device ask_due: {blocked.get('due')!r}")
    if (blocked.get("locks") or {}).get((1, "Go")) != ("trial", "a"):
        out.append("a failed rebuild dropped the detour word's lock")
    # A back answer whose resume check passes uses the same row-set decision.
    backed = return_check(open_path, home, first=False)
    if backed.get("off_path") is not None:
        out.append("a back answer's passing check did not clear off_path")

    left = do_act(
        _ready(word_table={1: {"own": ["Sync"], "arrival": [], "dont": [], "conflict": [], "expect": "stay"}},
               rows=[_screen_row("s", "Sync", identity=_ident("Switch", "Sync"), value="off"),
                     _screen_row("t", "Sync", identity=_ident("Switch", "Other"), value="")]),
        {"call": "act", "prose_ref": 1, "row": "s", "confidence": 0.9, "expect": "stay", "gesture": "tap"},
    )
    departed = observe(left, {"rows": [_screen_row("z", "Away", identity=_ident("Button", "Away"))], "settle_outcome": "departed"})
    if departed.get("off_path") is None:
        out.append("a failed trial that left the screen did not set off_path")
    return out


def _cause_failures() -> list[str]:
    """One case per Table R4 row (AS25), written before cause_of."""
    _sample, err = _call_walk("cause_of", _ready(), (1, "Go"), _ready()["rows"], False)
    if err:
        return [err]
    _offered, err = _call_walk("offered", _ready(), (1, "Go"), "agent_choice", _ready()["rows"])
    if err:
        return [err]
    return _cause_cases()


def _cause_cases() -> list[str]:
    out: list[str] = []
    cited = [_screen_row("a", "Go", tappable=True), _screen_row("dead", "Go", tappable=False),
             _screen_row("used", "Go", tappable=True)]
    word = (1, "Go")

    def expect(cause, state, late=False, rows=None, key=None):
        got = cause_of(state, key if key is not None else ("device" if cause == "device_off_path" else word),
                       rows if rows is not None else cited, late)
        row = next(item for item in CAUSES if item[0] == cause)
        if got != cause:
            out.append(f"{cause}: cause_of returned {got!r}")
        if row[2] != _R4_TRIGGER[cause] or row[3] != _R4_ANSWERS[cause]:
            out.append(f"{cause}: table trigger/answers {row[2]!r} {row[3]!r}")

    expect("device_off_path", _ready(due={"device": "device_off_path"}))
    expect("conflicting", _ready(
        word_table={1: {"own": ["Go"], "arrival": [], "dont": [], "conflict": ["Go"], "expect": "leave"}},
        due={word: "conflicting"}))
    expect("answer_failed", _ready(due={word: "answer_failed"}, answer_failed=frozenset({word})))
    expect("trial_cap", _ready(due={word: "trial_cap"}))
    expect("all_failed", _ready(due={word: "all_failed"}, failed={word: frozenset({"a", "used", "dead"})}))
    expect("untappable", _ready(), rows=[_screen_row("dead", "Go", tappable=False)])
    home = (1, "Home")
    expect("probe_failed", _ready(
        word_table={1: {"own": ["Go"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"}},
        due={home: "probe_failed"}), key=home, rows=[_screen_row("x", "Elsewhere")])
    expect("low_confidence", _ready(low=frozenset({word})))
    expect("no_candidate", _ready(), rows=[_screen_row("z", "Other")])
    expect("untried", _ready(), late=True)
    expect("agent_choice", _ready(), late=False)
    early = cause_of(_ready(), word, cited, False)
    if early != "agent_choice":
        out.append(f"an early ask on an untried word was {early!r}")

    picks = [row for answer, row in offered(_ready(failed={word: frozenset({"used"})}), word, "agent_choice", cited) if answer == "pick"]
    if "used" in picks or "dead" in picks or picks != ["a"]:
        out.append(f"offered listed a failed or untappable row: {picks!r}")
    noted = [answer for answer, _row in offered(_ready(notes=frozenset({word}), due={word: "trial_cap"}), word, "trial_cap", cited)]
    if "note" in noted:
        out.append("note was offered twice")
    if "go_on" in noted:
        out.append("go_on was offered while ask_due is set")
    free = [answer for answer, _row in offered(_ready(), word, "agent_choice", cited)]
    if "go_on" not in free:
        out.append("go_on was missing when ask_due is not set")
    leave = {1: (0, word, frozenset())}
    with_lock = _ready(last_leave=leave, locks={word: ("trial", "a")})
    home_state = _ready(
        word_table={1: {"own": ["Go"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"}},
        last_leave=leave, locks={word: ("trial", "a")}, due={home: "probe_failed"})
    home_answers = [answer for answer, _row in offered(home_state, home, "probe_failed", [_screen_row("p", "Home")])]
    if "wrong_tap" not in home_answers:
        out.append("wrong_tap was not offered for a trial leave lock")
    no_lock = _ready(
        word_table={1: {"own": ["Go"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"}},
        due={home: "probe_failed"})
    if "wrong_tap" in [answer for answer, _row in offered(no_lock, home, "probe_failed", cited)]:
        out.append("wrong_tap was offered without a trial lock")
    return out


def _wrong_tap_clears() -> list[str]:
    """F40 (AS67, Table R5 wrong_tap): the arrival words of the withdrawn act's step lose everything that act's
    screen gave them, in the answer and in the fold of its line. A person's lock and other steps' words stand."""
    out: list[str] = []
    shown, probed, pending, asked, person = ((2, word) for word in ("Home", "Posts", "Pages", "Media", "Plans"))
    own, earlier, start = (2, "Go"), (1, "Menu"), 3

    def state() -> dict:
        return _ready(
            word_table={1: {"own": ["Open"], "arrival": ["Menu"], "dont": [], "conflict": [], "expect": "leave"},
                        2: {"own": ["Go"], "arrival": ["Home", "Posts", "Pages", "Media", "Plans"], "dont": [], "conflict": [], "expect": "leave"},
                        3: {"own": ["Save"], "arrival": [], "dont": [], "conflict": [], "expect": "leave"}},
            rows=[_screen_row("a", "Go"), _screen_row("b", "Go")],
            locks={own: ("trial", "a"), shown: ("shown", "s"), probed: ("probe", "p"), person: ("person", "q"), earlier: ("shown", "m")},
            last_leave={2: (4, own, start)}, arrival_pending=frozenset({pending, asked}), settled=frozenset({shown, probed, earlier}),
            probes={probed: 1, pending: 1, earlier: 1}, extra={asked: 1, earlier: 1}, notes=frozenset({asked, earlier}),
            probe_rows={pending: frozenset({"p"}), earlier: frozenset({"m"})}, due={asked: "probe_failed"}, after_back=None)

    folded = state()
    _fold_wrong_tap(folded, asked, {"phase": "ask_answer", "lock_withdrawn": [{"prose_ref": 2, "word": "Go", "act_line": 4}], "act_line": 4})
    answered = answer(state(), [(asked, ("wrong_tap", None))])
    for label, got in (("the answer", answered), ("the fold", folded)):
        if got.get("locks") != {person: ("person", "q"), earlier: ("shown", "m")}:
            out.append(f"AS67: {label}: the step's own trial lock and its arrival words' shown and probe locks go, and no other: {got.get('locks')!r}")
        want = {"arrival_pending": frozenset(), "settled": frozenset({earlier}), "probes": {earlier: 1}, "extra": {earlier: 1},
                "notes": frozenset({earlier}), "due": {}}
        for field, value in want.items():
            if got.get(field) != value:
                out.append(f"AS67: {label}: {field} holds only what another step's words had, got {got.get(field)!r}, want {value!r}")
        if got.get("failed") != {own: frozenset({"a"})} or got.get("off_path") != (start, False, own) or got.get("seen") is not None:
            out.append(f"AS67: {label}: the row is a failed trial and the walk is off its path from the act's observe, got "
                       f"{got.get('failed')!r} {got.get('off_path')!r} {got.get('seen')!r}")
    if folded.get("probe_rows") != {earlier: frozenset({"m"})}:
        out.append(f"AS67: the fold: a probed row of the step's arrival words may be probed again, got {folded.get('probe_rows')!r}")
    return out


def _answer_failures() -> list[str]:
    """One case per Table R5 row, plus finalize (AS26), written before answer."""
    _sample, err = _call_walk("answer", _ready(), [((1, "Go"), ("go_on", None))])
    if err:
        return [err]
    _final, err = _call_walk("evaluate_finalize", _ready())
    if err:
        return [err]
    return _answer_cases()


def _answer_cases() -> list[str]:
    out: list[str] = []
    word = (1, "Go")
    picked = answer(_ready(), [((1, "Go"), ("pick", "a"))])
    if (picked.get("locks") or {}).get(word) != ("person", "a"):
        out.append(f"pick did not lock: {picked.get('locks')!r}")
    trial = do_act(picked, {"call": "act", "prose_ref": 1, "row": "a", "confidence": 0.9, "expect": "leave"})
    if (trial.get("judge") or (None,))[0] != "trial" or (trial.get("judge") or (None, None, None, None, None, False))[5] is not True:
        out.append(f"the first act on a person's pick was not a trial: {trial.get('judge')!r}")
    failed = observe(trial, {"rows": _ready()["rows"], "settle_outcome": "present", "judge_deadline_hit": True})
    if word in (failed.get("locks") or {}) or (failed.get("due") or {}).get(word) != "answer_failed":
        out.append(f"the person's trial did not withdraw: {failed.get('locks')!r} {failed.get('due')!r}")

    one = [_screen_row("a", "Go", identity=_ident("Button", "Go"))]
    typed = answer(_ready(rows=one), [((1, "Go"), ("typed", "Go"))], rows=one)
    if (typed.get("locks") or {}).get(word) != ("person", "a"):
        out.append(f"typed with one match did not lock: {typed.get('locks')!r}")
    many = [_screen_row("a", "Go"), _screen_row("b", "Go")]
    unbound = answer(_ready(rows=many, due={word: "conflicting"}), [((1, "Go"), ("typed", "Go"))], rows=many)
    if unbound.get("locks") or (unbound.get("due") or {}).get(word) != "conflicting":
        out.append("typed with several matches bound something")
    none = answer(_ready(rows=one, due={word: "no_candidate"}), [((1, "Go"), ("typed", "Missing"))], rows=one)
    if none.get("locks") or (none.get("due") or {}).get(word) != "no_candidate":
        out.append("typed with no match bound something")

    noted = answer(_ready(due={word: "trial_cap"}, failed={word: frozenset({"a", "b"})}), [((1, "Go"), ("note", None))])
    if word in (noted.get("due") or {}) or (noted.get("extra") or {}).get(word) != 1 or (noted.get("failed") or {}).get(word):
        out.append(f"note did not clear the cap: {noted.get('due')!r} {noted.get('extra')!r} {noted.get('failed')!r}")
    home = (1, "Home")
    probed = answer(_ready(
        word_table={1: {"own": ["Go"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"}},
        due={home: "probe_failed"}), [((1, "Home"), ("note", None))])
    if home in (probed.get("due") or {}) or (probed.get("extra") or {}).get(home) != 1:
        out.append("a note did not give an arrival word one more probe")

    start = "start-observe"
    wrong_state = _ready(
        word_table={1: {"own": ["Go"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"}},
        rows=[_screen_row("a", "Go")],
        locks={word: ("trial", "a")},
        last_leave={1: (0, word, start)},
        arrival_pending=frozenset({home}),
        failed={word: frozenset()},
    )
    wrong = answer(wrong_state, [((1, "Home"), ("wrong_tap", None))])
    if (wrong.get("locks") or {}).get(word) is not None:
        out.append("wrong_tap left the trial lock standing")
    if "a" not in (wrong.get("failed") or {}).get(word, ()):
        out.append("wrong_tap did not bar the row")
    if (wrong.get("off_path") or (None,))[0] != start:
        out.append(f"wrong_tap did not set off_path from the leave observe: {wrong.get('off_path')!r}")
    if home in (wrong.get("arrival_pending") or ()):
        out.append("wrong_tap left arrival_pending set")
    if wrong.get("withdrawn_act") != 0:
        out.append(f"wrong_tap did not make the act a detour: {wrong.get('withdrawn_act')!r}")
    if (wrong.get("due") or {}).get(word) != "all_failed":
        out.append(f"wrong_tap did not ask when every candidate failed: {wrong.get('due')!r}")

    held = _ready(locks={word: ("trial", "a")})
    gone = answer(held, [((1, "Go"), ("go_on", None))])
    if gone.get("locks") != held["locks"] or gone.get("failed") != held.get("failed") or gone.get("off_path") != held.get("off_path"):
        out.append("go_on changed the word")
    lost = _ready(off_path=(start, True, word), due={"device": "device_off_path"})
    back = answer(lost, [(("device", ("back", None)))], check_passed=True)
    if back.get("off_path") is not None or "device" in (back.get("due") or {}):
        out.append("back did not clear the device when the check passed")
    stayed = answer(lost, [(("device", ("back", None)))], check_passed=False)
    if stayed.get("off_path") is None or "device" not in (stayed.get("due") or {}):
        out.append("back cleared the device when the check failed")
    stopped = answer(_ready(locks={word: ("person", "a")}), [((1, "Go"), ("stop", None))])
    if stopped.get("end") != "stopped" or (stopped.get("locks") or {}).get(word) != ("person", "a"):
        out.append(f"stop did not end the run without binding: {stopped.get('end')!r} {stopped.get('locks')!r}")

    open_table = {1: {"own": ["Go", "Next"], "arrival": [], "dont": [], "conflict": [], "expect": "leave"}}
    final_state = _ready(word_table=open_table, rows=[_screen_row("a", "Go"), _screen_row("b", "Go"),
                                                    _screen_row("n1", "Next"), _screen_row("n2", "Next")])
    observes = {word: "sources/observe-0001.xml", (1, "Next"): "sources/observe-0001.xml"}
    final = evaluate_finalize(final_state, observes)
    failing = final.get("deviations") or []
    named = {(item.get("prose_ref"), item.get("word")) for item in failing}
    # AC-AS8.12 (ADR 0025): a word nothing covers is a deviation for the review, never uncertain_step.
    if final.get("outcome") != "review" or named != {word, (1, "Next")}:
        out.append(f"AC-AS8.12: the review did not list both words as deviations: {final!r}")
    if any(item.get("observe_path") != "sources/observe-0001.xml" or item.get("kind") != "missing" for item in failing):
        out.append(f"AC-AS8.12: a step with no act gives a missing deviation on its observe: {failing!r}")
    if final.get("state", final_state).get("due") or final.get("state", final_state).get("arrival_pending"):
        out.append("a deviation set a latch")
    tapped = _ready(word_table=open_table, rows=final_state["rows"],
                    acts=(("act", 1, "a", 3, 4, True), ("act", 1, "b", 5, 6, False), ("probe", 1, "n1", 7, 8, True)))
    element = {(item["prose_ref"], item["word"]): item for item in evaluate_finalize(tapped).get("deviations") or []}
    if {key: (item.get("kind"), item.get("row"), item.get("act_line")) for key, item in element.items()} \
            != {word: ("element", "b", 6), (1, "Next"): ("element", "b", 6)}:
        out.append(f"AC-AS8.12: the last kept act of the step is the element, never a detour: {element!r}")
    expected = _ready(word_table={1: {"own": [], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"}},
                      rows=final_state["rows"], acts=(("act", 1, "a", 3, 4, False),))
    kinds = [item.get("kind") for item in evaluate_finalize(expected).get("deviations") or []]
    if kinds != ["missing"]:
        out.append(f"AC-AS8.12: an expected word no row shows is missing, never the step's tap: {kinds!r}")
    shown = _ready(word_table=open_table, rows=final_state["rows"], settled=frozenset({word}), locks={(1, "Next"): ("trial", "n1")})
    if {(item["prose_ref"], item["word"]) for item in evaluate_finalize(shown).get("deviations") or []}:
        out.append(f"AC-AS8.12: a settled or locked word is no deviation: {evaluate_finalize(shown)!r}")
    stale = evaluate_finalize(_ready(seen=None, word_table=open_table))
    if (stale.get("cause")) != "stale_observe":
        out.append(f"finalize did not refuse stale_observe first: {stale!r}")
    pending = evaluate_finalize(_ready(arrival_pending=frozenset({(1, "Home")})))
    if pending.get("cause") != "arrival_pending":
        out.append(f"finalize did not refuse arrival_pending: {pending!r}")
    return out


_R4_TRIGGER = {
    "device_off_path": "T5", "conflicting": "T5", "answer_failed": "T5", "trial_cap": "T5",
    "all_failed": "T5", "untappable": "T5", "probe_failed": "T1", "low_confidence": "T4",
    "no_candidate": "T1", "untried": "T5", "agent_choice": "T4",
}
_R4_ANSWERS = {
    "device_off_path": "back, stop", "conflicting": "pick, typed, stop", "answer_failed": "pick, typed, stop",
    "trial_cap": "pick, typed, note, stop", "all_failed": "pick, typed, note, stop",
    "untappable": "pick, typed, stop", "probe_failed": "pick, typed, note, wrong_tap, stop",
    "low_confidence": "pick, typed, note, stop", "no_candidate": "pick, typed, note, wrong_tap, stop",
    "untried": "pick, typed, stop", "agent_choice": "pick, typed, note, stop",
}


def _shape_failures() -> list[str]:
    """AS52 (AC-AS6.2, AC-AS6.3): one case per bullet, written before ask_shape."""
    _none, err = _call_walk("ask_shape", _ready(), {}, {})
    if err:
        return [err]
    return _shape_cases()


def _shape_cases() -> list[str]:
    out: list[str] = []
    table = {
        1: {"own": ["Go"], "arrival": ["Home"], "dont": ["Delete"], "conflict": ["Home"], "expect": "leave"},
        2: {"own": ["Save", "Warn"], "arrival": [], "dont": [], "conflict": ["Warn"], "expect": "stay"},
        3: {"own": ["Next"], "arrival": [], "dont": [], "conflict": [], "expect": "leave"},
        "E": {"own": [], "arrival": ["Done"], "dont": [], "conflict": [], "expect": None},
    }
    first = "sources/observe-0001.xml"
    probed = "sources/observe-0002.xml"
    here = "sources/observe-0003.xml"
    rows = [_screen_row("a", "Go"), _screen_row("b", "Go"), _screen_row("dead", "Go", tappable=False),
            _screen_row("d", "Delete"), _screen_row("w1", "Warn"), _screen_row("w2", "Warn"),
            _screen_row("n", "Next"), _screen_row("x", "Extra")]
    observes = {
        first: {"step_index": 1, "rows": rows},
        probed: {"step_index": 1, "rows": [_screen_row("h1", "Home"), _screen_row("h2", "Home")]},
        here: {"step_index": 2, "rows": [_screen_row("s", "Save", tappable=False)]},
    }

    def state(**over):
        return _ready(word_table=table, rows=rows, **over)

    def dec(**over):
        base = {"phrase": "Go", "prose_ref": 1, "step_index": 1, "rows": ["a", "b"], "pick": "a",
                "reasoning": "the first Go is the one under the title", "confidence": 0.8}
        base.update(over)
        return {key: value for key, value in base.items() if value is not _MISSING}

    def ask(*decisions, **over):
        base = {"observe_path": first, "step_index": 1, "decisions": list(decisions)}
        base.update(over)
        return {key: value for key, value in base.items() if value is not _MISSING}

    def refused(label, st, call, position, field):
        got = ask_shape(st, call, observes)
        if got is None or (got[0], got[1]) != (position, field):
            out.append(f"ask_shape {label}: got {got!r}, want decision {position!r} field {field!r}")

    def passes(label, st, call):
        got = ask_shape(st, call, observes)
        if got is not None:
            out.append(f"ask_shape {label}: refused {got!r}")

    passes("a well-formed ask", state(), ask(dec()))
    passes("a phrase compared as a normalised word", state(), ask(dec(phrase="  go ")))
    # Bullet 1: the ask lacks observe_path or step_index, or names no recorded observe.
    refused("no observe_path", state(), ask(dec(), observe_path=_MISSING), None, "observe_path")
    refused("no step_index", state(), ask(dec(), step_index=_MISSING), None, "step_index")
    refused("an observe this run did not record", state(), ask(dec(), observe_path="sources/observe-0099.xml"), None, "observe_path")
    # Bullet 2: an empty decisions list, or a step_index that is not the lowest of its decisions'.
    refused("empty decisions", state(), ask(), None, "decisions")
    refused("step_index not the lowest", state(), ask(dec(), step_index=0), None, "step_index")
    # Bullet 3: a decision lacks a field, or its step_index is not the cited observe's.
    for field in ("phrase", "prose_ref", "step_index", "rows", "reasoning"):
        refused(f"a decision with no {field}", state(), ask(dec(**{field: _MISSING})), 0, field)
    refused("a decision at another step_index", state(), ask(dec(step_index=2), step_index=2), 0, "step_index")
    # Bullet 4: a row that is not a candidate on the cited observe.
    refused("a row that is not on the observe", state(), ask(dec(rows=["a", "zz"])), 0, "rows")
    refused("a row of another word", state(), ask(dec(rows=["a", "n"])), 0, "rows")
    refused("an avoided row", state(), ask(dec(rows=["a", "d"])), 0, "rows")
    # Bullet 5: a pick that is not one of its rows, or an own word's untappable candidate.
    refused("a pick outside rows", state(), ask(dec(rows=["a"], pick="b")), 0, "pick")
    refused("an untappable pick for an own word", state(), ask(dec(rows=["a", "dead"], pick="dead")), 0, "pick")
    # Bullet 6: a null pick while an untried tappable candidate remains and the word is not conflicting.
    refused("a null pick with a row left to try", state(), ask(dec(pick=None, confidence=None)), 0, "pick")
    passes("a null pick when every tappable candidate failed",
           state(failed={(1, "Go"): frozenset({"a", "b"})}), ask(dec(pick=None, confidence=None)))
    passes("a conflicting word's null pick",
           state(acts=(("act", 2, "s", 1, 2, False),)),
           ask(dec(phrase="Warn", prose_ref=2, rows=["w1", "w2"], pick=None, confidence=None)))
    passes("a word with no candidate: empty rows, null pick and confidence",
           state(), ask(dec(phrase="Done", prose_ref="E", rows=[], pick=None, confidence=None)))
    passes("an own word whose only candidate is untappable",
           state(acts=(("act", 2, "s", 1, 2, False),)),
           ask(dec(phrase="Save", prose_ref=2, step_index=2, rows=["s"], pick=None, confidence=None),
               observe_path=here, step_index=2))
    # Bullet 7: one of pick and confidence is null and the other is not.
    refused("a pick with no confidence", state(), ask(dec(confidence=None)), 0, "confidence")
    refused("a confidence with no pick", state(failed={(1, "Go"): frozenset({"a", "b"})}),
            ask(dec(pick=None, confidence=0.4)), 0, "confidence")
    # Bullet 8: a typed word, a don't-tap word, or the same word and prose step twice.
    refused("a typed word", state(typed=frozenset({(1, "Go")})), ask(dec()), 0, "phrase")
    refused("a don't-tap word", state(), ask(dec(phrase="Delete", rows=[], pick=None, confidence=None)), 0, "phrase")
    refused("the same word twice", state(), ask(dec(), dec()), 1, "phrase")
    # Bullet 9: a prose step and word that already hold a lock.
    refused("a locked word", state(locks={(1, "Go"): ("trial", "a")}), ask(dec()), 0, "phrase")
    # Bullet 10: an own word of a prose step the walk has not reached.
    later = dec(phrase="Next", prose_ref=3, rows=["n"], pick="n")
    refused("an own word of an unreached step", state(), ask(later), 0, "prose_ref")
    passes("an unreached step's word that is ask_due", state(due={(3, "Next"): "low_confidence"}), ask(later))
    passes("an unreached step's word an uncertain_step record names", state(late=frozenset({(3, "Next")})), ask(later))
    passes("a step reached because an act named a later step", state(ref_max=2), ask(later))
    passes("a step reached because its earlier steps' own words are locked or settled",
           state(locks={(1, "Go"): ("trial", "a"), (2, "Warn"): ("person", "w1")}, settled=frozenset({(2, "Save")})),
           ask(later))
    # Bullet 11 and AC-AS6.3: every ask_due word, and the device's ask_due, has a decision.
    refused("a due word with no decision", state(due={("E", "Done"): "probe_failed"}), ask(dec()), None, "decisions")
    lost = state(due={"device": "device_off_path"}, off_path=(1, True, (1, "Go")), locks={(1, "Go"): ("trial", "a")})
    refused("the device's ask_due with no decision", lost,
            ask(dec(phrase="Done", prose_ref="E", rows=[], pick=None, confidence=None)), None, "decisions")
    passes("the device's decision names the detour's word, locked or not",
           lost, ask(dec(rows=[], pick=None, confidence=None)))
    # (f): a word a probe found conflicting is read on that probe's judging observe.
    found = dec(phrase="Home", rows=["h1", "h2"], pick=None, confidence=None)
    refused("a conflicting arrival word read on the ask's observe", state(due={(1, "Home"): "conflicting"}), ask(found), 0, "rows")
    passes("a conflicting arrival word read on its probe's judging observe",
           state(due={(1, "Home"): "conflicting"}, cite_path={(1, "Home"): probed}, ref_max=2),
           ask(dec(step_index=2, phrase="Save", prose_ref=2, rows=["s"], pick=None, confidence=None), found,
               observe_path=here, step_index=1))
    # A listed phrase is asked only late, after an uncertain_step record names it (AC-AS6.5(d)).
    listed = dec(phrase="Extra", rows=["x"], pick="x")
    refused("a phrase that is no named target", state(), ask(listed), 0, "phrase")
    passes("a listed phrase an uncertain_step record names", state(late=frozenset({(1, "Extra")})), ask(listed))
    # The fold keeps what these checks read.
    log = [
        {"phase": "observe", "step_index": 1, "page_source_path": first},
        {"phase": "act", "committed": True, "prose_ref": 1, "typed_word": 4},
        {"phase": "act", "committed": False, "prose_ref": 2},
        {"phase": "refusal", "cause": "low_confidence", "prose_ref": 3},
        {"phase": "act", "committed": True, "helper": "probe", "probe": True, "probe_for": [1, "Home"]},
        {"phase": "observe", "step_index": 1, "page_source_path": probed, "act_line": 5, "probe_result": "found",
         "match_count": 2, "ask_due_set": [[1, "Home", "conflicting"]]},
    ]
    folded = fold(log, table, {})
    if folded.get("ref_max") != 3 or folded.get("typed_at") != frozenset({4}) or folded.get("cite_line") != {(1, "Home"): 6}:
        out.append(f"fold for ask_shape: ref_max {folded.get('ref_max')!r} typed_at {folded.get('typed_at')!r} "
                   f"cite_line {folded.get('cite_line')!r}")
    return out


def _sibling_imports(path: Path) -> list[str]:
    """Imports whose top module is a Python file beside this one, including relative imports."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    siblings = {item.stem for item in path.parent.glob("*.py")}
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in siblings:
                    found.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                found.append("." * node.level + (node.module or ""))
            elif node.module and node.module.split(".")[0] in siblings:
                found.append(node.module)
    return found


def _fold_failures() -> list[str]:
    """F1 (2026-12-11 review): fold rebuilds every piece of state the model keeps, from the lines alone."""
    table = {
        1: {"own": ["Go", "Name"], "arrival": ["Home"], "dont": [], "conflict": [], "expect": "leave"},
        "E": {"own": [], "arrival": ["Done"], "dont": [], "conflict": [], "expect": None},
    }
    a, b, c = ["Button", "a", "Go", 0], ["Button", "b", "Go", 0], ["Button", "p", "Posts", 0]
    log = [
        {"phase": "observe", "step_index": 1},                                                    # 1
        {"phase": "refusal", "cause": "low_confidence", "word": [1, "Go"], "ask_due_set": "low_confidence"},
        {"phase": "ask", "form": "decision", "ask_id": "q1", "decisions": [{"prose_ref": 1, "phrase": "Go"}]},
        {"phase": "ask_answer", "ask_id": "q1", "answers": [{"position": 0, "answer": "note", "row": None}]},
        {"phase": "act", "committed": True, "prose_ref": 1, "expect": "leave", "row_identity": a,
         "trial_for": [1, "Go"], "settled": [[1, "Name"]]},                                      # 5
        {"phase": "observe", "act_line": 5, "trial_result": "failed", "trial_outcome": "screen_unchanged"},
        {"phase": "act", "committed": True, "prose_ref": 1, "row_identity": b, "trial_for": [1, "Go"]},  # 7
        {"phase": "observe", "act_line": 7, "trial_result": "worked", "arrival_pending_set": [[1, "Home"]],
         "lock": [{"prose_ref": 1, "word": "Go", "source": "trial", "row_identity": b, "act_line": 7}]},
        {"phase": "act", "committed": True, "helper": "probe", "probe": True, "probe_for": [1, "Home"],
         "row_identity": c},                                                                       # 9
    ]
    out: list[str] = []
    state = fold(log, table, {})
    want = {
        "low": frozenset(), "notes": frozenset({(1, "Go")}), "extra": {(1, "Go"): 1}, "due": {},
        "failed": {(1, "Go"): frozenset({tuple(a)})}, "settled": frozenset({(1, "Name")}),
        "locks": {(1, "Go"): ("trial", tuple(b))}, "arrival_pending": frozenset({(1, "Home")}),
        "probes": {(1, "Home"): 1}, "probe_rows": {(1, "Home"): frozenset({tuple(c)})}, "r2": 1, "answered": 1,
        "last_leave": {1: (7, (1, "Go"), 6)}, "seen": None,
    }
    for name, value in want.items():
        if state.get(name) != value:
            out.append(f"fold {name}: got {state.get(name)!r}, want {value!r}")
    judge = state.get("judge")
    if not (isinstance(judge, tuple) and judge[0] == "probe" and judge[1] == (1, "Home") and judge[3] == 8 and judge[4] == 9):
        out.append(f"fold judge: got {judge!r}, want the probe at line 9 judged against observe 8")
    acts = [(act[1], act[2], act[5]) for act in state.get("acts") or () if act[0] == "act"]
    if acts != [(1, tuple(a), True), (1, tuple(b), False)]:
        out.append(f"fold acts: got {acts!r}, want the failed trial as a detour and the retry")
    before_note = fold(log[:3], table, {})
    if before_note.get("due") != {(1, "Go"): "low_confidence"} or before_note.get("low") != frozenset({(1, "Go")}):
        out.append(f"fold refusal: got due {before_note.get('due')!r} low {before_note.get('low')!r}")
    if before_note.get("paused") != "q1":
        out.append("fold ask: an unanswered ask must pause")
    # F20 (second review): the fold against the walk's own return_check, on each way a return check ends.
    # The fold holds the detour's start as a line number and the walk as a row set, so the comparison is on
    # what both keep: whether the detour is open, whether the return tap was taken, and the device's ask_due.
    start = frozenset({_ident("Button", "Home")})
    home = [_screen_row("h", "Home", identity=_ident("Button", "Home"))]
    away = [_screen_row("p", "Posts", identity=_ident("Button", "Posts"))]
    walked = _ready(off_path=(start, True, (1, "Go")))
    detour = [
        {"phase": "observe", "step_index": 1},
        {"phase": "act", "committed": True, "prose_ref": 1, "expect": "leave", "row_identity": a, "trial_for": [1, "Go"]},
        {"phase": "observe", "act_line": 2, "trial_result": "failed", "trial_outcome": "left_screen",
         "off_path_set": {"start_line": 1, "return_taken": False, "word": [1, "Go"]}},
        {"phase": "act", "committed": True, "helper": "return", "row_identity": c},
    ]
    for name, rows, kwargs in (
        ("passed", home, {}),
        ("failed with no rebuild", away, {"rebuild_ok": False}),
        ("rebuilt", away, {"rebuilt_rows": home}),
        ("rebuild blocked", away, {"rebuilt_rows": away}),
    ):
        model = return_check(walked, rows, first=False, **kwargs)
        line = {"phase": "observe", "step_index": 1, "return_check": model["return_check"]}
        if model.get("rebuild"):
            line["rebuild"] = model["rebuild"]
        if (model.get("due") or {}).get("device"):
            line["ask_due_set"] = "device"
        folded = fold(detour + [line], table, {})

        def kept(state) -> tuple:
            off = state.get("off_path")
            return (off is None, None if off is None else off[1], (state.get("due") or {}).get("device"))

        if kept(folded) != kept(model):
            out.append(f"fold return_check, {name}: got {kept(folded)!r}, the walk's return_check gives {kept(model)!r}")
    person = log[:8] + [
        {"phase": "ask", "form": "decision", "ask_id": "q2", "decisions": [{"prose_ref": "E", "phrase": "Done"}]},
        {"phase": "ask_answer", "ask_id": "q2", "answers": [{"position": 0, "answer": "pick", "row": c}]},
        {"phase": "observe"},
        {"phase": "act", "committed": True, "prose_ref": 1, "row_identity": a, "trial_for": [1, "Go"]},
        {"phase": "observe", "act_line": 12, "trial_result": "failed", "ask_due_set": [[1, "Go", "answer_failed"]],
         "lock_withdrawn": [{"prose_ref": 1, "word": "Go", "act_line": 12}]},
    ]
    person[5] = dict(person[5])
    person[7] = dict(person[7], lock=[{"prose_ref": 1, "word": "Go", "source": "trial", "row_identity": b, "act_line": 7}])
    answered = fold(person[:10], table, {})
    if answered.get("locks", {}).get(("E", "Done")) != ("person", tuple(c)):
        out.append(f"fold pick: got {answered.get('locks')!r}")
    withdrawn = fold(person, table, {})
    if (1, "Go") in withdrawn.get("locks", {}) or withdrawn.get("due") != {(1, "Go"): "answer_failed"}:
        out.append(f"fold lock_withdrawn: got locks {withdrawn.get('locks')!r} due {withdrawn.get('due')!r}")
    stopped = fold(log[:3] + [{"phase": "ask_answer", "ask_id": "q1", "answers": [{"position": 0, "answer": "stop"}]}], table, {})
    if stopped.get("end") != "stopped" or stopped.get("answered") != 1:
        out.append(f"fold stop: got end {stopped.get('end')!r}")
    # F8 (second review, item 1): an observe that carries no result for an open leave trial keeps the judge.
    # The helper writes act_line only on the line that judges (AC-AS2.14: the wait ends at the deadline).
    waiting = [
        {"phase": "observe", "step_index": 1},
        {"phase": "act", "committed": True, "prose_ref": 1, "expect": "leave", "row_identity": a,
         "trial_for": [1, "Go"], "settle_outcome": "present"},                                   # 2
        {"phase": "observe", "step_index": 1, "judge_wait_s": 0.2, "judge_deadline_hit": False},
    ]
    held = fold(waiting, table, {})
    judge = held.get("judge")
    if not (isinstance(judge, tuple) and judge[0] == "trial" and judge[1] == (1, "Go") and judge[4] == 2):
        out.append(f"F8: an observe with no result for the open leave trial dropped the judge: {judge!r}")
    elif refusal(held, {"call": "act", "prose_ref": 1, "row": tuple(b) + (0,)}) is None \
            or refusal(held, {"call": "act", "prose_ref": 1, "row": tuple(b) + (0,)})[0] != "judge_pending":
        out.append(f"F8: the next act is not refused judge_pending: {refusal(held, {'call': 'act', 'prose_ref': 1, 'row': tuple(b) + (0,)})!r}")
    closed = waiting + [{"phase": "observe", "step_index": 1, "act_line": 2, "trial_result": "failed",
                         "trial_outcome": "screen_unchanged", "judge_deadline_hit": True}]
    # Spec section 2, "Step's act": a committed act that no line calls a detour. An act still waiting for its
    # judge is one, and stops being one when its trial is judged failed.
    if [id(act) for act in step_acts(waiting)] != [id(waiting[1])] or step_acts(closed) != []:
        out.append(f"F8: an act is a step's act until its trial is judged failed: {step_acts(waiting)!r} {step_acts(closed)!r}")
    judged = fold(closed, table, {})
    if judged.get("judge") is not None or judged.get("failed") != {(1, "Go"): frozenset({tuple(a)})}:
        out.append(f"F8: the judging line did not close the trial: judge {judged.get('judge')!r} failed {judged.get('failed')!r}")
    unsettled = [waiting[0], {key: value for key, value in waiting[1].items() if key != "settle_outcome"}, waiting[2]]
    if fold(unsettled, table, {}).get("judge") is not None:
        out.append("F8: an act that did not settle keeps no judge, as the model's observe clears it")
    stay = [waiting[0], dict(waiting[1], expect="stay"), waiting[2]]
    if fold(stay, table, {}).get("judge") is not None:
        out.append("F8: only a leave trial waits; a stay trial is judged by its next observe")
    # AS66 (Table R5 back, AC-AS6.13(d)): the back answer changes nothing; the resume record's return check does.
    lost = [
        {"phase": "observe", "step_index": 1},
        {"phase": "act", "committed": True, "prose_ref": 1, "row_identity": a, "trial_for": [1, "Go"]},
        {"phase": "observe", "act_line": 2, "trial_result": "failed",
         "off_path_set": {"start_line": 1, "return_taken": False, "word": [1, "Go"]}},
        {"phase": "observe", "return_check": "failed", "rebuild": "not_started", "ask_due_set": "device"},
        {"phase": "ask", "form": "decision", "ask_id": "q3", "decisions": [
            {"prose_ref": 1, "phrase": "Go", "cause": "device_off_path"}]},
        {"phase": "ask_answer", "ask_id": "q3", "answers": [{"position": 0, "answer": "back", "row": None}]},
    ]
    told = fold(lost, table, {})
    if told.get("due", {}).get("device") != "device_off_path" or told.get("off_path") is None or told.get("paused") is not None:
        out.append(f"fold back: the answer alone cleared the device, due {told.get('due')!r} off_path {told.get('off_path')!r}")
    missed = fold(lost + [{"phase": "resume", "result": "blocked", "return_check": "failed"}], table, {})
    if missed.get("due", {}).get("device") != "device_off_path" or missed.get("off_path") is None:
        out.append(f"fold back: a failed resume check cleared the device, due {missed.get('due')!r}")
    put_back = fold(lost + [{"phase": "resume", "result": "blocked", "return_check": "failed"},
                            {"phase": "resume", "result": "matched", "return_check": "passed"}], table, {})
    if put_back.get("due") or put_back.get("off_path") is not None or put_back.get("seen") is not None \
            or put_back.get("failed") != {(1, "Go"): frozenset({tuple(a)})}:
        out.append(f"fold back: a passed resume check must clear the device's ask_due and off_path only, "
                   f"due {put_back.get('due')!r} off_path {put_back.get('off_path')!r} seen {put_back.get('seen')!r}")
    plain = fold(lost[:4] + [{"phase": "resume", "result": "matched"}], table, {})
    if plain.get("due", {}).get("device") != "device_off_path" or plain.get("off_path") is None:
        out.append("fold resume: a resume with no return check clears nothing")
    return out


def _left_failures() -> list[str]:
    """AC-AS2.15 (2026-12-13): a step's act that names stay and whose tapped row is gone is a failed step act."""
    out: list[str] = []
    table = {
        1: {"own": ["Add"], "arrival": [], "dont": [], "conflict": [], "expect": "leave"},
        2: {"own": ["Photos"], "arrival": [], "dont": [], "conflict": [], "expect": "stay"},
    }
    photo, done = _ident("Button", "Photo two"), _ident("Button", "Done")
    grid = [_screen_row("p", "Photo two", identity=photo), _screen_row("t", "Photos", identity=_ident("Text", "Photos")),
            _screen_row("d", "Done", identity=done)]
    preview = [_screen_row("big", "Preview", identity=_ident("Image", "Preview"))]
    call = {"call": "act", "prose_ref": 2, "row": "p", "expect": "stay", "gesture": "tap", "settle_outcome": "departed"}
    ready = _ready(rows=grid, word_table=table)
    acted = do_act(ready, call)
    if (acted.get("judge") or (None,))[0] != "left" or (2, "Photos") not in acted["settled"]:
        out.append(f"AC-AS2.15: a departed stay act waits for its judge: {acted.get('judge')!r} {acted.get('settled')!r}")
    here = do_act(ready, dict(call, settle_outcome="present"))
    if here.get("judge") is not None:
        out.append(f"AC-AS2.15: a stay act whose row is still there has nothing to judge: {here.get('judge')!r}")
    judged = observe(acted, {"rows": preview, "settle_outcome": "departed"})
    if judged.get("result") != {"act_result": "failed", "act_outcome": "left_screen"} or judged.get("judge") is not None \
            or (2, "Photos") in judged["settled"] or judged.get("due") or judged.get("failed") \
            or judged.get("off_path") != (_identity_set(grid), False, (2, "step 2")):
        out.append(f"AC-AS2.15: the judging observe opens the detour and gives the word back: {judged.get('result')!r} "
                   f"settled {judged.get('settled')!r} off_path {judged.get('off_path')!r} due {judged.get('due')!r}")
    back = observe(acted, {"rows": grid, "settle_outcome": "departed"})
    if back.get("off_path") is not None or (back.get("result") or {}).get("act_result") != "failed":
        out.append(f"AC-AS2.15: on the start screen again the detour closes at once: {back.get('off_path')!r} {back.get('result')!r}")
    waits = observe(acted, {"rows": preview, "settle_outcome": "departed", "alert": {"candidate_ids": []}})
    if waits.get("result") != {"act_result": "alert"} or waits.get("judge") is None:
        out.append(f"AC-AS1.5: an alert leaves the act unjudged: {waits.get('result')!r} {waits.get('judge')!r}")
    lost = dict(judged, due={"device": "device_off_path"})
    named = {"prose_ref": 2, "phrase": "step 2", "rows": [], "pick": None, "confidence": None}
    if _device_decision(lost, [named]) != 0 or _device_decision(lost, [dict(named, phrase="Photos")]) is not None:
        out.append("AC-AS6.2(d): a device decision names the failed step act's detour as its prose step and 'step 2'")
    log = [
        {"phase": "observe", "step_index": 1},
        {"phase": "act", "committed": True, "prose_ref": 2, "step_index": 2, "candidate_id": "p", "expect": "stay",
         "row_identity": list(photo), "settle_outcome": "departed", "settled": [[2, "Photos"]], "typed_word": 4},
        {"phase": "observe", "step_index": 2, "act_line": 2, "act_result": "failed", "act_outcome": "left_screen",
         "off_path_set": {"start_line": 1, "return_taken": False, "word": [2, "step 2"]}},
        {"phase": "act", "committed": True, "helper": "return", "step_index": 2, "candidate_id": "back"},
        {"phase": "act", "committed": True, "helper": "dismiss", "step_index": 2, "candidate_id": "in"},
        {"phase": "observe", "step_index": 2, "return_check": "passed"},
        {"phase": "act", "committed": True, "prose_ref": 2, "step_index": 2, "candidate_id": "p2", "expect": "stay",
         "row_identity": list(done), "settle_outcome": "present"},
    ]
    pending = fold(log[:2], table, {})
    if (pending.get("judge") or (None,))[0] != "left" or pending["judge"][3:5] != (1, 2):
        out.append(f"AC-AS2.15 fold: the act line waits for its judge: {pending.get('judge')!r}")
    alerted = fold(log[:2] + [{"phase": "observe", "act_line": 2, "act_result": "alert", "alert": {"candidate_ids": []}}], table, {})
    if alerted.get("judge") is None or step_acts(log[:2] + [{"phase": "observe", "act_line": 2, "act_result": "alert"}]) != [log[1]]:
        out.append("AC-AS1.5 fold: an alert judges no act, and the act is still a step's act")
    failed = fold(log[:3], table, {})
    if failed.get("settled") or failed.get("typed_at") or failed.get("off_path") != (1, False, (2, "step 2")) \
            or failed.get("judge") is not None or [act[5] for act in failed["acts"]] != [True]:
        out.append(f"AC-AS2.15 fold: settled {failed.get('settled')!r} typed {failed.get('typed_at')!r} "
                   f"off_path {failed.get('off_path')!r} acts {failed.get('acts')!r}")
    twice = [log[0], dict(log[1], settle_outcome="present"), {"phase": "observe", "step_index": 2}, dict(log[1], settled=[]),
             dict(log[2], act_line=4)]
    kept = fold(twice, table, {})
    if kept.get("settled") != frozenset({(2, "Photos")}) or kept.get("typed_at") != frozenset({4}):
        out.append(f"AC-AS2.15 fold: what an earlier act settled stays: {kept.get('settled')!r} {kept.get('typed_at')!r}")
    if [row.get("candidate_id") for row in step_acts(log)] != ["p2"]:
        out.append(f"section 2, Step's act: a failed step act and what its detour holds are no steps: {step_acts(log)!r}")
    old = fold([log[0], log[1], {"phase": "observe", "step_index": 2}], table, {})
    if old.get("judge") is not None or old.get("settled") != frozenset({(2, "Photos")}) or old.get("off_path") is not None:
        out.append("AC-AS2.15 fold: a line of a run from before this rule changes nothing")
    return out


def selftest() -> int:
    failures: list[str] = []
    if [row[0] for row in GUARDS] != list(R1_ORDER) or len(R1_ORDER) != 22:
        failures.append(f"GUARDS are not the 22 R1 cases: {[row[0] for row in GUARDS]}")
    if [row[0] for row in ASK_REFUSALS] != list(R2_ORDER) or len(R2_ORDER) != 3:
        failures.append(f"ASK_REFUSALS are not the 3 R2 cases: {[row[0] for row in ASK_REFUSALS]}")
    if [row[0] for row in LATCHES] != list(R3_ORDER) or len(R3_ORDER) != 4:
        failures.append(f"LATCHES are not the 4 R3 cases: {[row[0] for row in LATCHES]}")
    if [row[0] for row in CAUSES] != list(R4_ORDER) or len(R4_ORDER) != 11:
        failures.append(f"CAUSES are not the 11 R4 cases: {[row[0] for row in CAUSES]}")
    if [row[0] for row in ANSWERS] != list(R5_ORDER) or len(R5_ORDER) != 7:
        failures.append(f"ANSWERS are not the 7 R5 cases: {[row[0] for row in ANSWERS]}")
    for name in R1_ORDER:
        ROW_CASES[f"GUARDS:{name}"] = "R1"
    for name in R2_ORDER:
        ROW_CASES[f"ASK_REFUSALS:{name}"] = "R2"
    for name in R3_ORDER:
        ROW_CASES[f"LATCHES:{name}"] = "R3"
    for name in R4_ORDER:
        ROW_CASES[f"CAUSES:{name}"] = "R4"
    for name in R5_ORDER:
        ROW_CASES[f"ANSWERS:{name}"] = "R5"
    if len(ROW_CASES) != 47:
        failures.append(f"meta-check counted {len(ROW_CASES)} row cases, want 47")
    planted = missing_cases((("GUARDS", (("no_case",),)),), {})
    if planted != ["GUARDS:no_case"]:
        failures.append(f"meta-check did not fail for a row with no case: {planted!r}")
    real = missing_cases()
    if real:
        failures.append(f"table rows with no named case: {real}")
    log = _as20_log()
    acts = step_acts(log)
    if len(acts) != 2 or acts[0].get("candidate_id") != "b" or acts[1].get("step_index") != 2:
        failures.append(f"step_acts returned {acts!r}, want the retry and the dismiss outside the detour")
    # F10 (second review, item 2): a person's pick that fails on an unchanged screen closes its detour on
    # the judging line. Only a line with off_path_set, or a wrong_tap answer line, waits for a return check.
    same_screen = [
        {"phase": "observe", "step_index": 1},
        {"phase": "act", "committed": True, "prose_ref": 1, "step_index": 1, "candidate_id": "a", "trial_for": [1, "Go"]},
        {"phase": "observe", "step_index": 1, "act_line": 2, "trial_result": "failed",
         "trial_outcome": "screen_unchanged", "ask_due_set": [[1, "Go", "answer_failed"]],
         "lock_withdrawn": [{"prose_ref": 1, "word": "Go", "act_line": 2}]},
        {"phase": "act", "committed": True, "helper": "dismiss", "step_index": 1, "candidate_id": "x"},
        {"phase": "observe", "step_index": 1},
        {"phase": "act", "committed": True, "prose_ref": 1, "step_index": 1, "candidate_id": "b"},
        {"phase": "observe", "step_index": 1, "act_line": 6, "trial_result": "worked"},
    ]
    kept = [row.get("candidate_id") for row in step_acts(same_screen)]
    if kept != ["x", "b"]:
        failures.append(f"F10: a dismiss after a same-screen failed pick is a step's act: got {kept!r}, want ['x', 'b']")
    wrong_tap = [
        {"phase": "observe", "step_index": 1},
        {"phase": "act", "committed": True, "prose_ref": 1, "step_index": 1, "candidate_id": "a", "trial_for": [1, "Go"]},
        {"phase": "observe", "step_index": 1, "act_line": 2, "trial_result": "worked"},
        {"phase": "ask", "form": "decision", "ask_id": "q1", "decisions": [{"prose_ref": 1, "phrase": "Home"}]},
        {"phase": "ask_answer", "ask_id": "q1", "answers": [{"position": 0, "answer": "wrong_tap", "row": None}],
         "act_line": 2, "lock_withdrawn": [{"prose_ref": 1, "word": "Go", "act_line": 2}]},
        {"phase": "act", "committed": True, "helper": "dismiss", "step_index": 1, "candidate_id": "in"},
        {"phase": "observe", "step_index": 1, "return_check": "passed"},
        {"phase": "act", "committed": True, "helper": "dismiss", "step_index": 1, "candidate_id": "out"},
    ]
    kept = [row.get("candidate_id") for row in step_acts(wrong_tap)]
    if kept != ["out"]:
        failures.append(f"F10: a wrong_tap answer line still waits for its return check: got {kept!r}, want ['out']")
    failed = fold(log[:3], None, None)
    off = failed.get("off_path")
    if not (isinstance(off, tuple) and off[0] == 1):
        failures.append(f"fold did not set off_path from the failed trial's observe: {off!r}")
    cleared = fold(log[:6], None, None)
    if cleared.get("off_path") is not None:
        failures.append(f"fold did not clear off_path on return_check passed: {cleared.get('off_path')!r}")
    here = Path(__file__)
    siblings = _sibling_imports(here)
    if siblings:
        failures.append(f"sibling imports: {siblings}")
    platform_type = "XCUI" + "ElementType"
    if platform_type in here.read_text(encoding="utf-8"):
        failures.append("platform element type named")
    failures.extend(_wrong_tap_clears())
    failures.extend(_r1_failures())
    failures.extend(_r2_failures())
    failures.extend(_r3_failures())
    failures.extend(_r4_failures())
    failures.extend(_cause_failures())
    failures.extend(_answer_failures())
    failures.extend(_shape_failures())
    failures.extend(_fold_failures())
    failures.extend(_left_failures())
    if failures:
        for item in failures:
            print(f"FAIL {item}", file=sys.stderr)
        return 1
    print(
        "selftest: PASS (author_walk "
        f"R1 cases: {len(R1_ORDER)}, R2 cases: {len(R2_ORDER)}, "
        f"R3 cases: {len(R3_ORDER)}, R4 cases: {len(R4_ORDER)}, R5 cases: {len(R5_ORDER)}, "
        f"row cases: {len(ROW_CASES)})"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["selftest"]:
        return selftest()
    print("usage: author_walk.py selftest", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
