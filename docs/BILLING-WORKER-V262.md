# Scheduled billing setup (development)
1. Run the API using the existing quickstart and a persistent absolute SMS_DB path.
2. In Workspace, open Master Biaya & Tagihan Otomatis. Create fee type, matching tariff (unit/year/class), effective tariff version, and schedule. For monthly fees choose monthly, for one-time fees choose once. Date range must fit the academic year.
3. Run from backend with the same environment and database as API:

```sh
python billing_worker.py
```

Example cron (replace paths, use the same Python environment and service account; run daily during local calendar days):

```cron
0 2 * * * cd /absolute/project/backend && SMS_DB=/absolute/data/baituljannah.sqlite /absolute/project/.venv/bin/python billing_worker.py >> /absolute/log/billing-worker.log 2>&1
```

Set the deployment timezone to Asia/Jakarta or account for timezone when scheduling. Worker date calculations use Asia/Jakarta. Keep environment secrets outside crontab/source, use the service's environment settings. Monitor nonzero exits and blocked entries. Worker creates pending approval only; an admin approves/rejects from Workspace. It never issues invoices directly. Rejected requests are not automatically recreated; review and submit manually. No automated backfill of missed periods. Only synthetic data until production readiness checks pass.
