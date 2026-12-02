# Review a draft

Read this at step 6, when the skill is assembled and before you test it. First read the draft as the agent would, cold, and notice where you would get stuck or would follow a rule into a bad result. Then use the rows below as prompts for what to look at, not as a gate: each names a common problem and the usual fix.

## Contents

- [Every component](#every-component)
- [Principle](#principle)
- [Instruction](#instruction)
- [Knowledge](#knowledge)
- [Test](#test)
- [Skill](#skill)

## Every component

| Look for | Do |
|---|---|
| A sentence that would not change what the agent does | Delete it. |
| A rule with no owner statement and no evidence behind it | Ask the owner, label it inferred until they confirm it, or drop it. |
| A file, folder, or section that is not one of the five components | Remove it, or fold it into the component it belongs to. |
| A rule that also lives somewhere else | Keep one copy, and cite it by name from the other places. |
| Text copied from someone else's documentation | Replace it with a link and a line on what to read there. |
| Private details: company names, internal hosts, ticket ids, customer data, secrets | Remove them from anything that will be published. |
| "Consider", "where appropriate", "as needed", "best practices" with nothing behind them | Say what to do and when it applies, or delete it. |
| "Always", "never", or "must" on something that is not a hard limit | Say what usually works and why, and let the agent choose. |
| A rule or step with no reason the agent could apply to a new case | Add the reason in a clause, or drop the rule. |
| A rule that would give a bad result in a case its author did not picture | Say when it does not apply, or state the goal instead of the procedure. |

## Principle

| Look for | Do |
|---|---|
| More than one rule in the file | Split it into one principle per rule. |
| No Why, or a Why that does not name a failure | Add the failure, or drop the rule. |
| No Test, or a Test that needs the author to answer | Write a question a reviewer can answer from the work. |
| Only one step of one skill uses it | Move it back into that step. |
| Only one skill uses it, in every step, but it sits in its own folder | Move it into that skill's `## Principles` section. |

## Instruction

| Look for | Do |
|---|---|
| A step with no command, path, or example where one exists | Add it. |
| A principle restated in the step | Replace it with the principle's name. |
| Long detail inline: tables, templates, schemas | Move it to a knowledge file and link it from the step. |
| No hand-back, or one too vague to check the result against | Add one that names what comes back and what the owner decides. |

## Knowledge

| Look for | Do |
|---|---|
| A file no step links to | Link it from the step that needs it, or delete it. |
| A number with no label | Mark it as measured, from docs, stated, or illustrative. |
| Background, history, or motivation | Delete it. |
| A knowledge file that links to another knowledge file | Link both from the main file instead. |
| A knowledge file that does not open with when to read it | Add that line. |

## Test

| Look for | Do |
|---|---|
| A rule a machine could check, written as a sentence | Write the code test, and cut the sentence. |
| A check that covers more than one behavior | Split it. |
| A check that a run without the skill would pass | Rewrite it around a behavior the skill changes, or drop it. |
| A claim that the skill works, with no run behind it | Remove the claim, and say the cases have not run. |

## Skill

| Look for | Do |
|---|---|
| A `name` that does not match the folder | Rename one of them so they match. |
| Frontmatter that does not parse as YAML | Quote the value, or reword a colon followed by a space. |
| Frontmatter that breaks the project's rules or the [Agent Skills specification](https://agentskills.io/specification), such as a name or description over its length limit | Fix it. |
| A description that says what the skill is but not when to use it | Add the situations and the phrases people type. |
| Two tasks in one skill | Split it into two skills. |
| A project's name, path, tool, or version written as a fixed requirement | Make it an input the skill asks for, or a labeled example. |
| A link to another skill that the task can be finished without | Remove it. |
| A link to a file or a skill that does not exist | Fix the link, or name the outside source. |
| A section of `SKILL.md` that only some requests need | Move it into a guide under `references/`, and route to it. |
| A situation the skill handles with no routing entry | Add a row to the routing table: when, what to do first, which guide to read. |

Then check the description by hand: write three requests that should load the skill and one that should not, read only the description, and check that it would pick correctly.
