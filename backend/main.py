"""Baituljannah API: development implementation; not production hardened."""
import os, sqlite3, hashlib, hmac, secrets, json, time, re, threading
from datetime import datetime, timezone, date
from contextlib import contextmanager
from fastapi import FastAPI, HTTPException, Header, Request, Response, Query
from pydantic import BaseModel, Field
from typing import Optional
from fastapi.middleware.cors import CORSMiddleware

DB=os.environ.get('SMS_DB','edusphere.db')
app=FastAPI(title='Baituljannah API',version='0.37.8.3-dev', docs_url='/api/docs' if os.getenv('SMS_ENABLE_DOCS')=='1' else None, redoc_url=None)
origins=[x.strip() for x in os.getenv('SMS_ALLOWED_ORIGINS','').split(',') if x.strip()]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_credentials=False,allow_methods=['GET','POST','PATCH','PUT','DELETE'],allow_headers=['Authorization','Content-Type'])
# Fail closed before Pydantic body validation for every registered private API route.
# This does not replace endpoint-level role and object authorization.
from starlette.routing import Match
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
@app.exception_handler(RequestValidationError)
async def redact_import_validation(request:Request,exc:RequestValidationError):
 if request.url.path in ('/auth/login','/auth/browser/login','/auth/change-password','/setup') or request.url.path.startswith('/auth/password-reset/') or request.url.path.endswith('/password-reset'):
  return JSONResponse({'detail':'Invalid authentication request'},status_code=422)
 if request.url.path.startswith('/public/units/') and request.url.path.endswith('/contact'):
  return JSONResponse({'detail':'Invalid contact request'},status_code=422)
 if request.url.path.startswith('/api/v1/hr-documents/'):
  return JSONResponse({'detail':'Invalid HR document request'},status_code=422)
 if request.url.path.startswith('/api/v1/ppdb/public/'):
  return JSONResponse({'detail':'Invalid PPDB request'},status_code=422)
 if request.url.path.startswith('/api/v1/academic/directory/') and request.url.path.endswith(('/import','/import.xlsx')):
  return JSONResponse({'detail':'Invalid CSV import request (check format and size)'},status_code=422)
 return await request_validation_exception_handler(request,exc)
PUBLIC_ROUTES=frozenset({'/auth/password-reset/request','/auth/password-reset/confirm','/api/v1/whatsapp-delivery/webhook','/public/units/{slug}/contact','/public/units/{slug}/site-settings','/public/units/{slug}/articles','/public/units/{slug}/articles/{article_slug}','/public/sitemap.xml','/','/health','/setup','/auth/login','/auth/browser/login','/auth/browser/logout','/admissions','/public/units','/public/units/{slug}','/public/units/{slug}/content','/public/cms-media/{unit_id}/{mid}','/public/units/{slug}/pages','/public/units/{slug}/pages/{page_slug}','/api/v1/finance/gateway/sandbox/webhook','/api/v1/ppdb/public/periods','/api/v1/ppdb/public/applications','/api/v1/ppdb/public/status','/api/v1/ppdb/public/applications/{aid}/documents','/api/v1/ppdb/public/applications/{aid}/documents/{rid}','/api/v1/ppdb/public/applications/{aid}/registration','/api/v1/ppdb/public/applications/{aid}/registration-proof','/api/v1/ppdb/public/applications/{aid}/registration-payments/{pid}/receipt.pdf'})
@app.middleware('http')
async def private_api_auth_boundary(request:Request,call_next):
 if not request.url.path.startswith('/site/'):
  for route in app.router.routes:
   if getattr(route,'path',None) and route.matches(request.scope)[0]==Match.FULL:
    if (route.path not in PUBLIC_ROUTES or (route.path=='/admissions' and request.method!='POST')) and not request.headers.get('authorization'):
     return JSONResponse({'detail':'Authentication required'},status_code=401)
    break
 return await call_next(request)

@app.middleware('http')
async def browser_session_guard(request:Request,call_next):
 token=request.cookies.get('sms_session')
 if token and not request.headers.get('authorization'):
  # Cookie-based authentication is restricted to same-origin requests.
  if request.method not in ('GET','HEAD','OPTIONS') and request.url.path not in ('/auth/browser/login',):
   csrf_cookie=request.cookies.get('sms_csrf','')
   csrf_header=request.headers.get('x-csrf-token','')
   if not csrf_cookie or not hmac.compare_digest(csrf_cookie,csrf_header):
    from fastapi.responses import JSONResponse
    return JSONResponse({'detail':'CSRF token required'},status_code=403)
  # Reject cross-origin cookie requests even when a CSRF cookie is present.
  origin=request.headers.get('origin')
  if origin and origin.rstrip('/')!=str(request.base_url).rstrip('/'):
   from fastapi.responses import JSONResponse
   return JSONResponse({'detail':'Cross-origin cookie request rejected'},status_code=403)
  request.scope['headers']=list(request.scope['headers'])+[(b'authorization',('Bearer '+token).encode())]
 return await call_next(request)

@app.middleware('http')
async def security_headers(request:Request,call_next):
 response=await call_next(request)
 response.headers['X-Content-Type-Options']='nosniff'
 response.headers['Strict-Transport-Security']='max-age=31536000; includeSubDomains' if request.url.scheme=='https' else 'max-age=0'
 response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
 response.headers['X-Frame-Options']='DENY'
 response.headers['Referrer-Policy']='no-referrer'
 response.headers['Cache-Control']='no-store'
 response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: https:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
 return response
_attempts={};_attempt_lock=threading.Lock()
def limited(key,limit=5,window=900):
 with _attempt_lock:
  t=time.monotonic(); history=[v for v in _attempts.get(key,[]) if t-v<window]
  if len(history)>=limit:raise HTTPException(429,'Too many attempts; retry later')
  history.append(t);_attempts[key]=history
def clear_attempts(key):
 with _attempt_lock:_attempts.pop(key,None)
def record_failure(c,username):
 from datetime import timedelta
 # Separate connection persists failures even when login raises HTTPException.
 fc=sqlite3.connect(DB,timeout=10);fc.row_factory=sqlite3.Row
 row=fc.execute('SELECT attempts FROM login_failures WHERE username=?',(username,)).fetchone()
 n=(row['attempts'] if row else 0)+1
 lock=(datetime.now(timezone.utc)+timedelta(minutes=15)).isoformat() if n>=5 else None
 fc.execute('INSERT INTO login_failures(username,attempts,locked_until) VALUES(?,?,?) ON CONFLICT(username) DO UPDATE SET attempts=excluded.attempts,locked_until=excluded.locked_until',(username,n,lock));fc.commit();fc.close()
def phone_valid(value):return bool(re.fullmatch(r'(?:08|62)\d{8,13}',value))

@contextmanager
def conn():
 c=sqlite3.connect(DB,timeout=15);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA busy_timeout=15000')
 try: yield c;c.commit()
 finally:c.close()
