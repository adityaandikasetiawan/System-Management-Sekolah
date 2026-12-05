# Baituljannah v0.24.15-dev — consolidated academic development
Date: 2026-11-30. Development candidate; NO-GO for production.

Baseline: complete v0.24.10 ZIP. The earlier v0.24.11 backend was not available in mounted files, so the report feature was reconstructed. No claim of exact source continuity for that unarchived work.

## Implemented
- Reports: configurable four-category weights summing to 100, explicit historical mapping preserving source grades, automatic mapping of canonical new linked grades, completeness checks, per-student semester snapshots, revision numbers, draft/submitted/approved/published workflow, PDF download. Principal approves; admin/admin_unit submit and publish. Student/parent can read only published reports for authorized students. Admin maps unlinked legacy values. No fabricated historical mappings.
- Replacement: `backend/replacement_worker.py` calls a local application service to apply pending effective-date replacements. Rechecks scheduling administrator's current role, unit, active state, assignment state, candidate teacher, workload and conflicts. Idempotent after success, logs blocked results. No publicly exposed job endpoint.
- Timetable: `GET /api/v1/academic/calendar?start=YYYY-MM-DD&days=7` projects dated sessions, excludes cancelled/original moved occurrences, includes replacement date, start minute and room ID. Rescheduling can select a new time and room; duration preserved. New weekly slots and replacements check future dated exceptions. New workspace forms use live API.
- Student legacy update: synchronizes current membership for changed class/status if an active year is configured and validates class, records transitions; preserves historical data.
- Directory: XLSX template/import/export, one worksheet, no formula/external link/macro imports, 100 data-row limit, CSV validator reuse, transaction rollback. Database-backed per-user import rate limit (20 requests per rolling minute), newly imported teachers must change initial password before normal API access. Existing accounts unchanged. Password change revokes sessions. Browser UI form provided.
- Automated tests: 27 passed in 42.05s, including existing anonymous route checks, RBAC, object guards, report workflow, calendar, worker, XLSX and password rotation. See audit/TEST-RESULT-V2415-DEV.txt.

## Run locally (development only)
Use a new or backed-up SQLite database with synthetic test data. From repository root:
```
python -m pip install -r backend/requirements.txt
python -m pip install pytest httpx
python -m pytest -q tests
cd backend
export SMS_DB=/absolute/path/to/dev.sqlite
export SMS_COOKIE_SECURE=0
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```
Use `http://127.0.0.1:8000/site/workspace-v09.html`. Do not serve the repository root with a generic HTTP file server. Existing bootstrap procedure is local-development only; secure it with a random `SMS_BOOTSTRAP_KEY` and never use real student data until release gates pass. For TLS production, secure cookies must remain enabled.

## Worker deployment
Run `python replacement_worker.py` from backend with the exact same absolute `SMS_DB` as the API. Configure a supervised cron/systemd job every minute if automatic execution is required; the package does not install it. Use the configured service account and log/alert on nonzero exits. Example (replace paths):
```
* * * * * cd /opt/baituljannah/backend && SMS_DB=/srv/baituljannah/dev.sqlite /opt/baituljannah/.venv/bin/python replacement_worker.py
```
Blocked replacements are retained for review. Tests simulate due date, not a deployed scheduler.

## Release gate
v0.24.16 full RBAC/security audit incomplete; v0.24.17 browser and UAT incomplete; v0.24.18 final academic release not approved; v0.25 finance development not started in this candidate because academic release gate is still locked. Existing finance functions retained. See audit/AUDIT-V2415-DEV.md. Offline migration execution deferred.
