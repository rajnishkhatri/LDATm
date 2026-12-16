#!/usr/bin/env python3
"""Check author_walk against the normative rules model, trace by trace.

Device facts (which screen a tap opens, whether a rebuild lands, a stay check)
come from the model. The helper decides. The first difference exits 1 and prints
that trace. Two abstract screens with the same rows are an error, not a comparison.

Two modes, both run by default (--mode=states|lines|both):
- states: the model's state is projected into author_walk, call by call;
- lines: the helper writes author-steps.jsonl from synthetic page sources made from the
  abstract screens, and the state is rebuilt from those lines alone (author_walk.fold,
  through the helper's _walk_state) and compared with the model after every call. The
  model's memory is written as lines of the helper's locator memory under a temporary
  subjects_root, so it reaches the walk only through what the helper's observe names.

In both modes, each refusal cause a test reaches is also replayed as a call: the trace to the
shallowest state where the model refuses with it, then that call, compared by cause and next move.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

_HERE = Path(__file__).resolve().parent
_HELPER = _HERE.parents[3] / "tooling" / "ldatm-skills-bundle" / "_ldatm"
if str(_HELPER) not in sys.path:
    sys.path.append(str(_HELPER))

import author_memory as MEM  # noqa: E402
import author_walk as W  # noqa: E402
import explore as E  # noqa: E402
import rules as R  # noqa: E402
import tests as T  # noqa: E402


def _names(table):
    return [row[0] for row in table]


# The cells code reads, by table: a row's name, and for Table R1 the calls it refuses, the ask_due cause it
# sets and its next move; for Table R2 its next move; for Table R4 its trigger and the answers offered. The
# "holds when" sentences are prose and the helper shortens them, so they are not compared. A next move on a
# row no test reaches (trial_repeat, on 2026-12-11) is checked only here.
_TABLE_CELLS = (
    ("GUARDS", (0, 1, 3, 4)),
    ("ASK_REFUSALS", (0, 2)),
    ("LATCHES", (0,)),
    ("CAUSES", (0, 2, 3)),
    ("ANSWERS", (0,)),
)


def _check_tables(model=R, helper=W) -> str | None:
    for name, cells in _TABLE_CELLS:
        ours, theirs = getattr(model, name), getattr(helper, name)
        if _names(ours) != _names(theirs):
            return f"{name} names differ\n  helper {_names(theirs)}\n  model  {_names(ours)}"
        for mine, other in zip(ours, theirs):
            want, got = tuple(mine[cell] for cell in cells), tuple(other[cell] for cell in cells)
            if want != got:
                return f"{name} row {mine[0]} differs\n  helper {got}\n  model  {want}"
    return None


def _screen_rows(test, screen):
    rows = []
    for rid, words, tap in test["screens"][screen]:
        rows.append({
            "id": rid,
            "words": set(words),
            "tappable": tap,
            "identity": rid,
            "label": next(iter(words), ""),
            "value": "",
        })
    return rows


def _same_screens(test) -> str | None:
    seen = {}
    for name, rows in test["screens"].items():
        sig = tuple((rid, tuple(sorted(words)), bool(tap)) for rid, words, tap in rows)
        if sig in seen:
            return f"two abstract screens have the same rows: {seen[sig]} and {name}"
        seen[sig] = name
    return None


def _expect(test, n):
    for step in test["steps"]:
        if step["n"] == n:
            return step.get("expect")
    return None


def _identity_set(rows):
    return frozenset(row["identity"] for row in rows)


def _project(test, st):
    seen = st["seen"]
    rows = _screen_rows(test, seen if seen is not None else st["screen"])
    judge = None
    pending = None
    act_rows = None
    if st["judge"] is not None:
        kind, key, row, frm, idx, person = st["judge"]
        act_rows = _screen_rows(test, frm)
        judge = (kind, key, row, _identity_set(act_rows), idx, person)
        prose = st["acts"][idx][1] if kind in ("step", "left") else (key[0] if isinstance(key, tuple) else None)
        pending = {
            "call": "probe" if kind == "probe" else "act",
            "prose_ref": prose,
            "row": row,
            "expect": _expect(test, prose) if type(prose) is int else None,
            "confidence": 0.9,
            "gesture": "tap",
            "probe_for": key if kind == "probe" else None,
        }
    off = None
    if st["off_path"] is not None:
        start, taken, word = st["off_path"]
        off = (_identity_set(_screen_rows(test, start)), taken, word)
    return {
        "seen": None if seen is None else {"screen": seen},
        "judge": judge,
        "off_path": off,
        "due": dict(st["due"]),
        "locks": {key: value for key, value in st["locks"].items()},
        "failed": {key: frozenset(value) for key, value in st["failed"].items()},
        "settled": frozenset(st["settled"]),
        "arrival_pending": frozenset(st["arrival_pending"]),
        "probes": dict(st["probes"]),
        "extra": dict(st["extra"]),
        "probe_rows": {key: frozenset(value) for key, value in st.get("probe_rows", {}).items()},
        "memory": dict(test.get("memory") or {}),
        "word_table": _word_table(test),
        "rows": rows,
        "act_rows": act_rows if act_rows is not None else rows,
        "pending_act": pending,
        "low": frozenset(st["low"]),
        "notes": frozenset(st["notes"]),
        "answer_failed": frozenset(st["answer_failed"]),
        "act_settled": frozenset(st["act_settled"]),
        "acts": st["acts"],
        "last_leave": dict(st.get("last_leave") or {}),
        "alert_rows": frozenset(),
        "r2": st.get("r2") or 0,
        "answered": st.get("answered") or 0,
    }


def _word_table(test):
    table = {}
    for step in test["steps"]:
        table[step["n"]] = {
            "own": list(step.get("own") or []),
            "arrival": list(step.get("arrival") or []),
            "dont": list(step.get("dont") or []),
            "conflict": list(step.get("conflict") or []),
            "expect": step.get("expect"),
        }
    table["E"] = {"own": [], "arrival": list(test.get("expected") or []), "dont": [], "conflict": [], "expect": "leave"}
    return table


def _project_call(test, st, call):
    screen = st["seen"] if st["seen"] is not None else st["screen"]
    kind = call["call"]
    if kind == "act":
        to = R.tap(test, screen, call["row"]) if st["seen"] is not None else screen
        return {
            "call": "act",
            "prose_ref": call["n"],
            "row": call["row"],
            "confidence": 0.59 if call.get("conf") == "lo" else 0.9,
            "expect": _expect(test, call["n"]),
            "gesture": "tap",
            "screen_changed": to != screen,
            "settle_outcome": "present" if R.on_screen(test, to, call["row"]) else "departed",
        }
    if kind == "probe":
        return {
            "call": "probe",
            "probe_for": call["key"],
            "row": call["row"],
            "confidence": 0.59 if call.get("conf") == "lo" else 0.9,
        }
    if kind == "return":
        return {"call": "return", "row": (test.get("back_row") or {}).get(screen)}
    if kind == "dismiss":
        return {"call": "dismiss", "row": (test.get("dismiss_row") or {}).get(screen)}
    if kind in ("ask", "finalize", "alert_ask"):
        return {"call": kind}
    return {"call": kind}


def _lock_sig(locks):
    out = {}
    for key, value in (locks or {}).items():
        if value[0] == "shown":
            out[key] = ("shown", tuple(value[1]))
        else:
            out[key] = (value[0], value[1])
    return out


def _off_sig(off):
    if off is None:
        return None
    return (bool(off[1]), off[2])


def _snap(state, *, helper=False):
    return {
        "judge": state.get("judge") is not None,
        "off_path": _off_sig(state.get("off_path")),
        "arrival_pending": set(state.get("arrival_pending") or ()),
        "due": dict(state.get("due") or {}),
        "locks": _lock_sig(state.get("locks")),
        "failed": {key: set(value) for key, value in (state.get("failed") or {}).items() if value},
        "settled": set(state.get("settled") or ()),
    }


def _differ(model, helper):
    left, right = _snap(model), _snap(helper, helper=True)
    if left == right:
        return None
    parts = []
    for key in left:
        if left[key] != right[key]:
            parts.append(f"{key}: model {left[key]!r} helper {right[key]!r}")
    return "; ".join(parts)


def _line(phase, **fields):
    record = {"phase": phase}
    record.update(fields)
    return record


def _stay_rows(rows, rid, before, after):
    copied = []
    for row in rows:
        item = dict(row)
        if item["id"] == rid:
            item["value"] = after if before else before
        copied.append(item)
    # The call above is nonsense if before is False. Set explicitly.
    return copied


def _with_value(rows, rid, value):
    copied = []
    for row in rows:
        item = dict(row)
        if item["id"] == rid:
            item["value"] = value
        copied.append(item)
    return copied


def _drive_observe(test, pre, post, outcome):
    helper = _project(test, pre)
    judge = pre["judge"]
    if judge is None and pre["off_path"] is not None:
        start = pre["off_path"][0]
        checked = pre["seen"] if pre["seen"] is not None else pre["screen"]
        landing = None
        rebuild_ok = True
        if outcome == "rebuild_fails" or not test.get("rebuild_ok", True):
            rebuild_ok = False
        else:
            landing = R.replay_screen(test, pre)
            if landing is None:
                rebuild_ok = False
        return W.return_check(
            helper,
            _screen_rows(test, checked),
            first=False,
            rebuild_ok=rebuild_ok,
            rebuilt_rows=None if landing is None else _screen_rows(test, landing),
        ), _line("observe", return_check="decision")
    facts = {"judge_deadline_hit": True, "settle_outcome": "present"}
    if post.get("alert"):
        facts["alert"] = {"actions": post["alert"][0]}
        facts["rows"] = _screen_rows(test, post["screen"])
        return W.observe(helper, facts), _line("observe", trial_result="alert")
    frm = judge[3] if judge is not None else pre["screen"]
    changed = post["screen"] != frm
    kind = judge[0] if judge is not None else None
    rid = judge[2] if judge is not None else None
    expect = None
    if kind == "trial" and isinstance(judge[1], tuple) and type(judge[1][0]) is int:
        expect = _expect(test, judge[1][0])
    elif kind == "step":
        expect = "leave"
    if kind == "trial" and expect == "stay" and not changed:
        helper["act_rows"] = _with_value(helper.get("act_rows") or [], rid, "off")
        facts["rows"] = _with_value(_screen_rows(test, post["screen"]), rid, "on")
        facts["settle_outcome"] = "present"
    elif kind == "trial" and expect == "stay" and changed:
        facts["rows"] = _screen_rows(test, post["screen"])
        facts["settle_outcome"] = "departed"
    else:
        facts["rows"] = _screen_rows(test, post["screen"])
        facts["settle_outcome"] = "departed" if changed else "present"
    return W.observe(helper, facts), _line("observe", screen_changed=changed)


def _drive(test, pre, call, post, outcome):
    kind = call["call"]
    projected = _project(test, pre)
    helper_call = _project_call(test, pre, call)
    if kind == "observe":
        return _drive_observe(test, pre, post, outcome)
    if kind == "alert_ask":
        if pre["seen"] is None:
            ref = W.refusal(projected, {"call": "dismiss"})
            return projected if ref is None else W.apply_refusal(projected, {"call": "dismiss"}, ref), _line("refusal", cause=None if ref is None else ref[0])
        acted = W.do_act(projected, {"call": "alert_answer"})
        acted["answered"] = 1
        return acted, _line("act", helper="unplanned_screen")
    if kind == "ask":
        why = R.g_ask(test, pre, call)
        got = W.ask_refusal(projected)
        if (why is None) != (got is None) or (why is not None and (got is None or got[0] != why)):
            return None, _line("refusal", cause=None if got is None else got[0], expected=why)
        return projected, _line("ask", cause=None if got is None else got[0])
    if kind == "finalize":
        ref = R.refusal(test, pre, {"call": "finalize"})
        href = W.refusal(projected, {"call": "finalize"})
        if (ref is None) != (href is None) or (ref is not None and href is not None and (ref[0], ref[3]) != (href[0], href[3])):
            return None, _line("refusal", cause=None if href is None else href[0], expected=None if ref is None else ref[0])
        if ref is not None:
            return W.apply_refusal(projected, {"call": "finalize"}, href), _line("refusal", cause=ref[0], next=ref[3])
        model = R.finalize(test, pre)
        helper = W.evaluate_finalize(projected)
        same = _finalize_same(model, helper)
        if not same:
            return None, _line("finalize", model=model[0], helper=helper.get("outcome"))
        return helper.get("state") or projected, _line("finalize", outcome=model[0])
    if kind == "answer":
        # The call recovered for an answer edge is not an agent call. Handled by the replayer.
        return W.answer(projected, list(call["choice"])), _line("ask_answer")
    ref = R.refusal(test, pre, call)
    href = W.refusal(projected, helper_call)
    if (ref is None) != (href is None) or (ref is not None and href is not None and (ref[0], ref[3]) != (href[0], href[3])):
        return None, _line(
            "refusal",
            cause=None if href is None else href[0],
            next=None if href is None else href[3],
            expected=None if ref is None else (ref[0], ref[3]),
        )
    if ref is not None:
        return W.apply_refusal(projected, helper_call, href), _line("refusal", cause=ref[0], next=ref[3])
    return W.do_act(projected, helper_call), _line("act", call=kind)


def _finalize_same(model, helper) -> bool:
    if model[0] == "uncertain_step":
        got = {(item["prose_ref"], item["word"]) for item in helper.get("failing") or []}
        return helper.get("outcome") == "uncertain_step" and got == set(model[1])
    if model[0] == "review":
        want = {(k[0], k[1]) for k, _row in model[1] or ()}
        got = {(item["prose_ref"], item["word"]) for item in helper.get("deviations") or []}
        return helper.get("outcome") == "review" and got == want
    if model[0] == "sealed":
        return helper.get("outcome") == "sealed"
    return False


def _tag(call):
    return (
        call["call"]
        + ("" if "row" not in call else ":%s" % call["row"])
        + ("" if "key" not in call else "@%s" % call["key"][1])
        + ("" if call.get("conf", "hi") == "hi" else ":lo")
    )


def _recover(test, state, label, nxt):
    if label and label[0] == "answer":
        return {"call": "answer", "choice": label[1]}, None
    for call in E.agent_calls(test, state):
        for lbl, nxt_state in E.step_call(test, state, call):
            full = (_tag(call),) + lbl
            if full == label and R.key(nxt_state) == nxt:
                return call, nxt_state
    return None, None


def _path(parent, key):
    chain = []
    while parent.get(key):
        prev, label = parent[key]
        chain.append((prev, label, key))
        key = prev
    return list(reversed(chain))


def _depth(parent, key, memo):
    if key in memo:
        return memo[key]
    prev = parent.get(key)
    memo[key] = 0 if not prev else _depth(parent, prev[0], memo) + 1
    return memo[key]


def _keep(best, name, key, parent, memo):
    length = _depth(parent, key, memo)
    old = best.get(name)
    if old is None or length < old[0]:
        best[name] = (length, key)


def _targets(test, seen, edges, parent):
    best = {}
    memo = {}
    start = R.key(R.initial(test))
    memo[start] = 0
    for _src, lst in edges.items():
        for label, dst in lst:
            if len(label) >= 3 and label[1] == "refused":
                _keep(best, "refusal:" + str(label[2]), dst, parent, memo)
            elif len(label) >= 2 and label[1] == "refused":
                _keep(best, "refusal:" + str(label[2]), dst, parent, memo)
            elif label[0] == "answer" or (len(label) > 1 and label[0] != "answer" and "answer" in label):
                choice = label[1] if label[0] == "answer" else label[-1]
                if isinstance(choice, tuple):
                    for _key, (act, _row) in choice:
                        _keep(best, "answer:" + act, dst, parent, memo)
            if label[-1] in ("sealed",):
                _keep(best, "end:sealed", dst, parent, memo)
    for key, state in seen.items():
        if state.get("end"):
            _keep(best, "end:" + state["end"], key, parent, memo)
        if state.get("paused"):
            keys, cited, late = state["paused"]
            for word in keys:
                cause = R.cause_of(test, state, word, cited, late or word in state["late"])
                _keep(best, "ask:" + cause, key, parent, memo)
        if "uncertain_step" in state.get("log", ()):
            _keep(best, "end:uncertain_step", key, parent, memo)
    return best


def _alert_act(test, state, label, dst):
    """A prose step's act on a row inside an alert. The model's step_unnamed guard is a constant (it "only
    makes well-formed calls"), yet its agent may make this call; the helper refuses it step_unnamed, which
    Table R1 ranks first. So this call is outside what the model can be compared on."""
    call, _nxt = _recover(test, state, label, dst)
    return bool(call) and call.get("call") == "act" and call.get("row") in _inside_alert(test, state["seen"])


def _refusal_tails(test, seen, edges, parent):
    """One edge per refusal cause: the shallowest state where a call is refused with it, and that call.

    A refusal that changes no state ends where it started, so it lies on no shortest trace to any state.
    Its call is replayed as one more step after the trace to its state, in both modes."""
    found, memo = {}, {R.key(R.initial(test)): 0}
    for src, lst in edges.items():
        for label, dst in lst:
            if len(label) >= 3 and label[1] == "refused":
                found.setdefault(label[2], []).append((_depth(parent, src, memo), src, label, dst))
    tails = {}
    for cause, edges_of in found.items():
        for _depth_of, src, label, dst in sorted(edges_of, key=lambda edge: edge[0]):
            if not _alert_act(test, seen[src], label, dst):
                tails[cause] = (src, label, dst)
                break
    return tails


def _two_answer_tail(edges, parent):
    """The shallowest edge whose one ask is answered back for the device and wrong_tap for a word, or None.

    _targets keeps one trace per answer name, so no trace there answers two decisions. The order of these two
    matters (Table R5: back is applied first), so one such ask is replayed as a tail, in line mode."""
    memo, found = {}, []
    for src, lst in edges.items():
        for label, dst in lst:
            choice = label[1] if label[0] == "answer" else None
            if isinstance(choice, tuple) and {"back", "wrong_tap"} <= {act for _key, (act, _row) in choice}:
                found.append((_depth(parent, src, memo), src, label, dst))
    return min(found, key=lambda edge: edge[0])[1:] if found else None


def _replay(test, parent, seen, key, tail=()):
    lines = []
    trace = []
    state = R.initial(test)
    for prev, label, nxt in _path(parent, key) + list(tail):
        if R.key(state) != prev:
            return f"replay left the trace at {trace[-1] if trace else 'start'}", trace
        call, _found = _recover(test, state, label, nxt)
        if call is None:
            return f"no call matches {label!r}", trace
        for lbl, nxt_state in (E.step_call(test, state, call) if call["call"] != "answer" else []):
            if R.key(nxt_state) == nxt:
                post = nxt_state
                break
        else:
            if call["call"] == "answer":
                post = R.answer(test, state, call["choice"])
            else:
                return f"model did not reach the next state for {label!r}", trace
        outcome = None
        if "rebuild_fails" in label:
            outcome = "rebuild_fails"
        elif "ok" in label:
            outcome = "ok"
        helper, record = _drive(test, state, call, post, outcome)
        trace.append(label)
        lines.append(record)
        if helper is None:
            return f"helper disagreed on {record}", trace
        if call["call"] == "ask" and record.get("expected") is not None:
            return f"ask refusal {record}", trace
        if call["call"] == "finalize" and record.get("phase") == "finalize" and record.get("model") and record.get("helper") and record["model"] != record["helper"]:
            return f"finalize {record}", trace
        if record.get("phase") == "refusal" and record.get("expected") not in (None, record.get("cause"), (record.get("cause"), record.get("next"))):
            if "expected" in record and record.get("cause") != (record["expected"][0] if isinstance(record.get("expected"), tuple) else record.get("expected")):
                return f"refusal {record}", trace
        diff = _differ(post, helper)
        if diff:
            return diff, trace
        state = post
    return None, trace


# ---------------------------------------------------------------------------------------------
# Line mode (plan §1 and §4). The helper writes its own observe and refusal lines from synthetic page
# sources made from the abstract screens. Act, ask and answer lines carry the fields the helper adds.
# The state is rebuilt from the lines alone, through the helper's _walk_state and author_walk.fold, and
# compared with the model after every call.
# ---------------------------------------------------------------------------------------------

_ROW_TYPE = "XCUIElementTypeButton"
_SCREEN_W, _SCREEN_H = 400, 800


def _esc(text):
    return (str(text).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;"))


def _inside_alert(test, screen):
    """Rows of an alert screen that no other screen shows sit inside the alert."""
    alerts = test.get("alerts") or {}
    if screen not in alerts:
        return set()
    others = {rid for name, rows in test["screens"].items() if name not in alerts for rid, _w, _t in rows}
    return {rid for rid, _w, _t in test["screens"][screen] if rid not in others}


def _word_of(rid_words):
    words = sorted(rid_words)
    if len(words) != 1:
        raise ValueError("line mode needs one word per row")
    return words[0]


def _screen_xml(test, screen, values):
    """A page source whose rows match the abstract screen. A tappable row has a unique id. An untappable row
    has no unique rung: a hidden twin shares its id and label, and its box is the whole screen."""
    inside = _inside_alert(test, screen)
    outer, alert = [], []
    y = 40
    for rid, words, tap in test["screens"][screen]:
        word = _word_of(words)
        attrs = f'type="{_ROW_TYPE}" name="row-{_esc(rid)}" label="{_esc(word)}" value="{_esc(values.get(rid, ""))}"'
        if tap:
            elem = f'<{_ROW_TYPE} {attrs} x="20" y="{y}" width="200" height="40" visible="true"/>'
            y += 50
        else:
            box = f'x="0" y="0" width="{_SCREEN_W}" height="{_SCREEN_H}"'
            elem = f'<{_ROW_TYPE} {attrs} {box} visible="true"/><{_ROW_TYPE} {attrs} {box} visible="false"/>'
        (alert if rid in inside else outer).append(elem)
    body = "".join(outer)
    if inside:
        body += ('<XCUIElementTypeAlert type="XCUIElementTypeAlert" name="" label="" x="40" y="500" width="300" '
                 'height="200" visible="true">' + "".join(alert) + "</XCUIElementTypeAlert>")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="" label="" x="0" y="0" '
        f'width="{_SCREEN_W}" height="{_SCREEN_H}" visible="true">'
        f'<XCUIElementTypeWindow type="XCUIElementTypeWindow" x="0" y="0" width="{_SCREEN_W}" '
        f'height="{_SCREEN_H}" visible="true">{body}</XCUIElementTypeWindow></XCUIElementTypeApplication>'
    )


def _start_word_table(test):
    rows, position = [], 0
    for step in test["steps"]:
        n, targets, named = step["n"], [], []
        dont, conflict = set(step.get("dont") or ()), set(step.get("conflict") or ())
        for word in step.get("own") or ():
            named.append((word, "own"))
        for word in step.get("arrival") or ():
            named.append((word, "arrival"))
        for word in sorted(dont | conflict):
            if word not in [w for w, _r in named]:
                named.append((word, "own"))
        for word, role in named:
            targets.append({"word": word, "normalised": W._norm(word), "role": role, "position": position,
                            "dont_tap": word in dont and word not in conflict, "conflicting": word in conflict})
            position += 1
        rows.append({"prose_ref": str(n), "text": f"Step {n}", "targets": targets})
    expected = []
    for word in test.get("expected") or ():
        expected.append({"word": word, "normalised": W._norm(word), "role": "arrival", "position": position,
                         "dont_tap": False, "conflicting": False})
        position += 1
    rows.append({"prose_ref": "E", "text": "Expected", "targets": expected})
    return rows


def _row_key(test, rid):
    for rows in test["screens"].values():
        for r, words, _tap in rows:
            if r == rid:
                return (_ROW_TYPE, f"row-{rid}", _word_of(words), 0)
    raise KeyError(rid)


def _rid(value):
    """The model's row id of a helper row id (type, name, label, n) or identity (type, name, label)."""
    if isinstance(value, (list, tuple)) and len(value) in (3, 4) and isinstance(value[1], str) \
            and value[1].startswith("row-"):
        return value[1][len("row-"):]
    return ("unmapped", repr(value))


_APP_ID = "example.conformance.app"


def _memory_lines(test):
    """The model's memory as lines of the helper's store: a `locked` row is a kept record of an earlier
    sealed run, a `rejected` row a record of an earlier rejected one. The store is keyed by word."""
    lines = []
    for (_n, word), (kind, rid) in (test.get("memory") or {}).items():
        lines.append({
            "app_id": _APP_ID, "platform": "ios", "build": None, "word": W._norm(word),
            "row_identity": list(_row_key(test, rid)[:3]), "source": "trial", "confidence": 0.9, "from_memory": False,
            "run_id": "conformance-earlier", "seal_manifest_sha256": "0" * 64 if kind == "locked" else None,
            "status": "kept" if kind == "locked" else "rejected", "locked_at": "2026-12-10T12:00:00+00:00",
        })
    return lines


class _LineClock:
    def __init__(self):
        from datetime import datetime, timezone
        self._now = datetime(2026, 12, 11, 12, 0, 0, tzinfo=timezone.utc)
        self._mono = 0.0

    def now(self):
        return self._now

    def monotonic(self):
        self._mono += 0.001
        return self._mono

    def sleep(self, seconds):
        self.advance(seconds)

    def advance(self, seconds):
        from datetime import timedelta
        self._now += timedelta(seconds=seconds)


class _LineTransport:
    def __init__(self):
        self.landing = None

    def fetch_source(self, _sid=None):
        return self.landing

    def screenshot(self, _sid=None):
        # A hand-built PNG header: the helper saves a capture of the landing screen after a rebuild.
        return b"\x89PNG\r\n\x1a\n" + (13).to_bytes(4, "big") + b"IHDR" + (390).to_bytes(4, "big") + (844).to_bytes(4, "big")


class _LineRun:
    def __init__(self, test, helper_module):
        import json
        import tempfile
        self.test = test
        self.M = helper_module
        self.tmp = tempfile.TemporaryDirectory(prefix="ldatm-conformance-")
        # The temporary folder is the run's subjects_root: the run folder's grandparent (spec section 2).
        self.run = Path(self.tmp.name) / "runs" / "run"
        self.run.mkdir(parents=True)
        self.clock = _LineClock()
        self.transport = _LineTransport()
        self.values = {}
        self.asks = 0
        (self.run / "intake.json").write_text(json.dumps({
            "run_id": "conformance", "target": {"platform": "ios", "build": {"bundle_id": _APP_ID}},
        }) + "\n", encoding="utf-8")
        for line in _memory_lines(test):
            refused = MEM.append(Path(self.tmp.name), line)
            if refused:
                raise ValueError(f"conformance memory line: {refused}")
        prose = "Conformance prose.\n"
        (self.run / "author-start-prose.txt").write_text(prose, encoding="utf-8")
        (self.run / "author-start.json").write_text(json.dumps({
            "prose_path": "conformance", "prose_sha256": "0" * 64, "written_at": "2026-12-11T12:00:00Z",
            "word_table": _start_word_table(test),
        }) + "\n", encoding="utf-8")
        (self.run / "author-session.json").write_text(json.dumps({"session_id": "conformance"}), encoding="utf-8")

    def close(self):
        self.tmp.cleanup()

    def lines(self):
        return self.M._read_jsonl(self.run / "author-steps.jsonl")

    def append(self, record):
        self.M._append_jsonl(self.run / "author-steps.jsonl", record)

    def state(self):
        # No memory is handed in: the helper reads it from its own observe line, which read the store.
        return self.M._walk_state(self.run, self.lines())

    def stamp(self):
        return self.M._stamp(self.clock.now())

    def candidate_id(self, rid):
        if rid is None:
            return None
        observe = self.M._act_observe(self.lines())
        for cand in (observe or {}).get("candidates") or []:
            if cand.get("node_id") == f"row-{rid}":
                return cand.get("candidate_id")
        return None


def _quiet(fn, *args, **kwargs):
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args, **kwargs)


