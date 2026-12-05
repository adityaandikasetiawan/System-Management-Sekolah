# Release Validation CP21
Baseline CP20: 920 files; SHA256 f795aade065294aece4e4a2a976226d672355c2e06b86c905f63d9129ab07c98. Manifest verified.

Academic teaching: enforce unit operational status inside existing BEGIN IMMEDIATE transactions for assignment creation, assignment change (including automatic and manual pending replacement), timetable move and deletion. Preserve queued replacement when blocked; reactivation allows existing due work to proceed subject to original validation. Existing legacy missing-unit policy unchanged.

Extended academic lifecycle test validates HTTP 409 for central admin mutations, blocked worker, unchanged assignment and pending queue, revoked token, reactivation and successful single application. Four targeted tests passed in 12.36s; see audit/v0381/rv21. Worker inventory covers two explicit local entrypoints identified in backend; not an exhaustive audit of all asynchronous paths.

Open: full regression after CP20/21, comprehensive RBAC, graduated/transferred lifecycle, remaining academic mutations, production worker concurrency, PostgreSQL, browser UAT, formal acceptance and release gate. No new approvals. Last gate CP20 blocked with 132 findings; not rerun here. No frontend changes.
