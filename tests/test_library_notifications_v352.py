import os,subprocess,sys,tempfile
from pathlib import Path

def test_library_notifications():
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
 db.execute("INSERT INTO library_catalog_categories(id,unit_id,name) VALUES(1,1,'Books')")
 db.execute("INSERT INTO library_catalog_books VALUES(1,1,1,'B1','Book','Author','Publisher','',2020,'',1)")
 db.execute("INSERT INTO library_catalog_copies VALUES(1,1,1,'C1','Shelf','good',1)")
 due=str(today-timedelta(days=1))
 db.execute("INSERT INTO library_circulation_loans(id,unit_id,copy_id,student_id,borrowed_on,due_on,days,fine_per_day,max_renewals,actor_id) VALUES(1,1,1,1,?,?,7,0,1,4)",(str(today-timedelta(days=8)),due))
def lib(h):return [x for x in domain(h) if x['category']=='library']
assert len(lib(a))==len(lib(p))==1;assert not lib(b) and not lib(q)
key=lib(a)[0]['id'];assert lib(a)[0]['title']=='Pengembalian buku terlambat'
assert c.post(base+'/'+key+'/read',headers=a).status_code==200
assert lib(a)[0]['read_at'] and not lib(p)[0]['read_at']
with conn() as db:db.execute('UPDATE library_circulation_loans SET due_on=? WHERE id=1',(str(today+timedelta(days=2)),))
assert lib(a)[0]['title']=='Pengingat pengembalian buku' and not lib(a)[0]['read_at']
with conn() as db:db.execute('DELETE FROM guardian_students WHERE user_id=2 AND student_id=1')
assert not lib(p)
with conn() as db:db.execute('UPDATE library_circulation_loans SET returned_on=? WHERE id=1',(day,))
assert not lib(a)
'''
  subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},check=True)
