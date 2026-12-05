# QA checkpoint v0.38.0 (partial)

Baseline v0.37.8.3. Runtime code unchanged. 13/99 distinct cases passed in this execution, including anonymous-route retest. 86 not run in this execution. Historical test results not aggregated.

Historical API test now verifies all 409 original operations remain present. Anonymous-route test uses explicit method/path exceptions for existing public endpoints, excluding GET /admissions from public exceptions. Test-only source and public limits increased to 2000; separate rate-limit test passed. Initial failures: public media returned 404, then rate limiter returned 429. Both were test harness issues. Public endpoint security and authenticated object-level RBAC require further verification.

Runtime API metadata unchanged. API inventory and FR evidence carried forward, not fully revalidated. Full regression, database integrity, browser and UAT remain pending. Not production ready.
