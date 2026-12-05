import os, subprocess, sys, tempfile
from pathlib import Path

def test_academic_records_workflow():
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
a={'student_id':1,'date':'2026-11-26','status':'present'}
assert c.post('/attendance',json=a,headers=t).status_code==200
assert c.post('/attendance',json={**a,'status':'late'},headers=t).status_code==200
assert c.post('/attendance',json={**a,'date':'2026-02-30'},headers=t).status_code==422
assert c.post('/attendance',json={**a,'student_id':2},headers=t).status_code==403
assert c.post('/attendance',json=a,headers=s).status_code==403
g={'student_id':1,'subject':'Math','kind':'Quiz','score':80}
assert c.post('/grades',json=g,headers=t).status_code==200
assert c.post('/grades',json={**g,'score':100},headers=t).status_code==200
assert c.post('/grades',json={**g,'student_id':2},headers=t).status_code==403
for reader in [s,p]:
 r=c.get('/attendance/1',headers=reader);assert len(r.json())==1 and r.json()[0]['status']=='late'
 assert c.get('/academic/grade-summary/1',headers=reader).json()['subjects'][0]['average']==90
 assert c.get('/grades/2',headers=reader).status_code==403
for path in ['/attendance/1','/grades/1','/academic/grade-summary/1']:
 assert c.get(path,headers=x).status_code==403
 assert c.get(path).status_code==401
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(Path(d)/'db.sqlite')),capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
