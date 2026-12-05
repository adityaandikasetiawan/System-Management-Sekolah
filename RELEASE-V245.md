# Baituljannah v0.24.5 — Academic structure and placement

Baseline: `baituljannah-v0244-account-lifecycle.zip`. This release retains prior modules and the existing SQLite runtime. Offline data migration execution remains deferred. Finance v0.25 is not started.

## Implemented code
- `backend/academic_structure.py`: teacher placement history, transfer, curricula, categories, weekly class allocations, transaction and scope controls; additive schema with three tables and placement index/trigger.
- `backend/main.py`: registers APIs, rejects teacher creation with a nonexistent unit, updates API version, restricts public static assets to an explicit allowlist.
- `workspace-v09.js`: new integrated Kurikulum & Penempatan screen for placement lookup, authorized transfer, curriculum create/edit/activation, allocation create/edit/delete.
- `workspace-v09.html`, `workspace-v09.css`: external stylesheet compatible with the existing CSP, small-screen sizing safeguards. `unit-live.html` links to the integrated workspace rather than the legacy workspace.
- `tests/test_academic_structure.py`: two new automated tests covering API flows, negative cases, legacy schema upgrade and browser-cookie/CSRF integration; identity test fixtures now create real units before creating teacher accounts.
- `tests/browser_academic_structure.py`: real-browser workflow smoke test, not passed in this environment; Chromium blocked localhost navigation by administrator policy.

## API (prefix `/api/v1/academic`)
| Method | Path | Authority |
|---|---|---|
| GET | /teachers/{user_id}/placements | Admin Pusat all; Admin Unit, principal, TU own historical unit; teacher own history in current unit |
| POST | /teachers/{user_id}/transfer | Admin Pusat only |
| GET | /curricula | Academic readers, scoped by unit |
| POST | /curricula | Admin Pusat/Admin Unit |
| PUT | /curricula/{curriculum_id} | Admin Pusat/Admin Unit |
| GET | /allocations | Academic readers, scoped by unit |
| POST | /allocations | Admin Pusat/Admin Unit |
| PUT | /allocations/{allocation_id} | Admin Pusat/Admin Unit |
| DELETE | /allocations/{allocation_id} | Admin Pusat/Admin Unit |

## Design decisions
- Transfers take effect immediately, not via scheduling or backdated requests. Old unit placement is closed; new placement opened atomically. Old login sessions and operational class assignments are revoked. Student academic data is not deleted. Existing legacy accounts' original start date cannot be inferred, so baseline timestamp is explicitly marked unknown; an invalid old unit requires repair before transfer.
- Category is attached to a subject allocation in a particular curriculum, class and semester, allowing different categories in different contexts.
- Year format YYYY/YYYY with consecutive years. Class year must match curriculum year. Existing `academic_years` consolidation and semester-based grades remain separate AKD-007 work.
- Workload limit is a configurable curriculum-level weekly class period cap (default 60, configurable 1–100), not a legal teaching-hour limit. Actual teacher workload calculation and timetable conflicts await MST-007/MST-008.
- One curriculum per class/semester with allocations; duplicate allocations and exceeding caps are rejected. Lowering a cap below existing totals is rejected. Deactivation preserves data and blocks creation/modification of allocations referencing inactive curriculum/subject.
- Allocation deletion is permitted for this master-data phase; downstream schedule/grade references are not yet implemented. Guard dependent allocations when adding MST-007/008.

## Verification
- `python -m pytest -q`: **23 passed in 32.19s** (actual full suite after application changes).
- `node --check workspace-v09.js`: passed.
- Browser: blocked by environment, error `net::ERR_BLOCKED_BY_ADMINISTRATOR` for localhost. No actual rendered desktop/tablet/mobile sign-off.
- See `audit/AUDIT-V245.md` and `audit/TEST-RESULT-V245.txt`.

## Run locally
```sh
cd backend
python -m pip install -r requirements.txt
# set SMS_DB, SMS_BOOTSTRAP_KEY and production configuration as documented
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000/site/workspace-v09.html`. For local HTTP development only, set `SMS_COOKIE_SECURE=0`; production uses HTTPS and secure cookies. An initialized unit, class and teacher/subject records are required.

Run regression at project root: `python -m pytest -q`. To run the browser smoke test on an allowed environment, install Playwright (`python -m pip install playwright`, `python -m playwright install chromium`) and run `python tests/browser_academic_structure.py`. Optional `CHROMIUM_PATH` selects an installed executable. The script uses temporary data, local Uvicorn, and checks desktop flow plus tablet/mobile viewport overflow.
