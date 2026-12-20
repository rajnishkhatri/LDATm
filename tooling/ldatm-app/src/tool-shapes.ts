/**
 * The input shape of each Author tool and the strict schema built from it (spec ldatm-author-lean-loop, L6 and
 * `CQ-LL6`; plan §1, choice 4). Moved here from `adapters/claude-sdk/tools-sdk.ts` so both model loops use one copy:
 * the Claude adapter registers the shapes with its SDK, and the lean adapter builds its tool definitions from them and
 * checks each call's input with the strict schemas. This module imports zod and nothing else. That there is one shape
 * per registered tool is checked where the names are known: `tools-sdk.ts` indexes this table by them, and
 * `test/tool-shapes.test.ts` compares the keys.
 */
import { z } from "zod";

const rungs = ["id", "text", "structural", "offset+under-tap", "vision_crop"] as const;
const gestures = ["tap", "type", "scroll"] as const;

const stepShape = {
  step_index: z.number().int().nonnegative(),
  prose: z.string().min(1),
  candidate_id: z.string().min(1),
  authored_rung: z.enum(rungs),
  precondition_query: z.string().optional(),
  text: z.string().optional(),
  text_env: z.string().optional(),
  completion_claim: z.boolean().optional(),
  finished_query: z.string().optional(),
  in_progress_query: z.string().optional(),
  expected_count: z.number().int().nonnegative().optional(),
  end_state_block_query: z.string().optional(),
  write_claim: z.boolean().optional(),
  server_check: z.string().optional(),
  arrival_query: z.string().optional(),
  deadline_s: z.number().optional(),
  // AC-AA4.3 row, AC-IB10.2. writePlan checks the values; no field declares certainty (AC-IB2.3).
  prose_ref: z.array(z.union([z.number().int(), z.string()])).optional(),
  prose_targets: z.array(z.object({ phrase: z.string(), on: z.string() }).strict()).optional(),
  binding_ref: z.string().optional(),
  low_confidence: z.boolean().optional(),
  helper_kind: z.string().optional(),
  // IB54, AC-IB9.2: writePlan checks where a trigger may sit. No field makes a step an assist (AC-IB6.7).
  assist_trigger: z.object({ type: z.string(), label: z.string() }).strict().optional(),
};

const askTriggers = ["T1", "T2", "T3", "T4", "T5"] as const;

/**
 * One decision of a decision-form ask (AC-AS10.1(j)-(m)). All seven fields are present; `rows` is empty, and
 * `pick` and `confidence` are null, when the word has no candidate. The helper checks what the values mean
 * (AC-AS6.2) and names the decision and the field it refuses.
 */
const decisionShape = {
  phrase: z.string(),
  prose_ref: z.union([z.number().int().min(1), z.literal("E")]),
  step_index: z.number().int().nonnegative(),
  rows: z.array(z.string()),
  pick: z.string().nullable(),
  reasoning: z.string(),
  confidence: z.number().min(0).max(1).nullable(),
};

/** The signed form (AC-IB3.1, AC-IB3.5): the fields `author_observe_act.py`'s signed ask shape check reads. */
const askSignedShape = {
  step_index: z.number().int().positive(),
  trigger: z.enum(askTriggers),
  prose_step: z.string().min(1),
  proposal: z.string().min(1),
  reason: z.string().min(1),
  rows: z.array(z.string().min(1)).min(1),
  observe_path: z.string().min(1),
  phrase: z.string().optional(),
};

/** The decision form (AC-AS10.1(g)-(i)): `step_index` from 0, and no `late`, which code writes (n). */
const askDecisionShape = {
  observe_path: z.string().min(1),
  step_index: z.number().int().nonnegative(),
  decisions: z.array(z.object(decisionShape).strict()),
};

/**
 * One reading of a person's answer text (free-text spec AC-FA8.2). `answer` is an answer of Table R5 or, on the
 * signed form, `accept`, `pick` or `stop`; `row` is a candidate id for a `pick` and null otherwise. The helper,
 * not this schema, checks what the values mean: the quotes, what the ask offers, and whether a row can be
 * picked (AC-FA1). `question`, `kept` and `proposals` may be left out, as the helper reads them.
 */
