import os,subprocess,sys,tempfile
from pathlib import Path

def test_discipline():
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
v='/api/v1/discipline/'
k={'unit_id':1,'category':'Tata tertib','name':'Late','points':5,'severity':'minor'}
i=check(c.post(v+'kinds',headers=a,json=k),201)['id']
check(c.post(v+'kinds',headers=a,json=k),409)
d={'student_id':1,'kind_id':i,'occurred_on':str(today()),'description':'Private narrative'}
check(c.post(v+'records',headers=g,json=d),403)
with conn() as db:db.execute("INSERT INTO teacher_classes(user_id,unit_id,class_name) VALUES(7,1,'A')")
r=check(c.post(v+'records',headers=g,json=d),201)['id']
check(c.post(v+'records',headers=x,json=d),403)
check(c.post(v+'records',headers=s,json=d),403)
path=v+'students/1';decision=v+'records/'+str(r)+'/decision'
assert check(c.get(path,headers=s),200)['items']==[]
check(c.get(path,headers=t),403);check(c.get(path,headers=x),403)
check(c.put(v+'kinds/'+str(i),headers=a,json={**k,'points':10}),200)
check(c.post(decision,headers=x,json={'action':'approve','reason':'review'}),403)
check(c.post(decision,headers=b,json={'action':'approve','reason':'review'}),200)
res=check(c.get(path,headers=p),200);assert res['approved_points']==5 and 'description' not in res['items'][0]
check(c.post(decision,headers=b,json={'action':'approve','reason':'review'}),409)
check(c.post(decision,headers=a,json={'action':'void','reason':'Correction'}),200)
assert check(c.get(path,headers=s),200)['approved_points']==0
assert len(check(c.get(v+'records/'+str(r)+'/history',headers=b),200))==2
r2=check(c.post(v+'records',headers=b,json=d),201)['id']
check(c.post(v+'records/'+str(r2)+'/decision',headers=b,json={'action':'approve','reason':'self'}),403)
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
