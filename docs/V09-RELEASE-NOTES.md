# EduSphere SMS v0.9 — Integrated Workflows & Responsive Workspace

## Implemented
- Dedicated API endpoints: `/academic/classes` (GET/POST), `/academic/attendance-summary`, `/academic/grade-summary/{student_id}`, `/finance/summary`, `/finance/payments`, `/admissions` (GET), `/dashboard/overview`.
- Unit-scoped access for classes, student records, attendance, grades, finance, admissions, and dashboard.
- Responsive frontend `/site/workspace-v09.html` for mobile/tablet/desktop, consuming the same API and using cookie session + CSRF protection.
- Existing public site, unit portal, older workspace, CMS and backend endpoints preserved.
- New end-to-end integration test covers admin login, unit creation, class, student, attendance, grades, invoice, partial payment, summary and isolation of a second unit.

## Verified
- `python -m pytest tests -q` — 4 tests passed (development environment).
- `python -m py_compile backend/main.py` — passed.

## Known limitations / NOT production-ready
- Runtime still uses SQLite; PostgreSQL schema is preliminary, not active. A transactional PostgreSQL migration, connection pooling and migration tooling are required.
- This release does **not** implement all 104 functional requirements. The existing FR tracker documents the outstanding work. Many modules still use generic records rather than dedicated business workflows.
- Payments are manual bookkeeping, not payment gateway integration. No signed webhooks or idempotency yet.
- Responsive UI has CSS breakpoints but has not undergone real-device accessibility/visual testing.
- Audit logging and authorization need full security review; backup, monitoring, password reset, MFA, and penetration testing are outstanding.
- Public website and unit CMS are preserved, but content management workflows are not complete.

## Local run
`cd backend && pip install -r requirements.txt && SMS_COOKIE_SECURE=0 SMS_BOOTSTRAP_KEY=<secret> uvicorn main:app --reload`
Open `/site/workspace-v09.html` and `/site/portal.html`.
Use a strong, private `SMS_BOOTSTRAP_KEY`; never run with development cookie settings in production.
