// A comment: permissionMode: "bypassPermissions", canUseTool, sandbox: { enabled: true }
/* hooks: { PreToolUse: [{ hooks: [() => ({ permissionDecision: "deny" })] }] } */
const re = /permissionMode: "bypassPermissions"/g;
const t = `sandbox: { enabled: true } ${ "x" + `inner ${1}` } disallowedTools: ["Write(x)"]`;
export const View = () => <div><b>bold</b> it is fine</div>;
const ratio = 4 / 2 / 1;
export const options = { permissionMode: "dontAsk", allowedTools: ["Read"] };
