"""Managed PPDB registration, private tracking and academic enrollment.
Document verification records checklist results only; no document storage yet.
"""
from datetime import date,datetime
from zoneinfo import ZoneInfo
from typing import Optional,Literal
import hashlib,secrets,sqlite3,re
from fastapi import Header,HTTPException
from pydantic import BaseModel,Field
from parent_contacts import save_parent_email

def today():return datetime.now(ZoneInfo('Asia/Jakarta')).date().isoformat()
class Period(BaseModel):
    unit_id:int=Field(gt=0)
    year_id:int=Field(gt=0)
    name:str=Field(min_length=1,max_length=100)
    starts:date
    ends:date
class Quota(BaseModel):
    capacity:int=Field(gt=0,le=100000)

class Apply(BaseModel):
    period_id:int=Field(gt=0)
    name:str=Field(min_length=2,max_length=120)
    parent_phone:str=Field(min_length=10,max_length=16)
    consent:Literal[True]
class Track(BaseModel):
    tracking_code:str=Field(pattern=r'^[A-Za-z0-9_-]{43}$')
class Review(BaseModel):
    action:Literal['verify','accept','reject']
    reason:str=Field(min_length=3,max_length=500)
    documents_verified:bool=False
class Enroll(BaseModel):
    parent_email:Optional[str]=None
    class_id:int=Field(gt=0)
    nis:str=Field(min_length=2,max_length=40)

