# Baituljannah v0.33.2-dev

Latest: [release](RELEASE-V331-DEV.md) · [teacher portal](docs/TEACHER-PORTAL-V331.md) · [backlog](audit/BACKLOG-V331.csv) · [tests](audit/TEST-V331.txt). Development only.

# Baituljannah v0.32.2-dev

Latest: [release](RELEASE-V322-DEV.md) · [asset reporting](docs/ASSET-REPORTING-V322.md) · [backlog](audit/BACKLOG-V322.csv) · [tests](audit/TEST-V322.txt).

# Baituljannah v0.32.1-dev

Latest: [release](RELEASE-V321-DEV.md) · [asset operations](docs/ASSET-OPERATIONS-V321.md) · [backlog](audit/BACKLOG-V321.csv) · [tests](audit/TEST-V321.txt).

# Baituljannah v0.31.1-dev

Latest: [release](RELEASE-V311-DEV.md) · [HR guide](docs/HR-TIME-V311.md) · [backlog](audit/BACKLOG-V311.csv) · [test evidence](audit/TEST-V311.txt).


Consolidated finance development and initial managed PPDB. **Not production ready. Use synthetic data only.**

- [Release notes and limitations](RELEASE-V260-DEV.md)
- [Quickstart](docs/QUICKSTART-V260.md)
- [Remaining blockers](audit/BACKLOG-V260.csv)
- [API inventory](audit/API-INVENTORY-V260.csv)
- [Regression evidence](audit/TEST-V260-FINANCE.txt)
- [Previous academic release](RELEASE-V2417-DEV.md)

All prior school/CMS/academic modules are retained. Offline migration execution is deferred. The app is a same-origin FastAPI workspace with SQLite development storage, not a finished PostgreSQL production deployment.

## Latest development release
See [RELEASE-V261-DEV.md](RELEASE-V261-DEV.md) for scope and limitations.

## Latest: v0.26.2-dev
- [Release](RELEASE-V262-DEV.md)
- [Billing worker](docs/BILLING-WORKER-V262.md)
- [Remaining backlog](audit/BACKLOG-V262.csv)
- [FR traceability](audit/FR-104-TRACEABILITY-V262.csv)
- [Tests](audit/TEST-V262.txt)

## Latest: v0.26.3-dev
- [Release](RELEASE-V263-DEV.md)
- [Payment review guide](docs/PAYMENT-REVIEW-V263.md)
- [Remaining backlog](audit/BACKLOG-V263.csv)
- [FR traceability](audit/FR-104-TRACEABILITY-V263.csv)
- [API inventory](audit/API-INVENTORY-V263.csv)
- [Tests](audit/TEST-V263.txt)

## v0.26.4-dev
See RELEASE-V264-DEV.md and docs/FINANCE-AID-V264.md. Existing installation steps still apply.

## v0.26.5-dev
See RELEASE-V265-DEV.md and docs/GATEWAY-V265.md. Sandbox only; no real online payment posting.

## v0.26.6-dev
See RELEASE-V266-DEV.md and docs/PPDB-SELECTION-V266.md.

## v0.26.7-dev
See RELEASE-V267-DEV.md and docs/PPDB-REGISTRATION-V267.md.

## v0.26.8-dev (partial)
See RELEASE-V268-DEV.md and audit/BACKLOG-V268.csv. Existing setup unchanged. New account catalog/import/unmatch controls appear in financial reconciliation workspace; approved PPDB receipt register and staff PDF links appear in PPDB workspace.

## v0.26.9-dev (partial)
See RELEASE-V269-DEV.md and audit/BACKLOG-V269.csv. Finance workspace supports XLSX (reference, posted_on, amount) alongside CSV, and summary PDF exports. PPDB portal permits approved receipt downloads with a private tracking code. Full UAT deferred.

## v0.26.10-dev
See RELEASE-V2610-DEV.md and docs/PPDB-LIFECYCLE-V2610.md.

## v0.27.0-dev
See RELEASE-V270-DEV.md for CMS changes and limitations.

