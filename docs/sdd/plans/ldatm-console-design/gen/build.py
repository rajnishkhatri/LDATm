"""Write the canvas files, a local preview for measuring, and canvas.json."""
import json, os, re, subprocess, sys, datetime, tempfile, shutil
sys.path.insert(0, os.path.dirname(__file__))
from kit import doc, helmet
import frames as F

HERE = os.path.dirname(os.path.abspath(__file__))
# The canvas files (project/*.dc.html, project/canvas.json) go here; upload them to the Design canvas.
ROOT = os.environ.get("LDATM_DESIGN_OUT", os.path.join(tempfile.gettempdir(), "ldatm-console-design"))
PREV = os.path.join(ROOT, "preview")
# PNG exports of every board, kept in the repo beside this folder.
BOARDS_DIR = os.path.join(os.path.dirname(HERE), "boards")


def _chrome():
    for c in [os.environ.get("CHROME"), shutil.which("google-chrome"), shutil.which("chromium"),
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Google Chrome Dev.app/Contents/MacOS/Google Chrome Dev",
              "/Applications/Chromium.app/Contents/MacOS/Chromium"]:
        if c and os.path.exists(c):
            return c
    sys.exit("No Chrome found: set CHROME to a Chrome or Chromium binary.")


CHROME = _chrome()

# (file, title, page, row, w, h or None, theme, builder)
BOARDS = []


def add(file, title, page, row, w, h, theme, fn):
    BOARDS.append(dict(file=file, title=title, page=page, row=row, w=w, h=h, theme=theme, fn=fn))


def register():
    import sheets as SH
    # page: screens
    add("Main.dc.html", "5 · Needs you: the ask · wide · light", "screens", "5", 1440, 900, "light", lambda: F.s_ask("wide"))
    add("ask-medium.dc.html", "5 · The ask, form error · medium", "screens", "5", 1024, 1000, "light", lambda: F.s_ask("medium", err="Pick a row, or say which one in your own words."))
    add("ask-narrow.dc.html", "5 · The ask · narrow", "screens", "5", 375, None, "light", lambda: F.s_ask("narrow"))
    add("ask-wide-dark.dc.html", "5 · The ask, form error · wide · dark", "screens", "5", 1440, 900, "dark", lambda: F.s_ask("wide", err="Pick a row, or say which one in your own words."))
    add("empty-wide.dc.html", "1 · No run yet · wide", "screens", "1", 1440, 900, "light", lambda: F.s_empty("wide"))
    add("empty-narrow.dc.html", "1 · No run yet · narrow", "screens", "1", 375, None, "light", lambda: F.s_empty("narrow"))
    add("running-wide.dc.html", "2 · Author running, step 4 picked · wide", "screens", "2", 1440, 900, "light", lambda: F.s_running("wide"))
    add("running-medium.dc.html", "2 · Author running, scrolled up · medium", "screens", "2", 1024, 1000, "light", lambda: F.s_running("medium", jump_n=4))
    add("running-narrow.dc.html", "2 · Author running · narrow", "screens", "2", 375, None, "light", lambda: F.s_running("narrow"))
    add("running-wide-dark.dc.html", "2 · Author running · wide · dark", "screens", "2", 1440, 900, "dark", lambda: F.s_running("wide"))
    add("live-wide.dc.html", "3 · Author running, Live · wide", "screens", "3", 1440, 900, "light", lambda: F.s_running("wide", live=True))
    add("intake-wide.dc.html", "4 · Needs you: intake approval · wide", "screens", "4", 1440, 900, "light", lambda: F.s_intake("wide"))
    add("intake-narrow.dc.html", "4 · Intake approval · narrow", "screens", "4", 375, None, "light", lambda: F.s_intake("narrow"))
    add("review-wide.dc.html", "6 · Review, Send it back open · wide", "screens", "6", 1440, 900, "light",
        lambda: F.s_review("wide", reason="The photo should come from the library's Recent album. Check that too."))
    add("review-narrow.dc.html", "6 · Review, Send it back with no reason · narrow", "screens", "6", 375, None, "light",
        lambda: F.s_review("narrow", err="Say why you're sending it back."))
    add("pass-wide.dc.html", "7 · Run finished: PASS · wide", "screens", "7", 1440, 900, "light", lambda: F.s_pass("wide"))
    add("pass-wide-dark.dc.html", "7 · Run finished: PASS · wide · dark", "screens", "7", 1440, 900, "dark", lambda: F.s_pass("wide"))
    # page: endings
    add("end-refused.dc.html", "8a · Refused before it started", "endings", "8a", 1440, 900, "light", F.e_refused)
    add("end-failed.dc.html", "8b · Finished, but failed: turn cap", "endings", "8a", 1440, 900, "light", F.e_failed)
    add("end-infra.dc.html", "8c · Stopped by infrastructure", "endings", "8a", 1440, 900, "light", F.e_infra)
    add("end-crashed.dc.html", "8d · Runner fault", "endings", "8b", 1440, 900, "light", F.e_crashed)
    add("end-stopped.dc.html", "8e · Stopped by the person", "endings", "8b", 1440, 900, "light", F.e_stopped)
    add("small-states.dc.html", "8f · Smaller states and the words for each ending", "endings", "8b", 1440, None, "light", SH.small_states)
    # page: device
    add("device-view.dc.html", "9 · The saved screenshot view · wide", "device", "9", 1440, None, "light", SH.device_view)
    add("device-narrow.dc.html", "9 · The Device panel · narrow", "device", "9", 375, None, "light", SH.device_narrow)
    add("model-text.dc.html", "11 · Model text: word by word and whole turns", "device", "11", 1440, None, "light", SH.model_text)
    # page: runs
    add("runs-wide.dc.html", "10 · Run menu open · wide", "runs", "10", 1440, 900, "light", lambda: SH.runs("wide"))
    add("runs-medium.dc.html", "10 · Run menu open · medium", "runs", "10", 1024, 1000, "light", lambda: SH.runs("medium"))
    add("runs-narrow.dc.html", "10 · Run menu open · narrow", "runs", "10", 375, 812, "light", lambda: SH.runs("narrow"))
    # page: system
    add("sheet-colour.dc.html", "Colour tokens and contrast", "system", "s1", 1440, None, "light", SH.colour)
    add("sheet-css.dc.html", "Tokens as CSS custom properties", "system", "s1", 900, None, "light", SH.css)
    add("sheet-scales.dc.html", "Type, spacing, radius, elevation, motion", "system", "s2", 1440, None, "light", SH.scales)
    add("sheet-controls.dc.html", "Components: controls and their states", "system", "s3", 1440, None, "light", lambda: SH.controls("light"))
    add("sheet-controls-dark.dc.html", "Components: controls · dark", "system", "s3", 1440, None, "dark", lambda: SH.controls("dark"))
    add("sheet-status.dc.html", "Components: status, timeline, markers", "system", "s4", 1440, None, "light", lambda: SH.status("light"))
    add("sheet-status-dark.dc.html", "Components: status · dark", "system", "s4", 1440, None, "dark", lambda: SH.status("dark"))
    # page: notes
    add("notes-interaction.dc.html", "Interaction, keyboard and screen readers", "notes", "n1", 1440, None, "light", SH.interaction)
    add("notes-changes.dc.html", "Change list", "notes", "n2", 1440, None, "light", SH.changes)
    add("notes-proposals.dc.html", "Proposals and open questions", "notes", "n2", 1440, None, "light", SH.proposals)