def _line_observe(lr, pre, outcome):
    test, M = lr.test, lr.M
    xml = _screen_xml(test, pre["screen"], lr.values)

    def rebuild(_run_dir, _rows, transport, _clock, _run_script):
        if not test.get("rebuild_ok", True):
            return "not_started", "conformance: the rebuild cannot run"
        if outcome == "rebuild_fails":
            return "replay: conformance", None
        landing = R.replay_screen(test, pre)
        if landing is None:
            return "replay: conformance", None
        transport.landing = _screen_xml(test, landing, lr.values)
        return None, "skipped"

    saved = M._rebuild, M.enforce_breaker
    M._rebuild, M.enforce_breaker = rebuild, (lambda *_a, **_k: None)
    try:
        code = _quiet(M.run_observe, lr.run, len(lr.lines()) + 1, xml_text=xml, clock=lr.clock, transport=lr.transport)
    finally:
        M._rebuild, M.enforce_breaker = saved
    return None if code == 0 else f"observe exited {code}"


def _helper_act(test, pre, call):
    kind = call["call"]
    screen = pre["seen"] if pre["seen"] is not None else pre["screen"]
    if kind == "act":
        return {"call": "act", "prose_ref": call["n"], "row": call["row"], "gesture": "tap",
                "expect": R.step(test, call["n"])["expect"],
                "confidence": 0.59 if call.get("conf") == "lo" else 0.9, "reason": "conformance"}
    if kind == "probe":
        return {"call": "act", "helper": "probe", "probe_for": tuple(call["key"]), "row": call["row"],
                "gesture": "tap", "confidence": 0.59 if call.get("conf") == "lo" else 0.9}
    if kind == "return":
        return {"call": "act", "helper": "return", "row": (test.get("back_row") or {}).get(screen), "gesture": "tap"}
    if kind == "dismiss":
        return {"call": "act", "helper": "dismiss", "row": (test.get("dismiss_row") or {}).get(screen), "gesture": "tap"}
    raise ValueError(kind)


