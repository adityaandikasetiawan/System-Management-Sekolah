# v0.26.2-dev — Finance Master and Scheduled Billing
Baseline: v0.26.1-dev. Feature-first, not a production release.

- Unit-scoped fee catalog (monthly or once); identity and frequency immutable, activation editable.
- Append-only effective dated tariff versions linked to existing class/year tariffs and fee catalog. Existing invoice amounts unchanged.
- Non-writing preview, durable pending approval queue with student ID and price snapshot, approval/rejection with reason, audit and linked invoice run. Revalidate price, roster, eligibility and dates before approval; reject stale queue and recreate.
- Worker creates pending requests during configured issue/due days (1–28) in Jakarta time; only active authorized owner can schedule. No automatic issuance without approval. Install daily scheduling separately, see docs/BILLING-WORKER-V262.md.
- Existing single, bulk and tariff billing entry points reject catalog-managed fee names in the corresponding unit; legacy unmanaged fees remain compatible.
- Monthly billing is once per student/fee/month; one-time billing is once per student/fee name across years and units, conservative treatment of old records.
- Workspace: Master Biaya & Tagihan Otomatis, integrated with API and existing invoice ledger.

Evidence: audit/TEST-V262.txt (6 integration test functions, passed), Python compile, JS syntax. No full regression, browser validation or UAT on this version.

Limitations: active current roster only; historical/future billing deferred. Issue/due days 1–28 only; no catch-up after due date. Scheduler executable tested via application function, actual cron deployment not tested. Fee name/frequency immutable; case-insensitive ASCII matching for legacy names, no alias reconciliation. Approval can be performed by an authorized admin who requested the batch; no mandatory maker-checker segregation. Existing fees must be explicitly registered; no automatic conversion of legacy tariffs. Full role/object matrix, production scheduling/monitoring, concurrency stress, external gateway and earlier academic/finance/PPDB backlog remain open.
