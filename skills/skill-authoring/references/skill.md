# Skill

Read this when you package components into a skill, write or review a `SKILL.md`, or decide whether a task needs a skill at all.

## What it is

The package for one recurring task.

- **Holds**: a `SKILL.md` that routes, and beside it the knowledge files and test cases. It cites shared principles by name.
- **Lives in**: its own folder, `<skill-name>/`.
- **Name**: the task, in lowercase with hyphens, matching the folder, such as `backfill`.

## When to create one

- **Create one when**: a recurring task needs two or more instructions that belong together.
- **Do not create one when**: the task is one-off, a run without the skill already does it well, or an existing skill covers it. Add to that skill instead.

## How to write the main file

`SKILL.md` routes. It tells the agent where to start and which guide to read, and holds only what every run needs. It usually has:

1. **Frontmatter**: a `name` and a `description`, plus any fields the project requires. The description says what the task is and when to use the skill, using the words people actually type. It alone decides whether the skill loads.
2. **One or two sentences**: the outcome, the failure it prevents, and when not to use the skill.
3. **Principles**: the rules that hold for every step, if any.
4. **Route the request**: a table from each situation the skill handles to where to start and the guide to read.
5. **Steps**: short numbered steps, each with its purpose and a link to the guide or section it needs. Say that they are the usual order, and when a step can be skipped.
6. **Hand back**: what comes back to the owner, and what they must decide.

Drop any part the skill does not need. Everything else goes into knowledge files in `references/`: per-situation procedures, checklists, templates, numbers, and examples. Keep `SKILL.md` well under 500 lines; a main file that runs long is holding detail that belongs in a guide.

Write it the way you would brief a colleague, per the principle "Explain the reason, leave room for judgment" in this skill: the reasons behind the rules, plain sentences, and firm words only for hard limits.

Keep the skill generic: project names, paths, tools, and versions are inputs the skill asks for, or labeled examples. Link another skill only when the task cannot be finished without it.

**Why**: the agent reads the whole main file on every run, but a guide only when its situation comes up. A main file that defines everything spends the context on cases that do not apply, and hides the route the agent needs.

**Check**: for three real requests that should load the skill and one that should not, would the description pick correctly? For each request that loads it, does the main file send the agent to the right guide within its first screen?

## Layout

Follow the project's existing layout when it has one. Use this one when it has none:

```text
principle-<rule>/
  SKILL.md                a principle shared by two or more skills
<skill-name>/
  SKILL.md                routes: frontmatter, principles, routing table, steps, hand-back
  references/<topic>.md   knowledge: one topic or situation per file
  evals/<case>/           test cases, one check per behavior
```

## Template

```markdown
---
name: <name>
description: <What the task is, in words an outsider would recognize.> Use it when <situations>, or when someone says "<phrase>", "<phrase>".
---

# <Title>

<The outcome, and the failure it prevents. When not to use this skill.>

## Principles

### <Verb phrase: a rule that holds for every step>

<The rule.> **Why**: <the failure it prevents>. **The test**: <a question a reviewer can answer from the work>.

## Route the request

| When | Start by | Read |
|---|---|---|
| <situation> | <where to start> | [<guide>](references/<topic>.md) |

## Steps

<The usual order, and when a step can be skipped.>

1. **<Step>.** <What to do and why, in one to three lines.> See [<guide>](references/<topic>.md#<section>).

## Hand back

- <What comes back, and its shape.>
- <The decisions only the owner can make.>
```

Delete the `## Principles` section when no rule holds for every step, and the routing table when the skill handles one situation only.
