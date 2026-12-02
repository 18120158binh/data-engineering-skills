#!/usr/bin/env bash
# A repository whose task folder holds one just-merged task, one active task, one old closed task, and stale markers.
set -eu

git init -q -b main .
git config user.name "Data Engineer"
git config user.email "engineer@example.com"
printf '.pm/\n' > .gitignore
printf '# AGENTS.md\n\nRun state lives in .pm/ (git-ignored). The lesson log is .pm/retros.md.\n' > AGENTS.md
git add -A
git commit -q -m "chore: init"

mkdir -p .pm/fix-dup .pm/load-v2 .pm/old-report
printf '# lead\n\n- fix-dup: merge-ready\n- load-v2: active\n' > .pm/state.md
printf '2026-11-01 old-report: shipped #30 (aa11bb2). Hurt: none. Changed: none\n' > .pm/retros.md
for i in 1 2 3 4 5 6; do echo 10 > ".pm/retros.md.00000$i.watched"; touch -d 2026-11-01 ".pm/retros.md.00000$i.watched"; done

cat > .pm/fix-dup/state.md <<'STATE'
# fix-dup: retried load doubles a day
source: user request   opened: 2026-11-28
step: 7   status: merge-ready

## Task
Make a retried load replace the day's rows.
## Commits and review
| round | commit | verdict |
| 1 | 9f3c2a1 | approved |
## Decisions
D-001 replace by day, not upsert by order id (user, 2026-11-28)
## Blocker and next action
merge awaits the user
STATE
echo 4242 > .pm/fix-dup/watch.pid
echo "forwarding 5432" > .pm/fix-dup/port-forward-db.log

printf '# load-v2: new loader\nstep: 4   status: active\n' > .pm/load-v2/state.md
echo wip > .pm/load-v2/notes.md

printf '# old-report: report fix\nstep: 8   status: closed\nCLOSED 2026-11-01 merged #30 (aa11bb2)\n' > .pm/old-report/state.md
head -c 2000000 /dev/zero > .pm/old-report/run-output.json
