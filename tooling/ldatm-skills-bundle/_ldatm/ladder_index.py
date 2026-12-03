#!/usr/bin/env python3
"""Shared locator-ladder index.

Owns visibility, id/text counts, the structural locator, and the candidate
table. A hidden node increments a count and is not a row. `value` is field
contents, not a locator. Hit-testing stays in resolve_studio; this module
does not open a socket or perform a gesture.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import re
import xml.etree.ElementTree as ET
from collections import Counter

# Strongest rung first. vision_crop is not a table rung; the helper records it
# only after these four miss.
LADDER_RUNGS = ("id", "text", "structural", "offset+under-tap")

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
FULLSCREEN_TAGS = {"XCUIElementTypeApplication", "XCUIElementTypeWindow"}

# The resolve-studio fixture. Hidden twins count toward id/text uniqueness
# and are not candidate rows. `value` is field contents, not a locator.
STUDIO_FIXTURE_XML = """<?xml version="1.0" encoding="UTF-8"?>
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
    raw = elem.attrib.get("bounds")
    if raw:
        match = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", raw.replace(" ", ""))
        if match:
            left, top, right, bottom = (float(part) for part in match.groups())
            return (left, top, max(0.0, right - left), max(0.0, bottom - top))
    return None


def is_visible(elem: ET.Element) -> bool:
    return elem.attrib.get("visible", "true").lower() != "false"


def node_id(elem: ET.Element) -> str:
    return (elem.attrib.get("name") or elem.attrib.get("resource-id") or "").strip()


def node_text(elem: ET.Element) -> str:
    """Accessible name. `value` is the field contents, not a locator."""
    return (elem.attrib.get("label") or elem.attrib.get("text") or "").strip()


def _positive_box(elem: ET.Element) -> tuple[float, float, float, float] | None:
    box = parse_bounds(elem)
    if box is None or box[2] <= 0 or box[3] <= 0:
        return None
    return box


def document_screen_box(root: ET.Element) -> tuple[float, float, float, float]:
    """Application bounds when present, else the first positive box, else a phone default."""
    app_box: tuple[float, float, float, float] | None = None
    for elem in root.iter():
        tag = local_tag(elem.tag)
        box = _positive_box(elem)
        if box is None:
            continue
        if tag == "XCUIElementTypeApplication" or app_box is None:
            if app_box is None or tag == "XCUIElementTypeApplication":
                app_box = box
    if app_box is None:
        return (0.0, 0.0, 393.0, 852.0)
    return app_box


def id_and_text_counts(root: ET.Element) -> tuple[Counter[str], Counter[str]]:
    """Count id and text on every positive-bounds node, hidden included."""
    id_counts: Counter[str] = Counter()
    text_counts: Counter[str] = Counter()
    for elem in root.iter():
        if _positive_box(elem) is None:
            continue
        nid = node_id(elem)
        label = node_text(elem)
        if nid:
            id_counts[nid] += 1
        if label:
            text_counts[label] += 1
    return id_counts, text_counts


def is_specific(tag: str, box: tuple[float, float, float, float], screen_area: float) -> bool:
    if tag in FULLSCREEN_TAGS:
        return False
    return (box[2] * box[3]) < 0.85 * screen_area


def structural_locator(
    target: ET.Element,
    parent_map: dict[ET.Element, ET.Element],
    id_counts: Counter[str],
    *,
    screen_area: float,
    box: tuple[float, float, float, float],
) -> dict | None:
    """Parent, child type, and index among visible same-type siblings.

    A container's own id is the parent of that index. It does not become the
    child's id. Returns None when this target has no such locator.
    """
    ttag = local_tag(target.tag)
    if not is_specific(ttag, box, screen_area):
        return None
    ancestor = parent_map.get(target)
    while ancestor is not None:
        atag = local_tag(ancestor.tag)
        aid = node_id(ancestor)
        if (aid and id_counts[aid] == 1) or atag in CONTAINER_TAGS:
            siblings = [
                child
                for child in list(ancestor)
                if local_tag(child.tag) == ttag and is_visible(child) and parse_bounds(child) is not None
            ]
            if target in siblings:
                return {
                    "parent_id": aid or None,
                    "parent_type": atag,
                    "child_type": ttag,
                    "index": siblings.index(target),
                    "duplicate_name": node_id(target) or node_text(target) or None,
                }
        ancestor = parent_map.get(ancestor)
    return None


def _rung_state(present: bool, count: int) -> str:
    if not present or count <= 0:
        return "absent"
    if count == 1:
        return "unique"
    return "ambiguous"


