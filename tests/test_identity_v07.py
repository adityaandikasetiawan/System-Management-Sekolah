import os, tempfile, subprocess, sys
from pathlib import Path

def test_unit_user_isolation_and_session_revocation():
 with tempfile.TemporaryDirectory() as d:
  env=dict(os.environ,SMS_DB=str(Path(d)/'test.db'),SMS_BOOTSTRAP_KEY='test-bootstrap-secret')
  code=r'''
from main import app
from fastapi.testclient import TestClient
c=TestClient(app)
assert c.post('/setup?username=admin&password=long-test-password',headers={'X-Bootstrap-Key':'test-bootstrap-secret'}).status_code==200
r=c.post('/auth/login',json={'username':'admin','password':'long-test-password'});assert r.status_code==200,r.text
admin={'Authorization':'Bearer '+r.json()['access_token']}
for i in (1,2):
 assert c.post('/admin/units',headers=admin,json={'name':'Unit '+str(i),'slug':'unit-'+str(i),'title':'Unit '+str(i)}).status_code==200
r=c.post('/admin/users',headers=admin,json={'username':'unitadmin','password':'unitadmin-password-123','role':'admin_unit','unit_id':2});assert r.status_code==201,r.text
r=c.post('/auth/login',json={'username':'unitadmin','password':'unitadmin-password-123'});assert r.status_code==200,r.text
unit={'Authorization':'Bearer '+r.json()['access_token']}
assert c.post('/admin/users',headers=unit,json={'username':'badadmin','password':'long-password-123','role':'admin','unit_id':2}).status_code==403
assert c.post('/admin/users',headers=unit,json={'username':'badunit','password':'long-password-123','role':'teacher','unit_id':3}).status_code==403
r=c.post('/admin/users',headers=unit,json={'username':'teacher2','password':'long-password-123','role':'teacher','unit_id':2});assert r.status_code==201,r.text
assert all(x['unit_id']==2 for x in c.get('/admin/users',headers=unit).json())
assert c.get('/admin/users').status_code==401
assert c.post('/auth/change-password',headers=unit,json={'current_password':'wrong','new_password':'new-long-password-123'}).status_code==401
assert c.post('/auth/change-password',headers=unit,json={'current_password':'unitadmin-password-123','new_password':'new-long-password-123'}).status_code==200
assert c.get('/auth/me',headers=unit).status_code==401
r=c.post('/auth/login',json={'username':'unitadmin','password':'new-long-password-123'});assert r.status_code==200,r.text
unit={'Authorization':'Bearer '+r.json()['access_token']}
assert c.post('/auth/logout-all',headers=unit).status_code==200
assert c.get('/auth/me',headers=unit).status_code==401
'''
  result=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,capture_output=True,text=True)
  assert result.returncode==0,result.stdout+'\n'+result.stderr
