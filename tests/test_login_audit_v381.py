import os, subprocess, sys
from pathlib import Path

def test_successful_login_audit(tmp_path):
    code = r'''
from main import app, conn, hash_pw
from fastapi.testclient import TestClient
c = TestClient(app)
with conn() as db:
 db.execute("INSERT INTO users(id,username,password_hash,role) VALUES(1,'admin',?,'admin')", (hash_pw('password-123456'),))
assert c.post('/auth/login',json={'username':'admin','password':'wrong'}).status_code == 401
with conn() as db: assert db.execute("SELECT COUNT(*) FROM audit WHERE action='login'").fetchone()[0] == 0
for path in ('/auth/login','/auth/browser/login'):
 r=c.post(path,json={'username':'admin','password':'password-123456'})
 assert r.status_code==200,r.text
with conn() as db:
 rows=db.execute("SELECT actor_id,object_type,object_id,at FROM audit WHERE action='login' ORDER BY id").fetchall()
 assert len(rows)==2
 assert all(r['actor_id']==1 and r['object_type']=='user' and r['object_id']==1 and r['at'] for r in rows)
'''
    r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'db.sqlite')),capture_output=True,text=True,timeout=45)
    assert r.returncode==0,r.stdout+r.stderr
