import os, subprocess, sys, tempfile
from pathlib import Path

def test_master():
 with tempfile.TemporaryDirectory() as d:
  code='''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit in [(1,'admin_unit',1),(2,'teacher',1),(3,'teacher',2),(4,'student',1)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
def h(i):
 r=c.post('/auth/login',json={'username':'user'+str(i),'password':'password-123456'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
a,t,s=h(1),h(2),h(4)
b='/api/v1/academic/'
p={'name':'Guru A','employee_no':'G001','qualification':'S1'}
assert c.put(b+'teachers/2',json=p,headers=a).status_code==200
assert c.put(b+'teachers/3',json=p,headers=a).status_code==403
assert len(c.get(b+'teachers',headers=a).json())==1
assert c.get(b+'teachers',headers=s).status_code==403
x={'unit_id':1,'code':'MAT','name':'Matematika'}
r=c.post(b+'subjects',json=x,headers=a);assert r.status_code==200,r.text
id=r.json()['id']
assert c.post(b+'subjects',json=x,headers=a).status_code==409
assert c.post(b+'subjects',json={**x,'unit_id':2},headers=a).status_code==403
assert c.post(b+'subjects',json=x,headers=t).status_code==403
assert c.put(b+'subjects/'+str(id),json={**x,'active':False},headers=a).status_code==200
assert c.get(b+'subjects',headers=t).json()[0]['active']==0
new={**p,'employee_no':'G002','username':'newteacher','password':'password-123456','unit_id':1}
assert c.post(b+'teachers',json=new,headers=a).status_code==201
assert c.post(b+'teachers',json={**new,'username':'rollbackteacher'},headers=a).status_code==409
with conn() as db:assert not db.execute("SELECT id FROM users WHERE username='rollbackteacher'").fetchone()
assert c.post(b+'teachers',json={**new,'unit_id':2},headers=a).status_code==403
assert c.post(b+'teachers',json=new,headers=t).status_code==403
assert c.put(b+'teachers/2',json={**p,'name':'   '},headers=a).status_code==422
assert c.post(b+'subjects',json={**x,'code':'   '},headers=a).status_code==422
assert c.put(b+'subjects/'+str(id),json={**x,'name':'Matematika Baru'},headers=a).status_code==200
assert c.get(b+'subjects',headers=t).json()[0]['name']=='Matematika Baru'
assert c.patch(b+'teachers/3/status',json={'active':False},headers=a).status_code==403
assert c.patch(b+'teachers/2/status',json={'active':False},headers=t).status_code==403
assert c.patch(b+'teachers/2/status',json={'active':False},headers=a).status_code==200
assert c.get(b+'teachers',headers=t).status_code==401
assert c.post('/auth/login',json={'username':'user2','password':'password-123456'}).status_code==401
assert c.get(b+'teachers',headers=a).json()[0]['active']==0
assert c.patch(b+'teachers/2/status',json={'active':True},headers=a).status_code==200
assert c.get(b+'teachers',headers=t).status_code==401
assert c.get(b+'teachers',headers=h(2)).status_code==200
with conn() as db:
 assert db.execute("SELECT COUNT(*) FROM audit WHERE object_type='teacher_profile' AND action IN ('activate','deactivate')").fetchone()[0]==2

'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(Path(d)/'db.sqlite')),capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
