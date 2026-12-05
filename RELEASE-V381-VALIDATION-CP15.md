# v0.38.1 Release Validation CP15 — Financial operational enforcement

Baseline CP14: 870 files, ZIP SHA-256 79ee31e3f07f7558c704fb4cb4baa00fd8fcc49545a5e57ec536d49877fa077c; manifest verified.

Changes: finance_billing.py checks unit status before billing preview/confirmation; finance_schedule.py checks status in quote, covering preview, queue, approval and scheduler enqueue; finance_operations.py blocks new manual payments after idempotency replay check; finance_gateway.py blocks new sandbox checkout after replay check. Existing sandbox webhook/reconciliation remains available to reconcile previously created orders; no real ledger posting or external provider calls tested. Existing queue rejection remains allowed. Existing unit status compatibility (missing legacy unit row) preserved. No frontend changes.

Tests: 7 passed in 20.63s (3 new integration tests, 4 existing tests). Initial new tests: 2 failed, 1 passed due to revoked teacher tokens in test fixture; corrected tests assert 401 before fresh login, then retain 403 authorization checks. Initial and final JUnit/text evidence preserved under audit/v0381/rv15. SQLite synthetic data and mocked sandbox provider. Full regression and release gate not executed. No formal acceptance approval.

Remaining: other finance mutation routes including bulk issuance and payment proof decisions, legacy PPDB, managed academic routes, cross-unit guardian access, other background workers, concurrent in-flight provider requests, PostgreSQL and UAT. Do not interpret this as complete operational enforcement or production readiness.
