# Baituljannah v0.15 — Connected API workflows

## Implemented
- `POST /api/v1/admissions/{application_id}/enroll`: only accepted applications; creates student and persistent applicant/student link atomically; repeat returns existing student.
- `GET /api/v1/admissions/{application_id}/enrollment`: scoped enrollment lookup.
- `POST /api/v1/finance/invoices/bulk`: creates invoices for active students in a class; rerun skips existing invoice (student, period, fee type).
- `GET /api/v1/students/{student_id}/overview`: combines authorized student record, grades, attendance and (for allowed roles) invoice balances.
- `GET /api/v1/units/{unit_id}/operations-summary`: per-unit applicant/student/payment/receivable totals.

## Testing
Run `python -m pytest -q tests`. Local result at package time: **10 passed**. This tests selected workflows, not full API coverage.

## Known limitations / release blockers
- Existing backend runs SQLite. PostgreSQL runtime, offline import, and rollback remain incomplete.
- Generic module APIs are not substitutes for complete domain-specific workflows or all 104 functional requirements.
- External payment gateway callbacks, reconciliation, notifications, email, and WhatsApp are not integrated.
- No independent penetration test, full RBAC endpoint matrix, production load test, or verified restore.
- CMS and existing responsive UI remain, but new workflow endpoints do not yet have dedicated frontend screens.
- Existing public admissions endpoint does not yet enforce applicant throttling or verified contact ownership; deploy behind appropriate controls only after hardening.

**Production status: BLOCKED.** Do not use real student/payment data until release gates pass.
