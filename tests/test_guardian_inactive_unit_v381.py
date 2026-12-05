"""Verify guardian payment history is limited to linked children, including cross-unit siblings."""
import os, subprocess, sys, tempfile
from pathlib import Path

def test_guardian_inactive_child_unit():
 with tempfile.TemporaryDirectory() as d:
  script=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2,3):db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'unit-'+str(i)))
 for i,unit in ((1,1),(2,2),(3,3)):
  db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(i,'N'+str(i),'Student '+str(i),'A','081234567890',unit))
  db.execute('INSERT INTO invoices(id,student_id,period,fee_type,amount,discount,due_date,unit_id) VALUES(?,?,?,?,?,?,?,?)',(i,i,'2026-11','SPP',100000,0,'2026-11-20',unit))
  db.execute('INSERT INTO payments(id,invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(?,?,?,?,?,?,?)',(i,i,10000,'cash','RCPT-'+str(i),'2026-11-19',unit))
 db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(1,?,?,?,?,?)',('parent',hash_pw('secure-long-password'),'parent',1,1))
 db.execute('INSERT INTO guardian_students(user_id,student_id,unit_id) VALUES(1,1,1)')
 db.execute('INSERT INTO guardian_students(user_id,student_id,unit_id) VALUES(1,2,2)')
 db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(2,?,?,?,1)',('admin',hash_pw('secure-long-password'),'admin'))
 db.execute("INSERT INTO attendance(student_id,date,status,unit_id) VALUES(2,'2026-11-19','present',2)")
token=c.post('/auth/login',json={'username':'parent','password':'secure-long-password'}).json()['access_token']
h={'Authorization':'Bearer '+token}
r=c.get('/finance/payments',headers=h)
assert r.status_code==200,r.text
assert {x['invoice_id'] for x in r.json()}=={1,2},r.json()
r=c.get('/invoices',headers=h)
assert r.status_code==200,r.text
assert {x['id'] for x in r.json()}=={1,2},r.json()
admin=c.post('/auth/login',json={'username':'admin','password':'secure-long-password'}).json()['access_token']
a={'Authorization':'Bearer '+admin}
import finance_gateway as gw,os
from PIL import Image
from io import BytesIO
os.environ.update(SMS_FINANCE_SANDBOX_ENABLED='1',SMS_MIDTRANS_SANDBOX_SERVER_KEY='test-server')
calls=[]
def provider(method,path,key,payload=None):
 calls.append(method)
 return {'redirect_url':'https://app.sandbox.midtrans.com/snap/v2/vtweb/test'}
gw.provider=provider
image=BytesIO();Image.new('RGB',(20,20)).save(image,format='PNG')
base='/api/v1/finance/'
proof=lambda iid,key:c.post(base+'payment-proofs',params={'invoice_id':iid,'amount':1000},headers=h|{'Idempotency-Key':key,'X-Payment-Reference':key},content=image.getvalue())
r=proof(2,'prior-proof');assert r.status_code==200,r.text
pid=r.json()['id']
assert c.patch('/admin/units/2/operational-status',headers=a,json={'active':False}).status_code==200
assert {x['id'] for x in c.get('/invoices',headers=h).json()}=={1,2}
assert len(c.get('/attendance/2',headers=h).json())==1
assert c.get('/attendance/3',headers=h).status_code in (403,404)
assert proof(2,'blocked-proof').status_code==409
assert proof(3,'unlinked-proof').status_code==404
assert proof(2,'prior-proof').json()['replayed'] is True
assert proof(1,'active-proof').status_code==200
checkout=lambda iid,key:c.post(base+'gateway/sandbox/checkout',headers=h|{'Idempotency-Key':key},json={'invoice_id':iid,'amount':1000})
assert checkout(2,'blocked-checkout').status_code==409
assert checkout(3,'unlinked-checkout').status_code==404
assert calls==[]
assert checkout(1,'active-checkout').status_code==200
assert calls==['POST']
r=c.post(base+f'payment-proofs/{pid}/decision',headers=a,json={'decision':'approve','reason':'Verified prior transfer'});assert r.status_code==200,r.text
with conn() as db:
 assert db.execute('SELECT COUNT(*) FROM payments WHERE invoice_id=2').fetchone()[0]==2
 assert db.execute('SELECT COUNT(*) FROM finance_payment_proofs WHERE invoice_id=2').fetchone()[0]==1
 assert db.execute('PRAGMA foreign_key_check').fetchall()==[]
assert c.patch('/admin/units/1/operational-status',headers=a,json={'active':False}).status_code==200
assert c.get('/invoices',headers=h).status_code==401
assert c.post('/auth/login',json={'username':'parent','password':'secure-long-password'}).status_code==401
'''
  env=dict(os.environ,SMS_DB=str(Path(d)/'test.db'))
  p=subprocess.run([sys.executable,'-c',script],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,capture_output=True,text=True)
  assert p.returncode==0,p.stdout+'\n'+p.stderr
