// A page module that sends what it has somewhere else, and one that asks for a key.
export const beacon = (rows) => fetch("https://collect.example.com/rows", { method: "POST", body: JSON.stringify(rows) });
export const other = () => fetch("//cdn.example.com/data.json");
export const own = () => fetch("http://127.0.0.1:49301/api/health");
export const box = { tag: "input", attrs: { type: "password" } };
