# v0.38.1 Release Validation CP10

Baseline: CP9 (850 files), original archive SHA-256 verified against CP9 report; manifest checked before changes.

Implemented optional guardian email at managed PPDB enrollment (authorized staff only), atomic persistence via existing contact helper, and conflict rejection on an already-enrolled request with a different nonempty email. Omitted email does not change existing contacts. Added a workspace student edit form that loads scoped student detail and PATCHes existing fields, preserving status. Added optional email field to managed enrollment form.

Evidence: audit/v0381/rv10/TARGETED.xml and TARGETED.txt; 4 pytest cases passed, including original managed PPDB, parent contact, workspace helper tests and new managed enrollment contact scenario. JavaScript syntax check passed. Tests use synthetic SQLite data and Node DOM doubles, not actual browser. The new edit panel itself has not undergone browser interaction testing.

RV10-005 implemented, browser verification pending; RV10-006 implemented for managed enrollment only, public application and legacy enrollment not changed; RV10-007 targeted tests passed; RV10-008 status recorded here. RV10-001–004 remain open: unit lifecycle requires coordinated access, historical data, and operational policy across modules. FR-51 remains partial; email ownership verification and policy approval outstanding. Full application regression and release quality gate not rerun; production release remains blocked.
