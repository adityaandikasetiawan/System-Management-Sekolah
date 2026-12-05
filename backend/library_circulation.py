"""Copy-level circulation; legacy stock remains isolated until reconciled."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from typing import Optional,Literal
from fastapi import Header,HTTPException,Query
from pydantic import BaseModel,Field,ConfigDict
from library_catalog import WRITE
BASE='/api/v1/library-circulation/'
class Policy(BaseModel):
    model_config=ConfigDict(extra='forbid')
    days:int=Field(ge=1,le=90)
    max_books:int=Field(ge=1,le=20)
    fine_per_day:int=Field(ge=0,le=100000)
    max_renewals:int=Field(ge=0,le=5)
class Borrow(BaseModel):
    model_config=ConfigDict(extra='forbid')
    copy_id:int=Field(gt=0)
    student_id:int=Field(gt=0)
class Return(BaseModel):
    model_config=ConfigDict(extra='forbid')
    condition:Literal['good','damaged','lost']
    note:str=Field(default='',max_length=500)
def today():return datetime.now(ZoneInfo('Asia/Jakarta')).date()
def register(app,conn,require,audit):
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS library_circulation_policies(unit_id INTEGER PRIMARY KEY REFERENCES units(id),days INTEGER NOT NULL,max_books INTEGER NOT NULL,fine_per_day INTEGER NOT NULL,max_renewals INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS library_circulation_loans(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),copy_id INTEGER NOT NULL REFERENCES library_catalog_copies(id),student_id INTEGER NOT NULL REFERENCES students(id),borrowed_on TEXT NOT NULL,due_on TEXT NOT NULL,days INTEGER NOT NULL,fine_per_day INTEGER NOT NULL,max_renewals INTEGER NOT NULL,renewals INTEGER NOT NULL DEFAULT 0,returned_on TEXT,return_condition TEXT,note TEXT,fine INTEGER NOT NULL DEFAULT 0,actor_id INTEGER NOT NULL REFERENCES users(id));
        CREATE UNIQUE INDEX IF NOT EXISTS library_one_open_copy ON library_circulation_loans(copy_id) WHERE returned_on IS NULL;
        CREATE TABLE IF NOT EXISTS library_renewal_history(id INTEGER PRIMARY KEY,loan_id INTEGER NOT NULL REFERENCES library_circulation_loans(id),old_due TEXT NOT NULL,new_due TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TRIGGER IF NOT EXISTS library_no_loan_copy_edit BEFORE UPDATE ON library_catalog_copies WHEN EXISTS(SELECT 1 FROM library_circulation_loans WHERE copy_id=OLD.id AND returned_on IS NULL) AND (NEW.active<>OLD.active OR NEW.condition<>OLD.condition OR NEW.code<>OLD.code) BEGIN SELECT RAISE(ABORT,'Copy on loan'); END;
        CREATE TRIGGER IF NOT EXISTS library_no_loan_book_archive BEFORE UPDATE OF active ON library_catalog_books WHEN NEW.active=0 AND EXISTS(SELECT 1 FROM library_circulation_loans l JOIN library_catalog_copies x ON x.id=l.copy_id WHERE x.book_id=OLD.id AND l.returned_on IS NULL) BEGIN SELECT RAISE(ABORT,'Book on loan'); END;''')
    def fail(n,s):raise HTTPException(n,s)
    def scope(c,u,uid):
        if u['role']!='admin' and u['unit_id']!=uid:fail(403,'Unit forbidden')
        if not c.execute('SELECT 1 FROM units WHERE id=?',(uid,)).fetchone():fail(404,'Unit missing')
    def legacy(c,uid):return dict(c.execute('SELECT (SELECT count(*) FROM library_books WHERE unit_id=?) AS books,(SELECT count(*) FROM library_loans WHERE unit_id=? AND returned_at IS NULL) AS open_loans',(uid,uid)).fetchone())
    def loan(c,u,lid):
        r=c.execute('SELECT * FROM library_circulation_loans WHERE id=?',(lid,)).fetchone()
        if not r:fail(404,'Loan missing')
        scope(c,u,r['unit_id'])
        if r['returned_on']:fail(409,'Loan closed')
        return r
    @app.get(BASE+'units/{uid}/legacy-check')
    def legacy_check(uid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:scope(c,u,uid);return legacy(c,uid)
    @app.get(BASE+'units/{uid}/policy')
    def policy(uid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            scope(c,u,uid);r=c.execute('SELECT * FROM library_circulation_policies WHERE unit_id=?',(uid,)).fetchone();return dict(r) if r else None
    @app.put(BASE+'units/{uid}/policy')
    def set_policy(uid:int,d:Policy,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            scope(c,u,uid);c.execute('INSERT INTO library_circulation_policies VALUES(?,?,?,?,?) ON CONFLICT(unit_id) DO UPDATE SET days=excluded.days,max_books=excluded.max_books,fine_per_day=excluded.fine_per_day,max_renewals=excluded.max_renewals',(uid,*d.model_dump().values()));audit(c,u,'update','library_policy',uid);return {'unit_id':uid}
    @app.get(BASE+'loans')
    def loans(page:int=Query(1,ge=1,le=100000),size:int=Query(50,ge=1,le=100),authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE+['student']);w=[];a=[]
        if u['role']!='admin':w.append('l.unit_id=?');a.append(u['unit_id'])
        if u['role']=='student':w.append('l.student_id=?');a.append(u['student_id'])
        with conn() as c:
            return [dict(r) for r in c.execute('SELECT l.*,b.title,x.code,s.name AS student_name FROM library_circulation_loans l JOIN library_catalog_copies x ON x.id=l.copy_id JOIN library_catalog_books b ON b.id=x.book_id JOIN students s ON s.id=l.student_id'+(' WHERE '+' AND '.join(w) if w else '')+' ORDER BY l.id DESC LIMIT ? OFFSET ?',a+[size,(page-1)*size])]
    @app.post(BASE+'loans',status_code=201)
    def borrow(d:Borrow,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');x=c.execute('SELECT x.*,b.active AS book_active FROM library_catalog_copies x JOIN library_catalog_books b ON b.id=x.book_id WHERE x.id=?',(d.copy_id,)).fetchone();s=c.execute('SELECT * FROM students WHERE id=?',(d.student_id,)).fetchone()
            if not x or not s:fail(404,'Copy or student missing')
            uid=x['unit_id'];scope(c,u,uid)
            if s['unit_id']!=uid:fail(403,'Student outside unit')
            if s['status']!='active':fail(409,'Student inactive')
            if legacy(c,uid)['books'] or legacy(c,uid)['open_loans']:fail(409,'Legacy catalogue requires reconciliation before circulation')
            p=c.execute('SELECT * FROM library_circulation_policies WHERE unit_id=?',(uid,)).fetchone()
            if not p:fail(409,'Loan policy required')
            if not x['active'] or not x['book_active'] or x['condition']!='good' or c.execute('SELECT 1 FROM library_circulation_loans WHERE copy_id=? AND returned_on IS NULL',(d.copy_id,)).fetchone():fail(409,'Copy unavailable')
            if c.execute('SELECT count(*) FROM library_circulation_loans WHERE student_id=? AND returned_on IS NULL',(d.student_id,)).fetchone()[0]>=p['max_books']:fail(409,'Loan limit reached')
            day=today();due=day+timedelta(days=p['days']);i=c.execute('INSERT INTO library_circulation_loans(unit_id,copy_id,student_id,borrowed_on,due_on,days,fine_per_day,max_renewals,actor_id) VALUES(?,?,?,?,?,?,?,?,?)',(uid,d.copy_id,d.student_id,day.isoformat(),due.isoformat(),p['days'],p['fine_per_day'],p['max_renewals'],u['id'])).lastrowid;audit(c,u,'borrow','library_circulation',i);return {'id':i,'due_on':due.isoformat()}
    @app.post(BASE+'loans/{lid}/renew')
    def renew(lid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=loan(c,u,lid)
            if not c.execute("SELECT 1 FROM students WHERE id=? AND unit_id=? AND status='active'",(r['student_id'],r['unit_id'])).fetchone():fail(409,'Borrower no longer active in loan unit')
            due=datetime.fromisoformat(r['due_on']).date()
            if today()>due or r['renewals']>=r['max_renewals']:fail(409,'Renewal not permitted')
            new=(due+timedelta(days=r['days'])).isoformat();c.execute('UPDATE library_circulation_loans SET due_on=?,renewals=renewals+1 WHERE id=?',(new,lid));c.execute('INSERT INTO library_renewal_history(loan_id,old_due,new_due,actor_id) VALUES(?,?,?,?)',(lid,r['due_on'],new,u['id']));audit(c,u,'renew','library_circulation',lid);return {'id':lid,'due_on':new}
    @app.post(BASE+'loans/{lid}/return')
    def return_copy(lid:int,d:Return,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=loan(c,u,lid)
            if d.condition!='good' and not d.note.strip():fail(422,'Condition note required')
            day=today();late=max(0,(day-datetime.fromisoformat(r['due_on']).date()).days);fine=late*r['fine_per_day'];c.execute('UPDATE library_circulation_loans SET returned_on=?,return_condition=?,note=?,fine=? WHERE id=?',(day.isoformat(),d.condition,d.note,fine,lid));c.execute('UPDATE library_catalog_copies SET condition=? WHERE id=?',(d.condition,r['copy_id']));audit(c,u,'return','library_circulation',lid);return {'id':lid,'late_days':late,'fine':fine}
