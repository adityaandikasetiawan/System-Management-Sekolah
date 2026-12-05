import os, subprocess, sys, tempfile
from pathlib import Path

def test_structure():
 with tempfile.TemporaryDirectory() as d:
  code='''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):db.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',1),(3,'teacher',1),(4,'admin_unit',2),(5,'student',1)]:db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,unit))
 for i,unit,year in [(1,1,'2026/2027'),(2,2,'2026/2027'),(3,1,'2025/2026')]:db.execute('INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(?,?,?,?)',(i,unit,'A',year))
 for i,unit in [(1,1),(2,1),(3,2)]:db.execute('INSERT INTO academic_subjects(id,unit_id,code,name) VALUES(?,?,?,?)',(i,unit,str(i),'Subject '+str(i)))
 db.execute("INSERT INTO teacher_classes VALUES(3,1,'A')")
def h(i):
 r=c.post('/auth/login',json={'username':'user'+str(i),'password':'password-123456'});assert r.status_code==200,r.text
 return {'Authorization':'Bearer '+r.json()['access_token']}
a,u,t,v,s=[h(i) for i in range(1,6)]
b='/api/v1/academic/'
def check(r,status):
 assert r.status_code==status,(r.status_code,r.text)
 return r.json()
path=b+'teachers/3/'
assert len(check(c.get(path+'placements',headers=u),200))==1
check(c.get(path+'placements',headers=v),404)
check(c.get(b+'teachers/999/placements',headers=v),404)
check(c.post('/admin/users',headers=a,json={'username':'orphan_teacher','password':'password-123456','role':'teacher','unit_id':999}),422)
check(c.post(path+'transfer',headers=u,json={'unit_id':2,'reason':'Mutasi'}),403)
check(c.post(path+'transfer',headers=a,json={'unit_id':99,'reason':'Mutasi'}),404)
check(c.post(path+'transfer',headers=a,json={'unit_id':1,'reason':'Mutasi'}),409)
check(c.post(path+'transfer',headers=a,json={'unit_id':2,'reason':'Mutasi'}),200)
check(c.get(b+'teachers',headers=t),401)
rows=check(c.get(path+'placements',headers=a),200);assert len(rows)==2 and rows[0]['ended_at'] is None and rows[1]['ended_at']==rows[0]['started_at']
assert len(check(c.get(path+'placements',headers=u),200))==1
assert len(check(c.get(path+'placements',headers=v),200))==1
with conn() as db:assert not db.execute('SELECT 1 FROM teacher_classes WHERE user_id=3').fetchone()
x={'unit_id':1,'code':' k26 ','name':'Kurikulum','school_year':'2026/2027'}
check(c.post(b+'curricula',headers=t,json=x),401)
check(c.post(b+'curricula',headers=v,json=x),403)
check(c.post(b+'curricula',headers=u,json={**x,'school_year':'2026/2028'}),422)
id=check(c.post(b+'curricula',headers=u,json=x),201)['id']
check(c.post(b+'curricula',headers=u,json=x),409)
assert check(c.get(b+'curricula',headers=v),200)==[]
check(c.get(b+'curricula',headers=s),403)
y={'curriculum_id':id,'subject_id':1,'class_id':1,'semester':1,'category':'required','periods_per_week':40}
check(c.post(b+'allocations',headers=v,json=y),403)
for patch in [{'subject_id':3},{'class_id':2},{'class_id':3},{'semester':3},{'category':'unknown'},{'periods_per_week':0}]:check(c.post(b+'allocations',headers=u,json={**y,**patch}),422)
al=check(c.post(b+'allocations',headers=u,json=y),201)['id']
check(c.post(b+'allocations',headers=u,json=y),409)
check(c.post(b+'allocations',headers=u,json={**y,'subject_id':2,'periods_per_week':21}),422)
check(c.put(b+'allocations/'+str(al),headers=u,json={**y,'category':'local','periods_per_week':20}),200)
check(c.put(b+'allocations/'+str(al),headers=u,json={**y,'semester':2}),422)
check(c.post(b+'allocations',headers=u,json={**y,'subject_id':2,'periods_per_week':40,'category':'elective'}),201)
assert len(check(c.get(b+'allocations',headers=u),200))==2
check(c.put(b+'curricula/'+str(id),headers=u,json={**x,'max_periods_per_week':59}),422)
check(c.put(b+'curricula/'+str(id),headers=u,json={**x,'max_periods_per_week':70}),200)
assert check(c.get(b+'curricula',headers=u),200)[0]['max_periods_per_week']==70
assert check(c.get(b+'allocations',headers=v),200)==[]
check(c.delete(b+'allocations/'+str(al),headers=v),403)
check(c.delete(b+'allocations/'+str(al),headers=u),200)
check(c.put(b+'curricula/'+str(id),headers=u,json={**x,'active':False}),200)
check(c.post(b+'allocations',headers=u,json=y),422)
assert c.get('/site/workspace-v09.css').status_code==200
assert '<style>' not in c.get('/site/workspace-v09.html').text
for asset in ['backend/main.py','backend/academic_structure.py','backend/.env.example','audit/AUDIT-V22.md','edusphere.db']:assert c.get('/site/'+asset).status_code==404
with conn() as db:
 assert db.execute("SELECT COUNT(*) FROM audit WHERE object_type='teacher_placement' AND action='transfer'").fetchone()[0]==1
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(Path(d)/'db.sqlite')),capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr

def test_legacy_upgrade_and_cookie_workflow():
 import sqlite3
 with tempfile.TemporaryDirectory() as d:
  dbpath=str(Path(d)/'legacy.sqlite')
  # Pre-release schema and records, with existing primary keys preserved.
  with sqlite3.connect(dbpath) as db:
   db.executescript('''CREATE TABLE users(id INTEGER PRIMARY KEY,username TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL,unit_id INTEGER NOT NULL DEFAULT 1,student_id INTEGER,active INTEGER NOT NULL DEFAULT 1);
   CREATE TABLE units(id INTEGER PRIMARY KEY,name TEXT NOT NULL,slug TEXT NOT NULL UNIQUE,description TEXT NOT NULL DEFAULT '',logo_url TEXT NOT NULL DEFAULT '',banner_url TEXT NOT NULL DEFAULT '',published INTEGER NOT NULL DEFAULT 0);
   CREATE TABLE academic_subjects(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),code TEXT NOT NULL,name TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1,UNIQUE(unit_id,code));
   CREATE TABLE academic_teacher_profiles(user_id INTEGER PRIMARY KEY REFERENCES users(id),name TEXT NOT NULL,employee_no TEXT NOT NULL UNIQUE,qualification TEXT NOT NULL);
   INSERT INTO units(id,name,slug) VALUES(1,'Unit 1','u1');
   INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(7,'legacyteacher','placeholder','teacher',1);
   INSERT INTO academic_subjects VALUES(8,1,'MAT','Matematika',1);
   INSERT INTO academic_teacher_profiles VALUES(7,'Legacy Teacher','G007','S1');''')
  code='''
