import fs from "node:fs";
import path from "node:path";

export const RUNGS = ["id", "text", "structural", "offset+under-tap", "vision_crop"] as const;

const REQUIRED = ["step_index", "prose", "candidate_id", "authored_rung"] as const;
const OPTIONAL = [
  "precondition_query",
  "text",
  "text_env",
  "completion_claim",
  "finished_query",
  "in_progress_query",
  "expected_count",
  "end_state_block_query",
  "write_claim",
  "server_check",
  "arrival_query",
  "deadline_s",
  // AC-AA4.3 row, AC-IB10.2. No field declares certainty: code decides C1-C3 (AC-IB2.3).
  "prose_ref",
  "prose_targets",
  "binding_ref",
  "low_confidence",
  "helper_kind",
  // IB54, AC-IB9.2: the element that shows a notice a helper step handled. No field makes a step an assist:
  // only a person's review does (AC-IB6.7, AC-IB9.1), and stamp fixes an assist at one firing.
  "assist_trigger",
] as const;

/** Plan-level keys. `setup_covers` names the prose steps a login profile replaces (raises R5). */
const PLAN_KEYS = new Set<string>(["steps", "setup_covers"]);

/** A helper step has an empty prose_ref (AC-IB5.2): a dismissed alert, an unplanned screen, an extra wait. */
export const HELPER_KINDS = ["dismiss", "unplanned_screen", "wait"] as const;

/** AC-IB9.2: only a dismiss or skip may become an assist; an extra wait never does. */
const ASSIST_HELPER_KINDS: readonly string[] = ["dismiss", "unplanned_screen"];

/** `asks/<ask_id>` in the helper: `ask-` and at least four digits. */
const ASK_ID = /^ask-[0-9]{4,}$/;

/** AC-IB1.5: a plan step may lengthen its arrival wait from the 15 s default to at most 120 s. */
const DEADLINE_RANGE_S = [15, 120] as const;

/** The step fields writePlan accepts. The SDK tool's strict step shape names the same set (tools-sdk test). */
export const STEP_KEYS: ReadonlySet<string> = new Set<string>([...REQUIRED, ...OPTIONAL]);

export interface PlanIntake {
  target?: { login_profile?: string | null };
  credentials?: { keys_present?: string[] };
}

/**
 * Check the plan, then write author-plan.json. `spawn` is the test spy.
 * This function does not call it: a passing plan spawns no helper.
 */
export function writePlan(runDir: string, plan: unknown, intake: PlanIntake, spawn?: () => void): void {
  void spawn;
  const reason = rejectReason(plan, intake) ?? arrivalReason(runDir, plan as { steps: Array<Record<string, unknown>> });
  if (reason !== null) {
    throw new Error(reason);
  }
  fs.writeFileSync(path.join(runDir, "author-plan.json"), `${JSON.stringify(plan)}\n`);
}

/** A prose step number from 1, or `E`, the Expected block (the helper's prose numbering). */
function proseNumber(value: unknown): boolean {
  return value === "E" || (Number.isInteger(value) && (value as number) >= 1);
}

function routeReason(step: Record<string, unknown>): string | null {
  if ("prose_ref" in step && (!Array.isArray(step.prose_ref) || !step.prose_ref.every(proseNumber))) {
    return "plan step rejected: prose_ref must be a list of prose step numbers from 1, or E";
  }
  if ("prose_targets" in step) {
    const targets = step.prose_targets;
    const good =
      Array.isArray(targets) &&
      targets.every(
        (target) =>
          isRecord(target) &&
          Object.keys(target).every((key) => key === "phrase" || key === "on") &&
          typeof target.phrase === "string" &&
          target.phrase !== "" &&
          (target.on === "own" || target.on === "after"),
      );
    if (!good) return 'plan step rejected: prose_targets must be a list of {phrase, on: "own" | "after"}';
  }
  if ("binding_ref" in step && (typeof step.binding_ref !== "string" || !ASK_ID.test(step.binding_ref))) {
    return "plan step rejected: binding_ref must be an ask id (ask-0001)";
  }
  if ("low_confidence" in step && typeof step.low_confidence !== "boolean") {
    return "plan step rejected: low_confidence must be true or false";
  }
  if ("helper_kind" in step) {
    if (!HELPER_KINDS.includes(step.helper_kind as (typeof HELPER_KINDS)[number])) {
      return `plan step rejected: helper_kind must be one of ${HELPER_KINDS.join(", ")}`;
    }
    if (!Array.isArray(step.prose_ref) || step.prose_ref.length > 0) {
      return "plan step rejected: helper_kind needs an empty prose_ref; a helper step is one no prose step names";
    }
  }
  return null;
}