## v0.27.1-dev
CMS media library and section builder enhancements. See RELEASE-V271-DEV.md and docs/CMS-MEDIA-V271.md.

## v0.27.2-dev
Unit branding, flat navigation, articles and initial SEO. See RELEASE-V272-DEV.md and docs/CMS-SITE-V272.md.

## v0.27.3-dev
Article snapshots, revision restore and contact inbox. See RELEASE-V273-DEV.md and audit/BACKLOG-V273.csv.

## LMS v0.28.0-dev
See docs/LMS-V280.md. Open workspace E-Learning after login. Configure active academic year, membership and teaching assignment first.

## LMS tasks v0.28.1-dev
See docs/LMS-TASKS-V281.md for task creation, submission and roster monitoring.

## LMS grading v0.28.2-dev
See docs/LMS-GRADING-V282.md and RELEASE-V282-DEV.md.

## v0.28.3
- [Release](RELEASE-V283-DEV.md)
- [Backlog](audit/BACKLOG-V283.csv)
- [FR register](audit/FR-104-TRACEABILITY-V283.csv)

Latest development package: v0.31.2-dev. See RELEASE-V312-DEV.md and docs/HR-DOCUMENTS-V312.md.

## v0.31.3-dev
Operational administration and HR reports: see [release notes](RELEASE-V313-DEV.md).


Latest development release: v0.32.0-dev. See RELEASE-V320-DEV.md and docs/ASSET-DIRECTORY-V320.md.


## Addendum v0.33.0-dev — Integrated Student & Parent Portal
Read-only overview for active students and authorized guardians, existing module data, current-unit scope, published content only where applicable, no-store, explicit list limits. See docs/STUDENT-PORTAL-V330.md (path relative to project root). Existing 104 FR numbering preserved; FR-16/41/79 remain partial.

## v0.33.2-dev
Employee Self-Service: see [release notes](RELEASE-V332-DEV.md).


## v0.33.3-dev — Management Portal addendum
Role-scoped aggregate management overview, using existing database and navigation. See docs/MANAGEMENT-PORTAL-V333.md (relative to project root). Pending period filters, timetable monitoring, historical metrics, legacy audit, dashboard UI and UAT.


## v0.34.0 addendum
Shared role dashboards, blue/white workspace, central unit selection and bounded attendance-period filter; see docs/DASHBOARD-V340.md. Other metrics retain their original definitions.

## v0.35.0 addendum
In-app notification inbox for all ten roles; calendar announcement integration, read status, pagination, badge and announcement preference. Domain producers and external delivery pending. See docs/NOTIFICATION-CENTER-V350.md.


## v0.35.1 addendum
Live student/guardian inbox projections for outstanding due invoices, payment movements, published reports, attendance and upcoming exams; current object scope and independent read receipts. See docs/NOTIFICATION-INTEGRATION-V351.md for verification and remaining scope.


# v0.35.1.1 — LMS and payment notification completion (partial)

Live inbox projections reuse existing notification API and read markers. Published tasks in active courses and active authorized assignments appear for 30 days after opening; unopened tasks are excluded. Reminders appear within seven days of deadline only for students with no submission. Latest published grade revision is indicated without exposing score or feedback. Rejected payment proof notice is restricted to its submitter with current student/guardian scope, for 30 days after review. No private proof reference, image or reason is included. No new API or database schema. Source dates are not delivery timestamps. Existing UI renders academic/finance items.

Tests: four integration tests passed (10.80s), including populated LMS workflows, class isolation, archive and membership changes, rejected proof projection and existing notification regressions. Rejected proof fixture uses direct database insertion, not an end-to-end review transaction. Python compile and JavaScript syntax checks passed. Pending: applicant account identity and PPDB notices, invoice issuance timestamp/notice, populated exam integration test, parent-specific LMS tests, scheduling, permanent event history, browser/UAT and full regression. SQLite development only.


## v0.35.2 addendum
HR, operational, asset and library notifications integrated as current-state inbox projections. Scope and limitations: docs/HR-OPERATIONAL-NOTIFICATIONS-V352.md.

