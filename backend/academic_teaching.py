"""Scoped teaching assignments, weekly timetable and linked grades."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
def school_today():
    return datetime.now(ZoneInfo("Asia/Jakarta")).date()
from typing import Optional, Literal
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field

class SemesterPeriod(BaseModel):
    starts:date
    ends:date

class Assignment(BaseModel):
    allocation_id:int=Field(gt=0)
    teacher_id:int=Field(gt=0)
class AssignmentChange(BaseModel):
    effective_date:Optional[date]=None
    teacher_id:Optional[int]=Field(default=None,gt=0)
    reason:str=Field(min_length=3,max_length=500)
class WorkloadLimit(BaseModel):
    max_periods:int=Field(ge=1,le=100)
class Room(BaseModel):
    unit_id:int=Field(gt=0)
    name:str=Field(min_length=1,max_length=80)
    capacity:Optional[int]=Field(default=None,ge=1,le=10000)
class RoomEdit(BaseModel):
    name:str=Field(min_length=1,max_length=80)
    capacity:Optional[int]=Field(default=None,ge=1,le=10000)
    active:bool=True
class SlotMove(BaseModel):
    day:int=Field(ge=1,le=7)
    start_minute:int=Field(ge=0,lt=1440)
class Slot(BaseModel):
    assignment_id:int=Field(gt=0)
    day:int=Field(ge=1,le=7)
    start_minute:int=Field(ge=0,lt=1440)
    end_minute:int=Field(gt=0,le=1440)
    room:Optional[str]=Field(default=None,min_length=1,max_length=80)
    room_id:Optional[int]=Field(default=None,gt=0)
    periods:int=Field(ge=1,le=100)
class Membership(BaseModel):
    student_id:int=Field(gt=0)
    class_id:int=Field(gt=0)
    effective_date:Optional[date]=None
class SessionAttendance(BaseModel):
    slot_id:int=Field(gt=0)
    date:date
    records:dict[int,Literal['present','sick','excused','absent','late']]=Field(min_length=1,max_length=200)
class SessionChange(BaseModel):
    original_date:date
    new_date:Optional[date]=None
    start_minute:Optional[int]=Field(default=None,ge=0,lt=1440)
    room_id:Optional[int]=Field(default=None,gt=0)
    reason:str=Field(min_length=3,max_length=500)
class ClassMove(BaseModel):
    class_id:int=Field(gt=0)
    reason:str=Field(min_length=3,max_length=500)
class LinkedGrade(BaseModel):
    assignment_id:int=Field(gt=0)
    student_id:int=Field(gt=0)
    kind:str=Field(min_length=1,max_length=80)
    score:float=Field(ge=0,le=100)

def register(app,conn,require,audit):
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS academic_assignments(id INTEGER PRIMARY KEY,allocation_id INTEGER NOT NULL UNIQUE REFERENCES academic_allocations(id),teacher_id INTEGER NOT NULL REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS academic_slots(id INTEGER PRIMARY KEY,assignment_id INTEGER NOT NULL REFERENCES academic_assignments(id),day INTEGER NOT NULL CHECK(day BETWEEN 1 AND 7),start_minute INTEGER NOT NULL,end_minute INTEGER NOT NULL,room TEXT NOT NULL,periods INTEGER NOT NULL CHECK(periods>0),CHECK(start_minute>=0 AND end_minute<=1440 AND start_minute<end_minute));
        CREATE TABLE IF NOT EXISTS academic_grade_links(grade_id INTEGER PRIMARY KEY REFERENCES grades(id),assignment_id INTEGER NOT NULL REFERENCES academic_assignments(id));''')
        if 'archived' not in {r['name'] for r in c.execute('PRAGMA table_info(academic_assignments)')}:
            c.execute('ALTER TABLE academic_assignments ADD COLUMN archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1))')
        c.executescript("""CREATE TABLE IF NOT EXISTS academic_assignment_history(id INTEGER PRIMARY KEY,assignment_id INTEGER NOT NULL REFERENCES academic_assignments(id),teacher_id INTEGER NOT NULL REFERENCES users(id),action TEXT NOT NULL,reason TEXT NOT NULL,actor_id INTEGER,at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS academic_memberships(id INTEGER PRIMARY KEY,student_id INTEGER NOT NULL REFERENCES students(id),class_id INTEGER NOT NULL REFERENCES academic_classes(id),school_year TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,UNIQUE(student_id,school_year));
        CREATE TABLE IF NOT EXISTS academic_session_attendance(id INTEGER PRIMARY KEY,slot_id INTEGER NOT NULL REFERENCES academic_slots(id),student_id INTEGER NOT NULL REFERENCES students(id),date TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('present','sick','excused','absent','late')),teacher_id INTEGER NOT NULL REFERENCES users(id),UNIQUE(slot_id,student_id,date));
        CREATE TABLE IF NOT EXISTS academic_rooms(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),name TEXT NOT NULL,UNIQUE(unit_id,name));
        CREATE TABLE IF NOT EXISTS academic_teacher_limits(teacher_id INTEGER PRIMARY KEY REFERENCES users(id),max_periods INTEGER NOT NULL CHECK(max_periods BETWEEN 1 AND 100));
        CREATE TRIGGER IF NOT EXISTS academic_teacher_lifecycle AFTER UPDATE OF active,unit_id,role ON users WHEN OLD.role='teacher' AND (NEW.active=0 OR NEW.unit_id<>OLD.unit_id OR NEW.role<>'teacher') BEGIN
          INSERT INTO academic_assignment_history(assignment_id,teacher_id,action,reason) SELECT id,teacher_id,'archive','Teacher lifecycle change' FROM academic_assignments WHERE teacher_id=NEW.id AND archived=0;
          UPDATE academic_assignments SET archived=1 WHERE teacher_id=NEW.id AND archived=0;
          DELETE FROM teacher_classes WHERE user_id=NEW.id;
        END;
        """)
    prefix='/api/v1/academic/' 
    query='''SELECT x.id,x.teacher_id,x.archived,x.allocation_id,a.class_id,a.subject_id,a.semester,a.periods_per_week,c.unit_id,c.school_year,c.active AS curriculum_active,s.active AS subject_active,s.name AS subject,k.name AS class_name,t.active AS teacher_active,t.unit_id AS teacher_unit,t.role AS teacher_role FROM academic_assignments x JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_curricula c ON c.id=a.curriculum_id JOIN academic_subjects s ON s.id=a.subject_id JOIN academic_classes k ON k.id=a.class_id JOIN users t ON t.id=x.teacher_id'''
    with conn() as c:
        c.execute('INSERT OR IGNORE INTO academic_rooms(unit_id,name) SELECT DISTINCT cu.unit_id,s.room FROM academic_slots s JOIN academic_assignments x ON x.id=s.assignment_id JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_curricula cu ON cu.id=a.curriculum_id')
    with conn() as c:
        cols={r['name'] for r in c.execute('PRAGMA table_info(academic_rooms)')}
        if 'capacity' not in cols:c.execute('ALTER TABLE academic_rooms ADD COLUMN capacity INTEGER CHECK(capacity>0)')
        if 'active' not in cols:c.execute('ALTER TABLE academic_rooms ADD COLUMN active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))')
        if 'room_id' not in {r['name'] for r in c.execute('PRAGMA table_info(academic_slots)')}:
            c.execute('ALTER TABLE academic_slots ADD COLUMN room_id INTEGER REFERENCES academic_rooms(id)')
        c.execute("""UPDATE academic_slots SET room_id=(SELECT r.id FROM academic_rooms r JOIN academic_assignments x ON x.id=academic_slots.assignment_id JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_curricula cu ON cu.id=a.curriculum_id WHERE r.unit_id=cu.unit_id AND r.name=academic_slots.room) WHERE room_id IS NULL""")
        c.executescript("""CREATE TRIGGER IF NOT EXISTS academic_slot_room_required BEFORE INSERT ON academic_slots WHEN NEW.room_id IS NULL BEGIN SELECT RAISE(ABORT,'Room ID required'); END;""")
    with conn() as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS academic_independent_class_grants(user_id INTEGER NOT NULL REFERENCES users(id),unit_id INTEGER NOT NULL,class_name TEXT NOT NULL,PRIMARY KEY(user_id,unit_id,class_name));
        CREATE TABLE IF NOT EXISTS academic_pending_replacements(assignment_id INTEGER PRIMARY KEY REFERENCES academic_assignments(id),teacher_id INTEGER NOT NULL REFERENCES users(id),effective_date TEXT NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS academic_grant_migration(id INTEGER PRIMARY KEY CHECK(id=1));""")
        if not c.execute('SELECT 1 FROM academic_grant_migration').fetchone():
            c.execute("INSERT OR IGNORE INTO academic_independent_class_grants SELECT tc.* FROM teacher_classes tc WHERE NOT EXISTS (SELECT 1 FROM academic_assignments x JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_classes k ON k.id=a.class_id WHERE x.teacher_id=tc.user_id AND x.archived=0 AND k.unit_id=tc.unit_id AND k.name=tc.class_name)")
            c.execute('INSERT INTO academic_grant_migration VALUES(1)')
        c.executescript("""CREATE TRIGGER IF NOT EXISTS academic_independent_lifecycle AFTER UPDATE OF active,unit_id,role ON users WHEN OLD.role='teacher' AND (NEW.active=0 OR NEW.unit_id<>OLD.unit_id OR NEW.role<>'teacher') BEGIN
            DELETE FROM academic_independent_class_grants WHERE user_id=NEW.id;
        END;""")
        if 'effective_date' not in {r['name'] for r in c.execute('PRAGMA table_info(academic_assignment_history)')}:
            c.execute('ALTER TABLE academic_assignment_history ADD COLUMN effective_date TEXT')
    with conn() as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS academic_session_changes(slot_id INTEGER NOT NULL REFERENCES academic_slots(id),original_date TEXT NOT NULL,new_date TEXT,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),PRIMARY KEY(slot_id,original_date),UNIQUE(slot_id,new_date));
        CREATE TABLE IF NOT EXISTS academic_membership_history(id INTEGER PRIMARY KEY,student_id INTEGER NOT NULL REFERENCES students(id),class_id INTEGER NOT NULL REFERENCES academic_classes(id),school_year TEXT NOT NULL,action TEXT NOT NULL,at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,reason TEXT NOT NULL DEFAULT '');
        CREATE TRIGGER IF NOT EXISTS membership_insert_history AFTER INSERT ON academic_memberships BEGIN INSERT INTO academic_membership_history(student_id,class_id,school_year,action) VALUES(NEW.student_id,NEW.class_id,NEW.school_year,'enroll'); END;
        CREATE TRIGGER IF NOT EXISTS membership_update_history AFTER UPDATE OF class_id ON academic_memberships WHEN OLD.class_id<>NEW.class_id BEGIN INSERT INTO academic_membership_history(student_id,class_id,school_year,action) VALUES(OLD.student_id,OLD.class_id,OLD.school_year,'leave'); INSERT INTO academic_membership_history(student_id,class_id,school_year,action) VALUES(NEW.student_id,NEW.class_id,NEW.school_year,'move'); END;""")
        c.execute("INSERT INTO academic_membership_history(student_id,class_id,school_year,action) SELECT m.student_id,m.class_id,m.school_year,'baseline' FROM academic_memberships m WHERE NOT EXISTS(SELECT 1 FROM academic_membership_history h WHERE h.student_id=m.student_id AND h.school_year=m.school_year)")
        if 'effective_date' not in {r['name'] for r in c.execute('PRAGMA table_info(academic_membership_history)')}:
            c.execute('ALTER TABLE academic_membership_history ADD COLUMN effective_date TEXT')
        columns={r['name'] for r in c.execute('PRAGMA table_info(academic_session_changes)')}
        if 'start_minute' not in columns:c.execute('ALTER TABLE academic_session_changes ADD COLUMN start_minute INTEGER')
        if 'room_id' not in columns:c.execute('ALTER TABLE academic_session_changes ADD COLUMN room_id INTEGER REFERENCES academic_rooms(id)')
    def scope(u,r):
        if u['role']!='admin' and u['unit_id']!=r['unit_id']:raise HTTPException(403,'Unit forbidden')
        if u['role']=='teacher' and u['id']!=r['teacher_id']:raise HTTPException(403,'Assignment forbidden')
    def get(c,id,u):
        r=c.execute(query+' WHERE x.id=?',(id,)).fetchone()
        if not r:raise HTTPException(404,'Assignment missing')
        scope(u,r);return r
    def active(r):
        if r['archived'] or not (r['curriculum_active'] and r['subject_active'] and r['teacher_active'] and r['teacher_unit']==r['unit_id'] and r['teacher_role']=='teacher'):raise HTTPException(409,'Inactive or mismatched master data')
    def rows(c,u):
        sql=query;args=[];conditions=[]
        if u['role']!='admin':conditions.append('c.unit_id=?');args.append(u['unit_id'])
        if u['role']=='teacher':conditions.append('x.teacher_id=?');args.append(u['id'])
        return [dict(r) for r in c.execute(sql+(' WHERE '+' AND '.join(conditions) if conditions else '')+' ORDER BY x.id',args)]
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS academic_semester_periods(year_id INTEGER NOT NULL REFERENCES academic_years(id),semester INTEGER NOT NULL CHECK(semester IN (1,2)),starts TEXT NOT NULL,ends TEXT NOT NULL,CHECK(starts<=ends),PRIMARY KEY(year_id,semester))""")
    def period_contains(c,a,day):
        d=day.isoformat()
        year=c.execute('SELECT * FROM academic_years WHERE unit_id=? AND name=?',(a['unit_id'],a['school_year'])).fetchone()
        if not year:return True # legacy undated records remain compatible
        if not year['starts']<=d<=year['ends']:return False
        periods=c.execute('SELECT * FROM academic_semester_periods WHERE year_id=?',(year['id'],)).fetchall()
        if not periods:return True # explicit legacy compatibility until configured
        return any(p['semester']==a['semester'] and p['starts']<=d<=p['ends'] for p in periods)
    @app.get(prefix+'semester-periods/{year_id}')
    def semester_periods(year_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','teacher'])
        with conn() as c:
            y=c.execute('SELECT * FROM academic_years WHERE id=?',(year_id,)).fetchone()
            if not y:raise HTTPException(404,'Year missing')
            if u['role']!='admin' and u['unit_id']!=y['unit_id']:raise HTTPException(403,'Unit forbidden')
            return [dict(r) for r in c.execute('SELECT * FROM academic_semester_periods WHERE year_id=? ORDER BY semester',(year_id,))]
    @app.put(prefix+'semester-periods/{year_id}/{semester}')
    def set_semester_period(year_id:int,semester:int,data:SemesterPeriod,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        if semester not in (1,2):raise HTTPException(422,'Invalid semester')
        start,end=data.starts.isoformat(),data.ends.isoformat()
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            y=c.execute('SELECT * FROM academic_years WHERE id=?',(year_id,)).fetchone()
            if not y:raise HTTPException(404,'Year missing')
            if u['role']!='admin' and u['unit_id']!=y['unit_id']:raise HTTPException(403,'Unit forbidden')
            if not y['starts']<=start<=end<=y['ends']:raise HTTPException(422,'Semester outside academic year')
            other=c.execute('SELECT * FROM academic_semester_periods WHERE year_id=? AND semester<>?',(year_id,semester)).fetchone()
            if other and ((semester==1 and end>=other['starts']) or (semester==2 and start<=other['ends'])):raise HTTPException(409,'Semesters overlap or out of order')
            # Refuse to invalidate recorded attendance or session exceptions.
            for row in c.execute("""SELECT sa.date FROM academic_session_attendance sa JOIN academic_slots sl ON sl.id=sa.slot_id JOIN academic_assignments x ON x.id=sl.assignment_id JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_curricula cu ON cu.id=a.curriculum_id WHERE cu.unit_id=? AND cu.school_year=? AND a.semester=? UNION ALL SELECT sc.original_date FROM academic_session_changes sc JOIN academic_slots sl ON sl.id=sc.slot_id JOIN academic_assignments x ON x.id=sl.assignment_id JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_curricula cu ON cu.id=a.curriculum_id WHERE cu.unit_id=? AND cu.school_year=? AND a.semester=? UNION ALL SELECT sc.new_date FROM academic_session_changes sc JOIN academic_slots sl ON sl.id=sc.slot_id JOIN academic_assignments x ON x.id=sl.assignment_id JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_curricula cu ON cu.id=a.curriculum_id WHERE cu.unit_id=? AND cu.school_year=? AND a.semester=? AND sc.new_date IS NOT NULL""",(y['unit_id'],y['name'],semester)*3):
                if not start<=row[0]<=end:raise HTTPException(409,'Existing session history outside proposed period')
            c.execute('INSERT INTO academic_semester_periods VALUES(?,?,?,?) ON CONFLICT(year_id,semester) DO UPDATE SET starts=excluded.starts,ends=excluded.ends',(year_id,semester,start,end))
            audit(c,u,'update','academic_semester_period',year_id)
        return {'year_id':year_id,'semester':semester,'starts':start,'ends':end}
    def check_limit(c,teacher_id,year,semester,periods,exclude=0):
        limit=c.execute('SELECT max_periods FROM academic_teacher_limits WHERE teacher_id=?',(teacher_id,)).fetchone()
        if not limit:return
        total=sum(r['periods_per_week'] for r in c.execute(query+' WHERE x.teacher_id=? AND x.archived=0 AND x.id<>? AND c.school_year=? AND a.semester=?',(teacher_id,exclude,year,semester)))
        if total+periods>limit[0]:raise HTTPException(409,'Teacher workload limit exceeded')
    def overlaps(a,other,candidate,existing):
        if candidate['start_minute']>=existing['end_minute'] or candidate['end_minute']<=existing['start_minute']:return None
        if a['teacher_id']==other['teacher_id']:return 'Teacher conflict'
        if a['class_id']==other['class_id']:return 'Class conflict'
        if a['unit_id']==other['unit_id'] and candidate['room_id']==existing['room_id']:return 'Room conflict'
        return None
    def occurrence(c,slot,day):
        d=day.isoformat();z=c.execute('SELECT * FROM academic_session_changes WHERE slot_id=? AND new_date=?',(slot['id'],d)).fetchone()
        if z:
            start=z['start_minute'] if z['start_minute'] is not None else slot['start_minute'];room=z['room_id'] or slot['room_id']
            return {**dict(slot),'start_minute':start,'end_minute':start+slot['end_minute']-slot['start_minute'],'room_id':room,'date':d,'rescheduled':True,'original_date':z['original_date']}
        if slot['day']!=day.isoweekday() or c.execute('SELECT 1 FROM academic_session_changes WHERE slot_id=? AND original_date=?',(slot['id'],d)).fetchone():return None
        return {**dict(slot),'date':d,'rescheduled':False,'original_date':d}
    def check_dated(c,a,candidate,day,exclude=0):
        for other in c.execute(query+' WHERE x.archived=0'):
            if other['school_year']!=a['school_year'] or other['semester']!=a['semester']:continue
            for slot in c.execute('SELECT * FROM academic_slots WHERE assignment_id=? AND id<>?',(other['id'],exclude)):
                found=occurrence(c,slot,day)
                if found:
                    conflict=overlaps(a,other,candidate,found)
                    if conflict:raise HTTPException(409,conflict)
    def check_conflict(c,a,data,exclude=0):
        data=dict(data)
        for other in c.execute(query+' WHERE x.archived=0'):
            if other['school_year']!=a['school_year'] or other['semester']!=a['semester']:continue
            for s in c.execute('SELECT * FROM academic_slots WHERE assignment_id=? AND day=? AND start_minute<? AND end_minute>? AND id<>?',(other['id'],data['day'],data['end_minute'],data['start_minute'],exclude)):
                if other['teacher_id']==a['teacher_id']:raise HTTPException(409,'Teacher conflict')
                if other['class_id']==a['class_id']:raise HTTPException(409,'Class conflict')
                if other['unit_id']==a['unit_id'] and ((s['room_id'] and data.get('room_id') and s['room_id']==data['room_id']) or s['room']==data['room']):raise HTTPException(409,'Room conflict')
        for other in c.execute(query+' WHERE x.archived=0'):
            if other['school_year']!=a['school_year'] or other['semester']!=a['semester']:continue
            for slot in c.execute('SELECT * FROM academic_slots WHERE assignment_id=? AND id<>?',(other['id'],exclude)):
                for z in c.execute('SELECT new_date FROM academic_session_changes WHERE slot_id=? AND new_date IS NOT NULL AND new_date>=?',(slot['id'],school_today().isoformat())):
                    day=date.fromisoformat(z['new_date'])
                    if day.isoweekday()!=data['day']:continue
                    found=occurrence(c,slot,day);conflict=overlaps(a,other,data,found)
                    if conflict:raise HTTPException(409,'Rescheduled session: '+conflict)
    def student_scope(c,u,s):
        if u['role']=='admin':return
        if u['role']=='parent':
            if not c.execute('SELECT 1 FROM guardian_students WHERE user_id=? AND student_id=? AND unit_id=?',(u['id'],s['id'],s['unit_id'])).fetchone():raise HTTPException(403,'Student forbidden')
        elif u['unit_id']!=s['unit_id'] or (u['role']=='student' and u['student_id']!=s['id']):raise HTTPException(403,'Student forbidden')
    @app.post(prefix+'memberships',status_code=201)
    def membership(data:Membership,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');s=c.execute('SELECT * FROM students WHERE id=?',(data.student_id,)).fetchone();k=c.execute('SELECT * FROM academic_classes WHERE id=?',(data.class_id,)).fetchone()
            if not s or not k:raise HTTPException(404,'Student or class missing')
            student_scope(c,u,s);scope(u,k)
            from main import unit_operational
            if not unit_operational(c,s['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
            if s['unit_id']!=k['unit_id'] or s['class_name']!=k['name'] or s['status']!='active':raise HTTPException(422,'Student not in active class')
            if c.execute('SELECT 1 FROM academic_memberships WHERE student_id=? AND school_year=?',(s['id'],k['school_year'])).fetchone():raise HTTPException(409,'Membership for year already exists')
            year=c.execute('SELECT starts,ends FROM academic_years WHERE unit_id=? AND name=?',(k['unit_id'],k['school_year'])).fetchone()
            effective=data.effective_date or (school_today() if year else None)
            if effective and (not year or not year['starts']<=effective.isoformat()<=year['ends'] or effective>school_today()):raise HTTPException(422,'Enrollment effective date outside configured academic year or in future')
            id=c.execute('INSERT INTO academic_memberships(student_id,class_id,school_year) VALUES(?,?,?)',(s['id'],k['id'],k['school_year'])).lastrowid
            if effective:c.execute('UPDATE academic_membership_history SET effective_date=? WHERE id=(SELECT MAX(id) FROM academic_membership_history WHERE student_id=? AND school_year=?)',(effective.isoformat(),s['id'],k['school_year']))
            audit(c,u,'create','academic_membership',id)
        return {'id':id}
    @app.get(prefix+'memberships/{student_id}')
    def memberships(student_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','student','parent'])
        with conn() as c:
            s=c.execute('SELECT * FROM students WHERE id=?',(student_id,)).fetchone()
            if not s:raise HTTPException(404,'Student missing')
            student_scope(c,u,s)
            return [dict(r) for r in c.execute('SELECT m.*,k.name AS class_name,k.unit_id FROM academic_memberships m JOIN academic_classes k ON k.id=m.class_id WHERE m.student_id=?'+(' AND k.unit_id=?' if u['role'] not in ('admin','parent','student') else '')+' ORDER BY m.school_year',(student_id,u['unit_id']) if u['role'] not in ('admin','parent','student') else (student_id,))]
    @app.get(prefix+'membership-history/{student_id}')
    def membership_history(student_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','student','parent'])
        with conn() as c:
            st=c.execute('SELECT * FROM students WHERE id=?',(student_id,)).fetchone()
            if not st:raise HTTPException(404,'Student missing')
            student_scope(c,u,st)
            return [dict(r) for r in c.execute('SELECT h.*,k.name AS class_name FROM academic_membership_history h JOIN academic_classes k ON k.id=h.class_id WHERE h.student_id=? AND k.unit_id=? ORDER BY h.id',(student_id,st['unit_id']))]
    @app.post(prefix+'memberships/{student_id}/move')
    def move_member(student_id:int,data:ClassMove,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');st=c.execute('SELECT * FROM students WHERE id=?',(student_id,)).fetchone();k=c.execute('SELECT * FROM academic_classes WHERE id=?',(data.class_id,)).fetchone()
            if not st or not k:raise HTTPException(404,'Student or class missing')
            student_scope(c,u,st);scope(u,k)
            from main import unit_operational
            if not unit_operational(c,st['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
            if st['status']!='active' or st['unit_id']!=k['unit_id']:raise HTTPException(422,'Invalid student or unit')
            year=c.execute('SELECT name FROM academic_years WHERE unit_id=? AND active=1',(st['unit_id'],)).fetchone()
            if not year or year['name']!=k['school_year']:raise HTTPException(409,'Target must be in active year')
            old=c.execute('SELECT * FROM academic_memberships WHERE student_id=? AND school_year=?',(student_id,k['school_year'])).fetchone()
            if not old or old['class_id']==k['id']:raise HTTPException(409,'Current membership required or unchanged')
            c.execute('UPDATE academic_memberships SET class_id=? WHERE id=?',(k['id'],old['id']));c.execute('UPDATE students SET class_name=? WHERE id=?',(k['name'],student_id))
            c.execute('UPDATE academic_membership_history SET reason=? WHERE id=(SELECT MAX(id) FROM academic_membership_history WHERE student_id=?)',(data.reason,student_id));audit(c,u,'move','academic_membership',old['id'])
        return {'ok':True}
    @app.get(prefix+'sessions/{slot_id}/changes')
    def session_changes(slot_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','teacher'])
        with conn() as c:
            slot=c.execute('SELECT * FROM academic_slots WHERE id=?',(slot_id,)).fetchone()
            if not slot:raise HTTPException(404,'Slot missing')
            get(c,slot['assignment_id'],u)
            return [dict(r) for r in c.execute('SELECT * FROM academic_session_changes WHERE slot_id=? ORDER BY original_date',(slot_id,))]
    @app.post(prefix+'sessions/{slot_id}/changes')
    def change_session(slot_id:int,data:SessionChange,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');slot=c.execute('SELECT * FROM academic_slots WHERE id=?',(slot_id,)).fetchone()
            if not slot:raise HTTPException(404,'Slot missing')
            a=get(c,slot['assignment_id'],u);active(a)
            from main import unit_operational
            if not unit_operational(c,a['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
            year=c.execute('SELECT starts,ends FROM academic_years WHERE unit_id=? AND name=?',(a['unit_id'],a['school_year'])).fetchone()
            dates=[data.original_date]+([data.new_date] if data.new_date else [])
            if not year or any(not period_contains(c,a,d) for d in dates):raise HTTPException(422,'Configured academic year required')
            if data.original_date.isoweekday()!=slot['day'] or data.original_date<school_today():raise HTTPException(422,'Invalid original date')
            if data.new_date and (data.new_date<=data.original_date or data.new_date.isoweekday()==slot['day']):raise HTTPException(422,'Choose a later date on a different weekday')
            original=data.original_date.isoformat();new=data.new_date.isoformat() if data.new_date else None
            if c.execute('SELECT 1 FROM academic_session_changes WHERE slot_id=? AND (original_date=? OR new_date=?)',(slot_id,original,new)).fetchone():raise HTTPException(409,'Session already changed')
            if c.execute('SELECT 1 FROM academic_session_attendance WHERE slot_id=? AND date IN (?,?)',(slot_id,original,new)).fetchone():raise HTTPException(409,'Attendance history exists')
            if not new and (data.start_minute is not None or data.room_id is not None):raise HTTPException(422,'Cancelled session cannot have new time or room')
            if new:
                start=data.start_minute if data.start_minute is not None else slot['start_minute']
                room=c.execute('SELECT * FROM academic_rooms WHERE id=?',(data.room_id or slot['room_id'],)).fetchone()
                if not room or not room['active'] or room['unit_id']!=a['unit_id']:raise HTTPException(422,'Invalid replacement room')
                if room['capacity'] is not None and c.execute("SELECT COUNT(*) FROM students WHERE unit_id=? AND class_name=? AND status='active'",(a['unit_id'],a['class_name'])).fetchone()[0]>room['capacity']:raise HTTPException(409,'Room capacity exceeded')
                end=start+slot['end_minute']-slot['start_minute']
                if end>1440:raise HTTPException(422,'End exceeds day')
                check_dated(c,a,{**dict(slot),'start_minute':start,'end_minute':end,'room_id':room['id']},data.new_date,slot_id)
            c.execute('INSERT INTO academic_session_changes(slot_id,original_date,new_date,reason,actor_id,start_minute,room_id) VALUES(?,?,?,?,?,?,?)',(slot_id,original,new,data.reason,u['id'],data.start_minute,data.room_id));audit(c,u,'reschedule' if new else 'cancel','academic_session',slot_id)
        return {'ok':True,'new_date':new}
    def validate_roster(c,a,s):
        if not s or s['unit_id']!=a['unit_id'] or s['class_name']!=a['class_name'] or s['status']!='active':raise HTTPException(422,'Student not in active roster')
        m=c.execute('SELECT class_id FROM academic_memberships WHERE student_id=? AND school_year=?',(s['id'],a['school_year'])).fetchone()
        if m and m['class_id']!=a['class_id']:raise HTTPException(422,'Student not in year roster')
    @app.get(prefix+'session-roster/{slot_id}')
    def session_roster(slot_id:int,date:date,authorization:Optional[str]=Header(None)):
        from academic_roster import historical_class
        u=require(authorization,['admin','teacher'])
        with conn() as c:
            slot=c.execute('SELECT * FROM academic_slots WHERE id=?',(slot_id,)).fetchone()
            if not slot:raise HTTPException(404,'Slot missing')
            a=get(c,slot['assignment_id'],u);active(a)
            if not period_contains(c,a,date):raise HTTPException(422,'Date outside academic period')
            if not occurrence(c,slot,date):raise HTTPException(409,'No session on date')
            candidates=c.execute('SELECT DISTINCT s.id,s.name,s.nis FROM students s JOIN academic_membership_history h ON h.student_id=s.id WHERE s.unit_id=? AND h.school_year=? AND h.class_id=? ORDER BY s.name,s.id',(a['unit_id'],a['school_year'],a['class_id'])).fetchall()
            return [dict(st) for st in candidates if historical_class(c,st['id'],a['school_year'],date,legacy_initial=True)==a['class_id']]
    @app.post(prefix+'session-attendance')
    def session_attendance(data:SessionAttendance,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','teacher'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');slot=c.execute('SELECT * FROM academic_slots WHERE id=?',(data.slot_id,)).fetchone()
            if not slot:raise HTTPException(404,'Slot missing')
            a=get(c,slot['assignment_id'],u);active(a)
            from main import unit_operational
            if not unit_operational(c,a['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
            year=c.execute('SELECT starts,ends FROM academic_years WHERE unit_id=? AND name=?',(a['unit_id'],a['school_year'])).fetchone()
            if not period_contains(c,a,data.date):raise HTTPException(422,'Date outside academic year')
            if c.execute('SELECT 1 FROM academic_session_changes WHERE slot_id=? AND original_date=?',(slot['id'],data.date.isoformat())).fetchone():raise HTTPException(409,'Session cancelled or rescheduled')
            if data.date.isoweekday()!=slot['day'] and not c.execute('SELECT 1 FROM academic_session_changes WHERE slot_id=? AND new_date=?',(slot['id'],data.date.isoformat())).fetchone():raise HTTPException(422,'Date does not match weekday')
            for sid,status in data.records.items():
                from academic_roster import historical_class
                s=c.execute('SELECT * FROM students WHERE id=?',(sid,)).fetchone()
                # Historical class is authoritative for the date; cross-unit writes remain disabled.
                if not s or s['unit_id']!=a['unit_id']:raise HTTPException(422,'Student outside unit')
                if historical_class(c,sid,a['school_year'],data.date,legacy_initial=True)!=a['class_id']:
                    raise HTTPException(422,'Student not in historical roster for session date')
                c.execute('INSERT INTO academic_session_attendance(slot_id,student_id,date,status,teacher_id) VALUES(?,?,?,?,?) ON CONFLICT(slot_id,student_id,date) DO UPDATE SET status=excluded.status,teacher_id=excluded.teacher_id',(slot['id'],sid,data.date.isoformat(),status,a['teacher_id']));audit(c,u,'upsert','session_attendance',sid)
        return {'saved':len(data.records)}
    @app.get(prefix+'semester-grades/{student_id}')
    def semester_grades(student_id:int,school_year:str,semester:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','student','parent'])
        if semester not in (1,2):raise HTTPException(422,'Invalid semester')
        with conn() as c:
            s=c.execute('SELECT * FROM students WHERE id=?',(student_id,)).fetchone()
            if not s:raise HTTPException(404,'Student missing')
            student_scope(c,u,s)
            from academic_reports import weighted,CATEGORIES
            import json
            sql="""SELECT x.id,a.subject_id,sub.name subject,cu.unit_id,w.weights FROM academic_assignments x JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_curricula cu ON cu.id=a.curriculum_id JOIN academic_subjects sub ON sub.id=a.subject_id LEFT JOIN report_weights w ON w.assignment_id=x.id WHERE cu.school_year=? AND a.semester=?"""
            args=[school_year,semester]
            if u['role'] not in ('admin','parent','student'):sql+=' AND cu.unit_id=?';args.append(u['unit_id'])
            result=[]
            for a in c.execute(sql,args):
                if a['weights']:
                    scores={k:[] for k in CATEGORIES}
                    for g in c.execute('SELECT g.score,m.category FROM report_grade_mapping m JOIN grades g ON g.id=m.grade_id WHERE m.assignment_id=? AND g.student_id=? AND g.unit_id=?',(a['id'],student_id,a['unit_id'])):scores[g['category']].append(g['score'])
                    unclassified=c.execute('SELECT 1 FROM academic_grade_links l JOIN grades g ON g.id=l.grade_id LEFT JOIN report_grade_mapping m ON m.grade_id=g.id WHERE l.assignment_id=? AND g.student_id=? AND m.grade_id IS NULL',(a['id'],student_id)).fetchone()
                    n=sum(map(len,scores.values()))
                    if not n and not unclassified:continue
                    try: value=weighted(scores,json.loads(a['weights'])) if not unclassified else None
                    except ValueError:value=None
                    result.append({'subject_id':a['subject_id'],'subject':a['subject'],'assessments':n,'average':value,'calculation':'weighted','complete':value is not None})
                else:
                    r=c.execute('SELECT COUNT(*) n,ROUND(AVG(g.score),2) v FROM grades g JOIN academic_grade_links l ON l.grade_id=g.id WHERE l.assignment_id=? AND g.student_id=? AND g.unit_id=?',(a['id'],student_id,a['unit_id'])).fetchone()
                    if r['n']:result.append({'subject_id':a['subject_id'],'subject':a['subject'],'assessments':r['n'],'average':r['v'],'calculation':'legacy_unweighted','complete':False})
            return sorted(result,key=lambda r:r['subject'])
    @app.get(prefix+'rooms')
    def rooms(authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','teacher'])
        with conn() as c:
            return [dict(r) for r in c.execute('SELECT * FROM academic_rooms'+('' if u['role']=='admin' else ' WHERE unit_id=?')+' ORDER BY unit_id,name',() if u['role']=='admin' else (u['unit_id'],))]
    @app.post(prefix+'rooms',status_code=201)
    def create_room(data:Room,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit']);scope(u,{'unit_id':data.unit_id})
        name=data.name.strip().casefold()
        if not name:raise HTTPException(422,'Room required')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM units WHERE id=?',(data.unit_id,)).fetchone():raise HTTPException(404,'Unit missing')
            if c.execute('SELECT 1 FROM academic_rooms WHERE unit_id=? AND name=?',(data.unit_id,name)).fetchone():raise HTTPException(409,'Room already exists')
            id=c.execute('INSERT INTO academic_rooms(unit_id,name,capacity) VALUES(?,?,?)',(data.unit_id,name,data.capacity)).lastrowid;audit(c,u,'create','academic_room',id)
        return {'id':id}
    @app.patch(prefix+'rooms/{room_id}')
    def edit_room(room_id:int,data:RoomEdit,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit']);name=data.name.strip().casefold()
        if not name:raise HTTPException(422,'Room required')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM academic_rooms WHERE id=?',(room_id,)).fetchone()
            if not r:raise HTTPException(404,'Room missing')
            scope(u,r)
            if c.execute('SELECT 1 FROM academic_rooms WHERE unit_id=? AND name=? AND id<>?',(r['unit_id'],name,room_id)).fetchone():raise HTTPException(409,'Room already exists')
            slots=c.execute('SELECT s.*,x.archived,a.class_id,k.name AS class_name FROM academic_slots s JOIN academic_assignments x ON x.id=s.assignment_id JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_classes k ON k.id=a.class_id WHERE s.room_id=? AND x.archived=0',(room_id,)).fetchall()
            exceptions=c.execute('SELECT k.name AS class_name FROM academic_session_changes z JOIN academic_slots s ON s.id=z.slot_id JOIN academic_assignments x ON x.id=s.assignment_id JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_classes k ON k.id=a.class_id WHERE z.room_id=? AND z.new_date>=? AND x.archived=0',(room_id,school_today().isoformat())).fetchall()
            slots=list(slots)+list(exceptions)
            if slots and not data.active:raise HTTPException(409,'Room has active schedules')
            if not data.active and c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='asset_register'").fetchone() and c.execute('SELECT 1 FROM asset_register WHERE room_id=? AND active=1',(room_id,)).fetchone():raise HTTPException(409,'Room has active assets')
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='exam_participants'").fetchone():
                exam_counts=c.execute("SELECT COUNT(*) AS n FROM exam_participants p JOIN exam_schedules e ON e.id=p.exam_id WHERE p.room_id=? AND e.status<>'cancelled' AND e.day>=? GROUP BY e.id",(room_id,school_today().isoformat())).fetchall()
                if exam_counts and (not data.active or data.capacity is None or any(r['n']>data.capacity for r in exam_counts)):raise HTTPException(409,'Room has exam allocations')
            for slot in slots:
                if data.capacity is not None and c.execute("SELECT COUNT(*) FROM students WHERE unit_id=? AND class_name=? AND status='active'",(r['unit_id'],slot['class_name'])).fetchone()[0]>data.capacity:raise HTTPException(409,'Capacity below scheduled class size')
            c.execute('UPDATE academic_rooms SET name=?,capacity=?,active=? WHERE id=?',(name,data.capacity,int(data.active),room_id));c.execute('UPDATE academic_slots SET room=? WHERE room_id=?',(name,room_id));audit(c,u,'update','academic_room',room_id)
        return {'id':room_id}
    @app.get(prefix+'session-attendance/{slot_id}')
    def attendance_history(slot_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','teacher'])
        with conn() as c:
            slot=c.execute('SELECT * FROM academic_slots WHERE id=?',(slot_id,)).fetchone()
            if not slot:raise HTTPException(404,'Slot missing')
            a=get(c,slot['assignment_id'],u)
            return [dict(r) for r in c.execute('SELECT z.*,s.name AS student_name FROM academic_session_attendance z JOIN students s ON s.id=z.student_id WHERE z.slot_id=? ORDER BY z.date,z.student_id',(slot_id,))]
    @app.put(prefix+'teachers/{teacher_id}/workload-limit')
    def limit(teacher_id:int,data:WorkloadLimit,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            t=c.execute("SELECT unit_id FROM users WHERE id=? AND role='teacher'",(teacher_id,)).fetchone()
            if not t:raise HTTPException(404,'Teacher missing')
            scope(u,t)
            totals={}
            for r in c.execute(query+' WHERE x.teacher_id=? AND x.archived=0',(teacher_id,)):
                key=(r['school_year'],r['semester']);totals[key]=totals.get(key,0)+r['periods_per_week']
            if any(v>data.max_periods for v in totals.values()):raise HTTPException(409,'Limit below existing workload')
            c.execute('INSERT INTO academic_teacher_limits VALUES(?,?) ON CONFLICT(teacher_id) DO UPDATE SET max_periods=excluded.max_periods',(teacher_id,data.max_periods));audit(c,u,'update','teacher_workload_limit',teacher_id)
        return {'ok':True}
    @app.get(prefix+'assignments/{assignment_id}/history')
    def history(assignment_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu'])
        with conn() as c:
            get(c,assignment_id,u)
            return [dict(r) for r in c.execute('SELECT * FROM academic_assignment_history WHERE assignment_id=? ORDER BY id',(assignment_id,))]
    @app.patch(prefix+'assignments/{assignment_id}')
    def change(assignment_id:int,data:AssignmentChange,authorization:Optional[str]=Header(None)):
        return change_impl(assignment_id,data,authorization)
    def change_impl(assignment_id,data,authorization,apply_pending=False,scheduled_actor_id=None):
        u=require(authorization,['admin','admin_unit']) if scheduled_actor_id is None else None
        if not apply_pending and len(data.reason.strip())<3:raise HTTPException(422,'Reason required')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if scheduled_actor_id is not None:
                u=c.execute("SELECT * FROM users WHERE id=? AND active=1 AND role IN ('admin','admin_unit')",(scheduled_actor_id,)).fetchone()
                if not u:raise HTTPException(403,'Scheduling actor no longer authorized')
            a=get(c,assignment_id,u)
            from main import unit_operational
            if not unit_operational(c,a['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
            if apply_pending:
                pending=c.execute('SELECT * FROM academic_pending_replacements WHERE assignment_id=?',(assignment_id,)).fetchone()
                if not pending:raise HTTPException(404,'Pending replacement missing')
                if scheduled_actor_id is not None and pending['actor_id']!=scheduled_actor_id:raise HTTPException(409,'Pending actor changed')
                if pending['effective_date']>school_today().isoformat():raise HTTPException(409,'Effective date not reached')
                if a['archived']:raise HTTPException(409,'Assignment archived; review replacement manually')
                data=AssignmentChange(teacher_id=pending['teacher_id'],reason=pending['reason'])
            effective=data.effective_date or school_today()
            if effective<school_today():raise HTTPException(422,'Backdated replacement not supported')
            if effective>school_today():
                if data.teacher_id is None:raise HTTPException(422,'Future archive not supported')
                t=c.execute("SELECT * FROM users WHERE id=? AND role='teacher' AND active=1",(data.teacher_id,)).fetchone()
                if not t or t['unit_id']!=a['unit_id'] or not a['curriculum_active'] or not a['subject_active']:raise HTTPException(422,'Invalid replacement teacher')
                c.execute('INSERT INTO academic_pending_replacements VALUES(?,?,?,?,?) ON CONFLICT(assignment_id) DO UPDATE SET teacher_id=excluded.teacher_id,effective_date=excluded.effective_date,reason=excluded.reason,actor_id=excluded.actor_id',(assignment_id,data.teacher_id,effective.isoformat(),data.reason.strip(),u['id']))
                audit(c,u,'schedule','academic_assignment',assignment_id)
                return {'id':assignment_id,'pending':True,'effective_date':effective.isoformat()}
            if data.teacher_id is None and a['archived']:raise HTTPException(409,'Already archived')
            if data.teacher_id is not None:
                t=c.execute("SELECT * FROM users WHERE id=? AND role='teacher' AND active=1",(data.teacher_id,)).fetchone()
                if not t or t['unit_id']!=a['unit_id'] or not a['curriculum_active'] or not a['subject_active']:raise HTTPException(422,'Invalid replacement teacher')
                check_limit(c,data.teacher_id,a['school_year'],a['semester'],a['periods_per_week'],assignment_id)
                candidate={**dict(a),'teacher_id':data.teacher_id}
                for slot in c.execute('SELECT * FROM academic_slots WHERE assignment_id=?',(assignment_id,)):
                    room=c.execute('SELECT active FROM academic_rooms WHERE id=?',(slot['room_id'],)).fetchone()
                    if not room or not room['active']:raise HTTPException(409,'Room inactive')
                    check_conflict(c,candidate,slot,slot['id'])
                    for z in c.execute('SELECT new_date FROM academic_session_changes WHERE slot_id=? AND new_date>=?',(slot['id'],school_today().isoformat())):
                        day=date.fromisoformat(z['new_date']);actual=occurrence(c,slot,day)
                        room=c.execute('SELECT active FROM academic_rooms WHERE id=?',(actual['room_id'],)).fetchone()
                        if not room or not room['active']:raise HTTPException(409,'Replacement session room inactive')
                        check_dated(c,candidate,actual,day,slot['id'])
                c.execute('UPDATE academic_assignments SET teacher_id=?,archived=0 WHERE id=?',(data.teacher_id,assignment_id))
                c.execute('INSERT OR IGNORE INTO teacher_classes VALUES(?,?,?)',(data.teacher_id,a['unit_id'],a['class_name']))
            else:c.execute('UPDATE academic_assignments SET archived=1 WHERE id=?',(assignment_id,))
            if not c.execute(query+' WHERE x.teacher_id=? AND x.archived=0 AND c.unit_id=? AND k.name=?',(a['teacher_id'],a['unit_id'],a['class_name'])).fetchone():
                c.execute('DELETE FROM teacher_classes WHERE user_id=? AND unit_id=? AND class_name=? AND NOT EXISTS (SELECT 1 FROM academic_independent_class_grants g WHERE g.user_id=teacher_classes.user_id AND g.unit_id=teacher_classes.unit_id AND g.class_name=teacher_classes.class_name)',(a['teacher_id'],a['unit_id'],a['class_name']))
            c.execute('INSERT INTO academic_assignment_history(assignment_id,teacher_id,action,reason,actor_id,effective_date) VALUES(?,?,?,?,?,?)',(assignment_id,a['teacher_id'],'archive' if data.teacher_id is None else 'replace',data.reason.strip(),u['id'],effective.isoformat()))
            c.execute('DELETE FROM academic_pending_replacements WHERE assignment_id=?',(assignment_id,))
            audit(c,u,'archive' if data.teacher_id is None else 'replace','academic_assignment',assignment_id)
        return {'id':assignment_id,'archived':data.teacher_id is None}
    @app.get(prefix+'assignments/{assignment_id}/pending')
    def pending_replacement(assignment_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            get(c,assignment_id,u)
            r=c.execute('SELECT * FROM academic_pending_replacements WHERE assignment_id=?',(assignment_id,)).fetchone()
            return dict(r) if r else None
    @app.post(prefix+'assignments/{assignment_id}/apply-pending')
    def apply_pending(assignment_id:int,authorization:Optional[str]=Header(None)):
        return change_impl(assignment_id,None,authorization,True)
    def run_due_replacements():
        # Local worker only; no unauthenticated HTTP route or synthetic session.
        with conn() as c:
            pending=list(c.execute('SELECT assignment_id,actor_id FROM academic_pending_replacements WHERE effective_date<=? ORDER BY effective_date,assignment_id',(school_today().isoformat(),)))
        results=[]
        for r in pending:
            try:
                change_impl(r['assignment_id'],None,None,True,scheduled_actor_id=r['actor_id'])
                results.append({'assignment_id':r['assignment_id'],'status':'applied'})
            except HTTPException as e:
                results.append({'assignment_id':r['assignment_id'],'status':'blocked','reason':e.detail})
        return results
    app.state.run_due_replacements=run_due_replacements
    @app.get(prefix+'assignments')
    def assignments(authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','teacher'])
        with conn() as c:return rows(c,u)
    @app.post(prefix+'assignments',status_code=201)
    def create(data:Assignment,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            a=c.execute('SELECT a.*,c.unit_id,c.school_year,c.active AS ca,s.active AS sa,k.name AS class_name FROM academic_allocations a JOIN academic_curricula c ON c.id=a.curriculum_id JOIN academic_subjects s ON s.id=a.subject_id JOIN academic_classes k ON k.id=a.class_id WHERE a.id=?',(data.allocation_id,)).fetchone()
            if not a:raise HTTPException(404,'Allocation missing')
            scope(u,a)
            from main import unit_operational
            if not unit_operational(c,a['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
            t=c.execute('SELECT * FROM users WHERE id=?',(data.teacher_id,)).fetchone()
            if not t or t['role']!='teacher' or not t['active'] or t['unit_id']!=a['unit_id'] or not a['ca'] or not a['sa']:raise HTTPException(422,'Invalid active teacher or allocation')
            if c.execute('SELECT 1 FROM academic_assignments WHERE allocation_id=?',(data.allocation_id,)).fetchone():raise HTTPException(409,'Allocation already assigned')
            check_limit(c,data.teacher_id,a['school_year'],a['semester'],a['periods_per_week'])
            id=c.execute('INSERT INTO academic_assignments(allocation_id,teacher_id) VALUES(?,?)',(data.allocation_id,data.teacher_id)).lastrowid
            c.execute('INSERT OR IGNORE INTO teacher_classes VALUES(?,?,?)',(data.teacher_id,a['unit_id'],a['class_name']))
            audit(c,u,'create','academic_assignment',id)
        return {'id':id}
    @app.get(prefix+'workload')
    def workload(authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','teacher'])
        with conn() as c:
            result={}
            for a in rows(c,u):
                if a['archived'] or not (a['teacher_active'] and a['curriculum_active'] and a['subject_active'] and a['teacher_unit']==a['unit_id']):continue
                key=(a['teacher_id'],a['school_year'],a['semester'])
                r=result.setdefault(key,dict(teacher_id=key[0],school_year=key[1],semester=key[2],allocated_periods=0,scheduled_periods=0))
                r['allocated_periods']+=a['periods_per_week']
                r['scheduled_periods']+=c.execute('SELECT COALESCE(SUM(periods),0) FROM academic_slots WHERE assignment_id=?',(a['id'],)).fetchone()[0]
            return list(result.values())
    @app.get(prefix+'timetable')
    def timetable(authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','teacher'])
        with conn() as c:
            result=[]
            for a in rows(c,u):
                if a['archived'] or not (a['teacher_active'] and a['curriculum_active'] and a['subject_active'] and a['teacher_unit']==a['unit_id']):continue
                for s in c.execute('SELECT * FROM academic_slots WHERE assignment_id=? ORDER BY day,start_minute',(a['id'],)):
                    result.append({**a,**dict(s)})
            return result
    @app.get(prefix+'calendar')
    def calendar(start:date,days:int=7,semester:Optional[int]=None,school_year:Optional[str]=None,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','teacher'])
        if not 1<=days<=31:raise HTTPException(422,'Calendar range must be 1–31 days')
        if semester is not None and semester not in (1,2):raise HTTPException(422,'Invalid semester')
        result=[]
        with conn() as c:
            for a in rows(c,u):
                if semester is not None and a['semester']!=semester:continue
                if school_year is not None and a['school_year']!=school_year:continue
                if a['archived'] or not (a['teacher_active'] and a['curriculum_active'] and a['subject_active'] and a['teacher_unit']==a['unit_id']):continue
                year=c.execute('SELECT starts,ends FROM academic_years WHERE unit_id=? AND name=?',(a['unit_id'],a['school_year'])).fetchone()
                if not year:continue
                for i in range(days):
                    day=start+timedelta(days=i)
                    if not period_contains(c,a,day):continue
                    for slot in c.execute('SELECT * FROM academic_slots WHERE assignment_id=?',(a['id'],)):
                        actual=occurrence(c,slot,day)
                        if actual:
                            room=c.execute('SELECT name FROM academic_rooms WHERE id=?',(actual['room_id'],)).fetchone()
                            result.append({**a,**actual,'room':room['name'] if room else actual['room']})
        return sorted(result,key=lambda r:(r['date'],r['start_minute'],r['id']))
    @app.post(prefix+'timetable',status_code=201)
    def schedule(data:Slot,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        if data.end_minute<=data.start_minute or (not data.room_id and not (data.room or '').strip()):raise HTTPException(422,'Invalid time or room')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=get(c,data.assignment_id,u);active(a)
            from main import unit_operational
            if not unit_operational(c,a['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
            total=c.execute('SELECT COALESCE(SUM(periods),0) FROM academic_slots WHERE assignment_id=?',(a['id'],)).fetchone()[0]
            if total+data.periods>a['periods_per_week']:raise HTTPException(422,'Allocation exceeded')
            if data.room_id:
                r=c.execute('SELECT * FROM academic_rooms WHERE id=?',(data.room_id,)).fetchone()
                if not r or r['unit_id']!=a['unit_id']:raise HTTPException(422,'Invalid room for unit')
            else:
                room=data.room.strip().casefold()
                c.execute('INSERT OR IGNORE INTO academic_rooms(unit_id,name) VALUES(?,?)',(a['unit_id'],room))
                r=c.execute('SELECT * FROM academic_rooms WHERE unit_id=? AND name=?',(a['unit_id'],room)).fetchone()
            if not r['active']:raise HTTPException(409,'Room inactive')
            if r['capacity'] is not None and c.execute("SELECT COUNT(*) FROM students WHERE unit_id=? AND class_name=? AND status='active'",(a['unit_id'],a['class_name'])).fetchone()[0]>r['capacity']:raise HTTPException(409,'Room capacity exceeded')
            check_conflict(c,a,{**data.model_dump(),'room':r['name'],'room_id':r['id']})
            id=c.execute('INSERT INTO academic_slots(assignment_id,day,start_minute,end_minute,room,periods,room_id) VALUES(?,?,?,?,?,?,?)',(a['id'],data.day,data.start_minute,data.end_minute,r['name'],data.periods,r['id'])).lastrowid
            audit(c,u,'create','academic_slot',id)
        return {'id':id}
    @app.patch(prefix+'timetable/{slot_id}')
    def move(slot_id:int,data:SlotMove,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');s=c.execute('SELECT * FROM academic_slots WHERE id=?',(slot_id,)).fetchone()
            if not s:raise HTTPException(404,'Slot missing')
            a=get(c,s['assignment_id'],u);active(a)
            from main import unit_operational
            if not unit_operational(c,a['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
            if c.execute('SELECT 1 FROM academic_session_attendance WHERE slot_id=?',(slot_id,)).fetchone() or c.execute('SELECT 1 FROM academic_session_changes WHERE slot_id=?',(slot_id,)).fetchone():raise HTTPException(409,'Slot has attendance or session change history')
            end=data.start_minute+s['end_minute']-s['start_minute']
            if end>1440:raise HTTPException(422,'End exceeds day')
            candidate={**dict(s),'day':data.day,'start_minute':data.start_minute,'end_minute':end}
            check_conflict(c,a,candidate,slot_id)
            c.execute('UPDATE academic_slots SET day=?,start_minute=?,end_minute=? WHERE id=?',(data.day,data.start_minute,end,slot_id));audit(c,u,'move','academic_slot',slot_id)
        return {'id':slot_id}
    @app.delete(prefix+'timetable/{slot_id}')
    def delete(slot_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');s=c.execute('SELECT * FROM academic_slots WHERE id=?',(slot_id,)).fetchone()
            if not s:raise HTTPException(404,'Slot missing')
            a=get(c,s['assignment_id'],u)
            from main import unit_operational
            if not unit_operational(c,a['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
            if c.execute('SELECT 1 FROM academic_session_attendance WHERE slot_id=?',(slot_id,)).fetchone() or c.execute('SELECT 1 FROM academic_session_changes WHERE slot_id=?',(slot_id,)).fetchone():raise HTTPException(409,'Slot has attendance or session change history')
            c.execute('DELETE FROM academic_slots WHERE id=?',(slot_id,));audit(c,u,'delete','academic_slot',slot_id)
        return {'ok':True}
    @app.post(prefix+'linked-grades',status_code=201)
    def grade(data:LinkedGrade,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','teacher'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=get(c,data.assignment_id,u);active(a)
            from main import unit_operational
            if not unit_operational(c,a['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
            s=c.execute('SELECT * FROM students WHERE id=?',(data.student_id,)).fetchone()
            validate_roster(c,a,s)
            if not data.kind.strip():raise HTTPException(422,'Invalid assessment')
            id=c.execute('INSERT INTO grades(student_id,subject,kind,score,unit_id) VALUES(?,?,?,?,?)',(s['id'],a['subject'],data.kind.strip(),data.score,a['unit_id'])).lastrowid
            c.execute('INSERT INTO academic_grade_links VALUES(?,?)',(id,a['id']))
            category=data.kind.strip().casefold()
            if category in ('task','daily','midterm','final'):
                c.execute('INSERT INTO report_grade_mapping VALUES(?,?,?,?)',(id,a['id'],category,'Explicit assessment category at input'))
            audit(c,u,'create','grade',id)
        return {'id':id}
