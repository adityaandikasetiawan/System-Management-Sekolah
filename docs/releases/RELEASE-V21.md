# Baituljannah v0.21 — Feature-first continuation

## Keputusan cakupan
Migrasi offline tidak menjadi penghambat pengerjaan fitur; alat migrasi sebelumnya tetap disimpan. Ini **tidak** berarti runtime PostgreSQL atau deployment produksi sudah selesai.

## Implementasi terverifikasi dalam versi ini
- `GET /api/v1/students/search?q=...`: pencarian siswa berdasarkan nama atau NIS, berbasis cakupan role, unit, kelas guru, dan relasi orang tua; membatasi 100 hasil; membatasi panjang query; menyembunyikan nomor telepon untuk role non-administratif.
- Test baru `tests/test_student_search_v21.py`: akses anonim ditolak, isolasi antarunit, validasi query.
- Regression suite: 18 tests passed pada lingkungan pengembangan ini.

## Pekerjaan belum selesai / tidak boleh diklaim production ready
- 104 FR belum seluruhnya diimplementasikan dan diuji end-to-end; FR-04 baru punya API dan pengujian backend, belum UI pencarian khusus.
- Payment gateway, notifikasi pihak ketiga, laporan PDF, UI semua workflow, audit otorisasi menyeluruh, backup/restore, dan deployment belum tervalidasi.
- PostgreSQL runtime belum aktif; migrasi offline sengaja ditunda sesuai prioritas pengguna.

## Prinsip penerimaan fitur
Setiap FR baru boleh ditandai selesai setelah backend, frontend responsif, RBAC, pengujian positif-negatif, dan UAT lulus.
