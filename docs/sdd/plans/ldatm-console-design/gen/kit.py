"""Tokens, icons and primitives for the LDATm console mockups."""
import html as _h

FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, Roboto, "Helvetica Neue", Arial, sans-serif'
MONO = 'ui-monospace, "SF Mono", Menlo, Consolas, monospace'

# Colour roles: (name, light, dark, used for)
ROLES = [
    ("bg", "#f4f5f7", "#111317", "The page"),
    ("panel", "#ffffff", "#1a1d23", "Panels, inputs, secondary buttons"),
    ("sunken", "#eef0f3", "#242830", "Model bubbles, tags, tracks"),
    ("ink", "#16181d", "#eceef2", "Text"),
    ("muted", "#5a606b", "#a3a9b4", "Secondary text"),
    ("line", "#dde1e7", "#2f343d", "Dividers, panel borders (decorative)"),
    ("control", "#7d8592", "#7c8492", "Borders of inputs, radios, buttons (3:1)"),
    ("primary", "#16181d", "#eceef2", "The one primary button"),
    ("primary-ink", "#ffffff", "#111317", "Text on the primary button"),
    ("run", "#1d5bd6", "#8fb3ff", "Running: dot, border, icon"),
    ("run-bg", "#e9f0fe", "#162442", "Running: fill"),
    ("run-ink", "#1747a6", "#bcd0ff", "Running: text"),
    ("ask", "#f5b400", "#f5b400", "Needs you: solid fill"),
    ("ask-ink", "#2b1d00", "#241800", "Needs you: text on the solid fill"),
    ("ask-bg", "#fff5d6", "#2d2408", "Needs you: soft fill"),
    ("ask-text", "#7a4e00", "#ffd060", "Needs you: text on soft fill"),
    ("ask-line", "#a87500", "#8a6a12", "Needs you: border"),
    ("ok", "#14773f", "#6fd49b", "Done, pass"),
    ("ok-bg", "#e4f4ea", "#11301f", "Pass: fill"),
    ("err", "#c1272d", "#ff8f8a", "Failed, crashed, errors"),
    ("err-bg", "#fdeded", "#3a1718", "Failed: fill"),
    ("infra", "#334155", "#c3cfdf", "Stopped by infrastructure"),
    ("infra-bg", "#e7ecf3", "#232c3a", "Infrastructure: fill"),
    ("sel", "#5a43d6", "#b6a8ff", "Selected: the step shown on the device"),
    ("sel-bg", "#f0edfe", "#252049", "Selected: fill"),
    ("marker", "#d6007d", "#ff3fa9", "Markers on screenshots"),
    ("marker-ink", "#ffffff", "#1a0010", "Digits on markers"),
    ("person", "#23262d", "#dfe3ea", "Your answer bubbles"),
    ("person-ink", "#ffffff", "#15171b", "Text in your answer bubbles"),
    ("focus", "#16181d", "#ffffff", "Focus ring"),
]
EXTRA_LIGHT = "--run-ring:rgba(29,91,214,.45);--scrim:rgba(17,19,23,.42);--bezel:#1d2027;--shadow-1:0 1px 2px rgba(16,20,28,.06);--shadow-2:0 10px 30px rgba(16,20,28,.18),0 2px 6px rgba(16,20,28,.08);--primary-hover:#2e323b;--primary-press:#000000"
EXTRA_DARK = "--run-ring:rgba(143,179,255,.45);--scrim:rgba(0,0,0,.6);--bezel:#000000;--shadow-1:0 1px 2px rgba(0,0,0,.4);--shadow-2:0 10px 30px rgba(0,0,0,.55),0 2px 6px rgba(0,0,0,.4);--primary-hover:#ffffff;--primary-press:#c9ced6"

SCALES = "--font:" + FONT + ";--mono:" + MONO + ";--fs-xs:12px;--fs-sm:13px;--fs-md:15px;--fs-lg:17px;--fs-xl:20px;--fs-2xl:24px;--fs-3xl:32px;--sp-1:4px;--sp-2:8px;--sp-3:12px;--sp-4:16px;--sp-5:20px;--sp-6:24px;--sp-8:32px;--r-sm:4px;--r-md:8px;--r-lg:12px;--r-xl:16px;--r-pill:999px;--dur-fast:120ms;--dur:200ms;--dur-slow:320ms;--ease:cubic-bezier(.2,0,0,1)"


