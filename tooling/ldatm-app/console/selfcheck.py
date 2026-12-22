#!/usr/bin/env python3
"""The console page's self-check, in a real browser engine (the plan's section 5; AC-CN5.4 to 5.8; ADR 0032).

A tool a person runs, not a test and not part of any gate:

    python3 -B tooling/ldatm-app/console/selfcheck.py

It looks for a Chrome installed on this Mac. With none it prints "no Chrome found" and exits 0. With one, it serves the
console on a free port of 127.0.0.1 over copies of the fixture folders, and runs that Chrome headless, with a
temporary profile folder it removes afterwards, at 1440, 1024 and 375 px wide on `/?selfcheck=1`. The page writes
what it measured of itself into a hidden place; this tool reads that from a dump of the page and checks the layout
rules of AC-CN5.4 to AC-CN5.6, the source order, the Send button and the script errors. Then it checks itself: the
same page with the stylesheet's wide rule taken out must fail at 1440 px.

The plan names `--dump-dom` with a window of each width. A headless Chrome's window is never under 500 px wide, so
the tool talks to Chrome over its debugging pipe instead (two file descriptors, no network port): it sets the page's
width, loads the page, and reads the same dump, the page's whole markup, once the page has written its block.

Chrome is pointed at the console's own server only, never opens a person's profile, and may look up no host name
but 127.0.0.1: every other name is mapped to nothing. Exit 0 when every width passes and the broken page fails.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import html.parser
import json
import os
import pathlib
import select
import shutil
import signal
import sys
import tempfile
import threading
import time
from typing import Iterator

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import limits  # noqa: E402
import server  # noqa: E402

WIDTHS = (1440, 1024, 375)
WINDOW_HEIGHT = 900
WIDE_PX, MIDDLE_PX = 1280, 760  # AC-CN5.4 to 5.6's widths, as the stylesheet's two rules have them
RUN = "app-ask-open"  # a fixture run with a wait open, so every region has something in it
ORDER = ["needs", "device", "timeline"]  # AC-CN5.7
TOLERANCE_PX = 1  # rectangles are rounded to whole pixels
CHROME_WAIT_S = 30  # for one answer from Chrome, and for the page to write its block
LOOK_EVERY_S = 0.25
FIRST_FREE_FD = 10  # the pipe's ends are kept above 3 and 4, the numbers Chrome reads and writes them as
APPS = ("Google Chrome", "Google Chrome Beta", "Google Chrome Dev", "Google Chrome Canary", "Chromium")
COMMANDS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")


def find_chrome() -> str | None:
    """An installed Chrome: one of the usual apps, in /Applications or the person's own Applications folder, else one on PATH."""
    for root in (pathlib.Path("/Applications"), pathlib.Path.home() / "Applications"):
        for app in APPS:
            program = root / f"{app}.app" / "Contents" / "MacOS" / app
            if os.access(program, os.X_OK):
                return str(program)
    return next((found for name in COMMANDS if (found := shutil.which(name)) is not None), None)


class _Block(html.parser.HTMLParser):
    """The text of the element whose id is `selfcheck`."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth, self.found, self.text = 0, False, []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.depth > 0:
            self.depth += 1
        elif ("id", "selfcheck") in attrs:
            self.depth, self.found = 1, True

    def handle_endtag(self, tag: str) -> None:
        if self.depth > 0:
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.depth > 0:
            self.text.append(data)


def block_in(dumped: str) -> dict | None:
    """The block the page wrote, from Chrome's dump of it; None when the page wrote none, or not one object."""
    parser = _Block()
    parser.feed(dumped)
    try:
        found = json.loads("".join(parser.text))
    except ValueError:
        return None
    return found if isinstance(found, dict) else None


def _right(r: dict) -> int:
    return r["left"] + r["width"]


def _bottom(r: dict) -> int:
    return r["top"] + r["height"]


def _side_by_side(a: dict, b: dict) -> bool:
    """a is wholly left of b, and the two share some height."""
    return _right(a) <= b["left"] + TOLERANCE_PX and a["top"] < _bottom(b) and b["top"] < _bottom(a)


def _above(a: dict, b: dict) -> bool:
    """a is wholly above b, and the two share some width."""
    return _bottom(a) <= b["top"] + TOLERANCE_PX and a["left"] < _right(b) and b["left"] < _right(a)


def _within(size: int, low: int, high: int) -> bool:
    return low - TOLERANCE_PX <= size <= high + TOLERANCE_PX


