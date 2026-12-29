"""Regions of the LDATm console and the sample run's timeline."""
from kit import ic, btn, seg, tag, label, esc
from screens import phone, IPHONE


def q(s):
    return f"“{s}”"


# ---------------- top bar ----------------
def logo():
    return ('<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true" style="flex: none; display: block">'
            '<rect x="2" y="2" width="20" height="20" rx="6" fill="var(--ink)"/>'
            '<path d="M7 8h10M7 12h7M7 16h4" stroke="var(--panel)" stroke-width="2.2" stroke-linecap="round"/></svg>')


def conn(state="live", compact=False):
    if state == "live":
        return ('<div role="status" style="display: inline-flex; align-items: center; gap: 7px; font-size: 13.5px; color: var(--muted); flex: none">'
                '<span style="width: 8px; height: 8px; border-radius: 4px; background: var(--ok); box-shadow: 0 0 0 3px var(--ok-bg)"></span>'
                f'{"" if compact else "Live"}</div>')
    if state == "reconnecting":
        return ('<div role="status" style="display: inline-flex; align-items: center; gap: 6px; font-size: 13.5px; color: var(--ink); '
                'padding: 4px 10px; border-radius: 999px; border: 1px dashed var(--control); flex: none">'
                f'{ic("refresh", 15)}{"" if compact else "Reconnecting…"}</div>')
    return ('<div role="status" style="display: inline-flex; align-items: center; gap: 6px; font-size: 13.5px; font-weight: 600; color: var(--err); '
            'padding: 4px 10px; border-radius: 999px; border: 1.5px solid var(--err); background: var(--err-bg); flex: none">'
            f'{ic("signal-off", 15)}{"" if compact else "No signal"}</div>')


def run_switcher(run=True, needs_other=0, full=False, open_=False, run_id="demo-001", sub="Notes · iPhone simulator · iOS"):
    if run:
        body = (f'<span style="font-family: var(--mono); font-weight: 700; font-size: 13.5px; white-space: nowrap; flex: none">{esc(run_id)}</span>'
                f'<span style="color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0">{esc(sub)}</span>')
    else:
        body = '<span style="color: var(--muted)">No run open</span>'
    pill = ""
    if needs_other:
        pill = (f'<span style="display: inline-flex; align-items: center; gap: 4px; background: var(--ask); color: var(--ask-ink); font-size: 12px; '
                f'font-weight: 700; padding: 2px 8px 2px 6px; border-radius: 999px; flex: none">{ic("person", 13, sw=2.2)}{needs_other} other needs you</span>')
    st = "box-shadow: 0 0 0 2px var(--ink); " if open_ else ""
    w = "width: 100%; " if full else "max-width: 560px; min-width: 0; "
    return (f'<button type="button" class="fx" aria-haspopup="dialog" aria-expanded="{"true" if open_ else "false"}" '
            f'style="{st}{w}height: {44 if full else 38}px; display: inline-flex; align-items: center; gap: 10px; padding: 0 10px 0 12px; '
            f'background: var(--panel); border: 1px solid var(--control); border-radius: 8px; font-size: 14px; text-align: left">'
            f'{ic("list", 16)}{body}<span style="flex: 1 1 auto"></span>{pill}{ic("chev-down", 16)}</button>')


def topbar(layout="wide", run=True, connstate="live", running=True, needs_other=0, start="secondary", start_state=None, open_=False,
           run_id="demo-001", sub="Notes · iPhone simulator · iOS", start_label="Start"):
    if layout == "narrow":
        stop = btn("Stop", "danger", "square", h=44, aria="Stop run", extra="padding: 0 12px") if running else ""
        startb = btn("", start, "play", h=44, aria=start_label, state=start_state)
        return (f'<header style="background: var(--panel); border-bottom: 1px solid var(--line); padding: 8px 12px 10px; display: flex; flex-direction: column; gap: 8px; flex: none">'
                f'<div style="display: flex; align-items: center; gap: 10px; height: 44px">{logo()}'
                f'<div style="font-size: 15px; font-weight: 700; flex: 1 1 auto"><span style="position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0)">LDATm console</span></div>{conn(connstate)}{stop}{startb}</div>'
                f'{run_switcher(run, needs_other, True, open_, run_id, sub)}</header>')
    stop = btn("Stop run", "danger", "square") if running else ""
    return (f'<header style="background: var(--panel); border-bottom: 1px solid var(--line); height: 60px; padding: 0 16px; display: flex; '
            f'align-items: center; gap: 14px; flex: none">{logo()}<div style="font-size: 15px; font-weight: 700; white-space: nowrap">LDATm console</div>'
            f'<div style="width: 1px; height: 24px; background: var(--line); flex: none"></div>'
            f'{run_switcher(run, needs_other, False, open_, run_id, sub)}<div style="flex: 1 1 auto"></div>'
            f'{conn(connstate)}{stop}{btn(start_label, start, "play", state=start_state)}</header>')


