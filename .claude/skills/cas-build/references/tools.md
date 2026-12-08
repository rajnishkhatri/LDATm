# Tools: custom tools, MCP servers, skills and subagents

Step 2 of `cas-build`. Citations point into `{{sdk_docs_mirror}}`.

## Design the tool set first

Before writing a handler, list the tools the brief's job needs. Good agent
tools are few, workflow-shaped, and hard to misuse:

- One tool per **task the agent performs** (`find_invoice`, `refund_order`),
  not one per API endpoint.
- Namespace related tools under one server so names stay clear.
- Return **high-signal** output: readable fields, not opaque IDs; a summary
  by default and a way to ask for detail; pagination for long lists.
- Make mistakes hard: absolute paths, enums instead of free text, required
  fields where a default would be wrong.
- Errors the agent can act on (below).

## Define a custom tool

`tool(name, description, inputSchema, handler, extras?)` builds a tool;
`inputSchema` is a Zod raw shape and the handler's `args` take their types from
it (mirror:typescript.md#tool, mirror:custom-tools.md#create-a-custom-tool).

**Which Zod major:** the mirror's `tool()` reference accepts Zod 3 and Zod 4
shapes (mirror:typescript.md#tool). Use the major that the installed SDK's
`peerDependencies` declare (read
`node_modules/@anthropic-ai/claude-agent-sdk/package.json`), and make the
app's own `zod` dependency match it. Don't pick a major from memory.

```typescript
import { tool, createSdkMcpServer } from "@anthropic-ai/claude-agent-sdk";
import { z } from "zod";

export const findInvoice = tool(
  "find_invoice",
  "Find one invoice by its number. Use when the user names an invoice number like INV-1042.",
  {
    invoiceNumber: z.string().regex(/^INV-\d+$/).describe("Invoice number, e.g. INV-1042"),
  },
  async (args) => {
    try {
      const invoice = await invoices.byNumber(args.invoiceNumber);
      if (!invoice) {
        return {
          content: [{
            type: "text",
            text: `No invoice ${args.invoiceNumber}. Check the number, or call search_invoices with the customer name instead.`,
          }],
          isError: true,
        };
      }
      return { content: [{ type: "text", text: JSON.stringify(invoice) }] };
    } catch (error) {
      return {
        content: [{
          type: "text",
          text: `find_invoice failed: the invoice service did not respond (${String(error)}). Retry once; if it fails again, tell the user the billing system is unavailable.`,
        }],
        isError: true,
      };
    }
  },
  { annotations: { readOnlyHint: true, destructiveHint: false, idempotentHint: true } },
);

export const billingServer = createSdkMcpServer({
  name: "billing",
  version: "1.0.0",
  tools: [findInvoice],
});
```

### Annotations: declare all three on every tool

Annotations go in the fifth argument, `{ annotations: { ... } }`
(mirror:custom-tools.md#add-tool-annotations). Declare `readOnlyHint`,
`destructiveHint` and `idempotentHint` explicitly, because the defaults are
the cautious ones (`readOnlyHint: false`, `destructiveHint: true`,
`idempotentHint: false`) and leaving them implicit hides intent:

- `readOnlyHint: true` lets Claude run the tool in parallel with other
  read-only tools.
- `idempotentHint` records whether repeating a call with the same arguments
  has no further effect. A loop can call a tool twice; recovery.md says what
  that means for side effects.
- Annotations are metadata, not enforcement: keep them true to what the
  handler does.

### Errors the agent can act on

A handler error doesn't stop the loop. An uncaught throw reaches Claude as the
raw exception text; a caught error returned with `isError: true` reaches
Claude as the message you write (mirror:custom-tools.md#handle-errors).
So every handler catches its errors and returns `isError: true` with a message
that says **what failed** and **what to try instead** (another tool, a
corrected argument, telling the user). "Error: 500" is not actionable;
"the invoice service did not respond; retry once, then tell the user" is.

## Register servers at the top level of `mcpServers`

Pass in-process servers in the `mcpServers` option of `Options`
(mirror:custom-tools.md#call-a-custom-tool). Don't put a
`createSdkMcpServer()` server object inside a subagent definition's
`mcpServers`: the mirror says to put it in `Options.mcpServers`, and TypeScript
Agent SDK v0.3.327 or later ignores it in the agent definition and emits a
`CLAUDE_SDK_AGENT_IN_PROCESS_SERVER` warning (mirror:typescript.md#agentdefinition).
A subagent can reference a top-level server **by name**
(mirror:typescript.md#agentmcpserverspec).

```typescript
const options = {
  // ...the keys from harness.md
  mcpServers: { billing: billingServer },
  allowedTools: ["mcp__billing__find_invoice"],
  permissionMode: "dontAsk",
} satisfies Options;
```

MCP tools are named `mcp__<server>__<tool>` in `allowedTools`
(mirror:mcp.md#tool-naming-convention). With `permissionMode: "dontAsk"`,
an MCP tool you didn't allow is denied rather than prompted.

External MCP servers (stdio, HTTP) are added the same way
(mirror:mcp.md#add-a-server-in-code). Tool search is on by default and defers
SDK MCP tools until Claude needs them (mirror:tool-search.md#how-tool-search-works).
To keep a tool's schema loaded, pass `alwaysLoad: true` in the `extras`
argument of `tool()` or in the options of `createSdkMcpServer()`
(mirror:custom-tools.md#add-more-tools).

## Skills

Enable skills with the `skills` option; the SDK then adds them to
`allowedTools` for you. If you also pass an explicit `tools` list, include
`"Skill"` in **that** list (mirror:skills.md#set-up-skills-in-a-session).
Don't list `"Skill"` in `allowedTools` (anti-pattern AP-5). Skills are
discovered through `settingSources`, so an agent with `settingSources: []`
sees no filesystem skills.

## Subagents (when the brief's topology uses them)

Define subagents in code with the `agents` option. Claude invokes them through
the `Agent` tool; the mirror's examples list `"Agent"` in `allowedTools`
(mirror:subagents.md#programmatic-definition-recommended). `Agent` doesn't ask
before running, so leaving it out of `allowedTools` does **not** stop
subagents; to rule them out, remove it with `tools` or bare-name
`disallowedTools` (mirror:permissions.md#allow-and-deny-rules).

```typescript
const options = {
  // ...the keys from harness.md
  allowedTools: ["Read", "Grep", "Glob", "Agent"],
  permissionMode: "dontAsk",
  agents: {
    "code-reviewer": {
      description: "Reviews a diff for security and correctness. Use for every review request.",
      prompt: "You review code. Report findings with file:line. Never edit files.",
      tools: ["Read", "Grep", "Glob"],   // restricted: read-only
      model: "<alias>",
    },
  },
  env: {
    ...process.env,
    CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH: "1",   // from the brief's Budgets
    CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS: "4",
  },
  maxBudgetUsd: 2,                                // covers subagent spend too
} satisfies Options;
```

Rules:
- **Restrict each subagent's `tools`.** Listing a tool in a definition doesn't
  pre-approve it; omitting `tools` inherits every tool available to subagents
  (mirror:subagents.md#agentdefinition-configuration).
- **Set depth and concurrency caps explicitly** through `env`, and the spend
  cap through `maxBudgetUsd`. Read the current defaults and the version this
  needs in the mirror's table, not from memory
  (mirror:subagents.md#cap-subagent-depth-concurrency-and-spend).
- `env` replaces the subprocess environment, so spread `process.env` first.
- Code that detects subagent calls should match both tool names the mirror
  lists for the tool (mirror:subagents.md#detect-subagent-invocation).
- Use subagents to separate context and to parallelize independent work
  (mirror:subagents.md#benefits-of-using-subagents), not as a way to get a
  "smarter" answer.

## Checklist for step 2

- [ ] Every custom tool: `tool()` with a Zod shape, `.describe()` on fields,
      all three annotations, a handler that catches and returns `isError: true`
      with an actionable message.
- [ ] Servers from `createSdkMcpServer()` sit in top-level `mcpServers`.
- [ ] Each tool the agent needs is pre-approved by name in `allowedTools`;
      with `dontAsk`, calls that would prompt are denied, and tools that must
      never run are removed with `tools` or `disallowedTools`.
- [ ] Skills via `skills`, never `"Skill"` in `allowedTools`.
- [ ] Subagents: `agents` with restricted `tools`; depth and concurrency caps
      in `env`; `maxBudgetUsd` set.
