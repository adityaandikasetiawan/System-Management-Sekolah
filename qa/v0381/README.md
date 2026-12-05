# Baituljannah v0.38.1 — QA preparation

This is a preparation package, NOT application source or a release. Baseline v0.38.0 reports 99/99 cumulative regression tests, 675 files, 413 API operations and 104 FR. Original ZIP unavailable.

## Execution order
1. Recover original ZIP and verify SHA-256: ece3ced9b73d4918dcaae5fc538ccacd3fc131e10a7bf89b2220e63f66de3ce4.
2. Extract to isolated development environment; inspect dependencies and test configuration.
3. Inventory endpoints and role/scope policies; map positive and negative tests to each applicable endpoint.
4. Run database checks on a development database copy, then business integrity checks against actual schema.
5. Record and fix critical/high findings, rerun baseline tests, update backlog and checksums.

The included SQLite checker is read-only and does not validate business rules or PostgreSQL. No application tests have been executed.

## Toolkit checkpoint 2
Python 3.11+; standard library only. Run from the toolkit directory:
- `python -m unittest -v test_toolkit`
- `python baseline_audit.py /path/to/baseline.zip` (exact v0.38.0 archive expected; does not extract or execute code)
- `python endpoint_inventory.py openapi.json endpoint-review.csv` (local JSON export; declared security is not runtime enforcement)
- `python sqlite_audit.py /path/to/development-copy.db`
The original 28 backlog entries remain unexecuted against Baituljannah. Fixture tests validate tools only. Archive verification is not a comprehensive malware or source-security scan. Inventory does not discover undocumented routes. No actual application source is included.

## Checkpoint 3 — Security and RBAC planning
- SECURITY-TEST-MATRIX.csv: eight security scenario families; review applicability against actual architecture.
- RBAC-POLICY-TEMPLATE.csv: empty policy mapping template. Populate from approved source; never infer permissions from role names.
- `python matrix_builder.py openapi.json roles.json RBAC-CANDIDATES.csv`: roles.json must be a JSON array containing the ten real distinct role IDs. Generates 17 candidate rows per documented operation (one anonymous, ten role and six scope checks). Mark nonapplicable cases with justification and resolve expected outcomes before execution. No network calls or application test execution.
- `python -m unittest -v test_toolkit test_matrix`: fixture-only verification.
- Use isolated test tenants and synthetic data; verify response, side effects and data disclosure, not status codes alone.

## Checkpoint 4 — Business data integrity preparation
Run `python -m unittest -v test_toolkit test_matrix test_business`.
Run `python business_audit.py development-copy.db reviewed-rules.json` only after mapping real schema and approved business rules. BUSINESS-RULES.example.json is a synthetic schema, not Baituljannah's schema. Reports counts only; ERROR is not a pass. Duplicate checks group NULL values together; select keys accordingly. Date rules check parseability and ordering, not overlap. Ledger checks integer minor-unit debit/credit balance per transaction, not payment-provider or invoice reconciliation. Empty tables can pass; independently verify fixture/data coverage. Rollback test is SQLite fixture behavior only, not application transaction behavior. SQLite checks are read-only; PostgreSQL and actual cross-module workflows remain untested. All 28 application backlog items remain unexecuted.

## Checkpoint 5 — Security evidence evaluation preparation
Run `python -m unittest -v test_toolkit test_matrix test_business test_security_runner`.
Run `python security_runner.py reviewed-evidence.json report.json` after collecting sanitized observations in an authorized isolated development environment. The example is synthetic. This is an offline evaluator, not an HTTP client or vulnerability scanner. It cannot authenticate evidence or infer actual permissions. Review expected statuses, disclosure, mutations and business assertions against actual policies. Denial status handling is limited to 401/403/404; other legitimate denial patterns require explicit adaptation. Exit 1 on empty, failed or blocked reports. Never include credentials or personal data in evidence. Application security execution remains blocked until baseline is recovered; all 28 application backlog items remain unexecuted.

## Checkpoint 6 — Release gate preparation
Run `python -m unittest discover -v`. Populate the FR traceability template from the actual SRS; IDs alone are not traceability. Populate expected baseline test IDs from the actual approved test register (99 distinct IDs), then record execution results and evidence references. Use `python release_gate.py BACKLOG-V381.csv DEFECT-REGISTER.csv FR-TRACEABILITY-TEMPLATE.csv REGRESSION-REGISTER.csv EXPECTED-BASELINE-TESTS.json RELEASE-GATE-REPORT.json`. The supplied templates deliberately produce BLOCKED. EVIDENCE_COMPLETE means structural completeness only; it does not verify evidence authenticity, approve medium/low risks, or authorize production deployment. Independent review, full application QA, UAT and deployment validation remain required. All actual backlog tasks are unchanged.
