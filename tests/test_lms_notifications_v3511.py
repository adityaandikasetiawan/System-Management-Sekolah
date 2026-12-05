import os, subprocess, sys, tempfile
from pathlib import Path

def test_lms_notifications():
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
b='/api/v1/lms/courses';d={'assignment_id':1,'title':'Math course'}
check(c.post(b,json=d,headers=o),403);check(c.post(b,json=d,headers=v),403)
id=check(c.post(b,json=d,headers=t),201)['id'];check(c.post(b,json=d,headers=t),409)
assert check(c.get(b,headers=s),200)==[]
p=b+'/'+str(id);m={'title':'Lesson','body':'Text','url':'https://example.org/lesson'}
mid=check(c.post(p+'/materials',json=m,headers=t),201)['id'];mp=p+'/materials/'+str(mid)
check(c.put(mp+'/pdf',json={'content':'not base64'},headers=t),422)
pdf=b'%PDF-1.4\n%%EOF';check(c.put(mp+'/pdf',json={'content':base64.b64encode(pdf).decode()},headers=t),200)
check(c.put(p,json={**d,'status':'active'},headers=t),200)
assert check(c.get(p+'/materials',headers=s),200)==[]
check(c.get(mp+'/pdf',headers=s),404)
check(c.put(mp,json={**m,'published':True},headers=t),200)
assert len(check(c.get(p+'/materials',headers=s),200))==1
assert c.get(mp+'/pdf',headers=s).content==pdf
check(c.get(mp+'/pdf',headers=x),403);check(c.get(mp+'/pdf',headers=o),403);check(c.get(mp+'/pdf'),401)
check(c.put(mp+'/progress',json={'completed':True},headers=s),200)
assert check(c.get(p+'/materials',headers=s),200)[0]['completed']
check(c.put(mp+'/progress',json={'completed':False},headers=s),200)
assert not check(c.get(p+'/materials',headers=s),200)[0]['completed']
from datetime import datetime,timezone,timedelta
now=datetime.now(timezone.utc)
path=p+'/tasks'; d={'title':'Assignment','instructions':'Answer','opens_at':(now-timedelta(days=2)).isoformat(),'due_at':(now-timedelta(days=1)).isoformat()}
tid=check(c.post(path,json=d,headers=t),201)['id']; tp=path+'/'+str(tid)
assert check(c.get(path,headers=s),200)==[]
check(c.post(tp+'/submissions',json={'body':'answer'},headers=s),404)
check(c.put(tp+'/pdf',json={'content':base64.b64encode(pdf).decode()},headers=t),200)
check(c.put(tp,json={**d,'status':'published'},headers=t),200)
assert c.get(tp+'/pdf',headers=s).content==pdf
check(c.get(tp+'/pdf',headers=x),403)
check(c.post(tp+'/submissions',json={'body':''},headers=s),422)
check(c.post(tp+'/submissions',json={'body':'answer'},headers=o),403)
r=check(c.post(tp+'/submissions',json={'body':'answer','content':base64.b64encode(pdf).decode()},headers=s),201);assert r['late'] and r['attempt']==1
assert c.get(tp+'/submissions/'+str(r['id'])+'/pdf',headers=s).content==pdf
check(c.get(tp+'/submissions/'+str(r['id'])+'/pdf',headers=x),403)
assert check(c.post(tp+'/submissions',json={'body':'revision'},headers=s),201)['attempt']==2
assert len(check(c.get(tp+'/submissions',headers=t),200))==2
assert check(c.get(tp+'/roster',headers=t),200)[0]['status']=='late'
check(c.put(tp,json={**d,'title':'Changed','status':'published'},headers=t),409)
check(c.put(tp+'/pdf',json={'content':base64.b64encode(pdf).decode()},headers=t),409)
d2={**d,'title':'New assignment','due_at':(now+timedelta(days=1)).isoformat(),'status':'published'}
t2=path+'/'+str(check(c.post(path,json=d2,headers=t),201)['id'])
assert check(c.get(t2+'/roster',headers=t),200)[0]['status']=='missing'
assert not check(c.post(t2+'/submissions',json={'body':'on time'},headers=s),201)['late']
gp=tp+'/grades'; mark={'submission_id':r['id'],'score':85,'feedback':'Good','publish':False}
check(c.post(gp,json=mark,headers=o),403);check(c.post(gp,json=mark,headers=v),403);check(c.post(gp,json=mark,headers=s),403)
check(c.post(gp,json={**mark,'score':101},headers=t),422)
check(c.post(gp,json=mark,headers=t),201);assert check(c.get(gp,headers=s),200)==[]
with conn() as db:assert db.execute('SELECT COUNT(*) FROM grades').fetchone()[0]==0
pub={**mark,'publish':True,'reason':'Publish reviewed answer'}
check(c.post(gp,json=pub,headers=t),201);check(c.post(gp,json=pub,headers=t),201)
assert check(c.get(gp,headers=s),200)[0]['score']==85
check(c.get(gp,headers=x),403)
with conn() as db:
 assert db.execute('SELECT COUNT(*) FROM grades').fetchone()[0]==1
 gid=db.execute('SELECT grade_id FROM lms_grade_links').fetchone()[0]
 assert db.execute('SELECT category FROM report_grade_mapping WHERE grade_id=?',(gid,)).fetchone()[0]=='task'
check(c.patch('/api/v1/academic/grades/'+str(gid),json={'score':90,'reason':'Direct edit'},headers=a),409)
check(c.post(gp,json={**pub,'score':92,'reason':'Correction'},headers=t),201)
with conn() as db:
 assert db.execute('SELECT COUNT(*) FROM grades').fetchone()[0]==1
 assert db.execute('SELECT score FROM grades WHERE id=?',(gid,)).fetchone()[0]==92
 assert db.execute('SELECT COUNT(*) FROM lms_grade_revisions').fetchone()[0]==3
with conn() as db:db.execute('INSERT INTO report_weights VALUES(?,?)',(1,'{"task":100,"daily":0,"midterm":0,"final":0}'))
summary=check(c.get('/api/v1/academic/semester-grades/1',params={'school_year':'2026/2027','semester':1},headers=s),200)
assert summary[0]['average']==92 and summary[0]['calculation']=='weighted',summary
def notifications(h):
 return check(c.get('/api/v1/notifications',headers=h),200)['items']
assert any(n['title']=='Tugas tersedia' for n in notifications(s))
assert any(n['title']=='Nilai tugas tersedia' for n in notifications(s))
assert not any(n['title']=='Pengingat tugas' for n in notifications(s))
assert not any(n['category']=='academic' for n in notifications(x))
t3=check(c.post(path,json={**d2,'title':'Unsubmitted'},headers=t),201)['id']
assert any(n['title']=='Pengingat tugas' for n in notifications(s))
check(c.put(tp,json={**d,'status':'archived'},headers=t),200)
assert not any(n['title']=='Nilai tugas tersedia' for n in notifications(s))
check(c.get(tp+'/submissions',headers=s),404)
with conn() as db:db.execute('UPDATE academic_memberships SET class_id=2 WHERE student_id=1')
check(c.get(mp+'/pdf',headers=s),403)
assert not any(n['category']=='academic' for n in notifications(s))
check(c.delete(mp,headers=t),200)
assert c.get('/site/cms-contact.js').status_code==200
assert c.get('/site/unit-contact.js').status_code==200
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
