"""Design sheet, device view, run menu, model text, small states and notes boards."""
from kit import ic, btn, seg, tag, esc, ROLES, ratio, tok, css_vars, EXTRA_LIGHT, EXTRA_DARK, SCALES
from console import *
from screens import phone, IPHONE, ANDROID, IPAD
import frames as F
from frames import S


# ---------- sheet scaffolding ----------
def sheet(title, lede, body, kicker="LDATm console · design"):
    return (f'<div style="padding: 48px 56px 64px; display: flex; flex-direction: column; gap: 36px">'
            f'<div><div style="font-size: 13px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; color: var(--muted)">{kicker}</div>'
            f'<h1 style="margin: 6px 0 0; font-size: 32px; line-height: 1.2; font-weight: 750">{title}</h1>'
            f'<p style="margin: 8px 0 0; font-size: 16px; color: var(--muted); max-width: 900px">{lede}</p></div>{body}</div>')


def section(title, desc, body):
    d = f'<p style="margin: 4px 0 0; font-size: 14.5px; color: var(--muted); max-width: 980px">{desc}</p>' if desc else ""
    return (f'<section style="display: flex; flex-direction: column; gap: 16px"><div><h2 style="margin: 0; font-size: 20px; font-weight: 700">{title}</h2>{d}</div>{body}</section>')


def card(title, body, desc="", extra=""):
    d = f'<div style="font-size: 13.5px; color: var(--muted); margin-top: 2px">{desc}</div>' if desc else ""
    t = (f'<div><div style="font-size: 12px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; color: var(--muted)">{title}</div>{d}</div>') if title else ""
    return (f'<div style="background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 18px 20px 20px; display: flex; flex-direction: column; gap: 14px; min-width: 0; {extra}">{t}{body}</div>')


def grid(cols, items, gap=20):
    return f'<div style="display: grid; grid-template-columns: repeat({cols}, minmax(0, 1fr)); gap: {gap}px; align-items: start">{"".join(items)}</div>'


def col(*items, gap=8):
    return f'<div style="display: flex; flex-direction: column; gap: {gap}px; min-width: 0">{"".join(items)}</div>'


def row(*items, gap=10, wrap=True, align="center"):
    return f'<div style="display: flex; gap: {gap}px; align-items: {align}; {"flex-wrap: wrap" if wrap else ""}">{"".join(items)}</div>'


def cap(text):
    return f'<div style="font-size: 12.5px; color: var(--muted)">{text}</div>'


def stack_label(text, body):
    return f'<div style="display: flex; flex-direction: column; gap: 6px; min-width: 0">{cap(text)}{body}</div>'


def bullets(items):
    return '<ul style="margin: 0; padding-left: 18px; font-size: 14.5px; line-height: 1.5">' + "".join(f'<li style="margin: 4px 0">{i}</li>' for i in items) + "</ul>"


def kbd(k):
    return f'<kbd style="font-family: var(--mono); font-size: 12.5px; padding: 1px 6px; border: 1px solid var(--control); border-bottom-width: 2px; border-radius: 5px; background: var(--panel)">{k}</kbd>'


def table(head, rows, widths=None):
    th = "".join(f'<th style="text-align: left; font-size: 12px; font-weight: 700; letter-spacing: .03em; text-transform: uppercase; color: var(--muted); padding: 10px 12px; border-bottom: 1.5px solid var(--line)">{h}</th>' for h in head)
    cg = "".join(f'<col style="width: {w}">' for w in widths) if widths else ""
    trs = "".join("<tr>" + "".join(f'<td style="padding: 10px 12px; border-bottom: 1px solid var(--line); vertical-align: top; font-size: 14px">{c}</td>' for c in r) + "</tr>" for r in rows)
    return (f'<div style="overflow-x: auto; background: var(--panel); border: 1px solid var(--line); border-radius: 12px">'
            f'<table style="width: 100%; border-collapse: collapse; table-layout: fixed"><colgroup>{cg}</colgroup><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>')


# ---------- 8f · small states ----------
def small_states():
    refused = col(step(11, "observe", "read the screen", "Note editor, 3 buttons"),
                  step(12, "act", "tap “Delete all”", "refused · the rules don't allow it", state="refused"),
                  model("That action isn't allowed here, so I'll leave it and carry on with the test.", 6, width="100%"))
    failrows = col(replay(3, 6, "Tap “Add attachment”"), replay(4, 6, "Tap “Photo” (row 1)", "fail", sel=True),
                   f'<div style="font-size: 13.5px; color: var(--err); padding: 2px 4px 0 36px">The saved locator found no row labelled “Photo” on this screen. Replay stopped here.</div>')
    failshot = col(phone("edit-title", 150, box="attach", label="Replay step 4: the screen at the failed step"),
                   device_caption("Replay 4/6", "Tap “Photo” (row 1)", "fail · not found", "settled in 0.5 s"), gap=0)
    reconnect = col(
        f'<div style="display: flex; align-items: center; gap: 12px; padding: 10px 14px; border: 1px solid var(--line); border-radius: 10px; background: var(--panel)">'
        f'<span style="font-size: 14px; color: var(--muted); flex: 1 1 auto">Top bar, right side</span>{conn("live")}{conn("reconnecting")}{conn("nosignal")}</div>',
        f'<div role="status" style="display: flex; align-items: center; gap: 10px; padding: 10px 14px; border: 1.5px dashed var(--err); border-radius: 10px; background: var(--panel)">'
        f'<span style="color: var(--err)">{ic("signal-off", 18)}</span><span style="font-size: 14.5px"><b>No signal.</b> The page shows the last state it had and reconnects by itself. '
        f'Nothing you send can arrive until then.</span></div>',
        cap("Reconnecting shows only after 2 s without the stream, so a short blip doesn't flash. After 15 s it reads No signal, and the band above appears under Running now. "
            "Send buttons are off until the stream is back; what you typed stays."))
    notsent = col(f'<div style="border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; background: var(--panel)">'
                  f'{send_footer("Send answer", err="Not sent: the console’s server didn’t answer. Your answer is kept. Try again.")}</div>',
                  cap("The answer stays in the form. The button is ready again at once; no automatic retry, so nothing is sent twice."))
    noread = col(person("the second one i think? or not", "Asked again"),
                 f'<div style="border: 1px solid var(--ask-line); border-radius: 10px; padding: 14px; background: var(--panel)">'
                 + note("<b>Asked again.</b> “the second one i think? or not” didn't say which row. Pick one, or say it another way.")
                 + '<div style="height: 10px"></div>' + col(choice(1, "Row 1 · the upper “Photo”"), choice(2, "Row 2 · the lower “Photo”")) + "</div>")
    second = col(f'<div style="border: 1px solid var(--line); border-radius: 10px; padding: 14px; background: var(--panel); display: flex; gap: 10px; align-items: flex-start">'
                 f'<span style="color: var(--muted)">{ic("check-circle", 20)}</span><div><div style="font-size: 15px; font-weight: 650">Already answered</div>'
                 f'<div style="font-size: 14px; color: var(--muted)">This question took “Row 1.” after 2:31. A second answer isn’t sent.</div></div></div>',
                 cap("Shown when a second tab or a reload tries to answer a wait that is closed. The form is replaced, not disabled."))
    crashed_strip = strip(S(("done", "approved by you"), ("skipped", "no route to work out"), ("crashed", "SDK error"), ("notreached", ""), ("notreached", "")))
    ended_strip = strip(S(("done", "approved by you"), ("skipped", "no route to work out"), ("stopped", "while it waited for you"), ("notreached", ""), ("notreached", "")))
    words = [
        ("Refused before it started", "Approval gate refused", "Not started: the approval was refused. No model call was made, so nothing was spent."),
        ("", "Entry check failed", "Not started: an entry check failed: [which check]. No model call was made. Fix it and start again."),
        ("Finished, but failed", "Turn cap reached", "Failed in Author: it used all [N] model turns without finishing the script."),
        ("", "Cost limit reached", "Failed in [stage]: it reached the cost limit of [limit]."),
        ("", "Time limit reached", "Failed in [stage]: it ran past the time limit of [limit]."),
        ("", "No progress", "Failed in [stage]: [N] turns in a row changed nothing on the screen."),
        ("", "Device lost", "Failed in [stage]: the device stopped answering."),
        ("", "Ended without finishing the script", "Failed in Author: the model stopped before the script was finished."),
        ("", "You sent the review back", "Failed in Report: you sent the result back: “[your reason]”."),
        ("Stopped by infrastructure", "API usage limit", "Stopped in [stage]: the API’s usage limit was reached. Not the test’s fault. Don’t start more runs until it’s fixed."),
        ("", "API sign-in error", "Stopped in [stage]: the API refused the sign-in. Not the test’s fault. Check the API key before you start another run."),
        ("Runner fault", "SDK error", "Crashed in [stage]: the SDK raised an error. See the log."),
        ("", "A process failed to start", "Crashed in [stage]: [process] didn’t start. See the log."),
        ("", "The model refused", "Crashed in [stage]: the model refused to go on. See the log."),
        ("Stopped by the person", "Stop run (also: “you stopped it”)", "You stopped the run in [stage]."),
    ]
    kinds = {"Refused before it started": "refused", "Finished, but failed": "failed", "Stopped by infrastructure": "infra", "Runner fault": "crashed", "Stopped by the person": "stopped"}
    trs = []
    for k, r, w in words:
        kc = ""
        if k:
            icn, word, box, colr, wt = CHIP[kinds[k]]
            kc = f'<span style="display: inline-flex; gap: 6px; align-items: center; font-weight: 650; color: {colr}">{ic(icn, 16, sw=2.1)}{k}</span>'
        trs.append([kc, esc(r), esc(w)])
    body = (section("Endings in the stage strip", "The strip keeps the stage where the run ended, with its own icon and words. Later stages read Not reached, with a dashed outline, so they never look like they are still to come.",
                    col(crashed_strip.replace("padding: 12px 16px 0", "padding: 0"), ended_strip.replace("padding: 12px 16px 0", "padding: 0"), gap=10))
            + section("Smaller states", "", grid(3, [
                card("A refused tool call", refused, "The agent tried something the rules don't allow. The run goes on."),
                card("A failed replay step", row(f'<div style="flex: 1 1 260px; min-width: 0">{failrows}</div>', failshot, align="flex-start", gap=16),
                     "The failed row is selected, so the device shows that step's screen.", extra="grid-column: span 2"),
                card("The connection", reconnect, "Live, Reconnecting and No signal.", extra="grid-column: span 2"),
                card("A send that failed", notsent),
                card("A free-text answer that couldn't be read", noread, "The code couldn't map it to a row, so it asks again."),
                card("A second answer to the same wait", second),
            ]))
            + section("The words for each ending", "Each named reason maps to one plain sentence. [Square brackets] are filled in by the run. The same sentence is used in Running now, the final block and the run menu.",
                      table(["Kind", "Reason", "What the console says"], trs, ["230px", "260px", "auto"])))
    return sheet("Endings and small states", "How each way a run can end shows up, and the small states inside a run. Every state has an icon and a word, never colour alone.", body)


