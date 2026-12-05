# v0.24.4 — MST-001 account lifecycle
- SQLite upgrade adds users.active with default 1, preserving existing users.
- Auth rejects inactive accounts; deactivation revokes existing sessions.
- PATCH /api/v1/academic/teachers/{user_id}/status, restricted to admin and scoped admin_unit. Audit events recorded.
- Integrated status buttons in workspace-v09.js.
- Existing master test extended to cover scope, revocation, denied login, reactivation, and audit.
- pytest: 21 passed in 28.57 seconds; node --check workspace-v09.js passed.
- Browser testing and UAT not performed. MST-002 through MST-010 remain open; MST-001 awaits browser/UAT verification. Existing SQLite runtime retained; offline migration deferred. No production readiness claim.
