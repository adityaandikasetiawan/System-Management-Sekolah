"""Development HR timekeeping and independently approved leave, Jakarta dates."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from typing import Literal, Optional
from fastapi import Header, HTTPException, Query
from pydantic import BaseModel, Field

class Policy(BaseModel):
    starts:time
    ends:time
    grace_minutes:int=Field(0,ge=0,le=120)
class Attendance(BaseModel):
    employee_id:int
    day:date
    check_in:time
    check_out:Optional[time]=None
    reason:str=Field(min_length=1,max_length=500)
class Quota(BaseModel):
    employee_id:int
    year:int=Field(ge=2000,le=2100)
    days:int=Field(ge=0,le=366)
class Leave(BaseModel):
    employee_id:int
    kind:Literal['annual','sick','permission']
    starts:date
    ends:date
    reason:str=Field(min_length=1,max_length=500)
class Decision(BaseModel):
    action:Literal['approve','reject','cancel']
    reason:str=Field(min_length=1,max_length=500)

def register(app,conn,require,audit,now):
    p='/api/v1/hr-time'; admins=['admin','admin_unit']; roles=admins+['teacher','staff','tu','principal','librarian','counselor']
    def today():return datetime.now(ZoneInfo('Asia/Jakarta')).date()
    def scope(u,uid):
        if u['role']!='admin' and u['unit_id']!=uid:raise HTTPException(403,'Unit scope')
    def employee(c,u,eid,active=False):
        e=c.execute('SELECT * FROM hr_directory_employees WHERE id=?',(eid,)).fetchone()
        if not e:raise HTTPException(404,'Employee not found')
        scope(u,e['unit_id'])
        if u['role'] not in admins and e['user_id']!=u['id']:raise HTTPException(403,'Employee scope')
        if active and not e['active']:raise HTTPException(409,'Inactive employee')
        return e
    def policy(c,uid):
        r=c.execute('SELECT * FROM hr_work_policies WHERE unit_id=?',(uid,)).fetchone()
        if not r:raise HTTPException(409,'Work policy required')
        return r
    def minutes(t):
        if t.tzinfo is not None or t.second or t.microsecond:raise HTTPException(422,'Use local HH:MM')
        return t.hour*60+t.minute
    def quota_used(c,eid,year):
        return c.execute("SELECT COALESCE(SUM(days),0) FROM hr_leave_requests WHERE employee_id=? AND kind='annual' AND status='approved' AND substr(starts,1,4)=?",(eid,str(year))).fetchone()[0]
    def quota_total(c,eid,year):
        r=c.execute('SELECT days FROM hr_leave_quotas WHERE employee_id=? AND year=?',(eid,year)).fetchone();return r[0] if r else 0
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS hr_work_policies(unit_id INTEGER PRIMARY KEY REFERENCES units(id),starts TEXT NOT NULL,ends TEXT NOT NULL,grace_minutes INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS hr_time_records(id INTEGER PRIMARY KEY,employee_id INTEGER NOT NULL REFERENCES hr_directory_employees(id),unit_id INTEGER NOT NULL REFERENCES units(id),day TEXT NOT NULL,check_in TEXT NOT NULL,check_out TEXT,expected_start TEXT NOT NULL,expected_end TEXT NOT NULL,grace_minutes INTEGER NOT NULL,late_minutes INTEGER NOT NULL,UNIQUE(employee_id,day));
        CREATE TABLE IF NOT EXISTS hr_time_history(id INTEGER PRIMARY KEY,record_id INTEGER NOT NULL REFERENCES hr_time_records(id),snapshot TEXT NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS hr_leave_quotas(employee_id INTEGER NOT NULL REFERENCES hr_directory_employees(id),year INTEGER NOT NULL,days INTEGER NOT NULL,PRIMARY KEY(employee_id,year));
        CREATE TABLE IF NOT EXISTS hr_leave_requests(id INTEGER PRIMARY KEY,employee_id INTEGER NOT NULL REFERENCES hr_directory_employees(id),unit_id INTEGER NOT NULL REFERENCES units(id),kind TEXT NOT NULL,starts TEXT NOT NULL,ends TEXT NOT NULL,days INTEGER NOT NULL,reason TEXT NOT NULL,status TEXT NOT NULL,submitted_by INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS hr_leave_events(id INTEGER PRIMARY KEY,leave_id INTEGER NOT NULL REFERENCES hr_leave_requests(id),status TEXT NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);''')
    @app.put(p+'/units/{uid}/policy')
    def save_policy(uid:int,d:Policy,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);scope(u,uid)
        if minutes(d.starts)>=minutes(d.ends):raise HTTPException(422,'Same-day shift required')
        with conn() as c:
            if not c.execute('SELECT 1 FROM units WHERE id=?',(uid,)).fetchone():raise HTTPException(404,'Unit not found')
            c.execute('INSERT INTO hr_work_policies VALUES(?,?,?,?) ON CONFLICT(unit_id) DO UPDATE SET starts=excluded.starts,ends=excluded.ends,grace_minutes=excluded.grace_minutes',(uid,d.starts.strftime('%H:%M'),d.ends.strftime('%H:%M'),d.grace_minutes));audit(c,u,'update','hr_work_policy',uid);return {'unit_id':uid}
    @app.get(p+'/units/{uid}/policy')
    def get_policy(uid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,roles);scope(u,uid)
        with conn() as c:return dict(policy(c,uid))
    @app.put(p+'/attendance')
    def attendance(d:Attendance,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);ins=minutes(d.check_in);outs=minutes(d.check_out) if d.check_out is not None else None
        if d.day>today() or (outs is not None and outs<ins) or not d.reason.strip():raise HTTPException(422,'Invalid time or reason')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');e=employee(c,u,d.employee_id,True);day=str(d.day)
            if day<e['joined_on']:raise HTTPException(422,'Before employment')
            if c.execute("SELECT 1 FROM hr_leave_requests WHERE employee_id=? AND status='approved' AND starts<=? AND ends>=?",(e['id'],day,day)).fetchone():raise HTTPException(409,'Approved leave conflicts')
            old=c.execute('SELECT * FROM hr_time_records WHERE employee_id=? AND day=?',(e['id'],day)).fetchone()
            if old and old['unit_id']!=e['unit_id']:raise HTTPException(409,'Historical unit mismatch')
            w=old if old else policy(c,e['unit_id']);start=w['expected_start'] if old else w['starts'];end=w['expected_end'] if old else w['ends'];grace=w['grace_minutes'];late=max(0,ins-minutes(time.fromisoformat(start))-grace)
            vals=(d.check_in.strftime('%H:%M'),d.check_out.strftime('%H:%M') if d.check_out is not None else None,late)
            if old:
                rid=old['id'];c.execute('UPDATE hr_time_records SET check_in=?,check_out=?,late_minutes=? WHERE id=?',(*vals,rid))
            else:rid=c.execute('INSERT INTO hr_time_records(employee_id,unit_id,day,check_in,check_out,late_minutes,expected_start,expected_end,grace_minutes) VALUES(?,?,?,?,?,?,?,?,?)',(e['id'],e['unit_id'],day,*vals,start,end,grace)).lastrowid
            import json
            row=dict(c.execute('SELECT * FROM hr_time_records WHERE id=?',(rid,)).fetchone());c.execute('INSERT INTO hr_time_history(record_id,snapshot,reason,actor_id,created_at) VALUES(?,?,?,?,?)',(rid,json.dumps(row),d.reason.strip(),u['id'],now()));audit(c,u,'record','hr_time',rid);return row
    @app.get(p+'/attendance')
    def list_attendance(employee_id:int,starts:date,ends:date,authorization:Optional[str]=Header(None)):
        u=require(authorization,roles)
        if not 0<=(ends-starts).days<=366:raise HTTPException(422,'Invalid range')
        with conn() as c:
            e=employee(c,u,employee_id);return [dict(r) for r in c.execute('SELECT * FROM hr_time_records WHERE employee_id=? AND unit_id=? AND day BETWEEN ? AND ? ORDER BY day',(e['id'],e['unit_id'],str(starts),str(ends)))]
    @app.put(p+'/quotas')
    def save_quota(d:Quota,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');e=employee(c,u,d.employee_id,True)
            if d.days<quota_used(c,e['id'],d.year):raise HTTPException(409,'Quota below approved leave')
            c.execute('INSERT INTO hr_leave_quotas VALUES(?,?,?) ON CONFLICT(employee_id,year) DO UPDATE SET days=excluded.days',(e['id'],d.year,d.days));audit(c,u,'update','hr_leave_quota',e['id']);return {'days':d.days}
    @app.get(p+'/quotas')
    def get_quota(employee_id:int,year:int=Query(ge=2000,le=2100),authorization:Optional[str]=Header(None)):
        u=require(authorization,roles)
        with conn() as c:
            e=employee(c,u,employee_id);total=quota_total(c,e['id'],year);used=quota_used(c,e['id'],year);return {'days':total,'used':used,'remaining':total-used}
    @app.post(p+'/leaves',status_code=201)
    def create_leave(d:Leave,authorization:Optional[str]=Header(None)):
        u=require(authorization,roles);days=(d.ends-d.starts).days+1
        if not 1<=days<=90 or d.starts.year!=d.ends.year or not d.reason.strip():raise HTTPException(422,'Invalid leave range or reason')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');e=employee(c,u,d.employee_id,True)
            if str(d.starts)<e['joined_on']:raise HTTPException(422,'Before employment')
            if c.execute("SELECT 1 FROM hr_leave_requests WHERE employee_id=? AND status IN ('pending','approved') AND starts<=? AND ends>=?",(e['id'],str(d.ends),str(d.starts))).fetchone():raise HTTPException(409,'Overlapping leave')
            lid=c.execute("INSERT INTO hr_leave_requests(employee_id,unit_id,kind,starts,ends,days,reason,status,submitted_by,created_at) VALUES(?,?,?,?,?,?,?,'pending',?,?)",(e['id'],e['unit_id'],d.kind,str(d.starts),str(d.ends),days,d.reason.strip(),u['id'],now())).lastrowid;audit(c,u,'create','hr_leave',lid);return {'id':lid}
    @app.get(p+'/leaves')
    def list_leaves(employee_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,roles)
        with conn() as c:
            e=employee(c,u,employee_id);return [dict(r) for r in c.execute('SELECT * FROM hr_leave_requests WHERE employee_id=? AND unit_id=? ORDER BY id DESC LIMIT 200',(e['id'],e['unit_id']))]
    @app.post(p+'/leaves/{lid}/decision')
    def decide(lid:int,d:Decision,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        if not d.reason.strip():raise HTTPException(422,'Reason required')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM hr_leave_requests WHERE id=?',(lid,)).fetchone()
            if not r:raise HTTPException(404,'Leave not found')
            scope(u,r['unit_id']);e=employee(c,u,r['employee_id'],d.action=='approve')
            if e['unit_id']!=r['unit_id'] or u['id'] in (r['submitted_by'],e['user_id']):raise HTTPException(403,'Independent reviewer required')
            if d.action=='cancel':
                if r['status']!='approved' or r['starts']<=str(today()):raise HTTPException(409,'Only future approved leave can be cancelled')
                status='cancelled'
            else:
                if r['status']!='pending':raise HTTPException(409,'Already decided')
                status='approved' if d.action=='approve' else 'rejected'
            if status=='approved':
                if c.execute('SELECT 1 FROM hr_time_records WHERE employee_id=? AND day BETWEEN ? AND ?',(e['id'],r['starts'],r['ends'])).fetchone():raise HTTPException(409,'Attendance conflicts')
                year=int(r['starts'][:4])
                if r['kind']=='annual' and quota_used(c,e['id'],year)+r['days']>quota_total(c,e['id'],year):raise HTTPException(409,'Insufficient annual quota')
            c.execute('UPDATE hr_leave_requests SET status=? WHERE id=?',(status,lid));c.execute('INSERT INTO hr_leave_events(leave_id,status,reason,actor_id,created_at) VALUES(?,?,?,?,?)',(lid,status,d.reason.strip(),u['id'],now()));audit(c,u,status,'hr_leave',lid);return {'status':status}
