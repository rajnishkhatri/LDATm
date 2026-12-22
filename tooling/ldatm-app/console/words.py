"""The console's words for a run's ending (spec ldatm-console, DR-CN5 and AC-CN5.9 to 5.11; the plan's section 4; ADR 0032).

Standard library only. One module holds every sentence the server gives the page about how a run ended, so the stage
chip, the "Running now" line, the final block and the run list can't differ.
"""
from __future__ import annotations

# DR-CN5: the ending kind of each reason code. `check_unavailable` is `refused` on entry and `infra` on exit, and
# `runner_error` with an older stop request is `stopped` from step C4 on; any code not here is `failed`.
KINDS = {
    "gate_refused": "refused", "entry_check_failed": "refused",
    "max_turns": "failed", "stop_loss_usd": "failed", "stop_loss_minutes": "failed", "no_progress": "failed", "ended_without_finalize": "failed",
    "resolve_studio": "failed", "review_rejected": "failed", "review_returned": "failed", "prose_changed": "failed", "login_profile_miss": "failed",
    "exit_check_failed": "failed",
    "api_usage_limit": "infra", "api_auth": "infra", "device_lost": "infra", "start_record_unavailable": "infra", "provision_failed": "infra",
    "helper_unavailable": "infra", "check_unavailable": "infra",
    "runner_error": "crashed", "model_refusal": "crashed", "unmapped": "crashed",
    "run_stopped": "stopped", "ask_stopped": "stopped",
}
ENDING_KINDS = ("pass", "refused", "failed", "infra", "crashed", "stopped")


def kind_of(code: str, on_entry: bool = False) -> str:
    """DR-CN5: the ending kind a failed stage's reason code gives."""
    if code == "check_unavailable" and on_entry:
        return "refused"
    return KINDS.get(code, "failed")


# What a wait asks, in one line (DR-CN4). The two waits read from the files alone have the plan's own sentences.
APPROVAL = "The intake is ready to check and approve."
WALKTHROUGH = "A walkthrough is needed before the Author stage. It is done by the skill path."
RETRY = "The device couldn't be reached. Choose retry or stop on the intake's page."
FORM_NOT_SHOWN = "The form couldn't be shown."
ASKED = "The agent asked a question."


def count_of(number: int, one: str, many: str) -> str:
    return f"{number} {one if number == 1 else many}"


def listed(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def review(items: int) -> str:
    return f"{count_of(items, 'thing', 'things')} to review before the script is used."


def ask(request: dict) -> str:
    """What one turn of an ask's form asks, from its request file: the question asked back, the summary to confirm,
    the phrases a decision form is about, or a signed form's phrase and proposal."""
    def said(key: str) -> str | None:
        return request[key] if isinstance(request.get(key), str) and request[key] else None

    if request.get("kind") == "ask_back" and said("question"):
        return said("question")
    if request.get("kind") == "confirm" and said("summary"):
        return said("summary")
    decisions = request.get("decisions") if isinstance(request.get("decisions"), list) else []
    phrases = [f'"{item["phrase"]}"' for item in decisions if isinstance(item, dict) and isinstance(item.get("phrase"), str)]
    if phrases:
        return f"The agent asks about {listed(phrases)}."
    if said("proposal"):
        return f'The agent asks about "{said("phrase")}": {said("proposal")}' if said("phrase") else said("proposal")
    return ASKED


# The plan's section 4: the plain words for each reason code. `run_stopped` has none: the `stopped` sentence says it all.
WORDS = {
    "gate_refused": "the intake isn't approved",
    "entry_check_failed": "the run folder isn't ready for this stage",
    "exit_check_failed": "the stage finished but its files don't pass the check",
    "check_unavailable": "the stage check couldn't be run",
    "max_turns": "the model reached its limit of turns",
    "stop_loss_usd": "the run reached its cost limit",
    "stop_loss_minutes": "the run reached its time limit",
    "no_progress": "the agent stopped making progress",
    "ended_without_finalize": "the agent stopped before it finished the script",
    "resolve_studio": "the walkthrough wasn't completed",
    "review_rejected": "the reviewer rejected the result",
    "review_returned": "the reviewer sent the result back",
    "prose_changed": "the test's words changed after approval",
    "login_profile_miss": "the login details for this test weren't found",
    "ask_stopped": "you stopped the run at a question",
    "api_usage_limit": "the model provider's usage limit was reached",
    "api_auth": "the model provider refused the key",
    "device_lost": "the device stopped answering",
    "start_record_unavailable": "the run's start couldn't be recorded",
    "provision_failed": "the device couldn't be made ready",
    "helper_unavailable": "a pipeline helper couldn't be run",
    "runner_error": "the runner stopped on an error",
    "model_refusal": "the model refused to continue",
    "unmapped": "the stage ended with a reason the pipeline doesn't know",
}
WITH_RULES = ("entry_check_failed", "exit_check_failed")
KIND_WORDS = {"pass": "PASS", "refused": "NOT STARTED", "failed": "FAILED", "infra": "STOPPED", "crashed": "CRASHED", "stopped": "STOPPED BY YOU"}
STAGE_NAMES = {"intake": "Intake", "resolve": "Resolve", "author": "Author", "replay": "Replay", "report": "Report"}
PASSING = ("PASS", "PASS_WITH_DEVIATION")
REPLAY_FAILED = "the replay failed"


def plain(code: str, rules: list[str] | tuple[str, ...] = ()) -> str:
    """A reason code in plain words, with the ids of the rules a stage check named. A code the map lacks is shown as
    itself (AC-CN1.18), never as the word "unknown"."""
    if code not in WORDS:
        return f"reason code `{code}`"
    return f"{WORDS[code]} ({', '.join(rules)})" if code in WITH_RULES and rules else WORDS[code]


def sentence(kind: str, stage: str | None, said: str) -> str:
    """DR-CN5: the one sentence of an ending. `said` is the reason in plain words, or the verdict for a pass."""
    name = STAGE_NAMES.get(stage, "the run")
    if kind == "pass":
        return f"Run finished: {said}."
    if kind == "refused":
        return f"Not started: {said}. No model call was made. Fix it and start again."
    if kind == "infra":
        return f"Stopped in {name}: {said}. Not the test's fault. Don't start more runs until it's fixed."
    if kind == "crashed":
        return f"Crashed in {name}: {said}. See the log."
    if kind == "stopped":
        return f"You stopped the run in {name}."
    return f"Failed in {name}: {said}."


def verdict(word: str, failed_steps: list[int], steps: int) -> tuple[str, str | None, str]:
    """The ending a report's verdict gives: its kind, the stage it is about, and what the sentence says.

    DR-CN5 names a verdict of pass and a verdict of fail. A pass with a deviation is shown as a pass under its own
    word. Any other verdict is not a pass, so it is shown as failed in Replay with the verdict's own word.
    """
    if word in PASSING:
        return "pass", "report", word
    if word != "FAIL":
        return "failed", "replay", f"the verdict is {word}"
    if not failed_steps:
        return "failed", "replay", REPLAY_FAILED
    which = f"step {failed_steps[0]}" if len(failed_steps) == 1 else f"steps {listed([str(n) for n in failed_steps])}"
    return "failed", "replay", f"{which} of {steps} failed"
