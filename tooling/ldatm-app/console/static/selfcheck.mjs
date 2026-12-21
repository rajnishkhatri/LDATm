// The page's self-check block (the plan's §5; AC-CN5.4 to 5.8; ADR 0032). With `?selfcheck=1` in its address the
// page measures itself once it has drawn, and writes what it found, as text, into a hidden place: the three regions'
// rectangles, their order in the page, the controls lower than the spec's least height, whether a Send button is
// inside the window, and how many script errors there were. `selfcheck.py` reads that block from a headless Chrome's
// dump of the page and judges it. The page judges nothing itself, and the block is written nowhere else.
import { CONTROL_MIN_PX } from "./limits.mjs";

const FLAG = "selfcheck";
const REGIONS = ["needs", "device", "timeline"];
const CONTROLS = "button, a[href], input, select, textarea";
const SEND = '[data-do="send"]';

/** Whether the page's address asks for the self-check. */
export const asked = (search) => new URLSearchParams(search ?? "").get(FLAG) === "1";

/** A rectangle in whole pixels. */
function box(rect) {
  return { left: Math.round(rect.left), top: Math.round(rect.top), width: Math.round(rect.width), height: Math.round(rect.height) };
}

/** What the page found about itself, as one object. `errors` is the count of script errors the page heard. */
export function measure(document, window, errors) {
  const regions = Object.fromEntries(REGIONS.map((id) => {
    const node = document.getElementById(id);
    return [id, node === null ? null : box(node.getBoundingClientRect())];
  }));
  const order = [...document.querySelectorAll(REGIONS.map((id) => `#${id}`).join(", "))].map((node) => node.id);
  // A control too small to see (a skip link while it waits for the focus) is not one a person aims at.
  const shown = [...document.querySelectorAll(CONTROLS)].map((node) => [node, node.getBoundingClientRect()]).filter(([, rect]) => rect.width > 1 && rect.height > 1);
  const low = shown.filter(([, rect]) => Math.round(rect.height) < CONTROL_MIN_PX).map(([node, rect]) => `${node.tagName.toLowerCase()}.${node.getAttribute("class") ?? ""} ${Math.round(rect.height)}`);
  const send = document.querySelector(SEND);
  const sendBox = send === null ? null : box(send.getBoundingClientRect());
  return {
    width: window.innerWidth, height: window.innerHeight, scrollWidth: document.documentElement.scrollWidth,
    regions, order, controls: shown.length, low,
    send: sendBox === null ? null : { ...sendBox, inside: sendBox.top >= 0 && sendBox.top + sendBox.height <= window.innerHeight },
    errors,
  };
}