## v0.35.3 delivery foundation
Opt-in generic email digest, verified operator contact mapping, outbox and bounded safe retry; see docs/NOTIFICATION-DELIVERY-V353.md. WhatsApp and live gateway validation remain pending.


## v0.35.3.1 addendum
WhatsApp opt-in generic daily reminders, separate outbox, signed provider receipts, admin log API and mock-tested adapter. See `docs/WHATSAPP-DELIVERY-V3531.md` for configuration and remaining work. No production delivery verified.


## v0.36.0 addendum — Integrated Reporting
Scoped aggregate reporting, period filters, JSON/XLSX/PDF and daily net receipt series. Current snapshot metrics explicitly distinguished from period flows. See docs/INTEGRATED-REPORTING-V360.md for definitions, RBAC, verification and limitations.


# v0.36.1 Advanced Analytics (development)
Extends existing integrated reporting JSON/XLSX/PDF without new routes or transaction tables. Authorized management/TU scopes unchanged. Current invoice aging uses invoice due date, not installment schedules; buckets reconcile to current outstanding principal, including invalid-date bucket. Monthly and fee-type net receipts use selected inclusive period, Jakarta date, nominal IDR. PPDB conversion is current linked enrollments / all applicants, not cohort conversion. Workload is current active allocated JP, not actual hours. Grade distribution counts subject scores from latest published revision per student/unit/term; draft revisions excluded; no individual data emitted. All published terms shown, not filtered by selected dates. UI adds native progress bars with absolute values and signed labels, capped at 100 per group. Existing export includes new metric rows. Tests cover populated aging, receipt aggregation, PPDB, revision selection, empty workload, RBAC and export. Populated workload, refund-specific advanced cases, historical cohort/mutation/graduation, installment aging, semester filter, browser and UAT remain pending. No production readiness claim.


## v0.37.0 addendum
Targeted guardian revocation and finance scope remediation; see docs/INTEGRATION-AUDIT-V370.md and audit/FR-104-TRACEABILITY-V370.csv. Full verification pending.


# v0.37.1-dev — Academic integration hardening (partial)

Legacy individual attendance and grade creation now check active student status inside a BEGIN IMMEDIATE transaction. Legacy grade correction rejects inactive students. Batch attendance already enforced active roster. Existing historical reads remain unchanged. Tests verify active writes, inactive rejection, teacher class/unit restrictions, monthly attendance, average grade, and preservation of records. Academic reports and batch/correction regression passed.

Known baseline regression: test_academic_unit_transfer_v2417 fails on finance/payments historical receipt visibility after transfer. Reproduced independently on v0.37.0 working tree. Do not relax cross-unit authorization; a verified transfer-history authorization design is needed in finance phase. Full academic lifecycle, linked grade pathways, historical correction workflow, browser/UAT and all other backlog remain open. This is a development release, not completion of academic FRs.

Test result: 3 passed, 1 failed in 11.50s. See audit/TEST-V371.txt. No new routes; inventory retained at 406.

# v0.37.2 — Finance historical access remediation
Read-only invoice/payment history after verified unit transfer is restored for the student and currently linked guardian; unrelated units remain excluded. Existing unit-scoped staff access is retained. No new gateway functionality or production provider verification in this release. Portal overview historical integration, full financial RBAC audit, browser/UAT and PostgreSQL remain open.
Tests: historical finance, academic unit transfer, system integration (3 passed in 9.95s); gateway sandbox, guardian, finalization (3 passed in 7.26s). FIN-REG-371 reproduced previously and passes now in targeted regression.


# v0.37.3 — PPDB & CMS integration hardening
Legacy POST /admissions validates published unit, normalized name (2–150 characters), phone, and potential duplicate active application by unit, normalized name and phone within BEGIN IMMEDIATE. Legacy PATCH restricts acceptance/rejection to administrators and blocks changes to enrolled applications. Managed PPDB remains unchanged; legacy admin acceptance without verification remains supported for compatibility. CMS source unchanged; publication and media regression tests passed. Duplicate detection is heuristic, not identity verification, and legacy flow has no period or consent validation. Cross-flow duplicate checking from managed endpoint, public form integration, notification identity, enrollment after transfer, full browser/UAT and all-route security audit remain pending. No new API operations.


