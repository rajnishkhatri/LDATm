"""Console states assembled at three widths."""
from kit import ic, btn, seg, tag, esc
from console import *
from screens import phone, IPHONE


def wide(top, strip_, now_, device, timeline, needs, overlay=""):
    return (top + strip_ + now_ +
            f'<main style="flex: 1 1 auto; min-height: 0; padding: 12px 16px 16px; display: grid; grid-template-columns: 300px minmax(0, 1fr) 384px; gap: 14px">'
            f'{device}{timeline}{needs}</main>' + overlay)


def medium(top, strip_, now_, device, timeline, needs, overlay=""):
    return (top + strip_ + now_ +
            f'<main style="flex: 1 1 auto; min-height: 0; padding: 12px 16px 16px; display: grid; grid-template-columns: 284px minmax(0, 1fr); gap: 14px">'
            f'{device}<div style="display: flex; flex-direction: column; gap: 14px; min-height: 0; min-width: 0">{needs}{timeline}</div></main>' + overlay)


def narrow(top, strip_, now_, device, timeline, needs, overlay=""):
    return (top + strip_ + now_ +
            f'<main style="padding: 12px; display: flex; flex-direction: column; gap: 12px">{needs}{device}{timeline}</main>' + overlay)


LAY = {"wide": wide, "medium": medium, "narrow": narrow}


def S(*pairs):
    return list(pairs)


STRIP_AUTHOR_RUN = S(("done", "approved by you"), ("skipped", "no route to work out"), ("running", "turn 2 · 5 device steps"), ("waiting", ""), ("waiting", ""))
STRIP_ASK = S(("done", "approved by you"), ("skipped", "no route to work out"), ("needs", "Which “Photo” row?"), ("waiting", ""), ("waiting", ""))
STRIP_INTAKE = S(("needs", "Approve the run"), ("waiting", ""), ("waiting", ""), ("waiting", ""), ("waiting", ""))
STRIP_REVIEW = S(("done", "approved by you"), ("skipped", "no route to work out"), ("done", "4 turns · 8 steps · 1 question"), ("done", "6 of 6 steps passed"), ("needs", "Review the result"))
STRIP_PASS = S(("done", "approved by you"), ("skipped", "no route to work out"), ("done", "4 turns · 8 steps · 1 question"), ("done", "6 of 6 steps passed"), ("done", "PASS · approved by you"))
STRIP_EMPTY = S(("waiting", ""), ("waiting", ""), ("waiting", ""), ("waiting", ""), ("waiting", ""))


def dev_w(layout):
    return {"wide": 192, "medium": 188, "narrow": 230}[layout]


def tl_extra(layout):
    return "height: 640px; flex: none" if layout == "narrow" else ("flex: 1 1 auto; min-height: 220px" if layout == "medium" else "")


# ---------- 1 · no run yet ----------
def s_empty(layout):
    top = topbar(layout, run=False, running=False, start="primary")
    st = strip(STRIP_EMPTY, layout)
    nw = now("idle", "No run is open. Pick one from the run menu, or press Start.", "", layout)
    dev = device_panel(layout, empty=("camera", "Nothing seen yet", "The agent's screens show here, step by step, once a run starts.", 380 if layout != "narrow" else 260))
    tl_rows = [f'<div style="margin: auto; text-align: center; color: var(--muted); max-width: 340px; display: flex; flex-direction: column; align-items: center; gap: 8px">'
               f'{ic("list", 26)}<div style="font-size: 15px; font-weight: 600; color: var(--ink)">No run yet</div>'
               f'<div style="font-size: 13.5px">The model\'s turns, the device steps and your answers show here as they happen.</div></div>']
    tl = timeline_panel(tl_rows, 0, follow=False, extra=tl_extra(layout) if layout != "narrow" else "height: 300px; flex: none", top_fade=False, align="start")
    nd = needs_panel(nothing("Nothing yet.", "A run asks here when it needs a person.", compact=layout != "wide"), extra="flex: none" if layout != "wide" else "")
    return LAY[layout](top, st, nw, dev, tl, nd)


