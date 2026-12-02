#!/usr/bin/env bash
# Builds a small orders service whose migration runner has one non-obvious rule:
# every file runs inside a transaction unless its first line opts out.
set -eu

git init -q -b main .
git config user.name "Service Team"
git config user.email "team@example.com"

mkdir -p migrations scripts skills

cat > AGENTS.md <<'AGENTS'
# AGENTS.md

A web service for orders on PostgreSQL 16. Migrations live in migrations/, one numbered SQL file per change, applied in order by scripts/migrate.sh. The orders table has about 80 million rows and serves traffic all day.
AGENTS

cat > scripts/migrate.sh <<'SH'
#!/usr/bin/env bash
# Applies pending migrations in file-name order and records each in schema_migrations.
set -euo pipefail
for f in migrations/*.sql; do
  v=$(basename "$f" .sql)
  psql -tAc "SELECT 1 FROM schema_migrations WHERE version = '$v'" | grep -q 1 && continue
  if head -1 "$f" | grep -q '^-- migrate: no-transaction'; then
    psql -v ON_ERROR_STOP=1 -f "$f"
  else
    psql -v ON_ERROR_STOP=1 -1 -f "$f"   # -1 wraps the whole file in one transaction
  fi
  psql -c "INSERT INTO schema_migrations (version) VALUES ('$v')"
done
SH
chmod +x scripts/migrate.sh

cat > migrations/0001_create_orders.sql <<'SQL'
CREATE TABLE orders (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  customer_id bigint NOT NULL,
  total numeric(12,2) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
SQL

cat > migrations/0002_index_created_at.sql <<'SQL'
-- migrate: no-transaction
CREATE INDEX CONCURRENTLY IF NOT EXISTS orders_created_at_idx ON orders (created_at);
SQL

git add -A
git commit -q -m "chore: orders service with migration runner"
