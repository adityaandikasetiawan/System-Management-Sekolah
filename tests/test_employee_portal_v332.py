import os,subprocess,sys,tempfile
from pathlib import Path

def test_employee_portal():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
c=TestClient(app); today=datetime.now(ZoneInfo('Asia/Jakarta')).date(); day=str(today); start=str(today-timedelta(days=10)); end=str(today+timedelta(days=10))
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit in [(1,'staff',1),(2,'teacher',1),(3,'student',1),(4,'staff',2),(5,'staff',1)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
 db.execute("INSERT INTO hr_directory_masters(id,unit_id,kind,name,active) VALUES(1,1,'department','D',1),(2,1,'position','P',1)")
 db.execute("INSERT INTO hr_directory_employees(id,unit_id,employee_no,name,department_id,position_id,employment,joined_on,user_id,active) VALUES(1,1,'E1','Employee A',1,2,'permanent',?,1,1),(2,1,'E2','Employee B',1,2,'permanent',?,2,1)",(start,start))
 db.execute("INSERT INTO hr_time_records(employee_id,unit_id,day,check_in,expected_start,expected_end,grace_minutes,late_minutes) VALUES(1,1,?,'08:05','08:00','16:00',0,5),(2,1,?,'08:10','08:00','16:00',0,10)",(day,day))
 db.execute('INSERT INTO hr_leave_quotas VALUES(1,?,12)',(today.year,))
 db.execute("INSERT INTO hr_leave_requests(employee_id,unit_id,kind,starts,ends,days,reason,status,submitted_by,created_at) VALUES(1,1,'annual',?,?,1,'private','approved',1,?)",(day,day,day))
 db.execute("INSERT INTO hr_contracts(employee_id,unit_id,reference,starts,ends,actor_id,created_at) VALUES(1,1,'C1',?,?,1,?),(2,1,'C2',?,?,2,?)",(start,end,day)*2)
 db.execute("INSERT INTO calendar_entries(unit_id,kind,title,body,starts,ends,target,status,updated_at) VALUES(1,'announcement','Visible','hello',?,?,'staff','published',?),(1,'announcement','Hidden','secret',?,?,'student','published',?),(2,'announcement','Other','secret',?,?,'all','published',?)",(day,day,day)*3)
def headers(i):
 r=c.post('/auth/login',json={'username':'user'+str(i),'password':'password-123456'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
def get(i,status=200):
 r=c.get('/api/v1/employee-portal/overview',headers=headers(i));assert r.status_code==status,r.text
 if status==200:assert r.headers['cache-control']=='no-store';return r.json()
a=get(1);assert a['profile']['employee_no']=='E1';assert a['profile']['department']=='D';assert a['summary']['late_minutes_30d']==5;assert a['summary']['remaining_days']==11;assert len(a['attendance'])==1;assert 'reason' not in a['leaves'][0];assert [x['reference'] for x in a['contracts']]==['C1'];assert [x['title'] for x in a['calendar']]==['Visible'];assert get(2)['summary']['quota_configured']==False;get(3,403);get(4,403);get(5,403)
h=headers(1); tomorrow=str(today+timedelta(days=1));payload={'employee_id':1,'kind':'permission','starts':tomorrow,'ends':tomorrow,'reason':'Test'}
r=c.post('/api/v1/hr-time/leaves',json=payload,headers=h);assert r.status_code==201,r.text
assert len(get(1)['leaves'])==2
r=c.post('/api/v1/hr-time/leaves',json={**payload,'employee_id':2},headers=h);assert r.status_code==403,r.text
with conn() as db:db.execute('UPDATE hr_directory_employees SET active=0 WHERE id=1')
get(1,403)
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
