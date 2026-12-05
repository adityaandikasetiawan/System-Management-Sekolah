# MST-007–010 audit and UAT gate

| Scenario | Evidence | Status |
|---|---|---|
| Assign active teacher to curriculum allocation | test_academic_teaching | API PASS |
| Reject cross-unit assignment and nonteacher | test_academic_teaching | API PASS |
| Reject duplicate assignment | test_academic_teaching | API PASS |
| Scope assignment listing | test_academic_teaching | API PASS |
| Create weekly slot and reject overlapping slot | test_academic_teaching | API PASS (same assignment overlap; independent conflict scenarios still needed) |
| Reject scheduled JP exceeding allocation | test_academic_teaching | API PASS |
| Compute scheduled workload | test_academic_teaching | API PASS |
| Reject deletion/reduction of referenced allocation | test_academic_teaching | API PASS |
| Link grade to assigned subject, reject other teacher | test_academic_teaching | API PASS |
| Reject legacy free-text grade on configured class | test_academic_teaching | API PASS |
| Restrict grade correction to assigned teacher | test_academic_teaching | API PASS |
| Foreign key consistency | test_academic_teaching | API PASS |
| Full application automated regression | TEST-RESULT-V247-A/B.txt | 25 PASS |
| Actual browser login, assignment, scheduling, tablet/mobile | BROWSER-RESULT-V247.txt | BLOCKED at initial navigation |
| Assignment reassignment/archive and lifecycle reconciliation | manual review | OPEN |
| Independent teacher/class/room conflict cases, parallel writes | manual review | OPEN |
| Historical roster, subject attendance and semester reporting | manual review | OPEN |
| School-specific workload and duration rules | manual review | OPEN |
| Full master data business UAT, stakeholder approval | requires representative user and environment | OPEN |

## Acceptance procedure
Run `python -m pytest -q` from repository root; run browser scripts in tests/ with Playwright Chromium on a permitted local test environment. Use synthetic data, then test each role and unit, teacher activation/transfer, curriculum and allocation, directory/import/export, assignment, timetable, attendance and grades. Record expected/actual behavior, evidence, defects and retest results. Obtain school representative sign-off. No formal sign-off is included.

## Audit decision
NO-GO for production and v0.25 progression. No claim of exhaustive RBAC or penetration testing.
