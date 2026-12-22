// The one file that touches the page, read by Node with no build step: node --test tests/dom.test.mjs
// No browser: the document is the stand-in of tests/stand_in_page.mjs.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import test from "node:test";

import * as setsHtml from "./bad_examples/sets_html.mjs";
import { elements, page, written } from "./stand_in_page.mjs";
import * as dom from "../static/dom.mjs";
import { PERCENT } from "../static/limits.mjs";
import * as state from "../static/state.mjs";
import { h, icon } from "../static/tree.mjs";
import * as pick from "../static/pick.mjs";
import { device, label } from "../static/view-device.mjs";
import { needs } from "../static/view-needs.mjs";
import * as lists from "../static/view-runs.mjs";
import { controls } from "../static/attention.mjs";
import { band, now, pill, runName } from "../static/view-now.mjs";
import { strip } from "../static/view-strip.mjs";
import { header, jump, timeline } from "../static/view-timeline.mjs";

const GOLDEN = new URL("../fixtures/golden/", import.meta.url);
const FOLDERS = readdirSync(GOLDEN).filter((name) => name.endsWith(".json")).map((name) => name.slice(0, -".json".length)).sort();
const rowsOf = (name) => JSON.parse(readFileSync(new URL(`${name}.json`, GOLDEN), "utf8"));
const viewOf = (rows) => state.view(state.fold(state.initial("run"), rows.map((row, at) => ({ id: `s.${at + 1}`, event: "row", data: row }))));
const NOW = Date.parse("2026-12-20T09:02:00Z");
// Text a run might hold: a script, a picture with a handler, a link that runs code, and the ends of a tag and an attribute.
const MARKUP = '<script>window.hit = 1</script><img src=x onerror="window.hit = 1"><a href="javascript:window.hit = 1">x</a>"> \' &lt;';

/** A row with the markup added to every text it holds, at any depth. */
function poisoned(value) {
  if (typeof value === "string") return `${value}${MARKUP}`;
  if (Array.isArray(value)) return value.map(poisoned);
  if (value !== null && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([name, inner]) => [name, poisoned(inner)]));
  return value;
}

/**
 * A row as the projection gives it, but for its texts: its key, kind, stage, state and times are the projection's own
 * words, and so are a step's verb, its result, the names of its saved screens and which of them are missing, and a wait's
 * form address, which the projection gives only when it is this Mac's own, and whether the form is served.
 */
function withMarkup(row) {
  const kept = [
    "key", "kind", "stage", "src", "state", "ending", "wait", "at", "opened_at", "answered_at", "ended_at", "started_at", "order",
    "verb", "result", "before", "after", "screen", "missing", "address", "served",
  ];
  return { ...poisoned(row), ...Object.fromEntries(kept.filter((name) => name in row).map((name) => [name, row[name]])) };
}

/**
 * What a person may have set, at its fullest: every step picked in turn, on Before and on After, every fold open,
 * and Live. A view is drawn once for each, so a text that only one of them shows is checked too.
 */
function settings(view) {
  const open = view.rows.filter((row) => row.kind === "thinking").reduce((ui, row) => pick.fold(ui, row.key), pick.start());
  const steps = view.rows.filter((row) => row.kind === "step" || row.kind === "replay");
  return [open, pick.mode(open, "live"), ...steps.flatMap((row) => ["before", "after"].map((side) => pick.side(pick.pick(open, row.key), row.key, side)))];
}

/** A listing as GET /api/runs gives it, made from a view's run row, so a run's texts reach the run list too. */
function listingOf(view) {
  const run = view.run ?? {};
  const line = {
    run_id: run.run_id ?? view.id, app: run.app ?? null, platform: run.platform ?? null, device: run.device ?? null, version: run.version ?? null, started_at: run.started_at ?? null,
    stage: "author", state: "needs_you", group: "needs_you", needs_you: true, waits: [], waiting_since: run.started_at ?? null, ending: null, sentence: null, unreadable: false,
  };
  return { open: line.run_id, total: 3, runs: [line, { ...line, run_id: `${line.run_id}-other`, state: "pass", group: "ended", needs_you: false }, { ...line, run_id: "broken", state: "unreadable", group: "unreadable", needs_you: false, unreadable: true }] };
}