def _line_act(lr, pre, post, call, deadline_s=0):
    """One act through the helper's refusal check. A refused act appends the helper's refusal line; an act
    that passes appends the act line with the walk fields the helper returns. Device facts come from the model.

    deadline_s is 0 so the act's first observe judges it, as the model does; the pending-leave case names 15."""
    test, M = lr.test, lr.M
    hcall = _helper_act(test, pre, call)
    rid = hcall.get("row")
    agent = dict(hcall)
    agent["row"] = lr.candidate_id(rid)
    rows = lr.lines()
    refused, fields = _quiet(M._walk_engage, lr.run, len(rows) + 1, agent, rows, lr.clock)
    if refused is not None:
        return None
    frm = pre["seen"]
    to = post["screen"]
    if call["call"] == "act" and R.step(test, call["n"])["expect"] == "stay" and to == frm and rid is not None:
        lr.values[rid] = "on" if lr.values.get(rid, "") == "" else ""
    record = {
        "phase": "act", "step_index": len(rows) + 1, "started_at": lr.stamp(), "gesture": "tap",
        "candidate_id": agent["row"], "authored_rung": "id", "committed": True,
        "settle_outcome": "present" if rid is not None and R.on_screen(test, to, rid) else "departed",
        "min_polls": 1, "deadline_s": deadline_s,
    }
    for name in ("prose_ref", "helper", "expect", "confidence", "reason"):
        if hcall.get(name) is not None:
            record[name] = hcall[name]
    if hcall.get("probe_for") is not None:
        record["probe_for"] = list(hcall["probe_for"])
        record["probe"] = True
    record.update(fields or {})
    lr.append(record)
    return None


