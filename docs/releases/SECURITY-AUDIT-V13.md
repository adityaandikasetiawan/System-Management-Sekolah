# Baituljannah v0.13 — Security regression and critical audit

## Evidence (2026-11-17)
Run: `cd baituljannah && python -m pytest -q`.
Result: **8 passed**. This is a local source-code regression test, not a penetration test or production certification.

### Changes implemented
- Centralized fail-closed permission map for generic module `read`, `create`, `publish` operations. The existing endpoint-specific role and object checks remain in force.
- Reject inconsistent student/class references on module record creation.
- Validate module publication state transitions against allowed values.
- Enforce student ownership and class assignment when changing a module record status.
- Added a complete role × generic-module × action policy matrix test and object-access regression scenarios.

### Critical blockers (remain OPEN)
| ID | Finding | Status | Required evidence |
|---|---|---|---|
| AUD-001 | PostgreSQL production runtime and offline import/rollback | OPEN | Tested migration with row counts, checksums, rollback rehearsal |
| AUD-002 | 104 functional requirements complete | OPEN | FR-by-FR implementation, integration, UAT sign-off |
| AUD-003 | Authorization coverage of *all* endpoints | IN PROGRESS | Endpoint-by-role/object test coverage, independent security review |
| AUD-004 | Payment gateway security | OPEN | Signed webhook verification, idempotency, reconciliation tests |
| AUD-005 | Security assessment | OPEN | Dependency scan, SAST/DAST, pentest remediation evidence |
| AUD-006 | Backup and disaster recovery | OPEN | Encrypted backup and successful timed restore test |
| AUD-007 | Production deployment | OPEN | TLS, secrets, logging/monitoring, deployment and rollback rehearsal |

### Scope limitations
The generic module permission matrix is exhaustive for the current role/module/action policy, but does not exhaustively test every HTTP endpoint, query shape, tenancy relationship, concurrency condition or attacker-controlled input. The backend remains SQLite-based. No production database, external payment provider, external WhatsApp gateway, live deployment, physical device lab, or independent pentest was available for this audit. Do not use real student or payment data until blockers are closed.