def css_vars(theme):
    i = 1 if theme == "light" else 2
    return ";".join(f"--{r[0]}:{r[i]}" for r in ROLES)


def helmet():
    return f"""<helmet>
<style>
body{{margin:0}}
.lc{{{css_vars('light')};{EXTRA_LIGHT};{SCALES};font-family:var(--font);font-size:15px;line-height:1.45;color:var(--ink);background:var(--bg);-webkit-font-smoothing:antialiased}}
.lc.dk{{{css_vars('dark')};{EXTRA_DARK};color-scheme:dark}}
.lc *{{box-sizing:border-box}}
.lc button,.lc input,.lc textarea{{font:inherit;color:inherit}}
.lc .fx:focus-visible,.lc .is-focus{{outline:2px solid var(--focus);outline-offset:2px}}
.lc summary{{cursor:pointer;list-style:none}}.lc summary::-webkit-details-marker{{display:none}}
@keyframes lc-pulse{{0%{{box-shadow:0 0 0 0 var(--run-ring)}}70%{{box-shadow:0 0 0 7px rgba(0,0,0,0)}}100%{{box-shadow:0 0 0 0 rgba(0,0,0,0)}}}}
@keyframes lc-caret{{50%{{opacity:0}}}}
@keyframes lc-in{{from{{opacity:0;transform:translateY(4px)}}}}
.lc .pulse{{animation:lc-pulse 1.6s var(--ease) infinite}}
.lc .caret{{animation:lc-caret 1s steps(1) infinite}}
.lc .arrive{{animation:lc-in var(--dur) var(--ease)}}
@media (prefers-reduced-motion: reduce){{.lc .pulse,.lc .caret,.lc .arrive{{animation:none}}}}
a{{color:inherit}}a:hover{{text-decoration-thickness:2px}}
</style>
</helmet>"""