PAGES = [("screens", "Screens"), ("endings", "Endings and small states"), ("device", "Device view and model text"),
         ("runs", "Choosing a run"), ("system", "Design sheet"), ("notes", "Notes for the owner")]
ROW_TITLES = {
    "1": "1 · No run yet", "2": "2 · Author running, a step picked", "3": "3 · Same, in Live", "4": "4 · Needs you: intake approval",
    "5": "5 · Needs you: the ask", "6": "6 · Needs you: review", "7": "7 · Run finished: PASS",
    "8a": "8 · How a run can end", "8b": "8 · More endings, and the small states", "9": "9 · The saved screenshot view",
    "11": "11 · Model text, both ways", "10": "10 · Choosing among runs", "s1": "Colour", "s2": "Type, space, shape, motion",
    "s3": "Controls", "s4": "Status, timeline, markers", "n1": "Interaction notes", "n2": "Changes, proposals, questions",
}
ROW_ORDER = {"screens": ["5", "1", "2", "3", "4", "6", "7"], "endings": ["8a", "8b"], "device": ["9", "11"], "runs": ["10"],
             "system": ["s1", "s2", "s3", "s4"], "notes": ["n1", "n2"]}


def inner_of(html):
    m = re.search(r"</helmet>\n(.*)\n</x-dc>", html, re.S)
    return m.group(1)


def css_of():
    return re.search(r"<style>\n(.*)\n</style>", helmet(), re.S).group(1)


def render_all(only=None):
    os.makedirs(ROOT + "/project", exist_ok=True)
    os.makedirs(PREV, exist_ok=True)
    out = {}
    for b in BOARDS:
        if only and b["file"] not in only:
            continue
        html = doc(b["title"], b["fn"](), b["w"], b["h"], b["theme"])
        b["html"] = html
        out[b["file"]] = b
    return out


