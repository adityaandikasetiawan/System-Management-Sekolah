# v0.29.2-dev — Library reporting

Baseline v0.29.1. Adds unit-scoped JSON and XLSX reports filtered by original borrowing date (inclusive), current status all/open/overdue/returned/damaged/lost/fine. Overdue is evaluated as of the current Jakarta date. Maximum 366-day date difference and 10,000 matching records. Assessed fines are not cash receipts. XLSX includes detailed rows and summary; strings are explicitly serialized as text. Staff workspace report form does not reload on submit. Admin, admin_unit, librarian and principal may access scoped reporting API; workspace form for library writers only.

Tests: reporting and prior circulation tests passed (2). JS syntax passed. No browser/UAT, full regression or production deployment.

Pending: legacy reconciliation/cutover, PDF reports, cover upload, dashboard KPI, parent/teacher portals, fine payments and waivers, finance ledger integration, historical/as-of reports. Existing legacy guard is retained. Report uses current names and status, not historical snapshots.

API: GET /api/v1/library-circulation/units/{uid}/report or /report.xlsx?starts=YYYY-MM-DD&ends=YYYY-MM-DD&status=all.
