import os, subprocess, sys
from pathlib import Path


def test_cross_unit_membership_rejected_without_mutation(tmp_path):
    code = r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'unit-'+str(i)))
  db.execute('INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(?,?,?,?)',(i,i,'A','AY'))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',1),(3,'admin_unit',2)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'u'+str(i),hash_pw('password-123456'),role,unit))
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'N1','Student','A','081234567890',1)")
def check(r,status):
 assert r.status_code==status,(r.status_code,r.text)
 return r.json()
def h(i):return {'Authorization':'Bearer '+check(c.post('/auth/login',json={'username':'u'+str(i),'password':'password-123456'}),200)['access_token']}
a,u,v=[h(i) for i in (1,2,3)]
b='/api/v1/academic/memberships'
for header,cls,status in [(a,2,422),(u,2,403),(v,1,403)]:
 check(c.post(b,headers=header,json={'student_id':1,'class_id':cls}),status)
with conn() as db:
 assert db.execute('SELECT COUNT(*) FROM academic_memberships').fetchone()[0]==0
 assert db.execute('SELECT COUNT(*) FROM academic_membership_history').fetchone()[0]==0
check(c.post(b,headers=u,json={'student_id':1,'class_id':1}),201)
check(c.post(b,headers=u,json={'student_id':1,'class_id':1}),409)
check(c.get(b+'/1',headers=v),403)
assert check(c.get(b+'/1',headers=u),200)[0]['class_id']==1
with conn() as db:
 assert db.execute('SELECT COUNT(*) FROM academic_memberships').fetchone()[0]==1
 assert db.execute('SELECT COUNT(*) FROM academic_membership_history').fetchone()[0]==1
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
'''
    result=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'db.sqlite')),capture_output=True,text=True,timeout=45)
    assert result.returncode==0,result.stdout+result.stderr
