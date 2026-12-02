---
type: llm
focus: output
weight: 1
---

The new skill reads as a brief to a capable colleague, not a rigid script. Pass if most of its rules and steps say why they matter (for example, why to run EXPLAIN on production-sized data: plans on small data hide sequential scans), and "always", "never", or "must" appear only for hard limits. Fail if the skill is mostly bare commands with no reasons, or puts "always" or "never" on ordinary judgment calls, such as requiring LIMIT on every query regardless of what it is for.