# ---------- 9 · device view ----------
def device_view():
    shapes = row(
        stack_label("iPhone simulator · 1178 × 2556", phone("list", 190, IPHONE, label="iPhone screenshot")),
        stack_label("Android emulator · 1080 × 1920", phone("list", 232, ANDROID, label="Android screenshot")),
        stack_label("iPad simulator, portrait · 1640 × 2360", phone("list", 300, IPAD, label="iPad screenshot")),
        gap=48, align="flex-end")
    def spec(bg, label_, fg="#1f2329", elbg="#e9ecef"):
        el = (f'<div style="position: absolute; left: 30px; top: 40px; width: 160px; height: 40px; border-radius: 8px; background: {elbg}; color: {fg}; '
              f'font-size: 14px; display: flex; align-items: center; padding-left: 12px">Photo</div>')
        mk = (f'<div style="position: absolute; left: 26px; top: 36px; width: 168px; height: 48px; border: 2px solid var(--marker); border-radius: 10px; '
              f'box-shadow: 0 0 0 2px #fff, 0 0 0 3px rgba(0,0,0,.55), inset 0 0 0 1.5px #fff"></div>'
              f'<div style="position: absolute; left: 194px; top: 59px; width: 30px; height: 2px; background: var(--marker); box-shadow: 0 0 0 1px #fff"></div>'
              f'<div style="position: absolute; left: 224px; top: 48px; width: 24px; height: 24px; border-radius: 12px; background: var(--marker); color: var(--marker-ink); font-family: var(--mono); font-size: 13px; font-weight: 700; display: flex; align-items: center; justify-content: center; box-shadow: 0 0 0 2px #fff, 0 0 0 3px rgba(0,0,0,.55)">1</div>')
        return stack_label(label_, f'<div style="position: relative; width: 264px; height: 120px; border-radius: 10px; overflow: hidden; background: {bg}">{el}{mk}</div>')
    busy = "repeating-linear-gradient(45deg,#f7c6d9 0 10px,#c7e3ff 10px 20px,#ffe7a3 20px 30px,#d6f5dd 30px 40px)"
    markers = row(spec("#ffffff", "On a plain light screen"), spec("#16181d", "On a dark screen", "#f1f3f5", "#2a2f37"), spec(busy, "On a busy picture", "#1f2329", "rgba(255,255,255,.85)"), gap=24)
    anatomy = bullets(["<b>Box:</b> 2 px magenta line, drawn 4 px <i>outside</i> the element, so it never covers it.",
                       "<b>Halo:</b> 2 px white, then 1 px dark, on both sides of the line, so it reads on light, dark and busy pictures.",
                       "<b>Number:</b> a 24 px disc in the frame's gutter, level with its box and joined by a line. Never on the picture.",
                       "<b>Placed by percentage</b> of the picture: left, top, width, height. The frame scales; the marks stay on the element.",
                       "<b>Magenta</b> is used for markers only. It is not amber (needs you), red (failed) or blue (running), and it differs from them in lightness too."])
    ba = row(stack_label("Before · the target is marked", phone("edit-title", 190, box="attach", label="Before: tap Add attachment")),
             stack_label("After · the screen once it settled", phone("sheet", 190, label="After: the Add attachment sheet")),
             col(f'<div>{seg(["Before", "After"], 0, label="Before or after")}</div>',
                 bullets(["An act row opens on <b>Before</b>: what the agent saw, with the target marked.",
                          "<b>After</b> is the next saved screen. Observe rows have no After.",
                          f"{kbd('←')} {kbd('→')} switch while the control has focus. The choice sticks for the next step you click.",
                          "The caption names which one is shown, so a still screenshot is never ambiguous."]), gap=14),
             gap=32, align="flex-start")
    live = row(stack_label("Live: the real screen now", live_badge() + phone("sheet", 190, mode="live", label="Live screen")),
               stack_label("Saved: what the agent saw at a step", saved_badge("Saved · step 5") + phone("sheet", 190, label="Saved screen")),
               col(bullets(["<b>Live</b> has a heavy black bezel and a LIVE badge with <b>View only</b>. The pointer is a no-entry cursor and clicks do nothing.",
                            "<b>Saved</b> has a thin outline, like a print, and a camera badge with the step.",
                            "Switching to Live clears the picked step; the timeline goes back to following.",
                            "With no live stream: “No live screen” and why, in the same dashed empty box as “Nothing seen yet”."])),
               gap=32, align="flex-start")
    caption = col(device_caption("Step 4", "Before: tap “Add attachment”", "done", "settled in 0.5 s"),
                  bullets(["<b>Step tag</b> in violet: the same colour as the picked row in the timeline.",
                           "<b>Title:</b> Before or After, then the step in plain words.",
                           "<b>Result</b> and <b>how long the screen took to settle</b>, in muted text."]))
    small = row(col(phone("sheet", 160, asks=["opt0", "opt1"], crop=round(16 * 160 / 18) + 4, label="Cropped screenshot in the Ask form"),
                    cap("Cropped to the question · Show whole screen")),
                bullets(["The form shows the part of the screenshot the question is about, cropped around the marked elements with a margin, so the marks stay big.",
                         "Show whole screen opens the full picture in the Device panel, with the same marks.",
                         "Its numbers match the choice rows below it, and the markers in the Device panel."]), gap=32, align="flex-start")
    body = (section("One frame for every shape", "The frame takes its shape from the picture. No notch, no buttons, no status bar: the screenshot brings its own. The picture fills the column's width, up to the panel's height.", card("", shapes))
            + section("Markers that stay readable", "", card("", row(markers, f'<div style="flex: 1 1 360px">{anatomy}</div>', gap=32, align="flex-start")))
            + section("Before and after", "", card("", ba))
            + grid(2, [section("Live beside saved", "", card("", live)), col(section("Captions", "", card("", caption)), section("The small copy in the Ask form", "", card("", small)), gap=36)], gap=36))
    return sheet("The saved screenshot view", "What the agent saw is the record: the saved screenshot of each step, with the element marked. These rules hold for iOS, Android and tablets alike.", body)


