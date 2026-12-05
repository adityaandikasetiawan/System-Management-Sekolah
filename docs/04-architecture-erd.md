# System Architecture & ERD
## Sistem Manajemen Sekolah (SMS)

| Item | Isi |
|---|---|
| Versi | 1.0 |
| Tanggal | 2026-11-09 |
| Status | Draft |

---

## 1. Gambaran Arsitektur

Sistem web dengan tiga lapis: tampilan, logika, data.

```
+-------------------+        +--------------------+        +----------------+
|   Klien (Browser  |  HTTPS |   Server Aplikasi  |  SQL   |   Database     |
|   / HP)           | <----> |   (API + Logika)   | <----> |   (Relasional) |
+-------------------+        +--------------------+        +----------------+
        |                             |                           |
   Portal web                   Auth & peran                 Backup harian
   Portal ortu/siswa            Modul bisnis                 Penyimpanan file
```

## 2. Lapisan Sistem

| Lapisan | Isi | Teknologi (contoh) |
|---|---|---|
| Frontend | Halaman & portal | React / Vue |
| Backend | API, logika, auth | Node/Java/Python |
| Database | Simpan data | PostgreSQL / MySQL |
| Penyimpanan | File & foto | S3 / disk lokal |
| Keamanan | Login, enkripsi | JWT, HTTPS |

## 3. Komponen Utama

- **Auth Service** - login dan peran.
- **Modul Akademik** - kelas, jadwal, nilai, absensi.
- **Modul Keuangan** - SPP dan tagihan.
- **Modul Portal** - akses orang tua & siswa.
- **Modul Laporan** - dashboard & cetak.
- **Modul E-learning** - materi & tugas online.
- **Modul Ujian** - jadwal ujian & ruang.
- **Integrasi Payment Gateway** - bayar online (pihak ketiga).

### Catatan Integrasi Payment Gateway

```
Portal Ortu  ->  Server SMS  ->  Payment Gateway  ->  Bank/E-wallet
                     ^                  |
                     |                  | (callback sukses/gagal)
                     +------------------+
```

- Server SMS buka sesi bayar, lalu alihkan ke halaman gateway.
- Gateway kirim **callback** (webhook) saat status berubah.
- Server verifikasi callback (tanda tangan/signature) sebelum update status.
- Kunci API gateway disimpan aman, bukan di kode.
- Jangan simpan nomor kartu di database SMS (biar gateway yang pegang).

## 4. Entitas Data (ERD)

### Daftar Entitas

| Entitas | Isi utama |
|---|---|
| Siswa | NIS, nama, kelas, orang tua |
| Guru | NIP, nama, mapel |
| Kelas | nama kelas, wali kelas, tahun ajaran |
| MataPelajaran | kode, nama |
| Jadwal | kelas, mapel, guru, hari, jam |
| Absensi | siswa, tanggal, status |
| Nilai | siswa, mapel, jenis, angka |
| OrangTua | nama, kontak, siswa |
| Pengguna | username, password, peran, unit |
| Unit | nama unit, jenjang, profil, logo, kontak, status |
| HalamanUnit | unit, judul, isi konten, terbit |
| JenisBiaya | nama biaya, nominal, jenjang, rutin? |
| Tagihan | siswa, jenis biaya, periode, jumlah, status |
| Pembayaran | tagihan, tanggal, jumlah bayar, cara, kasir |
| Kuitansi | pembayaran, nomor, tanggal cetak |
| Diskon | tagihan, jumlah, alasan, disetujui oleh |
| TemplatePesan | unit, jenis (tagihan/lunas/pengingat), isi template |
| Notifikasi | penerima, tagihan/pembayaran, jenis, kanal, status, waktu kirim |
| CalonSiswa | nama, data diri, berkas, status seleksi |
| TahunAjaran | nama, mulai, selesai, aktif? |
| MutasiSiswa | siswa, jenis (masuk/keluar/lulus), tanggal, surat |
| Buku | judul, pengarang, stok, kode |
| Peminjaman | buku, peminjam, pinjam, kembali, denda |
| Pelanggaran | siswa, jenis, poin, tanggal, pencatat |
| Kalender | unit, tanggal, jenis (libur/ujian/acara), judul |
| Pengumuman | unit/kelas, judul, isi, tanggal |
| LogAudit | pengguna, aksi, objek, waktu, IP |
| Materi | mapel, kelas, guru, judul, file/link |
| Tugas | mapel, kelas, guru, judul, batas waktu |
| PengumpulanTugas | tugas, siswa, file/teks, waktu, nilai |
| JadwalUjian | mapel, kelas, tanggal, jam, ruang |
| Ruang | nama, kapasitas, unit |
| PesertaUjian | jadwal ujian, siswa, ruang, no kursi |
| TransaksiPembayaran | tagihan, gateway_ref, metode, jumlah, status, waktu |

