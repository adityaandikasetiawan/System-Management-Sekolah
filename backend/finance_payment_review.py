"""Private proof storage, manual bank verification and append-only payment adjustments."""
import hashlib, secrets, json, warnings
from io import BytesIO
from typing import Optional, Literal
from fastapi import Header, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from PIL import Image, ImageOps

READ=['admin','admin_unit','tu','principal','parent','student']
REVIEW=['admin','admin_unit','tu']
ADMIN=['admin','admin_unit']
BASE='/api/v1/finance/'
MAX_BYTES=2*1024*1024
class Decision(BaseModel):
    decision:Literal['approve','reject']
    reason:str=Field(min_length=3,max_length=300)
class Adjustment(BaseModel):
    kind:Literal['reversal','refund']
    amount:int=Field(gt=0,le=10**12,strict=True)
    reason:str=Field(min_length=3,max_length=300)
    reference:str=Field(min_length=3,max_length=120)

def scope(u,alias='i'):
    if u['role']=='admin':return '1=1',[]
    if u['role']=='student':return f'{alias}.student_id=?',[u['student_id']]
    if u['role']=='parent':return f'EXISTS(SELECT 1 FROM guardian_students g WHERE g.user_id=? AND g.student_id={alias}.student_id)',[u['id']]
    return f'{alias}.unit_id=?',[u['unit_id']]

