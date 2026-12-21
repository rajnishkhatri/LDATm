#!/usr/bin/env python3
"""The page's stylesheets, read as text (spec ldatm-console, AC-CN5.4 to 5.6, 5.8, 5.13 to 5.15, 5.17, 5.18; FF-32.11 and FF-32.12 of ADR 0032).

Standard library only: python3 -B test_tokens.py. No browser. The contrast of every pair of DR-CN9 is worked out by
arithmetic, in both themes. Each check is a function that lists problems: it is empty on the page's stylesheets and
not on its committed bad example.
"""
from __future__ import annotations

import pathlib
import re
import unittest

import bench
import css

import limits

TOKENS = bench.STATIC / "tokens.css"
LAYOUT = bench.STATIC / "layout.css"
PARTS = bench.STATIC / "parts.css"
DARK = "@media (prefers-color-scheme: dark)"
STILL = "@media (prefers-reduced-motion: reduce)"
MOVING = "@media (prefers-reduced-motion: no-preference)"

# DR-CN9's table, typed from the spec: the role, its light value, its dark value.
ROLES = {
    "bg": ("#f4f5f7", "#111317"), "panel": ("#ffffff", "#1a1d23"), "sunken": ("#eef0f3", "#242830"), "ink": ("#16181d", "#eceef2"),
    "muted": ("#5a606b", "#a3a9b4"), "line": ("#dde1e7", "#2f343d"), "control": ("#7d8592", "#7c8492"),
    "primary": ("#16181d", "#eceef2"), "primary-ink": ("#ffffff", "#111317"),
    "run": ("#1d5bd6", "#8fb3ff"), "run-bg": ("#e9f0fe", "#162442"), "run-ink": ("#1747a6", "#bcd0ff"),
    "ask": ("#f5b400", "#f5b400"), "ask-ink": ("#2b1d00", "#241800"),
    "ask-bg": ("#fff5d6", "#2d2408"), "ask-text": ("#7a4e00", "#ffd060"), "ask-line": ("#a87500", "#8a6a12"),
    "ok": ("#14773f", "#6fd49b"), "ok-bg": ("#e4f4ea", "#11301f"), "err": ("#c1272d", "#ff8f8a"), "err-bg": ("#fdeded", "#3a1718"),
    "infra": ("#334155", "#c3cfdf"), "infra-bg": ("#e7ecf3", "#232c3a"), "sel": ("#5a43d6", "#b6a8ff"), "sel-bg": ("#f0edfe", "#252049"),
    "marker": ("#d6007d", "#ff3fa9"), "marker-ink": ("#ffffff", "#1a0010"), "person": ("#23262d", "#dfe3ea"), "person-ink": ("#ffffff", "#15171b"),
    "focus": ("#16181d", "#ffffff"),
}
# DR-CN9, "Further values". The two shadows are "as the design has them"; a test holds only that both themes have them.
FURTHER = {
    "run-ring": ("rgba(29,91,214,.45)", "rgba(143,179,255,.45)"), "scrim": ("rgba(17,19,23,.42)", "rgba(0,0,0,.6)"), "bezel": ("#1d2027", "#000000"),
    "primary-hover": ("#2e323b", "#ffffff"), "primary-press": ("#000000", "#c9ced6"),
}
SHADOWS = ("shadow-1", "shadow-2")
# DR-CN9, "Scales". One value for both themes.
SCALES = {
    "fs-xs": "12px", "fs-sm": "13px", "fs-md": "15px", "fs-lg": "17px", "fs-xl": "20px", "fs-2xl": "24px", "fs-3xl": "32px", "lh": "1.45",
    "sp-1": "4px", "sp-2": "8px", "sp-3": "12px", "sp-4": "16px", "sp-5": "20px", "sp-6": "24px", "sp-8": "32px",
    "r-sm": "4px", "r-md": "8px", "r-lg": "12px", "r-xl": "16px", "r-pill": "999px",
    "dur-fast": "120ms", "dur": "200ms", "dur-slow": "320ms", "ease": "cubic-bezier(.2,0,0,1)",
}
DURATIONS = ("dur-fast", "dur", "dur-slow")
FONTS = ("font", "mono")
# The sizes the criteria name outside DR-CN9 (AC-CN5.4, AC-CN5.6; DR-CN11's lines), each a property so no rule holds a literal.
LAYOUT_SIZES = {
    "col-device-min": limits.DEVICE_COLUMN_MIN_PX, "col-device-max": limits.DEVICE_COLUMN_MAX_PX,
    "col-needs-min": limits.NEEDS_COLUMN_MIN_PX, "col-needs-max": limits.NEEDS_COLUMN_MAX_PX, "touch": limits.CONTROL_MIN_PX,
}
LINES = {"line-w": "1px", "ring-w": "2px"}

