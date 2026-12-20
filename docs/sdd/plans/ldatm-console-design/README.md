# LDATm console design: mockups and design sheet

**Date:** 2026-12-20. **Answers:** [ldatm-console-design.handoff.md](../ldatm-console-design.handoff.md).
**Live canvas:** [LDATm console design](https://claude.ai/artifact/PHizoLC7fp5D169yFUDipR) (private to the owner until shared).

The canvas holds 39 boards. `boards/` has a PNG of each, drawn from the same source. The owner reviews the canvas or the PNGs; the generator in `gen/` rebuilds both.

## Try it live

The throwaway prototype plays the sample run with this look, so the design can be clicked through:

- Start the `ldatm-console-prototype` preview (or `python3 -I -B tooling/ldatm-app/prototype/console/console_prototype.py`), then open `http://localhost:54713/v2`. `/` is still the first prototype.
- The striped bar at the top holds review controls that are not part of the design: theme, model text (word by word or whole turns), and how the next run ends (PASS, refused, turn cap, API usage limit, SDK error).
- Not in the live page: the run menu, a failed replay step, a refused tool call, and the Android and iPad shapes. Those are on the canvas only.

## What is where

| Board group | PNGs in `boards/` |
|---|---|
| Screens, states 1 to 7 (wide, medium, narrow, dark) | `Main` (the ask, wide), `ask-*`, `empty-*`, `running-*`, `live-wide`, `intake-*`, `review-*`, `pass-*` |
| 8 · Endings and small states | `end-refused`, `end-failed`, `end-infra`, `end-crashed`, `end-stopped`, `small-states` |
| 9 · Saved screenshot view; 11 · model text | `device-view`, `device-narrow`, `model-text` |
| 10 · Choosing a run | `runs-wide`, `runs-medium`, `runs-narrow` |
| Design sheet | `sheet-colour`, `sheet-css`, `sheet-scales`, `sheet-controls(-dark)`, `sheet-status(-dark)` |
| Notes for the owner | `notes-interaction`, `notes-changes` (the change list), `notes-proposals` (proposals and open questions) |

## The generator

Plain Python 3 with no packages, plus a local Chrome or Chromium for measuring and the PNGs. Nothing loads from the network.

| File | Holds |
|---|---|
| `gen/kit.py` | Colour roles (light and dark), scales, icons, buttons, segmented controls, the contrast maths |
| `gen/screens.py` | The made-up Notes app's wireframes and the markers, placed by percentage |
| `gen/console.py` | The console's regions, timeline rows, forms and the sample run |
| `gen/frames.py` | The console states at wide, medium and narrow |
| `gen/sheets.py` | The design sheet, device view, run menu, endings, notes |
| `gen/build.py` | Writes the canvas files, measures each board's height, exports PNGs, writes `canvas.json` |

Rebuild everything:

```bash
python3 gen/build.py all --canvas --shots
```

- The canvas files go to `$LDATM_DESIGN_OUT` (default: a `ldatm-console-design` folder in the system temp folder), under `project/`. Upload those to the canvas to update it.
- `--shots` rewrites the PNGs in `boards/`. Set `CHROME` if Chrome isn't in a usual place.
- Pass a comma-separated list of board files instead of `all` to rebuild only those.
- The one `OVERFLOW` line it prints, for `runs-narrow`, is expected: the run menu covers the page behind it.

To change a colour, edit `ROLES` in `gen/kit.py`. The colour sheet's contrast ratios are computed from those values, so they stay true.
