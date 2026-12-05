import os,subprocess,sys
from pathlib import Path

def test_lifecycle(tmp_path):
    script=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from ppdb_v26 import today
from datetime import date,timedelta
c=TestClient(app);d=today();y=d[:4];later=(date.fromisoformat(d)+timedelta(days=7)).isoformat()
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'unit-'+str(i)))
  db.execute('INSERT INTO academic_years(id,unit_id,name,starts,ends,active) VALUES(?,?,?,?,?,1)',(i,i,y,y+'-01-01',y+'-12-31'))
  db.execute('INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(?,?,?,?)',(i,i,'A',y))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',2),(3,'tu',1)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,role,hash_pw('secure-long-password'),role,unit))
H={}
for role in ('admin','admin_unit','tu'):
 r=c.post('/auth/login',json={'username':role,'password':'secure-long-password'});assert r.status_code==200,r.text;H[role]={'Authorization':'Bearer '+r.json()['access_token']}
h=H['admin'];b='/api/v1/ppdb/'
pid=c.post(b+'periods',headers=h,json={'unit_id':1,'year_id':1,'name':'test','starts':d,'ends':d}).json()['id']
assert c.put(b+f'periods/{pid}/registration-fee',headers=h,json={'amount':1000,'due':d}).status_code==200

def applicant(n):
 r=c.post(b+'public/applications',json={'period_id':pid,'name':'Test '+str(n),'parent_phone':'081234567890','consent':True});assert r.status_code==201,r.text
 path=b+'applications/'+str(r.json()['application_id'])
 assert c.post(path+'/review',headers=h,json={'action':'verify','reason':'verified','documents_verified':True}).status_code==200
 assert c.post(path+'/review',headers=h,json={'action':'accept','reason':'accepted'}).status_code==200
 return path
p=applicant(1);data={'role':'student','username':'student.test','password':'long-initial-password'}
assert c.post(p+'/accounts',headers=h,json=data).status_code==409
assert c.put(p+'/registration-deadline',headers=H['admin_unit'],json={'due':later,'reason':'extension'}).status_code==403
assert c.put(p+'/registration-deadline',headers=h,json={'due':later,'reason':'extension'}).status_code==200
assert c.put(p+'/registration-deadline',headers=h,json={'due':d,'reason':'shorter'}).status_code==409
r=c.post(p+'/registration-payment',headers=H['tu'],json={'method':'cash','reference':'CASH-001'});assert r.status_code==200,r.text
assert c.post(p+'/withdraw',headers=h,json={'reason':'withdraw'}).status_code==409
r=c.post(b+'registration-payments/'+str(r.json()['id'])+'/decision',headers=h,json={'decision':'approved','confirmed_amount':1000,'reason':'confirmed'});assert r.status_code==200,r.text
r=c.post(p+'/enroll',headers=h,json={'class_id':1,'nis':'001'});assert r.status_code==200,r.text
sid=r.json()['student_id']
assert c.post(p+'/accounts',headers=H['admin_unit'],json=data).status_code==403
assert c.post(p+'/accounts',headers=H['tu'],json=data).status_code==403
r=c.post(p+'/accounts',headers=h,json=data);assert r.status_code==201,r.text
assert c.post(p+'/accounts',headers=h,json=data|{'username':'another'}).status_code==409
r=c.post(p+'/accounts',headers=h,json=data|{'role':'parent','username':'parent.test'});assert r.status_code==201,r.text;guardian=r.json()['id']
assert len(c.get(p+'/accounts',headers=h).json())==2
r=c.post('/auth/login',json={'username':'student.test','password':data['password']});assert r.status_code==200,r.text
sh={'Authorization':'Bearer '+r.json()['access_token']}
assert c.get('/students',headers=sh).status_code==403
assert c.post('/auth/change-password',headers=sh,json={'current_password':data['password'],'new_password':'new-long-password-123'}).status_code==200
r=c.post('/auth/login',json={'username':'student.test','password':'new-long-password-123'});assert r.status_code==200,r.text
assert c.get('/students',headers={'Authorization':'Bearer '+r.json()['access_token']}).status_code==200
p2=applicant(2);assert c.post(p2+'/withdraw',headers=h,json={'reason':'cancelled'}).status_code==200
assert c.post(p2+'/enroll',headers=h,json={'class_id':1,'nis':'002'}).status_code==409
assert c.post(p2+'/registration-payment',headers=H['tu'],json={'method':'cash','reference':'CASH-002'}).status_code==409
assert len(c.get(p2+'/lifecycle-events',headers=h).json())==1
p3=applicant(3);r=c.post(p3+'/registration-payment',headers=H['tu'],json={'method':'cash','reference':'CASH-003'});assert r.status_code==200,r.text
assert c.post(b+'registration-payments/'+str(r.json()['id'])+'/decision',headers=h,json={'decision':'approved','confirmed_amount':1000,'reason':'confirmed'}).status_code==200
r=c.post(p3+'/enroll',headers=h,json={'class_id':1,'nis':'003'});assert r.status_code==200,r.text;sid3=r.json()['student_id']
assert c.post(p3+'/guardian-link',headers=h,json={'parent_id':guardian,'verified':True,'reason':'verified sibling'}).status_code==200
with conn() as db:
 assert {r[0] for r in db.execute('SELECT student_id FROM guardian_students WHERE user_id=?',(guardian,))}=={sid,sid3}
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
'''
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'lifecycle.db')),capture_output=True,text=True)
    assert p.returncode==0,p.stdout+p.stderr
