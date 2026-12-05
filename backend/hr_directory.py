"""HR directory, scoped to school units. Employment status is not login status."""
import sqlite3
from datetime import date
from typing import Optional, Literal
from fastapi import Header, HTTPException, Query
from pydantic import BaseModel, Field

class Master(BaseModel):
    unit_id:int=Field(gt=0)
    kind:Literal['department','position']
    name:str=Field(min_length=1,max_length=120)
    active:bool=True

class Employee(BaseModel):
    unit_id:int=Field(gt=0)
    employee_no:str=Field(min_length=1,max_length=50)
    name:str=Field(min_length=1,max_length=150)
    department_id:int=Field(gt=0)
    position_id:int=Field(gt=0)
    employment:Literal['permanent','contract','temporary']
    joined_on:date
    user_id:Optional[int]=None
    active:bool=True
    reason:str=Field(default='',max_length=500)


def register(app,conn,require,audit,now):
    admins=['admin','admin_unit']; p='/api/v1/hr-directory'
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS hr_directory_masters(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),kind TEXT NOT NULL CHECK(kind IN ('department','position')),name TEXT NOT NULL COLLATE NOCASE,active INTEGER NOT NULL CHECK(active IN (0,1)),UNIQUE(unit_id,kind,name));
        CREATE TABLE IF NOT EXISTS hr_directory_employees(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),employee_no TEXT NOT NULL UNIQUE COLLATE NOCASE,name TEXT NOT NULL,department_id INTEGER NOT NULL REFERENCES hr_directory_masters(id),position_id INTEGER NOT NULL REFERENCES hr_directory_masters(id),employment TEXT NOT NULL,joined_on TEXT NOT NULL,user_id INTEGER UNIQUE REFERENCES users(id),active INTEGER NOT NULL CHECK(active IN (0,1)));
        CREATE TABLE IF NOT EXISTS hr_directory_history(id INTEGER PRIMARY KEY,employee_id INTEGER NOT NULL REFERENCES hr_directory_employees(id),unit_id INTEGER NOT NULL REFERENCES units(id),snapshot TEXT NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);''')
    def scope(u,uid):
        if u['role']!='admin' and u['unit_id']!=uid:raise HTTPException(403,'Unit scope')
    def unit(c,uid):
        if not c.execute('SELECT 1 FROM units WHERE id=?',(uid,)).fetchone():raise HTTPException(422,'Unknown unit')
    def employee(c,u,eid):
        r=c.execute('SELECT * FROM hr_directory_employees WHERE id=?',(eid,)).fetchone()
        if not r:raise HTTPException(404,'Employee not found')
        scope(u,r['unit_id']);return r
    def validate(c,u,d):
        scope(u,d.unit_id);unit(c,d.unit_id)
        if not d.name.strip() or not d.employee_no.strip():raise HTTPException(422,'Name and employee number required')
        for mid,k in [(d.department_id,'department'),(d.position_id,'position')]:
            if not c.execute('SELECT 1 FROM hr_directory_masters WHERE id=? AND unit_id=? AND kind=? AND active=1',(mid,d.unit_id,k)).fetchone():raise HTTPException(422,'Invalid master')
        teacher=c.execute('SELECT user_id FROM academic_teacher_profiles WHERE employee_no=? COLLATE NOCASE',(d.employee_no.strip(),)).fetchone()
        if teacher and teacher['user_id']!=d.user_id:raise HTTPException(409,'Employee number belongs to a teacher; link the existing account')
        if d.user_id is not None:
            account=c.execute('SELECT id,role,unit_id FROM users WHERE id=?',(d.user_id,)).fetchone()
            if not account or account['unit_id']!=d.unit_id or account['role'] not in ('teacher','staff','tu','principal','librarian','counselor','admin_unit'):raise HTTPException(422,'Invalid employee account')
            if account['role']=='teacher':
                t=c.execute('SELECT name,employee_no FROM academic_teacher_profiles WHERE user_id=?',(d.user_id,)).fetchone()
                if not t or t['employee_no'].casefold()!=d.employee_no.strip().casefold() or t['name'].strip()!=d.name.strip():raise HTTPException(422,'Use existing teacher identity')
    def history(c,u,eid,reason):
        import json
        r=c.execute('SELECT * FROM hr_directory_employees WHERE id=?',(eid,)).fetchone()
        c.execute('INSERT INTO hr_directory_history(employee_id,unit_id,snapshot,reason,actor_id,created_at) VALUES(?,?,?,?,?,?)',(eid,r['unit_id'],json.dumps(dict(r)),reason,u['id'],now()))
    @app.get(p+'/masters')
    def masters(unit_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);scope(u,unit_id)
        with conn() as c:return [dict(r) for r in c.execute('SELECT * FROM hr_directory_masters WHERE unit_id=? ORDER BY kind,name',(unit_id,))]
    @app.post(p+'/masters',status_code=201)
    def create_master(d:Master,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);scope(u,d.unit_id)
        if not d.name.strip():raise HTTPException(422,'Name required')
        try:
            with conn() as c:
                unit(c,d.unit_id);mid=c.execute('INSERT INTO hr_directory_masters(unit_id,kind,name,active) VALUES(?,?,?,?)',(d.unit_id,d.kind,d.name.strip(),int(d.active))).lastrowid;audit(c,u,'create','hr_master',mid);return {'id':mid}
        except sqlite3.IntegrityError:raise HTTPException(409,'Duplicate master')
    @app.get(p+'/employees')
    def employees(unit_id:int,q:str=Query('',max_length=100),offset:int=Query(0,ge=0),limit:int=Query(25,ge=1,le=100),authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);scope(u,unit_id)
        with conn() as c:return [dict(r) for r in c.execute('''SELECT e.*,d.name department,p.name position,a.active account_active,a.role account_role,a.unit_id account_unit_id,t.name teacher_name,t.employee_no teacher_employee_no FROM hr_directory_employees e JOIN hr_directory_masters d ON d.id=e.department_id JOIN hr_directory_masters p ON p.id=e.position_id LEFT JOIN users a ON a.id=e.user_id LEFT JOIN academic_teacher_profiles t ON t.user_id=e.user_id WHERE e.unit_id=? AND (e.name LIKE ? OR e.employee_no LIKE ?) ORDER BY e.id LIMIT ? OFFSET ?''',(unit_id,'%'+q+'%','%'+q+'%',limit,offset))]
    @app.post(p+'/employees',status_code=201)
    def create_employee(d:Employee,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        try:
            with conn() as c:
                c.execute('BEGIN IMMEDIATE');validate(c,u,d)
                eid=c.execute('INSERT INTO hr_directory_employees(unit_id,employee_no,name,department_id,position_id,employment,joined_on,user_id,active) VALUES(?,?,?,?,?,?,?,?,?)',(d.unit_id,d.employee_no.strip(),d.name.strip(),d.department_id,d.position_id,d.employment,str(d.joined_on),d.user_id,int(d.active))).lastrowid
                history(c,u,eid,'Created');audit(c,u,'create','hr_employee',eid);return {'id':eid}
        except sqlite3.IntegrityError:raise HTTPException(409,'Duplicate employee number or account')
    @app.put(p+'/employees/{eid}')
    def update_employee(eid:int,d:Employee,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        if not d.reason.strip():raise HTTPException(422,'Change reason required')
        try:
            with conn() as c:
                c.execute('BEGIN IMMEDIATE');r=employee(c,u,eid);validate(c,u,d)
                if r['employee_no'].casefold()!=d.employee_no.strip().casefold() or r['user_id']!=d.user_id:raise HTTPException(422,'Employee number and account link immutable')
                if r['unit_id']!=d.unit_id and (u['role']!='admin' or r['user_id'] is not None):raise HTTPException(409,'Linked account transfer requires coordinated migration')
                c.execute('UPDATE hr_directory_employees SET unit_id=?,name=?,department_id=?,position_id=?,employment=?,joined_on=?,active=? WHERE id=?',(d.unit_id,d.name.strip(),d.department_id,d.position_id,d.employment,str(d.joined_on),int(d.active),eid));history(c,u,eid,d.reason.strip());audit(c,u,'update','hr_employee',eid);return {'id':eid}
        except sqlite3.IntegrityError:raise HTTPException(409,'Employee conflict')
    @app.get(p+'/employees/{eid}/history')
    def employee_history(eid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        with conn() as c:
            employee(c,u,eid);sql='SELECT * FROM hr_directory_history WHERE employee_id=?';args=[eid]
            if u['role']!='admin':sql+=' AND unit_id=?';args.append(u['unit_id'])
            return [dict(r) for r in c.execute(sql+' ORDER BY id',args)]
