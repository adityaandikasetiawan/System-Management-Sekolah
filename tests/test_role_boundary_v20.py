"""Role-level negative authorization checks for sensitive administration APIs."""
import os,subprocess,sys,tempfile
from pathlib import Path

def test_sensitive_routes_deny_non_privileged_roles():
 with tempfile.TemporaryDirectory() as d:
  script=r'''
from main import app,conn,hash_pw,ALLOWED_ROLES
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 db.execute("INSERT INTO units(id,name,slug,published) VALUES(1,'Unit','unit',1)")
 for idx,role in enumerate(sorted(ALLOWED_ROLES),1):
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,1)',(idx,'u'+str(idx),hash_pw('secure-long-password'),role))
checks=[('GET','/admin/users',{'admin','admin_unit'}),('GET','/audit',{'admin','principal'}),('GET','/finance/summary',{'admin','admin_unit','tu','principal'}),('GET','/admissions',{'admin','admin_unit','tu'}),('GET','/academic/classes',{'admin','admin_unit','tu','teacher','principal'}),('POST','/admin/units',{'admin'}),('POST','/payments',{'admin','admin_unit','tu'}),('POST','/attendance',{'admin','teacher'}),('POST','/grades',{'admin','teacher'})]
for idx,role in enumerate(sorted(ALLOWED_ROLES),1):
 login=c.post('/auth/login',json={'username':'u'+str(idx),'password':'secure-long-password'})
 assert login.status_code==200,(role,login.text)
 h={'Authorization':'Bearer '+login.json()['access_token']}
 for method,url,allowed in checks:
  if role in allowed:continue
  payloads={'/admin/units':{'name':'School Unit','slug':'school-unit','title':'School Unit','description':'','published':False},'/payments':{'invoice_id':1,'amount':100},'/attendance':{'student_id':1,'date':'2026-11-19','status':'present'},'/grades':{'student_id':1,'subject':'Math','kind':'daily','score':90}}
  response=c.request(method,url,headers=h,json=payloads.get(url,{}) if method=='POST' else None)
  assert response.status_code==403,(role,method,url,response.status_code,response.text[:120])
'''
  env=dict(os.environ,SMS_DB=str(Path(d)/'test.db'))
  p=subprocess.run([sys.executable,'-c',script],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,capture_output=True,text=True)
  assert p.returncode==0,p.stdout+'\n'+p.stderr
