import os, subprocess, sys
from pathlib import Path

def test_payment_review_and_adjustments(tmp_path):
    script=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from PIL import Image
from io import BytesIO
from datetime import datetime,timezone,timedelta
c=TestClient(app)
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'u'+str(i)))
  db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(i,'N'+str(i),'Student '+str(i),'A','081234567890',i))
  db.execute('INSERT INTO invoices(id,student_id,period,fee_type,amount,discount,due_date,unit_id) VALUES(?,?,?,?,?,?,?,?)',(i,i,'2026-11','SPP',100000,10000,'2026-11-20',i))
 for i,role,unit,sid in [(1,'admin',1,None),(2,'admin_unit',2,None),(3,'parent',1,1),(4,'student',1,1),(5,'teacher',1,None),(6,'principal',1,None),(7,'tu',1,None),(8,'staff',1,None),(9,'librarian',1,None),(10,'counselor',1,None)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(i,role,hash_pw('secure-long-password'),role,unit,sid))
 db.execute('INSERT INTO guardian_students(user_id,student_id,unit_id) VALUES(3,1,1)')
H={}
for role in ['admin','admin_unit','parent','student','teacher','principal','tu','staff','librarian','counselor']:
 r=c.post('/auth/login',json={'username':role,'password':'secure-long-password'});assert r.status_code==200,r.text
 H[role]={'Authorization':'Bearer '+r.json()['access_token']}
base='/api/v1/finance/'
url=base+'payment-proofs?invoice_id=1&amount=40000'
b=BytesIO();Image.new('RGB',(16,16),'blue').save(b,'PNG');img=b.getvalue()
def upload(role,key,ref='BANK-123',data=img,link=url):
 return c.post(link,content=data,headers=H[role]|{'Idempotency-Key':key,'X-Payment-Reference':ref,'Content-Type':'application/octet-stream'})
assert c.get(base+'payment-proofs').status_code==401
for role in H:
 r=c.get(base+'payment-proofs',headers=H[role]);assert r.status_code==(200 if role in ['admin','admin_unit','tu','principal','parent','student'] else 403),(role,r.text)
assert upload('teacher','upload-123').status_code==403
assert upload('admin_unit','upload-123').status_code==404
assert upload('parent','upload-invalid',data=b'<svg/>').status_code==422
assert upload('parent','upload-huge',data=b'x'*(2*1024*1024+1)).status_code==413
r=upload('parent','upload-123');assert r.status_code==200,r.text
q=r.json();qid=q['id'];assert q['status']=='pending' and 'image' not in q and 'digest' not in q
assert upload('parent','upload-123').json()['replayed']
assert upload('parent','upload-456').status_code==409
assert upload('parent','upload-123',ref='OTHER').status_code==409
assert c.get(base+'ledger',headers=H['parent']).json()['paid']==0
for role in ('admin','parent','student','principal','tu'):
 r=c.get(base+f'payment-proofs/{qid}/image',headers=H[role]);assert r.status_code==200 and r.content.startswith(b'\xff\xd8'),(role,r.status_code)
