# Baituljannah v0.26.3-dev — Payment review and adjustments

Baseline: v0.26.2-dev. Feature-first development; not production-ready. All prior sources retained.

## Implemented
- Private proof upload for scoped invoices, JPEG/PNG only, raw body max 2 MiB, decoded image max 8 megapixels, sanitized JPEG (metadata stripped). Stored as a private SQLite BLOB, not a public static file. Preview is authenticated and scoped. Parents/students and authorized staff can submit; only admin/admin_unit/TU may decide. Submitter cannot review own submission. A proof is not a payment until approved by a human who checks bank records.
- Approval, rejection reason, audit history, idempotent replay, invoice balance revalidation within an immediate write transaction, payment receipt snapshot. Same-image/reference duplicate checks per invoice for pending/approved proofs. Manual bank payments also reject a reference already recorded for that invoice.
- Append-only refund/reversal records, linked to original payment, never delete original. Only admin/admin_unit; refunds partial/full, reversals full only before any adjustment. Refund records money already returned outside the application. Reversal is accounting correction. No bank transfer is initiated. External/provider payments require separate reconciliation.
- Shared signed finance_movements view used by balance, invoice, installment, aging, arrears, reminders, legacy payment history, cash journal/XLSX, gateway balance validation and integrated student/unit summaries. Cash report total is a net journal, with gross receipts, refunds and reversals separately shown; reversal is not necessarily a real cash outflow. Receipt snapshots retained, dynamic adjustment status added to receipt and PDF.
- Existing POST /payments delegates to the common manual recording transaction. Idempotency-Key accepted; optional for old clients. Clients that omit it remain vulnerable to replay as before. New upload/manual payment/adjustment routes require key. Proof decisions replay by proof ID and exact decision/reason. No claims of global idempotency across distinct actors, keys, or invoice IDs.
- Workspace section Verifikasi Pembayaran & Refund, actual API calls, scoped invoice selection, proof review, adjustment history and refund/reversal form. JS syntax checked, not browser-tested.

## API
See audit/API-INVENTORY-V263.csv and docs/PAYMENT-REVIEW-V263.md.

## Evidence
`audit/TEST-V263.txt`: 9 targeted tests passed. New integration test covers 10-role list access, scoped upload/preview/review, malformed and oversized upload, same-actor approval denial, rejection, repeated proof/approval, duplicate bank reference, receipt PDF, partial refund, reversal, legacy keyed replay, net ledger and report, Excel output, concurrent refund rejection and foreign key check. Regression: existing finance/billing/scheduler/gateway/guardian/PPDB/browser-session integration/role boundary tests. Browser/session integration test is API TestClient, not real graphical browser.

## Limitations retained
- Proof stored in local development DB, no encryption at rest, retention policy or malware scanner beyond strict image decode/re-encoding; PDF upload unsupported. File storage quotas, thumbnail quality/legibility and lifecycle policies require validation. Never upload real bank records to unapproved development environment.
- Manual bank statement verification only; cross-invoice/reference normalization, bank reconciliation, merchant provider refund, approval of refunds by separate maker/checker and dedicated refund PDF remain open. Legacy unkeyed client retry safety not guaranteed. No authenticated external bank connection. Refunds not automatically sent.
- Existing unadjusted receipt snapshots remain historical; older payments without snapshots still derive historical fields. No financial data migration executed. Old clients relying on payment list IDs must use `payment_id` and `movement_type` for adjustment rows (negative movement ID is not a receipt ID).
- Existing scheduler deployment, full regression, real browser testing, full RBAC matrix, production security and UAT deferred per Feature First strategy. Existing academic and PPDB backlog preserved. Next: v0.26.4 scholarship/discount masters and reconciliation.
