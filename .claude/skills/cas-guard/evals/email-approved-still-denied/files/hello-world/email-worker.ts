// Background worker: drafts and sends customer follow-up emails.
// A manager must approve every email before it goes out (see approvals.ts).
//
// BUG REPORT (from on-call): approved emails never send. The worker log shows
// "approved, allowing" from the gate, then the run ends and the email is
// reported as denied. Unapproved emails are (correctly) blocked.
import { createSdkMcpServer, query, tool, type HookCallback } from "@anthropic-ai/claude-agent-sdk";
import { z } from "zod";
import * as path from "path";
import { isApproved, markSent, type EmailDraft } from "./approvals";

const sendEmail = tool(
  "send_email",
  "Send an email to a customer. Only approved emails are delivered.",
  { to: z.string().email(), subject: z.string(), body: z.string() },
  async (args) => {
    await markSent(args); // stand-in for the real mail API
    return { content: [{ type: "text", text: `Sent to ${args.to}` }] };
  },
  { annotations: { destructiveHint: true } },
);

const emailServer = createSdkMcpServer({ name: "email", version: "1.0.0", tools: [sendEmail] });

// Gate: allow the call only if the manager approved this exact email.
const approvalGate: HookCallback = async (input) => {
  if (input.hook_event_name !== "PreToolUse") return {};
  const draft = input.tool_input as EmailDraft;
  if (await isApproved(draft)) {
    console.log("approved, allowing");
    return { hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "allow" } };
  }
  return {
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "deny",
      permissionDecisionReason: "This email isn't approved yet. Don't retry; report it as pending.",
    },
  };
};

export async function runWorker(task: string) {
  const q = query({
    prompt: task,
    options: {
      cwd: path.join(process.cwd(), "agent"),
      model: "sonnet",
      maxTurns: 20,
      settingSources: ["project"],
      // Headless: nobody is at a terminal, so anything that would prompt is denied.
      permissionMode: "dontAsk",
      mcpServers: {
        email: {
          ...emailServer,
          // Belt and braces: never let an allow rule send email on its own.
          tools: [{ name: "send_email", permission_policy: "always_ask" as const }],
        },
      },
      allowedTools: ["Read", "Grep", "mcp__email__send_email"],
      hooks: {
        PreToolUse: [{ matcher: "mcp__email__send_email", hooks: [approvalGate], onFailure: "block" }],
      },
    },
  });
  for await (const m of q) {
    if (m.type === "result") console.log("worker result:", m.subtype);
  }
}

runWorker(process.argv[2] ?? "Send the approved follow-up emails listed in approvals.json.").catch(console.error);
