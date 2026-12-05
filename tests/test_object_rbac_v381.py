from test_security_integrity_v381 import run_backend


def test_identity_admin_all_roles_and_escalation(tmp_path):
    run_backend(tmp_path, '''
from main import app,conn,hash_pw,ROLE_REGISTRY
from fastapi.testclient import TestClient
c=TestClient(app)
roles=list(ROLE_REGISTRY)
assert len(roles)==10
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'A','A','A','',1),(2,'B','B','B','',2)")
 for i,role in enumerate(roles,1):
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(i,'role'+str(i),hash_pw('test-password-123'),role,1,1 if role in ('student','parent') else None))
 db.execute("INSERT INTO users(username,password_hash,role,unit_id) VALUES('other-unit',?,'admin_unit',2)",(hash_pw('test-password-123'),))
headers={}
for i,role in enumerate(roles,1):
 r=c.post('/auth/login',json={'username':'role'+str(i),'password':'test-password-123'});assert r.status_code==200,r.text
 h={'Authorization':'Bearer '+r.json()['access_token']};headers[role]=h
 r=c.get('/api/v1/access/permissions',headers=h);assert r.status_code==200 and r.json()['role']==role
 r=c.get('/admin/users',headers=h)
 assert r.status_code==(200 if role in ('admin','admin_unit') else 403),(role,r.text)
 if role=='admin_unit':assert all(x['unit_id']==1 for x in r.json())
 if role not in ('admin','admin_unit'):
  r=c.post('/admin/users',headers=h,json={'username':'denied'+str(i),'password':'test-password-123','role':'admin','unit_id':1});assert r.status_code==403,(role,r.text)
for role,unit in [('admin',1),('admin_unit',1),('staff',2)]:
 r=c.post('/admin/users',headers=headers['admin_unit'],json={'username':'denied-unit','password':'test-password-123','role':role,'unit_id':unit});assert r.status_code==403,r.text
with conn() as db:assert db.execute("SELECT count(*) FROM users WHERE username LIKE 'denied%'").fetchone()[0]==0
''')
