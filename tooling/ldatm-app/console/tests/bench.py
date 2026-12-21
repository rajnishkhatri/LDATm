"""What the console's tests share: the folders, the lists of code files, and a server on a free port.

Standard library only. Nothing here reads a real run folder or calls an address but 127.0.0.1.
"""
from __future__ import annotations

import contextlib
import http.client
import json
import pathlib
import shutil
import sys
import tempfile
import threading

TESTS = pathlib.Path(__file__).resolve().parent
CONSOLE = TESTS.parent
STATIC = CONSOLE / "static"
BAD = TESTS / "bad_examples"
SAMPLES = CONSOLE / "fixtures" / "samples"
RUNS = CONSOLE / "fixtures" / "runs"
GOLDEN = CONSOLE / "fixtures" / "golden"
ADR = "ADR 0032"
# The plan's section 3: the eighteen fixture run folders, in its order.
FOLDERS = (
    "app-author-running", "app-ask-open", "app-ask-answered", "app-review-open", "app-pass", "app-failed-cap", "app-infra", "app-crashed",
    "app-refused", "app-replay-failed", "skill-path-authored", "skill-path-ask-open", "android-author-running", "intake-waiting", "damaged",
    "runner-made", "walkthrough-needed", "retry-waiting",
)

for folder in (CONSOLE, TESTS):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))


TOOLS = ("run_tests.py", "selfcheck.py")  # run by a person or a gate, never by the server


def console_code() -> list[pathlib.Path]:
    """Every Python file of the console but the tests and the fixtures."""
    return sorted(CONSOLE.glob("*.py"))


def server_code() -> list[pathlib.Path]:
    """The modules the console server is made of."""
    return [p for p in console_code() if p.name not in TOOLS]


def page_code() -> list[pathlib.Path]:
    """The page's own modules."""
    return sorted(STATIC.glob("*.mjs"))


def python_tests() -> list[pathlib.Path]:
    return sorted(TESTS.glob("*.py"))


def page_tests() -> list[pathlib.Path]:
    return sorted(TESTS.glob("*.test.mjs"))


def copy_of(name: str, into: pathlib.Path) -> pathlib.Path:
    """A fixture run folder copied into a temporary runs root, with its pictures made. Tests work on the copy."""
    import pictures

    run_dir = pathlib.Path(into) / name
    shutil.copytree(RUNS / name, run_dir)
    pictures.make(name, run_dir)
    return run_dir


class Copies:
    """Every fixture run folder, copied once into a temporary runs root: `with bench.Copies() as runs: runs / "app-pass"`."""

    def __init__(self, names: tuple[str, ...] = FOLDERS):
        self.names = names

    def __enter__(self) -> pathlib.Path:
        self.temp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.temp.name).resolve() / "runs"
        root.mkdir()
        for name in self.names:
            copy_of(name, root)
        return root

    def __exit__(self, *exc: object) -> None:
        self.temp.cleanup()


class Reply:
    def __init__(self, status: int, headers: list[tuple[str, str]], body: bytes):
        self.status, self.headers, self.body = status, headers, body

    def header(self, name: str) -> str | None:
        found = [value for key, value in self.headers if key.lower() == name.lower()]
        return found[0] if found else None

    def json(self) -> dict:
        return json.loads(self.body.decode("utf-8"))

    def text(self) -> str:
        return self.body.decode("utf-8")


def no_listeners(argv: list[str]) -> tuple[int, str, str]:
    """A command runner for tests that don't care about the ports: nothing listens, and the firewall is on."""
    if "socketfilterfw" in argv[0]:
        return 0, "Firewall is enabled. (State = 1)\n", ""
    return 1, "", ""


class Served:
    """A console server on a free port of this Mac, with a temporary subjects root and its log lines kept."""

    def __init__(self, server_module, **parts):
        self.module, self.parts = server_module, parts
        self.lines: list[str] = []

    def __enter__(self) -> "Served":
        self.stack = contextlib.ExitStack()
        self.root = pathlib.Path(self.stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        (self.root / "runs").mkdir()
        # Port 0 for the device's screen: no test asks the port a real device's stream uses (DR-CN6).
        parts = {"runs_root": self.root / "runs", "port": 0, "run": no_listeners, "log": self.lines.append, "device_port": 0, **self.parts}
        make = parts.pop("make", self.module.make_server)
        self.server = make(**parts)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.stack.close()

    @property
    def origin(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def ask(self, method: str, path: str, headers: dict[str, str] | None = None, body: bytes | None = None, host: str | None = None) -> Reply:
        """One request. `host` replaces the Host header the client would send."""
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            conn.putheader("Host", host if host is not None else f"127.0.0.1:{self.port}")
            for key, value in (headers or {}).items():
                conn.putheader(key, value)
            if body is not None and "Content-Length" not in (headers or {}):
                conn.putheader("Content-Length", str(len(body)))
            conn.endheaders(body)
            got = conn.getresponse()
            return Reply(got.status, got.getheaders(), got.read())
        finally:
            conn.close()

    def command(self, path: str, body: object, **changes: str | None) -> Reply:
        """A well-formed command: the token, the content type and a JSON body. `changes` replace or drop a header."""
        headers: dict[str, str] = {"Content-Type": "application/json", "X-LDATm-Console": self.server.token}
        for key, value in changes.items():
            name = key.replace("_", "-")
            if value is None:
                headers.pop(name, None)
            else:
                headers[name] = value
        raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        return self.ask("POST", path, headers, raw)
