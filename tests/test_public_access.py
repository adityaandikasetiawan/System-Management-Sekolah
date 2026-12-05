"""Run: pip install -r backend/requirements.txt pytest httpx; pytest -q tests"""
import os,tempfile,subprocess,sys
from pathlib import Path
from fastapi.testclient import TestClient

def test_public_cms_isolation():
 with tempfile.TemporaryDirectory() as d:
  env=dict(os.environ,SMS_DB=str(Path(d)/'test.db'),SMS_BOOTSTRAP_KEY='test-bootstrap-secret')
  code=r'''
from main import app
from fastapi.testclient import TestClient
c=TestClient(app)
assert c.get('/public/units').status_code==200
assert c.get('/modules/announcements').status_code==401
r=c.post('/setup?username=admin&password=strong-test-password',headers={'X-Bootstrap-Key':'test-bootstrap-secret'});assert r.status_code==200,r.text
r=c.post('/auth/login',json={'username':'admin','password':'strong-test-password'});assert r.status_code==200,r.text
h={'Authorization':'Bearer '+r.json()['access_token']}
r=c.post('/admin/units',headers=h,json={'name':'Test School','slug':'test-school','title':'School','published':True});assert r.status_code==200,r.text
r=c.post('/modules/announcements',headers=h,json={'title':'Draft secret','detail':'Private','status':'draft'});assert r.status_code==200,r.text
r=c.get('/public/units/test-school/content');assert r.status_code==200 and len(r.json())==0,r.text
r=c.post('/modules/announcements',headers=h,json={'title':'Public notice','detail':'Welcome','status':'published'});assert r.status_code==200,r.text
r=c.get('/public/units/test-school/content');assert len(r.json())==1 and r.json()[0]['title']=='Public notice',r.text
assert c.get('/public/units/test-school/content?module=submissions').status_code==404
assert c.patch('/modules/announcements/1/status',headers=h,json={'status':'published'}).status_code==200
assert len(c.get('/public/units/test-school/content').json())==2
'''
  result=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,capture_output=True,text=True)
  assert result.returncode==0,result.stdout+'\n'+result.stderr
