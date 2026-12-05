"""Run with the same SMS_DB as the API: python replacement_worker.py.
Schedule once per minute via a supervised cron/systemd job; nonzero exit alerts ops.
"""
import json
from main import app
if __name__=='__main__':
    results=app.state.run_due_replacements()
    print(json.dumps(results))
    raise SystemExit(int(any(x['status']=='blocked' for x in results)))