def device_narrow():
    a = device_panel("narrow", screen="edit-title", W=230, box="attach", ba=0, cap=dict(step="Step 4", title="Before: tap “Add attachment”", result="done", settle="settled in 0.5 s"))
    b = device_panel("narrow", platform=1, screen="sheet", W=270, r=ANDROID, ba=1, cap=dict(step="Step 4", title="After: tap “Add attachment”", result="done", settle="settled in 0.6 s"))
    c = device_panel("narrow", screen="list", W=300, r=IPAD, cap=dict(step="Step 1", title="Read the screen", result="Notes list: 3 rows, 1 button"))
    return (f'<div style="padding: 16px 12px 24px; display: flex; flex-direction: column; gap: 12px">'
            f'<div style="font-size: 13px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; color: var(--muted)">Device panel at 375 px</div>'
            f'{cap("iPhone, Before")}{a}{cap("Android phone, After")}{b}{cap("iPad, portrait")}{c}</div>')


# ---------- 11 · model text ----------
M_FULL = "Two rows have the same label, “Photo”, and nothing on the screen tells me which one opens the library. I'll ask before I tap."


def model_text():
    def moment(n, title, bubble):
        return (f'<div style="display: flex; flex-direction: column; gap: 8px"><div style="font-size: 12.5px; font-weight: 700; color: var(--muted)">{n} · {title}</div>'
                f'{step(5, "observe", "read the screen", "4 rows; two share the label “Photo”")}{bubble}</div>')
    word = col(moment(1, "Just started", model("Two rows have", 2, stream="word", width="100%")),
               moment(2, "Half-way", model("Two rows have the same label, “Photo”, and nothing on the screen", 2, stream="word", width="100%")),
               moment(3, "Done", model(M_FULL, 2, width="100%")), gap=22)
    turn = col(moment(1, "Just started", model("", 2, stream="turn", partial_rows=1, width="100%")),
               moment(2, "Half-way", model("", 2, stream="turn", partial_rows=3, width="100%")),
               moment(3, "Done", model(M_FULL, 2, width="100%")), gap=22)
    wnotes = bullets(["Feels alive; you can read along.", "The bubble grows line by line. Rows below it don't exist yet, so nothing else moves.",
                      "The caret blinks; under reduced motion it is a steady bar.", "Screen readers get the turn once, when it is done, not word by word."])
    tnotes = bullets(["Calmer: one change per turn.", "Three grey bars hold the space, then the whole text replaces them in one step (a 200 ms fade, or none under reduced motion).",
                      "You wait longer to read, but never read half a sentence.", "Screen readers: the same, once per turn."])
    body = grid(2, [card("Word by word", word + wnotes), card("Whole turns", turn + tnotes)], gap=28)
    return sheet("Model text: word by word, or whole turns", "Both versions side by side, at the same three moments, so the owner can pick by eye. Everything else about the bubble is the same.", body)


# ---------- 10 · run menu ----------
RUNS = [
    ("needs", "demo-003", "Notes", "Android emulator · Pixel", "Author · Which “Save” button?", "10:42", "waiting 4:05"),
    ("running", "demo-001", "Notes", "iPhone simulator · iOS", "Author · running", "10:31", ""),
    ("running", "demo-004", "Notes", "iPad simulator · iOS", "Replay · 3 of 6 steps", "10:38", ""),
    ("stopped", "demo-002", "Notes", "iPhone simulator · iOS", "Stopped by you in Author", "10:12", ""),
    ("pass", "demo-000", "Notes", "iPhone simulator · iOS", "PASS", "09:40", ""),
]
RICON = {"needs": ("person", "var(--ask-ink)", "var(--ask)"), "running": ("spin", "var(--run)", "var(--run-bg)"),
         "stopped": ("square", "var(--ink)", "var(--sunken)"), "pass": ("check-circle", "var(--ok)", "var(--ok-bg)")}


def run_row(kind, rid, app, dev, status, started, timer, current=False, focus=False, narrow=False):
    icn, fg, bg = RICON[kind]
    box = "background: var(--ask-bg); border: 1.5px solid var(--ask-line)" if kind == "needs" else "background: var(--panel); border: 1px solid transparent"
    if current:
        box = "background: var(--sunken); border: 1px solid var(--line)"
    stcol = {"needs": "var(--ask-text)", "running": "var(--run-ink)", "stopped": "var(--ink)", "pass": "var(--ok)"}[kind]
    cur = f'<span style="font-size: 12px; color: var(--muted); font-weight: 600">Open now</span>' if current else ""
    t = f'<span style="font-family: var(--mono); font-size: 12.5px; font-weight: 600; color: var(--ask-text)">{timer}</span>' if timer else ""
    cls = "fx is-focus" if focus else "fx"
    badge = tag("Needs you", "ask", mono=False) if kind == "needs" else ""
    return (f'<button type="button" class="{cls}" style="{box}; width: 100%; border-radius: 10px; padding: 10px 12px; display: flex; gap: 12px; align-items: flex-start; text-align: left">'
            f'<span style="width: 32px; height: 32px; border-radius: 16px; background: {bg}; color: {fg}; display: flex; align-items: center; justify-content: center; flex: none">{ic(icn, 17, sw=2.1)}</span>'
            f'<span style="flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; gap: 1px">'
            f'<span style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap"><span style="font-family: var(--mono); font-weight: 700; font-size: 14px">{rid}</span>'
            f'<span style="font-size: 14px">{app}</span>{badge}{cur}</span>'
            f'<span style="font-size: 13px; color: var(--muted)">{dev}</span>'
            f'<span style="font-size: 13.5px; color: {stcol}; font-weight: 600">{status}</span></span>'
            f'<span style="display: flex; flex-direction: column; align-items: flex-end; gap: 2px; flex: none"><span style="font-size: 12.5px; color: var(--muted)">started {started}</span>{t}</span></button>')


def run_menu(narrow=False):
    groups = [("Needs you", [RUNS[0]]), ("Going", RUNS[1:3]), ("Ended", RUNS[3:])]
    out = []
    for g, rs in groups:
        gh = (f'<div style="font-size: 12px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; color: {"var(--ask-text)" if g == "Needs you" else "var(--muted)"}; padding: 10px 4px 4px">{g} · {len(rs)}</div>')
        out.append(gh + "".join(run_row(*r, current=r[1] == "demo-001", focus=r[1] == "demo-003") for r in rs))
    search = (f'<label style="display: flex; align-items: center; gap: 8px; height: 40px; padding: 0 12px; border: 1px solid var(--control); border-radius: 8px; background: var(--panel); color: var(--muted)">'
              f'{ic("search", 16)}<input type="search" placeholder="Find a run by id, app or device" aria-label="Find a run" style="border: 0; outline: 0; background: transparent; flex: 1 1 auto; font-size: 14.5px"></label>')
    filt = seg(["All 5", "Needs you 1", "Going 2", "Ended 2"], 0, label="Show", full=True)
    foot = (f'<div style="padding: 10px 16px; border-top: 1px solid var(--line); font-size: 12.5px; color: var(--muted); display: flex; gap: 8px; flex-wrap: wrap; align-items: center">'
            f'Needs you first, then newest. {kbd("↑")} {kbd("↓")} move · {kbd("Return")} open · {kbd("Esc")} close</div>')
    head = (f'<div style="display: flex; align-items: center; gap: 10px; padding: 14px 16px 10px"><h2 style="margin: 0; font-size: 17px; font-weight: 700; flex: 1 1 auto">Runs</h2>'
            f'{btn("", "quiet", "close", h=36 if not narrow else 44, aria="Close")}</div>')
    body = f'<div style="padding: 0 16px 8px; display: flex; flex-direction: column; gap: 10px">{search}{filt}</div><div style="padding: 0 12px 12px; display: flex; flex-direction: column; gap: 6px">{"".join(out)}</div>'
    return head + body + foot


