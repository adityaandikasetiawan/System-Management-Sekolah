import os, subprocess, sys, tempfile
from pathlib import Path

def test_active_roster_writes_and_history():
 with tempfile.TemporaryDirectory() as d:
  script='''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit in [(1,'admin',1),(2,'teacher',1),(3,'teacher',2)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'u'+str(i),hash_pw('password-123456'),role,unit))
 for i,cl in [(1,'A'),(2,'B')]:db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,1)',(i,str(i),'Student',cl,'081234567890'))
 db.execute("INSERT INTO teacher_classes VALUES(2,1,'A')")
 db.execute("INSERT INTO teacher_classes VALUES(3,2,'A')")
def h(i):
 r=c.post('/auth/login',json={'username':'u'+str(i),'password':'password-123456'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
def check(r,n):assert r.status_code==n,(r.status_code,r.text);return r.json()
a,t,x=[h(i) for i in (1,2,3)]
att={'student_id':1,'date':'2026-11-26','status':'present'}
g={'student_id':1,'subject':'Math','kind':'Quiz','score':80}
b={'unit_id':1,'class_name':'A','date':'2026-11-26','records':{'1':'late'}}
check(c.post('/attendance',json=att,headers=t),200)
gid=check(c.post('/grades',json=g,headers=t),200)['id']
check(c.post('/attendance',json={**att,'student_id':2},headers=t),403)
check(c.post('/grades',json=g,headers=x),403)
check(c.post('/api/v1/academic/attendance/batch',json=b,headers=t),200)
assert check(c.get('/academic/attendance-summary?month=2026-11',headers=t),200)[0]['counts']=={'late':1}
assert check(c.get('/academic/grade-summary/1',headers=t),200)['subjects'][0]['average']==80
with conn() as db:db.execute("UPDATE students SET status='graduated' WHERE id=1")
for who in (a,t):
 check(c.post('/attendance',json={**att,'status':'absent'},headers=who),422)
 check(c.post('/grades',json=g,headers=who),422)
 check(c.post('/api/v1/academic/attendance/batch',json=b,headers=who),422)
 check(c.patch('/api/v1/academic/grades/'+str(gid),json={'score':99,'reason':'Attempt'},headers=who),422)
assert check(c.get('/attendance/1',headers=t),200)[0]['status']=='late'
assert check(c.get('/grades/1',headers=t),200)==[{'subject':'Math','kind':'Quiz','score':80.0}]
with conn() as db:
 assert db.execute('SELECT COUNT(*) FROM grades').fetchone()[0]==1
 assert db.execute('SELECT COUNT(*) FROM grade_corrections').fetchone()[0]==0
'''
  p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'db.sqlite')},capture_output=True,text=True)
  assert p.returncode==0,p.stdout+p.stderr
