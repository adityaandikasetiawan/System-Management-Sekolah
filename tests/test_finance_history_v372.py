import os, subprocess, sys, tempfile
from pathlib import Path

def test_finance_historical_read_after_transfer():
    with tempfile.TemporaryDirectory() as d:
        script=r'''
import os
from datetime import date,timedelta
from main import app,conn,hash_pw
from academic_teaching import school_today
from fastapi.testclient import TestClient
c=TestClient(app)
today=school_today(); past=(today-timedelta(days=2)).isoformat()
with conn() as db:
 for i in (1,2,3):
  db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'unit-'+str(i)))
  db.execute('INSERT INTO academic_years(unit_id,name,starts,ends,active) VALUES(?,?,?,?,1)',(i,'AY',(today-timedelta(days=100)).isoformat(),(today+timedelta(days=100)).isoformat()))
  db.execute('INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(?,?,?,?)',(i,i,'Class '+str(i),'AY'))
 for uid,role,unit,student in [(1,'admin',1,None),(2,'admin_unit',1,None),(3,'admin_unit',2,None),(4,'admin_unit',3,None),(5,'student',1,1),(6,'parent',1,None),(7,'teacher',2,None),(8,'parent',1,None)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(uid,'user'+str(uid),hash_pw('secure-password-123'),role,unit,student))
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'N1','Student','Class 1','081234567890',1)")
 db.execute('INSERT INTO guardian_students VALUES(6,1,1)')
 db.execute("INSERT INTO teacher_classes VALUES(7,2,'Class 2')")
 db.execute("INSERT INTO academic_memberships(student_id,class_id,school_year) VALUES(1,1,'AY')")
 db.execute("UPDATE academic_membership_history SET at=? WHERE student_id=1",(past+' 00:00:00',))
 db.execute("INSERT INTO grades(student_id,subject,kind,score,unit_id) VALUES(1,'History','task',91,1)")
 db.execute("INSERT INTO attendance(student_id,date,status,unit_id) VALUES(1,?,'present',1)",(past,))
 db.execute("INSERT INTO invoices(id,student_id,period,fee_type,amount,due_date,unit_id) VALUES(1,1,'2026-11','SPP',10000,?,1)",(past,))
 db.execute("INSERT INTO payments(invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(1,5000,'cash','R1',?,1)",(past,))
def h(i):
 r=c.post('/auth/login',json={'username':'user'+str(i),'password':'secure-password-123'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
a,old,new,other,student,parent,teacher,unlinked=[h(i) for i in range(1,9)]
b='/api/v1/academic/'; url=b+'memberships/1/transfer-unit'; payload={'class_id':2,'reason':'Approved inter-unit transfer'}
def check(r,code):
 assert r.status_code==code,(r.status_code,r.text);return r.json()
check(c.post(url,json=payload),401)
check(c.post(url,json=payload,headers=old),403)
check(c.post(url,json=payload,headers=a),503)
os.environ['SMS_ENABLE_UNIT_TRANSFER_DEV']='1'
check(c.post(url,json={**payload,'class_id':1},headers=a),422)
r=check(c.post(url,json=payload,headers=a),200);assert r['to_unit']==2 and r['from_unit']==1
check(c.get('/students',headers=student),401);check(c.get('/students',headers=parent),401)
student,parent=h(5),h(6)
assert check(c.get('/students',headers=old),200)==[]
assert check(c.get('/students',headers=new),200)[0]['unit_id']==2
assert check(c.get('/students',headers=student),200)[0]['unit_id']==2
assert check(c.get('/students',headers=parent),200)[0]['unit_id']==2
assert check(c.get('/grades/1',headers=new),200)==[]
assert check(c.get('/attendance/1',headers=new),200)==[]
assert check(c.get(b+'grades/1',headers=new),200)==[]
assert check(c.get('/academic/grade-summary/1',headers=new),200)['subjects']==[]
check(c.patch(b+'grades/1',headers=teacher,json={'score':50,'reason':'Wrong unit'}),403)
check(c.post('/attendance',headers=teacher,json={'student_id':1,'date':past,'status':'absent'}),409)
for who in (old,student,parent,a):
 r=check(c.get(b+'historical-records/1?unit_id=1',headers=who),200)
 assert len(r['grades'])==1 and r['grades'][0]['score']==91 and r['attendance'][0]['status']=='present'
 assert 'parent_phone' not in str(r)
for who in (new,other,unlinked,teacher):check(c.get(b+'historical-records/1?unit_id=1',headers=who),403)
check(c.get(b+'historical-records/1?unit_id=2',headers=old),403)
assert check(c.get(b+'historical-records/1?unit_id=2',headers=new),200)['grades']==[]
for who in (student,parent):assert check(c.get('/finance/payments',headers=who),200)[0]['invoice_id']==1
# A stray invoice in a never-visited unit must not become visible.
with conn() as db:
 db.execute("INSERT INTO invoices(id,student_id,period,fee_type,amount,due_date,unit_id) VALUES(3,1,'2026-12','SPP',10000,?,3)",(past,))
 db.execute("INSERT INTO payments(invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(3,1000,'cash','R3',?,3)",(past,))
for who in (student,parent):
 assert [r['id'] for r in check(c.get('/invoices',headers=who),200)]==[1]
 assert [r['invoice_id'] for r in check(c.get('/finance/payments',headers=who),200)]==[1]
for url in ('/invoices','/finance/payments'):
 assert check(c.get(url,headers=new),200)==[]
 assert check(c.get(url,headers=unlinked),200)==[]
check(c.delete('/admin/guardians/6/students/1',headers=a),200)
for url in ('/invoices','/finance/payments'):assert check(c.get(url,headers=parent),200)==[]
with conn() as db:
 assert db.execute('SELECT unit_id FROM grades WHERE student_id=1').fetchone()[0]==1
 assert db.execute('SELECT unit_id FROM invoices WHERE student_id=1').fetchone()[0]==1
 assert db.execute('SELECT class_id FROM academic_memberships WHERE student_id=1').fetchone()[0]==2
 from academic_roster import historical_class
 assert historical_class(db,1,'AY',past)==1
 assert historical_class(db,1,'AY',today)==2
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
'''
        env=dict(os.environ,SMS_DB=str(Path(d)/'test.db'))
        env.pop('SMS_ENABLE_UNIT_TRANSFER_DEV',None)
        p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=env,capture_output=True,text=True)
        assert p.returncode==0,p.stdout+p.stderr