/**
 * IB54, AC-IB9.2: a trigger is the exact element type and label of one element on a dismiss or
 * unplanned_screen helper step's own observe. Stamp checks it against that observe; this checks its shape
 * and where it sits.
 */
function triggerReason(step: Record<string, unknown>): string | null {
  if (!("assist_trigger" in step) || step.assist_trigger === null) return null;
  const trigger = step.assist_trigger;
  const exact =
    isRecord(trigger) &&
    Object.keys(trigger).length === 2 &&
    ["type", "label"].every((key) => typeof trigger[key] === "string" && (trigger[key] as string).trim() !== "");
  if (!exact) {
    return "plan step rejected: assist_trigger must be {type, label}, copied exactly from one element on the step's own observe";
  }
  if (!ASSIST_HELPER_KINDS.includes(step.helper_kind as string)) {
    return "plan step rejected: assist_trigger needs helper_kind dismiss or unplanned_screen; no other step can become an assist";
  }
  return null;
}

function rejectReason(plan: unknown, intake: PlanIntake): string | null {
  if (!isRecord(plan) || !Array.isArray(plan.steps)) return "plan must be {steps: [...]}";
  const extra = Object.keys(plan).find((key) => !PLAN_KEYS.has(key));
  if (extra !== undefined) return `plan rejected: ${extra}`;
  if ("setup_covers" in plan && (!Array.isArray(plan.setup_covers) || !plan.setup_covers.every(proseNumber))) {
    return "plan rejected: setup_covers must be a list of prose step numbers from 1, or E";
  }
  const profile = intake.target?.login_profile;
  const profileSet = typeof profile === "string" && profile !== "";
  const keys = new Set(
    (intake.credentials?.keys_present ?? []).filter((key): key is string => typeof key === "string"),
  );
  for (const step of plan.steps) {
    if (!isRecord(step)) return "plan step is not an object";
    if ("selector" in step) return "plan step rejected: selector";
    for (const key of Object.keys(step)) {
      if (!STEP_KEYS.has(key)) return `plan step rejected: ${key}`;
    }
    if (!Number.isInteger(step.step_index) || (step.step_index as number) < 0) return "plan step rejected: step_index";
    if (typeof step.prose !== "string" || step.prose === "") return "plan step rejected: prose";
    if (typeof step.candidate_id !== "string" || step.candidate_id === "") return "plan step rejected: candidate_id";
    if (typeof step.authored_rung !== "string" || !RUNGS.includes(step.authored_rung as (typeof RUNGS)[number])) {
      return "plan step rejected: authored_rung";
    }
    if (profileSet && typeof step.text_env === "string" && keys.has(step.text_env)) {
      return `plan step rejected: credential key ${step.text_env} while a login profile is set`;
    }
    if ("arrival_query" in step && step.arrival_query !== null && (typeof step.arrival_query !== "string" || step.arrival_query === "")) {
      return "plan step rejected: arrival_query";
    }
    const routed = routeReason(step) ?? triggerReason(step);
    if (routed !== null) return routed;
    if ("deadline_s" in step && step.deadline_s !== null) {
      const deadline = step.deadline_s;
      const [low, high] = DEADLINE_RANGE_S;
      if (typeof deadline !== "number" || !Number.isFinite(deadline) || deadline < low || deadline > high) {
        return `plan step rejected: deadline_s must be a number from ${low} to ${high}`;
      }
    }
  }
  return null;
}

/**
 * AC-IB1.1: a step whose committed act left its screen (settle_outcome departed) names the row that proves
 * it arrived. The act read is the step's last committed act line, the one stamp pairs the step with. A line
 * that is not JSON refuses the plan rather than being skipped, so it can't hide a departed act.
 */
const INSIDE_HELPERS = new Set(["dismiss", "unplanned_screen", "wait"]);

