# v0.24 — Academic records integration
- Workspace: Absensi & Nilai, scoped student selector, attendance history, grade summary, teacher/admin entry forms.
- API: ISO calendar date validation; grade subject/kind length validation; explicit read-role allowlist for attendance, grades and grade summary.
- Regression: 19 pytest tests passed; Node syntax check passed. New API workflow test covers upsert, averages, student/guardian reads, class isolation, staff and anonymous denial.
- Browser UI has not been exercised in a real browser. Full academic module is not complete: teacher master data, structured timetable, grade corrections, semester/year-specific report cards, approval/publication, and student cycle UI remain open. Existing SQLite runtime retained; no offline migration performed.
