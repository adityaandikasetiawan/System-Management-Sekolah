# Release Validation CP11 — Unit operational access (partial FR-20)
Baseline: CP10, 854 files, SHA-256 e239fe3cbe99be9a3b1cc8c005091968205512fb8dc183b1f8790066b6c70cfb.

- SQLite additive migration `units.operational_active`, defaults to active.
- Central administrator-only PATCH /admin/units/{unit_id}/operational-status; strict boolean; atomic update, audit and session revocation; idempotent status change.
- API/browser login share the same check; actor rejects inactive-unit non-central users. Central admin remains available for recovery. Legacy accounts without a unit directory row retain prior behavior.
- CMS controls exposed to central administrator; browser interaction not tested; node syntax check only.
- No deletion of unit or historical rows. Publication state intentionally independent.
- Four targeted backend tests passed; evidence in audit/v0381/rv11.

Open: central-admin cross-unit writes, in-flight operations, cross-unit guardians, public admissions, payment callbacks and background jobs require separate operational rules. PostgreSQL migration, browser testing, full regression and release quality gate remain open. FR-20 is partial, not accepted. No production approval.
