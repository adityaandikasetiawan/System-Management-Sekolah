import os, subprocess, sys, tempfile
from pathlib import Path

def test_guardian_revocation_persists_and_finance_scope():
    with tempfile.TemporaryDirectory() as d:
        env={**os.environ,'SMS_DB':str(Path(d)/'test.db')}
        cwd=Path(__file__).resolve().parents[1]/'backend'
        seed='''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'N1','Student','A','081234567890',1)")
 for i,r in [(1,'admin'),(2,'parent'),(3,'student')]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,1,?)',(i,'u'+str(i),hash_pw('password-123456'),r,None if i==1 else 1))
 db.execute('INSERT INTO guardian_students VALUES(2,1,1)')
 for i in (1,2):
  db.execute('INSERT INTO invoices(id,student_id,period,amount,due_date,unit_id) VALUES(?,1,?,1000,?,?)',(i,'2026-0'+str(i),'2026-12-01',i))
  db.execute('INSERT INTO payments(invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(?,100,?,?,?,?)',(i,'cash','R'+str(i),'2026-11-01',i))
def auth(i):return {'Authorization':'Bearer '+c.post('/auth/login',json={'username':'u'+str(i),'password':'password-123456'}).json()['access_token']}
for i in (2,3):
 h=auth(i)
 for url in ('/invoices','/finance/payments'):
  r=c.get(url,headers=h);assert r.status_code==200,r.text;assert len(r.json())==1,r.text;assert r.json()[0]['unit_id']==1
assert c.delete('/admin/guardians/2/students/1',headers=auth(1)).status_code==200
# emulate a stale legacy pointer from an older database
with conn() as db:db.execute('UPDATE users SET student_id=1 WHERE id=2')
'''
        restart='''
from main import app,conn
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:assert not db.execute('SELECT 1 FROM guardian_students WHERE user_id=2').fetchone()
h={'Authorization':'Bearer '+c.post('/auth/login',json={'username':'u2','password':'password-123456'}).json()['access_token']}
for url in ('/invoices','/finance/payments','/students'):
 r=c.get(url,headers=h);assert r.status_code==200 and r.json()==[],r.text
assert c.get('/admissions').status_code==401
'''
        for code in (seed,restart):
            p=subprocess.run([sys.executable,'-c',code],cwd=cwd,env=env,capture_output=True,text=True)
            assert p.returncode==0,p.stdout+p.stderr
