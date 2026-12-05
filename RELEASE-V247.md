# Baituljannah v0.24.7 — Teaching assignments and academic integration

Baseline: v0.24.6. SQLite development runtime retained; offline migration deferred.

## Changes
- `backend/academic_teaching.py`: assignment creation and scoped listing; timetable creation/list/delete; workload per teacher, year and semester; linked grade creation. Allocation links to curriculum, subject and class. Assignment creation adds legacy class access for attendance and student views.
- `backend/academic_structure.py`: prevents deletion of assigned allocations and reduction below scheduled JP.
- `backend/main.py`: registers module, version 0.24.7; legacy free-text grade creation rejected for classes with teaching assignments.
- `backend/academic_completion.py`: linked grade correction restricted to assigned active teacher or admin, with existing audit history.
- `workspace-v09.js`: Penugasan & Jadwal panel; assignment, workload and timetable views and forms; linked grade entry. ID-based forms, not a calendar editor.
- `tests/test_academic_teaching.py`: API integration scenario, including cross-unit denial, conflict, allocation cap, linked grades, legacy bypass and correction restrictions.
- `tests/browser_academic_teaching.py`: browser workflow scenario. Chromium failed during navigation; no browser success claimed.

## Test evidence
Final regression run in two disjoint groups: 13 + 12 = 25 passing tests. See audit logs. Node syntax check and Python compilation also run. Browser failure recorded separately.

## Decisions and limitations
One teacher per allocation; no assignment reassignment/archive workflow yet. Weekly schedules use weekday 1–7, start/end in minutes since midnight, case-insensitive room names scoped to unit, and explicit JP count independent of duration. Workload is a calculated sum, not a policy-based maximum. There is no dedicated room master, effective-date roster or historical student enrollment by school year. Linked grades preserve subject ID via allocation; current student membership is validated using current unit/class name only. Legacy attendance remains daily/class-scoped rather than subject/session-specific. Legacy unassigned classes retain free-text grade routes. Inactive/transferred assignments are retained for history and can require admin cleanup before scheduling replacements; existing timetable rows are not automatically retired. Grade reporting is not yet semester-aware in legacy views. Browser and school stakeholder UAT remain open. Do not deploy with real student data yet.

MST-007 and MST-008: partial implementation with passing API integration tests. MST-009: blocked. MST-010: technical acceptance scenarios partially tested, business sign-off pending. v0.25 remains locked.
