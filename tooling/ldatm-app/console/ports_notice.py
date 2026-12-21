"""How the device's two ports listen, and whether the macOS firewall is on (spec ldatm-console, AC-CN0.14; ADR 0032).

Two readings, each one read-only command with a fixed argument list, started through a runner the caller hands in.
The module changes nothing, and a reading it can't make or can't read gives "not known", never a guess. What a
command prints reaches no reply: the notice holds this module's own words.

Standard library only. The tests never start a real command: they hand in a runner that answers from sample texts.
"""
from __future__ import annotations

import dataclasses
import re
import subprocess
from typing import Callable

import limits

# A runner takes a command's argument list and gives its exit code, what it printed, and what it printed as errors.
# It raises OSError when the command can't be started and subprocess.SubprocessError when it runs past its time.
Runner = Callable[[list[str]], tuple[int, str, str]]

PORTS = {"control": limits.DEVICE_CONTROL_PORT, "screen": limits.DEVICE_SCREEN_PORT}
# -n and -P keep lsof from looking names up; -F n prints fields, one a line, with `n<address>:<port>` for a socket.
LISTENING = ("/usr/sbin/lsof", "-nP", *(f"-iTCP:{port}" for port in PORTS.values()), "-sTCP:LISTEN", "-Fn")
FIREWALL = ("/usr/libexec/ApplicationFirewall/socketfilterfw", "--getglobalstate")
THIS_MAC = ("127.0.0.1", "[::1]")
FIREWALL_STATE = re.compile(r"\(State = (\d)\)")
SOCKET = re.compile(r"n(\*|[0-9.]+|\[[0-9A-Fa-f:.]+\]):(\d+)")
FIELD = re.compile(r"[pf]\S*")

OPEN_LINE = "The device's ports answer on the network. Turn the macOS firewall on."
NOT_KNOWN_LINE = "Whether the device's ports answer on the network is not known."
NOT_KNOWN = "not_known"


@dataclasses.dataclass(frozen=True)
class Notice:
    control: str  # "network", "this_mac", "not_listening" or "not_known"
    screen: str
    firewall: str  # "on", "off" or "not_known"

    @property
    def state(self) -> str:
        """"not_known" when either reading failed; "open" when a port answers on the network with the firewall off; else "closed"."""
        if NOT_KNOWN in (self.control, self.screen, self.firewall):
            return NOT_KNOWN
        return "open" if "network" in (self.control, self.screen) and self.firewall == "off" else "closed"

    @property
    def line(self) -> str | None:
        """The one line the page shows, or None when there is nothing to say."""
        return {"open": OPEN_LINE, NOT_KNOWN: NOT_KNOWN_LINE}.get(self.state)

    def as_json(self) -> dict:
        return {"state": self.state, "line": self.line, "control": self.control, "screen": self.screen, "firewall": self.firewall}


def system_runner(argv: list[str]) -> tuple[int, str, str]:
    """Starts one command from its argument list: no shell, nothing on its input, and a time limit."""
    done = subprocess.run(list(argv), capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=limits.PORTS_READ_TIMEOUT_S)
    return done.returncode, done.stdout, done.stderr


def asked(run: Runner, command: tuple[str, ...]) -> tuple[int, str, str] | None:
    try:
        return run(list(command))
    except (OSError, subprocess.SubprocessError):  # the command isn't on this machine, or ran past its time
        return None


def listening(run: Runner) -> dict[str, str] | None:
    """How each port listens, or None when the reading failed or can't be read."""
    got = asked(run, LISTENING)
    # lsof exits 1 when a port it was asked for has no listener, and prints nothing to say so.
    if got is None or got[0] not in (0, 1) or got[2].strip():
        return None
    found: dict[int, set[str]] = {port: set() for port in PORTS.values()}
    for line in got[1].splitlines():
        socket = SOCKET.fullmatch(line)
        if socket is not None and int(socket.group(2)) in found:
            found[int(socket.group(2))].add(socket.group(1))
        elif FIELD.fullmatch(line) is None:
            return None  # a line that is not a process, a file or a socket on one of the two ports
    return {name: "not_listening" if not found[port] else "this_mac" if found[port] <= set(THIS_MAC) else "network" for name, port in PORTS.items()}


def firewall(run: Runner) -> str | None:
    """Whether the firewall is on, or None when the reading failed or can't be read."""
    got = asked(run, FIREWALL)
    state = None if got is None or got[0] != 0 else FIREWALL_STATE.search(got[1])
    if state is None:
        return None
    return "off" if state.group(1) == "0" else "on"


def read(run: Runner) -> Notice:
    """Both readings, as one notice."""
    ports, wall = listening(run), firewall(run)
    return Notice(control=(ports or {}).get("control", NOT_KNOWN), screen=(ports or {}).get("screen", NOT_KNOWN), firewall=wall or NOT_KNOWN)