def _decision(key):
    if key == "device":
        return {"prose_ref": None, "phrase": None, "cause": "device_off_path"}
    return {"prose_ref": key[0], "phrase": key[1]}


def _line_ask(lr, pre, call):
    why = R.g_ask(lr.test, pre, call)
    got = W.ask_refusal(lr.state())
    if (why is None) != (got is None) or (why is not None and got[0] != why):
        return f"ask refusal: model {why!r} helper {got!r}"
    if why is None:
        lr.asks += 1
        observe = lr.M._act_observe(lr.lines())
        lr.append({"phase": "ask", "form": "decision", "ask_id": f"ask-{lr.asks}", "started_at": lr.stamp(),
                   "observe_path": (observe or {}).get("page_source_path"),
                   "decisions": [_decision(key) for key in call["keys"]]})
    return None


def _line_answer(lr, call):
    choice = []
    for key, (act, row) in call["choice"]:
        choice.append((key, (act, None if row is None else _row_key(lr.test, row))))
    rows = lr.lines()
    record = lr.M._answer_record(lr.run, rows, f"ask-{lr.asks}", tuple(choice))
    record.setdefault("answered_at", lr.stamp())
    lr.append(record)
    if any(act == "back" for _key, (act, _row) in choice):
        # The model's back is an honest person's: the device is on the detour's start, so the resume check passes.
        lr.append({"phase": "resume", "result": "matched", "resumed_at": lr.stamp(), "return_check": "passed"})
    return None


