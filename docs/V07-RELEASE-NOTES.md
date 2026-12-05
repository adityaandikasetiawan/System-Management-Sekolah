# EduSphere SMS v0.7 — Identity & Access Foundation

## Implemented
- Server-side unit-scoped user creation and listing, with role restrictions.
- Parent/student identity linkage to an existing student in the same unit.
- Password change with old-password verification and full session revocation.
- Logout from all sessions.
- 12-character minimum for newly provisioned accounts; existing accounts retain prior credentials until changed.
- HTTP security headers and regression tests.

## Not implemented / production blockers
- PostgreSQL migration (the current runtime is SQLite).
- Browser-safe session handling (the existing frontend still uses a bearer-token prototype; never store tokens in localStorage).
- MFA, password reset flow, email verification, password policy enforcement on legacy users.
- Tenant-safe DB row-level security and automated authorization coverage for every endpoint.
- Full functional workflows for all 104 FRs, payment gateway/webhooks, notifications, and external integrations.
- Deployment with TLS, backups, secret management, observability, security assessment and UAT.

## Run tests
`python -m pip install -r backend/requirements.txt pytest httpx`
`python -m pytest -q tests/`

Do not deploy this release with real student, parent, or financial information.
