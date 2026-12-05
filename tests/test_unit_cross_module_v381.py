import os, subprocess, sys
from pathlib import Path

def test_inactive_unit_blocks_selected_writes(tmp_path):
    script=r'''
from main import app,conn,hash_pw
from ppdb_v26 import today
from fastapi.testclient import TestClient
c=TestClient(app); d=today(); y=d[:4]
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'unit-'+str(i)))
  db.execute('INSERT INTO academic_years(id,unit_id,name,starts,ends,active) VALUES(?,?,?,?,?,1)',(i,i,y,y+'-01-01',y+'-12-31'))
 db.execute('INSERT INTO users(username,password_hash,role,unit_id) VALUES(?,?,?,?)',('admin',hash_pw('secure-long-password'),'admin',1))
r=c.post('/auth/login',json={'username':'admin','password':'secure-long-password'});assert r.status_code==200,r.text
h={'Authorization':'Bearer '+r.json()['access_token']}
def post(path,data):return c.post(path,json=data,headers=h)
s={'nis':'N001','name':'Synthetic Student','class_name':'A','parent_phone':'081234567890','unit_id':1}
r=post('/students',s);assert r.status_code==200,r.text
sid=r.json()['id']; attendance={'student_id':sid,'date':d,'status':'present'};grade={'student_id':sid,'subject':'Math','kind':'quiz','score':90};invoice={'student_id':sid,'period':d[:7],'amount':10000,'due_date':d}
for path,data in [('/attendance',attendance),('/grades',grade),('/invoices',invoice)]:
 r=post(path,data);assert r.status_code==200,r.text
b='/api/v1/ppdb/';p={'unit_id':1,'year_id':1,'name':'Period','starts':d,'ends':d}
r=post(b+'periods',p);assert r.status_code==200,r.text
pid=r.json()['id'];a={'period_id':pid,'name':'Synthetic Applicant','parent_phone':'081234567890','consent':True}
r=post(b+'public/applications',a);assert r.status_code==201,r.text
app_id=r.json()['application_id'];code=r.json()['tracking_code']
assert c.patch('/admin/units/1/operational-status',headers=h,json={'active':False}).status_code==200
for path,data in [('/students',s|{'nis':'N002'}),('/attendance',attendance|{'status':'absent'}),('/grades',grade),('/invoices',invoice|{'fee_type':'Other'}),(b+'periods',p|{'name':'Other'}),(b+'public/applications',a|{'name':'Other Applicant'}),(b+'applications/'+str(app_id)+'/review',{'action':'verify','reason':'test review','documents_verified':True})]:
 r=post(path,data);assert r.status_code==409,(path,r.status_code,r.text)
assert c.put(b+'periods/'+str(pid)+'/quota',headers=h,json={'capacity':2}).status_code==409
assert post(b+'applications/'+str(app_id)+'/enroll',{'class_id':1,'nis':'N003'}).status_code==409
assert c.get(b+'public/periods').json()==[]
assert post(b+'public/status',{'tracking_code':code}).json()=={'status':'registered'}
assert c.get('/attendance/'+str(sid),headers=h).status_code==200
assert post('/students',s|{'nis':'N004','unit_id':2}).status_code==200
with conn() as db:
 assert db.execute('SELECT status FROM attendance WHERE student_id=?',(sid,)).fetchone()[0]=='present'
 for table in ('grades','invoices','applicants'):assert db.execute('SELECT count(*) FROM '+table).fetchone()[0]==1
 assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
assert c.patch('/admin/units/1/operational-status',headers=h,json={'active':True}).status_code==200
assert post('/students',s|{'nis':'N005'}).status_code==200
assert c.get(b+'public/periods').json()[0]['id']==pid
'''
    r=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'test.db')),capture_output=True,text=True)
    assert r.returncode==0,r.stdout+r.stderr
