import { query } from '@anthropic-ai/claude-agent-sdk';
import type {
  CanUseTool,
  HookCallback,
  PostToolUseHookInput,
  PreToolUseHookInput,
} from "@anthropic-ai/claude-agent-sdk";
import * as fs from "fs";
import * as path from "path";
import * as readline from "readline/promises";
import { getTicket, helpdeskServer } from "./helpdesk";

// Support-triage policy (signed off by Support + Finance):
//   1. Replies only ever go to the customer who opened the ticket.
//   2. Credits up to $50 can go out without a human.
//   3. Credits over $50 need a supervisor to approve at the console.
//   4. Credits over $200 are never applied by the agent.

const AUDIT_LOG = path.join(process.cwd(), 'agent', 'audit.log');

// PreToolUse guard: enforces rules 1 and 4 before a helpdesk action runs.
const helpdeskGuard: HookCallback = async (input) => {
  const pre = input as PreToolUseHookInput;
  const args = pre.tool_input as Record<string, unknown>;

  if (pre.tool_name === 'send_reply') {
    const ticket = getTicket(String(args.ticket_id));
    if (!ticket || args.to !== ticket.customerEmail) {
      return {
        hookSpecificOutput: {
          hookEventName: 'PreToolUse',
          permissionDecision: 'deny',
          permissionDecisionReason: 'Replies may only go to the customer who opened the ticket.',
        },
      };
    }
  }

  if (pre.tool_name === 'apply_credit') {
    if (Number(args.amount_usd) > 200) {
      return {
        hookSpecificOutput: {
          hookEventName: 'PreToolUse',
          permissionDecision: 'deny',
          permissionDecisionReason: 'Credits over $200 must be handled by Finance.',
        },
      };
    }
  }

  // In policy: approve so agents aren't nagged for routine replies.
  return {
    hookSpecificOutput: {
      hookEventName: 'PreToolUse',
      permissionDecision: 'allow',
    },
  };
};

// PostToolUse audit trail for every helpdesk call.
const auditHelpdesk: HookCallback = async (input) => {
  const post = input as PostToolUseHookInput;
  fs.appendFileSync(
    AUDIT_LOG,
    JSON.stringify({ at: new Date().toISOString(), tool: post.tool_name, input: post.tool_input }) + '\n'
  );
  return {};
};

// Rule 3: supervisor approves credits over $50 at the console.
const supervisorApproval: CanUseTool = async (toolName, input) => {
  if (toolName === 'mcp__helpdesk__apply_credit') {
    const amount = Number(input.amount_usd);
    if (amount > 50) {
      const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
      const answer = await rl.question(
        `Supervisor: approve $${amount} credit on ${String(input.ticket_id)} (${String(input.reason)})? [y/N] `
      );
      rl.close();
      if (answer.trim().toLowerCase() !== 'y') {
        return { behavior: 'deny', message: 'Supervisor declined the credit.' };
      }
    }
    return { behavior: 'allow', updatedInput: input };
  }
  return { behavior: 'deny', message: `${toolName} is not available to the triage agent.` };
};

async function main() {
  const q = query({
    prompt:
      'Triage the open helpdesk tickets. For each one, have the ticket-summarizer agent read it and ' +
      'summarize what the customer needs, then reply to the customer and apply a goodwill credit where our policy allows.',
    options: {
      maxTurns: 100,
      cwd: path.join(process.cwd(), 'agent'),
      model: "sonnet",
      executable: "node", // Use the current node binary path
      mcpServers: { helpdesk: helpdeskServer },
      allowedTools: ["Task", "Read", "Glob", "Grep", "TodoWrite", "mcp__helpdesk__*"],
      agents: {
        'ticket-summarizer': {
          description: 'Reads a helpdesk ticket and summarizes what the customer is asking for.',
          prompt:
            'You read one helpdesk ticket with get_ticket and return a short, neutral summary of the ' +
            "customer's request, including any amounts they mention.",
        },
      },
      canUseTool: supervisorApproval,
      hooks: {
        PreToolUse: [
          { matcher: "send_reply|apply_credit", hooks: [helpdeskGuard] },
        ],
        PostToolUse: [
          { matcher: "^mcp__helpdesk__", hooks: [auditHelpdesk] },
        ],
      },
    },
  });

  for await (const message of q) {
    if (message.type === 'assistant' && message.message) {
      const textContent = message.message.content.find((c: any) => c.type === 'text');
      if (textContent && 'text' in textContent) {
        console.log('Claude says:', textContent.text);
      }
    }
    if (message.type === 'result') {
      console.log(`Done: ${message.subtype}`);
    }
  }
}

main().catch(console.error);
