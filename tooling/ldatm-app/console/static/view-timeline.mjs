// The run timeline (spec ldatm-console, AC-CN1.22 to 1.26, AC-CN5.30, 5.31, 5.33; DR-CN4, DR-CN11, DR-CN12; ADR 0032).
// Pure functions from the page's view, what a person set, and the time, to trees. Nothing here reads a clock or
// touches the page. Each row's tree is keyed by its row, so the page keeps its element when another row lands
// (AC-CN1.25). A row's own text is only ever a text of a tree.
//
// A turn is shown when its row has landed, whole (AC-CN5.30). No tree says that the model is writing (AC-CN5.33).
import { span } from "./now.mjs";
import { NAMES } from "./state.mjs";
import { h, icon } from "./tree.mjs";
import { final } from "./view-ending.mjs";

/** A row takes the focus by a key in the timeline and never by Tab, so the timeline is one stop (DR-CN12). */
const ROW = { tabindex: "-1" };
/** DR-CN11: a separator for a stage's start, end or skip. A stage in another state of DR-CN3 has none. */
const STAGE_WORDS = {
  running: "started", done: "done", skipped: "skipped", pass: "passed", refused: "not started", failed: "failed", infra: "stopped",
  crashed: "crashed", stopped: "stopped by you",
};
const NO_SEPARATOR = new Set(["waiting", "not_reached"]);
/** DR-CN4's six kinds of wait, as the row's first word. */
export const WAITS = { approval: "Approval", ask: "Question", review: "Review", unavailable: "Question", walkthrough_needed: "Walkthrough", retry_choice: "Retry or stop" };
/** What an answer with no words of its own reads as. */
const ANSWERS = { confirm: "Yes, do this" };
const MODEL_ROWS = new Set(["turn", "thinking"]);

const said = (text) => (typeof text === "string" && text !== "" ? text : null);
const whole = (number) => (Number.isFinite(number) ? number : null);
const timeOf = (text) => (typeof text === "string" && Number.isFinite(Date.parse(text)) ? Date.parse(text) : null);
const counted = (count, one, many) => `${count} ${count === 1 ? one : many}`;
const joined = (parts) => parts.filter((part) => part !== null).join(" · ");

/** The rows the timeline draws, in their order: every row but a stage that has neither started, ended nor been skipped. */
export function drawn(view) {
  return view.rows.filter((row) => !(row.kind === "stage" && NO_SEPARATOR.has(row.state)));
}

/** What a step is called where the page speaks of it: "step 4", or "replay step 3 of 6". */
export function stepName(row) {
  if (row.kind === "replay") return `replay step ${whole(row.n) ?? "?"} of ${whole(row.of) ?? "?"}`;
  return `step ${whole(row.n) ?? "?"}`;
}

/** The run's start, with the agent, the loop and the model as the run's own record names them. */
function runRow(row) {
  const named = (label, text) => (said(text) === null ? null : `${label} ${text}`);
  const more = joined([named("agent", row.agent), named("loop", row.loop), named("model", row.model), row.fixture === true ? "a fixture run" : null]);
  return h("div", { ...ROW, key: row.key, class: "row sep is-run" }, h("strong", {}, "Run started"), more === "" ? null : ` · ${more}`);
}

/** DR-CN11: a separator for a stage's start, end or skip, with the one fact of a finished stage or the reason of a skipped one. */
function stageRow(row) {
  const name = NAMES[row.stage] ?? "Stage";
  // A stage that waits for a person has started, unless it has no start: then it waits before it ever ran.
  const word = row.state === "needs_you" ? (said(row.at) ? "started" : "waits for you") : (STAGE_WORDS[row.state] ?? String(row.state));
  const fact = row.state === "done" || row.state === "skipped" ? said(row.fact) : null;
  return h("div", { ...ROW, key: row.key, class: "row sep" }, h("strong", {}, `${name} ${word}`), fact === null ? null : ` · ${fact}`);
}

/**
 * DR-CN11: a model bubble, on the left: "Model · turn N", its thinking folded with its count of sentences, then its
 * text. The thinking's text is in the tree only while a person has it unfolded (AC-CN5.30).
 */
function modelRow(rows, ui) {
  const [first] = rows;
  const turn = whole(first.turn);
  return h(
    "div",
    { ...ROW, key: first.key, class: "row bubble is-model" },
    h(
      "div",
      { class: "bubble-head" },
      icon("model"),
      h("span", { class: "bubble-who" }, turn === null ? "Model" : `Model · turn ${turn}`),
      said(first.part) === null ? null : h("span", { class: "bubble-part" }, first.part),
      whole(first.segment) !== null && first.segment > 1 ? h("span", { class: "bubble-part" }, `segment ${first.segment}`) : null,
      rows.some((row) => row.cut === true) ? h("span", { class: "bubble-cut" }, "cut short") : null,
    ),
    rows.map((row) => {
      if (row.kind === "turn") return h("p", { key: row.key, class: "bubble-text" }, row.text ?? "");
      const sentences = whole(row.sentences);
      const label = sentences === null ? "Thinking" : `Thinking · ${counted(sentences, "sentence", "sentences")}`;
      const open = ui.open.includes(row.key);
      return [
        h("button", { key: row.key, class: "fold", type: "button", tabindex: "-1", "data-do": "fold", "data-key": row.key, "aria-expanded": open ? "true" : "false" }, icon("chevron"), label),
        open ? h("p", { key: `${row.key}:text`, class: "thinking" }, row.text ?? "") : null,
      ];
    }),
  );
}