def register(app,conn,require,audit,now,phone_valid):
    staff=['admin','admin_unit','tu']; admins=['admin','admin_unit'];base='/api/v1/ppdb/'
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS ppdb_periods(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),year_id INTEGER NOT NULL REFERENCES academic_years(id),name TEXT NOT NULL,starts TEXT NOT NULL,ends TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1,CHECK(starts<=ends),UNIQUE(unit_id,year_id,name));
        CREATE TABLE IF NOT EXISTS ppdb_managed_applications(application_id INTEGER PRIMARY KEY REFERENCES applicants(id),period_id INTEGER NOT NULL REFERENCES ppdb_periods(id),tracking_hash TEXT NOT NULL UNIQUE,documents_verified INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS ppdb_reviews(id INTEGER PRIMARY KEY,application_id INTEGER NOT NULL REFERENCES applicants(id),actor_id INTEGER NOT NULL REFERENCES users(id),action TEXT NOT NULL,reason TEXT NOT NULL,at TEXT NOT NULL);''')
        if not any(r[1]=="capacity" for r in c.execute("PRAGMA table_info(ppdb_periods)")):
            c.execute("ALTER TABLE ppdb_periods ADD COLUMN capacity INTEGER CHECK(capacity>0)")
    def unit(u,uid):
        if u['role']!='admin' and u['unit_id']!=uid:raise HTTPException(403,'Wrong unit')
    def operational(c,uid):
        row=c.execute("SELECT operational_active FROM units WHERE id=?",(uid,)).fetchone()
        if row is not None and not row[0]:raise HTTPException(409,"Unit is operationally inactive")
    def managed(c,aid):
        r=c.execute('SELECT a.*,m.period_id,m.documents_verified,p.year_id FROM applicants a JOIN ppdb_managed_applications m ON m.application_id=a.id JOIN ppdb_periods p ON p.id=m.period_id WHERE a.id=?',(aid,)).fetchone()
        if not r:raise HTTPException(404,'Managed application not found')
        return r
    @app.get(base+'periods')
    def periods(authorization:Optional[str]=Header(None)):
        u=require(authorization,staff)
        with conn() as c:return [dict(r) for r in c.execute('SELECT * FROM ppdb_periods WHERE '+('1=1' if u['role']=='admin' else 'unit_id=?'),() if u['role']=='admin' else (u['unit_id'],))]
    @app.post(base+'periods')
    def create_period(data:Period,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);unit(u,data.unit_id)
        if data.starts>data.ends or not data.name.strip():raise HTTPException(422,'Invalid period')
        with conn() as c:
            c.execute("BEGIN IMMEDIATE");operational(c,data.unit_id)
            y=c.execute('SELECT id FROM academic_years WHERE id=? AND unit_id=?',(data.year_id,data.unit_id)).fetchone()
            if not y:raise HTTPException(422,'Invalid academic year')
            try:r=c.execute('INSERT INTO ppdb_periods(unit_id,year_id,name,starts,ends) VALUES(?,?,?,?,?)',(data.unit_id,data.year_id,data.name.strip(),data.starts.isoformat(),data.ends.isoformat()))
            except sqlite3.IntegrityError:raise HTTPException(409,'Duplicate period')
            audit(c,u,'create','ppdb_period',r.lastrowid);return {'id':r.lastrowid}
    @app.put(base+'periods/{period_id}/quota')
    def quota(period_id:int,data:Quota,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            p=c.execute('SELECT * FROM ppdb_periods WHERE id=?',(period_id,)).fetchone()
            if not p:raise HTTPException(404,'Period not found')
            unit(u,p['unit_id']);operational(c,p['unit_id'])
            used=c.execute("SELECT COUNT(*) FROM ppdb_managed_applications m JOIN applicants a ON a.id=m.application_id WHERE m.period_id=? AND a.status IN ('accepted','enrolled')",(period_id,)).fetchone()[0]
            if data.capacity<used:raise HTTPException(409,'Quota below accepted applicants')
            c.execute('UPDATE ppdb_periods SET capacity=? WHERE id=?',(data.capacity,period_id));audit(c,u,'quota','ppdb_period',period_id)
            return {'id':period_id,'capacity':data.capacity,'used':used}
    @app.get(base+'public/periods')
    def public_periods():
        d=today()
        with conn() as c:return [dict(r) for r in c.execute('SELECT p.id,p.name,p.starts,p.ends,u.name unit_name,y.name school_year FROM ppdb_periods p JOIN units u ON u.id=p.unit_id JOIN academic_years y ON y.id=p.year_id WHERE p.active=1 AND u.published=1 AND u.operational_active=1 AND p.starts<=? AND p.ends>=? ORDER BY p.ends,p.id',(d,d))]
    @app.post(base+'public/applications',status_code=201)
    def apply(data:Apply):
        if not phone_valid(data.parent_phone) or len(data.name.strip())<2:raise HTTPException(422,'Invalid name or phone')
        d=today();code=secrets.token_urlsafe(32)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');p=c.execute('SELECT p.* FROM ppdb_periods p JOIN units u ON u.id=p.unit_id WHERE p.id=? AND p.active=1 AND u.published=1 AND u.operational_active=1 AND p.starts<=? AND p.ends>=?',(data.period_id,d,d)).fetchone()
            if not p:raise HTTPException(409,'Registration is closed')
            normalized=lambda v: re.sub(r'^(?:\+?62|0)', '0', v)
            if any(' '.join(x['name'].casefold().split())==' '.join(data.name.casefold().split()) and normalized(x['parent_phone'])==normalized(data.parent_phone) for x in c.execute('SELECT a.name,a.parent_phone FROM applicants a JOIN ppdb_managed_applications m ON m.application_id=a.id WHERE m.period_id=?',(p['id'],))):raise HTTPException(409,'Possible duplicate application; contact admissions')
            r=c.execute('INSERT INTO applicants(name,parent_phone,unit_id) VALUES(?,?,?)',(data.name.strip(),data.parent_phone,p['unit_id']))
            c.execute('INSERT INTO ppdb_managed_applications(application_id,period_id,tracking_hash,created_at) VALUES(?,?,?,?)',(r.lastrowid,p['id'],hashlib.sha256(code.encode()).hexdigest(),now()))
            return {'application_id':r.lastrowid,'status':'registered','tracking_code':code}
    @app.post(base+'public/status')
    def track(data:Track):
        with conn() as c:
            r=c.execute('SELECT a.status FROM applicants a JOIN ppdb_managed_applications m ON m.application_id=a.id WHERE m.tracking_hash=?',(hashlib.sha256(data.tracking_code.encode()).hexdigest(),)).fetchone()
            if not r:raise HTTPException(404,'Tracking code not found')
            return {'status':r['status']}
    @app.get(base+'applications')
    def applications(authorization:Optional[str]=Header(None)):
        u=require(authorization,staff)
        with conn() as c:return [dict(r) for r in c.execute('SELECT a.id,a.name,a.status,a.unit_id,m.period_id,m.documents_verified,m.created_at FROM applicants a JOIN ppdb_managed_applications m ON m.application_id=a.id WHERE '+('1=1' if u['role']=='admin' else 'a.unit_id=?')+' ORDER BY a.id DESC LIMIT 500',() if u['role']=='admin' else (u['unit_id'],))]
    @app.post(base+'applications/{application_id}/review')
    def review(application_id:int,data:Review,authorization:Optional[str]=Header(None)):
        u=require(authorization,staff)
        if data.action!='verify' and u['role'] not in admins:raise HTTPException(403,'Decision requires administrator')
        if len(data.reason.strip())<3:raise HTTPException(422,'Reason required')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=managed(c,application_id);unit(u,a['unit_id']);operational(c,a['unit_id'])
            if data.action=='verify' and (a['status']!='registered' or not data.documents_verified):raise HTTPException(409,'Registered applicant and document verification required')
            if data.action=='accept' and (a['status']!='verified' or not a['documents_verified']):raise HTTPException(409,'Verified applicant required')
            if data.action=='reject' and a['status'] not in ('registered','verified'):raise HTTPException(409,'Cannot reject this status')
            from ppdb_selection import missing_documents,selection_score
            if data.action in ('verify','accept') and missing_documents(c,application_id,a['period_id']):raise HTTPException(409,'Required documents not approved')
            if data.action=='accept':
                n,score=selection_score(c,application_id,a['period_id'])
                if n and score is None:raise HTTPException(409,'Complete selection scores required')
                cap=c.execute('SELECT capacity FROM ppdb_periods WHERE id=?',(a['period_id'],)).fetchone()[0]
                used=c.execute("SELECT COUNT(*) FROM ppdb_managed_applications m JOIN applicants a ON a.id=m.application_id WHERE m.period_id=? AND a.status IN ('accepted','enrolled')",(a['period_id'],)).fetchone()[0]
                if cap is not None and used>=cap:raise HTTPException(409,'Admission quota full')
            if data.action=='accept':
                from ppdb_registration import issue
                issue(c,a)
            status={'verify':'verified','accept':'accepted','reject':'rejected'}[data.action]
            if data.action=='verify':c.execute('UPDATE ppdb_managed_applications SET documents_verified=1 WHERE application_id=?',(application_id,))
            c.execute('UPDATE applicants SET status=? WHERE id=?',(status,application_id));c.execute('INSERT INTO ppdb_reviews(application_id,actor_id,action,reason,at) VALUES(?,?,?,?,?)',(application_id,u['id'],data.action,data.reason.strip(),now()));audit(c,u,data.action,'applicant',application_id)
            return {'status':status}
    @app.post(base+'applications/{application_id}/enroll')
    def enroll(application_id:int,data:Enroll,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);d=today()
        if len(data.nis.strip())<2:raise HTTPException(422,'NIS required')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=managed(c,application_id);unit(u,a['unit_id']);operational(c,a['unit_id'])
            existing=c.execute('SELECT e.student_id,s.nis,m.class_id FROM admission_enrollments e JOIN students s ON s.id=e.student_id JOIN academic_memberships m ON m.student_id=s.id WHERE e.application_id=?',(application_id,)).fetchone()
            if existing:
                if existing['nis']!=data.nis.strip() or existing['class_id']!=data.class_id:raise HTTPException(409,'Already enrolled; use academic lifecycle')
                if data.parent_email not in (None,''):
                    contact=c.execute('SELECT email FROM student_parent_contacts WHERE student_id=?',(existing['student_id'],)).fetchone()
                    if not contact or contact['email']!=data.parent_email.strip():raise HTTPException(409,'Already enrolled; update student contact separately')
                return {'student_id':existing['student_id'],'already_enrolled':True}
            if a['status']!='accepted':raise HTTPException(409,'Accepted applicant required')
            from ppdb_registration import require_paid,post_to_ledger
            require_paid(c,a)
            k=c.execute('SELECT k.* FROM academic_classes k JOIN academic_years y ON y.name=k.school_year AND y.unit_id=k.unit_id WHERE k.id=? AND k.unit_id=? AND y.id=? AND y.active=1 AND y.starts<=? AND y.ends>=?',(data.class_id,a['unit_id'],a['year_id'],d,d)).fetchone()
            if not k:raise HTTPException(422,'Active class in application year required')
            try:
                r=c.execute('INSERT INTO students(nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?)',(data.nis.strip(),a['name'],k['name'],a['parent_phone'],a['unit_id']));sid=r.lastrowid
                if data.parent_email is not None:save_parent_email(c,sid,data.parent_email)
                c.execute('INSERT INTO admission_enrollments VALUES(?,?,?,?)',(application_id,sid,a['unit_id'],now()))
                c.execute('INSERT INTO academic_memberships(student_id,class_id,school_year) VALUES(?,?,?)',(sid,k['id'],k['school_year']))
                c.execute('UPDATE academic_membership_history SET effective_date=? WHERE id=(SELECT MAX(id) FROM academic_membership_history WHERE student_id=?)',(d,sid));c.execute('UPDATE applicants SET status=\'enrolled\' WHERE id=?',(application_id,));audit(c,u,'enroll_managed','applicant',application_id)
            except sqlite3.IntegrityError:raise HTTPException(409,'NIS or enrollment already exists')
            post_to_ledger(c,a,sid,now,audit,u)
            return {'student_id':sid,'already_enrolled':False}
