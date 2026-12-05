# v0.38.1 Release Validation CP12

Targeted student archive implementation (FR-03, FR-80).

POST /api/v1/students/{student_id}/archive accepts a nonblank reason. Admin and scoped unit admin only. Requires an active student, active academic year and matching current membership. In one SQLite transaction, changes status to inactive, records an inactive membership history event with reason, and records actor/time/object in the audit log. No physical deletion. Duplicate archive rejected. Existing academic and financial records retained.

Evidence: audit/v0381/rv12/TARGETED.xml and TARGETED.txt. Four tests passed (new archive integration, acceptance gaps, historical roster, finance history). Synthetic SQLite only.

Open: controlled restore, dedicated archive UI, legacy status update consistency, cross-module inactive-student enforcement, academic year/date edge cases, unit operational enforcement, complete regression, PostgreSQL, UAT and independent approval. No production approval; existing quality gate remains blocked and was not rerun. Existing 104-FR evidence mapping does not constitute formal acceptance.
