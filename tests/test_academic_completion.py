import os, subprocess, sys, tempfile
from pathlib import Path

def test_batch_and_correction():
 with tempfile.TemporaryDirectory() as d:
  code='''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i,role in enumerate(['teacher','student','staff','parent'],1):
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(i,'u'+str(i),hash_pw('password-123456'),role,1,1 if role=='student' else None))
 for i,cl in [(1,'A'),(2,'B')]:
  db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,1)',(i,str(i),'Student',cl,'081234567890'))
 db.execute("INSERT INTO teacher_classes VALUES(1,1,'A')")
 db.execute('INSERT INTO guardian_students VALUES(4,1,1)')
def h(i):
 r=c.post('/auth/login',json={'username':'u'+str(i),'password':'password-123456'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
t,s,x,p=[h(i) for i in range(1,5)]
batch={'unit_id':1,'class_name':'A','date':'2026-11-26','records':{'1':'present'}}
assert c.post('/api/v1/academic/attendance/batch',json=batch,headers=t).status_code==200
assert c.post('/api/v1/academic/attendance/batch',json={**batch,'records':{'1':'late','2':'present'}},headers=t).status_code==403
assert c.get('/attendance/1',headers=s).json()[0]['status']=='present'
assert c.post('/api/v1/academic/attendance/batch',json=batch,headers=s).status_code==403
g={'student_id':1,'subject':'Math','kind':'Quiz','score':80}
assert c.post('/grades',json=g,headers=t).status_code==200
gid=c.get('/api/v1/academic/grades/1',headers=t).json()[0]['id']
assert c.patch('/api/v1/academic/grades/'+str(gid),json={'score':90,'reason':'Correction'},headers=t).status_code==200
assert c.patch('/api/v1/academic/grades/'+str(gid),json={'score':95,'reason':'Correction'},headers=s).status_code==403
assert c.get('/api/v1/academic/grades/1',headers=p).json()[0]['score']==90
with conn() as db:
 assert db.execute('SELECT old_score,new_score FROM grade_corrections').fetchone()[:]==(80,90)
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(Path(d)/'db.sqlite')),capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
