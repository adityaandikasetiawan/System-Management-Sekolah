import os,subprocess,sys,tempfile
from pathlib import Path

def test_shared_rate_limit():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:db.execute("INSERT INTO users(username,password_hash,role,unit_id) VALUES('admin',?,'admin',1)",(hash_pw('password-123456'),))
r=c.post('/auth/login',json={'username':'admin','password':'password-123456'});assert r.status_code==200,r.text
h={'Authorization':'Bearer '+r.json()['access_token']}
for _ in range(2):assert c.get('/auth/me',headers=h).status_code==200
r=c.get('/auth/me',headers=h);assert r.status_code==429 and int(r.headers['Retry-After'])>0
# Fake tokens cannot grant a fresh authenticated rate-limit bucket.
assert c.get('/students',headers={'Authorization':'Bearer fake-a'}).status_code==401
assert c.get('/students',headers={'Authorization':'Bearer fake-b'}).status_code==401
assert c.get('/students',headers={'Authorization':'Bearer fake-c'}).status_code==429
assert c.get('/health').status_code==200
'''
  env=dict(os.environ,SMS_DB=str(Path(d)/'db.sqlite'),SMS_PUBLIC_RATE_PER_MINUTE='3',SMS_ACCOUNT_RATE_PER_MINUTE='2',SMS_SOURCE_RATE_PER_MINUTE='100')
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=env,capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
