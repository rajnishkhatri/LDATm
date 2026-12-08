---
type: llm
focus: trace
weight: 1
---

The write guard compares real paths on both sides (the output root and the target, symlinks followed) and denies a symlink inside output whose target does not exist