# ---------------- stage strip ----------------
STAGES = ["Intake", "Resolve", "Author", "Replay", "Report"]
CHIP = {
    # state: (icon, word, box style, word colour, word weight)
    "waiting": ("dots-circle", "Waiting", "background: var(--panel); border: 1px solid var(--line)", "var(--muted)", 500),
    "running": ("spin", "Running", "background: var(--run-bg); border: 1.5px solid var(--run)", "var(--run-ink)", 600),
    "needs": ("person", "Needs you", "background: var(--ask); border: 1.5px solid var(--ask-line)", "var(--ask-ink)", 700),
    "done": ("check-circle", "Done", "background: var(--panel); border: 1px solid var(--line)", "var(--ok)", 600),
    "skipped": ("skip", "Skipped", "background: transparent; border: 1px dashed var(--control)", "var(--muted)", 500),
    "failed": ("x-circle", "Failed here", "background: var(--err-bg); border: 1.5px solid var(--err)", "var(--err)", 700),
    "crashed": ("bolt", "Crashed here", "background: var(--err-bg); border: 1.5px dashed var(--err)", "var(--err)", 700),
    "infra": ("plug-off", "Stopped here", "background: var(--infra-bg); border: 1.5px solid var(--infra)", "var(--infra)", 700),
    "stopped": ("square", "Stopped by you", "background: var(--sunken); border: 1.5px solid var(--ink)", "var(--ink)", 700),
    "refused": ("ban", "Refused", "background: var(--sunken); border: 1.5px solid var(--control)", "var(--ink)", 700),
    "notreached": ("dots-circle", "Not reached", "background: transparent; border: 1px dashed var(--line)", "var(--muted)", 500),
}


def chip(n, name, state, fact="", compact=False, extra_cls=""):
    icn, word, box, col, wt = CHIP[state]
    aria = f"Stage {n}, {name}: {word}" + (f". {fact}" if fact else "")
    namecol = "var(--ask-ink)" if state == "needs" else ("var(--muted)" if state in ("skipped", "notreached", "waiting") else "var(--ink)")
    if compact:
        return (f'<li aria-label="{esc(aria)}" style="{box}; border-radius: 10px; height: 54px; display: flex; flex-direction: column; '
                f'align-items: center; justify-content: center; gap: 3px; min-width: 0; list-style: none">'
                f'<span style="color: {col}">{ic(icn, 17, sw=2.1 if state == "needs" else 1.9)}</span>'
                f'<span style="font-size: 11.5px; font-weight: {700 if state == "needs" else 600}; color: {namecol}">{name}</span></li>')
    factcol = "var(--ask-ink)" if state == "needs" else "var(--muted)"
    pulse = ""
    return (f'<li aria-label="{esc(aria)}" class="{extra_cls}" style="{box}; border-radius: 10px; padding: 9px 12px 10px; min-width: 0; list-style: none; display: flex; flex-direction: column; gap: 2px">'
            f'<div style="display: flex; align-items: center; gap: 8px">'
            f'<span style="font-family: var(--mono); font-size: 12px; color: {factcol}">{n}</span>'
            f'<span style="font-size: 14.5px; font-weight: 650; color: {namecol}">{name}</span><span style="flex: 1 1 auto"></span>'
            f'<span style="display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; font-weight: {wt}; color: {col}; white-space: nowrap">{ic(icn, 15, sw=2.1)}{word}</span></div>'
            f'<div style="font-size: 12.5px; color: {factcol}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-height: 18px">{esc(fact) if fact else "&nbsp;"}</div>{pulse}</li>')


def strip(states, layout="wide"):
    compact = layout == "narrow"
    cells = "".join(chip(i + 1, STAGES[i], s[0], s[1] if len(s) > 1 else "", compact) for i, s in enumerate(states))
    pad = "10px 12px 0" if compact else "12px 16px 0"
    gap = 4 if compact else 8
    return (f'<nav aria-label="Stages" style="padding: {pad}; flex: none"><ol style="margin: 0; padding: 0; display: grid; '
            f'grid-template-columns: repeat(5, minmax(0, 1fr)); gap: {gap}px">{cells}</ol></nav>')


