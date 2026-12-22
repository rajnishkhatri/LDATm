"""The guard: the one function every request passes before any route runs (spec ldatm-console, DR-CN2; ADR 0032, rule 2).

`admit` applies DR-CN2's ten rows in order and gives the first refusal, or None. It reads the request and the rules it
is handed, and nothing else: no file but the runs root's listing, and a command's body only after rows 1 to 8 pass.
Standard library only.

What it is and isn't: it stops a page on the web from reading or commanding the console, by a forged name or by a
cross-site request. It does not stop a program that runs as the same person on this Mac.
"""
from __future__ import annotations

import dataclasses
import hashlib
import hmac
import http
import json
import os
import pathlib
import re
from typing import Callable, Mapping

import limits

LOOPBACK_NAMES = ("localhost", "127.0.0.1")
SAME_SITE = ("same-origin", "none")
TOKEN_HEADER = "X-LDATm-Console"
COMMAND_TYPE = "application/json"
RUN_ID = re.compile(r"[A-Za-z0-9._-]{1,%d}" % limits.RUN_ID_MAX_CHARS)
PLACE = re.compile(r"<([a-z]+)>")

# On every reply (AC-CN0.11). No reply carries an `Access-Control-` header (AC-CN0.5).
HEADERS = (
    ("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
    ("X-Content-Type-Options", "nosniff"),
    ("Cross-Origin-Resource-Policy", "same-origin"),
    ("Referrer-Policy", "no-referrer"),
    ("X-Frame-Options", "DENY"),
    ("Cache-Control", "no-store"),
)


@dataclasses.dataclass(frozen=True)
class Refusal:
    status: int
    error: str


# DR-CN2's rows, in its order.
HOST_REFUSED = Refusal(403, "host_refused")
ORIGIN_REFUSED = Refusal(403, "origin_refused")
NOT_FOUND = Refusal(404, "not_found")
METHOD_REFUSED = Refusal(405, "method_refused")
RUN_UNKNOWN = Refusal(404, "run_unknown")
CONTENT_TYPE = Refusal(415, "content_type")
TOO_LARGE = Refusal(413, "too_large")
TOKEN_REFUSED = Refusal(403, "token_refused")
INVALID_JSON = Refusal(int(http.HTTPStatus.BAD_REQUEST), "invalid_json")  # by name: the number is also one of the layout's limits
TOO_MANY_STREAMS = Refusal(429, "too_many_streams")


@dataclasses.dataclass(frozen=True)
class Route:
    """One row of DR-CN1. `template` is a path with `<run>` and `<name>` for one path part each."""

    name: str
    method: str
    template: str
    handler: Callable | None = None
    stream: bool = False

    def names_in(self, path: str) -> dict[str, str] | None:
        """The path's named parts when it is this route's, else None."""
        parts = PLACE.split(self.template)  # text, name, text, name, ... text
        pattern = "".join(re.escape(part) if index % 2 == 0 else f"(?P<{part}>[^/]+)" for index, part in enumerate(parts))
        found = re.fullmatch(pattern, path)
        return None if found is None else found.groupdict()


@dataclasses.dataclass(frozen=True)
class Rules:
    """What the guard checks a request against. Made once, when the server starts."""

    routes: tuple[Route, ...]
    origins: frozenset[str]
    token: str
    runs_root: pathlib.Path
    open_streams: Callable[[], int]


class Request:
    """One request as the guard and the routes see it. The body is read once, on first asking, and never past its declared length."""

    def __init__(self, method: str, target: str, headers: Mapping[str, str], read: Callable[[int], bytes]):
        self.method = method
        self.path, _, self.query = target.partition("?")
        self._headers: dict[str, str] = {}
        for key, value in headers.items():
            self._headers.setdefault(key.lower(), value)  # the first of a repeated header, as the standard library reads it
        self._read = read
        self._body: bytes | None = None

    def header(self, name: str) -> str | None:
        return self._headers.get(name.lower())

    def declared_length(self) -> int:
        """The body's length as the request states it. Nothing, a word or a number below zero is read as no body."""
        text = (self.header("Content-Length") or "").strip()
        return int(text) if text.isascii() and text.isdigit() else 0

    def body(self) -> bytes:
        if self._body is None:
            self._body = self._read(self.declared_length()) if self.declared_length() else b""
        return self._body

    def discard(self, at_most: int) -> None:
        """Read and drop a body no route asked for, up to `at_most` bytes of what the request declared."""
        if self._body is None:
            self._body = b""
            count = min(self.declared_length(), at_most)
            if count:
                self._read(count)

    def json(self) -> dict | None:
        """The body as a JSON object, or None when it is not one."""
        try:
            value = json.loads(self.body().decode("utf-8"))
        except (UnicodeDecodeError, ValueError, RecursionError):  # not UTF-8; not JSON; nested past what the parser takes
            return None
        return value if isinstance(value, dict) else None


def host_name(host: str | None) -> str:
    """The name in a Host header, without its port."""
    name, colon, port = (host or "").rpartition(":")
    return (name if colon and port.isdigit() else host or "").lower()


def routes_at(path: str, routes: tuple[Route, ...]) -> list[tuple[Route, dict[str, str]]]:
    found = []
    for route in routes:
        names = route.names_in(path)
        if names is not None:
            found.append((route, names))
    return found


def is_run(runs_root: pathlib.Path, run_id: str) -> bool:
    """AC-CN0.6: the id matches, and it is the name of a folder directly under the runs root. A link is not a folder."""
    if RUN_ID.fullmatch(run_id) is None:
        return False
    try:
        with os.scandir(runs_root) as entries:
            return any(entry.name == run_id and entry.is_dir(follow_symlinks=False) for entry in entries)
    except OSError:  # the runs root is not there, or can't be listed
        return False


def token_matches(given: str | None, token: str) -> bool:
    """AC-CN0.3: compared in constant time, by hash, so the two sides are the same length. Nothing matches no token."""
    def digest(text: str) -> bytes:
        return hashlib.sha256(text.encode("utf-8", "surrogatepass")).digest()

    if not given or not token:
        return False
    return hmac.compare_digest(digest(given), digest(token))


def admit(request: Request, rules: Rules) -> Refusal | None:
    """DR-CN2: the first row that matches ends the request. None means the request goes on to its route."""
    if host_name(request.header("Host")) not in LOOPBACK_NAMES:  # row 1
        return HOST_REFUSED
    origin, site = request.header("Origin"), request.header("Sec-Fetch-Site")
    if (origin is not None and origin not in rules.origins) or (site is not None and site.lower() not in SAME_SITE):  # row 2
        return ORIGIN_REFUSED
    here = routes_at(request.path, rules.routes)
    if not here:  # row 3
        return NOT_FOUND
    mine = [(route, names) for route, names in here if route.method == request.method]
    if not mine:  # row 4
        return METHOD_REFUSED
    route, names = mine[0]
    if "run" in names and not is_run(rules.runs_root, names["run"]):  # row 5
        return RUN_UNKNOWN
    if request.method == "POST":
        kind = (request.header("Content-Type") or "").partition(";")[0].strip().lower()
        if kind != COMMAND_TYPE:  # row 6
            return CONTENT_TYPE
        if request.declared_length() > limits.COMMAND_BODY_BYTES:  # row 7, before a byte of the body is read
            return TOO_LARGE
        if not token_matches(request.header(TOKEN_HEADER), rules.token):  # row 8
            return TOKEN_REFUSED
        if request.json() is None:  # row 9
            return INVALID_JSON
    if route.stream and rules.open_streams() >= limits.OPEN_STREAMS:  # row 10
        return TOO_MANY_STREAMS
    return None


def route_of(request: Request, rules: Rules) -> tuple[Route, dict[str, str]]:
    """The route of an admitted request, and the names in its path."""
    return next((route, names) for route, names in routes_at(request.path, rules.routes) if route.method == request.method)
