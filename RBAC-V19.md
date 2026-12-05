# Baituljannah v0.19 — Role registry and access catalog

## Implemented
- Canonical 10 login roles: admin, admin_unit, principal, teacher, tu, staff, student, parent, librarian, counselor.
- Visitor remains unauthenticated and can only use explicitly public endpoints.
- `GET /api/v1/access/roles` returns the role catalog and current user role/scope.
- `GET /api/v1/access/permissions` returns effective **role-level** module action permissions. This is informational; server-side object checks remain authoritative.
- Regression tests and a role-catalog test exercising all ten roles.

## Security limitations / go-live blockers
- This release does **not** claim complete RBAC: 10 roles are defined but not all 77 method-routes have a verified role×unit×class×object positive/negative test matrix.
- `staff` is intentionally minimally privileged; assigning broader privileges requires explicit business policy.
- Additional role-specific endpoints, finance approvals, CMS publishing workflows, and student/guardian object isolation require comprehensive route tests.
- PostgreSQL, 104 FR, payment integration, backups, deployment and security assessment remain separate production blockers.
