# EduSphere SMS v0.9

New responsive integrated workspace: `/site/workspace-v09.html`. Existing `/site/portal.html` and `/site/unit-live.html` remain available. See `docs/V09-RELEASE-NOTES.md` for implementation, tests, and limitations.

# EduSphere SMS v0.8

See `docs/V08-RELEASE-NOTES.md` for implemented changes, tests, deployment notes and outstanding work.

**Not production-ready; 104 FR not complete.**

# EduSphere SMS v0.5 — Foundation + FR Tracker

**Status: DEVELOPMENT / NOT PRODUCTION READY.** Ini peningkatan nyata dari v0.4, **bukan** implementasi lengkap FR-01–FR-104. Lihat `docs/FR-IMPLEMENTATION-TRACKER.csv` untuk status 104 kebutuhan tanpa klaim berlebihan.

## Isi
- `portal.html` — website publik demo dari v0.4; masih menggunakan konten contoh.
- `index.html` — dashboard demo dari v0.4.
- `workspace.html` — workspace baru yang benar-benar login dan mengambil data dari backend API, serta menampilkan menu sesuai role.
- `backend/main.py` — FastAPI; API dasar akademik/keuangan/PPDB, pembatasan unit, CMS unit publik, penyimpanan fondasi modul, audit, persistent account lockout.
- `docs/` — 11 dokumen asli, tracker 104 FR, catatan keamanan dan backlog.

## Menjalankan lokal
```bash
cd backend
python -m pip install -r requirements.txt
export SMS_DB=edusphere.db
export SMS_BOOTSTRAP_KEY='GANTI_DENGAN_SECRET_PANJANG_ACAK'
export SMS_ALLOWED_ORIGINS='http://localhost:5500'
uvicorn main:app --reload
```
Di terminal lain, dari root proyek: `python -m http.server 5500`. Buka `http://localhost:5500/workspace.html`. Inisialisasi admin sekali melalui `POST /setup?username=admin&password=PASSWORD_KUAT` dengan header `X-Bootstrap-Key` yang sesuai. **Jangan mengaktifkan bootstrap di internet publik.** Dokumentasi API: `http://localhost:8000/docs`.

## Batasan yang penting
SQLite dipakai hanya untuk development. `module_records` adalah fondasi data generik, bukan pengganti model relasional dan alur bisnis per FR. Tidak ada payment gateway aktif, backup teruji, WhatsApp, file upload aman, atau proses UAT lengkap. Frontend workspace memakai token **di memori** (hilang saat refresh); belum ada cookie session HttpOnly atau MFA. Website publik masih demo dan belum mengambil CMS unit melalui API. Backend belum dilengkapi pengujian keamanan menyeluruh, deployment TLS, monitoring, dan pengujian performa. **Jangan masukkan data pribadi siswa sungguhan.**

## v0.6 update
- Live unit portal: `unit-live.html?unit=<slug>` (uses API at `http://localhost:8000` by default; optional `api=` query parameter for local testing only).
- Public published-only CMS endpoints, status change API, and tighter module access rules.
- Automated test: `pip install pytest httpx` then `pytest -q tests`.
- See `docs/V06-RELEASE-NOTES.md` for exact scope and remaining risks.

## v0.7 identity update
See `docs/V07-RELEASE-NOTES.md`. New endpoints: `GET/POST /admin/users`, `POST /auth/change-password`, `POST /auth/logout-all`. This is a development release, **not production ready**.

## Latest release
See [RELEASE-V245.md](RELEASE-V245.md) for Academic Structure v0.24.5 implementation, test evidence and limitations.

See RELEASE-V246.md for master directory, pagination and CSV import/export.

See RELEASE-V247.md for teaching assignment and timetable integration.

## v0.24.8
See `RELEASE-V248.md` and `audit/AUDIT-V248.md` for academic lifecycle, integration, test evidence and open UAT gates.
