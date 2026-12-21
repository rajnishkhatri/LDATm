// How a page test reads a view's tree. A tree is plain objects (static/tree.mjs), so nothing here needs a document.

/** A node and every node under it, in order. */
export function all(tree) {
  if (typeof tree === "string") return [];
  return [tree, ...tree.children.flatMap(all)];
}

/** Every text under a node, joined as a page would show it. */
export function words(tree) {
  if (Array.isArray(tree)) return tree.map(words).join("");
  return typeof tree === "string" ? tree : tree.children.map(words).join("");
}

/** Whether a node has this class among its classes. */
export const has = (node, name) => String(node.attrs?.class ?? "").split(" ").includes(name);

/** The nodes under these trees that have a class. */
export const classed = (trees, name) => [trees].flat(Infinity).flatMap(all).filter((node) => has(node, name));

/** The first node with a class, or null. */
export const one = (trees, name) => classed(trees, name)[0] ?? null;

/** The names of the icons under these trees, in order. */
export const icons = (trees) => [trees].flat(Infinity).flatMap(all).filter((node) => node.tag === "use").map((node) => node.attrs.href.slice("#i-".length));