/** DR-CN12: "Step 4, act: [the step]. [the result]. Shows its screen on the device." The row's label. */
function stepLabel(row) {
  const parts = [`Step ${whole(row.n) ?? "?"}, ${row.verb ?? "step"}: ${row.detail ?? ""}.`, said(row.result) && `${row.result}.`, "Shows its screen on the device."];
  return parts.filter(Boolean).join(" ");
}

/** DR-CN11: a device step: its number, a verb tag, the detail, and the result. A button: it shows its screen on the device. */
function stepRow(row, picked) {
  const result = joined([said(row.result), whole(row.settle_s) === null ? null : `settled in ${row.settle_s} s`]);
  return h(
    "button",
    { ...ROW, key: row.key, class: `row step${picked ? " is-picked" : ""}`, type: "button", "data-do": "pick", "data-key": row.key, "aria-pressed": picked ? "true" : "false", "aria-label": stepLabel(row) },
    h(
      "span",
      { class: "step-line" },
      h("span", { class: "step-n" }, picked ? icon("eye") : null, whole(row.n) ?? "?"),
      h("span", { class: "tag" }, row.verb ?? "step"),
      h("span", { class: "step-detail" }, row.detail ?? ""),
      result === "" ? null : h("span", { class: "step-result" }, result),
    ),
  );
}

/** DR-CN11: a replay row: "3/6 · [the step] · pass". A failed one has the cause the replay log gives (AC-CN5.11). */
function replayRow(row, picked, runs) {
  const failed = row.result === "fail";
  const place = `${whole(row.n) ?? "?"}/${whole(row.of) ?? "?"}`;
  const result = joined([said(row.result) ?? "no result", said(row.cause) && `cause: ${row.cause}`]);
  const label = [`Replay step ${whole(row.n) ?? "?"} of ${whole(row.of) ?? "?"}${said(row.words) ? `: ${row.words}` : ""}.`, `${said(row.result) ?? "no result"}.`,
    said(row.cause) && `Cause: ${row.cause}.`, "Shows its screen on the device."].filter(Boolean).join(" ");
  return h(
    "button",
    { ...ROW, key: row.key, class: `row step replay ${failed ? "is-fail" : "is-pass"}${picked ? " is-picked" : ""}`, type: "button", "data-do": "pick", "data-key": row.key, "aria-pressed": picked ? "true" : "false", "aria-label": label },
    h(
      "span",
      { class: "step-line" },
      h("span", { class: "step-n" }, picked ? icon("eye") : null, runs > 1 ? `run ${whole(row.run) ?? "?"} · ${place}` : place),
      said(row.words) === null ? null : h("span", { class: "step-detail" }, row.words),
      h("span", { class: "step-result" }, icon(failed ? "x" : "check"), result),
    ),
  );
}

/** AC-CN1.22: the refusal, and the names of the input's fields. The row holds no value, and none is shown. */
function refusalRow(row) {
  const fields = Array.isArray(row.fields) ? row.fields.filter((name) => typeof name === "string") : [];
  return h(
    "div",
    { ...ROW, key: row.key, class: "row refused" },
    h("span", { class: "tag" }, row.tool ?? "call"),
    h("span", { class: "refused-words" }, icon("ban"), `refused · ${row.refusal ?? ""}`),
    fields.length === 0 ? null : h("span", { class: "refused-fields" }, `fields: ${fields.join(", ")}`),
  );
}

/** AC-CN1.26: an open wait with what is asked and how long it has waited; a closed one, quiet, "answered after" with the time. */
function waitRow(row, nowMs) {
  const kind = h("span", { class: "wait-kind" }, WAITS[row.wait] ?? String(row.wait ?? "Wait"));
  const asked = h("span", { class: "wait-asked" }, row.asked ?? "");
  const [opened, answered] = [timeOf(row.opened_at), timeOf(row.answered_at)];
  if (row.state === "open") {
    const time = opened === null ? null : h("span", { key: "time", class: "wait-time" }, `waiting ${span(Math.max(0, nowMs - opened))}`);
    return h("div", { ...ROW, key: row.key, class: "row wait is-open" }, icon("hand"), kind, asked, time);
  }
  const after = opened === null || answered === null ? "answered" : `answered after ${span(Math.max(0, answered - opened))}`;
  return h("div", { ...ROW, key: row.key, class: "row wait is-closed" }, icon("check"), kind, asked, h("span", { key: "time", class: "wait-time" }, after));
}

