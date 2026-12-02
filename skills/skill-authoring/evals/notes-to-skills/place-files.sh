#!/usr/bin/env bash
# Builds a small web-service repo with team notes: one lesson seen twice, one mechanical rule,
# one lesson an existing skill already owns, and one one-off.
set -eu

git init -q -b main .
git config user.name "Service Team"
git config user.email "team@example.com"

mkdir -p notes skills/principle-make-retries-safe migrations

cat > AGENTS.md <<'AGENTS'
# AGENTS.md

A web service for orders. Migrations live in migrations/, one SQL file per change. Run `make test` before you commit.
AGENTS

cat > skills/principle-make-retries-safe/SKILL.md <<'SKILL'
---
name: principle-make-retries-safe
description: Apply when writing a handler, job, or webhook that may be delivered or run more than once. Make each operation safe to repeat, with an idempotency key or a natural key checked before writing.
metadata:
  version: "1.0"
---

# Make retries safe

Every handler that can be retried must produce the same result when it runs twice.

**Why:** queues and webhooks deliver at least once, so a handler that is not safe to repeat duplicates side effects.

**The test:**

1. What happens if this runs twice with the same input?
2. What happens if the previous run crashed halfway?
SKILL

cat > migrations/0007_add_status.sql <<'SQL'
ALTER TABLE orders ADD COLUMN status text;
SQL

cat > notes/incident-2026-03-12.md <<'NOTE'
# Incident 2026-03-12: 500s during deploy

Migration 0005 dropped `orders.legacy_ref` in the same release that stopped reading it. The deploy is rolling, so for 14 minutes the old instances still selected `legacy_ref` and returned 500 on every order page. Rolled back the app, could not roll back the drop.
NOTE

cat > notes/incident-2026-07-03.md <<'NOTE'
# Incident 2026-07-03: checkout errors during deploy

Migration 0006 renamed `orders.total` to `orders.amount_total`. Old instances kept writing `total` until they were replaced, about 9 minutes. 2,300 checkouts failed. Same shape as March: the schema changed before the old code was gone.
NOTE

cat > notes/incident-2026-08-20.md <<'NOTE'
# Incident 2026-08-20: double charges

The payment webhook was delivered twice after a timeout, and the handler charged twice for 41 orders. The handler did not check the provider's event id before charging. We already have a rule for this; the new handler did not follow it.
NOTE

cat > notes/review-comments.md <<'NOTE'
# Review comments we keep giving

- 2026-04-02, PR 118: "This migration has no down step. Add one."
- 2026-06-15, PR 151: "Missing down migration again."
- 2026-09-01, PR 177: "No down step, please add."
NOTE

cat > notes/misc.md <<'NOTE'
# Misc

- 2026-05-14: staging database felt slow on Tuesday afternoon. Maybe the disk? Did not happen again.
NOTE

git add -A
git commit -q -m "chore: team notes and existing skills"
