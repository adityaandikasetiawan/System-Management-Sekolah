import os, subprocess, sys, tempfile
from pathlib import Path

def test_report_workflow():
 with tempfile.TemporaryDirectory() as d:
  code='''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from academic_reports import weighted
assert weighted({'task':[85],'daily':[80],'midterm':[90],'final':[88]},{'task':30,'daily':20,'midterm':20,'final':30})==85.9
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',1),(3,'teacher',1),(4,'principal',1),(5,'student',1),(6,'parent',1),(7,'admin_unit',2),(8,'student',1),(9,'staff',1),(10,'tu',1),(11,'librarian',1),(12,'counselor',1)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(i,'u'+str(i),hash_pw('password-123456'),role,unit,1 if i==5 else 2 if i==8 else None))
 for i in (1,2):db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,1)',(i,str(i),'Student '+str(i),'A','08123456789'))
 db.execute("INSERT INTO guardian_students VALUES(6,1,1)")
 db.execute("INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(1,1,'A','2026/2027')")
 db.execute("INSERT INTO academic_subjects(id,unit_id,code,name) VALUES(1,1,'M','Mathematics')")
def h(i):
 r=c.post('/auth/login',json={'username':'u'+str(i),'password':'password-123456'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
a,u,t,p,s,g,v,o,x,tu,librarian,counselor=[h(i) for i in range(1,13)]
def check(r,status):
 assert r.status_code==status,(r.status_code,r.text)
 return r.json()
b='/api/v1/academic/'
cur=check(c.post(b+'curricula',headers=u,json={'unit_id':1,'code':'K','name':'Curriculum','school_year':'2026/2027'}),201)['id']
al=check(c.post(b+'allocations',headers=u,json={'curriculum_id':cur,'subject_id':1,'class_id':1,'semester':1,'category':'required','periods_per_week':4}),201)['id']
asg=check(c.post(b+'assignments',headers=u,json={'allocation_id':al,'teacher_id':3}),201)['id']
check(c.post(b+'memberships',headers=u,json={'student_id':1,'class_id':1}),201)
b+='reports/'
w={'task':30,'daily':20,'midterm':20,'final':30}
check(c.put(b+'weights/'+str(asg),headers=u,json={**w,'task':31}),422)
check(c.put(b+'weights/'+str(asg),headers=v,json=w),403)
check(c.put(b+'weights/'+str(asg),headers=u,json=w),200)
period={'school_year':'2026/2027','semester':1}
check(c.post(b+'generate/1',headers=u,json=period),422)
for cat,score in [('task',85),('daily',80),('midterm',90),('final',88)]:
 with conn() as db:gid=db.execute("INSERT INTO grades(student_id,subject,kind,score,unit_id) VALUES(1,'Math','Legacy',?,1)",(score,)).lastrowid
 data={'assignment_id':asg,'category':cat,'reason':'Verified source'}
 check(c.post(b+'normalize/'+str(gid),headers=v,json=data),403)
 check(c.post(b+'normalize/'+str(gid),headers=t,json=data),403)
 check(c.post(b+'normalize/'+str(gid),headers=u,json=data),200)
 check(c.post(b+'normalize/'+str(gid),headers=u,json=data),409)
r=check(c.post(b+'generate/1',headers=u,json=period),201);id=str(r['id']);assert r['snapshot']['subjects'][0]['score']==85.9
recap=check(c.get('/api/v1/academic/semester-grades/1?school_year=2026/2027&semester=1',headers=u),200);assert recap[0]['average']==85.9 and recap[0]['calculation']=='weighted' and recap[0]['complete']

assert check(c.get(b+'student/1',headers=s),200)==[]
assert c.get(b+id+'/pdf',headers=g).status_code==403
check(c.post(b+id+'/transition',headers=u,json={'action':'publish'}),409)
check(c.post(b+id+'/transition',headers=u,json={'action':'submit'}),200)
check(c.post(b+id+'/transition',headers=u,json={'action':'approve'}),403)
check(c.post(b+id+'/transition',headers=p,json={'action':'approve'}),200)
check(c.post(b+id+'/transition',headers=u,json={'action':'publish'}),200)
for user in (s,g):
 r=c.get(b+id+'/pdf',headers=user);assert r.status_code==200 and r.content.startswith(b'%PDF-')
for user in (v,o,x,librarian,counselor):assert c.get(b+id+'/pdf',headers=user).status_code==403
for user in (a,u,t,p,tu):assert c.get(b+id+'/pdf',headers=user).status_code==200
assert check(c.get(b+'student/1',headers=g),200)[0]['status']=='published'
check(c.post('/api/v1/academic/linked-grades',headers=t,json={'assignment_id':asg,'student_id':1,'kind':'task','score':95}),201)
r2=check(c.post(b+'generate/1',headers=u,json=period),201);assert r2['revision']==2 and r2['snapshot']['subjects'][0]['score']==87.4
old=check(c.get(b+'student/1',headers=g),200);assert len(old)==1 and old[0]['snapshot']['subjects'][0]['score']==85.9
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(Path(d)/'db.sqlite')),capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
