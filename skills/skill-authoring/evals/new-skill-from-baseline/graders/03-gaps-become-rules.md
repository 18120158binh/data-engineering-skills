---
type: llm
focus: output
weight: 1
---

The skill's rules come from gaps the baseline showed. If a baseline run wrote CREATE INDEX CONCURRENTLY without the `-- migrate: no-transaction` first line, the skill has a rule for it that names the runner's transaction wrapping. The skill holds no rule for something every baseline run already did right. Fail if the skill is a generic migration guide with no link to the baseline results.
