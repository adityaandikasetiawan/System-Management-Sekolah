import os, tempfile, subprocess, sys
from pathlib import Path

def test_rbac_multi_child_teacher_unit_and_cms():
 with tempfile.TemporaryDirectory() as d:
  env=dict(os.environ,SMS_DB=str(Path(d)/'test.db'),SMS_BOOTSTRAP_KEY='secure-test-key')
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for uid in (1,2):db.execute('INSERT OR IGNORE INTO units(id,name,slug,published) VALUES(?,?,?,1)',(uid,'Unit '+str(uid),'unit-'+str(uid)))
 for id,role,unit,student in [(1,'admin',1,None),(2,'admin_unit',1,None),(3,'admin_unit',2,None),(4,'teacher',1,None),(5,'parent',1,1),(6,'student',1,1)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(id,'user'+str(id),hash_pw('test-password-123'),role,unit,student))
 for id,unit,cls in [(1,1,'A'),(2,1,'B'),(3,2,'C')]:db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(id,'N'+str(id),'S'+str(id),cls,'081234567890',unit))
 db.execute('INSERT INTO teacher_classes VALUES(4,1,?)',('A',))
 db.execute('INSERT INTO guardian_students VALUES(5,1,1)')
def auth(id):
 r=c.post('/auth/login',json={'username':'user'+str(id),'password':'test-password-123'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
a,u1,u2,t,p,s=[auth(i) for i in range(1,7)]
assert c.post('/admin/users',headers=u1,json={'username':'tu1','password':'test-password-123','role':'tu','unit_id':1}).status_code==201
assert c.post('/admin/guardians/5/students',headers=u1,json={'student_id':2}).status_code==201
assert c.post('/admin/guardians/5/students',headers=u1,json={'student_id':3}).status_code==403
assert c.post('/admin/guardians/5/students',headers=a,json={'student_id':3}).status_code==201
assert {x['id'] for x in c.get('/students',headers=p).json()}=={1,2,3}
assert c.get('/attendance/3',headers=p).status_code==200
assert c.get('/attendance/2',headers=s).status_code==403
assert {x['id'] for x in c.get('/students',headers=t).json()}=={1}
assert c.post('/modules/materials',headers=t,json={'title':'wrong','class_name':'B'}).status_code==403
assert c.post('/modules/materials',headers=t,json={'title':'allowed','class_name':'A','status':'published'}).status_code==200
assert c.post('/modules/announcements',headers=u1,json={'title':'notice','status':'draft'}).status_code==200
assert all(x['class_name']=='A' for x in c.get('/modules/materials',headers=t).json())
assert c.get('/cms/units/2/pages',headers=u1).status_code==403
assert c.get('/admin/users',headers=p).status_code==403
assert c.delete('/admin/guardians/5/students/3',headers=u1).status_code==403
assert c.delete('/admin/guardians/5/students/3',headers=a).status_code==200
assert {x['id'] for x in c.get('/students',headers=p).json()}=={1,2}
'''
  result=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,capture_output=True,text=True)
  assert result.returncode==0,result.stdout+'\n'+result.stderr
