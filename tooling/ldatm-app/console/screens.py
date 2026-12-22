"""Saved screens by name, kept inside their run folder, and a marker's box in percent (spec ldatm-console, AC-CN0.7, AC-CN1.30; ADR 0032).

Standard library and the console's limits only. Two things are read here and nowhere else in the console: a saved
screen's bytes, for the route that serves one, and the head of a screen's page source, for the size of the screen.
Both are files of a run's `sources` folder, found by name.

A name is taken as it is written: nothing in it is decoded. It must be a plain file name of the right kind, and what
it leads to, links followed, must be a plain file of the run's own `sources` folder with one name. Anything else is
refused before a byte of it is read. A screen is served only when a row of the run names it.
"""
from __future__ import annotations

import math
import os
import pathlib
import re
import stat
import xml.parsers.expat

import limits

FOLDER = "sources"
PICTURE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.png")
SOURCE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.xml")
PNG = b"\x89PNG\r\n\x1a\n"  # how a picture of this kind starts
CORNERS = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
SIDES = ("x", "y", "width", "height")

Box = tuple[float, float, float, float]


class Found(Exception):
    """Raised inside the page source's reader to stop it: what it looked for is found, or the source is not one to read."""


def named(rows: list[dict]) -> frozenset[str]:
    """The screens a run's rows name: a step's screens before and after, and a replay step's screen."""
    return frozenset(value for row in rows for value in (row.get("before"), row.get("after"), row.get("screen")) if isinstance(value, str))


def kept(run_dir: pathlib.Path, name: str, pattern: re.Pattern) -> str | None:
    """Where `sources/<name>` really is, when that is a file of the run's own `sources` folder; else None (AC-CN0.7).

    Links are followed first. What they lead to must be a plain file, directly in the run's real `sources` folder,
    with a name of the same kind and no second name elsewhere. Nothing is opened here.
    """
    if not isinstance(name, str) or pattern.fullmatch(name) is None:
        return None
    try:
        home = os.path.realpath(run_dir, strict=True)
        real = os.path.realpath(os.path.join(home, FOLDER, name), strict=True)
        found = os.lstat(real)
    except OSError:  # no such file, a link to nothing, or a link that leads back to itself
        return None
    own = os.path.dirname(real) == os.path.join(home, FOLDER) and pattern.fullmatch(os.path.basename(real)) is not None
    return real if own and stat.S_ISREG(found.st_mode) and found.st_nlink == 1 else None


def picture(run_dir: pathlib.Path, name: str, rows: list[dict]) -> bytes | None:
    """A saved screen's bytes, when a row of the run names it and it is a picture kept in the run's own folder; else None."""
    if f"{FOLDER}/{name}" not in named(rows):
        return None
    real = kept(run_dir, name, PICTURE)
    if real is None:
        return None
    try:
        # The path was checked with every link followed. A link put in its place since is not followed.
        with os.fdopen(os.open(real, os.O_RDONLY | os.O_NOFOLLOW), "rb") as file:
            head = file.read(len(PNG))
            return head + file.read() if head == PNG else None
    except OSError:  # the file went, or can't be read: the page shows the empty box (AC-CN1.27)
        return None


def box_of(attrs: dict) -> Box | None:
    """An element's box as a page source writes it: four numbers, or two corners. None for an empty or unreadable one."""
    try:
        if all(side in attrs for side in SIDES):
            box = tuple(float(attrs[side]) for side in SIDES)
        else:
            corners = CORNERS.fullmatch(attrs.get("bounds", "").replace(" ", ""))
            if corners is None:
                return None
            left, top, right, bottom = (float(value) for value in corners.groups())
            box = (left, top, right - left, bottom - top)
    except ValueError:  # a side that is not a number
        return None
    return box if all(math.isfinite(value) for value in box) and box[2] > 0 and box[3] > 0 else None


def screen_box(run_dir: pathlib.Path, name: str) -> Box | None:
    """The screen's box as a page source gives it: the box of the first element that has one. None when it can't be read.

    Only the head of the file is read: the reader stops at the first box. A page source declares no document type;
    one that does is read no further, so no entity it declares is ever expanded.
    """
    real = kept(run_dir, name, SOURCE)
    if real is None:
        return None
    found: list[Box] = []

    def element(tag: str, attrs: dict) -> None:
        box = box_of(attrs)
        if box is not None:
            found.append(box)
            raise Found

    def document_type(*_: object) -> None:
        raise Found

    reader = xml.parsers.expat.ParserCreate()
    reader.StartElementHandler = element
    reader.StartDoctypeDeclHandler = document_type
    try:
        with os.fdopen(os.open(real, os.O_RDONLY | os.O_NOFOLLOW), "rb") as file:
            reader.ParseFile(file)
    except (Found, xml.parsers.expat.ExpatError, LookupError, OSError):
        # Found: the reader was stopped on purpose. The others: not XML, an encoding the reader doesn't know, a file that went.
        pass
    return found[0] if found else None


def percent(bounds: object, screen: Box | None) -> dict | None:
    """A marker's box in percent of the picture (AC-CN1.30): an element's box against the screen's, to three places.

    None when either is not known, or the element is not wholly on the screen: no marker is better than one in the wrong place.
    """
    try:
        x, y, width, height = (float(bounds[side]) for side in SIDES)
    except (TypeError, KeyError, ValueError):  # no box, or one of another shape than the step file writes
        return None
    if screen is None or not all(math.isfinite(value) for value in (x, y, width, height)) or width <= 0 or height <= 0:
        return None
    left, top, wide, high = screen
    if x < left or y < top or x + width > left + wide or y + height > top + high:
        return None
    return {"left": round((x - left) / wide * limits.PERCENT, limits.PERCENT_PLACES), "top": round((y - top) / high * limits.PERCENT, limits.PERCENT_PLACES),
            "width": round(width / wide * limits.PERCENT, limits.PERCENT_PLACES), "height": round(height / high * limits.PERCENT, limits.PERCENT_PLACES)}