# ---------- 2 · author running ----------
def s_running(layout, live=False, jump_n=0):
    top = topbar(layout)
    st = strip(STRIP_AUTHOR_RUN, layout)
    nw = now("running", "<b style=\"font-weight: 650\">Author:</b> the model is writing", "3:48", layout)
    W = dev_w(layout)
    if live:
        dev = device_panel(layout, mode=0, screen="sheet", W=W, note="The real screen, now. Taps here do nothing: the agent is using it.")
    else:
        dev = device_panel(layout, screen="edit-title", W=W, box="attach", ba=0,
                           cap=dict(step="Step 4", title="Before: tap “Add attachment”", result="done", settle="settled in 0.5 s"))
    partial = "Two rows have the same label, “Photo”, and nothing on the screen tells me which one"
    rows = r_intake_done()[2:] + r_author_a(sel=None if live else 4) + [model(partial, 2, stream="word")]
    if jump_n:
        rows = r_intake_done() + r_author_a(sel=4)
    tl = timeline_panel(rows, 31, follow=live, picked=None if live else "Device shows step 4", jump_n=jump_n,
                        extra=tl_extra(layout), align="start" if jump_n else "end")
    nd = needs_panel(nothing(compact=layout != "wide"), earlier=EARLIER1, extra="flex: none" if layout != "wide" else "")
    return LAY[layout](top, st, nw, dev, tl, nd)


# ---------- 4 · intake ----------
def s_intake(layout):
    top = topbar(layout)
    st = strip(STRIP_INTAKE, layout)
    nw = now("needs", "<b>Intake</b> is paused: Approve the run", "waiting 0:42", layout)
    dev = device_panel(layout, empty=("camera", "Nothing seen yet", "No step has run. Screens show here once Author starts.", 380 if layout != "narrow" else 220))
    rows = [sep("Run started", "iPhone simulator, iOS"), wait("Approve the run", "waiting 0:42")]
    tl = timeline_panel(rows, 2, follow=True, extra=tl_extra(layout) if layout != "narrow" else "height: 240px; flex: none", top_fade=False, align="start")
    nd = needs_panel(intake_form(), waiting=True, footer=send_footer("Approve and start", narrow=layout == "narrow"),
                     extra="flex: none" if layout == "narrow" else "")
    return LAY[layout](top, st, nw, dev, tl, nd)


# ---------- 5 · ask ----------
def s_ask(layout, err=None, theme="light"):
    top = topbar(layout)
    st = strip(STRIP_ASK, layout)
    nw = now("needs", "<b>Author</b> is paused: Which “Photo” row?", "waiting 2:14", layout)
    W = dev_w(layout)
    dev = device_panel(layout, screen="sheet", W=W - 34, asks=["opt0", "opt1"],
                       cap=dict(step="Step 5", title="The screen the question is about", result="4 rows; two share the label “Photo”"))
    rows = r_intake_done()[2:] + r_author_a() + r_author_b(answered=False)
    tl = timeline_panel(rows, 40, follow=True, extra=tl_extra(layout))
    small = 150 if layout == "wide" else 230
    nd = needs_panel(ask_form(err=err, small_w=small), waiting=True,
                     footer=send_footer("Send answer", err=err, narrow=layout == "narrow"), earlier=EARLIER1,
                     extra="flex: none" if layout != "wide" else "")
    if layout == "medium":
        nd = needs_panel(ask_form_medium(err), waiting=True, footer=send_footer("Send answer", err=err), earlier=EARLIER1, extra="flex: none")
    return LAY[layout](top, st, nw, dev, tl, nd)


def ask_form_medium(err):
    """At medium width the form sits above the timeline, so the screenshot sits beside the choices."""
    shot = phone("sheet", 150, asks=["opt0", "opt1"], crop=150, label="The screen the question is about")
    c1 = choice(1, "Row 1 · the upper “Photo”", state="error" if err else None)
    c2 = choice(2, "Row 2 · the lower “Photo”", state="error" if err else None)
    return (form_title("Two rows are labelled “Photo”. Which one does the test mean?")
            + note("The test says: <b>a photo from the library.</b>")
            + f'<div style="display: flex; gap: 16px; margin-top: 14px; align-items: flex-start"><div style="flex: none">{shot}</div>'
            + f'<div style="flex: 1 1 auto; min-width: 0"><fieldset style="border: 0; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px">'
            + f'<legend style="font-size: 13.5px; font-weight: 650; margin-bottom: 6px; padding: 0">Pick the row</legend>{c1}{c2}</fieldset>'
            + '<div style="height: 10px"></div>' + field_label("Or say it in your own words", "f-note")
            + textarea("f-note", "", "For example: the one that opens the library", rows=2, state="error" if err else None) + '</div></div>')


