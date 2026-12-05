# Audit and UAT register v0.24.8

Scope: academic lifecycle, room master, workload, scheduling, session attendance, yearly membership, semester grades. Technical review plus regression; not independent pentest or signed UAT.

| Scenario | Technical result | Remaining gate |
|---|---|---|
| Replace/archive/reactivate teacher | API scenario passed; reason/history stored | Effective-dated replacement and browser acceptance |
| Teacher deactivation | API scenario passed; archived schedule excluded | Mutation-specific new trigger regression and independent class grant review |
| Teacher transfer | Trigger shared with deactivation; existing transfer regression passed | Dedicated transfer with active schedule acceptance |
| Room master | Create/list, duplicate and scope checks passed | Strict IDs, edit/deactivate, room capacity |
| Workload limit | Setting too-low limit denied; allocation update cap tested | School policy/configuration and cap on every legacy path |
| Timetable move | API move and scope denial passed | Browser drag/drop, occurrence rescheduling |
| Teacher conflict | Separate case passed | Browser feedback |
| Class conflict | Separate case passed | Browser feedback |
| Room conflict | Separate case passed | Browser feedback |
| Session attendance | Correct weekday and yearly membership tested; slot deletion/move protection tested | Attendance roster UI/report, date-range enforcement, cancellation and history |
| Membership | Create, duplicate, scope tested | Automatic lifecycle, midyear moves and legacy backfill |
| Semester grades | Correct mean, semester separation tested | Legacy grade normalization, weights, publication, e-report |
| Browser desktop/tablet/mobile | Blocked at navigation | Re-run actual browser workflow and expanded v248 scenarios |
| Full regression | 26 unique tests passed in disjoint groups | Full role/object matrix and business UAT |

### Residual risk and decisions
- No full UAT sign-off; no claims of real-device validation.
- Replacement retains assignment ID; historical teacher stored in history and audit. Archived rows reserve allocation identity, preventing duplicate assignment. User lifecycle trigger removes class grants; school must review independent grants after reactivation. Existing inactive/mismatched historical rows not backfilled automatically; current timetable excludes them.
- Room master remains compatible with free text schedule inputs; no room FK. Limits optional until configured. School year is text, not an effective-date range. Semester average unweighted.
- Session attendance separate from legacy daily attendance; slot history protected by preventing moves/deletions; new dated occurrences not yet modeled. Membership per year manually registered; existing records not fabricated. Academic data must be tested in school test environment before production.

### Acceptance
MST-007 partial; MST-008 partial; MST-009 blocked (ERR_BLOCKED_BY_ADMINISTRATOR); MST-010 partial. All 10 backlog items remain tracked. No release gate approval, no v0.25 transition.