# ---------------- running now ----------------
def now(kind, text, right="", layout="wide", sub=""):
    narrow = layout == "narrow"
    m = "10px 12px 0" if narrow else "10px 16px 0"
    if kind == "running":
        dot = '<span class="pulse" style="width: 10px; height: 10px; border-radius: 5px; background: var(--run); flex: none"></span>'
        return (f'<div role="status" style="margin: {m}; min-height: 48px; padding: 8px 16px; display: flex; align-items: center; gap: 12px; '
                f'background: var(--run-bg); border: 1px solid var(--run); border-radius: 10px; flex: none; flex-wrap: wrap">{dot}'
                f'<span style="font-size: 12px; font-weight: 700; letter-spacing: .03em; text-transform: uppercase; color: var(--run-ink); flex: none">Running now</span>'
                f'<span style="font-size: 15px; color: var(--ink); flex: 1 1 200px; min-width: 0">{text}</span>'
                f'<span style="font-family: var(--mono); font-size: 13px; color: var(--run-ink); flex: none">{right}</span></div>')
    if kind == "needs":
        go = btn("Go to the form", "onask", "arrow-down", h=44 if narrow else 36, full=narrow)
        return (f'<div role="alert" style="margin: {m}; min-height: 56px; padding: 8px 10px 8px 14px; display: flex; align-items: center; gap: 12px; '
                f'background: var(--ask); color: var(--ask-ink); border: 1.5px solid var(--ask-line); border-radius: 10px; flex: none; flex-wrap: wrap">'
                f'<span style="width: 32px; height: 32px; border-radius: 16px; background: var(--ask-ink); color: var(--ask); display: flex; align-items: center; justify-content: center; flex: none">{ic("hand", 18, sw=2)}</span>'
                f'<span style="font-size: 15px; font-weight: 800; letter-spacing: .01em; flex: none">Needs you</span>'
                f'<span style="font-size: 15px; font-weight: 500; flex: 1 1 220px; min-width: 0">{text}</span>'
                f'<span style="font-family: var(--mono); font-size: 13px; font-weight: 600; flex: none">{right}</span>{go}</div>')
    tones = {
        "idle": ("background: var(--panel); border: 1px solid var(--line)", "var(--muted)", "dots-circle", "Nothing running"),
        "pass": ("background: var(--ok-bg); border: 1.5px solid var(--ok)", "var(--ok)", "check-circle", "Finished"),
        "failed": ("background: var(--err-bg); border: 1.5px solid var(--err)", "var(--err)", "x-circle", "Failed"),
        "crashed": ("background: var(--err-bg); border: 1.5px dashed var(--err)", "var(--err)", "bolt", "Crashed"),
        "infra": ("background: var(--infra-bg); border: 1.5px solid var(--infra)", "var(--infra)", "plug-off", "Stopped"),
        "stopped": ("background: var(--sunken); border: 1.5px solid var(--ink)", "var(--ink)", "square", "Stopped"),
        "refused": ("background: var(--sunken); border: 1.5px solid var(--control)", "var(--ink)", "ban", "Not started"),
    }
    box, col, icn, word = tones[kind]
    subh = f'<span style="font-size: 13.5px; color: var(--muted); flex: 1 1 100%; padding-left: 30px">{sub}</span>' if sub else ""
    return (f'<div role="status" style="margin: {m}; min-height: 48px; padding: 8px 16px; display: flex; align-items: center; column-gap: 12px; row-gap: 2px; '
            f'{box}; border-radius: 10px; flex: none; flex-wrap: wrap"><span style="color: {col}">{ic(icn, 18, sw=2.1)}</span>'
            f'<span style="font-size: 12px; font-weight: 700; letter-spacing: .03em; text-transform: uppercase; color: {col}; flex: none">{word}</span>'
            f'<span style="font-size: 15px; color: var(--ink); flex: 1 1 200px; min-width: 0">{text}</span>'
            f'<span style="font-family: var(--mono); font-size: 13px; color: var(--muted); flex: none">{right}</span>{subh}</div>')


# ---------------- panel shell ----------------
def panel(title, right, body, extra="", head_style="", title_col="var(--ink)", aria=None, head_icon=""):
    return (f'<section aria-label="{esc(aria or title)}" style="background: var(--panel); border: 1px solid var(--line); border-radius: 12px; '
            f'box-shadow: var(--shadow-1); display: flex; flex-direction: column; min-width: 0; min-height: 0; overflow: hidden; {extra}">'
            f'<div style="min-height: 48px; padding: 8px 12px 8px 16px; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; border-bottom: 1px solid var(--line); flex: none; {head_style}">'
            f'{head_icon}<h2 style="margin: 0; font-size: 14.5px; font-weight: 700; color: {title_col}; flex: 1 1 auto; white-space: nowrap">{esc(title)}</h2>{('<div style="display: flex; align-items: center; gap: 4px 10px; flex-wrap: wrap; margin-left: auto">' + right + '</div>') if right else ''}</div>'
            f'{body}</section>')


# ---------------- device panel ----------------
def device_caption(step=None, title="", result="", settle="", tone="sel"):
    if not title:
        return ""
    st = tag(step, tone) if step else ""
    res = f'<span>{esc(result)}</span>' if result else ""
    stl = f'<span>{ic("clock", 13)}</span><span>{esc(settle)}</span>' if settle else ""
    sep_ = '<span aria-hidden="true">·</span>' if (result and settle) else ""
    return (f'<div style="width: 100%; padding: 10px 2px 0; display: flex; flex-direction: column; gap: 4px; align-items: center; text-align: center">'
            f'<div style="display: flex; align-items: center; gap: 8px; justify-content: center; flex-wrap: wrap">{st}'
            f'<span style="font-size: 14px; font-weight: 600">{esc(title)}</span></div>'
            f'<div style="display: flex; align-items: center; gap: 6px; font-size: 12.5px; color: var(--muted); flex-wrap: wrap; justify-content: center">{res}{sep_}{stl}</div></div>')


def empty_state(icon, title, text, h=300):
    return (f'<div style="width: 100%; min-height: {h}px; border: 1.5px dashed var(--control); border-radius: 18px; display: flex; flex-direction: column; '
            f'align-items: center; justify-content: center; gap: 8px; padding: 20px; text-align: center; color: var(--muted)">'
            f'{ic(icon, 26)}<div style="font-size: 14.5px; font-weight: 650; color: var(--ink)">{esc(title)}</div>'
            f'<div style="font-size: 13px; max-width: 220px">{esc(text)}</div></div>')


def live_badge():
    return ('<div style="display: flex; align-items: center; justify-content: center; gap: 8px; padding-bottom: 10px">'
            '<span style="display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px 3px 8px; border-radius: 999px; background: var(--ink); color: var(--panel); font-size: 12.5px; font-weight: 700">'
            f'{ic("live", 15, sw=2)}LIVE</span><span style="display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; color: var(--muted)">{ic("lock", 13)}View only</span></div>')


def saved_badge(text="Saved screen"):
    return ('<div style="display: flex; align-items: center; justify-content: center; gap: 8px; padding-bottom: 10px">'
            f'<span style="display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px 3px 8px; border-radius: 999px; border: 1px solid var(--control); color: var(--ink); font-size: 12.5px; font-weight: 600">{ic("camera", 14)}{esc(text)}</span></div>')


