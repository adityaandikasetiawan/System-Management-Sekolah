import os,subprocess,sys,tempfile
from pathlib import Path

def test_payment_rejection_notification():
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
 db.execute("INSERT INTO finance_payment_proofs(invoice_id,submitted_by,request_key,amount,reference,image,digest,status,created_at,reviewed_at,reason) VALUES(1,2,'proof1',1000,'private-ref',X'00','digest','rejected',?,?,'private reason')",(day,day))
assert any(x['title']=='Bukti pembayaran ditolak' for x in domain(p))
assert not any(x['title']=='Bukti pembayaran ditolak' for x in domain(a))
assert not any(x['title']=='Bukti pembayaran ditolak' for x in domain(b))
assert 'private reason' not in str(domain(p)) and 'private-ref' not in str(domain(p))
with conn() as db:db.execute("UPDATE finance_payment_proofs SET status='approved' WHERE request_key='proof1'")
assert not any(x['title']=='Bukti pembayaran ditolak' for x in domain(p))
items=domain(a);assert len(items)==5,items
assert len(domain(p))==6;assert len(domain(b))==1;assert not domain(q);assert not domain(t)
assert sum(x['title']=='Rapor tersedia' for x in items)==1
assert sum(x['category']=='finance' for x in items)==3
key=items[0]['id'];assert c.post(base+'/'+key+'/read',headers=b).status_code==404
assert c.post(base+'/'+key+'/read',headers=a).status_code==200
assert next(x for x in domain(a) if x['id']==key)['read_at'];assert not next(x for x in domain(p) if x['id']==key)['read_at']
assert c.post(base+'/read-all',headers=a).status_code==200;assert inbox(a)['unread']==0
with conn() as db:
 db.execute('DELETE FROM guardian_students WHERE user_id=2 AND student_id=1')
 db.execute("UPDATE semester_reports SET status='draft' WHERE revision=2")
 db.execute("UPDATE invoices SET discount=9000 WHERE id=1")
assert len(domain(p))==1;assert c.post(base+'/'+key+'/read',headers=p).status_code==404
assert len(domain(a))==3
'''
  subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},check=True)
