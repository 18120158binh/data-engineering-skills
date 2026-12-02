# Knowledge

Read this when a step needs facts, numbers, templates, detailed procedures, or documentation, or when you write or review a skill's `references/` files.

## What it is

The detail a step needs and the agent cannot work out.

- **Holds**: numbers, thresholds, schemas, templates, worked examples, detailed procedures for one situation, and links to documentation. Each number is marked as measured, read from docs, stated by the owner, or illustrative.
- **Lives in**: `references/<topic>.md` inside the skill. One topic or one situation per file, with a `##` section per case inside it.
- **Name**: the topic or situation, such as `batching.md` or `javascript-applications.md`.

## When to create one

- **Create one when**: a step needs more than a few lines of detail, a situation needs its own procedure, or a run guessed a fact wrong.
- **Do not create one when**: no step reads it, the agent already knows it, or it copies someone else's documentation. Link the documentation instead, with one line on what to read there.

## How to write it

- Open with one line that says when to read the file: the situation, or the step and the decision it informs.
- Give each case its own `##` section, so a step can link straight to it.
- Link the file from the step or the routing entry that needs it. Do not link one knowledge file from another; link both from `SKILL.md`.
- Give a long file (roughly 100 lines or more) a contents list at the top.

**Why**: the agent reads a knowledge file only when a step sends it there, so the main file stays short, and knowledge no step uses fills the context and hides what matters. Copied docs go stale.

**Check**: which step or routing entry links to this, and which decision does it change?

## Template

```markdown
# <Topic or situation>

Read this when <the situation>, or at step <N> to decide <the decision>.

## <Case>

<What to do in this case, or the facts for it.>

| <Setting or case> | <Value or what to do> | Source |
|---|---|---|
| <...> | <...> | <link, run, or "stated by the owner"> |

<A worked example with numbers, each marked as measured, from docs, stated, or illustrative.>
```
