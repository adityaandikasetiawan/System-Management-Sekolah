import os, subprocess, sys
from pathlib import Path

def test_finance_operations(tmp_path):
    script=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'unit-'+str(i)))
  db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(i,'N'+str(i),'Student '+str(i),'A','081234567890',i))
  db.execute('INSERT INTO invoices(id,student_id,period,fee_type,amount,discount,due_date,unit_id) VALUES(?,?,?,?,?,?,?,?)',(i,i,'2026-11','SPP',100000,10000,'2026-11-20',i))
 for i,role,unit,sid in [(1,'admin',1,None),(2,'admin_unit',2,None),(3,'parent',1,1),(4,'student',1,1),(5,'teacher',1,None),(6,'principal',1,None),(7,'tu',1,None),(8,'staff',1,None),(9,'librarian',1,None),(10,'counselor',1,None)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(i,role,hash_pw('secure-long-password'),role,unit,sid))
 db.execute('INSERT INTO guardian_students(user_id,student_id,unit_id) VALUES(3,1,1)')
H={}
for role in ['admin','admin_unit','parent','student','teacher','principal','tu','staff','librarian','counselor']:
 r=c.post('/auth/login',json={'username':role,'password':'secure-long-password'});assert r.status_code==200,r.text
 H[role]={'Authorization':'Bearer '+r.json()['access_token'],'Idempotency-Key':'test-key-123'}
base='/api/v1/finance/'
assert c.get(base+'ledger').status_code==401
for role,h in H.items():
 r=c.get(base+'ledger',headers=h)
 assert r.status_code==(200 if role in ('admin','admin_unit','tu','principal','parent','student') else 403),(role,r.text)
 if r.status_code==200:assert {x['id'] for x in r.json()['items']}==({'admin':{1,2},'admin_unit':{2}}.get(role,{1}))
p={'invoice_id':1,'amount':40000,'method':'cash','reference':'cash proof 1'}
for role in ('parent','student','teacher','principal','staff','librarian','counselor'):assert c.post(base+'manual-payments',json=p,headers=H[role]).status_code==403
assert c.post(base+'manual-payments',json=p,headers=H['admin_unit']).status_code==404
r=c.post(base+'manual-payments',json=p,headers=H['admin']);assert r.status_code==200,r.text
receipt=r.json();assert receipt['remaining_at_receipt']==50000 and receipt['snapshot']
with conn() as db:db.execute("UPDATE students SET name='New name' WHERE id=1")
assert c.get(base+'receipts/'+str(receipt['id']),headers=H['parent']).json()['student_name']=='Student 1'
r=c.post(base+'manual-payments',json=p,headers=H['admin']);assert r.json()['replayed'] and r.json()['id']==receipt['id']
assert c.post(base+'manual-payments',json=p|{'amount':1},headers=H['admin']).status_code==409
h=H['admin']|{'Idempotency-Key':'test-key-456'}
assert c.post(base+'manual-payments',json=p|{'amount':50001},headers=h).status_code==409
assert c.post(base+'manual-payments',json=p|{'amount':50000},headers=h).status_code==200
r=c.get(base+'ledger',headers=H['parent']);assert r.json()['outstanding']==0 and r.json()['items'][0]['status']=='paid'
for role in ('parent','student','admin','tu','principal'):assert c.get(base+'receipts/'+str(receipt['id']),headers=H[role]).json()['remaining_at_receipt']==50000
assert c.get(base+'receipts/'+str(receipt['id']),headers=H['admin_unit']).status_code==404
r=c.get(base+'receipts/'+str(receipt['id'])+'/pdf',headers=H['parent']);assert r.status_code==200 and r.content.startswith(b'%PDF')
assert c.get(base+'receipts/'+str(receipt['id'])+'/pdf',headers=H['admin_unit']).status_code==404
with conn() as db:assert db.execute('SELECT COUNT(*) FROM payments').fetchone()[0]==2
'''
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'finance.db')),capture_output=True,text=True)
    assert p.returncode==0,p.stdout+p.stderr
