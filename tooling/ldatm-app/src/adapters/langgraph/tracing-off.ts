/**
 * ADR 0031, rule 7; spec ldatm-stage-runner, AC-SR10.1 and AC-SR10.2, and §3.2 (task SR41). LangChain attaches a
 * tracer that posts to its hosted platform when any of these four variables is `"true"`. This module sets all four to
 * `"false"` in the process, whatever the shell has set. It is the first import of the engine, so it runs before any
 * LangChain module is evaluated; LangChain reads the variables at each graph call, so they stay off for all of them.
 *
 * It imports nothing and exports the names only, for the test that holds the switch (FF-31.7). Read from
 * `@langchain/core` 1.5.6, `dist/utils/callbacks.js` (`isTracingEnabled`) and `dist/callbacks/manager.js`
 * (`_configureSync`).
 */
export const TRACING_VARIABLES: readonly string[] = ["LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING", "LANGCHAIN_TRACING"];

for (const name of TRACING_VARIABLES) process.env[name] = "false";
