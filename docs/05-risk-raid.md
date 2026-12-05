# Risk Register & RAID Log
## Sistem Manajemen Sekolah (SMS)

| Item | Isi |
|---|---|
| Versi | 1.0 |
| Tanggal | 2026-11-09 |
| Status | Draft |

---

## 1. Risk Register

Skala: Kemungkinan (K) dan Dampak (D) = Rendah / Sedang / Tinggi.

| ID | Risiko | K | D | Penanganan | Pemilik |
|---|---|---|---|---|---|
| R-01 | Data lama kotor/tidak lengkap | Tinggi | Tinggi | Bersihkan & validasi sebelum migrasi | Analis |
| R-02 | Pengguna menolak sistem baru | Sedang | Tinggi | Pelatihan & pendampingan | PM |
| R-03 | Jadwal proyek molor | Sedang | Sedang | Buffer waktu, pantau mingguan | PM |
| R-04 | Server down saat jam sibuk | Rendah | Tinggi | Backup & monitoring | IT |
| R-05 | Kebocoran data siswa | Rendah | Tinggi | Enkripsi & akses per peran | IT |
| R-06 | Internet sekolah lambat | Sedang | Sedang | Mode ringan & cache | Developer |
| R-07 | Perubahan kebutuhan mendadak | Sedang | Sedang | Proses change request | PM |
| R-08 | Developer kunci keluar | Rendah | Tinggi | Dokumentasi & handover | PM |
| R-09 | Payment gateway down/gangguan | Sedang | Tinggi | Sediakan bayar tunai sebagai cadangan | IT |
| R-10 | Callback bayar palsu/dipalsukan | Rendah | Tinggi | Verifikasi signature tiap callback | Developer |
| R-11 | Uang masuk tapi status tak update | Sedang | Tinggi | Rekonsiliasi harian & log transaksi | TU/IT |
| R-12 | Kunci API gateway bocor | Rendah | Tinggi | Simpan di vault, rotasi berkala | IT |
| R-13 | Biaya transaksi gateway membengkak | Sedang | Sedang | Pantau volume, pilih tarif sesuai | PM |
| R-14 | Kebocoran data via e-learning (file) | Rendah | Sedang | Batasi akses file per kelas/unit | IT |
| R-15 | Bentrok jadwal/ruang ujian | Sedang | Sedang | Validasi otomatis cegah bentrok | Developer |

## 2. RAID Log

### R - Risks (Risiko)
Lihat Risk Register di atas.

### A - Assumptions (Asumsi)

| ID | Asumsi |
|---|---|
| A-01 | Sekolah sediakan data awal |
| A-02 | Ada perangkat untuk pengguna |
| A-03 | Internet cukup stabil |
| A-04 | Anggaran disetujui penuh |

### I - Issues (Masalah Aktif)

| ID | Masalah | Status | Pemilik |
|---|---|---|---|
| I-01 | (contoh) format NIS tidak seragam | Terbuka | Analis |
| I-02 | (contoh) akun orang tua belum ada data kontak | Terbuka | TU |

### D - Dependencies (Ketergantungan)

| ID | Ketergantungan | Catatan |
|---|---|---|
| D-01 | Hosting siap | Sebelum go-live |
| D-02 | Data bersih dari TU | Sebelum migrasi |
| D-03 | Persetujuan sponsor | Tiap milestone |

## 3. Cara Pakai Log Ini

- Tinjau tiap minggu.
- Naikkan risiko tinggi ke sponsor.
- Tutup masalah yang sudah selesai.
