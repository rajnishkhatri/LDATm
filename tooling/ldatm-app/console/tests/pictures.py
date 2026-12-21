"""Makes the fixture run folders' pictures (spec ldatm-console, the plan's section 3; ADR 0032).

Standard library only. No screen from a real run is in the repository: a fixture folder names its screens, and a test
makes each one in its own temporary copy of the folder. A picture is one colour, with a phone's or a tablet's width
and height, and a few hundred bytes long.

    python3 -B pictures.py <fixture folder's name> <folder to write into>
"""
from __future__ import annotations

import pathlib
import struct
import sys
import zlib

# Width and height in pixels: a phone held upright, and a tablet held upright.
SHAPES = {"phone": (195, 422), "tablet": (200, 320)}
LIST, EDITOR = (42, 93, 176), (31, 122, 77)
FIRST, THIRD = "sources/observe-0001.png", "sources/observe-0003.png"

# Each folder's pictures: the name a step of the folder gives, the shape, and the colour. The damaged folder names
# a screen and has none: that is its missing screen.
PICTURES: dict[str, dict[str, tuple[str, tuple[int, int, int]]]] = {
    "app-author-running": {FIRST: ("phone", LIST), THIRD: ("phone", EDITOR)},
    "app-ask-open": {FIRST: ("phone", LIST)},
    "app-ask-answered": {FIRST: ("phone", LIST)},
    "app-review-open": {FIRST: ("phone", LIST)},
    "app-pass": {FIRST: ("phone", LIST)},
    "app-failed-cap": {FIRST: ("phone", LIST)},
    "app-infra": {FIRST: ("phone", LIST)},
    "app-crashed": {FIRST: ("phone", LIST)},
    "app-replay-failed": {FIRST: ("phone", LIST)},
    "skill-path-authored": {FIRST: ("phone", LIST), THIRD: ("phone", EDITOR)},
    "skill-path-ask-open": {FIRST: ("phone", EDITOR)},
    "android-author-running": {FIRST: ("tablet", LIST)},
    "runner-made": {FIRST: ("phone", LIST)},
}


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png(width: int, height: int, colour: tuple[int, int, int]) -> bytes:
    """A PNG of one colour: eight bits a channel, no alpha, no interlace."""
    line = b"\x00" + bytes(colour) * width
    head = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(line * height, 9)) + chunk(b"IEND", b"")


def make(name: str, run_dir: pathlib.Path) -> list[pathlib.Path]:
    """Write the named fixture folder's pictures under `run_dir`, and give their paths."""
    made = []
    for rel, (shape, colour) in PICTURES.get(name, {}).items():
        path = pathlib.Path(run_dir) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(png(*SHAPES[shape], colour))
        made.append(path)
    return made


if __name__ == "__main__":
    for written in make(sys.argv[1], pathlib.Path(sys.argv[2])):
        print(written)
