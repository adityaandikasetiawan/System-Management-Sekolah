"""Asset loans and maintenance, with transactional exclusive reservations."""
import json
from datetime import date
from typing import Literal,Optional
from fastapi import Header,HTTPException,Query
from pydantic import BaseModel,Field
from library_circulation import today

class Submission(BaseModel):
    asset_id:int=Field(gt=0)
    kind:Literal['loan','preventive','corrective']
    description:str=Field(min_length=1,max_length=2000)
    due_on:date
class Decision(BaseModel):
    action:Literal['approve','reject','start','complete','cancel']
    reason:str=Field(min_length=1,max_length=500)
    employee_id:Optional[int]=Field(default=None,gt=0)
    condition:Optional[Literal['good','damaged','lost']]=None
    cost:int=Field(default=0,ge=0,le=10**14)

def register(app,conn,require,audit,now):
    p='/api/v1/asset-operations'; admins=['admin','admin_unit']; workers=admins+['principal','teacher','tu','staff','librarian','counselor']
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS asset_operations(id INTEGER PRIMARY KEY,asset_id INTEGER NOT NULL REFERENCES asset_register(id),unit_id INTEGER NOT NULL REFERENCES units(id),kind TEXT NOT NULL CHECK(kind IN('loan','preventive','corrective')),description TEXT NOT NULL,requester_id INTEGER NOT NULL REFERENCES users(id),employee_id INTEGER REFERENCES hr_directory_employees(id),due_on TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN('pending','approved','active','completed','rejected','cancelled')),condition_after TEXT,cost INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL,started_at TEXT,completed_at TEXT);
        CREATE UNIQUE INDEX IF NOT EXISTS asset_ops_exclusive ON asset_operations(asset_id) WHERE status IN('approved','active');
        CREATE TABLE IF NOT EXISTS asset_operation_events(id INTEGER PRIMARY KEY,operation_id INTEGER NOT NULL REFERENCES asset_operations(id),status TEXT NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS asset_ops_asset_guard BEFORE UPDATE ON asset_register WHEN EXISTS(SELECT 1 FROM asset_operations WHERE asset_id=OLD.id AND status IN('approved','active')) BEGIN SELECT RAISE(ABORT,'Asset has open operation'); END;
        CREATE TRIGGER IF NOT EXISTS asset_ops_employee_guard BEFORE UPDATE OF active,unit_id,user_id ON hr_directory_employees WHEN (NEW.active=0 OR NEW.unit_id<>OLD.unit_id OR NEW.user_id IS NOT OLD.user_id) AND EXISTS(SELECT 1 FROM asset_operations WHERE employee_id=OLD.id AND status IN('approved','active')) BEGIN SELECT RAISE(ABORT,'Employee has open asset operation'); END;''')
    def scope(u,uid):
        if u['role']!='admin' and u['unit_id']!=uid:raise HTTPException(403,'Unit scope')
    def employee(c,u):return c.execute('SELECT id FROM hr_directory_employees WHERE user_id=? AND unit_id=? AND active=1',(u['id'],u['unit_id'])).fetchone()
    def get(c,rid):
        r=c.execute('SELECT * FROM asset_operations WHERE id=?',(rid,)).fetchone()
        if not r:raise HTTPException(404,'Operation not found')
        return r
    def access(c,u,r):
        scope(u,r['unit_id']);e=employee(c,u)
        if u['role'] not in admins and (not e or (r['requester_id']!=u['id'] and r['employee_id']!=e['id'])):raise HTTPException(403,'Operation scope')
    def event(c,u,rid,status,reason):
        c.execute('INSERT INTO asset_operation_events(operation_id,status,reason,actor_id,created_at) VALUES(?,?,?,?,?)',(rid,status,reason,u['id'],now()));audit(c,u,status,'asset_operation',rid)
    @app.get(p+'/availability')
    def availability(unit_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,workers);scope(u,unit_id)
        with conn() as c:
            if u['role'] not in admins and not employee(c,u):raise HTTPException(403,'Active employee required')
            return [dict(r) for r in c.execute("SELECT a.id,a.code,a.name,a.condition,CASE WHEN a.condition='good' AND o.id IS NULL THEN 1 ELSE 0 END available,o.status operation_status FROM asset_register a LEFT JOIN asset_operations o ON o.asset_id=a.id AND o.status IN('approved','active') WHERE a.unit_id=? AND a.active=1 ORDER BY a.id LIMIT 500",(unit_id,))]
    @app.post(p+'/requests',status_code=201)
    def submit(d:Submission,authorization:Optional[str]=Header(None)):
        u=require(authorization,workers)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=c.execute('SELECT * FROM asset_register WHERE id=?',(d.asset_id,)).fetchone()
            if not a:raise HTTPException(404,'Asset not found')
            scope(u,a['unit_id']);e=employee(c,u)
            if u['role'] not in admins and not e:raise HTTPException(403,'Active employee required')
            if not a['active'] or a['condition']=='lost' or (d.kind=='loan' and a['condition']!='good') or not d.description.strip() or d.due_on<today():raise HTTPException(422,'Invalid request')
            i=c.execute('INSERT INTO asset_operations(asset_id,unit_id,kind,description,requester_id,employee_id,due_on,created_at) VALUES(?,?,?,?,?,?,?,?)',(a['id'],a['unit_id'],d.kind,d.description.strip(),u['id'],e['id'] if e and d.kind=='loan' else None,str(d.due_on),now())).lastrowid;event(c,u,i,'pending','Submitted');return {'id':i}
    @app.get(p+'/requests')
    def requests(unit_id:int,offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100),authorization:Optional[str]=Header(None)):
        u=require(authorization,workers);scope(u,unit_id)
        with conn() as c:
            sql='SELECT * FROM asset_operations WHERE unit_id=?';args=[unit_id]
            if u['role'] not in admins:
                e=employee(c,u)
                if not e:raise HTTPException(403,'Active employee required')
                sql+=' AND (requester_id=? OR employee_id=?)';args.extend([u['id'],e['id']])
            return [dict(r) for r in c.execute(sql+' ORDER BY id DESC LIMIT ? OFFSET ?',args+[limit,offset])]
    @app.post(p+'/requests/{rid}/decision')
    def decision(rid:int,d:Decision,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=get(c,rid);scope(u,r['unit_id']);a=c.execute('SELECT * FROM asset_register WHERE id=?',(r['asset_id'],)).fetchone();reason=d.reason.strip()
            if not reason:raise HTTPException(422,'Reason required')
            allowed={'pending':{'approve':'approved','reject':'rejected','cancel':'cancelled'},'approved':{'start':'active','cancel':'cancelled'},'active':{'complete':'completed'}}
            status=allowed.get(r['status'],{}).get(d.action)
            if not status:raise HTTPException(409,'Invalid transition')
            if d.action in ('approve','reject') and r['requester_id']==u['id']:raise HTTPException(403,'Independent review required')
            if d.action=='approve':
                if not a['active'] or a['unit_id']!=r['unit_id'] or a['condition']=='lost' or (r['kind']=='loan' and a['condition']!='good') or r['due_on']<str(today()):raise HTTPException(409,'Asset unavailable or request expired')
                if c.execute("SELECT 1 FROM asset_operations WHERE asset_id=? AND status IN('approved','active')",(a['id'],)).fetchone():raise HTTPException(409,'Asset reserved')
                eid=d.employee_id or r['employee_id']
                if not eid or not c.execute('SELECT 1 FROM hr_directory_employees WHERE id=? AND unit_id=? AND active=1',(eid,r['unit_id'])).fetchone():raise HTTPException(422,'Active employee in same unit required')
                if r['kind']=='loan' and r['employee_id'] and eid!=r['employee_id']:raise HTTPException(422,'Borrower immutable')
                c.execute('UPDATE asset_operations SET employee_id=? WHERE id=?',(eid,rid))
            if d.action=='start':
                if r['due_on']<str(today()):raise HTTPException(409,'Request expired')
                c.execute('UPDATE asset_operations SET started_at=? WHERE id=?',(now(),rid))
            if d.action=='complete':
                if d.condition is None or (r['kind']=='loan' and d.cost):raise HTTPException(422,'Return condition required; loan cost not supported')
                c.execute('UPDATE asset_operations SET status=?,condition_after=?,cost=?,completed_at=? WHERE id=?',(status,d.condition,d.cost,now(),rid))
                c.execute('UPDATE asset_register SET condition=? WHERE id=?',(d.condition,a['id']))
                snapshot=dict(c.execute('SELECT * FROM asset_register WHERE id=?',(a['id'],)).fetchone())
                c.execute('INSERT INTO asset_register_history(asset_id,unit_id,snapshot,reason,actor_id,created_at) VALUES(?,?,?,?,?,?)',(a['id'],a['unit_id'],json.dumps(snapshot),'Operation '+str(rid)+': '+reason,u['id'],now()))
            else:c.execute('UPDATE asset_operations SET status=? WHERE id=?',(status,rid))
            event(c,u,rid,status,reason);return {'id':rid,'status':status}
    @app.get(p+'/requests/{rid}/history')
    def history(rid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,workers)
        with conn() as c:
            r=get(c,rid);access(c,u,r);return [dict(x) for x in c.execute('SELECT * FROM asset_operation_events WHERE operation_id=? ORDER BY id',(rid,))]
