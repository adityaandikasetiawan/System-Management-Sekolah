import os,subprocess,sys,tempfile
from pathlib import Path

def test_delivery():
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
from notification_delivery import queue,deliver_one,SafeRetry
p='/api/v1/notification-delivery'
assert c.get(p+'/preferences',headers=headers(1)).json()=={'email':False}
assert c.get(p+'/summary',headers=headers(1)).status_code==403
assert c.put(p+'/preferences',headers=headers(1),json={'email':True}).status_code==200
verified={'1:user1':'verified@example.org'}; inbox=app.state.notification_inbox
assert queue(conn,inbox,verified)==1
assert queue(conn,inbox,verified)==0
sent=[]
def fail(address):raise SafeRetry('offline')
assert deliver_one(conn,inbox,verified,fail)
with conn() as db:
 assert db.execute('SELECT status FROM delivery_outbox').fetchone()[0]=='retry'
 db.execute("UPDATE delivery_outbox SET next_at='2000-01-01'")
assert deliver_one(conn,inbox,verified,sent.append)
assert sent==['verified@example.org']
assert not deliver_one(conn,inbox,verified,sent.append)
with conn() as db:
 assert db.execute('SELECT status FROM delivery_outbox').fetchone()[0]=='sent'
 assert db.execute('SELECT count(*) FROM delivery_attempts').fetchone()[0]==4
 db.execute('DELETE FROM delivery_attempts');db.execute('DELETE FROM delivery_outbox')
assert queue(conn,inbox,verified)==1
assert c.put(p+'/preferences',headers=headers(1),json={'email':False}).status_code==200
assert not deliver_one(conn,inbox,verified,sent.append)
with conn() as db:assert db.execute('SELECT status FROM delivery_outbox').fetchone()[0]=='cancelled'
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
