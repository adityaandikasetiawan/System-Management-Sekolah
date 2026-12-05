# v0.10 — Security and offline migration preparation

- Preserves v0.9 portal, unit views and responsive workspace.
- Adds origin validation for cookie-authenticated requests.
- Replaces restrictive CSP that blocked same-origin application scripts with a same-origin policy.
- Adds `BEGIN IMMEDIATE` around SQLite payment balance check and payment insert to prevent simultaneous overpayments in the development backend.
- Adds offline SQLite JSONL export with SHA256 manifest and verifier.
- Adds explicit production-readiness gate and known blockers.

**No claim of complete 104 FR, production PostgreSQL runtime, production security certification, or production readiness.**
