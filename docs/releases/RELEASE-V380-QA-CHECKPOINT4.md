# QA checkpoint 4 — v0.38.0

Baseline: checkpoint 3 (662 files, 48 distinct cases passed). All 51 remaining test IDs now passed. One previously passed case was rerun. Nine batches plus one targeted retest: 52 pass executions, one initial failure, no unresolved failures, total JUnit time 136.953 seconds. Cumulative 99/99 distinct collected cases passed across four checkpoints, not a single uninterrupted suite run.

QA-007: legacy cross-module test assumed unit 1 existed and was published. Added explicit published-unit fixture and HTTP status assertion. Initial failing XML preserved; retest passed. Production backend and frontend unchanged. No security guard weakened. Historical test results retained by case ID. API/FR registers carried forward, not re-counted. Database-wide integrity, exhaustive object RBAC, browser testing, UAT, production gateway and PostgreSQL remain open. Not production ready.