def init(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS finance_payment_proofs(id INTEGER PRIMARY KEY, invoice_id INTEGER NOT NULL REFERENCES invoices(id), submitted_by INTEGER NOT NULL REFERENCES users(id), request_key TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount>0), reference TEXT NOT NULL, image BLOB NOT NULL, digest TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')), created_at TEXT NOT NULL, reviewed_by INTEGER REFERENCES users(id), reviewed_at TEXT, reason TEXT, payment_id INTEGER UNIQUE REFERENCES payments(id), UNIQUE(submitted_by,request_key));
    CREATE TABLE IF NOT EXISTS finance_payment_adjustments(id INTEGER PRIMARY KEY, payment_id INTEGER NOT NULL REFERENCES payments(id), actor_id INTEGER NOT NULL REFERENCES users(id), request_key TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('refund','reversal')), amount INTEGER NOT NULL CHECK(amount>0), reason TEXT NOT NULL, reference TEXT NOT NULL, receipt_no TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, UNIQUE(actor_id,request_key));
    CREATE INDEX IF NOT EXISTS finance_adjustment_payment ON finance_payment_adjustments(payment_id);
    CREATE INDEX IF NOT EXISTS finance_proof_invoice ON finance_payment_proofs(invoice_id,status);
    CREATE VIEW IF NOT EXISTS finance_movements AS SELECT id,invoice_id,amount,method,receipt_no,created_at,unit_id,'payment' movement_type,id payment_id FROM payments UNION ALL SELECT -a.id,p.invoice_id,-a.amount,p.method,a.receipt_no,a.created_at,p.unit_id,a.kind,p.id FROM finance_payment_adjustments a JOIN payments p ON p.id=a.payment_id;''')

def clean_image(raw):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as img:
                if img.format not in ('JPEG','PNG') or img.width*img.height>8_000_000 or getattr(img,'n_frames',1)!=1:raise ValueError()
                img.load();img=ImageOps.exif_transpose(img).convert('RGB');img.thumbnail((2400,2400));out=BytesIO();img.save(out,format='JPEG',quality=85)
                if out.tell()>MAX_BYTES:raise ValueError()
                return out.getvalue()
    except (OSError,ValueError,Image.DecompressionBombError,Image.DecompressionBombWarning):raise HTTPException(422,'Only valid single-frame JPEG/PNG images up to 8 megapixels are supported')

def register(app,conn,require,audit,now):
    with conn() as c:init(c)
    def invoice(c,u,iid):
        w,a=scope(u);r=c.execute(f'SELECT i.* FROM invoices i WHERE i.id=? AND {w}',[iid,*a]).fetchone()
        if not r:raise HTTPException(404,'Invoice not found')
        return r
    def remaining(c,i):return i['amount']-i['discount']-c.execute('SELECT COALESCE(SUM(amount),0) FROM finance_movements WHERE invoice_id=?',(i['id'],)).fetchone()[0]
    def proof(c,u,pid):
        w,a=scope(u);r=c.execute(f'SELECT q.* FROM finance_payment_proofs q JOIN invoices i ON i.id=q.invoice_id WHERE q.id=? AND {w}',[pid,*a]).fetchone()
        if not r:raise HTTPException(404,'Proof not found')
        return r
    def output(r):return {k:r[k] for k in r.keys() if k not in ('image','digest','request_key')}
    @app.post(BASE+'payment-proofs')
    async def upload(request:Request,invoice_id:int,amount:int,authorization:Optional[str]=Header(None),idempotency_key:str=Header(...,min_length=8,max_length=100),reference:str=Header(...,alias="X-Payment-Reference",min_length=3,max_length=120)):
        u=require(authorization,['admin','admin_unit','tu','parent','student'])
        if not 0<amount<=10**12 or not 3<=len(reference.strip())<=120:raise HTTPException(422,'Invalid amount or reference')
        with conn() as c:invoice(c,u,invoice_id)
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>MAX_BYTES:raise HTTPException(413,'Proof maximum 2 MiB')
            raw.extend(chunk)
        digest=hashlib.sha256(raw).hexdigest();image=clean_image(raw)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');i=invoice(c,u,invoice_id)
            old=c.execute('SELECT * FROM finance_payment_proofs WHERE submitted_by=? AND request_key=?',(u['id'],idempotency_key)).fetchone()
            if old:
                if (old['invoice_id'],old['amount'],old['reference'],old['digest'])!=(invoice_id,amount,reference.strip(),digest):raise HTTPException(409,'Idempotency conflict')
                return output(old)|{'replayed':True}
            from main import unit_operational
            if not unit_operational(c,i['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
            if amount>remaining(c,i):raise HTTPException(409,'Amount exceeds balance')
            if c.execute("SELECT 1 FROM finance_payment_proofs WHERE invoice_id=? AND status IN ('pending','approved') AND (digest=? OR reference=?)",(invoice_id,digest,reference.strip())).fetchone():raise HTTPException(409,'Duplicate proof or reference')
            r=c.execute('INSERT INTO finance_payment_proofs(invoice_id,submitted_by,request_key,amount,reference,image,digest,created_at) VALUES(?,?,?,?,?,?,?,?)',(invoice_id,u['id'],idempotency_key,amount,reference.strip(),image,digest,now()));audit(c,u,'submit','finance_payment_proof',r.lastrowid)
            return output(proof(c,u,r.lastrowid))|{'replayed':False}
    @app.get(BASE+'payment-proofs')
    def list_proofs(authorization:Optional[str]=Header(None)):
        u=require(authorization,READ);w,a=scope(u)
        with conn() as c:return [dict(r) for r in c.execute(f'SELECT q.id,q.invoice_id,q.amount,q.reference,q.status,q.created_at,q.reviewed_at,q.reason,q.payment_id FROM finance_payment_proofs q JOIN invoices i ON i.id=q.invoice_id WHERE {w} ORDER BY q.id DESC LIMIT 200',a)]
    @app.get(BASE+'payment-proofs/{proof_id}/image')
    def preview(proof_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,READ)
        with conn() as c:return Response(proof(c,u,proof_id)['image'],media_type='image/jpeg',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Disposition':'inline; filename="payment-proof.jpg"'})
    @app.post(BASE+'payment-proofs/{proof_id}/decision')
    def decision(proof_id:int,data:Decision,authorization:Optional[str]=Header(None)):
        u=require(authorization,REVIEW)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');q=proof(c,u,proof_id);i=invoice(c,u,q['invoice_id']);status='approved' if data.decision=='approve' else 'rejected'
            if q['status']!='pending':
                if q['status']==status and q['reason']==data.reason:return output(q)|{'replayed':True}
                raise HTTPException(409,'Proof already decided')
            if q['submitted_by']==u['id']:raise HTTPException(403,'Reviewer must differ from submitter')
            pid=None
            if status=='approved':
                if q['amount']>remaining(c,i):raise HTTPException(409,'Amount exceeds current balance')
                # Reference is recorded in the shared manual-payment request journal.
                if c.execute('SELECT 1 FROM finance_payment_requests r JOIN payments p ON p.id=r.payment_id WHERE p.invoice_id=? AND r.reference=?',(i['id'],q['reference'])).fetchone():raise HTTPException(409,'Reference already recorded')
                p=c.execute('INSERT INTO payments(invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(?,?,?,?,?,?)',(i['id'],q['amount'],'bank_transfer','RCPT-'+secrets.token_hex(12).upper(),now(),i['unit_id']));pid=p.lastrowid
                c.execute('INSERT INTO finance_payment_requests VALUES(?,?,?,?)',(u['id'],'proof:'+str(proof_id),pid,q['reference']))
                name=c.execute('SELECT name FROM students WHERE id=?',(i['student_id'],)).fetchone()[0];balance=remaining(c,i);p=c.execute('SELECT * FROM payments WHERE id=?',(pid,)).fetchone()
                payload=dict(p)|{'student_id':i['student_id'],'student_name':name,'period':i['period'],'fee_type':i['fee_type'],'billed':i['amount']-i['discount'],'paid_at_receipt':i['amount']-i['discount']-balance,'remaining_at_receipt':balance,'snapshot':True}
                c.execute('INSERT INTO finance_receipt_snapshots VALUES(?,?)',(pid,json.dumps(payload)));audit(c,u,'create','payment',pid)
            c.execute('UPDATE finance_payment_proofs SET status=?,reviewed_by=?,reviewed_at=?,reason=?,payment_id=? WHERE id=?',(status,u['id'],now(),data.reason,pid,proof_id));audit(c,u,status,'finance_payment_proof',proof_id)
            return output(proof(c,u,proof_id))|{'replayed':False}
    @app.post(BASE+'payments/{payment_id}/adjustments')
    def adjust(payment_id:int,data:Adjustment,authorization:Optional[str]=Header(None),idempotency_key:str=Header(...,min_length=8,max_length=100)):
        u=require(authorization,ADMIN)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');p=c.execute('SELECT * FROM payments WHERE id=?',(payment_id,)).fetchone()
            if not p:raise HTTPException(404,'Payment not found')
            invoice(c,u,p['invoice_id'])
            old=c.execute('SELECT * FROM finance_payment_adjustments WHERE actor_id=? AND request_key=?',(u['id'],idempotency_key)).fetchone()
            if old:
                if tuple(old[k] for k in ('payment_id','kind','amount','reason','reference'))!=(payment_id,data.kind,data.amount,data.reason,data.reference):raise HTTPException(409,'Idempotency conflict')
                return output(old)|{'replayed':True}
            if p['method'] not in ('cash','bank_transfer'):raise HTTPException(409,'External payment requires provider reconciliation')
            used=c.execute('SELECT COALESCE(SUM(amount),0) FROM finance_payment_adjustments WHERE payment_id=?',(payment_id,)).fetchone()[0]
            if data.amount>p['amount']-used or (data.kind=='reversal' and (used or data.amount!=p['amount'])):raise HTTPException(409,'Adjustment exceeds refundable amount or is not a full reversal')
            if c.execute('SELECT 1 FROM finance_payment_adjustments WHERE payment_id=? AND reference=?',(payment_id,data.reference)).fetchone():raise HTTPException(409,'Duplicate adjustment reference')
            r=c.execute('INSERT INTO finance_payment_adjustments(payment_id,actor_id,request_key,kind,amount,reason,reference,receipt_no,created_at) VALUES(?,?,?,?,?,?,?,?,?)',(payment_id,u['id'],idempotency_key,data.kind,data.amount,data.reason,data.reference,'ADJ-'+secrets.token_hex(12).upper(),now()));audit(c,u,data.kind,'payment',payment_id)
            return output(c.execute('SELECT * FROM finance_payment_adjustments WHERE id=?',(r.lastrowid,)).fetchone())|{'replayed':False}
    @app.get(BASE+'payments/{payment_id}/adjustments')
    def adjustments(payment_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,READ)
        with conn() as c:
            p=c.execute('SELECT * FROM payments WHERE id=?',(payment_id,)).fetchone()
            if not p:raise HTTPException(404,'Payment not found')
            invoice(c,u,p['invoice_id']);return [output(r) for r in c.execute('SELECT * FROM finance_payment_adjustments WHERE payment_id=? ORDER BY id',(payment_id,))]

    @app.get(BASE+'adjustments/{adjustment_id}/pdf')
    def adjustment_pdf(adjustment_id:int,authorization:Optional[str]=Header(None)):
        from finance_gateway import make_pdf
        u=require(authorization,READ)
        with conn() as c:
            r=c.execute('SELECT a.*,p.invoice_id,p.receipt_no original_receipt FROM finance_payment_adjustments a JOIN payments p ON p.id=a.payment_id WHERE a.id=?',(adjustment_id,)).fetchone()
            if not r:raise HTTPException(404,'Adjustment not found')
            invoice(c,u,r['invoice_id'])
            fields=[('Nomor dokumen',r['receipt_no']),('Kuitansi asli',r['original_receipt']),('Invoice',r['invoice_id']),('Jenis',r['kind']),('Nominal IDR',r['amount']),('Referensi',r['reference']),('Alasan',r['reason']),('Dicatat pada',r['created_at'])]
        return make_pdf('CATATAN PENYESUAIAN - bukan instruksi transfer bank',fields,'adjustment-'+str(adjustment_id))
