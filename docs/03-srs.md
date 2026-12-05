# Software Requirements Specification (SRS)
## Sistem Manajemen Sekolah (SMS)

| Item | Isi |
|---|---|
| Versi | 1.0 |
| Tanggal | 2026-11-09 |
| Status | Draft |

---

## 1. Pendahuluan

Dokumen ini menjelaskan apa yang harus dilakukan sistem. Dibuat untuk tim developer dan QA.

## 2. Peran Pengguna

| Peran | Tugas |
|---|---|
| Admin | Atur semua data dan pengguna |
| Guru | Input absensi dan nilai |
| Siswa | Lihat nilai, absensi, jadwal |
| Orang tua | Lihat data anak, status SPP |
| Staf TU | Kelola SPP dan data siswa |
| Petugas Perpus | Kelola buku & peminjaman |
| Guru BK | Catat pelanggaran & poin siswa |
| Calon Siswa | Daftar PPDB online |
| Kepala Sekolah | Lihat laporan |

## 3. Kebutuhan Fungsional

| ID | Modul | Kebutuhan |
|---|---|---|
| FR-01 | Auth | Pengguna login dengan akun |
| FR-02 | Auth | Sistem batasi menu sesuai peran |
| FR-03 | Siswa | Admin tambah/ubah/hapus data siswa |
| FR-04 | Siswa | Cari siswa dengan nama/NIS |
| FR-05 | Guru | Admin kelola data guru |
| FR-06 | Kelas | Admin buat kelas dan isi siswa |
| FR-07 | Jadwal | Admin susun jadwal pelajaran |
| FR-08 | Absensi | Guru catat absensi per kelas |
| FR-09 | Absensi | Sistem rekap absensi per bulan |
| FR-10 | Nilai | Guru input nilai per penilaian |
| FR-11 | Nilai | Sistem hitung rata-rata otomatis |
| FR-12 | Rapor | Sistem cetak rapor siswa |
| FR-13 | Finance | TU buat tagihan SPP |
| FR-14 | Finance | TU catat pembayaran |
| FR-15 | Finance | Sistem tandai tunggakan |
| FR-16 | Portal | Orang tua & siswa lihat data sendiri |
| FR-17 | Laporan | Kepala sekolah lihat dashboard |
| FR-18 | Notifikasi | Sistem kirim info tagihan/nilai |
| FR-19 | Unit | Admin buat halaman unit pendidikan |
| FR-20 | Unit | Admin ubah/nonaktifkan unit |
| FR-21 | Unit | Admin tunjuk Admin Unit per unit |
| FR-22 | Unit | Admin Unit edit halaman unit sendiri |
| FR-23 | Unit | Sistem batasi data unit hanya untuk unit itu |
| FR-24 | Unit | Halaman unit punya profil, logo, kontak |
| FR-25 | Finance | TU kelola jenis biaya (SPP bulanan, uang gedung, seragam, ujian, ekskul) |
| FR-26 | Finance | TU atur nominal biaya per jenjang/kelas |
| FR-27 | Finance | TU buat tagihan massal untuk satu kelas/angkatan |
| FR-28 | Finance | Sistem buat tagihan SPP otomatis tiap bulan |
| FR-29 | Finance | TU catat pembayaran (tunai/transfer) |
| FR-30 | Finance | Sistem dukung pembayaran sebagian/cicilan |
| FR-31 | Finance | Sistem beri nomor kuitansi otomatis |
| FR-32 | Finance | Sistem cetak kuitansi/bukti bayar (PDF) |
| FR-33 | Finance | Sistem hitung sisa tagihan & status (lunas/kurang/nunggak) |
| FR-34 | Finance | TU beri diskon/keringanan dengan catatan |
| FR-35 | Finance | Sistem rekap pemasukan harian |
| FR-36 | Finance | Sistem rekap pemasukan bulanan per jenis biaya |
| FR-37 | Finance | Sistem laporan tunggakan per kelas/unit |
| FR-38 | Finance | Sistem laporan keuangan per unit |
| FR-39 | Finance | TU ekspor laporan ke Excel/PDF |
| FR-40 | Finance | Sistem catat riwayat setiap transaksi (audit) |
| FR-41 | Finance | Ortu/siswa lihat tagihan & riwayat bayar di portal |
| FR-42 | Notifikasi | Sistem kirim pemberitahuan saat tagihan SPP terbit |
| FR-43 | Notifikasi | Isi pesan tagihan: nama siswa, jenis, jumlah, jatuh tempo |
| FR-44 | Notifikasi | Sistem kirim pengingat sebelum jatuh tempo (H-3) |
| FR-45 | Notifikasi | Sistem kirim pengingat saat tunggakan lewat tempo |
| FR-46 | Notifikasi | Sistem kirim konfirmasi saat pembayaran lunas |
| FR-47 | Notifikasi | Isi pesan lunas: jumlah bayar, sisa, nomor kuitansi |
| FR-48 | Notifikasi | Kirim lewat WhatsApp / email / SMS (sesuai setelan) |
| FR-49 | Notifikasi | Admin/TU atur template pesan per unit |
| FR-50 | Notifikasi | Sistem catat status kirim (terkirim/gagal) & bisa kirim ulang |
| FR-51 | Siswa | Sistem wajibkan & validasi kontak ortu (HP/email) saat simpan |
| FR-52 | Siswa | Sistem tolak simpan jika nomor HP kosong/salah format |
| FR-53 | PPDB | Calon siswa daftar online (formulir pendaftaran) |
| FR-54 | PPDB | Admin verifikasi berkas & seleksi calon |
| FR-55 | PPDB | Admin terima/tolak calon, kirim pengumuman |
| FR-56 | PPDB | Calon diterima jadi siswa aktif otomatis |
| FR-57 | Siklus | Admin jalankan kenaikan kelas tiap tahun ajaran |
| FR-58 | Siklus | Admin tandai siswa tinggal kelas |
| FR-59 | Siklus | Admin buka tahun ajaran baru |
| FR-60 | Siklus | Admin proses kelulusan siswa akhir |
| FR-61 | Siklus | Admin catat mutasi (pindah masuk/keluar) dengan surat |
| FR-62 | Siklus | Siswa keluar/lulus jadi status nonaktif/alumni |
| FR-63 | Auth | Pengguna reset password sendiri lewat email/HP |
| FR-64 | Auth | Admin reset password pengguna |
| FR-65 | Auth | Pengguna ganti password sendiri |
| FR-66 | Perpustakaan | Admin kelola data buku (judul, stok) |
| FR-67 | Perpustakaan | Petugas catat peminjaman buku |
| FR-68 | Perpustakaan | Petugas catat pengembalian & denda telat |
| FR-69 | Perpustakaan | Sistem laporan buku dipinjam & telat |
| FR-70 | Kesiswaan | Guru/BK catat pelanggaran & poin siswa |
| FR-71 | Kesiswaan | Sistem rekap poin pelanggaran per siswa |
| FR-72 | Kesiswaan | Ortu lihat catatan pelanggaran anak di portal |
| FR-73 | Kalender | Admin kelola kalender akademik (libur, ujian, acara) |
| FR-74 | Kalender | Admin buat pengumuman untuk unit/kelas |
| FR-75 | Kalender | Pengguna lihat kalender & pengumuman |
| FR-76 | Integrasi | Sistem ekspor data siswa/nilai untuk Dapodik |
| FR-77 | Integrasi | Sistem ekspor rapor ke format standar (PDF/Excel) |
| FR-78 | Absensi | Absensi punya status: hadir, sakit, izin, alpa, terlambat |
| FR-79 | Absensi | Siswa/ortu lihat rekap absensi di portal |
| FR-80 | Audit | Sistem catat semua aksi penting (login, ubah data, hapus) |
| FR-81 | Audit | Admin lihat log aktivitas & filter per pengguna/tanggal |
| FR-82 | Keamanan | Sistem catat & batasi percobaan login gagal |
| FR-83 | E-learning | Guru unggah materi pelajaran (file/link) |
| FR-84 | E-learning | Guru buat tugas online dengan batas waktu |
| FR-85 | E-learning | Siswa lihat materi & unduh |
| FR-86 | E-learning | Siswa kumpul tugas (unggah file/teks) |
| FR-87 | E-learning | Sistem tandai tugas telat |
| FR-88 | E-learning | Guru nilai tugas & beri komentar |
| FR-89 | E-learning | Nilai tugas masuk ke modul Nilai |
| FR-90 | Ujian | Admin buat jadwal ujian per mapel/kelas |
| FR-91 | Ujian | Admin kelola data ruang (nama, kapasitas) |
| FR-92 | Ujian | Admin bagi siswa ke ruang ujian |
| FR-93 | Ujian | Sistem cegah bentrok ruang & waktu |
| FR-94 | Ujian | Sistem buat kartu ujian siswa (nomor & ruang) |
| FR-95 | Ujian | Pengawas lihat daftar peserta per ruang |
| FR-96 | Payment | Siswa/ortu bayar tagihan online di portal |
| FR-97 | Payment | Sistem tampilkan pilihan bayar (VA, e-wallet, kartu) |
| FR-98 | Payment | Sistem buka sesi bayar ke payment gateway |
| FR-99 | Payment | Gateway kirim konfirmasi (callback) saat bayar sukses |
| FR-100 | Payment | Sistem update status tagihan otomatis setelah bayar |
| FR-101 | Payment | Sistem buat kuitansi otomatis dari bayar online |
| FR-102 | Payment | Sistem catat transaksi gateway (id, status, waktu) |
| FR-103 | Payment | Sistem tangani bayar gagal/kadaluarsa & bisa ulang |
| FR-104 | Payment | Sistem rekap pembayaran online vs tunai |

