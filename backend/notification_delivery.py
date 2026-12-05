"""Opt-in generic inbox digest; operator-verified contacts only. No private message content leaves the app."""
import os, json, re, ssl, smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from zoneinfo import ZoneInfo
from fastapi import Header, Response
from pydantic import BaseModel
from notification_center import ROLES

class DeliveryPreferences(BaseModel):
    email: bool = False


def register(app, conn, require, inbox):
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS delivery_preferences(user_id INTEGER PRIMARY KEY REFERENCES users(id),email INTEGER NOT NULL CHECK(email IN (0,1)));
        CREATE TABLE IF NOT EXISTS delivery_outbox(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),username TEXT NOT NULL,day TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('pending','sending','sent','retry','failed','cancelled','uncertain')),attempts INTEGER NOT NULL DEFAULT 0,next_at TEXT NOT NULL,updated_at TEXT NOT NULL,UNIQUE(user_id,day));
        CREATE TABLE IF NOT EXISTS delivery_attempts(id INTEGER PRIMARY KEY,outbox_id INTEGER NOT NULL REFERENCES delivery_outbox(id),state TEXT NOT NULL,at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS delivery_ready ON delivery_outbox(status,next_at);''')
    p='/api/v1/notification-delivery'
    @app.get(p+'/preferences')
    def delivery_preferences(response:Response,authorization:str=Header(None)):
        u=require(authorization,ROLES);response.headers['Cache-Control']='no-store'
        with conn() as c:
            r=c.execute('SELECT email FROM delivery_preferences WHERE user_id=?',(u['id'],)).fetchone()
            return {'email':bool(r and r[0])}
    @app.put(p+'/preferences')
    def change_delivery_preferences(data:DeliveryPreferences,authorization:str=Header(None)):
        u=require(authorization,ROLES)
        with conn() as c:
            c.execute('INSERT INTO delivery_preferences VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET email=excluded.email',(u['id'],int(data.email)))
            if not data.email:c.execute("UPDATE delivery_outbox SET status='cancelled',updated_at=? WHERE user_id=? AND status IN ('pending','retry')",(stamp(),u['id']))
        return {'email':data.email}
    @app.get(p+'/summary')
    def delivery_summary(response:Response,authorization:str=Header(None)):
        require(authorization,['admin']);response.headers['Cache-Control']='no-store'
        with conn() as c:return {'counts':{r[0]:r[1] for r in c.execute('SELECT status,count(*) FROM delivery_outbox GROUP BY status')}}
    app.state.notification_inbox=inbox


def stamp():return datetime.now(timezone.utc).isoformat()
def contacts():
    # Operator must independently verify ownership and consent; never trust profile contact fields.
    data=json.loads(os.environ.get('NOTIFY_VERIFIED_EMAILS','{}'))
    if not isinstance(data,dict):raise ValueError('Expected verified contact mapping')
    return {k:v for k,v in data.items() if isinstance(v,str) and re.fullmatch(r'[^\s@<>\r\n]+@[^\s@<>\r\n]+\.[^\s@<>\r\n]+',v)}

def eligible(c,u,inbox,verified):
    if not u or not u['active'] or u['must_rotate_password']:return False
    if f"{u['id']}:{u['username']}" not in verified:return False
    p=c.execute('SELECT email FROM delivery_preferences WHERE user_id=?',(u['id'],)).fetchone()
    return bool(p and p[0] and any(r['read_at'] is None for r in inbox(c,dict(u))))

def queue(conn,inbox,verified):
    day=datetime.now(ZoneInfo('Asia/Jakarta')).date().isoformat();n=0
    with conn() as c:
        c.execute('BEGIN IMMEDIATE')
        for u in c.execute('SELECT u.* FROM users u JOIN delivery_preferences p ON p.user_id=u.id WHERE p.email=1 AND u.active=1').fetchall():
            if eligible(c,u,inbox,verified):
                t=stamp();n+=c.execute('INSERT OR IGNORE INTO delivery_outbox(user_id,username,day,status,next_at,updated_at) VALUES(?,?,?,\'pending\',?,?)',(u['id'],u['username'],day,t,t)).rowcount
    return n

class SafeRetry(Exception):pass
class PermanentFailure(Exception):pass

def smtp_send(address):
    host=os.environ.get('NOTIFY_SMTP_HOST');sender=os.environ.get('NOTIFY_SMTP_FROM');user=os.environ.get('NOTIFY_SMTP_USER');password=os.environ.get('NOTIFY_SMTP_PASSWORD')
    if not host or not sender or not user or not password:raise SafeRetry('configuration missing')
    msg=EmailMessage();msg['From']=sender;msg['To']=address;msg['Subject']='Baituljannah — pemberitahuan';msg.set_content('Silakan masuk ke portal Baituljannah untuk memeriksa informasi terbaru. Jangan membalas email ini.')
    try:
        server=smtplib.SMTP(host,int(os.environ.get('NOTIFY_SMTP_PORT','587')),timeout=20)
        try:server.starttls(context=ssl.create_default_context());server.login(user,password)
        except Exception:server.close();raise
    except Exception as e:raise SafeRetry('connection or authentication failed') from e
    try:
        refused=server.send_message(msg)
        if refused:raise PermanentFailure('recipient refused')
    except smtplib.SMTPRecipientsRefused as e:raise PermanentFailure('recipient refused') from e
    finally:server.close()

def deliver_one(conn,inbox,verified,sender=smtp_send):
    with conn() as c:
        c.execute('BEGIN IMMEDIATE');r=c.execute("SELECT * FROM delivery_outbox WHERE status IN ('pending','retry') AND next_at<=? ORDER BY id LIMIT 1",(stamp(),)).fetchone()
        if not r:return False
        u=c.execute('SELECT * FROM users WHERE id=? AND username=?',(r['user_id'],r['username'])).fetchone();t=stamp()
        if r['day']!=datetime.now(ZoneInfo('Asia/Jakarta')).date().isoformat() or not eligible(c,u,inbox,verified):
            c.execute("UPDATE delivery_outbox SET status='cancelled',updated_at=? WHERE id=?",(t,r['id']));return True
        c.execute("UPDATE delivery_outbox SET status='sending',attempts=attempts+1,updated_at=? WHERE id=?",(t,r['id']))
        c.execute('INSERT INTO delivery_attempts(outbox_id,state,at) VALUES(?,?,?)',(r['id'],'sending',t))
        address=verified[f"{u['id']}:{u['username']}"]
    # Network call outside DB transaction. Uncertain outcomes are never automatically replayed.
    try:sender(address);state='sent'
    except SafeRetry:state='retry' if r['attempts']<2 else 'failed'
    except PermanentFailure:state='failed'
    except Exception:state='uncertain'
    with conn() as c:
        t=stamp();next_at=(datetime.now(timezone.utc)+timedelta(minutes=5*2**r['attempts'])).isoformat()
        c.execute('UPDATE delivery_outbox SET status=?,next_at=?,updated_at=? WHERE id=?',(state,next_at,t,r['id']))
        c.execute('INSERT INTO delivery_attempts(outbox_id,state,at) VALUES(?,?,?)',(r['id'],state,t))
    return True
