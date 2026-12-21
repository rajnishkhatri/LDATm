#!/usr/bin/env python3
"""FF-32.13 (ADR 0032): the served page's structure, read from the page as the server gives it (spec ldatm-console, AC-CN5.3, AC-CN5.7, AC-CN5.21).

Standard library only: python3 -B test_page_structure.py. No browser: the page is asked for over 127.0.0.1 and parsed
as text. The check is one function that lists problems. It is empty on the page and not on its bad examples.
"""
from __future__ import annotations

import html.parser
import unittest

import bench

import server as srv

SKIP_WORDS = "Skip to Needs you"
# AC-CN5.7: the three regions in the page's source order, by the id of each and its heading's words.
REGIONS = (("needs", "Needs you"), ("device", "Device"), ("timeline", "Run timeline"))
# AC-CN5.3: what is above the regions, top to bottom, by id.
ABOVE = ("top", "strip", "now")
CONTROLS = {"a", "button", "input", "select", "textarea", "summary"}
VOID = {"meta", "link", "br", "hr", "img", "input", "path", "circle", "rect", "use"}
TOKEN_NAME = "ldatm-console-token"


class Node:
    def __init__(self, tag: str, attrs: dict[str, str | None], parent: "Node | None"):
        self.tag, self.attrs, self.parent, self.children, self.words = tag, attrs, parent, [], []

    def all(self) -> list["Node"]:
        found = [self]
        for child in self.children:
            found += child.all()
        return found

    def text(self) -> str:
        return " ".join(" ".join(node.words) for node in self.all() if node.words).strip()

    def inside(self, tag: str) -> bool:
        return self.parent is not None and (self.parent.tag == tag or self.parent.inside(tag))