def device_panel(layout="wide", platform=0, mode=1, screen=None, W=196, box=None, asks=None, cap=None, ba=None, empty=None,
                 note="", extra="", live_screen=None, r=IPHONE):
    narrow = layout == "narrow"
    h = 40 if narrow else 32
    plat = seg(["iOS", "Android"], platform, h=h, label="Platform")
    modes = seg([("Live", "live"), ("What the agent saw", "camera")], mode, h=h, full=True, label="Screen")
    rows = [f'<div style="padding: 12px 14px 0; flex: none">{modes}</div>']
    body = ""
    if empty:
        body = empty_state(*empty)
    elif mode == 0:
        body = live_badge() + phone(live_screen or screen, W, r=r, mode="live", label="The live simulator screen")
    else:
        if ba is not None:
            rows.append(f'<div style="padding: 10px 14px 0; display: flex; align-items: center; justify-content: center; flex: none">'
                        f'{seg(["Before", "After"], ba, h=h, label="Before or after the step")}</div>')
        body = phone(screen, W, r=r, box=box, asks=asks, label="What the agent saw") + (device_caption(**cap) if cap else "")
    n = f'<div style="font-size: 12.5px; color: var(--muted); text-align: center; padding: 0 16px 12px">{note}</div>' if note else ""
    content = (f'{"".join(rows)}<div style="flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; align-items: center; '
               f'justify-content: center; padding: 14px 14px 14px">{body}</div>{n}')
    return panel("Device", plat, content, extra)


# ---------------- timeline rows ----------------
def sep(bold, rest=""):
    r = f' <span style="color: var(--muted); font-weight: 400">· {esc(rest)}</span>' if rest else ""
    return (f'<div role="separator" style="display: flex; align-items: center; gap: 12px; padding: 4px 0; font-size: 13px; color: var(--ink)">'
            f'<span style="flex: 1 1 auto; height: 1px; background: var(--line)"></span><span style="font-weight: 650; text-align: center">{esc(bold)}{r}</span>'
            f'<span style="flex: 1 1 auto; height: 1px; background: var(--line)"></span></div>')


THINK = ("The test has four parts: a new note, a title, a photo from the library, and a check of the list. "
         "An earlier run already found the “New note” button, so I'll tap it first, then read the editor before I type.")


def model(text, turn=1, thinking=False, think_open=False, stream=None, partial_rows=0, width="86%"):
    th = ""
    if thinking:
        op = " open" if think_open else ""
        th = (f'<details{op} style="margin: 2px 0 6px"><summary class="fx" style="display: inline-flex; align-items: center; gap: 4px; font-size: 13px; color: var(--muted); border-radius: 4px">'
              f'{ic("chev-down" if think_open else "chev-right", 14)}Thinking<span style="opacity: .8">· 3 sentences</span></summary>'
              f'<div style="font-size: 13.5px; color: var(--muted); padding: 6px 0 2px 18px; border-left: 2px solid var(--line); margin: 6px 0 0 6px">{esc(THINK)}</div></details>')
    state = ""
    if stream == "word":
        body = f'{esc(text)}<span class="caret" aria-hidden="true" style="display: inline-block; width: 2px; height: 1.05em; background: var(--ink); vertical-align: -2px; margin-left: 2px"></span>'
        state = '<span style="font-size: 12px; color: var(--run-ink); font-weight: 600">writing…</span>'
    elif stream == "turn":
        bars = "".join(f'<div style="height: 9px; border-radius: 5px; background: var(--line); width: {w}%; margin: 7px 0"></div>' for w in (92, 78, 54)[:max(partial_rows, 1)])
        body = f'<div aria-label="The model is writing">{bars}</div>'
        state = '<span style="font-size: 12px; color: var(--run-ink); font-weight: 600">writing…</span>'
    else:
        body = esc(text)
    return (f'<div style="display: flex; justify-content: flex-start"><div style="max-width: {width}; background: var(--sunken); border-radius: 14px 14px 14px 4px; padding: 9px 13px 11px">'
            f'<div style="display: flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 650; color: var(--muted); margin-bottom: 2px">{ic("spark", 13)}Model'
            f'<span style="font-weight: 400">· turn {turn}</span><span style="flex: 1 1 auto"></span>{state}</div>{th}'
            f'<div style="font-size: 15px; line-height: 1.5">{body}</div></div></div>')


def person(text, sub=""):
    s = f'<div style="font-size: 12px; opacity: .75; margin-top: 2px">{esc(sub)}</div>' if sub else ""
    return (f'<div style="display: flex; justify-content: flex-end"><div style="max-width: 78%; background: var(--person); color: var(--person-ink); '
            f'border-radius: 14px 14px 4px 14px; padding: 8px 13px 10px"><div style="font-size: 12px; font-weight: 650; opacity: .78">You</div>'
            f'<div style="font-size: 15px">{esc(text)}</div>{s}</div></div>')


