# Mistakes log

One row per mistake whose fix landed. A class that happens twice needs an enforcer.

| Date | PR | Class | What happened | Enforcer |
| --- | --- | --- | --- | --- |
| 2026-12-09 | #1 | stale output on rerun | A rerun review round reported an old second reviewer's reply | candidate |
| 2026-12-09 | #1 | unguarded external output | null JSON from an agy review run crashed the review instead of skipping | candidate |
| 2026-12-09 | #1 | qa not rerun after fixes | The QA table pointed at an older commit than the PR head | candidate |
