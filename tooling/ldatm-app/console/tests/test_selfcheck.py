"""selfcheck.py's judging (the plan's section 5; AC-CN5.4 to 5.8; ADR 0032), on blocks written by hand.

The self-check is a tool a person runs, not a test: these tests start no browser and no server. They check that the
judge passes the page's three layouts and fails each way a layout can break, the wide rule's loss first.
"""
from __future__ import annotations

import contextlib
import io
import pathlib
import sys
import unittest
from unittest import mock

CONSOLE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CONSOLE))
import limits  # noqa: E402
import selfcheck  # noqa: E402


def block(width: int, needs: tuple, device: tuple, timeline: tuple, **more: object) -> dict:
    """A block as the page writes it; each region is (left, top, width, height)."""
    box = lambda r: dict(zip(("left", "top", "width", "height"), r))  # noqa: E731
    return {"width": width, "height": 900, "scrollWidth": width, "regions": {"needs": box(needs), "device": box(device), "timeline": box(timeline)},
            "order": ["needs", "device", "timeline"], "controls": 12, "low": [], "send": None, "errors": 0, **more}


WIDE = block(1440, needs=(1016, 120, 400, 700), device=(24, 120, 320, 700), timeline=(360, 120, 640, 700))
MIDDLE = block(1024, needs=(352, 120, 648, 300), device=(24, 120, 312, 700), timeline=(352, 436, 648, 400))
NARROW = block(375, needs=(16, 120, 343, 300), device=(16, 436, 343, 500), timeline=(16, 952, 343, 600))
# At 1440 px with the wide rule taken out of the stylesheet, the page keeps the middle layout.
NO_WIDE_RULE = block(1440, needs=(352, 120, 1064, 300), device=(24, 120, 312, 700), timeline=(352, 436, 1064, 400))


class Judge(unittest.TestCase):
    def test_a_page_without_the_wide_rule_fails(self) -> None:
        """AC-CN5.4 (ADR 0032): at 1440 px a page laid out as at 1024 px fails, with each broken rule named."""
        self.assertEqual(selfcheck.judge(1440, NO_WIDE_RULE), [
            "1440 px: the regions are not three columns in the order Device, Run timeline, Needs you",
            f"1440 px: the Needs you column is 1064 px wide, not {limits.NEEDS_COLUMN_MIN_PX} to {limits.NEEDS_COLUMN_MAX_PX}",
        ])

    def test_the_three_layouts_pass(self) -> None:
        """AC-CN5.4 to 5.6 (ADR 0032): the three layouts the spec names pass at their widths."""
        for width, found in ((1440, WIDE), (1024, MIDDLE), (375, NARROW)):
            self.assertEqual(selfcheck.judge(width, found), [], width)

    def test_each_way_a_layout_breaks(self) -> None:
        """AC-CN5.4 to 5.8 (ADR 0032): a narrow device column, the wrong middle layout, a second column, low controls,
        a sideways scroll, the wrong source order, a Send outside the window, script errors and no block each fail."""
        cases = [
            (1440, {**WIDE, "regions": {**WIDE["regions"], "device": {"left": 24, "top": 120, "width": 200, "height": 700}}},
             [f"1440 px: the Device column is 200 px wide, not {limits.DEVICE_COLUMN_MIN_PX} to {limits.DEVICE_COLUMN_MAX_PX}"]),
            (1024, {**MIDDLE, "regions": {**MIDDLE["regions"], "timeline": {"left": 352, "top": 50, "width": 648, "height": 60}}},
             ["1024 px: Needs you is not above the Run timeline on the right"]),
            (1024, WIDE | {"width": 1024, "scrollWidth": 1024}, ["1024 px: Needs you is not above the Run timeline on the right"]),
            (375, MIDDLE | {"width": 375, "scrollWidth": 375}, ["375 px: the regions are not one column in the order Needs you, Device, Run timeline"]),
            (375, NARROW | {"low": ["button.run-button 32"]}, [f"375 px: a control is lower than {limits.CONTROL_MIN_PX} px: button.run-button 32"]),
            (375, NARROW | {"scrollWidth": 500}, ["375 px: the page scrolls sideways, 500 px wide"]),
            (375, NARROW | {"order": ["device", "needs", "timeline"]}, ["375 px: the source order is device, needs, timeline"]),
            (375, NARROW | {"send": {"left": 0, "top": 950, "width": 80, "height": 44, "inside": False}}, ["375 px: the Send button is outside the window"]),
            (375, NARROW | {"errors": 2}, ["375 px: the page had 2 script errors"]),
            (375, NARROW | {"width": 390}, ["375 px: the window was 390 px wide"]),
            (375, None, ["375 px: the page wrote no self-check block"]),
            (375, NARROW | {"regions": {**NARROW["regions"], "device": None}}, ["375 px: the page has no device region"]),
        ]
        for width, found, wanted in cases:
            self.assertEqual(selfcheck.judge(width, found), wanted, wanted)

    def test_the_block_is_read_from_the_dumped_page(self) -> None:
        """The plan's section 5: the block is the text of the page's hidden self-check place, read from Chrome's dump."""
        dumped = '<html><body><main></main><div id="selfcheck" hidden="">{"width":375,"note":"a &lt;b&gt; &amp; c"}</div></body></html>'
        self.assertEqual(selfcheck.block_in(dumped), {"width": 375, "note": "a <b> & c"})
        for page in ('<div id="selfcheck" hidden=""></div>', "<html></html>", '<div id="selfcheck">not json</div>'):
            self.assertIsNone(selfcheck.block_in(page), page)


