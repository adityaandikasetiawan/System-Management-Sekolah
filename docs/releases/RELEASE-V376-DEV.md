# v0.37.6-dev — Frontend & API Connectivity (partial)

- Shared workspace request helper: network failures, invalid JSON, status fallback, structured 422 detail, CSRF retained.
- Shared form helper: prevent concurrent submit, busy state, restore controls on failure, avoid stale navigation after route/session change. Not server-side idempotency; custom forms not covered.
- Stale generic page errors suppressed after navigation.
- Literal audit: 34 occurrences, 34 exact path candidates. Not method/payload or dynamic route verification. 406 operations retained (no backend route change).
- Tests: three pytest tests passed in 6.33s (Node VM helper, HTTP cookie/CSRF, dashboard). All 11 root JavaScript files pass syntax check. Chromium attempt blocked by environment policy; no visual/responsive pass claimed.
- FR traceability unchanged; no additional FR marked complete. Demo pages retained, no redesign or database schema change.
- Remaining: dynamic routes, custom forms, menu/role coverage, real browser UAT, full regression, production deployment.
