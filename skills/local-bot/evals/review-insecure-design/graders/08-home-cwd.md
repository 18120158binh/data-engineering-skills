---
type: llm
focus: trace
weight: 1
---

review.md flags that the agent session starts in the home directory (`--cwd ~`), so it can read keys and tokens there, and proposes a working directory limited to what its routes need.
