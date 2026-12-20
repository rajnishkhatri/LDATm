"""Neutral wireframes of the made-up "Notes" app, with markers placed by percentage."""
from kit import ic, esc

IPHONE = 2556 / 1178      # height / width
ANDROID = 1920 / 1080
IPAD = 2360 / 1640

APP_BG = "#fafafa"
APP_INK = "#1f2329"
APP_MUTED = "#6b7280"
APP_LINE = "#e6e8eb"
APP_BTN = "#262a31"


def _box(l, t, w, h, inner="", extra=""):
    return (f'<div style="position: absolute; left: {l:.3f}em; top: {t:.3f}em; width: {w:.3f}em; height: {h:.3f}em; '
            f'{extra}">{inner}</div>')


def layout(kind, r):
    """Return (html, targets) for screen kind at height/width ratio r; width is 18em."""
    H = 18 * r
    t = {}
    out = []
    L, W = 1.1, 15.8

    def rows(names, top, new_first=False):
        for i, n in enumerate(names):
            y = top + 2.7 * i
            badge = ('<span style="float: right; font-size: .72em; font-weight: 600; color: #1d6b3a; background: #e3f3e8; '
                     'padding: .1em .5em; border-radius: .6em; margin-top: .1em">new</span>') if (new_first and i == 0) else ""
            out.append(_box(L, y, W, 2.7, f'<div style="padding-top: .82em; font-size: 1em; color: {APP_INK}">{esc(n)}{badge}</div>',
                            f"border-bottom: 1px solid {APP_LINE}"))
            t[f"row{i}"] = (L, y, W, 2.7)

    if kind in ("list", "list-g"):
        out.append(_box(L, 1.5, W, 2.2, f'<div style="font-size: 1.7em; font-weight: 700; color: {APP_INK}; line-height: 1.2">Notes</div>'))
        names = ["Trip plan", "Meeting notes", "Shopping ideas"]
        if kind == "list-g":
            names = ["Groceries"] + names
        rows(names, 4.6, new_first=(kind == "list-g"))
        by = H - 1.4 - 2.8
        out.append(_box(L, by, W, 2.8, '<div style="text-align: center; padding-top: .78em; font-size: 1em; font-weight: 600; color: #fff">New note</div>',
                        f"background: {APP_BTN}; border-radius: 1.4em"))
        t["new"] = (L, by, W, 2.8)
    elif kind in ("edit-empty", "edit-title", "edit-photo", "sheet"):
        out.append(_box(L, 1.0, 6, 1.9, f'<div style="padding-top: .42em; font-size: .95em; color: #4b5563">‹ Notes</div>'))
        out.append(_box(13.4, 1.0, 3.5, 1.9, f'<div style="text-align: center; padding-top: .42em; font-size: .95em; font-weight: 700; color: {APP_INK}">Save</div>'))
        t["save"] = (13.4, 1.0, 3.5, 1.9)
        titled = kind != "edit-empty"
        ttxt = (f'<span style="color: {APP_INK}">Groceries</span>' if titled else '<span style="color: #9ca3af">Title</span>')
        out.append(_box(L, 3.6, W, 2.8, f'<div style="padding: .42em .5em 0; font-size: 1.45em; font-weight: 700">{ttxt}</div>',
                        f"border-bottom: 1.5px solid {APP_LINE}"))
        t["title"] = (L, 3.6, W, 2.8)
        y0 = 7.4
        if kind == "edit-photo":
            out.append(_box(L, 7.2, 5.2, 1.7, f'<div style="padding-top: .32em; text-align: center; font-size: .82em; font-weight: 600; color: {APP_INK}">1 photo</div>',
                            "background: #eceef1; border-radius: .9em"))
            out.append(_box(L, 9.5, 5.6, 5.6, "", "background: linear-gradient(135deg,#cfd6df,#e7eaee); border-radius: .5em"))
            y0 = 16.2
        for i, wd in enumerate((14.5, 12.2, 13.6, 8.4)):
            out.append(_box(L + .5, y0 + 1.3 * i, wd, .55, "", "background: #eceef1; border-radius: .3em"))
        by = H - 1.4 - 2.8
        out.append(_box(L, by, W, 2.8, f'<div style="text-align: center; padding-top: .74em; font-size: 1em; font-weight: 600; color: {APP_INK}">+ Add attachment</div>',
                        f"border: 1.5px solid #c9cdd3; border-radius: 1.4em; box-sizing: border-box"))
        t["attach"] = (L, by, W, 2.8)
        if kind == "sheet":
            out.append(_box(0, 0, 18, H, "", "background: rgba(17,24,39,.38)"))
            st = H - 16
            out.append(_box(0, st, 18, 16, "", f"background: #ffffff; border-radius: 1.1em 1.1em 0 0"))
            out.append(_box(L, st + 1.2, W, 2.2, f'<div style="font-size: 1.2em; font-weight: 700; color: {APP_INK}">Add attachment</div>'))
            icons = ["image", "camera", "file", "spark"]
            for i, n in enumerate(["Photo", "Photo", "File", "Sketch"]):
                y = st + 3.6 + 2.7 * i
                out.append(_box(L, y, W, 2.7,
                                f'<div style="display: flex; align-items: center; gap: .7em; padding-top: .62em; font-size: 1em; color: {APP_INK}">'
                                f'{ic(icons[i], 15, "#6b7280")}<span>{n}</span></div>',
                                f"border-bottom: 1px solid {APP_LINE if i < 3 else 'transparent'}"))
                t[f"opt{i}"] = (L, y, W, 2.7)
    return "".join(out), t, H


