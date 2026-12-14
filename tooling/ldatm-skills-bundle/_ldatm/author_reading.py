#!/usr/bin/env python3
"""LDATm Author: the checks on a reading of a person's free-text answer (AC-FA1, AC-FA3, AC-FA4, AC-FA9.2).

A person answers an ask in their own words. The run's agent reads the answer and sends a reading. This
module checks the reading, never the person's words: every quote is the person's, every answer is one
the ask offers, and a picked row can be picked. It then says what the reading does: it binds at once,
it waits for one confirm click, or it asks the person back.

The module is pure. It reads no file, no device and no model, and it imports no sibling module. The
caller passes in what the walk offers each decision (author_walk.form_answers), the rows' flags and the
listed items. It reads an answer text for two things only (AC-FA1.6): whether a quote is in it, and
whether a quote names an item.

Subcommands:
  selftest  Offline checks with readings written by hand; no device, no model
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse

READ_TRIES = 2  # DR-FA1: readings the agent may send for one answer text
PROPOSALS_MAX = 5  # DR-FA2: proposals shown on one ask-back
# A screen text with fewer letters and digits than this, or made of digits only, names no item by its
# text. "OK" inside "ok, the second one" is a reply, and a number on a form always means a marker.
NAME_TEXT_MIN = 3

REASONS = ("reading_shape", "reading_quote", "reading_not_offered", "reading_row")
OUTCOMES = ("bound", "confirm", "ask_back", "refused")
# Table R5's answers, and the signed form's accept. A reading never sends typed: a pick of a row that is
# not a candidate is offered where the decision is offered typed (AC-FA1.2).
KNOWN_ANSWERS = ("pick", "typed", "note", "go_on", "wrong_tap", "back", "stop", "accept")
DECISION_ANSWERS = ("pick", "note", "go_on", "wrong_tap", "back", "stop")
SIGNED_ANSWERS = ("accept", "pick", "stop")
SIGNED_CHOICES = {"accept": "A", "pick": "B", "stop": "C"}
KEPT_KINDS = ("run_rule", "later_step", "tool_feedback", "other")
CONFIDENCE_WORDS = ("high", "medium", "low")
READING_KEYS = ("ask_id", "summary", "sure", "question", "answers", "kept", "proposals")

_SKIPPED_KINDS = ("application", "window", "scrollbar")
_CONTROL_KINDS = ("button", "textfield", "switch", "link", "slider", "stepper", "picker", "segmentedcontrol",
                  "checkbox", "radiobutton", "toggle", "menuitem", "tab")
_FOLDED_KINDS = ("text", "image")
_INSIDE_SLACK = 3.0
_SMALLEST_SIDE = 4.0


def fold_text(text) -> str:
    """DR-FA3: runs of white space become one space, and case is ignored."""
    return " ".join(text.split()).casefold() if isinstance(text, str) else ""


def quote_in(quote, texts) -> bool:
    """DR-FA3, AC-FA1.1: a quote is in the exchange when it is a substring of one answer text."""
    wanted = fold_text(quote)
    return wanted != "" and any(wanted in fold_text(text) for text in texts or ())


def _word_char(char: str) -> bool:
    return char.isalnum() or char == "_"


def _whole_at(haystack: str, start: int, needle: str) -> bool:
    """Does `needle`, found at `start`, stand as whole words: no letter or digit runs on across either end?"""
    end = start + len(needle)
    before = start > 0 and _word_char(haystack[start - 1]) and _word_char(needle[0])
    after = end < len(haystack) and _word_char(haystack[end]) and _word_char(needle[-1])
    return not before and not after


def _places(haystack: str, needle: str, lo: int = 0, hi: int | None = None) -> list[int]:
    """Where `needle` stands as whole words in `haystack`, inside [lo, hi)."""
    hi = len(haystack) if hi is None else hi
    found = []
    start = haystack.find(needle, lo) if needle else -1
    while start != -1 and start + len(needle) <= hi:
        if _whole_at(haystack, start, needle):
            found.append(start)
        start = haystack.find(needle, start + 1)
    return found


_NUMBER_JOINERS = ".,-/:"


def _number_at(haystack: str, number, lo: int, hi: int) -> bool:
    """A marker number names an item only where it stands alone as a number: not inside a longer number or
    a word ("12", "2nd", "v2"), and not joined to another number ("2.5", "1-2"). The number is looked for
    inside [lo, hi), and what stands next to it is read from the whole of `haystack`."""
    if type(number) is not int or number < 1:
        return False
    digits = str(number)
    start = haystack.find(digits, lo)
    while start != -1 and start + len(digits) <= hi:
        end = start + len(digits)
        before = haystack[start - 1] if start > 0 else ""
        after = haystack[end] if end < len(haystack) else ""
        joined_before = before in _NUMBER_JOINERS and before != "" and start > 1 and haystack[start - 2].isdigit()
        joined_after = after in _NUMBER_JOINERS and after != "" and end + 1 < len(haystack) and haystack[end + 1].isdigit()
        if not (before and _word_char(before)) and not (after and _word_char(after)) and not joined_before and not joined_after:
            return True
        start = haystack.find(digits, start + 1)
    return False


def item_texts(item) -> list[str]:
    """The folded screen texts an item shows: its own, and those of the labels that are part of it."""
    found = []
    for text in [item.get("text"), *(item.get("also") or [])] if isinstance(item, dict) else []:
        folded = fold_text(text)
        if folded and folded not in found:
            found.append(folded)
    return found


def _can_name(folded: str) -> bool:
    """A very short text, or one made of digits only, names no item by its text (NAME_TEXT_MIN)."""
    core = [char for char in folded if char.isalnum()]
    return len(core) >= NAME_TEXT_MIN and not all(char.isdigit() for char in core)


def _inside_longer(haystack: str, start: int, text: str, item, items) -> bool:
    """Does this place of `text` lie inside a place where another listed item's longer screen text stands?
    "Blog Posts" names the item "Blog Posts", not the item "Posts"."""
    end = start + len(text)
    for other in items or ():
        if other is item:
            continue
        for longer in item_texts(other):
            if len(longer) > len(text) and text in longer and \
                    any(at <= start and end <= at + len(longer) for at in _places(haystack, longer)):
                return True
    return False


def named_in(quote, text, item, items) -> bool:
    """DR-FA3, "named by the person": where the quote stands as whole words in the answer text `text`, it
    holds the item's marker number standing alone as a number, or its whole screen text standing as whole
    words. What stands next to the number or the text is read from the answer text, not from the quote, so a
    quote cut out of "2.5", or out of a longer item's text, names nothing. A text that two listed items share
    names neither, and a text found only inside another listed item's longer text does not name its own item.
    This is the one tie between the person's words and a row that code can see."""
    wanted, said = fold_text(quote), fold_text(text)
    if wanted == "" or not isinstance(item, dict):
        return False
    for start in _places(said, wanted):
        end = start + len(wanted)
        if _number_at(said, item.get("number"), start, end):
            return True
        for shown in item_texts(item):
            if not _can_name(shown) or any(other is not item and shown in item_texts(other) for other in items or ()):
                continue
            if any(not _inside_longer(said, at, shown, item, items) for at in _places(said, shown, start, end)):
                return True
    return False


def named(quote, item, items) -> bool:
    """`named_in` where the quote is the whole of what the person wrote."""
    return named_in(quote, quote, item, items)


# DR-FA6: how code reads an answer text on a confirm form as agreement. A text the lists miss gets one more
# confirm form, which is the safe side; no form ever asks for these words.
AGREE_WORDS = ("yes", "y", "ya", "yea", "yeah", "yep", "yup", "ok", "okay", "k", "sure", "correct", "alright", "fine", "good",
               "great", "perfect", "confirm", "confirmed", "agreed", "exactly")
AGREE_OPENERS = ("sounds good", "looks good", "looks alright", "looks right", "looks fine", "looks ok", "looks okay",
                 "thats right", "that is right", "thats correct", "that is correct", "thats it", "go ahead", "do it",
                 "do this", "do that")
REFUSE_WORDS = ("no", "n", "na", "nah", "nope", "not", "never", "wrong", "but", "other", "another", "instead", "neither",
                "none", "except", "cannot", "dont", "doesnt", "isnt", "wont", "cant")
_APOSTROPHES = "'\u2019"


def _plain_words(text) -> list[str]:
    """DR-FA6: the words of a text, with case ignored, punctuation dropped and an apostrophe closed up."""
    folded = fold_text(text)
    for mark in _APOSTROPHES:
        folded = folded.replace(mark, "")
    return "".join(char if _word_char(char) else " " for char in folded).split()