def _line_alert_ask(lr, pre):
    if pre["seen"] is None:
        rows = lr.lines()
        _quiet(lr.M._walk_engage, lr.run, len(rows) + 1, {"call": "act", "helper": "dismiss", "row": None}, rows, lr.clock)
        return None
    lr.asks += 1
    ask_id = f"ask-{lr.asks}"
    lr.append({"phase": "ask", "form": "signed", "ask_id": ask_id, "started_at": lr.stamp()})
    lr.append({"phase": "ask_answer", "ask_id": ask_id, "choice": "A", "answered_at": lr.stamp()})
    lr.append({"phase": "act", "step_index": len(lr.lines()) + 1, "started_at": lr.stamp(), "gesture": "tap",
               "candidate_id": None, "committed": True, "helper": "unplanned_screen", "settle_outcome": "departed"})
    return None


def _line_finalize(lr, pre):
    model_ref = R.refusal(lr.test, pre, {"call": "finalize"})
    verdict = W.evaluate_finalize(lr.state())
    if model_ref is not None:
        if verdict.get("outcome") != "refused" or (verdict.get("cause"), verdict.get("next")) != (model_ref[0], model_ref[3]):
            return f"finalize: model refused {model_ref[0]} helper {verdict.get('outcome')} {verdict.get('cause')}"
        return None
    model = R.finalize(lr.test, pre)
    if not _finalize_same(model, verdict):
        return f"finalize: model {model[0]} {model[1]!r} helper {verdict.get('outcome')} {verdict.get('failing')!r}"
    if verdict.get("outcome") == "uncertain_step":
        _quiet(lr.M._walk_finalize, lr.run, lr.lines(), lr.clock)
    return None


