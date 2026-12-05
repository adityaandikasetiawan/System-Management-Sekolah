# Consolidated academic audit — v0.24.15-dev

Scope: recovered v0.24.10 baseline plus actual changes through v0.24.15-dev. 27 pytest tests passed, not 104 FR verification. API integration checks cover scenarios within test files; full all-endpoint role x unit x class x object matrix is not complete. No claim of complete penetration testing or business UAT.

| Roadmap | Status | Evidence / open gate |
|---|---|---|
| 0.24.11 reports | Implemented, targeted API tested | Weight sum, score 85.9, normalization permissions, duplicate prevention, workflow, PDF signature, published access and immutable prior revision checked. Actual historical migration requires verified mapping data; PDF visual verification of reconstructed output and actual browser workflow remain pending. No separate wali kelas review stage; principal approval is explicit. |
| 0.24.12 replacement | Partial | Local worker applies due replacement with authorization recheck and no repeated application. Deployment of scheduler and ambiguous legacy independent grants remain pending. |
| 0.24.13 sessions | Partial | Dated calendar and changed start time tested; reschedule with different room implemented. Dates validated at academic-year level, not separate semester periods; dates must be later and on a different weekday. Historical roster still based on current membership. Calendar currently projects both semesters in configured year; requires term filter/period configuration before real use. Actual drag-and-drop not verified. |
| 0.24.14 membership | Partial | Legacy same-unit class changes synchronize current membership in configured active year; transitions recorded. Cross-unit transfer requires dedicated historical access/finance ownership rules, not implemented. Changes outside configured year not inferred. Historical roster by exact date and complete year bounds still open. |
| 0.24.15 master | Implemented, targeted API tested | XLSX import/export and password rotation verified. Rate limit is persisted in SQLite for import only, not generalized gateway rate limiting. Previous imported accounts are not retroactively marked. Actual browser workflow pending. |
| 0.24.16 RBAC/security | Partial | Existing full anonymous denial test, role/module policy matrix, object-level and report role tests (10 role types). Exhaustive endpoint authorization matrix and penetration assessment remain open. |
| 0.24.17 QA | Partial | Full pytest suite 27 passed. Chromium denied local navigation with ERR_BLOCKED_BY_ADMINISTRATOR; desktop/tablet/mobile and actual drag-and-drop unverified. Business UAT and signoff pending. |
| 0.24.18 final release | Blocked | Academic UAT, QA and unresolved functional gates. |
| 0.25 finance | Locked | Preserved prior finance features; no new finance release. |

## Technical limitations and decisions
- Use one snapshot per report revision; published revision remains readable. No revocation/correction approval workflow beyond issuing new revisions. Full completeness against historical roster and transfer scenarios not verified.
- Historical grade category is explicitly mapped rather than guessed. Canonical task/daily/midterm/final grades link automatically at entry. Old unlinked grade needs administrator mapping; historical class record required. Source grades remain in place.
- Grade PDF is generated on demand by ReportLab from snapshot, rather than embedding data into static demo files. No digital signature. Test verifies PDF file signature and RBAC, not visual layout.
- XLSX import uses base64 JSON (500 KB server limit), max expanded ZIP 5 MB, max 100 data rows, formula rejection, one sheet. Preview may use DB transaction rolled back. The UI limits files to 400 KB. CSV and XLSX share validation. Passwords must not be stored in shared spreadsheets.
- Effective-date worker is a local job that must be scheduled and monitored in the deployment environment; no background task is running now.
- Browser test evidence recorded separately. No use of live personal data. Do not consider application production-ready.

## UAT release checklist (all remain awaiting business acceptance)
1. Master guru/subject: create, update, deactivate, transfer, import preview and commit, rotation, exports; verify multi-unit isolation.
2. Curriculum/allocations: create and deactivate, JP limits, category mapping and semester constraints.
3. Assignments: future replacement before/on/after date, actor disabled, conflicts, audit, independent class access, transfer with active schedules.
4. Timetable/attendance: room capacity, dated exceptions, time/room changes, cancellations, drag-and-drop on three viewports, historical attendance and roster.
5. Membership: enrollment, promotion, retention, exit, graduation, class movement, old API sync, cross-unit transfer (pending implementation), historical access.
6. Reports: weighted calculations, ambiguous legacy values, completeness, principal approval, publishing, PDF visually checked, revision history, guardian and student isolation.
7. RBAC/security: ten roles with allowed/denied per endpoint and cross-unit/class/object records, CSRF, session rotation, injection, abuse limits, security assessment.
8. Browser end-to-end desktop 1280 px, tablet 768 px, mobile 390 px. School representative must sign off each workflow.

No final signoff; NO-GO. Do not mark full academic or finance complete.
