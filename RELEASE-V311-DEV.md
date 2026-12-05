# v0.31.1-dev — HR attendance and leave
Baseline v0.31.0. Development only; SQLite; synthetic data only.

## Functional extension (HR, outside original 104 FR)
- HR-T01: admin configures same-day unit working hours and grace period.
- HR-T02: admin records/corrects attendance per employee/day; policy snapshot and append-only correction history. Late minutes beyond grace. No self-service punch or biometric verification. API supports missing checkout, UI requires it.
- HR-T03: linked employees or admins submit annual/sick/permission requests; calendar days inclusive, single calendar year, maximum 90 days. No weekend/holiday exclusions.
- HR-T04: admin independently approves/rejects requests; future approved leave can be cancelled. Annual quota checked atomically at approval; approved annual leave consumes quota. No auto accrual.
- HR-T05: attendance and approved leave cannot overlap. Pending/approved leave ranges cannot overlap. Employee and unit scope enforced. Employee lists limited to current unit and leave list to latest 200. Historical transfers and legacy HR workflows not reconciled.
- HR-T06: frontend forms and scoped lists; no full KPI dashboard or monthly aggregate export.

## Operation
Create HR directory employee and link existing account if self-service needed. Admin sets working policy and annual quota. Use Absensi & Cuti Pegawai workspace; enter employee ID. Reviewer must differ from submitter and employee account. Attendance edits require reason; policy changes do not change historical snapshots.

## Technical / migration
Six new SQLite tables initialized on startup by backend/hr_attendance.py. No PostgreSQL migration executed; no existing HR tables dropped. Original 104-FR register retained; HR extension separately tracked. No payroll integration, shift rotation, holiday/calendar integration, automated absence, documents, history read endpoints, employee transfer reconciliation or full security/UAT. Manual attendance can be backdated within employment; no timestamp verification against current time of day.

## Verification
See audit/TEST-V311.txt. Two targeted integration tests pass, Python compilation and JS syntax pass; no browser/full regression/UAT or concurrency load test.

Next: v0.31.2 operational administration.
