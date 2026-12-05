# v0.38.1 Release Validation CP3 — development candidate

Baseline: CP2, 785 files, SHA-256 0a7be57a6a9dbdab335ce88fe4dc2b059cfb3dccaa588753deb26a4cf15bf2e5.

- SEC-BOOT-001: concurrent setup reproduced two successful requests (before test failed); BEGIN IMMEDIATE now serializes first-admin creation. Retest expects one success and one denial. Requires valid bootstrap key and an empty database. Proposed Medium, pending independent review.
- Four new tests: public route negative-path smoke, configured guards, shared public rate limit, atomic bootstrap. Six existing tests rerun. 10 passed in 20.27s; one earlier failure preserved. Synthetic SQLite fixtures only; no external provider traffic.
- 31 public operations smoke-tested; 382 private denial checks retained from CP2, two OpenAPI exclusions. Public 503 responses deliberately expected with services disabled; enabled paths tested separately. Not comprehensive endpoint or object-level authorization coverage.
- 18 innerHTML references reviewed statically, no confirmed new XSS finding; numeric IDs in CMS attributes should be encoded defensively in a later change. Browser verification remains open.
- Current runtime inventory is audit/v0381/rv3/API-RUNTIME-INVENTORY.json; legacy inventory retained for compatibility.
- Gate blocked. 104 formal acceptance tests and 24 backlog items remain without complete approved evidence; 4 severity reviews pending. Historical 105 application regression passes are not a fresh full run after this fix. PostgreSQL, browser, UAT and independent approval pending.
