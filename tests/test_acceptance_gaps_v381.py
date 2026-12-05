import os, subprocess, sys
from pathlib import Path

def test_student_contact_class_unit_audit(tmp_path):
    code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 db.execute("INSERT INTO units(id,name,slug,published) VALUES(1,'School','school',1)")
 db.execute("INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(1,'admin',?,'admin',1)",(hash_pw('password-123456'),))
def check(r,status):
 assert r.status_code==status,(r.status_code,r.text)
 return r.json()
h={'Authorization':'Bearer '+check(c.post('/auth/login',json={'username':'admin','password':'password-123456'}),200)['access_token']}
p={'nis':'N1','name':'Student','class_name':'A','parent_phone':'081234567890','unit_id':1}
for phone in ('','abc','123','08123'):
 check(c.post('/students',headers=h,json={**p,'parent_phone':phone}),422)
with conn() as db: assert db.execute('SELECT COUNT(*) FROM students').fetchone()[0]==0
sid=check(c.post('/students',headers=h,json=p),200)['id']
cid=check(c.post('/academic/classes',headers=h,json={'unit_id':1,'name':'A','school_year':'2026/2027'}),201)['id']
b='/api/v1/academic/memberships'; check(c.post(b,headers=h,json={'student_id':sid,'class_id':cid}),201)
assert check(c.get(b+'/'+str(sid),headers=h),200)[0]['class_id']==cid
path='/api/v1/students/'+str(sid)
edit={'name':'Changed','class_name':'A','parent_phone':'6281234567890','status':'inactive'}
check(c.patch(path,headers=h,json={**edit,'parent_phone':''}),422)
assert check(c.get(path,headers=h),200)['name']=='Student'
check(c.patch(path,headers=h,json=edit),409)
check(c.patch(path,headers=h,json={**edit,'status':'active'}),200)
from academic_teaching import school_today
from datetime import timedelta
with conn() as db:db.execute("INSERT INTO academic_years(unit_id,name,starts,ends,active) VALUES(1,'2026/2027',?,?,1)",((school_today()-timedelta(days=1)).isoformat(),(school_today()+timedelta(days=1)).isoformat()))
check(c.post(path+'/archive',headers=h,json={'reason':'Reviewed archive'}),200)
r=check(c.get(path,headers=h),200);assert r['name']=='Changed' and r['status']=='inactive' and r['parent_phone']==edit['parent_phone']
check(c.patch('/admin/units/1',headers=h,json={'title':'School','description':'Changed','published':True}),200)
assert check(c.get('/public/units/school'),200)['description']=='Changed'
check(c.patch('/admin/units/1',headers=h,json={'title':'School','published':False}),200)
check(c.get('/public/units/school'),404)
with conn() as db:
 rows=db.execute("SELECT * FROM audit WHERE object_type='student' AND object_id=? ORDER BY id",(sid,)).fetchall()
 assert [r['action'] for r in rows]==['create','update','archive'] and all(r['actor_id']==1 and r['at'] for r in rows)
'''
    r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'db.sqlite')),capture_output=True,text=True,timeout=45)
    assert r.returncode==0,r.stdout+r.stderr
