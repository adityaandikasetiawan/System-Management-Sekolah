import os, subprocess, sys, tempfile
from pathlib import Path

def test_directory():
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
b='/api/v1/academic/directory/'
def imp(kind,text,preview=True,headers=a):return c.post(b+kind+'/import',json={'csv_text':text,'preview':preview},headers=headers)
header='unit_id,code,name,active\\n'
text=header+'1,MAT,Matematika,true\\n1,IPA,IPA,false\\n'
r=imp('subjects',text);assert r.status_code==200,r.text;assert r.json()['valid'] and r.json()['committed']==0
assert c.get(b+'subjects',headers=a).json()['total']==0
r=imp('subjects',text,False);assert r.json()['committed']==2,r.text
assert c.get(b+'subjects?size=1&page=2',headers=a).json()['items'][0]['code']=='IPA'
assert c.get(b+'subjects?active=false',headers=a).json()['total']==1
assert c.get(b+'subjects?q=mat',headers=a).json()['total']==1
assert c.get(b+'subjects?q=%25',headers=a).json()['total']==0
assert c.get(b+'subjects?unit_id=2',headers=a).status_code==403
assert c.get(b+'subjects',headers=s).status_code==403
assert c.get(b+'subjects?size=101',headers=a).status_code==422
r=imp('subjects',header+'1,NEW,New,true\\n1,MAT,Duplicate,true\\n2,OUT,Out,true\\n',False);assert not r.json()['valid'] and r.json()['committed']==0 and len(r.json()['errors'])==2,r.text
assert c.get(b+'subjects?q=NEW',headers=a).json()['total']==0
assert imp('subjects',text,headers=t).status_code==403
assert imp('subjects','bad,header\\nx,y').status_code==422
assert c.get(b+'subjects/template',headers=a).text.startswith('\\ufeff'+header.strip())
assert c.get(b+'subjects/export?active=false',headers=a).text.count('IPA')==2
assert imp('subjects',header+'1,FORM,=1+1,true\\n',False).json()['committed']==1
assert "'=1+1" in c.get(b+'subjects/export',headers=a).text
th='unit_id,username,password,name,employee_no,qualification\\n'
tr=th+'1,newteacher,password-123456,Guru Baru,G001,S1\\n'
r=imp('teachers',tr);assert r.json()['valid'] and r.json()['preview_items'][0]['username']=='newteacher' and 'password' not in r.text
large='secret-password-'+('x'*100001)
r=imp('teachers',large);assert r.status_code==422 and 'secret-password' not in r.text
assert c.get(b+'teachers?q=Guru',headers=a).json()['total']==0
assert imp('teachers',tr,False).json()['committed']==1
assert c.get(b+'teachers?q=G001',headers=a).json()['total']==1
assert 'password' not in c.get(b+'teachers/export',headers=a).text
from io import BytesIO
from openpyxl import Workbook,load_workbook
import base64
r=c.get(b+'subjects/template.xlsx',headers=a);assert r.status_code==200
assert list(load_workbook(BytesIO(r.content),read_only=True).active.values)[0]==('unit_id','code','name','active')
wb=Workbook();ws=wb.active;ws.append(['unit_id','code','name','active']);ws.append([1,'XLS','Excel',True]);buf=BytesIO();wb.save(buf)
data={'content_base64':base64.b64encode(buf.getvalue()).decode(),'preview':True}
r=c.post(b+'subjects/import.xlsx',headers=a,json=data);assert r.status_code==200 and r.json()['valid'],r.text
assert c.post(b+'subjects/import.xlsx',headers=a,json={**data,'preview':False}).json()['committed']==1
r=c.get(b+'subjects/export.xlsx?q=Excel',headers=a);assert r.status_code==200
assert any('Excel' in row for row in load_workbook(BytesIO(r.content),read_only=True).active.values)
ws.append([1,'BAD','=1+1',True]);buf=BytesIO();wb.save(buf)
assert c.post(b+'subjects/import.xlsx',headers=a,json={'content_base64':base64.b64encode(buf.getvalue()).decode()}).status_code==422
r=c.post('/auth/login',json={'username':'newteacher','password':'password-123456'});assert r.status_code==200
imported={'Authorization':'Bearer '+r.json()['access_token']}
assert c.get('/auth/me',headers=imported).json()['must_rotate_password']
assert c.get('/students',headers=imported).status_code==403
assert c.post('/auth/change-password',headers=imported,json={'current_password':'password-123456','new_password':'password-123456'}).status_code==422
assert c.post('/auth/change-password',headers=imported,json={'current_password':'password-123456','new_password':'new-password-98765'}).status_code==200
assert c.get('/students',headers=imported).status_code==401
r=c.post('/auth/login',json={'username':'newteacher','password':'new-password-98765'});assert r.status_code==200
rotated={'Authorization':'Bearer '+r.json()['access_token']}
assert not c.get('/auth/me',headers=rotated).json()['must_rotate_password']

assert imp('teachers',th+'1,rollback,password-123456,Rollback,G002,S1\\n1,duplicate,password-123456,Duplicate,G001,S1\\n',False).json()['committed']==0
with conn() as db:
 assert not db.execute("SELECT id FROM users WHERE username='rollback'").fetchone()
 assert db.execute("SELECT COUNT(*) FROM academic_teacher_placements p JOIN users u ON u.id=p.user_id WHERE u.username='newteacher'").fetchone()[0]==1
 assert db.execute("SELECT COUNT(*) FROM audit WHERE action='import'").fetchone()[0]==5
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(Path(d)/'db.sqlite')),capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