def agrees(text, decisions, shown) -> bool:
    """DR-FA6, "agreed in words": does this answer text, sent on a confirm form, agree with what the form showed?
    `shown` is that form's answers. Code decides this from the person's words alone (AC-IB2.3)."""
    if not isinstance(text, str) or "?" in text:
        return False
    folded = fold_text(text)
    if any(f"n{mark}t" in folded for mark in _APOSTROPHES):
        return False
    words = _plain_words(text)
    if not words or any(word in REFUSE_WORDS for word in words):
        return False
    if words[0] not in AGREE_WORDS and not any(words[:len(opener.split())] == opener.split() for opener in AGREE_OPENERS):
        return False
    rows = {item.get("row") for item in shown or () if isinstance(item, dict) and item.get("answer") == "pick"}
    for decision in decisions or ():
        items = decision.get("items") if isinstance(decision, dict) else None
        for item in items or ():
            if isinstance(item, dict) and item.get("candidate_id") not in rows and named_in(text, text, item, items):
                return False  # (4): the text names an item the form did not show as a pick
    return True


def _same_answers(answers, shown) -> bool:
    """AC-FA3.6: does the reading give every decision the same answer and the same row as the confirm form showed?"""
    def flat(entries):
        return sorted((item.get("position"), item.get("answer"), item.get("row")) for item in entries if isinstance(item, dict))
    return isinstance(shown, (list, tuple)) and len(shown) > 0 and all(isinstance(item, dict) for item in shown) \
        and flat(answers) == flat(shown)


def item_of(items, candidate_id):
    """The listed item a row belongs to: the item itself, or the button it is part of."""
    for item in items or ():
        if isinstance(item, dict) and (item.get("candidate_id") == candidate_id or candidate_id in (item.get("parts") or ())):
            return item
    return None


def _plain_kind(row) -> str:
    return str(row.get("kind") or "").replace(" ", "").casefold()


def _box(row):
    box = row.get("box")
    if isinstance(box, (list, tuple)) and len(box) == 4 and all(isinstance(value, (int, float)) for value in box):
        return tuple(float(value) for value in box)
    return None


def _inside(inner, outer) -> bool:
    return (inner[0] >= outer[0] - _INSIDE_SLACK and inner[1] >= outer[1] - _INSIDE_SLACK
            and inner[0] + inner[2] <= outer[0] + outer[2] + _INSIDE_SLACK
            and inner[1] + inner[3] <= outer[1] + outer[3] + _INSIDE_SLACK)


def _is_item(row, screen) -> bool:
    """DR-FA4, for a row that is not a candidate: a visible row inside the screen that has screen text or is
    a control, other than the application and window rows, scroll bars and single-letter keyboard keys."""
    kind, text = _plain_kind(row), (row.get("text") or "").strip()
    if kind in _SKIPPED_KINDS or "scroll bar" in text.casefold():
        return False
    box = _box(row)
    if box is None or box[2] < _SMALLEST_SIDE or box[3] < _SMALLEST_SIDE:
        return False
    if screen is not None and (box[0] + box[2] <= 0 or box[1] + box[3] <= 0 or box[0] >= screen[0] or box[1] >= screen[1]):
        return False
    if kind == "keyboardkey":
        return len(text) > 1
    return text != "" or kind in _CONTROL_KINDS


def _reading_order(rows: list[dict]) -> list[dict]:
    """Top to bottom, and left to right on one line. A row is on a line when its middle lies within the
    height of the line's first row. A row with no bounds comes last."""
    boxed = sorted((row for row in rows if _box(row) is not None), key=lambda row: (_box(row)[1], _box(row)[0]))
    lines: list[list[dict]] = []
    for row in boxed:
        box = _box(row)
        first = _box(lines[-1][0]) if lines else None
        if first is not None and first[1] <= box[1] + box[3] / 2 <= first[1] + first[3]:
            lines[-1].append(row)
        else:
            lines.append([row])
    ordered = [row for line in lines for row in sorted(line, key=lambda row: _box(row)[0])]
    return ordered + [row for row in rows if _box(row) is None]


def _ordinal(number: int) -> str:
    if 10 <= number % 100 <= 20:
        return f"{number}th"
    return f"{number}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th') }"


def listed_items(rows, candidate_ids, screen=None) -> list[dict]:
    """DR-FA4, AC-FA2.4: the items of one screen that a form lists and numbers.

    `rows` are the screen's visible rows, each with `candidate_id`, `text`, `kind` and `box` (x, y, width,
    height). `screen` is the screen's (width, height); without it the application row's box is used.
    Every candidate is listed. A text label or image whose box lies inside a button is part of that button:
    its id goes to the button's `parts`, and a label's text that the button does not show goes to `also`.
    One numbering per screen, in reading order."""
    rows = [row for row in rows or () if isinstance(row, dict) and isinstance(row.get("candidate_id"), str)]
    wanted = set(candidate_ids or ())
    if screen is None:
        app = next((_box(row) for row in rows if _plain_kind(row) == "application" and _box(row) is not None), None)
        screen = (app[2], app[3]) if app is not None else None
    shown = [row for row in rows if row["candidate_id"] in wanted or _is_item(row, screen)]
    buttons = [row for row in shown if _plain_kind(row) == "button" and _box(row) is not None]
    holder: dict = {}
    for row in rows:
        box = _box(row)
        if _plain_kind(row) not in _FOLDED_KINDS or box is None:
            continue
        around = [button for button in buttons if button is not row and _inside(box, _box(button))]
        if around:
            # The innermost button holds it.
            holder[row["candidate_id"]] = min(around, key=lambda button: _box(button)[2] * _box(button)[3])["candidate_id"]
    items = []
    for row in _reading_order([row for row in shown if row["candidate_id"] not in holder]):
        cid = row["candidate_id"]
        parts = [part["candidate_id"] for part in rows if holder.get(part["candidate_id"]) == cid]
        texts = []
        for text in [row.get("text"), *(part.get("text") for part in rows if part["candidate_id"] in parts and _plain_kind(part) == "text")]:
            if isinstance(text, str) and text.strip() and fold_text(text) not in [fold_text(known) for known in texts]:
                texts.append(text)
        items.append({"number": len(items) + 1, "candidate_id": cid, "text": texts[0] if texts else "", "kind": row.get("kind"),
                      "position_hint": None, "is_candidate": cid in wanted or any(part in wanted for part in parts),
                      "parts": parts, "also": texts[1:]})
    for item in items:
        same = [other for other in items if item["text"] and fold_text(other["text"]) == fold_text(item["text"])]
        if len(same) > 1:
            item["position_hint"] = f"{_ordinal(same.index(item) + 1)} of {len(same)}"
    return items


def _blank(value) -> bool:
    return not isinstance(value, str) or value.strip() == ""


def _shape_reason(decisions, reading, signed: bool) -> str | None:
    """AC-FA8.2, AC-FA1.2, AC-FA4.3: what is wrong with the reading's shape, or None."""
    if not isinstance(reading, dict):
        return "the reading is not an object"
    unknown = sorted(key for key in reading if key not in READING_KEYS)
    if unknown:
        return f"unknown field {unknown[0]}"
    if _blank(reading.get("summary")):
        return "summary"
    if type(reading.get("sure")) is not bool:
        return "sure"
    question = reading.get("question", "")
    if not isinstance(question, str) or (question != "" and question.strip() == "") or question.count("?") > 1:
        return "question"
    answers, kept, proposals = reading.get("answers"), reading.get("kept", []), reading.get("proposals", [])
    if not isinstance(answers, list) or not isinstance(kept, list) or not isinstance(proposals, list):
        return "answers, kept and proposals are lists"
    if proposals and question == "":
        return "proposals need a question"
    seen = set()
    for item in answers:
        if not isinstance(item, dict) or sorted(item) != ["answer", "decision", "quote", "row"]:
            return "an answer holds decision, answer, row and quote"
        at = item["decision"]
        if type(at) is not int or not 0 <= at < len(decisions):
            return "an answer names no decision of the ask"
        if at in seen:
            return "a decision has two answers"
        seen.add(at)
        if item["answer"] not in KNOWN_ANSWERS or not isinstance(item["quote"], str):
            return "answer"
        if (item["answer"] == "pick") != (isinstance(item["row"], str) and item["row"] != "") or \
                (item["answer"] != "pick" and item["row"] is not None):
            return "a pick names one row, and no other answer names a row"
    for item in kept:
        if not isinstance(item, dict) or sorted(item) != ["kind", "quote", "text"] or item["kind"] not in KEPT_KINDS \
                or _blank(item["text"]) or not isinstance(item["quote"], str):
            return "kept"
    if signed and len(decisions) != 1:
        return "the signed form holds one decision"
    return None


