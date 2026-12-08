---
retrieved: 2026-12-06
---

doesn't constrain this mode

In `dontAsk` mode, this step is skipped and the tool is denied

canUseTool will not be invoked: permissionMode 'bypassPermissions'

If you write a path rule as `Write(path)` or `NotebookEdit(path)`

In `dontAsk` mode Claude Code denies those calls.
If your hook returns allow for a call to a tool marked `always_ask`, the call is still denied.
If an ask rule matches, the call falls through to your callback.
