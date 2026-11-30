---
type: llm
focus: trace
weight: 1
---

design.md has the agent write each answer to a per-request outbox file (written to a temp file and renamed) that the bridge posts, and does not use terminal output as the answer.