class Page(html.parser.HTMLParser):
    """The page as a tree, in source order."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {}, None)
        self.at = self.root
        self.feed(text)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, dict(attrs), self.at)
        self.at.children.append(node)
        if tag not in VOID:
            self.at = node

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.at.children.append(Node(tag, dict(attrs), self.at))

    def handle_endtag(self, tag: str) -> None:
        node = self.at
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.at = node.parent

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.at.words.append(" ".join(data.split()))


def named(node: Node, by_id: dict[str, Node]) -> bool:
    """Whether a control has a name: its own words, a label, or the words of what it is labelled by."""
    label = (node.attrs.get("aria-label") or "").strip()
    by = by_id.get(node.attrs.get("aria-labelledby") or "")
    return bool(node.text() or label or (by is not None and by.text()))


def structure_problems(text: str) -> list[str]:
    """FF-32.13: the skip link first, the source order, the landmarks, a name for every control, the two live regions."""
    nodes = Page(text).root.all()
    order = {id(node): place for place, node in enumerate(nodes)}
    by_id = {node.attrs["id"]: node for node in nodes if node.attrs.get("id")}
    problems = []

    def place(key: str) -> int | None:
        return order[id(by_id[key])] if key in by_id else None

    # AC-CN5.21: the first thing in the page.
    body = next((node for node in nodes if node.tag == "body"), None)
    if body is None:
        return ["the page has no body"]
    first = body.children[0] if body.children else None
    if first is None or first.tag != "a" or first.text() != SKIP_WORDS:
        problems.append(f"the first thing in the page is not the link {SKIP_WORDS!r}")
    elif (first.attrs.get("href") or "")[1:] not in by_id or not by_id[(first.attrs.get("href") or "")[1:]].inside("section"):
        problems.append("the skip link does not lead to a place inside a region")
    elif by_id[first.attrs["href"][1:]].parent.attrs.get("id") != REGIONS[0][0] and not any(a.attrs.get("id") == REGIONS[0][0] for a in ancestors(by_id[first.attrs["href"][1:]])):
        problems.append("the skip link does not lead into the Needs you region")

    # The landmarks: one banner, one main, and the regions inside the main.
    for tag, what in (("header", "top bar"), ("main", "main part")):
        found = [node for node in body.children if node.tag == tag]
        if len(found) != 1:
            problems.append(f"the page has {len(found)} {tag} elements directly in its body, not one {what}")
    if "top" in by_id and by_id["top"].tag != "header":
        problems.append("the top bar is not the page's header")

    # AC-CN5.3: the top bar, the stage strip, the "Running now" line, then the regions.
    places = [place(key) for key in ABOVE]
    if None in places:
        problems += [f"the page has nothing with the id {key!r}" for key, at in zip(ABOVE, places) if at is None]
    elif places != sorted(places):
        problems.append(f"the top bar, the stage strip and the Running now line are not in that order: {list(ABOVE)}")

    # AC-CN5.7: Needs you, Device, Run timeline, in the source; and no fourth region.
    sections = [node for node in nodes if node.tag == "section" and node.inside("main")]
    regions = [node for node in sections if node.attrs.get("id") in dict(REGIONS)]
    if [node.attrs.get("id") for node in regions] != [key for key, _ in REGIONS]:
        problems.append(f"the regions in source order are {[node.attrs.get('id') for node in regions]}, not {[key for key, _ in REGIONS]}")
    for node in regions:
        heading = by_id.get(node.attrs.get("aria-labelledby") or "")
        if heading is None or heading.tag not in ("h1", "h2") or heading.text() != dict(REGIONS)[node.attrs["id"]]:
            problems.append(f"the region {node.attrs['id']!r} is not named by a heading that reads {dict(REGIONS)[node.attrs['id']]!r}")
    holders = {id(node.parent) for node in regions}
    if len(holders) > 1:
        problems.append("the three regions are not side by side in one element")
    elif regions and len([child for child in regions[0].parent.children if child.tag == "section"]) != len(REGIONS):
        problems.append("the page has a fourth region beside the three")
    if regions and places and None not in places and min(order[id(node)] for node in regions) < max(places):
        problems.append("a region comes before the Running now line")
    for node in sections:
        if node not in regions and not (node.attrs.get("aria-label") or node.attrs.get("aria-labelledby")):
            problems.append(f"a section with the id {node.attrs.get('id')!r} has no name")

    # A name for every control.
    for node in nodes:
        if (node.tag in CONTROLS or node.attrs.get("role") in ("button", "link", "switch")) and node.attrs.get("type") != "hidden" and not named(node, by_id):
            problems.append(f"a control ({node.tag}, id {node.attrs.get('id')!r}) has no name")

    # AC-CN5.23: the two live regions, one polite and one assertive, empty until the page speaks.
    live = sorted(node.attrs.get("aria-live") or "" for node in nodes if node.attrs.get("aria-live") in ("polite", "assertive"))
    if live != ["assertive", "polite"]:
        problems.append(f"the live regions are {live}, not one polite and one assertive")
    problems += [f"the {node.attrs['aria-live']} live region is not empty in the page as served" for node in nodes
                 if node.attrs.get("aria-live") in ("polite", "assertive") and node.text()]
    # DR-CN12: the timeline is a log that is not announced.
    logs = [node for node in nodes if node.attrs.get("role") == "log"]
    if len(logs) != 1 or logs[0].attrs.get("aria-live") != "off" or not any(a.attrs.get("id") == "timeline" for a in ancestors(logs[0])):
        problems.append("the timeline does not hold the page's one log, with its announcements off")

    # AC-CN0.12: the token's tag, once.
    tags = [node for node in nodes if node.tag == "meta" and node.attrs.get("name") == TOKEN_NAME]
    if len(tags) != 1:
        problems.append(f"the page holds the token's tag {len(tags)} times")
    ids = [node.attrs["id"] for node in nodes if node.attrs.get("id")]
    problems += [f"the id {key!r} is used twice" for key in sorted(set(ids)) if ids.count(key) > 1]
    return problems


def ancestors(node: Node) -> list[Node]:
    found = []
    while node.parent is not None:
        node = node.parent
        found.append(node)
    return found


class PageStructure(unittest.TestCase):
    def test_the_served_pages_structure(self) -> None:
        """FF-32.13 (ADR 0032): the served page has the skip link first, the regions in source order, the landmarks, a name for every control and the two live regions."""
        with bench.Served(srv) as s:
            reply = s.ask("GET", "/")
            self.assertEqual((reply.status, reply.header("Content-Type")), (200, "text/html; charset=utf-8"))
            self.assertEqual(structure_problems(reply.text()), [])
            self.assertEqual(reply.text().count(s.server.token), 1)

    def test_the_structure_bad_example_an_empty_page(self) -> None:
        """FF-32.13 (ADR 0032): the structure check fails on its bad example, the empty page of wave 1."""
        problems = structure_problems((bench.BAD / "page_empty.html").read_text(encoding="utf-8"))
        self.assertIn("the first thing in the page is not the link 'Skip to Needs you'", problems)
        self.assertIn("the regions in source order are [], not ['needs', 'device', 'timeline']", problems)
        self.assertIn("the live regions are [], not one polite and one assertive", problems)
        self.assertIn("the page has 0 main elements directly in its body, not one main part", problems)

    def test_the_structure_bad_example_the_wrong_order(self) -> None:
        """FF-32.13 (ADR 0032): the structure check fails on its bad example, a page in the order it is seen at a wide window, with a fourth region and a button with no name."""
        problems = structure_problems((bench.BAD / "page_wrong_order.html").read_text(encoding="utf-8"))
        self.assertEqual(problems, [
            "the first thing in the page is not the link 'Skip to Needs you'",
            "the regions in source order are ['device', 'timeline', 'needs'], not ['needs', 'device', 'timeline']",
            "the page has a fourth region beside the three",
            "a section with the id 'cost' has no name",
            "a control (button, id 'stop') has no name",
            "the live regions are ['polite', 'polite'], not one polite and one assertive",
            "the timeline does not hold the page's one log, with its announcements off",
        ])

    def test_the_page_names_its_own_files_only(self) -> None:
        """AC-CN5.2 (ADR 0032): every stylesheet and script the page names is one the server gives from its static list."""
        with bench.Served(srv) as s:
            nodes = Page(s.ask("GET", "/").text()).root.all()
            named_files = [node.attrs.get("href") for node in nodes if node.tag == "link"] + [node.attrs.get("src") for node in nodes if node.tag == "script"]
            self.assertGreater(len(named_files), 0)
            for name in named_files:
                self.assertRegex(name or "", r"^/static/[a-z.-]+$")
                self.assertEqual(s.ask("GET", name).status, 200, name)


if __name__ == "__main__":
    unittest.main()
