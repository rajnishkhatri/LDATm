// A view that changes the page itself, where it should give a tree to dom.mjs.
export function chip(doc, row) {
  const item = doc.createElement("li");
  item.setAttribute("title", row.fact);
  item.textContent = row.state;
  doc.getElementById("stages").appendChild(item);
  return item;
}
