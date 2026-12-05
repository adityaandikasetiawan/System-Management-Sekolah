# Baituljannah v0.24.8 — Academic lifecycle and timetable

Baseline v0.24.7. Offline migration execution remains deferred; SQLite development runtime retained.

## Implemented
- Assignment replacement/archive/reactivation with reason, actor and history; old class access removed if no remaining assignment for that class. One assignment row per allocation retained; replacement updates teacher_id and records the old teacher in history. Existing linked grades and slots remain attached to the allocation. Historical grade creation actor remains in the audit log.
- Database trigger archives active assignments when a teacher becomes inactive, transfers or changes role. Removes legacy class grants, keeps slots, and excludes archived assignments from operational timetable/workload. Reactivation requires explicit reassignment. Existing independent class grants for that teacher may need to be re-established by admin.
- Per-unit room directory and create/list endpoints, case-folded names; existing text room identifiers retained, automatically registered when scheduling, not strict room-ID foreign keys. No room edit/deactivate/capacity yet.
- Configurable teacher maximum allocated JP per week (per year/semester), checked on assignment creation/replacement, limit setting and allocation updates. No default limit is imposed when not configured. JP count is still explicit, independent of slot duration.
- Weekly calendar grouped by weekday; drag/drop moves day preserving time, with form alternative for day and start minute. Server validates separate teacher/class/room overlaps and end time. Responsive CSS. No browser success claimed.
- Session attendance linked to weekly slot, date, student and teacher; atomic per-request upsert, weekday and active roster validation, explicit yearly membership required. Historical slot cannot be moved/deleted once attendance exists. There is no session cancellation/rescheduling workflow or dedicated attendance history report yet. Legacy daily attendance is separate. Existing weekly slot is not a separately versioned dated occurrence, and academic date-range enforcement remains open.
- Explicit student membership registration and scoped history by academic year (one class per student/year). No automatic lifecycle synchronization, midyear movement history, or historical data backfill; current roster remains authoritative for new entry. Legacy linked grades may be created without an explicit membership for compatibility, but mismatched recorded membership is rejected.
- Semester grade summary uses subject ID, linked assignment, year and semester; unweighted arithmetic mean, legacy free-text grades excluded. No grading weights, approval/publish or e-report yet. UI via student record.

## Endpoints added
GET/PATCH assignment history and lifecycle (GET /api/v1/academic/assignments/{assignment_id}/history; PATCH /api/v1/academic/assignments/{assignment_id}); PUT /api/v1/academic/teachers/{teacher_id}/workload-limit; GET/POST /api/v1/academic/rooms; PATCH /api/v1/academic/timetable/{slot_id}; POST /api/v1/academic/memberships; GET /api/v1/academic/memberships/{student_id}; POST /api/v1/academic/session-attendance; GET /api/v1/academic/semester-grades/{student_id}.

## Evidence
26 unique pytest tests passed across two disjoint groups (14 and 12). Initial single invocation interrupted, superseded by group runs. New lifecycle test contains independent conflict scenarios, scope denials, limits, replacement/archive/reactivation, deactivation, membership, session attendance, semester summary and preservation checks. Python compilation and Node syntax checks passed. Browser navigation blocked by Chromium administrator policy; no visual, drag/drop or real-device acceptance claimed. School stakeholder UAT not performed. See audit/AUDIT-V248.md and logs.

MST-007/008 remain partial; MST-009 blocked; MST-010 partial. v0.25 remains locked. Not production ready.
