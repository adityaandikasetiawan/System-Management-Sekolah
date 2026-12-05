"""Explicit account provisioning and audited pre-enrollment lifecycle changes."""
from datetime import date
from typing import Optional, Literal
import sqlite3
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from ppdb_v26 import today

BASE='/api/v1/ppdb/applications/{aid}/'
ADMIN=['admin','admin_unit']
class Account(BaseModel):
    model_config=ConfigDict(extra='forbid')
    role:Literal['student','parent']
    username:str=Field(pattern=r'^[A-Za-z0-9_.@-]{3,80}$')
    password:str=Field(min_length=12,max_length=128)
class Link(BaseModel):
    parent_id:int=Field(gt=0)
    verified:Literal[True]
    reason:str=Field(min_length=3,max_length=300)
class Deadline(BaseModel):
    due:date
    reason:str=Field(min_length=3,max_length=300)
class Withdrawal(BaseModel):
    reason:str=Field(min_length=3,max_length=300)

def register(app,conn,require,audit,now,hash_pw):
    with conn() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS ppdb_lifecycle_events(id INTEGER PRIMARY KEY, application_id INTEGER NOT NULL REFERENCES applicants(id), actor_id INTEGER NOT NULL REFERENCES users(id), action TEXT NOT NULL, reason TEXT NOT NULL, old_value TEXT, new_value TEXT, created_at TEXT NOT NULL)''')
    def applicant(c,aid,u):
        a=c.execute('SELECT a.* FROM applicants a JOIN ppdb_managed_applications m ON a.id=m.application_id WHERE a.id=?',(aid,)).fetchone()
        if not a:raise HTTPException(404,'Application not found')
        if u['role']!='admin' and u['unit_id']!=a['unit_id']:raise HTTPException(403,'Wrong unit')
        return a
    def enrolled(c,aid,u):
        a=applicant(c,aid,u)
        s=c.execute('SELECT s.* FROM admission_enrollments e JOIN students s ON s.id=e.student_id WHERE e.application_id=?',(aid,)).fetchone()
        if a['status']!='enrolled' or not s or s['status']!='active' or s['unit_id']!=a['unit_id']:raise HTTPException(409,'Active enrolled student in original unit required')
        return s
    def event(c,u,aid,action,reason,old=None,new=None):
        if len(reason.strip())<3:raise HTTPException(422,'Reason required')
        c.execute('INSERT INTO ppdb_lifecycle_events(application_id,actor_id,action,reason,old_value,new_value,created_at) VALUES(?,?,?,?,?,?,?)',(aid,u['id'],action,reason.strip(),old,new,now()))
        audit(c,u,action,'applicant',aid)
    @app.get(BASE+'accounts')
    def accounts(aid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            s=enrolled(c,aid,u)
            return [dict(r) for r in c.execute("SELECT DISTINCT u.id,u.username,u.role,u.unit_id,u.active,u.must_rotate_password FROM users u LEFT JOIN guardian_students g ON g.user_id=u.id WHERE (u.role='student' AND u.student_id=? AND u.unit_id=?) OR (u.role='parent' AND g.student_id=? AND g.unit_id=? AND (u.unit_id=? OR ?='admin'))",(s['id'],s['unit_id'],s['id'],s['unit_id'],s['unit_id'],u['role']))]
    @app.post(BASE+'accounts',status_code=201)
    def provision(aid:int,data:Account,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');s=enrolled(c,aid,u)
            if data.role=='student' and c.execute("SELECT 1 FROM users WHERE role='student' AND student_id=?",(s['id'],)).fetchone():raise HTTPException(409,'Student account already exists')
            if data.role=='parent' and c.execute('SELECT 1 FROM guardian_students WHERE student_id=?',(s['id'],)).fetchone():raise HTTPException(409,'Guardian already linked; use verified account linkage')
            try:
                uid=c.execute('INSERT INTO users(username,password_hash,role,unit_id,student_id,must_rotate_password) VALUES(?,?,?,?,?,1)',(data.username,hash_pw(data.password),data.role,s['unit_id'],s['id'])).lastrowid
            except sqlite3.IntegrityError:raise HTTPException(409,'Username already exists')
            if data.role=='parent':c.execute('INSERT INTO guardian_students VALUES(?,?,?)',(uid,s['id'],s['unit_id']))
            audit(c,u,'create','user',uid)
            return {'id':uid,'username':data.username,'role':data.role,'must_rotate_password':True}
    @app.post(BASE+'guardian-link')
    def link(aid:int,data:Link,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');s=enrolled(c,aid,u)
            p=c.execute("SELECT id,unit_id FROM users WHERE id=? AND role='parent' AND active=1",(data.parent_id,)).fetchone()
            if not p:raise HTTPException(404,'Active guardian not found')
            if u['role']!='admin' and p['unit_id']!=u['unit_id']:raise HTTPException(403,'Wrong guardian unit')
            c.execute('INSERT OR IGNORE INTO guardian_students VALUES(?,?,?)',(p['id'],s['id'],s['unit_id']))
            event(c,u,aid,'link_guardian',data.reason,new=str(p['id']))
            return {'linked':True}
    @app.put(BASE+'registration-deadline')
    def deadline(aid:int,data:Deadline,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=applicant(c,aid,u)
            b=c.execute('SELECT * FROM ppdb_registration_bills WHERE application_id=?',(aid,)).fetchone()
            due=data.due.isoformat()
            if a['status']!='accepted' or not b or b['invoice_id'] or due<=b['due'] or due<today():raise HTTPException(409,'Only an accepted applicant with a later deadline may be extended')
            if c.execute("SELECT 1 FROM ppdb_registration_payments WHERE application_id=? AND status='approved'",(aid,)).fetchone():raise HTTPException(409,'Payment already approved')
            c.execute('UPDATE ppdb_registration_bills SET due=? WHERE application_id=?',(due,aid));event(c,u,aid,'extend_deadline',data.reason,b['due'],due)
            return {'due':due}
    @app.post(BASE+'withdraw')
    def withdraw(aid:int,data:Withdrawal,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=applicant(c,aid,u)
            if a['status']!='accepted':raise HTTPException(409,'Only accepted applicants may withdraw')
            if c.execute("SELECT 1 FROM ppdb_registration_payments WHERE application_id=? AND status IN ('pending','approved')",(aid,)).fetchone():raise HTTPException(409,'Resolve payment before withdrawal')
            c.execute("UPDATE applicants SET status='withdrawn' WHERE id=?",(aid,));event(c,u,aid,'withdraw',data.reason,'accepted','withdrawn')
            return {'status':'withdrawn'}
    @app.get(BASE+'lifecycle-events')
    def events(aid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            applicant(c,aid,u)
            return [dict(r) for r in c.execute('SELECT * FROM ppdb_lifecycle_events WHERE application_id=? ORDER BY id DESC',(aid,))]