## 4. Kebutuhan Non-Fungsional

| ID | Jenis | Kebutuhan |
|---|---|---|
| NFR-01 | Kinerja | Halaman buka < 3 detik |
| NFR-02 | Kapasitas | Tahan 500 pengguna aktif |
| NFR-03 | Keamanan | Password disimpan terenkripsi |
| NFR-04 | Keamanan | Akses dibatasi per peran |
| NFR-05 | Ketersediaan | Uptime 99% jam kerja |
| NFR-06 | Backup | Data dibackup harian |
| NFR-07 | Kompatibel | Jalan di browser & HP |
| NFR-08 | Bahasa | Antarmuka Bahasa Indonesia |

## 5. Aturan Data

- NIS siswa harus unik.
- Nilai antara 0 sampai 100.
- Satu siswa ada di satu kelas per tahun ajaran.

### Validasi Kontak Orang Tua

- Tiap siswa harus punya minimal satu kontak orang tua.
- Nomor HP wajib diisi dan format benar (contoh: diawali 08 atau 62).
- Email boleh kosong, tapi jika diisi format harus benar.
- Sistem tolak simpan data siswa jika nomor HP kosong/salah format.
- Saat daftar siswa baru, kontak dicek sebelum data tersimpan.
- Jika kanal notifikasi WhatsApp/SMS, nomor HP wajib ada.
- Jika kanal email, email wajib ada.
- TU bisa perbarui kontak kapan saja; perubahan dicatat (audit).

## 6. Asumsi Teknis

- Sistem berbasis web.
- Database relasional.
- Hosting bisa cloud atau server sekolah.


## Addendum v0.31.1
HR-T01–HR-T06 extension requirements and current limitations are specified in HR-TIME-V311.md; original FR-01–104 unchanged. See [HR-TIME-V311.md](HR-TIME-V311.md).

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
