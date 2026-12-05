"""Password recovery via independently verified email; no raw tokens persisted."""
import hashlib,hmac,os,json,re,secrets,smtplib,ssl,time
from datetime import datetime,timezone,timedelta
from email.message import EmailMessage
from fastapi import HTTPException, Header, Request
from pydantic import BaseModel, ConfigDict, Field

class RecoveryRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    username:str=Field(min_length=1,max_length=80)
class RecoveryConfirm(BaseModel):
    model_config=ConfigDict(extra='forbid')
    token:str=Field(min_length=40,max_length=100)
    new_password:str=Field(min_length=12,max_length=128)
class AdminReset(BaseModel):
    model_config=ConfigDict(extra='forbid')
    current_password:str=Field(min_length=1,max_length=128)
    temporary_password:str=Field(min_length=12,max_length=128)

def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def stamp():return datetime.now(timezone.utc).isoformat()
def verified_email(u):
    try: contacts=json.loads(os.getenv('RESET_VERIFIED_EMAILS','{}'))
    except ValueError:return None
    if not isinstance(contacts,dict):return None
    address=contacts.get(f"{u['id']}:{u['username']}")
    # A recovery address is independently approved, not editable by the user.
    if isinstance(address,str) and re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+',address) and len(address)<=254:
        # Shared addresses could let another user take over the account.
        if sum(isinstance(v,str) and v.casefold()==address.casefold() for v in contacts.values())==1:return address
    return None

def send_recovery(address,token):
    host,user,password,sender=(os.getenv('NOTIFY_SMTP_'+k) for k in ('HOST','USER','PASSWORD','FROM'))
    if not all((host,user,password,sender)):raise RuntimeError('Recovery delivery unavailable')
    msg=EmailMessage();msg['From']=sender;msg['To']=address;msg['Subject']='Baituljannah - kode pemulihan akun'
    msg.set_content('Kode pemulihan (berlaku 15 menit, satu kali pakai):\n'+token+'\nMasukkan hanya pada portal resmi sekolah. Abaikan jika Anda tidak meminta pemulihan.')
    with smtplib.SMTP(host,int(os.getenv('NOTIFY_SMTP_PORT','587')),timeout=10) as server:
        server.starttls(context=ssl.create_default_context());server.login(user,password)
        if server.send_message(msg):raise RuntimeError('Recovery delivery refused')

