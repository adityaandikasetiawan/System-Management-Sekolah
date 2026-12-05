# Baituljannah v0.26.0-dev — Finance & PPDB consolidated development

**DEVELOPMENT ONLY — NO-GO for live school data, public internet and real money.**
Baseline: v0.25.0-dev, including previous academic code and open findings. This package consolidates partial work across v0.25.1–v0.25.9 and an initial managed PPDB v0.26. It is not a claim that all roadmap versions or all 104 FR are completed.

## Implemented
- Finance tariff CRUD subset: list, create, update amount, activate/deactivate. Unit/class/year validation and original amounts retained on invoices.
- Managed bulk billing: preview and admin confirmation, atomic issue, unique invoice, current month/current roster only. Invoice class/year context recorded; historical or future billing rejected.
- Manual payments from v0.25.0: partial payments, balance checks, idempotency. New manual receipts store immutable payload snapshots. Legacy receipts are explicitly marked `snapshot:false`.
- Installment plan: 1–24 increasing dates, total equals net bill, final date no later than invoice due date; oldest due items allocated first. Plan and discount changes blocked after payment; discounts blocked when plan exists.
- Discount history with reasons and administrator authorization before payment.
- Invoice and receipt PDF, cash receipt report JSON/XLSX, aging, arrears grouped by recorded class/year and origin unit. Missing old invoice context is `legacy_unknown`.
- In-app reminders for due in seven days or overdue; no outbound message delivery.
- Midtrans sandbox checkout, signed webhook, authenticated provider-status reconciliation, scoped orders and local idempotency. Only order ID and amount sent to provider; test settlements **never** post to actual payments. HTTP provider mocked in tests; no live sandbox calls performed.
- PPDB: registration period linked to unit and academic year, public development registration and private random tracking code, offline document verification declaration, administrator acceptance/rejection, atomic enrollment with academic membership, effective date and audit. Managed applications cannot bypass review through legacy decision/enroll routes. Legacy standalone admissions remain for compatibility.
- Workspace integration for these operations and backend-connected public PPDB form. Existing frontends preserved except the intended new workflow.

## Still open / release blockers
1. FIN-001: separate fee-type catalog, fee frequency rules, effective-dated tariff changes, approval/administration UX.
2. FIN-002: scheduled recurring billing, durable preview approval, historical/future roster-based billing, distinct once-only fee rule, bill cancellation; legacy bulk endpoint remains for compatibility and can bypass managed tariffs/approval. Current roster is used only for current calendar month and active academic year.
3. FIN-003: upload and verification of bank evidence, payment cancellation/refund/reversal ledger, concurrency stress testing, full reconciliation, and idempotency across legacy `/payments`. Installment edits after payment intentionally blocked; due status is invoice-level (not installment-level) in reminders/aging.
4. FIN-004: independent scholarship master, eligibility, allocation workflow and multi-step approval; discounts currently applied per unpaid invoice by admin.
5. FIN-005: real merchant sandbox credentials, actual VA/QRIS channel tests, provider settlement and refund reconciliation, production gateway posting and settlement controls. No production gateway mode exists. A sandbox checkout timeout retains the same order ID; reconcile before another attempt. Sandbox status is not a real payment. No credentials included.
6. FIN-006: legacy receipt snapshot backfill cannot be reliably inferred; PDF layout not yet visually verified. Invoice PDF reflects current balance.
7. FIN-007: full bookkeeping, audited reconciliation of cash/bank, formal financial statements, complete fee-type/month reports, PDF financial reports; existing cash reports use Jakarta date boundaries. Legacy class attribution remains unknown.
8. FIN-008: outbound WhatsApp/email/SMS, templates, scheduled H-3 and paid delivery/retry logs. In-app reminders only, no notification dispatch.
9. FIN-009: exhaustive endpoint/role/object matrix, load/concurrency/penetration tests, browser verification and business UAT. Automated regression suite passes, not complete coverage.
10. PPDB: secure document upload/storage/scanning, applicant account recovery, duplicate application detection, period editing/closure controls, quotas/selection scoring, future-year enrollment, registration payment and communications, privacy notice and retention policy, legacy public route policy, browser/UAT. Enrollment into an active current academic year is supported; document verification is a staff declaration, not digital document verification.
11. Academic: all prior outstanding issues remain tracked, including historic data validation, production transfer enablement, report workflow, scheduler and UAT. No offline migration execution. SQLite remains development runtime; PostgreSQL production work remains open.

## Test evidence
Four disjoint pytest batches cover all 35 collected tests (7+11+8+9). Browser smoke test blocked by Chromium `ERR_BLOCKED_BY_ADMINISTRATOR` on local URL before login. No live provider test or production certification. See `audit/TEST-V260-*.txt`, `audit/BROWSER-V260.txt`, `audit/BACKLOG-V260.csv` and `audit/API-INVENTORY-V260.csv`.

## Provider reference
- https://docs.midtrans.com/docs/snap-snap-integration-guide
- https://docs.midtrans.com/reference/get-transaction-status
- https://docs.midtrans.com/docs/https-notification-webhooks
- https://docs.midtrans.com/docs/access-keys

The gateway is disabled by default. Use only a disposable development database and test credentials. Configure `SMS_FINANCE_SANDBOX_ENABLED=1`, `SMS_MIDTRANS_SANDBOX_SERVER_KEY`, and `SMS_MIDTRANS_SANDBOX_SIGNATURE_KEY` on the server. Set webhook URL to `/api/v1/finance/gateway/sandbox/webhook` in a controlled sandbox environment. Confirm the correct signature secret for the merchant configuration; never put keys in browser code, screenshots, logs or version control. Test checkout does not credit the financial ledger.
