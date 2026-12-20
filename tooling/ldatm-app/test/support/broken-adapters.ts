import type { AuthorLoop, SegmentInput, ToolDispatcher } from "../../src/ports/author-loop.js";
import type { LoopFactory } from "./conformance.js";

/**
 * Three broken adapters for ADR 0028 FF-28.4: each wraps a working one and breaks one rule. The conformance suite must
 * fail for each. Written by hand; each break is one a real adapter could make.
 */

/** Calls a tool outside the allowed set: it keeps the first segment's dispatcher, with every tool, for later segments. */
export function staleToolsAdapter(factory: LoopFactory): LoopFactory {
  return (scenario) => {
    const inner = factory(scenario);
    let kept: ToolDispatcher | undefined;
    return {
      ...wrap(inner),
      run: (segment: SegmentInput) => {
        kept ??= segment.tools;
        return inner.run({ ...segment, tools: kept });
      },
    };
  };
}

/** Retries a usage-limit fault: it plays the segment again, which a usage-limit fault must never cause. */
export function retryingAdapter(factory: LoopFactory): LoopFactory {
  return (scenario) => {
    const inner = factory(scenario);
    return {
      ...wrap(inner),
      run: async (segment: SegmentInput) => {
        const out = await inner.run(segment);
        if (out.kind === "fault" && out.class === "usage_limit") return factory(scenario).run(segment);
        return out;
      },
    };
  };
}

/** Throws where it should return a fault. */
export function throwingAdapter(factory: LoopFactory): LoopFactory {
  return (scenario) => {
    const inner = factory(scenario);
    return {
      ...wrap(inner),
      run: async (segment: SegmentInput) => {
        const out = await inner.run(segment);
        if (out.kind === "fault") throw new Error(`the model call failed: ${out.reason}`);
        return out;
      },
    };
  };
}

function wrap(inner: AuthorLoop): AuthorLoop {
  return { label: inner.label, capabilities: () => inner.capabilities(), run: (segment) => inner.run(segment), cancel: (runId) => inner.cancel(runId) };
}
