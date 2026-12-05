import os, subprocess, sys, tempfile
from pathlib import Path

def test_teaching_lifecycle():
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
# Independent conflicts with isolated teacher/class/room dimensions.
with conn() as db:
 db.execute("INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(4,1,'B','2026/2027')")
 db.execute("INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(5,1,'C','2026/2027')")
 db.execute("INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(7,'user7',?,'teacher',1)",(hash_pw('password-123456'),))
for cl,sub,teacher in [(4,2,3),(1,2,6),(5,2,7)]:
 aid=check(c.post(b+'allocations',headers=u,json={**y,'class_id':cl,'subject_id':sub}),201)['id']
 assignment=check(c.post(b+'assignments',headers=u,json={'allocation_id':aid,'teacher_id':teacher}),201)['id']
 expected={4:'Teacher conflict',1:'Class conflict',5:'Room conflict'}[cl]
 attempt={**slot,'assignment_id':assignment,'room':'r1' if cl==5 else 'r2'}
 assert check(c.post(b+'timetable',headers=u,json=attempt),409)['detail']==expected
check(c.put(b+'teachers/3/workload-limit',headers=u,json={'max_periods':7}),409)
check(c.put(b+'teachers/3/workload-limit',headers=v,json={'max_periods':8}),403)
check(c.put(b+'teachers/3/workload-limit',headers=u,json={'max_periods':8}),200)
check(c.put(b+'allocations/'+str(al),headers=u,json={**y,'periods_per_week':5}),409)
check(c.post(b+'rooms',headers=u,json={'unit_id':2,'name':'X'}),403)
check(c.post(b+'rooms',headers=u,json={'unit_id':1,'name':'R1'}),409)
check(c.post(b+'rooms',headers=u,json={'unit_id':1,'name':'Lab'}),201)
assert len(check(c.get(b+'rooms',headers=v),200))==0
sid=check(c.get(b+'timetable',headers=u),200)[0]['id']
check(c.patch(b+'timetable/'+str(sid),headers=v,json={'day':2,'start_minute':480}),403)
check(c.patch(b+'timetable/'+str(sid),headers=u,json={'day':2,'start_minute':480}),200)
check(c.post(b+'memberships',headers=u,json={'student_id':1,'class_id':1}),201)
check(c.post(b+'memberships',headers=u,json={'student_id':1,'class_id':1}),409)
check(c.get(b+'memberships/1',headers=v),403)
check(c.post(b+'session-attendance',headers=t,json={'slot_id':sid,'date':'2026-11-24','records':{'1':'present'}}),200)
assert [r['id'] for r in check(c.get(b+'session-roster/'+str(sid)+'?date=2026-11-24',headers=t),200)]==[1]
check(c.get(b+'session-roster/'+str(sid)+'?date=2026-11-24',headers=v),403)
check(c.post(b+'session-attendance',headers=t,json={'slot_id':sid,'date':'2026-11-25','records':{'1':'present'}}),422)
check(c.patch(b+'timetable/'+str(sid),headers=u,json={'day':3,'start_minute':480}),409)
check(c.delete(b+'timetable/'+str(sid),headers=u),409)
from datetime import timedelta
import academic_teaching as teaching
orig=teaching.school_today
teaching.school_today=lambda:__import__('datetime').date(2026,11,24)
with conn() as db:
 db.execute("INSERT INTO academic_years(unit_id,name,starts,ends,active) VALUES(1,'2026/2027','2026-07-01','2027-06-30',1)")