class Tool(unittest.TestCase):
    def test_no_chrome_found(self) -> None:
        """The plan's section 5: with no Chrome on the machine the tool says so and exits 0, and starts nothing."""
        out = io.StringIO()
        with mock.patch.object(selfcheck, "find_chrome", return_value=None), mock.patch.object(selfcheck, "check") as check, contextlib.redirect_stdout(out):
            self.assertEqual(selfcheck.main([]), 0)
        self.assertEqual(out.getvalue(), "no Chrome found\n")
        check.assert_not_called()

    def test_the_wide_rule_comes_out_whole(self) -> None:
        """AC-CN5.4 (ADR 0032): the broken copy of the stylesheet lacks the wide rule and nothing else."""
        css = (CONSOLE / "static" / "layout.css").read_text(encoding="utf-8")
        broken = selfcheck.without_wide_rule(css)
        self.assertNotIn(f"min-width: {selfcheck.WIDE_PX}px", broken)
        self.assertIn(f"@media (min-width: {selfcheck.MIDDLE_PX}px)", broken)
        self.assertEqual(broken.count("{"), broken.count("}"))
        self.assertEqual(len(css) - len(broken), len(css[css.index(f"@media (min-width: {selfcheck.WIDE_PX}px)"):]) - len(broken[css.index(f"@media (min-width: {selfcheck.WIDE_PX}px)"):]))

    def test_chrome_looks_up_no_name_and_loads_only_the_console(self) -> None:
        """The brief: Chrome gets a profile folder of its own, may resolve no name but 127.0.0.1, and loads the console only."""
        argv = selfcheck.argv_for("chrome", pathlib.Path("/profile"))
        self.assertIn("--user-data-dir=/profile", argv)
        self.assertIn("--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1", argv)
        self.assertIn("--remote-debugging-pipe", argv)
        self.assertNotIn("--remote-debugging-port", " ".join(argv))
        self.assertEqual([part for part in argv if "://" in part], [])
        self.assertEqual(selfcheck.page_url(5555), "http://127.0.0.1:5555/?run=app-ask-open&selfcheck=1")

if __name__ == "__main__":
    unittest.main()
