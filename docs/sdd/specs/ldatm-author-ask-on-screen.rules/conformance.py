#!/usr/bin/env python3
"""Check author_walk against the normative rules model, trace by trace.

Device facts (which screen a tap opens, whether a rebuild lands, a stay check)
come from the model. The helper decides. The first difference exits 1 and prints
that trace. Two abstract screens with the same rows are an error, not a comparison.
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

import author_walk as W  # noqa: E402
import explore as E  # noqa: E402
import rules as R  # noqa: E402
import tests as T  # noqa: E402


def _names(table):
    return [row[0] for row in table]


def _check_tables() -> str | None:
    pairs = (
        ("GUARDS", R.GUARDS, W.GUARDS),
        ("ASK_REFUSALS", R.ASK_REFUSALS, W.ASK_REFUSALS),
        ("LATCHES", R.LATCHES, W.LATCHES),
        ("CAUSES", R.CAUSES, W.CAUSES),
        ("ANSWERS", R.ANSWERS, W.ANSWERS),
    )
    for name, model, helper in pairs:
        if _names(model) != _names(helper):
            return f"{name} names differ\n  helper {_names(helper)}\n  model  {_names(model)}"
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
        prose = st["acts"][idx][1] if kind == "step" else (key[0] if isinstance(key, tuple) else None)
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
        return helper.get("outcome") == "review"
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


def _replay(test, parent, seen, key):
    lines = []
    trace = []
    state = R.initial(test)
    for prev, label, nxt in _path(parent, key):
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
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    started = time.perf_counter()
    order = _check_tables()
    if order:
        print(order)
        print("trace:")
        print("   table order")
        return 1
    chosen = [test for test in T.TESTS if not argv or test["name"] in argv]
    if argv and len(chosen) != len(argv):
        print("unknown test")
        return 1
    for test in chosen:
        code = check_test(test)
        if code != 0:
            return code
    elapsed = time.perf_counter() - started
    print(f"conformance: {len(chosen)} tests in {elapsed:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
