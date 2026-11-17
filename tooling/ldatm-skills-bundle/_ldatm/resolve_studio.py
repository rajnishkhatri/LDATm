#!/usr/bin/env python3
"""resolve_studio — optional internal-browser interactive tap-capture studio (P04).

Mirrors the live Appium screen in Cursor's or Claude's internal browser (127.0.0.1).
Each HITL tap/input on the mirrored screen resolves (x, y) against page-source.xml
into the highest locator-ladder rung (id -> text -> structural -> offset+under-tap,
plus a tight PNG crop when blind), forwards the action to Appium when live, and
writes schema-valid navigation-trace.json with zero LLM calls per tap.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import base64
import html
import http.server
import json
import os
import re
import secrets
import struct
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
import zlib
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from schema_check import validate_payload

DEFAULT_SUBJECTS = Path.home() / "Documents" / "LDATm-subjects"
CONTAINER_TAGS = {
    "XCUIElementTypeApplication",
    "XCUIElementTypeWindow",
    "XCUIElementTypeCollectionView",
    "XCUIElementTypeTable",
    "XCUIElementTypeScrollView",
    "XCUIElementTypeNavigationBar",
    "androidx.recyclerview.widget.RecyclerView",
    "android.widget.ScrollView",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_diff_s(start_iso: str, end_iso: str) -> float:
    s = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    e = datetime.fromisoformat(end_iso.replace("Z", "+00:00"))
    return round(max(0.0, (e - s).total_seconds()), 3)


def local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_bounds(elem: ET.Element) -> tuple[float, float, float, float] | None:
    """Support both iOS XCUITest (x,y,width,height) and Android bounds='[l,t][r,b]'."""
    if all(k in elem.attrib for k in ("x", "y", "width", "height")):
        try:
            return (
                float(elem.attrib["x"]),
                float(elem.attrib["y"]),
                float(elem.attrib["width"]),
                float(elem.attrib["height"]),
            )
        except ValueError:
            return None
    b = elem.attrib.get("bounds")
    if b:
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", b.replace(" ", ""))
        if m:
            l, t, r, bot = (float(x) for x in m.groups())
            return (l, t, max(0.0, r - l), max(0.0, bot - t))
    return None


def _png_chunk(ctype: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)


def make_rgb_png(width: int, height: int, rgb: tuple[int, int, int] = (30, 41, 59)) -> bytes:
    """Stdlib-only valid RGB PNG generator for synthetic screenshots and selftests."""
    raw = bytes(rgb) * width * height
    return encode_rgb_png(width, height, raw)


def encode_rgb_png(width: int, height: int, rgb: bytes) -> bytes:
    if len(rgb) != width * height * 3:
        raise ValueError(f"RGB buffer length {len(rgb)} != {width}*{height}*3")
    rows = b"".join(b"\x00" + rgb[y * width * 3 : (y + 1) * width * 3] for y in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", zlib.compress(rows)) + _png_chunk(b"IEND", b"")


def _paeth(left: int, up: int, up_left: int) -> int:
    estimate = left + up - up_left
    dl, du, dul = abs(estimate - left), abs(estimate - up), abs(estimate - up_left)
    if dl <= du and dl <= dul:
        return left
    if du <= dul:
        return up
    return up_left


def _unfilter_scanline(filter_type: int, scan: bytes, prev: bytes, bpp: int) -> bytes:
    out = bytearray(len(scan))
    for i, value in enumerate(scan):
        left = out[i - bpp] if i >= bpp else 0
        up = prev[i] if prev else 0
        up_left = prev[i - bpp] if prev and i >= bpp else 0
        if filter_type == 0:
            pred = 0
        elif filter_type == 1:
            pred = left
        elif filter_type == 2:
            pred = up
        elif filter_type == 3:
            pred = (left + up) // 2
        elif filter_type == 4:
            pred = _paeth(left, up, up_left)
        else:
            raise ValueError(f"unsupported PNG filter {filter_type}")
        out[i] = (value + pred) & 0xFF
    return bytes(out)


def decode_rgb_png(png_bytes: bytes) -> tuple[int, int, bytes]:
    """Decode a non-interlaced 8-bit RGB or RGBA PNG into tightly packed RGB bytes."""
    if png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos = 8
    ihdr = b""
    idat = bytearray()
    while pos + 8 <= len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        start = pos + 8
        chunk = png_bytes[start : start + length]
        if len(chunk) != length:
            raise ValueError("truncated PNG chunk")
        pos = start + length + 4
        if ctype == b"IHDR":
            ihdr = chunk
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if len(ihdr) < 13:
        raise ValueError("PNG missing IHDR")
    width, height, bit, color, comp, filt, inter = struct.unpack(">IIBBBBB", ihdr[:13])
    if bit != 8 or color not in (2, 6) or comp != 0 or filt != 0 or inter != 0:
        raise ValueError("PNG encoding is outside the stdlib cropper")
    channels = 3 if color == 2 else 4
    raw = zlib.decompress(bytes(idat))
    stride = width * channels
    rows = []
    prev = b""
    offset = 0
    for _ in range(height):
        if offset >= len(raw):
            raise ValueError("PNG rows truncated")
        filter_type = raw[offset]
        offset += 1
        scan = raw[offset : offset + stride]
        if len(scan) != stride:
            raise ValueError("PNG scanline truncated")
        offset += stride
        prev = _unfilter_scanline(filter_type, scan, prev, channels)
        rows.append(prev)
    packed = bytearray()
    for row in rows:
        if channels == 3:
            packed.extend(row)
        else:
            for i in range(0, len(row), 4):
                packed.extend(row[i : i + 3])
    return width, height, bytes(packed)


def png_dimensions(png_bytes: bytes) -> tuple[int, int]:
    if png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        return (393, 852)
    w, h = struct.unpack(">II", png_bytes[16:24])
    return (int(w), int(h))


def crop_png(src_png: Path, out_png: Path, px_box: tuple[int, int, int, int]) -> bool:
    """Crop src_png to (left, top, width, height).

    Returns False, and does not leave a file, when the rectangle cannot be cut
    from real pixels. A solid-color stand-in is not a vision crop.
    """
    left, top, width, height = px_box
    width, height = max(1, width), max(1, height)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    if out_png.is_file():
        out_png.unlink()

    def box_inside(img_w: int, img_h: int) -> bool:
        return left >= 0 and top >= 0 and width > 0 and height > 0 and left + width <= img_w and top + height <= img_h

    try:
        from PIL import Image  # type: ignore

        with Image.open(src_png) as im:
            if not box_inside(im.width, im.height):
                return False
            im.crop((left, top, left + width, top + height)).save(out_png, format="PNG")
        return out_png.is_file() and out_png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    except ImportError:
        pass
    except (OSError, ValueError):
        pass

    try:
        img_w, img_h, rgb = decode_rgb_png(src_png.read_bytes())
    except (OSError, ValueError, zlib.error, struct.error):
        img_w, img_h, rgb = 0, 0, b""
    if rgb and box_inside(img_w, img_h):
        cropped = bytearray()
        for y in range(top, top + height):
            start = (y * img_w + left) * 3
            cropped.extend(rgb[start : start + width * 3])
        out_png.write_bytes(encode_rgb_png(width, height, bytes(cropped)))
        return True
    if not box_inside(*png_dimensions(src_png.read_bytes())):
        return False
    if Path("/usr/bin/sips").is_file():
        try:
            subprocess.run(
                [
                    "/usr/bin/sips",
                    "--cropOffset",
                    str(max(0, top)),
                    str(max(0, left)),
                    "-c",
                    str(height),
                    str(width),
                    str(src_png),
                    "--out",
                    str(out_png),
                ],
                capture_output=True,
                check=True,
                timeout=5,
            )
            if out_png.is_file() and out_png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n":
                return True
        except (OSError, subprocess.TimeoutExpired, subprocess.CalledProcessError):
            pass
    if out_png.is_file():
        out_png.unlink()
    return False


_FULLSCREEN_TAGS = {"XCUIElementTypeApplication", "XCUIElementTypeWindow"}


def _is_visible(elem: ET.Element) -> bool:
    return elem.attrib.get("visible", "true").lower() != "false"


def _node_id(elem: ET.Element) -> str:
    return (elem.attrib.get("name") or elem.attrib.get("resource-id") or "").strip()


def _node_text(elem: ET.Element) -> str:
    """Accessible name. `value` is the field contents, not a locator."""
    return (elem.attrib.get("label") or elem.attrib.get("text") or "").strip()


def resolve_point_on_tree(
    xml_path: Path,
    png_path: Path,
    x: float,
    y: float,
    crops_dir: Path,
    step_idx: int,
) -> tuple[str, dict, str | None]:
    """Resolve logical (x, y) against page-source.xml using the closed 4-rung ladder (+ crop on blind).

    The smallest box that contains the point is the hit target, then the ladder
    climbs through non-container ancestors. An anonymous inner node must not hide
    the unique id of the control that owns it, and a container's id must not
    replace a duplicate child (that child stays on the structural rung).
    """
    tree = ET.parse(xml_path)
    root = tree.getroot()
    parent_map: dict[ET.Element, ET.Element] = {c: p for p in root.iter() for c in p}

    id_counts: Counter[str] = Counter()
    text_counts: Counter[str] = Counter()
    all_nodes: list[tuple[ET.Element, tuple[float, float, float, float]]] = []

    app_box: tuple[float, float, float, float] | None = None
    for elem in root.iter():
        tag = local_tag(elem.tag)
        box = parse_bounds(elem)
        if box is None or box[2] <= 0 or box[3] <= 0:
            continue
        if tag == "XCUIElementTypeApplication" or app_box is None:
            if app_box is None or tag == "XCUIElementTypeApplication":
                app_box = box
        # Hidden twins still consume uniqueness. They are not tap targets.
        nid = _node_id(elem)
        lbl = _node_text(elem)
        if nid:
            id_counts[nid] += 1
        if lbl:
            text_counts[lbl] += 1
        if not _is_visible(elem):
            continue
        all_nodes.append((elem, box))

    if app_box is None:
        app_box = (0.0, 0.0, 393.0, 852.0)
    screen_area = max(1.0, app_box[2] * app_box[3])

    def unique_id(elem: ET.Element) -> str:
        nid = _node_id(elem)
        return nid if nid and id_counts[nid] == 1 else ""

    def unique_text(elem: ET.Element) -> str:
        lbl = _node_text(elem)
        return lbl if lbl and text_counts[lbl] == 1 else ""

    def is_specific(tag: str, box: tuple[float, float, float, float]) -> bool:
        if tag in _FULLSCREEN_TAGS:
            return False
        return (box[2] * box[3]) < 0.85 * screen_area

    hits = [
        (el, bx)
        for el, bx in all_nodes
        if bx[0] <= x <= (bx[0] + bx[2]) and bx[1] <= y <= (bx[1] + bx[3])
    ]
    hits.sort(key=lambda item: (item[1][2] * item[1][3], 1 if local_tag(item[0].tag) in CONTAINER_TAGS else 0))

    if not hits:
        return (
            "offset+under-tap",
            {"x": round(x, 1), "y": round(y, 1), "under_tap": "none"},
            _cut_blind_crop(png_path, crops_dir, step_idx, app_box, (x - 24, y - 24, 48, 48)),
        )

    specific = [(el, bx) for el, bx in hits if is_specific(local_tag(el.tag), bx)]
    pool = specific or hits
    target, tbox = pool[0]
    ttag = local_tag(target.tag)

    # Climb only while the ancestor is still the same control, not a grid or the screen.
    chain = [target]
    anc = parent_map.get(target)
    while anc is not None:
        atag = local_tag(anc.tag)
        abox = parse_bounds(anc)
        if atag in CONTAINER_TAGS or atag in _FULLSCREEN_TAGS:
            break
        if abox is None or (abox[2] * abox[3]) >= 0.5 * screen_area:
            break
        chain.append(anc)
        anc = parent_map.get(anc)

    for elem in chain:
        tid = unique_id(elem)
        if tid:
            return ("id", {"id": tid, "type": local_tag(elem.tag)}, None)
    for elem in chain:
        tlbl = unique_text(elem)
        if tlbl:
            return ("text", {"text": tlbl, "type": local_tag(elem.tag)}, None)

    if is_specific(ttag, tbox):
        anc = parent_map.get(target)
        while anc is not None:
            atag = local_tag(anc.tag)
            aid = _node_id(anc)
            if (aid and id_counts[aid] == 1) or atag in CONTAINER_TAGS:
                siblings = [
                    child
                    for child in list(anc)
                    if local_tag(child.tag) == ttag and _is_visible(child) and parse_bounds(child) is not None
                ]
                if target in siblings:
                    return (
                        "structural",
                        {
                            "parent_id": aid or None,
                            "parent_type": atag,
                            "child_type": ttag,
                            "index": siblings.index(target),
                            "duplicate_name": _node_id(target) or _node_text(target) or None,
                        },
                        None,
                    )
            anc = parent_map.get(anc)

    crop_box = tbox if (tbox[2] * tbox[3]) < 0.5 * screen_area else (max(0.0, x - 32.0), max(0.0, y - 32.0), 64.0, 64.0)
    crop_file = _cut_blind_crop(png_path, crops_dir, step_idx, app_box, crop_box)
    under = f"type={ttag} name={_node_id(target)} label={_node_text(target)}"
    return (
        "offset+under-tap",
        {"x": round(x, 1), "y": round(y, 1), "under_tap": under},
        crop_file,
    )


def _cut_blind_crop(
    png_path: Path,
    crops_dir: Path,
    step_idx: int,
    app_box: tuple[float, float, float, float],
    logical_box: tuple[float, float, float, float],
) -> str | None:
    if not png_path.is_file():
        return None
    img_w, img_h = png_dimensions(png_path.read_bytes())
    sx = img_w / max(1.0, app_box[2])
    sy = img_h / max(1.0, app_box[3])
    left = max(0, int(round(logical_box[0] * sx)))
    top = max(0, int(round(logical_box[1] * sy)))
    width = max(8, int(round(logical_box[2] * sx)))
    height = max(8, int(round(logical_box[3] * sy)))
    if left >= img_w or top >= img_h:
        return None
    width = min(width, img_w - left)
    height = min(height, img_h - top)
    if width < 1 or height < 1:
        return None
    out = crops_dir / f"crop-step-{step_idx:02d}.png"
    if not crop_png(png_path, out, (left, top, width, height)):
        return None
    return str(out)


class LiveBridge:
    """Thin optional Appium HTTP WebDriver bridge (used when --live is enabled; no-op on fixture mode)."""

    def __init__(self, session_url: str | None, frames_dir: Path, initial_xml: Path, initial_png: Path):
        self.session_url = session_url
        self.frames_dir = frames_dir
        self.current_xml = initial_xml
        self.current_png = initial_png
        self.counter = 0

    def refresh_capture(self) -> tuple[Path, Path]:
        if not self.session_url:
            return self.current_xml, self.current_png
        self.counter += 1
        xml_out = self.frames_dir / f"screen-{self.counter:02d}.xml"
        png_out = self.frames_dir / f"screen-{self.counter:02d}.png"
        with urllib.request.urlopen(f"{self.session_url}/source", timeout=20) as r1:
            xml_text = json.loads(r1.read().decode("utf-8"))["value"]
            xml_out.write_text(xml_text, encoding="utf-8")
        with urllib.request.urlopen(f"{self.session_url}/screenshot", timeout=20) as r2:
            b64 = json.loads(r2.read().decode("utf-8"))["value"]
            png_out.write_bytes(base64.b64decode(b64))
        self.current_xml, self.current_png = xml_out, png_out
        return xml_out, png_out

    def _post_actions(self, actions: dict) -> None:
        req = urllib.request.Request(
            f"{self.session_url}/actions",
            data=json.dumps(actions).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=20).read()

    def _pointer_action(self, x: float, y: float) -> dict:
        return {
            "type": "pointer",
            "id": "finger1",
            "parameters": {"pointerType": "touch"},
            "actions": [
                {"type": "pointerMove", "duration": 0, "x": int(round(x)), "y": int(round(y))},
                {"type": "pointerDown", "button": 0},
                {"type": "pause", "duration": 80},
                {"type": "pointerUp", "button": 0},
            ],
        }

    def perform_tap(self, x: float, y: float) -> None:
        if not self.session_url:
            return
        self._post_actions({"actions": [self._pointer_action(x, y)]})
        time.sleep(0.8)
        self.refresh_capture()

    def perform_type(self, x: float, y: float, text: str) -> None:
        """Focus the control and send the characters. Fixture mode (no session) is a no-op."""
        if not self.session_url:
            return
        keys = []
        for ch in text:
            keys.append({"type": "keyDown", "value": ch})
            keys.append({"type": "keyUp", "value": ch})
        self._post_actions(
            {
                "actions": [
                    self._pointer_action(x, y),
                    {"type": "key", "id": "keyboard", "actions": keys},
                ]
            }
        )
        time.sleep(0.4)
        self.refresh_capture()


def render_studio_html(run_id: str, csrf_token: str, logical_w: float, logical_h: float) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>LDATm Resolve Studio ({html.escape(run_id)})</title>
<style>
  :root {{ color-scheme: light dark; --bg: #0f172a; --fg: #f1f5f9; --card: #1e293b; --border: #334155; --accent: #3b82f6; }}
  @media (prefers-color-scheme: light) {{ :root {{ --bg: #f8fafc; --fg: #0f172a; --card: #ffffff; --border: #cbd5e1; --accent: #2563eb; }} }}
  body {{ margin: 0; padding: 16px; font: 13px/1.4 -apple-system, sans-serif; background: var(--bg); color: var(--fg); }}
  .layout {{ display: grid; grid-template-columns: 340px 1fr; gap: 16px; max-width: 1080px; margin: 0 auto; }}
  .panel {{ border: 1px solid var(--border); background: var(--card); border-radius: 8px; padding: 12px; }}
  #screenImg {{ width: 100%; border: 1px solid var(--border); border-radius: 6px; cursor: crosshair; display: block; }}
  input[type="text"] {{ width: 100%; padding: 6px 8px; margin-bottom: 8px; border: 1px solid var(--border); border-radius: 5px; background: var(--bg); color: var(--fg); }}
  button {{ padding: 8px 12px; border-radius: 6px; border: 1px solid var(--border); cursor: pointer; font-weight: 500; margin-right: 6px; }}
  .primary {{ background: var(--accent); color: #fff; border-color: transparent; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 12px; }}
  th, td {{ text-align: left; padding: 6px; border-bottom: 1px solid var(--border); }}
</style>
</head>
<body>
<div class="layout">
  <div class="panel">
    <h2 style="margin:0 0 8px;font-size:15px;">Tap Screen to Ground Step</h2>
    <input type="text" id="intentNote" placeholder="Optional 3-word intent (e.g. open gallery)">
    <input type="text" id="textInput" placeholder="Optional text to type after tap">
    <img id="screenImg" src="/screen.png?t=0" alt="Live device mirror">
    <div style="margin-top:8px;">
      <button type="button" onclick="snapshotOnly()">Snapshot Current Screen</button>
    </div>
  </div>
  <div class="panel">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <h2 style="margin:0;font-size:15px;">Recorded Walkthrough (<code>{html.escape(run_id)}</code>)</h2>
      <button type="button" class="primary" onclick="finishWalkthrough()">Finish Walkthrough</button>
    </div>
    <p id="msg" style="margin:8px 0;"></p>
    <table>
      <thead><tr><th>#</th><th>Action</th><th>Rung</th><th>Locator</th><th>Intent</th></tr></thead>
      <tbody id="stepsBody"></tbody>
    </table>
  </div>
</div>
<script>
const CSRF = {json.dumps(csrf_token)};
const LOGICAL_W = {logical_w};
const LOGICAL_H = {logical_h};
document.getElementById('screenImg').addEventListener('click', async (ev) => {{
  const rect = ev.target.getBoundingClientRect();
  const x = ((ev.clientX - rect.left) / rect.width) * LOGICAL_W;
  const y = ((ev.clientY - rect.top) / rect.height) * LOGICAL_H;
  const textVal = document.getElementById('textInput').value;
  await sendStep(textVal ? 'type' : 'tap', x, y, textVal);
  document.getElementById('textInput').value = '';
  document.getElementById('intentNote').value = '';
}});
async function snapshotOnly() {{
  await sendStep('snapshot', null, null, null);
}}
async function sendStep(action, x, y, textInput) {{
  const res = await fetch('/step', {{
    method: 'POST',
    headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{
      csrf_token: CSRF,
      action: action,
      x: x,
      y: y,
      text_input: textInput || null,
      intent_note: document.getElementById('intentNote').value || ''
    }})
  }});
  const step = await res.json();
  if (!res.ok) {{
    document.getElementById('msg').textContent = step.error || 'step failed';
    return;
  }}
  appendStep(step);
  document.getElementById('screenImg').src = '/screen.png?t=' + Date.now();
}}
function appendStep(step) {{
  const tr = document.createElement('tr');
  const values = [
    String(step.index ?? ''),
    String(step.action ?? ''),
    String(step.resolved_rung ?? ''),
    JSON.stringify(step.locator ?? {{}}),
    String(step.intent_note ?? '')
  ];
  values.forEach((value, i) => {{
    const td = document.createElement('td');
    if (i === 2) {{
      const strong = document.createElement('strong');
      strong.textContent = value;
      td.appendChild(strong);
    }} else if (i === 3) {{
      const code = document.createElement('code');
      code.textContent = value;
      td.appendChild(code);
    }} else {{
      td.textContent = value;
    }}
    tr.appendChild(td);
  }});
  document.getElementById('stepsBody').appendChild(tr);
}}
async function finishWalkthrough() {{
  const res = await fetch('/finish', {{
    method: 'POST',
    headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ csrf_token: CSRF }})
  }});
  const out = await res.json();
  document.getElementById('msg').textContent = 'Saved navigation-trace.json (' + out.steps_count + ' steps). Handing off to ldatm-author.';
}}
</script>
</body>
</html>"""


