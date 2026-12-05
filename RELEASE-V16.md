# Baituljannah v0.16 — FR Implementation Progress

## Source of truth
`docs/03-srs.md` is the 104-FR baseline. `audit/FR-104-TRACEABILITY-V16.csv` lists every requirement without treating a route as a completed FR.

## Implemented in this increment
- Academic year creation, activation and student cycle (promote/retain/graduate/transfer_out) with one cycle event per student per academic year.
- Library books, lending, return, stock updates and loan list.
- Student behavior incidents and accumulated points, with access checks.
- Academic calendar and announcements with role and unit checks.
- 11 regression tests passed on local SQLite.

## Important limitations / blockers
- **Not production-ready.** Full 104-FR workflows and UAT are incomplete.
- PostgreSQL runtime, offline import/rollback, disaster recovery, security assessment, load testing, external payment gateway and messaging are not complete.
- This version has no comprehensive responsive UI for the new endpoints.
- `school_services.py` is a development adapter and not a replacement for a complete academic-year, inventory, counseling or publishing system.
- An independent security review and test matrix for all roles and endpoints remain required.

## Run
Install `backend/requirements.txt` plus `httpx` and `pytest` for testing; run `cd backend && uvicorn main:app --reload`. Set `SMS_DB` and `SMS_BOOTSTRAP_KEY` for local development.

## Verify
`cd backend && python -m pytest -q ../tests`
