# v0.37.8.3 — Finance and notification gaps
- Internal unpaid invoice reminder from H-3 through overdue (live projection, not scheduled dispatch).
- Internal payment notification includes receipt, payment amount, current balance and current status, including adjustments; no immutable historical snapshot.
- Existing cash-report JSON and XLSX add cash/bank_transfer/other channel gross, refund, reversal, net and movement count; mismatched invoice/payment unit excluded. Workspace renders the summary. No new endpoint or schema.
- Sandbox gateway remains excluded from real ledger. Bank transfer is not proof of online gateway settlement. External templates remain generic. Browser, live providers, full regression and UAT pending.
- Selected tests: 8 passed in two runs (17.60s and 15.86s). Traceability 104 references, not 104 accepted FR.

See audit/TEST-V3783.txt and audit/FR-104-TRACEABILITY-V3783.csv.
