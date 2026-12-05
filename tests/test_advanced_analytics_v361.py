import os, subprocess, sys, tempfile
from pathlib import Path

def test_advanced_analytics():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from datetime import datetime
from zoneinfo import ZoneInfo
c=TestClient(app); day=str(datetime.now(ZoneInfo('Asia/Jakarta')).date())
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,uid in [(1,'admin',1),(2,'principal',1),(3,'tu',2),(4,'librarian',1),(5,'counselor',1),(6,'staff',1),(7,'student',1),(8,'teacher',1),(9,'admin_unit',2)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'u'+str(i),hash_pw('password-123456'),role,uid))
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'N1','Secret A','A','123',1),(2,'N2','Secret B','B','456',2),(3,'N3','Secret C','B','789',2)")
 db.execute("INSERT INTO attendance(student_id,date,status,unit_id) VALUES(1,?,'present',1)",(day,))
 db.execute("INSERT INTO invoices(student_id,period,amount,discount,due_date,unit_id) VALUES(1,'2026-12',1000,100,?,1),(2,'2026-12',2000,0,?,2)",(day,day))
 db.execute("INSERT INTO applicants(name,parent_phone,status,unit_id) VALUES('Secret','123','registered',1)")
 db.execute("INSERT INTO hr_directory_masters(id,unit_id,kind,name,active) VALUES(1,1,'department','D',1),(2,1,'position','P',1)")
 db.execute("INSERT INTO hr_directory_employees(id,unit_id,employee_no,name,department_id,position_id,employment,joined_on,user_id,active) VALUES(1,1,'E1','Staff',1,2,'permanent',?,6,1)",(day,))
from io import BytesIO
from openpyxl import load_workbook
from datetime import timedelta
with conn() as db:
 db.execute("INSERT INTO payments(invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(1,300,'cash','R1',?||'T00:00:00',1)",(day,))
 db.execute("INSERT INTO payments(invoice_id,amount,method,receipt_no,created_at,unit_id) VALUES(2,400,'cash','R2',?||'T00:00:00',2)",(day,))
def get(i,path='overview',query='',status=200):
 h=c.post('/auth/login',json={'username':'u'+str(i),'password':'password-123456'});assert h.status_code==200,h.text
 r=c.get('/api/v1/integrated-reporting/'+path+query,headers={'Authorization':'Bearer '+h.json()['access_token']});assert r.status_code==status,r.text
 if status==200:assert r.headers['cache-control']=='no-store'
 return r
def metric(d,uid,name):return next(r['value'] for r in d['rows'] if r['unit_id']==uid and r['metric']==name)
with conn() as db:
 import json
 db.execute("UPDATE invoices SET due_date=? WHERE id=1",(str(datetime.fromisoformat(day).date()-timedelta(days=45)),))
 for rev,status,scores in [(1,'published',[50]),(2,'published',[78,90]),(3,'draft',[100])]:
  db.execute("INSERT INTO semester_reports(student_id,unit_id,school_year,semester,revision,status,snapshot) VALUES(1,1,'2026/2027',1,?,?,?)",(rev,status,json.dumps({'subjects':[{'score':v} for v in scores]})))
 db.execute("INSERT INTO admission_enrollments(application_id,student_id,unit_id,created_at) VALUES(1,1,1,?)",(day,))
d=get(1).json()
def m(group,key,uid=1):return next(r['value'] for r in d['rows'] if r['unit_id']==uid and r['group']==group and r['metric']==key)
assert m('Umur tagihan','31–60 hari')==600
assert m('Umur tagihan','0–30 hari',2)==1600
assert sum(r['value'] for r in d['rows'] if r['group']=='Umur tagihan' and r['unit_id']==1)==600
assert m('Penerimaan bulanan',day[:7])==300
assert m('Penerimaan per jenis biaya','SPP')==300
assert m('Konversi PPDB','Rasio enrollment seluruh pendaftar')==100
assert m('Distribusi nilai 2026/2027 S1','70–79')==1
assert m('Distribusi nilai 2026/2027 S1','90–100')==1
assert m('Distribusi nilai 2026/2027 S1','0–59')==0
assert m('Beban mengajar','Alokasi JP aktif per minggu')==0
assert not any(r['group']=='Umur tagihan' for r in get(4).json()['rows'])
assert all(r['unit_id']==1 for r in get(2).json()['rows'])
w=load_workbook(BytesIO(get(2,'report.xlsx').content));assert any(row[2]=='Umur tagihan' for row in list(w['Metrics'].values)[1:])
a=get(1).json();assert len(a['units'])==2;assert metric(a,1,'Saldo tagihan')==600;assert metric(a,1,'Penerimaan neto')==300;assert metric(a,2,'Penerimaan neto')==400;assert metric(a,1,'Catatan absensi')==1;assert 'Secret' not in str(a);assert sum(x['value'] for x in a['trend'])==700
assert len(get(1,query='?unit_id=2').json()['units'])==1
get(2,query='?unit_id=2',status=403);get(1,query='?unit_id=999',status=404)
assert set(r['group'] for r in get(4).json()['rows'])=={'Perpustakaan'}
assert set(r['group'] for r in get(5).json()['rows'])=={'Kesiswaan'}
assert 'HR' not in {r['group'] for r in get(3).json()['rows']}
for i in (6,7,8):get(i,status=403)
old=str(datetime.fromisoformat(day).date()-timedelta(days=1));d=get(1,query='?starts='+old+'&ends='+old).json();assert metric(d,1,'Penerimaan neto')==0;assert metric(d,1,'Saldo tagihan')==600;assert not d['trend']
get(1,query='?starts=2000-01-01&ends='+day,status=422)
get(1,query='?starts='+day+'&ends='+old,status=422)
for path in ('report.xlsx','report.pdf'):get(2,path,query='?unit_id=2',status=403)
w=load_workbook(BytesIO(get(2,'report.xlsx').content));assert w.sheetnames==['Metadata','Metrics','Daily finance'];assert all(row[0]==1 for row in list(w['Metrics'].values)[1:]);assert get(2,'report.pdf').content.startswith(b'%PDF-')
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
