import os,sys,subprocess,tempfile
from pathlib import Path

def test_audit_filters_and_scope():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'unit'+str(i)))
 for i,role,unit in [(1,'admin',1),(2,'principal',1),(3,'teacher',1),(4,'teacher',2)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
 for i,actor,at in [(1,3,'2026-11-01T00:00:00+00:00'),(2,3,'2026-11-02T23:59:59+00:00'),(3,4,'2026-11-02T12:00:00+00:00'),(4,3,'2026-11-03T00:00:00+00:00')]:db.execute('INSERT INTO audit(id,actor_id,action,object_type,object_id,at) VALUES(?,?,?,?,?,?)',(i,actor,'update','student',1,at))
def h(i):
 r=c.post('/auth/login',json={'username':'user'+str(i),'password':'password-123456'});assert r.status_code==200,r.text;return {'Authorization':'Bearer '+r.json()['access_token']}
a,p,t=[h(i) for i in (1,2,3)]
def ids(q,h):
 r=c.get('/audit'+q,headers=h);assert r.status_code==200,r.text;return [x['id'] for x in r.json() if x['action']=='update']
assert ids('',a)==[4,3,2,1]
assert [x['actor_id'] for x in c.get('/audit',headers=a).json() if x['action']=='login']==[3,2,1]
assert [x['actor_id'] for x in c.get('/audit',headers=p).json() if x['action']=='login']==[3,2,1]
assert ids('?actor_id=3&start_date=2026-11-02&end_date=2026-11-02',a)==[2]
assert ids('?start_date=2026-11-02&end_date=2026-11-02',a)==[3,2]
assert ids('?start_date=2026-11-02',p)==[4,2]
assert ids('?actor_id=4',p)==[]
assert c.get('/audit?actor_id=3',headers=t).status_code==403
assert c.get('/audit').status_code==401
for q in ('?actor_id=0','?start_date=invalid','?start_date=2026-11-03&end_date=2026-11-02'):
 assert c.get('/audit'+q,headers=a).status_code==422
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