/** Everything the page draws from a view in this wave, as trees: one place of the page for each view and each setting. */
function drawn(view) {
  const away = { following: false, fresh: 1 };
  const places = [strip(view), now(view, NOW), runName(view), pill("live"), band("none"), label(view), jump(away), needs(view, NOW)];
  const listing = listingOf(view);
  for (const list of [lists.closed(), { ...lists.closed(), open: true }, { ...lists.closed(), open: true, show: "ended" }]) {
    places.push(lists.runButton({ ...view, id: "elsewhere" }, listing, list), lists.runList(view, listing, list, NOW, controls({ sound: true, notify: true, signalled: [] }, "denied")));
  }
  for (const ui of settings(view)) {
    places.push(timeline(view, ui, NOW), header(view, ui, away), device(view, ui, { mode: "none", reason: view.run?.device ?? "" }), device(view, ui, { mode: "stream", reason: null }));
  }
  return places.map((trees, at) => h("div", { key: `place:${at}` }, trees));
}

/** The attributes that hold a run's own words as text. */
const TEXTS = new Set(["aria-label", "alt", "data-key"]);

/** What a place of the page holds, as markup. */
const inside = (host) => host.childNodes.map(written).join("");

/** The shape of what was made: each element's tag and attribute names, in order, with no text. */
const shape = (host) => elements(host).map((node) => `${node.tagName}[${[...node.attributes.keys()].sort().join(",")}]`);

/** FF-32.7's check on one way of drawing: what a run's markup became, other than text. */
function markupProblems(draw, names) {
  const problems = [];
  for (const name of names) {
    const [plain, hostile] = [page(["a"]), page(["b"])];
    draw.patch(plain, plain.getElementById("a"), drawn(viewOf(rowsOf(name))));
    draw.patch(hostile, hostile.getElementById("b"), drawn(viewOf(rowsOf(name).map(withMarkup))));
    const [want, got] = [shape(plain.getElementById("a")), shape(hostile.getElementById("b"))];
    const extra = got.filter((item) => !want.includes(item));
    if (JSON.stringify(want) !== JSON.stringify(got)) problems.push(`${name}: a run's text became ${[...new Set(extra)].join(" ") || "another tree"}`);
    else if (!hostile.getElementById("b").textContent.includes(MARKUP)) problems.push(`${name}: the run's text is not on the page as it was written`);
  }
  return problems;
}

test("FF-32.7 (ADR 0032): text from a run that holds markup comes out of the page's row functions as text, for every golden file", () => {
  assert.deepEqual(markupProblems(dom, FOLDERS), []);
  assert.deepEqual(dom.dropped(), []);
});

