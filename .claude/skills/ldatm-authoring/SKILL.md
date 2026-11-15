---
name: ldatm-authoring
type: skill
description: >-
  Capability-rehearsal authoring skill. It falls with the LDATm MVP
  capability rehearsal and is not the programme's authoring arm. Promoting
  it later is a separate decision. Use when a coding agent must author one
  test from manual prose against a live Appium session into one flat
  throwaway script.
---

# Capability-rehearsal authoring

This is the capability-rehearsal authoring skill. It falls with the LDATm MVP capability rehearsal and is not the programme's authoring arm. Promoting it later is a separate decision.

Use this skill to author one test from manual prose against a live Appium session, and to emit one flat throwaway script that replays that test with no model call.

## Where the script goes

Write the throwaway script in the subjects workspace (`~/Documents/LDATm-subjects/`), outside this repository. This repository gets skill prose only. Leave the manual test, the session endpoint, and the script out of this repository.

## What the session supplies

The session supplies both inputs at the start. Copy neither of them into this skill.

1. The path of the one manual-prose test to author.
2. The endpoint of the live Appium session to drive.

Author that test. Keep the same test for the whole session.

## Procedure

1. Read the one manual-prose test from the path given at session start.
2. Drive the live Appium session at the endpoint given at session start. Use the session to locate each control while authoring.
3. For each step, choose the highest locator-ladder rung that locates the control. Try the rungs in order and stop at the first that locates it: id, then text, then structural, then offset+under-tap.
4. Record the authored rung on that step.
5. Emit one flat throwaway script. The script replays the steps in order, uses the locator recorded for each step, and makes no model call.

A rung locates the control when the session resolves that rung to the control for the step. An ambiguous match does not locate it; try the next rung. When the four rungs leave the control unlocated, stay on this same test and keep working inside the stop-loss.

## Locator ladder

The ladder is this closed set of four rungs, tried from highest to lowest. Locating uses the ladder only.

| Rung | Meaning in Appium terms |
| --- | --- |
| id | Accessibility id of the control. |
| text | Visible name or label of the control. |
| structural | A structural query relative to an already located parent. |
| offset+under-tap | Last-resort coordinate offset. The under-tap check names what is actually under the point, and the step records that name. |

`id` is the highest rung. `offset+under-tap` is the lowest, used when id, text, and structural have not located the control. The under-tap check is part of that rung: after the offset is chosen, ask the session what lies under the point and write that result on the step beside the rung name.

## The script

One script per test. The script is flat: the steps appear in order in a single file, and each step carries the rung that was authored for it. The script does not call a model on replay. It does not depend on a shared library, a runner, or a harness built for this rehearsal.

Throwaway scripts are disposable. A second test is a second script in the subjects workspace, authored in its own session.

## Stop-loss

Stop-loss, copied as [estimate]: 60 human-minutes or 25 US dollars of model spend. Model spend is read from the agent's own usage log.

When either limit is reached, stop authoring that test. Record it as attempted-and-failed with the reason. Keep the original test; do not replace it with another one.

## Shape

**Single responsibility.** A unit has one reason to change (Robert C. Martin). This skill changes when the rehearsal's authoring procedure changes. The motivation is measurement: the rehearsal asks whether one agent can author one test, and a shared framework would tie those tests to one another. The practical shape is one file whose steps stand in order, each marked with its authored rung.

**Chain of responsibility.** A request walks a fixed line of handlers until one of them handles it (Gamma, Helm, Johnson, Vlissides). The request is "locate this control." The handlers are the four rungs, in order. The motivation is an honest record: the rung written on the step is the highest one that located the control. In practice, ask the session for the accessibility id; if that misses, ask for the visible name or label; if that misses, query from a parent already located on an earlier step; if that misses, take a coordinate offset and record what the under-tap check finds under the point.

**Trade-off.** A flat script repeats any gesture another test also needs, and it stays disposable on its own. The rehearsal accepts the repetition because the scripts live only in the subjects workspace and this repository keeps the prose. The four rungs are closed for this skill. Extending the ladder, or promoting this skill into the programme's authoring arm, is a separate decision.