# v0.37.4-dev — LMS & Examination Integration
- Exam proctors may read/write attendance only for allocated room and current roster; administrator historical access remains. No historical snapshot or date-effective roster implemented.
- LMS grade revision validates existence of the grade and its academic assignment link before updating a published grade; invalid link returns 409 and rolls back revision. No automatic repair of existing inconsistent links.
- Six targeted integration/regression tests passed (17.61s); see audit/TEST-V374.txt. No new routes. Browser, full suite, UAT, bank soal/online exam engine and exam score publication remain pending. SQLite development only.


# v0.37.5-dev — Supporting Modules Integration

- Library renewal requires an active borrower in the original loan unit. Rejected renewal leaves the renewal counter unchanged. Returns remain permitted for inactive borrowers, including late fine calculation.
- Counseling followups with scheduled status require an active student in the original session unit. Existing authorized completion remains possible; confidentiality and current-unit checks remain unchanged.
- Eight targeted tests passed in 22.96 seconds: two new tests plus library circulation, student development, discipline, HR operations, asset operations and employee portal regressions.
- HR and asset source unchanged. No new API routes or database schema changes. No full regression, browser/UAT, historical access policy, library finance integration or production migration claimed.


## v0.37.6-dev update
Targeted workspace API error and form submission hardening; see docs/FRONTEND-CONNECTIVITY-V376.md. Browser validation blocked, full FR and connectivity audit remain open.

## v0.37.7 development addendum

Original 104 FR retained. See docs/TRACEABILITY-V377.md (project-relative) and audit/FR-104-TRACEABILITY-V377.csv. Related source references 100/104, not completion; audit filter tested, full UAT and production readiness pending.


## v0.37.8-dev — Password recovery and audit workspace
FR-63 email recovery and FR-64 administrator reset implemented and targeted backend tested using mock delivery. FR-81 audit filters wired to workspace. 409 live API operations; 102/104 FR have related evidence references, not full acceptance. FR-49 and FR-76 remain unmapped. Two additive SQLite tables; PostgreSQL and live SMTP/browser/UAT pending. See `docs/PASSWORD-RECOVERY-V378.md`, `audit/BACKLOG-V378.csv` and `audit/TEST-V378.txt`.


# v0.37.8.1 — Notification templates
Internal inbox due and payment templates are configurable per unit by admin, admin_unit and tu. Allowed variables: period and due_date for due; none for payment. External email/WhatsApp remain generic. SQLite creates notification_templates at startup. UI menu implements list/save/delete; browser UAT not performed. Existing seven-day due reminder unchanged. FR-76 Dapodik format not verified or implemented. 103/104 FR have related references, not full acceptance. 412 API operations; all 409 prior operations preserved. Four selected tests passed in 11.36s; node syntax check passed. Historical inventory test V378 expects exact old route set; not rerun in this release. Full regression pending.


## Addendum v0.37.8.2
FR-76: unit-scoped student/published grade staging XLSX implemented and targeted-tested. Official Dapodik format and live interoperability pending. See docs/DAPODIK-STAGING-V3782.md. 104/104 related FR references, not completion.

# v0.37.8.3 — Finance and notification gaps
- Internal unpaid invoice reminder from H-3 through overdue (live projection, not scheduled dispatch).
- Internal payment notification includes receipt, payment amount, current balance and current status, including adjustments; no immutable historical snapshot.
- Existing cash-report JSON and XLSX add cash/bank_transfer/other channel gross, refund, reversal, net and movement count; mismatched invoice/payment unit excluded. Workspace renders the summary. No new endpoint or schema.
- Sandbox gateway remains excluded from real ledger. Bank transfer is not proof of online gateway settlement. External templates remain generic. Browser, live providers, full regression and UAT pending.
- Selected tests: 8 passed in two runs (17.60s and 15.86s). Traceability 104 references, not 104 accepted FR.
# System-Management-Sekolah
