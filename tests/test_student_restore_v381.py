import os, subprocess, sys
from pathlib import Path

def test_restore_preserves_history(tmp_path):
    code=r'''
from main import app,conn,hash_pw
from academic_teaching import school_today
from datetime import timedelta
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',1),(3,'admin_unit',2),(4,'tu',1)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
 db.execute("INSERT INTO academic_years(unit_id,name,starts,ends,active) VALUES(1,'2026/2027','2026-07-01','2027-06-30',1)")
 db.execute("INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(1,1,'A','2026/2027')")
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'N1','Student','A','08123456789',1)")
 db.execute("INSERT INTO academic_memberships(student_id,class_id,school_year) VALUES(1,1,'2026/2027')")
 db.execute("INSERT INTO attendance(student_id,date,status,unit_id) VALUES(1,'2026-11-01','present',1)")
 db.execute("INSERT INTO grades(student_id,subject,kind,score,unit_id) VALUES(1,'Math','Exam',80,1)")
 db.execute("INSERT INTO invoices(id,student_id,period,amount,due_date,unit_id) VALUES(1,1,'2026-11',100,'2026-11-30',1)")
 db.execute("INSERT INTO payments(invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(1,100,'cash','R1','2026-11-01',1)")
with conn() as db:
 db.execute("UPDATE academic_years SET starts=?,ends=?",((school_today()-timedelta(days=1)).isoformat(),(school_today()+timedelta(days=1)).isoformat()))
def check(r,status):
 assert r.status_code==status,(r.status_code,r.text)
 return r.json()
def h(i):return {'Authorization':'Bearer '+check(c.post('/auth/login',json={'username':'user'+str(i),'password':'password-123456'}),200)['access_token']}
a,u,v,t=[h(i) for i in range(1,5)]
p='/api/v1/students/1/archive'; payload={'reason':'Administrative archive'}
check(c.post(p,headers=v,json=payload),403)
check(c.post(p,headers=t,json=payload),403)
check(c.post(p,headers=u,json={'reason':'  '}),422)
assert check(c.post(p,headers=u,json=payload),200)['status']=='inactive'
check(c.post(p,headers=a,json=payload),409)
assert check(c.get('/api/v1/students/1',headers=a),200)['status']=='inactive'
check(c.post('/attendance',headers=a,json={'student_id':1,'date':'2026-11-02','status':'present'}),422)
restore='/api/v1/students/1/restore'
edit={'name':'Student','class_name':'A','parent_phone':'08123456789','status':'active'}
check(c.patch('/api/v1/students/1',headers=a,json=edit),409)
check(c.patch('/api/v1/students/1',headers=t,json=edit),409)
with conn() as db:
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id,status) VALUES(2,'N2','Legacy','A','08123456789',2,'inactive')")
check(c.patch('/api/v1/students/2',headers=a,json=edit),409)
check(c.patch('/api/v1/students/2',headers=v,json=edit),409)
with conn() as db:
 assert db.execute('SELECT status FROM students WHERE id=2').fetchone()[0]=='inactive'
 db.execute('DELETE FROM students WHERE id=2')
check(c.post(restore,headers=v,json=payload),403)
check(c.post(restore,headers=t,json=payload),403)
check(c.post(restore,headers=u,json={'reason':' '}),422)
with conn() as db:db.execute('UPDATE units SET operational_active=0 WHERE id=1')
check(c.post(restore,headers=a,json=payload),409)
with conn() as db:db.execute('UPDATE units SET operational_active=1 WHERE id=1')
assert check(c.post(restore,headers=u,json={'reason':'Reviewed restore'}),200)['status']=='active'
check(c.post(restore,headers=a,json=payload),409)
check(c.patch('/api/v1/students/1',headers=t,json={**edit,'status':'inactive'}),403)
from academic_roster import historical_class
with conn() as db:
 assert historical_class(db,1,'2026/2027',school_today())==1
 assert db.execute("SELECT COUNT(*) FROM audit WHERE action='restore' AND object_id=1").fetchone()[0]==1
with conn() as db:
 for table in ['students','attendance','grades','invoices','payments','academic_memberships']:
  assert db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]==1,table
 assert db.execute("SELECT COUNT(*) FROM audit WHERE action='archive' AND object_type='student' AND object_id=1 AND actor_id=2").fetchone()[0]==1
 assert db.execute("SELECT reason FROM academic_membership_history WHERE action='inactive'").fetchone()[0]==payload['reason']
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
'''
    r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'db.sqlite')),capture_output=True,text=True,timeout=45)
    assert r.returncode==0,r.stdout+r.stderr
