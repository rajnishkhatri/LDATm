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
] as const;

/** AC-IB1.5: a plan step may lengthen its arrival wait from the 15 s default to at most 120 s. */
const DEADLINE_RANGE_S = [15, 120] as const;

const STEP_KEYS = new Set<string>([...REQUIRED, ...OPTIONAL]);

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

function rejectReason(plan: unknown, intake: PlanIntake): string | null {
  if (!isRecord(plan) || !Array.isArray(plan.steps) || Object.keys(plan).some((key) => key !== "steps")) {
    return "plan must be {steps: [...]}";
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
function arrivalReason(runDir: string, plan: { steps: Array<Record<string, unknown>> }): string | null {
  const file = path.join(runDir, "author-steps.jsonl");
  const outcome = new Map<unknown, unknown>();
  if (fs.existsSync(file)) {
    for (const line of fs.readFileSync(file, "utf8").split("\n")) {
      if (line.trim() === "") continue;
      let row: unknown;
      try {
        row = JSON.parse(line);
      } catch {
        return "plan refused: author-steps.jsonl has a line that is not JSON, so a departed act can't be ruled out";
      }
      if (isRecord(row) && row.phase === "act" && row.committed === true) outcome.set(row.step_index, row.settle_outcome);
    }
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
