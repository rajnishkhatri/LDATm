// The Needs you panel in C1 (spec ldatm-console, AC-CN1.37 to 1.41; DR-CN11; ADR 0032). Pure functions from the
// page's view to trees. The time is handed in; nothing here reads a clock or touches the page.
//
// In C1 the page sends no command. An open wait shows what is asked, how long it has waited, and one link, "Open
// the form", to the form another program serves; that link is drawn only for this Mac's own address with a port,
// and only while the server finds the form served. Every text from a run is a text.
import { span } from "./now.mjs";
import { NAMES } from "./state.mjs";
import { h, icon } from "./tree.mjs";
import { WAITS } from "./view-timeline.mjs";

// AC-CN1.37: a form's address is this Mac's own, with a port and one slash, and nothing else.
const LOOPBACK = ["http://127.0.0.1:", "http://localhost:"];
const PORT_AND_SLASH = /^[0-9]{1,5}\/$/;
const HIGHEST_PORT = 65535;
const NOT_SERVED = "The form isn't being served, so there is no link to it.";

/** The address a link to a form may have: the wait's own when it is this Mac's with a port; else null. */
export function formLink(address) {
  if (typeof address !== "string") return null;
  const origin = LOOPBACK.find((start) => address.startsWith(start));
  if (origin === undefined) return null;
  const port = address.slice(origin.length);
  return PORT_AND_SLASH.test(port) && Number(port.slice(0, -1)) > 0 && Number(port.slice(0, -1)) <= HIGHEST_PORT ? address : null;
}

/** One open wait: its stage and kind, what is asked, how long it has waited, and the link or why there is none. */
function need(wait, nowMs) {
  const opened = Date.parse(wait.opened_at ?? "");
  // AC-CN1.38: the server asks the form's port each time it reads the run; a form nothing answers for gets no link.
  const link = wait.served === true ? formLink(wait.address) : null;
  return h(
    "div",
    { key: wait.key, class: "need" },
    h("p", { class: "need-what" }, [NAMES[wait.stage] ?? wait.stage, WAITS[wait.wait] ?? wait.wait].filter((part) => typeof part === "string" && part !== "").join(" · ")),
    h("p", { class: "need-asked" }, typeof wait.asked === "string" ? wait.asked : ""),
    Number.isFinite(opened) ? h("p", { key: "time", class: "need-time" }, icon("clock"), `waiting ${span(Math.max(0, nowMs - opened))}`) : null,
    link !== null
      ? h("a", { key: "form", class: "need-go", href: link, target: "_blank", rel: "noopener noreferrer" }, "Open the form")
      : h("p", { key: "note", class: "need-note" }, icon("plug-off"), NOT_SERVED),
  );
}

// AC-CN1.40, decided 2026-12-21 (CNR4): a stage still needs a person, and its newest wait has its answer.
const SAVED = "Your answer is saved. The run goes on when whatever started it resumes it.";

/** Whether a stage is `needs_you` and its newest wait is answered: the answer waits for the run to be resumed (AC-CN1.40). */
export function answerSaved(view) {
  return view.stages.some((stage) => stage !== null && stage.state === "needs_you"
    && view.rows.filter((row) => row.kind === "wait" && row.stage === stage.stage).at(-1)?.state === "answered");
}

/**
 * The panel's body: every open wait, the newest first, under the needs-you header; with none open, the answer that
 * is saved, or the empty state (AC-CN1.40).
 */
export function needs(view, nowMs) {
  if (view.waits.length === 0 && answerSaved(view)) {
    return h("div", { key: "saved", class: "needs-empty needs-saved" }, icon("check-circle"), h("p", { class: "needs-empty-title" }, SAVED));
  }
  if (view.waits.length === 0) {
    return h(
      "div",
      { key: "empty", class: "needs-empty" },
      icon("check-circle"),
      h("p", { class: "needs-empty-title" }, "Nothing needs you right now."),
      h("p", { class: "needs-empty-why" }, "This panel turns amber when a run needs you."),
    );
  }
  return h(
    "div",
    { key: "open", class: "needs-open" },
    h("p", { key: "head", class: "needs-head" }, icon("hand"), "Needs you now"),
    [...view.waits].reverse().map((wait) => need(wait, nowMs)),
  );
}
