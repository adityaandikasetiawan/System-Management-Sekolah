# v0.25.0-dev — Finance foundation
Baseline: v0.24.17-dev. Academic blockers remain open; finance development authorized separately. No offline migration executed.

New endpoints: GET /api/v1/finance/ledger (optional period), POST /api/v1/finance/manual-payments (Idempotency-Key header required), GET /api/v1/finance/receipts/{payment_id}. The new workspace menu Operasional Keuangan uses these endpoints. Manual payments record funds already received, not settlement confirmation. Monetary amounts are integer IDR. Partial payments supported; invoice discounts retained. Receipts are derived from current invoice/student metadata and payment history, not immutable signed documents. Print button prints browser page; no dedicated PDF yet.

Security: six read roles, three write roles, invoice unit and guardian-child scope, transaction locking, scoped idempotency key. Old /payments endpoint remains compatible and does not require idempotency. UI retry key lasts within the current form; browser reload or a new request key can still duplicate real-world payments. No gateway, bank reconciliation, refund, or payment proof upload. No browser test executed in this release.

Tests: 3 finance tests passed (4.56s); 3 targeted academic tests passed (5.53s). Full suite attempted but timed out before summary; no full regression claim. Python compile and node syntax checks passed. See audit/FINANCE-V250.md. Not production ready.
