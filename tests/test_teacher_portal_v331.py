import os,subprocess,sys,tempfile
from pathlib import Path

def test_teacher_portal():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
c=TestClient(app); today=datetime.now(ZoneInfo('Asia/Jakarta')).date(); day=str(today); start=str(today-timedelta(days=10)); end=str(today+timedelta(days=10))
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit in [(1,'teacher',1),(2,'teacher',1),(3,'student',1),(4,'teacher',2)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
 db.execute("INSERT INTO academic_years(id,unit_id,name,starts,ends,active) VALUES(1,1,'Y',?,?,1)",(start,end));db.execute('INSERT INTO academic_semester_periods VALUES(1,1,?,?)',(start,end))
 db.execute("INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(1,1,'A','Y'),(2,1,'B','Y')")
 db.execute("INSERT INTO academic_subjects(id,unit_id,code,name) VALUES(1,1,'M','Math')")
 db.execute("INSERT INTO academic_curricula(id,unit_id,code,name,school_year,active) VALUES(1,1,'C','Curriculum','Y',1)")
 db.execute("INSERT INTO academic_allocations(id,curriculum_id,subject_id,class_id,semester,category,periods_per_week) VALUES(1,1,1,1,1,'required',4),(2,1,1,2,1,'required',5)")
 db.execute('INSERT INTO academic_assignments(id,allocation_id,teacher_id) VALUES(1,1,1),(2,2,2)')
 db.execute("INSERT INTO academic_rooms(id,unit_id,name) VALUES(1,1,'A')")
 db.execute("INSERT INTO academic_slots(assignment_id,day,start_minute,end_minute,room,periods,room_id) VALUES(1,1,480,540,'A',2,1)")
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id,status) VALUES(1,'N1','Student A','A','secret',1,'active'),(2,'N2','Student B','B','secret',1,'active')")
 db.execute("INSERT INTO academic_memberships(student_id,class_id,school_year) VALUES(1,1,'Y'),(2,2,'Y')")
 db.execute("INSERT INTO lms_courses(id,assignment_id,title,category,description,status) VALUES(1,1,'Mine','x','','active'),(2,2,'Other','x','','active')")
 db.execute("INSERT INTO lms_tasks(course_id,title,instructions,opens_at,due_at,status) VALUES(1,'Task','',?,?, 'published')",(start,end))
 db.execute("INSERT INTO hr_directory_masters(id,unit_id,kind,name,active) VALUES(1,1,'department','D',1),(2,1,'position','P',1)")
 db.execute("INSERT INTO hr_directory_employees(id,unit_id,employee_no,name,department_id,position_id,employment,joined_on,user_id,active) VALUES(1,1,'E1','Teacher A',1,2,'permanent',?,1,1),(2,1,'E2','Teacher B',1,2,'permanent',?,2,1)",(start,start))
 db.execute("INSERT INTO hr_time_records(employee_id,unit_id,day,check_in,expected_start,expected_end,grace_minutes,late_minutes) VALUES(1,1,?,'08:05','08:00','16:00',0,5),(2,1,?,'08:10','08:00','16:00',0,10)",(day,day))
 db.execute("INSERT INTO hr_leave_requests(employee_id,unit_id,kind,starts,ends,days,reason,status,submitted_by,created_at) VALUES(1,1,'annual',?,?,1,'private','pending',1,?)",(day,day,day))
 db.execute("INSERT INTO calendar_entries(unit_id,kind,title,body,starts,ends,target,status,updated_at) VALUES(1,'announcement','Visible','hello',?,?,'teacher','published',?),(1,'announcement','Hidden','secret',?,?,'student','published',?),(2,'announcement','Other','secret',?,?,'all','published',?)",(day,day,day)*3)
def get(i,status=200):
 r=c.post('/auth/login',json={'username':'user'+str(i),'password':'password-123456'});assert r.status_code==200,r.text
 r=c.get('/api/v1/teacher-portal/overview',headers={'Authorization':'Bearer '+r.json()['access_token']});assert r.status_code==status,r.text
 if status==200:assert r.headers['cache-control']=='no-store';return r.json()
a=get(1);assert a['summary']['periods_per_week']==4,a;assert [x['id'] for x in a['assignments']]==[1];assert [x['student_id'] for x in a['roster']]==[1];assert 'parent_phone' not in a['roster'][0];assert len(a['schedule'])==1;assert [x['title'] for x in a['courses']]==['Mine'];assert len(a['tasks'])==1;assert a['employee']['employee_no']=='E1';assert a['hr_attendance'][0]['late_minutes']==5;assert 'reason' not in a['leaves'][0];assert [x['title'] for x in a['calendar']]==['Visible'];assert get(2)['summary']['periods_per_week']==5;get(3,403);assert get(4)['roster']==[]
with conn() as db:db.execute('UPDATE academic_assignments SET archived=1 WHERE id=1')
assert get(1)['roster']==[] and get(1)['courses']==[]
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