def make_studio_server(run_dir: Path, run_id: str, bridge: LiveBridge, port: int) -> tuple[http.server.HTTPServer, str]:
    csrf_token = secrets.token_urlsafe(24)
    started_at = utc_now()
    steps: list[dict] = []
    crops_dir = run_dir / "resolve-crops"
    crops_dir.mkdir(parents=True, exist_ok=True)

    root_el = ET.parse(bridge.current_xml).getroot()
    app_box = parse_bounds(root_el) or (0.0, 0.0, 393.0, 852.0)
    for el in root_el.iter():
        if local_tag(el.tag) == "XCUIElementTypeApplication":
            app_box = parse_bounds(el) or app_box
            break

    class StudioHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            return

        def _send_json(self, code: int, obj: dict) -> None:
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            route = self.path.split("?", 1)[0]
            if route == "/screen.png":
                blob = bridge.current_png.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(blob)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(blob)
                return
            if route in ("/", "/index.html"):
                page = render_studio_html(run_id, csrf_token, app_box[2], app_box[3]).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                return
            self._send_json(404, {"error": "not_found"})

        def do_POST(self) -> None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
                self._send_json(400, {"error": "invalid_json"})
                return
            supplied = str(body.get("csrf_token") or "")
            if len(supplied) != len(csrf_token) or not secrets.compare_digest(supplied, csrf_token):
                self._send_json(403, {"error": "csrf_token_mismatch"})
                return
            if self.path == "/step":
                idx = len(steps) + 1
                action = body.get("action", "tap")
                xml_snap = bridge.current_xml
                png_snap = bridge.current_png
                if action == "snapshot" or body.get("x") is None or body.get("y") is None:
                    xml_snap, png_snap = bridge.refresh_capture()
                    rung, locator, crop_path = "snapshot_only", {}, None
                    tap_xy = None
                else:
                    x, y = float(body["x"]), float(body["y"])
                    rung, locator, crop_path = resolve_point_on_tree(
                        xml_snap, png_snap, x, y, crops_dir, idx
                    )
                    tap_xy = [round(x, 1), round(y, 1)]
                    text_input = body.get("text_input")
                    if action == "type" and isinstance(text_input, str) and text_input:
                        locator = dict(locator)
                        locator["input_text"] = text_input
                        bridge.perform_type(x, y, text_input)
                    else:
                        bridge.perform_tap(x, y)
                rec = {
                    "index": idx,
                    "action": action,
                    "tap_xy": tap_xy,
                    "text_input_redacted": "[typed]" if body.get("text_input") else None,
                    "intent_note": str(body.get("intent_note") or ""),
                    "resolved_rung": rung,
                    "locator": locator,
                    "crop_path": crop_path,
                    "page_source_path": str(xml_snap),
                    "screenshot_path": str(png_snap),
                }
                steps.append(rec)
                self._send_json(200, rec)
                return
            if self.path == "/finish":
                fin = utc_now()
                trace = {
                    "schema_version": "1.0",
                    "run_id": run_id,
                    "started_at": started_at,
                    "finished_at": fin,
                    "duration_s": iso_diff_s(started_at, fin),
                    "steps": steps,
                }
                errs = validate_payload("navigation-trace", trace)
                if errs:
                    self._send_json(400, {"error": "; ".join(errs)})
                    return
                out_path = run_dir / "navigation-trace.json"
                out_path.write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")
                self._send_json(200, {"status": "finished", "steps_count": len(steps), "trace_path": str(out_path)})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            self._send_json(404, {"error": "not_found"})

    httpd = http.server.HTTPServer(("127.0.0.1", port), StudioHandler)
    return httpd, csrf_token


