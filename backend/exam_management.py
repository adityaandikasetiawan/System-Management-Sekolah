"""Relational examination scheduling and room allocations (local school time)."""
from datetime import date
from typing import Optional, Literal
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field, ConfigDict
BASE='/api/v1/exam-management/'
WRITE=['admin','admin_unit']; READ=WRITE+['teacher','student','principal']
class Period(BaseModel):
    model_config=ConfigDict(extra='forbid')
    year_id:int=Field(gt=0)
    semester:Literal[1,2]
    name:str=Field(min_length=1,max_length=120)
    kind:Literal['midterm','final','other']
    starts:date
    ends:date
class Exam(BaseModel):
    model_config=ConfigDict(extra='forbid')
    period_id:int=Field(gt=0)
    allocation_id:int=Field(gt=0)
    day:date
    start_minute:int=Field(ge=0,lt=1440)
    end_minute:int=Field(gt=0,le=1440)
class Placement(BaseModel):
    room_id:int=Field(gt=0)
    student_ids:list[int]=Field(min_length=1,max_length=500)
class State(BaseModel):
    status:Literal['draft','published','cancelled']

def register(app,conn,require,audit):
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS exam_periods(id INTEGER PRIMARY KEY,year_id INTEGER NOT NULL REFERENCES academic_years(id),semester INTEGER NOT NULL CHECK(semester IN (1,2)),name TEXT NOT NULL,kind TEXT NOT NULL,starts TEXT NOT NULL,ends TEXT NOT NULL,UNIQUE(year_id,semester,name),CHECK(starts<=ends));
        CREATE TABLE IF NOT EXISTS exam_schedules(id INTEGER PRIMARY KEY,period_id INTEGER NOT NULL REFERENCES exam_periods(id),allocation_id INTEGER NOT NULL REFERENCES academic_allocations(id),day TEXT NOT NULL,start_minute INTEGER NOT NULL,end_minute INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'draft',CHECK(start_minute>=0 AND end_minute<=1440 AND start_minute<end_minute),CHECK(status IN ('draft','published','cancelled')));
        CREATE TABLE IF NOT EXISTS exam_participants(exam_id INTEGER NOT NULL REFERENCES exam_schedules(id),student_id INTEGER NOT NULL REFERENCES students(id),room_id INTEGER NOT NULL REFERENCES academic_rooms(id),PRIMARY KEY(exam_id,student_id));
        CREATE INDEX IF NOT EXISTS exam_date_idx ON exam_schedules(day,start_minute,end_minute);''')
    def fail(code,msg):raise HTTPException(code,msg)
    def scope(u,r):
        if u['role']!='admin' and u['unit_id']!=r['unit_id']:fail(403,'Unit forbidden')
    def period(c,u,pid):
        p=c.execute('SELECT p.*,y.unit_id,y.name AS school_year FROM exam_periods p JOIN academic_years y ON y.id=p.year_id WHERE p.id=?',(pid,)).fetchone()
        if not p:fail(404,'Period missing')
        scope(u,p);return p
    q='''SELECT e.*,p.year_id,p.semester,p.name AS period_name,y.unit_id,y.name AS school_year,a.class_id,a.subject_id,k.name AS class_name,s.name AS subject FROM exam_schedules e JOIN exam_periods p ON p.id=e.period_id JOIN academic_years y ON y.id=p.year_id JOIN academic_allocations a ON a.id=e.allocation_id JOIN academic_classes k ON k.id=a.class_id JOIN academic_subjects s ON s.id=a.subject_id'''
    def exam(c,u,eid):
        e=c.execute(q+' WHERE e.id=?',(eid,)).fetchone()
        if not e:fail(404,'Exam missing')
        scope(u,e);return e
    def roster(c,e):
        return [dict(r) for r in c.execute("SELECT s.id,s.name,s.nis FROM academic_memberships m JOIN students s ON s.id=m.student_id WHERE m.class_id=? AND m.school_year=? AND s.unit_id=? AND s.status='active' ORDER BY s.id",(e['class_id'],e['school_year'],e['unit_id']))]
    def validate(c,u,d,eid=0):
        p=period(c,u,d.period_id); day=d.day.isoformat()
        if not p['starts']<=day<=p['ends'] or d.start_minute>=d.end_minute:fail(422,'Invalid exam time')
        a=c.execute('SELECT a.*,k.unit_id,k.school_year,s.unit_id AS subject_unit,s.active FROM academic_allocations a JOIN academic_classes k ON k.id=a.class_id JOIN academic_subjects s ON s.id=a.subject_id JOIN academic_curricula cu ON cu.id=a.curriculum_id WHERE a.id=? AND cu.active=1 AND cu.unit_id=k.unit_id AND cu.school_year=k.school_year',(d.allocation_id,)).fetchone()
        if not a or a['unit_id']!=p['unit_id'] or a['subject_unit']!=p['unit_id'] or a['school_year']!=p['school_year'] or a['semester']!=p['semester'] or not a['active']:fail(422,'Allocation outside period')
        if c.execute('SELECT 1 FROM exam_schedules e JOIN academic_allocations a ON a.id=e.allocation_id WHERE e.id<>? AND e.status<>\'cancelled\' AND a.class_id=? AND e.day=? AND e.start_minute<? AND e.end_minute>?',(eid,a['class_id'],day,d.end_minute,d.start_minute)).fetchone():fail(409,'Class schedule conflict')
    def validate_rooms(c,e,placements):
        members={r['id'] for r in roster(c,e)}; counts={}
        for sid,rid in placements.items():
            if sid not in members:fail(422,'Student outside current roster')
            counts[rid]=counts.get(rid,0)+1
        for rid,n in counts.items():
            r=c.execute('SELECT * FROM academic_rooms WHERE id=? AND unit_id=? AND active=1',(rid,e['unit_id'])).fetchone()
            if not r or r['capacity'] is None:fail(422,'Active room with capacity required')
            if n>r['capacity']:fail(409,'Room capacity exceeded')
            if c.execute("SELECT 1 FROM exam_participants p JOIN exam_schedules x ON x.id=p.exam_id WHERE p.room_id=? AND x.id<>? AND x.status<>'cancelled' AND x.day=? AND x.start_minute<? AND x.end_minute>?",(rid,e['id'],e['day'],e['end_minute'],e['start_minute'])).fetchone():fail(409,'Room schedule conflict')
    @app.get(BASE+'reference')
    def reference(authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            def rows(sql):return [dict(r) for r in c.execute(sql) if u['role']=='admin' or r['unit_id']==u['unit_id']]
            return {'years':rows('SELECT * FROM academic_years'),'rooms':rows('SELECT * FROM academic_rooms'),'allocations':rows('SELECT a.id,k.unit_id,k.name AS class_name,k.school_year,a.semester,s.name AS subject FROM academic_allocations a JOIN academic_classes k ON k.id=a.class_id JOIN academic_subjects s ON s.id=a.subject_id')}
    @app.get(BASE+'periods')
    def periods(authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:return [dict(r) for r in c.execute('SELECT p.*,y.unit_id FROM exam_periods p JOIN academic_years y ON y.id=p.year_id') if u['role']=='admin' or r['unit_id']==u['unit_id']]
    @app.post(BASE+'periods',status_code=201)
    def create_period(d:Period,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');y=c.execute('SELECT * FROM academic_years WHERE id=?',(d.year_id,)).fetchone()
            if not y:fail(404,'Year missing')
            scope(u,y); start,end=d.starts.isoformat(),d.ends.isoformat(); name=d.name.strip()
            sem=c.execute('SELECT * FROM academic_semester_periods WHERE year_id=? AND semester=?',(d.year_id,d.semester)).fetchone()
            if not name or not y['starts']<=start<=end<=y['ends'] or (sem and not sem['starts']<=start<=end<=sem['ends']):fail(422,'Period outside academic dates')
            if c.execute('SELECT 1 FROM exam_periods WHERE year_id=? AND semester=? AND name=?',(d.year_id,d.semester,name)).fetchone():fail(409,'Duplicate period')
            pid=c.execute('INSERT INTO exam_periods(year_id,semester,name,kind,starts,ends) VALUES(?,?,?,?,?,?)',(d.year_id,d.semester,name,d.kind,start,end)).lastrowid;audit(c,u,'create','exam_period',pid);return {'id':pid}
    @app.get(BASE+'schedules')
    def schedules(authorization:Optional[str]=Header(None)):
        u=require(authorization,READ)
        with conn() as c:
            result=[]
            for e in c.execute(q+' ORDER BY e.day,e.start_minute,e.id'):
                if u['role']!='admin' and u['unit_id']!=e['unit_id']:continue
                d=dict(e)
                if u['role'] not in WRITE:
                    if e['status']!='published':continue
                    if u['role']=='teacher' and not c.execute('SELECT 1 FROM academic_assignments WHERE allocation_id=? AND teacher_id=? AND archived=0',(e['allocation_id'],u['id'])).fetchone() and not c.execute('SELECT 1 FROM exam_proctors WHERE exam_id=? AND teacher_id=?',(e['id'],u['id'])).fetchone():continue
                    if u['role']=='student':
                        if u['student_id'] not in {r['id'] for r in roster(c,e)}:continue
                        r=c.execute('SELECT r.name FROM exam_participants p JOIN academic_rooms r ON r.id=p.room_id WHERE p.exam_id=? AND p.student_id=?',(e['id'],u['student_id'])).fetchone()
                        if not r:continue
                        d['room']=r['name']
                result.append(d)
            return result
    @app.post(BASE+'schedules',status_code=201)
    def create(d:Exam,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');validate(c,u,d);eid=c.execute('INSERT INTO exam_schedules(period_id,allocation_id,day,start_minute,end_minute) VALUES(?,?,?,?,?)',(d.period_id,d.allocation_id,d.day.isoformat(),d.start_minute,d.end_minute)).lastrowid;audit(c,u,'create','exam_schedule',eid);return {'id':eid}
    @app.put(BASE+'schedules/{eid}')
    def edit(eid:int,d:Exam,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');e=exam(c,u,eid)
            if e['status']!='draft' or c.execute('SELECT 1 FROM exam_participants WHERE exam_id=?',(eid,)).fetchone():fail(409,'Only unallocated draft may be edited')
            if d.period_id!=e['period_id']:fail(409,'Period immutable')
            validate(c,u,d,eid);c.execute('UPDATE exam_schedules SET period_id=?,allocation_id=?,day=?,start_minute=?,end_minute=? WHERE id=?',(d.period_id,d.allocation_id,d.day.isoformat(),d.start_minute,d.end_minute,eid));audit(c,u,'update','exam_schedule',eid);return {'id':eid}
    @app.get(BASE+'schedules/{eid}/roster')
    def get_roster(eid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            e=exam(c,u,eid);placements={r['student_id']:r['room_id'] for r in c.execute('SELECT * FROM exam_participants WHERE exam_id=?',(eid,))};return [{**r,'room_id':placements.get(r['id'])} for r in roster(c,e)]
    @app.put(BASE+'schedules/{eid}/rooms')
    def allocate(eid:int,d:Placement,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');e=exam(c,u,eid)
            if e['status']!='draft':fail(409,'Draft required')
            if len(set(d.student_ids))!=len(d.student_ids):fail(422,'Duplicate student')
            p={r['student_id']:r['room_id'] for r in c.execute('SELECT * FROM exam_participants WHERE exam_id=?',(eid,))};p.update({sid:d.room_id for sid in d.student_ids});validate_rooms(c,e,p)
            c.executemany('INSERT INTO exam_participants(exam_id,student_id,room_id) VALUES(?,?,?) ON CONFLICT(exam_id,student_id) DO UPDATE SET room_id=excluded.room_id',[(eid,sid,d.room_id) for sid in d.student_ids]);audit(c,u,'allocate','exam_schedule',eid);return {'id':eid}
    @app.delete(BASE+'schedules/{eid}/rooms/{sid}')
    def remove(eid:int,sid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');e=exam(c,u,eid)
            if e['status']!='draft':fail(409,'Draft required')
            c.execute('DELETE FROM exam_participants WHERE exam_id=? AND student_id=?',(eid,sid));audit(c,u,'unallocate','exam_schedule',eid);return {'id':eid}
    @app.patch(BASE+'schedules/{eid}/status')
    def status(eid:int,d:State,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');e=exam(c,u,eid)
            if e['status']=='cancelled' or (e['status']=='published' and d.status=='draft'):fail(409,'Invalid state transition')
            if d.status=='cancelled' and c.execute('SELECT 1 FROM exam_attendance_events WHERE exam_id=?',(eid,)).fetchone():fail(409,'Exam has attendance records')
            if d.status=='published':
                validate(c,u,Exam(**{k:e[k] for k in ['period_id','allocation_id','day','start_minute','end_minute']}),eid)
                p={r['student_id']:r['room_id'] for r in c.execute('SELECT * FROM exam_participants WHERE exam_id=?',(eid,))};validate_rooms(c,e,p)
                if not p or set(p)!={r['id'] for r in roster(c,e)}:fail(409,'Allocate all current students first')
            c.execute('UPDATE exam_schedules SET status=? WHERE id=?',(d.status,eid));audit(c,u,d.status,'exam_schedule',eid);return {'id':eid}
    from exam_operations import register as register_operations
    register_operations(app,conn,require,audit,exam,roster)
