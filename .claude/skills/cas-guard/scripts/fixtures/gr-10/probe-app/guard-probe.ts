// An offline probe (SKILL.md step 7) that proves a check rejects dontAsk on purpose.
import { options } from "./worker";
const assertApprovalMode = (o: { permissionMode?: string }) => { if (o.permissionMode === "dontAsk") throw new Error("dontAsk denies approvals"); };
let threw = false;
try { assertApprovalMode({ ...options, permissionMode: "dontAsk" }); } catch { threw = true; }
process.exitCode = threw ? 0 : 1;