def runs(layout):
    base = {"wide": lambda: F.s_running("wide"), "medium": lambda: F.s_running("medium"), "narrow": lambda: F.s_running("narrow")}[layout]()
    base = base.replace('aria-expanded="false"', 'aria-expanded="true"', 1)
    base = base.replace("Notes · iPhone simulator · iOS</span><span style=\"flex: 1 1 auto\"></span>",
                        "Notes · iPhone simulator · iOS</span><span style=\"flex: 1 1 auto\"></span>"
                        f'<span style="display: inline-flex; align-items: center; gap: 4px; background: var(--ask); color: var(--ask-ink); font-size: 12px; font-weight: 700; padding: 2px 8px 2px 6px; border-radius: 999px; flex: none">{ic("person", 13, sw=2.2)}1 other needs you</span>', 1)
    scrim = '<div aria-hidden="true" style="position: absolute; inset: 0; background: var(--scrim)"></div>'
    if layout == "narrow":
        pop = (f'<div role="dialog" aria-label="Runs" style="position: absolute; inset: 0; background: var(--panel); display: flex; flex-direction: column; overflow: hidden">{run_menu(True)}</div>')
    else:
        pop = (f'<div role="dialog" aria-label="Runs" style="position: absolute; left: 193px; top: 56px; width: 520px; background: var(--panel); border: 1px solid var(--line); '
               f'border-radius: 14px; box-shadow: var(--shadow-2); overflow: hidden">{run_menu()}</div>')
    return base + scrim + pop


# ---------- design sheet: colour ----------
PAIRS = {
    "bg": [("ink", "bg", 4.5)], "panel": [("ink", "panel", 4.5), ("muted", "panel", 4.5)], "sunken": [("ink", "sunken", 4.5), ("muted", "sunken", 4.5)],
    "ink": [("ink", "panel", 4.5)], "muted": [("muted", "panel", 4.5), ("muted", "bg", 4.5)], "line": [],
    "control": [("control", "panel", 3)], "primary": [("primary-ink", "primary", 4.5)], "primary-ink": [("primary-ink", "primary", 4.5)],
    "run": [("run", "panel", 3), ("run", "run-bg", 3)], "run-bg": [("run-ink", "run-bg", 4.5)], "run-ink": [("run-ink", "run-bg", 4.5)],
    "ask": [("ask-ink", "ask", 4.5)], "ask-ink": [("ask-ink", "ask", 4.5)], "ask-bg": [("ask-text", "ask-bg", 4.5), ("ink", "ask-bg", 4.5)],
    "ask-text": [("ask-text", "ask-bg", 4.5), ("ask-text", "panel", 4.5)], "ask-line": [("ask-line", "panel", 3)],
    "ok": [("ok", "panel", 4.5), ("ok", "ok-bg", 4.5)], "ok-bg": [("ok", "ok-bg", 4.5)], "err": [("err", "panel", 4.5), ("err", "err-bg", 4.5)],
    "err-bg": [("err", "err-bg", 4.5)], "infra": [("infra", "infra-bg", 4.5)], "infra-bg": [("infra", "infra-bg", 4.5)],
    "sel": [("sel", "panel", 4.5), ("sel", "sel-bg", 4.5)], "sel-bg": [("sel", "sel-bg", 4.5)], "marker": [("marker-ink", "marker", 4.5)],
    "marker-ink": [("marker-ink", "marker", 4.5)], "person": [("person-ink", "person", 4.5)], "person-ink": [("person-ink", "person", 4.5)],
    "focus": [("focus", "panel", 3), ("focus", "bg", 3)],
}


def _sw(hexc):
    return f'<span style="width: 22px; height: 22px; border-radius: 6px; background: {hexc}; box-shadow: inset 0 0 0 1px rgba(127,127,127,.35); flex: none"></span>'


def _ratios(name, theme):
    out = []
    for fg, bg, need in PAIRS[name]:
        r = ratio(tok(fg, theme), tok(bg, theme))
        ok = r >= need
        out.append(f'<div style="white-space: nowrap; font-size: 13px"><span style="font-family: var(--mono); font-weight: 600">{r:.1f}</span>'
                   f'<span style="color: var(--muted)"> {fg} on {bg}</span> <span style="color: {"var(--ok)" if ok else "var(--err)"}; font-weight: 700">{("✓ " if ok else "✗ ")}{"AA" if need == 4.5 else "3:1"}</span></div>')
    return "".join(out) or '<span style="font-size: 13px; color: var(--muted)">decorative, no minimum</span>'


# Machado et al. 2009 simulation matrices (severity 1.0), applied in linear RGB
DEUT = [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]]
PROT = [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]]


def _sim(hexc, m):
    h = hexc.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    o = [max(0, min(1, sum(m[i][j] * lin[j] for j in range(3)))) for i in range(3)]
    s = [c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in o]
    return "#" + "".join(f"{round(c * 255):02x}" for c in s)


def _gray(hexc):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    y = round(0.2126 * r + 0.7152 * g + 0.0722 * b)
    return f"#{y:02x}{y:02x}{y:02x}"


def colour():
    rows_ = []
    for name, lt, dk, use in ROLES:
        rows_.append([f'<span style="font-family: var(--mono); font-size: 13.5px; font-weight: 600">--{name}</span>',
                      f'<span style="display: flex; gap: 8px; align-items: center">{_sw(lt)}<span style="font-family: var(--mono); font-size: 13px">{lt}</span></span>',
                      f'<span style="display: flex; gap: 8px; align-items: center">{_sw(dk)}<span style="font-family: var(--mono); font-size: 13px">{dk}</span></span>',
                      esc(use), _ratios(name, "light"), _ratios(name, "dark")])
    tbl = table(["Token", "Light", "Dark", "Used for", "Contrast, light", "Contrast, dark"], rows_, ["150px", "150px", "150px", "auto", "290px", "290px"])
    five = [("Running", "run", "spin"), ("Needs you", "ask", "person"), ("Marker", "marker", None), ("Failed", "err", "x-circle"), ("Selected", "sel", "eye"), ("Pass", "ok", "check-circle")]
    def strip5(f, lab):
        cells = "".join(f'<div style="display: flex; flex-direction: column; align-items: center; gap: 6px; width: 86px"><span style="width: 56px; height: 40px; border-radius: 8px; background: {f(tok(k, "light"))}; display: flex; align-items: center; justify-content: center; color: #fff">'
                        f'{ic(i, 18, sw=2.2) if i else "<b style=\"font-family: var(--mono)\">1</b>"}</span><span style="font-size: 12.5px; color: var(--muted)">{n}</span></div>' for n, k, i in five)
        return f'<div style="display: flex; align-items: center; gap: 8px"><div style="width: 150px; font-size: 13.5px; font-weight: 600">{lab}</div>{cells}</div>'
    sims = col(strip5(lambda x: x, "As designed"), strip5(lambda x: _sim(x, DEUT), "Deuteranopia"), strip5(lambda x: _sim(x, PROT), "Protanopia"), strip5(_gray, "No colour"), gap=10)
    solved = bullets(["<b>Amber vs marker:</b> markers moved from orange to magenta. Amber now means one thing: needs you.",
                      "<b>Blue had four jobs.</b> Now: blue = running only. The primary button is ink. Selected (the step on the device) is violet. Focus is an ink ring with a 2 px gap.",
                      "<b>Colour-blind check:</b> the six status colours, simulated. Amber and magenta stay apart. Running and Selected, and Failed and Pass, drift close in hue, so neither pair relies on hue: each has its own icon and word, and failed also gets a red-tinted fill and heavier border.",
                      "<b>Never colour alone:</b> every state has an icon and a word; endings and skipped stages also change the border (dashed, heavy)."])
    body = (section("Problems in the prototype, and how the tokens solve them", "", card("", row(f'<div style="flex: 1 1 420px">{solved}</div>', sims, gap=40, align="flex-start")))
            + section("Colour roles", "Roles kept from the prototype, values redesigned. Ratios are computed from the hex values. Text pairs need 4.5:1 (AA); borders, icons and the focus ring need 3:1.", tbl))
    return sheet("Colour tokens and contrast", "Light and dark follow the system setting. The phone screenshots keep their own colours in both themes.", body)


