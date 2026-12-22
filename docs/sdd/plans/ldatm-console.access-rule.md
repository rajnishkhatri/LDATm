---
type: plan
title: 'Access rule: the console'
description: >-
  Approved by the owner on 2026-12-20, by two answers: "Approve the rule" to
  the first draft, and "Confirm all" after the documents it rests on were
  revised. Rows 8 to 14 are not in force until their step is built.
  The access rule for the console: one row for each page
  and each command, with what it may read, what it may write, what it may
  start and who may call it, then the mechanism that holds each row and its
  gap, and what an instruction hidden in untrusted run text could make the
  console do. The console is not an agent and calls no model, so this is a
  table of its own in the pattern of the permission policies. No code for it
  exists.
tags: [sdd, plan, mobile-test-automation, ldatm, console, permissions, access]
---

# Access rule: the console

**Approval: approved by the owner on 2026-12-20,** by two answers. Asked about this rule (item S5 of [the approval sheet](ldatm-console.approval-sheet.md)), the owner answered "Approve the rule": the whole rule, not the rows of C0 and C1 alone. That answer was to the first draft (commit `570e742`). No row of the tables below changed since. The spec the rows point to was revised, so the rule went back to the owner with the sheet's revisions list. Asked "Do you confirm the rest of the console's revisions: R1 to R10, the seven new defaults N1 to N7, and points P3 (rows 8 to 14 of the access rule are approved but not in force until their step is built) and P4 (the retry page's Host check goes with wave 10)?", the owner answered "Confirm all". No code for it exists, so nothing here has been run.

**What is in force when.** By the owner's answer H1, only C0 and C1 are built now. Rows 1 to 7 describe what that build may do. Rows 8 to 14 are approved and are not in force until their step is built. Those steps (C2, C3 and C4) are not approved for building yet.

**Two readings the revision made explicit, inside rows 3 and 4.** The run files now name `navigation-trace.json` and `unreachable-choice.json` (the spec's AC-CN1.6). And from C4 the start and the resume of rows 11 and 12 pass no engine name.

**Scope.** The console of [ADR 0032, Accepted 2026-12-20](../../architecture/adrs/application/mobile-test-automation/0032-add-a-local-console-page-beside-the-run-viewer-under-one-guard.md): the server and the page under `tooling/ldatm-app/console/`, and the functions two form helpers gain for it.

**Why a table of its own.** The console is not an agent. It calls no model and no option of the Claude Agent SDK, so the permission policies of the Author loops and [the stage runner's policy, approved 2026-12-20](ldatm-stage-runner.permission-policy.md) don't cover it, and it changes none of them. The question here is not what a model may do. It is what a browser page, and whoever can reach it, may read, write or start.

**Who the caller is.** "The person" means a browser on this Mac, showing the console's own page, with a person at it. The guard can tell the page from another site. It can't tell the person from a program that runs as them.

## 1. Each page and each command

"Run files" means the files the spec's AC-CN1.6 names. "Nothing" means no file anywhere.

| # | Page or command | Step | May read | May write | May start | Who may call | Held by |
|---|---|---|---|---|---|---|---|
| 1 | `GET /` and `GET /static/…` | C0 | The console's own static files | Nothing | Nothing | A browser on this Mac | The guard's Host and origin rows; a static list made at start |
| 2 | `GET /api/health` | C0 | How ports 8100 and 9100 listen; the firewall's state | Nothing | Two read-only system commands with fixed arguments | A browser on this Mac | The guard; AC-CN0.14 |
| 3 | `GET /api/runs` | C1 | The names of the run folders; each run's run files | Nothing | Nothing | A browser on this Mac | The guard; FF-32.4 |
| 4 | `GET /api/runs/<run>/rows` and `…/stream` | C1 | One run's run files | Nothing | Nothing | A browser on this Mac | The guard; the run id rule; the cap on streams; FF-32.4 |
| 5 | `GET /api/runs/<run>/screen/<name>` | C1 | One saved screen that a row of that run names, inside that run's folder | Nothing | Nothing | A browser on this Mac | The guard; AC-CN0.7 |
| 6 | `GET /api/runs/<run>/device` and `…/live` | C1 | The device's screen stream on this Mac | Nothing. No byte of the stream is saved | A connection to `127.0.0.1` only | A browser on this Mac | The guard; the device-view port; FF-32.16 |
| 7 | The page's own storage | C1 | The browser's local store for this origin | Whether sound and notifications are on; ids of waits already signalled; from C4, the last loop, model and caps typed | A tone; a system notification with no run text | The page | AC-CN1.51 to 1.53; the plan's §3 |
| 8 | `GET /api/runs/<run>/form` | C2 | The open form's request and its form token, through the helper | Nothing | Nothing | A browser on this Mac | The guard; the helper's `form_model` |
| 9 | `POST /api/runs/<run>/answer` for an ask or a review | C2 | As row 8 | **The answer file of that form, by the helper's `accept_submit` and by nothing else** | Nothing. The run goes on when whatever started it resumes it | The person, by a click or a key on Send | The guard's command rows; the form token; the helper's check; exclusive create; FF-32.14 |
| 10 | The same route for an intake approval | C3 | The Glance form's model, with credential key names and no value | **`intake.json` and the approval hash, by the helper's `accept_approval`** | Nothing | The person, by a click on Approve | As row 9; `already_approved`; `field_refused` |
| 11 | `POST /api/runs` (start) | C4 | Nothing of a run | A command's output file in the console's own folder, outside every run folder | **`node dist/src/cli.js run start …`, one process** | The person, by a click on Start | The guard's command rows; the input check; the command id; an argument list; the runner's own lock and gates |
| 12 | `POST /api/runs/<run>/resume` | C4 | Nothing of a run | As row 11 | `… run resume …`, one process | The person | As row 11 |
| 13 | `POST /api/runs/<run>/stop` | C4 | Nothing of a run | Nothing by the console. The runner writes its own stop request | `… run stop …`, one short process | The person, by two clicks | As row 11; AC-CN4.10 |
| 14 | `GET /api/runs/<run>/status` | C4 | `run status`'s one JSON line | Nothing | `… run status …`, one short process | A browser on this Mac | The guard |

**What no row allows.** Reading a `.env` file, a `secrets` folder, the runner's checkpoint, or any file outside the runs root and the console's own folders. Writing, moving, renaming or deleting anything in a run folder by the console's own code. Sending anything to the device. Starting any command but rows 2 and 11 to 14 name. Calling a model. Connecting to any address but `127.0.0.1`. Setting or showing a secret's value.

## 2. What holds each rule, and its gap

| # | Rule | Mechanism | What it guarantees | Gap |
|---|---|---|---|---|
| 1 | Only this Mac can reach the console | The socket is bound to `127.0.0.1` | No other machine can connect | A program on this Mac can |
| 2 | A web page on another site can't read the console | The Host name check; the origin check; no cross-origin header; a same-origin resource rule | A site that points its own name at this Mac is refused, and a cross-site request is refused | Rests on the browser sending `Host`, `Origin` and `Sec-Fetch-Site` honestly, which browsers do |
| 3 | A web page on another site can't send a command | Rule 2, and a session token in a header, and a JSON content type | A cross-site form post can carry neither the header nor that content type without the browser first asking, and the console refuses the asking request | A program running as the person can fetch the page and read the token |
| 4 | Text from a run can't act | The page has no code path that sets HTML; the content policy allows only the console's own scripts and no inline script | Markup in model text, screen text or test prose is shown as text | A flaw in the browser itself |
| 5 | Nothing leaves this Mac | The content policy's `connect-src`, `img-src` and `default-src`; no outside address in any static file; the server connects to loopback only | The page can't fetch from or post to another host | A system notification's text goes to the operating system. It holds the run's id and the kind of wait only |
| 6 | An answer is what the person sent, checked once | The helper's token check, submit check and exclusive create, in one function both pages call | A second answer is refused. An answer the helper would refuse is never stored | The helper's own page still lacks a Host check (sheet X2) |
| 7 | The console can't start an arbitrary command | Four fixed commands; an argument list; no shell; every value an argument, never part of a command string | A value typed on the page can't become a command | The runner then acts on the test's words, as it does for a start typed in a terminal |
| 8 | A start is the person's | The guard's command rows; no start on a timer or on an arriving row | A row from a run can't start a run | As rule 3 |
| 9 | The run's own gates still hold | The console calls the runner, and the runner calls the stage contract | A start through the console meets the same intake approval, entry checks and caps as any start | None added |
| 10 | No secret's value passes through | `field_refused` for a field the form model didn't offer; no password box; the form model holds key names only | The console has nothing secret to leak | A person can still type a secret into the test's words. The intake form has that gap today |

## 3. What an instruction hidden in untrusted text could make the console do

The console reads no instruction. It has no model, so text can't steer it. The question is what such text could make the page or the person do.

| Untrusted text | Where it lands | What it can do | What stops more |
|---|---|---|---|
| Model text and thinking | A bubble in the timeline | Be read by the person | Rule 4. It can't become a link, a button or a script |
| Screen text and element names | A step's detail, a marker's text equal, a form's choices | Be read. A choice's label is the helper's own wording around the element's name | The same. The choice's value comes from the form model, not from the label |
| The test's words | The intake approval form | Be read, and edited by the person | The same |
| A form's address in a state file | The "Open the form" link | Open a page on this Mac in a new tab | Only `http://127.0.0.1` and `http://localhost` addresses become a link (AC-CN1.37) |
| A run folder's name | The run list, an address in the page | Be shown | The run id rule. A name outside it is never listed as a link |
| A crafted run folder | Every panel | Show false rows for that run | Nothing. The console draws what the folder says, as the viewer does. The stage contract, not the console, judges a folder |

**The person is the one path left.** Text can ask the person to approve, to answer a certain way or to start a run. That is so for today's forms too. The console adds one thing against it: an answer's form always shows the agent's own words in a block labelled as the agent's, apart from the page's own instructions.

## 4. What has and hasn't been verified

- **Read, not run:** the helpers' present guards (the spec's §3.3), the viewer's guard, the forms' token and exclusive-create code, and the installed driver's port settings (the spec's §3.1).
- **Not verified at all:** every row of §1 and §2. No code exists. Each row names the criterion or the fitness function that will hold it, and each of those is a test with a bad example in the task list.
- **Not verifiable by the build:** rule 2's dependence on the browser's own headers; the page in Cursor's browser; a real notification's text on a locked screen.

## 5. What the owner approved

Item S5 of [the approval sheet](ldatm-console.approval-sheet.md), approved on 2026-12-20: the table of §1 as the whole of what the console may do, with these three points called out. None of the three is in force until its step is built.

1. From C2, a browser page on this Mac can bind a test's intent and approve a result, where today only a helper's own page can.
2. From C3, the same page can approve an intake.
3. From C4, the same page can start a run that calls a model and spends money, where today a person types a command.