def candidate_table(xml: str) -> dict:
    """Visible rows only. Hidden nodes still contribute to id and text counts."""
    root = ET.fromstring(xml)
    parent_map: dict[ET.Element, ET.Element] = {child: parent for parent in root.iter() for child in parent}
    id_counts, text_counts = id_and_text_counts(root)
    screen = document_screen_box(root)
    screen_area = max(1.0, screen[2] * screen[3])

    visible: list[tuple[ET.Element, tuple[float, float, float, float]]] = []
    for elem in root.iter():
        box = _positive_box(elem)
        if box is None or not is_visible(elem):
            continue
        visible.append((elem, box))

    bounds_counts: Counter[tuple[float, float, float, float]] = Counter(box for _, box in visible)
    rows: list[dict] = []
    for index, (elem, box) in enumerate(visible):
        nid = node_id(elem)
        label = node_text(elem)
        locator = structural_locator(
            elem, parent_map, id_counts, screen_area=screen_area, box=box
        )
        id_count = id_counts[nid] if nid else 0
        text_count = text_counts[label] if label else 0
        structural_count = 1 if locator is not None else 0
        offset_count = bounds_counts[box]
        rungs = {
            "id": _rung_state(bool(nid), id_count),
            "text": _rung_state(bool(label), text_count),
            "structural": _rung_state(locator is not None, structural_count),
            "offset+under-tap": _rung_state(True, offset_count),
        }
        match_counts = {
            "id": id_count,
            "text": text_count,
            "structural": structural_count,
            "offset+under-tap": offset_count,
        }
        strongest = next((rung for rung in LADDER_RUNGS if rungs[rung] == "unique"), None)
        rows.append(
            {
                "candidate_id": f"c{index}",
                "type": local_tag(elem.tag),
                "node_id": nid,
                "text": label,
                "visible": True,
                "bounds": {"x": box[0], "y": box[1], "width": box[2], "height": box[3]},
                "rungs": rungs,
                "match_counts": match_counts,
                "strongest_unique": strongest,
            }
        )

    ambiguous = [
        row for row in rows if row["rungs"]["id"] == "ambiguous" or row["rungs"]["text"] == "ambiguous"
    ]
    return {
        "candidates": rows,
        "candidate_count": len(rows),
        "ambiguous_count": len(ambiguous),
    }


def _expect(cond: bool, msg: str) -> None:
    if not cond:
        print(f"[FAIL] {msg}", file=sys.stderr)
        raise AssertionError(msg)


def _visible_row_count(xml: str) -> int:
    """Independent of candidate_table: visible attribute plus a positive box."""
    root = ET.fromstring(xml)
    count = 0
    for elem in root.iter():
        if elem.attrib.get("visible", "true").lower() == "false":
            continue
        box = parse_bounds(elem)
        if box is not None and box[2] > 0 and box[3] > 0:
            count += 1
    return count


def selftest() -> int:
    table = candidate_table(STUDIO_FIXTURE_XML)
    rows = table["candidates"]
    dual = [row for row in rows if row.get("node_id") == "dualSave"]
    _expect(
        len(dual) == 1
        and dual[0]["visible"] is True
        and dual[0]["bounds"]["y"] == 540
        and dual[0]["rungs"]["id"] == "ambiguous"
        and dual[0]["match_counts"]["id"] == 2
        and dual[0]["rungs"]["text"] == "ambiguous"
        and dual[0]["match_counts"]["text"] == 2,
        "visible dualSave row must be ambiguous on id because the hidden twin counts, "
        f"got {dual!r}",
    )
    ambiguous_ids = [row["node_id"] for row in rows if row["rungs"]["id"] == "ambiguous"]
    _expect(
        "dualSave" in ambiguous_ids and table["ambiguous_count"] >= 1 and "dualSave" in {
            row["node_id"] for row in rows if row["rungs"]["id"] == "ambiguous" or row["rungs"]["text"] == "ambiguous"
        },
        f"ambiguous_count must include the dualSave id, got {table['ambiguous_count']!r} ids={ambiguous_ids!r}",
    )
    _expect(
        table["candidate_count"] == len(rows) == _visible_row_count(STUDIO_FIXTURE_XML),
        f"candidate_count must match the visible rows, got {table['candidate_count']!r} "
        f"rows={len(rows)} visible={_visible_row_count(STUDIO_FIXTURE_XML)}",
    )
    _expect(
        all(row["text"] != "user@example.com" and row["node_id"] != "user@example.com" for row in rows),
        "value attribute became a locator on the candidate table",
    )

    root = ET.fromstring(STUDIO_FIXTURE_XML)
    parent_map = {child: parent for parent in root.iter() for child in parent}
    id_counts, _text_counts = id_and_text_counts(root)
    screen = document_screen_box(root)
    area = max(1.0, screen[2] * screen[3])
    photo = next(
        elem
        for elem in root.iter()
        if node_id(elem).startswith("Photo,") and is_visible(elem) and parse_bounds(elem) == (131.0, 200.0, 130.0, 130.0)
    )
    locator = structural_locator(photo, parent_map, id_counts, screen_area=area, box=parse_bounds(photo))
    _expect(
        locator is not None and locator["index"] == 1 and locator["parent_id"] == "PhotosGrid",
        f"structural locator for the duplicate photo must be index 1 under PhotosGrid, got {locator!r}",
    )
    _expect(
        id_counts["dualSave"] == 2 and id_counts["floatingCreateButton"] == 1,
        f"hidden twin must count and the create id must stay unique, got {id_counts!r}",
    )
    print("selftest: PASS (ladder_index visibility, id/text counts, structural locator)")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        raise SystemExit(selftest())
    print("usage: ladder_index.py selftest", file=sys.stderr)
    raise SystemExit(2)