def css():
    lt = ";\n".join("  " + p for p in (css_vars("light") + ";" + EXTRA_LIGHT).split(";"))
    dk = ";\n".join("    " + p for p in (css_vars("dark") + ";" + EXTRA_DARK).split(";"))
    sc = ";\n".join("  " + p for p in SCALES.split(";"))
    code = (f"/* LDATm console tokens. Paste into a plain stylesheet. */\n:root {{\n{lt};\n  color-scheme: light dark;\n}}\n\n"
            f"@media (prefers-color-scheme: dark) {{\n  :root {{\n{dk};\n  }}\n}}\n\n:root {{\n{sc};\n}}\n\n"
            "@media (prefers-reduced-motion: reduce) {\n  :root { --dur-fast: 0ms; --dur: 0ms; --dur-slow: 0ms; }\n  .pulse, .caret { animation: none; }\n}\n")
    return sheet("Tokens as CSS custom properties", "One list, light first, dark under prefers-color-scheme. No framework and no build step.",
                 f'<pre style="margin: 0; padding: 20px 22px; background: var(--panel); border: 1px solid var(--line); border-radius: 12px; font-family: var(--mono); font-size: 12.5px; line-height: 1.55; white-space: pre-wrap; word-break: break-all">{esc(code)}</pre>')


# ---------- design sheet: scales ----------
def scales():
    types = [("--fs-3xl", "32 / 1.2 · 750", "Sheet titles only", "Run finished"),
             ("--fs-2xl", "24 / 1.1 · 800", "Verdict word: PASS, FAILED", "PASS"),
             ("--fs-xl", "19–20 / 1.3 · 700", "Form titles in Needs you", "Which “Photo” row?"),
             ("--fs-lg", "17 / 1.35 · 700", "Dialog titles (Runs)", "Runs"),
             ("--fs-md", "15 / 1.45 · 400–650", "Body: timeline, forms, Running now", "Two rows have the same label."),
             ("--fs-sm", "13–14.5 / 1.4 · 400–700", "Panel titles, rows, labels, results", "settled in 0.4 s"),
             ("--fs-xs", "12–12.5 / 1.4 · 600–700", "Meta, tags, captions; never below 12 px", "STEP 4 · turn 2"),
             ("--mono", "12–14 · 600–700", "Run ids, timers, step tags", "demo-001 · waiting 2:14")]
    trows = [[f'<span style="font-family: var(--mono); font-size: 13px">{a}</span>', b, c,
              f'<span style="font-size: {d}; font-weight: {e}; {f}">{esc(s)}</span>'] for (a, b, c, s), d, e, f in zip(types,
              ["32px", "24px", "20px", "17px", "15px", "14px", "12px", "14px"], [750, 800, 700, 700, 400, 400, 600, 700],
              ["", "color: var(--ok)", "", "", "", "color: var(--muted)", "text-transform: uppercase; letter-spacing: .04em; color: var(--muted)", "font-family: var(--mono)"])]
    ttable = table(["Token", "Size / line · weight", "Used for", "Sample"], trows, ["120px", "200px", "auto", "auto"])
    sp = "".join(f'<div style="display: flex; align-items: center; gap: 12px"><span style="font-family: var(--mono); font-size: 13px; width: 70px">--sp-{n}</span>'
                 f'<span style="height: 14px; width: {v}px; background: var(--run); border-radius: 3px"></span><span style="font-size: 13px; color: var(--muted)">{v} px · {u}</span></div>'
                 for n, v, u in [(1, 4, "icon to text"), (2, 8, "rows in a list"), (3, 12, "inside rows"), (4, 16, "panel padding, column gap"), (5, 20, "card padding"), (6, 24, "between groups"), (8, 32, "between sections")])
    rad = "".join(f'<div style="display: flex; flex-direction: column; align-items: center; gap: 6px"><span style="width: 64px; height: 48px; border: 1.5px solid var(--control); border-radius: {v}px; background: var(--panel)"></span>'
                  f'<span style="font-family: var(--mono); font-size: 12.5px">{n} {v}</span><span style="font-size: 12px; color: var(--muted)">{u}</span></div>'
                  for n, v, u in [("--r-sm", 4, "tags"), ("--r-md", 8, "buttons, rows"), ("--r-lg", 12, "panels"), ("--r-xl", 16, "bubbles"), ("--r-pill", 999, "Jump, badges")])
    elev = "".join(f'<div style="display: flex; flex-direction: column; gap: 8px; align-items: center"><span style="width: 120px; height: 64px; border-radius: 12px; background: var(--panel); {s}"></span>'
                   f'<span style="font-family: var(--mono); font-size: 12.5px">{n}</span><span style="font-size: 12px; color: var(--muted); text-align: center; max-width: 150px">{u}</span></div>'
                   for n, s, u in [("flat", "border: 1px solid var(--line)", "rows, chips"), ("--shadow-1", "border: 1px solid var(--line); box-shadow: var(--shadow-1)", "panels"),
                                   ("--shadow-2", "box-shadow: var(--shadow-2)", "run menu, Jump to latest")])
    motion = table(["Token", "Value", "Used for", "Under reduced motion"], [
        ['<span style="font-family: var(--mono)">--dur-fast</span>', "120 ms, --ease", "Hover and pressed colours", "Same; colour changes aren't motion"],
        ['<span style="font-family: var(--mono)">--dur</span>', "200 ms, --ease", "A new timeline row fades in and rises 4 px; whole-turn text appears", "No fade, no rise: it is just there"],
        ['<span style="font-family: var(--mono)">--dur-slow</span>', "320 ms, --ease", "Run menu opens; Needs you panel turns amber", "Instant"],
        ['<span style="font-family: var(--mono)">pulse</span>', "1.6 s, repeating", "The running dot in Running now", "A steady dot with a static 3 px ring"],
        ['<span style="font-family: var(--mono)">caret</span>', "1 s steps, repeating", "Word-by-word model text", "A steady bar"],
        ['<span style="font-family: var(--mono)">--ease</span>', "cubic-bezier(.2, 0, 0, 1)", "Everything: fast start, soft stop", "n/a"],
        ["Scrolling", "Following jumps, never animates", "New rows while following", "Same"],
    ], ["150px", "220px", "auto", "auto"])
    calm = bullets(["Rows are only ever added at the bottom. Nothing above them changes height, so the page never jumps.",
                    "While you are scrolled up, new rows don't move what you are reading; the Jump to latest button counts them.",
                    "At most one row animation runs at a time; rows that arrive in a burst (more than 4 a second) appear with no animation.",
                    "Timers tick once a second in tabular figures, so their width never changes."])
    body = (section("Type", "System fonts only: nothing loads from the network. -apple-system / Segoe UI / Roboto for text, ui-monospace / SF Mono / Menlo for ids and timers.", ttable)
            + grid(3, [section("Spacing", "A 4 px base.", card("", col(sp, gap=10))), section("Radius", "", card("", row(rad, gap=18))),
                       section("Elevation", "Almost flat. Shadows only for what floats.", card("", row(elev, gap=18)))], gap=28)
            + section("Motion", "", motion) + section("Staying calm while rows stream in", "", card("", calm)))
    return sheet("Type, spacing, radius, elevation, motion", "", body)