check(c.post(b+'sessions/'+str(sid)+'/changes',headers=v,json={'original_date':'2026-12-01','reason':'Cancelled'}),403)
check(c.post(b+'sessions/'+str(sid)+'/changes',headers=u,json={'original_date':'2026-11-24','reason':'Cancelled'}),409)
check(c.post(b+'sessions/'+str(sid)+'/changes',headers=u,json={'original_date':'2026-12-01','reason':'Cancelled'}),200)
check(c.post(b+'session-attendance',headers=t,json={'slot_id':sid,'date':'2026-12-01','records':{'1':'present'}}),409)
check(c.post(b+'sessions/'+str(sid)+'/changes',headers=u,json={'original_date':'2026-12-08','new_date':'2026-12-09','start_minute':600,'reason':'Rescheduled'}),200)
check(c.post(b+'session-attendance',headers=t,json={'slot_id':sid,'date':'2026-12-09','records':{'1':'present'}}),200)
cal=check(c.get(b+'calendar?start=2026-12-08&days=2',headers=u),200)
assert len([x for x in cal if x['id']==sid])==1
assert next(x for x in cal if x['id']==sid)['start_minute']==600
assert next(x for x in cal if x['id']==sid)['rescheduled']
assert check(c.get(b+'calendar?start=2026-12-08&days=2',headers=v),200)==[]
period=b+'semester-periods/1/'
check(c.put(period+'1',headers=v,json={'starts':'2026-07-01','ends':'2026-12-31'}),403)
check(c.put(period+'1',headers=u,json={'starts':'2026-07-01','ends':'2026-12-31'}),200)
check(c.put(period+'2',headers=u,json={'starts':'2026-12-31','ends':'2027-06-30'}),409)
check(c.put(period+'2',headers=u,json={'starts':'2027-01-01','ends':'2027-06-30'}),200)
check(c.put(period+'1',headers=u,json={'starts':'2026-07-01','ends':'2026-11-30'}),409)
assert len(check(c.get(b+'semester-periods/1',headers=t),200))==2
assert not check(c.get(b+'calendar?start=2027-01-05&days=1',headers=u),200)
assert not check(c.get(b+'calendar?start=2026-12-08&days=2&semester=2',headers=u),200)
check(c.post(b+'session-attendance',headers=t,json={'slot_id':sid,'date':'2027-01-05','records':{'1':'present'}}),422)

check(c.get(b+'sessions/'+str(sid)+'/changes',headers=v),403)
check(c.post(b+'memberships/1/move',headers=v,json={'class_id':4,'reason':'Move class'}),403)
check(c.post(b+'memberships/1/move',headers=u,json={'class_id':4,'reason':'Move class'}),200)
check(c.post(b+'memberships/1/move',headers=u,json={'class_id':1,'reason':'Return class'}),200)
assert len(check(c.get(b+'membership-history/1',headers=u),200))==5
check(c.patch('/api/v1/students/1',headers=v,json={'name':'Student','class_name':'B','parent_phone':'08123456789','status':'active'}),403)
for name in ['B','A']:
 check(c.patch('/api/v1/students/1',headers=u,json={'name':'Student','class_name':name,'parent_phone':'08123456789','status':'active'}),200)
assert check(c.get(b+'memberships/1',headers=u),200)[0]['class_name']=='A'
assert len(check(c.get(b+'membership-history/1',headers=u),200))==9

teaching.school_today=orig
report=check(c.get(b+'semester-grades/1?school_year=2026/2027&semester=1',headers=u),200)
assert report[0]['average']==90
assert check(c.get(b+'semester-grades/1?school_year=2026/2027&semester=2',headers=u),200)==[]
check(c.post('/admin/teacher-classes',headers=u,json={'teacher_user_id':3,'unit_id':1,'class_name':'A'}),200)
check(c.patch(b+'assignments/'+str(id),headers=v,json={'teacher_id':6,'reason':'Replacement'}),403)
from datetime import timedelta
import academic_teaching as teaching
original_today=teaching.school_today
future=original_today()+timedelta(days=1)
check(c.patch(b+'assignments/'+str(id),headers=u,json={'teacher_id':6,'reason':'Replacement tomorrow','effective_date':future.isoformat()}),200)
assert check(c.get(b+'assignments/'+str(id)+'/pending',headers=u),200)['teacher_id']==6
check(c.get(b+'assignments/'+str(id)+'/pending',headers=v),403)
check(c.post(b+'assignments/'+str(id)+'/apply-pending',headers=u),409)
assert any(x['id']==id for x in check(c.get(b+'assignments',headers=t),200))
assert app.state.run_due_replacements()==[]
teaching.school_today=lambda:future
unit_status='/admin/units/1/operational-status'
check(c.patch(unit_status,headers=a,json={'active':False}),200)
check(c.post(b+'assignments/'+str(id)+'/apply-pending',headers=a),409)
check(c.patch(b+'assignments/'+str(id),headers=a,json={'teacher_id':6,'reason':'Blocked replacement'}),409)
check(c.post(b+'assignments',headers=a,json=p),409)
check(c.patch(b+'timetable/'+str(sid),headers=a,json={'day':2,'start_minute':600}),409)
check(c.delete(b+'timetable/'+str(sid),headers=a),409)
assert app.state.run_due_replacements()==[{'assignment_id':id,'status':'blocked','reason':'Unit is operationally inactive'}]
assert check(c.get(b+'assignments/'+str(id)+'/pending',headers=a),200)['teacher_id']==6
with conn() as db:
 assert db.execute('SELECT teacher_id FROM academic_assignments WHERE id=?',(id,)).fetchone()[0]==3
 assert db.execute('SELECT 1 FROM academic_slots WHERE id=?',(sid,)).fetchone()
