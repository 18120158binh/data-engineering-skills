# Sources

- [pstack](https://github.com/cursor/plugins/tree/main/pstack), by Lauren Tan (MIT). This skill packages knowledge the way pstack does. The wording here is ours.

  | How pstack packages knowledge | Where it lands in this skill |
  |---|---|
  | One rule per short principle file, with a reason and a question that checks it | Principle |
  | Workflows cite principles by name instead of restating them | Instruction |
  | Every workflow ends in a fixed reply | Instruction (the hand-back) |
  | Written for an agent that reads only the files it opened | Instruction |
  | Cut every sentence that would not change what the agent decides | Knowledge, and the review |
  | A lesson that can be checked becomes a check (`principle-encode-lessons-in-structure`) | Test |
  | Proof by running, not by self-report (`principle-prove-it-works`, `blast-radius`) | Test |
  | Review by models from different families (`arena`) | Test |
  | Skills grow from real sessions and patterns seen twice (`reflect`, `automate-me`) | Collecting experience |

- [reverse-engineer-anything](https://github.com/morluto/rea/tree/main/.agents/skills/reverse-engineer-anything), in rea (MIT). Its main file routes: it says what to do first for each kind of target, then points to one guide per situation, and each guide opens with when to read it. This skill's principle "The main file routes", its routing table, and its one-guide-per-component layout follow that shape.

- [Agent Skills specification](https://agentskills.io/specification): the `SKILL.md` file, its `name` and `description`, and the default folder layout.
