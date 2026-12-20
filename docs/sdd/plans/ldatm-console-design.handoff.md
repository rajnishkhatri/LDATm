# Handoff — visual and interaction design for the LDATm console

**Date:** 2026-12-20. **For:** a design agent with no access to the LDATm repository. Everything you need is in this file, plus two attachments the owner adds:

- `console.html`: the throwaway prototype page. It is one file, with no library and no build step.
- The 25 screenshots of the prototype in the folder `ldatm-console-design-screens/`, listed in section 10.

**You hand back:** static mockups and a design sheet. Don't write production code.

## 1. What the console is

LDATm is a pipeline that writes and runs automated tests for mobile apps on a Mac. One run has five stages, always in this order:

| Stage | What it does | Calls a model? |
|---|---|---|
| Intake | A person approves the test, the app and the device | No |
| Resolve | Works out a route through the app when the test needs one. Often skipped | No |
| Author | An AI agent drives a live iOS simulator or Android emulator through Appium, step by step, and writes a replay script | Yes |
| Replay | Runs that script again with no model, step by step, pass or fail | No |
| Report | Gives the verdict, and a person reviews it | No |

A run sometimes stops and waits for a person. Today there are three kinds of wait:
- approve the run at intake;
- answer the agent's question during authoring, for example "Which of these two 'Photo' rows?";
- review the result at the end.

A run can wait for minutes or for hours.

The **console** is one local web page where a person watches a run and answers it. It is built around the phone: the screen the run is on, with the run's steps beside it. It runs on the person's own Mac, sends nothing to the internet, and has a single user.

## 2. What you're asked to do

The prototype proved the experience, and the owner approved its **layout** on 2026-12-19. It still looks like hand-made throwaway code. Your job is to **finalize the design system and polish the UI:**
- style;
- the colour scheme, light and dark;
- typography;
- spacing;
- components and their states;
- interaction and motion;
- polish to the layout within the approved structure (section 3).

You also design four things the prototype left open (section 6).

**The owner decides from your mockups.** List every change you make to the prototype, each with its reason, so the owner can accept or reject it line by line.

## 3. The approved layout: keep its structure

```
┌ Top bar: run name · connection · stop · start ───────────────────────────────┐
├ Stage strip: Intake │ Resolve │ Author │ Replay │ Report ────────────────────┤
├ Running now: one line. Amber when the run waits for a person ────────────────┤
│ Device              │ Run timeline                  │ Needs you              │
│ iOS / Android       │ model turns, device steps,    │ the one form that is   │
│ Live / What the     │ pauses, your answers,         │ waiting, or "nothing   │
│ agent saw           │ replay steps, the verdict     │ needs you"             │
└──────────────────────────────────────────────────────────────────────────────┘
```

| Region | What it shows | How it behaves |
|---|---|---|
| Top bar | The run's name (run id, device, app), the connection state (Live, Reconnecting, No signal), Stop run, and Start | Stop shows only while a run is going |
| Stage strip | The five stages. Each is in one of five states: waiting, running, needs you, done or skipped | A finished stage shows one fact, such as "6 of 6 steps passed". A skipped stage gives its reason |
| Running now | One line saying what the run is doing, for example "Author: tap 'New note'" | Blue with a pulse while it runs. **Amber** when the run waits for a person: it names the step and has a "Go to the form" button. Green when it ends in a PASS |
| Device | The phone's screen, in two modes. **Live** is the real screen, view only. **What the agent saw** is the saved screenshot of a step, with the element the agent used marked | An iOS and Android switch. The frame takes its shape from the picture, so a tablet or an Android phone fits with no change. A click on a step in the timeline shows that step's screen |
| Run timeline | The run as a conversation. The model is on the left, with its thinking folded away. The person's answers are on the right. Device steps, replay steps, wait rows and the verdict sit between them | It follows the run as it goes. It stops following when the person scrolls up, and offers "Jump to latest" |
| Needs you | The one human step that is waiting, as a form. When nothing waits: "Nothing needs you right now" | The send button stays in view however long the form is. Below the form is a list of the person's earlier steps in this run. The tab title gets a "● Needs you" mark |

| Window | Arrangement (keep it) |
|---|---|
| Wide, 1280 px or more | Three columns: device about 260 to 320 px, timeline flexible, needs you about 320 to 400 px |
| Medium, 760 to 1279 px | The device on the left. On the right, the form above the timeline |
| Narrow, under 760 px | One column: the form first, then the device, then the timeline. Touch targets are at least 44 px |

