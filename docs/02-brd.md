# Business Requirements Document (BRD)
## Sistem Manajemen Sekolah (SMS)

| Item | Isi |
|---|---|
| Versi | 1.0 |
| Tanggal | 2026-11-09 |
| Status | Draft |

---

## 1. Tujuan Bisnis

Sekolah ingin satu sistem untuk mengurus data dan proses harian. Tujuannya: lebih cepat, lebih sedikit salah, dan data mudah dilihat.

## 2. Masalah Saat Ini

| No | Masalah | Dampak |
|---|---|---|
| P1 | Data tersebar di banyak file | Sulit dicari, sering beda angka |
| P2 | Absensi manual | Lambat, mudah hilang |
| P3 | Nilai dihitung manual | Salah hitung, lambat bagi rapor |
| P4 | Orang tua sulit tahu nilai anak | Komunikasi lambat |
| P5 | SPP dicatat terpisah | Tunggakan sulit dipantau |

## 3. Kebutuhan Bisnis (Business Requirements)

| ID | Kebutuhan | Prioritas |
|---|---|---|
| BR-01 | Simpan semua data siswa di satu tempat | Tinggi |
| BR-02 | Catat absensi harian cepat | Tinggi |
| BR-03 | Hitung dan rekap nilai otomatis | Tinggi |
| BR-04 | Orang tua bisa lihat nilai & absensi | Tinggi |
| BR-05 | Pantau pembayaran SPP | Tinggi |
| BR-06 | Buat jadwal pelajaran | Sedang |
| BR-07 | Laporan untuk kepala sekolah | Sedang |
| BR-08 | Atur hak akses per peran | Tinggi |
| BR-09 | Admin buat halaman per unit pendidikan | Tinggi |
| BR-10 | Tiap unit edit halaman & datanya sendiri | Tinggi |
| BR-11 | Kelola jenis biaya (SPP, uang gedung, dll) | Tinggi |
| BR-12 | Buat tagihan massal & per siswa | Tinggi |
| BR-13 | Catat pembayaran & cetak kuitansi | Tinggi |
| BR-14 | Dukung bayar cicil/sebagian | Sedang |
| BR-15 | Rekap keuangan harian/bulanan | Tinggi |
| BR-16 | Laporan tunggakan & pemasukan per unit | Tinggi |
| BR-17 | Kirim pemberitahuan saat tagihan SPP terbit | Tinggi |
| BR-18 | Kirim pengingat sebelum jatuh tempo | Sedang |
| BR-19 | Kirim bukti/konfirmasi saat SPP lunas | Tinggi |
| BR-20 | Penerimaan siswa baru (PPDB) online | Tinggi |
| BR-21 | Kenaikan kelas & tahun ajaran baru | Tinggi |
| BR-22 | Kelulusan & mutasi siswa | Tinggi |
| BR-23 | Reset password mandiri | Tinggi |
| BR-24 | Perpustakaan (pinjam/kembali buku) | Sedang |
| BR-25 | Kesiswaan: catatan pelanggaran & poin | Sedang |
| BR-26 | Kalender akademik & pengumuman | Sedang |
| BR-27 | Ekspor data untuk Dapodik & rapor | Sedang |
| BR-28 | Audit log seluruh sistem | Tinggi |
| BR-29 | Absensi lengkap (hadir/sakit/izin/alpa/telat) | Tinggi |
| BR-30 | E-learning: materi & tugas online | Sedang |
| BR-31 | Jadwal ujian & pembagian ruang | Sedang |
| BR-32 | Pembayaran online via payment gateway | Tinggi |

## 4. Manfaat yang Diharapkan

- Waktu absensi turun dari menit ke detik.
- Nilai siap lebih cepat saat musim rapor.
- Tunggakan SPP cepat terlihat.
- Orang tua lebih tenang karena punya akses.

## 5. Proses Bisnis Utama

| Proses | Sekarang | Nanti |
|---|---|---|
| Absensi | Buku tulis | Klik di aplikasi |
| Nilai | Excel terpisah | Input lalu rekap otomatis |
| SPP | Catatan manual | Tagihan & status otomatis |
| Rapor | Ketik ulang | Cetak dari sistem |

## 6. Kriteria Sukses

- 90% pengguna pakai sistem tiap hari dalam 1 bulan.
- Kesalahan input nilai turun 80%.
- Laporan bisa dibuat dalam hitungan menit.

## 7. Asumsi & Risiko Bisnis

- Pengguna mau pindah dari cara lama (butuh pelatihan).
- Data lama perlu dibersihkan sebelum pindah.


## Addendum v0.31.1
Business extension: unit working hours, recorded attendance, annual leave quota and independent approval. See [HR-TIME-V311.md](HR-TIME-V311.md).

## Addendum v0.31.2 (HR extension)
Private PDF document records and non-overlapping contract history for scoped administrators are implemented. Operational request workflow, HR aggregate/export reports, document malware scanning, encryption, retention, correction and reminders remain open. See HR-DOCUMENTS-V312.md. Original 104 FR numbering unchanged.

## Addendum v0.31.3 — HR Operations & Reporting
Extension scope: operational requests, independent review, active employee assignment, deadline, completion/cancellation, audit history and unit-scoped HR reporting/Excel. Acceptance and limitations: [HR Operations](HR-OPERATIONS-V313.md). Original 104 FR numbering unchanged.


## Addendum v0.32.0 — Asset directory
Unit-scoped asset inventory, unique code, acquisition metadata, location and custodian reference, archive and audit history. Admin writes, principal/TU read. Cross-unit transfer, media, maintenance and reporting remain backlog. See ASSET-DIRECTORY-V320.md. Original FR numbering unchanged.


## Addendum v0.32.1 — Asset operations

Extension: loan and maintenance lifecycle, independent approval, exclusive reservation, unit scope, employee assignment, condition and cost recording, audit history. Cross-unit transfer, recurring scheduling, HR work-order linkage and finance posting remain backlog. See [implementation](ASSET-OPERATIONS-V321.md).


## Addendum v0.32.2-dev
Asset reporting and physical inventory count are additional requirements beyond original 104 FR. Unit-scoped report JSON/XLSX, snapshot, observations, discrepancy detection and independent approval; manual reconciliation only. See [implementation scope](ASSET-REPORTING-V322.md).


## Addendum v0.33.0-dev — Integrated Student & Parent Portal
Read-only overview for active students and authorized guardians, existing module data, current-unit scope, published content only where applicable, no-store, explicit list limits. See docs/STUDENT-PORTAL-V330.md (path relative to project root). Existing 104 FR numbering preserved; FR-16/41/79 remain partial.

## Addendum v0.33.1-dev — Teacher Portal
Read-only teacher overview with current assignment and own HR scope; existing transaction menus retained. See docs/TEACHER-PORTAL-V331.md. Original 104 FR unchanged.

## Addendum v0.33.2 — ESS
Current linked employee self-service overview and leave submission via existing HR API; role/unit/employee scope, no private documents, current-unit detail, annual quota summary. See EMPLOYEE-PORTAL-V332.md. Original 104 FR unchanged.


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
