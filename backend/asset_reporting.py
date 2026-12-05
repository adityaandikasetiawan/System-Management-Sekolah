"""Asset reports and independent physical inventory review. No automatic master mutation."""
import json
from io import BytesIO
from typing import Optional,Literal
from datetime import date,datetime,timedelta,timezone
from fastapi import Header,HTTPException,Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,Field
from openpyxl import Workbook
from library_circulation import today

class Count(BaseModel):
    unit_id:int=Field(gt=0)
    name:str=Field(min_length=1,max_length=150)
class Observation(BaseModel):
    condition:Literal['good','damaged','lost','not_found']
    room_id:Optional[int]=Field(default=None,gt=0)
    note:str=Field(default='',max_length=500)
class Review(BaseModel):
    action:Literal['approve','cancel']
    reason:str=Field(min_length=1,max_length=500)

def register(app,conn,require,audit,now):
    p='/api/v1/asset-reporting'; admins=['admin','admin_unit']; readers=admins+['principal','tu']
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS asset_counts(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),name TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'open' CHECK(status IN('open','approved','cancelled')),created_by INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL,reviewed_by INTEGER REFERENCES users(id),reviewed_at TEXT,reason TEXT);
        CREATE UNIQUE INDEX IF NOT EXISTS asset_count_open ON asset_counts(unit_id) WHERE status='open';
        CREATE TABLE IF NOT EXISTS asset_count_items(count_id INTEGER NOT NULL REFERENCES asset_counts(id),asset_id INTEGER NOT NULL REFERENCES asset_register(id),snapshot TEXT NOT NULL,condition_seen TEXT,room_seen INTEGER REFERENCES academic_rooms(id),note TEXT,observed_by INTEGER REFERENCES users(id),observed_at TEXT,PRIMARY KEY(count_id,asset_id));''')
    def scope(u,uid):
        if u['role']!='admin' and u['unit_id']!=uid:raise HTTPException(403,'Unit scope')
    def count(c,u,cid):
        r=c.execute('SELECT * FROM asset_counts WHERE id=?',(cid,)).fetchone()
        if not r:raise HTTPException(404,'Count not found')
        scope(u,r['unit_id']);return r
    def rows(c,sql,args):
        r=[dict(x) for x in c.execute(sql+' LIMIT 10001',args)]
        if len(r)>10000:raise HTTPException(422,'Report exceeds 10000 rows')
        return r
    def report(u,uid,starts,ends):
        scope(u,uid)
        if ends<starts or (ends-starts).days>366:raise HTTPException(422,'Invalid period')
        with conn() as c:
            c.execute('BEGIN')
            if not c.execute('SELECT 1 FROM units WHERE id=?',(uid,)).fetchone():raise HTTPException(404,'Unit not found')
            assets=rows(c,"SELECT a.id,a.code,a.name,a.condition,a.active,a.ownership,a.acquisition_cost,k.name category,r.name room FROM asset_register a JOIN asset_categories k ON k.id=a.category_id LEFT JOIN academic_rooms r ON r.id=a.room_id WHERE a.unit_id=? ORDER BY a.id",(uid,))
            ops=rows(c,"SELECT o.id,o.asset_id,a.code,o.kind,o.status,o.due_on,o.created_at,o.completed_at,o.cost,CASE WHEN o.kind='loan' AND o.status='active' AND o.due_on<? THEN 1 ELSE 0 END overdue FROM asset_operations o JOIN asset_register a ON a.id=o.asset_id WHERE o.unit_id=? AND date(o.created_at,'+7 hours')<=? AND (o.completed_at IS NULL OR date(o.completed_at,'+7 hours')>=?) ORDER BY o.id",(str(today()),uid,str(ends),str(starts)))
            active=[a for a in assets if a['active']]; summary={'active_assets':len(active),'archived_assets':len(assets)-len(active),'acquisition_cost_active':sum(a['acquisition_cost'] for a in active),'maintenance_cost_completed_in_period':sum(o['cost'] for o in ops if o['kind']!='loan' and o['status']=='completed' and starts<=datetime.fromisoformat(o['completed_at']).astimezone(timezone(timedelta(hours=7))).date()<=ends),'overdue_active_loans_in_selection':sum(o['overdue'] for o in ops)}
            for field in ('category','room','condition'):
                groups={}
                for a in active:
                    k=a[field] or 'Unassigned';groups[k]=groups.get(k,0)+1
                summary['by_'+field]=groups
            return {'assets':assets,'operations':ops,'summary':summary}
    @app.get(p+'/units/{uid}/report')
    def get_report(uid:int,starts:date,ends:date,authorization:Optional[str]=Header(None)):
        return report(require(authorization,readers),uid,starts,ends)
    @app.get(p+'/units/{uid}/report.xlsx')
    def export(uid:int,starts:date,ends:date,authorization:Optional[str]=Header(None)):
        d=report(require(authorization,readers),uid,starts,ends);w=Workbook();w.remove(w.active)
        for name,data in [('Assets',d['assets']),('Operations',d['operations']),('Summary',[{'metric':k,'value':json.dumps(v,ensure_ascii=False) if isinstance(v,dict) else v} for k,v in d['summary'].items()])]:
            s=w.create_sheet(name)
            if data:
                keys=list(data[0]);s.append(keys)
                for r in data:
                    s.append([r[k] for k in keys])
                    for cell in s[s.max_row]:
                        if isinstance(cell.value,str):cell.data_type='s'
                s.auto_filter.ref=s.dimensions;s.freeze_panes='A2'
        buf=BytesIO();w.save(buf);buf.seek(0);return StreamingResponse(buf,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="asset-report.xlsx"','Cache-Control':'no-store'})
    @app.post(p+'/counts',status_code=201)
    def create(d:Count,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);scope(u,d.unit_id)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if not d.name.strip():raise HTTPException(422,'Name required')
            if c.execute("SELECT 1 FROM asset_counts WHERE unit_id=? AND status='open'",(d.unit_id,)).fetchone():raise HTTPException(409,'Open count exists')
            items=rows(c,'SELECT * FROM asset_register WHERE unit_id=? AND active=1 ORDER BY id',(d.unit_id,))
            if not items:raise HTTPException(422,'No active assets')
            cid=c.execute('INSERT INTO asset_counts(unit_id,name,created_by,created_at) VALUES(?,?,?,?)',(d.unit_id,d.name.strip(),u['id'],now())).lastrowid
            c.executemany('INSERT INTO asset_count_items(count_id,asset_id,snapshot) VALUES(?,?,?)',[(cid,r['id'],json.dumps(r)) for r in items]);audit(c,u,'create','asset_count',cid);return {'id':cid,'items':len(items)}
    @app.get(p+'/counts')
    def counts(unit_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,readers);scope(u,unit_id)
        with conn() as c:return [dict(r) for r in c.execute('SELECT * FROM asset_counts WHERE unit_id=? ORDER BY id DESC LIMIT 100',(unit_id,))]
    @app.get(p+'/counts/{cid}/items')
    def items(cid:int,offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=100),authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        with conn() as c:
            count(c,u,cid);out=[]
            for r in c.execute('SELECT * FROM asset_count_items WHERE count_id=? ORDER BY asset_id LIMIT ? OFFSET ?',(cid,limit,offset)):
                d=dict(r);s=json.loads(d.pop('snapshot'));d.update(code=s['code'],name=s['name'],expected_condition=s['condition'],expected_room=s['room_id'],discrepancy=None if d['condition_seen'] is None else d['condition_seen']!=s['condition'] or d['room_seen']!=s['room_id']);out.append(d)
            return out
    @app.put(p+'/counts/{cid}/items/{aid}')
    def observe(cid:int,aid:int,d:Observation,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=count(c,u,cid)
            if r['status']!='open':raise HTTPException(409,'Count closed')
            if d.condition=='not_found' and d.room_id is not None:raise HTTPException(422,'Not found has no observed room')
            if d.room_id is not None and not c.execute('SELECT 1 FROM academic_rooms WHERE id=? AND unit_id=? AND active=1',(d.room_id,r['unit_id'])).fetchone():raise HTTPException(422,'Invalid room')
            changed=c.execute('UPDATE asset_count_items SET condition_seen=?,room_seen=?,note=?,observed_by=?,observed_at=? WHERE count_id=? AND asset_id=?',(d.condition,d.room_id,d.note,u['id'],now(),cid,aid)).rowcount
            if not changed:raise HTTPException(404,'Asset not in snapshot')
            audit(c,u,'observe','asset_count',cid);return {'id':aid}
    @app.post(p+'/counts/{cid}/review')
    def review(cid:int,d:Review,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=count(c,u,cid)
            if r['status']!='open':raise HTTPException(409,'Count closed')
            if not d.reason.strip():raise HTTPException(422,'Reason required')
            if d.action=='approve':
                if r['created_by']==u['id'] or c.execute('SELECT 1 FROM asset_count_items WHERE count_id=? AND observed_by=?',(cid,u['id'])).fetchone():raise HTTPException(403,'Independent reviewer required')
                if c.execute('SELECT 1 FROM asset_count_items WHERE count_id=? AND condition_seen IS NULL',(cid,)).fetchone():raise HTTPException(409,'Incomplete observations')
            status='approved' if d.action=='approve' else 'cancelled';c.execute('UPDATE asset_counts SET status=?,reviewed_by=?,reviewed_at=?,reason=? WHERE id=?',(status,u['id'],now(),d.reason.strip(),cid));audit(c,u,status,'asset_count',cid);return {'id':cid,'status':status}
