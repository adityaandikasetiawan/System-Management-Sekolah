import os, subprocess, sys, tempfile
from pathlib import Path

def test_teacher_cannot_access_other_class_object_or_change_ownership():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 db.execute("INSERT INTO units(id,name,slug,published) VALUES(1,'Unit','unit',1)")
 for i,role in [(1,'admin'),(2,'teacher'),(3,'student')]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(i,'u'+str(i),hash_pw('password-123456'),role,1,1 if i==3 else None))
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'A1','Student','A','081234567890',1)")
 db.execute("INSERT INTO teacher_classes(user_id,unit_id,class_name) VALUES(2,1,'A')")
 db.execute("INSERT INTO module_records(id,module,unit_id,title,detail,status,student_id,class_name,created_by,created_at) VALUES(10,'assignments',1,'Secret','', 'draft',NULL,'B',2,'2026-01-01')")
 db.execute("INSERT INTO module_records(id,module,unit_id,title,detail,status,student_id,class_name,created_by,created_at) VALUES(11,'assignments',1,'For A','', 'published',NULL,'A',1,'2026-01-01')")
def auth(i):
 r=c.post('/auth/login',json={'username':'u'+str(i),'password':'password-123456'})
 assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
teacher=auth(2);student=auth(3)
assert c.get('/api/v1/modules/assignments/10',headers=teacher).status_code==403
assert c.put('/api/v1/modules/assignments/10',headers=teacher,json={'title':'X','class_name':'A'}).status_code==403
assert c.delete('/api/v1/modules/assignments/10',headers=teacher).status_code==403
assert c.get('/api/v1/modules/assignments/11',headers=student).status_code==200
assert c.get('/api/v1/modules/assignments/10',headers=student).status_code==403
'''
  env=dict(os.environ,SMS_DB=str(Path(d)/'test.db'))
  r=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,capture_output=True,text=True)
  assert r.returncode==0,r.stdout+'\n'+r.stderr
