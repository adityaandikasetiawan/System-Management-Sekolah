# v0.34.0 — Integrated Dashboard & UI Standardization (development)

- Shared blue/white workspace styling and dashboard headers for all ten roles using the existing portal endpoints; teacher portal now opens on login. No duplicated transaction data.
- Management dashboard supports central administrator unit selection and 7/30/90-day attendance filter for academic management roles. Backend validates 1–90 days; default remains 30. Other metrics remain current-state counts, not period-filtered.
- PPDB status distribution chart uses actual counts, with an empty state; quick actions follow existing frontend role navigation. Backend remains authoritative.
- New navigation uses a detached previous view to prevent stale responses from replacing the current view; logout clears content and navigation. No claim of comprehensive session-race protection.
- New stylesheet explicitly allowlisted; backend source remains blocked from public static access.
- Five selected integration tests passed (13.56s), JS syntax and Python compile passed. Browser rendering, full regression, all-role UI interaction, performance, global period filtering, further trend charts and UAT pending. SQLite development only; PostgreSQL and production deployment deferred.
- API operations unchanged (389); existing 104 FR register preserved without claiming completion.
