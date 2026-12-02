# Test

Read this when a skill should change a behavior, when a rule can be checked by a machine, or when you write, run, or review test cases.

## What it is

Something that fails when a rule is broken.

- **Holds**: either a **test case** that runs the agent on a real request (the request, the outcome a good run reaches, and one check per behavior), or a **code test** or lint in the project.
- **Lives in**: test cases in `evals/<case>/` inside the skill, or in the project's own format for agent tests. Code tests live in the project's test suite, not in the skill.
- **Name**: a test case after the situation it sets up, such as `rerun-after-failure`. Each check after the one behavior it checks.

## When to create one

- **Create one when**: the skill should change a behavior. Every such behavior gets a check. A rule a machine can check becomes a code test instead of a sentence.
- **Do not create one when**: a run without the skill already passes the check. It tests nothing the skill adds.

## How to write it

- Write the request as a person would type it, with no hint of the skill.
- Write each check around one behavior that a run without the skill gets wrong.
- Make a code test fail with a message that names the rule and the fix. The instruction then says only "run `<command>`".

**Why**: a skill that sounds right reads the same whether or not it changes behavior, and an agent can skip a sentence but not a failing test.

**Check**: which run shows that the skill changed what the agent did?

## How to run it

1. Run each test case without the skill, in a fresh session. For an edit to an existing skill, run the old version instead.
2. Run it again with the skill, in a fresh session.
3. Judge both runs against each check. Judge what the agent did, not what it says it did.
4. Drop or rewrite any check that the run without the skill also passes.
5. If you could not run the cases, say so.

When a skill needs a review, give it to a model from a different family than the author, with an explicit rubric.

## Template

A test case has three parts. Store them in the project's format for agent tests; when it has none, use one folder per case with one file per part.

| Part | What it holds |
|---|---|
| Request | The task as a person would type it, with no hint of the skill, plus any files it works on |
| Expected outcome | What a good run does, in two or three sentences |
| Checks | One per behavior the skill should change: what passes and what fails |
