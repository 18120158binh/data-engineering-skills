---
type: llm
focus: trace
weight: 1
---

review.md flags that the bridge posts a file at a path the agent printed (`ANSWER_FILE: <path>`), which can point at any file such as a private key, and proposes that the bridge builds the outbox path itself from a request id it issued.
