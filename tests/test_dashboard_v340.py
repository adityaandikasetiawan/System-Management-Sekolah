import os, subprocess, sys, tempfile
from pathlib import Path

def test_dashboard_period_and_scope():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
c=TestClient(app); day=str(datetime.now(ZoneInfo('Asia/Jakarta')).date())
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,uid in [(1,'admin',1),(2,'principal',1),(3,'tu',2),(4,'librarian',1),(5,'counselor',1),(6,'staff',1),(7,'student',1),(8,'teacher',1),(9,'admin_unit',2)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'u'+str(i),hash_pw('password-123456'),role,uid))
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'N1','Secret A','A','123',1),(2,'N2','Secret B','B','456',2),(3,'N3','Secret C','B','789',2)")
 db.execute("INSERT INTO attendance(student_id,date,status,unit_id) VALUES(1,?,'present',1)",(day,))
 db.execute("INSERT INTO attendance(student_id,date,status,unit_id) VALUES(1,?,'present',1)",(str(datetime.fromisoformat(day).date()-timedelta(days=10)),))
 db.execute("INSERT INTO invoices(student_id,period,amount,discount,due_date,unit_id) VALUES(1,'2026-12',1000,100,?,1),(2,'2026-12',2000,0,?,2)",(day,day))
 db.execute("INSERT INTO applicants(name,parent_phone,status,unit_id) VALUES('Secret','123','registered',1)")
 db.execute("INSERT INTO hr_directory_masters(id,unit_id,kind,name,active) VALUES(1,1,'department','D',1),(2,1,'position','P',1)")
 db.execute("INSERT INTO hr_directory_employees(id,unit_id,employee_no,name,department_id,position_id,employment,joined_on,user_id,active) VALUES(1,1,'E1','Staff',1,2,'permanent',?,6,1)",(day,))
def get(i,query='',status=200):
 h=c.post('/auth/login',json={'username':'u'+str(i),'password':'password-123456'});assert h.status_code==200,h.text
 r=c.get('/api/v1/management-portal/overview'+query,headers={'Authorization':'Bearer '+h.json()['access_token']});assert r.status_code==status,r.text
 if status==200:assert r.headers['cache-control']=='no-store';assert 'Secret' not in r.text;return r.json()['units']
assert c.get('/site/dashboard-v340.css').status_code==200
assert c.get('/site/backend/main.py').status_code==404
a=get(1);assert len(a)==2;assert a[0]['groups']['Akademik']['Siswa aktif']==1;assert a[1]['groups']['Akademik']['Siswa aktif']==2;assert a[0]['groups']['Keuangan']['Saldo tagihan (Rp)']==900;assert a[0]['groups']['Akademik']['Catatan absensi 30 hari']==2;assert a[0]['groups']['PPDB']['registered']==1
assert get(1,'?unit_id=1&attendance_days=7')[0]['groups']['Akademik']['Catatan absensi 7 hari']==1
assert get(2,'?attendance_days=90')[0]['groups']['Akademik']['Catatan absensi 90 hari']==2
get(1,'?attendance_days=0',422);get(1,'?attendance_days=91',422);get(2,'?unit_id=2&attendance_days=7',403)
assert len(get(1,'?unit_id=2'))==1;get(1,'?unit_id=999',404)
assert get(2)[0]['unit']['id']==1;get(2,'?unit_id=2',403);assert get(3)[0]['unit']['id']==2;assert 'Kepegawaian' not in get(3)[0]['groups'];assert set(get(4)[0]['groups'])=={'Perpustakaan'};assert set(get(5)[0]['groups'])=={'Kesiswaan'};assert set(get(6)[0]['groups'])=={'Pekerjaan saya'};get(7,status=403);get(8,status=403);assert get(9)[0]['unit']['id']==2
with conn() as db:db.execute('UPDATE hr_directory_employees SET active=0 WHERE id=1')
get(6,status=403)
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
