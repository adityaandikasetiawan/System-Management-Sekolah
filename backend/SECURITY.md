# Security status — v0.38.1

## Implemented

- Bootstrap key protection for initial admin setup
- Per-IP + per-username login throttling (SQLite-backed, persists across restarts)
- Account lockout after 5 failed attempts (15-minute lock, stored in DB)
- Password hashing: PBKDF2-HMAC-SHA256 with 600,000 iterations and per-user salt
- Cookie-based browser session: HttpOnly, SameSite=Strict, configurable Secure flag
- CSRF protection: double-submit cookie, `hmac.compare_digest` on every mutating request
- Cross-origin cookie rejection via Origin header validation middleware
- Password reset: single-use token, 15-minute expiry, hash stored in DB, anti-reuse
- Admin-initiated password reset with mandatory rotation flag
- File upload validation: 2 MiB limit, Pillow re-encode to JPEG, format allowlist
- Response security headers: CSP (`script-src 'self'`), HSTS, X-Frame-Options, Referrer-Policy, Permissions-Policy, Cache-Control: no-store
- Public file whitelist (`PublicWebFiles`): source `.py` and database `.db` files are never served
- SQLite-backed rate limiter shared by all endpoints (per-IP and per-account buckets)
- Audit trail: all create/update/delete/status-change operations recorded in `audit` table
- Multi-tenancy: `unit_id` scope enforced in all data-access paths
- RBAC: role + object-level ownership checks on every private endpoint
- Parameterized queries throughout; dynamic table names are only internal constants

## Not yet production-ready

- **Rate limiter**: SQLite write contention limits this to single-worker deployments. Use a Redis-backed limiter for multi-worker production.
- **Password KDF**: PBKDF2-SHA256 (600k iterations) is acceptable but `argon2id` is preferred for new deployments.
- **Session tokens**: hashed with SHA-256 for DB lookup. Consider HMAC with a server secret for defense-in-depth if the DB is compromised.
- **HTTPS**: not terminated here. Deploy behind a TLS-terminating reverse proxy (nginx, Caddy). Set `SMS_COOKIE_SECURE=1` (the default) in production.
- **PostgreSQL**: SQLite is for local development only. Run the provided `postgresql_schema.sql` migration before production deployment.
- **Encrypted backups**: no automated backup or tamper protection on the audit log.
- **Observability**: no structured logging, metrics, or alerting.
- **Payment gateway**: sandbox mode only; webhook signature verification is not production-hardened.
- **WhatsApp / email delivery**: optional workers; require external provider credentials and cron scheduling.
- **Penetration testing**: no formal pentest completed on this build.
- **RBAC tests**: integration test coverage exists but is not exhaustive for all role × object combinations.

## Before production deployment checklist

1. Migrate database to PostgreSQL (`postgresql_schema.sql`).
2. Deploy behind HTTPS; set `SMS_COOKIE_SECURE=1`.
3. Replace in-memory rate limiter with Redis-backed implementation.
4. Rotate and vault all secrets (`SMS_BOOTSTRAP_KEY`, `NOTIFY_*`, `RESET_VERIFIED_EMAILS`).
5. Disable `/setup` after first admin is created (remove `SMS_BOOTSTRAP_KEY` from env).
6. Run penetration test and fix findings before exposing to public internet.
7. Enable automated encrypted database backups.
8. Do not load real student, staff, or payment data until all above steps are complete.