# The pairs AC-CN5.15 checks, as DR-CN9 lists them: (what is drawn, what it is drawn on).
TEXT_PAIRS = (
    [(ink, ground) for ink in ("ink", "muted") for ground in ("bg", "panel", "sunken")]
    + [("primary-ink", "primary"), ("run-ink", "run-bg"), ("ask-ink", "ask"), ("ask-text", "ask-bg"), ("ok", "ok-bg"), ("err", "err-bg"), ("err", "panel"),
       ("infra", "infra-bg"), ("sel", "sel-bg"), ("marker-ink", "marker"), ("person-ink", "person")]
)
PART_PAIRS = [(part, ground) for part in ("control", "ask-line", "run", "ok", "err", "sel", "focus") for ground in ("panel", "bg")]

HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
COLOUR_CALL = re.compile(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(")
COLOUR_NAMES = re.compile(r"(?<![\w-])(?:black|white|red|green|blue|yellow|orange|purple|pink|gray|grey|silver|gold|navy|teal|maroon|olive|lime|aqua|fuchsia|magenta|cyan)(?![\w-])")
SIZED = re.compile(r"(?<![\w.#-])(\d*\.?\d+)(px|rem|em|ex|ch|pt|pc|cm|mm|in|ms|s)\b")
VAR = re.compile(r"var\(\s*--([a-z0-9-]+)")
WIDTH = re.compile(r"^@media \(min-width: (\d+)px\)$")
MOTION = ("animation", "transition")
# AC-CN1.32: the device's frame, the picture's box and the picture, by class; and what would give one a shape of its own.
SHAPED = re.compile(r"\.(?:frame|shot|shot-picture)(?![\w-])")
SHAPES = ("aspect-ratio", "object-fit", "block-size", "min-block-size", "max-block-size")
HEIGHTS = ("height", "min-height", "max-height")
PICTURE = ".shot-picture"


def luminance(colour: str) -> float:
    """WCAG 2.2's relative luminance of a colour written as six hex digits."""
    def linear(part: int) -> float:
        share = part / 255
        return share / 12.92 if share <= 0.04045 else ((share + 0.055) / 1.055) ** 2.4

    red, green, blue = (int(colour[at:at + 2], 16) for at in (1, 3, 5))
    return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)


def contrast(one: str, other: str) -> float:
    high, low = sorted((luminance(one), luminance(other)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def themes(path: pathlib.Path) -> tuple[dict[str, str], dict[str, str], list[str]]:
    """The custom properties of a tokens file: the light set, the dark set over it, and what in the file is neither."""
    light: dict[str, str] = {}
    dark: dict[str, str] = {}
    problems = []
    for rule in css.read(path):
        own = {name[2:]: value for name, value in rule.declarations if name.startswith("--")}
        if rule.selector == ":root" and rule.inside == ():
            light.update(own)
        elif rule.selector == ":root" and rule.inside == (DARK,):
            dark.update(own)
        elif rule.selector == ":root" and rule.inside == (STILL,):
            problems += [f"under reduced motion --{name} is {value}, not 0ms" for name, value in own.items() if value != "0ms"]
            problems += [f"under reduced motion --{name} is not set to 0ms" for name in DURATIONS if name not in own]
        else:
            problems.append(f"{path.name} holds a rule that is not a set of properties: {rule.selector} in {list(rule.inside)}")
        problems += [f"{path.name} sets {name} in {rule.selector}, which is not a custom property" for name, _ in rule.declarations if not name.startswith("--")]
    if not any(rule.inside == (STILL,) for rule in css.read(path)):
        problems.append(f"{path.name} has no reduced-motion query")
    return light, {**light, **dark}, problems


def token_problems(path: pathlib.Path) -> list[str]:
    """AC-CN5.13 and 5.14: the properties of DR-CN9, with its two value sets, its scales, and no property the spec doesn't give."""
    light, dark, problems = themes(path)
    for name, (in_light, in_dark) in {**ROLES, **FURTHER}.items():
        if light.get(name) != in_light:
            problems.append(f"--{name} is {light.get(name)} in the light theme, not {in_light}")
        if dark.get(name) != in_dark:
            problems.append(f"--{name} is {dark.get(name)} in the dark theme, not {in_dark}")
    for name in SHADOWS:
        if name not in light or dark.get(name) == light.get(name):
            problems.append(f"--{name} is not set for both themes")
    for name, value in {**SCALES, **LINES, **{name: f"{size}px" for name, size in LAYOUT_SIZES.items()}}.items():
        if light.get(name) != value or dark.get(name) != value:
            problems.append(f"--{name} is {light.get(name)}, not {value}")
    problems += [f"--{name} is not set" for name in FONTS if not light.get(name)]
    problems += [f"--{name} names a font file or an address" for name in FONTS if re.search(r"url\(|://|\.woff|\.ttf|\.otf", light.get(name, ""))]
    known = set(ROLES) | set(FURTHER) | set(SHADOWS) | set(SCALES) | set(LINES) | set(LAYOUT_SIZES) | set(FONTS)
    for name, value in light.items():
        # A property outside DR-CN9 is one made of the others: it may hold no colour, size or time of its own.
        if name not in known and literal_in(value):
            problems.append(f"--{name} is outside DR-CN9 and holds a value of its own: {value}")
    return problems


def contrast_problems(path: pathlib.Path) -> list[str]:
    """FF-32.11: every pair of DR-CN9's list, in both themes."""
    light, dark, _ = themes(path)
    problems = []
    for theme, values in (("light", light), ("dark", dark)):
        for pairs, least in ((TEXT_PAIRS, limits.CONTRAST_TEXT), (PART_PAIRS, limits.CONTRAST_PART)):
            for drawn, ground in pairs:
                if drawn not in values or ground not in values:
                    problems.append(f"{theme}: {drawn} on {ground} can't be worked out")
                    continue
                ratio = contrast(values[drawn], values[ground])
                if ratio < least:
                    problems.append(f"{theme}: {drawn} on {ground} is {ratio:.2f} to 1, under {least:g} to 1")
    return problems


def literal_in(value: str) -> list[str]:
    """The colours, sizes and times a value writes out itself."""
    bare = re.sub(r"var\(\s*--[a-z0-9-]+\s*\)", " ", value)
    found = HEX.findall(bare) + [call + ")" for call in COLOUR_CALL.findall(bare)] + COLOUR_NAMES.findall(bare)
    return found + ["".join(pair) for pair in SIZED.findall(bare)]


def literal_problems(paths: list[pathlib.Path], tokens: pathlib.Path) -> list[str]:
    """FF-32.12: outside the tokens file no rule holds a colour, a size or a time of its own, and every property it uses is set."""
    known = set(themes(tokens)[0])
    problems = []
    for path in paths:
        rules = css.read(path)
        local = {name[2:] for rule in rules for name, _ in rule.declarations if name.startswith("--")}
        for rule in rules:
            for name, value in rule.declarations:
                problems += [f"{path.name}: {rule.selector} sets {name} with {found}, not a custom property" for found in literal_in(value)]
                problems += [f"{path.name}: {rule.selector} uses --{used}, which is not set" for used in VAR.findall(value) if used not in known | local]
            for query in rule.inside:
                if query.startswith("@media") and literal_in(query) and widths_of(query) is None:
                    problems.append(f"{path.name}: {query} holds a size that is not one of the two width rules")
    return sorted(set(problems))


def widths_of(query: str) -> int | None:
    match = WIDTH.match(query)
    return int(match.group(1)) if match and int(match.group(1)) in (limits.MEDIUM_MIN_PX, limits.WIDE_MIN_PX) else None


def areas(value: str | None) -> list[list[str]]:
    return [row.split() for row in re.findall(r'"([^"]*)"', value or "")]


def layout_problems(path: pathlib.Path) -> list[str]:
    """FF-32.12 and AC-CN5.4 to 5.6, 5.8: the two width rules with the spec's numbers, the grid areas, the column widths, the 44 px rule, the fixed footer."""
    rules = css.read(path)
    problems = []
    medium, wide = f"@media (min-width: {limits.MEDIUM_MIN_PX}px)", f"@media (min-width: {limits.WIDE_MIN_PX}px)"
    queries = sorted({query for rule in rules for query in rule.inside if "width" in query})
    if queries != sorted((medium, wide)):
        problems.append(f"the width rules are {queries}, not {[medium, wide]}")

    def regions(inside: tuple[str, ...]) -> css.Rule | None:
        found = [rule for rule in rules if rule.selector == ".regions" and rule.inside == inside]
        return found[-1] if found else None

    wanted = {
        (): ([["needs"], ["device"], ["timeline"]], None),  # AC-CN5.6: one column, Needs you first
        (medium,): ([["device", "needs"], ["device", "timeline"]], "minmax(var(--col-device-min), var(--col-device-max)) minmax(0, 1fr)"),  # AC-CN5.5
        (wide,): ([["device", "timeline", "needs"]],
                  "minmax(var(--col-device-min), var(--col-device-max)) minmax(0, 1fr) minmax(var(--col-needs-min), var(--col-needs-max))"),  # AC-CN5.4
    }
    for inside, (grid, columns) in wanted.items():
        rule = regions(inside)
        where = inside[0] if inside else "under the width rules"
        if rule is None or areas(rule.value("grid-template-areas")) != grid:
            problems.append(f"{where}: the regions' areas are {areas(rule.value('grid-template-areas')) if rule else None}, not {grid}")
        if columns is not None and (rule is None or rule.value("grid-template-columns") != columns):
            problems.append(f"{where}: the regions' columns are {rule.value('grid-template-columns') if rule else None}")
    for name in ("needs", "device", "timeline"):
        if not any(rule.selector == f".region-{name}" and rule.inside == () and rule.value("grid-area") == name for rule in rules):
            problems.append(f"the region {name} is not placed in its area")

    # AC-CN5.6: under 760 px every control is at least 44 px high. The least height is one property, raised only by the width rule.
    setters = [(rule.inside, rule.value("--control-min")) for rule in rules if rule.value("--control-min") is not None]
    if setters != [((), "var(--touch)"), ((medium,), "var(--control-h)")]:
        problems.append(f"the least height of a control is set as {setters}, not as the touch size under {limits.MEDIUM_MIN_PX} px and the control's height from there")
    held = [rule for rule in rules if rule.inside == () and rule.value("min-height") == "var(--control-min)"]
    controls = {part.strip() for rule in held for part in rule.selector.split(",")}
    missing = sorted({"a", "button", "input", "select", "textarea", "summary"} - controls)
    if missing:
        problems.append(f"the least height is not given to {missing}")

    # AC-CN5.8: the form's footer stays in view however long the form is.
    foot = [rule for rule in rules if rule.selector == ".needs-foot" and rule.inside == ()]
    if not foot or foot[-1].value("position") != "sticky" or foot[-1].value("bottom") != "0":
        problems.append("the Needs you footer is not fixed to the end of its panel")
    return problems


def motion_problems(paths: list[pathlib.Path]) -> list[str]:
    """AC-CN5.17: every animation and every transition is inside a query for a person who has not asked for reduced motion."""
    problems = []
    for path in paths:
        for rule in css.read(path):
            moving = MOVING in rule.inside
            if any(query.startswith("@keyframes") for query in rule.inside) and not moving:
                problems.append(f"{path.name}: {[q for q in rule.inside if q.startswith('@keyframes')][0]} is outside the motion query")
            for name, _ in rule.declarations:
                if name.split("-")[0] in MOTION and not moving:
                    problems.append(f"{path.name}: {rule.selector} sets {name} outside the motion query")
    return sorted(set(problems))


def marker_problems(paths: list[pathlib.Path]) -> list[str]:
    """AC-CN5.18: the marker colour is used for markers only."""
    problems = []
    for path in paths:
        for rule in css.read(path):
            for name, value in rule.declarations:
                if "--marker" in value and not all("marker" in part for part in rule.selector.split(",")):
                    problems.append(f"{path.name}: {rule.selector} uses the marker colour for {name}")
    return problems


def shape_problems(paths: list[pathlib.Path]) -> list[str]:
    """AC-CN1.32: the device's frame takes its shape from the picture: no rule gives the frame, the picture's box or the picture a ratio or a height of its own."""
    problems = []
    pictures = []
    for path in paths:
        for rule in css.read(path):
            parts = [part.strip() for part in rule.selector.split(",")]
            if not any(SHAPED.search(part) for part in parts):
                continue
            picture = parts == [PICTURE]
            pictures += [rule] if picture else []
            for name, value in rule.declarations:
                # A greatest height is the one size a picture may have, and only the picture: with a width of its own it keeps its shape.
                limit = name == "max-height" and picture
                if name in SHAPES or (name in HEIGHTS and value not in ("auto", "none") and not limit):
                    problems.append(f"{path.name}: {rule.selector} sets {name} to {value}")
    # The picture's width and height are its own, and it is never wider than its box.
    if not any(rule.value("width") == "auto" and rule.value("height") == "auto" and rule.value("max-width") == "100%" for rule in pictures):
        problems.append("no rule gives the picture its own width and height, inside its box")
    return problems


class Tokens(unittest.TestCase):
    def test_the_tokens(self) -> None:
        """AC-CN5.13 (ADR 0032): tokens.css holds DR-CN9's roles in both themes, its further values and its scales, and nothing with a value of its own beside them (AC-CN5.14)."""
        self.assertEqual(token_problems(TOKENS), [])

    def test_the_contrast_of_every_pair(self) -> None:
        """FF-32.11 (ADR 0032): every pair of DR-CN9's list has its contrast in both themes: 4.5 to 1 for text, 3 to 1 for a control's parts (AC-CN5.15)."""
        self.assertEqual(len(TEXT_PAIRS) + len(PART_PAIRS), 31)
        self.assertEqual(contrast_problems(TOKENS), [])

    def test_the_contrast_bad_example(self) -> None:
        """FF-32.11 (ADR 0032): the contrast check fails on its bad example, where one pair is set to 4.4 to 1."""
        self.assertEqual(contrast_problems(bench.BAD / "tokens_low_contrast.css"), ["light: muted on sunken is 4.40 to 1, under 4.5 to 1"])
        self.assertIn("--muted is #697076 in the light theme, not #5a606b", token_problems(bench.BAD / "tokens_low_contrast.css"))

    def test_the_arithmetic(self) -> None:
        """FF-32.11 (ADR 0032): the contrast arithmetic gives WCAG's own worked values."""
        self.assertAlmostEqual(contrast("#000000", "#ffffff"), 21.0, places=6)
        self.assertAlmostEqual(contrast("#ffffff", "#ffffff"), 1.0, places=6)
        self.assertAlmostEqual(contrast("#777777", "#ffffff"), 4.478, places=3)  # the grey just under 4.5 to 1 on white
        self.assertAlmostEqual(contrast("#767676", "#ffffff"), 4.542, places=3)  # and the one just over

    def test_reduced_motion(self) -> None:
        """AC-CN5.17 (ADR 0032): every animation and transition is inside the motion query, and the times are zero under reduced motion."""
        self.assertEqual(motion_problems([LAYOUT, PARTS]), [])
        self.assertTrue(any(MOVING in rule.inside for rule in css.read(PARTS)), "the page has no motion to check")

    def test_reduced_motion_bad_example(self) -> None:
        """AC-CN5.17 (ADR 0032): the motion rule fails on its bad example, a pulse and a fade outside the query."""
        self.assertEqual(motion_problems([bench.BAD / "moves.css"]), [
            "moves.css: .arrive sets transition outside the motion query",
            "moves.css: .pulse sets animation outside the motion query",
            "moves.css: @keyframes pulse is outside the motion query",
        ])
        self.assertIn("under reduced motion --dur is 200ms, not 0ms", token_problems(bench.BAD / "tokens_low_contrast.css"))

    def test_the_marker_colour(self) -> None:
        """AC-CN5.18 (ADR 0032): the marker colour is used for markers only."""
        self.assertEqual(marker_problems([LAYOUT, PARTS]), [])

    def test_the_marker_halo(self) -> None:
        """AC-CN1.30 (ADR 0032): a marker's light halo is white in both themes and its dark halo is dark in both, for a saved screen doesn't follow the page's theme."""
        light, dark, _ = themes(TOKENS)

        def worked_out(values: dict[str, str], name: str) -> str:
            found = VAR.fullmatch(values[name].rstrip(")"))
            return worked_out(values, found.group(1)) if found else values[name]

        for theme in (light, dark):
            self.assertEqual(worked_out(theme, "marker-halo"), "#ffffff")
            self.assertGreaterEqual(contrast(worked_out(theme, "marker-halo"), worked_out(theme, "bezel")), limits.CONTRAST_TEXT)
        marker = [rule for rule in css.read(PARTS) if rule.selector == ".marker::before"]
        self.assertEqual(len(marker), 1)
        self.assertEqual(marker[0].value("border"), "var(--ring-w) solid var(--marker)")
        # The line is outside the element by the gap: its box is the gap and the line's own width beyond the element's.
        self.assertEqual(marker[0].value("inset"), "calc(-1 * (var(--sp-1) + var(--ring-w)))")
        self.assertEqual((light["sp-1"], light["ring-w"]), ("4px", "2px"))

    def test_the_marker_colour_bad_example(self) -> None:
        """AC-CN5.18 (ADR 0032): the marker rule fails on its bad example, a chip in the marker colour."""
        self.assertEqual(marker_problems([bench.BAD / "literal_values.css"]), ["literal_values.css: .chip uses the marker colour for border-color"])


class Stylesheets(unittest.TestCase):
    def test_no_literal_value(self) -> None:
        """FF-32.12 (ADR 0032): layout.css and parts.css hold no colour, size or time that isn't a custom property of the tokens (AC-CN5.13)."""
        self.assertEqual(literal_problems([LAYOUT, PARTS], TOKENS), [])
        self.assertGreater(len(css.read(PARTS)), len(css.read(TOKENS)))

    def test_no_literal_value_bad_example(self) -> None:
        """FF-32.12 (ADR 0032): the literal rule fails on its bad example: a colour, a size, a time, a third width rule and a property nothing sets."""
        self.assertEqual(literal_problems([bench.BAD / "literal_values.css"], TOKENS), [
            "literal_values.css: .chip sets border-radius with 6px, not a custom property",
            "literal_values.css: .chip sets color with #333, not a custom property",
            "literal_values.css: .chip sets margin with 0.5rem, not a custom property",
            "literal_values.css: .chip sets outline-color with red, not a custom property",
            "literal_values.css: .chip uses --no-such-token, which is not set",
            "literal_values.css: .now sets background with rgba(), not a custom property",
            "literal_values.css: .now sets transition-duration with 150ms, not a custom property",
            "literal_values.css: @media (min-width: 1024px) holds a size that is not one of the two width rules",
        ])

    def test_the_frame_has_no_shape_of_its_own(self) -> None:
        """AC-CN1.32 (ADR 0032): the frame takes its shape from the picture: the picture's width and height are its own, inside its box, and no rule sets a ratio or a height."""
        self.assertEqual(shape_problems([LAYOUT, PARTS]), [])

    def test_the_frame_has_no_shape_of_its_own_bad_example(self) -> None:
        """AC-CN1.32 (ADR 0032): the shape rule fails on its bad example: a frame with a least height, a box with a ratio, a picture stretched to fill it."""
        self.assertEqual(shape_problems([bench.BAD / "frame_fixed_shape.css"]), [
            "frame_fixed_shape.css: .frame sets min-height to 60dvh",
            "frame_fixed_shape.css: .shot sets aspect-ratio to 9 / 19.5",
            "frame_fixed_shape.css: .shot-picture sets height to 100%",
            "frame_fixed_shape.css: .shot-picture sets object-fit to cover",
            "no rule gives the picture its own width and height, inside its box",
        ])

    def test_the_layout(self) -> None:
        """FF-32.12 (ADR 0032): layout.css has the two width rules with the spec's numbers, the three arrangements, the column widths, the 44 px rule and the fixed footer (AC-CN5.4 to 5.6, 5.8)."""
        self.assertEqual(layout_problems(LAYOUT), [])

    def test_the_layout_bad_example(self) -> None:
        """FF-32.12 (ADR 0032): the layout rule fails on its bad example: the wide rule removed, the timeline above the form, no 44 px rule."""
        self.assertEqual(layout_problems(bench.BAD / "layout_one_rule.css"), [
            "the width rules are ['@media (min-width: 760px)'], not ['@media (min-width: 760px)', '@media (min-width: 1280px)']",
            "@media (min-width: 760px): the regions' areas are [['device', 'timeline'], ['device', 'needs']], not [['device', 'needs'], ['device', 'timeline']]",
            "@media (min-width: 1280px): the regions' areas are None, not [['device', 'timeline', 'needs']]",
            "@media (min-width: 1280px): the regions' columns are None",
            "the least height of a control is set as [], not as the touch size under 760 px and the control's height from there",
            "the least height is not given to ['a', 'button', 'input', 'select', 'summary', 'textarea']",
            "the Needs you footer is not fixed to the end of its panel",
        ])


if __name__ == "__main__":
    unittest.main()
