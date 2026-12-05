import os, subprocess, sys
from pathlib import Path

def test_legacy_admission_guards(tmp_path):
    script=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i,p in [(1,1),(2,0),(3,1)]:db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,?)',(i,str(i),str(i),p))
 for i,role,unit in [(1,'admin',1),(2,'tu',1),(3,'admin_unit',3)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,role,hash_pw('secure-long-password'),role,unit))
def h(role):return {'Authorization':'Bearer '+c.post('/auth/login',json={'username':role,'password':'secure-long-password'}).json()['access_token']}
p={'name':'Test Applicant','parent_phone':'081234567890','unit_id':1}
for changes in ({'unit_id':2},{'unit_id':999},{'name':' '},{'parent_phone':'bad'}):assert c.post('/admissions',json=p|changes).status_code==422
r=c.post('/admissions',json=p);assert r.status_code==200,r.text
path='/admissions/'+str(r.json()['application_id'])
assert c.post('/admissions',json=p|{'name':' test  APPLICANT ','parent_phone':'6281234567890'}).status_code==409
assert c.patch(path,headers=h('tu'),json={'status':'accepted'}).status_code==403
assert c.patch(path,headers=h('admin_unit'),json={'status':'verified'}).status_code==403
assert c.patch(path,headers=h('tu'),json={'status':'verified'}).status_code==200
assert c.patch(path,headers=h('admin'),json={'status':'accepted'}).status_code==200
'''
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'test.db')),capture_output=True,text=True)
    assert p.returncode==0,p.stdout+p.stderr
