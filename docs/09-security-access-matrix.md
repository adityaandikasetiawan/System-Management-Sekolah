# Security & Access Control Matrix
## Sistem Manajemen Sekolah (SMS)

| Item | Isi |
|---|---|
| Versi | 1.0 |
| Tanggal | 2026-11-09 |
| Status | Draft |

---

## 1. Peran Pengguna

| Peran | Keterangan |
|---|---|
| Admin | Atur seluruh sistem (semua unit) |
| Admin Unit | Atur & edit halaman satu unit sendiri |
| Kepala Sekolah | Lihat laporan |
| Petugas Perpus | Kelola buku & peminjaman |
| Guru BK | Catat pelanggaran & poin |
| Calon Siswa | Daftar PPDB (akses terbatas) |
| Guru | Absensi & nilai kelasnya |
| TU | Data siswa & SPP |
| Siswa | Lihat data sendiri |
| Orang tua | Lihat data anak |

## 2. Matriks Hak Akses

Kode: **C** = Buat, **R** = Lihat, **U** = Ubah, **D** = Hapus, **-** = Tidak bisa.

| Data / Fitur | Admin | Admin Unit | Kepsek | Guru | TU | Siswa | Ortu |
|---|---|---|---|---|---|---|---|
| Halaman Unit | CRUD | RU* | R | R | R | R | R |
| Buat Unit baru | CRUD | - | - | - | - | - | - |
| Tunjuk Admin Unit | CRUD | - | - | - | - | - | - |
| Data Siswa | CRUD | CRUD* | R | R | CRU* | R* | R* |
| Data Guru | CRUD | CRUD* | R | R* | R* | - | - |
| Kelas & Jadwal | CRUD | CRUD* | R | R | R | R* | R* |
| Absensi | R | R* | R | CRU* | R* | R* | R* |
| Nilai | R | R* | R | CRU* | R* | R* | R* |
| Rapor | R | R* | R | R* | R* | R* | R* |
| Jenis Biaya | CRUD | CRUD* | R | - | R* | - | - |
| Tagihan | R | CRU* | R | - | CRU* | R* | R* |
| Pembayaran | R | R* | R | - | CRU* | R* | R* |
| Diskon/Keringanan | R | CRU* | R | - | CU* | - | - |
| Laporan Keuangan | R | R* | R | - | R* | - | - |
| Template Pesan | CRUD | CRU* | - | - | R* | - | - |
| Kirim/Kirim Ulang Notifikasi | R | CRU* | - | - | CRU* | - | - |
| Terima Notifikasi | - | - | - | - | - | R* | R* |
| Laporan/Dashboard | R | R* | R | - | R* | - | - |
| PPDB (kelola calon) | CRUD | CRUD* | R | - | CRU* | - | - |
| Siklus (kenaikan/lulus/mutasi) | CRUD | CRU* | R | - | R* | - | - |
| Tahun Ajaran | CRUD | - | R | - | R | - | - |
| Kalender & Pengumuman | CRUD | CRU* | R | R | R | R* | R* |
| Ekspor Dapodik/Rapor | CRUD | R* | R | - | R* | - | - |
| Log Audit | R | R* | R | - | - | - | - |
| Materi (e-learning) | R | R* | R | CRUD* | - | R* | R* |
| Tugas online | R | R* | R | CRUD* | - | R* | R* |
| Kumpul tugas | R | R* | - | R* | - | CRU* | R* |
| Jadwal Ujian & Ruang | CRUD | CRUD* | R | R* | R* | R* | R* |
| Peserta Ujian | CRUD | CRU* | R | R* | R* | R* | R* |
| Bayar Online (portal) | R | R* | R | - | R* | CRU* | CRU* |
| Transaksi Gateway | R | R* | R | - | R* | R* | R* |
| Pengguna & Peran | CRUD | CRU* | - | - | - | - | - |
| Pengaturan Sistem | CRUD | - | - | - | - | - | - |

> Tanda `*` = hanya dalam unit/data miliknya sendiri. Admin Unit hanya mengurus satu unit. Guru hanya kelasnya. Siswa/ortu hanya dirinya/anaknya.
> Admin Unit TIDAK bisa membuat unit baru atau menunjuk Admin Unit lain. Itu hanya Admin pusat.

### Akses Peran Tambahan (tidak dalam tabel di atas)

| Peran | Akses |
|---|---|
| Petugas Perpus | CRUD Buku & Peminjaman (unit sendiri); R laporan perpus |
| Guru BK | CRU Pelanggaran & poin (unit sendiri); R data siswa terkait |
| Calon Siswa | C & R formulir PPDB miliknya saja; tidak ada akses data sekolah |

> Log Audit: hanya Admin & Kepsek yang bisa LIHAT. Tidak ada yang bisa ubah/hapus log. Log hanya bertambah (append-only) demi integritas audit.

## 3. Aturan Keamanan

| No | Aturan |
|---|---|
| 1 | Semua akses lewat login |
| 2 | Password disimpan sebagai hash |
| 3 | Password minimal 8 karakter |
| 4 | Sesi logout otomatis setelah diam |
| 5 | Semua trafik pakai HTTPS |
| 6 | Data siswa tidak dibagikan ke luar |
| 7 | Hanya Admin ubah peran |
| 8 | Login gagal 5x = akun dikunci sementara |

## 4. Catatan Audit

| Kejadian dicatat | Contoh |
|---|---|
| Login & logout | Siapa, kapan |
| Ubah nilai | Siapa ubah apa |
| Catat pembayaran | Kasir mana, jumlah, kapan |
| Beri diskon | Siapa setujui, berapa, alasan |
| Hapus/ubah tagihan | Siapa ubah apa |
| Ubah peran | Admin mana |

## 5. Perlindungan Data

- Backup harian, disimpan terpisah.
- Data pribadi hanya dilihat yang berhak.
- Akun yang keluar sekolah dinonaktifkan.
