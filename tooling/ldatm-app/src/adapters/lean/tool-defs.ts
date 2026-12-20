import { z } from "zod";

import { toolShapes } from "../../tool-shapes.js";
import { TOOL_DESCRIPTIONS } from "../../tools.js";
import type { ToolDef } from "./client.js";

/**
 * What a model is offered (spec ldatm-author-lean-loop, AC-LL5.4): one definition for each name the dispatcher allows
 * for the segment, in its order, with the text of `TOOL_DESCRIPTIONS` and the JSON Schema of the shared input shape.
 * The schema is closed, since the loop refuses a field outside the shape (AC-LL5.2). `ask` gets the one shape that
 * holds both its forms, as on the Claude path; which fields go together is the strict schema's to check.
 * `test/fixtures/lean-tool-defs.golden.json` holds every schema, so a change in what a model is offered shows in a diff.
 */
export function toolDefs(allowed: readonly string[]): ToolDef[] {
  return allowed.map((name) => {
    if (!Object.hasOwn(toolShapes, name)) throw new Error(`no tool shape for ${name}`);
    const known = name as keyof typeof toolShapes;
    return { name, description: TOOL_DESCRIPTIONS[known], parameters: z.toJSONSchema(z.object(toolShapes[known]).strict()) };
  });
}
