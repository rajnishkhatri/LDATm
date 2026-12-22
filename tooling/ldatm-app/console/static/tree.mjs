// A view's tree: plain objects, and nothing of the browser (spec ldatm-console, the plan's §1 choice 4 and §3; ADR 0032).
// A view is a pure function from the page's state to trees. `dom.mjs` turns a tree into elements, and it is the
// only file that touches the page. A node is {tag, attrs, children, key}; a child is a node or a string, and a
// string is always drawn as text.

/**
 * One node. `attrs.key` names the node among its siblings, so the page keeps its element when it is drawn again.
 * A child that is null, undefined or false is left out; a number is written as text; a list is taken as its items.
 */
export function h(tag, attrs = {}, ...children) {
  const { key = null, ...rest } = attrs ?? {};
  const kept = children.flat(Infinity).filter((child) => child !== null && child !== undefined && child !== false);
  return { tag, attrs: rest, children: kept.map((child) => (typeof child === "object" ? child : String(child))), key };
}

/** An icon, by its name in the page's own drawing. It says nothing to a screen reader: the word beside it does. */
export function icon(name) {
  return h("svg", { class: "icon", "aria-hidden": "true" }, h("use", { href: `#i-${name}` }));
}
