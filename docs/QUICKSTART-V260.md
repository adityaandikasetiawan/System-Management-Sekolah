# Local development quickstart (macOS / Linux)

Extract the ZIP, enter its root directory and run:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt pytest
export SMS_DB="$PWD/baituljannah-dev.sqlite"
export SMS_COOKIE_SECURE=0
export SMS_BOOTSTRAP_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export SMS_FINANCE_SANDBOX_ENABLED=0
cd backend
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Use the existing bootstrap steps in `docs/QUICKSTART-V2417.md` (set the same `SMS_BOOTSTRAP_KEY` in the terminal that calls setup). The legacy bootstrap endpoint accepts username/password in URL query parameters; only use in a disposable local environment, avoid shell history and request logs, then disable the bootstrap key. This legacy provisioning method is an open security issue for production.

Workspace: `http://127.0.0.1:8000/site/workspace-v09.html`.
Public PPDB development portal: `http://127.0.0.1:8000/site/portal.html#/ppdb`.

In workspace configure a unit, active academic year and class first. Add synthetic student data, create a tariff, preview and confirm current-month bills, optionally configure installments and record a manual payment. Use invoice/receipt links for PDF and cash report for Excel. Create a PPDB period for a published unit, submit synthetic applicant data, save tracking code privately, verify documents offline, approve and enroll into an active academic-year class.

Gateway: disabled by default. Follow release notes for optional sandbox setup; never connect live payment credentials or book sandbox funds.

From project root run `python -m pytest -q`. Browser smoke script (requires local Chromium and Playwright): `python -m pip install playwright` then `python tests/browser_finance_ppdb.py`. Manual business UAT requires school users and disposable test data. Keep source/database off public web roots.
