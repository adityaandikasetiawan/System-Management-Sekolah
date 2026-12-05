# Security gates & remaining work

1. **Critical:** dedicated PostgreSQL schema, migrations, transactions, uniqueness/foreign keys, scoped row-level authorization for every endpoint; fix legacy roles, parent-child relations and data minimization.
2. **Critical:** dedicated finance ledger, idempotent payment webhooks with signature verification and reconciliation; no simulated payment acceptance as real money.
3. **High:** secure browser authentication with HttpOnly Secure SameSite cookies, CSRF defense, refresh/revocation, MFA for privileged users, password reset, persistent login attempt limits by IP and account.
4. **High:** test tenant isolation and teacher/class scope, object-level authorization, file validation/virus scan, audit tamper resistance.
5. **High:** encrypted backups and tested restore, TLS, secrets vault, log retention, privacy and consent controls.
6. **High:** dedicated implementations for all FR-01–FR-104; automated tests mapped to each FR and TC, load tests, UAT sign-off and go/no-go checklist.

This release includes an initial persistent account lockout and a role-filtered interactive API workspace, but no security certification or production readiness claim.