def judge(width: int, found: dict | None) -> list[str]:
    """What is wrong with the page at this width, by what it measured of itself; [] when nothing is."""
    say = lambda line: f"{width} px: {line}"  # noqa: E731
    if found is None:
        return [say("the page wrote no self-check block")]
    problems = []
    if found.get("width") != width:
        problems.append(say(f"the window was {found.get('width')} px wide"))
    if found.get("errors"):
        problems.append(say(f"the page had {found['errors']} script errors"))
    if found.get("order") != ORDER:
        problems.append(say(f"the source order is {', '.join(found.get('order') or [])}"))
    if (found.get("scrollWidth") or 0) > width:
        problems.append(say(f"the page scrolls sideways, {found['scrollWidth']} px wide"))
    send = found.get("send")
    if send is not None and not send.get("inside"):
        problems.append(say("the Send button is outside the window"))  # AC-CN5.8
    regions = found.get("regions") or {}
    missing = [name for name in ORDER if not regions.get(name)]
    if missing:
        return problems + [say(f"the page has no {name} region") for name in missing]
    needs, device, timeline = (regions[name] for name in ORDER)
    if width >= WIDE_PX:  # AC-CN5.4
        if not (_side_by_side(device, timeline) and _side_by_side(timeline, needs)):
            problems.append(say("the regions are not three columns in the order Device, Run timeline, Needs you"))
        if not _within(device["width"], limits.DEVICE_COLUMN_MIN_PX, limits.DEVICE_COLUMN_MAX_PX):
            problems.append(say(f"the Device column is {device['width']} px wide, not {limits.DEVICE_COLUMN_MIN_PX} to {limits.DEVICE_COLUMN_MAX_PX}"))
        if not _within(needs["width"], limits.NEEDS_COLUMN_MIN_PX, limits.NEEDS_COLUMN_MAX_PX):
            problems.append(say(f"the Needs you column is {needs['width']} px wide, not {limits.NEEDS_COLUMN_MIN_PX} to {limits.NEEDS_COLUMN_MAX_PX}"))
    elif width >= MIDDLE_PX:  # AC-CN5.5
        if not (_right(device) <= min(needs["left"], timeline["left"]) + TOLERANCE_PX):
            problems.append(say("the Device region is not on the left"))
        if not _above(needs, timeline):
            problems.append(say("Needs you is not above the Run timeline on the right"))
    else:  # AC-CN5.6
        if not (_above(needs, device) and _above(device, timeline)):
            problems.append(say("the regions are not one column in the order Needs you, Device, Run timeline"))
        if found.get("low"):
            problems.append(say(f"a control is lower than {limits.CONTROL_MIN_PX} px: {', '.join(found['low'])}"))
    return problems


def without_wide_rule(css: str) -> str:
    """The stylesheet with its wide rule, `@media (min-width: 1280px) { ... }`, taken out."""
    start = css.index(f"@media (min-width: {WIDE_PX}px)")
    depth, at = 0, css.index("{", start)
    while True:
        depth += {"{": 1, "}": -1}.get(css[at], 0)
        at += 1
        if depth == 0:
            return css[:start] + css[at:]


def no_listeners(argv: list[str]) -> tuple[int, str, str]:
    """The ports reading, for a page whose ports are not the point: nothing listens, and the firewall is on."""
    if "socketfilterfw" in argv[0]:
        return 0, "Firewall is enabled. (State = 1)\n", ""
    return 1, "", ""


