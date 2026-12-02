# Retention

Read this when a task or batch ends, and when the task folder (`.pm/` or wherever the repository keeps run state) grows. Workers and worktrees are closed after a merge, but the task folder is not, unless someone closes it: in one repository it reached about 170 entries and 2.9 GB of finished batches, state snapshots, about a hundred watch markers, scratch checkouts, and duplicated evidence, while the record of what each batch decided sat somewhere in the middle of it.

## Contents

- [Closing a batch](#closing-a-batch)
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
3. writes the outcome to the task state and ends it with a line the script can read:
   `CLOSED <YYYY-MM-DD> <merged #PR (sha) | abandoned: why | superseded by <task>>`
   and sets `status: closed`;
4. records each item still unresolved (a live check after deploy, a follow-up, an open question) in the state's `## Blocker and next action`, so the summary carries it.

The folder itself stays until its keep period ends; [Running it](#running-it) handles the rest.

A task left without a state, or with a state that does not say closed, is never cleaned: the script cannot tell finished work from paused work, and guessing wrong loses work. Closing properly is what makes cleanup possible later.

## Settings

The repository can set them in `.pm/retention.yaml` (flat keys; a list is `- item` lines, and a listed key replaces its default) or in its instructions; without either, the defaults hold:

```yaml
keep_days: 14          # a closed task stays this many days after its CLOSED date
size_cap_mb: 1024      # the plan warns when the task folder is larger
lesson_log: retros.md  # never touched
duplicate_min_kb: 1024 # smaller identical files are not worth comparing
temp:                  # removable files, by name
  - "*.watched"
  - "*.pid"
  - "*port-forward*.log"
  - "*.tmp"
snapshots:             # top-level state snapshots, moved to archive/snapshots/
  - "state-*.md"
keep:                  # paths relative to the task folder, never touched
  - "results"
```

## Classes

| Class | What | Done on apply |
|---|---|---|
| temp | `temp` patterns at the top level and in closed tasks; empty task folders; large copies inside a closed task of a file kept elsewhere | removed; a duplicate only when both SHA-256 sums still match the ones planned |
| snapshot | top-level `snapshots` older than `keep_days` | moved to `archive/snapshots/` |
| archive (summarize-then-archive) | a closed task past `keep_days` | removed once its summary is complete; files marked keep stay in place; a git checkout inside is removed through git |
| keep | everything protected, with the reason | nothing |

## Protection

The script keeps, and says why:

- the top-level state, the lesson log, the settings file, the archive folder, and the watcher's stamp file;
- every task whose state is not closed, whose state contradicts itself (a `CLOSED` line under `status: active`), or that has no state;
- a task with an `incident: open` or `rca: open | unresolved` line;
- any path a running process names in its command line or uses as its working folder; when it cannot read the running processes, it keeps every task and `apply` refuses;
- anything marked keep: a `KEEP` or `.keep` file in a folder, or a `keep` pattern;
- a task holding a git checkout with uncommitted changes, a HEAD on no remote branch, or a local branch with commits on no remote (verify that the work landed, then remove it by hand or push it);
- symlinks (never followed) and top-level files of no known kind.

When in doubt it keeps. To clean something it keeps, settle the doubt (close the state, push or verify the checkout, resolve the incident), never the script.

## The archive summary

`retention.py summary --task <task-id>` writes a draft `.pm/archive/<task-id>.md` from the task's state, with `TODO` wherever the state had nothing. Fill it in; `apply` refuses a summary that still says `TODO` or lacks a section. Keep it short: what a later session needs to know without the evidence.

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

`plan` changes nothing and is safe at any time; run it when a batch closes and when the folder passes its size cap, and show the result to the user. `apply` deletes files, so run it only on the user's explicit request, after they have seen the plan. It plans again before acting, so anything that changed since is judged afresh.

## Recovery

`.pm/archive/index.md` lists every archived task with its date, a link to its summary, and any evidence kept in place. A session resuming a task it cannot find in `.pm/` reads the index before concluding the task never existed, and a summary's `## Evidence` says where to look for more. Removed files are not recoverable from the script; what matters must be in the summary, a kept path, or the PR before `apply` runs.
