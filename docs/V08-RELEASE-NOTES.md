# EduSphere SMS v0.8 — Browser Session Foundation

## Implemented and tested
- Browser login `POST /auth/browser/login` issues HttpOnly, SameSite=Strict session cookie; `Secure` enabled by default (disable ONLY for local HTTP tests).
- Browser uses same-origin requests, with CSRF header required for state-changing cookie-authenticated requests.
- Browser logout `POST /auth/browser/logout` revokes the server session and clears cookies.
- Static frontend hosted at `/site/workspace.html`, public portal at `/site/portal.html`, API same origin.
- Existing bearer-token API remains available for compatibility; browser workspace no longer uses bearer tokens.
- PostgreSQL target DDL supplied in `backend/postgresql_schema.sql` for planning and review.
- Three backend test cases pass (previous CMS and identity tests, new cookie/CSRF test).

## NOT implemented / release blockers
- **PostgreSQL is not connected to the application.** Runtime remains SQLite. Target DDL is NOT a migration utility; no production database cutover was performed.
- Password reset, MFA, session device management, centralized observability, backup/restore and penetration testing are not complete.
- Current generic module-record APIs do not implement all 104 functional requirements. Tracker is not a completion certificate.
- Public site remains a prototype, and dedicated per-role UIs are incomplete.
- Cookie login should only be deployed behind HTTPS, with `SMS_COOKIE_SECURE=1`, strict trusted hosts, and reverse-proxy security configuration.
- Existing v0.7 business endpoints require a full authorization audit and automated role-by-role tests.

## Run locally
```
cd backend
python -m pip install -r requirements.txt
SMS_COOKIE_SECURE=0 SMS_BOOTSTRAP_KEY=local-long-secret uvicorn main:app --reload
```
Open `http://127.0.0.1:8000/site/workspace.html` or `/site/portal.html`. For real deployments, keep secure cookies enabled and use HTTPS.

## Next
Build a tested PostgreSQL adapter/migration with rollback and parity tests, add role-based end-to-end tests for each FR, and implement domain-specific workflows rather than generic module placeholders.