# ---------- 6 · review ----------
def s_review(layout, reason="", err=None):
    top = topbar(layout)
    st = strip(STRIP_REVIEW, layout)
    nw = now("needs", "<b>Report</b> is paused: Review the result", "waiting 1:59", layout)
    W = dev_w(layout)
    dev = device_panel(layout, screen="list-g", W=W, box="row0", ba=0,
                       cap=dict(step="Replay 6/6", title="Check “Groceries” is first", result="pass", settle="settled in 0.3 s"))
    rows = r_author_b()[-5:] + r_replay(sel=6) + [sep("Report started"), wait("Review the result", "waiting 1:59")]
    tl = timeline_panel(rows, 80, follow=False, picked="Device shows replay 6/6", extra=tl_extra(layout))
    nd = needs_panel(review_form(True, reason, err), waiting=True, footer=send_footer("Send decision", err=err, narrow=layout == "narrow"),
                     earlier=EARLIER2, extra="flex: none" if layout != "wide" else "")
    return LAY[layout](top, st, nw, dev, tl, nd)


# ---------- 7 · pass ----------
def s_pass(layout):
    top = topbar(layout, running=False, start="primary", start_label="Start again")
    st = strip(STRIP_PASS, layout)
    nw = now("pass", "<b>PASS.</b> 6 of 6 replay steps passed, and you approved the result.", "11:06", layout)
    W = dev_w(layout)
    dev = device_panel(layout, screen="list-g", W=W, box="row0", ba=1,
                       cap=dict(step="Replay 6/6", title="After: check “Groceries” is first", result="pass", settle="settled in 0.3 s"))
    rows = r_author_b()[-3:] + r_replay() + [sep("Report started"), wait("Review the result", "answered after 2:05", False), person("Approve the result."),
                              verdict("pass", "PASS", "Run finished · demo-001",
                                      ["6 of 6 replay steps passed, with no model used", "Author: 4 model turns, 8 device steps, 1 question to you",
                                       "You approved the result"])]
    tl = timeline_panel(rows, 84, follow=True, extra=tl_extra(layout))
    nd = needs_panel(nothing("The run is over. Nothing is waiting.", "You approved the result. Start again, or pick another run from the run menu."),
                     earlier=EARLIER2 + [("Review the result", "Approve the result.")], extra="flex: none" if layout != "wide" else "")
    return LAY[layout](top, st, nw, dev, tl, nd)


# ---------- 8 · endings ----------
def _end_common(strip_states, now_kind, now_text, now_sub, rows, needs_text, needs_sub, dev_screen="sheet", start_state=None, earlier=EARLIER1, dev_note=None, empty=None):
    top = topbar("wide", running=False, start="primary", start_label="Start again", start_state=start_state)
    st = strip(strip_states, "wide")
    nw = now(now_kind, now_text, "", "wide", sub=now_sub)
    if empty:
        dev = device_panel("wide", empty=empty)
    else:
        dev = device_panel("wide", screen=dev_screen, W=192, cap=dev_note)
    tl = timeline_panel(rows, len(rows) + 30, follow=True)
    nd = needs_panel(nothing(needs_text, needs_sub), earlier=earlier)
    return wide(top, st, nw, dev, tl, nd)


LOG = btn("See the log", "secondary", "log", h=36)


def e_refused():
    rows = [sep("Run started", "iPhone simulator, iOS"), wait("Approve the run", "answered after 0:42", False), person("Approved. Start the run."),
            step(1, "check", "the app file", "not found", state="refused"),
            verdict("refused", "NOT STARTED", "Refused before it started · in Intake",
                    ["The entry check failed: the app file isn't at the path intake gave.", "No model call was made, so nothing was spent."],
                    "fix the app's path in the intake, then start again.", btn("Start again", "primary", "play", h=36) + LOG)]
    return _end_common(S(("refused", "entry check failed"), ("notreached", ""), ("notreached", ""), ("notreached", ""), ("notreached", "")),
                       "refused", "The entry check failed: the app file isn't where intake said it is.",
                       "No model call was made. Nothing was spent. Fix it and start again.", rows,
                       "Nothing needs you.", "Fix the cause, then start again.",
                       empty=("camera", "Nothing seen yet", "The run never reached the device.", 380))


