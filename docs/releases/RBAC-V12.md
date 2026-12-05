# Baituljannah v0.12 — RBAC hardening

## Implemented
- `tu` is now accepted by user creation and matches existing TU endpoint authorization.
- Teachers' class-scoped module reads are restricted to their assigned classes for materials, assignments, submissions, schedules, exams, and classes. Teacher writes require assigned classes; teacher status changes require assigned class.
- Guardian-to-student many-to-many relationship (`guardian_students`) supports multiple children across units, with legacy single-child associations backfilled on startup. Only central admin may add cross-unit links. Unit admins can link students in their own unit only.
- Student, attendance, grades and invoice access uses guardian links, not only the legacy single student ID. Student role remains self-only.
- CMS unit ownership and public draft protections remain enforced.
- Added RBAC regression tests covering unit admin, central admin, teacher, parent, student, TU and CMS.

## API
- `GET /admin/guardians/{user_id}/students`
- `POST /admin/guardians/{user_id}/students` body `{ "student_id": 123 }`
- `DELETE /admin/guardians/{user_id}/students/{student_id}`

## Remaining release blockers (NOT production ready)
- Authorization policy is still distributed across endpoints; no fully centralized action/permission registry or full endpoint-by-role/object test matrix yet.
- Guardian access to class-level content is restricted by class, but per-child unit-scoped content should undergo comprehensive object-level threat modeling.
- Legacy SQLite remains active; PostgreSQL runtime, import/rollback, backup/restore, production secrets, security review and external integration remain outstanding.
- All 104 FR still require individually verified implementation and UAT evidence.
- Browser login and CSRF tests are regression coverage, not a complete penetration test.

## Run tests
`cd baituljannah && pytest -q`
