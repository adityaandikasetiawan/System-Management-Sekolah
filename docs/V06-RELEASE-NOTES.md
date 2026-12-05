# EduSphere SMS v0.6 — CMS API & public unit portal

## Implemented
- `/public/units/{slug}/content?module=announcements|calendar`: published-only public content, scoped to a published unit.
- `/admin/units/mine`: returns all units for central admin, only own unit for unit admin.
- `PATCH /modules/{module}/{record_id}/status`: audited draft/published/archived status changes with unit checks.
- Restricted module list for teacher classes and student/parent data; public-facing roles only see published records.
- `unit-live.html?unit=<slug>` displays live unit profile, announcements, and calendar with safe text rendering.
- Automated API test for private draft exclusion, publish workflow, and unauthorized access.

## Important limits
- Backend is still SQLite-based; PostgreSQL migration has not happened.
- Login uses bearer tokens in frontend memory; full production session/cookie/CSRF design remains outstanding.
- Public unit page currently uses a localhost API by default; deploy with HTTPS and a configured API URL.
- Unit pages have no asset upload management, editorial approval workflow, or custom theme editor.
- 104 FR tracker remains the scope ledger, NOT a claim that 104 features are implemented.
- No penetration test, production load test, payment provider integration, or go-live approval has occurred.
- The module_records table is a temporary generic store and not a substitute for dedicated relational business entities.

## Run
`cd backend && pip install -r requirements.txt && uvicorn main:app --reload`
Open `unit-live.html?unit=<published-unit-slug>` with a local static server.
Tests: `pip install pytest httpx && pytest -q tests` from project root.

## Next critical priorities
1. PostgreSQL migrations and backups/restore tests.
2. Secure browser session architecture, account provisioning, complete per-resource RBAC.
3. Replace generic modules with dedicated academic, finance, PPDB, LMS, exam schemas and workflows.
4. Integration tests mapped to all 104 functional requirements and security assessment.
