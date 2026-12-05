# Targeted audit — MST-002 to MST-004 (v0.24.5)

Scope: changes from v0.24.4; API/database, static assets and workspace integration code. All automated regressions executed. No real user sign-off or production assessment is claimed.

| Control | Evidence | Result |
|---|---|---|
| Initial teacher placement | New teacher trigger; legacy existing rows backfilled, original start date not fabricated | Automated pass |
| Transfer authorization | Admin Pusat allowed; Admin Unit denied; invalid unit and same-unit transfer rejected | Automated pass |
| Old and new placement | Exactly one open placement via unique partial index; old end equals new start; former unit sees only its history | Automated pass |
| Session/class access revocation | Old token rejected after transfer; old class mappings absent | Automated pass |
| Invalid teacher unit | Generic user creation of orphan teacher rejected | Automated pass |
| Curriculum validation | Unit scope, duplicate code/year, consecutive year, activation | Automated pass |
| Allocation validation | Subject/class unit and year, category, semester, valid JP, duplicate, weekly cap and cap updates, immutable identity | Automated pass |
| Allocation management | Create/update/delete, cross-unit denial, inactive curriculum rejection | Automated pass |
| Role and anonymous protection | Targeted role/tenant tests and inherited all-private-route denial test | Automated pass; exhaustive role-object matrix remains project backlog |
| DB upgrade | Prior users, profiles, subject IDs preserved; initial backfill idempotent | Automated pass |
| DB foreign key integrity | PRAGMA foreign_key_check on new test fixture | Automated pass |
| Cookie session and CSRF | New curriculum creation succeeds with CSRF; missing CSRF and cross-origin request denied | Automated pass |
| Public asset exposure | Backend source, sample environment, audit notes, database path denied by explicit allowlist | Automated pass |
| Workspace stylesheet | CSS is external, accessible and no inline style block in workspace HTML | Automated static pass |
| UI integration | New menu, API-connected forms and actions inspected, JavaScript syntax check | Static pass only |
| Real browser | Headless Chromium attempted; local navigation rejected by administrator policy | BLOCKED |
| UAT | See manual acceptance script below; no school operator sign-off | OPEN |

## Remaining constraints
1. No retroactive or future-dated placement changes in this release. Current-time transfer is the implemented decision. Actual old start dates must be confirmed by authorized school operators. Existing accounts with missing unit records must be repaired before transfer.
2. `max_periods_per_week` caps class allocation, not individual teacher teaching load. The default 60 is a configurable development default, not a regulatory standard. Teacher assignments, schedule conflicts and grades integration remain MST-007/008.
3. Academic year is matched to `academic_classes.school_year`; unified academic-year references in the existing `academic_years` module and semester-grade changes are still part of AKD-007.
4. Browser render/interactions were not verified due to policy restriction. The script is included and should be executed on a machine where localhost navigation is permitted. Actual mobile hardware, other browsers, and school operator UAT remain pending.
5. SQLite remains the runtime. PostgreSQL, offline migration execution, full 104 FR, broader RBAC/performance/security assessment and production readiness are not claimed by this release.

## UAT acceptance script (not signed off)
| UAT | Scenario | Expected result |
|---|---|---|
| MST-UAT-02A | Admin Pusat creates teacher in a real unit | One active placement appears |
| MST-UAT-02B | Transfer to another unit with a reason | Old placement closed, new active, old login revoked, no old class access |
| MST-UAT-02C | Former and new unit administrators inspect history | Each sees only its permitted historical rows; unauthorized actor cannot transfer |
| MST-UAT-03A | Create curriculum for a valid school year | Saved and visible to authorized users |
| MST-UAT-03B | Edit and deactivate curriculum; use invalid or duplicate code/year | Valid changes saved, invalid requests rejected, old data retained |
| MST-UAT-04A | Allocate subjects in required/elective/local categories | Proper class, semester, year and subject data saved |
| MST-UAT-04B | Attempt wrong unit/year, duplicate, invalid category or excessive class periods | Rejected without partial writes |
| MST-UAT-04C | Edit and remove allocation and update cap | Consistent totals; cannot reduce below allocated total |
| MST-UAT-UI | Perform workflows through workspace in desktop/tablet/mobile browser | No UI errors, usable forms, no page overflow |

## Release gate
- MST-001: implemented & automated tested (previous version), browser/UAT pending.
- MST-002, MST-003, MST-004: implemented and API/database verified; browser/UAT pending.
- MST-005, MST-006, MST-007, MST-008: OPEN.
- MST-009: BLOCKED for real-browser execution in this environment.
- MST-010: OPEN, requires final UAT sign-off.
- v0.25 Finance: LOCKED until academic release gate is met.