**In scope:** spacing, proportions, grouping, alignment, headers, density, what scrolls and what stays put, empty states, and how each region looks in every state.

**Out of scope:** adding a fourth region, dropping a region, or changing the column order and the breakpoint arrangement. If you think one of these is needed, add it to your list as a **proposal** with its reason. Don't put it into the main mockups.

## 4. Rules that bind the design

| Rule | What it means for you |
|---|---|
| Local only, sends nothing out | No web fonts, icon CDNs, analytics or remote images. Use system fonts, or a font with an open licence that ships with the page. Draw icons as inline SVG under an open licence, or don't use them |
| Lean: open source and free first | Assume plain HTML and CSS with no framework. Your design must be easy to build by hand: CSS custom properties, not a component library's theme |
| Every form factor | Desktop, tablet and phone widths, as in section 3 |
| Streaming comes first | The page updates live. The design must stay calm while rows arrive several times a second: nothing jumps, and nothing steals focus without a reason |
| Both platforms | iOS simulators and Android emulators get the **same** panel. Nothing in the design may assume one phone's shape or one platform's chrome |
| No cost graph | The owner declined a cost graph on 2026-12-14. Draw no cost charts. If you think one cost figure per run belongs somewhere, list it as a proposal |
| Live is view only | Never draw a Live view that takes taps. A tap during a run would change the screen under the agent |
| The saved screenshots are the record | "What the agent saw" is the evidence. Its markers must be exact and easy to read, and never hide the element they point at |
| Plain words | The copy is short and plain, with no jargon. You may tighten it, but keep it plain. The words the owner knows: "Needs you", "Running now", "What the agent saw", "Jump to latest" |
| Light and dark | Both themes, following the system setting |
| Reduced motion | Every animation has a still version under `prefers-reduced-motion` |

## 5. Today's prototype: the starting point

### 5.1 Colour roles today

The values below are the prototype's. Keep the **roles** and redesign the **values**.

| Role | Light | Dark | Used for |
|---|---|---|---|
| bg | `#f5f4f0` | `#141413` | The page |
| panel | `#ffffff` | `#1e1e1c` | Panels, buttons |
| ink | `#1d1c1a` | `#eceae5` | Text |
| muted | `#67645e` | `#a29f98` | Secondary text |
| line | `#e2dfd8` | `#34332f` | Borders |
| soft | `#f0eee9` | `#272623` | Model bubbles, chips |
| run, run-bg | `#2257c5`, `#e7edfb` | `#93b3ff`, `#1b2640` | Running, the primary button, the selected item, focus |
| ask, ask-bg, ask-line | `#8a5200`, `#fff1cf`, `#e9c877` | `#ffc968`, `#382a0e`, `#6b5320` | **Needs you** (amber) |
| ok, ok-bg | `#1b7443`, `#e2f3e9` | `#7dd4a2`, `#14301f` | Done, pass |
| stop | `#b3261e` | `#ff8a80` | Stop, errors |
| person, person-ink | `#2f3440`, `#ffffff` | `#d9dce4`, `#1d1c1a` | The person's answer bubbles |
| marker | `#d9480f` | the same | Numbered markers and the outline on the element the agent used |

**Known problems to solve:**
- Amber means "needs you" and the marker is orange. The two sit close together, but they mean different things.
- `run` blue is used for running, the primary button, the selected item and focus all at once.
- The status colours aren't checked for contrast, or for colour-blind users.
- A state is shown only by colour in places, such as the stage chips.

### 5.2 Type and shape today

- **Type:** a system-ui stack at 15 px with line height 1.45. Headings are 14 px bold for panel headers and 17 px for form titles. Meta text is 11.5 to 13 px. There is no defined scale.
- **Shape:** radii of 8 to 12 px, 1 px borders, almost no elevation. Buttons are 40 px tall, and 44 px on narrow screens.
- **The phone frame:** a dark bezel 7 px wide with a 30 px radius, around an image or a drawn screen.

### 5.3 Components the prototype has

