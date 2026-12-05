"""Scoped account catalog, atomic statement import and reversible matching."""
from datetime import date
from typing import Literal,Optional
from fastapi import Header,HTTPException,Request
from pydantic import BaseModel,Field
from finance_aid import Statement
class Account(BaseModel):
    unit_id:int=Field(gt=0)
    channel:Literal['cash','bank_transfer']
    name:str=Field(min_length=1,max_length=100)
    active:bool=True
class ImportRow(BaseModel):
    reference:str=Field(min_length=1,max_length=100)
    posted_on:date
    amount:int=Field(strict=True,ge=-10**12,le=10**12)
class ImportBatch(BaseModel):
    account_id:int
    rows:list[ImportRow]=Field(min_length=1,max_length=500)
class Reason(BaseModel):
    reason:str=Field(min_length=3,max_length=500)
def register(app,conn,require,audit,now):
    staff=['admin','admin_unit','tu','principal']; admin=staff[:2]; writer=staff[:3]; base='/api/v1/finance/'
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS finance_accounts(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),channel TEXT NOT NULL,name TEXT NOT NULL,active INTEGER NOT NULL,UNIQUE(unit_id,channel,name));
        CREATE TABLE IF NOT EXISTS finance_unmatch_history(id INTEGER PRIMARY KEY,statement_id INTEGER NOT NULL REFERENCES finance_statement_lines(id),movement_id INTEGER NOT NULL,matched_by INTEGER NOT NULL,matched_at TEXT NOT NULL,unmatched_by INTEGER NOT NULL REFERENCES users(id),unmatched_at TEXT NOT NULL,reason TEXT NOT NULL);''')
    def scope(u,unit):
        if u['role']!='admin' and u['unit_id']!=unit:raise HTTPException(404,'Not found')
    @app.get(base+'accounts')
    def accounts(authorization:Optional[str]=Header(None)):
        u=require(authorization,staff)
        with conn() as c:return [dict(r) for r in c.execute('SELECT * FROM finance_accounts'+('' if u['role']=='admin' else ' WHERE unit_id=?')+' ORDER BY id',() if u['role']=='admin' else (u['unit_id'],))]
    @app.post(base+'accounts')
    def create(d:Account,authorization:Optional[str]=Header(None)):
        u=require(authorization,admin);scope(u,d.unit_id)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if not d.name.strip() or not c.execute('SELECT 1 FROM units WHERE id=?',(d.unit_id,)).fetchone():raise HTTPException(422,'Invalid account')
            if c.execute('SELECT 1 FROM finance_accounts WHERE unit_id=? AND channel=? AND name=?',(d.unit_id,d.channel,d.name.strip())).fetchone():raise HTTPException(409,'Duplicate account')
            i=c.execute('INSERT INTO finance_accounts(unit_id,channel,name,active) VALUES(?,?,?,?)',(d.unit_id,d.channel,d.name.strip(),int(d.active))).lastrowid;audit(c,u,'create','finance_account',i);return {'id':i}
    @app.put(base+'accounts/{id}/active')
    def active(id:int,active:bool,authorization:Optional[str]=Header(None)):
        u=require(authorization,admin)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=c.execute('SELECT * FROM finance_accounts WHERE id=?',(id,)).fetchone()
            if not a:raise HTTPException(404,'Not found')
            scope(u,a['unit_id']);c.execute('UPDATE finance_accounts SET active=? WHERE id=?',(int(active),id));audit(c,u,'set_active','finance_account',id);return {'id':id,'active':active}
    @app.post(base+'statement-import')
    def upload(d:ImportBatch,authorization:Optional[str]=Header(None)):
        u=require(authorization,writer)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=c.execute('SELECT * FROM finance_accounts WHERE id=?',(d.account_id,)).fetchone()
            if not a:raise HTTPException(404,'Not found')
            scope(u,a['unit_id'])
            if not a['active']:raise HTTPException(409,'Inactive account')
            ids=[]
            for r in d.rows:
                ref=r.reference.strip()
                if not ref or not r.amount:raise HTTPException(422,'Invalid statement row')
                if c.execute('SELECT 1 FROM finance_statement_lines WHERE unit_id=? AND channel=? AND account=? AND reference=?',(a['unit_id'],a['channel'],a['name'],ref)).fetchone():raise HTTPException(409,'Duplicate reference: '+ref)
                i=c.execute('INSERT INTO finance_statement_lines(unit_id,channel,account,reference,posted_on,amount,created_by,created_at) VALUES(?,?,?,?,?,?,?,?)',(a['unit_id'],a['channel'],a['name'],ref,r.posted_on.isoformat(),r.amount,u['id'],now())).lastrowid;ids.append(i);audit(c,u,'import','finance_statement_line',i)
            return {'ids':ids,'count':len(ids)}
    @app.post(base+'statement-lines/{id}/unmatch')
    def unmatch(id:int,d:Reason,authorization:Optional[str]=Header(None)):
        u=require(authorization,admin)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');s=c.execute('SELECT * FROM finance_statement_lines WHERE id=?',(id,)).fetchone()
            if not s:raise HTTPException(404,'Not found')
            scope(u,s['unit_id']);m=c.execute('SELECT * FROM finance_statement_matches WHERE statement_id=?',(id,)).fetchone()
            if not m:raise HTTPException(409,'Not matched')
            c.execute('INSERT INTO finance_unmatch_history(statement_id,movement_id,matched_by,matched_at,unmatched_by,unmatched_at,reason) VALUES(?,?,?,?,?,?,?)',(id,m['movement_id'],m['actor_id'],m['matched_at'],u['id'],now(),d.reason));c.execute('DELETE FROM finance_statement_matches WHERE statement_id=?',(id,));audit(c,u,'unmatch','finance_statement_line',id);return {'id':id,'status':'unmatched'}

    @app.post(base+'statement-import.xlsx')
    async def upload_xlsx(account_id:int,request:Request,authorization:Optional[str]=Header(None)):
        from io import BytesIO
        from zipfile import ZipFile
        from openpyxl import load_workbook
        from datetime import datetime
        require(authorization,writer)
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>200000:raise HTTPException(413,'Maximum 200 KB')
            raw.extend(chunk)
        try:
            with ZipFile(BytesIO(raw)) as z:
                if len(z.infolist())>100 or sum(x.file_size for x in z.infolist())>5000000:raise ValueError('Workbook too large')
            wb=load_workbook(BytesIO(raw),read_only=True,data_only=False,keep_links=False)
            try:
                ws=wb.active
                if ws.max_row is None or ws.max_row>501 or ws.max_column!=3:raise ValueError('Invalid dimensions')
                it=ws.iter_rows(values_only=True)
                if tuple(next(it))!=('reference','posted_on','amount'):raise ValueError('Invalid header')
                rows=[]
                for ref,dt,amount in it:
                    if not isinstance(ref,str) or ref.startswith('=') or type(amount) is not int:raise ValueError('Invalid row')
                    rows.append(ImportRow(reference=ref,posted_on=dt.date() if isinstance(dt,datetime) else dt,amount=amount))
                batch=ImportBatch(account_id=account_id,rows=rows)
            finally:wb.close()
        except Exception:raise HTTPException(422,'Invalid XLSX: reference, posted_on, amount; max 500 rows')
        return upload(batch,authorization)
