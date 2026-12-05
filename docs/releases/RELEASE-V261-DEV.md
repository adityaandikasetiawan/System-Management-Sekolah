# Baituljannah v0.26.1-dev — Feature-first continuation
Baseline: v0.26.0-dev. Full UAT, browser/device verification and offline migration deferred. Existing academic backlog retained.

## Implemented
- PUT /api/v1/ppdb/periods/{period_id}/quota: admin/admin_unit scoped to unit; capacity counts accepted and enrolled applicants, checked atomically on acceptance; cannot reduce below occupied seats. Existing periods default to unlimited until configured. This is quota per admission period, not aggregate per unit/year or class.
- GET /api/v1/finance/billing-runs: persistent, unit-scoped approval history, including administrator, tariff, period, due date, per-invoice amount, count, invoice IDs and timestamp. Records are created atomically with invoices; preview and duplicate-only attempts do not create records. This is immediate administrator confirmation, not a separate approval queue or scheduler.
- Workspace forms for quota and billing approval history use actual APIs.

## Verification
Four existing integration tests executed with additional assertions on quota, history, cross-unit access, and duplicate handling. See audit/TEST-V261.txt. Python compilation and JavaScript syntax checks passed. Full regression and browser UAT not rerun.

## Remaining
All other open items from audit/BACKLOG-V260.csv remain open, except the two features above are partially addressed as described. No external payment activation, document upload, automated billing scheduler, refund workflow, separate approval queue, or CMS enhancement in this release. SQLite remains runtime. Production not ready.
