import os, subprocess, sys
from pathlib import Path

def run_backend(tmp_path, code):
    env=dict(os.environ,SMS_DB=str(tmp_path/'school.db'),SMS_BOOTSTRAP_KEY='local-test-key',SMS_COOKIE_SECURE='0')
    result=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=env,capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr

def test_strict_bearer_and_revocation(tmp_path):
    run_backend(tmp_path, '''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db: db.execute("INSERT INTO users(username,password_hash,role) VALUES('root',?,'admin')",(hash_pw('long-test-password'),))
r=c.post('/auth/login',json={'username':'root','password':'long-test-password'})
assert r.status_code==200,r.text
t=r.json()['access_token']
for invalid in (t,'Basic '+t,'Bearer '+t+' extra'):
 assert c.get('/auth/me',headers={'Authorization':invalid}).status_code==401
assert c.get('/auth/me',headers={'Authorization':'bearer '+t}).status_code==200
h={'Authorization':'Bearer '+t}
assert c.get('/auth/me',headers=h).status_code==200
assert c.post('/auth/logout',headers=h).status_code==200
assert c.get('/auth/me',headers=h).status_code==401
''')

def test_actual_schema_integrity_constraints(tmp_path):
    run_backend(tmp_path, '''
import sqlite3
from main import conn
with conn() as db:
 assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 assert db.execute('PRAGMA foreign_keys').fetchone()[0]==1
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(991,'QA991','Fixture','1A','081234567890',1)")
try:
 with conn() as db:
  db.execute("INSERT INTO attendance(student_id,date,status,unit_id) VALUES(999999,'2026-12-02','present',1)")
except sqlite3.IntegrityError: pass
else: raise AssertionError('orphan accepted')
try:
 with conn() as db:
  db.execute("INSERT INTO students(nis,name,class_name,parent_phone) VALUES('QA991','Duplicate','1A','081234567890')")
except sqlite3.IntegrityError: pass
else: raise AssertionError('duplicate accepted')
try:
 with conn() as db:
  db.execute("INSERT INTO attendance(student_id,date,status,unit_id) VALUES(991,'2026-12-02','present',1)")
  raise RuntimeError('rollback fixture')
except RuntimeError: pass
with conn() as db:
 assert not db.execute('SELECT 1 FROM attendance WHERE student_id=991').fetchone()
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
''')
