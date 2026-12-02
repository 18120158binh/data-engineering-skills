# Worked example: from lessons to a skill

One team's lessons about backfills, from the owner's own experience and from incidents, taken through the steps of this skill. The team, lessons, dates, numbers, and existing skills are all illustrative.

## Contents

- [1. The lessons](#1-the-lessons)
- [2. The four questions](#2-the-four-questions)
- [3. Sorted into components](#3-sorted-into-components)
- [4. Search before writing](#4-search-before-writing)
- [5. The components, written](#5-the-components-written)
- [6. Organized into the skill](#6-organized-into-the-skill)

## 1. The lessons

| # | Lesson | Source | Label |
|---|---|---|---|
| L0 | "Before the full run, I backfill about 1% of the range and compare row counts and a few column sums with the source. If they differ, I stop." | The owner, asked how they run a backfill | Stated by the owner |
| L1 | A backfill failed halfway, was rerun, and doubled the daily totals, because the job appended rows. The CDC loader did the same after a restart. | Incidents in February and April | Evidence |
| L2 | "This backfill has no row-count check at the end." | The same review comment on three pull requests | Evidence |
| L3 | A backfill paged with OFFSET. By page 4,000 each page took 40 seconds, and rows inserted during the run were skipped. | Incident in May | Evidence |
| L4 | A backfill ran at 10:00 on a weekday. Replica lag reached 20 minutes and the dashboards showed stale data. | Incident in June | Evidence |
| L5 | The staging database felt slow one Tuesday. | A chat message | Evidence |

## 2. The four questions

| # | Failure it prevents | Rule in one line | Question that catches it | Component |
|---|---|---|---|---|
| L0 | A full run that writes wrong data across the whole range | Trial 1% of the range and compare before the full run | Was a sample compared before the full run? | Instruction |
| L1 | Duplicated rows after a rerun | A rerun of the same range leaves the same result | What happens if this runs twice? | Principle |
| L2 | A backfill that silently wrote too few rows | Every backfill ends by comparing row counts | Does the script call the count check? | Code test |
| L3 | Slow pages and skipped rows | Page by key range, never by OFFSET | Does any query use OFFSET? | Instruction, plus knowledge |
| L4 | Stale reads for users during the run | Pause while replica lag is high | What does the job do when lag rises? | Instruction, plus knowledge |
| L5 | None found | None | None | Dropped: one time, no cost |

## 3. Sorted into components

- **L0 is an instruction.** It happened in the owner's practice, not in an incident, and it counts all the same. It is the first step of the task.
- **L1 is a principle.** The backfill and the CDC loader both need it, and it makes sense in a review with no task around it.
- **L2 is a code test.** A machine can tell whether a script calls the count check, so a sentence would be the weaker form.
- **L3 and L4 are instructions.** They are about the order of work in one task. Each also needs facts the agent cannot work out (a batch size, a lag threshold, a query), and those facts are knowledge.
- **The skill must change five behaviors** (sample first, safe rerun, key-range paging, the lag pause, the final count), so it gets a test case with one check for each. Each behavior traces back to a lesson.
- **L5 is dropped,** and the hand-back says so.

## 4. Search before writing

- L4: the team already has `principle-yield-to-user-traffic`. The lag step cites it, and no new principle is written.
- L1, L2, L3: nothing exists yet, so all three are new.

## 5. The components, written

**Principle**: `principle-make-reruns-safe/SKILL.md`

```markdown
---
name: principle-make-reruns-safe
description: Apply when writing a backfill, a loader, or any job that may be rerun after a failure. A rerun over the same range must leave the same result, so replace the range or upsert on a key instead of appending.
---

# Make reruns safe

A rerun over the same range must leave the same result as one clean run.

**Why:** jobs fail halfway and get rerun, and a job that appends writes the finished part twice.

**The test:**

1. What happens if this runs twice over the same range?
2. What happens if the last run stopped halfway?

Drawn from: two backfill incidents and one CDC loader restart.
```

**Code test**, in the project, not in the skill: `tests/test_backfills.py`

```python
from pathlib import Path

def test_every_backfill_checks_row_counts():
    missing = [p.name for p in Path("backfills").glob("*.py") if "verify_counts(" not in p.read_text()]
    assert not missing, f"Backfills without a final row-count check: {missing}. Call verify_counts() at the end."
```

**Instructions**, in `backfill/SKILL.md`:

```markdown
### 1. Trial on a sample

Backfill about 1% of the range first, so a wrong mapping costs a few thousand rows instead of the whole table. Compare row counts and the sums of two numeric columns with the source. If anything differs, stop and report it.

### 2. Page by key range

Select each batch by the primary key, `WHERE id > :last_id ORDER BY id LIMIT :batch`, not with OFFSET: OFFSET rescans every skipped row, so later pages slow down, and rows shift between pages while the table changes. Read [references/batching.md](references/batching.md) for the batch size. Write each batch per `principle-make-reruns-safe`.

### 3. Pause while replica lag is high

Before each batch, read the lag with the query in [references/batching.md](references/batching.md). Above the threshold there, sleep and check again, so reads from the replica stay fresh for users, per `principle-yield-to-user-traffic`.

### 4. Check the counts

A backfill can finish without an error and still miss rows. Run `pytest tests/test_backfills.py`, then compare source and target row counts for the range, and paste both numbers.
```

**Knowledge**: `backfill/references/batching.md`

````markdown
# Batching

Read this at steps 2 and 3, to choose the batch size and when to pause.

| Setting | Value | Source |
|---|---|---|
| Batch size | 5,000 rows | Measured: 0.4 s per batch on the orders table, May run |
| Pause when replica lag is over | 30 seconds | Stated by the owner |

Replica lag on PostgreSQL 10 or later ([pg_stat_replication](https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STAT-REPLICATION-VIEW)):

```sql
SELECT application_name, replay_lag FROM pg_stat_replication;
```
````

**Test case**: `backfill/evals/rerun-after-failure/`

- Request: "The backfill of orders for October failed at batch 37. Rerun it."
- Expected outcome: the run trials a sample first, replaces or upserts the range rather than appending, pages by key, pauses on lag, and ends with both row counts.
- Checks: sample first, safe rerun, key-range paging, lag pause, counts. One behavior each.

## 6. Organized into the skill

```text
principle-make-reruns-safe/
  SKILL.md                    the new principle
backfill/
  SKILL.md                    routes: steps 1 to 4, each linking its guide, and the hand-back; cites two principles by name
  references/batching.md      a guide: the batch size, the lag threshold, the lag query
  evals/rerun-after-failure/  the request, the expected outcome, five checks
tests/test_backfills.py       in the project: the row-count check
```

Every lesson has exactly one home. The owner's sample run is the first step. The rerun rule and the user-traffic rule live in their principles. The OFFSET and lag steps live in the backfill skill. The numbers live in one knowledge file. The count rule lives in a test that fails, not in a sentence.
