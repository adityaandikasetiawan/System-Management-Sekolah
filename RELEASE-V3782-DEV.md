# v0.37.8.2 — Dapodik staging export (FR-76)

GET /api/v1/integrations/dapodik/staging.xlsx?unit_id=1&school_year=2026%2F2027&semester=1

Admin, admin_unit and TU; global admin may choose a unit, others own unit only. XLSX sheets Panduan, Siswa, Nilai Rapor, Validasi. Current active students only; latest published revision per student, unit, year and semester. Missing/invalid snapshots are flagged, not exported as grades. No parent phone, formula injection via text cells prevented, no-store, audit on successful export. Caps: 10,000 students and 100,000 grades. NIS remains local, never treated as NISN. No schema changes. Workspace download UI wired; browser UAT pending.

Official reference consulted: https://ditsmp.kemendikdasmen.go.id/halaman/erapor — official e-Rapor provides its own Excel format and uses Dapodik web service. This export is **not** an official import template or tested synchronization. Actual school level/version/template, identity mapping, reference codes, historical enrollment and live interoperability remain required. FR-76 partial. 104/104 FR have related evidence, not full acceptance. H-3 reminders, receipt number and online/cash report remain open.

Tests: 3 selected pytest tests passed in 9.35s; JS syntax check passed. 413 live API operations; all 412 historical operations preserved. Historical exact-count tests not rerun; current inventory checked directly. No production or full regression claim.
