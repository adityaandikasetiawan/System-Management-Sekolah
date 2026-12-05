import os,subprocess,sys,tempfile
from pathlib import Path

def test_notification_templates():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
c=TestClient(app); today=datetime.now(ZoneInfo('Asia/Jakarta')).date(); day=str(today)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit in [(1,'student',1),(2,'parent',1),(3,'student',2),(4,'teacher',1),(5,'parent',2)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id,status) VALUES(1,'N1','Student A','A','secret',1,'active'),(2,'N2','Student B','B','secret',2,'active'),(3,'N3','Student C','B','secret',2,'active')")
 db.execute('UPDATE users SET student_id=1 WHERE id=1');db.execute('UPDATE users SET student_id=2 WHERE id=3')
 db.execute('INSERT INTO guardian_students VALUES(2,1,1),(2,2,2),(5,3,1)')
 db.execute('INSERT INTO attendance(student_id,date,status,unit_id) VALUES(?,?,?,?)',(1,day,'present',1))
 db.execute("INSERT INTO invoices(id,student_id,period,fee_type,amount,discount,due_date,unit_id) VALUES(1,1,'2026-12','SPP',10000,1000,?,1),(2,2,'2026-12','SPP',50000,0,?,2)",(day,day))
 db.execute("INSERT INTO payments(id,invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(1,1,3000,'cash','R1',?,1)",(day,))
 db.execute("INSERT INTO finance_payment_adjustments(payment_id,actor_id,request_key,kind,amount,reason,reference,receipt_no,created_at) VALUES(1,4,'refund-key','refund',1000,'test','ref','R2',?)",(day,))
 db.execute("INSERT INTO semester_reports(student_id,unit_id,school_year,semester,revision,status,snapshot) VALUES(1,1,'2026',1,1,'draft','{}'),(1,1,'2026',1,2,'published','{\"subjects\":[]}')")
 db.execute("INSERT INTO calendar_entries(unit_id,kind,title,body,starts,ends,target,status,updated_at) VALUES(1,'announcement','Visible','hello',?,?,'all','published',?),(2,'announcement','Other unit','hello',?,?,'all','published',?),(1,'announcement','Draft','secret',?,?,'all','draft',?),(1,'announcement','Teacher','secret',?,?,'teacher','published',?)",(day,day,day)*4)
 db.execute("INSERT INTO discipline_kinds(id,unit_id,category,name,points,severity,active) VALUES(1,1,'test','test',5,'minor',1)")
 db.execute("INSERT INTO discipline_records(unit_id,student_id,kind_id,kind_name,category,severity,points,occurred_on,description,status,created_by,created_at) VALUES(1,1,1,'test','test','minor',5,?,'private','approved',4,?),(1,1,1,'test','test','minor',5,?,'private','pending',4,?)",(day,day,day,day))
 db.execute("INSERT INTO student_achievements(unit_id,student_id,category,title,achieved_on,level,status,created_by,created_at) VALUES(1,1,'academic','Visible achievement',?,'school','approved',4,?),(1,1,'academic','Hidden achievement',?,'school','pending',4,?)",(day,day,day,day))
def h(i):
 r=c.post('/auth/login',json={'username':'user'+str(i),'password':'password-123456'});assert r.status_code==200,r.text;return {'Authorization':'Bearer '+r.json()['access_token']}
a,p,b,t,q=[h(i) for i in range(1,6)]
base='/api/v1/notifications'
def inbox(h):
 r=c.get(base,headers=h);assert r.status_code==200,r.text;return r.json()
def domain(h):return [x for x in inbox(h)['items'] if x['id'].startswith('d:')]
with conn() as db:
 for i,role,unit in [(6,'admin',1),(7,'admin_unit',1),(8,'tu',1),(9,'admin_unit',2)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
admin,au,tu,other=[h(i) for i in range(6,10)]
path='/api/v1/notification-templates/1'; payload={'title':'Reminder $period','body':'Due $due_date'}
assert c.put(path+'/due',headers=other,json=payload).status_code==403
assert c.get(path,headers=a).status_code==403
assert c.put(path+'/due',headers=tu,json={'title':'$secret','body':'Test'}).status_code==422
assert c.put(path+'/due',headers=tu,json=payload).status_code==200
assert c.get(path,headers=au).json()['items'][0]['title']=='Reminder $period'
assert any(x['title']=='Reminder 2026-12' for x in domain(a))
assert any(x['title']=='Reminder 2026-12' for x in domain(p))
assert not any(x['title'].startswith('Reminder') for x in domain(b))
assert c.put(path+'/payment',headers=admin,json={'title':'Payment received','body':'Check portal'}).status_code==200
assert any(x['title']=='Payment received' for x in domain(a))
assert c.delete(path+'/due',headers=au).status_code==200
assert any(x['title']=='Tagihan belum lunas' for x in domain(a))
assert c.delete(path+'/payment',headers=other).status_code==403
'''
  subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},check=True)
