"""Opt-in Midtrans SNAP sandbox. Never writes sandbox transactions to real payments."""
import os,hashlib,hmac,secrets,re
from decimal import Decimal,InvalidOperation
from typing import Optional, Literal
from io import BytesIO
from fastapi.responses import Response
from urllib.parse import urlsplit
from fastapi import Header,HTTPException
from pydantic import BaseModel,Field
import httpx

class Checkout(BaseModel):
    invoice_id:int=Field(gt=0)
    amount:int=Field(gt=0,le=10**9,strict=True)
    channel:Literal["default","va","qris"]="default"
class Notification(BaseModel):
    order_id:str=Field(pattern=r'^BJTEST-[0-9a-f]{32}$')
    status_code:str=Field(max_length=10)
    gross_amount:str=Field(max_length=30)
    signature_key:str=Field(pattern=r'^[0-9a-fA-F]{128}$')

def credentials():
    key=os.getenv('SMS_MIDTRANS_SANDBOX_SERVER_KEY','')
    secret=os.getenv('SMS_MIDTRANS_SANDBOX_SIGNATURE_KEY',key)
    # Optional legacy override for existing test installations; Midtrans uses server key.
    if os.getenv('SMS_FINANCE_SANDBOX_ENABLED')!='1' or not key or not secret:raise HTTPException(503,'Sandbox disabled or not configured')
    return key,secret

def provider(method,path,key,payload=None):
    url=('https://app.sandbox.midtrans.com/snap/v1/transactions' if method=='POST' else 'https://api.sandbox.midtrans.com/v2/'+path+'/status')
    try:
        with httpx.Client(timeout=15,follow_redirects=False,trust_env=False) as client:
            r=client.request(method,url,auth=(key,''),json=payload if method=='POST' else None,headers={'Accept':'application/json'})
        if r.status_code==404 and method=='GET':return None
        if not 200<=r.status_code<300:raise HTTPException(502,'Sandbox provider rejected request; reconcile existing order before retry')
        result=r.json()
        if not isinstance(result,dict):raise ValueError()
        return result
    except (httpx.HTTPError,ValueError):raise HTTPException(502,'Sandbox provider unavailable; reconcile existing order before retry')