def e_failed():
    rows = [step(37, "act", "tap “Photo” (row 2)", "settled in 0.6 s"), step(38, "observe", "read the screen", "Camera screen, 2 buttons"),
            model("This opened the camera, not the library. I'll go back and try the other row again.", 40),
            step(39, "act", "tap “Cancel”", "settled in 0.4 s"),
            verdict("failed", "FAILED", "Turn cap reached · in Author",
                    ["The model used all 40 turns it was allowed, and didn't finish the replay script.",
                     "Replay and Report didn't run."],
                    "look at the last steps for a loop. Then raise the cap, or split the test.", LOG)]
    return _end_common(S(("done", "approved by you"), ("skipped", "no route to work out"), ("failed", "turn cap: 40 of 40 turns"), ("notreached", ""), ("notreached", "")),
                       "failed", "<b>Author</b> used all 40 model turns without finishing the script.", "", rows,
                       "The run is over. Nothing is waiting.", "It failed in Author. The reason is in the timeline.", dev_screen="list",
                       dev_note=dict(step="Step 39", title="After: tap “Cancel”", result="done", settle="settled in 0.4 s"))


def e_infra():
    rows = [step(4, "act", "tap “Add attachment”", "settled in 0.5 s"), step(5, "observe", "read the screen", "4 rows; two share the label “Photo”"),
            verdict("infra", "STOPPED", "Stopped by infrastructure · in Author",
                    ["The API refused more calls: the account's usage limit was reached.", "This says nothing about the test or the app."],
                    "don't start more runs until the limit resets or is raised. Start is off until then.", LOG)]
    top = topbar("wide", running=False, start="primary", start_label="Start again", start_state="disabled")
    st = strip(S(("done", "approved by you"), ("skipped", "no route to work out"), ("infra", "API usage limit"), ("notreached", ""), ("notreached", "")), "wide")
    nw = now("infra", "<b>Author</b> was stopped: the API's usage limit was reached.", "", "wide",
             sub="Not the test's fault. Don't start more runs until it's fixed.")
    dev = device_panel("wide", screen="sheet", W=192, cap=dict(step="Step 5", title="Last screen seen", result="4 rows; two share the label “Photo”"))
    tl = timeline_panel(rows, 33, follow=True)
    nd = needs_panel(nothing("Nothing needs you.", "Start is off until the API limit is fixed, so no other run hits it."), earlier=EARLIER1)
    return wide(top, st, nw, dev, tl, nd)


def e_crashed():
    rows = [step(4, "act", "tap “Add attachment”", "settled in 0.5 s"), step(5, "observe", "read the screen", "4 rows; two share the label “Photo”"),
            verdict("crashed", "CRASHED", "Runner fault · in Author",
                    ["The Agent SDK raised an error, and the run couldn't go on.",
                     '<span style="font-family: var(--mono); font-size: 13px">[the error\'s first line, from the log]</span>'],
                    "open the log. If it happens again, report it with the run id.", btn("See the log", "primary", "log", h=36))]
    return _end_common(S(("done", "approved by you"), ("skipped", "no route to work out"), ("crashed", "SDK error"), ("notreached", ""), ("notreached", "")),
                       "crashed", "<b>Author</b> crashed: the SDK raised an error.", "A fault in the runner, not in the test. See the log.", rows,
                       "The run is over. Nothing is waiting.", "It crashed in Author. The log has the details.",
                       dev_note=dict(step="Step 5", title="Last screen seen", result="4 rows; two share the label “Photo”"))


def e_stopped():
    rows = [step(5, "observe", "read the screen", "4 rows; two share the label “Photo”"), model(M2, 2),
            wait("Which “Photo” row?", "closed after 0:28", False),
            verdict("stopped", "STOPPED", "Stopped by you · in Author",
                    ["You pressed Stop run while the question “Which “Photo” row?” was open.", "Nothing after Author ran."],
                    "start again when you're ready.", btn("Start again", "primary", "play", h=36))]
    return _end_common(S(("done", "approved by you"), ("skipped", "no route to work out"), ("stopped", "while it waited for you"), ("notreached", ""), ("notreached", "")),
                       "stopped", "You stopped the run in <b>Author</b>, while it waited for you.", "", rows,
                       "The run is over. Nothing is waiting.", "The open question closed when you stopped the run.",
                       dev_note=dict(step="Step 5", title="Last screen seen", result="4 rows; two share the label “Photo”"))
