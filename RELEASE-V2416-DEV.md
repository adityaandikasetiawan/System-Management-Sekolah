# Baituljannah v0.24.16-dev
Baseline: baituljannah-v02415-academic-consolidated-dev.zip.

## Implemented
- `academic_semester_periods`: explicit unit/year/semester boundaries, scoped GET and PUT. Reject overlap, reversed order, out-of-year boundaries and changes excluding existing attendance or session exceptions.
- Calendar accepts optional `semester` and `school_year`; semester bounds also apply to dated session changes and attendance.
- Workspace adds semester configuration in report page and calendar filters. JavaScript syntax checked; real browser interaction not verified.
- Semester recap uses same `academic_reports.weighted` function as report generation when weights exist. Incomplete classifications/components produce null average; legacy unweighted data explicitly marked incomplete. Recap is live, published reports are immutable snapshots and can differ after a later grade correction until a new report revision is published.

## Open / decisions
- For backwards compatibility, absent semester configuration falls back to year bounds; attendance without a year record retains legacy behavior. Configure both terms before deployment. No existing dates guessed. Historical roster and cross-unit student transfer not implemented; historical access remains unchanged.
- Homeroom review, rejection/rework, PDF design, historical normalization and scheduler deployment are open. No new scheduler deployment.
- Existing automated suite is not exhaustive endpoint RBAC, pentest, real browser test or signed business UAT. Browser blocker reported on baseline has not been re-tested this release.
- v0.24.17–19 not released; finance v0.25 not started.

## Test evidence
First combined run interrupted with no final summary; repeat in three disjoint groups passed 9+9+9 = 27 tests. See audit/TEST-ACADEMIC-V2416.txt and TEST-SECURITY-V2416-{A,B}.txt. Tests extended in test_academic_lifecycle.py and test_academic_reports.py. Python compile and JS syntax pass.
