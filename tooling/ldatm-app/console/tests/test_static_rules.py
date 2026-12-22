#!/usr/bin/env python3
"""FF-32.6, FF-32.7 and FF-32.8 (ADR 0032): what the page's files and the console's files may not hold (spec ldatm-console, AC-CN5.1, AC-CN5.2, AC-CN5.26, AC-CN5.27).

Standard library only: python3 -B test_static_rules.py. No browser and no network: every file is read as text.
Each rule is one function that lists problems. It is empty on the code and not on its committed bad example.

The provider and model names FF-32.8 looks for are held as digests, so this file names none of them. Its bad example
holds a stand-in name, whose digest is the last in the list.
"""
from __future__ import annotations

import hashlib
import html.parser
import pathlib
import re
import unittest

import bench

# AC-CN5.2: an address with a scheme, unless it is one of the two loopback names.
ADDRESS = re.compile(r"[a-z][a-z0-9+.-]*://(?!(?:127\.0\.0\.1|localhost)(?:[:/]|$))", re.IGNORECASE)
# An address with no scheme, which a browser reads as another server: in a stylesheet's load, or in a module's text.
CSS_LOAD = re.compile(r"""(?:@import\s+|url\(\s*)["']?(//[^"')\s]+)""", re.IGNORECASE)
TEXT_LOAD = re.compile(r"""["'`](//[a-z0-9][^"'`\s]*)""", re.IGNORECASE)
SECRET_BOX = "password"
# FF-32.7: the ways a script can turn text into markup or into code.
SETS_HTML = (
    "innerHTML", "outerHTML", "insertAdjacentHTML", "createContextualFragment", "DOMParser", "parseFromString", "setHTMLUnsafe", "srcdoc",
    "document.write", "eval(", "new Function", "execScript",
)
# What makes or changes a part of the page. Only dom.mjs may hold one.
CHANGES = (
    "createElement", "createElementNS", "createTextNode", "createDocumentFragment", "setAttribute", "setAttributeNS", "removeAttribute", "toggleAttribute",
    "appendChild", "insertBefore", "removeChild", "replaceChild", "replaceChildren", "replaceWith", "textContent", "innerText", "nodeValue", "setProperty",
    "classList", "className", "cssText",
)
DOM = "dom.mjs"
# AC-CN5.26: the platform words. The first is short enough to sit inside other words, so it counts only as a word of its own.
PLATFORM_WORD = "ios"
PLATFORM_PARTS = ("android", "simulator", "emulator")
# AC-CN4.14: the runner's engines. The page has no use for the word at all, and so the name of neither can be written.
ENGINE_PARTS = ("engine", "langgraph", "langchain")
WORD = re.compile(r"[A-Za-z]+")
CAMEL = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])")
# AC-CN5.27: the first sixteen hex digits of the SHA-256 of each name, in lower case. The last is the bad example's stand-in.
NAMED = frozenset({
    "053ea4804ef1bb33", "09cf980b5ff304ac", "0b79cf2de0ee6b8e", "2d7f45d7b98b427f", "3fb22a5597fb91ee", "553133ea03bb73bd",
    "57de4cf40144bdf7", "5a5110ebe1544b31", "5d72436256ada538", "60965168ce762e94", "67f2d22514622d1b", "6f7ac1823da81d2e",
    "6fcba5d96a4fadfd", "72e8088a05b38ae3", "76e3c7bfe641ea12", "7d3194f79e645c42", "920510199770f4d6", "add92b9cde2bdbf3",
    "c70eca6b0f88f44d", "c857d09db23e6822", "c9ad8f2cc1294afa", "e12ce8285efc67c6", "fc5a1047f5919892",
    "8d856fd9677c5df6",
})
DIGEST_LEN = len(next(iter(NAMED)))
# The page's bad examples that a page test runs, and so no rule of this file reads.
RUN_BY_PAGE_TESTS = ("fold_appends", "sets_html")
# AC-CN1.41: what a page would send a command with. A plain GET names none of them.
SENDS = re.compile(r"\b(POST|PUT|PATCH|DELETE|method|sendBeacon|WebSocket|XMLHttpRequest)\b")


def static_files() -> list[pathlib.Path]:
    """Every file under the console's static folder."""
    return sorted(p for p in bench.STATIC.rglob("*") if p.is_file())