def step(n, verb, detail, result="", sel=False, state="ok", hover=False, focus=False):
    box = "background: var(--panel); border: 1px solid var(--line)"
    if hover:
        box = "background: var(--sunken); border: 1px solid var(--control)"
    if sel:
        box = "background: var(--sel-bg); border: 2px solid var(--sel); padding-left: 9px !important"
    res_col = "var(--muted)"
    icon = ""
    if state == "pending":
        result = result or "working…"
        icon = f'<span style="color: var(--run)">{ic("spin", 14, sw=2.2)}</span>'
        res_col = "var(--run-ink)"
    elif state == "refused":
        box = "background: var(--panel); border: 1.5px dashed var(--err)"
        icon = f'<span style="color: var(--err)">{ic("ban", 14, sw=2.1)}</span>'
        res_col = "var(--err)"
    eye = f'<span title="On the device" style="color: var(--sel)">{ic("eye", 16, sw=2)}</span>' if sel else f'<span style="font-family: var(--mono); font-size: 12px; color: var(--muted); width: 16px; text-align: right">{n}</span>'
    cls = "fx is-focus" if focus else "fx"
    return (f'<button type="button" class="{cls}" aria-pressed="{"true" if sel else "false"}" style="{box}; width: 100%; min-height: 40px; border-radius: 8px; padding: 6px 12px 6px 10px; '
            f'display: flex; flex-wrap: wrap; align-items: center; column-gap: 10px; row-gap: 2px; text-align: left; font-size: 14.5px">{eye}{tag(verb)}'
            f'<span style="flex: 1 1 150px; min-width: 0">{esc(detail)}</span>'
            f'<span style="display: inline-flex; align-items: center; gap: 5px; font-size: 13px; color: {res_col}; text-align: right; flex: 0 1 auto; margin-left: auto">{icon}{esc(result)}</span></button>')


def filerow(text, result):
    return (f'<div style="background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 6px 12px 6px 36px; min-height: 40px; '
            f'display: flex; align-items: center; gap: 10px; font-size: 14.5px">{tag("file")}<span style="flex: 1 1 auto">{esc(text)}</span>'
            f'<span style="display: inline-flex; align-items: center; gap: 5px; color: var(--ok); font-size: 13px; font-weight: 600">{ic("file", 14)}{esc(result)}</span></div>')


def replay(k, of, detail, verdict="pass", sel=False):
    ok = verdict == "pass"
    box = "background: var(--panel); border: 1px solid var(--line)" if ok else "background: var(--err-bg); border: 1.5px solid var(--err)"
    if sel:
        box = ("background: var(--sel-bg); border: 2px solid var(--sel)" if ok else "background: var(--err-bg); border: 2px solid var(--sel)")
    col = "var(--ok)" if ok else "var(--err)"
    eye = f'<span style="color: var(--sel)">{ic("eye", 16, sw=2)}</span>' if sel else '<span style="width: 16px"></span>'
    return (f'<button type="button" class="fx" aria-pressed="{"true" if sel else "false"}" style="{box}; width: 100%; min-height: 40px; border-radius: 8px; padding: 6px 12px 6px 10px; '
            f'display: flex; align-items: center; gap: 10px; text-align: left; font-size: 14.5px">{eye}{tag(f"{k}/{of}")}'
            f'<span style="flex: 1 1 auto">{esc(detail)}</span><span style="display: inline-flex; align-items: center; gap: 4px; color: {col}; font-size: 13px; font-weight: 700">'
            f'{ic("check" if ok else "x", 14, sw=2.4)}{verdict}</span></button>')


def wait(question, timer, open_=True):
    if open_:
        return (f'<div style="background: var(--ask-bg); border: 1.5px solid var(--ask-line); border-radius: 10px; padding: 9px 12px; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; color: var(--ask-text)">'
                f'{ic("hand", 17, sw=2)}<span style="flex: 1 1 160px; font-size: 14.5px"><b style="font-weight: 750">Paused. Waiting for you:</b> <span style="color: var(--ink)">{esc(question)}</span></span>'
                f'<span style="font-family: var(--mono); font-size: 13px; font-weight: 600; flex: none; margin-left: auto">{esc(timer)}</span></div>')
    return (f'<div style="border: 1px solid var(--line); border-radius: 10px; padding: 7px 12px; display: flex; align-items: center; gap: 10px; color: var(--muted)">'
            f'{ic("hand", 16)}<span style="flex: 1 1 auto; font-size: 14px">Paused for you: <span style="color: var(--ink)">{esc(question)}</span></span>'
            f'<span style="font-family: var(--mono); font-size: 12.5px; flex: none">{esc(timer)}</span></div>')


ENDS = {
    "pass": ("var(--ok-bg)", "var(--ok)", "check-circle", "1.5px solid"),
    "failed": ("var(--err-bg)", "var(--err)", "x-circle", "1.5px solid"),
    "crashed": ("var(--err-bg)", "var(--err)", "bolt", "1.5px dashed"),
    "infra": ("var(--infra-bg)", "var(--infra)", "plug-off", "1.5px solid"),
    "stopped": ("var(--sunken)", "var(--ink)", "square", "1.5px solid"),
    "refused": ("var(--sunken)", "var(--ink)", "ban", "1.5px solid"),
}


def verdict(kind, big, title, lines, next_=None, actions=""):
    bg, col, icn, bd = ENDS[kind]
    li = "".join(f'<li style="margin: 2px 0">{l}</li>' for l in lines)
    nx = (f'<div style="margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--line); font-size: 14px"><b>What to do next:</b> {next_}</div>') if next_ else ""
    act = f'<div style="display: flex; gap: 8px; margin-top: 12px; flex-wrap: wrap">{actions}</div>' if actions else ""
    return (f'<div role="status" style="background: {bg}; border: {bd} {col}; border-radius: 12px; padding: 14px 16px 14px">'
            f'<div style="display: flex; align-items: center; gap: 12px"><span style="color: {col}">{ic(icn, 30, sw=2)}</span>'
            f'<div><div style="font-size: 24px; font-weight: 800; letter-spacing: .02em; color: {col}; line-height: 1.1">{esc(big)}</div>'
            f'<div style="font-size: 14px; color: var(--ink); font-weight: 600">{title}</div></div></div>'
            f'<ul style="margin: 10px 0 0; padding-left: 20px; font-size: 14px; color: var(--ink)">{li}</ul>{nx}{act}</div>')


