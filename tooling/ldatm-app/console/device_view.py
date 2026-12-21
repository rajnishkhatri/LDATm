"""The device view and the live pass-through (spec ldatm-console, DR-CN6, AC-CN1.28, AC-CN1.33 to 1.35, AC-CN5.26; ADR 0032).

Standard library only, no model call. The port is `device_view(run) -> DeviceView`: either the stream on this Mac,
`{"mode": "stream", "host": "127.0.0.1", "port": int}`, or `{"mode": "none", "reason": str}`. The page gets the
mode and the reason only (`for_page`). Two adapters are built: the one for the device driver's screen stream on a
simulator of this Mac, known by its `Server` reply header, and the "none" adapter. The kind of device stays behind
the port: a run on a kind of device with no adapter gets "none" with its reason.

An adapter connects to 127.0.0.1 only, and only when the run's own intake names this Mac as the device's host.
It sends one fixed request, `REQUEST`, and nothing else ever.

`Live` is the pass-through. It holds one connection to the device's stream, however many viewers watch, and at most
`LIVE_VIEWERS` viewers. It keeps the newest picture in memory and nothing on disk. A viewer gets the console's own
parts, each a picture's bytes and nothing of the device's headers. The connection ends when the last viewer leaves.
"""
from __future__ import annotations

import socket
import threading

import limits
import project
import stage_state

REQUEST = b"GET / HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n"
SERVER_NAME = "WDA MJPEG Server"  # the `Server` header of the device driver's screen stream
STREAM_KIND = "multipart/x-mixed-replace"
BOUNDARY = "frame"
PICTURE_START = b"\xff\xd8\xff"  # the first bytes of every JPEG picture
HEAD_END = b"\r\n\r\n"
# The starts of the driver's address as a run's intake names it, when that is this Mac.
THIS_MAC = ("http://127.0.0.1", "http://localhost")

NOT_LISTENING = "Nothing is sending the device's screen on this Mac."
NOT_THE_STREAM = "The program on the device's screen port is not the device's screen stream."
NO_ADAPTER = "The console has no live view for this kind of device yet."
NOT_THIS_MAC = "The run's files don't put its device on this Mac, so the console doesn't look for its screen."
NO_DEVICE = "The run's files don't name its device yet."
NOT_RUNNING = "This run isn't running, so there is no live screen."  # DR-CN6, decided 2026-12-21 (CNR3)


def none(reason: str) -> dict:
    """The "none" adapter's answer."""
    return {"mode": "none", "reason": reason}


def for_page(view: dict) -> dict:
    """DR-CN6: what the page gets of a device view: the mode and the reason, never a host or a port."""
    return {"mode": view["mode"], "reason": view.get("reason")}


def head_problem(head: bytes) -> bool:
    """Whether a reply's head is not the screen stream's: status 200, the driver's `Server` name and a stream of parts."""
    first, *lines = head.decode("latin-1").split("\r\n")
    fields = {}
    for line in lines:
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip().lower()] = value.strip()
    status = first.split(" ")
    return not (len(status) > 1 and status[0].startswith("HTTP/1.") and status[1] == "200"
                and fields.get("server") == SERVER_NAME and fields.get("content-type", "").startswith(STREAM_KIND))


def read_until(conn: socket.socket, held: bytes, end: bytes, most: int) -> tuple[bytes, bytes] | None:
    """Read until `end` is in what came, within `most` bytes: (what came before it, what came after it), or None.

    The line ends a part leaves after its picture are passed over: a head starts with none."""
    held = held.lstrip(b"\r\n")
    while end not in held:
        if len(held) > most:
            return None
        chunk = conn.recv(limits.LIVE_HEAD_BYTES)
        if not chunk:
            return None
        held = (held + chunk).lstrip(b"\r\n")
    before, _, after = held.partition(end)
    return (before, after) if len(before) <= most else None


def open_stream(port: int, wait_s: float) -> tuple[socket.socket, bytes] | str:
    """A connection to the screen stream on this Mac, past its head, and the bytes that came after the head; or a reason."""
    try:
        conn = socket.create_connection(("127.0.0.1", port), timeout=wait_s)
    except OSError:  # nothing listens on the port, or the port is no port
        return NOT_LISTENING
    try:
        conn.sendall(REQUEST)
        got = read_until(conn, b"", HEAD_END, limits.LIVE_HEAD_BYTES)
    except OSError:  # the program on the port said nothing in time, or went
        got = None
    if got is None or head_problem(got[0]):
        conn.close()
        return NOT_THE_STREAM
    return conn, got[1]


def stream_adapter(port: int, wait_s: float) -> dict:
    """The adapter for the driver's screen stream: one look, which ends its connection at once."""
    opened = open_stream(port, wait_s)
    if isinstance(opened, str):
        return none(opened)
    opened[0].close()
    return {"mode": "stream", "host": "127.0.0.1", "port": port}


# The adapters by the kind of device a run's files name. A kind with none here gets the "none" adapter.
ADAPTERS = {"ios": stream_adapter}


def running(facts: project.Facts) -> bool:
    """DR-CN6: whether a run has no ending and a stage that is running or needs a person. Its files alone are read:
    the retry page is not asked, so an intake that waits on it reads `running`, which counts the same."""
    stages = stage_state.stages(facts, False)
    return not project.ending_rows(facts, stages) and any(stage["state"] in ("running", "needs_you") for stage in stages)


def on_this_mac(facts: project.Facts) -> str | None:
    """The reason a run gets no look at its device's screen from its files alone; None when an adapter may look."""
    if not running(facts):
        return NOT_RUNNING
    if not facts.intake:
        return NO_DEVICE
    if project.run_row(facts).get("platform") not in ADAPTERS:
        return NO_ADAPTER
    return None if names_this_mac(project.part(facts.intake.get("target"), "appium_url")) else NOT_THIS_MAC


