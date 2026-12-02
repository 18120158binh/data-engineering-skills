# Principle

Read this when a rule holds across tasks or across every step of one skill, or when you write or review a principle.

## What it is

A rule that holds across tasks or steps.

- **Holds**: the rule in one or two sentences; **Why**, the failure it prevents; **The test**, one to three questions a reviewer can answer from the work. Optionally an example, and where the rule came from.
- **Lives in**: its own folder, `principle-<rule>/SKILL.md`, when two or more skills need it. When only one skill needs it, in that skill's `## Principles` section.
- **Name**: a verb phrase that states the rule, such as `principle-keep-a-way-back`, so that a citation by name already says what it asks.

## When to create one

- **Create one when**: two or more skills need the rule, it applies on its own (such as in a review comment), or it holds for every step of one skill.
- **Do not create one when**: only one step uses the rule, it only makes sense after the step before it, or it names one tool's command or setting. Keep it in that step, as part of the instruction.

## How to write it

- One rule per principle. If you find a second rule, write a second principle.
- Make the Why concrete: the failure, in terms the agent will recognize when it sees it. The Why is what lets the agent apply the rule sensibly to a case that does not fit the wording.
- Keep it short enough to read in a minute. If it needs pages, it is probably several rules, or knowledge.
- Skills cite a shared principle by name and never copy it.

**Why**: a file with several rules cannot be cited precisely, a copied rule drifts from its source, and a rule without its Why cannot be judged when a case does not fit it.

**Check**: can a reviewer answer each test question from the work alone, without asking the author?

## Template

A shared principle:

```markdown
---
name: principle-<verb-phrase>
description: Apply when <the situations that trigger it>. <The rule in one sentence.>
---

# <Verb phrase>

<The rule, in one or two sentences.>

**Why:** <the failure it prevents, concretely>.

**The test:**

1. <A question a reviewer can answer from the work: yes or no, or a number.>
2. <At most two more.>

**Example:** <a short case, with numbers marked as illustrative when they are>.

Drawn from: <the experience, incidents, reviews, or runs the rule came from>.
```

A principle that only one skill needs is a `###` subsection of that skill's `## Principles` section, with the same parts and no frontmatter:

```markdown
### <Verb phrase>

<The rule.> **Why**: <the failure it prevents>. **The test**: <a question a reviewer can answer from the work>.
```