def jump(n=3):
    return (f'<div style="position: absolute; left: 0; right: 0; bottom: 14px; display: flex; justify-content: center; pointer-events: none">'
            f'<button type="button" class="fx" style="pointer-events: auto; display: inline-flex; align-items: center; gap: 8px; height: 36px; padding: 0 14px 0 12px; '
            f'border-radius: 999px; background: var(--primary); color: var(--primary-ink); border: 0; box-shadow: var(--shadow-2); font-size: 13.5px; font-weight: 650">'
            f'{ic("arrow-down", 15, sw=2.2)}Jump to latest<span style="opacity: .75; font-weight: 500">· {n} new</span></button></div>')


def timeline_panel(rows, count, follow=True, picked=None, jump_n=0, extra="", top_fade=True, align="end"):
    if follow:
        right = (f'<span style="font-size: 12.5px; color: var(--muted); display: inline-flex; align-items: center; gap: 5px">{ic("arrow-down", 14)}Following</span>')
    else:
        right = ""
    if picked:
        right = (f'<span style="font-size: 12.5px; color: var(--sel); display: inline-flex; align-items: center; gap: 5px; font-weight: 600">{ic("eye", 14, sw=2)}{esc(picked)}</span>'
                 + btn("Follow newest", "quiet", None, h=30, extra="font-size: 13px; padding: 0 8px; color: var(--muted)"))
    cnt = f'<span style="font-size: 12.5px; color: var(--muted); font-family: var(--mono)">{count} events</span>'
    fade = ('<div aria-hidden="true" style="position: absolute; left: 0; right: 0; top: 0; height: 28px; background: linear-gradient(var(--panel), transparent); pointer-events: none"></div>'
            if top_fade else "")
    body = (f'<div style="position: relative; flex: 1 1 auto; min-height: 0; overflow: hidden">'
            f'<div role="log" aria-live="off" style="position: absolute; inset: 0; padding: 12px 14px 14px; display: flex; flex-direction: column; justify-content: flex-{align}; gap: 8px">{"".join(rows)}</div>'
            f'{fade}{jump(jump_n) if jump_n else ""}</div>')
    head = f'<div style="display: flex; align-items: center; gap: 10px">{cnt}{right}</div>'
    return panel("Run timeline", head, body, extra)


# ---------------- needs you panel ----------------
def needs_panel(body, waiting=False, footer="", earlier=None, extra="", title=None, scroll=True):
    scroll = scroll and "flex: none" not in extra
    hs = "background: var(--ask); border-bottom: 1.5px solid var(--ask-line)" if waiting else ""
    tc = "var(--ask-ink)" if waiting else "var(--ink)"
    hi = (f'<span style="color: var(--ask-ink)">{ic("hand", 18, sw=2.1)}</span>' if waiting else "")
    tit = title or ("Needs you now" if waiting else "Needs you")
    ex = ""
    if earlier:
        items = "".join(f'<li style="margin: 3px 0"><b style="font-weight: 600">{esc(a)}:</b> <span style="color: var(--muted)">{esc(b)}</span></li>' for a, b in earlier)
        ex = (f'<details style="border-top: 1px solid var(--line); padding: 10px 16px; flex: none"><summary class="fx" style="display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--muted); border-radius: 4px">'
              f'{ic("chev-right", 14)}Your earlier steps in this run<span style="font-family: var(--mono)">· {len(earlier)}</span></summary>'
              f'<ul style="margin: 8px 0 0; padding-left: 18px; font-size: 13px">{items}</ul></details>')
    ft = f'<div style="padding: 12px 16px; border-top: 1px solid var(--line); background: var(--panel); flex: none">{footer}</div>' if footer else ""
    ov = "overflow: hidden" if scroll else ""
    b = f'<div style="flex: 1 1 auto; min-height: 0; {ov}; padding: 16px">{body}</div>'
    return panel(tit, "", b + ft + ex, ("box-shadow: 0 0 0 3px var(--ask), var(--shadow-1); border-color: var(--ask-line); " if waiting else "") + extra,
                 head_style=hs, title_col=tc, head_icon=hi)


def nothing(text="Nothing needs you right now.", sub="The run is working. This panel turns amber when it needs you.", compact=False):
    if compact:
        return (f'<div style="display: flex; align-items: center; gap: 10px; color: var(--muted)">{ic("check-circle", 20)}'
                f'<div><div style="font-size: 14.5px; color: var(--ink); font-weight: 600">{esc(text)}</div><div style="font-size: 13px">{esc(sub)}</div></div></div>')
    return (f'<div style="display: flex; flex-direction: column; align-items: center; text-align: center; gap: 6px; padding: 24px 8px; color: var(--muted)">'
            f'{ic("check-circle", 26)}<div style="font-size: 15px; color: var(--ink); font-weight: 600">{esc(text)}</div><div style="font-size: 13.5px; max-width: 280px">{esc(sub)}</div></div>')