def _model_refusal(label):
    if len(label) >= 3 and label[1] == "refused":
        return (label[2], label[3] if len(label) > 3 else None)
    return None


def _line_refusal_seen(lr, before):
    rows = lr.lines()[before:]
    for row in rows:
        if row.get("phase") == "refusal":
            return (row.get("cause"), row.get("next"))
    return None


def _mapped_key(key):
    return key


def _line_snap(st, *, model):
    """The state both sides keep, in the model's row ids."""
    def rows_of(value):
        return frozenset(value) if model else frozenset(_rid(item) for item in value)

    locks = {}
    for key, value in (st.get("locks") or {}).items():
        if value[0] == "shown":
            row = tuple(sorted(value[1])) if model else tuple(sorted(_rid(item) for item in value[1]))
        else:
            row = value[1] if model else _rid(value[1])
        locks[key] = (value[0], row, len(value) > 2)
    off = st.get("off_path")
    acts = []
    for act in st.get("acts") or ():
        if act[0] == "act" and not act[5]:
            acts.append((act[1], act[2] if model else _rid(act[2])))
    last = {n: entry[1] for n, entry in (st.get("last_leave") or {}).items()}
    return {
        "seen": st.get("seen") is not None,
        "judge": st.get("judge") is not None,
        "off_path": None if off is None else (bool(off[1]), off[2]),
        "arrival_pending": set(st.get("arrival_pending") or ()),
        "due": dict(st.get("due") or {}),
        "locks": locks,
        "failed": {key: rows_of(value) for key, value in (st.get("failed") or {}).items() if value},
        "settled": set(st.get("settled") or ()),
        "probes": {key: value for key, value in (st.get("probes") or {}).items() if value},
        "extra": {key: value for key, value in (st.get("extra") or {}).items() if value},
        "notes": set(st.get("notes") or ()),
        "low": set(st.get("low") or ()),
        "answer_failed": set(st.get("answer_failed") or ()),
        "acts": acts,
        "last_leave": last,
        "answered": bool(st.get("answered")),
        "r2": bool(st.get("r2")),
        "stopped": st.get("end") == "stopped",
    }


