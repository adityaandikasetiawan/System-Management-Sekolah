# Requirement Traceability Matrix (RTM)
## Sistem Manajemen Sekolah (SMS)

| Item | Isi |
|---|---|
| Versi | 1.0 |
| Tanggal | 2026-11-09 |
| Status | Draft |

---

## 1. Tujuan

Tabel ini menghubungkan kebutuhan bisnis sampai ke tes. Supaya tidak ada kebutuhan yang lupa dibuat atau lupa diuji.

Alur: **BRD -> SRS -> Desain -> Tes -> Status**

## 2. Matriks Penelusuran

| BR (Bisnis) | FR (Fungsi) | Modul/Desain | Test Case | Status |
|---|---|---|---|---|
| BR-01 Data siswa satu tempat | FR-03, FR-04 | Modul Siswa | TC-03, TC-04 | Belum diuji |
| BR-02 Absensi harian cepat | FR-08, FR-09 | Modul Absensi | TC-08, TC-09 | Belum diuji |
| BR-03 Nilai otomatis | FR-10, FR-11, FR-12 | Modul Nilai/Rapor | TC-10, TC-11, TC-12 | Belum diuji |
| BR-04 Ortu lihat data anak | FR-16 | Modul Portal | TC-16 | Belum diuji |
| BR-05 Pantau SPP | FR-13, FR-14, FR-15 | Modul Finance | TC-13, TC-14, TC-15 | Belum diuji |
| BR-11 Kelola jenis biaya | FR-25, FR-26 | Modul Finance | TC-25, TC-26 | Belum diuji |
| BR-12 Tagihan massal & per siswa | FR-27, FR-28 | Modul Finance | TC-27, TC-28 | Belum diuji |
| BR-13 Pembayaran & kuitansi | FR-29, FR-31, FR-32 | Modul Finance | TC-29, TC-31, TC-32 | Belum diuji |
| BR-14 Bayar cicil/sebagian | FR-30, FR-33 | Modul Finance | TC-30, TC-33 | Belum diuji |
| BR-15 Rekap keuangan | FR-35, FR-36 | Modul Finance | TC-35, TC-36 | Belum diuji |
| BR-16 Laporan tunggakan & pemasukan | FR-37, FR-38, FR-39 | Modul Finance | TC-37, TC-38, TC-39 | Belum diuji |
| BR-17 Notif saat tagihan terbit | FR-42, FR-43, FR-48 | Modul Notifikasi | TC-42, TC-43 | Belum diuji |
| BR-18 Pengingat sebelum tempo | FR-44, FR-45 | Modul Notifikasi | TC-44, TC-45 | Belum diuji |
| BR-19 Konfirmasi saat lunas | FR-46, FR-47, FR-50 | Modul Notifikasi | TC-46, TC-47, TC-50 | Belum diuji |
| BR-20 PPDB online | FR-53, FR-54, FR-55, FR-56 | Modul PPDB | TC-53, TC-54, TC-55 | Belum diuji |
| BR-21 Kenaikan kelas & tahun ajaran | FR-57, FR-58, FR-59 | Modul Siklus | TC-57, TC-59 | Belum diuji |
| BR-22 Kelulusan & mutasi | FR-60, FR-61, FR-62 | Modul Siklus | TC-60, TC-61 | Belum diuji |
| BR-23 Reset password mandiri | FR-63, FR-64, FR-65 | Modul Auth | TC-63, TC-64 | Belum diuji |
| BR-24 Perpustakaan | FR-66, FR-67, FR-68, FR-69 | Modul Perpus | TC-67, TC-68 | Belum diuji |
| BR-25 Kesiswaan pelanggaran | FR-70, FR-71, FR-72 | Modul Kesiswaan | TC-70, TC-72 | Belum diuji |
| BR-26 Kalender & pengumuman | FR-73, FR-74, FR-75 | Modul Kalender | TC-73, TC-74 | Belum diuji |
| BR-27 Ekspor Dapodik & rapor | FR-76, FR-77 | Modul Integrasi | TC-76, TC-77 | Belum diuji |
| BR-28 Audit log sistem | FR-80, FR-81, FR-82 | Modul Audit | TC-80, TC-81 | Belum diuji |
| BR-29 Absensi lengkap | FR-78, FR-79 | Modul Absensi | TC-78, TC-79 | Belum diuji |
| BR-30 E-learning | FR-83 s/d FR-89 | Modul E-learning | TC-83, TC-86, TC-88 | Belum diuji |
| BR-31 Jadwal ujian & ruang | FR-90 s/d FR-95 | Modul Ujian | TC-90, TC-92, TC-93 | Belum diuji |
| BR-32 Payment gateway | FR-96 s/d FR-104 | Integrasi Payment | TC-96, TC-99, TC-100, TC-103 | Belum diuji |
| BR-06 Buat jadwal | FR-06, FR-07 | Modul Jadwal | TC-06, TC-07 | Belum diuji |
| BR-07 Laporan kepsek | FR-17 | Modul Laporan | TC-17 | Belum diuji |
| BR-08 Hak akses per peran | FR-01, FR-02 | Modul Auth | TC-01, TC-02 | Belum diuji |
| BR-09 Halaman per unit | FR-19, FR-20, FR-21, FR-24 | Modul Unit | TC-19, TC-20, TC-21 | Belum diuji |
| BR-10 Unit edit mandiri | FR-22, FR-23 | Modul Unit | TC-22, TC-23 | Belum diuji |

## 3. Status Kolom

| Status | Arti |
|---|---|
| Belum diuji | Tes belum jalan |
| Lulus | Tes sukses |
| Gagal | Tes gagal, perlu perbaikan |
| Tidak berlaku | Kebutuhan dibatalkan |

## 4. Cara Pakai

- Tiap kebutuhan baru harus masuk tabel ini.
- Isi status saat UAT jalan.
- Kebutuhan tanpa test case = risiko, harus dilengkapi.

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