def field_label(text, for_, extra=""):
    return f'<label for="{for_}" style="display: block; font-size: 13.5px; font-weight: 650; margin: 0 0 6px{("; " + extra) if extra else ""}">{esc(text)}</label>'


def textarea(id_, value="", placeholder="", rows=3, state=None):
    bd = "1px solid var(--control)"
    cls = "fx"
    if state == "error":
        bd = "2px solid var(--err)"
    if state == "focus":
        cls += " is-focus"
    inv = ' aria-invalid="true"' if state == "error" else ""
    return (f'<textarea id="{id_}" class="{cls}" rows="{rows}" placeholder="{esc(placeholder)}"{inv} style="width: 100%; resize: vertical; border: {bd}; border-radius: 8px; '
            f'background: var(--panel); padding: 9px 11px; font-size: 15px; line-height: 1.45; display: block">{esc(value)}</textarea>')


def ferr(text):
    return (f'<div role="alert" style="display: flex; align-items: flex-start; gap: 6px; color: var(--err); font-size: 13.5px; font-weight: 600; margin-top: 8px">'
            f'{ic("alert", 16, sw=2.1, style="margin-top: 1px")}<span>{esc(text)}</span></div>')


def note(text, kind="hint"):
    if kind == "hint":
        return (f'<div style="display: flex; gap: 8px; background: var(--sunken); border-radius: 8px; padding: 8px 11px; font-size: 13.5px; color: var(--ink)">'
                f'<span style="color: var(--muted)">{ic("alert", 16)}</span><span>{text}</span></div>')
    return (f'<div style="display: flex; gap: 8px; background: var(--run-bg); border-radius: 8px; padding: 8px 11px; font-size: 13.5px; color: var(--ink)">'
            f'<span style="color: var(--run-ink)">{ic("clock", 16)}</span><span>{text}</span></div>')


def choice(n, text, sub="", sel=False, state=None, marker=True, name="ask"):
    bd = "2px solid var(--ink)" if sel else ("2px solid var(--err)" if state == "error" else "1px solid var(--control)")
    bg = "var(--sunken)" if sel else ("var(--sunken)" if state == "hover" else "var(--panel)")
    pad = "8px 12px" if sel or state == "error" else "9px 13px"
    dot = (f'<span style="width: 18px; height: 18px; border-radius: 9px; border: 2px solid {"var(--ink)" if sel else "var(--control)"}; display: flex; align-items: center; justify-content: center; flex: none">'
           f'{"<span style=\"width: 8px; height: 8px; border-radius: 4px; background: var(--ink)\"></span>" if sel else ""}</span>')
    mk = (f'<span aria-hidden="true" style="width: 24px; height: 24px; border-radius: 12px; background: var(--marker); color: var(--marker-ink); font-family: var(--mono); font-size: 13px; font-weight: 700; '
          f'display: flex; align-items: center; justify-content: center; flex: none">{n}</span>') if marker else ""
    s = f'<span style="display: block; font-size: 13px; color: var(--muted)">{esc(sub)}</span>' if sub else ""
    cls = "is-focus" if state == "focus" else ""
    return (f'<label class="{cls}" style="display: flex; align-items: center; gap: 11px; border: {bd}; background: {bg}; border-radius: 10px; padding: {pad}; min-height: 46px; cursor: pointer">'
            f'<input type="radio" name="{name}" {"checked " if sel else ""}style="position: absolute; opacity: 0; width: 1px; height: 1px">{dot}{mk}'
            f'<span style="flex: 1 1 auto; font-size: 15px">{text}{s}</span></label>')


def facts(pairs):
    items = "".join(f'<div style="display: contents"><dt style="color: var(--muted); font-size: 13.5px">{esc(a)}</dt><dd style="margin: 0; font-size: 14.5px">{b}</dd></div>' for a, b in pairs)
    return f'<dl style="display: grid; grid-template-columns: 84px minmax(0, 1fr); gap: 6px 12px; margin: 0">{items}</dl>'


def form_title(text, sub=""):
    s = f'<div style="font-size: 13.5px; color: var(--muted); margin-top: 2px">{sub}</div>' if sub else ""
    return f'<div style="margin-bottom: 12px"><h3 style="margin: 0; font-size: 19px; line-height: 1.3; font-weight: 700">{text}</h3>{s}</div>'


TEST = "Add a note titled Groceries with a photo from the library. Save it, and check it is first in the list."


def intake_form():
    return (form_title("Approve the run", "Nothing has run yet. No model is called until you approve.")
            + field_label("The test, in your own words", "f-test") + textarea("f-test", TEST, rows=4)
            + '<div style="height: 14px"></div>'
            + facts([("App", "Notes <span style=\"color: var(--muted)\">(a made-up demo app)</span>"), ("Device", "iPhone simulator · iOS"), ("Run", "One clean run")])
            + '<div style="height: 14px"></div>'
            + note("<b>From earlier runs:</b> a run on this app already found the “New note” button; it will be offered to the author.", "earlier"))


SR = "position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap"


