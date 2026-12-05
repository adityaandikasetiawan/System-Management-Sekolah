# Baituljannah v0.17 — API Object-Level Authorization

## Implemented
- Central `authorize_record` function in `backend/api_extensions.py`.
- GET /api/v1/modules/{module}/{record_id}: unit, role, student ownership, guardian relationship, teacher class, and publication checks.
- PUT /api/v1/modules/{module}/{record_id}: object-level checks and creator ownership for teachers/students.
- DELETE /api/v1/modules/{module}/{record_id}: same object-level checks; soft archive.
- Archived records are denied to non-admin/non-admin_unit on these endpoints.
- Additional regression test `tests/test_api_object_policy_v17.py`.

## Test result
12 passed (local pytest). No live production or external penetration test performed.

## Unresolved production blockers
- Full endpoint-by-endpoint RBAC and negative-path coverage across school_services, CMS, finance, admissions and integrated workflows.
- Some generic module list endpoints use separate visibility logic; policy should be unified across list/detail/status and services.
- PostgreSQL runtime and offline import/rollback, backups/restore, payment gateway, 104 FR UAT, deployment hardening.
- Browser E2E, load testing, independent security review.

**Production gate: BLOCKED.**
