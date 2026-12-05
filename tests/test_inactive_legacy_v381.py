import os, subprocess, sys
from pathlib import Path

def test_inactive_legacy_and_membership(tmp_path):
    code=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'unit-'+str(i)))
  db.execute('INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(?,?,?,?)',(i,i,'A','AY'))
 db.execute('INSERT INTO users(username,password_hash,role,unit_id) VALUES(?,?,?,?)',('admin',hash_pw('secure-long-password'),'admin',1))
 db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'N1','Student','A','081234567890',1)")
def ck(r,status):
 assert r.status_code==status,(r.status_code,r.text)
 return r.json()
h={'Authorization':'Bearer '+ck(c.post('/auth/login',json={'username':'admin','password':'secure-long-password'}),200)['access_token']}
a={'name':'Applicant One','parent_phone':'081234567890','unit_id':1}
aid=ck(c.post('/admissions',json=a),200)['application_id'];path='/admissions/'+str(aid)
ck(c.patch(path,headers=h,json={'status':'accepted'}),200)
status='/admin/units/1/operational-status';ck(c.patch(status,headers=h,json={'active':False}),200)
bulk={'unit_id':1,'class_name':'A','period':'2026-12','amount':10000,'due_date':'2026-12-20'}
for path2,data in [('/admissions',a|{'name':'Applicant Two'}),('/api/v1/admissions/'+str(aid)+'/enroll',{'nis':'N2','class_name':'A'}),('/api/v1/finance/invoices/bulk',bulk),('/api/v1/academic/memberships',{'student_id':1,'class_id':1})]:ck(c.post(path2,headers=h,json=data),409)
ck(c.patch(path,headers=h,json={'status':'rejected'}),409)
with conn() as db:
 assert db.execute('SELECT status FROM applicants WHERE id=?',(aid,)).fetchone()[0]=='accepted'
 for t in ('invoices','academic_memberships','admission_enrollments'):assert db.execute('SELECT count(*) FROM '+t).fetchone()[0]==0
 assert db.execute('SELECT count(*) FROM students').fetchone()[0]==1
ck(c.patch(status,headers=h,json={'active':True}),200)
ck(c.post('/api/v1/academic/memberships',headers=h,json={'student_id':1,'class_id':1}),201)
assert ck(c.post('/api/v1/finance/invoices/bulk',headers=h,json=bulk),200)['created']==1
ck(c.post('/api/v1/admissions/'+str(aid)+'/enroll',headers=h,json={'nis':'N2','class_name':'A'}),201)
with conn() as db:assert not db.execute('PRAGMA foreign_key_check').fetchall()
'''
    r=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'test.db')),capture_output=True,text=True,timeout=45)
    assert r.returncode==0,r.stdout+r.stderr
