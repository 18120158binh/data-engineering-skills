# Worker contract

Read this before briefing a coder or a reviewer, when a result comes back, and before declaring a task merge-ready. It defines the two worker roles, what each is given, what each returns, how the main session checks results, and how the review loop runs. How workers are started and closed is in [runtime-adapters.md](runtime-adapters.md); which capabilities they use is in [repository-adaptation.md](repository-adaptation.md).

## Contents

- [Roles](#roles)
- [When to use workers](#when-to-use-workers)
- [The coder brief](#the-coder-brief)
- [The coder result](#the-coder-result)
- [Checking the coder's result](#checking-the-coders-result)
- [The reviewer brief](#the-reviewer-brief)
- [The reviewer result](#the-reviewer-result)
- [The review loop](#the-review-loop)
- [Merge readiness](#merge-readiness)

## Roles

| Role | Owns | Does not |
|---|---|---|
| Main session | The issue: understanding it, the decisions, the state, checking results, the review loop, merge readiness, delivery, and closing | Hand its decisions to a worker |
| Coder | One implementation assignment: the change, its tests, its checks, the commit, pushing the task branch, and opening or updating the PR, like a human engineer would | Merge, deploy, approve, or decide that the task is done |
| Reviewer | An independent review of the PR at one head commit, posted on the PR | Edit implementation files, fix what it finds, push, or merge |

The coder may work through `poteto-mode` or a Superpowers method inside its assignment, including subagents of its own. That is how it does the work, not a second owner of the issue: its brief bounds the scope and forbids delivery. The reviewer must be a fresh agent that did not write the change.

## When to use workers

| Task | How it runs |
|---|---|
| A technical question | The main session answers it |
| A typo or a very small fix | The main session may do it directly, where the repository allows; it still runs the checks |
| An ordinary bug fix | Coder, then reviewer |
| A larger feature | Coder, then reviewer; an investigator first if the code is unknown territory; several coder assignments in sequence when the work splits into verifiable parts |
| Review feedback on an existing change | Coder fixes, reviewer checks again |

Two roles are the standard for engineering work, not a quota. Do not start a worker that has nothing to do yet: the reviewer starts, or is given work, once there is a commit to review.

## The coder brief

A worker does not see the main session's conversation. Each assignment carries:

- the task goal and its acceptance criteria;
- the repository instructions that apply, and where they are written;
- the skills to use, by exact path, with "read it first and follow it"; in a Herdr session, the brief is sent as `/poteto-mode <brief>` where pstack is installed;
- the workspace and branch;
- the files and areas in scope, and the interfaces it must not change;
- the constraints: contracts, gates, test policy;
- for work the user will see (a page, a screen, a report layout), the visual draft the user approved, by path: a clickable mockup with real copy and its states (empty, loading, error). A UI task with no approved draft does not start; get one approved first. **Why**: a user who approves a written design approves words, not a screen, and the mismatch surfaces only once the screen is live;
- the checks it must run, by command. Fixtures that stand in for an external system's response (an API, a metrics query, a provider) are recorded real responses or the provider's documented examples. **Why**: a fixture written from the code's own assumption passes while the real call never matches. A new step that runs against live infrastructure (a bootstrap or node script, a migration, a permission grant) also gets a safe live run before delivery: read-only, idempotent, or a stub test the coder runs. **Why**: a step that was only read in review can still fail on its first live run, for a reason no reader sees, such as a missing permission. A change applied by a declarative controller (any controller that reconciles declared resources, such as a GitOps tool or an operator) also gets: validation against the live API server, using the actual applying identity and the closest supported equivalent of the controller's apply mechanism; a comparison of the intended changes against live resources, especially fields managed by other controllers; and, for a change that may affect workload lifecycle or interactions between controllers, an isolated or explicitly approved live test that observes the downstream reconciliation. That live test is a side effect: plan it under the side-effects bullet below, and run it only with that approval. Static rendering and server-side dry runs alone are not sufficient to guarantee runtime behavior. **Why**: render and review predicted no restart, no permission error, and no label change; all three happened on the first live apply, and one blocked deploys for about an hour;
- the cross-cutting rules every change in this area must keep, each with the test that checks it (for example: every page checks the session itself, with a no-session test). When a review finds a new one, add it to the brief of every coder working in that area, not only the one whose PR it was found on. **Why**: a rule that lives only in reviews is learned again by each coder, one finding at a time;
- the side effects: every write outside the task branch the work needs (cloud, cluster, secret store, Git remote, merge, delete), and for each who performs it: the worker, the main session, or the user. A write the worker's harness may block (applying infrastructure, writing a secret, a remote shell write, deleting branches) is planned from the start as a user step, with a ready script. Before an approved live operation, list every write it needs and get each permission in place before the first step. **Why**: the user's approval in the main session's chat does not reach a worker's session, and a blocked write discovered halfway leaves the system half changed;
- before each hand-off to review: merge the base's current tip into the task branch, rerun the checks, push, and hand off right after the push, without waiting for CI. **Why**: an approval given to a head that is behind the base is spent on the next base merge, and a reviewer waiting on CI sits idle for the whole run;
- the boundary: commit on the task branch, push it, and open the PR (or update it on a rework round) with the repository's PR tool; no merge, approval, or deploy (unless the user has let the pair merge, [below](#in-herdr-the-pair-may-merge-when-the-user-says-so)); never credentials. If the push or PR fails for missing access, stop and report it, without workarounds. If the repository has no remote or PR process, commit locally and report the commit;
- when to stop and report instead of guessing: an unresolved design decision, a silent contract, a missing dependency, a permission boundary, anything out of scope;
- never write a decision record (a decision file, an ADR, a "decided by" line): report each choice in the result instead. The main session records only the user's or the team's decisions. **Why**: a coder added a scope rule nobody asked for and recorded it as the lead's decision, and removing it took a review round;
- how to return the result: as its final message for a native subagent, or written to `.pm/<task-id>/coder-<round>.md` for a Herdr worker ([runtime-adapters.md](runtime-adapters.md#result-files)), with the contents listed below;
- to keep every file it creates (notes, scratch checkouts, logs) inside the task's workspace; a separate checkout, if it needs one, goes under `.pm/<task-id>/`, never in `/tmp`;
- its inputs inside its own workspace: copy every file the worker needs (the plan, earlier reviews, logs) into its worktree, such as `.pm/inputs/`, and point the brief there, never at a path outside its working directory. **Why**: a worker that reads outside its folder stops on a permission prompt, and answering a worker's permission prompt is the user's call, never the main session's.

For a rework round, the brief points the coder at every review on the PR, not only the latest, and lists every required finding still open from any round, each with the round it was raised in and what must not regress. The coder answers each finding by id. **Why**: a fix brief built from the latest review alone dropped two required findings from round 1, and only the reviewer noticed. The same coder and reviewer stay on the task across all rounds ([runtime-adapters.md](runtime-adapters.md)), so the brief can name the reviews instead of retelling them.

### Parallel assignments

When several coders work at once, list the files more than one of them will touch (route tables, shared components, a shared config) before starting them. Give each shared file one owner assignment; the others leave it alone or ask the owner. Merge the assignment that touches the most shared files first, and have each later one merge the new base before its review. **Why**: parallel lanes that each edit a shared file pass review alone and then conflict, or break each other, at merge.

## The coder result

- Status: done, partial, or blocked, and why.
- What was implemented, in a few lines.
- Files changed.
- The PR (number or URL) and its head commit SHA, or the local commit when there is no PR process.
- The checks run, by command, with their results.
- Evidence for each acceptance criterion.
- Decisions it made, and why.
- Concerns, questions, and blockers.

Writing code is not finishing the task. "Done" is the coder's claim; the main session decides.

## Checking the coder's result

With native subagents, before sending anything to review (a Herdr pair skips this; the main session checks the approved commit at merge readiness):

1. Read the diff at the reported commit. Changes outside the brief's scope go back, or become their own assignment.
2. Check each criterion against its evidence. A criterion with no evidence is not met. Re-run the checks that are cheap or that matter most.
3. Check the interfaces others depend on.
4. Accept it for review, or send specific feedback as a rework round.

Worker evidence is enough for an assignment once the main session has checked it. The final state is different: see [Merge readiness](#merge-readiness).

## The reviewer brief

**Review gates.** Before starting reviewers, read the gates the repository requires from the MR's changed paths. The default is one standards reviewer per task. Add an independent security reviewer only when repository policy requires one (for example, a protected path), and run the two in parallel, each in a separate worker. Never let one worker sign both roles. Each brief names the reviewer's role and how to record its approval (for example, `review_claim.py claim --role <role>` on the exact head). A review is not done until that record exists for the current commit. Check every required record before any merge attempt, and reuse the reviewers you have across related MRs. When a worker stops on a role conflict, resolve it in the same turn and never leave the run idle. **Why**: in one run the first reviewer was briefed for security only, the gate found no standards record and refused the merge, and the workers sat idle until the user noticed.

The reviewer gets the material to judge for itself, not the coder's summary:

- the original issue and its acceptance criteria;
- the repository rules and conventions that apply;
- the PR to review (number or URL) and its head commit SHA; without a PR process, the local commit and its base. Review only a head that has an open PR; where the repository has a PR process and there is none, reply `blocked: no PR`. **Why**: a review that ran before its PR existed was posted late, and nobody saw it in time;
- the coder's verification evidence, as a claim to check;
- for work the user will see, the approved visual draft, which the reviewer checks the result against;
- when to post: as soon as the review is done, without waiting for CI. CI is a merge gate, not a review gate: a merge needs the approval and green CI on the same head;
- the method to follow, by path: the repository's review skill, or pstack `interrogate`; in a Herdr session the brief is sent as `/poteto-mode <review brief>`, as for the coder. Superpowers `requesting-code-review` is the fallback where pstack is not installed;
- the boundary: read and run checks only, in its own checkout; never in the coder's folder; no edits to implementation files, no push or merge; post the review on the PR with the repository's PR tool, with the verdict and the head SHA it applies to, and, where the tool can set labels, set `review: approved` or `review: changes requested` on the PR and remove the other. **Why**: a label shows the state of every open PR at a glance, to a watcher and to a person;
- its inputs inside its own checkout, copied there as for the coder;
- how to return the result: as its final message (native), or in `.pm/<task-id>/reviewer-<round>.md` (Herdr);
- to keep every file it creates inside the task's workspace; to check out the commit separately, use `git worktree add .pm/<task-id>/review-<round> <sha>` and remove it afterwards, never a path in `/tmp`.

## The reviewer result

- The verdict: **approved**, **changes requested**, or **blocked**.
- The commit SHA it reviewed.
- Findings, each with a severity, the file and line, what is wrong, the failure it causes, and the evidence (a reproduction, a failing check, the line).
- The corrections required, kept separate from optional suggestions.

The reviewer checks correctness, the acceptance criteria, regression risk, the repository's conventions, test coverage and evidence, and security or operational concerns where they apply. It checks that each fixture standing in for an external response is real or documented, not copied from the code's assumption. For a change applied by a declarative controller, it checks that the evidence is present: the validation as the applying identity, the live comparison, and the live test or the reason one was not needed.

## The review loop

A PR exists before the review starts. When the coder cannot open it (missing access), the main session opens it before the first hand-off, if its own identity may; otherwise the task is blocked on that access.

With native subagents, the main session relays each round:

1. The main session reads the findings and decides what is actionable: it may drop a finding with a reason, or take one to the user when it needs their judgment.
2. The coder gets specific feedback (the finding, the evidence, what must hold after the fix), fixes, re-runs the checks, commits, and pushes to the same PR.
3. The main session checks the new result as above.
4. The reviewer reviews the PR again at its new head commit.
5. Repeat until the verdict is approved, or a blocker needs the user.

### In Herdr: the pair talks directly

In Herdr, the coder and the reviewer hand each round to each other; the main session does not relay. Before starting the pair, the main session copies `scripts/workers.py` into each worker's `.pm/inputs/`, and each brief carries both workers' names, the PR, and how to hand off: write the message to a file in your own workspace and send it with `python3 .pm/inputs/workers.py send <peer> --brief-file <file>`. Where the worker's harness asks permission for that command, allowing it is a user step, listed with the brief's side effects and done before the pair starts.

- The coder, right after each push (with the base's tip merged in, and without waiting for CI): sends the reviewer the PR, the new head SHA, and its evidence (the checks it ran and their results), inline in the message.
- The reviewer, after each review: posts it on the PR with the verdict and the label, then sends the coder the review's link and every required finding still open from any round. A finding that needs the user's judgment, or one it would drop, it marks as such on the PR and does not send to the coder; the main session takes it from there.
- The main session: starts the pair, watches the PR for a verdict on the current head, counts the rounds, steps in after two failed rounds on the same finding, and checks the approved commit itself at merge readiness. It closes both after the merge. When the user lets the pair merge, the next section replaces this bullet.

**Why**: when the main session relayed every hand-off, each round gained a hop and a delay, and findings were lost in the retelling. With native subagents, which cannot reach each other, the main session still relays as in the steps above.

### In Herdr: the pair may merge, when the user says so

By default the main session merges. When the user explicitly lets the pairs merge their own PRs (for a task, or for a run of tasks), the pair takes over merge readiness and closing, and the main session only starts pairs, watches, keeps the merge order, and handles what they send it. The briefs replace the coder's no-merge boundary and the main session's bullet above with:

- The coder merges once the reviewer's approval names the current head, CI is green on that head, the head contains the base's current tip (otherwise it merges the base, pushes, and gets a review of the new head), and every other item of [merge readiness](#merge-readiness) holds. It merges with the provider's head guard (for GitHub, `gh pr merge --match-head-commit <sha>`), then checks what the merge set off: the deploy, the jobs, the migrations, whatever the brief names.
- After a healthy merge it appends one line to the lesson log, and the pair closes itself: the reviewer first, the coder last.
- Anything unhealthy (a failed check, a deploy that does not settle, a merge refused) goes to the main session, and the pair stays open.
- A PR the user or the main session marked as held is never merged by the pair.
- When other PRs are approved or in review, the coder asks the main session before merging. The main session keeps the merge order across pairs, as in [merge readiness](#merge-readiness), because a pair sees only its own PR.

**Why**: with one merge point, approved PRs waited on the main session's attention, and on its watcher when the watcher was down. The user's go-ahead is still what makes a merge allowed; this moves who carries it out, not who decides.

A verdict holds only for the SHA it names. Any change to the code after a review, however small, needs a new review of the new SHA. Never carry an approval forward.

After two rework rounds on the same finding or assignment that still fail, stop sending the same request. Re-examine the cause: the brief, the design, how the work was split, or a premise the fixes share (pstack `principle-attack-the-premise`). Continue only after changing the approach, and record what changed. Ask the user if the cause needs their judgment.

## Merge readiness

The main session declares a task merge-ready only when all of these hold, with evidence it checked itself:

- every acceptance criterion is met on the final commit;
- the checks the change needs pass on that commit, run by the main session or confirmed from CI for that SHA; evidence from an earlier commit does not count;
- the required CI checks pass;
- the checks pass on the head merged with the base's current tip: the provider's merge ref when it runs checks there, otherwise a trial merge the main session or the reviewer runs with the full suite. After another PR merges into the base, check again before merging this one. Several PRs delivered together get one trial merge of all their heads. **Why**: two PRs that each pass alone can break the base together, and a repository without "require up-to-date branches" will not stop it;
- with several PRs approved or in review at once, merge them in the order they were approved; before merging one, trial-merge each other open PR onto the result, and hold the merge when it would push another into conflict, unless the other can rebase cheaply. **Why**: a merge order chosen by attention pushed an approved PR into conflict twice, each time costing a merge round and a fresh review. A PR stacked on another rebases after its base is squash-merged; plan that round. When the rebased tree equals the approved one (an identical `git range-diff`), the reviewer confirms that on the new head with the range-diff as evidence: a short round, not a full review;
- the reviewer approved exactly that commit;
- the repository's own required approvals are present (a code owner, a lead, or whatever the repository defines);
- no blocker or open question remains.

A reviewer's approval is not authorization to merge, and merge-ready is not merged. Merging needs the user's explicit authorization and the repository's policy, checked per [conflict-resolution.md](conflict-resolution.md#side-effect-and-delivery-boundaries) and [authentication-and-permissions.md](authentication-and-permissions.md). Without it, stop at merge-ready and report what remains.