function pyTruthy(value: unknown): boolean {
  if (value === null || value === undefined || value === false || value === 0 || value === "") return false;
  if (Array.isArray(value)) return value.length > 0;
  return true;
}

function committedAct(row: Record<string, unknown>): boolean {
  return row.phase === "act" && row.committed === true;
}

function namedActLine(row: Record<string, unknown>): number | undefined {
  const line = row.act_line;
  if (typeof line !== "number" || !Number.isInteger(line) || line < 1) return undefined;
  if (row.trial_result === "failed" || row.act_result === "failed" || pyTruthy(row.lock_withdrawn)) return line;
  return undefined;
}

function judgingMark(row: Record<string, unknown>, actLine: number): Record<string, unknown> | undefined {
  if (row.act_line !== actLine) return undefined;
  if (row.trial_result === "alert" || row.probe_result === "alert" || row.act_result === "alert") return undefined;
  if (row.trial_result === "failed" || row.act_result === "failed" || pyTruthy(row.lock_withdrawn)) return row;
  if (row.probe_result === "found" || row.probe_result === "failed") return row;
  return undefined;
}

function detourClose(rows: Array<Record<string, unknown>>, opener: number): number | undefined {
  const actLine = opener + 1;
  let mark: Record<string, unknown> | undefined;
  let markAt = -1;
  for (let index = opener + 1; index < rows.length; index += 1) {
    const found = judgingMark(rows[index], actLine);
    if (found) {
      mark = found;
      markAt = index;
      break;
    }
  }
  if (!mark || markAt < 0) return undefined;
  // As author_walk._detour_close: the screen changed when the line sets off_path, or is a wrong_tap answer line.
  const changed = (typeof mark.off_path_set === "object" && mark.off_path_set !== null) || mark.phase === "ask_answer";
  if (!changed) return markAt;
  for (let index = markAt + 1; index < rows.length; index += 1) {
    if (rows[index].return_check === "passed") return index;
  }
  return undefined;
}

/** Hand copy of author_walk.step_acts. A failed trial, a failed step act, a probe, a return tap, and a helper act inside the detour are not steps. */
export function stepActs(rows: Array<Record<string, unknown>>): Array<Record<string, unknown>> {
  const named = new Set<number>();
  for (const row of rows) {
    const line = namedActLine(row);
    if (line !== undefined) named.add(line);
  }
  const detour = rows.map(() => false);
  const openers: number[] = [];
  rows.forEach((row, index) => {
    if (!committedAct(row)) return;
    if (row.probe === true || row.helper === "return" || named.has(index + 1)) detour[index] = true;
    if (row.probe === true || named.has(index + 1)) openers.push(index);
  });
  const closes = new Map(openers.map((opener) => [opener, detourClose(rows, opener)]));
  rows.forEach((row, index) => {
    if (!committedAct(row) || !INSIDE_HELPERS.has(String(row.helper))) return;
    for (const [opener, close] of closes) {
      if (opener < index && (close === undefined || index < close)) {
        detour[index] = true;
        break;
      }
    }
  });
  return rows.filter((row, index) => committedAct(row) && !detour[index]);
}

function arrivalReason(runDir: string, plan: { steps: Array<Record<string, unknown>> }): string | null {
  const file = path.join(runDir, "author-steps.jsonl");
  const outcome = new Map<unknown, unknown>();
  if (fs.existsSync(file)) {
    const rows: Array<Record<string, unknown>> = [];
    for (const line of fs.readFileSync(file, "utf8").split("\n")) {
      if (line.trim() === "") continue;
      let row: unknown;
      try {
        row = JSON.parse(line);
      } catch {
        return "plan refused: author-steps.jsonl has a line that is not JSON, so a departed act can't be ruled out";
      }
      if (isRecord(row)) rows.push(row);
    }
    for (const act of stepActs(rows)) outcome.set(act.step_index, act.settle_outcome);
  }
  for (const step of plan.steps) {
    const anchored = typeof step.arrival_query === "string" && step.arrival_query !== "";
    if (outcome.get(step.step_index) === "departed" && !anchored) {
      return `plan step rejected: arrival_query missing; step ${String(step.step_index)} left its screen, so name a row unique on the screen the tap leads to`;
    }
  }
  return null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
