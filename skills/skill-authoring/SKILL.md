---
name: skill-authoring
description: Create, write, organize, and maintain agent skills. Turns the owner's experience, and evidence from real work, into components, and packages them into generic skills. Turns what the owner knows, evidence from real work, and runs without a skill into a generic skill whose rules each prevent a known failure and are tested with and without the skill. It prevents skills that sound right but change nothing, copy rules that already live elsewhere, or break when moved to another project. Do not use it for a one-off task, or when a run without a skill already does the job well.
metadata:
  version: "0.1"
---

# Skill authoring

Turns what the owner knows, evidence from real work, and runs without a skill into a generic skill whose rules each prevent a known failure and are tested with and without the skill. It prevents skills that sound right but change nothing, copy rules that already live elsewhere, or break when moved to another project. Do not use it for a one-off task, or when a run without a skill already does the job well.

## Principles

### Keep the skill generic

A skill should work in any project. Project names, paths, tools, and versions are inputs or labeled examples, not fixed requirements. Detailed requirements go in a guide under `references/`; a mandatory invariant, a hard limit such as never losing data, stays stated in `SKILL.md` itself, where every run reads it and a reviewer can check it. Link another skill only when the task cannot be finished without it. **Why**: a skill tied to one project, or to a web of neighboring skills, breaks when it is moved. **The test**: would the skill work, unchanged, in a project that has none of the other skills?

### Explain the reason, leave room for judgment

Write a skill the way you would brief a capable colleague: what matters, why, and what good looks like. Give the reason behind each rule, so the agent can handle a case the author did not foresee. Keep "always" and "never" for hard limits, such as losing data or leaking a secret, and let the agent adapt, skip, or reorder everything else when the situation calls for it. **Why**: a rigid script breaks on the first case it did not anticipate, and an agent following one stops thinking about the actual problem. **The test**: for each "always", "never", or "must", is it a hard limit? Given a case the steps do not cover, could the agent decide what to do from the reasons alone?

### Every sentence changes what the agent does

If deleting a sentence would not change what the agent does, delete it. **Why**: each extra sentence costs context and buries the ones that matter. **The test**: for each sentence, what would the agent do differently without it?

### The main file routes

`SKILL.md` holds what every run needs: the principles, how to route the request, short steps, and what to hand back. Detail lives in guides under `references/`, one per component, topic, or situation, each opening with when to read it. **Why**: the agent reads the main file on every run but a guide only when its situation comes up, so detail in the main file spends context on cases that do not apply. **The test**: does any section of `SKILL.md` apply to only some requests? Move it to a guide.

## Route the request

| When | Start by | Read |
|---|---|---|
| The owner has experience to share | Talking with the owner about how they do the task | [experience.md](references/experience.md#ask-the-owner) |
| Notes, incidents, or reviews should become a skill | Listing the lessons with their sources | [experience.md](references/experience.md#collect-evidence-from-real-work) |
| A new skill with no experience written down | Running real requests without a skill | [experience.md](references/experience.md#run-the-task-without-a-skill) |
| An existing skill should be added to, split, merged, fixed, or retired | Saving a copy of the current version | [change.md](references/change.md) |
| A draft should be reviewed | Reading it as the agent would, cold | [review.md](references/review.md) |

## Components

| Component | What it is | Guide |
|---|---|---|
| Principle | A rule that holds across tasks, or across every step of one skill, with its Why and its test | [principle.md](references/principle.md) |
| Instruction | One step of a task: what to do, why, and the command when there is one | [instruction.md](references/instruction.md) |
| Knowledge | Detail a step needs: facts, numbers, templates, procedures for one situation, links to docs | [knowledge.md](references/knowledge.md) |
| Test | A test case that runs the agent on a real request, or a code test in the project | [test.md](references/test.md) |
| Skill | One recurring task: a main file that routes, with its guides and test cases | [skill.md](references/skill.md) |

## Steps

1. **See how the project keeps skills.** Where skills and principles live, any template, frontmatter fields, and how agent tests are written. Follow what is there; the defaults in the guides are for a project that has none. A rule there conflicts with the new lesson: raise the conflict with the owner.
2. **Collect the experience.** A skill packages experience: what the owner has learned and tells the agent, evidence from real work, and best practices from internet sources. Talk with the owner first, then collect evidence from real work: incidents, review comments, and past sessions, per [experience.md](references/experience.md). Lacking both, run a few real requests without any skill. If those runs without a skill already do the job well and the owner has nothing to add, no skill is needed. Say so and stop.
3. **Turn each lesson into a rule.** For each lesson, work out:
   - What failure does it prevent?
   - What is the rule, with the reason behind it, in a line or two?
   - What question would catch a breach of it?
   - Which component owns it?

   If you cannot tell what failure an owner's lesson prevents, ask them; there is often a story behind it worth capturing. A lesson that still prevents nothing is not a rule. Drop it, and say so.
4. **Sort each rule into a component**, using the [components](#components) table and the guide for each.
5. **Write the components.** Principles first tends to work best, since the knowledge and instructions cite them; then the test cases. Each guide has a template to start from.
6. **Assemble the skill.** Write the main file and the layout per [skill.md](references/skill.md), then read the draft against [review.md](references/review.md).
7. **Test it.** Run the test cases with and without the skill, per [test.md](references/test.md#how-to-run-it). If you could not run them, say so plainly.
8. **Hand it back for approval.** The owner approves the components before anyone relies on them, especially anything labeled inferred.

## Hand back

Tell the owner, in whatever form reads best for the size of the change:

- what you created or changed, with paths;
- where each lesson went and where it came from (the owner, evidence, or a run);
- what you dropped or deleted, and why;
- shared principles and documents you cited instead of copying;
- which test cases ran and how they did, or that none ran;
- what needs the owner's decision: inferred rules, and conflicts with existing ones.

Skip anything that does not apply. A one-line fix needs a one-line answer.
