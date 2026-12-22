// The stage strip (spec ldatm-console, AC-CN1.16, 1.19, 1.20, AC-CN5.16; DR-CN3, DR-CN11; ADR 0032).
// A pure function from the page's view to five trees. It reads no clock and touches nothing of the page.
// A row's state is looked up in the table below; a row's own text is only ever a text of a tree.
import { STAGES } from "./state.mjs";
import { h, icon } from "./tree.mjs";

const NAMES = { intake: "Intake", resolve: "Resolve", author: "Author", replay: "Replay", report: "Report" };

/** AC-CN5.16: each state of DR-CN3, and each ending kind of DR-CN5, has an icon and a word. `tone` is the chip's class. */
export const STATES = {
  waiting: { word: "Waiting", icon: "dots-circle", tone: "waiting" },
  running: { word: "Running", icon: "spin", tone: "running" },
  needs_you: { word: "Needs you", icon: "person", tone: "needs" },
  done: { word: "Done", icon: "check-circle", tone: "done" },
  skipped: { word: "Skipped", icon: "skip", tone: "skipped" },
  not_reached: { word: "Not reached", icon: "dots-circle", tone: "not-reached" },
  pass: { word: "Passed", icon: "check-circle", tone: "pass" },
  refused: { word: "Refused", icon: "ban", tone: "refused" },
  failed: { word: "Failed here", icon: "x-circle", tone: "failed" },
  infra: { word: "Stopped here", icon: "plug-off", tone: "infra" },
  crashed: { word: "Crashed here", icon: "bolt", tone: "crashed" },
  stopped: { word: "Stopped by you", icon: "square", tone: "stopped" },
};
const ENDINGS = new Set(["pass", "refused", "failed", "infra", "crashed", "stopped"]);

const said = (text) => (typeof text === "string" && text !== "" ? text : null);

/** A chip's second line: what is asked, the ending's sentence, or the one fact or reason of DR-CN3. */
function second(row, view) {
  if (row === null) return null;
  if (row.state === "needs_you") {
    const wait = view.waits.find((open) => open.stage === row.stage);
    return said(wait?.asked) ?? said(row.fact);
  }
  if (ENDINGS.has(row.state)) {
    // AC-CN5.9: the ending's own sentence. Before the ending's row lands, the code itself (AC-CN1.18).
    if (view.ending?.stage === row.stage) return said(view.ending.sentence);
    return said(row.fact) ?? (said(row.reason) ? `reason code ${row.reason}` : null);
  }
  return said(row.fact);
}

/** The five chips, in the stages' order, each keyed by its stage. A stage with no row yet is waiting (DR-CN3). */
export function strip(view) {
  return STAGES.map((stage, at) => {
    const row = view.stages[at];
    const state = row === null ? "waiting" : row.state;
    // A state outside the table is shown as the row wrote it, as text, with the icon of something to look at.
    const drawn = Object.hasOwn(STATES, state) ? STATES[state] : { word: String(state), icon: "alert", tone: "unknown" };
    const line = second(row, view);
    // DR-CN12: "Stage 3, Author: needs you. [what is asked]".
    const label = `Stage ${at + 1}, ${NAMES[stage]}: ${drawn.word.toLowerCase()}.${line === null ? "" : ` ${line}`}`;
    return h(
      "li",
      { key: `stage:${stage}`, class: `chip is-${drawn.tone}`, "aria-label": label },
      h("span", { class: "chip-n" }, at + 1),
      h("span", { class: "chip-name" }, NAMES[stage]),
      h("span", { class: "chip-state" }, icon(drawn.icon), h("span", { class: "chip-word" }, drawn.word)),
      line === null ? null : h("span", { class: "chip-fact" }, line),
    );
  });
}
