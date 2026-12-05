import os,subprocess,sys,tempfile
from pathlib import Path

def test_finance_notification_gaps():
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
 db.execute("UPDATE invoices SET due_date=? WHERE id=1",(str(today+timedelta(days=4)),))
assert not any(':due:' in x['id'] for x in domain(a))
with conn() as db:
 db.execute("UPDATE invoices SET due_date=? WHERE id=1",(str(today+timedelta(days=3)),))
assert any(':due:' in x['id'] for x in domain(a))
assert any('kuitansi: R1' in x['body'] and 'Rp 7000' in x['body'] and 'Belum lunas' in x['body'] for x in domain(a))
with conn() as db:
 db.execute("INSERT INTO payments(id,invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(2,1,7000,'bank_transfer','R3',?,1)",(day,))
 for i,role,unit in [(6,'admin',1),(7,'admin_unit',2)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
assert not any(':due:' in x['id'] for x in domain(a))
assert any('kuitansi: R3' in x['body'] and 'Rp 0' in x['body'] and 'Lunas' in x['body'] for x in domain(p))
assert not any('R3' in x['body'] for x in domain(b))
admin,other=h(6),h(7)
url='/api/v1/finance/cash-report'; q='?starts='+day+'&ends='+day
r=c.get(url+q,headers=admin);assert r.status_code==200,r.text
channels=r.json()['by_channel'];assert channels['cash']==dict(gross=3000,refunds=1000,reversals=0,net=2000,count=2),channels
assert channels['bank_transfer']['net']==7000
assert c.get(url+q,headers=other).json()['total']==0
assert c.get(url+q,headers=a).status_code==403
from openpyxl import load_workbook
from io import BytesIO
r=c.get(url+'.xlsx'+q,headers=admin);assert r.status_code==200,r.text
assert list(load_workbook(BytesIO(r.content))['Ringkasan Metode'].values)[1]==('cash',3000,1000,0,2000,2)
'''
  subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},check=True)