def doc(title, inner, w, h, theme="light", props_extra=""):
    dk = " dk" if theme == "dark" else ""
    hs = f"height: {h}px; " if h else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{esc(title)}</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
{helmet()}
<div class="lc{dk}" style="width: {w}px; {hs}position: relative; overflow: hidden; display: flex; flex-direction: column">
{inner}
</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{{"$preview":{{"width":{w},"height":{h or 900}}}}}'>
class Component extends DCLogic {{
renderVals() {{
return {{}};
}}
}}
</script>
</body>
</html>
"""


def esc(s):
    return _h.escape(s, quote=True)


# ---------- icons: hand-drawn 24px stroke paths ----------
ICONS = {
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "check-circle": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.8 2.8L16.2 9.6"/>',
    "x-circle": '<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/>',
    "person": '<circle cx="12" cy="8" r="3.6"/><path d="M4.5 20.5c.6-4 3.6-6.2 7.5-6.2s6.9 2.2 7.5 6.2"/>',
    "dots-circle": '<circle cx="12" cy="12" r="9" stroke-dasharray="2.2 3.2"/>',
    "spin": '<circle cx="12" cy="12" r="9" opacity=".25"/><path d="M12 3a9 9 0 0 1 9 9"/>',
    "skip": '<path d="M5 6.5l5.5 5.5L5 17.5M12.5 6.5L18 12l-5.5 5.5"/>',
    "square": '<rect x="6.5" y="6.5" width="11" height="11" rx="1.5"/>',
    "bolt": '<path d="M13 2.5L4.8 13.4h6.7L10.6 21.5l8.6-11.3h-6.8z"/>',
    "ban": '<circle cx="12" cy="12" r="9"/><path d="M5.7 5.7l12.6 12.6"/>',
    "plug-off": '<path d="M9 2.5v4.5M15 2.5v4.5M6.5 7h11v3.5a5.5 5.5 0 0 1-11 0zM12 16v5.5M3 3l18 18"/>',
    "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>',
    "live": '<circle cx="12" cy="12" r="2.2"/><path d="M8.2 15.8a5.4 5.4 0 0 1 0-7.6M15.8 8.2a5.4 5.4 0 0 1 0 7.6M5.4 18.6a9.3 9.3 0 0 1 0-13.2M18.6 5.4a9.3 9.3 0 0 1 0 13.2"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8.5 10.5V7.5a3.5 3.5 0 0 1 7 0v3"/>',
    "arrow-down": '<path d="M12 5v14M6 13l6 6 6-6"/>',
    "chev-down": '<path d="M6.5 9.5l5.5 5.5 5.5-5.5"/>',
    "chev-right": '<path d="M9.5 6.5l5.5 5.5-5.5 5.5"/>',
    "file": '<path d="M14 3H6.5v18h11V6.5zM14 3v3.5h3.5"/>',
    "image": '<rect x="3.5" y="5" width="17" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M20.5 15.5l-4.5-4.5-8.5 8"/>',
    "refresh": '<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3M19.5 4.5v4.6h-4.6"/>',
    "signal-off": '<path d="M3 3l18 18M8.6 16a4.8 4.8 0 0 1 6.8 0M5.3 12.6a9.4 9.4 0 0 1 4.3-2.3M18.7 12.6a9.3 9.3 0 0 0-1.8-1.3M12 19.6h.01"/>',
    "alert": '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5.5M12 16.4h.01"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7.5V12l3 2"/>',
    "list": '<path d="M8.5 6.5h12M8.5 12h12M8.5 17.5h12M4 6.5h.01M4 12h.01M4 17.5h.01"/>',
    "spark": '<path d="M12 3.5l1.7 5 5 1.7-5 1.7-1.7 5-1.7-5-5-1.7 5-1.7z"/>',
    "send": '<path d="M4 12l16-7.5-6 16.5-2.6-6.4z"/><path d="M11.4 14.6L20 4.5"/>',
    "log": '<path d="M5 4.5h14v15H5zM8.5 9h7M8.5 12.5h7M8.5 16h4"/>',
    "hand": '<path d="M8 11.5V5.8a1.5 1.5 0 0 1 3 0v5M11 10V4.3a1.5 1.5 0 0 1 3 0V10M14 10V5.6a1.5 1.5 0 0 1 3 0v7.2c0 4.3-2.6 7.7-6.6 7.7-2.6 0-4.2-1.3-5.5-3.5L3.6 13a1.5 1.5 0 0 1 2.5-1.6L8 14"/>',
    "keyboard": '<rect x="2.5" y="6" width="19" height="12" rx="2"/><path d="M6 10h.01M9.5 10h.01M13 10h.01M16.5 10h.01M7.5 14.5h9"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.3-4.3"/>',
    "phone": '<rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
    "tablet": '<rect x="4" y="2.5" width="16" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
    "camera": '<path d="M4 8h3l1.6-2.5h6.8L17 8h3v11H4z"/><circle cx="12" cy="13.3" r="3.3"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "play": '<path d="M8 5.5v13l10.5-6.5z"/>',
    "pause": '<path d="M9 5.5v13M15 5.5v13"/>',
}


def ic(name, size=16, color="currentColor", sw=1.9, style=""):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
            f'style="flex: none; display: block{(";" + style) if style else ""}">{ICONS[name]}</svg>')


# ---------- primitives ----------
BTN = {
    "primary": "background: var(--primary); color: var(--primary-ink); border: 1px solid var(--primary)",
    "secondary": "background: var(--panel); color: var(--ink); border: 1px solid var(--control)",
    "danger": "background: var(--panel); color: var(--err); border: 1px solid var(--err)",
    "quiet": "background: transparent; color: var(--ink); border: 1px solid transparent",
    "onask": "background: var(--ask-ink); color: var(--ask); border: 1px solid var(--ask-ink)",
}
BTN_STATE = {
    "hover": {"primary": "background: var(--primary-hover)", "secondary": "background: var(--sunken)",
              "danger": "background: var(--err-bg)", "quiet": "background: var(--sunken)", "onask": "opacity: .9"},
    "pressed": {"primary": "background: var(--primary-press); transform: translateY(1px)",
                "secondary": "background: var(--line); transform: translateY(1px)",
                "danger": "background: var(--err-bg); transform: translateY(1px)",
                "quiet": "background: var(--line); transform: translateY(1px)", "onask": "transform: translateY(1px)"},
}


def btn(label, kind="secondary", icon=None, h=40, state=None, full=False, extra="", aria=None):
    s = BTN[kind]
    cls = "fx"
    if state in ("hover", "pressed"):
        s += "; " + BTN_STATE[state][kind]
    elif state == "focus":
        cls += " is-focus"
    elif state == "disabled":
        s += "; opacity: .42; cursor: not-allowed"
    pad = "0 16px" if label else "0"
    w = "width: 100%; " if full else (f"width: {h}px; " if not label else "")
    fs = 15 if h >= 40 else 14
    ic_html = ic(icon, 16 if h >= 40 else 15) if icon else ""
    dis = ' disabled' if state == "disabled" else ""
    al = f' aria-label="{esc(aria)}"' if aria else ""
    return (f'<button type="button" class="{cls}"{dis}{al} style="{s}; {w}height: {h}px; padding: {pad}; border-radius: 8px; '
            f'font-size: {fs}px; font-weight: 600; display: inline-flex; align-items: center; justify-content: center; '
            f'gap: 8px; white-space: nowrap; flex: none{("; " + extra) if extra else ""}">{ic_html}{esc(label) if label else ""}</button>')


def seg(options, selected, h=32, full=False, label="", focus_idx=None):
    items = []
    for i, o in enumerate(options):
        on = i == selected
        st = ("background: var(--panel); color: var(--ink); font-weight: 600; box-shadow: 0 0 0 1px var(--control), var(--shadow-1)"
              if on else "background: transparent; color: var(--muted); font-weight: 500")
        cls = "fx is-focus" if focus_idx == i else "fx"
        lab = o if isinstance(o, str) else o[0]
        icn = "" if isinstance(o, str) else ic(o[1], 15)
        items.append(f'<button type="button" class="{cls}" aria-pressed="{"true" if on else "false"}" style="{st}; border: 0; border-radius: 6px; '
                     f'height: {h - 6}px; padding: 0 12px; font-size: 13.5px; display: inline-flex; align-items: center; justify-content: center; gap: 6px; '
                     f'flex: {"1 1 0" if full else "none"}; white-space: nowrap">{icn}{esc(lab)}</button>')
    w = "width: 100%; " if full else ""
    return (f'<div role="group" aria-label="{esc(label)}" style="{w}display: inline-flex; gap: 2px; padding: 3px; '
            f'background: var(--sunken); border-radius: 9px; flex: none">{"".join(items)}</div>')


def tag(text, tone="neutral", mono=True, extra=""):
    tones = {
        "neutral": "background: var(--sunken); color: var(--muted)",
        "run": "background: var(--run-bg); color: var(--run-ink)",
        "ask": "background: var(--ask); color: var(--ask-ink)",
        "ok": "background: var(--ok-bg); color: var(--ok)",
        "err": "background: var(--err-bg); color: var(--err)",
        "sel": "background: var(--sel-bg); color: var(--sel)",
        "infra": "background: var(--infra-bg); color: var(--infra)",
    }
    ff = "font-family: var(--mono); " if mono else ""
    return (f'<span style="{tones[tone]}; {ff}font-size: 12px; font-weight: 600; line-height: 18px; padding: 1px 7px; '
            f'border-radius: 5px; white-space: nowrap; flex: none{("; " + extra) if extra else ""}">{esc(text)}</span>')


def label(text, extra=""):
    return f'<div style="font-size: 12px; font-weight: 600; letter-spacing: .02em; text-transform: uppercase; color: var(--muted){("; " + extra) if extra else ""}">{esc(text)}</div>'


# ---------- contrast ----------
def _lin(c):
    c = c / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def lum(hexc):
    hexc = hexc.lstrip("#")
    r, g, b = (int(hexc[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def ratio(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def tok(name, theme):
    for r in ROLES:
        if r[0] == name:
            return r[1] if theme == "light" else r[2]
    raise KeyError(name)