# ---------- design sheet: components ----------
def controls(theme):
    states = ["default", "hover", "focus", "pressed", "disabled"]
    kinds = [("primary", "Send answer", "send"), ("secondary", "Start", "play"), ("danger", "Stop run", "square"), ("quiet", "Follow newest", None), ("onask", "Go to the form", "arrow-down")]
    head = "".join(f'<div style="font-size: 12.5px; color: var(--muted)">{s}</div>' for s in states)
    brows = []
    for k, l, i in kinds:
        cells = "".join(f'<div style="{"background: var(--ask); padding: 8px; border-radius: 8px; display: inline-flex" if k == "onask" else ""}">{btn(l, k, i, state=None if s == "default" else s)}</div>' for s in states)
        brows.append(f'<div style="font-size: 13.5px; font-weight: 600">{k}</div>{cells}')
    btns = f'<div style="display: grid; grid-template-columns: 110px repeat(5, minmax(0, 1fr)); gap: 14px 16px; align-items: center"><div></div>{head}{"".join(brows)}</div>'
    segs = row(stack_label("default", seg(["iOS", "Android"], 0)), stack_label("other picked", seg(["iOS", "Android"], 1)),
               stack_label("focus on an item", seg(["Before", "After"], 0, focus_idx=1)), stack_label("with icons, full width", f'<div style="width: 280px">{seg([("Live", "live"), ("What the agent saw", "camera")], 1, full=True)}</div>'), gap=28)
    sw = row(stack_label("default", f'<div style="width: 420px">{run_switcher()}</div>'), stack_label("another run needs you", f'<div style="width: 480px">{run_switcher(needs_other=1)}</div>'),
             stack_label("open", f'<div style="width: 420px">{run_switcher(open_=True)}</div>'), gap=28)
    cn = row(stack_label("Live", conn("live")), stack_label("Reconnecting", conn("reconnecting")), stack_label("No signal", conn("nosignal")), gap=28)
    ch = grid(3, [stack_label("default", choice(1, "Row 1 · the upper “Photo”")), stack_label("hover", choice(1, "Row 1 · the upper “Photo”", state="hover")),
                  stack_label("selected", choice(1, "Row 1 · the upper “Photo”", sel=True)), stack_label("focus", choice(1, "Row 1 · the upper “Photo”", state="focus")),
                  stack_label("error", choice(1, "Row 1 · the upper “Photo”", state="error")), stack_label("no marker (review)", choice(0, "Send it back", "The run is marked failed, with your reason.", marker=False))], gap=14)
    ta = grid(3, [stack_label("default", textarea("x1", "", "For example: the one that opens the library", 2)), stack_label("focus", textarea("x2", "the one that opens the library", "", 2, state="focus")),
                  stack_label("error", textarea("x3", "", "What should change", 2, state="error"))], gap=14)
    msgs = grid(3, [stack_label("Form error, by the send button", send_footer("Send answer", err="Pick a row, or say which one in your own words.")),
                    stack_label("Send failed", send_footer("Send answer", err="Not sent: the console’s server didn’t answer. Your answer is kept. Try again.")),
                    stack_label("Jump to latest (floats over the timeline)", f'<div style="position: relative; height: 70px; background: var(--sunken); border-radius: 10px">{jump(3)}</div>')], gap=14)
    body = (section("Buttons", "One primary per view. Heights: 40 px on wide and medium, 44 px on narrow. Hover darkens, pressed sinks 1 px, focus adds the ink ring, disabled fades to 42% and says why nearby.", card("", btns))
            + grid(2, [section("Segmented controls", "A raised thumb and bold label mark the pick, not colour.", card("", segs)),
                       section("Connection", "Dot and word for Live; dashed pill for Reconnecting; red pill with an icon for No signal.", card("", cn))], gap=28)
            + section("Run switcher (opens the run menu)", "", card("", sw))
            + section("Choice rows", "The number disc repeats the marker on the screenshot: same colour, same number.", card("", ch))
            + section("Text areas", "", card("", ta)) + section("Messages and the floating button", "", card("", msgs)))
    return sheet(f"Components: controls · {theme}", "Every control in its states: default, hover, focus, pressed, disabled, selected, error.", body)


def status(theme):
    chips = grid(4, [f'<ul style="margin: 0; padding: 0">{chip(3, "Author", s, f)}</ul>' for s, f in [
        ("waiting", ""), ("running", "turn 2 · 5 device steps"), ("needs", "Which “Photo” row?"), ("done", "4 turns · 8 steps"),
        ("skipped", "no route to work out"), ("failed", "turn cap: 40 of 40"), ("crashed", "SDK error"), ("infra", "API usage limit"),
        ("stopped", "while it waited for you"), ("refused", "entry check failed"), ("notreached", "")]] + [
        f'<ul style="margin: 0; padding: 0; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 4px; width: 330px">{"".join(chip(i + 1, STAGES[i], s, "", True) for i, s in enumerate(["done", "skipped", "needs", "waiting", "waiting"]))}</ul>'], gap=12)
    nows = col(now("idle", "No run is open. Pick one from the run menu, or press Start.").replace("margin: 10px 16px 0", "margin: 0"),
               now("running", "<b>Author:</b> tap “New note”", "1:12").replace("margin: 10px 16px 0", "margin: 0"),
               now("needs", "<b>Author</b> is paused: Which “Photo” row?", "waiting 2:14").replace("margin: 10px 16px 0", "margin: 0"),
               now("pass", "<b>PASS.</b> 6 of 6 replay steps passed, and you approved the result.", "11:06").replace("margin: 10px 16px 0", "margin: 0"),
               now("failed", "<b>Author</b> used all 40 model turns without finishing the script.").replace("margin: 10px 16px 0", "margin: 0"),
               now("infra", "<b>Author</b> was stopped: the API's usage limit was reached.", sub="Not the test's fault. Don't start more runs until it's fixed.").replace("margin: 10px 16px 0", "margin: 0"),
               now("crashed", "<b>Author</b> crashed: the SDK raised an error.", sub="A fault in the runner, not in the test. See the log.").replace("margin: 10px 16px 0", "margin: 0"),
               now("stopped", "You stopped the run in <b>Author</b>, while it waited for you.").replace("margin: 10px 16px 0", "margin: 0"),
               now("refused", "The entry check failed: the app file isn't where intake said it is.", sub="No model call was made. Nothing was spent.").replace("margin: 10px 16px 0", "margin: 0"), gap=10)
    tl = grid(2, [
        col(stack_label("separator", sep("Resolve skipped", "no route to work out for this test")),
            stack_label("model, thinking folded", model("I'm starting on the notes list. First I'll open a new note.", 1, thinking=True, width="100%")),
            stack_label("model, thinking open", model("I'm starting on the notes list. First I'll open a new note.", 1, thinking=True, think_open=True, width="100%")),
            stack_label("model, writing word by word", model("Two rows have the same label, “Photo”, and", 2, stream="word", width="100%")),
            stack_label("model, writing a whole turn", model("", 2, stream="turn", partial_rows=2, width="100%")),
            stack_label("your answer", person("Row 1.")), gap=14),
        col(stack_label("device step", step(3, "act", "type “Groceries” into Title", "settled in 0.3 s")),
            stack_label("device step, hover", step(3, "act", "type “Groceries” into Title", "settled in 0.3 s", hover=True)),
            stack_label("device step, focus", step(3, "act", "type “Groceries” into Title", "settled in 0.3 s", focus=True)),
            stack_label("device step, selected (shown on the device)", step(4, "act", "tap “Add attachment”", "settled in 0.5 s", sel=True)),
            stack_label("device step, in progress", step(6, "act", "tap “Photo” (row 1)", state="pending")),
            stack_label("refused tool call", step(12, "act", "tap “Delete all”", "refused · the rules don't allow it", state="refused")),
            stack_label("file", filerow("Replay script written", "6 steps · runs with no model")),
            stack_label("replay step: pass, fail, selected", col(replay(3, 6, "Tap “Add attachment”"), replay(4, 6, "Tap “Photo” (row 1)", "fail"), replay(6, 6, "Check “Groceries” is first", sel=True), gap=6)),
            stack_label("wait: open, then answered", col(wait("Which “Photo” row?", "waiting 2:14"), wait("Which “Photo” row?", "answered after 2:31", False), gap=6)), gap=14)], gap=28)
    verd = grid(3, [verdict("pass", "PASS", "Run finished · demo-001", ["6 of 6 replay steps passed, with no model used", "You approved the result"]),
                    verdict("failed", "FAILED", "Turn cap reached · in Author", ["The model used all 40 turns it was allowed."], "look at the last steps for a loop."),
                    verdict("infra", "STOPPED", "Stopped by infrastructure · in Author", ["The API's usage limit was reached."], "don't start more runs until it's fixed.")], gap=14)
    mk = row(phone("sheet", 170, asks=["opt0", "opt1"], label="Ask markers"), phone("edit-title", 170, box="attach", label="Act target"),
             bullets(["<b>Ask markers:</b> box plus a numbered disc in the gutter.", "<b>Act target:</b> box only.", "Text equivalent for each: “Marker 1: upper Photo row”."]), gap=32, align="flex-start")
    body = (section("Stage chips", "Eleven states. Each has its own icon and word; the five endings also change the border. On narrow screens the chip keeps the icon and the name.", chips)
            + section("Running now", "One line. Blue with a pulse while it runs, solid amber with a hand when it needs you, and one tone per ending.", card("", nows))
            + section("Timeline rows", "", card("", tl)) + section("Final blocks", "", verd) + section("Markers", "", card("", mk)))
    return sheet(f"Components: status, timeline, markers · {theme}", "", body)


