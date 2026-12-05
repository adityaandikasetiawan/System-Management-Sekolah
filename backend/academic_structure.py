"""Academic structure and effective placement history (MST-002–004)."""
import sqlite3
from datetime import datetime, timezone
from typing import Optional, Literal
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field

class Transfer(BaseModel):
    unit_id: int = Field(gt=0)
    reason: str = Field(min_length=3,max_length=500)

class Curriculum(BaseModel):
    unit_id: int = Field(gt=0)
    code: str = Field(min_length=1,max_length=30)
    name: str = Field(min_length=1,max_length=150)
    school_year: str = Field(pattern=r'^\d{4}/\d{4}$')
    active: bool = True
    max_periods_per_week: int = Field(default=60,ge=1,le=100)

class Allocation(BaseModel):
    curriculum_id: int = Field(gt=0)
    subject_id: int = Field(gt=0)
    class_id: int = Field(gt=0)
    semester: Literal[1,2]
    category: Literal['required','elective','local']
    periods_per_week: int = Field(ge=1,le=100)


def register(app,conn,require,audit):
    readers=['admin','admin_unit','principal','tu','teacher']
    writers=['admin','admin_unit']
    with conn() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS academic_teacher_placements(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),unit_id INTEGER NOT NULL REFERENCES units(id),started_at TEXT NOT NULL,ended_at TEXT,reason TEXT NOT NULL,actor_id INTEGER REFERENCES users(id));
        CREATE UNIQUE INDEX IF NOT EXISTS placement_current ON academic_teacher_placements(user_id) WHERE ended_at IS NULL;
        CREATE TABLE IF NOT EXISTS academic_curricula(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),code TEXT NOT NULL,name TEXT NOT NULL,school_year TEXT NOT NULL,active INTEGER NOT NULL CHECK(active IN (0,1)),max_periods_per_week INTEGER NOT NULL DEFAULT 60 CHECK(max_periods_per_week BETWEEN 1 AND 100),UNIQUE(unit_id,code,school_year));
        CREATE TABLE IF NOT EXISTS academic_allocations(id INTEGER PRIMARY KEY,curriculum_id INTEGER NOT NULL REFERENCES academic_curricula(id),subject_id INTEGER NOT NULL REFERENCES academic_subjects(id),class_id INTEGER NOT NULL REFERENCES academic_classes(id),semester INTEGER NOT NULL CHECK(semester IN (1,2)),category TEXT NOT NULL CHECK(category IN ('required','elective','local')),periods_per_week INTEGER NOT NULL CHECK(periods_per_week BETWEEN 1 AND 100),UNIQUE(curriculum_id,subject_id,class_id,semester));
        CREATE TRIGGER IF NOT EXISTS academic_teacher_initial_placement AFTER INSERT ON users WHEN NEW.role='teacher' AND EXISTS(SELECT 1 FROM units WHERE id=NEW.unit_id) BEGIN
          INSERT INTO academic_teacher_placements(user_id,unit_id,started_at,reason) VALUES(NEW.id,NEW.unit_id,strftime('%Y-%m-%dT%H:%M:%fZ','now'),'Initial placement');
        END;
        ''')
        c.execute("INSERT INTO academic_teacher_placements(user_id,unit_id,started_at,reason) SELECT u.id,u.unit_id,strftime('%Y-%m-%dT%H:%M:%fZ','now'),'Legacy baseline: actual start unknown' FROM users u JOIN units n ON n.id=u.unit_id WHERE u.role='teacher' AND NOT EXISTS(SELECT 1 FROM academic_teacher_placements p WHERE p.user_id=u.id)")
    def scope(u,unit):
        if u['role']!='admin' and u['unit_id']!=unit: raise HTTPException(403,'Unit forbidden')
    def lookup(c,table,id):
        r=c.execute(f'SELECT * FROM {table} WHERE id=?',(id,)).fetchone()
        if not r: raise HTTPException(404,'Record not found')
        return r
    @app.get('/api/v1/academic/teachers/{user_id}/placements')
    def placements(user_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        with conn() as c:
            t=lookup(c,'users',user_id)
            if t['role']!='teacher' or (u['role']=='teacher' and u['id']!=user_id): raise HTTPException(404,'Teacher not found')
            # Former units may see only their own historical rows.
            sql='SELECT p.*,n.name AS unit_name FROM academic_teacher_placements p JOIN units n ON n.id=p.unit_id WHERE p.user_id=?'
            args=[user_id]
            if u['role']!='admin': sql+=' AND p.unit_id=?';args.append(u['unit_id'])
            rows=[dict(r) for r in c.execute(sql+' ORDER BY p.id DESC',args)]
            if not rows and u['role']!='admin' and t['unit_id']!=u['unit_id']: raise HTTPException(404,'Teacher not found')
            return rows
    @app.post('/api/v1/academic/teachers/{user_id}/transfer')
    def transfer(user_id:int,data:Transfer,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin'])
        if len(data.reason.strip())<3: raise HTTPException(422,'Reason required')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            t=lookup(c,'users',user_id);lookup(c,'units',data.unit_id)
            if t['role']!='teacher': raise HTTPException(404,'Teacher not found')
            if t['unit_id']==data.unit_id: raise HTTPException(409,'Already in target unit')
            if not c.execute('SELECT 1 FROM units WHERE id=?',(t['unit_id'],)).fetchone(): raise HTTPException(409,'Current unit missing; repair master data before transfer')
            stamp=datetime.now(timezone.utc).isoformat()
            if not c.execute('SELECT 1 FROM academic_teacher_placements WHERE user_id=? AND ended_at IS NULL',(user_id,)).fetchone():
                c.execute('INSERT INTO academic_teacher_placements(user_id,unit_id,started_at,reason) VALUES(?,?,?,?)',(user_id,t['unit_id'],stamp,'Legacy baseline: actual start unknown'))
            c.execute('UPDATE academic_teacher_placements SET ended_at=? WHERE user_id=? AND ended_at IS NULL',(stamp,user_id))
            c.execute('INSERT INTO academic_teacher_placements(user_id,unit_id,started_at,reason,actor_id) VALUES(?,?,?,?,?)',(user_id,data.unit_id,stamp,data.reason.strip(),u['id']))
            c.execute('UPDATE users SET unit_id=? WHERE id=?',(data.unit_id,user_id))
            c.execute('DELETE FROM sessions WHERE user_id=?',(user_id,))
            c.execute('DELETE FROM teacher_classes WHERE user_id=?',(user_id,))
            audit(c,u,'transfer','teacher_placement',user_id)
        return {'user_id':user_id,'unit_id':data.unit_id,'effective_at':stamp}
    @app.get('/api/v1/academic/curricula')
    def curricula(authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        with conn() as c:
            return [dict(r) for r in c.execute('SELECT * FROM academic_curricula'+('' if u['role']=='admin' else ' WHERE unit_id=?')+' ORDER BY id',() if u['role']=='admin' else (u['unit_id'],))]
    def save_curriculum(data:Curriculum,curriculum_id,authorization):
        u=require(authorization,writers);scope(u,data.unit_id)
        if not data.code.strip() or not data.name.strip(): raise HTTPException(422,'Code and name required')
        a,b=map(int,data.school_year.split('/'))
        if b!=a+1: raise HTTPException(422,'Invalid school year')
        try:
            with conn() as c:
                c.execute('BEGIN IMMEDIATE');lookup(c,'units',data.unit_id)
                vals=(data.code.strip().upper(),data.name.strip(),data.school_year,int(data.active),data.max_periods_per_week)
                if curriculum_id is None:
                    curriculum_id=c.execute('INSERT INTO academic_curricula(unit_id,code,name,school_year,active,max_periods_per_week) VALUES(?,?,?,?,?,?)',(data.unit_id,*vals)).lastrowid
                else:
                    old=lookup(c,'academic_curricula',curriculum_id);scope(u,old['unit_id'])
                    if old['unit_id']!=data.unit_id or old['school_year']!=data.school_year: raise HTTPException(422,'Unit and year immutable')
                    if c.execute('SELECT 1 FROM academic_allocations WHERE curriculum_id=? GROUP BY class_id,semester HAVING SUM(periods_per_week)>?',(curriculum_id,data.max_periods_per_week)).fetchone(): raise HTTPException(422,'Limit below existing class allocation')
                    c.execute('UPDATE academic_curricula SET code=?,name=?,school_year=?,active=?,max_periods_per_week=? WHERE id=?',(*vals,curriculum_id))
                audit(c,u,'save','academic_curriculum',curriculum_id)
        except sqlite3.IntegrityError: raise HTTPException(409,'Duplicate curriculum')
        return {'id':curriculum_id}
    @app.post('/api/v1/academic/curricula',status_code=201)
    def create_curriculum(data:Curriculum,authorization:Optional[str]=Header(None)):
        return save_curriculum(data,None,authorization)
    @app.put('/api/v1/academic/curricula/{curriculum_id}')
    def update_curriculum(curriculum_id:int,data:Curriculum,authorization:Optional[str]=Header(None)):
        return save_curriculum(data,curriculum_id,authorization)
    @app.get('/api/v1/academic/allocations')
    def allocations(authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        sql='SELECT a.*,c.unit_id,c.school_year,c.code AS curriculum_code,s.code AS subject_code,k.name AS class_name FROM academic_allocations a JOIN academic_curricula c ON c.id=a.curriculum_id JOIN academic_subjects s ON s.id=a.subject_id JOIN academic_classes k ON k.id=a.class_id'
        with conn() as c:
            return [dict(r) for r in c.execute(sql+('' if u['role']=='admin' else ' WHERE c.unit_id=?')+' ORDER BY a.id',() if u['role']=='admin' else (u['unit_id'],))]
    def save_allocation(data:Allocation,allocation_id,authorization):
        u=require(authorization,writers)
        try:
            with conn() as c:
                c.execute('BEGIN IMMEDIATE')
                cur=lookup(c,'academic_curricula',data.curriculum_id);scope(u,cur['unit_id'])
                sub=lookup(c,'academic_subjects',data.subject_id);cls=lookup(c,'academic_classes',data.class_id)
                if sub['unit_id']!=cur['unit_id'] or cls['unit_id']!=cur['unit_id'] or cls['school_year']!=cur['school_year']: raise HTTPException(422,'Unit or school year mismatch')
                if not cur['active'] or not sub['active']: raise HTTPException(422,'Inactive curriculum or subject')
                if allocation_id is not None:
                    old=lookup(c,'academic_allocations',allocation_id);scope(u,lookup(c,'academic_curricula',old['curriculum_id'])['unit_id'])
                    if (old['curriculum_id'],old['subject_id'],old['class_id'],old['semester'])!=(data.curriculum_id,data.subject_id,data.class_id,data.semester): raise HTTPException(422,'Allocation identity immutable')
                if c.execute('SELECT 1 FROM academic_allocations WHERE curriculum_id=? AND subject_id=? AND class_id=? AND semester=? AND id!=?',(data.curriculum_id,data.subject_id,data.class_id,data.semester,allocation_id or 0)).fetchone(): raise HTTPException(409,'Duplicate allocation')
                if c.execute('SELECT 1 FROM academic_allocations WHERE class_id=? AND semester=? AND curriculum_id!=?',(data.class_id,data.semester,data.curriculum_id)).fetchone(): raise HTTPException(409,'Class semester already uses another curriculum')
                total=c.execute('SELECT COALESCE(SUM(periods_per_week),0) FROM academic_allocations WHERE curriculum_id=? AND class_id=? AND semester=? AND id!=?',(data.curriculum_id,data.class_id,data.semester,allocation_id or 0)).fetchone()[0]
                if total+data.periods_per_week>cur['max_periods_per_week']: raise HTTPException(422,'Class exceeds configured periods per week')
                if allocation_id is None:
                    allocation_id=c.execute('INSERT INTO academic_allocations(curriculum_id,subject_id,class_id,semester,category,periods_per_week) VALUES(?,?,?,?,?,?)',(data.curriculum_id,data.subject_id,data.class_id,data.semester,data.category,data.periods_per_week)).lastrowid
                else:
                    if c.execute('SELECT 1 FROM academic_assignments x JOIN academic_slots s ON s.assignment_id=x.id WHERE x.allocation_id=? GROUP BY x.id HAVING SUM(s.periods)>?',(allocation_id,data.periods_per_week)).fetchone():raise HTTPException(409,'Allocation below scheduled periods')
                    assigned=c.execute('SELECT x.teacher_id,l.max_periods FROM academic_assignments x JOIN academic_teacher_limits l ON l.teacher_id=x.teacher_id WHERE x.allocation_id=? AND x.archived=0',(allocation_id,)).fetchone()
                    if assigned:
                        load=c.execute('SELECT COALESCE(SUM(a.periods_per_week),0) FROM academic_assignments x JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_curricula c ON c.id=a.curriculum_id WHERE x.teacher_id=? AND x.archived=0 AND a.id<>? AND c.school_year=? AND a.semester=?',(assigned['teacher_id'],allocation_id,cur['school_year'],data.semester)).fetchone()[0]
                        if load+data.periods_per_week>assigned['max_periods']:raise HTTPException(409,'Teacher workload limit exceeded')
                    c.execute('UPDATE academic_allocations SET category=?,periods_per_week=? WHERE id=?',(data.category,data.periods_per_week,allocation_id))
                audit(c,u,'save','academic_allocation',allocation_id)
        except sqlite3.IntegrityError: raise HTTPException(409,'Duplicate allocation')
        return {'id':allocation_id}
    @app.post('/api/v1/academic/allocations',status_code=201)
    def create_allocation(data:Allocation,authorization:Optional[str]=Header(None)):
        return save_allocation(data,None,authorization)
    @app.put('/api/v1/academic/allocations/{allocation_id}')
    def update_allocation(allocation_id:int,data:Allocation,authorization:Optional[str]=Header(None)):
        return save_allocation(data,allocation_id,authorization)
    @app.delete('/api/v1/academic/allocations/{allocation_id}')
    def remove_allocation(allocation_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,writers)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');old=lookup(c,'academic_allocations',allocation_id);scope(u,lookup(c,'academic_curricula',old['curriculum_id'])['unit_id'])
            if c.execute('SELECT 1 FROM academic_assignments WHERE allocation_id=?',(allocation_id,)).fetchone():raise HTTPException(409,'Allocation has teaching assignment')
            c.execute('DELETE FROM academic_allocations WHERE id=?',(allocation_id,));audit(c,u,'delete','academic_allocation',allocation_id)
        return {'ok':True}