def init():
 with conn() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL,unit_id INTEGER NOT NULL DEFAULT 1,student_id INTEGER);CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,user_id INTEGER NOT NULL,expires TEXT NOT NULL);CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY,nis TEXT UNIQUE NOT NULL,name TEXT NOT NULL,class_name TEXT NOT NULL,parent_phone TEXT NOT NULL,unit_id INTEGER NOT NULL DEFAULT 1,status TEXT NOT NULL DEFAULT 'active');CREATE TABLE IF NOT EXISTS attendance(id INTEGER PRIMARY KEY,student_id INTEGER NOT NULL,date TEXT NOT NULL,status TEXT NOT NULL,unit_id INTEGER NOT NULL,UNIQUE(student_id,date),FOREIGN KEY(student_id) REFERENCES students(id));CREATE TABLE IF NOT EXISTS grades(id INTEGER PRIMARY KEY,student_id INTEGER NOT NULL,subject TEXT NOT NULL,kind TEXT NOT NULL,score REAL NOT NULL CHECK(score BETWEEN 0 AND 100),unit_id INTEGER NOT NULL,FOREIGN KEY(student_id) REFERENCES students(id));CREATE TABLE IF NOT EXISTS invoices(id INTEGER PRIMARY KEY,student_id INTEGER NOT NULL,period TEXT NOT NULL,fee_type TEXT NOT NULL DEFAULT 'SPP',amount INTEGER NOT NULL CHECK(amount>0),discount INTEGER NOT NULL DEFAULT 0 CHECK(discount>=0),due_date TEXT NOT NULL,unit_id INTEGER NOT NULL,UNIQUE(student_id,period,fee_type),FOREIGN KEY(student_id) REFERENCES students(id));CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY,invoice_id INTEGER NOT NULL,amount INTEGER NOT NULL CHECK(amount>0),method TEXT NOT NULL,receipt_no TEXT UNIQUE NOT NULL,created_at TEXT NOT NULL,unit_id INTEGER NOT NULL,FOREIGN KEY(invoice_id) REFERENCES invoices(id));CREATE TABLE IF NOT EXISTS applicants(id INTEGER PRIMARY KEY,name TEXT NOT NULL,parent_phone TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'registered',unit_id INTEGER NOT NULL);CREATE TABLE IF NOT EXISTS teacher_classes(user_id INTEGER NOT NULL,unit_id INTEGER NOT NULL,class_name TEXT NOT NULL,PRIMARY KEY(user_id,unit_id,class_name));CREATE TABLE IF NOT EXISTS login_failures(username TEXT PRIMARY KEY, attempts INTEGER NOT NULL, locked_until TEXT);CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor_id INTEGER NOT NULL,action TEXT NOT NULL,object_type TEXT NOT NULL,object_id INTEGER,at TEXT NOT NULL);''')
init()
with conn() as c:
 c.execute('CREATE TABLE IF NOT EXISTS student_parent_contacts(student_id INTEGER PRIMARY KEY REFERENCES students(id), email TEXT NOT NULL)')
with conn() as c:
 if 'active' not in {r['name'] for r in c.execute('PRAGMA table_info(users)')}:c.execute('ALTER TABLE users ADD COLUMN active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))')
with conn() as c:
 legacy_guardian_migration=not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='guardian_students'").fetchone()
 c.executescript('''CREATE TABLE IF NOT EXISTS guardian_students(user_id INTEGER NOT NULL,student_id INTEGER NOT NULL,unit_id INTEGER NOT NULL,PRIMARY KEY(user_id,student_id),FOREIGN KEY(user_id) REFERENCES users(id),FOREIGN KEY(student_id) REFERENCES students(id));CREATE INDEX IF NOT EXISTS idx_guardian_students_student ON guardian_students(student_id);''')
 # Only migrate when the relationship table is first created; never restore revoked links.
 if legacy_guardian_migration:c.execute("INSERT OR IGNORE INTO guardian_students(user_id,student_id,unit_id) SELECT u.id,s.id,s.unit_id FROM users u JOIN students s ON s.id=u.student_id AND s.unit_id=u.unit_id WHERE u.role='parent'")
def now():return datetime.now(timezone.utc).isoformat()
def hash_pw(p,s=None):
 s=s or secrets.token_hex(16);return s+':'+hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),600000).hex()
def _token_hash(token:str)->str:
 secret=os.getenv('SMS_TOKEN_SECRET','')
 if secret:return hmac.new(secret.encode(),token.encode(),hashlib.sha256).hexdigest()
 return hashlib.sha256(token.encode()).hexdigest()
def actor(authorization,allow_rotation=False):
 scheme,_,token=(authorization or '').partition(' ')
 token=token.strip()
 if scheme.lower()!='bearer' or not token or any(ch.isspace() for ch in token):raise HTTPException(401,'Bearer token required')
 with conn() as c:
  u=c.execute('SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>? AND u.active=1',(_token_hash(token),now())).fetchone()
  if u and u['role']!='admin' and not unit_operational(c,u['unit_id']):raise HTTPException(401,'Session expired or invalid')
 if not u:raise HTTPException(401,'Session expired or invalid')
 if u['must_rotate_password'] and not allow_rotation:raise HTTPException(403,'Password rotation required')
 return dict(u)
def require(header,roles):
 u=actor(header)
 if u['role'] not in roles:raise HTTPException(403,'Role forbidden')
 return u
def audit(c,u,action,typ,oid):c.execute('INSERT INTO audit(actor_id,action,object_type,object_id,at) VALUES(?,?,?,?,?)',(u['id'],action,typ,oid,now()))
def scoped(c,table,u):
 if u['role']=='admin':return c.execute(f'SELECT * FROM {table}').fetchall()
 if u['role']=='student' and table=='students':return c.execute('SELECT * FROM students WHERE id=? AND unit_id=?',(u['student_id'],u['unit_id'])).fetchall()
 if u['role']=='parent' and table=='students':return c.execute('SELECT s.* FROM students s JOIN guardian_students g ON g.student_id=s.id AND g.unit_id=s.unit_id WHERE g.user_id=?',(u['id'],)).fetchall()
 if u['role']=='teacher' and table=='students':return c.execute('SELECT s.* FROM students s JOIN teacher_classes t ON t.unit_id=s.unit_id AND t.class_name=s.class_name WHERE t.user_id=? AND s.unit_id=?',(u['id'],u['unit_id'])).fetchall()
 return c.execute(f'SELECT * FROM {table} WHERE unit_id=?',(u['unit_id'],)).fetchall()
from parent_contacts import save_parent_email, student_contact_view
class Login(BaseModel):username:str;password:str
class Student(BaseModel):nis:str;name:str;class_name:str;parent_phone:str;unit_id:int=1;parent_email:Optional[str]=None
class Attendance(BaseModel):student_id:int;date:str;status:str
class Grade(BaseModel):student_id:int;subject:str=Field(min_length=1,max_length=120);kind:str=Field(min_length=1,max_length=80);score:float=Field(ge=0,le=100)
class Invoice(BaseModel):student_id:int;period:str;fee_type:str='SPP';amount:int=Field(gt=0);due_date:str;discount:int=Field(default=0,ge=0)
class Payment(BaseModel):invoice_id:int=Field(gt=0);amount:int=Field(gt=0,le=10**12);method:str='cash'
class Applicant(BaseModel):name:str;parent_phone:str;unit_id:int=1
class Decision(BaseModel):status:str
@app.post('/setup')
def setup(username:str,password:str,request:Request,bootstrap_key:Optional[str]=Header(None,alias='X-Bootstrap-Key')):
 if not os.getenv('SMS_BOOTSTRAP_KEY') or not hmac.compare_digest(bootstrap_key or '',os.environ['SMS_BOOTSTRAP_KEY']):raise HTTPException(403,'Bootstrap disabled or unauthorized')
 limited('setup:'+request.client.host,3,3600)
 if len(password)<12:raise HTTPException(400,'Password must have 12+ characters')
 with conn() as c:
  # Serialize the empty-user check and first administrator creation across workers.
  c.execute('BEGIN IMMEDIATE')
  if c.execute('SELECT 1 FROM users').fetchone():raise HTTPException(403,'Setup already completed')
  c.execute('INSERT INTO users(username,password_hash,role) VALUES(?,?,?)',(username,hash_pw(password),'admin'))
 return {'status':'admin_created'}
@app.post('/auth/login')
def login(data:Login,request:Request):
 key='login:'+request.client.host+':'+data.username.lower()
 limited(key)
 with conn() as c:
  from datetime import timedelta
  failure=c.execute('SELECT * FROM login_failures WHERE username=?',(data.username.lower(),)).fetchone()
  if failure and failure['locked_until'] and failure['locked_until']>now():raise HTTPException(429,'Account temporarily locked')
  u=c.execute('SELECT * FROM users WHERE username=?',(data.username,)).fetchone()
  if not u:
   record_failure(c,data.username.lower());raise HTTPException(401,'Invalid credentials')
  try:s,h=u['password_hash'].split(':');valid=hmac.compare_digest(hash_pw(data.password,s).split(':')[1],h)
  except ValueError:valid=False
  if not valid or not u['active']:
   record_failure(c,data.username.lower());raise HTTPException(401,'Invalid credentials')
  c.execute('BEGIN IMMEDIATE')
  fresh=c.execute('SELECT password_hash,active,role,unit_id FROM users WHERE id=?',(u['id'],)).fetchone()
  if not fresh or not fresh['active'] or fresh['password_hash']!=u['password_hash']:raise HTTPException(401,'Invalid credentials')
  if fresh['role']!='admin' and not unit_operational(c,fresh['unit_id']):raise HTTPException(401,'Invalid credentials')
  c.execute('DELETE FROM login_failures WHERE username=?',(data.username.lower(),))
  clear_attempts(key)
  t=secrets.token_urlsafe(36)
  from datetime import timedelta
  expires=(datetime.now(timezone.utc)+timedelta(hours=8)).isoformat()
  c.execute('INSERT INTO sessions VALUES(?,?,?)',(_token_hash(t),u['id'],expires))
  audit(c,u,'login','user',u['id'])
 return {'access_token':t,'token_type':'bearer','role':u['role'],'expires_at':expires}
@app.get('/students')
def students(authorization:Optional[str]=Header(None),offset:int=Query(0,ge=0),limit:int=Query(200,ge=1,le=500)):
 u=require(authorization,['admin','admin_unit','teacher','tu','principal','parent','student'])
 with conn() as c:
  rows=scoped(c,'students',u)
  page=rows[offset:offset+limit]
  return {'items':[student_contact_view(c,r,u) for r in page],'total':len(rows),'offset':offset,'limit':limit}
@app.get('/api/v1/students/search')
def search_students(q:str='',authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','teacher','tu','principal','parent','student'])
 q=q.strip()
 if len(q)>100:raise HTTPException(422,'Search query too long')
 with conn() as c:
  rows=scoped(c,'students',u)
  results=[student_contact_view(c,r,u) for r in rows if not q or q.casefold() in r['name'].casefold() or q.casefold() in r['nis'].casefold()]
  if u['role'] not in ('admin','admin_unit','tu','parent'):
   for item in results:item.pop('parent_phone',None)
  return {'items':results[:100],'total':len(results)}

@app.post('/students')
def add_student(data:Student,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','tu'])
 if u['role']!='admin' and data.unit_id!=u['unit_id']:raise HTTPException(403,'Wrong unit')
 if not phone_valid(data.parent_phone):raise HTTPException(422,'Invalid parent phone')
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  if not unit_operational(c,data.unit_id):raise HTTPException(409,'Unit is operationally inactive')
  try:r=c.execute('INSERT INTO students(nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?)',(data.nis,data.name,data.class_name,data.parent_phone,data.unit_id))
  except sqlite3.IntegrityError:raise HTTPException(409,'Duplicate NIS')
  save_parent_email(c,r.lastrowid,data.parent_email)
  audit(c,u,'create','student',r.lastrowid)
 return {'id':r.lastrowid}
def own_student(c,student_id,u):
 s=c.execute('SELECT * FROM students WHERE id=?',(student_id,)).fetchone()
 if not s:raise HTTPException(404,'Student not found')
 if u['role'] not in ('admin','parent') and s['unit_id']!=u['unit_id']:raise HTTPException(403,'Wrong unit')
 if u['role']=='student' and u['student_id']!=student_id:raise HTTPException(403,'Wrong student')
 if u['role']=='parent' and not c.execute('SELECT 1 FROM guardian_students WHERE user_id=? AND student_id=? AND unit_id=?',(u['id'],student_id,s['unit_id'])).fetchone():raise HTTPException(403,'Wrong student')
 if u['role']=='teacher' and not c.execute('SELECT 1 FROM teacher_classes WHERE user_id=? AND unit_id=? AND class_name=?',(u['id'],s['unit_id'],s['class_name'])).fetchone():raise HTTPException(403,'Not assigned to this class')
 return s
@app.post('/attendance')
def record_attendance(data:Attendance,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','teacher']);
 try:
  if date.fromisoformat(data.date).isoformat()!=data.date:raise ValueError()
 except ValueError:raise HTTPException(422,'Invalid attendance date')
 if data.status not in ('present','sick','excused','absent','late'):raise HTTPException(422,'Invalid attendance status')
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  s=own_student(c,data.student_id,u)
  if not unit_operational(c,s['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
  if s['status']!='active':raise HTTPException(422,'Student outside active roster')
  if c.execute('SELECT 1 FROM attendance WHERE student_id=? AND date=? AND unit_id<>?',(data.student_id,data.date,s['unit_id'])).fetchone():raise HTTPException(409,'Historical unit attendance cannot be overwritten')
  c.execute('INSERT INTO attendance(student_id,date,status,unit_id) VALUES(?,?,?,?) ON CONFLICT(student_id,date) DO UPDATE SET status=excluded.status',(data.student_id,data.date,data.status,s['unit_id']))
  audit(c,u,'upsert','attendance',data.student_id)
 return {'ok':True}
@app.get('/attendance/{student_id}')
def attendance(student_id:int,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','teacher','tu','principal','parent','student'])
 with conn() as c:
  own_student(c,student_id,u)
  clause='' if u['role'] in ('admin','parent','student') else ' AND unit_id=?'
  return [dict(x) for x in c.execute('SELECT * FROM attendance WHERE student_id=?'+clause+' ORDER BY date DESC',(student_id,) if not clause else (student_id,u['unit_id']))]
@app.post('/grades')
def add_grade(data:Grade,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','teacher'])
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  s=own_student(c,data.student_id,u)
  if not unit_operational(c,s['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
  if s['status']!='active':raise HTTPException(422,'Student outside active roster')
  if c.execute('SELECT 1 FROM academic_assignments x JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_classes k ON k.id=a.class_id WHERE k.unit_id=? AND k.name=?',(s['unit_id'],s['class_name'])).fetchone():raise HTTPException(409,'Class uses linked grades; use Penugasan & Jadwal')
  r=c.execute('INSERT INTO grades(student_id,subject,kind,score,unit_id) VALUES(?,?,?,?,?)',(data.student_id,data.subject,data.kind,data.score,s['unit_id']));audit(c,u,'create','grade',r.lastrowid)
 return {'id':r.lastrowid}
@app.get('/grades/{student_id}')
def grades(student_id:int,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','teacher','tu','principal','parent','student'])
 with conn() as c:
  own_student(c,student_id,u)
  clause='' if u['role'] in ('admin','parent','student') else ' AND unit_id=?'
  return [dict(x) for x in c.execute('SELECT subject,kind,score FROM grades WHERE student_id=?'+clause,(student_id,) if not clause else (student_id,u['unit_id']))]
@app.post('/invoices')
def create_invoice(data:Invoice,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','tu'])
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  s=own_student(c,data.student_id,u)
  if not unit_operational(c,s['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
  if c.execute('SELECT 1 FROM finance_fee_types WHERE unit_id=? AND name=?',(s['unit_id'],data.fee_type.strip())).fetchone():raise HTTPException(409,'Managed fee: use billing approval queue')
  if data.discount>data.amount:raise HTTPException(422,'Discount exceeds amount')
  try:r=c.execute('INSERT INTO invoices(student_id,period,fee_type,amount,discount,due_date,unit_id) VALUES(?,?,?,?,?,?,?)',(data.student_id,data.period,data.fee_type,data.amount,data.discount,data.due_date,s['unit_id']))
  except sqlite3.IntegrityError:raise HTTPException(409,'Duplicate invoice')
  audit(c,u,'create','invoice',r.lastrowid)
 return {'id':r.lastrowid}
@app.get('/invoices')
def invoices(authorization:Optional[str]=Header(None),offset:int=Query(0,ge=0),limit:int=Query(200,ge=1,le=500)):
 u=require(authorization,['admin','admin_unit','tu','principal','parent','student'])
 with conn() as c:
  if u['role']=='admin':
   where='1=1';args=[]
  elif u['role'] in ('parent','student'):
   if u['role']=='student':where='i.student_id=? AND i.unit_id=?';args=[u['student_id'],u['unit_id']]
   else:where='EXISTS(SELECT 1 FROM guardian_students g WHERE g.user_id=? AND g.student_id=i.student_id AND g.unit_id=i.unit_id)';args=[u['id']]
  else:
   where='i.unit_id=?';args=[u['unit_id']]
  rows=c.execute(f'SELECT i.*,COALESCE(SUM(p.amount),0) paid FROM invoices i LEFT JOIN finance_movements p ON p.invoice_id=i.id WHERE {where} GROUP BY i.id ORDER BY i.id DESC LIMIT ? OFFSET ?',(*args,limit,offset)).fetchall()
  return [dict(r)|{'balance':max(0,r['amount']-r['discount']-r['paid'])} for r in rows if finance_history_visible(c,u,r['student_id'],r['unit_id'])]

def finance_history_visible(c,u,student_id,unit_id):
 if u['role']=='admin':return True
 if u['role'] not in ('parent','student'):return u['unit_id']==unit_id
 st=c.execute('SELECT unit_id FROM students WHERE id=?',(student_id,)).fetchone()
 if not st:return False
 if u['role']=='student' and (u['student_id']!=student_id or u['unit_id']!=st['unit_id']):return False
 if u['role']=='parent' and not c.execute('SELECT 1 FROM guardian_students WHERE user_id=? AND student_id=? AND unit_id=?',(u['id'],student_id,st['unit_id'])).fetchone():return False
 # Require the paired leave/move records written by the guarded unit-transfer flow.
 return unit_id==st['unit_id'] or bool(c.execute("""SELECT 1 FROM academic_membership_history h JOIN academic_classes k ON k.id=h.class_id JOIN academic_membership_history m ON m.id=h.id+1 AND m.student_id=h.student_id AND m.school_year=h.school_year JOIN academic_classes dest ON dest.id=m.class_id WHERE h.student_id=? AND k.unit_id=? AND h.action='leave' AND m.action='move' AND dest.unit_id<>k.unit_id AND h.reason<>'' AND h.reason=m.reason AND h.effective_date IS NOT NULL AND h.effective_date=m.effective_date""",(student_id,unit_id)).fetchone())

@app.post('/payments')
def pay(data:Payment,authorization:Optional[str]=Header(None),idempotency_key:Optional[str]=Header(None,min_length=8,max_length=100)):
 u=require(authorization,['admin','admin_unit','tu'])
 from finance_operations import RecordPayment
 if data.method not in ('cash','bank_transfer','transfer'):raise HTTPException(422,'Unsupported manual payment method')
 key=idempotency_key or secrets.token_hex(16)
 r=app.state.record_finance_payment(RecordPayment(invoice_id=data.invoice_id,amount=data.amount,method='bank_transfer' if data.method=='transfer' else data.method,reference='legacy:'+key),authorization,key)
 return {'receipt_no':r['receipt_no'],'remaining':r['remaining_at_receipt'],'id':r['id'],'replayed':r['replayed']}
@app.post('/admissions')
def apply(data:Applicant):
 name=' '.join(data.name.split())
 if not phone_valid(data.parent_phone) or not 2<=len(name)<=150:raise HTTPException(422,'Invalid name or phone')
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  if not c.execute('SELECT 1 FROM units WHERE id=? AND published=1',(data.unit_id,)).fetchone():raise HTTPException(422,'Registration unavailable')
  if not unit_operational(c,data.unit_id):raise HTTPException(409,'Unit is operationally inactive')
  normalized=lambda v: re.sub(r'^(?:62|0)','0',v)
  if any(' '.join(x['name'].casefold().split())==name.casefold() and normalized(x['parent_phone'])==normalized(data.parent_phone) for x in c.execute("SELECT name,parent_phone FROM applicants WHERE unit_id=? AND status IN ('registered','verified','accepted')",(data.unit_id,))):raise HTTPException(409,'Registration unavailable; contact admissions')
  r=c.execute('INSERT INTO applicants(name,parent_phone,unit_id) VALUES(?,?,?)',(name,data.parent_phone,data.unit_id))
 return {'application_id':r.lastrowid,'status':'registered'}
@app.patch('/admissions/{application_id}')
def decide(application_id:int,data:Decision,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','tu'])
 if data.status not in ('verified','accepted','rejected'):raise HTTPException(422,'Invalid decision')
 if data.status!='verified' and u['role']=='tu':raise HTTPException(403,'Decision requires administrator')
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  a=c.execute('SELECT * FROM applicants WHERE id=?',(application_id,)).fetchone()
  if not a:raise HTTPException(404,'Application not found')
  if u['role']!='admin' and a['unit_id']!=u['unit_id']:raise HTTPException(403,'Wrong unit')
  if c.execute('SELECT 1 FROM ppdb_managed_applications WHERE application_id=?',(application_id,)).fetchone():raise HTTPException(409,'Use managed PPDB workflow')
  if c.execute('SELECT 1 FROM admission_enrollments WHERE application_id=?',(application_id,)).fetchone():raise HTTPException(409,'Application already enrolled')
  if not unit_operational(c,a['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
  c.execute('UPDATE applicants SET status=? WHERE id=?',(data.status,application_id));audit(c,u,'update','applicant',application_id)
 return {'status':data.status}
@app.get('/audit')
def audit_log(authorization:Optional[str]=Header(None),actor_id:Optional[int]=None,start_date:Optional[date]=None,end_date:Optional[date]=None,offset:int=Query(0,ge=0),limit:int=Query(200,ge=1,le=500)):
 u=require(authorization,['admin','principal'])
 if actor_id is not None and actor_id<1:raise HTTPException(422,'Invalid actor id')
 if start_date and end_date and start_date>end_date:raise HTTPException(422,'Invalid audit date range')
 filters=[];args=[]
 sql='SELECT a.* FROM audit a'
 if u['role']!='admin':
  sql+=' JOIN users actor ON actor.id=a.actor_id';filters.append('actor.unit_id=?');args.append(u['unit_id'])
 if actor_id is not None:filters.append('a.actor_id=?');args.append(actor_id)
 if start_date:filters.append('substr(a.at,1,10)>=?');args.append(start_date.isoformat())
 if end_date:filters.append('substr(a.at,1,10)<=?');args.append(end_date.isoformat())
 if filters:sql+=' WHERE '+' AND '.join(filters)
 with conn() as c:return [dict(r) for r in c.execute(sql+' ORDER BY a.id DESC LIMIT ? OFFSET ?',args+[limit,offset])]
@app.get('/health')
def health():return {'status':'ok','mode':'development'}

@app.post('/auth/logout')
def logout(authorization:Optional[str]=Header(None)):
 actor(authorization)
 token=(authorization or '').partition(' ')[2].strip()
 with conn() as c:c.execute('DELETE FROM sessions WHERE token_hash=?',(_token_hash(token),))
 return {'ok':True}

class TeacherClass(BaseModel):
 teacher_user_id:int
 unit_id:int=Field(gt=0)
 class_name:str=Field(min_length=1,max_length=100)
@app.post('/admin/teacher-classes')
def assign_teacher(data:TeacherClass,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit'])
 if u['role']!='admin' and data.unit_id!=u['unit_id']:raise HTTPException(403,'Wrong unit')
 with conn() as c:
  teacher=c.execute('SELECT * FROM users WHERE id=? AND role=?',(data.teacher_user_id,'teacher')).fetchone()
  if not teacher or not teacher['active'] or teacher['unit_id']!=data.unit_id:raise HTTPException(422,'Teacher not in unit')
  c.execute('INSERT OR IGNORE INTO academic_independent_class_grants VALUES(?,?,?)',(data.teacher_user_id,data.unit_id,data.class_name))
  c.execute('INSERT OR IGNORE INTO teacher_classes VALUES(?,?,?)',(data.teacher_user_id,data.unit_id,data.class_name))
  audit(c,u,'assign','teacher_class',data.teacher_user_id)
 return {'ok':True}


# v0.5: multi-unit public CMS and reusable scoped records. This is a foundation,
# not a claim that every FR business workflow has been implemented.
from pydantic import ConfigDict

class UnitPage(BaseModel):
 title:str=Field(min_length=2,max_length=140)
 description:str=Field(default='',max_length=4000)
 logo_url:str=Field(default='',max_length=500)
 banner_url:str=Field(default='',max_length=500)
 published:bool=False

class Record(BaseModel):
 model_config=ConfigDict(extra='forbid')
 title:str=Field(min_length=1,max_length=200)
 detail:str=Field(default='',max_length=10000)
 status:str=Field(default='draft',max_length=30)
 student_id:Optional[int]=None
 class_name:Optional[str]=Field(default=None,max_length=100)

# Conservative allowlist; records are a foundation for future dedicated workflows.
MODULE_ROLES={
 'announcements':('admin','admin_unit','teacher'),
 'calendar':('admin','admin_unit','teacher'),
 'subjects':('admin','admin_unit'),
 'classes':('admin','admin_unit'),
 'schedules':('admin','admin_unit'),
 'materials':('admin','teacher'),
 'assignments':('admin','teacher'),
 'submissions':('admin','student'),
 'exams':('admin','admin_unit'),
 'rooms':('admin','admin_unit'),
 'books':('admin','admin_unit','librarian'),
 'loans':('admin','librarian'),
 'behavior':('admin','counselor'),
 'fees':('admin','admin_unit','tu'),
 'notifications':('admin','admin_unit','tu'),
 'school_years':('admin',),
 'transfers':('admin','admin_unit'),
}
READ_ROLES={
 'announcements':('admin','admin_unit','teacher','tu','principal','student','parent'),
 'calendar':('admin','admin_unit','teacher','tu','principal','student','parent'),
 'subjects':('admin','admin_unit','teacher','tu','principal','student','parent'),
 'classes':('admin','admin_unit','teacher','tu','principal'),
 'schedules':('admin','admin_unit','teacher','tu','principal','student','parent'),
 'materials':('admin','admin_unit','teacher','student','parent'),
 'assignments':('admin','admin_unit','teacher','student','parent'),
 'submissions':('admin','teacher','student'),
 'exams':('admin','admin_unit','teacher','student','parent','principal'),
 'rooms':('admin','admin_unit','teacher','principal'),
 'books':('admin','admin_unit','teacher','librarian','student','parent'),
 'loans':('admin','librarian'),
 'behavior':('admin','counselor'),
 'fees':('admin','admin_unit','tu','principal'),
 'notifications':('admin','admin_unit','tu'),
 'school_years':('admin','admin_unit','teacher','tu','principal','student','parent'),
 'transfers':('admin','admin_unit','tu'),
}
with conn() as c:
 c.executescript("""CREATE TABLE IF NOT EXISTS units(id INTEGER PRIMARY KEY,name TEXT NOT NULL,slug TEXT NOT NULL UNIQUE,description TEXT NOT NULL DEFAULT '',logo_url TEXT NOT NULL DEFAULT '',banner_url TEXT NOT NULL DEFAULT '',published INTEGER NOT NULL DEFAULT 0);
 CREATE TABLE IF NOT EXISTS module_records(id INTEGER PRIMARY KEY,module TEXT NOT NULL,unit_id INTEGER NOT NULL,title TEXT NOT NULL,detail TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'draft',student_id INTEGER,class_name TEXT,created_by INTEGER NOT NULL,created_at TEXT NOT NULL);
 CREATE INDEX IF NOT EXISTS idx_records_module_unit ON module_records(module,unit_id);
 """)


# Existing installations retain active status; no historical records are removed.
with conn() as c:
 c.execute('BEGIN IMMEDIATE')
 if 'operational_active' not in {r['name'] for r in c.execute('PRAGMA table_info(units)')}:
  c.execute('ALTER TABLE units ADD COLUMN operational_active INTEGER NOT NULL DEFAULT 1 CHECK(operational_active IN (0,1))')

def unit_operational(c,unit_id):
 row=c.execute('SELECT operational_active FROM units WHERE id=?',(unit_id,)).fetchone()
 # Preserve legacy installations where user accounts predate the unit directory.
 return row is None or bool(row['operational_active'])

class UnitOperationalStatus(BaseModel):
 model_config=ConfigDict(extra='forbid')
 active:bool=Field(strict=True)

@app.patch('/admin/units/{unit_id}/operational-status')
def set_unit_operational_status(unit_id:int,data:UnitOperationalStatus,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin'])
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  row=c.execute('SELECT operational_active FROM units WHERE id=?',(unit_id,)).fetchone()
  if not row:raise HTTPException(404,'Unit not found')
  if bool(row['operational_active'])!=data.active:
   c.execute('UPDATE units SET operational_active=? WHERE id=?',(int(data.active),unit_id))
   if not data.active:
    c.execute('DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE unit_id=? AND role!=?)',(unit_id,'admin'))
   audit(c,u,'activate' if data.active else 'deactivate','unit',unit_id)
 return {'id':unit_id,'operational_active':data.active}

@app.get('/public/units')
def public_units():
 with conn() as c:return [dict(x) for x in c.execute('SELECT id,name,slug,description,logo_url,banner_url FROM units WHERE published=1 ORDER BY name')]

@app.get('/public/units/{slug}')
def public_unit(slug:str):
 with conn() as c:
  r=c.execute('SELECT id,name,slug,description,logo_url,banner_url FROM units WHERE slug=? AND published=1',(slug,)).fetchone()
  if not r:raise HTTPException(404,'Unit not found')
  return dict(r)

class NewUnit(UnitPage):
 name:str=Field(min_length=2,max_length=100)
 slug:str=Field(pattern=r'^[a-z0-9-]{2,60}$')

@app.post('/admin/units')
def create_unit(data:NewUnit,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin'])
 with conn() as c:
  try:r=c.execute('INSERT INTO units(name,slug,description,logo_url,banner_url,published) VALUES(?,?,?,?,?,?)',(data.name,data.slug,data.description,data.logo_url,data.banner_url,int(data.published)))
  except sqlite3.IntegrityError:raise HTTPException(409,'Duplicate slug')
  audit(c,u,'create','unit',r.lastrowid)
 return {'id':r.lastrowid}

@app.patch('/admin/units/{unit_id}')
def update_unit(unit_id:int,data:UnitPage,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit'])
 if u['role']!='admin' and u['unit_id']!=unit_id:raise HTTPException(403,'Wrong unit')
 with conn() as c:
  r=c.execute('UPDATE units SET description=?,logo_url=?,banner_url=?,published=? WHERE id=?',(data.description,data.logo_url,data.banner_url,int(data.published),unit_id))
  if not r.rowcount:raise HTTPException(404,'Unit not found')
  audit(c,u,'update','unit',unit_id)
 return {'ok':True}

# Centralized fail-closed permission policy for generic module operations.
MODULE_PERMISSIONS={
 module:{'read':frozenset(READ_ROLES.get(module,())),
         'create':frozenset(MODULE_ROLES.get(module,())),
         'publish':frozenset(r for r in MODULE_ROLES.get(module,()) if r!='student')}
 for module in set(READ_ROLES)|set(MODULE_ROLES)
}
def check_permission(role,resource,action):
 policy=MODULE_PERMISSIONS.get(resource)
 if policy is None:raise HTTPException(404,'Unknown module')
 if role not in policy.get(action,frozenset()):raise HTTPException(403,'Permission denied')
def module_check(module,role,write=False):
 check_permission(role,module,'create' if write else 'read')

@app.get('/modules/{module}')
def list_module(module:str,authorization:Optional[str]=Header(None),unit_id:Optional[int]=None,offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500)):
 # Validate module exists first (raises 404 for unknown modules), then enforce auth.
 policy=MODULE_PERMISSIONS.get(module)
 if policy is None:raise HTTPException(404,'Unknown module')
 allowed_roles=list(policy.get('read',frozenset()))
 u=require(authorization,allowed_roles if allowed_roles else ['admin'])
 target=unit_id if u['role']=='admin' and unit_id is not None else u['unit_id']
 with conn() as c:
  query='SELECT * FROM module_records WHERE module=? AND unit_id=?'
  params=[module,target]
  if u['role'] in ('student','parent'):
   if module in ('materials','assignments','schedules','exams'):
    if u['role']=='parent':
     query+=' AND (class_name IN (SELECT s.class_name FROM students s JOIN guardian_students g ON g.student_id=s.id WHERE g.user_id=? AND s.unit_id=?) OR class_name IS NULL) AND status=?';params.extend([u['id'],target,'published'])
    else:
     st=c.execute('SELECT class_name FROM students WHERE id=? AND unit_id=?',(u['student_id'],target)).fetchone()
     if not st:return []
     query+=' AND (class_name=? OR class_name IS NULL) AND status=?';params.extend([st['class_name'],'published'])
   elif module=='submissions':
    if u['role']=='parent':
     query+=' AND student_id IN (SELECT student_id FROM guardian_students WHERE user_id=?)';params.append(u['id'])
    else:
     query+=' AND student_id=?';params.append(u['student_id'])
   else:
    query+=' AND status=?';params.append('published')
  elif u['role']=='teacher':
   if module in ('materials','assignments','submissions','schedules','exams','classes'):
    query+=' AND class_name IN (SELECT class_name FROM teacher_classes WHERE user_id=? AND unit_id=?)';params.extend([u['id'],target])
   elif module in ('announcements','calendar','subjects','school_years','books'):
    query+=' AND status=?';params.append('published')
  elif u['role'] not in ('admin','admin_unit','tu','librarian','counselor'):
   query+=' AND status=?';params.append('published')
  rows=c.execute(query+' ORDER BY id DESC LIMIT ? OFFSET ?',params+[limit,offset]).fetchall()
  return {'items':[dict(r) for r in rows],'offset':offset,'limit':limit}

@app.post('/modules/{module}')
def create_module_record(module:str,data:Record,authorization:Optional[str]=Header(None)):
 u=actor(authorization);module_check(module,u['role'],True)
 if data.status not in ('draft','published','archived'):raise HTTPException(422,'Invalid status')
 with conn() as c:
  if u['role']=='student':
   if module!='submissions' or data.student_id!=u['student_id']:raise HTTPException(403,'Wrong student')
  if u['role']=='teacher':
   if not data.class_name or not c.execute('SELECT 1 FROM teacher_classes WHERE user_id=? AND unit_id=? AND class_name=?',(u['id'],u['unit_id'],data.class_name)).fetchone():raise HTTPException(403,'Class not assigned')
  if data.student_id:
   linked_student=own_student(c,data.student_id,u)
   if data.class_name and linked_student['class_name']!=data.class_name:
    raise HTTPException(422,'Class does not match student')
  if u['role']=='teacher' and module in ('materials','assignments','submissions','schedules','exams') and not data.class_name:raise HTTPException(422,'Class required')
  if u['role']=='student' and data.status=='published':raise HTTPException(403,'Students cannot publish submissions')
  r=c.execute('INSERT INTO module_records(module,unit_id,title,detail,status,student_id,class_name,created_by,created_at) VALUES(?,?,?,?,?,?,?,?,?)',(module,u['unit_id'],data.title,data.detail,data.status,data.student_id,data.class_name,u['id'],now()))
  audit(c,u,'create',module,r.lastrowid)
 return {'id':r.lastrowid}

@app.get('/auth/me')
def me(authorization:Optional[str]=Header(None)):
 u=actor(authorization,allow_rotation=True)
 return {'id':u['id'],'username':u['username'],'role':u['role'],'unit_id':u['unit_id'],'must_rotate_password':bool(u['must_rotate_password'])}

# v0.6 public content API: public information is never returned from private records.
@app.get('/public/units/{slug}/content')
def public_content(slug:str,module:str=Query('announcements')):
 if module not in ('announcements','calendar'):raise HTTPException(404,'Public module unavailable')
 with conn() as c:
  unit=c.execute('SELECT id FROM units WHERE slug=? AND published=1',(slug,)).fetchone()
  if not unit:raise HTTPException(404,'Unit not found')
  rows=c.execute('SELECT id,title,detail,created_at FROM module_records WHERE unit_id=? AND module=? AND status=? ORDER BY id DESC LIMIT 100',(unit['id'],module,'published')).fetchall()
  return [dict(r) for r in rows]

@app.get('/admin/units/mine')
def my_unit(authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit'])
 with conn() as c:
  if u['role']=='admin':return [dict(x) for x in c.execute('SELECT * FROM units ORDER BY id')]
  return [dict(x) for x in c.execute('SELECT * FROM units WHERE id=?',(u['unit_id'],))]

class PublishRecord(BaseModel):
 status:str=Field(pattern='^(draft|published|archived)$')

@app.patch('/modules/{module}/{record_id}/status')
def set_record_status(module:str,record_id:int,data:PublishRecord,authorization:Optional[str]=Header(None)):
 policy=MODULE_PERMISSIONS.get(module)
 if policy is None:raise HTTPException(404,'Unknown module')
 allowed_roles=list(policy.get('publish',frozenset()))
 u=require(authorization,allowed_roles if allowed_roles else ['admin'])
 if data.status not in ('draft','published','archived'):raise HTTPException(422,'Invalid status')
 with conn() as c:
  row=c.execute('SELECT * FROM module_records WHERE id=? AND module=?',(record_id,module)).fetchone()
  if not row:raise HTTPException(404,'Record not found')
  if u['role']!='admin' and row['unit_id']!=u['unit_id']:raise HTTPException(403,'Wrong unit')
  if row['student_id']:
   own_student(c,row['student_id'],u)
  if u['role']=='teacher' and (not row['class_name'] or not c.execute('SELECT 1 FROM teacher_classes WHERE user_id=? AND unit_id=? AND class_name=?',(u['id'],row['unit_id'],row['class_name'])).fetchone()):raise HTTPException(403,'Class not assigned')
  c.execute('UPDATE module_records SET status=? WHERE id=?',(data.status,record_id))
  audit(c,u,'change_status',module,record_id)
 return {'id':record_id,'status':data.status}


# v0.7 identity administration: unit isolation is enforced by the server.
# Bearer tokens are still development-only: do not store them in localStorage.
# Single role registry. The public visitor is intentionally not a login role.
ROLE_REGISTRY={
 'admin':{'label':'Admin Pusat','scope':'all_units','description':'Manajemen sistem lintas unit'},
 'admin_unit':{'label':'Admin Unit','scope':'own_unit','description':'Administrasi unit dan CMS unit'},
 'principal':{'label':'Kepala Sekolah','scope':'own_unit','description':'Pemantauan dan persetujuan sesuai kewenangan'},
 'teacher':{'label':'Guru','scope':'assigned_classes','description':'Kegiatan belajar untuk kelas yang ditugaskan'},
 'tu':{'label':'Tata Usaha','scope':'own_unit','description':'Administrasi sekolah dan keuangan yang diizinkan'},
 'staff':{'label':'Staf','scope':'own_unit','description':'Akses operasional terbatas; tidak otomatis mendapat hak admin'},
 'student':{'label':'Siswa','scope':'own_student','description':'Data diri dan materi yang diterbitkan'},
 'parent':{'label':'Orang Tua','scope':'linked_children','description':'Data anak yang terhubung'},
 'librarian':{'label':'Petugas Perpustakaan','scope':'own_unit','description':'Pengelolaan katalog dan peminjaman'},
 'counselor':{'label':'Guru BK','scope':'own_unit','description':'Layanan konseling yang diizinkan'},
}
ALLOWED_ROLES=set(ROLE_REGISTRY)

@app.get('/api/v1/access/roles')
def list_role_catalog(authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit'])
 return {'roles':[{'code':key,**value} for key,value in ROLE_REGISTRY.items()],
         'current_role':u['role'], 'current_scope':ROLE_REGISTRY[u['role']]['scope']}

@app.get('/api/v1/access/permissions')
def my_permissions(authorization:Optional[str]=Header(None)):
 u=actor(authorization)
 role=u['role']
 return {'role':role,'scope':ROLE_REGISTRY[role]['scope'],
         'modules':{module:{action:(role in allowed) for action,allowed in actions.items()}
                    for module,actions in sorted(MODULE_PERMISSIONS.items())},
         'note':'Permission booleans are only role-level; object, unit, class, and student checks remain mandatory on every request.'}

class NewUser(BaseModel):
 model_config=ConfigDict(extra='forbid')
 username:str=Field(min_length=3,max_length=80,pattern=r'^[A-Za-z0-9_.-]+$')
 password:str=Field(min_length=12,max_length=128)
 role:str
 unit_id:int=Field(gt=0)
 student_id:Optional[int]=Field(default=None,gt=0)

@app.get('/admin/users')
def list_users(authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit'])
 with conn() as c:
  if u['role']=='admin':rows=c.execute('SELECT id,username,role,unit_id,student_id FROM users ORDER BY id').fetchall()
  else:rows=c.execute('SELECT id,username,role,unit_id,student_id FROM users WHERE unit_id=? ORDER BY id',(u['unit_id'],)).fetchall()
  return [dict(x) for x in rows]

@app.post('/admin/users',status_code=201)
def create_user(data:NewUser,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit'])
 if data.role not in ALLOWED_ROLES:raise HTTPException(422,'Unsupported role')
 if u['role']=='admin_unit' and (data.unit_id!=u['unit_id'] or data.role in ('admin','admin_unit')):raise HTTPException(403,'Cannot create privileged or cross-unit user')
 if data.role in ('parent','student') and not data.student_id:raise HTTPException(422,'Student linkage required')
 if data.role not in ('parent','student') and data.student_id:raise HTTPException(422,'Student linkage not allowed for role')
 with conn() as c:
  if data.role=='teacher' and not c.execute('SELECT id FROM units WHERE id=?',(data.unit_id,)).fetchone():raise HTTPException(422,'Teacher unit not found')
  if data.student_id:
   st=c.execute('SELECT id FROM students WHERE id=? AND unit_id=?',(data.student_id,data.unit_id)).fetchone()
   if not st:raise HTTPException(422,'Student does not belong to unit')
  if c.execute('SELECT 1 FROM users WHERE username=?',(data.username,)).fetchone():raise HTTPException(409,'Username exists')
  r=c.execute('INSERT INTO users(username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?)',(data.username,hash_pw(data.password),data.role,data.unit_id,data.student_id))
  if data.role=='parent':c.execute('INSERT OR IGNORE INTO guardian_students(user_id,student_id,unit_id) VALUES(?,?,?)',(r.lastrowid,data.student_id,data.unit_id))
  audit(c,u,'create','user',r.lastrowid)
  return {'id':r.lastrowid,'username':data.username,'role':data.role,'unit_id':data.unit_id}

class GuardianLink(BaseModel):
 model_config=ConfigDict(extra='forbid')
 student_id:int=Field(gt=0)

@app.get('/admin/guardians/{user_id}/students')
def guardian_children(user_id:int,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit'])
 with conn() as c:
  parent=c.execute('SELECT id,role,unit_id FROM users WHERE id=?',(user_id,)).fetchone()
  if not parent or parent['role']!='parent':raise HTTPException(404,'Parent not found')
  if u['role']!='admin' and parent['unit_id']!=u['unit_id']:raise HTTPException(403,'Wrong unit')
  return [dict(x) for x in c.execute('SELECT s.id,s.name,s.unit_id FROM students s JOIN guardian_students g ON g.student_id=s.id WHERE g.user_id=?'+('' if u['role']=='admin' else ' AND s.unit_id=?'),(user_id,) if u['role']=='admin' else (user_id,u['unit_id']))]

@app.post('/admin/guardians/{user_id}/students',status_code=201)
def link_guardian(user_id:int,data:GuardianLink,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit'])
 with conn() as c:
  parent=c.execute('SELECT id,role,unit_id FROM users WHERE id=?',(user_id,)).fetchone()
  student=c.execute('SELECT id,unit_id FROM students WHERE id=?',(data.student_id,)).fetchone()
  if not parent or parent['role']!='parent' or not student:raise HTTPException(404,'Parent or student not found')
  if u['role']!='admin' and (parent['unit_id']!=u['unit_id'] or student['unit_id']!=u['unit_id']):raise HTTPException(403,'Cross-unit link forbidden')
  c.execute('INSERT OR IGNORE INTO guardian_students(user_id,student_id,unit_id) VALUES(?,?,?)',(user_id,data.student_id,student['unit_id']))
  audit(c,u,'link','guardian_student',data.student_id)
 return {'linked':True}

@app.delete('/admin/guardians/{user_id}/students/{student_id}')
def unlink_guardian(user_id:int,student_id:int,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit'])
 with conn() as c:
  row=c.execute('SELECT unit_id FROM guardian_students WHERE user_id=? AND student_id=?',(user_id,student_id)).fetchone()
  if not row:raise HTTPException(404,'Link not found')
  if u['role']!='admin' and row['unit_id']!=u['unit_id']:raise HTTPException(403,'Wrong unit')
  c.execute('DELETE FROM guardian_students WHERE user_id=? AND student_id=?',(user_id,student_id))
  c.execute("UPDATE users SET student_id=NULL WHERE id=? AND role='parent' AND student_id=?",(user_id,student_id))
  audit(c,u,'unlink','guardian_student',student_id)
 return {'linked':False}

class PasswordChange(BaseModel):
 model_config=ConfigDict(extra='forbid')
 current_password:str
 new_password:str=Field(min_length=12,max_length=128)

@app.post('/auth/change-password')
def change_password(data:PasswordChange,authorization:Optional[str]=Header(None)):
 u=actor(authorization,allow_rotation=True)
 try:
  salt,stored=u['password_hash'].split(':')
  valid=hmac.compare_digest(hash_pw(data.current_password,salt).split(':')[1],stored)
 except ValueError:valid=False
 if not valid:raise HTTPException(401,'Current password incorrect')
 if data.current_password==data.new_password:raise HTTPException(422,'Choose a different password')
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  changed=c.execute('UPDATE users SET password_hash=?,must_rotate_password=0 WHERE id=? AND password_hash=? AND active=1',(hash_pw(data.new_password),u['id'],u['password_hash']))
  if changed.rowcount!=1:raise HTTPException(409,'Account changed; sign in again')
  c.execute('DELETE FROM sessions WHERE user_id=?',(u['id'],))
  audit(c,u,'change_password','user',u['id'])
 return {'ok':True,'reauthentication_required':True}

@app.post('/auth/logout-all')
def logout_all(authorization:Optional[str]=Header(None)):
 u=actor(authorization)
 with conn() as c:
  c.execute('DELETE FROM sessions WHERE user_id=?',(u['id'],))
  audit(c,u,'logout_all','user',u['id'])
 return {'ok':True}


# v0.8: browser authentication. Cookies are HttpOnly, SameSite=Strict and Secure
# in production. Browser login uses the same persistent account lockout as API login.
class BrowserLogin(Login):
 pass

@app.post('/auth/browser/login')
def browser_login(data:BrowserLogin,request:Request,response:Response):
 result=login(data,request)
 secure=os.getenv('SMS_COOKIE_SECURE','1')=='1'
 response.set_cookie('sms_session',result['access_token'],httponly=True,secure=secure,samesite='strict',path='/',max_age=28800)
 csrf=secrets.token_urlsafe(32)
 response.set_cookie('sms_csrf',csrf,httponly=False,secure=secure,samesite='strict',path='/',max_age=28800)
 return {'role':result['role'],'expires_at':result['expires_at'],'csrf_token':csrf}

@app.post('/auth/browser/logout')
def browser_logout(request:Request,response:Response):
 token=request.cookies.get('sms_session','')
 if token:
  with conn() as c:c.execute('DELETE FROM sessions WHERE token_hash=?',(_token_hash(token),))
 response.delete_cookie('sms_session',path='/')
 response.delete_cookie('sms_csrf',path='/')
 return {'ok':True}


# v0.9: dedicated, unit-scoped workflows, not generic module placeholders.
from fastapi import Depends
from datetime import date

with conn() as c:
 c.executescript("""CREATE INDEX IF NOT EXISTS idx_students_unit_class ON students(unit_id,class_name);
 CREATE INDEX IF NOT EXISTS idx_attendance_student_date ON attendance(student_id,date);
 CREATE INDEX IF NOT EXISTS idx_invoices_student ON invoices(student_id);
 CREATE TABLE IF NOT EXISTS notices(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'draft',created_by INTEGER NOT NULL,created_at TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS academic_classes(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL,name TEXT NOT NULL,school_year TEXT NOT NULL,UNIQUE(unit_id,name,school_year));
 """)

class ClassInput(BaseModel):
 name:str=Field(min_length=1,max_length=80)
 school_year:str=Field(pattern=r'^\d{4}/\d{4}$')
 unit_id:int=Field(ge=1)

@app.get('/academic/classes')
def get_classes(authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','tu','teacher','principal'])
 with conn() as c:
  if u['role']=='admin':rows=c.execute('SELECT * FROM academic_classes ORDER BY school_year DESC,name').fetchall()
  elif u['role']=='teacher':rows=c.execute('SELECT a.* FROM academic_classes a JOIN teacher_classes t ON t.unit_id=a.unit_id AND t.class_name=a.name WHERE t.user_id=? AND a.unit_id=?',(u['id'],u['unit_id'])).fetchall()
  else:rows=c.execute('SELECT * FROM academic_classes WHERE unit_id=? ORDER BY name',(u['unit_id'],)).fetchall()
 return [dict(r) for r in rows]

@app.post('/academic/classes',status_code=201)
def add_class(data:ClassInput,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit'])
 if u['role']!='admin' and u['unit_id']!=data.unit_id:raise HTTPException(403,'Wrong unit')
 with conn() as c:
  try:r=c.execute('INSERT INTO academic_classes(unit_id,name,school_year) VALUES(?,?,?)',(data.unit_id,data.name,data.school_year))
  except sqlite3.IntegrityError:raise HTTPException(409,'Class already exists')
  audit(c,u,'create','academic_class',r.lastrowid)
 return {'id':r.lastrowid}

@app.get('/academic/attendance-summary')
def attendance_summary(month:str=Query(pattern=r'^\d{4}-(0[1-9]|1[0-2])$'),authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','teacher','tu','principal','parent','student'])
 with conn() as c:
  eligible=scoped(c,'students',u)
  ids=[r['id'] for r in eligible]
  if not ids:return []
  marks=','.join('?' for _ in ids)
  clause='' if u['role'] in ('admin','parent','student') else ' AND unit_id=?'
  rows=c.execute(f'SELECT student_id,status,COUNT(*) count FROM attendance WHERE student_id IN ({marks}) AND substr(date,1,7)=?'+clause+' GROUP BY student_id,status',(*ids,month) if not clause else (*ids,month,u['unit_id'])).fetchall()
  counts={}
  for r in rows:counts.setdefault(r['student_id'],{})[r['status']]=r['count']
  return [{'student_id':r['id'],'name':r['name'],'class_name':r['class_name'],'month':month,'counts':counts.get(r['id'],{})} for r in eligible]

@app.get('/academic/grade-summary/{student_id}')
def grade_summary(student_id:int,authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','teacher','tu','principal','parent','student'])
 with conn() as c:
  st=own_student(c,student_id,u)
  clause='' if u['role'] in ('admin','parent','student') else ' AND unit_id=?'
  rows=c.execute('SELECT subject,kind,COUNT(*) count,ROUND(AVG(score),2) average FROM grades WHERE student_id=?'+clause+' GROUP BY subject,kind ORDER BY subject,kind',(student_id,) if not clause else (student_id,u['unit_id'])).fetchall()
 return {'student_id':student_id,'name':st['name'],'subjects':[dict(x) for x in rows]}

@app.get('/finance/summary')
def finance_summary(authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','tu','principal'])
 with conn() as c:
  query="SELECT i.id,i.student_id,i.unit_id,i.amount,i.discount,i.due_date,COALESCE(SUM(p.amount),0) paid FROM invoices i LEFT JOIN finance_movements p ON p.invoice_id=i.id"
  args=[]
  if u['role']!='admin':query+=' WHERE i.unit_id=?';args.append(u['unit_id'])
  query+=' GROUP BY i.id'
  rows=c.execute(query,args).fetchall()
 today=date.today().isoformat()
 result={'invoice_count':len(rows),'billed':0,'paid':0,'outstanding':0,'overdue_count':0}
 for r in rows:
  balance=max(0,r['amount']-r['discount']-r['paid'])
  result['billed']+=r['amount']-r['discount'];result['paid']+=r['paid'];result['outstanding']+=balance
  if balance>0 and r['due_date']<today:result['overdue_count']+=1
 return result

@app.get('/finance/payments')
def payment_history(authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','tu','principal','parent','student'])
 with conn() as c:
  sql='SELECT p.*,i.student_id FROM finance_movements p JOIN invoices i ON i.id=p.invoice_id WHERE p.unit_id=i.unit_id';args=[]
  if u['role'] not in ('admin','parent','student'):sql+=' AND p.unit_id=?';args.append(u['unit_id'])
  if u['role']=='student':sql+=' AND i.student_id=?';args.append(u['student_id'])
  elif u['role']=='parent':sql+=' AND EXISTS (SELECT 1 FROM guardian_students g WHERE g.user_id=? AND g.student_id=i.student_id)';args.append(u['id'])
  result=[]
  for r in c.execute(sql+' ORDER BY p.created_at DESC,p.id DESC',args):
   if finance_history_visible(c,u,r['student_id'],r['unit_id']):result.append(dict(r))
   if len(result)>=200:break
  return result

@app.get('/admissions')
def list_applicants(authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','tu'])
 with conn() as c:
  if u['role']=='admin':rows=c.execute('SELECT * FROM applicants ORDER BY id DESC').fetchall()
  else:rows=c.execute('SELECT * FROM applicants WHERE unit_id=? ORDER BY id DESC',(u['unit_id'],)).fetchall()
 return [dict(r) for r in rows]

@app.get('/dashboard/overview')
def dashboard_overview(authorization:Optional[str]=Header(None)):
 u=require(authorization,['admin','admin_unit','teacher','tu','principal','parent','student','librarian','counselor','staff'])
 with conn() as c:
  ss=scoped(c,'students',u)
  unit=u['unit_id']
  if u['role']=='admin':ann=c.execute("SELECT COUNT(*) FROM module_records WHERE module='announcements' AND status='published'").fetchone()[0]
  else:ann=c.execute("SELECT COUNT(*) FROM module_records WHERE module='announcements' AND status='published' AND unit_id=?",(unit,)).fetchone()[0]
  result={'role':u['role'],'unit_id':unit,'student_count':len(ss),'published_announcements':ann}
  if u['role'] in ('admin','admin_unit','tu','principal'):
   sql='SELECT COUNT(*) FROM applicants' if u['role']=='admin' else 'SELECT COUNT(*) FROM applicants WHERE unit_id=?'
   result['applicants']=c.execute(sql,() if u['role']=='admin' else (unit,)).fetchone()[0]
 return result

from cms import register as register_cms
register_cms(app,conn,actor,require,audit,now)
from cms_site import register as register_cms_site
register_cms_site(app,conn,require,audit,now)

# Browser UI and API share an origin to avoid cross-site cookie auth.
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from pathlib import Path as _Path
ROOT=_Path(__file__).resolve().parent.parent/'frontend'
@app.get('/')
def home():return RedirectResponse('/site/portal')
import api_extensions as _api_extensions
_api_extensions.register(app,conn,actor,require,audit,now,check_permission,own_student,phone_valid)
from integrated_workflows import register as register_integrated_workflows
with conn() as _c:
 _c.execute('CREATE TABLE IF NOT EXISTS admission_enrollments(application_id INTEGER PRIMARY KEY,student_id INTEGER UNIQUE NOT NULL,unit_id INTEGER NOT NULL,created_at TEXT NOT NULL,FOREIGN KEY(application_id) REFERENCES applicants(id),FOREIGN KEY(student_id) REFERENCES students(id))')
register_integrated_workflows(app,conn,require,audit,now,own_student)
from school_services import register as register_school_services
register_school_services(app,conn,require,audit,now,own_student)
from academic_completion import register as register_academic_completion
register_academic_completion(app,conn,require,audit,own_student)
from academic_master import register as register_academic_master
register_academic_master(app,conn,require,audit,hash_pw)
from academic_structure import register as register_academic_structure
register_academic_structure(app,conn,require,audit)
with conn() as _c:
 if 'must_rotate_password' not in {r['name'] for r in _c.execute('PRAGMA table_info(users)')}:
  _c.execute('ALTER TABLE users ADD COLUMN must_rotate_password INTEGER NOT NULL DEFAULT 0 CHECK(must_rotate_password IN (0,1))')
from academic_directory import register as register_academic_directory
register_academic_directory(app,conn,require,audit,hash_pw)
from academic_teaching import register as register_academic_teaching
register_academic_teaching(app,conn,require,audit)
from academic_reports import register as register_academic_reports
register_academic_reports(app,conn,require,audit,own_student)
from academic_history import register as register_academic_history
register_academic_history(app,conn,require,audit)
from class_grant_review import register as register_class_grant_review
register_class_grant_review(app,conn,require,audit)
from api_rate_limit import register as register_api_rate_limit
register_api_rate_limit(app,conn,now,_token_hash)
from finance_operations import register as register_finance_operations
register_finance_operations(app,conn,require,audit,now)
# Serve only explicit public web assets, never the database, source or backups.
class PublicWebFiles(StaticFiles):
 PUBLIC=frozenset({'index.html','redirect.js','portal.html','portal.js','portal.css','unit.html','unit-list.js','berita.html','news-list.js','ppdb.html','ppdb-form.js','cms.html','cms.js','cms.css','page-preview.html','page-view.js','page-view.css','unit-page.html','unit-live.html','unit-live.js','cms-site.js','unit-site.js','cms-contact.js','unit-contact.js','workspace-v09.html','workspace-v09.js','workspace-v09.css','dashboard-v340.css','design-system.css','styles.css'})
 # HTML_PAGES: names without .html extension that resolve to their .html counterpart.
 HTML_PAGES=frozenset({'index','portal','unit','berita','ppdb','cms','workspace-v09','unit-live','page-preview','unit-page'})
 async def get_response(self,path,scope):
  # Resolve extensionless requests to their .html counterpart.
  if path in self.HTML_PAGES:path=path+'.html'
  if path not in self.PUBLIC and path not in ('','.'):raise HTTPException(404,'Not found')
  return await super().get_response(path,scope)
app.mount('/site',PublicWebFiles(directory=str(ROOT),html=True),name='site')
from finance_billing import register as register_finance_billing
register_finance_billing(app,conn,require,audit,now)
from finance_documents import register as register_finance_documents
register_finance_documents(app,conn,require,audit,now)
from finance_gateway import register as register_finance_gateway
register_finance_gateway(app,conn,require,audit,now)
from ppdb_v26 import register as register_ppdb
register_ppdb(app,conn,require,audit,now,phone_valid)

from finance_schedule import register as register_finance_schedule
register_finance_schedule(app,conn,require,audit,now)

from finance_payment_review import register as register_payment_review
register_payment_review(app,conn,require,audit,now)

from finance_aid import register as register_finance_aid
register_finance_aid(app,conn,require,audit,now)

from ppdb_selection import register as register_ppdb_selection
register_ppdb_selection(app,conn,require,audit,now)

from ppdb_registration import register as register_ppdb_registration
register_ppdb_registration(app,conn,require,audit,now)

from finance_finalize import register as register_finance_finalize
register_finance_finalize(app,conn,require,audit,now)

from ppdb_lifecycle import register as register_ppdb_lifecycle
register_ppdb_lifecycle(app,conn,require,audit,now,hash_pw)

from lms import register as register_lms
register_lms(app,conn,require,audit,now)

from exam_management import register as register_exam_management
register_exam_management(app,conn,require,audit)

from library_catalog import register as register_library_catalog
register_library_catalog(app,conn,require,audit)

from library_circulation import register as register_library_circulation
register_library_circulation(app,conn,require,audit)

from library_reporting import register as register_library_reporting
register_library_reporting(app,conn,require)

from discipline import register as register_discipline
register_discipline(app,conn,require,audit,now,own_student)

from student_development import register as register_student_development
register_student_development(app,conn,require,audit,now,own_student)

from academic_calendar import register as register_academic_calendar
register_academic_calendar(app,conn,require,audit,now)

from hr_directory import register as register_hr_directory
register_hr_directory(app,conn,require,audit,now)

from hr_attendance import register as register_hr_attendance
register_hr_attendance(app,conn,require,audit,now)

from hr_documents import register as register_hr_documents
register_hr_documents(app,conn,require,audit,now)

from hr_operations import register as register_hr_operations
register_hr_operations(app,conn,require,audit,now)

from asset_directory import register as register_asset_directory
register_asset_directory(app,conn,require,audit,now)

from asset_operations import register as register_asset_operations
register_asset_operations(app,conn,require,audit,now)

from asset_reporting import register as register_asset_reporting
register_asset_reporting(app,conn,require,audit,now)

from student_portal import register as register_student_portal
register_student_portal(app,conn,require)

from teacher_portal import register as register_teacher_portal
register_teacher_portal(app,conn,require)

from employee_portal import register as register_employee_portal
register_employee_portal(app,conn,require)

from management_portal import register as register_management_portal
register_management_portal(app,conn,require)

from notification_center import register as register_notification_center
register_notification_center(app,conn,require,now)

from integrated_reporting import register as register_integrated_reporting
register_integrated_reporting(app,conn,require)

from password_reset import register as register_password_reset
register_password_reset(app,conn,require,audit,hash_pw,_token_hash)

from notification_templates import register as register_notification_templates
register_notification_templates(app,conn,require,audit,now)

from dapodik_export import register as register_dapodik_export
register_dapodik_export(app,conn,require,audit)