def names_this_mac(address: object) -> bool:
    """Whether the driver's address is this Mac: one of THIS_MAC's starts, then nothing, a port, or a path."""
    for start in THIS_MAC:
        if isinstance(address, str) and address.startswith(start):
            place = address[len(start):].partition("/")[0]
            return place == "" or (place[:1] == ":" and place[1:].isascii() and place[1:].isdigit())
    return False


def device_view(facts: project.Facts, *, port: int, wait_s: float) -> dict:
    """DR-CN6's port: the device view of one run."""
    reason = on_this_mac(facts)
    if reason is not None:
        return none(reason)
    return ADAPTERS[project.run_row(facts)["platform"]](port, wait_s)


FULL = "full"  # what `Live.join` says when every viewer's place is taken


def part_length(head: bytes) -> int | None:
    """The length of a part the device's stream sent, when its head says it is a picture of a length the pass-through takes."""
    first, *lines = head.decode("latin-1").split("\r\n")
    fields = {}
    for line in lines:
        key, sep, value = line.partition(":")
        if not sep:
            return None
        fields[key.strip().lower()] = value.strip()
    length = fields.get("content-length", "")
    if not first.startswith("--") or fields.get("content-type", "").lower() != "image/jpeg" or not (length.isascii() and length.isdigit()):
        return None
    return int(length) if 0 < int(length) <= limits.LIVE_FRAME_BYTES else None


def pictures(conn: socket.socket, held: bytes):
    """The pictures the device's stream sends, one by one. It stops at the first part that is not a picture, and at the stream's end."""
    while True:
        got = read_until(conn, held, HEAD_END, limits.LIVE_HEAD_BYTES)
        length = None if got is None else part_length(got[0])
        if length is None:
            return
        body = bytearray(got[1])
        while len(body) < length:
            chunk = conn.recv(length - len(body))
            if not chunk:
                return
            body += chunk
        held = bytes(body[length:])
        if not body.startswith(PICTURE_START):
            return
        yield bytes(body[:length])


class Feed:
    """One connection to the device's stream, read by a thread of its own, and the newest picture it sent. Memory only."""

    def __init__(self, port: int, conn: socket.socket, held: bytes):
        self.port, self.conn, self.held = port, conn, held
        self.state = threading.Condition()
        self.picture, self.count, self.ended, self.viewers = b"", 0, False, 0
        threading.Thread(target=self.read, daemon=True).start()

    def read(self) -> None:
        try:
            self.conn.settimeout(None)  # a screen that doesn't change sends nothing; the stream stays
            for body in pictures(self.conn, self.held):
                with self.state:
                    self.picture, self.count = body, self.count + 1
                    self.state.notify_all()
        except OSError:
            pass  # the device's stream went, or the feed was ended from this side: the end below says so
        finally:
            self.end()

    def end(self) -> None:
        """End the connection to the device. Every viewer of this feed sees the end at its next step."""
        with self.state:
            self.ended = True
            self.state.notify_all()
        try:
            self.conn.shutdown(socket.SHUT_RDWR)  # wakes the reading thread
        except OSError:
            pass  # the device closed it first
        self.conn.close()

    def after(self, seen: int, wait_s: float) -> tuple[bytes | None, int]:
        """The newest picture, when it is newer than the one a viewer has seen; else None once `wait_s` passed or the feed ended."""
        with self.state:
            self.state.wait_for(lambda: self.count > seen or self.ended, timeout=wait_s)
            return (self.picture, self.count) if self.count > seen else (None, seen)


class Live:
    """AC-CN1.34: the pass-through's viewers, at most LIVE_VIEWERS, and one feed for each port someone watches."""

    def __init__(self, wait_s: float):
        self.wait_s = wait_s
        self.state = threading.Lock()
        self.viewers = 0
        self.feeds: dict[int, Feed] = {}

    def watching(self, port: int) -> bool:
        with self.state:
            feed = self.feeds.get(port)
            return feed is not None and not feed.ended

    def join(self, port: int) -> Feed | str:
        """A viewer's place and its feed, in one step: two viewers can't both take the last place. Else FULL or a reason."""
        with self.state:
            if self.viewers >= limits.LIVE_VIEWERS:
                return FULL
            feed = self.feeds.get(port)
            if feed is None or feed.ended:
                opened = open_stream(port, self.wait_s)
                if isinstance(opened, str):
                    return opened
                feed = self.feeds[port] = Feed(port, *opened)
            self.viewers += 1
            feed.viewers += 1
            return feed

    def leave(self, feed: Feed) -> None:
        """A viewer's place given back. The last viewer of a feed ends its connection to the device."""
        with self.state:
            self.viewers -= 1
            feed.viewers -= 1
            if feed.viewers == 0:
                feed.end()
                if self.feeds.get(feed.port) is feed:
                    del self.feeds[feed.port]

    def close(self) -> None:
        with self.state:
            for feed in self.feeds.values():
                feed.end()
            self.feeds.clear()


def frames(feed: Feed, check_s: float, pause):
    """A viewer's parts: each new picture of the feed in the console's own part, and nothing else. It ends with the
    feed, or when the viewer is gone. `check_s` is the longest it waits for a picture before it looks for the viewer."""
    seen = 0
    while True:
        picture, seen = feed.after(seen, check_s)
        if picture is not None:
            yield f"--{BOUNDARY}\r\nContent-Type: image/jpeg\r\nContent-Length: {len(picture)}\r\n\r\n".encode("ascii") + picture + b"\r\n"
        elif feed.ended:
            return
        if not pause(0):
            return
