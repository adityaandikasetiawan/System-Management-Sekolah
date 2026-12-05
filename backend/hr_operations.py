"""Unit-scoped operational requests and HR reports (development)."""
from datetime import date
from typing import Literal, Optional
from io import BytesIO
from fastapi import Header, HTTPException, Query, Response
from pydantic import BaseModel, Field
from openpyxl import Workbook

class Category(BaseModel):
    unit_id:int=Field(gt=0)
    name:str=Field(min_length=1,max_length=100)
class Submission(BaseModel):
    unit_id:int=Field(gt=0)
    category_id:int=Field(gt=0)
    title:str=Field(min_length=1,max_length=150)
    description:str=Field(min_length=1,max_length=2000)
class Decision(BaseModel):
    action:Literal['approve','reject','assign','complete','cancel']
    reason:str=Field(min_length=1,max_length=500)
    employee_id:Optional[int]=None
    due_on:Optional[date]=None

def register(app,conn,require,audit,now):
    p='/api/v1/hr-operations'; admins=['admin','admin_unit']; workers=admins+['teacher','principal','tu','staff','librarian','counselor']
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS hr_ops_categories(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),name TEXT NOT NULL COLLATE NOCASE,UNIQUE(unit_id,name));
        CREATE TABLE IF NOT EXISTS hr_ops_requests(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),category_id INTEGER NOT NULL REFERENCES hr_ops_categories(id),title TEXT NOT NULL,description TEXT NOT NULL,requester_id INTEGER NOT NULL REFERENCES users(id),status TEXT NOT NULL DEFAULT 'pending',employee_id INTEGER REFERENCES hr_directory_employees(id),due_on TEXT,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS hr_ops_events(id INTEGER PRIMARY KEY,request_id INTEGER NOT NULL REFERENCES hr_ops_requests(id),status TEXT NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),employee_id INTEGER,due_on TEXT,created_at TEXT NOT NULL);''')
    def scope(u,uid):
        if u['role']!='admin' and u['unit_id']!=uid:raise HTTPException(403,'Unit scope')
    def linked(c,u):
        return c.execute('SELECT id FROM hr_directory_employees WHERE user_id=? AND unit_id=? AND active=1',(u['id'],u['unit_id'])).fetchone()
    def access(c,u,r):
        scope(u,r['unit_id']); e=linked(c,u)
        if u['role'] not in admins and (not e or (r['requester_id']!=u['id'] and r['employee_id']!=e['id'])):raise HTTPException(403,'Request scope')
    def get(c,rid):
        r=c.execute('SELECT * FROM hr_ops_requests WHERE id=?',(rid,)).fetchone()
        if not r:raise HTTPException(404,'Request not found')
        return r
    def event(c,u,rid,status,reason):
        r=get(c,rid);c.execute('INSERT INTO hr_ops_events(request_id,status,reason,actor_id,employee_id,due_on,created_at) VALUES(?,?,?,?,?,?,?)',(rid,status,reason,u['id'],r['employee_id'],r['due_on'],now()));audit(c,u,status,'hr_ops_request',rid)
    @app.get(p+'/categories')
    def categories(unit_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,workers);scope(u,unit_id)
        with conn() as c:return [dict(r) for r in c.execute('SELECT * FROM hr_ops_categories WHERE unit_id=? ORDER BY name',(unit_id,))]
    @app.post(p+'/categories',status_code=201)
    def create_category(d:Category,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);scope(u,d.unit_id)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if not d.name.strip() or not c.execute('SELECT 1 FROM units WHERE id=?',(d.unit_id,)).fetchone():raise HTTPException(422,'Invalid category')
            if c.execute('SELECT 1 FROM hr_ops_categories WHERE unit_id=? AND name=?',(d.unit_id,d.name.strip())).fetchone():raise HTTPException(409,'Duplicate category')
            i=c.execute('INSERT INTO hr_ops_categories(unit_id,name) VALUES(?,?)',(d.unit_id,d.name.strip())).lastrowid;audit(c,u,'create','hr_ops_category',i);return {'id':i}
    @app.post(p+'/requests',status_code=201)
    def submit(d:Submission,authorization:Optional[str]=Header(None)):
        u=require(authorization,workers);scope(u,d.unit_id)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if u['role'] not in admins and not linked(c,u):raise HTTPException(403,'Active employee required')
            if not d.title.strip() or not d.description.strip() or not c.execute('SELECT 1 FROM hr_ops_categories WHERE id=? AND unit_id=?',(d.category_id,d.unit_id)).fetchone():raise HTTPException(422,'Invalid request')
            i=c.execute('INSERT INTO hr_ops_requests(unit_id,category_id,title,description,requester_id,created_at) VALUES(?,?,?,?,?,?)',(d.unit_id,d.category_id,d.title.strip(),d.description.strip(),u['id'],now())).lastrowid;event(c,u,i,'pending','Submitted');return {'id':i}
    @app.get(p+'/requests')
    def requests(unit_id:int,offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100),authorization:Optional[str]=Header(None)):
        u=require(authorization,workers);scope(u,unit_id)
        with conn() as c:
            sql='SELECT * FROM hr_ops_requests WHERE unit_id=?';args=[unit_id]
            if u['role'] not in admins:
                e=linked(c,u)
                if not e:raise HTTPException(403,'Active employee required')
                sql+=' AND (requester_id=? OR employee_id=?)';args.extend([u['id'],e['id']])
            return [dict(r) for r in c.execute(sql+' ORDER BY id DESC LIMIT ? OFFSET ?',args+[limit,offset])]
    @app.post(p+'/requests/{rid}/decision')
    def decide(rid:int,d:Decision,authorization:Optional[str]=Header(None)):
        u=require(authorization,workers)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=get(c,rid);access(c,u,r)
            if not d.reason.strip():raise HTTPException(422,'Reason required')
            if d.action!='complete' and u['role'] not in admins:raise HTTPException(403,'Admin required')
            if d.action in ('approve','reject') and r['requester_id']==u['id']:raise HTTPException(403,'Independent review required')
            transitions={'approve':('pending','approved'),'reject':('pending','rejected'),'assign':('approved','assigned'),'complete':('assigned','completed')}
            if d.action=='cancel':
                if r['status'] not in ('pending','approved','assigned'):raise HTTPException(409,'Invalid transition')
                status='cancelled'
            else:
                old,status=transitions[d.action]
                if r['status']!=old:raise HTTPException(409,'Invalid transition')
            if d.action=='assign':
                from zoneinfo import ZoneInfo
                from datetime import datetime
                if not d.due_on or d.due_on<datetime.now(ZoneInfo('Asia/Jakarta')).date() or not c.execute('SELECT 1 FROM hr_directory_employees WHERE id=? AND unit_id=? AND active=1',(d.employee_id,r['unit_id'])).fetchone():raise HTTPException(422,'Invalid assignee or deadline')
                c.execute('UPDATE hr_ops_requests SET employee_id=?,due_on=? WHERE id=?',(d.employee_id,str(d.due_on),rid))
            if d.action=='complete' and u['role'] not in admins:
                e=linked(c,u)
                if not e or e['id']!=r['employee_id']:raise HTTPException(403,'Assigned employee required')
            c.execute('UPDATE hr_ops_requests SET status=? WHERE id=?',(status,rid));event(c,u,rid,status,d.reason.strip());return {'id':rid,'status':status}
    @app.get(p+'/requests/{rid}/history')
    def history(rid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,workers)
        with conn() as c:
            access(c,u,get(c,rid));return [dict(r) for r in c.execute('SELECT * FROM hr_ops_events WHERE request_id=? ORDER BY id',(rid,))]
    def report_data(u,uid,starts,ends):
        scope(u,uid)
        if ends<starts or (ends-starts).days>366:raise HTTPException(422,'Invalid period')
        a,b=str(starts),str(ends)
        with conn() as c:
            queries={
                'Employees':('SELECT id,employee_no,name,employment,active,joined_on FROM hr_directory_employees WHERE unit_id=?',(uid,)),
                'Attendance':('SELECT employee_id,day,check_in,check_out,late_minutes FROM hr_time_records WHERE unit_id=? AND day BETWEEN ? AND ?',(uid,a,b)),
                'Summary':('SELECT employee_id,COUNT(*) recorded_days,SUM(CASE WHEN late_minutes>0 THEN 1 ELSE 0 END) late_days,SUM(late_minutes) late_minutes FROM hr_time_records WHERE unit_id=? AND day BETWEEN ? AND ? GROUP BY employee_id',(uid,a,b)),
                'Leaves':('SELECT employee_id,kind,starts,ends,days,status FROM hr_leave_requests WHERE unit_id=? AND starts<=? AND ends>=?',(uid,b,a)),
                'Contracts':('SELECT employee_id,reference,starts,ends FROM hr_contracts WHERE unit_id=? AND starts<=? AND ends>=?',(uid,b,a))}
            result={}
            for k,(sql,args) in queries.items():
                rows=c.execute(sql+' LIMIT 10001',args).fetchall()
                if len(rows)>10000:raise HTTPException(422,'Report too large; narrow period')
                result[k]=[dict(r) for r in rows]
            return result
    @app.get(p+'/units/{uid}/report')
    def report(uid:int,starts:date,ends:date,authorization:Optional[str]=Header(None)):
        return report_data(require(authorization,admins),uid,starts,ends)
    @app.get(p+'/units/{uid}/report.xlsx')
    def export(uid:int,starts:date,ends:date,authorization:Optional[str]=Header(None)):
        data=report_data(require(authorization,admins),uid,starts,ends);wb=Workbook();wb.remove(wb.active)
        for name,rows in data.items():
            ws=wb.create_sheet(name)
            if rows:
                ws.append(list(rows[0]))
                for r in rows:
                    ws.append(list(r.values()))
                    for cell in ws[ws.max_row]:
                        if isinstance(cell.value,str):cell.data_type='s'
                ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
        buf=BytesIO();wb.save(buf);return Response(buf.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="hr-report.xlsx"','Cache-Control':'no-store'})