def page_files() -> list[pathlib.Path]:
    """The page's code: its modules, its stylesheets and the page itself."""
    return [p for p in static_files() if p.suffix in (".mjs", ".css", ".html")]


def console_files() -> list[pathlib.Path]:
    """Every file of the console that is text, but the bad examples, which are there to break the rules."""
    found = []
    for path in sorted(bench.CONSOLE.rglob("*")):
        if not path.is_file() or bench.BAD in path.parents or "__pycache__" in path.parts:
            continue
        found.append(path)
    return found


def lines_of(path: pathlib.Path) -> list[tuple[int, str]]:
    try:
        return list(enumerate(path.read_text(encoding="utf-8").splitlines(), 1))
    except UnicodeDecodeError:
        return []  # a picture: it holds no word to read


class Tags(html.parser.HTMLParser):
    """A page's tags, each with its line, its attributes, and the text straight inside it."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.tags: list[dict] = []
        self.open: list[dict] = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = {"tag": tag, "line": self.getpos()[0], "attrs": dict(attrs), "text": ""}
        self.tags.append(found)
        if tag in ("script", "style"):
            self.open.append(found)

    def handle_endtag(self, tag: str) -> None:
        if self.open and self.open[-1]["tag"] == tag:
            self.open.pop()

    def handle_data(self, data: str) -> None:
        if self.open:
            self.open[-1]["text"] += data


def address_problems(files: list[pathlib.Path]) -> list[str]:
    """AC-CN5.2: no static file names an address on another server, with a scheme or without one."""
    problems = []
    for path in files:
        loads = CSS_LOAD if path.suffix == ".css" else TEXT_LOAD
        for number, line in lines_of(path):
            for found in ADDRESS.finditer(line):
                rest = re.match(r"[^\s\"'`)<>]*", line[found.start():]).group(0)
                problems.append(f"{path.name}:{number} names {rest}")
            problems += [f"{path.name}:{number} loads {target}" for target in loads.findall(line)]
    return problems


def inline_problems(pages: list[pathlib.Path]) -> list[str]:
    """FF-32.6: the page has no inline script, no inline style, and no box for a secret; and no module makes such a box."""
    problems = []
    for path in pages:
        if path.suffix != ".html":
            problems += [f"{path.name}:{number} holds the word {SECRET_BOX}" for number, line in lines_of(path) if SECRET_BOX in line.lower()]
            continue
        for tag in Tags(path.read_text(encoding="utf-8")).tags:
            where, attrs = f"{path.name}:{tag['line']}", tag["attrs"]
            if tag["tag"] == "script" and (attrs.get("src") is None or tag["text"].strip()):
                problems.append(f"{where} has a script in the page")
            if tag["tag"] == "style":
                problems.append(f"{where} has a style element")
            problems += [f"{where} has the event attribute {name}" for name in attrs if name.startswith("on")]
            if "style" in attrs:
                problems.append(f"{where} has a style attribute")
            if any((value or "").strip().lower().startswith(("javascript:", "data:", "vbscript:")) for value in attrs.values()):
                problems.append(f"{where} has a script as an address")
            if tag["tag"] == "input" and (attrs.get("type") or "").strip().lower() == SECRET_BOX:
                problems.append(f"{where} has a password box")
    return problems


def markup_problems(modules: list[pathlib.Path]) -> list[str]:
    """FF-32.7: no page code sets HTML or runs text as code, and only dom.mjs makes or changes a part of the page."""
    problems = []
    for path in modules:
        for number, line in lines_of(path):
            problems += [f"{path.name}:{number} sets markup with {way}" for way in SETS_HTML if way in line]
            if path.name == DOM:
                continue
            for change in CHANGES:
                if re.search(rf"\.{change}\b", line):
                    problems.append(f"{path.name}:{number} changes the page outside {DOM}, with {change}")
    return problems


def command_problems(modules: list[pathlib.Path]) -> list[str]:
    """AC-CN1.41: in C1 the page sends no command. No module holds a method that changes something, or another way to send."""
    problems = []
    for path in modules:
        for number, line in lines_of(path):
            problems += [f"{path.name}:{number} sends with {found}" for found in SENDS.findall(line)]
    return problems


def words_in(line: str) -> list[str]:
    """A line's words in lower case: each run of letters, and each part of a run written in camel case."""
    found = []
    for run in WORD.findall(line):
        found.append(run.lower())
        found += [part.lower() for part in CAMEL.findall(run)]
    return found