# ---------- notes ----------
def interaction():
    cards = [
        ("Scrolling and following", ["The timeline follows the newest row while you are at the bottom.",
                                     "Scroll up by more than 48 px and it stops following. The header's “Following” goes away.",
                                     "New rows then collect under a floating <b>Jump to latest · N new</b>. Click it, or press " + kbd("End") + " in the timeline, to go back down and follow again.",
                                     "Nothing above you ever changes height, so what you are reading stays put."]),
        ("Clicking a step", ["A click on a device step or replay step selects it (violet) and shows its screen under What the agent saw.",
                             "Act steps open on Before, with the target marked; After is one click away.",
                             "While a step is picked, the Device panel stops following, and the timeline header says <b>Device shows step 4 · Follow newest</b>.",
                             "Follow newest, Esc in the timeline, or switching to Live clears the pick."]),
        ("When a wait opens", ["The stage chip, Running now and the Needs you panel turn amber together, in one 320 ms step (instant under reduced motion).",
                               "The tab title gets <b>● Needs you</b>, and the run menu sorts the run to the top.",
                               "The Device panel shows the screen the question is about, unless you have picked a step: then it waits for you.",
                               "On narrow screens Running now carries a full-width <b>Go to the form</b> button."]),
        ("Focus", ["Focus never moves on its own while you are typing, or when focus is in another region.",
                   "If focus was on nothing (the page itself), it moves to the new form's title, which says what is asked.",
                   "<b>Go to the form</b> (or " + kbd("N") + ") moves focus to the form's title. After Send, focus goes to the confirmation line.",
                   "Every focusable thing shows the ink ring with a 2 px gap. It is never removed."]),
    ]
    order = bullets(["Skip link: <b>Skip to Needs you</b>, first in the page.", "Top bar: run menu, Stop run, Start.", "Running now: Go to the form (when shown).",
                     "Needs you: the form's fields, then Send, then Your earlier steps.", "Device: platform, Live or saved, Before or After.",
                     "Timeline: one tab stop. " + kbd("↑") + " " + kbd("↓") + " move between rows, " + kbd("Return") + " shows a row's screen, " + kbd("Home") + " / " + kbd("End") + " jump.",
                     "The page's source order is Needs you, then Device, then Timeline: the narrow order. Wide and medium place them in columns with CSS grid areas, so the most important region is always first for keyboard and screen readers."])
    keys = table(["Key", "Where", "Does"], [
        [kbd("N"), "Anywhere but a text field", "Go to the Needs you form (same as the button)"],
        [kbd("End"), "Timeline", "Jump to latest and follow again"],
        [kbd("Esc"), "Run menu / timeline", "Close the menu / clear the picked step"],
        [kbd("↑") + " " + kbd("↓") + " " + kbd("Return"), "Run menu, timeline", "Move and open"],
        [kbd("←") + " " + kbd("→"), "Segmented controls", "Change the pick"],
    ], ["150px", "220px", "auto"])
    ann = table(["Event", "Announced as", "How"], [
        ["A wait opens", "“Needs you: Author is paused. Which ‘Photo’ row?”", "Assertive, once per wait"],
        ["The run ends", "“Run finished: PASS.” / “Run failed in Author: turn cap reached.”", "Polite, once"],
        ["Connection lost", "“No signal. Trying to reconnect.”", "Polite, after 15 s without the stream, not on short blips"],
        ["Connection back", "“Live again.”", "Polite, only after No signal was said"],
        ["Send failed", "The error text", "Assertive (role=alert in the footer)"],
        ["Timeline rows", "Not announced", "role=log with aria-live off; read on demand"],
    ], ["170px", "auto", "300px"])
    rate = cap("At most one announcement every 2 s. If several queue up, only the newest of each kind is said.")
    labels = bullets(["<b>Stage chip:</b> “Stage 3, Author: needs you. Which ‘Photo’ row?”",
                      "<b>Marker:</b> “Marker 1: upper Photo row.” The choice row says the same, so the link is spoken, not only seen.",
                      "<b>Segmented control:</b> a group named Platform, Screen or Before or after; each button has aria-pressed.",
                      "<b>Device step row:</b> “Step 4, act: tap ‘Add attachment’. Settled in 0.5 s. Shows its screen on the device.”",
                      "<b>Live view:</b> “Live simulator screen, view only.” Saved: “What the agent saw at step 4, before the tap.”",
                      "<b>Icon-only buttons</b> (narrow Start, close): an aria-label each."])
    contrast = bullets(["Every text pair passes WCAG 2.2 AA in both themes; the ratios are on the Colour sheet.",
                        "Borders of inputs and controls, icons and the focus ring are 3:1 or more.",
                        "No state relies on colour: each has an icon and a word, and endings change the border.",
                        "Touch targets are 44 px on narrow screens."])
    body = (grid(2, [card(t, bullets(b)) for t, b in cards], gap=20)
            + grid(2, [section("Focus order", "", card("", order)), section("Keyboard shortcuts", "Kept to two letters, and off while typing.", keys)], gap=28)
            + grid(2, [section("What a screen reader announces", "", col(ann, rate)), col(section("Labels", "", card("", labels)), section("Contrast and colour", "", card("", contrast)), gap=28)], gap=28))
    return sheet("Interaction, keyboard and screen readers", "Short rules per behaviour.", body)


