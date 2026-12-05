# v0.38.1 Release Validation CP1 — development candidate, BLOCKED

- Baseline: Final Regression CP3, 764 files, original SHA-256 verified.
- All 105 historical regression register entries matched passing JUnit cases; all 99 original baseline IDs included. Not a rerun of 105 tests.
- New targeted execution: 3 passed (6.05s): Node VM CMS output encoding/URL policy, existing CMS article escaping, anonymous private API denial. One new test, two reruns. Node is needed for new test. No browser execution or comprehensive XSS guarantee.
- 104 FR entries retain actual SRS descriptions and references from V380; none are approved acceptance tests. All referenced file paths exist.
- Quality gate executed against 28 backlog items, 104 FR, 99 baseline tests and three previously fixed defects whose severity was not recorded. BLOCKED, 132 issues (25 incomplete backlog entries, 104 FR, 3 unclassified defects). No new defect was found in the three executed tests. No runtime changes.
- Remaining: comprehensive API/RBAC and XSS coverage, defect severity review, acceptance tests, browser/UAT, PostgreSQL and deployment approval.
- New evidence in audit/v0381/RELEASE-*; historical evidence preserved.
