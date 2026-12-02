# Change an existing skill

Read this when you add to, split, merge, fix, or retire a skill that already exists.

## Before you edit

Save a copy of the current version. Its test runs are the baseline the change must beat, in place of a run without any skill.

## What to do for each change

Collect the lesson that prompts the change, then:

| Change | Do |
|---|---|
| Add a lesson | Sort it into a component, per [the components table](../SKILL.md#components), and put it where that component lives. |
| A rule now appears in two skills | Move it into a shared principle, and replace both copies with its name. |
| The main file defines detail instead of routing | Move the detail into knowledge files, one per topic or situation, and leave a routing entry or a link in its place. |
| A skill covers two tasks, or its description loads it at the wrong times | Split it into one skill per task, and move each test case with its task. |
| Two skills share most of their steps | Merge them, and keep every test case of both. |
| A skill is tied to one project, or links skills it does not need | Make project details inputs or labeled examples, and remove the links. |
| A rule no longer prevents a failure | Delete it, and say why in the hand-back. |
| A skill is broken or out of date | Fix it in its own change, not inside unrelated work. |

## After the change

Run the test cases against the saved copy and the new version, per [test.md](test.md#how-to-run-it). Each test case of a split or merged skill must still pass in its new home.
