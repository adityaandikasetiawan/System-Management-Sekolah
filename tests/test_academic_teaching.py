import os, subprocess, sys, tempfile
from pathlib import Path

def test_teaching():
 with tempfile.TemporaryDirectory() as d:
  code='''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',1),(3,'teacher',1),(4,'admin_unit',2),(5,'student',1)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
 for i,unit,year in [(1,1,'2026/2027'),(2,2,'2026/2027'),(3,1,'2025/2026')]:db.execute('INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(?,?,?,?)',(i,unit,'A',year))
 for i,unit in [(1,1),(2,1),(3,2)]:db.execute('INSERT INTO academic_subjects(id,unit_id,code,name) VALUES(?,?,?,?)',(i,unit,str(i),'Subject '+str(i)))
 db.execute("INSERT INTO teacher_classes VALUES(3,1,'A')")
def h(i):
 r=c.post('/auth/login',json={'username':'user'+str(i),'password':'password-123456'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
a,u,t,v,s=[h(i) for i in range(1,6)]
b='/api/v1/academic/'
def check(r,status):
 assert r.status_code==status,(r.status_code,r.text)
 return r.json()
with conn() as db:
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'N1','Student','A','08123456789',1)")
 db.execute("INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(6,'user6',?,'teacher',1)",(hash_pw('password-123456'),))
x={'unit_id':1,'code':'K26','name':'Kurikulum','school_year':'2026/2027'}
cur=check(c.post(b+'curricula',headers=u,json=x),201)['id']
y={'curriculum_id':cur,'subject_id':1,'class_id':1,'semester':1,'category':'required','periods_per_week':4}
al=check(c.post(b+'allocations',headers=u,json=y),201)['id']
p={'allocation_id':al,'teacher_id':3}
check(c.post(b+'assignments',headers=v,json=p),403)
check(c.post(b+'assignments',headers=u,json={**p,'teacher_id':5}),422)
id=check(c.post(b+'assignments',headers=u,json=p),201)['id']
check(c.post(b+'assignments',headers=u,json=p),409)
assert check(c.get(b+'assignments',headers=v),200)==[]
assert len(check(c.get(b+'assignments',headers=t),200))==1
slot={'assignment_id':id,'day':1,'start_minute':480,'end_minute':560,'room':'R1','periods':2}
check(c.post(b+'timetable',headers=u,json=slot),201)
check(c.post(b+'timetable',headers=u,json=slot),409)
check(c.post(b+'timetable',headers=u,json={**slot,'periods':3}),422)
check(c.post(b+'timetable',headers=v,json=slot),403)
g={'assignment_id':id,'student_id':1,'kind':'Exam','score':85}
check(c.post(b+'linked-grades',headers=h(6),json=g),403)
gid=check(c.post(b+'linked-grades',headers=t,json=g),201)['id']
check(c.post('/grades',headers=t,json={'student_id':1,'subject':'fake','kind':'Exam','score':85}),409)
assert check(c.get(b+'workload',headers=u),200)[0]['scheduled_periods']==2
check(c.delete(b+'allocations/'+str(al),headers=u),409)
check(c.put(b+'allocations/'+str(al),headers=u,json={**y,'periods_per_week':1}),409)
with conn() as db:db.execute("INSERT INTO teacher_classes VALUES(6,1,'A')")
check(c.patch(b+'grades/'+str(gid),headers=h(6),json={'score':70,'reason':'Correction'}),403)
check(c.patch(b+'grades/'+str(gid),headers=t,json={'score':90,'reason':'Correction'}),200)
with conn() as db:
 assert db.execute('SELECT subject FROM grades').fetchone()[0]=='Subject 1'
 assert db.execute('SELECT assignment_id FROM academic_grade_links').fetchone()[0]==id
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(Path(d)/'db.sqlite')),capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
