# v0.26.9-dev — Finance reports and applicant receipt
Baseline: v0.26.8. Partial release, not production-ready.
- XLSX statement import: exact three-column schema, 500 rows, 200 KB compressed and 5 MB declared expanded size, atomic reuse of CSV batch validation; no formulas in required fields. Existing account scope retained.
- Scoped summary PDFs for reconciliation and cash receipts reuse existing reports; not detailed transaction reports.
- Applicant receipt PDF via POST with tracking code; bound to application and approved payment; code not in URL. PDF generated from current registration data, not immutable snapshot.
- Workspace and public portal wired to new APIs. Browser and visual PDF validation deferred. Tests use synthetic data.
- Remaining: legacy account reconciliation, aid revocation, student/guardian provisioning, future-year enrollment, registration cancellation/refund, deadline extension, pre-enrollment settlement reconciliation, notifications and legacy path alignment. Existing academic and gateway blockers remain.