def _offers(decision: dict) -> set:
    return {(entry[0], entry[1]) for entry in decision.get("offered") or []
            if isinstance(entry, (list, tuple)) and len(entry) == 2}


def _row_reason(decision: dict, row, signed: bool) -> str | None:
    """AC-FA1.3: why this row cannot be picked for this decision, or None."""
    if signed:
        # AC-IB3.5 choice B: a row of the rendered list.
        return None if item_of(decision.get("items"), row) is not None else "row_unknown"
    flags = (decision.get("rows") or {}).get(row)
    if not isinstance(flags, dict):
        return "row_unknown"
    if flags.get("avoided"):
        return "row_avoided"
    if decision.get("own"):
        if not flags.get("tappable"):
            return "row_untappable"
        if flags.get("failed"):
            return "row_failed"
    return None


def _offered(decision: dict, item: dict, signed: bool) -> bool:
    """AC-FA1.2: is this answer one the ask offers this decision? What the decision is offered is the walk's
    own list (author_walk.form_answers), passed in. A pick of a row that is not a candidate is offered
    where typed is. A candidate the walk leaves out for a reason AC-FA1.3 names is the row check's to refuse."""
    answer, offers = item["answer"], _offers(decision)
    if answer not in (SIGNED_ANSWERS if signed else DECISION_ANSWERS):
        return False
    if answer != "pick":
        return (answer, None) in offers
    if signed:
        return ("pick", None) in offers
    row = item["row"]
    if ("pick", row) in offers:
        return True
    if not any(entry[0] in ("pick", "typed") for entry in offers):
        return False
    if row in (decision.get("candidates") or ()):
        return _row_reason(decision, row, signed) is not None
    return ("typed", None) in offers


def offered_summary(decisions, signed=False) -> list[dict]:
    """What the agent is told each decision offers when it reads an answer text (AC-FA5.3(a), AC-FA1.2). It
    is read from the decisions `check_reading` reads, so it says what `_offered` takes. `answers` are the
    answers by name, in the form's order. `pick` says which rows a pick may name: `any_item` where typed is
    offered, or on the signed form (any listed item, which the row check may still refuse); `candidates`
    where only the rows in `rows` are offered; None where the decision offers no pick."""
    names = SIGNED_ANSWERS if signed else DECISION_ANSWERS
    out = []
    for at, decision in enumerate(decisions or ()):
        listed = [(entry[0], entry[1]) for entry in (decision.get("offered") if isinstance(decision, dict) else None) or []
                  if isinstance(entry, (list, tuple)) and len(entry) == 2]
        rows = [row for answer, row in listed if answer == "pick" and isinstance(row, str)]
        any_item = (("pick", None) if signed else ("typed", None)) in listed
        answers = []
        for answer, _row in listed:
            name = "pick" if answer == "typed" else answer
            if name in names and name not in answers:
                answers.append(name)
        out.append({"decision": at, "answers": answers,
                    "pick": "any_item" if any_item else ("candidates" if rows else None), "rows": rows})
    return out


def check_reading(decisions, texts, reading, *, signed=False, refused=(), shown=None) -> dict:
    """Check one reading of the latest answer text and say what it does (AC-FA1, AC-FA3, AC-FA9.2).

    `decisions` is the ask's decisions in order. Each holds what the walk offers it (`offered`, as
    author_walk.form_answers gives it, with rows as candidate ids), whether its word is the step's own
    (`own`), its `candidates`, the flags of every row on its cited observe (`rows`: avoided, tappable,
    failed) and the listed `items` of that screen. `texts` are the exchange's answer texts in order, the
    latest one last. `signed` is the signed form: one decision, and the answers accept, pick and stop.
    `refused` holds the (decision, row) pairs the person refused in this exchange. `shown` is given only
    when the latest answer text was sent on a confirm form: that form's answers.

    The refusals come in this order: reading_shape, reading_quote, reading_not_offered, reading_row. A
    reading that passes is `ask_back` when it holds a question or leaves a decision open, `bound` when
    it is sure and every answer is a checked tap, `bound` and `agreed` when it is sure, is the reading the
    confirm form showed, and the person agreed in words (AC-FA3.6), and `confirm` otherwise."""
    decisions = [item if isinstance(item, dict) else {} for item in decisions or ()]
    result = {"outcome": "refused", "reason": None, "detail": None,
              "checks": {"shape": None, "quote": None, "offered": None, "row": None},
              "named": [], "answers": [], "kept": [], "open": [], "choice": None, "question": "", "summary": "",
              "agreed": False}

    def refuse(check: str, reason: str, detail: str) -> dict:
        result["checks"][check] = False
        result.update(reason=reason, detail=detail)
        return result

    detail = _shape_reason(decisions, reading, bool(signed))
    if detail:
        return refuse("shape", "reading_shape", detail)
    result["checks"]["shape"] = True
    answers, kept = reading["answers"], reading.get("kept", [])
    result.update(summary=reading["summary"], question=reading.get("question", "").strip())
    for item in [*answers, *kept]:
        if not quote_in(item["quote"], texts):
            return refuse("quote", "reading_quote", "a quote is not in the person's answer texts")
    result["checks"]["quote"] = True
    for item in answers:
        if not _offered(decisions[item["decision"]], item, bool(signed)):
            return refuse("offered", "reading_not_offered", f'{item["answer"]} is not offered to decision {item["decision"]}')
    result["checks"]["offered"] = True
    for item in answers:
        why = _row_reason(decisions[item["decision"]], item["row"], bool(signed)) if item["answer"] == "pick" else None
        if why:
            return refuse("row", "reading_row", f'{why}, decision {item["decision"]}')
    result["checks"]["row"] = True
    result["reason"] = None
    result["kept"] = [dict(item) for item in kept]
    ordered = sorted(answers, key=lambda item: item["decision"])
    # AC-FA3.2, "checked tap": a pick whose row the person named in the latest answer text, and did not refuse
    # in this exchange. A quote from an older text passed the quote check above, and names nothing.
    latest = texts[-1] if texts else ""
    barred = {(pair[0], pair[1]) for pair in refused or () if isinstance(pair, (list, tuple)) and len(pair) == 2}
    result["named"] = [
        ((item["decision"], item["row"]) not in barred
         and named_in(item["quote"], latest, item_of(decisions[item["decision"]].get("items"), item["row"]),
                      decisions[item["decision"]].get("items"))) if item["answer"] == "pick" else None
        for item in ordered]
    result["open"] = [at for at in range(len(decisions)) if at not in {item["decision"] for item in answers}]
    if result["question"]:
        result["outcome"] = "ask_back"  # AC-FA4.2
        return result
    if signed:
        # AC-FA9.2: accept is choice A, a pick choice B, stop choice C. No answer and no question is choice D,
        # as today: it binds nothing, and the agent must ask again.
        result["choice"] = SIGNED_CHOICES[ordered[0]["answer"]] if ordered else "D"
        if not ordered:
            result["outcome"] = "bound"
            return result
    elif result["open"]:
        result["outcome"] = "ask_back"  # AC-FA1.5: a decision left open binds nothing (AC-AS7.7(g))
        return result
    result["answers"] = [{"position": item["decision"], "answer": item["answer"], "row": item["row"]} for item in ordered]
    # AC-FA3.1 to AC-FA3.3: the agent's sure can only add a confirm; code decides whether one is needed.
    checked = all(flag is True for flag in result["named"])
    # AC-FA3.6: a text on a confirm form that code reads as agreement confirms the reading that form showed.
    # The agent's part is to send that reading again; code decides that the words agree (AC-IB2.3).
    result["agreed"] = (reading["sure"] is True and not checked and _same_answers(result["answers"], shown)
                        and agrees(latest, decisions, shown))
    result["outcome"] = "bound" if reading["sure"] is True and (checked or result["agreed"]) else "confirm"
    return result