def register(app,conn,require,audit,hash_pw,session_token_hash=None):
    if session_token_hash is None:
        import hashlib as _hl
        session_token_hash = lambda t: _hl.sha256(t.encode()).hexdigest()
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS password_recovery(token_hash TEXT PRIMARY KEY,user_id INTEGER UNIQUE NOT NULL REFERENCES users(id),password_fingerprint TEXT NOT NULL,address_hash TEXT NOT NULL,expires TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS recovery_limits(bucket TEXT NOT NULL,window INTEGER NOT NULL,used INTEGER NOT NULL,PRIMARY KEY(bucket,window));''')
    # Injectable sender for integration testing; no public test-token endpoint.
    app.state.recovery_sender=send_recovery
    def consume(c,keys):
        window=int(time.time()//900)
        c.execute('DELETE FROM recovery_limits WHERE window<?',(window-1,))
        allowed=True
        for key,limit in keys:
            bucket=digest(key)
            row=c.execute('SELECT used FROM recovery_limits WHERE bucket=? AND window=?',(bucket,window)).fetchone()
            if row and row[0]>=limit:allowed=False
        if allowed:
            for key,_ in keys:c.execute('INSERT INTO recovery_limits VALUES(?,?,1) ON CONFLICT(bucket,window) DO UPDATE SET used=used+1',(digest(key),window))
        return allowed
    def matches(password,stored):
        try:return hmac.compare_digest(hash_pw(password,stored.split(':')[0]),stored)
        except ValueError:return False
    def update(c,target,password,rotate,actor_id,action):
        c.execute('UPDATE users SET password_hash=?,must_rotate_password=? WHERE id=?',(hash_pw(password),rotate,target['id']))
        c.execute('DELETE FROM sessions WHERE user_id=?',(target['id'],))
        c.execute('DELETE FROM password_recovery WHERE user_id=?',(target['id'],))
        c.execute('DELETE FROM login_failures WHERE username=?',(target['username'].lower(),))
        audit(c,{'id':actor_id},action,'user',target['id'])
    @app.post('/auth/password-reset/request',status_code=202)
    def recovery_request(data:RecoveryRequest,request:Request):
        generic={'accepted':True,'message':'Jika akun memenuhi syarat, kode pemulihan akan dikirim ke email terverifikasi.'}
        ip=request.client.host if request.client else 'unknown'
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if not consume(c,[('request-ip:'+ip,20),('request-user:'+data.username.casefold(),3)]):return generic
            c.execute('DELETE FROM password_recovery WHERE expires<=?',(stamp(),))
            u=c.execute('SELECT * FROM users WHERE username=? AND active=1',(data.username,)).fetchone()
            address=verified_email(u) if u else None
            if not address:return generic
            token=secrets.token_urlsafe(36); hashed=digest(token)
            c.execute('DELETE FROM password_recovery WHERE user_id=?',(u['id'],))
            c.execute('INSERT INTO password_recovery VALUES(?,?,?,?,?)',(hashed,u['id'],digest(u['password_hash']),digest(address.casefold()),(datetime.now(timezone.utc)+timedelta(minutes=15)).isoformat()))
        try:app.state.recovery_sender(address,token)
        except Exception:
            # No token, address, or provider exception in response or logs.
            with conn() as c:c.execute('DELETE FROM password_recovery WHERE token_hash=?',(hashed,))
        return generic
    @app.post('/auth/password-reset/confirm')
    def recovery_confirm(data:RecoveryConfirm,request:Request):
        ip=request.client.host if request.client else 'unknown'; failure=None
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if not consume(c,[('confirm-ip:'+ip,20)]):failure=(429,'Too many recovery attempts')
            else:
                r=c.execute('SELECT * FROM password_recovery WHERE token_hash=? AND expires>?',(digest(data.token),stamp())).fetchone()
                u=c.execute('SELECT * FROM users WHERE id=? AND active=1',(r['user_id'],)).fetchone() if r else None
                address=verified_email(u) if u else None
                if not u or not address or not hmac.compare_digest(r['password_fingerprint'],digest(u['password_hash'])) or not hmac.compare_digest(r['address_hash'],digest(address.casefold())):failure=(400,'Invalid or expired recovery code')
                elif matches(data.new_password,u['password_hash']):failure=(422,'Choose a different password')
                else:update(c,u,data.new_password,0,u['id'],'self_password_reset')
        if failure:raise HTTPException(*failure)
        return {'ok':True,'reauthentication_required':True}
    @app.post('/admin/users/{user_id}/password-reset')
    def admin_reset(user_id:int,data:AdminReset,authorization:str=Header(None)):
        actor=require(authorization,['admin','admin_unit'])
        if actor['id']==user_id:raise HTTPException(403,'Use self password change')
        # Persist reauthentication attempts even when a later authorization check fails.
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            allowed=consume(c,[('admin-reset:'+str(actor['id']),10)])
        if not allowed:raise HTTPException(429,'Too many reset attempts')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            # Recheck the session and actor state within the write transaction.
            token=(authorization or '').partition(' ')[2].strip()
            current=c.execute('SELECT u.* FROM users u JOIN sessions s ON s.user_id=u.id WHERE u.id=? AND u.active=1 AND u.must_rotate_password=0 AND s.token_hash=? AND s.expires>?',(actor['id'],session_token_hash(token),stamp())).fetchone()
            if not current or current['role'] not in ('admin','admin_unit'):raise HTTPException(403,'Role forbidden')
            if not matches(data.current_password,current['password_hash']):raise HTTPException(401,'Current password incorrect')
            target=c.execute('SELECT * FROM users WHERE id=? AND active=1',(user_id,)).fetchone()
            if not target:raise HTTPException(404,'Active user not found')
            if target['role']=='admin' or (current['role']=='admin_unit' and (target['role']=='admin_unit' or target['unit_id']!=current['unit_id'])):raise HTTPException(403,'Privileged or cross-unit reset forbidden')
            if matches(data.temporary_password,target['password_hash']) or matches(data.temporary_password,current['password_hash']):raise HTTPException(422,'Choose a different temporary password')
            update(c,target,data.temporary_password,1,current['id'],'admin_password_reset')
        return {'ok':True,'must_rotate_password':True}
