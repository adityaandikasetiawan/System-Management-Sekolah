# Baituljannah v0.24.6 — Master Data Directory & CSV

Scope MST-005 and MST-006. Adds role/unit-scoped teacher and subject search, active-status filters, admin unit filter, bounded server pagination and CSV template/export/import. Workspace uses these endpoints; existing list endpoints remain for compatibility. Imports create new rows only, no silent overwrites. Preview simulates writes in a transaction and rolls back; commit revalidates the entire batch. Any invalid row rolls back all changes, including audit and initial placement rows. Teacher CSV imports require an initial password (minimum 12 characters); CSV export and preview never include password or hash. Secure/delete input files after use. CSV exports neutralize leading spreadsheet formulas. Export limited to 10,000 rows, import 100 records and 100,000 characters. CSV only, no XLSX import. Existing data is preserved, no database migration required.

## Validation
24 automated tests passed in two disjoint groups (15 + 9), including new integration checks and the existing 23 tests. Browser scenario attempted, blocked by Chromium ERR_BLOCKED_BY_ADMINISTRATOR before loading local server; browser UAT not passed. Syntax checks passed. MST-005/006 implemented and automatically tested, not formally accepted. MST-007/008 remain open, MST-009 blocked, MST-010 open. v0.25 remains locked. No production-readiness claim.

## API
- GET /api/v1/academic/directory/{kind}: q, unit_id, active, page, size; kind teachers or subjects.
- GET /api/v1/academic/directory/{kind}/template
- GET /api/v1/academic/directory/{kind}/export: q, unit_id, active
- POST /api/v1/academic/directory/{kind}/import: JSON {csv_text, preview}; preview defaults true.

Read/export: same role and unit scope as previous master list. Import/template: admin or admin_unit only. Errors return safe row numbers and messages; invalid batches return committed=0. Preview is advisory, commit always revalidates. See audit/AUDIT-V246.md.
