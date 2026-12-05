# Baituljannah — School Management System

Sistem Manajemen Sekolah berbasis web untuk jaringan sekolah Baituljannah. Dibangun dengan FastAPI (backend) dan vanilla JS (frontend), mendukung multi-unit dan 10 peran pengguna.

---

## Struktur Proyek

```
.
├── backend/          # FastAPI application (Python)
│   ├── main.py       # Entry point & core routes
│   ├── *.py          # Feature modules (65 files)
│   └── requirements.txt
├── frontend/         # Static web UI (HTML, CSS, JS)
│   ├── workspace-v09.html   # Main workspace (semua role)
│   ├── portal.html          # Portal publik sekolah
│   ├── cms.html             # CMS unit pendidikan
│   └── unit-live.html       # Halaman unit publik
├── docs/             # Dokumentasi & spesifikasi
│   ├── 02-brd.md     # Business Requirements Document
│   ├── 03-srs.md     # Software Requirements Specification
│   ├── 06-rtm.md     # Requirement Traceability Matrix
│   └── releases/     # Release notes per versi
├── tests/            # Automated test suite (pytest)
├── qa/               # QA artifacts & validation reports
├── audit/            # FR traceability & security audits
├── migration/        # Database migration scripts
└── ops/              # Operational runbooks
```

---

## Teknologi

| Layer | Stack |
|---|---|
| Backend | Python 3.15, FastAPI, SQLite (dev) / PostgreSQL (prod) |
| Frontend | Vanilla JS, HTML5, CSS3 — tanpa framework |
| Auth | Cookie session (HttpOnly, SameSite=Strict) + Bearer token |
| PDF/Excel | ReportLab, openpyxl |

---

## Fitur Utama (104 Functional Requirements)

- **Auth & RBAC** — 10 peran: admin, admin_unit, teacher, tu, principal, parent, student, librarian, counselor, staff
- **Akademik** — kelas, absensi, nilai, rapor PDF, e-learning, ujian, kurikulum
- **Keuangan** — tagihan, pembayaran, cicilan, diskon, laporan, payment gateway sandbox
- **PPDB** — pendaftaran online, verifikasi dokumen, seleksi, enrollment
- **CMS** — halaman unit, media, artikel, portal publik per unit
- **HR** — direktori pegawai, absensi, cuti, dokumen kontrak
- **Perpustakaan** — katalog, peminjaman, pengembalian, denda
- **Kesiswaan** — pelanggaran, poin, konseling, prestasi
- **Notifikasi** — inbox in-app, reminder tagihan, WhatsApp/email (opsional)
- **Audit Trail** — semua operasi tercatat dengan actor, action, timestamp

---

## Cara Menjalankan

### 1. Install dependencies

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Jalankan server

```bash
SMS_COOKIE_SECURE=0 SMS_BOOTSTRAP_KEY="your-secret-key" \
uvicorn main:app --host 0.0.0.0 --port 8000
```

### 3. Setup admin pertama (sekali saja)

```bash
curl -X POST "http://localhost:8000/setup?username=admin&password=YourPassword123!" \
  -H "X-Bootstrap-Key: your-secret-key"
```

### 4. Buka di browser

| Halaman | URL |
|---|---|
| Workspace (login) | http://localhost:8000/site/workspace-v09 |
| Portal publik | http://localhost:8000/site/portal |
| CMS unit | http://localhost:8000/site/cms |

---

## Variabel Environment

| Variabel | Default | Keterangan |
|---|---|---|
| `SMS_DB` | `edusphere.db` | Path database SQLite |
| `SMS_COOKIE_SECURE` | `1` | Set `0` untuk dev HTTP lokal |
| `SMS_BOOTSTRAP_KEY` | _(wajib diset)_ | Key untuk endpoint `/setup` |
| `SMS_TOKEN_SECRET` | _(opsional)_ | HMAC secret untuk session token |
| `SMS_ALLOWED_ORIGINS` | _(kosong)_ | CORS origins yang diizinkan |
| `NOTIFY_SMTP_HOST` | _(opsional)_ | SMTP untuk email recovery |
| `NOTIFY_WA_ENABLED` | `0` | Aktifkan WhatsApp delivery |

---

## Peran Pengguna (Demo)

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | _(diset saat setup)_ |
| Admin Unit | `admin_sd` | `Admin123456!` |
| Guru | `guru_sd` | `Admin123456!` |
| TU | `tu_sd` | `Admin123456!` |
| Kepala Sekolah | `kepala_sd` | `Admin123456!` |
| Siswa | `siswa_ahmad` | `Admin123456!` |
| Orang Tua | `ortu_ahmad` | `Admin123456!` |
| Pustakawan | `pustakawan` | `Admin123456!` |
| Konselor | `konselor` | `Admin123456!` |

---

## Catatan Keamanan

Ini adalah build **development** — tidak untuk produksi langsung. Sebelum deploy ke produksi:

- Migrasi ke PostgreSQL (`backend/postgresql_schema.sql`)
- Deploy di belakang HTTPS reverse proxy
- Set `SMS_COOKIE_SECURE=1`
- Ganti semua password demo
- Nonaktifkan `/setup` setelah admin dibuat (hapus `SMS_BOOTSTRAP_KEY` dari env)

Lihat [`backend/SECURITY.md`](backend/SECURITY.md) untuk checklist lengkap.

---

## Lisensi

Proyek internal Baituljannah School Network. Tidak untuk distribusi umum.