const readingShape = {
  ask_id: z.string().min(1),
  summary: z.string().min(1),
  sure: z.boolean(),
  question: z.string().optional(),
  answers: z.array(
    z.object({
      decision: z.number().int().nonnegative(),
      answer: z.enum(["pick", "go_on", "wrong_tap", "back", "note", "stop", "accept"]),
      row: z.string().min(1).nullable(),
      quote: z.string(),
    }).strict(),
  ),
  kept: z.array(z.object({ kind: z.enum(["run_rule", "later_step", "tool_feedback", "other"]), text: z.string().min(1), quote: z.string() }).strict()).optional(),
  proposals: z.array(
    z.object({ decision: z.number().int().nonnegative(), row: z.string().min(1), confidence: z.enum(["high", "medium", "low"]), reason: z.string() }).strict(),
  ).optional(),
};

const askSignedSchema = z.object(askSignedShape).strict();
const askDecisionSchema = z.object(askDecisionShape).strict();

/**
 * The input shape each tool registers, one per tool (plan §3). These objects are the single source:
 * `tool()` takes a raw shape, and the SDK wraps it in a plain object schema
 * (mirror:custom-tools.md#create-a-custom-tool), so a field outside the shape is dropped
 * before the handler runs and never reaches a helper's argv.
 */
export const toolShapes = {
  observe: { step_index: z.number().int().nonnegative() },
  act: {
    step_index: z.number().int().nonnegative(),
    candidate_id: z.string().min(1),
    rung: z.enum(rungs),
    gesture: z.enum(gestures),
    text: z.string().optional(),
    text_env: z.string().optional(),
    completion_claim: z.boolean().optional(),
    finished_query: z.string().optional(),
    in_progress_query: z.string().optional(),
    expected_count: z.number().int().nonnegative().optional(),
    end_state_block_query: z.string().optional(),
    write_claim: z.boolean().optional(),
    server_check: z.string().optional(),
    prose_ref: z.number().int().min(1).optional(),
    helper: z.enum(["dismiss", "unplanned_screen", "wait", "probe", "return"]).optional(),
    probe_for: z.tuple([z.union([z.number().int().min(1), z.literal("E")]), z.string().min(1)]).optional(),
    expect: z.enum(["leave", "stay"]).optional(),
    confidence: z.number().min(0).max(1).optional(),
    reason: z.string().optional(),
    instruction: z.string().optional(),
  },
  write_plan: {
    steps: z.array(z.object(stepShape).strict()),
    setup_covers: z.array(z.union([z.number().int(), z.string()])).optional(),
  },
  stamp: {},
  lint: {},
  finalize: {},
  // The superset of both ask forms' fields (AS59). `tool()` takes one raw shape, so the registered shape can't
  // say which fields go together: `authorSchemas.ask` does, and the gate denies an input it refuses.
  ask: {
    observe_path: askDecisionShape.observe_path,
    step_index: askDecisionShape.step_index,
    decisions: askDecisionShape.decisions.optional(),
    trigger: askSignedShape.trigger.optional(),
    prose_step: askSignedShape.prose_step.optional(),
    proposal: askSignedShape.proposal.optional(),
    reason: askSignedShape.reason.optional(),
    rows: askSignedShape.rows.optional(),
    phrase: askSignedShape.phrase,
  },
  read_answer: readingShape,
} satisfies Record<string, z.ZodRawShape>;

/** Strict schemas built from the registered shapes. A field outside plan §3 fails safeParse. */
export const authorSchemas = {
  observe: z.object(toolShapes.observe).strict(),
  act: z.object(toolShapes.act).strict(),
  write_plan: z.object(toolShapes.write_plan).strict(),
  stamp: z.object(toolShapes.stamp).strict(),
  lint: z.object(toolShapes.lint).strict(),
  finalize: z.object(toolShapes.finalize).strict(),
  // A strict union: the signed form as signed (AC-AS10.1(p)), or the decision form. No input is both.
  ask: z.union([askSignedSchema, askDecisionSchema]),
  read_answer: z.object(toolShapes.read_answer).strict(),
};

/** An input that holds `decisions` is read as the decision form, so a refusal names that form's field. */
export function askSchemaFor(input: Record<string, unknown>): typeof askSignedSchema | typeof askDecisionSchema {
  return "decisions" in input ? askDecisionSchema : askSignedSchema;
}
