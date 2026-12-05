# Targeted audit — v0.24.6

Scope: MST-005/006 and regression suite, not complete production/security assessment.

| Control | Result |
|---|---|
| Unit and role scoping | Tested: cross-unit requests denied, student reader and teacher importer denied |
| SQL injection/wildcard search | Bound parameters; LIKE wildcards escaped; literal percent tested |
| Pagination | Bounded page and size; total and second page tested |
| CSV format/duplicates | Exact headers, strict parser, per-row validation, DB uniqueness |
| Atomic import | Preview rollback; partial failure rolls back entire batch; teacher profile + initial placement + audit preserved transactionally |
| Credential exposure | Export/preview exclude password; FastAPI request validation error redacted; tests cover oversized sensitive payload |
| Spreadsheet formula injection | Prefix risky cells with apostrophe; tested with =1+1 |
| Resource bounds | 100 rows / 100k chars per import, 10k rows per export. Production ingress request-size limits and rate limiting remain deployment work. |
| UI integration | Workspace has filters, pages, CSV upload, preview, confirmation, export; JS syntax passed. Actual browser execution blocked. |
| Formal UAT | Open |

No new database schema changes. Teacher initial passwords exist in the input CSV; restrict file handling and delete it after use. Mandatory password rotation and centralized rate limiting are not added in this version. Export is a report (not an import template), and formula escaping may change displayed CSV values. CSV import is create-only, not update/upsert. Existing unpaginated endpoints retained for compatibility. No performance benchmark, actual browser or physical device validation, nor full security audit was completed.

Evidence: TEST-RESULT-V246-A.txt and TEST-RESULT-V246-B.txt (15 and 9 passed), BROWSER-RESULT-V246.txt, tests/test_academic_directory.py, tests/browser_academic_directory.py. Earlier aggregate regression invocation timed out without a final summary; both disjoint test groups subsequently completed successfully on final code.
