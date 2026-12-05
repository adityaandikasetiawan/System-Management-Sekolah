"""Effective tariffs and durable billing queue; SQLite write transactions serialize issuance."""
from datetime import date
import json
from typing import Literal, Optional
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field
from academic_teaching import school_today

class Fee(BaseModel):
    unit_id:int=Field(gt=0)
    name:str=Field(min_length=1,max_length=80)
    frequency:Literal['monthly','once']
    active:bool=True
class Effective(BaseModel):
    fee_id:int=Field(gt=0)
    starts:date
    amount:int=Field(gt=0,le=10**12,strict=True)
class Schedule(BaseModel):
    issue_day:int=Field(ge=1,le=28)
    due_day:int=Field(ge=1,le=28)
    active:bool=True
class QueueRequest(BaseModel):
    tariff_id:int=Field(gt=0)
    due_date:date
class Decision(BaseModel):
    decision:Literal['approve','reject']
    reason:str=Field(min_length=3,max_length=300)

def register(app,conn,require,audit,now):
    readers=['admin','admin_unit','tu','principal']; writers=['admin','admin_unit','tu']; approvers=['admin','admin_unit']
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS finance_fee_types(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),name TEXT NOT NULL COLLATE NOCASE,frequency TEXT NOT NULL CHECK(frequency IN ('monthly','once')),active INTEGER NOT NULL DEFAULT 1,UNIQUE(unit_id,name));
        CREATE TABLE IF NOT EXISTS finance_effective_tariffs(id INTEGER PRIMARY KEY,tariff_id INTEGER NOT NULL REFERENCES finance_tariffs(id),fee_id INTEGER NOT NULL REFERENCES finance_fee_types(id),starts TEXT NOT NULL,amount INTEGER NOT NULL CHECK(amount>0),UNIQUE(tariff_id,starts));
        CREATE TABLE IF NOT EXISTS finance_schedules(tariff_id INTEGER PRIMARY KEY REFERENCES finance_tariffs(id),issue_day INTEGER NOT NULL CHECK(issue_day BETWEEN 1 AND 28),due_day INTEGER NOT NULL CHECK(due_day BETWEEN 1 AND 28),active INTEGER NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS finance_billing_queue(id INTEGER PRIMARY KEY,tariff_id INTEGER NOT NULL REFERENCES finance_tariffs(id),unit_id INTEGER NOT NULL REFERENCES units(id),period TEXT NOT NULL,due_date TEXT NOT NULL,amount INTEGER NOT NULL,student_ids TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',requested_by INTEGER NOT NULL REFERENCES users(id),requested_at TEXT NOT NULL,decided_by INTEGER REFERENCES users(id),decided_at TEXT,reason TEXT,run_id INTEGER REFERENCES finance_billing_runs(id));
        CREATE UNIQUE INDEX IF NOT EXISTS finance_queue_pending ON finance_billing_queue(tariff_id,period) WHERE status='pending';''')
    def scope(u,unit):
        if u['role']!='admin' and u['unit_id']!=unit:raise HTTPException(403,'Wrong unit')
    def row(c,table,key):
        r=c.execute(f'SELECT * FROM {table} WHERE id=?',(key,)).fetchone()
        if not r:raise HTTPException(404,'Record not found')
        return r
    def tariff(c,tid):
        r=c.execute('SELECT t.*,y.starts,y.ends,y.active year_active,cl.name class_name FROM finance_tariffs t JOIN academic_years y ON y.id=t.year_id JOIN academic_classes cl ON cl.id=t.class_id WHERE t.id=?',(tid,)).fetchone()
        if not r:raise HTTPException(404,'Tariff not found')
        return r
    def quote(c,t,day,due):
        row=c.execute('SELECT operational_active FROM units WHERE id=?',(t['unit_id'],)).fetchone()
        if row is not None and not row[0]:raise HTTPException(409,'Unit is operationally inactive')
        ds=day.isoformat(); period=ds[:7]
        if not t['active'] or not t['year_active'] or not t['starts']<=ds<=t['ends'] or not ds<=due.isoformat()<=t['ends']:raise HTTPException(422,'Invalid active academic period or due date')
        e=c.execute('SELECT e.*,f.frequency,f.active FROM finance_effective_tariffs e JOIN finance_fee_types f ON f.id=e.fee_id WHERE e.tariff_id=? AND e.starts<=? ORDER BY e.starts DESC LIMIT 1',(t['id'],ds)).fetchone()
        if not e or not e['active']:raise HTTPException(422,'No active effective fee tariff')
        candidates=c.execute("SELECT id FROM students WHERE unit_id=? AND class_name=? AND status='active' ORDER BY id",(t['unit_id'],t['class_name']))
        eligible=[]
        for s in candidates:
            if e['frequency']=='monthly':
                exists=c.execute('SELECT 1 FROM invoices WHERE student_id=? AND trim(fee_type)=? COLLATE NOCASE AND period=?',(s['id'],t['fee_type'],period)).fetchone()
            else:
                # Once per student and fee name, across years and transfers. Conservative for legacy records.
                exists=c.execute('SELECT 1 FROM invoices WHERE student_id=? AND trim(fee_type)=? COLLATE NOCASE',(s['id'],t['fee_type'])).fetchone()
            if not exists:eligible.append(s['id'])
        return e['amount'],eligible
    def enqueue(c,u,t,due,day):
        scope(u,t['unit_id']); amount,ids=quote(c,t,day,due);period=day.strftime('%Y-%m')
        old=c.execute("SELECT id FROM finance_billing_queue WHERE tariff_id=? AND period=? AND status='pending'",(t['id'],period)).fetchone()
        if old:return {'id':old['id'],'status':'pending','existing':True}
        if not ids:return {'status':'empty','eligible':[]}
        r=c.execute('INSERT INTO finance_billing_queue(tariff_id,unit_id,period,due_date,amount,student_ids,requested_by,requested_at) VALUES(?,?,?,?,?,?,?,?)',(t['id'],t['unit_id'],period,due.isoformat(),amount,json.dumps(ids),u['id'],now()));audit(c,u,'request','finance_billing_queue',r.lastrowid)
        return {'id':r.lastrowid,'status':'pending','eligible':ids,'total':amount*len(ids)}
    @app.get('/api/v1/finance/fee-types')
    def fees(authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        with conn() as c:return [dict(r) for r in c.execute('SELECT * FROM finance_fee_types WHERE '+('1=1' if u['role']=='admin' else 'unit_id=?'),() if u['role']=='admin' else (u['unit_id'],))]
    @app.post('/api/v1/finance/fee-types')
    def add_fee(d:Fee,authorization:Optional[str]=Header(None)):
        u=require(authorization,writers);scope(u,d.unit_id);name=d.name.strip()
        if not name:raise HTTPException(422,'Empty name')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');row(c,'units',d.unit_id)
            if c.execute('SELECT 1 FROM finance_fee_types WHERE unit_id=? AND name=?',(d.unit_id,name)).fetchone():raise HTTPException(409,'Duplicate fee')
            r=c.execute('INSERT INTO finance_fee_types(unit_id,name,frequency,active) VALUES(?,?,?,?)',(d.unit_id,name,d.frequency,int(d.active)));audit(c,u,'create','finance_fee_type',r.lastrowid);return {'id':r.lastrowid}
    @app.put('/api/v1/finance/fee-types/{fee_id}')
    def update_fee(fee_id:int,d:Fee,authorization:Optional[str]=Header(None)):
        u=require(authorization,writers)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');f=row(c,'finance_fee_types',fee_id);scope(u,f['unit_id'])
            if (d.unit_id,d.name.strip(),d.frequency)!=(f['unit_id'],f['name'],f['frequency']):raise HTTPException(409,'Fee identity and frequency immutable; create a new type')
            c.execute('UPDATE finance_fee_types SET active=? WHERE id=?',(int(d.active),fee_id));audit(c,u,'update','finance_fee_type',fee_id);return {'id':fee_id}
    @app.get('/api/v1/finance/tariff-versions')
    def versions(authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        with conn() as c:return [dict(r) for r in c.execute('SELECT e.*,t.unit_id,t.fee_type FROM finance_effective_tariffs e JOIN finance_tariffs t ON t.id=e.tariff_id WHERE '+('1=1' if u['role']=='admin' else 't.unit_id=?')+' ORDER BY e.starts DESC',() if u['role']=='admin' else (u['unit_id'],))]
    @app.post('/api/v1/finance/tariffs/{tid}/versions')
    def version(tid:int,d:Effective,authorization:Optional[str]=Header(None)):
        u=require(authorization,writers)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');t=tariff(c,tid);scope(u,t['unit_id']);f=row(c,'finance_fee_types',d.fee_id)
            if f['unit_id']!=t['unit_id'] or f['name']!=t['fee_type'] or not f['active']:raise HTTPException(422,'Fee must match tariff and unit')
            if not t['starts']<=d.starts.isoformat()<=t['ends'] or d.starts<school_today():raise HTTPException(422,'Effective date must be current or future in academic year')
            if c.execute('SELECT 1 FROM finance_effective_tariffs WHERE tariff_id=? AND starts=?',(tid,d.starts.isoformat())).fetchone():raise HTTPException(409,'Duplicate effective date')
            r=c.execute('INSERT INTO finance_effective_tariffs(tariff_id,fee_id,starts,amount) VALUES(?,?,?,?)',(tid,d.fee_id,d.starts.isoformat(),d.amount));audit(c,u,'create','finance_tariff_version',r.lastrowid);return {'id':r.lastrowid}
    @app.get('/api/v1/finance/schedules')
    def schedules(authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        with conn() as c:return [dict(r) for r in c.execute('SELECT s.*,t.unit_id,t.fee_type FROM finance_schedules s JOIN finance_tariffs t ON t.id=s.tariff_id WHERE '+('1=1' if u['role']=='admin' else 't.unit_id=?'),() if u['role']=='admin' else (u['unit_id'],))]
    @app.put('/api/v1/finance/schedules/{tid}')
    def schedule(tid:int,d:Schedule,authorization:Optional[str]=Header(None)):
        u=require(authorization,approvers)
        if d.due_day<d.issue_day:raise HTTPException(422,'Due day must follow issue day')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');t=tariff(c,tid);scope(u,t['unit_id'])
            if not c.execute('SELECT 1 FROM finance_effective_tariffs WHERE tariff_id=?',(tid,)).fetchone():raise HTTPException(422,'Configure effective tariff first')
            c.execute('INSERT INTO finance_schedules VALUES(?,?,?,?,?) ON CONFLICT(tariff_id) DO UPDATE SET issue_day=excluded.issue_day,due_day=excluded.due_day,active=excluded.active,actor_id=excluded.actor_id',(tid,d.issue_day,d.due_day,int(d.active),u['id']));audit(c,u,'configure','finance_schedule',tid);return {'tariff_id':tid}
    @app.post('/api/v1/finance/billing-preview')
    def preview(d:QueueRequest,authorization:Optional[str]=Header(None)):
        u=require(authorization,writers)
        with conn() as c:
            t=tariff(c,d.tariff_id);scope(u,t['unit_id']);amount,ids=quote(c,t,school_today(),d.due_date)
            return {'eligible':ids,'amount':amount,'total':amount*len(ids),'count':len(ids)}
    @app.post('/api/v1/finance/billing-queue')
    def request_queue(d:QueueRequest,authorization:Optional[str]=Header(None)):
        u=require(authorization,writers)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');return enqueue(c,u,tariff(c,d.tariff_id),d.due_date,school_today())
    @app.get('/api/v1/finance/billing-queue')
    def queue(authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        with conn() as c:return [dict(r)|{'student_ids':json.loads(r['student_ids'])} for r in c.execute('SELECT * FROM finance_billing_queue WHERE '+('1=1' if u['role']=='admin' else 'unit_id=?')+' ORDER BY id DESC LIMIT 500',() if u['role']=='admin' else (u['unit_id'],))]
    @app.post('/api/v1/finance/billing-queue/{qid}/decision')
    def decide(qid:int,d:Decision,authorization:Optional[str]=Header(None)):
        u=require(authorization,approvers)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');q=row(c,'finance_billing_queue',qid);scope(u,q['unit_id'])
            if q['status']!='pending':raise HTTPException(409,'Already decided')
            run_id=None
            if d.decision=='approve':
                day=school_today();t=tariff(c,q['tariff_id'])
                if day.strftime('%Y-%m')!=q['period']:raise HTTPException(409,'Queue period expired; reject and recreate')
                amount,ids=quote(c,t,day,date.fromisoformat(q['due_date']))
                if amount!=q['amount'] or ids!=json.loads(q['student_ids']):raise HTTPException(409,'Tariff or roster changed; reject and recreate')
                invoice_ids=[]
                for sid in ids:
                    r=c.execute('INSERT INTO invoices(student_id,period,fee_type,amount,discount,due_date,unit_id) VALUES(?,?,?,?,0,?,?)',(sid,q['period'],t['fee_type'],amount,q['due_date'],q['unit_id']));invoice_ids.append(r.lastrowid);c.execute('INSERT INTO finance_invoice_context VALUES(?,?,?,?)',(r.lastrowid,t['id'],t['class_id'],t['year_id']));audit(c,u,'create','invoice',r.lastrowid)
                r=c.execute('INSERT INTO finance_billing_runs(tariff_id,unit_id,actor_id,period,due_date,amount,issued_count,invoice_ids,approved_at) VALUES(?,?,?,?,?,?,?,?,?)',(t['id'],q['unit_id'],u['id'],q['period'],q['due_date'],amount,len(ids),json.dumps(invoice_ids),now()));run_id=r.lastrowid
            status='approved' if d.decision=='approve' else 'rejected'
            c.execute('UPDATE finance_billing_queue SET status=?,decided_by=?,decided_at=?,reason=?,run_id=? WHERE id=?',(status,u['id'],now(),d.reason,run_id,qid));audit(c,u,d.decision,'finance_billing_queue',qid);return {'id':qid,'status':status,'run_id':run_id}
    def run_due():
        today=school_today(); results=[]
        with conn() as c: ids=[r[0] for r in c.execute('SELECT tariff_id FROM finance_schedules WHERE active=1 AND issue_day<=? AND due_day>=?',(today.day,today.day))]
        for tid in ids:
            try:
                with conn() as c:
                    c.execute('BEGIN IMMEDIATE');s=c.execute('SELECT * FROM finance_schedules WHERE tariff_id=? AND active=1',(tid,)).fetchone()
                    if not s or not s['issue_day']<=today.day<=s['due_day']:continue
                    u=c.execute('SELECT * FROM users WHERE id=?',(s['actor_id'],)).fetchone()
                    if not u or u['role'] not in approvers or not u['active'] or u['must_rotate_password']:raise HTTPException(403,'Schedule owner no longer authorized')
                    t=tariff(c,tid);scope(u,t['unit_id'])
                    if not t['active'] or not t['year_active'] or not t['starts']<=today.isoformat()<=t['ends']:continue
                    # A rejected/approved run is not silently re-created by the scheduler.
                    if c.execute('SELECT 1 FROM finance_billing_queue WHERE tariff_id=? AND period=?',(tid,today.strftime('%Y-%m'))).fetchone():continue
                    due=min(today.replace(day=s['due_day']),date.fromisoformat(t['ends']))
                    results.append({'tariff_id':tid,**enqueue(c,u,t,due,today)})
            except HTTPException as e:results.append({'tariff_id':tid,'status':'blocked','reason':e.detail})
        return results
    app.state.run_due_billing=run_due