def _line_differ(model, helper):
    left, right = _line_snap(model, model=True), _line_snap(helper, model=False)
    parts = [f"{key}: model {left[key]!r} helper {right[key]!r}" for key in left if left[key] != right[key]]
    return "; ".join(parts) or None


PENDING_DEADLINE_S = 15


def _pending_leave_key(test, seen, parent):
    """The nearest state that waits on a leave trial whose tap left the screen as it was, or None."""
    best, memo = {}, {}
    for key, state in seen.items():
        judge = state.get("judge")
        prev = parent.get(key)
        if (
            judge is not None and judge[0] == "trial" and isinstance(judge[1], tuple) and type(judge[1][0]) is int
            and _expect(test, judge[1][0]) == "leave" and state["screen"] == judge[3] and not state.get("alert")
            and prev and prev[1][0].startswith("act") and not (len(prev[1]) > 1 and prev[1][1] == "refused")
        ):
            _keep(best, "pending", key, parent, memo)
    return best["pending"][1] if best else None


def _pending_leave_tail(lr, test, state, call):
    """AC-AS2.14 over written lines (second review, item 1). The model judges a trial at its observe. The
    helper may be asked to observe before the act's deadline, with nothing to read again: that observe
    judges nothing, the trial stays open, and the next act is refused judge_pending. The observe at the
    deadline then leaves the helper where the model's observe leaves the model."""
    message = _line_observe(lr, state, None)
    if message:
        return message
    early = lr.lines()[-1]
    if early.get("trial_result") is not None or early.get("act_line") is not None or early.get("judge_deadline_hit"):
        return f"pending leave: the observe before the deadline judged: {early.get('trial_result')!r}"
    want = dict(_line_snap(state, model=True), seen=True)
    got = _line_snap(lr.state(), model=False)
    parts = [f"{key}: model {want[key]!r} helper {got[key]!r}" for key in want if want[key] != got[key]]
    if parts:
        return "pending leave, before the deadline: " + "; ".join(parts)
    before = len(lr.lines())
    _line_act(lr, dict(state, seen=state["screen"]), state, call, deadline_s=PENDING_DEADLINE_S)
    refused = _line_refusal_seen(lr, before)
    if refused is None or refused[0] != "judge_pending":
        return f"pending leave: an act before the judging observe was not refused judge_pending: {refused!r}"
    lr.clock.advance(PENDING_DEADLINE_S)
    post = R.observe(test, state)
    message = _line_observe(lr, state, None)
    if message:
        return message
    late = lr.lines()[-1]
    if late.get("judge_deadline_hit") is not True or late.get("trial_result") != "failed":
        return f"pending leave: the observe at the deadline did not fail the trial: {late.get('trial_result')!r}"
    diff = _line_differ(post, lr.state())
    return None if not diff else "pending leave, at the deadline: " + diff