def resolve_run_dir(run_dir_arg: str | None, subjects_root_arg: str | None) -> Path:
    if run_dir_arg:
        return Path(run_dir_arg).expanduser().resolve()
    subjects_root = Path(subjects_root_arg).expanduser().resolve() if subjects_root_arg else DEFAULT_SUBJECTS
    pointer = subjects_root / "runs" / ".active-run"
    if pointer.is_file():
        return Path(pointer.read_text(encoding="utf-8").strip()).resolve()
    raise FileNotFoundError("No --run-dir provided and no runs/.active-run pointer found.")


def _flag_or_env(value: str | None, env_key: str) -> tuple[str | None, bool]:
    """Resolve a CLI flag. A `${NAME}` placeholder comes from the preview config.

    Returns (resolved, unresolved_placeholder). An unresolved placeholder must
    not fall through to runs/.active-run.
    """
    if value and not (value.startswith("${") and value.endswith("}")):
        return value, False
    env_val = os.environ.get(env_key, "").strip()
    if env_val:
        return env_val, False
    return None, bool(value and value.startswith("${"))


def cmd_serve(args: argparse.Namespace) -> int:
    run_dir_arg, run_unresolved = _flag_or_env(args.run_dir, "LDATM_RUN_DIR")
    session_id, session_unresolved = _flag_or_env(args.session_id, "LDATM_SESSION_ID")
    if run_unresolved or session_unresolved:
        sys.stderr.write(
            "ERROR: ldatm-resolve preview requires LDATM_RUN_DIR and LDATM_SESSION_ID "
            "(refusing runs/.active-run).\n"
        )
        return 2
    run_dir = resolve_run_dir(run_dir_arg, args.subjects_root)
    intake = json.loads((run_dir / "intake.json").read_text(encoding="utf-8"))
    frames_dir = run_dir / "resolve-frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    xml_path = Path(args.xml) if args.xml else (frames_dir / "screen-00.xml")
    png_path = Path(args.png) if args.png else (frames_dir / "screen-00.png")
    session_url = None
    if session_id:
        session_url = intake["target"]["appium_url"].rstrip("/") + f"/session/{session_id}"
    bridge = LiveBridge(session_url, frames_dir, xml_path, png_path)
    if session_url and not xml_path.is_file():
        bridge.refresh_capture()
    port = int(args.port if args.port is not None else os.environ.get("PORT", "0"))
    httpd, _ = make_studio_server(run_dir, intake["run_id"], bridge, port)
    actual_port = httpd.server_address[1]
    state = {"url": f"http://127.0.0.1:{actual_port}/", "port": actual_port, "pid": os.getpid(), "run_dir": str(run_dir)}
    (run_dir / "resolve-server-state.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(state), flush=True)
    try:
        httpd.serve_forever()
    finally:
        httpd.server_close()
    return 0


def cmd_wait(args: argparse.Namespace) -> int:
    run_dir = resolve_run_dir(args.run_dir, args.subjects_root)
    trace_path = run_dir / "navigation-trace.json"
    deadline = time.monotonic() + float(args.timeout)
    while time.monotonic() < deadline:
        if trace_path.is_file():
            data = json.loads(trace_path.read_text(encoding="utf-8"))
            errs = validate_payload("navigation-trace", data)
            if errs:
                sys.stderr.write(f"ERROR: invalid navigation-trace.json: {errs}\n")
                return 2
            print(json.dumps({"status": "trace_ready", "trace_path": str(trace_path), "steps": len(data["steps"])}))
            return 0
        time.sleep(0.2)
    sys.stderr.write("ERROR: timed out waiting for navigation-trace.json\n")
    return 1


def run_selftest() -> int:
    failures: list[str] = []

    def expect(cond: bool, msg: str) -> None:
        if not cond:
            failures.append(msg)

    sample_xml = """<?xml version="1.0" encoding="UTF-8"?>
<XCUIElementTypeApplication type="XCUIElementTypeApplication" name="WordPress" x="0" y="0" width="393" height="852" visible="true">
  <XCUIElementTypeWindow type="XCUIElementTypeWindow" x="0" y="0" width="393" height="852" visible="true">
    <!-- 1. Unique accessibility id -->
    <XCUIElementTypeButton type="XCUIElementTypeButton" name="floatingCreateButton" label="Create" x="320" y="745" width="56" height="56" visible="true">
      <XCUIElementTypeOther type="XCUIElementTypeOther" name="" label="" x="330" y="755" width="30" height="30" visible="true"/>
    </XCUIElementTypeButton>
    <!-- 2. Empty id, unique text label -->
    <XCUIElementTypeTextView type="XCUIElementTypeTextView" name="" label="Post title. Empty" x="16" y="110" width="360" height="44" visible="true"/>
    <!-- 3. Duplicate-named photo cells inside CollectionView -> must resolve structural -->
    <XCUIElementTypeCollectionView type="XCUIElementTypeCollectionView" name="PhotosGrid" x="0" y="200" width="393" height="300" visible="true">
      <XCUIElementTypeImage type="XCUIElementTypeImage" name="Photo, November 14, 11:44 AM" label="Photo, November 14, 11:44 AM" x="0" y="200" width="130" height="130" visible="false"/>
      <XCUIElementTypeImage type="XCUIElementTypeImage" name="Photo, November 14, 11:44 AM" label="Photo, November 14, 11:44 AM" x="0" y="200" width="130" height="130" visible="true">
        <XCUIElementTypeImage type="XCUIElementTypeImage" name="PhotoNested" label="PhotoNested" x="10" y="210" width="20" height="20" visible="true"/>
      </XCUIElementTypeImage>
      <XCUIElementTypeImage type="XCUIElementTypeImage" name="Photo, November 14, 11:44 AM" label="Photo, November 14, 11:44 AM" x="131" y="200" width="130" height="130" visible="true"/>
      <XCUIElementTypeImage type="XCUIElementTypeImage" name="Photo, November 14, 11:44 AM" label="Photo, November 14, 11:44 AM" x="262" y="200" width="130" height="130" visible="true"/>
    </XCUIElementTypeCollectionView>
    <XCUIElementTypeButton type="XCUIElementTypeButton" name="dualSave" label="Save" x="16" y="500" width="80" height="36" visible="false"/>
    <XCUIElementTypeButton type="XCUIElementTypeButton" name="dualSave" label="Save" x="16" y="540" width="80" height="36" visible="true"/>
    <XCUIElementTypeTextField type="XCUIElementTypeTextField" name="" label="" value="user@example.com" x="16" y="400" width="200" height="40" visible="true"/>
    <!-- 4. Full-screen nameless canvas region (blind icon painted at 50, 620) -->
    <XCUIElementTypeOther type="XCUIElementTypeOther" name="" label="" x="0" y="0" width="393" height="852" visible="true"/>
  </XCUIElementTypeWindow>
</XCUIElementTypeApplication>
"""
    with tempfile.TemporaryDirectory() as td:
        run_dir = Path(td)
        xml_path = run_dir / "screen-00.xml"
        png_path = run_dir / "screen-00.png"
        xml_path.write_text(sample_xml, encoding="utf-8")
        png_path.write_bytes(make_rgb_png(393, 852))

        bridge = LiveBridge(None, run_dir, xml_path, png_path)
        httpd, token = make_studio_server(run_dir, "run-resolve-test", bridge, 0)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            def post(path: str, payload: dict) -> dict:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}{path}",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=3) as r:
                    return json.loads(r.read().decode("utf-8"))

            s1 = post("/step", {"csrf_token": token, "action": "tap", "x": 348, "y": 770, "intent_note": "tap create"})
            expect(s1["resolved_rung"] == "id" and s1["locator"]["id"] == "floatingCreateButton", f"expected id rung, got {s1}")

            s2 = post("/step", {"csrf_token": token, "action": "type", "x": 180, "y": 130, "text_input": "Gallery", "intent_note": "enter title"})
            expect(s2["resolved_rung"] == "text" and s2["locator"]["text"] == "Post title. Empty", f"expected text rung, got {s2}")
            expect(s2["text_input_redacted"] == "[typed]", "typed text was not redacted")
            expect(s2["locator"].get("input_text") == "Gallery", f"type step did not keep replayable keys, got {s2}")

            s3 = post("/step", {"csrf_token": token, "action": "tap", "x": 195, "y": 260, "intent_note": "pick 2nd photo"})
            expect(
                s3["resolved_rung"] == "structural" and s3["locator"]["index"] == 1,
                f"expected structural index=1 on duplicate cell, got {s3}",
            )

            s_hidden = post("/step", {"csrf_token": token, "action": "tap", "x": 40, "y": 558, "intent_note": "tap visible twin"})
            expect(
                s_hidden["resolved_rung"] not in ("id", "text"),
                f"hidden twin was treated as unique, got {s_hidden}",
            )

            s_value = post("/step", {"csrf_token": token, "action": "tap", "x": 40, "y": 420, "intent_note": "tap value field"})
            expect(
                "user@example.com" not in json.dumps(s_value["locator"]),
                f"value attribute became a text locator, got {s_value}",
            )

            bad_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/step",
                data=b"not-json",
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                urllib.request.urlopen(bad_req, timeout=3)
                expect(False, "malformed POST body was accepted")
            except urllib.error.HTTPError as err:
                raw_err = err.read().decode("utf-8")
                expect(err.code == 400 and "invalid_json" in raw_err, f"bad POST body code={err.code} body={raw_err}")

            s4 = post("/step", {"csrf_token": token, "action": "tap", "x": 50, "y": 620, "intent_note": "tap blind icon"})
            expect(s4["resolved_rung"] == "offset+under-tap", f"expected offset+under-tap on blind area, got {s4}")
            expect(
                bool(s4["crop_path"]) and Path(s4["crop_path"]).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n",
                "blind control did not emit a valid PNG crop",
            )

            fin = post("/finish", {"csrf_token": token})
            expect(fin["status"] == "finished" and fin["steps_count"] == 6, f"finish failed: {fin}")
        finally:
            httpd.shutdown()
            httpd.server_close()

        trace_data = json.loads((run_dir / "navigation-trace.json").read_text(encoding="utf-8"))
        expect(validate_payload("navigation-trace", trace_data) == [], "navigation-trace.json failed schema validation")

        src_png = run_dir / "crop-src.png"
        out_png = run_dir / "crop-out.png"
        src_png.write_bytes(make_rgb_png(8, 8, (9, 8, 7)))
        outside = crop_png(src_png, out_png, (100, 100, 16, 16))
        expect(outside is False and not out_png.is_file(), "out-of-range crop was saved as a real PNG")

        page = render_studio_html("run-resolve-test", "token", 393, 852)
        expect("innerHTML" not in page and "textContent" in page, "studio page inserts locator text with innerHTML")

        launch_path = Path(__file__).resolve().parents[3] / ".claude" / "launch.json"
        launch = json.loads(launch_path.read_text(encoding="utf-8"))
        resolve_cfg = next(c for c in launch["configurations"] if c["name"] == "ldatm-resolve")
        args = resolve_cfg["runtimeArgs"]
        expect("--run-dir" in args and "--session-id" in args, f"resolve preview args omit run binding: {args}")

        class _KeySink(http.server.BaseHTTPRequestHandler):
            bodies: list[bytes] = []

            def log_message(self, fmt: str, *args: object) -> None:
                return

            def _ok(self, payload: bytes) -> None:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self) -> None:
                if self.path.endswith("/screenshot"):
                    blob = base64.b64encode(make_rgb_png(20, 20)).decode("ascii")
                    self._ok(json.dumps({"value": blob}).encode("utf-8"))
                    return
                self._ok(json.dumps({"value": "<App/>"}).encode("utf-8"))

            def do_POST(self) -> None:
                n = int(self.headers.get("Content-Length", "0"))
                _KeySink.bodies.append(self.rfile.read(n))
                self._ok(b'{"value":null}')

        sink = http.server.HTTPServer(("127.0.0.1", 0), _KeySink)
        sink_thread = threading.Thread(target=sink.serve_forever, daemon=True)
        sink_thread.start()
        try:
            session = f"http://127.0.0.1:{sink.server_address[1]}/session/s1"
            live = LiveBridge(session, run_dir, xml_path, png_path)
            try:
                live.perform_type(12, 12, "Gallery")
            except AttributeError:
                expect(False, "type step has no Appium key path")
            else:
                posted = b"".join(_KeySink.bodies).decode("utf-8")
                keys: list[str] = []
                try:
                    payload = json.loads(posted)
                    for group in payload.get("actions", []):
                        if group.get("type") == "key":
                            keys.extend(
                                str(step.get("value") or "")
                                for step in group.get("actions", [])
                                if step.get("type") == "keyDown"
                            )
                except json.JSONDecodeError:
                    keys = []
                expect("".join(keys) == "Gallery", f"typed characters were not sent to Appium: {posted}")
        finally:
            sink.shutdown()
            sink.server_close()

    if failures:
        for f in failures:
            print(f"[FAIL] {f}")
        return 2
    print("selftest: PASS (resolve_studio id/text/structural/offset+crop & HTTP studio checks green)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_srv = sub.add_parser("serve")
    p_srv.add_argument("--run-dir", default=None)
    p_srv.add_argument("--subjects-root", default=str(DEFAULT_SUBJECTS))
    p_srv.add_argument("--session-id", default=None)
    p_srv.add_argument("--xml", default=None)
    p_srv.add_argument("--png", default=None)
    p_srv.add_argument("--port", type=int, default=None)

    p_wt = sub.add_parser("wait")
    p_wt.add_argument("--run-dir", default=None)
    p_wt.add_argument("--subjects-root", default=str(DEFAULT_SUBJECTS))
    p_wt.add_argument("--timeout", type=float, default=1800.0)

    sub.add_parser("selftest")

    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return run_selftest()
    if args.cmd == "serve":
        return cmd_serve(args)
    if args.cmd == "wait":
        return cmd_wait(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
