# Instruction

Read this when a lesson is about the order of work or a step, or when you write or review the steps of a skill.

## What it is

One step of a task.

- **Holds**: what to do, in order; the exact command or path; the decision the step makes; the principles it applies, by name; a link to the guide it needs.
- **Lives in**: the `## Steps` section of a skill's `SKILL.md`, as a numbered heading or a numbered list item. A step whose detail runs past a few lines keeps one or two lines there and links a knowledge file for the rest.
- **Name**: a verb phrase saying what the step achieves, such as "Page by key range".

## When to create one

- **Create one when**: the owner does the task in a set order, the order of work matters, or a real run skipped a step or did it wrong.
- **Do not create one when**: the agent already does the step right without being told. A run without the skill shows this.

## How to write it

Write for a capable agent that reads the file cold. It sees only what is open, copies whichever example sits closest, and tends to stop at the first version that works. It cannot ask what you meant, but it can reason, so give it something to reason with:

- Say what the step is for, then what to do. The purpose lets the agent adapt when the case differs from the one you pictured.
- Be concrete where it matters: the exact command, path, or an example with real numbers. A vague "consider X" gives the agent nothing to act on; say what to do, and when it does not apply.
- Use firm words ("always", "never", "must") only for hard limits. For everything else, say what usually works and why, and leave the agent room to choose.
- Cite principles by name rather than restating them.
- Keep the step short, and link the knowledge it needs, to the section when the file has several.
- End the skill with a **hand-back**: what comes back to the owner and what they need to decide. Give it enough shape that someone can check the result, and let the agent size it to the work.

**Why**: an agent fills every gap with a guess, and a guess with the reason in hand is a good one. A step written as a bare command gets followed even when it no longer fits; a step with its purpose gets adapted.

**Check**: could an agent new to the project follow the steps without asking a question, and, for a case the steps did not foresee, could it tell from the reasons what to do?

## Template

```markdown
### <N>. <Verb phrase: what this step achieves>

<What to do and why, in one to three lines.>

    <the exact command, with placeholders in angle brackets>

<Per `<principle>` for the rule it applies.> Read [<guide>](references/<topic>.md#<section>) for <what it covers>.
```

The hand-back, which ends every skill:

```markdown
## Hand back

1. **<Output>**: <its shape: which file, which sections>.
2. **For the owner**: <the decisions only the owner can make>.
```
