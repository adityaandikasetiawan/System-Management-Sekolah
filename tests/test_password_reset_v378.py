import os,sys,subprocess,tempfile
from pathlib import Path

def test_password_reset():
    with tempfile.TemporaryDirectory() as d:
        code=r'''
import json,os
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i,name,role,unit,active in [(1,'rootadmin','admin',1,1),(2,'unitadmin','admin_unit',1,1),(3,'teacher1','teacher',1,1),(4,'teacher2','teacher',2,1),(5,'inactive','staff',1,0),(6,'admin2','admin',2,1)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,active) VALUES(?,?,?,?,?,?)',(i,name,hash_pw('original-password-'+name),role,unit,active))
os.environ['RESET_VERIFIED_EMAILS']=json.dumps({'3:teacher1':'teacher1@example.test','4:teacher2':'teacher2@example.test','5:inactive':'inactive@example.test'})
sent=[];app.state.recovery_sender=lambda a,t:sent.append((a,t))
def login(name,password=None):
 r=c.post('/auth/login',json={'username':name,'password':password or 'original-password-'+name});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
def post(path,data,h=None,status=200):
 r=c.post(path,json=data,headers=h or {});assert r.status_code==status,(path,r.status_code,r.text);return r
root=login('rootadmin');unit=login('unitadmin');teacher=login('teacher1');other=login('teacher2')
req='/auth/password-reset/request';confirm='/auth/password-reset/confirm'
unknown=post(req,{'username':'missing'},status=202).json()
assert post(req,{'username':'inactive'},status=202).json()==unknown and not sent
assert post(req,{'username':'teacher1'},status=202).json()==unknown
assert len(sent)==1 and sent[-1][0]=='teacher1@example.test'
token=sent[-1][1]
with conn() as db:
 row=db.execute('SELECT * FROM password_recovery').fetchone();assert token not in str(tuple(row));assert len(row['token_hash'])==64
post(confirm,{'token':token,'new_password':'short-pw'},status=422)
assert 'short-pw' not in c.post(confirm,json={'token':token,'new_password':'short-pw'}).text
post(confirm,{'token':token,'new_password':'recovered-password-123'})
assert c.get('/auth/me',headers=teacher).status_code==401
post('/auth/login',{'username':'teacher1','password':'original-password-teacher1'},status=401)
post(confirm,{'token':token,'new_password':'replayed-password-123'},status=400)
teacher=login('teacher1','recovered-password-123')
post(req,{'username':'teacher2'},status=202);expired=sent[-1][1]
with conn() as db:db.execute("UPDATE password_recovery SET expires='2000-01-01T00:00:00+00:00' WHERE user_id=4")
post(confirm,{'token':expired,'new_password':'expired-password-123'},status=400)
post(req,{'username':'teacher2'},status=202);changed=sent[-1][1]
os.environ['RESET_VERIFIED_EMAILS']=json.dumps({'3:teacher1':'teacher1@example.test','4:teacher2':'changed@example.test'})
post(confirm,{'token':changed,'new_password':'changed-password-123'},status=400)
body={'current_password':'original-password-unitadmin','temporary_password':'temporary-password-123'}
def reset(uid,h,status,body=body):return post(f'/admin/users/{uid}/password-reset',body,h,status)
reset(3,{},401);reset(3,teacher,403);reset(4,unit,403);reset(1,unit,403);reset(2,unit,403);reset(5,unit,404)
reset(3,unit,401,dict(body,current_password='wrong'))
reset(3,unit,200)
assert c.get('/auth/me',headers=teacher).status_code==401
new=login('teacher1','temporary-password-123')
assert c.get('/students',headers=new).status_code==403
post('/auth/change-password',{'current_password':'temporary-password-123','new_password':'final-password-123'},new)
assert c.get('/auth/me',headers=new).status_code==401
assert c.get('/auth/me',headers=login('teacher1','final-password-123')).status_code==200
reset(6,root,403,dict(body,current_password='original-password-rootadmin'))
# Admin reset invalidates outstanding self-service recovery codes.
post(req,{'username':'teacher1'},status=202);old=sent[-1][1]
reset(3,unit,200)
post(confirm,{'token':old,'new_password':'stale-password-123'},status=400)
# Superseded request cannot be reused, failed SMTP invalidates the stored token.
post(req,{'username':'teacher2'},status=202);last=sent[-1][1]
post(confirm,{'token':changed,'new_password':'old-code-password-123'},status=400)
n=len(sent);post(req,{'username':'teacher2'},status=202);assert len(sent)==n
with conn() as db:
 db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(7,'deliveryfail',hash_pw('original-password-deliveryfail'),'staff',1))
os.environ['RESET_VERIFIED_EMAILS']=json.dumps({'7:deliveryfail':'failure@example.test'})
def fail(a,t):raise RuntimeError('secret provider failure')
app.state.recovery_sender=fail
assert post(req,{'username':'deliveryfail'},status=202).json()==unknown
with conn() as db:
 assert not db.execute('SELECT 1 FROM password_recovery WHERE user_id=7').fetchone()
 actions=[r[0] for r in db.execute('SELECT action FROM audit')];assert 'self_password_reset' in actions and actions.count('admin_password_reset')==2
'''
        r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
        assert r.returncode==0,r.stdout+r.stderr
