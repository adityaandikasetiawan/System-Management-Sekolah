import os,subprocess,sys,tempfile
from pathlib import Path

def test_grant_review_permissions_and_revoke():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw,ALLOWED_ROLES
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role in enumerate(sorted(ALLOWED_ROLES),1):db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,1)',(i,'u'+str(i),hash_pw('secure-password-123'),role))
 db.execute("INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(20,'other',?,'admin_unit',2)",(hash_pw('secure-password-123'),))
 db.execute("INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(1,1,'A','AY')")
 tid=db.execute("SELECT id FROM users WHERE role='teacher'").fetchone()[0]
 db.execute("INSERT INTO teacher_classes VALUES(?,1,'A')",(tid,))
def login(name):
 r=c.post('/auth/login',json={'username':name,'password':'secure-password-123'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
h={role:login('u'+str(i)) for i,role in enumerate(sorted(ALLOWED_ROLES),1)}
url='/api/v1/academic/class-grant-review'; payload={'teacher_id':tid,'unit_id':1,'class_name':'A','action':'confirm_independent','reason':'Verified with school'}
for role,header in h.items():
 if role not in ('admin','admin_unit'):
  assert c.get(url,headers=header).status_code==403,role
  assert c.post(url,headers=header,json=payload).status_code==403,role
other=login('other');assert c.get(url,headers=other).json()==[]
assert c.post(url,headers=other,json=payload).status_code==403
assert c.get(url,headers=h['admin']).json()[0]['needs_review']
assert c.post(url,headers=h['admin_unit'],json=payload).status_code==200
assert c.get(url,headers=h['admin']).json()[0]['independent']==1
assert c.post(url,headers=h['admin'],json={**payload,'action':'confirm_derived'}).status_code==409
assert c.post(url,headers=h['admin'],json={**payload,'action':'revoke_independent'}).status_code==200
assert c.get(url,headers=h['admin']).json()==[]
with conn() as db:assert db.execute('SELECT COUNT(*) FROM academic_grant_reviews').fetchone()[0]==2
'''
  env=dict(os.environ,SMS_DB=str(Path(d)/'db.sqlite'))
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=env,capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