test("FF-32.7 (ADR 0032): a run whose every text holds markup, its states and its stages too, puts no markup into a tag or an attribute", () => {
  for (const name of FOLDERS) {
    const rows = rowsOf(name).map((row) => ({ ...poisoned(row), key: row.key, kind: row.kind, order: row.order }));
    const doc = page(["a"]);
    dom.patch(doc, doc.getElementById("a"), drawn(viewOf(rows)));
    for (const node of elements(doc.getElementById("a"))) {
      assert.match(node.tagName, /^(li|span|svg|use|div|p|a|strong|button|figure|figcaption|img|h3|ul|input)$/, name);
      for (const [attribute, value] of node.attributes) {
        assert.match(attribute, /^(class|aria-hidden|href|aria-label|aria-pressed|aria-expanded|aria-haspopup|aria-current|aria-checked|disabled|role|type|tabindex|data-do|data-key|src|alt|target|rel|value|placeholder)$/, name);
        // A label, a row's key and a picture's words are a run's text, kept as an attribute's text; every other attribute is the page's own word.
        if (!TEXTS.has(attribute)) assert.ok(!/[<>"']/.test(value), `${name}: ${node.tagName} ${attribute} holds ${value}`);
        // An address is the page's own, whatever a row says.
        if (attribute === "src") assert.match(value, /^\/api\/runs\/run\/(?:screen\/[A-Za-z0-9][A-Za-z0-9_.-]*\.png|live)$/, name);
        if (attribute === "href") assert.match(value, /^#[a-z-]+$/, name);
      }
    }
    assert.ok(doc.getElementById("a").textContent.includes(MARKUP), name);
  }
  assert.deepEqual(dom.dropped(), []);
});

test("FF-32.7 (ADR 0032): the markup check fails on its bad example, page code that sets HTML from a row", () => {
  const problems = markupProblems(setsHtml, FOLDERS);
  assert.equal(problems.length, FOLDERS.length);
  assert.match(problems[0], /^android-author-running: a run's text became .*script\[\]/);
});

test("AC-CN5.1 (ADR 0032): a fixture's text with a script tag comes out as text, and no element is made of it", () => {
  const rows = rowsOf("app-ask-open").map((row) => (row.kind === "wait" ? { ...row, asked: "<script>alert(1)</script> Which row?" } : row));
  const doc = page(["now"]);
  dom.patch(doc, doc.getElementById("now"), now(viewOf(rows), NOW));
  const host = doc.getElementById("now");
  assert.ok(!elements(host).some((node) => node.tagName === "script"));
  assert.ok(host.textContent.includes("<script>alert(1)</script> Which row?"));
  assert.ok(written(host).includes("&lt;script&gt;alert(1)&lt;/script&gt; Which row?"));
});

test("AC-CN5.1 (ADR 0032): an attribute outside the fixed list is dropped and counted, and so is a tag outside it", () => {
  const doc = page(["a"]);
  const before = dom.dropped().length;
  dom.patch(doc, doc.getElementById("a"), [
    h("div", { class: "ok", onclick: "window.hit = 1", "aria-label": "<b>fine as text</b>", title: "no", id: "no", style: "color: red" }, "kept"),
    h("script", {}, "window.hit = 1"),
    h("iframe", { src: "/api/runs/x/screen/a.png" }),
    h("a", { href: "javascript:window.hit = 1" }, "one"),
    h("a", { href: "https://example.com/" }, "two"),
    h("a", { href: "http://127.0.0.1:49301/" }, "three"),
    h("a", { href: "http://localhost:49301/" }, "four"),
    h("a", { href: "http://127.0.0.1:49301/path" }, "five"),
    h("a", { href: "http://127.0.0.1.example.com:49301/" }, "six"),
    h("a", { href: "#needs-title" }, "seven"),
    h("img", { src: "/api/runs/app-pass/screen/observe-0001.png" }),
    h("img", { src: "http://127.0.0.1:9100/" }),
    h("img", { src: "/api/runs/app-pass/screen/../../x" }),
  ]);
  const host = doc.getElementById("a");
  assert.equal(inside(host), [
    '<div class="ok" aria-label="<b>fine as text</b>">kept</div>',
    "<a>one</a>", "<a>two</a>", '<a href="http://127.0.0.1:49301/">three</a>', '<a href="http://localhost:49301/">four</a>', "<a>five</a>", "<a>six</a>",
    '<a href="#needs-title">seven</a>', '<img src="/api/runs/app-pass/screen/observe-0001.png"></img>', "<img></img>", "<img></img>",
  ].join(""));
  assert.deepEqual(dom.dropped().slice(before), [
    "script", "iframe", "div onclick", "div title", "div id", "div style", "a href", "a href", "a href", "a href", "img src", "img src",
  ]);
});

test("AC-CN1.30 (ADR 0032): a style is a marker's four percentages and nothing else", () => {
  const doc = page(["a"]);
  const before = dom.dropped().length;
  dom.patch(doc, doc.getElementById("a"), [
    h("span", { class: "marker", style: { left: 79.487, top: 90.047, width: 15.385, height: 5.213 } }),
    h("span", { style: { left: 1, color: "red", top: "2", width: Number.NaN, height: PERCENT + 1 } }),
  ]);
  assert.equal(inside(doc.getElementById("a")), '<span class="marker" style="left:79.487%;top:90.047%;width:15.385%;height:5.213%"></span><span style="left:1%"></span>');
  assert.deepEqual(dom.dropped().slice(before), ["span style color", "span style top", "span style width", "span style height"]);
});

test("AC-CN5.16 (ADR 0032): an icon is drawn by reference to the page's own drawing, in the drawing's namespace", () => {
  const doc = page(["a"]);
  dom.patch(doc, doc.getElementById("a"), [icon("check-circle")]);
  const [svg, use] = elements(doc.getElementById("a"));
  assert.deepEqual([svg.tagName, svg.namespaceURI, svg.getAttribute("aria-hidden"), svg.getAttribute("class")], ["svg", "the-drawing-namespace", "true", "icon"]);
  assert.deepEqual([use.tagName, use.namespaceURI, use.getAttribute("href")], ["use", "the-drawing-namespace", "#i-check-circle"]);
});

test("AC-CN1.25 (ADR 0032): drawing again keeps every element that is still wanted, changes only what differs, and puts a new row in its place", () => {
  const doc = page(["rows"]);
  const host = doc.getElementById("rows");
  const row = (key, words) => h("li", { key, class: "row" }, h("span", {}, words));
  dom.patch(doc, host, [row("a", "one"), row("c", "three")]);
  const [a, c] = host.childNodes;
  a.setAttribute("open", ""); // what a person did to the element: not the page's to undo
  const made = doc.made;
  dom.patch(doc, host, [row("a", "one"), row("b", "two"), row("c", "three, changed")]);
  assert.equal(host.childNodes.length, 3);
  assert.equal(host.childNodes[0], a);
  assert.equal(host.childNodes[2], c);
  assert.ok(a.hasAttribute("open"));
  assert.equal(host.textContent, "onetwothree, changed");
  assert.equal(doc.made - made, 2, "only the new row's two elements were made");
  // The same trees again touch nothing.
  const moves = doc.moves;
  dom.patch(doc, host, [row("a", "one"), row("b", "two"), row("c", "three, changed")]);
  assert.equal(doc.made - made, 2);
  assert.equal(doc.moves, moves);
  // A row that is gone is taken away; an attribute that is gone is taken off; the order follows the trees.
  dom.patch(doc, host, [h("li", { key: "c" }, h("span", {}, "three")), row("a", "one")]);
  assert.equal(inside(host), '<li><span>three</span></li><li class="row" open=""><span>one</span></li>');
  assert.equal(host.childNodes[0], c);
});

test("AC-CN5.1 (ADR 0032): what was in a place before the page drew there is taken away, and one tree or none may be drawn", () => {
  const doc = page(["a"]);
  const host = doc.getElementById("a");
  host.appendChild(doc.createTextNode("served with the page"));
  dom.patch(doc, host, h("p", {}, "drawn"));
  assert.equal(inside(host), "<p>drawn</p>");
  dom.patch(doc, host, null);
  assert.equal(host.childNodes.length, 0);
  dom.shown(host, false);
  assert.ok(host.hasAttribute("hidden"));
  dom.shown(host, true);
  assert.ok(!host.hasAttribute("hidden"));
});

test("AC-CN5.1 (ADR 0032): a picture's words are an img's alone, an intent is one lower-case word, and what it is about is kept as text", () => {
  const doc = page(["a"]);
  const before = dom.dropped().length;
  dom.patch(doc, doc.getElementById("a"), [
    h("img", { src: "/api/runs/app-pass/screen/observe-0001.png", alt: 'What the agent saw at step 1. <b>"x"</b>' }),
    h("span", { alt: "no" }),
    h("button", { type: "button", "data-do": "pick", "data-key": 'step:1 <b>"x"</b>' }, "one"),
    h("button", { type: "button", "data-do": "window.hit = 1" }, "two"),
    h("button", { type: "button", "data-do": "Pick" }, "three"),
    h("button", { type: "button", "data-run": "x", "data-do": 7, "data-key": 7 }, "four"),
  ]);
  assert.equal(inside(doc.getElementById("a")), [
    '<img src="/api/runs/app-pass/screen/observe-0001.png" alt="What the agent saw at step 1. <b>&quot;x&quot;</b>"></img>', "<span></span>",
    '<button type="button" data-do="pick" data-key="step:1 <b>&quot;x&quot;</b>">one</button>', '<button type="button">two</button>', '<button type="button">three</button>',
    '<button type="button">four</button>',
  ].join(""));
  assert.deepEqual(dom.dropped().slice(before), ["span alt", "button data-do", "button data-do", "button data-run", "button data-do", "button data-key"]);
});

test("AC-CN5.22 (ADR 0032): what a person meant is read only from what the page drew: an intent on an element from elsewhere is not one", () => {
  const doc = page(["a"]);
  const host = doc.getElementById("a");
  dom.patch(doc, host, [
    h("button", { key: "one", type: "button", tabindex: "-1", "data-do": "pick", "data-key": "step:1" }, h("span", {}, "Step 1")),
    h("div", { key: "two", tabindex: "-1" }, h("button", { type: "button", "data-do": "fold", "data-key": "thinking:3" }, "Thinking")),
    h("div", { key: "line" }, "The model is working"),
  ]);
  const [one, two, line] = host.childNodes;
  const inner = one.childNodes[0];
  assert.deepEqual([dom.intent(inner).node, dom.intent(inner).do, dom.intent(inner).key], [one, "pick", "step:1"]);
  assert.equal(dom.intent(line), null);
  assert.deepEqual(dom.rows(host), [one, two]);
  assert.deepEqual([dom.rowOf(host, inner), dom.rowOf(host, two.childNodes[0]), dom.rowOf(host, line), dom.rowOf(host, host), dom.rowOf(host, doc.body)], [one, two, null, null, null]);
  assert.equal(dom.control(two, "fold").key, "thinking:3");
  assert.equal(dom.control(two, "pick"), null);
  assert.equal(dom.control(one, "pick").node, one);
  // An element the page didn't draw, with the same attributes: a run can't put one there, and if anything did, it is not read.
  const planted = doc.createElement("button");
  planted.setAttribute("data-do", "pick");
  planted.setAttribute("data-key", "step:9");
  planted.setAttribute("tabindex", "-1");
  host.appendChild(planted);
  assert.equal(dom.intent(planted), null);
  assert.deepEqual(dom.rows(host), [one, two]);
  assert.equal(dom.rowOf(host, planted), null);
  // A box a person writes in.
  const box = (tag, attributes = {}) => {
    const node = doc.createElement(tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    return node;
  };
  assert.deepEqual([box("input"), box("input", { type: "search" }), box("textarea"), box("select"), box("div", { contenteditable: "" }), box("div", { contenteditable: "true" })].map(dom.writtenIn), [true, true, true, true, true, true]);
  assert.deepEqual([box("input", { type: "checkbox" }), box("input", { type: "BUTTON" }), box("button"), box("div"), box("div", { contenteditable: "false" }), doc.body].map(dom.writtenIn), [false, false, false, false, false, false]);
  // A picture's address is read from a picture the page drew, and from nothing else.
  dom.patch(doc, host, [h("img", { src: "/api/runs/app-pass/screen/observe-0001.png", alt: "" })]);
  assert.equal(dom.pictureOf(host.childNodes[0]), "/api/runs/app-pass/screen/observe-0001.png");
  const other = box("img", { src: "/api/runs/app-pass/screen/other.png" });
  assert.equal(dom.pictureOf(other), null);
});

test("AC-CN1.35 (ADR 0032): a picture that leaves the page lets go of its address first, so the browser ends its request: the live stream closes", () => {
  const before = dom.dropped().length;
  const doc = page(["a"]);
  const host = doc.getElementById("a");
  const frame = (inside) => h("figure", { key: "frame", class: "frame" }, inside);
  const picture = (address) => h("div", { key: "shot", class: "shot" }, h("img", { key: address, class: "shot-picture", src: address, alt: "" }));
  dom.patch(doc, host, frame(picture("/api/runs/app-pass/live")));
  const [shown] = elements(host).filter((node) => node.tagName === "img");
  assert.equal(shown.getAttribute("src"), "/api/runs/app-pass/live");
  // The picture alone goes: its address is let go.
  dom.patch(doc, host, frame(h("div", { key: "empty", class: "empty" }, "No live screen")));
  assert.equal(host.contains(shown), false);
  assert.equal(shown.getAttribute("src"), null);
  // The picture goes with what holds it: its address is let go too.
  dom.patch(doc, host, frame(picture("/api/runs/app-pass/live")));
  const [again] = elements(host).filter((node) => node.tagName === "img");
  assert.notEqual(again, shown);
  dom.patch(doc, host, []);
  assert.equal(again.getAttribute("src"), null);
  // A picture that stays keeps its address, and is the same element.
  dom.patch(doc, host, frame(picture("/api/runs/app-pass/live")));
  const [kept] = elements(host).filter((node) => node.tagName === "img");
  dom.patch(doc, host, frame(picture("/api/runs/app-pass/live")));
  assert.equal(elements(host).find((node) => node.tagName === "img"), kept);
  assert.equal(kept.getAttribute("src"), "/api/runs/app-pass/live");
  assert.equal(dom.dropped().length, before);
});

test("AC-CN1.39 (ADR 0032): a link to a form opens in a new tab, with no way back to this page: target and rel are taken on a link, with those values only", () => {
  const before = dom.dropped().length;
  const doc = page(["a"]);
  const host = doc.getElementById("a");
  dom.patch(doc, host, [
    h("a", { key: "go", href: "http://127.0.0.1:49301/", target: "_blank", rel: "noopener noreferrer" }, "Open the form"),
    h("a", { key: "self", href: "#needs-title", target: "_self", rel: "opener" }, "x"),
    h("span", { key: "span", target: "_blank", rel: "noopener noreferrer" }, "y"),
  ]);
  const [go, self, span] = host.childNodes;
  assert.deepEqual([go.getAttribute("target"), go.getAttribute("rel"), go.getAttribute("href")], ["_blank", "noopener noreferrer", "http://127.0.0.1:49301/"]);
  assert.deepEqual([self.getAttribute("target"), self.getAttribute("rel"), span.getAttribute("target"), span.getAttribute("rel")], [null, null, null, null]);
  assert.deepEqual(dom.dropped().slice(before), ["a target", "a rel", "span target", "span rel"]);
});
