---
type: architecture
title: ADR 0019 — Use a deterministic local vision stack for hybrid locator+vision replay
description: 'Owner-directed (2026-11-14) Proposed record of the deterministic local vision stack for the hybrid locator+vision shape: numpy+Pillow for pixel settle, opencv-python-headless for template matching, rapidocr+onnxruntime (CPU, pinned) for local OCR, custom glue only. No GPU/PyTorch, no model on the replay path. Builds nothing until ADR 0018 gate 2 and E3/E5/E6 pass.'
tags: [architecture, mobile-test-automation, adr, vision, deterministic-replay, ocr, opencv]
---

# ADR 0019. Use a deterministic local vision stack for hybrid locator+vision replay

## Status

**Proposed — 2026-11-14. Owner-directed, not yet accepted. Builds nothing.**

- Records the owner's 2026-11-14 choice of vision libraries for the hybrid
  (locator + vision) shape assessed under [ADR 0018](0018-gate-the-proposed-reset-on-a-measured-spike.md).
- This is the separate pixel-locator ADR ADR 0018 §3 requires. It takes effect
  only if: ADR 0018 gate 2 chooses shape B (or B plus pixel locators), E3 finds
  >5% blind controls with identifiers refused, and E5/E6 pass. Until then the
  stack below is a recorded preference, not a build instruction.
- Supersedes nothing. If ADR 0018 is rejected or lapses, this ADR is marked
  not pursued with it.

## Context

Hybrid replay needs three local, model-free vision jobs on the replay path:

1. **Pixel settle** — prove the screen stopped moving before a tap/assert.
2. **Scoped OCR** — read exact text inside a region of an element the UI tree
   already found, where the tree has no text node.
3. **Scoped icon match** — find a non-text icon inside that same region.

All three must give the same answer for the same screenshot on every host,
with no model call, or replay stops being deterministic (ADR 0018 conditions
6–8, 10–11). The libraries must run on CPU on macOS (iOS Simulator) and Linux
CI (Android Emulator), with permissive licences.

## Decision

**We will build the vision layer from these pinned libraries, custom glue
only:**

| Job | Library | Why |
|---|---|---|
| Pixel settle, frame diff, crops | `numpy` + `Pillow` (~20 MB) | Frame subtraction and ROI crops need no CV library. Smallest surface. |
| Icon template matching | `opencv-python-headless` (`cv2.matchTemplate`, `TM_CCOEFF_NORMED`) | Deterministic correlation; headless wheel, no GUI deps. |
| Local OCR | `rapidocr` + `onnxruntime`, CPU provider | Apache-2.0; ONNX CPU inference is bit-identical across macOS/Linux for the same input; ~95 MB total wheels. |

**Pinned, not floating:** exact versions of all five packages, the RapidOCR
model files, and the `onnxruntime` CPU execution provider (thread count
fixed) are recorded in the lockfile and in every run report. One OCR engine
only — no Apple Vision / Tesseract fallback path (ADR 0018 amendment 10).

**Custom code is glue only (~500 LoC):** anchor-ROI cropper (points→pixels
via device scale), 3-gate settle loop, uniqueness/amber guard, environment
pin checker, authoring probe. We do **not** build: device drivers, an OCR
engine, template-matching math, gesture injection, or any model client on
the replay path.

**Explicitly excluded:** GPU providers, PyTorch, cloud vision APIs, and any
LLM/VLM import in replay modules (enforced by ADR 0018 fitness function F1
plus a network block on the replay job).

## Guardrails (from ADR 0018 §4 and the adversarial review)

- Search is always scoped inside a located element's region and must be
  unique in the whole viewport. Never whole-screen.
- Image matching is for non-text icons only, and never asserts text or
  amounts (a `$1,250.00`/`$1,260.00` pair scores ~0.95 similarity — review R2).
  Text and money assertions use tree text or exact OCR string match.
- A match on a weaker tier than authored is amber, not pass (condition 6).
- Pixel steps are simulator-only; every other step must run on structural
  locators against a device hub (condition 2).
- Screens that block screenshots (Android `FLAG_SECURE`) degrade to
  tree-only settle; prevalence on this app is unmeasured (review R7).

## Alternatives considered

| Option | Why not |
|---|---|
| `@appium/images-plugin` + `appium-ocr-plugin` | Whole-screen search (no anchor crop → duplicate-icon false matches), Tesseract.js/OpenCV.js WASM speed, no settle gate. Fine for an E6 throwaway probe; not the replay contract. |
| Airtest + Poco (NetEase) | Proven tree+image engine, but replaces Appium drivers (breaks Perfecto reachability) and pins legacy `numpy<2.0` / `opencv<=4.6`. |
| Apple Vision OCR on macOS | Second OCR engine; Linux CI would differ. Violates the one-engine rule. |
| Cloud/VLM grounding at replay | A model on every run: cost plus run-to-run variance. Rejected in ADR 0018. |

## Consequences

- **Positive:** ~115 MB of pinned CPU wheels; $0 model cost per replay;
  identical OCR/template output across laptop and CI; Appium stays the only
  driver, so a real-device hub stays reachable for structural steps.
- **Negative:** pixel steps inherit host sensitivity (font scale, dark mode,
  runtime image) — contained by the environment pin and by E6's second-host /
  second-runtime pass bar. OCR on a cropped region costs ~30–180 ms, only on
  blind steps.
- **Unmeasured until the spike:** whether this stack clears E6 (every
  held-out target found on both hosts/runtimes, zero look-alike matches).
  Failure of E6 retires the OCR/icon tiers; the settle tier
  (`numpy`+`Pillow`) does not depend on E5/E6 and stands alone.

## Compliance

- Lockfile pins all five packages + OCR model hashes; run reports record them.
- Replay job: no model-client imports (F1) and outbound network blocked.
- E6 results file names engine, algorithm, versions, and the calibrated
  threshold before any pixel locator is committed.

## Notes

- **Author:** owner direction 2026-11-14, recorded by coding agent.
- **Gate:** acceptance follows ADR 0018 gate 2; see Status.
- **Evidence:** library/licence checks 2026-11-14 (`rapidocr` 3.10.0
  Apache-2.0, ONNX Runtime CPU recommended by upstream; `@appium/images-plugin`
  4.1.1 Appium-3 peer). Driver-choice matrix (Appium combined vs specialized
  per-platform) is recorded separately in
  [ADR 0020](0020-use-appium-3-behind-a-narrow-device-driver-port.md).