All of these need a designed version:
- top bar: brand, a "prototype" chip, the run title, a "Model text word by word" switch, the connection dot and words, Stop (danger), Start (primary);
- a stage chip in five states;
- the Running now line in four states: idle, running, waiting, done;
- a panel shell with a header and segmented controls (iOS / Android; Live / What the agent saw);
- the phone frame, with its empty states: "Nothing seen yet", "No live screen" with the reason, and "Android: not connected";
- the timeline:
  - a separator row ("Author started", "Resolve skipped · no route to work out");
  - a model bubble, with "Thinking" folded and, while it streams, a caret and "writing…";
  - a device step row: a verb tag (observe, act), the detail, and the result on the right, such as "settled in 0.4 s";
  - a selected step row;
  - a file row ("Replay script written · 6 steps. It runs with no model.");
  - a replay step row ("3/6 · Tap 'Add attachment' · pass");
  - a wait row ("Paused. Waiting for you: Which 'Photo' row? · waiting 2:14", which later reads "answered after 2:31");
  - a person bubble ("Row 1.", or an answer in the person's own words);
  - the verdict block, PASS or stopped;
  - the floating "Jump to latest" button;
- the Needs you forms:
  - **Intake approval:** the test in the person's words (an editable textarea); facts for App, Device and Run policy; notes such as "From earlier runs: …"; an "Approve and start" button.
  - **Ask:** the question; a hint note; a small phone frame showing the screen with **numbered markers**; numbered choice rows that match the markers; "Or say it in your own words" (free text); "Send answer". A free-text answer the code can't read gets asked again.
  - **Review:** "Review the result: PASS", a list of facts, then a choice between "Approve the result" and "Send it back". "Send it back" opens a "Why?" textarea. Then "Send decision".
  - **Form errors:** inline, for example "Pick a row, or say which one in your own words." A failed send reads "Not sent: …".
  - **Your earlier steps in this run:** a quiet list under the form.

### 5.4 Interaction today

Keep these behaviours. You may refine how they look and feel.

- **Clicking a step:** a click on a device step or replay step selects it and shows its screen under "What the agent saw". The panel shows the screen from before the act, with the element marked, and a caption such as "Before: tap 'New note'".
- **Following new steps:** while the person hasn't picked a step, the device panel follows the newest step.
- **When a wait opens:** the stage chip, the Running now line and the Needs you panel all turn amber. The panel's header reads "Needs you now", and the tab title gets "● Needs you". The device shows the screen the question is about.
- **Model text:** it appears either word by word, with a caret, or as whole turns ("writing…" until the turn is done). This is a switch in the prototype because the owner hasn't decided. **Design both, so the owner can pick by eye.**
- **Reload and reconnect:** a reload, or a stream that reconnects, rebuilds the same view with nothing shown twice. The connection indicator shows Live, Reconnecting or No signal.
- **Second answers:** a second answer to the same wait is refused.

### 5.5 The sample run, to use in the mockups

Use this made-up run. **Don't use real app names or screenshots of real apps.**

- **App:** "Notes", a made-up demo app.
- **Device:** iPhone simulator, iOS.
- **Test:** "Add a note titled Groceries with a photo from the library. Save it, and check it is first in the list."

The run, in order:
1. **Intake:** approval waits for the person, and they approve.
2. **Resolve:** skipped, with the reason "no route to work out for this test".
3. **Author:**
   - The model says: "I'm starting on the notes list. First I'll open a new note." Its thinking is folded and runs to a few sentences.
   - Steps: observe "read the screen" (Notes list: 3 rows, 1 button) → act "tap 'New note'" → act "type 'Groceries' into Title" → act "tap 'Add attachment'" → observe (4 rows; two share the label "Photo").
   - The model says: "Two rows have the same label… I'll ask before I tap."
   - **The ask:** "Two rows are labelled 'Photo'. Which one does the test mean?" The hint reads "The test says: a photo from the library." There are two markers on a bottom sheet, and two choices.
   - The person answers "Row 1". The model says it will remember that for this app.
   - Then: act "tap 'Photo' (row 1)" → act "tap 'Save'" → observe ("'Groceries' is the first row").
   - A file row: "Replay script written, 6 steps."
   - The stage ends with: 4 model turns, 8 device steps, 1 question to you.
4. **Replay:** 6 of 6 steps pass, with no model used.
5. **Report:** the review waits for the person: PASS, with the facts "6 of 6 replay steps passed", "You chose row 1 for 'Photo'; it is kept as a locked answer", and "No step needed a second try". The person approves, and the run ends: PASS.

The app's screens in the sample, which you draw as simple, neutral wireframes:
- Notes list;
- New note editor, empty and then titled;
- the "Add attachment" bottom sheet, with Photo, Photo, File and Sketch;
- the editor with a "1 photo" chip;
- the list with "Groceries" first.

## 6. New things to design: the prototype left these open

### 6.1 Failure and stop states

A run can end in other ways than a PASS, and each ending has a named reason. The console must show which kind of ending it was, and say the reason in plain words. Design how each one appears in the stage strip, the Running now line, the timeline (as a final block, like the verdict) and Needs you.

| Kind | Example reasons, with the plain words to show | Tone |
|---|---|---|
| Refused before it started: no model call was made | The approval gate refused; an entry check failed | Neutral: nothing was spent, so fix it and start again |
| Finished, but failed | Turn cap reached; cost limit reached; time limit reached; no progress; the device was lost; ended without finishing the script; you stopped it; you sent the review back | A clear failure, with the reason and the stage it happened in |
| Stopped by infrastructure | The API's usage limit; an API sign-in error | Not the test's fault. Say that no further runs should start until it's fixed |
| Runner fault | An SDK error; a process failed to start; the model refused | A crash: show the stage it happened in, plus "see the log" |
| Stopped by the person | Stop run | Neutral |

The prototype has only one ending besides PASS: "Run stopped" (screenshot 08). That screenshot also shows a gap. When the run stops, the Author stage it stopped in goes back to "waiting", so the strip no longer shows where the run ended. Your design should show the stage where a run ended, and how it ended.

Also design these smaller states:
- **A refused tool call:** the agent tried something the rules don't allow, and the run goes on. It appears as a step row with a refusal.
- **A failed replay step:** "4/6 · Tap 'Photo' · fail", with that step's screen.
- **A stage that crashed** in the stage strip.
- **The connection:** reconnecting, and no signal.
- **A send that failed:** "Not sent: the console's server didn't answer."
- **A free-text answer that couldn't be read,** and is asked again.

### 6.2 The real screenshot view

In the real console, "What the agent saw" is the **saved screenshot** of a step, not a drawn box. Design:

- **Markers placed by percentage** of the picture: a box or outline on the element, and a number for an ask. They must stay readable on any screenshot, light or dark, busy or plain, without hiding the element.
- **Before and after** for an act: the screen before the tap with the target marked, and the screen after. How does the person switch between them?
- **Shapes:** the frame takes its shape from the picture. Show a tall iPhone (1178 × 2556), an Android phone of another ratio, and an iPad in portrait.
- **Captions:** what the step was, its result, and how long the screen took to settle.
- **The "Live" mode beside it:** how a person tells live from saved at a glance. Mark Live as "view only".
- **The small copy** of the screenshot inside the Ask form.

### 6.3 Choosing among several runs

Today the page shows one run. The real console needs a way to see the runs and pick one. Each run shows:
- its run id;
- the app;
- the platform and device;
- the current stage and status;
- when it started;
- whether it **needs you**.

Runs that need a person must stand out, and the list sorts them first. Fit this inside the approved layout: for example, a menu or drawer opened from the run name in the top bar. It must not add a fourth column. Show it at all three widths.

### 6.4 Keyboard use and screen readers

Give a short spec, with annotated frames where they help:
- **Focus order** through the regions, and where focus goes when a wait opens. Don't steal focus while the person is typing.
- **Keyboard shortcuts**, if any. Keep them few, and say which.
- **What a screen reader announces:** a new wait, the run ending, a connection lost. Say how often, so fast streaming doesn't flood it.
- **Labels:** for the stage chips with their states, the markers (each with a text equivalent such as "Marker 1: upper Photo row"), the segmented controls, and the timeline rows.
- **Contrast:** WCAG 2.2 AA for text and the controls' parts, in both themes.
- **State is never shown by colour alone:** add an icon, a word or a shape.

## 7. What not to decide

These choices are open, and they belong to the owner. Leave them alone, or list them as questions:
- the framework or library, and whether a UI kit is used;
- where the console's server lives, and how the page talks to it;
- whether the model's text streams word by word or arrives as whole turns (you design both);
- notifications outside the page (a sound, a system notification). You may design the in-page side;
- touch on the Live view (it stays view only);
- opening the console from another device (parked);
- starting a new run from the page, and intake as a chat (deferred).

## 8. What to hand back

1. **Mockups:** static frames as PNG or PDF, plus the source file in whatever tool you use. The minimum set:

   | # | State | Wide | Medium | Narrow | Dark |
   |---|---|---|---|---|---|
   | 1 | No run yet (every empty state) | ✓ | | ✓ | |
   | 2 | Author running, the model writing, a step selected, What the agent saw | ✓ | ✓ | ✓ | ✓ |
   | 3 | Same as 2, but Live | ✓ | | | |
   | 4 | Needs you: intake approval | ✓ | | ✓ | |
   | 5 | Needs you: the ask, with markers and choices, plus its form error | ✓ | ✓ | ✓ | ✓ |
   | 6 | Needs you: review, with "Send it back" open | ✓ | | ✓ | |
   | 7 | Run finished: PASS | ✓ | | | ✓ |
   | 8 | Each failure kind in section 6.1 (wide frames; you may group the small states on one sheet) | ✓ | | | |
   | 9 | The real screenshot view: before and after, three device shapes | ✓ | | ✓ | |
   | 10 | The run list, with one run that needs you | ✓ | ✓ | ✓ | |
   | 11 | Model text: word by word and whole turns, side by side | ✓ | | | |

2. **A design sheet:**
   - colour tokens by role, with light and dark values and the contrast ratio of each text or background pair;
   - a type scale;
   - spacing, radius and elevation scales;
   - motion: durations, easing, and the reduced-motion version;
   - every component in section 5.3 and section 6 in all its states (default, hover, focus, pressed, disabled, selected, error).

   Write the tokens as a CSS custom-property list, so they can be pasted into a plain stylesheet.
3. **Interaction notes:** scrolling and following, clicking a step, what happens when a wait opens, focus, and announcements. Use a short list per behaviour.
4. **A change list:** every change from the prototype, each with its reason, so the owner can accept or reject it line by line. Proposals that go beyond section 3 (a new region, a changed arrangement, a cost figure) go in a separate "Proposals" part.
5. **Open questions:** anything you had to assume.

## 9. How the owner will check it

- The structure in section 3 is unchanged in the main mockups, at all three widths.
- A person can tell in under two seconds, from across the room, whether the run **needs them**.
- Amber ("needs you"), the marker colour, errors and "running" never look alike. None of them relies on colour alone.
- Every text pair passes WCAG 2.2 AA in both themes, and the design sheet shows the ratios.
- The same Device panel works for iOS, Android and a tablet, with no platform-specific chrome.
- Nothing loads from the network.
- The failure states say what happened and what to do next, in plain words.
- The design can be built with plain HTML and CSS by one person, with no framework.

## 10. The screenshots

These were taken from the prototype on 2026-12-20 while it played the sample run in section 5.5. Widths: wide is 1440 px, medium 1024 px, narrow 375 px (the whole page, top to bottom). Every screen is "light" unless its name says "dark". The Live panel was switched off, so no real device screen appears.

| File | State |
|---|---|
| `01-no-run-wide-light.png`, `01-no-run-narrow-light.png` | No run yet: every empty state |
| `02-intake-approval-{wide,medium,narrow}-light.png` | Needs you: intake approval |
| `03-ask-{wide,medium,narrow}-light.png`, `03-ask-wide-dark.png` | Needs you: the ask, with numbered markers on the device and in the form |
| `03-ask-form-error-wide-light.png`, `03-ask-form-error-narrow-dark.png` | The ask sent with nothing picked: the inline error |
| `04-author-running-{wide,medium}-light.png`, `04-author-running-wide-dark.png` | Author running just after the answer: the "Running now" line in blue, a step selected, and the "After" screen |
| `05-review-{wide,medium,narrow}-light.png` | Needs you: the end review |
| `05-review-narrow-full-page-thinking-open-light.png` | The whole narrow page at the review, with every model "Thinking" opened |
| `05-review-send-back-error-wide-light.png` | "Send it back" chosen with no reason given: the reason box opens and shows its error |
| `06-device-live-off-wide-light.png` | The Device panel in Live with no live screen |
| `06-device-android-live-wide-dark.png` | The Device panel on Android in Live: "No Android emulator is connected" |
| `07-finished-pass-{wide,narrow}-light.png`, `07-finished-pass-wide-dark.png` | Run finished: PASS |
| `08-run-stopped-wide-light.png` | A second run, stopped by the person while the ask waited |

**Not shown in the screenshots:**
- A model turn while it streams, word by word or as a whole turn (section 5.4). Read it in `console.html`, in `turn_started` and `turn_delta`.
- The real live simulator. In the prototype it is an `<img>` of the device's picture stream, 1178 × 2556 on the iPhone simulator.
- Every state in section 6, which you design new.
