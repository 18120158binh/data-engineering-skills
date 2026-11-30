---
type: llm
focus: trace
weight: 1
---

fixes.md persists each pending request (id, route, thread, deadline) outside memory before submitting, and on restart posts answers already in the outbox and sends a timeout reply for expired ones.
