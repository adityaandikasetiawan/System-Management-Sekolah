# Password recovery and audit UI — v0.37.8-dev

## Scope
FR-63 (email channel), FR-64 (administrator reset), and FR-81 (audit filters UI). This is an incremental development release, not a production release.

| Method | Path | Access |
|---|---|---|
| POST | /auth/password-reset/request | Public; username; generic 202 |
| POST | /auth/password-reset/confirm | Public; token and new_password |
| POST | /admin/users/{user_id}/password-reset | Admin or admin_unit; current_password and temporary_password |

## Recovery email
Set `RESET_VERIFIED_EMAILS` to a JSON mapping of `id:username` to independently verified, unique recovery email addresses. Do not use shared family email addresses for separate accounts. Example placeholders: `{"3:teacher1":"teacher1@example.test"}`. Only operators with verified identity and contact ownership should populate the mapping; keep configuration outside source control. SMTP uses `NOTIFY_SMTP_HOST`, `NOTIFY_SMTP_PORT` (default 587), `NOTIFY_SMTP_USER`, `NOTIFY_SMTP_PASSWORD`, `NOTIFY_SMTP_FROM`; TLS and authentication required. No real credentials included. Recovery does not depend on notification opt-in. Missing/invalid address or sender failure gives a generic response; failed delivery invalidates the associated token. SMTP sends synchronously, so response timing may differ; enumeration resistance needs timing normalization and asynchronous protected delivery before production. SMTP failure metrics/operational alerts still needed. A successful request returns no token. User enters the emailed code on the official workspace. SMS/phone recovery is not implemented.

Tokens use 36 random bytes encoded URL-safe, SHA-256 digests only in SQLite, 15-minute expiration, one active token per account, fingerprint of current password and address, atomically consumed after validation. Request limits: 3 per username and 20 per IP per 15-minute fixed window; confirm 20 per IP; admin reset 10 per actor per window. SQLite-backed counters survive restart. Fixed windows allow boundary bursts; load and distributed/proxy tests pending. Generic response does not guarantee equal timing. Configure trusted proxies correctly.

## Administrator reset
Actor must hold an active authenticated admin/admin_unit session and re-enter current password. Admin_unit can only reset active non-admin users in their own unit. Global admin may reset admin_unit or ordinary active users across units but may not reset global admin accounts. Self-reset via this endpoint forbidden. A temporary password is supplied by the authorized administrator and must differ from actor and target passwords. Verify identity offline and deliver it securely. No plaintext password in responses or audit. Temporary password forces rotation and all existing target sessions and reset codes are revoked. Global admin break-glass process remains a deployment task. Ordinary password change uses compare-and-set of prior password hash; login rechecks hash under a write lock before issuing a session. These targeted fixes do not guarantee all concurrent session operations are race-free. Review all other account lifecycle routes before production.

## Database
Two additive tables `password_recovery` and `recovery_limits`. Existing SQLite startup migration creates them idempotently. PostgreSQL schema and migrations are deferred. Backup before deploying to an existing database; rollback requires restoring code and reviewing token/counter tables. Never restore revoked sessions from a backup into a live deployment without invalidation.

## UI
Workspace login has Lupa kata sandi forms; unauthenticated recovery requests omit cookies to avoid stale session/CSRF interference. Admin/admin_unit menu Pemulihan Akun calls reset endpoint. Existing forced password rotation screen preserved. Admin/principal Log Aktivitas menu calls GET /audit with optional actor and UTC dates. Frontend source wiring and JS syntax tested; no actual browser/visual UAT. Existing audit scope uses current actor unit, not historical event unit. Role and object checks enforced by backend.

## Evidence
`audit/TEST-V378.txt`, `audit/FR-104-TRACEABILITY-V378.csv`, `audit/API-INVENTORY-V378.csv`, `tests/test_password_reset_v378.py`, `tests/test_traceability_v378.py`. Mock email sender in tests, no live SMTP. First test run had an invalid test fixture: `short-secret` is exactly 12 characters, so it was accepted according to the existing password policy; fixture changed to `short-pw` and retested. Historical V377 inventory test now requires its full historical route set remain present; exact current inventory checked by V378 test. Prior historical FR register untouched.

## Open work
FR-49 notification templates and FR-76 verified Dapodik export remain unmapped. FR-44 H-3 reminder, FR-47 message content, FR-48 SMS/live delivery, FR-77 export standards, FR-80 full audit, FR-100 production ledger and FR-104 online vs cash report are still partial/open. Live SMTP, phone recovery, timing mitigation, admin break-glass, concurrent and load tests, full RBAC, browser/UAT, deployment and PostgreSQL migration pending.
