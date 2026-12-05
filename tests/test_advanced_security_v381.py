from test_security_integrity_v381 import run_backend

def test_logout_case_insensitive_and_expired_session(tmp_path):
    run_backend(tmp_path, '''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db: db.execute("INSERT INTO users(username,password_hash,role) VALUES('root',?,'admin')",(hash_pw('long-test-password'),))
def login():
 r=c.post('/auth/login',json={'username':'root','password':'long-test-password'});assert r.status_code==200,r.text;return r.json()['access_token']
for scheme in ('bearer','BEARER','Bearer'):
 t=login();h={'Authorization':scheme+' '+t};assert c.post('/auth/logout',headers=h).status_code==200;assert c.get('/auth/me',headers=h).status_code==401
h={'Authorization':'Bearer '+login()}
with conn() as db: db.execute("UPDATE sessions SET expires='2000-01-01'")
assert c.get('/auth/me',headers=h).status_code==401
''')

def test_admin_reset_case_insensitive(tmp_path):
    run_backend(tmp_path, '''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i,name,role in [(1,'root','admin'),(2,'teacher','teacher')]: db.execute('INSERT INTO users(id,username,password_hash,role) VALUES(?,?,?,?)',(i,name,hash_pw('long-test-password'),role))
r=c.post('/auth/login',json={'username':'root','password':'long-test-password'});assert r.status_code==200
h={'Authorization':'bEaReR '+r.json()['access_token']}
r=c.post('/admin/users/2/password-reset',headers=h,json={'current_password':'long-test-password','temporary_password':'new-long-password'});assert r.status_code==200,r.text
''')

def test_search_literal_and_validation_privacy(tmp_path):
    run_backend(tmp_path, '''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 db.execute("INSERT INTO users(username,password_hash,role) VALUES('root',?,'admin')",(hash_pw('long-test-password'),))
 db.execute("INSERT INTO students(nis,name,class_name,parent_phone) VALUES('QA1','Fixture','1A','081234567890')")
r=c.post('/auth/login',json={'username':'root','password':'long-test-password'});h={'Authorization':'Bearer '+r.json()['access_token']}
assert c.get('/api/v1/students/search',params={'q':"' OR 1=1 --"},headers=h).json()['total']==0
assert c.get('/api/v1/students/search',params={'q':'Fixture'},headers=h).json()['total']==1
assert 'password_hash' not in c.get('/auth/me',headers=h).json()
r=c.post('/auth/login',json={'username':'root','password':{'secret':'private-test-value'}});assert r.status_code==422 and 'private-test-value' not in r.text
''')
