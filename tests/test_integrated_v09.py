import os, tempfile, subprocess, sys
from pathlib import Path

def test_end_to_end_school_workflow_and_unit_isolation():
 with tempfile.TemporaryDirectory() as d:
  env=dict(os.environ,SMS_DB=str(Path(d)/'test.db'),SMS_BOOTSTRAP_KEY='secret-test-bootstrap',SMS_COOKIE_SECURE='0')
  code=r'''
from main import app
from fastapi.testclient import TestClient
c=TestClient(app)
assert c.post('/setup?username=admin&password=long-test-password',headers={'X-Bootstrap-Key':'secret-test-bootstrap'}).status_code==200
r=c.post('/auth/browser/login',json={'username':'admin','password':'long-test-password'})
assert r.status_code==200,r.text
h={'X-CSRF-Token':r.json()['csrf_token']}
for name,slug in [('Unit Satu','unit-satu'),('Unit Dua','unit-dua')]:
 r=c.post('/admin/units',json={'name':name,'slug':slug,'title':name,'published':True},headers=h);assert r.status_code==200,r.text
r=c.post('/academic/classes',json={'name':'1A','school_year':'2026/2027','unit_id':1},headers=h);assert r.status_code==201,r.text
r=c.post('/students',json={'nis':'001','name':'Siswa Uji','class_name':'1A','parent_phone':'081234567890','unit_id':1},headers=h);assert r.status_code==200,r.text
sid=r.json()['id']
assert c.post('/attendance',json={'student_id':sid,'date':'2026-11-17','status':'present'},headers=h).status_code==200
assert c.post('/grades',json={'student_id':sid,'subject':'Matematika','kind':'harian','score':95},headers=h).status_code==200
assert c.get(f'/academic/grade-summary/{sid}').json()['subjects'][0]['average']==95
assert c.get('/academic/attendance-summary?month=2026-11').json()[0]['counts']['present']==1
r=c.post('/invoices',json={'student_id':sid,'period':'2026-11','amount':100000,'due_date':'2026-11-30'},headers=h);assert r.status_code==200,r.text
invoice_id=r.json()['id']
assert c.post('/payments',json={'invoice_id':invoice_id,'amount':40000},headers=h).status_code==200
assert c.get('/finance/summary').json()['outstanding']==60000
assert c.get('/dashboard/overview').json()['student_count']==1
r=c.post('/admin/users',json={'username':'unit2','password':'long-password-for-unit2','role':'admin_unit','unit_id':2},headers=h);assert r.status_code==201,r.text
assert c.post('/auth/browser/logout',headers=h).status_code==200
r=c.post('/auth/browser/login',json={'username':'unit2','password':'long-password-for-unit2'});assert r.status_code==200,r.text
h={'X-CSRF-Token':r.json()['csrf_token']}
assert c.get('/students').json()==[]
assert c.get('/finance/summary').json()['outstanding']==0
assert c.get('/dashboard/overview').json()['student_count']==0
assert c.post('/academic/classes',json={'name':'2A','school_year':'2026/2027','unit_id':1},headers=h).status_code==403
assert c.get('/academic/grade-summary/'+str(sid)).status_code==403
'''
  result=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,capture_output=True,text=True)
  assert result.returncode==0,result.stdout+'\n'+result.stderr
