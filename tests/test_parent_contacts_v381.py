import os, subprocess, sys
from pathlib import Path

def test_parent_email_scoped_and_atomic(tmp_path):
    code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 db.execute("INSERT INTO units(id,name,slug,published) VALUES(1,'School','school',1),(2,'Other','other',1)")
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',2),(3,'principal',1)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,role,hash_pw('password-123456'),role,unit))
def check(r,status):
 assert r.status_code==status,(r.status_code,r.text)
 return r.json()
def login(role):return {'Authorization':'Bearer '+check(c.post('/auth/login',json={'username':role,'password':'password-123456'}),200)['access_token']}
h=login('admin'); other=login('admin_unit'); principal=login('principal')
p={'nis':'N1','name':'Student','class_name':'A','parent_phone':'081234567890','unit_id':1}
for email in ('invalid','a@@example.org','a..b@example.org'):
 check(c.post('/students',headers=h,json={**p,'parent_email':email}),422)
with conn() as db: assert db.execute('SELECT COUNT(*) FROM students').fetchone()[0]==0
sid=check(c.post('/students',headers=h,json={**p,'parent_email':'parent@example.org'}),200)['id']
path='/api/v1/students/'+str(sid)
assert check(c.get(path,headers=h),200)['parent_email']=='parent@example.org'
assert 'parent_email' not in check(c.get(path,headers=principal),200)
assert 'parent_email' not in check(c.get(path+'/overview',headers=principal),200)['student']
check(c.get(path,headers=other),403)
edit={'name':'Changed','class_name':'A','parent_phone':p['parent_phone'],'status':'active'}
check(c.patch(path,headers=h,json={**edit,'parent_email':'bad'}),422)
assert check(c.get(path,headers=h),200)['name']=='Student'
check(c.patch(path,headers=h,json=edit),200)
assert check(c.get(path,headers=h),200)['parent_email']=='parent@example.org'
check(c.patch(path,headers=h,json={**edit,'parent_email':None}),200)
assert check(c.get(path,headers=h),200)['parent_email'] is None
'''
    r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'db.sqlite')),capture_output=True,text=True,timeout=45)
    assert r.returncode==0,r.stdout+r.stderr