assert c.get(base+f'payment-proofs/{qid}/image',headers=H['admin_unit']).status_code==404
assert c.get(base+f'payment-proofs/{qid}/image',headers=H['teacher']).status_code==403
assert c.get(base+f'payment-proofs/{qid}/image').status_code==401
path=base+f'payment-proofs/{qid}/decision';d={'decision':'approve','reason':'Bank statement matched'}
assert c.post(path,json=d,headers=H['parent']).status_code==403
assert c.post(path,json=d,headers=H['admin_unit']).status_code==404
r=c.post(path,json=d,headers=H['tu']);assert r.status_code==200,r.text
pid=r.json()['payment_id'];assert c.post(path,json=d,headers=H['tu']).json()['replayed']
assert c.get(base+'ledger',headers=H['parent']).json()['paid']==40000
assert c.get(base+f'receipts/{pid}',headers=H['parent']).json()['remaining_at_receipt']==50000
assert c.get(base+f'receipts/{pid}/pdf',headers=H['parent']).status_code==200
# Proof cannot be approved by its own submitter. Rejected proof does not post money.
b=BytesIO();Image.new('RGB',(16,16),'green').save(b,'PNG');img2=b.getvalue()
r=upload('tu','upload-self',ref='BANK-456',data=img2);assert r.status_code==200,r.text
q2=r.json()['id'];p2=base+f'payment-proofs/{q2}/decision'
assert c.post(p2,json=d,headers=H['tu']).status_code==403
assert c.post(p2,json={'decision':'reject','reason':'Bank not matched'},headers=H['admin']).status_code==200
assert c.get(base+'ledger',headers=H['parent']).json()['paid']==40000
# Same verified reference cannot post again via direct bank transfer.
assert c.post(base+'manual-payments',json={'invoice_id':1,'amount':1000,'method':'bank_transfer','reference':'BANK-123'},headers=H['admin']|{'Idempotency-Key':'duplicate-bank'}).status_code==409
# Partial refund, retry, rejected excess, and full reversal of a second payment.
adj=base+f'payments/{pid}/adjustments';a={'kind':'refund','amount':10000,'reason':'Refund completed','reference':'REFUND-1'}
assert c.post(adj,json=a,headers=H['tu']|{'Idempotency-Key':'refund-123'}).status_code==403
assert c.post(adj,json=a,headers=H['admin_unit']|{'Idempotency-Key':'refund-123'}).status_code==404
h=H['admin']|{'Idempotency-Key':'refund-123'}
r=c.post(adj,json=a,headers=h);assert r.status_code==200,r.text
assert c.post(adj,json=a,headers=h).json()['replayed']
assert c.post(adj,json=a|{'amount':30001},headers=H['admin']|{'Idempotency-Key':'refund-456'}).status_code==409
assert c.get(base+'ledger',headers=H['parent']).json()['outstanding']==60000
assert c.get('/finance/summary',headers=H['admin']).json()['paid']==30000
r=c.get(base+f'receipts/{pid}',headers=H['parent']).json();assert r['payment_status']=='partially_refunded' and r['adjusted_amount']==10000 and r['remaining_at_receipt']==50000
assert c.get(base+f'receipts/{pid}/pdf',headers=H['parent']).status_code==200
assert c.get(adj,headers=H['parent']).json()[0]['amount']==10000
aid=c.get(adj,headers=H['parent']).json()[0]['id']
assert c.get(base+f'adjustments/{aid}/pdf',headers=H['parent']).content.startswith(b'%PDF')
assert c.get(base+f'adjustments/{aid}/pdf',headers=H['admin_unit']).status_code==404
assert c.get(adj,headers=H['admin_unit']).status_code==404
# Legacy endpoint accepts keyed retry, returning same payment.
h=H['admin']|{'Idempotency-Key':'legacy-123'};p={'invoice_id':1,'amount':60000,'method':'cash'}
r=c.post('/payments',json=p,headers=h);assert r.status_code==200,r.text
pid2=r.json()['id'];assert c.post('/payments',json=p,headers=h).json()['id']==pid2
assert c.post('/payments',json=p|{'amount':1},headers=h).status_code==409
assert c.get(base+'ledger',headers=H['parent']).json()['outstanding']==0
r=c.post(base+f'payments/{pid2}/adjustments',json={'kind':'reversal','amount':60000,'reason':'Duplicate entry corrected','reference':'REV-123'},headers=H['admin']|{'Idempotency-Key':'reverse-123'});assert r.status_code==200,r.text
assert c.get(base+'ledger',headers=H['parent']).json()['outstanding']==60000
assert c.get(base+f'receipts/{pid2}',headers=H['parent']).json()['payment_status']=='reversed_or_refunded'
rows=c.get('/finance/payments',headers=H['parent']).json();assert sum(x['amount'] for x in rows)==30000 and {x['movement_type'] for x in rows}=={'payment','refund','reversal'}
today=(datetime.now(timezone.utc)+timedelta(hours=7)).date().isoformat();url=base+f'cash-report?starts={today}&ends={today}'
r=c.get(url,headers=H['admin']);assert r.status_code==200 and r.json()['total']==30000,r.text
r=c.get(url.replace('cash-report?','cash-report.xlsx?'),headers=H['admin']);assert r.status_code==200 and r.content.startswith(b'PK')
# Concurrent adjustments against the same original payment cannot both exceed remaining amount.
from concurrent.futures import ThreadPoolExecutor
payload={'kind':'refund','amount':20000,'reason':'Concurrent refund check','reference':'REF-RACE'}
def attempt(n):
 return c.post(adj,json=payload|{'reference':'REF-RACE-'+str(n)},headers=H['admin']|{'Idempotency-Key':'race-refund-'+str(n)}).status_code
with ThreadPoolExecutor(max_workers=2) as executor: statuses=sorted(executor.map(attempt,[1,2]))
assert statuses==[200,409],statuses
assert c.get(base+'ledger',headers=H['parent']).json()['paid']==10000
with conn() as db:
 assert db.execute('SELECT count(*) FROM payments').fetchone()[0]==2
 assert db.execute('SELECT count(*) FROM finance_payment_adjustments').fetchone()[0]==3
 assert db.execute('PRAGMA foreign_key_check').fetchall()==[]
'''
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'finance.db')),capture_output=True,text=True)
    assert p.returncode==0,p.stdout+p.stderr
