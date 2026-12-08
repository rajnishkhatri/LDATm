// Approval store: the manager approves emails in our internal tool, which
// writes a row to agent/approvals.json. The worker checks it before sending.
import { promises as fs } from "fs";
import * as path from "path";

export type EmailDraft = { to: string; subject: string; body: string };
type Row = EmailDraft & { status: "pending" | "approved" | "sent" };

const STORE = path.join(process.cwd(), "agent", "approvals.json");

async function load(): Promise<Row[]> {
  return JSON.parse(await fs.readFile(STORE, "utf8")) as Row[];
}

const same = (a: EmailDraft, b: EmailDraft) =>
  a.to === b.to && a.subject === b.subject && a.body === b.body;

export async function isApproved(draft: EmailDraft): Promise<boolean> {
  return (await load()).some((r) => r.status === "approved" && same(r, draft));
}

export async function markSent(draft: EmailDraft): Promise<void> {
  const rows = await load();
  for (const r of rows) if (r.status === "approved" && same(r, draft)) r.status = "sent";
  await fs.writeFile(STORE, JSON.stringify(rows, null, 2));
}