def register(app,conn,require,audit,now):
    with conn() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS finance_sandbox_orders(order_id TEXT PRIMARY KEY,invoice_id INTEGER NOT NULL REFERENCES invoices(id),actor_id INTEGER NOT NULL REFERENCES users(id),request_key TEXT NOT NULL,amount INTEGER NOT NULL,status TEXT NOT NULL,redirect_url TEXT,provider_transaction_id TEXT,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,UNIQUE(actor_id,request_key))''')
        if 'channel' not in {r['name'] for r in c.execute('PRAGMA table_info(finance_sandbox_orders)')}:
            c.execute("ALTER TABLE finance_sandbox_orders ADD COLUMN channel TEXT NOT NULL DEFAULT 'default'")
        c.execute("CREATE TABLE IF NOT EXISTS finance_sandbox_events(id INTEGER PRIMARY KEY,order_id TEXT NOT NULL REFERENCES finance_sandbox_orders(order_id),state TEXT NOT NULL,provider_transaction_id TEXT NOT NULL,created_at TEXT NOT NULL,UNIQUE(order_id,state,provider_transaction_id))")
    def check_invoice(c,u,iid):
        i=c.execute('SELECT i.*,COALESCE((SELECT SUM(p.amount) FROM finance_movements p WHERE p.invoice_id=i.id),0) paid FROM invoices i WHERE i.id=?',(iid,)).fetchone()
        if not i:raise HTTPException(404,'Invoice not found')
        allowed=u['role']=='admin' or (u['role']=='student' and u['student_id']==i['student_id']) or (u['role']=='parent' and c.execute('SELECT 1 FROM guardian_students WHERE user_id=? AND student_id=?',(u['id'],i['student_id'])).fetchone()) or (u['role']=='admin_unit' and u['unit_id']==i['unit_id'])
        if not allowed:raise HTTPException(404,'Invoice not found')
        return i
    def output(r):return {k:r[k] for k in ('order_id','invoice_id','amount','status','redirect_url','updated_at','channel')}|{'sandbox':True,'posts_to_ledger':False}
    @app.post('/api/v1/finance/gateway/sandbox/checkout')
    def checkout(data:Checkout,authorization:Optional[str]=Header(None),idempotency_key:str=Header(...,min_length=8,max_length=100)):
        u=require(authorization,['admin','admin_unit','parent','student']);key,_=credentials()
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');i=check_invoice(c,u,data.invoice_id)
            old=c.execute('SELECT * FROM finance_sandbox_orders WHERE actor_id=? AND request_key=?',(u['id'],idempotency_key)).fetchone()
            if old:
                if (old['invoice_id'],old['amount'],old['channel'])!=(data.invoice_id,data.amount,data.channel):raise HTTPException(409,'Idempotency key conflict')
                return output(old)
            row=c.execute('SELECT operational_active FROM units WHERE id=?',(i['unit_id'],)).fetchone()
            if row is not None and not row[0]:raise HTTPException(409,'Unit is operationally inactive')
            if data.amount>i['amount']-i['discount']-i['paid']:raise HTTPException(409,'Amount exceeds balance')
            order='BJTEST-'+secrets.token_hex(16)
            c.execute('INSERT INTO finance_sandbox_orders(order_id,invoice_id,actor_id,request_key,amount,status,created_at,updated_at,channel) VALUES(?,?,?,?,?,\'creating\',?,?,?)',(order,i['id'],u['id'],idempotency_key,data.amount,now(),now(),data.channel));audit(c,u,'create_sandbox_order','invoice',i['id'])
        # Only order and amount leave Baituljannah. No student identifiers or contact data.
        payload={'transaction_details':{'order_id':order,'gross_amount':data.amount}}
        if data.channel!='default':payload['enabled_payments']=['bank_transfer'] if data.channel=='va' else ['other_qris']
        result=provider('POST','',key,payload)
        redirect=result.get('redirect_url','');url=urlsplit(redirect) if isinstance(redirect,str) else urlsplit('')
        if url.scheme!='https' or url.netloc!='app.sandbox.midtrans.com' or not url.path.startswith('/snap/'):raise HTTPException(502,'Invalid sandbox checkout URL')
        with conn() as c:
            c.execute('UPDATE finance_sandbox_orders SET redirect_url=?,status=CASE WHEN status=\'creating\' THEN \'checkout_ready\' ELSE status END,updated_at=? WHERE order_id=?',(redirect,now(),order))
            return output(c.execute('SELECT * FROM finance_sandbox_orders WHERE order_id=?',(order,)).fetchone())
    def reconcile(order,key):
        with conn() as c:
            local=c.execute('SELECT * FROM finance_sandbox_orders WHERE order_id=?',(order,)).fetchone()
            if not local:raise HTTPException(404,'Sandbox order not found')
        result=provider('GET',order,key)
        if result is None:return output(local)
        try:amount=Decimal(str(result.get('gross_amount','')))
        except InvalidOperation:raise HTTPException(502,'Invalid sandbox amount')
        if not amount.is_finite() or amount!=local['amount'] or result.get('order_id')!=order or result.get('currency','IDR')!='IDR':raise HTTPException(409,'Sandbox status mismatch; manual reconciliation required')
        provider_id=result.get('transaction_id');status=result.get('transaction_status')
        if not isinstance(provider_id,str) or not provider_id or len(provider_id)>120:raise HTTPException(502,'Invalid provider transaction id')
        if status=='settlement' or (status=='capture' and result.get('fraud_status')=='accept'):state='settled_test'
        elif status in ('refund','partial_refund','chargeback','partial_chargeback'):state='review_refund_test'
        elif status=='expire':state='expired_test'
        elif status in ('deny','cancel','failure'):state='failed_test'
        else:state='pending_test'
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM finance_sandbox_orders WHERE order_id=?',(order,)).fetchone()
            if r['status']=='review_refund_test' or (r['status']=='settled_test' and state not in ('settled_test','review_refund_test')):return output(r)
            if r['provider_transaction_id'] and r['provider_transaction_id']!=provider_id:raise HTTPException(409,'Provider transaction identity mismatch')
            c.execute('INSERT OR IGNORE INTO finance_sandbox_events(order_id,state,provider_transaction_id,created_at) VALUES(?,?,?,?)',(order,state,provider_id,now()))
            if r['status']!=state or not r['provider_transaction_id']:c.execute('UPDATE finance_sandbox_orders SET status=?,provider_transaction_id=?,updated_at=? WHERE order_id=?',(state,provider_id,now(),order))
            return output(c.execute('SELECT * FROM finance_sandbox_orders WHERE order_id=?',(order,)).fetchone())
    @app.get('/api/v1/finance/gateway/sandbox/orders')
    def orders(authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','parent','student']);credentials()
        with conn() as c:
            from finance_payment_review import scope
            w,a=scope(u);rows=c.execute(f'SELECT o.* FROM finance_sandbox_orders o JOIN invoices i ON i.id=o.invoice_id WHERE {w} ORDER BY o.created_at DESC LIMIT 200',a).fetchall();out=[]
            for row in rows:
                try:check_invoice(c,u,row['invoice_id'])
                except HTTPException:continue
                out.append(output(row))
            return out
    @app.post('/api/v1/finance/gateway/sandbox/orders/{order_id}/reconcile')
    def sync(order_id:str,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','parent','student']);key,_=credentials()
        if not re.fullmatch(r'BJTEST-[0-9a-f]{32}',order_id):raise HTTPException(404,'Sandbox order not found')
        with conn() as c:
            row=c.execute('SELECT * FROM finance_sandbox_orders WHERE order_id=?',(order_id,)).fetchone()
            if not row:raise HTTPException(404,'Sandbox order not found')
            check_invoice(c,u,row['invoice_id'])
        return reconcile(order_id,key)
    @app.post('/api/v1/finance/gateway/sandbox/webhook')
    def webhook(data:Notification):
        key,secret=credentials();expected=hashlib.sha512((data.order_id+data.status_code+data.gross_amount+secret).encode()).hexdigest()
        if not hmac.compare_digest(expected,data.signature_key.lower()):raise HTTPException(403,'Invalid signature')
        # Signature does not cover every webhook field; fetch authoritative status independently.
        return reconcile(data.order_id,key)

    @app.get('/api/v1/finance/gateway/sandbox/orders/{order_id}/receipt.pdf')
    def test_receipt(order_id:str,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','parent','student'])
        with conn() as c:
            r=c.execute('SELECT * FROM finance_sandbox_orders WHERE order_id=?',(order_id,)).fetchone()
            if not r:raise HTTPException(404,'Sandbox order not found')
            check_invoice(c,u,r['invoice_id'])
            if r['status']!='settled_test':raise HTTPException(409,'Only settled test orders have receipts')
            fields=[('Order',r['order_id']),('Invoice',r['invoice_id']),('Amount IDR',r['amount']),('Provider transaction',r['provider_transaction_id']),('Updated',r['updated_at'])]
        return make_pdf('SANDBOX - NOT PROOF OF REAL PAYMENT',fields,'sandbox-'+order_id)

def make_pdf(title,fields,filename):
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from xml.sax.saxutils import escape
    b=BytesIO();styles=getSampleStyleSheet();story=[Paragraph('BAITULJANNAH',styles['Title']),Paragraph(escape(title),styles['Heading2']),Spacer(1,12)]
    for label,value in fields:story.append(Paragraph(escape(str(label)+': '+str(value)),styles['Normal']))
    SimpleDocTemplate(b).build(story)
    return Response(b.getvalue(),media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="{filename}.pdf"','Cache-Control':'no-store'})
