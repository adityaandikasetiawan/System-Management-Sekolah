import os,subprocess,sys,tempfile
from pathlib import Path

def test_employee_notifications():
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
base='/api/v1/notifications'
def inbox(i):
 r=c.get(base,headers=headers(i));assert r.status_code==200,r.text;return [x for x in r.json()['items'] if x['id'].startswith('h:')]
with conn() as db:
 db.execute("INSERT INTO hr_ops_categories(id,unit_id,name) VALUES(1,1,'Ops')")
 db.execute("INSERT INTO hr_ops_requests(id,unit_id,category_id,title,description,requester_id,status,employee_id,due_on,created_at) VALUES(1,1,1,'Private title','secret',2,'assigned',1,?,?)",(day,day))
 db.execute("INSERT INTO asset_categories(id,unit_id,name,active) VALUES(1,1,'Equipment',1)")
 db.execute("INSERT INTO asset_register(id,unit_id,category_id,code,name,condition,ownership,specification,serial_no,acquired_on,acquisition_cost,active) VALUES(1,1,1,'A1','Asset','good','owned','','','2026-01-01',0,1)")
 db.execute("INSERT INTO asset_operations(id,asset_id,unit_id,kind,description,requester_id,employee_id,due_on,status,created_at) VALUES(1,1,1,'loan','secret',2,1,?,'active',?)",(day,day))
items=inbox(1);assert len(items)==7,items
assert {x['category'] for x in items}=={'hr','operations','asset'}
assert 'secret' not in str(items) and 'private' not in str(items).lower()
assert len(inbox(2))==6, inbox(2)
assert not inbox(3) and not inbox(4) and not inbox(5)
key=items[0]['id'];assert c.post(base+'/'+key+'/read',headers=headers(2)).status_code==404
assert c.post(base+'/'+key+'/read',headers=headers(1)).status_code==200
assert next(x for x in inbox(1) if x['id']==key)['read_at']
assert c.post(base+'/read-all',headers=headers(1)).status_code==200
assert all(x['read_at'] for x in inbox(1))
with conn() as db:
 db.execute("UPDATE asset_operations SET status='completed' WHERE id=1")
 db.execute("UPDATE hr_ops_requests SET status='completed' WHERE id=1")
assert not any('due:' in x['id'] for x in inbox(1))
with conn() as db:db.execute('UPDATE hr_directory_employees SET active=0 WHERE id=1')
assert not inbox(1);assert c.post(base+'/'+key+'/read',headers=headers(1)).status_code==404
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
