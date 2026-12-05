# Baituljannah v0.24.17-dev — Academic remediation

Status: DEVELOPMENT / NO-GO. Baseline: v0.24.16-dev. This package preserves the existing application and packages the actual stage 1–2 changes from the development directory; it is not a final academic release.

## Changes
- ACA-002: date-based historical roster resolver and session roster API, with attendance validation. Legacy effective dates require reconciliation; compatibility behavior remains.
- ACA-003: central admin transfer between units, transactional membership and account updates, session revocation. Disabled by default; `SMS_ENABLE_UNIT_TRANSFER_DEV=1` is for synthetic development testing only. Requires matching active academic years and reconciled membership. Transfer is rejected if attendance on/after the effective date or outstanding library loans exist.
- ACA-004: unit-scoped historical records endpoint, scoped legacy attendance/grade reads. Cross-module historical access (including finance) is not comprehensively certified.
- ACA-005/009: explicit class grant review, confirmation and revocation, with audit records and role/unit restrictions. Full endpoint/role/object matrix remains incomplete.
- ACA-015: database-backed fixed-window rate limits, configurable via `SMS_PUBLIC_RATE_PER_MINUTE` (300), `SMS_ACCOUNT_RATE_PER_MINUTE` (600), `SMS_SOURCE_RATE_PER_MINUTE` (3000). Static site, health and OPTIONS are excluded. Trusted proxy configuration and load testing remain deployment tasks.
- Frontend: roster by session date, development transfer and historical-record forms. Browser interaction not verified in this release.

## Remaining release gates
Stage 3: ACA-011/012/013/014/016 (homeroom review, rejection/revision, historical report eligibility, enhanced PDF, legacy reconciliation). Stage 4: ACA-008 (install and monitor replacement scheduler). Stage 5: ACA-006/007 (browser and business UAT), plus comprehensive RBAC and security assessment. No claim of completion of all 104 FR. Finance v0.25 remains locked; existing finance code preserved. Offline migration execution deferred.

## Evidence
See `audit/TEST-TARGET-V2417.txt`, `audit/TEST-REGRESSION-V2417.txt`, `audit/BACKLOG-V2417.csv` and `audit/API-INVENTORY-V2417.csv`. Previous audit files are historical evidence, not current certification.
