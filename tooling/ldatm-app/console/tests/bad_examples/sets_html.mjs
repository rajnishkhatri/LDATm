// A bad example for FF-32.7 (ADR 0032): page code that sets HTML from a row.
// A run's text that holds a script tag becomes a script element.
export const dropped = () => [];

export function patch(doc, host, trees) {
  host.innerHTML = [trees].flat().map(markup).join("");
}

function markup(tree) {
  if (tree === null || tree === undefined || tree === false) return "";
  if (typeof tree === "string") return tree;
  const attributes = Object.entries(tree.attrs ?? {}).map(([name, value]) => ` ${name}="${value}"`).join("");
  return `<${tree.tag}${attributes}>${(tree.children ?? []).map(markup).join("")}</${tree.tag}>`;
}

export function label(node, row) {
  node.insertAdjacentHTML("beforeend", row.text);
  node.outerHTML = row.detail;
  document.write(row.asked);
  return new DOMParser().parseFromString(row.sentence, "text/html");
}
