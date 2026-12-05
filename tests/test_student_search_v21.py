import os, subprocess, sys, tempfile
from pathlib import Path

def test_student_search_is_role_and_unit_scoped():
 with tempfile.TemporaryDirectory() as d:
  env=dict(os.environ,SMS_DB=str(Path(d)/'db.sqlite'))
  code='''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'u'+str(i),hash_pw('password-123456'),'admin_unit',i))
  db.execute('INSERT INTO students(nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?)',('N'+str(i),'Student '+str(i),'A','081234567890',i))
def token(i):
 r=c.post('/auth/login',json={'username':'u'+str(i),'password':'password-123456'})
 assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
assert c.get('/api/v1/students/search?q=Student').status_code==401
for i in (1,2):
 r=c.get('/api/v1/students/search?q=Student',headers=token(i))
 assert r.status_code==200,r.text
 assert r.json()['total']==1 and r.json()['items'][0]['nis']=='N'+str(i)
assert c.get('/api/v1/students/search?q='+'a'*101,headers=token(1)).status_code==422
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,text=True,capture_output=True)
  assert r.returncode==0,r.stdout+'\n'+r.stderr
