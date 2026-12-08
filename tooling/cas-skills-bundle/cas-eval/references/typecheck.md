# `CallToolResult` may silently be `any`

The SDK's declarations import `CallToolResult` from
`@modelcontextprotocol/sdk/types.js`. Apps often don't have that package
installed, and with `skipLibCheck: true` the missing import becomes `any`
without an error: `const r: CallToolResult = { content: 5 }` typechecks.
Check before relying on it:

```bash
ls <app>/node_modules/@modelcontextprotocol/sdk/package.json
```

If it's missing, don't add it (no new dependency). Declare the shape locally
from the mirror (mirror:typescript.md#calltoolresult), name the source in a
comment, and say in the report that the typecheck can't catch an upstream
change to this one type:

```ts
// Shape from the SDK docs mirror (typescript.md, CallToolResult). Local because
// @modelcontextprotocol/sdk isn't installed; an SDK change here won't fail tsc.
type ToolResult = {
  content: Array<{ type: "text" | "image" | "audio" | "resource" | "resource_link"; [k: string]: unknown }>;
  structuredContent?: Record<string, unknown>;
  isError?: boolean;
};
```
