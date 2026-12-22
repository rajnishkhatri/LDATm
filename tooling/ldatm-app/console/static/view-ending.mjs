// The timeline's final block (spec ldatm-console, AC-CN5.9 to 5.11, AC-CN5.16; DR-CN5, DR-CN11; ADR 0032).
// A pure function from the ending's row to one tree: an icon, the ending's word, the sentence, and what to do next.
// The sentence is the row's own, unchanged, so the chip, the "Running now" line and this block say the same.
// The block only shows: it has no button and names no command.
import { h, icon } from "./tree.mjs";
import { STATES } from "./view-strip.mjs";

/** DR-CN5's six kinds, each with what a person does next. The icon of each is the one its chip has. */
const NEXT = {
  pass: "Next: nothing. The verdict is in the report.",
  refused: "Next: fix what the sentence names, then start the run again.",
  failed: "Next: look at the last rows above to see where it failed.",
  infra: "Next: fix the device or its connection before any other run.",
  crashed: "Next: read the runner's log for the error.",
  stopped: "Next: start a new run when you are ready.",
};
export const KINDS = Object.keys(NEXT);

const said = (text) => (typeof text === "string" && text !== "" ? text : null);
const whole = (number) => (Number.isFinite(number) ? number : "?");

/**
 * AC-CN5.11: a failed replay step: its number, the step's words, "fail", and the cause the replay log gives. The
 * words are shown where the row has them; a row without them gets none made up. Its screen is the device panel's.
 */
function failedStep(row) {
  const parts = [`Replay step ${whole(row.n)} of ${whole(row.of)}`, said(row.words), "fail", said(row.cause) && `cause: ${row.cause}`];
  return h("p", { key: row.key, class: "final-step" }, icon("x"), h("span", {}, parts.filter(Boolean).join(" · ")));
}

/** The final block, for the ending's row. `view` gives the run's other rows, for an ending in Replay. */
export function final(row, view) {
  const known = Object.hasOwn(NEXT, row.ending);
  const tone = known ? STATES[row.ending].tone : "unknown";
  const failed = row.stage === "replay" && row.ending === "failed" ? view.rows.filter((one) => one.kind === "replay" && one.result === "fail") : [];
  return h(
    "div",
    { key: row.key, class: `row final is-${tone}`, tabindex: "-1" },
    h("div", { class: "final-head" }, icon(known ? STATES[row.ending].icon : "alert"), h("strong", { class: "final-word" }, row.word ?? "")),
    h("p", { class: "final-sentence" }, row.sentence ?? ""),
    failed.map(failedStep),
    known ? h("p", { class: "final-next" }, NEXT[row.ending]) : null,
  );
}
