# Retention

Read this when a task or batch ends, when the task folder (`.pm/` or wherever the repository keeps run state) grows, and when resuming in a repository with archived tasks. Workers and worktrees are closed after a merge, but the task folder is not, unless someone closes it. It then grows in two ways: on disk, with finished batches, state snapshots, watch markers, scratch checkouts, and duplicated evidence; and in context, because a resuming session that reads the folder to find out what happened reads all of that too. Retention handles both: a finished batch becomes a short durable summary, and everything else expires on a schedule.

## Contents

- [Closing a batch](#closing-a-batch)
- [Keeping the lead's context small](#keeping-the-leads-context-small)
- [Settings](#settings)
- [Classes](#classes)
- [Protection](#protection)
- [The archive summary](#the-archive-summary)
- [Running it](#running-it)
- [Recovery](#recovery)

## Closing a batch

A task or batch ends when it is merged, abandoned, or superseded. In the same turn the lead learns that:

1. closes the workers it started, removes the worktrees and branches it created (a worktree inside the task folder with `git worktree remove <path>` and `git worktree prune`, never `rm`, so the main repository's records stay clean), and stops the monitors and watchers it started;
2. deletes its own temporary files (pid files, port-forward logs, scratch data it can re-create);
3. sets `status: closed` in the task state and ends it with a line the script can read:
   `CLOSED <YYYY-MM-DD> <merged #PR (sha) | abandoned: why | superseded by <task>>`
   Both are needed: a `CLOSED` line without the status, or the status without the line, reads as unsure;
4. records each item still unresolved (a live check after deploy, a follow-up, an open question) in the state's `## Blocker and next action`, so the summary carries it.

The folder itself stays until its keep period ends; [Running it](#running-it) handles the rest.

A task left without a state, or with a state that does not say closed, is never cleaned: the script cannot tell finished work from paused work, and guessing wrong loses work. Closing properly is what makes cleanup possible later.

## Keeping the lead's context small

A resuming session reads, for history, only `.pm/archive/index.md` and the summary of a task it needs: one line per archived task, and one short page for the task in question. It does not read old state snapshots, logs, round files, or evidence to reconstruct what happened; if a summary does not answer a question, its `## Evidence` says where the full record is, and the session opens that one file for that one question.

This bounds what history costs: the index grows by one line per task, a summary stays a page, and the bulky files that a session might otherwise wander through are gone after their schedule, so they cannot be read by accident. Open tasks are still read from their own `state.md`, as [execution-lifecycle.md](execution-lifecycle.md#resuming) describes.

## Settings

The repository can set them in `.pm/retention.yaml` (flat keys; a list is `- item` lines, and a listed key replaces its default) or in its instructions; without either, the defaults hold:

```yaml
keep_days: 14          # a closed task stays this many days after its CLOSED date
archive_days: 90       # files moved into the archive (snapshots) expire after this many days
recent_hours: 24       # while a process cannot be inspected, temp files this new are kept
size_cap_mb: 1024      # the plan warns when the task folder is larger
duplicate_min_kb: 1024 # smaller identical files are not worth comparing
lesson_log:            # protected at this path, and any file of this name at any depth
  - retros.md
temp:                  # removable files, by name
  - "*.watched"
  - "*.pid"
  - "*port-forward*.log"
  - "*.tmp"
snapshots:             # top-level state snapshots, moved to archive/snapshots/
  - "state-*.md"
keep:                  # by path relative to the task folder, or by name; never touched
  - "*incident*"
  - "*rca*"
pr_state_cmd: ""       # prints a PR/MR's state for {n}, e.g. gh pr view {n} --json state -q .state
```

`pr_state_cmd` makes the script check every PR/MR a closed task mentions (`#123` or `!123`); a state other than merged or closed keeps the task. Without it, only the references on the `CLOSED` line are trusted (the lead wrote them when it closed the task), and a task that mentions any other PR/MR is kept as unsure.

## Classes

| Class | What | Done on apply |
|---|---|---|
| temp | `temp` patterns at the top level and in closed tasks (not under a keep mark, not inside a git checkout); empty task folders; large copies inside a closed task of a file kept elsewhere | removed; a duplicate only when both SHA-256 sums still match the ones planned |
| snapshot | top-level `snapshots` older than `keep_days` | moved to `archive/snapshots/` |
| archive (summarize-then-archive) | a closed task past `keep_days` | removed once its summary is complete; files marked keep and lesson logs stay in place; a git checkout inside is removed through git |
| expired | anything in `archive/` older than `archive_days`, except the index and the summaries | removed |
| keep | everything protected, with the reason | nothing |

Only the index, the summaries, and what is explicitly marked keep are durable. Archiving is not indefinite retention: a snapshot moved into the archive expires like any other bulky file.

## Protection

The script keeps, and says why:

- **Active batches**: every task whose state is not closed, is unsure (see [Closing a batch](#closing-a-batch)), or has no state.
- **Unresolved dependencies**: a closed task that an open task's state names; a closed task whose `branch:` still exists locally or on a remote.
- **Pending PRs/MRs**: see `pr_state_cmd` above.
- **Running monitors and processes**: any path a process names in its arguments (relative ones resolved against its working folder), uses as its working folder, or holds open. A process of the same user whose details cannot be read is named in the plan, and while one exists, temporary files written in the last `recent_hours` are kept. Without `/proc` the script cannot check at all: it keeps every task, and `apply` refuses.
- **Incidents**: a task with an `incident: open` or `rca: open | unresolved` line; and incident evidence, by the default `keep` patterns, wherever it is.
- **Keep marks**: a `KEEP` or `.keep` file in a folder, or a `keep` pattern.
- **Unfinished checkouts**: a git checkout with uncommitted changes, a HEAD on no remote branch, a local branch with commits on no remote, or a stash (verify the work landed, then remove it by hand, or push it).
- **The run's own records**: the top-level state, the lesson logs, the settings file, the archive index and summaries, the watcher's stamp file.
- Symlinks (never followed) and top-level files of no known kind.

When in doubt it keeps. To clean something it keeps, settle the doubt (close the state, merge or close the PR, delete the branch, push or verify the checkout, resolve the incident), never the script.

## The archive summary

`retention.py summary --task <task-id>` writes a draft `.pm/archive/<task-id>.md` from the task's state, with `TODO` wherever the state had nothing. Fill it in; `apply` refuses a summary that still says `TODO` or lacks a section. Keep it to a page: it is what every later session reads instead of the task's files.

```markdown
# <task-id>: <title>

Closed <date>.

## Goal
## Outcome
merged, abandoned, or superseded, and the result against the criteria
## Decisions
each with who decided and when
## Changes
PR/MR references with their merge SHAs
## Lessons
the lines from the lesson log, or a link to it
## Unresolved
every open item, with where it is tracked now
## Evidence
where the full evidence went: a path kept in place, an artifact, a PR note; or "none kept"
```

`apply` adds a `## Removed` section (date, path, size, what stayed in place).

## Running it

```bash
python3 <skill dir>/scripts/retention.py plan --pm .pm          # dry run: candidates by class, sizes, reasons
python3 <skill dir>/scripts/retention.py summary --pm .pm --task <task-id>
python3 <skill dir>/scripts/retention.py apply --pm .pm         # only when the user asked for the cleanup
```

`plan` changes nothing (git is run without optional locks) and is safe at any time; run it when a batch closes and when the folder passes its size cap, and show the result to the user. `apply` deletes files, so run it only on the user's explicit request, after they have seen the plan. It plans again before acting, so anything that changed since is judged afresh, and running it twice in a row does nothing the second time ("nothing to do").

## Recovery

`.pm/archive/index.md` lists every archived task with its date, a link to its summary, and any evidence kept in place. A session resuming a task it cannot find in the task folder reads the index before concluding the task never existed, and a summary's `## Evidence` says where to look for more. Removed files are not recoverable from the script; what matters must be in the summary, a kept path, or the PR before `apply` runs.