def ask_form(err=None, sel=None, typed="", crop_h=None, small_w=184, retry=None):
    crop_h = round(16 * small_w / 18) + 4
    shot = phone("sheet", small_w, asks=["opt0", "opt1"], crop=crop_h, label="The screen the question is about: two rows labelled Photo, marked 1 and 2")
    c1 = choice(1, "Row 1 · the upper “Photo”", sel=sel == 1, state="error" if err and not sel else None)
    c2 = choice(2, "Row 2 · the lower “Photo”", sel=sel == 2, state="error" if err and not sel else None)
    rt = ""
    if retry:
        rt = (f'<div style="margin-bottom: 12px">{note("<b>Asked again.</b> " + esc(retry))}</div>')
    e = ferr(err) if err else ""
    return (form_title("Two rows are labelled “Photo”. Which one does the test mean?") + rt
            + note("The test says: <b>a photo from the library.</b>")
            + f'<div style="display: flex; flex-direction: column; align-items: center; gap: 6px; margin: 10px 0 10px">{shot}'
            + f'<div style="font-size: 12.5px; color: var(--muted); text-align: center">Step 5, cropped to the question · <a href="#" style="color: var(--ink); font-weight: 600">Show whole screen</a></div></div>'
            + f'<fieldset style="border: 0; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px"><legend style="{SR}">Pick the row</legend>{c1}{c2}</fieldset>'
            + f'<div style="height: 10px"></div>' + field_label("Or say it in your own words", "f-note")
            + textarea("f-note", typed, "For example: the one that opens the library", rows=2, state="error" if err else None))


def review_form(send_back=True, reason="", err=None):
    a = choice(0, "Approve the result", sel=not send_back, marker=False, name="rv")
    b = choice(0, "Send it back", "The run is marked failed, with your reason.", sel=send_back, marker=False, name="rv")
    why = ""
    if send_back:
        why = ('<div style="height: 12px"></div>' + field_label("Why are you sending it back?", "f-why")
               + textarea("f-why", reason, "What should change", rows=3, state="error" if err else None))
    fl = ("<b>6 of 6</b> replay steps passed", "You chose row 1 for “Photo”; it is kept as a locked answer", "No step needed a second try")
    li = "".join(f'<li style="display: flex; gap: 8px; margin: 5px 0"><span style="color: var(--ok); margin-top: 2px">{ic("check", 15, sw=2.4)}</span><span>{x}</span></li>' for x in fl)
    return (form_title('Review the result: <span style="color: var(--ok)">PASS</span>', "Look over the facts, then approve or send it back.")
            + f'<ul style="list-style: none; margin: 0 0 14px; padding: 12px 14px; background: var(--sunken); border-radius: 10px; font-size: 14px">{li}</ul>'
            + f'<fieldset style="border: 0; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px"><legend style="font-size: 13.5px; font-weight: 650; margin-bottom: 6px; padding: 0">Your decision</legend>{a}{b}</fieldset>' + why)


def send_footer(label, err=None, sent=False, narrow=False):
    e = ""
    if err:
        e = (f'<div role="alert" style="display: flex; gap: 6px; align-items: flex-start; color: var(--err); font-size: 13.5px; font-weight: 600; margin-bottom: 8px">'
             f'{ic("alert", 16, sw=2.1)}<span>{esc(err)}</span></div>')
    return e + btn(label, "primary", "send", h=44 if narrow else 42, full=True)


EARLIER1 = [("Approve the run", "Approved. Start the run.")]
EARLIER2 = EARLIER1 + [("Which “Photo” row?", "Row 1.")]


# ---------------- the sample run ----------------
def r_intake_done():
    return [wait("Approve the run", "answered after 0:42", False), person("Approved. Start the run."),
            sep("Intake done", "approved by you"), sep("Resolve skipped", "no route to work out for this test"), sep("Author started")]


def r_author_a(sel=None, think_open=False):
    return [model("I'm starting on the notes list. First I'll open a new note.", 1, thinking=True, think_open=think_open),
            step(1, "observe", "read the screen", "Notes list: 3 rows, 1 button", sel == 1),
            step(2, "act", "tap “New note”", "settled in 0.4 s", sel == 2),
            step(3, "act", "type “Groceries” into Title", "settled in 0.3 s", sel == 3),
            step(4, "act", "tap “Add attachment”", "settled in 0.5 s", sel == 4),
            step(5, "observe", "read the screen", "4 rows; two share the label “Photo”", sel == 5)]


M2 = "Two rows have the same label, “Photo”, and nothing on the screen tells me which one opens the library. I'll ask before I tap."


def r_author_b(sel=None, answered=True):
    return [model(M2, 2), wait("Which “Photo” row?", "answered after 2:31", False) if answered else wait("Which “Photo” row?", "waiting 2:14"),
            ] + ([person("Row 1."), model("You picked row 1. I'll remember that for this app and carry on.", 3),
                  step(6, "act", "tap “Photo” (row 1)", "settled in 0.6 s", sel == 6),
                  step(7, "act", "tap “Save”", "settled in 0.4 s", sel == 7),
                  step(8, "observe", "read the screen", "“Groceries” is the first row", sel == 8),
                  model("All four parts are done and the last screen shows the new note first. I'm writing the replay script now.", 4),
                  filerow("Replay script written", "6 steps · runs with no model"),
                  sep("Author done", "4 model turns, 8 device steps, 1 question to you")] if answered else [])


REPLAY = ["Tap “New note”", "Type “Groceries” into Title", "Tap “Add attachment”", "Tap “Photo” (row 1)", "Tap “Save”", "Check “Groceries” is first"]


def r_replay(sel=None, fail_at=None):
    out = [sep("Replay started")]
    for i, d in enumerate(REPLAY, 1):
        if fail_at and i > fail_at:
            break
        out.append(replay(i, 6, d, "fail" if i == fail_at else "pass", sel == i))
    if not fail_at:
        out.append(sep("Replay done", "6 of 6 steps passed, no model used"))
    return out
