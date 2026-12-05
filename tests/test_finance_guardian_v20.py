"""Verify guardian payment history is limited to linked children, including cross-unit siblings."""
import os, subprocess, sys, tempfile
from pathlib import Path

def test_parent_payment_history_cross_unit_and_unlinked_denied():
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
token=c.post('/auth/login',json={'username':'parent','password':'secure-long-password'}).json()['access_token']
h={'Authorization':'Bearer '+token}
r=c.get('/finance/payments',headers=h)
assert r.status_code==200,r.text
assert {x['invoice_id'] for x in r.json()}=={1,2},r.json()
r=c.get('/invoices',headers=h)
assert r.status_code==200,r.text
assert {x['id'] for x in r.json()}=={1,2},r.json()
'''
  env=dict(os.environ,SMS_DB=str(Path(d)/'test.db'))
  p=subprocess.run([sys.executable,'-c',script],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,capture_output=True,text=True)
  assert p.returncode==0,p.stdout+'\n'+p.stderr
