# Baituljannah v0.14 — API expansion and coverage

## Newly added routes

| Method | Path | Purpose |
|---|---|---|
| GET | /api/v1/catalog | Authenticated resource catalog |
| GET | /api/v1/students/{student_id} | Student detail, role and object-scoped |
| PATCH | /api/v1/students/{student_id} | Update student, admin/admin_unit/TU |
| GET | /api/v1/modules/{module}/{record_id} | Read one module record with object checks |
| PUT | /api/v1/modules/{module}/{record_id} | Edit record, resets status to draft |
| DELETE | /api/v1/modules/{module}/{record_id} | Soft archive with audit |

Existing endpoints are preserved. Authentication uses Bearer token or same-origin browser session, and state-changing browser requests require CSRF token. See `backend/main.py` and `backend/api_extensions.py`.

## Test evidence

`python -m pytest -q tests`: 9 passed in local environment. New test checks unauthorized requests, cross-unit student and module access, update, draft reset, archive, and unknown module rejection. This does **not** establish full endpoint coverage.

## Known remaining production blockers

- PostgreSQL runtime, full offline import and rollback not implemented.
- 104 FR not fully implemented or verified; generic module records do not satisfy domain-specific workflows.
- Payment gateway signature verification, idempotency and reconciliation not implemented.
- Endpoint-wide RBAC matrix, threat modeling, independent security review, and penetration testing incomplete.
- Backup/restore drills, TLS/secrets deployment, monitoring and load testing incomplete.
- Parent and student class/object checks require full adversarial test suite.
- No full CMS media pipeline, file scanning, or comprehensive UI E2E test suite.

**Production gate: BLOCKED.**