MEASURE_JS = """
<script>
window.addEventListener('load', () => {
  const res = {};
  document.querySelectorAll('[data-board]').forEach(el => {
    const r = el.firstElementChild;
    const over = [];
    r.querySelectorAll('*').forEach(c => {
      const st = c.getAttribute('style') || '';
      if (/overflow: hidden/.test(st) && c.getAttribute('role') !== 'log' && c.scrollHeight > c.clientHeight + 2 && !/position: absolute; inset: 0/.test(st))
        over.push((c.closest('section') ? c.closest('section').getAttribute('aria-label') : c.tagName) + ':' + (c.scrollHeight - c.clientHeight));
    });
    const log = r.querySelectorAll('[role=log]');
    res[el.dataset.board] = {h: Math.ceil(r.scrollHeight), over: over.slice(0, 6)};
  });
  const pre = document.createElement('pre'); pre.id = 'out'; pre.textContent = JSON.stringify(res); document.body.appendChild(pre);
});
</script>"""


def measure(boards):
    css = css_of()
    parts = []
    for f, b in boards.items():
        root = inner_of(b["html"])
        if b["h"] is None:
            root = root.replace("position: relative; overflow: hidden;", "position: relative; overflow: visible;", 1)
        parts.append(f'<div data-board="{f}" style="margin-bottom: 40px">{root}</div>')
    page = f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{''.join(parts)}{MEASURE_JS}</body></html>"
    p = PREV + "/measure.html"
    open(p, "w").write(page)
    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--virtual-time-budget=3000", "--dump-dom", "file://" + p],
                       capture_output=True, text=True, timeout=120)
    m = re.search(r'<pre id="out">(.*?)</pre>', r.stdout, re.S)
    if not m:
        print(r.stderr[-2000:])
        return {}
    import html as H
    return json.loads(H.unescape(m.group(1)))


def shot(b, name=None):
    css = css_of()
    root = inner_of(b["html"])
    h = b["h"] or b["mh"]
    page = f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body style='margin:0'>{root}</body></html>"
    p = f"{PREV}/{b['file']}.html"
    open(p, "w").write(page)
    png = os.path.join(BOARDS_DIR, (name or b["file"].replace(".dc.html", "")) + ".png")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={b['w']},{h}", "--virtual-time-budget=2000",
                    f"--screenshot={png}", "file://" + p], capture_output=True, timeout=120)
    return png


def write_files(boards):
    for f, b in boards.items():
        html = b["html"]
        if b["h"] is None:
            h = b["mh"]
            html = html.replace(f'style="width: {b["w"]}px; position: relative;', f'style="width: {b["w"]}px; height: {h}px; position: relative;', 1)
            html = html.replace('"height":900}', f'"height":{h}}}', 1)
            b["final_h"] = h
        else:
            b["final_h"] = b["h"]
        open(f"{ROOT}/project/{f}", "w").write(html)


def canvas_json(boards):
    bj, order, notes = {}, [], {}
    for pid, _ in PAGES:
        y = 0
        for row in ROW_ORDER[pid]:
            items = [b for b in BOARDS if b["page"] == pid and b["row"] == row and b["file"] in boards]
            if not items:
                continue
            x = 0
            rowh = 0
            notes[f"t-{pid}-{row}"] = {"x": 0, "y": y, "text": ROW_TITLES[row], "kind": "title1", "maxW": 2400, "page": pid}
            y += 240
            for b in items:
                h = b["final_h"]
                bj[b["file"]] = {"x": x, "y": y, "w": b["w"], "h": h, "title": b["title"], "page": pid}
                order.append(b["file"])
                x += b["w"] + 80
                rowh = max(rowh, h)
            y += rowh + 160
    return {"v": 3, "createdOnFiles": {"v": 1, "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
            "title": "LDATm console design", "launch": {"view": "canvas", "page": "screens"},
            "pages": [{"id": p, "name": n} for p, n in PAGES], "boards": bj, "order": order, "notes": notes, "designSystems": []}


if __name__ == "__main__":
    register()
    only = sys.argv[1].split(",") if len(sys.argv) > 1 and sys.argv[1] != "all" else None
    bs = render_all(only)
    res = measure(bs)
    for f, b in bs.items():
        r = res.get(f, {})
        b["mh"] = r.get("h", b["h"] or 900)
        flag = ""
        if b["h"] and r.get("h", 0) > b["h"] + 1:
            flag = f"  OVERFLOW root {r['h']} > {b['h']}"
        print(f"{f:32} h={b['h']} measured={r.get('h')} over={r.get('over')}{flag}")
    write_files(bs)
    if "--shots" in sys.argv:
        for f, b in bs.items():
            shot(b)
    if "--canvas" in sys.argv:
        json.dump(canvas_json(bs), open(ROOT + "/project/canvas.json", "w"), indent=1)
        print("canvas.json written")