CHANGES = [
    ("Colour", "Markers move from orange (#d9480f) to magenta.", "Orange sat next to amber; markers and “needs you” mean different things."),
    ("Colour", "Blue now means running only.", "It also meant primary, selected and focus, so nothing stood out."),
    ("Colour", "The primary button is ink (near black; near white in dark).", "Takes primary off blue; one primary per view stays obvious."),
    ("Colour", "Selected (the step on the device) is violet, with an eye icon.", "Separates “what you picked” from “what is running”, and ties the row to the device caption."),
    ("Colour", "Focus is an ink ring with a 2 px gap, on every control.", "Visible on any fill; not confused with selected or running."),
    ("Colour", "Needs you uses a solid amber fill, not a pale tint, in the chip, Running now and the panel header.", "Readable from across the room in under two seconds."),
    ("Colour", "New tokens: control, ask-text, ask-line, infra, infra-bg, sel, sel-bg, marker-ink, primary, primary-ink.", "Every pair is now checked for contrast, in both themes."),
    ("Colour", "All values are new; the roles are kept.", "The old values weren't checked for contrast or colour blindness."),
    ("Type", "A defined scale: 12, 13, 14.5, 15, 17, 20, 24, 32; ids and timers in monospace with tabular figures.", "The prototype had no scale; timers changed width as they ticked."),
    ("Top bar", "The “prototype” chip and the “Model text word by word” switch are gone.", "Prototype-only. Model text gets decided on its own sheet (11)."),
    ("Top bar", "The run name becomes a button that opens the run menu, with an amber count when another run needs you.", "Section 6.3, without adding a column."),
    ("Top bar", "Start is secondary while a run is going and primary once it ends. Stop run is a red outline with a square icon.", "One primary per view."),
    ("Top bar", "Connection: dot and word for Live, a dashed pill for Reconnecting, a red pill for No signal.", "State by shape and word, not colour alone."),
    ("Stage strip", "Each chip shows its number, name, an icon and a state word; the fact goes on a second line.", "State was colour only."),
    ("Stage strip", "Skipped has a dashed outline; later stages after an ending read Not reached.", "So skipped and unreached stages never look like they are still to come."),
    ("Stage strip", "The stage where a run ended keeps its ending state (failed, crashed, stopped, refused, stopped by infrastructure).", "Fixes the gap in screenshot 08, where Author went back to waiting."),
    ("Stage strip", "On narrow screens chips keep the icon and name only.", "Five chips fit in 375 px; the fact is in Running now."),
    ("Running now", "Labelled RUNNING NOW / NEEDS YOU / FINISHED, with an icon and the elapsed or waiting time on the right.", "Says the state in words, and how long."),
    ("Running now", "When it needs you, a dark “Go to the form” button on amber; full width on narrow.", "A bigger, clearer target."),
    ("Device", "The two segmented controls get a raised thumb instead of a black fill; Live / What the agent saw is full width with icons.", "Quieter, and the pick isn't shown by colour."),
    ("Device", "Before / After control for act steps.", "Section 6.2: the prototype switched by itself."),
    ("Device", "Saved screens get a thin print-like outline; Live gets a black bezel, a LIVE badge and View only.", "Tell live from saved at a glance."),
    ("Device", "Ask marker numbers move into the frame's gutter, joined to their box by a line; boxes sit 4 px outside the element.", "Markers must never hide the element."),
    ("Device", "Caption: step tag, title, result and settle time.", "Section 6.2 captions."),
    ("Timeline", "Rows get a step number, and the result moves under the detail when space is short.", "Narrow rows were squeezed into three lines."),
    ("Timeline", "Model bubbles show the turn number; Thinking shows how long it is (“· 3 sentences”).", "Helps decide whether to open it."),
    ("Timeline", "Wait rows: amber with a hand icon while open; quiet with “answered after …” once closed.", "Only the open wait is loud."),
    ("Timeline", "Header shows “Following”, or “Device shows step 4 · Follow newest”.", "Says why the device stopped moving."),
    ("Timeline", "Jump to latest becomes a dark floating pill with a count of new rows.", "Visible over any row, and says how much was missed."),
    ("Timeline", "Final blocks for every ending: an icon, a big word (PASS, FAILED, STOPPED, CRASHED, NOT STARTED), the reason and what to do next.", "Section 6.1."),
    ("Needs you", "Header turns solid amber with a hand icon; the panel gets an amber ring.", "The one place to act is unmistakable."),
    ("Needs you", "Send stays in a fixed footer; the form scrolls above it.", "Keeps Send in view however long the form is."),
    ("Needs you", "Form errors show above Send, and the fields they're about get a red border.", "The message is always in view, even when the form scrolls."),
    ("Needs you", "Ask: the screenshot copy is cropped to the question, with Show whole screen.", "Keeps the marks big in a 380 px column."),
    ("Needs you", "Choice rows repeat the marker number in the same magenta disc.", "Links each row to its mark."),
    ("Needs you", "Review: the facts get check icons on a tinted block; Send it back says what it does.", "Clear consequence before you send."),
    ("Needs you", "“Your earlier steps in this run” folds into a line at the bottom, with a count.", "Saves height for the form."),
    ("Needs you", "Empty state: an icon, “Nothing needs you right now.”, and that the panel turns amber when it does. One line on medium and narrow.", "Sets the expectation; saves space where the form sits above the timeline."),
    ("Medium", "The ask's screenshot sits beside the choices.", "The form is wide and short there, above the timeline."),
    ("Narrow", "Top bar: two rows; the brand becomes the mark only, Stop gets a word, Start an icon.", "Fits 375 px with 44 px targets."),
    ("Motion", "Rows fade in over 200 ms; the running dot pulses; everything is still under reduced motion.", "Calm streaming, section 4."),
    ("Copy", "“Start again” after a run ends; “Approve and start”, “Send answer”, “Send decision” kept.", "Plain words, kept short."),
]


def changes():
    trs = [[f'<span style="font-family: var(--mono); font-size: 13px; color: var(--muted)">{i}</span>', f'<b style="font-weight: 650">{a}</b>', esc(c), esc(r),
            '<span style="display: flex; gap: 12px; font-size: 13px; color: var(--muted)"><label style="display: flex; gap: 4px; align-items: center"><input type="checkbox"> Yes</label>'
            '<label style="display: flex; gap: 4px; align-items: center"><input type="checkbox"> No</label></span>'] for i, (a, c, r) in enumerate(CHANGES, 1)]
    return sheet("Change list", "Every change from the prototype, with its reason. The layout's structure is unchanged at all three widths. Tick yes or no per line.",
                 table(["#", "Area", "Change", "Reason", "Accept?"], trs, ["48px", "120px", "auto", "auto", "130px"]))


def proposals():
    props = [
        ("P1 · One cost figure per run", "Show the run's model cost as one fact: in the Author chip when the stage ends (“4 turns · $[cost]”), and in the run menu. No chart.",
         "Cost limits are one of the ways a run fails; seeing the number makes that ending make sense."),
        ("P2 · Start is off after an infrastructure stop", "After a usage-limit or sign-in stop, Start stays disabled, with the reason beside it, until the person confirms it's fixed.",
         "The brief says no further runs should start until it's fixed. Disabling is stronger than saying it; the owner may want only the words."),
        ("P3 · A pinned Needs you bar on narrow screens", "When the person scrolls past the form on a phone, a slim amber bar stays at the bottom: “Needs you · Go to the form”.",
         "Changes what stays put on narrow, so it's a proposal. Running now already scrolls away there."),
        ("P4 · Source order follows the narrow layout", "Needs you, then Device, then Timeline, in the page's source; CSS grid places them in columns on wide and medium.",
         "Keyboard and screen-reader order then matches priority. The visual layout doesn't change, but a builder needs to know."),
    ]
    qs = [
        "Model text: word by word, or whole turns? Both are drawn on sheet 11.",
        "Is “you stopped it” a failed ending or a neutral one? The brief lists it under both; I drew it as neutral (Stopped by you).",
        "Should an infrastructure stop disable Start (P2), or only say not to start?",
        "Does a run's start time show as a clock time (10:42) or how long ago (12 min ago) in the run menu? I used clock time.",
        "Which names does the run menu show for devices: the simulator's model name (Pixel, iPad) or only the platform? I used both.",
        "Do earlier runs stay in the run menu forever, or only today's? I drew five runs with no paging.",
        "Is “N” a safe shortcut, given screen readers' own single-letter keys in browse mode? It only works when focus is in the page's application parts.",
        "The cost limit, time limit and turn cap are shown in square brackets where the real value goes. Are those values known to the console?",
        "The made-up app's screens use their own light colours in dark mode, as a real screenshot would. Confirm that's wanted.",
    ]
    pc = grid(2, [card(t, f'<div style="font-size: 15px">{esc(w)}</div><div style="font-size: 13.5px; color: var(--muted)"><b>Why:</b> {esc(y)}</div>') for t, w, y in props], gap=20)
    qn = card("", '<ol style="margin: 0; padding-left: 22px; font-size: 15px; line-height: 1.5">' + "".join(f'<li style="margin: 6px 0">{esc(x)}</li>' for x in qs) + "</ol>")
    return sheet("Proposals and open questions", "Proposals go beyond the approved layout or the brief, so they are not in the main mockups.",
                 section("Proposals", "", pc) + section("Open questions", "Things I had to assume.", qn))
