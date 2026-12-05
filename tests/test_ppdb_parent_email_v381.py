import os,subprocess,sys
from pathlib import Path

def test_managed_ppdb_parent_email(tmp_path):
    script=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from ppdb_v26 import today
from academic_roster import historical_class
c=TestClient(app); d=today();year=d[:4]
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'unit-'+str(i)))
  db.execute('INSERT INTO academic_years(id,unit_id,name,starts,ends,active) VALUES(?,?,?,?,?,1)',(i,i,year,year+'-01-01',year+'-12-31'))
  db.execute('INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(?,?,?,?)',(i,i,'A',year))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',2),(3,'tu',1)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,role,hash_pw('secure-long-password'),role,unit))
H={}
for role in ('admin','admin_unit','tu'):
 r=c.post('/auth/login',json={'username':role,'password':'secure-long-password'});assert r.status_code==200,r.text
 H[role]={'Authorization':'Bearer '+r.json()['access_token']}
b='/api/v1/ppdb/'; period={'unit_id':1,'year_id':1,'name':'Gelombang 1','starts':d,'ends':d}
assert c.post(b+'periods',json=period,headers=H['admin_unit']).status_code==403
assert c.post(b+'periods',json=period|{'year_id':2},headers=H['admin']).status_code==422
r=c.post(b+'periods',json=period,headers=H['admin']);assert r.status_code==200,r.text
pid=r.json()['id'];assert c.get(b+'public/periods').json()[0]['id']==pid
assert c.put(b+'periods/'+str(pid)+'/quota',json={'capacity':1},headers=H['admin_unit']).status_code==403
assert c.put(b+'periods/'+str(pid)+'/quota',json={'capacity':1},headers=H['admin']).status_code==200
p={'period_id':pid,'name':'Synthetic applicant','parent_phone':'081234567890','consent':True}
assert c.post(b+'public/applications',json=p|{'consent':False}).status_code==422
assert c.post(b+'public/applications',json=p|{'period_id':999}).status_code==409
r=c.post(b+'public/applications',json=p);assert r.status_code==201,r.text
aid=r.json()['application_id'];code=r.json()['tracking_code'];path=b+'applications/'+str(aid)
assert c.post(b+'public/status',json={'tracking_code':code}).json()=={'status':'registered'}
assert c.get(b+'applications',headers=H['admin_unit']).json()==[]
assert c.patch('/admissions/'+str(aid),headers=H['admin'],json={'status':'accepted'}).status_code==409
assert c.post(path+'/review',headers=H['admin'],json={'action':'accept','reason':'test accept'}).status_code==409
assert c.post(path+'/review',headers=H['admin_unit'],json={'action':'verify','reason':'test verify','documents_verified':True}).status_code==403
assert c.post(path+'/review',headers=H['tu'],json={'action':'verify','reason':'test verify','documents_verified':True}).status_code==200
assert c.post(path+'/review',headers=H['tu'],json={'action':'accept','reason':'test accept'}).status_code==403
assert c.post(path+'/review',headers=H['admin'],json={'action':'accept','reason':'test accept'}).status_code==200
assert c.post('/api/v1/admissions/'+str(aid)+'/enroll',headers=H['admin'],json={'class_name':'A','nis':'N001'}).status_code==409
assert c.post(path+'/enroll',headers=H['admin'],json={'class_id':2,'nis':'N001'}).status_code==422
assert c.post(path+'/enroll',headers=H['admin_unit'],json={'class_id':1,'nis':'N001','parent_email':'parent@example.org'}).status_code==403
assert c.post(path+'/enroll',headers=H['admin'],json={'class_id':1,'nis':'N001','parent_email':'invalid'}).status_code==422
with conn() as db:
 assert db.execute('SELECT COUNT(*) FROM students').fetchone()[0]==0
 assert db.execute('SELECT status FROM applicants WHERE id=?',(aid,)).fetchone()[0]=='accepted'
r=c.post(path+'/enroll',headers=H['admin'],json={'class_id':1,'nis':'N001','parent_email':'parent@example.org'});assert r.status_code==200,r.text
sid=r.json()['student_id'];assert c.post(path+'/enroll',headers=H['admin'],json={'class_id':1,'nis':'N001'}).json()['already_enrolled']
assert c.post(b+'public/status',json={'tracking_code':code}).json()=={'status':'enrolled'}
assert c.get('/api/v1/students/'+str(sid),headers=H['admin']).json()['parent_email']=='parent@example.org'
assert c.post(path+'/enroll',headers=H['admin'],json={'class_id':1,'nis':'N001','parent_email':'other@example.org'}).status_code==409
assert c.post(path+'/enroll',headers=H['admin'],json={'class_id':1,'nis':'N001','parent_email':'parent@example.org'}).json()['already_enrolled']
assert 'parent_email' not in c.get(b+'applications',headers=H['admin']).json()[0]
r=c.post(b+'public/applications',json=p|{'name':'Second applicant'});assert r.status_code==201,r.text
path2=b+'applications/'+str(r.json()['application_id'])+'/review'
assert c.post(path2,headers=H['tu'],json={'action':'verify','reason':'test verify','documents_verified':True}).status_code==200
assert c.post(path2,headers=H['admin'],json={'action':'accept','reason':'test accept'}).status_code==409
assert c.put(b+'periods/'+str(pid)+'/quota',json={'capacity':2},headers=H['admin']).status_code==200
assert c.post(path2,headers=H['admin'],json={'action':'accept','reason':'test accept'}).status_code==200
assert c.put(b+'periods/'+str(pid)+'/quota',json={'capacity':1},headers=H['admin']).status_code==409
with conn() as db:
 assert historical_class(db,sid,year,d)==1
 assert db.execute('SELECT COUNT(*) FROM students').fetchone()[0]==1
 assert db.execute('SELECT tracking_hash FROM ppdb_managed_applications').fetchone()[0]!=code
'''
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'ppdb.db')),capture_output=True,text=True)
    assert p.returncode==0,p.stdout+p.stderr
