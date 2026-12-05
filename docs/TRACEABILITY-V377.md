# v0.37.7 — Requirements traceability and targeted remediation

The SRS original FR IDs, module names and wording are the canonical source. Register `audit/FR-104-TRACEABILITY-V377.csv` preserves all 104 IDs and historical evidence, and restores exact SRS wording. 45 additional rows now reference related source/tests: 100/104 with references, 4 unmapped. Of the 45 additional rows, 36 link to a rerun related test, 9 source only. Evidence is not acceptance, nor does a test of a related feature prove the full requirement. In particular the payment sandbox does not post to the ledger. FR-100 remains a gap. FR-104 has related reporting references, not proof of the online/cash split.

## Targeted backend change
`GET /audit` supports optional `actor_id`, `start_date`, `end_date` (inclusive UTC calendar dates). Invalid positive-ID/date ranges return 422. Existing admin/principal authorization and 200-row cap preserved. Principal scope remains based on actor's current unit; historical attribution remains unresolved. No new endpoint/schema/UI filter.

## Evidence and gaps
Unmapped FR-49 unit notification templates, FR-63 self-service password reset, FR-64 administrative password reset, FR-76 Dapodik export. Other partial FRs include FR-44 seven-day notification window instead of exact H-3, FR-47 receipt content, FR-48 SMS/live provider, FR-77 Excel/standard report format, FR-80 comprehensive audit coverage, FR-100 ledger posting, FR-104 payment-channel reporting. Do not interpret reference coverage as functional completion.

## Tests
14 selected regression tests passed (37.06s), audit filter test passed (2.59s), 2 traceability/live route inventory tests passed (2.06s). 17 total passed across three runs; 406 registered API operations match inventory. Browser, UAT, full regression and production security not established. Prior historical artifacts and baseline files retained.
