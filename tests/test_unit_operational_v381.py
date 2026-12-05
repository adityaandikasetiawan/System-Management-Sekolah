import os, tempfile, subprocess, sys
from pathlib import Path

def test_unit_operational_status_and_session_revocation():
 with tempfile.TemporaryDirectory() as d:
  env=dict(os.environ,SMS_DB=str(Path(d)/'test.db'),SMS_BOOTSTRAP_KEY='test-bootstrap-secret')
  code=r'''
from main import app,conn
from fastapi.testclient import TestClient
c=TestClient(app)
assert c.post('/setup?username=admin&password=long-test-password',headers={'X-Bootstrap-Key':'test-bootstrap-secret'}).status_code==200
def login(name,password):return c.post('/auth/login',json={'username':name,'password':password})
def headers(r):
 assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
a=headers(login('admin','long-test-password'))
for i in (1,2):
 r=c.post('/admin/units',headers=a,json={'name':'Unit '+str(i),'slug':'unit-'+str(i),'title':'Unit '+str(i)})
 assert r.status_code==200,r.text
 r=c.post('/admin/users',headers=a,json={'username':'unitadmin'+str(i),'password':'unitadmin-password-123','role':'admin_unit','unit_id':i})
 assert r.status_code==201,r.text
u=headers(login('unitadmin1','unitadmin-password-123'))
v=headers(login('unitadmin2','unitadmin-password-123'))
path='/admin/units/1/operational-status'
assert c.patch(path,headers=u,json={'active':False}).status_code==403
assert c.patch(path,headers=a,json={'active':'false'}).status_code==422
assert c.patch('/admin/units/999/operational-status',headers=a,json={'active':False}).status_code==404
assert c.patch(path,headers=a,json={'active':False}).status_code==200
assert c.get('/auth/me',headers=u).status_code==401
assert login('unitadmin1','unitadmin-password-123').status_code==401
assert c.get('/auth/me',headers=v).status_code==200
assert c.get('/auth/me',headers=a).status_code==200
assert c.patch(path,headers=a,json={'active':False}).status_code==200
with conn() as db:
 assert db.execute('SELECT count(*) FROM units').fetchone()[0]==2
 assert db.execute('SELECT count(*) FROM users').fetchone()[0]==3
 assert db.execute("SELECT count(*) FROM audit WHERE action='deactivate' AND object_type='unit'").fetchone()[0]==1
 assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
assert c.patch(path,headers=a,json={'active':True}).status_code==200
assert c.get('/auth/me',headers=u).status_code==401
assert login('unitadmin1','unitadmin-password-123').status_code==200
'''
  result=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,capture_output=True,text=True)
  assert result.returncode==0,result.stdout+'\n'+result.stderr
