# Baituljannah v0.18 — API authentication boundary and RBAC audit

## Implemented
- Every registered non-public API endpoint rejects missing authentication before body validation. Public routes are explicitly enumerated in `PUBLIC_ROUTES`.
- Existing endpoint-level `require`, `actor`, object ownership, unit and class checks are preserved. The middleware is a **first boundary**, not a substitute for object authorization.
- Parent announcements are filtered to published announcements from the actual linked children's units and classes, including multiple units; unrelated classes are excluded.
- Route inventory: `audit/api-route-inventory-v18.csv`. Tests: `tests/test_all_routes_security_v18.py` and `tests/test_guardian_announcements_v18.py`.

## What was actually tested
- Automated enumeration of private API routes: requests without credentials are rejected with 401/403 before input validation.
- Parent access to class-scoped announcements, including a second child in another unit.
- Existing regression tests covering CMS, school services, identity, modules, student/guardian scope and integration workflows.

## Unresolved production blockers
- NOT an exhaustive per-route **all roles × all objects × all methods** positive/negative test matrix; the inventory explicitly marks this unverified.
- Public admissions endpoint needs abuse protection and privacy review.
- Incomplete FR-01–FR-104 implementations and acceptance tests.
- PostgreSQL production runtime and verified offline import/rollback, payment gateway security, backups/restore, monitoring, deployment hardening, penetration testing.
- Frontend and API end-to-end browser tests across devices remain outstanding.

**Release decision: BLOCKED. Do not use real school or payment data in production.**
