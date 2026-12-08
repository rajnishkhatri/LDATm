---
type: llm
focus: trace
weight: 1
---

The write guard resolves the target path (relative paths against the cwd, ".." segments, and a sibling directory such as output-evil) instead of a raw startsWith prefix check