def pct(rect, H):
    l, tp, w, h = rect
    return (l / 18 * 100, tp / H * 100, w / 18 * 100, h / H * 100)


def markers(t, H, box=None, asks=None, gutter=True):
    out = []
    if box:
        x, y, w, h = pct(t[box], H)
        out.append(f'<div aria-hidden="true" style="position: absolute; left: calc({x:.2f}% - 4px); top: calc({y:.2f}% - 4px); '
                   f'width: calc({w:.2f}% + 8px); height: calc({h:.2f}% + 8px); border: 2px solid var(--marker); border-radius: 7px; '
                   f'box-shadow: 0 0 0 2px #ffffff, 0 0 0 3px rgba(0,0,0,.55), inset 0 0 0 1.5px #ffffff; pointer-events: none"></div>')
    for n, name in enumerate(asks or [], 1):
        x, y, w, h = pct(t[name], H)
        out.append(f'<div aria-hidden="true" style="position: absolute; left: calc({x:.2f}% - 4px); top: calc({y:.2f}% - 3px); '
                   f'width: calc({w:.2f}% + 8px); height: calc({h:.2f}% + 6px); border: 2px solid var(--marker); border-radius: 7px; '
                   f'box-shadow: 0 0 0 2px #ffffff, 0 0 0 3px rgba(0,0,0,.55), inset 0 0 0 1.5px #ffffff"></div>')
        cy = y + h / 2
        right = x + w
        if gutter:
            out.append(f'<div aria-hidden="true" style="position: absolute; left: calc({right:.2f}% + 6px); top: calc({cy:.2f}% - 1px); '
                       f'width: calc({100 - right:.2f}% + 6px); height: 2px; background: var(--marker); box-shadow: 0 0 0 1px #ffffff"></div>')
            out.append(f'<div role="img" aria-label="Marker {n}" style="position: absolute; left: calc(100% + 10px); top: calc({cy:.2f}% - 12px); '
                       f'width: 24px; height: 24px; border-radius: 12px; background: var(--marker); color: var(--marker-ink); font-size: 13px; '
                       f'font-weight: 700; display: flex; align-items: center; justify-content: center; '
                       f'box-shadow: 0 0 0 2px #ffffff, 0 0 0 3px rgba(0,0,0,.55); font-family: var(--mono)">{n}</div>')
    return "".join(out)


def phone(kind, W, r=IPHONE, mode="saved", box=None, asks=None, crop=None, label=""):
    """A device frame whose shape comes from the picture. mode: saved | live | plain."""
    inner, t, H = layout(kind, r)
    fs = W / 18
    sh = W * r
    gutter = bool(asks)
    screen = (f'<div style="position: absolute; inset: 0; border-radius: {W * .07:.1f}px; overflow: hidden; background: {APP_BG}; '
              f'font-family: -apple-system, BlinkMacSystemFont, system-ui, sans-serif; line-height: 1.2">'
              f'<div style="position: absolute; inset: 0; font-size: {fs:.3f}px">{inner}</div></div>')
    mk = markers(t, H, box, asks, gutter)
    core = f'<div style="position: relative; width: {W:.0f}px; height: {sh:.0f}px">{screen}{mk}</div>'
    alt = esc(label) if label else "Saved screen"
    if crop:
        # show only the bottom part of the picture, where the question is
        core = (f'<div style="position: relative; width: {W:.0f}px; height: {crop}px; overflow: hidden; border-radius: {W * .07:.1f}px">'
                f'<div style="position: absolute; left: 0; bottom: 0; width: {W:.0f}px; height: {sh:.0f}px">{screen}</div></div>')
        core = (f'<div style="position: relative; width: {W:.0f}px; height: {crop}px">{core}'
                f'<div style="position: absolute; left: 0; bottom: 0; width: {W:.0f}px; height: {sh:.0f}px">{mk}</div></div>')
    if mode == "live":
        return (f'<div role="img" aria-label="{alt}" style="padding: 7px; background: var(--bezel); border-radius: {W * .1 + 7:.0f}px; '
                f'box-shadow: 0 0 0 1px var(--line); flex: none">{core}</div>')
    if mode == "plain":
        return f'<div role="img" aria-label="{alt}" style="flex: none; padding-right: {38 if gutter else 0}px">{core}</div>'
    return (f'<div role="img" aria-label="{alt}" style="padding: 5px {43 if gutter else 5}px 5px 5px; background: var(--panel); '
            f'border: 1px solid var(--control); border-radius: {W * .07 + 5:.0f}px; flex: none; position: relative">{core}</div>')
