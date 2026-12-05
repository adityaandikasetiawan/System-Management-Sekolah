import os, subprocess, sys, tempfile
from pathlib import Path

def test_scoped_api_detail_update_archive():
 with tempfile.TemporaryDirectory() as d:
  env=dict(os.environ,SMS_DB=str(Path(d)/'api.db'))
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'School','school'+str(i)))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',1),(3,'admin_unit',2),(4,'student',1)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(i,'api'+str(i),hash_pw('password-123456'),role,unit,1 if i==4 else None))
 db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(1,'A1','Alice','A','081234567890',1))
 db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(2,'B2','Bob','B','081234567890',2))
def auth(i):
 r=c.post('/auth/login',json={'username':'api'+str(i),'password':'password-123456'})
 assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
a,u1,u2,student=[auth(i) for i in range(1,5)]
assert c.get('/api/v1/catalog',headers=u1).status_code==200
assert c.get('/api/v1/students/1',headers=u1).status_code==200
assert c.get('/api/v1/students/1',headers=u2).status_code==403
assert c.get('/api/v1/students/2',headers=student).status_code==403
assert c.patch('/api/v1/students/1',headers=u2,json={'name':'Wrong','class_name':'A','parent_phone':'081234567890'}).status_code==403
assert c.patch('/api/v1/students/1',headers=u1,json={'name':'Alice Updated','class_name':'A','parent_phone':'081234567890'}).status_code==200
assert c.get('/api/v1/students/1',headers=u1).json()['name']=='Alice Updated'
r=c.post('/modules/announcements',headers=u1,json={'title':'Welcome','detail':'Hello','status':'published'})
assert r.status_code==200,r.text
rid=r.json()['id']
url=f'/api/v1/modules/announcements/{rid}'
assert c.get(url,headers=u2).status_code==403
assert c.get(url,headers=u1).status_code==200
assert c.put(url,headers=u2,json={'title':'Hack'}).status_code==403
assert c.put(url,headers=u1,json={'title':'Edited'}).status_code==200
assert c.get(url,headers=u1).json()['status']=='draft'
assert c.delete(url,headers=u2).status_code==403
assert c.delete(url,headers=u1).json()['status']=='archived'
assert c.get(url,headers=u1).json()['status']=='archived'
assert c.get('/api/v1/modules/__unknown__/1',headers=u1).status_code==404
assert c.get(url).status_code==401
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,text=True,capture_output=True)
  assert r.returncode==0,r.stdout+'\n'+r.stderr
