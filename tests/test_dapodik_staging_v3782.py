import os, subprocess, sys, tempfile
from pathlib import Path

def test_dapodik_staging():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from io import BytesIO
import json
c=TestClient(app)
with conn() as db:
 for i in (1,2): db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit in [(1,'admin',1),(2,'tu',1),(3,'admin_unit',2),(4,'teacher',1)]: db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
 for i,unit,status in [(1,1,'active'),(2,2,'active'),(3,1,'inactive'),(4,1,'active'),(5,1,'active')]:db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id,status) VALUES(?,?,?,?,?,?,?)',(i,'00'+str(i),'=1+1' if i==1 else 'Student '+str(i),'A','private-phone',unit,status))
 for sid,unit,year,sem,rev,status,score in [(1,1,'2026/2027',1,1,'published',70),(1,1,'2026/2027',1,2,'published',85),(1,1,'2026/2027',1,3,'draft',99),(2,2,'2026/2027',1,1,'published',88),(3,1,'2026/2027',1,1,'published',90),(1,1,'2026/2027',2,1,'published',95),(5,1,'2026/2027',1,1,'published',999)]:
  snap={'nis':'00'+str(sid),'name':'=1+1','class_name':'A','subjects':[{'subject':'Math','score':score}]}
  db.execute('INSERT INTO semester_reports(student_id,unit_id,school_year,semester,revision,status,snapshot) VALUES(?,?,?,?,?,?,?)',(sid,unit,year,sem,rev,status,json.dumps(snap)))
def h(i):
 r=c.post('/auth/login',json={'username':'user'+str(i),'password':'password-123456'});assert r.status_code==200,r.text;return {'Authorization':'Bearer '+r.json()['access_token']}
a,t,o,g=[h(i) for i in range(1,5)]
p='/api/v1/integrations/dapodik/staging.xlsx';q={'unit_id':1,'school_year':'2026/2027','semester':1}
assert c.get(p,params=q).status_code==401
assert c.get(p,params=q,headers=o).status_code==403
assert c.get(p,params=q,headers=g).status_code==403
assert c.get(p,params={**q,'semester':3},headers=a).status_code==422
assert c.get(p,params={**q,'unit_id':999},headers=a).status_code==404
r=c.get(p,params=q,headers=t);assert r.status_code==200,r.text;assert r.headers['cache-control']=='no-store'
w=load_workbook(BytesIO(r.content));assert w.sheetnames==['Panduan','Siswa','Nilai Rapor','Validasi']
assert [x[0] for x in list(w['Siswa'].values)[1:]]==[1,4,5]
assert w['Siswa']['B2'].value=='001' and w['Siswa']['C2'].data_type=='s'
assert list(w['Nilai Rapor'].values)[1:]==[(1,'001','=1+1','A','Math',85,2)]
assert w['Nilai Rapor']['C2'].data_type=='s'
assert (4,'Rapor terpublikasi tidak ditemukan') in list(w['Validasi'].values)
assert (5,'Snapshot rapor tidak valid; tidak diekspor') in list(w['Validasi'].values)
assert not any('private-phone' in str(row) for sh in w for row in sh.values)
with conn() as db:assert db.execute("SELECT COUNT(*) FROM audit WHERE action='export_dapodik_staging' AND object_id=1").fetchone()[0]==1
'''
  subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},check=True)