def word_problems(files: list[pathlib.Path]) -> list[str]:
    """AC-CN5.26, AC-CN4.14: the page's code holds no platform word and no engine word."""
    problems = []
    for path in files:
        for number, line in lines_of(path):
            low = line.lower()
            if PLATFORM_WORD in words_in(line):
                problems.append(f"{path.name}:{number} holds the platform word {PLATFORM_WORD}")
            problems += [f"{path.name}:{number} holds the platform word {word}" for word in PLATFORM_PARTS if word in low]
            problems += [f"{path.name}:{number} holds the engine word {word}" for word in ENGINE_PARTS if word in low]
    return problems


def named(word: str) -> bool:
    return hashlib.sha256(word.encode("utf-8")).hexdigest()[:DIGEST_LEN] in NAMED


def name_problems(files: list[pathlib.Path]) -> list[str]:
    """AC-CN5.27: no console file names a provider or a model."""
    known: dict[str, bool] = {}
    problems = []
    for path in files:
        for number, line in lines_of(path):
            for word in words_in(line):
                if word not in known:
                    known[word] = named(word)
                if known[word]:
                    problems.append(f"{path.name}:{number} names a provider or a model")
                    break
    return problems


class StaticRules(unittest.TestCase):
    def test_no_outside_address(self) -> None:
        """FF-32.6 (ADR 0032): no static file names an address on another server (AC-CN5.2)."""
        self.assertGreater(len(static_files()), len(RUN_BY_PAGE_TESTS))
        self.assertEqual(address_problems(static_files()), [])

    def test_no_outside_address_bad_example(self) -> None:
        """FF-32.6 (ADR 0032): the address rule fails on each bad example: a page, a stylesheet and a module that load from outside, and lets the loopback names through."""
        self.assertEqual(address_problems([bench.BAD / "page_outside.html", bench.BAD / "outside.css", bench.BAD / "outside_call.mjs"]), [
            "page_outside.html:6 names https://fonts.example.com/inter.css",
            "page_outside.html:7 loads //cdn.example.com/lib.js",
            "outside.css:2 names https://fonts.example.com/inter.css",
            "outside.css:3 loads //cdn.example.com/reset.css",
            "outside.css:4 names https://example.com/a.png",
            "outside.css:6 loads //cdn.example.com/b.png",
            "outside_call.mjs:2 names https://collect.example.com/rows",
            "outside_call.mjs:3 loads //cdn.example.com/data.json",
        ])

    def test_nothing_inline(self) -> None:
        """FF-32.6 (ADR 0032): the page has no inline script, no inline style and no password box, and no module of the page makes one."""
        self.assertEqual(inline_problems(page_files()), [])

    def test_nothing_inline_bad_example(self) -> None:
        """FF-32.6 (ADR 0032): the inline rule fails on its bad example: a script and a style in the page, an event attribute, a script address, and a password box."""
        self.assertEqual(inline_problems([bench.BAD / "page_outside.html", bench.BAD / "outside_call.mjs"]), [
            "page_outside.html:8 has a script in the page",
            "page_outside.html:9 has a style element",
            "page_outside.html:11 has the event attribute onload",
            "page_outside.html:12 has a style attribute",
            "page_outside.html:13 has a script as an address",
            "page_outside.html:15 has a password box",
            "outside_call.mjs:5 holds the word password",
        ])

    def test_no_page_code_sets_html(self) -> None:
        """FF-32.7 (ADR 0032): no page code sets HTML from a row or runs text as code, and only dom.mjs makes or changes a part of the page (AC-CN5.1)."""
        self.assertIn(bench.STATIC / DOM, bench.page_code())
        self.assertEqual(markup_problems(bench.page_code()), [])

    def test_no_page_code_sets_html_bad_example(self) -> None:
        """FF-32.7 (ADR 0032): the source rule fails on its bad example, a module that sets HTML from a row."""
        self.assertEqual(markup_problems([bench.BAD / "sets_html.mjs"]), [
            "sets_html.mjs:6 sets markup with innerHTML", "sets_html.mjs:17 sets markup with insertAdjacentHTML", "sets_html.mjs:18 sets markup with outerHTML",
            "sets_html.mjs:19 sets markup with document.write", "sets_html.mjs:20 sets markup with DOMParser", "sets_html.mjs:20 sets markup with parseFromString",
        ])

    def test_only_dom_changes_the_page_bad_example(self) -> None:
        """FF-32.7 (ADR 0032): the source rule fails on a second bad example, a view that changes the page itself."""
        self.assertEqual(markup_problems([bench.BAD / "draws_itself.mjs"]), [
            "draws_itself.mjs:3 changes the page outside dom.mjs, with createElement",
            "draws_itself.mjs:4 changes the page outside dom.mjs, with setAttribute",
            "draws_itself.mjs:5 changes the page outside dom.mjs, with textContent",
            "draws_itself.mjs:6 changes the page outside dom.mjs, with appendChild",
        ])

    def test_the_page_sends_no_command(self) -> None:
        """AC-CN1.41 (ADR 0032): in C1 the page sends no command: no module of the page holds POST, another method, or another way to send."""
        self.assertGreater(len(bench.page_code()), len(RUN_BY_PAGE_TESTS))
        self.assertEqual(command_problems(bench.page_code()), [])

    def test_the_page_sends_no_command_bad_example(self) -> None:
        """AC-CN1.41 (ADR 0032): the command rule fails on its bad example, a module that answers a wait and stops a run."""
        self.assertEqual(command_problems([bench.BAD / "sends_command.mjs"]), [
            "sends_command.mjs:2 sends with method", "sends_command.mjs:2 sends with POST", "sends_command.mjs:3 sends with sendBeacon",
            "sends_command.mjs:4 sends with WebSocket", "sends_command.mjs:4 sends with WebSocket", "sends_command.mjs:5 sends with XMLHttpRequest",
            "sends_command.mjs:5 sends with XMLHttpRequest", "sends_command.mjs:5 sends with PUT",
        ])

    def test_no_platform_or_engine_word(self) -> None:
        """FF-32.8 (ADR 0032): the page's code holds no platform word and no engine word (AC-CN5.26, AC-CN4.14)."""
        self.assertEqual(word_problems(page_files()), [])

    def test_no_platform_or_engine_word_bad_example(self) -> None:
        """FF-32.8 (ADR 0032): the word rule fails on its bad example, and lets a word through that only holds the three letters."""
        self.assertEqual(word_problems([bench.BAD / "names_platform.mjs"]), [
            "names_platform.mjs:1 holds the engine word engine",
            "names_platform.mjs:2 holds the platform word ios",
            "names_platform.mjs:2 holds the platform word android",
            "names_platform.mjs:3 holds the platform word ios",
            "names_platform.mjs:4 holds the platform word simulator",
            "names_platform.mjs:4 holds the platform word emulator",
            "names_platform.mjs:5 holds the engine word langgraph",
        ])

    def test_no_provider_or_model_name(self) -> None:
        """FF-32.8 (ADR 0032): no file of the console names a provider or a model (AC-CN5.27)."""
        files = console_files()
        self.assertIn(pathlib.Path(__file__).resolve(), files)
        self.assertIn(bench.STATIC / DOM, files)
        self.assertTrue(any(bench.GOLDEN in path.parents for path in files))
        self.assertEqual(name_problems(files), [])

    def test_no_provider_or_model_name_bad_example(self) -> None:
        """FF-32.8 (ADR 0032): the name rule fails on its bad example, a console file that names who answers a run."""
        self.assertEqual(name_problems([bench.BAD / "names_provider.py"]), [
            "names_provider.py:2 names a provider or a model", "names_provider.py:3 names a provider or a model",
        ])

    def test_page_bad_examples_are_run(self) -> None:
        """AC-CN5.34 (ADR 0032): a bad example made for a page test is run by one."""
        tests = " ".join(path.read_text(encoding="utf-8") for path in bench.page_tests())
        for stem in RUN_BY_PAGE_TESTS:
            self.assertTrue((bench.BAD / f"{stem}.mjs").is_file(), stem)
            self.assertIn(f"bad_examples/{stem}.mjs", tests)


if __name__ == "__main__":
    unittest.main()
