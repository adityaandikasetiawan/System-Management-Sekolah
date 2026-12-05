"""RBAC permission matrix: exhaustive role x module x operation policy checks."""
import os,subprocess,sys,tempfile
from pathlib import Path

def test_module_permission_matrix_and_object_guards():
 with tempfile.TemporaryDirectory() as d:
  env=dict(os.environ,SMS_DB=str(Path(d)/'rbac.db'))
  code=r'''
from main import MODULE_PERMISSIONS,ALLOWED_ROLES,check_permission,conn,app,hash_pw
from fastapi import HTTPException
from fastapi.testclient import TestClient
assert len(MODULE_PERMISSIONS)>=17
for resource,actions in MODULE_PERMISSIONS.items():
 for action in ('read','create','publish'):
  for role in ALLOWED_ROLES:
   allowed=role in actions[action]
   try:check_permission(role,resource,action);result=True
   except HTTPException as e:
    assert e.status_code==403;result=False
   assert result==allowed,(resource,action,role)
for role in ALLOWED_ROLES:
 try:check_permission(role,'__unknown__','read');assert False
 except HTTPException as e:assert e.status_code==404
c=TestClient(app)
with conn() as db:
 for uid in (1,2):db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(uid,'Unit '+str(uid),'unit-'+str(uid)))
 for id,role,unit,student in [(1,'admin',1,None),(2,'admin_unit',1,None),(3,'admin_unit',2,None),(4,'teacher',1,None),(5,'student',1,1),(6,'parent',1,1)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(id,'matrix'+str(id),hash_pw('long-password-123'),role,unit,student))
 for id,unit,cls in [(1,1,'A'),(2,1,'B'),(3,2,'C')]:db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(id,'M'+str(id),'Student',cls,'081234567890',unit))
 db.execute('INSERT INTO teacher_classes VALUES(4,1,?)',('A',))
 db.execute('INSERT INTO guardian_students VALUES(6,1,1)')
def auth(id):
 r=c.post('/auth/login',json={'username':'matrix'+str(id),'password':'long-password-123'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
a,u1,u2,t,s,p=[auth(i) for i in range(1,7)]
assert c.post('/modules/materials',headers=t,json={'title':'invalid class','class_name':'A','student_id':2}).status_code==403
assert c.post('/modules/materials',headers=a,json={'title':'class mismatch','class_name':'A','student_id':2}).status_code==422
assert c.post('/modules/materials',headers=t,json={'title':'ok','class_name':'A','student_id':1,'status':'published'}).status_code==200
assert c.get('/modules/materials',headers=s).status_code==200
assert len(c.get('/modules/materials',headers=s).json())==1
assert c.get('/modules/materials',headers=u2).status_code==200
assert c.get('/modules/materials',headers=u2).json()==[]
assert c.get('/attendance/2',headers=p).status_code==403
assert c.post('/modules/submissions',headers=s,json={'title':'x','student_id':2,'class_name':'B'}).status_code==403
assert c.post('/modules/submissions',headers=s,json={'title':'x','student_id':1,'class_name':'A','status':'published'}).status_code==403
assert c.post('/modules/submissions',headers=s,json={'title':'x','student_id':1,'class_name':'A','status':'draft'}).status_code==200
assert c.patch('/modules/materials/1/status',headers=t,json={'status':'not-valid'}).status_code==422
assert c.patch('/modules/materials/1/status',headers=u2,json={'status':'published'}).status_code==403
assert c.patch('/modules/materials/1/status',headers=t,json={'status':'published'}).status_code==200
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,text=True,capture_output=True)
  assert r.returncode==0,r.stdout+'\n'+r.stderr
