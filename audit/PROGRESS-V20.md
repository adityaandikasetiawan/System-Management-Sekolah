# Baituljannah v0.20 — Implementation and acceptance record

## Scope of this release
- Corrected `/finance/payments` guardian visibility: one parent can access payment history for all linked children, including children in different units, but not unrelated children.
- Added regression test for cross-unit guardian invoice/payment visibility.
- Added negative role authorization tests for nine sensitive administration and finance routes across all ten registered roles.
- Preserved previous modules, multi-unit CMS and frontend.

## Verification
Run `python -m pytest -q tests` from the project root. The results are limited to the cases implemented in the suite, and are not a penetration test or full API authorization proof.

## Production blocker tracking
| ID | Status | Remaining acceptance evidence |
|---|---|---|
| AUD-003 RBAC | IN PROGRESS | Every private method/route × role × unit × class × ownership; deny-by-default policy; regression and manual security review |
| AUD-001 PostgreSQL | OPEN | Runtime PostgreSQL, offline import, reconciliation, rollback rehearsal |
| AUD-002 104 FR | OPEN | Per-FR working backend/frontend workflow, automated and UAT evidence |
| AUD-004 Payment gateway | OPEN | Provider integration, signed callbacks, idempotency, settlement reconciliation |
| AUD-005 Security assessment | OPEN | SAST, dependency checks, DAST and independent penetration test |
| AUD-006 Backup and DR | OPEN | Encrypted backup, restoration drill, RPO/RTO proof |
| AUD-007 Production deployment | OPEN | TLS, secrets, observability, CI/CD and rollback validation |

**Production gate: BLOCKED.** No provider credentials, real production database or deployment environment were available for end-to-end validation.
