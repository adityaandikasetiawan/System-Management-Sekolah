"""Unit-scoped financial aid and manual statement reconciliation (integer IDR)."""
from datetime import date
from typing import Literal, Optional
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field

class Policy(BaseModel):
    unit_id:int=Field(gt=0)
    name:str=Field(min_length=1,max_length=100)
    kind:Literal['discount','scholarship']
    mode:Literal['fixed','percent']
    value:int=Field(gt=0,le=10**12,strict=True)
    criteria:str=Field(min_length=3,max_length=1000)
    active:bool=True
class Aid(BaseModel):
    policy_id:int=Field(gt=0)
    invoice_id:int=Field(gt=0)
    evidence:str=Field(min_length=3,max_length=1000)
class Decision(BaseModel):
    decision:Literal['approve','reject']
    reason:str=Field(min_length=3,max_length=500)
class Statement(BaseModel):
    unit_id:int=Field(gt=0)
    channel:Literal['cash','bank_transfer']
    account:str=Field(min_length=1,max_length=100)
    reference:str=Field(min_length=1,max_length=100)
    posted_on:date
    amount:int=Field(ge=-10**12,le=10**12,strict=True)
class Match(BaseModel):
    movement_id:int
    reason:str=Field(min_length=3,max_length=500)

def register(app,conn,require,audit,now):
    read=['admin','admin_unit','tu','principal']; write=['admin','admin_unit','tu']; approve=['admin','admin_unit']
    prefix='/api/v1/finance/'
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS finance_aid_policies(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),name TEXT NOT NULL,kind TEXT NOT NULL,mode TEXT NOT NULL,value INTEGER NOT NULL CHECK(value>0),criteria TEXT NOT NULL,active INTEGER NOT NULL,UNIQUE(unit_id,name));
        CREATE TABLE IF NOT EXISTS finance_aid_requests(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),invoice_id INTEGER NOT NULL REFERENCES invoices(id),policy_id INTEGER NOT NULL REFERENCES finance_aid_policies(id),policy_name TEXT NOT NULL,kind TEXT NOT NULL,mode TEXT NOT NULL,value INTEGER NOT NULL,criteria TEXT NOT NULL,evidence TEXT NOT NULL,amount INTEGER NOT NULL CHECK(amount>0),status TEXT NOT NULL DEFAULT 'pending',submitted_by INTEGER NOT NULL REFERENCES users(id),submitted_at TEXT NOT NULL,decided_by INTEGER REFERENCES users(id),decided_at TEXT,reason TEXT);
        CREATE UNIQUE INDEX IF NOT EXISTS finance_aid_one_open ON finance_aid_requests(invoice_id) WHERE status IN ('pending','approved');
        CREATE TABLE IF NOT EXISTS finance_statement_lines(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),channel TEXT NOT NULL,account TEXT NOT NULL,reference TEXT NOT NULL,posted_on TEXT NOT NULL,amount INTEGER NOT NULL CHECK(amount<>0),created_by INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL,UNIQUE(unit_id,channel,account,reference));
        CREATE TABLE IF NOT EXISTS finance_statement_matches(statement_id INTEGER PRIMARY KEY REFERENCES finance_statement_lines(id),movement_id INTEGER NOT NULL UNIQUE,actor_id INTEGER NOT NULL REFERENCES users(id),matched_at TEXT NOT NULL,reason TEXT NOT NULL);''')
    def scope(u,unit):
        if u['role']!='admin' and u['unit_id']!=unit:raise HTTPException(404,'Record not found')
    def row(c,table,id,u):
        r=c.execute('SELECT * FROM '+table+' WHERE id=?',(id,)).fetchone()
        if not r:raise HTTPException(404,'Record not found')
        scope(u,r['unit_id']);return r
    def list_rows(c,table,u):
        return [dict(r) for r in c.execute('SELECT * FROM '+table+('' if u['role']=='admin' else ' WHERE unit_id=?')+' ORDER BY id DESC LIMIT 500',() if u['role']=='admin' else (u['unit_id'],))]
    def check_policy(d):
        if not d.name.strip() or not d.criteria.strip() or (d.mode=='percent' and d.value>100):raise HTTPException(422,'Invalid policy')
    @app.get(prefix+'aid-policies')
    def policies(authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        with conn() as c:return list_rows(c,'finance_aid_policies',u)
    @app.post(prefix+'aid-policies')
    def create_policy(d:Policy,authorization:Optional[str]=Header(None)):
        u=require(authorization,approve);scope(u,d.unit_id);check_policy(d)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM units WHERE id=?',(d.unit_id,)).fetchone():raise HTTPException(422,'Invalid unit')
            if c.execute('SELECT 1 FROM finance_aid_policies WHERE unit_id=? AND name=?',(d.unit_id,d.name.strip())).fetchone():raise HTTPException(409,'Duplicate policy')
            i=c.execute('INSERT INTO finance_aid_policies(unit_id,name,kind,mode,value,criteria,active) VALUES(?,?,?,?,?,?,?)',(d.unit_id,d.name.strip(),d.kind,d.mode,d.value,d.criteria,int(d.active))).lastrowid;audit(c,u,'create','finance_aid_policy',i);return {'id':i}
    @app.put(prefix+'aid-policies/{id}')
    def update_policy(id:int,d:Policy,authorization:Optional[str]=Header(None)):
        u=require(authorization,approve);check_policy(d)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');p=row(c,'finance_aid_policies',id,u)
            if p['unit_id']!=d.unit_id:raise HTTPException(422,'Unit immutable')
            if c.execute('SELECT 1 FROM finance_aid_policies WHERE unit_id=? AND name=? AND id<>?',(d.unit_id,d.name.strip(),id)).fetchone():raise HTTPException(409,'Duplicate policy')
            c.execute('UPDATE finance_aid_policies SET name=?,kind=?,mode=?,value=?,criteria=?,active=? WHERE id=?',(d.name.strip(),d.kind,d.mode,d.value,d.criteria,int(d.active),id));audit(c,u,'update','finance_aid_policy',id);return {'id':id}
    def eligible(c,i):
        if i['discount'] or c.execute('SELECT 1 FROM payments WHERE invoice_id=?',(i['id'],)).fetchone() or c.execute('SELECT 1 FROM finance_installments WHERE invoice_id=?',(i['id'],)).fetchone():raise HTTPException(409,'Existing discount, payment or installment requires separate review')
    @app.get(prefix+'aid-requests')
    def requests(authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        with conn() as c:return list_rows(c,'finance_aid_requests',u)
    @app.post(prefix+'aid-requests')
    def submit(d:Aid,authorization:Optional[str]=Header(None)):
        u=require(authorization,write)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');p=row(c,'finance_aid_policies',d.policy_id,u);i=row(c,'invoices',d.invoice_id,u)
            if p['unit_id']!=i['unit_id'] or not p['active']:raise HTTPException(422,'Policy not applicable')
            eligible(c,i)
            if c.execute("SELECT 1 FROM finance_aid_requests WHERE invoice_id=? AND status IN ('pending','approved')",(i['id'],)).fetchone():raise HTTPException(409,'Existing request')
            amount=p['value'] if p['mode']=='fixed' else i['amount']*p['value']//100
            if not 0<amount<=i['amount']:raise HTTPException(422,'Invalid discount amount')
            rid=c.execute('INSERT INTO finance_aid_requests(unit_id,invoice_id,policy_id,policy_name,kind,mode,value,criteria,evidence,amount,submitted_by,submitted_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(i['unit_id'],i['id'],p['id'],p['name'],p['kind'],p['mode'],p['value'],p['criteria'],d.evidence,amount,u['id'],now())).lastrowid;audit(c,u,'submit','finance_aid_request',rid);return {'id':rid,'amount':amount,'status':'pending'}
    @app.post(prefix+'aid-requests/{id}/decision')
    def decide(id:int,d:Decision,authorization:Optional[str]=Header(None)):
        u=require(authorization,approve)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=row(c,'finance_aid_requests',id,u)
            if r['submitted_by']==u['id']:raise HTTPException(403,'Independent reviewer required')
            if r['status']!='pending':raise HTTPException(409,'Already decided')
            if d.decision=='approve':
                i=row(c,'invoices',r['invoice_id'],u);p=row(c,'finance_aid_policies',r['policy_id'],u);eligible(c,i)
                if not p['active'] or p['value']!=r['value'] or p['mode']!=r['mode'] or p['kind']!=r['kind'] or p['criteria']!=r['criteria'] or p['name']!=r['policy_name'] or r['amount']>i['amount']:raise HTTPException(409,'Policy changed; reject and resubmit')
                c.execute('UPDATE invoices SET discount=? WHERE id=?',(r['amount'],i['id']));c.execute('INSERT INTO finance_discount_history(invoice_id,old_amount,new_amount,reason,actor_id,at) VALUES(?,?,?,?,?,?)',(i['id'],i['discount'],r['amount'],d.reason,u['id'],now()))
            status='approved' if d.decision=='approve' else 'rejected'
            c.execute('UPDATE finance_aid_requests SET status=?,decided_by=?,decided_at=?,reason=? WHERE id=?',(status,u['id'],now(),d.reason,id));audit(c,u,status,'finance_aid_request',id);return {'id':id,'status':status}
    @app.get(prefix+'aid-report')
    def aid_report(authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        with conn() as c:return [dict(r) for r in c.execute("SELECT r.unit_id,r.kind,r.status,COUNT(*) request_count,SUM(r.amount) total FROM finance_aid_requests r "+('' if u['role']=='admin' else 'WHERE r.unit_id=? ')+'GROUP BY r.unit_id,r.kind,r.status',() if u['role']=='admin' else (u['unit_id'],))]
    @app.post(prefix+'statement-lines')
    def statement(d:Statement,authorization:Optional[str]=Header(None)):
        u=require(authorization,write);scope(u,d.unit_id)
        if not d.amount or not d.account.strip() or not d.reference.strip():raise HTTPException(422,'Invalid statement line')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM units WHERE id=?',(d.unit_id,)).fetchone():raise HTTPException(422,'Invalid unit')
            if c.execute('SELECT 1 FROM finance_statement_lines WHERE unit_id=? AND channel=? AND account=? AND reference=?',(d.unit_id,d.channel,d.account.strip(),d.reference.strip())).fetchone():raise HTTPException(409,'Duplicate statement reference')
            id=c.execute('INSERT INTO finance_statement_lines(unit_id,channel,account,reference,posted_on,amount,created_by,created_at) VALUES(?,?,?,?,?,?,?,?)',(d.unit_id,d.channel,d.account.strip(),d.reference.strip(),d.posted_on.isoformat(),d.amount,u['id'],now())).lastrowid;audit(c,u,'create','finance_statement_line',id);return {'id':id}
    @app.get(prefix+'statement-lines')
    def statements(authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        with conn() as c:return [dict(r) for r in c.execute('SELECT s.*,m.movement_id,m.matched_at FROM finance_statement_lines s LEFT JOIN finance_statement_matches m ON m.statement_id=s.id '+('' if u['role']=='admin' else 'WHERE s.unit_id=? ')+'ORDER BY s.id DESC LIMIT 500',() if u['role']=='admin' else (u['unit_id'],))]
    @app.post(prefix+'statement-lines/{id}/match')
    def match(id:int,d:Match,authorization:Optional[str]=Header(None)):
        u=require(authorization,approve)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');s=row(c,'finance_statement_lines',id,u)
            m=c.execute('SELECT * FROM finance_movements WHERE id=?',(d.movement_id,)).fetchone()
            if not m or m['unit_id']!=s['unit_id']:raise HTTPException(404,'Movement not found')
            if m['method']!=s['channel'] or m['amount']!=s['amount']:raise HTTPException(422,'Amount or channel mismatch')
            if c.execute('SELECT 1 FROM finance_statement_matches WHERE statement_id=? OR movement_id=?',(id,d.movement_id)).fetchone():raise HTTPException(409,'Already matched')
            c.execute('INSERT INTO finance_statement_matches VALUES(?,?,?,?,?)',(id,d.movement_id,u['id'],now(),d.reason));audit(c,u,'match','finance_statement_line',id);return {'id':id,'movement_id':d.movement_id}
    @app.get(prefix+'reconciliation')
    def reconciliation(starts:date,ends:date,authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        if starts>ends:raise HTTPException(422,'Invalid period')
        with conn() as c:
            args=[starts.isoformat(),ends.isoformat()];w='' if u['role']=='admin' else ' AND unit_id=?';args+=[] if u['role']=='admin' else [u['unit_id']]
            s=[dict(r) for r in c.execute('SELECT s.*,m.movement_id FROM finance_statement_lines s LEFT JOIN finance_statement_matches m ON m.statement_id=s.id WHERE posted_on BETWEEN ? AND ?'+w,args)]
            m=[dict(r) for r in c.execute("SELECT v.*,m.statement_id FROM finance_movements v LEFT JOIN finance_statement_matches m ON m.movement_id=v.id WHERE date(created_at,'+7 hours') BETWEEN ? AND ? AND method IN ('cash','bank_transfer')"+w,args)]
        return {'statement_total':sum(x['amount'] for x in s),'ledger_total':sum(x['amount'] for x in m),'difference':sum(x['amount'] for x in s)-sum(x['amount'] for x in m),'unmatched_statements':[x for x in s if x['movement_id'] is None],'unmatched_movements':[x for x in m if x['statement_id'] is None],'matched_statement_count':sum(x['movement_id'] is not None for x in s),'matched_movement_count':sum(x['statement_id'] is not None for x in m)}

    @app.get(prefix+'reconciliation.pdf')
    def reconciliation_pdf(starts:date,ends:date,authorization:Optional[str]=Header(None)):
        from finance_gateway import make_pdf
        r=reconciliation(starts,ends,authorization)
        return make_pdf('Ringkasan Rekonsiliasi', [('Periode',f'{starts} - {ends}'),('Mutasi (IDR)',r['statement_total']),('Ledger (IDR)',r['ledger_total']),('Selisih (IDR)',r['difference']),('Mutasi cocok',r['matched_statement_count']),('Mutasi belum cocok',len(r['unmatched_statements'])),('Ledger belum cocok',len(r['unmatched_movements']))],'reconciliation')