from main import app,conn,hash_pw,require,audit
from academic_structure import register
from fastapi import FastAPI
from fastapi.testclient import TestClient
with conn() as db:
 assert db.execute('SELECT name FROM academic_teacher_profiles WHERE user_id=7').fetchone()[0]=='Legacy Teacher'
 assert db.execute('SELECT code FROM academic_subjects WHERE id=8').fetchone()[0]=='MAT'
 row=db.execute('SELECT * FROM academic_teacher_placements WHERE user_id=7').fetchone();assert row['reason']=='Legacy baseline: actual start unknown' and row['ended_at'] is None
 db.execute('INSERT INTO users(username,password_hash,role,unit_id) VALUES(?,?,?,?)',('testadmin',hash_pw('password-123456'),'admin',1))
register(FastAPI(),conn,require,audit)
with conn() as db:assert db.execute('SELECT COUNT(*) FROM academic_teacher_placements WHERE user_id=7').fetchone()[0]==1
c=TestClient(app)
b='/api/v1/academic/'
r=c.post('/auth/browser/login',json={'username':'testadmin','password':'password-123456'});assert r.status_code==200,r.text
x={'unit_id':1,'code':'K','name':'Kurikulum','school_year':'2026/2027'}
assert c.post(b+'curricula',json=x).status_code==403
h={'X-CSRF-Token':r.json()['csrf_token']}
assert c.post(b+'curricula',json=x,headers=h).status_code==201
assert c.get(b+'curricula').json()[0]['code']=='K'
assert c.get(b+'teachers/7/placements').json()[0]['unit_id']==1
assert c.post(b+'curricula',json={**x,'code':'K2'},headers={**h,'Origin':'https://example.invalid'}).status_code==403
'''
  r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=dbpath,SMS_COOKIE_SECURE='0'),capture_output=True,text=True)
  assert r.returncode==0,r.stdout+r.stderr
