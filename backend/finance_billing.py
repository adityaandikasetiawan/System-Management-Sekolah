"""Finance master and atomic billing. All amounts are integer IDR."""
from datetime import date
import json
from academic_teaching import school_today
from typing import Optional
from fastapi import Header, HTTPException, Query
from pydantic import BaseModel, Field

class Tariff(BaseModel):
    unit_id:int=Field(gt=0)
    year_id:int=Field(gt=0)
    class_id:int=Field(gt=0)
    fee_type:str=Field(min_length=1,max_length=80)
    amount:int=Field(gt=0,le=10**12,strict=True)
class TariffUpdate(BaseModel):
    amount:int=Field(gt=0,le=10**12,strict=True)
    active:bool

class Billing(BaseModel):
    tariff_id:int=Field(gt=0)
    period:str=Field(pattern=r'^\d{4}-(0[1-9]|1[0-2])$')
    due_date:date
    confirm:bool=False
class Discount(BaseModel):
    amount:int=Field(ge=0,le=10**12,strict=True)
    reason:str=Field(min_length=3,max_length=300)

def register(app,conn,require,audit,now):
    read=['admin','admin_unit','principal','tu']; write=['admin','admin_unit','tu']
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS finance_tariffs(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),year_id INTEGER NOT NULL REFERENCES academic_years(id),class_id INTEGER NOT NULL REFERENCES academic_classes(id),fee_type TEXT NOT NULL,amount INTEGER NOT NULL CHECK(amount>0),active INTEGER NOT NULL DEFAULT 1,UNIQUE(year_id,class_id,fee_type));
        CREATE TABLE IF NOT EXISTS finance_invoice_context(invoice_id INTEGER PRIMARY KEY REFERENCES invoices(id),tariff_id INTEGER NOT NULL REFERENCES finance_tariffs(id),class_id INTEGER NOT NULL REFERENCES academic_classes(id),year_id INTEGER NOT NULL REFERENCES academic_years(id));
        CREATE TABLE IF NOT EXISTS finance_discount_history(id INTEGER PRIMARY KEY,invoice_id INTEGER NOT NULL REFERENCES invoices(id),old_amount INTEGER NOT NULL,new_amount INTEGER NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),at TEXT NOT NULL);''')
        c.execute("CREATE TABLE IF NOT EXISTS finance_billing_runs(id INTEGER PRIMARY KEY, tariff_id INTEGER NOT NULL REFERENCES finance_tariffs(id), unit_id INTEGER NOT NULL REFERENCES units(id), actor_id INTEGER NOT NULL REFERENCES users(id), period TEXT NOT NULL, due_date TEXT NOT NULL, amount INTEGER NOT NULL, issued_count INTEGER NOT NULL, invoice_ids TEXT NOT NULL, approved_at TEXT NOT NULL)")
    def unit(u,uid):
        if u['role']!='admin' and u['unit_id']!=uid:raise HTTPException(403,'Wrong unit')
    @app.get('/api/v1/finance/tariffs')
    def tariffs(authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        with conn() as c:return [dict(r) for r in c.execute('SELECT * FROM finance_tariffs WHERE '+('1=1' if u['role']=='admin' else 'unit_id=?'),() if u['role']=='admin' else (u['unit_id'],))]
    @app.post('/api/v1/finance/tariffs')
    def create_tariff(data:Tariff,authorization:Optional[str]=Header(None)):
        u=require(authorization,write);unit(u,data.unit_id)
        fee=data.fee_type.strip()
        if not fee:raise HTTPException(422,'Empty fee type')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            y=c.execute('SELECT * FROM academic_years WHERE id=? AND unit_id=?',(data.year_id,data.unit_id)).fetchone()
            cl=c.execute('SELECT * FROM academic_classes WHERE id=? AND unit_id=?',(data.class_id,data.unit_id)).fetchone()
            if not y or not cl or cl['school_year']!=y['name']:raise HTTPException(422,'Invalid class/year/unit')
            if c.execute('SELECT 1 FROM finance_tariffs WHERE year_id=? AND class_id=? AND fee_type=?',(data.year_id,data.class_id,fee)).fetchone():raise HTTPException(409,'Duplicate tariff')
            r=c.execute('INSERT INTO finance_tariffs(unit_id,year_id,class_id,fee_type,amount) VALUES(?,?,?,?,?)',(data.unit_id,data.year_id,data.class_id,fee,data.amount));audit(c,u,'create','finance_tariff',r.lastrowid);return {'id':r.lastrowid}
    @app.patch('/api/v1/finance/tariffs/{tariff_id}')
    def update_tariff(tariff_id:int,data:TariffUpdate,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');t=c.execute('SELECT * FROM finance_tariffs WHERE id=?',(tariff_id,)).fetchone()
            if not t:raise HTTPException(404,'Tariff not found')
            unit(u,t['unit_id']);c.execute('UPDATE finance_tariffs SET amount=?,active=? WHERE id=?',(data.amount,int(data.active),tariff_id));audit(c,u,'update','finance_tariff',tariff_id)
            return {'id':tariff_id,'amount':data.amount,'active':data.active}
    @app.get('/api/v1/finance/billing-runs')
    def billing_runs(authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        with conn() as c:
            rows=c.execute('SELECT * FROM finance_billing_runs WHERE '+('1=1' if u['role']=='admin' else 'unit_id=?')+' ORDER BY id DESC LIMIT 500',() if u['role']=='admin' else (u['unit_id'],))
            return [dict(r)|{'invoice_ids':json.loads(r['invoice_ids'])} for r in rows]
    @app.post('/api/v1/finance/billing-run')
    def billing(data:Billing,authorization:Optional[str]=Header(None)):
        u=require(authorization,write)
        if data.confirm and u['role'] not in ('admin','admin_unit'):raise HTTPException(403,'Approval required')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            t=c.execute('SELECT t.*,y.starts,y.ends,y.active year_active,y.name school_year,cl.name class_name FROM finance_tariffs t JOIN academic_years y ON y.id=t.year_id JOIN academic_classes cl ON cl.id=t.class_id WHERE t.id=?',(data.tariff_id,)).fetchone()
            if not t:raise HTTPException(404,'Tariff not found')
            unit(u,t['unit_id'])
            row=c.execute('SELECT operational_active FROM units WHERE id=?',(t['unit_id'],)).fetchone()
            if row is not None and not row[0]:raise HTTPException(409,'Unit is operationally inactive')
            if c.execute('SELECT 1 FROM finance_fee_types WHERE unit_id=? AND name=?',(t['unit_id'],t['fee_type'])).fetchone():raise HTTPException(409,'Managed fee: use billing approval queue')
            if not t['active'] or not t['year_active'] or not t['starts']<=school_today().isoformat()<=t['ends'] or not t['starts'][:7]<=data.period<=t['ends'][:7] or not t['starts']<=data.due_date.isoformat()<=t['ends']:raise HTTPException(422,'Invalid billing period')
            if data.period!=school_today().strftime('%Y-%m'):raise HTTPException(422,'Billing uses current roster; historical or future periods require separate workflow')
            rows=c.execute('SELECT id FROM students WHERE unit_id=? AND class_name=? AND status=? ORDER BY id',(t['unit_id'],t['class_name'],'active')).fetchall()
            eligible=[]; skipped=[]
            for s in rows:
                if c.execute('SELECT 1 FROM invoices WHERE student_id=? AND period=? AND fee_type=?',(s['id'],data.period,t['fee_type'])).fetchone():skipped.append(s['id'])
                else:eligible.append(s['id'])
            run_id=None
            if data.confirm and eligible:
                ids=[]
                for sid in eligible:
                    r=c.execute('INSERT INTO invoices(student_id,period,fee_type,amount,discount,due_date,unit_id) VALUES(?,?,?,?,0,?,?)',(sid,data.period,t['fee_type'],t['amount'],data.due_date.isoformat(),t['unit_id']));c.execute('INSERT INTO finance_invoice_context VALUES(?,?,?,?)',(r.lastrowid,t['id'],t['class_id'],t['year_id']));audit(c,u,'create','invoice',r.lastrowid);ids.append(r.lastrowid)
                run=c.execute('INSERT INTO finance_billing_runs(tariff_id,unit_id,actor_id,period,due_date,amount,issued_count,invoice_ids,approved_at) VALUES(?,?,?,?,?,?,?,?,?)',(t['id'],t['unit_id'],u['id'],data.period,data.due_date.isoformat(),t['amount'],len(ids),json.dumps(ids),now()));run_id=run.lastrowid;audit(c,u,'approve','finance_billing_run',run_id)
            return {'run_id':run_id,'confirmed':data.confirm,'eligible':eligible,'skipped':skipped,'total':len(eligible)*t['amount']}
    @app.patch('/api/v1/finance/invoices/{invoice_id}/discount')
    def discount(invoice_id:int,data:Discount,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');i=c.execute('SELECT * FROM invoices WHERE id=?',(invoice_id,)).fetchone()
            if not i:raise HTTPException(404,'Invoice not found')
            unit(u,i['unit_id'])
            if c.execute("SELECT 1 FROM finance_aid_requests WHERE invoice_id=? AND status IN ('pending','approved')",(invoice_id,)).fetchone():raise HTTPException(409,'Managed aid request exists')
            if data.amount>i['amount']:raise HTTPException(422,'Discount exceeds amount')
            if c.execute('SELECT 1 FROM payments WHERE invoice_id=?',(invoice_id,)).fetchone():raise HTTPException(409,'Invoice has payments; adjustment requires separate workflow')
            if c.execute('SELECT 1 FROM finance_installments WHERE invoice_id=?',(invoice_id,)).fetchone():raise HTTPException(409,'Installment plan exists; discount requires separate workflow')
            c.execute('UPDATE invoices SET discount=? WHERE id=?',(data.amount,invoice_id));c.execute('INSERT INTO finance_discount_history(invoice_id,old_amount,new_amount,reason,actor_id,at) VALUES(?,?,?,?,?,?)',(invoice_id,i['discount'],data.amount,data.reason,u['id'],now()));audit(c,u,'discount','invoice',invoice_id);return {'id':invoice_id,'discount':data.amount}
    @app.get('/api/v1/finance/aging')
    def aging(authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        with conn() as c:
            rows=c.execute('SELECT i.*,COALESCE(SUM(p.amount),0) paid FROM invoices i LEFT JOIN finance_movements p ON p.invoice_id=i.id WHERE '+('1=1' if u['role']=='admin' else 'i.unit_id=?')+' GROUP BY i.id',() if u['role']=='admin' else (u['unit_id'],)).fetchall()
        result={'current':0,'1_30':0,'31_60':0,'61_90':0,'over_90':0,'invalid_due_date':0}
        for r in rows:
            bal=r['amount']-r['discount']-r['paid']
            if bal<=0:continue
            try:d=(school_today()-date.fromisoformat(r['due_date'])).days
            except ValueError:result['invalid_due_date']+=bal;continue
            result['current' if d<=0 else '1_30' if d<=30 else '31_60' if d<=60 else '61_90' if d<=90 else 'over_90']+=bal
        return result