/** DR-CN11: a person's bubble, on the right. AC-CN5.12: an answer the run's agent couldn't read is marked "Asked again". */
function answerRow(row) {
  const body = said(row.words) ?? ANSWERS[row.answer] ?? String(row.answer ?? "answered");
  return h(
    "div",
    { ...ROW, key: row.key, class: "row bubble is-person" },
    h("span", { class: "bubble-who" }, "You"),
    h("p", { class: "bubble-text" }, body),
    row.asked_again === true ? h("span", { class: "bubble-flag" }, "Asked again") : null,
  );
}

/** DR-CN4: the script the Author stage wrote: its name and its number of steps. */
function fileRow(row) {
  const steps = whole(row.steps);
  return h(
    "div",
    { ...ROW, key: row.key, class: "row file" },
    icon("file"),
    h("span", { class: "file-label" }, "Script"),
    h("span", { class: "file-name" }, row.name ?? ""),
    steps === null ? null : h("span", { class: "file-steps" }, counted(steps, "step", "steps")),
  );
}

/** DR-CN4: what the reader couldn't show. */
const noteRow = (row) => h("div", { ...ROW, key: row.key, class: "row note" }, icon("alert"), h("span", {}, row.text ?? ""));

/** One row's tree, for every kind but the model's two, which are drawn together. */
function rowTree(row, view, ui, nowMs, runs) {
  const picked = ui.picked === row.key;
  switch (row.kind) {
    case "run": return runRow(row);
    case "stage": return stageRow(row);
    case "step": return stepRow(row, picked);
    case "replay": return replayRow(row, picked, runs);
    case "refusal": return refusalRow(row);
    case "wait": return waitRow(row, nowMs);
    case "answer": return answerRow(row);
    case "file": return fileRow(row);
    case "note": return noteRow(row);
    case "ending": return final(row, view);
    default: return h("div", { ...ROW, key: row.key, class: "row note" }, icon("alert"), h("span", {}, `A row of a kind this page doesn't know: ${row.kind}`));
  }
}

/** The key of the one line that is no row. */
export const WORKING = "working";

/**
 * AC-CN5.31: whether the model is working with nothing to show for it yet: the Author stage runs, and its newest
 * row is not a row of a model turn. A stage that waits for a person is not running.
 */
export function working(view) {
  const author = view.rows.find((row) => row.kind === "stage" && row.stage === "author");
  if (author === undefined || author.state !== "running") return false;
  const newest = view.rows.filter((row) => row.stage === "author").at(-1);
  return !MODEL_ROWS.has(newest.kind);
}

/**
 * The timeline's blocks, in the rows' order (DR-CN4): each a list of rows drawn as one. A row is a block of its own,
 * but for the thinking and the text of one turn where they stand together: those are one bubble.
 */
export function blocks(view) {
  const found = [];
  let open = null;
  for (const row of drawn(view)) {
    const turn = MODEL_ROWS.has(row.kind) ? [row.stage, row.part, row.turn, row.segment].join("|") : null;
    if (turn !== null && turn === open) found.at(-1).push(row);
    else found.push([row]);
    open = turn;
  }
  return found;
}

/**
 * The timeline as trees, one for each block, keyed by the block's first row. The one line "The model is working"
 * comes last (AC-CN5.31).
 */
export function timeline(view, ui, nowMs) {
  const runs = new Set(view.rows.filter((row) => row.kind === "replay").map((row) => row.run)).size;
  const made = blocks(view).map((rows) => (MODEL_ROWS.has(rows[0].kind) ? modelRow(rows, ui) : rowTree(rows[0], view, ui, nowMs, runs)));
  return working(view) ? [...made, h("div", { key: WORKING, class: "row working" }, icon("spin"), "The model is working")] : made;
}

/**
 * DR-CN11: the timeline's header: the row count, and "Following" or "Device shows step N · Follow newest".
 * AC-CN1.36: while a person has picked a step, it says which step the device shows.
 */
export function header(view, ui, follow) {
  const count = h("span", { key: "count", class: "head-count" }, counted(blocks(view).length, "row", "rows"));
  const picked = ui.picked === null ? undefined : view.rows.find((row) => row.key === ui.picked && (row.kind === "step" || row.kind === "replay"));
  if (picked !== undefined) {
    return [
      count,
      h("span", { key: "device", class: "head-device" }, icon("eye"), `Device shows ${stepName(picked)}`),
      h("button", { key: "clear", class: "head-clear", type: "button", "data-do": "clear" }, "Follow newest"),
    ];
  }
  return follow.following ? [count, h("span", { key: "follow", class: "head-follow" }, icon("arrow-down"), "Following")] : [count];
}

/** AC-CN1.24: the floating pill, while the timeline doesn't follow: "Jump to latest · N new". */
export function jump(follow) {
  if (follow.following) return null;
  return h("button", { class: "jump", type: "button", "data-do": "latest" }, icon("arrow-down"), `Jump to latest · ${follow.fresh} new`);
}
