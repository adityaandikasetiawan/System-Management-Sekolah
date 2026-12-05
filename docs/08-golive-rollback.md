# Go-Live Checklist & Rollback Plan
## Sistem Manajemen Sekolah (SMS)

| Item | Isi |
|---|---|
| Versi | 1.0 |
| Tanggal | 2026-11-09 |
| Status | Draft |

---

## 1. Sebelum Go-Live (H-7 sampai H-1)

| No | Cek | Pemilik | Selesai? |
|---|---|---|---|
| 1 | UAT sudah diterima | PM | ☐ |
| 2 | Data lama sudah dipindah & dicek | Analis | ☐ |
| 3 | Backup data lama dibuat | IT | ☐ |
| 4 | Server produksi siap | IT | ☐ |
| 5 | HTTPS & domain aktif | IT | ☐ |
| 6 | Akun semua pengguna dibuat | Admin | ☐ |
| 7 | Hak akses per peran dicek | IT | ☐ |
| 8 | Pelatihan pengguna selesai | PM | ☐ |
| 9 | Panduan pakai dibagikan | PM | ☐ |
| 10 | Rencana rollback disetujui | Sponsor | ☐ |

## 2. Hari Go-Live (H)

| No | Langkah | Pemilik | Selesai? |
|---|---|---|---|
| 1 | Backup terakhir dibuat | IT | ☐ |
| 2 | Deploy versi final | Developer | ☐ |
| 3 | Smoke test (login, data, nilai) | QA | ☐ |
| 4 | Cek backup otomatis jalan | IT | ☐ |
| 5 | Umumkan sistem aktif | PM | ☐ |
| 6 | Tim siaga (standby) | Semua | ☐ |

## 3. Setelah Go-Live (H+1 sampai H+7)

| No | Cek | Pemilik |
|---|---|---|
| 1 | Pantau error & kecepatan | IT |
| 2 | Bantu pengguna yang bingung | Support |
| 3 | Catat masalah baru | PM |
| 4 | Cek backup harian sukses | IT |

## 4. Kriteria Go / No-Go

**Go** kalau semua benar:
- UAT diterima.
- Data pindah dengan benar.
- Backup ada.
- Rollback siap.

**No-Go** kalau ada satu:
- Masalah berat belum beres.
- Data tidak lengkap.
- Backup gagal.

## 5. Rencana Rollback (Jika Gagal)

Pakai rollback bila sistem baru error berat dan tak bisa dipakai.

| Langkah | Aksi | Pemilik |
|---|---|---|
| 1 | Hentikan sistem baru | IT |
| 2 | Kabari semua pengguna | PM |
| 3 | Pulihkan data dari backup | IT |
| 4 | Aktifkan cara lama sementara | Admin |
| 5 | Cek data lama utuh | Analis |
| 6 | Catat sebab gagal | PM |

**Waktu balik (target): di bawah 2 jam.**

> Peringatan: pulihkan data dari backup bisa menimpa data baru. Pastikan backup benar sebelum jalan. Langkah ini sulit dibatalkan.

## 6. Kontak Darurat

| Peran | Nama | Nomor |
|---|---|---|
| PM | | |
| IT Lead | | |
| Sponsor | | |
