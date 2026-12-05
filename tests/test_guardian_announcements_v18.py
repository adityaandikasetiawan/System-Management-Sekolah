import os,subprocess,sys,tempfile
from pathlib import Path

def test_guardian_announcements_scoped_by_linked_child_and_class():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for unit in (1,2):db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(unit,'Unit','u'+str(unit)))
 db.execute("INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(1,'guardian',?,'parent',1)",(hash_pw('password-123456'),))
 for id,unit,cls in ((1,1,'A'),(2,1,'B'),(3,2,'C')):
  db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(id,'N'+str(id),'Child',cls,'081234567890',unit))
 db.execute('INSERT INTO guardian_students VALUES(1,1,1)')
 for unit,cls,title in ((1,'A','Allowed A'),(1,'B','Forbidden B'),(1,None,'Unit general'),(2,'C','Other unit')):
  db.execute('INSERT INTO school_announcements(unit_id,title,body,class_name,published,created_at) VALUES(?,?,?,?,1,?)',(unit,title,'Text',cls,'2026-01-01'))
token=c.post('/auth/login',json={'username':'guardian','password':'password-123456'}).json()['access_token']
h={'Authorization':'Bearer '+token}
r=c.get('/api/v1/announcements',headers=h)
assert r.status_code==200,r.text
assert {x['title'] for x in r.json()}=={'Allowed A','Unit general'},r.json()
with conn() as db:db.execute('INSERT INTO guardian_students VALUES(1,3,2)')
r=c.get('/api/v1/announcements',headers=h)
assert {x['title'] for x in r.json()}=={'Allowed A','Unit general','Other unit'},r.json()
'''
  env=dict(os.environ,SMS_DB=str(Path(d)/'guardian.db'))
  r=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,text=True,capture_output=True)
  assert r.returncode==0,r.stdout+'\n'+r.stderr