check(c.get(b+'assignments',headers=u),401)
check(c.patch(unit_status,headers=a,json={'active':True}),200)
u,t=h(2),h(3)
assert app.state.run_due_replacements()==[{'assignment_id':id,'status':'applied'}]
assert app.state.run_due_replacements()==[]
teaching.school_today=original_today
assert check(c.get(b+'assignments/'+str(id)+'/pending',headers=u),200) is None
with conn() as db:
 assert db.execute("SELECT 1 FROM teacher_classes WHERE user_id=3 AND unit_id=1 AND class_name='A'").fetchone()
 assert db.execute('SELECT effective_date FROM academic_assignment_history WHERE assignment_id=? ORDER BY id DESC',(id,)).fetchone()[0]==future.isoformat()

check(c.post(b+'linked-grades',headers=t,json=g),403)
check(c.patch(b+'assignments/'+str(id),headers=u,json={'reason':'Archive'}),200)
assert not any(x['assignment_id']==id for x in check(c.get(b+'timetable',headers=u),200))
check(c.patch(b+'assignments/'+str(id),headers=u,json={'teacher_id':6,'reason':'Restore'}),200)
check(c.patch(b+'teachers/6/status',headers=u,json={'active':False}),200)
assert not any(x['assignment_id']==id for x in check(c.get(b+'timetable',headers=u),200))
assert len(check(c.get(b+'assignments/'+str(id)+'/history',headers=u),200))==4
room=next(r for r in check(c.get(b+'rooms',headers=u),200) if r['name']=='r1')
check(c.patch(b+'rooms/'+str(room['id']),headers=v,json={'name':'new','capacity':20}),403)
check(c.patch(b+'rooms/'+str(room['id']),headers=u,json={'name':'new','capacity':20,'active':False}),200)
check(c.patch(b+'teachers/6/status',headers=u,json={'active':True}),200)
check(c.patch(b+'assignments/'+str(id),headers=u,json={'teacher_id':6,'reason':'Restore'}),409)
assert len(check(c.get(b+'session-attendance/'+str(sid),headers=u),200))==2
check(c.get(b+'session-attendance/'+str(sid),headers=v),403)
with conn() as db:
 assert db.execute('SELECT room_id FROM academic_slots WHERE id=?',(sid,)).fetchone()[0]==room['id']
 assert db.execute('SELECT room FROM academic_slots WHERE id=?',(sid,)).fetchone()[0]=='new'

# Active scheduled teacher transfer: old access and session revoked, schedule retained but hidden.
other=next(x for x in check(c.get(b+'assignments',headers=u),200) if x['teacher_id']==7)
other_slot=check(c.post(b+'timetable',headers=u,json={'assignment_id':other['id'],'day':4,'start_minute':600,'end_minute':680,'room':'Lab','periods':2}),201)['id']
old=h(7)
check(c.post('/admin/teacher-classes',headers=u,json={'teacher_user_id':7,'unit_id':1,'class_name':'C'}),200)
check(c.post(b+'teachers/7/transfer',headers=a,json={'unit_id':2,'reason':'Transfer active teacher'}),200)
check(c.get(b+'assignments',headers=old),401)
assert not any(x['id']==other_slot for x in check(c.get(b+'timetable',headers=u),200))
with conn() as db:
 assert db.execute('SELECT archived FROM academic_assignments WHERE id=?',(other['id'],)).fetchone()[0]==1
 assert db.execute('SELECT 1 FROM academic_slots WHERE id=?',(other_slot,)).fetchone()
 assert not db.execute('SELECT 1 FROM teacher_classes WHERE user_id=7').fetchone()
 assert not db.execute('SELECT 1 FROM academic_independent_class_grants WHERE user_id=7').fetchone()
 assert db.execute('SELECT subject FROM grades').fetchone()[0]=='Subject 1'
 assert db.execute('SELECT assignment_id FROM academic_grade_links').fetchone()[0]==id
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(Path(d)/'db.sqlite')),capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
