"""A small reader of the console's stylesheets, for the tests that read them as text (spec ldatm-console, AC-CN5.13 to 5.18; ADR 0032).

Standard library only. It knows what the console's own stylesheets use: rules, `@media` and `@keyframes` blocks, and
declarations of one name and one value. It is not a general CSS parser.
"""
from __future__ import annotations

import dataclasses
import pathlib
import re

COMMENT = re.compile(r"/\*.*?\*/", re.S)


@dataclasses.dataclass(frozen=True)
class Rule:
    """One block of declarations: the `@` blocks it is inside, outermost first, its selector, and its declarations in order."""

    inside: tuple[str, ...]
    selector: str
    declarations: tuple[tuple[str, str], ...]

    def value(self, name: str) -> str | None:
        found = [value for key, value in self.declarations if key == name]
        return found[-1] if found else None


def squeeze(text: str) -> str:
    return " ".join(text.split())


def rules_of(text: str) -> list[Rule]:
    """Every rule of a stylesheet, in source order."""
    text = COMMENT.sub(" ", text)
    found: list[Rule] = []

    def block(start: int, inside: tuple[str, ...]) -> int:
        at = start
        while at < len(text):
            close, brace = text.find("}", at), text.find("{", at)
            if brace == -1 or (close != -1 and close < brace):
                return len(text) if close == -1 else close + 1
            prelude = squeeze(text[at:brace])
            if prelude.startswith("@"):
                at = block(brace + 1, inside + (prelude,))
                continue
            end = text.index("}", brace)
            pairs = []
            for part in text[brace + 1:end].split(";"):
                if part.strip():
                    name, _, value = part.partition(":")
                    pairs.append((name.strip(), squeeze(value)))
            found.append(Rule(inside, prelude, tuple(pairs)))
            at = end + 1
        return at

    block(0, ())
    return found


def read(path: pathlib.Path) -> list[Rule]:
    return rules_of(path.read_text(encoding="utf-8"))
