"""Manual payment ledger; no external gateway or settlement assertion."""
from typing import Optional, Literal
from datetime import date
from academic_teaching import school_today
import secrets, json
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field

READ=['admin','admin_unit','tu','principal','parent','student']
WRITE=['admin','admin_unit','tu']
class RecordPayment(BaseModel):
    invoice_id:int=Field(gt=0)
    amount:int=Field(gt=0,le=10**12,strict=True)
    method:Literal['cash','bank_transfer']
    reference:str=Field(min_length=1,max_length=120)


def register(app,conn,require,audit,now):
    with conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS finance_payment_requests(actor_id INTEGER NOT NULL,request_key TEXT NOT NULL,payment_id INTEGER NOT NULL UNIQUE,reference TEXT NOT NULL,PRIMARY KEY(actor_id,request_key),FOREIGN KEY(payment_id) REFERENCES payments(id))')
        c.execute('CREATE TABLE IF NOT EXISTS finance_receipt_snapshots(payment_id INTEGER PRIMARY KEY REFERENCES payments(id),payload TEXT NOT NULL)')
    def scope(u,alias='i'):
        if u['role']=='admin':return '1=1',[]
        if u['role']=='student':return f'{alias}.student_id=?',[u['student_id']]
        if u['role']=='parent':return f'EXISTS(SELECT 1 FROM guardian_students g WHERE g.user_id=? AND g.student_id={alias}.student_id)',[u['id']]
        return f'{alias}.unit_id=?',[u['unit_id']]
    def receipt(c,u,pid):
        where,args=scope(u)
        r=c.execute(f'''SELECT p.id,p.receipt_no,p.amount,p.method,p.created_at,i.id invoice_id,i.student_id,i.unit_id,i.period,i.fee_type,i.amount-i.discount billed,s.name student_name,COALESCE((SELECT SUM(p2.amount) FROM finance_movements p2 WHERE p2.invoice_id=i.id AND p2.created_at<=p.created_at),0) paid_at_receipt FROM payments p JOIN invoices i ON i.id=p.invoice_id JOIN students s ON s.id=i.student_id WHERE p.id=? AND {where}''',[pid,*args]).fetchone()
        if not r:raise HTTPException(404,'Receipt not found')
        snapshot=c.execute('SELECT payload FROM finance_receipt_snapshots WHERE payment_id=?',(pid,)).fetchone()
        adjusted=c.execute('SELECT COALESCE(SUM(amount),0) FROM finance_payment_adjustments WHERE payment_id=?',(pid,)).fetchone()[0]
        state={'adjusted_amount':adjusted,'net_payment':r['amount']-adjusted,'payment_status':'reversed_or_refunded' if adjusted==r['amount'] else 'partially_refunded' if adjusted else 'recorded'}
        if snapshot:return json.loads(snapshot['payload'])|{'snapshot':True}|state
        return dict(r)|{'remaining_at_receipt':r['billed']-r['paid_at_receipt'],'snapshot':False}|state
    @app.get('/api/v1/finance/ledger')
    def ledger(period:Optional[str]=None,authorization:Optional[str]=Header(None)):
        u=require(authorization,READ);where,args=scope(u)
        if period:where+=' AND i.period=?';args.append(period)
        with conn() as c:
            rows=[dict(r) for r in c.execute(f'''SELECT i.id,i.student_id,s.name student_name,i.unit_id,i.period,i.fee_type,i.amount,i.discount,i.due_date,COALESCE(SUM(p.amount),0) paid FROM invoices i JOIN students s ON s.id=i.student_id LEFT JOIN finance_movements p ON p.invoice_id=i.id WHERE {where} GROUP BY i.id ORDER BY i.due_date,i.id''',args)]
        for r in rows:
            r['balance']=r['amount']-r['discount']-r['paid'];r['status']='paid' if r['balance']==0 else 'overdue' if r['due_date']<school_today().isoformat() else 'partial' if r['paid'] else 'unpaid'
        return {'items':rows,'billed':sum(r['amount']-r['discount'] for r in rows),'paid':sum(r['paid'] for r in rows),'outstanding':sum(r['balance'] for r in rows)}
    @app.post('/api/v1/finance/manual-payments')
    def record(data:RecordPayment,authorization:Optional[str]=Header(None),idempotency_key:str=Header(...,min_length=8,max_length=100)):
        u=require(authorization,WRITE);where,args=scope(u)
        if idempotency_key.startswith('proof:'):raise HTTPException(422,'Reserved idempotency key prefix')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            i=c.execute(f'SELECT i.* FROM invoices i WHERE i.id=? AND {where}',[data.invoice_id,*args]).fetchone()
            if not i:raise HTTPException(404,'Invoice not found')
            prior=c.execute('SELECT r.*,p.invoice_id,p.amount,p.method FROM finance_payment_requests r JOIN payments p ON p.id=r.payment_id WHERE r.actor_id=? AND r.request_key=?',(u['id'],idempotency_key)).fetchone()
            if prior:
                if (prior['invoice_id'],prior['amount'],prior['method'],prior['reference'])!=(data.invoice_id,data.amount,data.method,data.reference):raise HTTPException(409,'Idempotency key already used for different payment')
                return receipt(c,u,prior['payment_id'])|{'replayed':True}
            row=c.execute('SELECT operational_active FROM units WHERE id=?',(i['unit_id'],)).fetchone()
            if row is not None and not row[0]:raise HTTPException(409,'Unit is operationally inactive')
            if data.method=='bank_transfer' and c.execute('SELECT 1 FROM finance_payment_requests r JOIN payments p ON p.id=r.payment_id WHERE p.invoice_id=? AND r.reference=?',(i['id'],data.reference)).fetchone():raise HTTPException(409,'Reference already recorded')
            paid=c.execute('SELECT COALESCE(SUM(amount),0) FROM finance_movements WHERE invoice_id=?',(i['id'],)).fetchone()[0]
            if data.amount>i['amount']-i['discount']-paid:raise HTTPException(409,'Amount exceeds balance')
            p=c.execute('INSERT INTO payments(invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(?,?,?,?,?,?)',(i['id'],data.amount,data.method,'RCPT-'+secrets.token_hex(12).upper(),now(),i['unit_id']))
            c.execute('INSERT INTO finance_payment_requests VALUES(?,?,?,?)',(u['id'],idempotency_key,p.lastrowid,data.reference));audit(c,u,'create','payment',p.lastrowid)
            payload=receipt(c,u,p.lastrowid);payload['snapshot']=True
            c.execute('INSERT INTO finance_receipt_snapshots VALUES(?,?)',(p.lastrowid,json.dumps(payload)))
            return payload|{'replayed':False}
    app.state.record_finance_payment=record
    @app.get('/api/v1/finance/receipts/{payment_id}')
    def get_receipt(payment_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,READ)
        with conn() as c:return receipt(c,u,payment_id)

    @app.get('/api/v1/finance/receipts/{payment_id}/pdf')
    def receipt_pdf(payment_id:int,authorization:Optional[str]=Header(None)):
        from fastapi.responses import Response
        from io import BytesIO
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet
        from xml.sax.saxutils import escape
        u=require(authorization,READ)
        with conn() as c:r=receipt(c,u,payment_id)
        b=BytesIO(); styles=getSampleStyleSheet()
        story=[Paragraph('BAITULJANNAH | KUITANSI',styles['Title']),Spacer(1,12)]
        for label,key in [('Nomor','receipt_no'),('Siswa','student_name'),('Jenis biaya','fee_type'),('Periode','period'),('Tanggal','created_at'),('Metode','method'),('Pembayaran (IDR)','amount'),('Sisa tagihan saat terbit (IDR)','remaining_at_receipt'),('Penyesuaian (IDR)','adjusted_amount'),('Status terkini','payment_status')]:
            story.append(Paragraph(escape(label+': '+str(r[key])),styles['Normal']))
        SimpleDocTemplate(b).build(story)
        return Response(b.getvalue(),media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="receipt-{payment_id}.pdf"','Cache-Control':'no-store'})