### Hubungan (Relasi)

```
Unit 1 --- N Siswa / Guru / Kelas / Pengguna   [semua data milik satu unit]
Unit 1 --- 1 HalamanUnit                        [tiap unit punya satu halaman]
Unit 1 --- N Pengguna(Admin Unit)               [unit bisa punya admin sendiri]

Pengguna 1 --- 1 (Siswa / Guru / OrangTua)   [akun login]

Kelas 1 --- N Siswa              (satu kelas punya banyak siswa)
Guru  1 --- N Kelas              (wali kelas)
Kelas N --- N MataPelajaran      (lewat Jadwal)
Jadwal: Kelas + MataPelajaran + Guru + waktu

Siswa 1 --- N Absensi            (banyak catatan absensi)
Siswa 1 --- N Nilai              (banyak nilai)
MataPelajaran 1 --- N Nilai

OrangTua 1 --- N Siswa           (satu ortu, bisa banyak anak)

JenisBiaya 1 --- N Tagihan       (satu jenis biaya dipakai banyak tagihan)
Siswa      1 --- N Tagihan       (tagihan per siswa per periode)
Tagihan    1 --- N Pembayaran    (boleh bayar cicil/sebagian)
Pembayaran 1 --- 1 Kuitansi      (tiap bayar ada bukti)
Tagihan    1 --- N Diskon        (keringanan atas tagihan)

Tagihan    1 --- N Notifikasi    (pesan tagih & pengingat)
Pembayaran 1 --- N Notifikasi    (pesan lunas)
Unit       1 --- N TemplatePesan (template per unit)
OrangTua   1 --- N Notifikasi    (penerima pesan)
```

### Diagram ERD (teks)

```
[Unit] 1----1 [HalamanUnit]
   |
   | 1
   | (menaungi semua data di bawah)
   v  N
[OrangTua] 1----N [Siswa] N----1 [Kelas] 1----1 [Guru(wali)]
                     |                 |
                     | 1               | N
                     |                 |
                  N  v              N  v
               [Absensi]          [Jadwal] N----1 [MataPelajaran]
                     |                 ^
                     | 1               | 1
                  N  v              N  |
               [Nilai] N----1 [MataPelajaran]
                     
[Pengguna] 1----1 [Siswa/Guru/OrangTua]

Modul Finance:
[JenisBiaya] 1----N [Tagihan] N----1 [Siswa]
                        |
                        | 1
                     N  v
                 [Pembayaran] 1----1 [Kuitansi]
                        
[Tagihan] 1----N [Diskon]

Notifikasi SPP:
[Unit] 1----N [TemplatePesan]
[Tagihan] 1----N [Notifikasi] N----1 [OrangTua]
[Pembayaran] 1----N [Notifikasi]   (pesan lunas)

Siklus Siswa:
[CalonSiswa] ----(diterima)----> [Siswa]
[TahunAjaran] 1----N [Kelas]
[Siswa] 1----N [MutasiSiswa]       (masuk/keluar/lulus)

Modul lain:
[Buku] 1----N [Peminjaman] N----1 [Siswa/Guru]
[Siswa] 1----N [Pelanggaran] N----1 [Guru BK]
[Unit] 1----N [Kalender]
[Unit] 1----N [Pengumuman]
[Pengguna] 1----N [LogAudit]       (semua aksi penting)

E-learning:
[Guru] 1----N [Materi] N----1 [MataPelajaran]
[Guru] 1----N [Tugas]  N----1 [MataPelajaran]
[Tugas] 1----N [PengumpulanTugas] N----1 [Siswa]
[PengumpulanTugas] ----(nilai)----> [Nilai]

Ujian & Ruang:
[JadwalUjian] N----1 [MataPelajaran]
[JadwalUjian] N----1 [Ruang]
[JadwalUjian] 1----N [PesertaUjian] N----1 [Siswa]

Payment Gateway:
[Tagihan] 1----N [TransaksiPembayaran] ----(sukses)----> [Pembayaran] 1----1 [Kuitansi]
```