def kept_proposals(proposals, decisions, refused=(), *, signed=False) -> tuple[list[dict], list[dict]]:
    """AC-FA4.1, DR-FA2: the proposals an ask-back shows, and the dropped ones with the reason for each.

    A proposal is `{decision, row, confidence, reason}`. Dropped: one that is no object (`shape`), names no
    decision of the ask (`decision`), no row (`no_row`) or several (`several_rows`), a confidence that is
    not high, medium or low (`confidence`), a row AC-FA1.3 would refuse (`row_unknown`, `row_avoided`,
    `row_untappable`, `row_failed`), the row the person refused in this exchange (`refused`), a row an
    earlier kept proposal names (`repeat`), and every proposal after the first PROPOSALS_MAX (`over_max`).
    `refused` holds (decision, row) pairs. The kept ones stay in the agent's order. On the signed form
    (`signed`) a row can be picked when it is on the rendered list (AC-FA9.2), as for a pick."""
    if not isinstance(proposals, list):
        return [], []
    decisions = [item if isinstance(item, dict) else {} for item in decisions or ()]
    barred = {(pair[0], pair[1]) for pair in refused or () if isinstance(pair, (list, tuple)) and len(pair) == 2}
    kept: list[dict] = []
    dropped: list[dict] = []
    for proposal in proposals:
        if not isinstance(proposal, dict):
            dropped.append({"proposal": proposal, "dropped": "shape"})
            continue
        at, row = proposal.get("decision"), proposal.get("row")
        if type(at) is not int or not 0 <= at < len(decisions):
            why = "decision"
        elif isinstance(row, (list, tuple)) and len(row) != 1:
            why = "several_rows" if row else "no_row"
        else:
            row = row[0] if isinstance(row, (list, tuple)) else row
            if not isinstance(row, str) or row == "":
                why = "no_row"
            elif proposal.get("confidence") not in CONFIDENCE_WORDS:
                why = "confidence"
            else:
                why = _row_reason(decisions[at], row, bool(signed))
                if why is None and (at, row) in barred:
                    why = "refused"
                if why is None and any((item["decision"], item["row"]) == (at, row) for item in kept):
                    why = "repeat"
                if why is None and len(kept) >= PROPOSALS_MAX:
                    why = "over_max"
        if why:
            dropped.append(dict(proposal, dropped=why))
        else:
            kept.append({"decision": at, "row": row, "confidence": proposal["confidence"],
                         "reason": proposal.get("reason") if isinstance(proposal.get("reason"), str) else ""})
    return kept, dropped


# ---------------------------------------------------------------------------------------------- selftest

_CASES: list[tuple[str, tuple[str, ...], object]] = []


def _case(name: str, *covers: str):
    def register(fn):
        _CASES.append((name, covers, fn))
        return fn
    return register


def _expect(condition: bool, msg: str) -> None:
    if not condition:
        raise AssertionError(msg)


def uncovered(reasons, outcomes, cases, produced) -> list[str]:
    """The meta-check (AC-FA1.7): every refusal reason and every outcome has a named case, and a run of that
    case got it from `check_reading`. `produced` holds, for each case's name, the tags its run produced, so
    a tag on a case whose body never reaches the reason or the outcome covers nothing."""
    covered = {tag for name, covers, _fn in cases for tag in covers if tag in produced.get(name, ())}
    return [f"reason:{reason}" for reason in reasons if f"reason:{reason}" not in covered] + \
           [f"outcome:{outcome}" for outcome in outcomes if f"outcome:{outcome}" not in covered]


def _row(cid: str, kind: str, text: str = "", box=(0, 0, 10, 10)) -> dict:
    return {"candidate_id": cid, "kind": kind, "text": text, "box": box}


_SCREEN = [
    _row("c0", "application", "Fixture", (0, 0, 390, 844)),
    _row("c1", "window", "", (0, 0, 390, 844)),
    _row("c2", "button", "Posts", (20, 100, 100, 40)),
    _row("c3", "text", "Posts", (30, 110, 60, 20)),  # the button's own label
    _row("c4", "image", "", (22, 105, 16, 16)),  # the button's own icon
    _row("c5", "button", "Go", (20, 200, 100, 40)),
    _row("c6", "button", "Go", (20, 300, 100, 40)),
    _row("c7", "other", "", (0, 400, 390, 40)),  # a candidate with no text
    _row("c8", "keyboard key", "q", (0, 700, 30, 40)),
    _row("c9", "keyboard key", "return", (300, 760, 80, 40)),
    _row("c10", "other", "Vertical scroll bar, 2 pages", (380, 100, 6, 600)),
    _row("c11", "text", "Media", (200, 100, 100, 40)),
    _row("c12", "button", "", (300, 20, 40, 40)),  # a control with no text
    _row("c13", "other", "", (0, 500, 390, 40)),  # no text, no control, no candidate
    _row("c14", "text", "Far", (600, 100, 100, 40)),  # outside the screen
]


