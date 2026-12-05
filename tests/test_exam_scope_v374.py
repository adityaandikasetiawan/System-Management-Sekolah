import os, subprocess, sys, tempfile
from pathlib import Path

def test_exam_current_roster():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
import base64
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit,sid in [(1,'admin',1,None),(2,'teacher',1,None),(3,'teacher',1,None),(4,'student',1,1),(5,'student',1,2),(6,'admin_unit',2,None)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit,sid))
 db.execute("INSERT INTO academic_years(unit_id,name,starts,ends,active) VALUES(1,'2026/2027','2026-07-01','2027-06-30',1)")
 for i in (1,2):
  db.execute('INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(?,1,?,?)',(i,str(i),'2026/2027'))
  db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,1)',(i,str(i),'Student',str(i),'08123456789'))
  db.execute('INSERT INTO academic_memberships(student_id,class_id,school_year) VALUES(?,?,?)',(i,i,'2026/2027'))
 db.execute("INSERT INTO academic_subjects(id,unit_id,code,name) VALUES(1,1,'M','Math')")
 db.execute("INSERT INTO academic_curricula(id,unit_id,code,name,school_year,active) VALUES(1,1,'C','Curriculum','2026/2027',1)")
 db.execute("INSERT INTO academic_allocations(id,curriculum_id,subject_id,class_id,semester,category,periods_per_week) VALUES(1,1,1,1,1,'required',4)")
 db.execute('INSERT INTO academic_assignments(id,allocation_id,teacher_id) VALUES(1,1,2)')
def h(i):
 r=c.post('/auth/login',json={'username':'user'+str(i),'password':'password-123456'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
a,t,o,s,x,v=[h(i) for i in range(1,7)]
def check(r,n):
 assert r.status_code==n,(r.status_code,r.text)
 return r.json()
b='/api/v1/exam-management/'
with conn() as db:
 db.execute("INSERT INTO academic_rooms(id,unit_id,name,capacity) VALUES(1,1,'A',1),(2,1,'B',5),(3,2,'Other',5)")
 db.execute("INSERT INTO academic_allocations(id,curriculum_id,subject_id,class_id,semester,category,periods_per_week) VALUES(2,1,1,2,1,'required',4)")
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(3,'3','Third','1','08123456789',1)")
 db.execute("INSERT INTO academic_memberships(student_id,class_id,school_year) VALUES(3,1,'2026/2027')")
p={'year_id':1,'semester':1,'name':'UTS','kind':'midterm','starts':'2026-12-01','ends':'2026-12-20'}
check(c.post(b+'periods',json=p,headers=v),403)
check(c.post(b+'periods',json=p,headers=t),403)
pid=check(c.post(b+'periods',json=p,headers=a),201)['id']
d={'period_id':pid,'allocation_id':1,'day':'2026-12-10','start_minute':480,'end_minute':540}
eid=check(c.post(b+'schedules',json=d,headers=a),201)['id'];ep=b+'schedules/'+str(eid)
assert check(c.get(b+'schedules',headers=s),200)==[]
check(c.post(b+'schedules',json=d,headers=a),409)
check(c.post(b+'schedules',json={**d,'day':'2027-01-01'},headers=a),422)
check(c.put(ep+'/rooms',json={'room_id':1,'student_ids':[1,3]},headers=a),409)
check(c.put(ep+'/rooms',json={'room_id':3,'student_ids':[1]},headers=a),422)
check(c.put(ep+'/rooms',json={'room_id':2,'student_ids':[2]},headers=a),422)
check(c.put(ep+'/rooms',json={'room_id':1,'student_ids':[1]},headers=a),200)
check(c.patch(ep+'/status',json={'status':'published'},headers=a),409)
check(c.put(ep+'/rooms',json={'room_id':2,'student_ids':[3]},headers=a),200)
second=check(c.post(b+'schedules',json={**d,'allocation_id':2},headers=a),201)['id']
check(c.put(b+'schedules/'+str(second)+'/rooms',json={'room_id':2,'student_ids':[2]},headers=a),409)
check(c.get(ep+'/roster',headers=v),403)
check(c.get(ep+'/roster',headers=s),403)
check(c.patch(ep+'/status',json={'status':'published'},headers=a),200)
assert check(c.get(b+'schedules',headers=s),200)[0]['room']=='A'
assert check(c.get(b+'schedules',headers=x),200)==[]
assert len(check(c.get(b+'schedules',headers=t),200))==1
assert check(c.get(b+'schedules',headers=o),200)==[]
assert c.get(ep+'/cards.pdf',headers=s).content.startswith(b'%PDF')
assert c.get(ep+'/cards.pdf',headers=a).content.startswith(b'%PDF')
check(c.get(ep+'/cards.pdf?student_id=3',headers=s),403)
check(c.get(ep+'/cards.pdf',headers=v),403)
check(c.put(ep+'/proctors',json={'room_id':1,'teacher_id':3},headers=a),200)
check(c.put(ep+'/proctors',json={'room_id':2,'teacher_id':3},headers=a),409)
assert len(check(c.get(b+'schedules',headers=o),200))==1
assert len(check(c.get(ep+'/room-roster',headers=o),200))==1
check(c.get(ep+'/room-roster',headers=t),403)
check(c.put(ep+'/attendance/3',json={'status':'present'},headers=o),403)
check(c.put(ep+'/attendance/1',json={'status':'present'},headers=o),200)
check(c.put(ep+'/attendance/1',json={'status':'sick'},headers=o),422)
check(c.put(ep+'/attendance/1',json={'status':'sick','reason':'Correction'},headers=o),200)
assert len(check(c.get(ep+'/attendance/1',headers=o),200))==2
check(c.patch(ep+'/status',json={'status':'cancelled'},headers=a),409)
with conn() as db:db.execute('UPDATE academic_memberships SET class_id=2 WHERE student_id=1')
assert check(c.get(ep+'/room-roster',headers=o),200)==[]
check(c.put(ep+'/attendance/1',json={'status':'present','reason':'Late correction'},headers=o),403)
check(c.get(ep+'/attendance/1',headers=o),403)
check(c.get(ep+'/cards.pdf',headers=s),403)
assert len(check(c.get(ep+'/attendance/1',headers=a),200))==2
assert len(check(c.get(ep+'/room-roster',headers=a),200))==2
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
