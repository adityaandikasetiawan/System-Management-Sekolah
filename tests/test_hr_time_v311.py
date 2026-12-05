import os,subprocess,sys,tempfile
from pathlib import Path

def test_hr_time():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from library_circulation import today
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit in [(1,'admin',1),(2,'counselor',1),(3,'counselor',2),(4,'student',1),(5,'student',2),(6,'parent',1),(7,'teacher',1)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id,status) VALUES(1,'N1','Student','A','',1,'active'),(2,'N2','Other','B','',2,'active')")
 db.execute('UPDATE users SET student_id=1 WHERE id=4');db.execute('UPDATE users SET student_id=2 WHERE id=5')
 db.execute('INSERT INTO guardian_students(user_id,student_id,unit_id) VALUES(6,1,1)')
def h(i):
 r=c.post('/auth/login',json={'username':'user'+str(i),'password':'password-123456'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
a,b,x,s,t,p,g=[h(i) for i in range(1,8)]
def check(r,n):
 assert r.status_code==n,(r.status_code,r.text)
 return r.json()
v='/api/v1/hr-directory'
with conn() as db:
 db.execute("UPDATE users SET role='admin_unit' WHERE id IN (2,3)")
 db.execute("INSERT INTO academic_teacher_profiles VALUES(7,'Teacher','T-001','S1')")
b,x=h(2),h(3)
m={'unit_id':1,'kind':'department','name':'Academic'}
dep=check(c.post(v+'/masters',headers=b,json=m),201)['id']
check(c.post(v+'/masters',headers=b,json=m),409)
pos=check(c.post(v+'/masters',headers=b,json={**m,'kind':'position','name':'Teacher'}),201)['id']
check(c.get(v+'/masters?unit_id=1',headers=x),403)
d={'unit_id':1,'employee_no':'T-001','name':'Teacher','department_id':dep,'position_id':pos,'employment':'permanent','joined_on':'2020-01-01','user_id':7}
check(c.post(v+'/employees',headers=s,json=d),403)
check(c.post(v+'/employees',headers=b,json={**d,'user_id':None}),409)
eid=check(c.post(v+'/employees',headers=b,json=d),201)['id']
check(c.post(v+'/employees',headers=b,json=d),409)
assert check(c.get(v+'/employees?unit_id=1&q=T-001',headers=b),200)[0]['teacher_name']=='Teacher'
check(c.get(v+'/employees?unit_id=1',headers=x),403)
v='/api/v1/hr-time'
from datetime import date,timedelta
from zoneinfo import ZoneInfo
from datetime import datetime
now=datetime.now(ZoneInfo('Asia/Jakarta')).date()
day=str(now-timedelta(days=1))
check(c.put(v+'/units/1/policy',headers=b,json={'starts':'08:00','ends':'16:00','grace_minutes':5}),200)
check(c.put(v+'/units/1/policy',headers=x,json={'starts':'08:00','ends':'16:00'}),403)
rec={'employee_id':eid,'day':day,'check_in':'08:20','check_out':'16:00','reason':'Recorded'}
assert check(c.put(v+'/attendance',headers=b,json=rec),200)['late_minutes']==15
check(c.put(v+'/attendance',headers=g,json=rec),403)
check(c.put(v+'/units/1/policy',headers=b,json={'starts':'09:00','ends':'17:00'}),200)
assert check(c.put(v+'/attendance',headers=b,json={**rec,'check_in':'08:10','reason':'Correction'}),200)['late_minutes']==5
check(c.get(v+f'/attendance?employee_id={eid}&starts={day}&ends={day}',headers=g),200)
check(c.get(v+f'/attendance?employee_id={eid}&starts={day}&ends={day}',headers=x),403)
check(c.put(v+'/quotas',headers=b,json={'employee_id':eid,'year':now.year,'days':2}),200)
leave={'employee_id':eid,'kind':'annual','starts':str(now),'ends':str(now),'reason':'Personal leave'}
lid=check(c.post(v+'/leaves',headers=g,json=leave),201)['id']
check(c.post(v+'/leaves',headers=g,json=leave),409)
check(c.post(v+f'/leaves/{lid}/decision',headers=x,json={'action':'approve','reason':'Review'}),403)
check(c.post(v+f'/leaves/{lid}/decision',headers=b,json={'action':'approve','reason':'Review'}),200)
assert check(c.get(v+f'/quotas?employee_id={eid}&year={now.year}',headers=g),200)['remaining']==1
check(c.put(v+'/attendance',headers=b,json={**rec,'day':str(now)}),409)
check(c.put(v+'/quotas',headers=b,json={'employee_id':eid,'year':now.year,'days':0}),409)
with conn() as db: assert db.execute('SELECT COUNT(*) FROM hr_time_history').fetchone()[0]==2

'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
