# UAT Sign-Off
## Sistem Manajemen Sekolah (SMS)

| Item | Isi |
|---|---|
| Versi | 1.0 |
| Tanggal | 2026-11-09 |
| Status | Draft |

---

## 1. Tujuan UAT

User Acceptance Test. Pengguna asli mencoba sistem. Lalu setuju atau tidak.

## 2. Peserta UAT

| Peran | Nama | Tugas uji |
|---|---|---|
| Admin | | Kelola data & pengguna |
| Guru | | Absensi & nilai |
| TU | | SPP |
| Orang tua | | Portal |
| Kepala Sekolah | | Laporan |

## 3. Daftar Skenario Uji

| TC | Skenario | Langkah | Hasil Diharapkan | Lulus? |
|---|---|---|---|---|
| TC-01 | Login | Masuk dengan akun benar | Berhasil masuk | ☐ |
| TC-02 | Batas peran | Guru buka menu admin | Ditolak | ☐ |
| TC-03 | Tambah siswa | Isi data, simpan | Data tersimpan | ☐ |
| TC-04 | Cari siswa | Ketik NIS | Siswa muncul | ☐ |
| TC-06 | Buat jadwal | Susun jadwal kelas | Jadwal tersimpan | ☐ |
| TC-08 | Absensi | Guru catat absensi | Absensi tersimpan | ☐ |
| TC-09 | Rekap absensi | Buka rekap bulan | Angka benar | ☐ |
| TC-10 | Input nilai | Guru isi nilai | Nilai tersimpan | ☐ |
| TC-11 | Rata-rata | Lihat rata-rata | Hitung benar | ☐ |
| TC-12 | Cetak rapor | Cetak rapor siswa | PDF keluar | ☐ |
| TC-13 | Buat SPP | TU buat tagihan | Tagihan muncul | ☐ |
| TC-14 | Bayar SPP | Catat bayar | Status lunas | ☐ |
| TC-15 | Tunggakan | Lihat siswa nunggak | Daftar benar | ☐ |
| TC-25 | Jenis biaya | TU buat jenis biaya baru | Tersimpan | ☐ |
| TC-26 | Nominal biaya | Atur nominal per jenjang | Tersimpan | ☐ |
| TC-27 | Tagihan massal | Buat tagihan satu kelas | Semua siswa dapat tagihan | ☐ |
| TC-28 | Tagihan otomatis | Jalankan tagihan bulanan | Tagihan bulan ini terbit | ☐ |
| TC-29 | Catat bayar | TU input pembayaran | Saldo tagihan turun | ☐ |
| TC-30 | Bayar cicil | Bayar sebagian | Status kurang, sisa benar | ☐ |
| TC-31 | Nomor kuitansi | Catat bayar | Nomor kuitansi otomatis | ☐ |
| TC-32 | Cetak kuitansi | Cetak bukti bayar | PDF keluar | ☐ |
| TC-33 | Status tagihan | Lihat tagihan | Lunas/kurang/nunggak benar | ☐ |
| TC-35 | Rekap harian | Buka rekap hari ini | Total pemasukan benar | ☐ |
| TC-36 | Rekap bulanan | Buka rekap bulan | Total per jenis biaya benar | ☐ |
| TC-37 | Laporan tunggakan | Buka laporan nunggak | Daftar & total benar | ☐ |
| TC-38 | Laporan per unit | Buka laporan unit | Angka per unit benar | ☐ |
| TC-39 | Ekspor laporan | Ekspor ke Excel | File terunduh | ☐ |
| TC-42 | Notif tagihan | TU terbitkan tagihan | Ortu terima pesan tagih | ☐ |
| TC-43 | Isi pesan tagih | Buka pesan | Ada nama, jumlah, jatuh tempo | ☐ |
| TC-44 | Pengingat H-3 | Jalankan pengingat | Ortu nunggak terima pesan | ☐ |
| TC-45 | Pengingat tunggakan | Lewat jatuh tempo | Ortu terima pengingat | ☐ |
| TC-46 | Notif lunas | Catat bayar lunas | Ortu terima konfirmasi | ☐ |
| TC-47 | Isi pesan lunas | Buka pesan lunas | Ada jumlah, sisa, no kuitansi | ☐ |
| TC-50 | Kirim ulang | Pesan gagal, kirim ulang | Status jadi terkirim | ☐ |
| TC-51 | Validasi kontak | Simpan siswa tanpa no HP | Ditolak, minta isi HP | ☐ |
| TC-52 | Format HP salah | Isi HP huruf/kosong | Ditolak, pesan error | ☐ |
| TC-53 | Daftar PPDB | Calon isi formulir online | Pendaftaran tersimpan | ☐ |
| TC-54 | Verifikasi berkas | Admin cek berkas calon | Status berubah | ☐ |
| TC-55 | Pengumuman PPDB | Admin terima/tolak calon | Calon dapat pengumuman | ☐ |
| TC-57 | Kenaikan kelas | Admin jalankan kenaikan | Siswa pindah kelas | ☐ |
| TC-59 | Tahun ajaran baru | Admin buka tahun ajaran | Tahun aktif berubah | ☐ |
| TC-60 | Kelulusan | Admin proses lulus | Siswa jadi alumni | ☐ |
| TC-61 | Mutasi keluar | Admin catat pindah keluar | Status nonaktif + surat | ☐ |
| TC-63 | Reset mandiri | Lupa password, minta reset | Terima tautan/kode reset | ☐ |
| TC-64 | Admin reset | Admin reset password user | Password baru berlaku | ☐ |
| TC-67 | Pinjam buku | Petugas catat pinjam | Stok turun | ☐ |
| TC-68 | Kembali buku | Catat kembali telat | Denda terhitung | ☐ |
| TC-70 | Catat pelanggaran | BK input pelanggaran | Poin bertambah | ☐ |
| TC-72 | Portal pelanggaran | Ortu lihat catatan anak | Data tampil | ☐ |
| TC-73 | Kalender | Admin buat hari libur | Tampil di kalender | ☐ |
| TC-74 | Pengumuman | Admin buat pengumuman | Pengguna lihat | ☐ |
| TC-76 | Ekspor Dapodik | Ekspor data siswa | File sesuai format | ☐ |
| TC-77 | Ekspor rapor | Ekspor rapor | PDF/Excel keluar | ☐ |
| TC-78 | Status absensi | Pilih sakit/izin/alpa | Status tersimpan | ☐ |
| TC-79 | Rekap portal | Ortu lihat rekap absensi | Angka benar | ☐ |
| TC-80 | Audit log | Lakukan ubah data | Aksi tercatat di log | ☐ |
| TC-81 | Lihat log | Admin buka & filter log | Daftar benar | ☐ |
| TC-82 | Login gagal | Salah password 5x | Akun dikunci sementara | ☐ |
| TC-83 | Unggah materi | Guru unggah file materi | Materi tampil ke siswa | ☐ |
| TC-86 | Kumpul tugas | Siswa unggah tugas | Tersimpan, tercatat waktu | ☐ |
| TC-87 | Tugas telat | Kumpul lewat batas | Ditandai telat | ☐ |
| TC-88 | Nilai tugas | Guru nilai tugas | Nilai masuk modul Nilai | ☐ |
| TC-90 | Jadwal ujian | Admin buat jadwal ujian | Jadwal tersimpan | ☐ |
| TC-92 | Bagi ruang | Admin bagi siswa ke ruang | Peserta terisi | ☐ |
| TC-93 | Cegah bentrok | Dua ujian ruang & jam sama | Ditolak | ☐ |
| TC-94 | Kartu ujian | Cetak kartu ujian | Ada nomor & ruang | ☐ |
| TC-96 | Bayar online | Ortu bayar di portal | Masuk halaman gateway | ☐ |
| TC-99 | Callback sukses | Gateway kirim sukses | Status tagihan lunas | ☐ |
| TC-100 | Update otomatis | Setelah bayar online | Sisa tagihan turun | ☐ |
| TC-101 | Kuitansi online | Bayar online sukses | Kuitansi otomatis terbit | ☐ |
| TC-103 | Bayar gagal | Gateway gagal/kadaluarsa | Status tetap, bisa ulang | ☐ |
| TC-104 | Rekap metode | Buka rekap bayar | Online vs tunai terpisah | ☐ |
| TC-16 | Portal ortu | Ortu lihat nilai anak | Data tampil | ☐ |
| TC-17 | Dashboard | Kepsek buka laporan | Angka tampil | ☐ |
| TC-19 | Buat unit | Admin buat halaman unit baru | Unit & halaman dibuat | ☐ |
| TC-20 | Ubah unit | Admin ubah/nonaktifkan unit | Perubahan tersimpan | ☐ |
| TC-21 | Tunjuk admin unit | Admin tunjuk Admin Unit | Akun unit bisa login | ☐ |
| TC-22 | Edit mandiri | Admin Unit edit halaman sendiri | Tersimpan | ☐ |
| TC-23 | Batas unit | Admin Unit buka data unit lain | Ditolak | ☐ |

## 4. Catatan Masalah

| No | Masalah ditemukan | Berat/Ringan | Status |
|---|---|---|---|
| | | | |

## 5. Keputusan UAT

Pilih satu:

- [ ] **Diterima** - semua skenario lulus.
- [ ] **Diterima bersyarat** - lulus, ada catatan kecil.
- [ ] **Ditolak** - ada masalah berat, perlu perbaikan.

## 6. Tanda Tangan

| Peran | Nama | Tanda Tangan | Tanggal |
|---|---|---|---|
| Perwakilan Pengguna | | | |
| Project Manager | | | |
| Sponsor | | | |
