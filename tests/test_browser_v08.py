import os, tempfile, subprocess, sys
from pathlib import Path

def test_cookie_login_csrf_and_logout():
 with tempfile.TemporaryDirectory() as d:
  env=dict(os.environ,SMS_DB=str(Path(d)/'test.db'),SMS_BOOTSTRAP_KEY='test-bootstrap-secret',SMS_COOKIE_SECURE='0')
  code=r'''
from main import app
from fastapi.testclient import TestClient
c=TestClient(app)
assert c.post('/setup?username=admin&password=long-test-password',headers={'X-Bootstrap-Key':'test-bootstrap-secret'}).status_code==200
r=c.post('/auth/browser/login',json={'username':'admin','password':'long-test-password'})
assert r.status_code==200,r.text
assert 'access_token' not in r.json()
assert 'httponly' in r.headers['set-cookie'].lower()
assert c.get('/auth/me').status_code==200
assert c.post('/admin/units',json={'name':'SD Example','slug':'sd-example','title':'Example'}).status_code==403
headers={'X-CSRF-Token':r.json()['csrf_token']}
assert c.post('/admin/units',json={'name':'SD Example','slug':'sd-example','title':'Example'},headers=headers).status_code==200
assert c.post('/auth/browser/logout',headers=headers).status_code==200
assert c.get('/auth/me').status_code==401
'''
  result=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,capture_output=True,text=True)
  assert result.returncode==0,result.stdout+'\n'+result.stderr
