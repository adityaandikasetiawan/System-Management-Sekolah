# Payment review: development quickstart

Use the existing Quickstart (`QUICKSTART-V260.md`), Python environment and private SQLite path. Reinstall requirements to add Pillow. Back up existing database before upgrade; schema additions are automatic on backend startup. Use synthetic data in dev. No offline migration is run.

Open `/site/workspace-v09.html`, log in with authorized account, choose **Verifikasi Pembayaran & Refund**.

1. Select outstanding invoice and enter transfer amount/reference; choose JPEG/PNG <= 2 MiB.
2. Submit. A pending proof does not affect ledger. Use another account with admin/admin_unit/TU role to check bank statement, view proof and approve or reject with reason. Approval revalidates balance and posts payment in one DB transaction. Same-account approval is prohibited. PDF receipt appears after approval.
3. Admin/admin_unit may record manual refund (partial/full, after actual return outside this app) or full reversal (accounting correction, before other adjustments). Enter original positive payment ID, amount, reason and unique reference. Original record remains; signed adjustments update net ledger and reports. Use adjustment history to inspect them.

## Endpoints (all authenticated)
Base `/api/v1/finance/`.
- `POST payment-proofs?invoice_id=...&amount=...` raw image body, Content-Type application/octet-stream, Idempotency-Key (8–100 chars), X-Payment-Reference (3–120 chars). No multipart or base64. Authentication required. Limit 2 MiB.
- `GET payment-proofs`: scoped proof metadata, maximum 200 newest records.
- `GET payment-proofs/{proof_id}/image`: scoped re-encoded JPEG.
- `POST payment-proofs/{proof_id}/decision`: JSON `{"decision":"approve","reason":"Bank statement matched"}` or `reject`. Same decision and reason replays existing result.
- `POST payments/{payment_id}/adjustments`: JSON `{"kind":"refund","amount":10000,"reason":"Refund already completed","reference":"REF-001"}`; Idempotency-Key required. `kind` may be `reversal` for full correction, not actual bank transfer.
- `GET payments/{payment_id}/adjustments`: scoped history.
- Old `POST /payments`: Idempotency-Key supported and strongly recommended for every client; legacy no-key requests remain compatible but are not replay-safe.

Cookie-based browser requests need existing CSRF token. API clients can use bearer auth. Use HTTPS and appropriate storage/retention/backup controls before real data.

Test: `python -m pytest -q tests/test_finance_payment_review_v263.py` from project root.
