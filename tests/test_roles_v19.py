"""Role catalog and effective role permissions, including unknown-role fail closed."""
import os, subprocess, sys, tempfile
from pathlib import Path

def test_all_roles_catalog_permissions_and_denials():
 with tempfile.TemporaryDirectory() as d:
  env=dict(os.environ,SMS_DB=str(Path(d)/'role.db'))
  script=r'''
from main import app,conn,hash_pw,ALLOWED_ROLES,ROLE_REGISTRY,MODULE_PERMISSIONS,check_permission
from fastapi.testclient import TestClient
from fastapi import HTTPException
assert len(ALLOWED_ROLES)==10
assert set(ROLE_REGISTRY)==ALLOWED_ROLES
c=TestClient(app)
with conn() as db:
 db.execute("INSERT INTO units(id,name,slug,published) VALUES(1,'Unit','unit',1)")
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'001','Student','A','081234567890',1)")
 for idx,role in enumerate(sorted(ALLOWED_ROLES),1):
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(idx,'role'+str(idx),hash_pw('secure-long-password'),role,1,1 if role in ('student','parent') else None))
for idx,role in enumerate(sorted(ALLOWED_ROLES),1):
 login=c.post('/auth/login',json={'username':'role'+str(idx),'password':'secure-long-password'})
 assert login.status_code==200,(role,login.text)
 headers={'Authorization':'Bearer '+login.json()['access_token']}
 catalog=c.get('/api/v1/access/roles',headers=headers)
 assert catalog.status_code==200
 assert len(catalog.json()['roles'])==10
 assert catalog.json()['current_role']==role
 permissions=c.get('/api/v1/access/permissions',headers=headers)
 assert permissions.status_code==200
 assert permissions.json()['role']==role
 for module,actions in MODULE_PERMISSIONS.items():
  for action,allowed in actions.items():
   assert permissions.json()['modules'][module][action]==(role in allowed)
assert c.get('/api/v1/access/roles').status_code==401
assert c.get('/api/v1/access/permissions').status_code==401
for module in MODULE_PERMISSIONS:
 try:check_permission('unknown',module,'read');assert False
 except HTTPException as e:assert e.status_code==403
'''
  p=subprocess.run([sys.executable,'-c',script],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,capture_output=True,text=True)
  assert p.returncode==0,p.stdout+'\n'+p.stderr
