# Local installation (development only)

Use Python 3.11+ with a clean virtual environment and synthetic data. Commands below are for macOS/Linux, executed from extracted project root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt pytest httpx
export SMS_DB="$PWD/baituljannah-dev.sqlite"
export SMS_COOKIE_SECURE=0
export SMS_BOOTSTRAP_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
cd backend
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

In a second terminal, use the same bootstrap key value for initial administrator creation via POST `/setup` with query parameters `username` and `password` (12+ characters) and header `X-Bootstrap-Key`. This development bootstrap sends the password in the query string: use a temporary synthetic password only; avoid saving it in shell history or logs. Disable the bootstrap key after setup and restart. Login at `http://127.0.0.1:8000/site/workspace-v09.html`. Do not expose this server externally. Secure cookies must remain enabled outside local HTTP development.

## Tests
From project root with the virtual environment activated: `python -m pytest -q tests`. Browser scripts are separate and require Playwright, browser binaries and an environment that allows local navigation. Review prior browser blocker evidence in audit folder. A successful automated suite is not business UAT.

## Development controls
Unit transfer is disabled unless `SMS_ENABLE_UNIT_TRANSFER_DEV=1`. Keep it disabled for real data. Rate limits use SQLite and are configured by the variables in release notes. The replacement worker is available but not installed as a scheduled service; see RELEASE-V2415-DEV.md for an example. Do not overwrite an existing database without backup. Offline migration remains deferred.