@contextlib.contextmanager
def serving(runs_root: pathlib.Path, static_dir: pathlib.Path) -> Iterator[int]:
    """The console on a free port of 127.0.0.1 over these folders, until the block ends. Gives the port."""
    console = server.make_server(runs_root=runs_root, port=0, run=no_listeners, log=lambda line: None, static_dir=static_dir, device_port=0)
    thread = threading.Thread(target=console.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    try:
        yield console.server_address[1]
    finally:
        console.shutdown()
        console.server_close()
        thread.join()


def argv_for(chrome: str, profile: pathlib.Path) -> list[str]:
    """Chrome, headless, on a profile folder of its own, looking up no name but 127.0.0.1, driven over its pipe."""
    return [
        chrome, "--headless", f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
        "--disable-extensions", "--disable-sync", "--disable-background-networking", "--disable-component-update",
        "--disable-default-apps", "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
        "--remote-debugging-pipe", "about:blank",
    ]


def page_url(port: int) -> str:
    return f"http://127.0.0.1:{port}/?run={RUN}&selfcheck=1"


class Chrome:
    """A headless Chrome, spoken to over its debugging pipe: messages of JSON, each ended by a NUL byte."""

    def __init__(self, chrome: str, profile: pathlib.Path) -> None:
        theirs_in, self.mine_out = os.pipe()
        self.mine_in, theirs_out = os.pipe()
        theirs_in = fcntl.fcntl(theirs_in, fcntl.F_DUPFD_CLOEXEC, FIRST_FREE_FD)
        theirs_out = fcntl.fcntl(theirs_out, fcntl.F_DUPFD_CLOEXEC, FIRST_FREE_FD)
        quiet = [(os.POSIX_SPAWN_OPEN, fd, os.devnull, os.O_WRONLY, 0) for fd in (1, 2)]
        self.pid = os.posix_spawn(chrome, argv_for(chrome, profile), os.environ,
                                  file_actions=[(os.POSIX_SPAWN_DUP2, theirs_in, 3), (os.POSIX_SPAWN_DUP2, theirs_out, 4), *quiet])
        os.close(theirs_in)
        os.close(theirs_out)
        self.last, self.held = 0, b""

    def ask(self, method: str, params: dict | None = None, session: str | None = None) -> dict:
        self.last += 1
        message = {"id": self.last, "method": method, "params": params or {}, **({"sessionId": session} if session else {})}
        os.write(self.mine_out, json.dumps(message).encode() + b"\0")
        end = time.monotonic() + CHROME_WAIT_S
        while True:
            reply = self._read(end)
            if reply.get("id") == self.last:
                if "error" in reply:
                    raise RuntimeError(f"Chrome refused {method}: {reply['error']}")
                return reply.get("result", {})

    def _read(self, end: float) -> dict:
        while b"\0" not in self.held:
            ready, _, _ = select.select([self.mine_in], [], [], max(0.0, end - time.monotonic()))
            chunk = os.read(self.mine_in, 65536) if ready else b""
            if not chunk:
                raise TimeoutError("Chrome stopped answering")
            self.held += chunk
        message, self.held = self.held.split(b"\0", 1)
        return json.loads(message)

    def close(self) -> None:
        with contextlib.suppress(OSError, RuntimeError, TimeoutError):
            self.ask("Browser.close")
        end = time.monotonic() + CHROME_WAIT_S
        while os.waitpid(self.pid, os.WNOHANG) == (0, 0):
            if time.monotonic() > end:
                os.kill(self.pid, signal.SIGKILL)
                os.waitpid(self.pid, 0)
                break
            time.sleep(LOOK_EVERY_S)
        os.close(self.mine_in)
        os.close(self.mine_out)


def dump(chrome: Chrome, port: int, width: int) -> str:
    """The page's markup at this width, once it has written its self-check block, or when Chrome's wait runs out."""
    target = next(t["targetId"] for t in chrome.ask("Target.getTargets")["targetInfos"] if t["type"] == "page")
    session = chrome.ask("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
    chrome.ask("Emulation.setDeviceMetricsOverride", {"width": width, "height": WINDOW_HEIGHT, "deviceScaleFactor": 1, "mobile": False}, session)
    chrome.ask("Page.navigate", {"url": page_url(port)}, session)
    end, markup = time.monotonic() + CHROME_WAIT_S, ""
    while time.monotonic() < end:
        answer = chrome.ask("Runtime.evaluate", {"expression": "document.documentElement.outerHTML", "returnByValue": True}, session)
        markup = answer.get("result", {}).get("value") or ""
        if block_in(markup) is not None:
            break
        time.sleep(LOOK_EVERY_S)
    return markup


@contextlib.contextmanager
def chrome_in(program: str, root: pathlib.Path) -> Iterator[Chrome]:
    """A Chrome with a temporary profile folder, closed and its folder removed when the block ends."""
    with tempfile.TemporaryDirectory(dir=root) as profile:
        chrome = Chrome(program, pathlib.Path(profile))
        try:
            yield chrome
        finally:
            chrome.close()


def check(chrome: str, out=print) -> int:
    with tempfile.TemporaryDirectory(prefix="ldatm-selfcheck-") as temp:
        root = pathlib.Path(temp)
        shutil.copytree(HERE / "fixtures" / "runs", root / "runs")
        shutil.copytree(HERE / "static", root / "static")
        shutil.copytree(HERE / "static", root / "broken")
        layout = root / "broken" / "layout.css"
        layout.write_text(without_wide_rule(layout.read_text(encoding="utf-8")), encoding="utf-8")
        failed = False
        with serving(root / "runs", root / "static") as port:
            for width in WIDTHS:
                with chrome_in(chrome, root) as browser:
                    found = block_in(dump(browser, port, width))
                problems = judge(width, found)
                failed = failed or bool(problems)
                out(json.dumps({"width": width, "pass": not problems, "problems": problems, "found": found}))
        with serving(root / "runs", root / "broken") as port:
            with chrome_in(chrome, root) as browser:
                found = block_in(dump(browser, port, WIDTHS[0]))
            caught = judge(WIDTHS[0], found)
            failed = failed or found is None or not caught
            out(json.dumps({"width": WIDTHS[0], "stylesheet": "without the wide rule", "caught": bool(caught) and found is not None, "problems": caught}))
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check the console page's layout in a headless Chrome on this Mac")
    ap.add_argument("--chrome", help="the Chrome program to use; default: the first one installed")
    args = ap.parse_args(argv)
    chrome = args.chrome or find_chrome()
    if chrome is None:
        print("no Chrome found")
        return 0
    print(json.dumps({"chrome": chrome}))
    return check(chrome)


if __name__ == "__main__":
    raise SystemExit(main())
