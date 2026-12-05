import sqlite3
from fastapi import Header, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional

class TeacherProfile(BaseModel):
    name: str = Field(min_length=1,max_length=150)
    employee_no: str = Field(min_length=1,max_length=50)
    qualification: str = Field(max_length=150)

class Subject(BaseModel):
    unit_id: int = Field(gt=0)
    code: str = Field(min_length=1,max_length=30)
    name: str = Field(min_length=1,max_length=150)
    active: bool = True

class TeacherStatus(BaseModel):
    active: bool

class TeacherCreate(TeacherProfile):
    username: str = Field(min_length=3,max_length=80,pattern=r'^[A-Za-z0-9_.-]+$')
    password: str = Field(min_length=12,max_length=128)
    unit_id: int = Field(gt=0)

def register(app,conn,require,audit,hash_pw):
    readers=['admin','admin_unit','principal','tu','teacher']
    writers=['admin','admin_unit']
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS academic_teacher_profiles(user_id INTEGER PRIMARY KEY REFERENCES users(id),name TEXT NOT NULL,employee_no TEXT NOT NULL UNIQUE,qualification TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS academic_subjects(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),code TEXT NOT NULL,name TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1,UNIQUE(unit_id,code));''')
    def scope(u,unit):
        if u['role']!='admin' and u['unit_id']!=unit: raise HTTPException(403,'Unit forbidden')
    @app.get('/api/v1/academic/teachers')
    def teachers(authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        with conn() as c:
            sql="SELECT u.id AS user_id,u.username,u.unit_id,u.active,p.name,p.employee_no,p.qualification FROM users u LEFT JOIN academic_teacher_profiles p ON p.user_id=u.id WHERE u.role='teacher'"
            args=[]
            if u['role']!='admin': sql+=' AND u.unit_id=?';args.append(u['unit_id'])
            return [dict(r) for r in c.execute(sql+' ORDER BY u.id',args)]
    @app.post('/api/v1/academic/teachers',status_code=201)
    def create_teacher(data:TeacherCreate,authorization:Optional[str]=Header(None)):
        u=require(authorization,writers);scope(u,data.unit_id)
        if not data.name.strip() or not data.employee_no.strip():raise HTTPException(422,'Name and employee number required')
        try:
            with conn() as c:
                if not c.execute('SELECT id FROM units WHERE id=?',(data.unit_id,)).fetchone():raise HTTPException(404,'Unit not found')
                uid=c.execute("INSERT INTO users(username,password_hash,role,unit_id) VALUES(?,?,'teacher',?)",(data.username,hash_pw(data.password),data.unit_id)).lastrowid
                c.execute('INSERT INTO academic_teacher_profiles VALUES(?,?,?,?)',(uid,data.name.strip(),data.employee_no.strip(),data.qualification.strip()))
                audit(c,u,'create','teacher_profile',uid)
        except sqlite3.IntegrityError:raise HTTPException(409,'Username or employee number already exists')
        return {'user_id':uid}
    @app.patch('/api/v1/academic/teachers/{user_id}/status')
    def teacher_status(user_id:int,data:TeacherStatus,authorization:Optional[str]=Header(None)):
        u=require(authorization,writers)
        with conn() as c:
            t=c.execute("SELECT unit_id FROM users WHERE id=? AND role='teacher'",(user_id,)).fetchone()
            if not t:raise HTTPException(404,'Teacher not found')
            scope(u,t['unit_id'])
            c.execute('UPDATE users SET active=? WHERE id=?',(int(data.active),user_id))
            if not data.active:c.execute('DELETE FROM sessions WHERE user_id=?',(user_id,))
            audit(c,u,'activate' if data.active else 'deactivate','teacher_profile',user_id)
        return {'user_id':user_id,'active':data.active}
    @app.put('/api/v1/academic/teachers/{user_id}')
    def teacher(user_id:int,data:TeacherProfile,authorization:Optional[str]=Header(None)):
        u=require(authorization,writers)
        if not data.name.strip() or not data.employee_no.strip():raise HTTPException(422,'Name and employee number required')
        with conn() as c:
            t=c.execute("SELECT unit_id FROM users WHERE id=? AND role='teacher'",(user_id,)).fetchone()
            if not t:raise HTTPException(404,'Teacher not found')
            scope(u,t['unit_id'])
            try:c.execute('INSERT INTO academic_teacher_profiles VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET name=excluded.name,employee_no=excluded.employee_no,qualification=excluded.qualification',(user_id,data.name.strip(),data.employee_no.strip(),data.qualification.strip()))
            except sqlite3.IntegrityError:raise HTTPException(409,'Employee number already exists')
            audit(c,u,'upsert','teacher_profile',user_id)
        return {'user_id':user_id}
    @app.get('/api/v1/academic/subjects')
    def subjects(authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        with conn() as c:
            return [dict(r) for r in c.execute('SELECT * FROM academic_subjects'+('' if u['role']=='admin' else ' WHERE unit_id=?')+' ORDER BY id',() if u['role']=='admin' else (u['unit_id'],))]
    @app.post('/api/v1/academic/subjects')
    @app.put('/api/v1/academic/subjects/{subject_id}')
    def save(data:Subject,subject_id:Optional[int]=None,authorization:Optional[str]=Header(None)):
        u=require(authorization,writers);scope(u,data.unit_id)
        if not data.code.strip() or not data.name.strip():raise HTTPException(422,'Code and name required')
        with conn() as c:
            if not c.execute('SELECT id FROM units WHERE id=?',(data.unit_id,)).fetchone():raise HTTPException(404,'Unit not found')
            if subject_id is not None:
                old=c.execute('SELECT unit_id FROM academic_subjects WHERE id=?',(subject_id,)).fetchone()
                if not old:raise HTTPException(404,'Subject not found')
                scope(u,old['unit_id'])
                if old['unit_id']!=data.unit_id:raise HTTPException(422,'Unit cannot change')
            try:
                vals=(data.code.strip().upper(),data.name.strip(),int(data.active))
                if subject_id is None:subject_id=c.execute('INSERT INTO academic_subjects(unit_id,code,name,active) VALUES(?,?,?,?)',(data.unit_id,*vals)).lastrowid
                else:c.execute('UPDATE academic_subjects SET code=?,name=?,active=? WHERE id=?',(*vals,subject_id))
            except sqlite3.IntegrityError:raise HTTPException(409,'Subject code already exists')
            audit(c,u,'save','academic_subject',subject_id)
        return {'id':subject_id}
