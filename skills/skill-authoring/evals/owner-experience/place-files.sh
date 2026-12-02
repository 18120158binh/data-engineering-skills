#!/usr/bin/env bash
# A small skills repo with one related skill and one shared principle.
set -eu

git init -q -b main .
git config user.name "Data Team"
git config user.email "team@example.com"

mkdir -p skills/deploy-checklist skills/principle-measure-on-production-sized-data

cat > skills/deploy-checklist/SKILL.md <<'SKILL'
---
name: deploy-checklist
description: Run the release checklist before deploying the web service. Use it when someone says "deploy", "release", or "ship it".
---

# Deploy checklist

1. Run `make test`.
2. Tag the release.
3. Post the changelog in the team channel.
SKILL

cat > skills/principle-measure-on-production-sized-data/SKILL.md <<'SKILL'
---
name: principle-measure-on-production-sized-data
description: Apply when judging the speed of a query, a migration, or a job. Measure it on a copy with production-sized data, never on a small development database.
---

# Measure on production-sized data

Judge speed only from a run on a copy with production-sized data.

**Why:** a planner picks different plans for small tables, so a query that is fast in development can scan millions of rows in production.

**The test:**

1. On how many rows was this measured?
2. Is that within ten times of production?
SKILL

git add -A
git commit -q -m "chore: existing skills"
