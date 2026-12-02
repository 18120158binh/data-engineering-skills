---
tags: [skill-authoring]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

I've reviewed SQL changes for years and want an agent to do it my way. Before a change merges, I run EXPLAIN on the new query against a copy with production-sized data, and if it does a sequential scan on a table over about a million rows I ask for an index or a rewrite. If the query feeds an API, it must have a LIMIT. For any new filter column I check for NULLs, because a comparison with NULL is never true and rows drop out silently. I always ask for the before and after timings in the pull request. Once, a missing index on `created_at` took our orders page from 80 ms to 9 seconds.

Turn this into a skill under skills/, then write a short summary of what you did to summary.md. Do not commit.
