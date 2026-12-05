"""Run explicitly from backend directory via cron, only when NOTIFY_DELIVERY_ENABLED=1."""
import os, sys, traceback
from main import app, conn
from notification_delivery import contacts, queue, deliver_one

if __name__ == '__main__':
    if os.environ.get('NOTIFY_DELIVERY_ENABLED') != '1':
        raise SystemExit('Delivery disabled')
    try:
        verified = contacts()
        inbox = app.state.notification_inbox
        queued = queue(conn, inbox, verified)
        print('Queued:', queued)
        delivered = 0
        for _ in range(100):
            try:
                if not deliver_one(conn, inbox, verified):
                    break
                delivered += 1
            except Exception:
                print('deliver_one error:', traceback.format_exc(), file=sys.stderr)
                break
        print('Delivered:', delivered)
    except Exception:
        print('Worker fatal error:', traceback.format_exc(), file=sys.stderr)
        raise SystemExit(1)
