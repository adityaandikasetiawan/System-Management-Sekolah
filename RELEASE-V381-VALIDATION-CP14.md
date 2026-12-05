# v0.38.1 Release Validation CP14

Baseline: CP13 (866 files), SHA-256 64d331d07edc5fc6e1a6a022431ca34af24af0041a728781d19179e4e68da42e.

FR-20 targeted enforcement: legacy student creation, attendance, grades and manual invoice creation now reject writes to explicitly inactive units within an immediate SQLite transaction. Managed PPDB period creation, quota, review and enrollment reject writes to inactive units; public period discovery and applications exclude inactive units. Existing public tracking and historical reads remain available. Legacy missing-unit behavior in main.py is preserved.

Tests: three passed (8.77 seconds), see audit/v0381/rv14/TARGETED.xml and TARGETED.txt. New integration test verifies rejected writes, retained records, another active unit and reactivation. Synthetic SQLite only.

Remaining: managed academic and finance endpoints, legacy PPDB, payment initiation/callback reconciliation, cross-unit guardians, scheduler/worker enforcement, in-flight request analysis, legacy student status API, full regression, browser/UAT and PostgreSQL. No production approval; release gate not rerun. No frontend change.
