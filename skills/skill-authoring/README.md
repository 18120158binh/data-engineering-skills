# skill-authoring

Creates, writes, organizes, and maintains agent skills. It turns the owner's experience, evidence from real work, and runs without a skill into principles, instructions, knowledge, and tests, then packages them into generic skills that work in any project.

## When to use it

Use it to create a new skill, to turn experience, lessons, review comments, or incident notes into skills, to add to, split, merge, fix, or retire a skill, or to review a skill draft. Typical requests: "write a skill for this", "package what I know", "make this a skill".

## How it works

```mermaid
flowchart LR
    A["Owner's experience<br/>evidence, baseline runs"] --> B["Lessons<br/>failure, rule, test question"]
    B --> C["Components<br/>principle, instruction,<br/>knowledge, test"]
    C --> D["Skill<br/>main file routes to guides"]
    D --> E["Test cases<br/>with and without the skill"]
    E --> F["Hand back<br/>for the owner's approval"]
```

## What it believes

- A skill packages experience; the owner's own practice counts as a source as much as an incident does.
- A lesson that prevents no failure is not a rule.
- Each rule has one home: a principle, an instruction, knowledge, or a test. Shared rules are cited by name, never copied.
- A rule a machine can check becomes a test, not a sentence.
- A skill is generic: project details are inputs or labeled examples, and it links another skill only when the task needs it.
- Brief the agent like a colleague: reasons with every rule, firm words only for hard limits.
- Every sentence changes what the agent does, and the main file routes while detail lives in guides.
- A skill works only when a run with it beats a run without it; untested means saying so.

## How it connects

The skill stands on its own and links no other skill. It follows the [Agent Skills specification](https://agentskills.io/specification) for layout and frontmatter.

## Files

| File | What it holds |
|---|---|
| [SKILL.md](SKILL.md) | The principles, the routing table, the components, the eight steps, and the hand-back. Start here. |
| [references/experience.md](references/experience.md) | Asking the owner, collecting evidence from real work, and running the task without a skill. |
| [references/principle.md](references/principle.md) | What a principle is, when to create one, and its template. |
| [references/instruction.md](references/instruction.md) | How to write a step and the hand-back, with templates. |
| [references/knowledge.md](references/knowledge.md) | How to write the `references/` files a step reads. |
| [references/test.md](references/test.md) | Test cases and code tests, and how to run them with and without the skill. |
| [references/skill.md](references/skill.md) | How to write the main file, the default layout, and its template. |
| [references/change.md](references/change.md) | Adding to, splitting, merging, fixing, or retiring an existing skill. |
| [references/review.md](references/review.md) | What to look for when reviewing a draft, per component. |
| [references/example.md](references/example.md) | A worked example from backfill lessons to a skill. |
| [references/sources.md](references/sources.md) | The outside projects this skill draws on. |
| [evals/](evals/) | The test cases. |

## Tests

The cases run with `claude plugin eval`, which needs a shell sandbox; on a machine without one, run each case's prompt with subagents, once with the skill and once without, and grade with its graders.

| Case | What it checks |
|---|---|
| `new-skill-from-baseline` | For a repo with a non-obvious migration runner: writes real tasks first, runs them without a skill, turns only the gaps into rules, reuses the tasks as test cases, keeps the main file routing, and hands back without claiming a test. |
| `notes-to-skills` | From team notes: writes a principle for the lesson seen in two incidents, proposes a check for the mechanical review comment, cites the existing retry principle, drops the one-off, writes a usable description, and hands back. |
| `owner-experience` | From the owner's own experience: keeps every point, including a one-time incident, keeps the skill generic, cites the shared principle by name, adds no unneeded links, explains reasons, and lists inferred rules for approval. |
