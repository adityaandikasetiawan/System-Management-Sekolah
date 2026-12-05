"""Pre-enrollment registration receivable; transfers to student ledger atomically at enrollment."""
import hashlib,hmac,secrets,json
from datetime import date
from typing import Literal,Optional
from fastapi import Header,HTTPException,Request
from fastapi.responses import Response
from pydantic import BaseModel,Field
from ppdb_v26 import today,Track
from finance_payment_review import clean_image,MAX_BYTES
BASE='/api/v1/ppdb/'
ADMIN=['admin','admin_unit']; STAFF=ADMIN+['tu']
class Fee(BaseModel):
    amount:int=Field(gt=0,le=10**12,strict=True)
    due:date
class Payment(BaseModel):
    method:Literal['cash','bank_transfer']
    reference:str=Field(min_length=3,max_length=120)
class Decision(BaseModel):
    decision:Literal['approved','rejected']
    reason:str=Field(min_length=3,max_length=300)
    confirmed_amount:Optional[int]=Field(default=None,gt=0,le=10**12,strict=True)
def init(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS ppdb_registration_fees(period_id INTEGER PRIMARY KEY REFERENCES ppdb_periods(id),amount INTEGER NOT NULL CHECK(amount>0),due TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS ppdb_registration_bills(application_id INTEGER PRIMARY KEY REFERENCES applicants(id),amount INTEGER NOT NULL CHECK(amount>0),due TEXT NOT NULL,invoice_id INTEGER UNIQUE REFERENCES invoices(id));
    CREATE TABLE IF NOT EXISTS ppdb_registration_payments(id INTEGER PRIMARY KEY,application_id INTEGER NOT NULL REFERENCES ppdb_registration_bills(application_id),method TEXT NOT NULL,reference TEXT NOT NULL,image BLOB,status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),submitted_by INTEGER REFERENCES users(id),reviewed_by INTEGER REFERENCES users(id),reason TEXT,created_at TEXT NOT NULL,reviewed_at TEXT,receipt_no TEXT UNIQUE,payment_id INTEGER UNIQUE REFERENCES payments(id));
    CREATE UNIQUE INDEX IF NOT EXISTS ppdb_reg_one_open ON ppdb_registration_payments(application_id) WHERE status IN ('pending','approved');
    CREATE UNIQUE INDEX IF NOT EXISTS ppdb_reg_ref ON ppdb_registration_payments(reference) WHERE status IN ('pending','approved') AND method='bank_transfer';''')
def issue(c,a):
    f=c.execute('SELECT * FROM ppdb_registration_fees WHERE period_id=?',(a['period_id'],)).fetchone()
    if f:c.execute('INSERT OR IGNORE INTO ppdb_registration_bills(application_id,amount,due) VALUES(?,?,?)',(a['id'],f['amount'],f['due']))
def require_paid(c,a):
    issue(c,a)
    bill=c.execute('SELECT * FROM ppdb_registration_bills WHERE application_id=?',(a['id'],)).fetchone()
    if bill and not c.execute("SELECT 1 FROM ppdb_registration_payments WHERE application_id=? AND status='approved'",(a['id'],)).fetchone():raise HTTPException(409,'Approved registration payment required')
def post_to_ledger(c,a,sid,now,audit,u):
    bill=c.execute('SELECT * FROM ppdb_registration_bills WHERE application_id=?',(a['id'],)).fetchone()
    if not bill:return
    p=c.execute("SELECT * FROM ppdb_registration_payments WHERE application_id=? AND status='approved'",(a['id'],)).fetchone()
    if not p:raise HTTPException(409,'Payment required')
    iid=c.execute('INSERT INTO invoices(student_id,period,fee_type,amount,due_date,unit_id) VALUES(?,?,?,?,?,?)',(sid,bill['due'][:7],'Registrasi PPDB',bill['amount'],bill['due'],a['unit_id'])).lastrowid
    pid=c.execute('INSERT INTO payments(invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(?,?,?,?,?,?)',(iid,bill['amount'],p['method'],p['receipt_no'],p['reviewed_at'],a['unit_id'])).lastrowid
    c.execute('INSERT INTO finance_payment_requests VALUES(?,?,?,?)',(u['id'],'ppdb:'+str(a['id']),pid,p['reference']))
    snapshot={'id':pid,'invoice_id':iid,'student_id':sid,'student_name':a['name'],'unit_id':a['unit_id'],'period':bill['due'][:7],'fee_type':'Registrasi PPDB','amount':bill['amount'],'billed':bill['amount'],'paid_at_receipt':bill['amount'],'remaining_at_receipt':0,'receipt_no':p['receipt_no'],'created_at':p['reviewed_at'],'method':p['method'],'snapshot':True}
    c.execute('INSERT INTO finance_receipt_snapshots VALUES(?,?)',(pid,json.dumps(snapshot)))
    c.execute('UPDATE ppdb_registration_bills SET invoice_id=? WHERE application_id=?',(iid,a['id']));c.execute('UPDATE ppdb_registration_payments SET payment_id=? WHERE id=?',(pid,p['id']));audit(c,u,'create','payment',pid)
def register(app,conn,require,audit,now):
    with conn() as c:init(c)
    def applicant(c,aid,u=None,code=None):
        a=c.execute('SELECT a.*,m.period_id,m.tracking_hash FROM applicants a JOIN ppdb_managed_applications m ON m.application_id=a.id WHERE a.id=?',(aid,)).fetchone()
        if not a or (u is None and not hmac.compare_digest(a['tracking_hash'],hashlib.sha256((code or '').encode()).hexdigest())):raise HTTPException(404,'Application not found')
        if u and u['role']!='admin' and a['unit_id']!=u['unit_id']:raise HTTPException(403,'Wrong unit')
        return a
    def view(c,a):
        b=c.execute('SELECT * FROM ppdb_registration_bills WHERE application_id=?',(a['id'],)).fetchone()
        p=c.execute('SELECT id,method,reference,status,reason,receipt_no,payment_id,created_at,reviewed_at FROM ppdb_registration_payments WHERE application_id=? ORDER BY id DESC',(a['id'],)).fetchall()
        return {'application_id':a['id'],'status':a['status'],'bill':dict(b) if b else None,'payments':[dict(x) for x in p]}
    def payable(c,a):
        if a['status']!='accepted':raise HTTPException(409,'Accepted applicant required')
        issue(c,a);b=c.execute('SELECT * FROM ppdb_registration_bills WHERE application_id=?',(a['id'],)).fetchone()
        if not b or b['due']<today():raise HTTPException(409,'No payable registration bill or deadline passed')
        if c.execute("SELECT 1 FROM ppdb_registration_payments WHERE application_id=? AND status IN ('pending','approved')",(a['id'],)).fetchone():raise HTTPException(409,'Payment already submitted')
    @app.put(BASE+'periods/{period_id}/registration-fee')
    def fee(period_id:int,data:Fee,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');p=c.execute('SELECT * FROM ppdb_periods WHERE id=?',(period_id,)).fetchone()
            if not p:raise HTTPException(404,'Period not found')
            if u['role']!='admin' and u['unit_id']!=p['unit_id']:raise HTTPException(403,'Wrong unit')
            if data.due.isoformat()<max(today(),p['starts']):raise HTTPException(422,'Invalid deadline')
            if c.execute("SELECT 1 FROM ppdb_managed_applications m JOIN applicants a ON a.id=m.application_id WHERE m.period_id=? AND a.status IN ('accepted','enrolled')",(period_id,)).fetchone():raise HTTPException(409,'Configure before acceptance')
            c.execute('INSERT INTO ppdb_registration_fees VALUES(?,?,?) ON CONFLICT(period_id) DO UPDATE SET amount=excluded.amount,due=excluded.due',(period_id,data.amount,data.due.isoformat()));audit(c,u,'configure','ppdb_registration_fee',period_id)
            return data.model_dump(mode='json')
    @app.get(BASE+'applications/{aid}/registration')
    def staff_view(aid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF)
        with conn() as c:return view(c,applicant(c,aid,u))
    @app.post(BASE+'public/applications/{aid}/registration')
    def public_view(aid:int,data:Track):
        with conn() as c:return view(c,applicant(c,aid,code=data.tracking_code))
    @app.put(BASE+'public/applications/{aid}/registration-proof')
    async def proof(aid:int,request:Request,x_tracking_code:str=Header(...,min_length=43,max_length=43),x_payment_reference:str=Header(...,min_length=3,max_length=120)):
        if len(x_payment_reference.strip())<3:raise HTTPException(422,'Reference required')
        with conn() as c:applicant(c,aid,code=x_tracking_code)
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>MAX_BYTES:raise HTTPException(413,'Maximum 2 MiB')
            raw.extend(chunk)
        image=clean_image(raw)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=applicant(c,aid,code=x_tracking_code);payable(c,a)
            try:r=c.execute('INSERT INTO ppdb_registration_payments(application_id,method,reference,image,created_at) VALUES(?,?,?,?,?)',(aid,'bank_transfer',x_payment_reference.strip(),image,now()))
            except Exception as e:
                import sqlite3
                if isinstance(e,sqlite3.IntegrityError):raise HTTPException(409,'Duplicate payment reference')
                raise
            return {'id':r.lastrowid,'status':'pending'}
    @app.post(BASE+'applications/{aid}/registration-payment')
    def record(aid:int,data:Payment,authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF)
        if len(data.reference.strip())<3:raise HTTPException(422,'Reference required')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=applicant(c,aid,u);payable(c,a)
            import sqlite3
            try:r=c.execute('INSERT INTO ppdb_registration_payments(application_id,method,reference,submitted_by,created_at) VALUES(?,?,?,?,?)',(aid,data.method,data.reference.strip(),u['id'],now()))
            except sqlite3.IntegrityError:raise HTTPException(409,'Duplicate payment reference')
            audit(c,u,'submit','ppdb_registration_payment',r.lastrowid);return {'id':r.lastrowid,'status':'pending'}
    def payment(c,pid,u):
        p=c.execute('SELECT * FROM ppdb_registration_payments WHERE id=?',(pid,)).fetchone()
        if not p:raise HTTPException(404,'Payment not found')
        applicant(c,p['application_id'],u);return p
    @app.get(BASE+'registration-payments/{pid}/image')
    def image(pid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF)
        with conn() as c:p=payment(c,pid,u)
        if not p['image']:raise HTTPException(404,'No uploaded proof')
        return Response(p['image'],media_type='image/jpeg',headers={'Cache-Control':'no-store'})
    @app.post(BASE+'registration-payments/{pid}/decision')
    def decision(pid:int,data:Decision,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');p=payment(c,pid,u)
            if applicant(c,p['application_id'],u)['status']!='accepted' or p['status']!='pending' or p['submitted_by']==u['id']:raise HTTPException(409,'Independent review of pending payment required')
            if data.decision=='approved':
                amount=c.execute('SELECT amount FROM ppdb_registration_bills WHERE application_id=?',(p['application_id'],)).fetchone()[0]
                if data.confirmed_amount!=amount:raise HTTPException(422,'Confirm exact amount actually received')
            receipt='PPDB-'+secrets.token_hex(12).upper() if data.decision=='approved' else None
            c.execute('UPDATE ppdb_registration_payments SET status=?,reviewed_by=?,reason=?,reviewed_at=?,receipt_no=? WHERE id=?',(data.decision,u['id'],data.reason.strip(),now(),receipt,pid));audit(c,u,data.decision,'ppdb_registration_payment',pid);return {'status':data.decision,'receipt_no':receipt}
    @app.get(BASE+'registration-receipts')
    def receipts(authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF)
        with conn() as c:
            return [dict(r) for r in c.execute("SELECT p.id,p.application_id,a.unit_id,p.receipt_no,b.amount,p.method,p.reviewed_at,p.payment_id FROM ppdb_registration_payments p JOIN applicants a ON a.id=p.application_id JOIN ppdb_registration_bills b ON b.application_id=a.id WHERE p.status='approved'"+('' if u['role']=='admin' else ' AND a.unit_id=?')+' ORDER BY p.id DESC LIMIT 500',() if u['role']=='admin' else (u['unit_id'],))]
    @app.get(BASE+'registration-payments/{pid}/receipt.pdf')
    def receipt(pid:int,authorization:Optional[str]=Header(None)):
        from io import BytesIO
        from reportlab.platypus import SimpleDocTemplate,Paragraph
        from reportlab.lib.styles import getSampleStyleSheet
        from xml.sax.saxutils import escape
        u=require(authorization,STAFF)
        with conn() as c:
            p=payment(c,pid,u)
            if p['status']!='approved' or not p['receipt_no']:raise HTTPException(409,'Approved payment required')
            a=applicant(c,p['application_id'],u);b=c.execute('SELECT * FROM ppdb_registration_bills WHERE application_id=?',(a['id'],)).fetchone()
            values=[('Nomor',p['receipt_no']),('Pendaftar',a['name']),('Nominal (IDR)',b['amount']),('Metode',p['method']),('Waktu verifikasi',p['reviewed_at']),('Status pembukuan','Sudah dipindahkan ke ledger' if p['payment_id'] else 'Register PPDB sebelum enrollment')]
        out=BytesIO();styles=getSampleStyleSheet();SimpleDocTemplate(out).build([Paragraph('BAITULJANNAH | KUITANSI REGISTRASI',styles['Title'])]+[Paragraph(escape(k+': '+str(v)),styles['Normal']) for k,v in values]);return Response(out.getvalue(),media_type='application/pdf',headers={'Cache-Control':'no-store','Content-Disposition':f'attachment; filename="ppdb-{pid}.pdf"'})

    @app.post(BASE+'public/applications/{aid}/registration-payments/{pid}/receipt.pdf')
    def public_receipt(aid:int,pid:int,data:Track):
        from finance_gateway import make_pdf
        with conn() as c:
            a=applicant(c,aid,code=data.tracking_code)
            p=c.execute("SELECT * FROM ppdb_registration_payments WHERE id=? AND application_id=? AND status='approved'",(pid,aid)).fetchone()
            if not p or not p['receipt_no']:raise HTTPException(404,'Receipt not found')
            b=c.execute('SELECT amount FROM ppdb_registration_bills WHERE application_id=?',(aid,)).fetchone()
            return make_pdf('Kuitansi Registrasi',[('Nomor',p['receipt_no']),('Pendaftar',a['name']),('Nominal (IDR)',b['amount']),('Metode',p['method']),('Waktu verifikasi',p['reviewed_at']),('Status pembukuan','Posted' if p['payment_id'] else 'Register PPDB sebelum enrollment')],f'ppdb-{pid}')
