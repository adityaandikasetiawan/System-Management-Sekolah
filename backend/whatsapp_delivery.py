"""Opt-in generic inbox digest; operator-verified contacts only. No private message content leaves the app."""
import os, json, re, hashlib, hmac
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import Header, Response, Request, HTTPException
from pydantic import BaseModel
from notification_center import ROLES

class DeliveryPreferences(BaseModel):
    whatsapp: bool = False


def register(app, conn, require, inbox):
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS wa_preferences(user_id INTEGER PRIMARY KEY REFERENCES users(id),whatsapp INTEGER NOT NULL CHECK(whatsapp IN (0,1)));
        CREATE TABLE IF NOT EXISTS wa_outbox(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),username TEXT NOT NULL,day TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('pending','sending','sent','retry','failed','cancelled','uncertain')),attempts INTEGER NOT NULL DEFAULT 0,next_at TEXT NOT NULL,updated_at TEXT NOT NULL,provider_id TEXT UNIQUE,UNIQUE(user_id,day));
        CREATE TABLE IF NOT EXISTS wa_attempts(id INTEGER PRIMARY KEY,outbox_id INTEGER NOT NULL REFERENCES wa_outbox(id),state TEXT NOT NULL,at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS wa_receipts(provider_id TEXT NOT NULL,status TEXT NOT NULL,received_at TEXT NOT NULL,PRIMARY KEY(provider_id,status));
        CREATE INDEX IF NOT EXISTS wa_ready ON wa_outbox(status,next_at);''')
    p='/api/v1/whatsapp-delivery'
    @app.get(p+'/preferences')
    def wa_preferences(response:Response,authorization:str=Header(None)):
        u=require(authorization,ROLES);response.headers['Cache-Control']='no-store'
        with conn() as c:
            r=c.execute('SELECT whatsapp FROM wa_preferences WHERE user_id=?',(u['id'],)).fetchone()
            return {'whatsapp':bool(r and r[0])}
    @app.put(p+'/preferences')
    def change_wa_preferences(data:DeliveryPreferences,authorization:str=Header(None)):
        u=require(authorization,ROLES)
        with conn() as c:
            c.execute('INSERT INTO wa_preferences VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET whatsapp=excluded.whatsapp',(u['id'],int(data.whatsapp)))
            if not data.whatsapp:c.execute("UPDATE wa_outbox SET status='cancelled',updated_at=? WHERE user_id=? AND status IN ('pending','retry')",(stamp(),u['id']))
        return {'whatsapp':data.whatsapp}
    @app.get(p+'/summary')
    def delivery_summary(response:Response,authorization:str=Header(None)):
        require(authorization,['admin']);response.headers['Cache-Control']='no-store'
        with conn() as c:return {'counts':{r[0]:r[1] for r in c.execute('SELECT status,count(*) FROM wa_outbox GROUP BY status')}}
    

    @app.get(p+'/webhook')
    def verify_webhook(request:Request):
        token=os.environ.get('NOTIFY_WA_VERIFY_TOKEN','')
        q=request.query_params
        if not token or q.get('hub.mode')!='subscribe' or not hmac.compare_digest(q.get('hub.verify_token',''),token):raise HTTPException(403,'verification failed')
        challenge=q.get('hub.challenge','')
        if not re.fullmatch(r'[0-9]{1,100}',challenge):raise HTTPException(400,'invalid challenge')
        return Response(challenge,media_type='text/plain')
    @app.post(p+'/webhook')
    async def receive_webhook(request:Request):
        secret=os.environ.get('NOTIFY_WA_APP_SECRET','');phone=os.environ.get('NOTIFY_WA_PHONE_ID','')
        if not secret or not phone:raise HTTPException(503,'webhook disabled')
        raw=bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw)>262144:raise HTTPException(413,'payload too large')
        expected='sha256='+hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest()
        if not hmac.compare_digest(request.headers.get('x-hub-signature-256',''),expected):raise HTTPException(403,'invalid signature')
        try:
            data=json.loads(raw)
            if data.get('object')!='whatsapp_business_account':return {'accepted':0}
            events=[]
            for entry in data.get('entry',[]):
                for change in entry.get('changes',[]):
                    v=change.get('value',{})
                    if change.get('field')!='messages' or v.get('metadata',{}).get('phone_number_id')!=phone:continue
                    for event in v.get('statuses',[]):
                        mid=event.get('id');status=event.get('status')
                        if isinstance(mid,str) and 0<len(mid)<=512 and status in ('sent','delivered','read','failed'):events.append((mid,status))
        except (ValueError,TypeError,AttributeError):raise HTTPException(400,'invalid payload')
        count=0
        with conn() as c:
            for mid,status in events:
                if c.execute('SELECT 1 FROM wa_outbox WHERE provider_id=?',(mid,)).fetchone():
                    count+=c.execute('INSERT OR IGNORE INTO wa_receipts VALUES(?,?,?)',(mid,status,stamp())).rowcount
        return {'accepted':count}
    @app.get(p+'/log')
    def wa_log(response:Response,authorization:str=Header(None)):
        require(authorization,['admin']);response.headers['Cache-Control']='no-store'
        with conn() as c:
            return {'items':[dict(r) for r in c.execute('SELECT id,day,status,attempts,updated_at FROM wa_outbox ORDER BY id DESC LIMIT 100')], 'receipts':{r[0]:r[1] for r in c.execute('SELECT status,count(*) FROM wa_receipts GROUP BY status')}}


def stamp():return datetime.now(timezone.utc).isoformat()
def contacts():
    # Operator must independently verify ownership and consent; never trust profile contact fields.
    data=json.loads(os.environ.get('NOTIFY_VERIFIED_PHONES','{}'))
    if not isinstance(data,dict):raise ValueError('Expected verified contact mapping')
    return {k:v for k,v in data.items() if isinstance(v,str) and re.fullmatch(r'\+[1-9][0-9]{7,14}',v)}

def eligible(c,u,inbox,verified):
    if not u or not u['active'] or u['must_rotate_password']:return False
    if f"{u['id']}:{u['username']}" not in verified:return False
    p=c.execute('SELECT whatsapp FROM wa_preferences WHERE user_id=?',(u['id'],)).fetchone()
    return bool(p and p[0] and any(r['read_at'] is None for r in inbox(c,dict(u))))

def queue(conn,inbox,verified):
    day=datetime.now(ZoneInfo('Asia/Jakarta')).date().isoformat();n=0
    with conn() as c:
        c.execute('BEGIN IMMEDIATE')
        for u in c.execute('SELECT u.* FROM users u JOIN wa_preferences p ON p.user_id=u.id WHERE p.whatsapp=1 AND u.active=1').fetchall():
            if eligible(c,u,inbox,verified):
                t=stamp();n+=c.execute('INSERT OR IGNORE INTO wa_outbox(user_id,username,day,status,next_at,updated_at) VALUES(?,?,?,\'pending\',?,?)',(u['id'],u['username'],day,t,t)).rowcount
    return n

class SafeRetry(Exception):pass
class PermanentFailure(Exception):pass

def whatsapp_send(address):
    import httpx
    version=os.environ.get('NOTIFY_WA_GRAPH_VERSION','')
    phone=os.environ.get('NOTIFY_WA_PHONE_ID','')
    token=os.environ.get('NOTIFY_WA_TOKEN','')
    template=os.environ.get('NOTIFY_WA_TEMPLATE','')
    language=os.environ.get('NOTIFY_WA_LANGUAGE','id')
    if not (re.fullmatch(r'v[0-9]+\.[0-9]+',version) and re.fullmatch(r'[0-9]+',phone) and token and re.fullmatch(r'[a-z0-9_]+',template)):
        raise SafeRetry('configuration missing')
    payload={'messaging_product':'whatsapp','to':address.lstrip('+'),'type':'template','template':{'name':template,'language':{'code':language}}}
    # No redirects; fixed provider host; ambiguous network failures are not retried.
    try:
        r=httpx.post(f'https://graph.facebook.com/{version}/{phone}/messages',headers={'Authorization':'Bearer '+token},json=payload,timeout=20,follow_redirects=False)
    except (httpx.ConnectError,httpx.ConnectTimeout) as e:raise SafeRetry('connection failed') from e
    if r.status_code==429:raise SafeRetry('rate limited')
    if 400<=r.status_code<500:raise PermanentFailure('provider rejected request')
    r.raise_for_status()
    mid=r.json()['messages'][0]['id']
    if not isinstance(mid,str) or not mid or len(mid)>512:raise ValueError('invalid provider id')
    return mid

def deliver_one(conn,inbox,verified,sender=whatsapp_send):
    with conn() as c:
        c.execute('BEGIN IMMEDIATE');r=c.execute("SELECT * FROM wa_outbox WHERE status IN ('pending','retry') AND next_at<=? ORDER BY id LIMIT 1",(stamp(),)).fetchone()
        if not r:return False
        u=c.execute('SELECT * FROM users WHERE id=? AND username=?',(r['user_id'],r['username'])).fetchone();t=stamp()
        if r['day']!=datetime.now(ZoneInfo('Asia/Jakarta')).date().isoformat() or not eligible(c,u,inbox,verified):
            c.execute("UPDATE wa_outbox SET status='cancelled',updated_at=? WHERE id=?",(t,r['id']));return True
        c.execute("UPDATE wa_outbox SET status='sending',attempts=attempts+1,updated_at=? WHERE id=?",(t,r['id']))
        c.execute('INSERT INTO wa_attempts(outbox_id,state,at) VALUES(?,?,?)',(r['id'],'sending',t))
        address=verified[f"{u['id']}:{u['username']}"]
    # Network call outside DB transaction. Uncertain outcomes are never automatically replayed.
    provider_id=None
    try:
        provider_id=sender(address)
        if not isinstance(provider_id,str) or not provider_id:raise ValueError('missing provider id')
        state='sent'
    except SafeRetry:state='retry' if r['attempts']<2 else 'failed'
    except PermanentFailure:state='failed'
    except Exception:state='uncertain'
    with conn() as c:
        t=stamp();next_at=(datetime.now(timezone.utc)+timedelta(minutes=5*2**r['attempts'])).isoformat()
        c.execute('UPDATE wa_outbox SET status=?,next_at=?,updated_at=?,provider_id=? WHERE id=?',(state,next_at,t,provider_id,r['id']))
        c.execute('INSERT INTO wa_attempts(outbox_id,state,at) VALUES(?,?,?)',(r['id'],state,t))
    return True
