import os, subprocess, sys, tempfile
from pathlib import Path

def test_notifications():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app,conn,hash_pw,now
from notification_center import enqueue
from fastapi.testclient import TestClient
from datetime import datetime
from zoneinfo import ZoneInfo
c=TestClient(app); day=str(datetime.now(ZoneInfo('Asia/Jakarta')).date())
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'N1','A','A','123',1)")
 for i,role,uid in [(1,'admin',1),(2,'teacher',1),(3,'teacher',2),(4,'parent',2),(5,'student',1),(6,'staff',1),(7,'principal',1),(8,'tu',1),(9,'librarian',1),(10,'counselor',1),(11,'admin_unit',1)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(i,'u'+str(i),hash_pw('password-123456'),role,uid,1 if i==5 else None))
 db.execute('INSERT INTO guardian_students VALUES(4,1,1)')
 for i,unit,target,status in [(1,None,'all','published'),(2,1,'teacher','published'),(3,2,'all','published'),(4,1,'all','draft'),(5,1,'parent','published')]:db.execute('INSERT INTO calendar_entries(id,unit_id,kind,title,body,starts,ends,target,status,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)',(i,unit,'announcement','N'+str(i),'body',day,day,target,status,now()))
 for _ in range(2):enqueue(db,2,1,'test:1','academic','Internal','body',now())
def h(i):
 r=c.post('/auth/login',json={'username':'u'+str(i),'password':'password-123456'});assert r.status_code==200,r.text;return {'Authorization':'Bearer '+r.json()['access_token']}
a,b,p,s=h(2),h(3),h(4),h(5);base='/api/v1/notifications'
def get(h,query=''):
 r=c.get(base+query,headers=h);assert r.status_code==200,r.text;assert r.headers['cache-control']=='no-store';return r.json()
def ids(h):return {r['id'] for r in get(h)['items']}
assert ids(a)=={'a:1','a:2','e:1'};assert ids(b)=={'a:1','a:3'};assert ids(p)=={'a:1','a:5'};assert ids(s)=={'a:1'}
for i in (1,6,7,8,9,10,11):assert 'a:1' in ids(h(i))
assert c.get(base).status_code==401
assert c.post(base+'/a:3/read',headers=a).status_code==404
assert c.post(base+'/e:1/read',headers=b).status_code==404
assert c.post(base+'/a:2/read',headers=a).status_code==200
assert get(a)['unread']==2;assert get(a,'?unread_only=true')['total']==2
assert get(a,'?limit=1')['total']==3;assert len(get(a,'?limit=1')['items'])==1
assert c.post(base+'/read-all',headers=a).json()['marked']==2;assert get(a)['unread']==0;assert get(b)['unread']==2
assert c.put(base+'/preferences',headers=a,json={'announcements':False}).status_code==200;assert ids(a)=={'e:1'}
assert c.put(base+'/preferences',headers=a,json={'announcements':True}).status_code==200;assert len(ids(a))==3
with conn() as db:db.execute('DELETE FROM guardian_students WHERE user_id=4');db.execute("UPDATE calendar_entries SET status='archived' WHERE id=2")
assert ids(p)==set();assert ids(a)=={'a:1','e:1'}
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
