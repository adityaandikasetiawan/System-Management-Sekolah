import os,subprocess,sys,tempfile
from pathlib import Path

def test_hr_operations():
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
v='/api/v1/hr-operations'
cat=check(c.post(v+'/categories',headers=b,json={'unit_id':1,'name':'Maintenance'}),201)['id']
check(c.post(v+'/categories',headers=b,json={'unit_id':1,'name':'maintenance'}),409)
check(c.get(v+'/categories?unit_id=1',headers=x),403)
d={'unit_id':1,'category_id':cat,'title':'=1+1','description':'Repair classroom'}
check(c.post(v+'/requests',headers=s,json=d),403)
rid=check(c.post(v+'/requests',headers=g,json=d),201)['id']
path=v+'/requests/'+str(rid)
check(c.post(path+'/decision',headers=g,json={'action':'approve','reason':'ok'}),403)
check(c.post(path+'/decision',headers=x,json={'action':'approve','reason':'ok'}),403)
check(c.post(path+'/decision',headers=b,json={'action':'approve','reason':'ok'}),200)
check(c.post(path+'/decision',headers=b,json={'action':'approve','reason':'again'}),409)
check(c.post(path+'/decision',headers=b,json={'action':'assign','reason':'ok','employee_id':eid,'due_on':'2099-01-01'}),200)
check(c.post(path+'/decision',headers=g,json={'action':'complete','reason':'done'}),200)
assert len(check(c.get(path+'/history',headers=g),200))==4
rid2=check(c.post(v+'/requests',headers=b,json=d),201)['id']
check(c.post(v+'/requests/'+str(rid2)+'/decision',headers=b,json={'action':'approve','reason':'self'}),403)
with conn() as db:
 db.execute("INSERT INTO hr_time_records(employee_id,unit_id,day,check_in,expected_start,expected_end,grace_minutes,late_minutes) VALUES(?,1,'2026-11-01','08:20','08:00','16:00',5,15)",(eid,))
 db.execute("UPDATE hr_directory_employees SET name='=1+1' WHERE id=?",(eid,))
url=v+'/units/1/report';q='?starts=2026-11-01&ends=2026-11-30'
assert check(c.get(url+q,headers=b),200)['Summary'][0]['late_minutes']==15
check(c.get(url+q,headers=x),403)
check(c.get(url+q,headers=g),403)
check(c.get(url+'?starts=2026-12-01&ends=2026-11-01',headers=b),422)
from openpyxl import load_workbook
from io import BytesIO
r=c.get(url+'.xlsx'+q,headers=b);assert r.status_code==200,r.text
wb=load_workbook(BytesIO(r.content));assert len(wb.sheetnames)==5
assert wb['Employees']['C2'].data_type=='s' and wb['Employees']['C2'].value=='=1+1'
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