## 5. Kolom Penting per Tabel

| Tabel | Kolom kunci |
|---|---|
| siswa | id, nis (unik), nama, kelas_id, ortu_id |
| guru | id, nip (unik), nama |
| kelas | id, nama, wali_id, tahun_ajaran |
| mapel | id, kode (unik), nama |
| jadwal | id, kelas_id, mapel_id, guru_id, hari, jam |
| absensi | id, siswa_id, tanggal, status |
| nilai | id, siswa_id, mapel_id, jenis, angka |
| orangtua | id, nama, kontak |
| pengguna | id, username (unik), password_hash, peran, unit_id |
| unit | id, nama, jenjang, alamat, kontak, logo_url, status |
| halaman_unit | id, unit_id, judul, konten, terbit, diperbarui |
| jenis_biaya | id, nama, nominal, jenjang, rutin (bulanan/sekali), unit_id |
| tagihan | id, siswa_id, jenis_biaya_id, periode, jumlah, sisa, status, unit_id |
| pembayaran | id, tagihan_id, tanggal, jumlah, cara_bayar, kasir_id |
| kuitansi | id, pembayaran_id, nomor (unik), tanggal_cetak |
| diskon | id, tagihan_id, jumlah, alasan, disetujui_id |
| template_pesan | id, unit_id, jenis, isi, aktif |
| notifikasi | id, penerima_id, tagihan_id, pembayaran_id, jenis, kanal, status, waktu_kirim, unit_id |
| calon_siswa | id, nama, data_diri, berkas_url, status (daftar/verif/diterima/ditolak), unit_id |
| tahun_ajaran | id, nama, tanggal_mulai, tanggal_selesai, aktif |
| mutasi_siswa | id, siswa_id, jenis (masuk/keluar/lulus), tanggal, no_surat, keterangan |
| buku | id, kode (unik), judul, pengarang, stok, unit_id |
| peminjaman | id, buku_id, peminjam_id, tgl_pinjam, tgl_kembali, denda |
| pelanggaran | id, siswa_id, jenis, poin, tanggal, pencatat_id |
| kalender | id, unit_id, tanggal, jenis (libur/ujian/acara), judul |
| pengumuman | id, unit_id, kelas_id, judul, isi, tanggal |
| log_audit | id, pengguna_id, aksi, objek, waktu, ip_address |
| materi | id, mapel_id, kelas_id, guru_id, judul, file_url, unit_id |
| tugas | id, mapel_id, kelas_id, guru_id, judul, batas_waktu, unit_id |
| pengumpulan_tugas | id, tugas_id, siswa_id, file_url, teks, waktu_kumpul, nilai, komentar |
| jadwal_ujian | id, mapel_id, kelas_id, tanggal, jam_mulai, jam_selesai, ruang_id, unit_id |
| ruang | id, nama, kapasitas, unit_id |
| peserta_ujian | id, jadwal_ujian_id, siswa_id, ruang_id, no_kursi |
| transaksi_pembayaran | id, tagihan_id, gateway_ref (unik), metode, jumlah, status, waktu |

> Catatan: hampir semua tabel inti (siswa, guru, kelas, dll) menambah kolom `unit_id`. Ini kunci pemisah data antar unit.

## 6. Catatan Keamanan Arsitektur

- Semua trafik lewat HTTPS.
- Password disimpan sebagai hash.
- Backup database tiap hari.
- Akses database hanya dari server aplikasi.