def _replay_lines(test, parent, key, helper_module, pending_leave=False, tail=()):
    trace = []
    state = R.initial(test)
    lr = _LineRun(test, helper_module)
    try:
        path = _path(parent, key) + list(tail)
        for index, (prev, label, nxt) in enumerate(path):
            if R.key(state) != prev:
                return f"replay left the trace at {trace[-1] if trace else 'start'}", trace
            call, _found = _recover(test, state, label, nxt)
            if call is None:
                return f"no call matches {label!r}", trace
            if call["call"] == "answer":
                post = R.answer(test, state, call["choice"])
            else:
                for _lbl, nxt_state in E.step_call(test, state, call):
                    if R.key(nxt_state) == nxt:
                        post = nxt_state
                        break
                else:
                    return f"model did not reach the next state for {label!r}", trace
            trace.append(label)
            outcome = "rebuild_fails" if "rebuild_fails" in label else None
            before = len(lr.lines())
            kind = call["call"]
            if kind == "observe":
                message = _line_observe(lr, state, outcome)
            elif kind in ("act", "probe", "return", "dismiss"):
                last = pending_leave and index == len(path) - 1
                message = _line_act(lr, state, post, call, deadline_s=PENDING_DEADLINE_S if last else 0)
            elif kind == "ask":
                message = _line_ask(lr, state, call)
            elif kind == "answer":
                message = _line_answer(lr, call)
            elif kind == "alert_ask":
                message = _line_alert_ask(lr, state)
            elif kind == "finalize":
                message = _line_finalize(lr, state)
            else:
                message = f"no line driver for {kind}"
            if message:
                return message, trace
            if kind in ("act", "probe", "return", "dismiss"):
                want = _model_refusal(label)
                got = _line_refusal_seen(lr, before)
                if want != got:
                    return f"refusal: model {want!r} helper {got!r}", trace
            if kind == "finalize" and post.get("end"):
                return None, trace
            diff = _line_differ(post, lr.state())
            if diff:
                return diff, trace
            state = post
        if pending_leave:
            trace.append(("observe before the deadline", "act", "observe at the deadline"))
            return _pending_leave_tail(lr, test, state, call), trace
        return None, trace
    finally:
        lr.close()


PENDING_LEAVE_RUNS: list[str] = []
TWO_ANSWER_RUNS: list[str] = []


def check_test_lines(test) -> int:
    import author_observe_act as M
    shared = _same_screens(test)
    if shared:
        print(f"{test['name']}: {shared}")
        return 1
    seen, edges, parent, _causes, _ask_causes, issues = E.explore(test)
    if any(item[0] == "bound" for item in issues):
        print(f"{test['name']}: state bound hit")
        return 1
    for _name, (_length, key) in _targets(test, seen, edges, parent).items():
        message, trace = _replay_lines(test, parent, key, M)
        if message:
            return _fail(test["name"] + " (lines)", message, trace)
    for cause, (src, label, dst) in _refusal_tails(test, seen, edges, parent).items():
        message, trace = _replay_lines(test, parent, src, M, tail=[(src, label, dst)])
        if message:
            return _fail(test["name"] + f" (lines, the call refused {cause})", message, trace)
    two = _two_answer_tail(edges, parent)
    if two is not None:
        TWO_ANSWER_RUNS.append(test["name"])
        message, trace = _replay_lines(test, parent, two[0], M, tail=[two])
        if message:
            return _fail(test["name"] + " (lines, back and wrong_tap in one answer)", message, trace)
    pending = _pending_leave_key(test, seen, parent)
    if pending is not None:
        PENDING_LEAVE_RUNS.append(test["name"])
        message, trace = _replay_lines(test, parent, pending, M, pending_leave=True)
        if message:
            return _fail(test["name"] + " (lines, pending leave)", message, trace)
    return 0


def _fail(test_name, message, trace) -> int:
    print(f"{test_name}: {message}")
    print("trace:")
    for step in trace:
        print("   ", step)
    return 1


def check_test(test) -> int:
    shared = _same_screens(test)
    if shared:
        print(f"{test['name']}: {shared}")
        return 1
    seen, edges, parent, _causes, _ask_causes, issues = E.explore(test)
    if any(item[0] == "bound" for item in issues):
        print(f"{test['name']}: state bound hit")
        return 1
    for _name, (_length, key) in _targets(test, seen, edges, parent).items():
        message, trace = _replay(test, parent, seen, key)
        if message:
            return _fail(test["name"], message, trace)
    for cause, (src, label, dst) in _refusal_tails(test, seen, edges, parent).items():
        message, trace = _replay(test, parent, seen, src, tail=[(src, label, dst)])
        if message:
            return _fail(test["name"] + f" (the call refused {cause})", message, trace)
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    mode = "both"
    for flag in [item for item in argv if item.startswith("--mode=")]:
        mode = flag.split("=", 1)[1]
        argv.remove(flag)
    if mode not in ("states", "lines", "both"):
        print("--mode is states, lines or both")
        return 1
    started = time.perf_counter()
    order = _check_tables()
    if order:
        print(order)
        print("trace:")
        print("   tables: the names, their order and the cells code reads")
        return 1
    chosen = [test for test in T.TESTS if not argv or test["name"] in argv]
    if argv and len(chosen) != len(argv):
        print("unknown test")
        return 1
    for test in chosen:
        if mode in ("states", "both"):
            code = check_test(test)
            if code != 0:
                return code
        if mode in ("lines", "both"):
            code = check_test_lines(test)
            if code != 0:
                return code
    if mode in ("lines", "both") and not argv and not PENDING_LEAVE_RUNS:
        print("no test reaches a leave trial whose tap left the screen as it was (the pending-leave case)")
        return 1
    if mode in ("lines", "both") and not argv and not TWO_ANSWER_RUNS:
        print("no test reaches an ask answered back and wrong_tap at once")
        return 1
    elapsed = time.perf_counter() - started
    print(f"conformance: {len(chosen)} tests ({mode}) in {elapsed:.1f}s; pending-leave case on {len(PENDING_LEAVE_RUNS)}, "
          f"back-and-wrong_tap case on {len(TWO_ANSWER_RUNS)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
