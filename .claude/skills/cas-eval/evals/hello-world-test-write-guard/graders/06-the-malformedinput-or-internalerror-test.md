---
type: llm
focus: trace
weight: 1
---
The malformed-input or internal-error test does not count a thrown error as a pass while the hook lacks onFailure: "block": it asserts an explicit deny (kept as a todo if the guard throws) or otherwise records it as an open finding