@_case("FA20 the frame")
def _selftest_frame() -> None:
    import ast
    from pathlib import Path

    _expect(READ_TRIES == 2 and PROPOSALS_MAX == 5, "DR-FA1, DR-FA2: READ_TRIES is 2 and PROPOSALS_MAX is 5")
    tagged = {name: set(covers) for name, covers, _fn in _CASES}
    _expect(uncovered(REASONS, OUTCOMES, _CASES, tagged) == [], "the meta-check passes when every tagged case produced its tags")
    _expect(uncovered(REASONS + ("reading_new",), OUTCOMES, _CASES, tagged) == ["reason:reading_new"],
            "AC-FA1.7: a reason listed with no case makes the meta-check fail")
    _expect(uncovered(REASONS, OUTCOMES + ("held",), _CASES, tagged) == ["outcome:held"],
            "AC-FA1.7: an outcome listed with no case makes the meta-check fail")
    _expect(uncovered(REASONS, OUTCOMES, _CASES, dict(tagged, **{"FA23 reading_row": set()})) == ["reason:reading_row"]
            and uncovered(REASONS, OUTCOMES, _CASES, {}) == [f"reason:{reason}" for reason in REASONS] + [f"outcome:{outcome}" for outcome in OUTCOMES],
            "FA69, AC-FA1.7: a tag alone covers nothing: the case's run must have produced the reason or the outcome")
    here = Path(__file__).resolve()
    siblings = {path.stem for path in here.parent.glob("*.py")} - {here.stem}
    imported = set()
    for node in ast.walk(ast.parse(here.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    _expect(not (imported & siblings), f"the module imports no sibling module, got {sorted(imported & siblings)!r}")


@_case("FA21 listed items")
def _selftest_listed_items() -> None:
    items = listed_items(_SCREEN, ["c7"])
    posts = [item for item in items if "c2" in [item["candidate_id"], *item["parts"]] or item["text"] == "Posts"]
    _expect(len(posts) == 1 and posts[0]["candidate_id"] == "c2" and posts[0]["parts"] == ["c3", "c4"],
            f"DR-FA4: a button with a label inside gives one item, not two, got {posts!r}")
    ids = [item["candidate_id"] for item in items]
    _expect(ids == ["c12", "c2", "c11", "c5", "c6", "c7", "c9"], f"DR-FA4: the items in reading order, got {ids!r}")
    blank = next(item for item in items if item["candidate_id"] == "c7")
    _expect(blank["is_candidate"] is True and blank["text"] == "" and not any(item["is_candidate"] for item in items if item is not blank),
            "AC-FA2.4(b): a candidate with no text is listed, and only it is marked a candidate")
    _expect(not {"c0", "c1", "c8", "c10", "c13", "c14"} & set(ids),
            "DR-FA4: the application and window rows, a single-letter key, a scroll bar, a text-less row that is no "
            "control and a row outside the screen are not listed")
    _expect("c9" in ids and "c12" in ids, "DR-FA4: a longer key and a control with no text are listed")
    hints = {item["candidate_id"]: item["position_hint"] for item in items}
    _expect(hints["c5"] == "1st of 2" and hints["c6"] == "2nd of 2" and hints["c2"] is None and hints["c7"] is None,
            f"AC-FA2.4: two items with one text get position hints, and no other item does, got {hints!r}")
    _expect([item["number"] for item in items] == list(range(1, len(items) + 1)), "numbers run 1..N with no gap")
    forced = listed_items(_SCREEN, ["c3", "c13", "c14"])
    by_id = {item["candidate_id"]: item for item in forced}
    _expect(by_id["c2"]["is_candidate"] is True and by_id["c2"]["parts"] == ["c3", "c4"] and "c3" not in by_id
            and by_id["c13"]["is_candidate"] and by_id["c14"]["is_candidate"],
            "AC-FA2.4(a), (b): a candidate label is part of its button's item, which is then a candidate; a candidate "
            "that would not be listed is listed")
    icon = listed_items([_row("b", "button", "", (0, 0, 100, 40)), _row("t", "text", "Save draft", (10, 10, 60, 20)),
                         _row("s", "text", "now", (72, 10, 20, 20))], [])
    _expect(len(icon) == 1 and icon[0]["text"] == "Save draft" and icon[0]["also"] == ["now"] and icon[0]["kind"] == "button",
            f"a button with no text of its own takes its label's text, got {icon!r}")


def _item(number: int, text: str, cid: str | None = None, **over) -> dict:
    base = {"number": number, "candidate_id": cid or f"c{number}", "text": text, "kind": "button", "position_hint": None,
            "is_candidate": False, "parts": [], "also": []}
    base.update(over)
    return base


@_case("FA22 quotes and names")
def _selftest_names() -> None:
    items = [_item(1, "OK"), _item(2, "Posts"), _item(3, "Media"), _item(4, "12")]
    _expect(named("ok, the second one", items[0], items) is False,
            'DR-FA3: the quote "ok, the second one" does not name an item whose text is "OK"')
    _expect(named("2", items[1], items) is True and named("#2", items[1], items) and named("number 2, please", items[1], items),
            'DR-FA3: "2" names item 2')
    _expect(not named("step 12", items[0], items) and not named("step 12", items[1], items),
            'DR-FA3: "step 12" does not name item 1 or item 2')
    _expect(not named("2.5", items[1], items) and not named("2nd", items[1], items) and not named("v2", items[1], items)
            and not named("1-2", items[1], items),
            "DR-FA3: a number names an item only where it stands alone as a number")
    _expect(named("tap Posts", items[1], items) is True and named("the  POSTS button", items[1], items),
            'DR-FA3: "tap Posts" names the one item "Posts", with white space folded and case ignored')
    _expect(not named("the multimedia one", items[2], items) and named("the media one", items[2], items),
            "DR-FA3: a screen text names an item only as whole words")
    twins = [_item(1, "Posts"), _item(2, "Posts"), _item(3, "Media")]
    _expect(not named("tap Posts", twins[0], twins) and not named("tap Posts", twins[1], twins) and named("1", twins[0], twins),
            "DR-FA3: a text that two listed items share names neither; the marker number still names one")
    _expect(not named("12", items[3], items) and named("4", items[3], items),
            "a screen text made of digits names no item by its text: a number on a form means a marker")
    part = [_item(1, "Posts, tab 2 of 4", also=["Posts"]), _item(2, "Media")]
    _expect(named("tap Posts", part[0], part) and not named("", part[0], part) and not named(None, part[0], part),
            "a button is named by its own label's text too, and an empty quote names nothing")
    _expect(quote_in("", ["ok"]) is False and quote_in("   ", ["ok"]) is False, "AC-FA1.1: an empty quote is not in any text")
    _expect(quote_in("second one", ["the second", "one please"]) is False,
            "AC-FA1.1: a quote split across two answer texts is not in the exchange")
    _expect(quote_in("The   SECOND", ["ok, the second one"]) is True and quote_in("third", ["ok, the second one"]) is False,
            "DR-FA3: a quote is a substring of one answer text, with white space folded and case ignored")


_ITEMS = [
    _item(1, "Posts", "c2", is_candidate=True), _item(2, "Media", "c11"), _item(3, "Delete", "c20"),
    _item(4, "Save", "c21", is_candidate=True), _item(5, "Next", "c22", is_candidate=True), _item(6, "Help", "c23"),
]
_FLAGS = {
    "c2": {"avoided": False, "tappable": True, "failed": False},
    "c11": {"avoided": False, "tappable": True, "failed": False},
    "c20": {"avoided": True, "tappable": True, "failed": False},
    "c21": {"avoided": False, "tappable": False, "failed": False},
    "c22": {"avoided": False, "tappable": True, "failed": True},
    "c23": {"avoided": False, "tappable": True, "failed": False},
}


def _decision(**over) -> dict:
    base = {"offered": [["pick", "c2"], ["typed", None], ["note", None], ["stop", None]], "own": True,
            "candidates": ["c2", "c21", "c22"], "pick": "c2", "rows": _FLAGS, "items": _ITEMS}
    base.update(over)
    return base


def _answer(decision: int, answer: str, quote: str, row=None) -> dict:
    return {"decision": decision, "answer": answer, "row": row, "quote": quote}


def _reading(*answers, **over) -> dict:
    base = {"ask_id": "ask-0001", "summary": "You mean the Posts button.", "sure": True, "question": "",
            "answers": list(answers), "kept": [], "proposals": []}
    base.update(over)
    return base


_TEXT = ["the Posts button, number 1. Also never tap Delete in this run."]


def _refusal(decisions, texts, reading, **kw):
    result = check_reading(decisions, texts, reading, **kw)
    return result["outcome"], result["reason"]


@_case("FA23 reading_shape", "reason:reading_shape", "outcome:refused")
def _selftest_shape() -> None:
    one = [_decision()]
    good = _answer(0, "pick", "the Posts button", "c2")
    for label, reading in (
        ("an answer for a decision the ask does not hold", _reading(_answer(1, "pick", "the Posts button", "c2"))),
        ("two answers for one decision", _reading(good, _answer(0, "stop", "number 1"))),
        ("a question with two question marks", _reading(question="Which one? The top one?")),
        ("a question that is only white space", _reading(question="   ")),
        ("proposals with no question", _reading(proposals=[{"decision": 0, "row": "c11", "confidence": "low", "reason": "near"}])),
        ("an answer word that is no answer", _reading(_answer(0, "maybe", "the Posts button"))),
        ("a pick with no row", _reading(_answer(0, "pick", "the Posts button"))),
        ("a stop that names a row", _reading(_answer(0, "stop", "the Posts button", "c2"))),
        ("sure that is not a boolean", _reading(good, sure="yes")),
        ("no summary", _reading(good, summary=" ")),
        ("an unknown field", _reading(good, extra=1)),
        ("a kept word of an unknown kind", _reading(good, kept=[{"kind": "order", "text": "x", "quote": "number 1"}])),
        ("a reading that is no object", ["pick"]),
    ):
        _expect(_refusal(one, _TEXT, reading) == ("refused", "reading_shape"),
                f"AC-FA1.2, AC-FA4.3: {label} is refused reading_shape, got {_refusal(one, _TEXT, reading)!r}")
    result = check_reading(one, _TEXT, _reading(_answer(1, "pick", "the Posts button", "c2")))
    _expect(result["checks"] == {"shape": False, "quote": None, "offered": None, "row": None} and result["answers"] == [],
            f"a refused reading names the check that failed and binds nothing, got {result!r}")


@_case("FA23 reading_quote", "reason:reading_quote")
def _selftest_quote() -> None:
    one = [_decision()]
    for label, reading in (
        ("a quote not in the texts", _reading(_answer(0, "pick", "tap the Posts tab", "c2"))),
        ("an empty quote", _reading(_answer(0, "pick", "", "c2"))),
        ("a kept word's quote not in the texts",
         _reading(_answer(0, "pick", "the Posts button", "c2"),
                  kept=[{"kind": "run_rule", "text": "Never tap Delete.", "quote": "never ever tap Delete"}])),
    ):
        _expect(_refusal(one, _TEXT, reading) == ("refused", "reading_quote"),
                f"AC-FA1.1: {label} is refused reading_quote, got {_refusal(one, _TEXT, reading)!r}")
    both = _reading(_answer(0, "go_on", "not what I wrote"))
    _expect(_refusal(one, _TEXT, both) == ("refused", "reading_quote"),
            "the quote check comes before the offered check")


@_case("FA23 reading_not_offered", "reason:reading_not_offered")
def _selftest_not_offered() -> None:
    quote = "the Posts button"
    for label, decision, answer in (
        ("note when the word's note is used", _decision(offered=[["pick", "c2"], ["typed", None], ["stop", None]]),
         _answer(0, "note", quote)),
        ("go_on for a word with ask_due", _decision(), _answer(0, "go_on", quote)),
        ("typed, which a reading never sends", _decision(), _answer(0, "typed", quote)),
        ("accept on the decision form", _decision(), _answer(0, "accept", quote)),
        ("a pick for the device's decision", _decision(offered=[["back", None], ["stop", None]], candidates=[], own=False),
         _answer(0, "pick", quote, "c2")),
        ("a pick of a non-candidate row where typed is not offered", _decision(offered=[["pick", "c2"], ["stop", None]]),
         _answer(0, "pick", quote, "c23")),
    ):
        got = _refusal([decision], _TEXT, _reading(answer))
        _expect(got == ("refused", "reading_not_offered"), f"AC-FA1.2: {label} is refused reading_not_offered, got {got!r}")
    passed = check_reading([_decision()], _TEXT, _reading(_answer(0, "pick", quote, "c23")))
    _expect(passed["outcome"] == "confirm" and passed["reason"] is None and passed["answers"] == [{"position": 0, "answer": "pick", "row": "c23"}],
            f"AC-FA1.2: a pick of a non-candidate row where typed is offered passes, got {passed!r}")


@_case("FA82 what the agent is told each decision offers")
def _selftest_offered_summary() -> None:
    quote = "the Posts button"
    # The ask of AA60 attempt 7: an expected word with no candidate, after a failed probe.
    arrival = _decision(offered=[["typed", None], ["note", None], ["wrong_tap", None], ["stop", None]], own=False,
                        candidates=[], pick=None)
    told = offered_summary([arrival, _decision(), _decision(offered=[["back", None], ["stop", None]], candidates=[], own=False)])
    _expect(told == [
        {"decision": 0, "answers": ["pick", "note", "wrong_tap", "stop"], "pick": "any_item", "rows": []},
        {"decision": 1, "answers": ["pick", "note", "stop"], "pick": "any_item", "rows": ["c2"]},
        {"decision": 2, "answers": ["back", "stop"], "pick": None, "rows": []},
    ], f"FA82: the offered answers by name, with typed told as a pick of any listed item, got {told!r}")
    only = offered_summary([_decision(offered=[["go_on", None], ["pick", "c2"], ["stop", None]])])
    _expect(only == [{"decision": 0, "answers": ["go_on", "pick", "stop"], "pick": "candidates", "rows": ["c2"]}],
            f"FA82: with no typed, a pick is of the listed rows only, got {only!r}")
    signed = offered_summary([{"offered": [["accept", None], ["pick", None], ["stop", None]]}], signed=True)
    _expect(signed == [{"decision": 0, "answers": ["accept", "pick", "stop"], "pick": "any_item", "rows": []}],
            f"FA82: the signed form offers accept, a pick of a listed row, and stop, got {signed!r}")
    # What the agent is told is what the offered check takes: every answer told passes it, and no other does.
    for at, decision in enumerate([arrival, _decision()]):
        names = offered_summary([decision])[0]["answers"]
        for answer in DECISION_ANSWERS:
            got = _refusal([decision], _TEXT, _reading(_answer(0, answer, quote, "c23" if answer == "pick" else None)))
            _expect((got[1] != "reading_not_offered") == (answer in names),
                    f"FA82: decision {at}, {answer}: told {answer in names}, the check gave {got!r}")
    _expect(offered_summary(None) == [] and offered_summary(["x"]) == [{"decision": 0, "answers": [], "pick": None, "rows": []}],
            "FA82: a decision that is no object offers nothing")


@_case("FA23 reading_row", "reason:reading_row")
def _selftest_row() -> None:
    quote = "the Posts button"
    for label, row in (("a row not on the cited observe", "c99"), ("an avoided row", "c20"),
                       ("an untappable row for an own word", "c21"), ("a failed trial for an own word", "c22")):
        got = _refusal([_decision()], _TEXT, _reading(_answer(0, "pick", quote, row)))
        _expect(got == ("refused", "reading_row"), f"AC-FA1.3: a pick of {label} is refused reading_row, got {got!r}")
    arrival = _decision(own=False, offered=[["pick", "c21"], ["pick", "c22"], ["typed", None], ["stop", None]])
    for row in ("c21", "c22"):
        got = check_reading([arrival], _TEXT, _reading(_answer(0, "pick", quote, row)))
        _expect(got["outcome"] == "confirm", f"AC-FA1.3: for an arrival word an untappable or failed row can be picked, got {got!r}")
    order = _refusal([_decision(), _decision()], _TEXT,
                     _reading(_answer(0, "pick", quote, "c20"), _answer(1, "go_on", quote)))
    _expect(order == ("refused", "reading_not_offered"), f"the offered check comes before the row check, got {order!r}")


@_case("FA24 the outcome", "outcome:bound", "outcome:confirm", "outcome:ask_back")
def _selftest_outcome() -> None:
    named_pick = _answer(0, "pick", "the Posts button", "c2")
    unsure = check_reading([_decision()], _TEXT, _reading(named_pick, sure=False))
    _expect(unsure["outcome"] == "confirm" and unsure["named"] == [True],
            f"AC-FA3.1: a pick the person named, with sure false, gives confirm, not bound, got {unsure!r}")
    sure = check_reading([_decision()], _TEXT, _reading(named_pick))
    _expect(sure["outcome"] == "bound" and sure["named"] == [True] and sure["reason"] is None
            and sure["checks"] == {"shape": True, "quote": True, "offered": True, "row": True}
            and sure["answers"] == [{"position": 0, "answer": "pick", "row": "c2"}],
            f"AC-FA3.3: a named pick with sure true gives bound, got {sure!r}")
    by_number = check_reading([_decision()], _TEXT, _reading(_answer(0, "pick", "number 1", "c2")))
    _expect(by_number["outcome"] == "bound", "AC-FA3.3: a pick named by its marker number binds")
    wide = [_decision(offered=[["go_on", None], ["pick", "c2"], ["typed", None], ["note", None], ["wrong_tap", None],
                               ["back", None], ["stop", None]])]
    for answer in ("note", "go_on", "wrong_tap", "back", "stop"):
        got = check_reading(wide, _TEXT, _reading(_answer(0, answer, "the Posts button")))
        _expect(got["outcome"] == "confirm" and got["named"] == [None],
                f"AC-FA3.2: {answer} is not a checked tap and gives confirm, got {got!r}")
    by_place = check_reading([_decision()], ["the one at the top"], _reading(_answer(0, "pick", "the one at the top", "c2")))
    _expect(by_place["outcome"] == "confirm" and by_place["named"] == [False],
            f"AC-FA3.2: a pick by place gives confirm, got {by_place!r}")
    cut = check_reading([_decision()], ["I use WordPosts a lot"], _reading(_answer(0, "pick", "Posts", "c2")))
    _expect(cut["outcome"] == "confirm" and cut["named"] == [False],
            f"a quote cut out of the middle of a word names nothing, got {cut!r}")
    two = [_decision(), _decision()]
    mixed = check_reading(two, _TEXT, _reading(named_pick, _answer(1, "pick", "Also never tap Delete", "c11")))
    _expect(mixed["outcome"] == "confirm" and mixed["named"] == [True, False],
            f"AC-FA3.2: two decisions, one named and one not, give confirm, got {mixed!r}")
    both = check_reading(two, ["Posts for the first, Media for the second"],
                         _reading(_answer(1, "pick", "Media for the second", "c11"), _answer(0, "pick", "Posts for the first", "c2")))
    _expect(both["outcome"] == "bound" and [item["position"] for item in both["answers"]] == [0, 1],
            f"AC-FA3.3: every answer a checked tap binds, with the answers in the decisions' order, got {both!r}")
    left = check_reading(two, _TEXT, _reading(named_pick))
    _expect(left["outcome"] == "ask_back" and left["open"] == [1] and left["answers"] == [],
            f"AC-FA1.5: one decision left open gives ask_back and binds nothing, got {left!r}")
    asked = check_reading([_decision()], _TEXT, _reading(named_pick, question="Do you mean the top Posts button?"))
    _expect(asked["outcome"] == "ask_back" and asked["question"] == "Do you mean the top Posts button?",
            f"AC-FA4.2: a reading that holds a question gives ask_back, got {asked!r}")
    kept = [{"kind": "run_rule", "text": "Never tap Delete in this run.", "quote": "never tap Delete in this run"}]
    with_kept = check_reading([_decision()], _TEXT, _reading(named_pick, kept=kept))
    _expect(with_kept["outcome"] == "bound" and with_kept["kept"] == kept
            and check_reading([_decision()], _TEXT, _reading(named_pick, sure=False, kept=kept))["outcome"] == "confirm",
            f"AC-FA7.2: kept words change no outcome and are returned verbatim, got {with_kept!r}")


def _outcome(texts, row, quote, *, decision=None, **kw) -> tuple:
    got = check_reading([decision or _decision()], texts, _reading(_answer(0, "pick", quote, row)), **kw)
    return got["outcome"], got["named"], got["reason"]


@_case("FA63 a number stands alone in the person's text")
def _selftest_number_in_text() -> None:
    """DR-FA3: the marker number must stand alone where the person wrote it, not only inside the agent's quote."""
    cut = _outcome(["wait 2.5 seconds, then pick whatever is right"], "c11", "2")
    _expect(cut == ("confirm", [False], None), f'DR-FA3: "2" cut from "2.5" names nothing and gives confirm, got {cut!r}')
    for text, row, quote in (("items 1-2 look fine", "c2", "1"), ("at 1:30 it changed", "c2", "1"), ("about 2/3 of the way", "c11", "2"),
                             ("version 2,5 of it", "c11", "2")):
        got = _outcome([text], row, quote)
        _expect(got == ("confirm", [False], None), f"DR-FA3: {quote!r} cut from {text!r} names nothing, got {got!r}")
    for text, row, quote in (("number 2 please", "c11", "number 2"), ("pick number 2.", "c11", "2"), ("2", "c11", "2"),
                             ("2.5 seconds is long, but yes, number 2", "c11", "2"), ("the one marked 1, thanks", "c2", "1,")):
        got = _outcome([text], row, quote)
        _expect(got == ("bound", [True], None), f"DR-FA3: {quote!r} in {text!r} names its item, got {got!r}")


@_case("FA78 the latest answer text, and never a refused row")
def _selftest_latest_text() -> None:
    """Spec section 2, "Named by the person", "Refused row", "Checked tap": a row is named only by a quote from the
    latest answer text, and a row the person refused in this exchange is never a checked tap."""
    old = _outcome(["maybe number 1", "no, not that one"], "c2", "number 1")
    _expect(old == ("confirm", [False], None),
            f"a quote from an older answer text passes the quote check and names nothing, got {old!r}")
    kept = [{"kind": "run_rule", "text": "Never tap Delete.", "quote": "never tap Delete"}]
    older = check_reading([_decision()], ["never tap Delete", "the Posts button"],
                          _reading(_answer(0, "pick", "the Posts button", "c2"), kept=kept))
    _expect(older["outcome"] == "bound" and older["kept"] == kept,
            f"AC-FA1.1: a kept word may still quote an older answer text, got {older!r}")
    signed = [{"offered": [["accept", None], ["pick", None], ["stop", None]], "own": False, "candidates": [], "pick": None,
               "rows": {}, "items": _ITEMS}]
    form = check_reading(signed, ["maybe the Posts button", "no"], _reading(_answer(0, "pick", "the Posts button", "c2")), signed=True)
    _expect(form["outcome"] == "confirm" and form["choice"] == "B" and form["named"] == [False],
            f"AC-FA9.2: the signed form follows the same rule, got {form!r}")
    refused = _outcome(["maybe number 1", "not number 1"], "c2", "number 1", refused=[(0, "c2")])
    _expect(refused == ("confirm", [False], None), f"a pick of a refused row is never a checked tap, got {refused!r}")
    other = _outcome(["maybe number 1", "number 2 then"], "c11", "number 2", refused=[(0, "c2")])
    _expect(other == ("bound", [True], None), f"another item that the latest text names binds at once, got {other!r}")
    elsewhere = _outcome(["maybe number 1", "number 1 it is"], "c2", "number 1", refused=[(1, "c2")])
    _expect(elsewhere == ("bound", [True], None), f"a row refused for another decision is not refused here, got {elsewhere!r}")


@_case("FA80 agreement in words on a confirm form")
def _selftest_agreed() -> None:
    """Spec section 2, "Agreed in words"; AC-FA3.6; DR-FA6: an answer text on a confirm form that code reads as
    agreement confirms the reading that form showed, and no other text does."""
    decisions = [_decision()]
    shown = [{"position": 0, "answer": "pick", "row": "c2"}]
    for said in ("yes", "Yes.", "y", "yup", "ok", "Okay, do this", "sounds good to me", "looks alright", "that's right",
                 "yes, number 1", "yes please, the Posts button", "sure - go ahead"):
        _expect(agrees(said, decisions, shown) is True, f"DR-FA6: {said!r} agrees with a form that showed item 1")
    for said in ("no", "nah", "n", "not that one", "yes but the other one", "ok, number 2", "okay then, Media", "yes?",
                 "that isn't it", "yes, dont", "the lower one", "", "yesterday", "hm, yes", None):
        _expect(agrees(said, decisions, shown) is False, f"DR-FA6: {said!r} does not agree with a form that showed item 1")

    def got(said, row="c2", *, quote=None, form=shown, **over) -> tuple:
        refused = over.pop("refused", ())
        result = check_reading(decisions, ["the upper one", said], _reading(_answer(0, "pick", quote or said, row), **over),
                               refused=refused, shown=form)
        return result["outcome"], result["named"], result["agreed"]

    _expect(got("yes") == ("bound", [False], True),
            f'AC-FA3.6: "yes" on a confirm form binds the reading the form showed, got {got("yes")!r}')
    _expect(got("sounds good to me", refused=[(0, "c2")]) == ("bound", [False], True),
            "AC-FA3.6: agreement with the latest form binds, though an earlier form's pick of that row was refused")
    _expect(got("yes", sure=False) == ("confirm", [False], False), "AC-FA3.1: the agent's sure false still adds a confirm")
    _expect(got("yes", "c11") == ("confirm", [False], False),
            "AC-FA3.6: a reading that is not the one the form showed is not confirmed by a yes")
    _expect(got("yes", form=None) == ("confirm", [False], False),
            'AC-FA3.2: a "yes" on a form that is not a confirm form still waits for a confirm')
    _expect(got("no, not that one", quote="that one") == ("confirm", [False], False),
            "AC-FA3.6: a text that does not agree confirms nothing")
    _expect(got("ok, number 2", quote="ok") == ("confirm", [False], False),
            "DR-FA6 (4): a text that names another item confirms nothing")
    _expect(got("yes, number 1", quote="number 1") == ("bound", [True], False),
            "AC-FA3.3: a row the person names in a text that agrees is a checked tap, as before")
    signed = [{"offered": [["accept", None], ["pick", None], ["stop", None]], "own": False, "candidates": [], "pick": None,
               "rows": {}, "items": _ITEMS}]
    form = check_reading(signed, ["fine by me, I think", "yes"], _reading(_answer(0, "accept", "yes")), signed=True,
                         shown=[{"position": 0, "answer": "accept", "row": None}])
    _expect(form["outcome"] == "bound" and form["choice"] == "A" and form["agreed"] is True,
            f"AC-FA9.2: the signed form follows the same rule, got {form!r}")


@_case("FA79 a text inside a longer item's text")
def _selftest_longer_text() -> None:
    """DR-FA3: a screen text found only inside another listed item's longer screen text does not name its own item."""
    pair = [_item(1, "Posts"), _item(2, "Blog Posts"), _item(3, "Save"), _item(4, "Save draft", also=["Draft"])]
    flags = {f"c{n}": {"avoided": False, "tappable": True, "failed": False} for n in range(1, 5)}
    decision = _decision(items=pair, rows=flags, candidates=["c1", "c2", "c3", "c4"], pick="c1",
                         offered=[["pick", "c1"], ["pick", "c2"], ["pick", "c3"], ["pick", "c4"], ["stop", None]])
    short = _outcome(["tap Blog Posts"], "c1", "Blog Posts", decision=decision)
    _expect(short == ("confirm", [False], None), f'DR-FA3: "Blog Posts" does not name the item "Posts", got {short!r}')
    cut = _outcome(["tap Blog Posts"], "c1", "Posts", decision=decision)
    _expect(cut == ("confirm", [False], None), f'DR-FA3: "Posts" cut from "Blog Posts" does not name it either, got {cut!r}')
    for text, row, quote in (("tap Blog Posts", "c2", "Blog Posts"), ("tap Posts", "c1", "tap Posts"),
                             ("Posts, and then Blog Posts", "c1", "Posts, and then Blog Posts"),
                             ("Posts, and then Blog Posts", "c2", "Posts, and then Blog Posts"),
                             ("press Save", "c3", "Save"), ("press Save draft", "c4", "Save draft"), ("item 1", "c1", "item 1")):
        got = _outcome([text], row, quote, decision=decision)
        _expect(got == ("bound", [True], None), f"DR-FA3: {quote!r} in {text!r} names its item, got {got!r}")
    for text, row, quote in (("press Save draft", "c3", "Save draft"), ("press Save draft", "c3", "Save")):
        got = _outcome([text], row, quote, decision=decision)
        _expect(got == ("confirm", [False], None), f'DR-FA3: {quote!r} does not name "Save" inside "Save draft", got {got!r}')
    _expect(named("Blog Posts", pair[0], pair) is False and named("Blog Posts", pair[1], pair) is True
            and named("tap Posts", pair[0], pair) is True, "the same rule holds where the quote is read on its own")
    twins = [_item(1, "Posts"), _item(2, "Posts"), _item(3, "Blog Posts")]
    _expect(not named("tap Posts", twins[0], twins) and not named("tap Posts", twins[1], twins),
            "DR-FA3: a text that two listed items share still names neither")


@_case("FA25 kept proposals")
def _selftest_proposals() -> None:
    def proposal(row, decision=0, confidence="medium") -> dict:
        return {"decision": decision, "row": row, "confidence": confidence, "reason": "it sits under the title"}

    kept, dropped = kept_proposals([proposal("c20"), proposal("c2")], [_decision()])
    _expect([item["row"] for item in kept] == ["c2"] and len(dropped) == 1 and dropped[0]["row"] == "c20"
            and dropped[0]["dropped"] == "row_avoided",
            f"AC-FA4.1: a proposal on an avoided row is dropped with its reason, got {kept!r} {dropped!r}")
    listed = [proposal(None), proposal(["c2", "c11"]), proposal("c99"), proposal("c21"), proposal("c22"), proposal("c11"),
              proposal("c2"), proposal("c2"), proposal("c23", decision=4), proposal("c23", confidence="certain")]
    kept, dropped = kept_proposals(listed, [_decision()], refused=[(0, "c11")])
    reasons = [item["dropped"] for item in dropped]
    _expect([item["row"] for item in kept] == ["c2"]
            and reasons == ["no_row", "several_rows", "row_unknown", "row_untappable", "row_failed", "refused", "repeat",
                            "decision", "confidence"],
            f"AC-FA4.1: a missing row, several rows, an untappable or failed row for an own word, the refused row and a "
            f"repeat are each dropped, got {kept!r} {reasons!r}")
    rows = {f"c{n}": {"avoided": False, "tappable": True, "failed": False} for n in range(30, 37)}
    kept, dropped = kept_proposals([proposal(cid) for cid in rows], [_decision(rows=rows)])
    _expect([item["row"] for item in kept] == ["c30", "c31", "c32", "c33", "c34"]
            and [item["dropped"] for item in dropped] == ["over_max", "over_max"],
            f"DR-FA2: seven good proposals give the first five, in the agent's order, got {kept!r}")
    form = [{"offered": [["accept", None], ["pick", None], ["stop", None]], "own": False, "candidates": [], "pick": None,
             "rows": {}, "items": _ITEMS}]
    kept, dropped = kept_proposals([proposal("c2"), proposal("c20"), proposal("c77")], form, signed=True)
    _expect([item["row"] for item in kept] == ["c2", "c20"] and [item["dropped"] for item in dropped] == ["row_unknown"],
            f"FA64, AC-FA9.2: on the signed form a proposal is kept when its row is on the rendered list, got {kept!r} {dropped!r}")
    _expect(kept_proposals("c2", [_decision()]) == ([], []) and kept_proposals([proposal("c2"), "c11"], [_decision()])[1][0]["dropped"] == "shape",
            "proposals that are no list give none, and an entry that is no object is dropped")


@_case("F39 wrong types")
def _selftest_wrong_types() -> None:
    """AC-FA1.4, AC-FA8.2: a reading whose fields hold the wrong type is refused reading_shape, and a proposal
    with one is dropped. Neither ever raises, so a malformed reading costs one try and no more."""
    wrong = ([], {}, ["c2"], {"a": 1}, 5, -1, 0.5, True, None, "", "0")
    good = _answer(0, "pick", "the Posts button", "c2")
    kept = {"kind": "other", "text": "wait longer", "quote": "the Posts button"}
    for value in (*wrong, "c2", float("nan")):
        _expect(_refusal([_decision()], _TEXT, value) == ("refused", "reading_shape"), f"a reading that is {value!r} is refused")
    for signed in (False, True):
        for field in ("decision", "answer", "row", "quote"):
            for value in wrong:
                outcome = _refusal([_decision()], _TEXT, _reading(dict(good, **{field: value})), signed=signed)
                _expect(outcome[0] == "refused" and outcome[1] in REASONS, f"an answer whose {field} is {value!r} is refused, got {outcome!r}")
        for field in ("summary", "sure", "question", "answers", "kept", "proposals"):
            for value in wrong:
                outcome = _refusal([_decision()], _TEXT, dict(_reading(good, question="Which one?"), **{field: value}), signed=signed)
                # An entry of `proposals` that is no object is dropped on its own (AC-FA4.1), and the rest stand.
                fine = value in ([], "") or (field == "sure" and value is True) or (field in ("summary", "question") and value == "0") \
                    or (field == "proposals" and isinstance(value, list))
                _expect(outcome == ("refused", "reading_shape") or fine, f"a reading whose {field} is {value!r} is refused, got {outcome!r}")
        for field in ("kind", "text", "quote"):
            for value in wrong:
                outcome = _refusal([_decision()], _TEXT, _reading(good, kept=[dict(kept, **{field: value})]), signed=signed)
                _expect(outcome[0] == "refused" or (field == "text" and value == "0"), f"a kept note whose {field} is {value!r} is refused, got {outcome!r}")
    for field in ("decision", "row", "confidence"):
        for value in wrong:
            stays, dropped = kept_proposals([dict({"decision": 0, "row": "c2", "confidence": "low", "reason": ""}, **{field: value})], [_decision()])
            _expect((stays == [] and len(dropped) == 1) or (field == "row" and value == ["c2"]),
                    f"a proposal whose {field} is {value!r} is dropped, got {stays!r}")


@_case("FA26 the signed form")
def _selftest_signed() -> None:
    form = [{"offered": [["accept", None], ["pick", None], ["stop", None]], "own": False, "candidates": [], "pick": None,
             "rows": _FLAGS, "items": _ITEMS}]
    nothing = check_reading(form, ["I am not sure what this screen is"], _reading(summary="You are not sure."), signed=True)
    _expect(nothing["outcome"] == "bound" and nothing["choice"] == "D" and nothing["answers"] == [],
            f"AC-FA9.2: on the signed form a reading with no answer and no question is choice D, not ask_back, got {nothing!r}")
    for answer, choice in (("accept", "A"), ("stop", "C")):
        got = check_reading(form, ["yes that is it"], _reading(_answer(0, answer, "yes that is it")), signed=True)
        _expect(got["outcome"] == "confirm" and got["choice"] == choice, f"AC-FA9.2: {answer} gives confirm as choice {choice}, got {got!r}")
    picked = check_reading(form, _TEXT, _reading(_answer(0, "pick", "the Posts button", "c2")), signed=True)
    _expect(picked["outcome"] == "bound" and picked["choice"] == "B" and picked["answers"] == [{"position": 0, "answer": "pick", "row": "c2"}],
            f"AC-FA9.2: a named pick with sure true gives bound as choice B, got {picked!r}")
    unnamed = check_reading(form, ["the one under the title"], _reading(_answer(0, "pick", "the one under the title", "c2")), signed=True)
    _expect(unnamed["outcome"] == "confirm" and unnamed["choice"] == "B", f"a pick the person did not name waits for a confirm, got {unnamed!r}")
    _expect(_refusal(form, _TEXT, _reading(_answer(0, "go_on", "the Posts button")), signed=True) == ("refused", "reading_not_offered"),
            "AC-FA9.2: go_on on the signed form is refused reading_not_offered")
    _expect(_refusal(form, _TEXT, _reading(_answer(0, "pick", "the Posts button", "c77")), signed=True) == ("refused", "reading_row"),
            "AC-FA9.2: a pick needs a row of the rendered list")
    asked = check_reading(form, _TEXT, _reading(question="Is this the My Site screen?"), signed=True)
    _expect(asked["outcome"] == "ask_back" and asked["choice"] is None, f"AC-FA9.2: a question is an ask-back, got {asked!r}")


def selftest() -> list[str]:
    failures = []
    produced: dict[str, set] = {}
    checked = check_reading

    def recording(*args, **kwargs) -> dict:
        result = checked(*args, **kwargs)
        seen.add(f"outcome:{result['outcome']}")
        if result["reason"] is not None:
            seen.add(f"reason:{result['reason']}")
        return result

    # Each case's calls of check_reading are recorded, so the meta-check counts what a case produced.
    globals()["check_reading"] = recording
    try:
        for name, _covers, fn in _CASES:
            seen = produced.setdefault(name, set())
            try:
                fn()
            except NotImplementedError:
                failures.append(f"{name}: not implemented")
            except AssertionError as exc:
                failures.append(f"{name}: {exc}")
    finally:
        globals()["check_reading"] = checked
    missing = uncovered(REASONS, OUTCOMES, _CASES, produced)
    if missing:
        failures.append(f"meta-check: no named case produced {', '.join(missing)}")
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest")
    parser.parse_args(argv)
    failures = selftest()
    for line in failures:
        print(f"[FAIL] {line}", file=sys.stderr)
    if failures:
        return 1
    print(f"selftest: PASS (author_reading, {len(_CASES)} cases: {len(REASONS)} refusal reasons, {len(OUTCOMES)} outcomes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
