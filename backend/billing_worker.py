"""Run daily with the same SMS_DB as the API. Creates pending approval, not invoices."""
import json
from main import app
if __name__=='__main__':
    results=app.state.run_due_billing()
    print(json.dumps(results))
    raise SystemExit(int(any(r['status']=='blocked' for r in results)))
