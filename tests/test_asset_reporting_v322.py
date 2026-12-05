import os,subprocess,sys,tempfile
from pathlib import Path

def test_asset_reporting():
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
v='/api/v1/asset-directory'
with conn() as db:
 db.execute("INSERT INTO academic_rooms(id,unit_id,name,active) VALUES(1,1,'A',1),(2,2,'B',1)")
cat=check(c.post(v+'/categories',headers=b,json={'unit_id':1,'name':'IT'}),201)['id']
check(c.post(v+'/categories',headers=b,json={'unit_id':1,'name':'it'}),409)
check(c.get(v+'/references?unit_id=1',headers=x),403)
assert check(c.get(v+'/references?unit_id=1',headers=b),200)['custodians'][0]['id']==eid
asset={'unit_id':1,'category_id':cat,'code':'A-001','name':'Laptop','acquired_on':'2026-01-01','acquisition_cost':1000000,'room_id':1,'custodian_id':eid}
check(c.post(v+'/assets',headers=s,json=asset),403)
check(c.post(v+'/assets',headers=b,json={**asset,'room_id':2}),422)
aid=check(c.post(v+'/assets',headers=b,json=asset),201)['id']
check(c.post(v+'/assets',headers=b,json={**asset,'code':'a-001'}),409)
check(c.get(v+'/assets?unit_id=1',headers=x),403)
assert check(c.get(v+'/assets?unit_id=1&q=Laptop',headers=b),200)[0]['id']==aid
check(c.put(v+'/categories/'+str(cat),headers=b,json={'unit_id':1,'name':'IT','active':False}),409)
path=v+'/assets/'+str(aid)
v='/api/v1/asset-operations'
req={'asset_id':aid,'kind':'loan','description':'Class use','due_on':str(today())}
check(c.post(v+'/requests',headers=s,json=req),403)
check(c.post(v+'/requests',headers=x,json=req),403)
rid=check(c.post(v+'/requests',headers=g,json=req),201)['id']
rid2=check(c.post(v+'/requests',headers=b,json={**req,'kind':'preventive'}),201)['id']
def dec(rid,action,headers=b,**kw):return c.post(v+'/requests/'+str(rid)+'/decision',headers=headers,json={'action':action,'reason':'Test',**kw})
check(dec(rid,'approve',g),403)
check(dec(rid,'approve',x),403)
check(dec(rid2,'approve',b,employee_id=eid),403)
check(dec(rid,'approve'),200)
check(dec(rid2,'approve',a,employee_id=eid),409)
assert check(c.get(v+'/availability?unit_id=1',headers=g),200)[0]['available']==0
check(c.put(path,headers=b,json={**asset,'active':False,'reason':'Retired'}),409)
check(dec(rid,'complete',condition='good'),409)
check(dec(rid,'start'),200)
check(dec(rid,'complete',condition='damaged'),200)
check(dec(rid,'complete',condition='good'),409)
assert check(c.get(v+'/availability?unit_id=1',headers=g),200)[0]['condition']=='damaged'
check(dec(rid2,'approve',a,employee_id=eid),200)
check(dec(rid2,'start'),200)
check(dec(rid2,'complete',condition='good',cost=25000),200)
assert check(c.get(v+'/availability?unit_id=1',headers=g),200)[0]['available']==1
assert len(check(c.get(v+'/requests/'+str(rid)+'/history',headers=g),200))==4
check(c.get(v+'/requests/'+str(rid)+'/history',headers=x),403)
assert len(check(c.get(path+'/history',headers=b),200))==3
v='/api/v1/asset-reporting'
from io import BytesIO
from openpyxl import load_workbook
q='/units/1/report?starts=2020-01-01&ends=2026-12-31'
check(c.get(v+q,headers=b),422)
q='/units/1/report?starts='+str(today())+'&ends='+str(today())
check(c.get(v+q,headers=x),403)
check(c.get(v+q,headers=s),403)
r=check(c.get(v+q,headers=b),200);assert r['summary']['active_assets']==1 and r['summary']['maintenance_cost_completed_in_period']==25000,r
r=c.get(v+q.replace('/report?','/report.xlsx?'),headers=b);assert r.status_code==200;w=load_workbook(BytesIO(r.content));assert w.sheetnames==['Assets','Operations','Summary']
cid=check(c.post(v+'/counts',headers=b,json={'unit_id':1,'name':'Annual count'}),201)['id']
check(c.post(v+'/counts',headers=b,json={'unit_id':1,'name':'Duplicate'}),409)
path=v+'/counts/'+str(cid)
check(c.get(path+'/items',headers=x),403)
check(c.post(path+'/review',headers=a,json={'action':'approve','reason':'review'}),409)
check(c.put(path+'/items/'+str(aid),headers=b,json={'condition':'damaged','room_id':2}),422)
check(c.put(path+'/items/'+str(aid),headers=b,json={'condition':'damaged','room_id':1}),200)
assert check(c.get(path+'/items',headers=b),200)[0]['discrepancy'] is True
check(c.post(path+'/review',headers=b,json={'action':'approve','reason':'review'}),403)
check(c.post(path+'/review',headers=a,json={'action':'approve','reason':'review'}),200)
check(c.put(path+'/items/'+str(aid),headers=b,json={'condition':'good'}),409)
assert check(c.get('/api/v1/asset-directory/assets?unit_id=1',headers=b),200)[0]['condition']=='good'
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
