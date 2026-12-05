import os,subprocess,sys,tempfile
from pathlib import Path

def test_academic_calendar():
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
v='/api/v1/academic-calendar/entries'
from datetime import datetime
from zoneinfo import ZoneInfo
today=str(datetime.now(ZoneInfo('Asia/Jakarta')).date())
q='?starts='+today+'&ends='+today
d={'unit_id':1,'kind':'announcement','title':'Notice','starts':today,'ends':today,'target':'student','status':'draft'}
eid=check(c.post(v,headers=a,json=d),201)['id']
assert check(c.get(v+q,headers=s),200)==[]
check(c.put(v+'/'+str(eid),headers=a,json={**d,'status':'published'}),200)
assert len(check(c.get(v+q,headers=s),200))==1
for actor in (t,p,g):assert check(c.get(v+q,headers=actor),200)==[]
check(c.post(v+'/'+str(eid)+'/read',headers=t),403)
check(c.post(v+'/'+str(eid)+'/read',headers=s),200)
assert check(c.get(v+q,headers=s),200)[0]['read_at']
check(c.put(v+'/'+str(eid),headers=a,json={**d,'status':'published','target':'parent'}),200)
assert check(c.get(v+q,headers=s),200)==[]
assert len(check(c.get(v+q,headers=p),200))==1
check(c.post(v,headers=s,json=d),403)
check(c.post(v,headers=a,json={**d,'ends':'2000-01-01'}),422)
check(c.post(v,headers=a,json={**d,'unit_id':None,'kind':'holiday','target':'all','status':'published'}),201)
assert len(check(c.get(v+q,headers=t),200))==1
check(c.put(v+'/'+str(eid),headers=a,json={**d,'unit_id':2}),422)
check(c.put(v+'/'+str(eid),headers=a,json={**d,'status':'archived'}),200)
assert len(check(c.get(v+q,headers=p),200))==1

'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
