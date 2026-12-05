# v0.26.5-dev — Gateway and financial documents
Baseline v0.26.4-dev. Development only; no production payment activation.

- Sandbox checkout channel default / VA / QRIS; Midtrans Snap enabled_payments bank_transfer or other_qris. Availability depends on merchant settings.
- Existing sandbox order migration adds channel; idempotency binds invoice, amount and channel. Scoped order listing filters before limit. Expiry has distinct status. Authoritative provider status is fetched after signature verification; repeated observations are deduplicated in finance_sandbox_events. Provider transaction identity changes require manual review.
- Settled sandbox order PDF explicitly marked NOT PROOF OF REAL PAYMENT. No sandbox payment writes to real ledger. Manual refund/reversal PDF is a record, not a bank transfer instruction. Both enforce invoice scope.
- Workspace channel picker and PDF links use real endpoints. Browser rendering not tested.
- Tests: three integration tests (gateway, payment review, aid reconciliation), provider mocked. See audit/TEST-V265.txt. Full regression, UAT deferred.
- Pending: real merchant sandbox verification, real payment posting and production settlement, automated provider refund, safe checkout recovery if remote creation succeeds but response is lost, webhook replay network load control, comprehensive provider state transition tests, PDF visual checks and legacy snapshot migration. No provider funds moved. Existing backlog retained.
