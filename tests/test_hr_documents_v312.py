import os,subprocess,sys,tempfile
from pathlib import Path

def test_hr_documents():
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
v='/api/v1/hr-documents/employees/'+str(eid)
contract={'reference':'CTR-01','starts':'2025-01-01','ends':'2025-12-31'}
check(c.post(v+'/contracts',headers=b,json=contract),201)
check(c.post(v+'/contracts',headers=b,json={**contract,'reference':'CTR-02'}),409)
check(c.get(v+'/contracts',headers=x),403)
assert len(check(c.get(v+'/contracts',headers=b),200))==1
import base64,io
from reportlab.pdfgen import canvas
buf=io.BytesIO();pdf=canvas.Canvas(buf);pdf.drawString(50,50,'Test');pdf.save();raw=buf.getvalue()
doc={'kind':'contract','title':'Contract test','pdf_base64':base64.b64encode(raw).decode()}
check(c.post(v+'/documents',headers=b,json={**doc,'pdf_base64':'bad'}),422)
check(c.post(v+'/documents',headers=g,json=doc),403)
did=check(c.post(v+'/documents',headers=b,json=doc),201)['id']
assert 'pdf' not in check(c.get(v+'/documents',headers=b),200)[0]
url=v+'/documents/'+str(did)+'/pdf'
assert c.get(url,headers=b).content==raw
assert c.get(url,headers=x).status_code==403
assert c.get(url,headers=g).status_code==403

'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
