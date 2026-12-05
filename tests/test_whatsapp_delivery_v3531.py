import os,subprocess,sys,tempfile
from pathlib import Path

def test_whatsapp_delivery():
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
from whatsapp_delivery import queue,deliver_one,SafeRetry,contacts,whatsapp_send
import os,json,hmac,hashlib
from unittest.mock import patch
import httpx
p='/api/v1/whatsapp-delivery'
assert c.get(p+'/preferences',headers=headers(1)).json()=={'whatsapp':False}
assert c.get(p+'/summary',headers=headers(1)).status_code==403
assert c.get(p+'/log',headers=headers(1)).status_code==403
assert c.put(p+'/preferences',headers=headers(1),json={'whatsapp':True}).status_code==200
verified={'1:user1':'+628123456789'}; inbox=app.state.notification_inbox
assert queue(conn,inbox,verified)==1
assert queue(conn,inbox,verified)==0
sent=[]
def fail(address):raise SafeRetry('offline')
assert deliver_one(conn,inbox,verified,fail)
with conn() as db:
 assert db.execute('SELECT status FROM wa_outbox').fetchone()[0]=='retry'
 db.execute("UPDATE wa_outbox SET next_at='2000-01-01'")
def send(address):sent.append(address);return 'wamid.test'
assert deliver_one(conn,inbox,verified,send)
assert sent==['+628123456789']
assert not deliver_one(conn,inbox,verified,send)
with conn() as db:assert db.execute('SELECT status,provider_id FROM wa_outbox').fetchone()[:]==('sent','wamid.test')
os.environ.update(NOTIFY_WA_APP_SECRET='test-secret',NOTIFY_WA_PHONE_ID='123',NOTIFY_WA_VERIFY_TOKEN='verify',NOTIFY_WA_GRAPH_VERSION='v99.0',NOTIFY_WA_TOKEN='dummy',NOTIFY_WA_TEMPLATE='portal_reminder',NOTIFY_VERIFIED_PHONES=json.dumps({'1:user1':'+628123456789','2:user2':'invalid'}))
assert contacts()==verified
assert c.get(p+'/webhook',params={'hub.mode':'subscribe','hub.verify_token':'verify','hub.challenge':'123'}).text=='123',c.get(p+'/webhook',params={'hub.mode':'subscribe','hub.verify_token':'verify','hub.challenge':'123'}).text
assert c.get(p+'/webhook',params={'hub.mode':'subscribe','hub.verify_token':'bad','hub.challenge':'123'}).status_code==403
raw=json.dumps({'object':'whatsapp_business_account','entry':[{'changes':[{'field':'messages','value':{'metadata':{'phone_number_id':'123'},'statuses':[{'id':'wamid.test','status':'delivered'},{'id':'unknown','status':'read'}]}}]}]}).encode()
assert c.post(p+'/webhook',content=raw).status_code==403
signature='sha256='+hmac.new(b'test-secret',raw,hashlib.sha256).hexdigest()
assert c.post(p+'/webhook',content=raw,headers={'X-Hub-Signature-256':signature}).json()=={'accepted':1}
assert c.post(p+'/webhook',content=raw,headers={'X-Hub-Signature-256':signature}).json()=={'accepted':0}
with patch('httpx.post',return_value=httpx.Response(200,json={'messages':[{'id':'wamid.mock'}]},request=httpx.Request('POST','https://graph.facebook.com')) ) as post:
 assert whatsapp_send('+628123456789')=='wamid.mock'
 assert post.call_args.kwargs['json']['type']=='template'
 assert post.call_args.kwargs['json']['to']=='628123456789'
with conn() as db:
 db.execute('DELETE FROM wa_receipts');db.execute('DELETE FROM wa_attempts');db.execute('DELETE FROM wa_outbox')
assert queue(conn,inbox,verified)==1
assert c.put(p+'/preferences',headers=headers(1),json={'whatsapp':False}).status_code==200
assert not deliver_one(conn,inbox,verified,send)
with conn() as db:assert db.execute('SELECT status FROM wa_outbox').fetchone()[0]=='cancelled'
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
