"""In-app inbox. Announcements remain authoritative in academic_calendar.
Future domain adapters may insert recipient-scoped events through enqueue().
"""
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Optional
from fastapi import Header, HTTPException, Response, Query
from pydantic import BaseModel
from student_notifications import projections
from employee_notifications import projections as employee_projections

ROLES=['admin','admin_unit','principal','teacher','tu','staff','student','parent','librarian','counselor']
CATEGORIES=('announcement','academic','finance','hr','operations','library','asset')
class Preferences(BaseModel):
    announcements: bool

def enqueue(c,recipient_id,unit_id,event_key,category,title,body,created_at):
    # Internal only. Domain adapters must validate object-level recipient eligibility.
    if category not in CATEGORIES[1:]:raise ValueError('Invalid category')
    c.execute('INSERT OR IGNORE INTO notification_events(recipient_id,unit_id,event_key,category,title,body,created_at) VALUES(?,?,?,?,?,?,?)',(recipient_id,unit_id,event_key,category,title,body,created_at))

def register(app,conn,require,now):
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS notification_events(id INTEGER PRIMARY KEY,recipient_id INTEGER NOT NULL REFERENCES users(id),unit_id INTEGER NOT NULL REFERENCES units(id),event_key TEXT NOT NULL,category TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,created_at TEXT NOT NULL,read_at TEXT,UNIQUE(recipient_id,event_key));
        CREATE INDEX IF NOT EXISTS notification_recipient_idx ON notification_events(recipient_id,unit_id,read_at,id);
        CREATE TABLE IF NOT EXISTS student_notification_reads(user_id INTEGER NOT NULL REFERENCES users(id),event_key TEXT NOT NULL,read_at TEXT NOT NULL,PRIMARY KEY(user_id,event_key));
        CREATE TABLE IF NOT EXISTS notification_preferences(user_id INTEGER PRIMARY KEY REFERENCES users(id),announcements INTEGER NOT NULL DEFAULT 1 CHECK(announcements IN (0,1)));''')
    def preference(c,u):
        r=c.execute('SELECT announcements FROM notification_preferences WHERE user_id=?',(u['id'],)).fetchone()
        return bool(r[0]) if r else True
    def inbox(c,u):
        day=str(datetime.now(ZoneInfo('Asia/Jakarta')).date())
        # Resolve membership every request; never use stored announcement recipients.
        if u['role']=='parent':
            units=[r[0] for r in c.execute("SELECT DISTINCT s.unit_id FROM guardian_students g JOIN students s ON s.id=g.student_id AND s.unit_id=g.unit_id WHERE g.user_id=? AND s.status='active'",(u['id'],))]
        elif u['role']=='student':
            units=[r[0] for r in c.execute("SELECT unit_id FROM students WHERE id=? AND unit_id=? AND status='active'",(u['student_id'],u['unit_id']))]
        else:units=[u['unit_id']]
        rows=[]
        if preference(c,u) and (units or u['role']=='admin'):
            for r in c.execute("SELECT e.id,e.unit_id,e.title,e.body,e.updated_at AS created_at,r.read_at,e.target FROM calendar_entries e LEFT JOIN calendar_entry_reads r ON r.entry_id=e.id AND r.user_id=? WHERE e.kind='announcement' AND e.status='published' AND e.starts<=? AND e.ends>=?",(u['id'],day,day)):
                if (r['target'] in ('all',u['role'])) and (u['role']=='admin' or r['unit_id'] is None or r['unit_id'] in units):
                    rows.append({k:r[k] for k in ('title','body','created_at','read_at')}|{'id':'a:'+str(r['id']),'category':'announcement'})
        # Until domain adapters are implemented, stored events are only supported for staff roles.
        # Student/parent object-level revalidation requires a domain-specific adapter.
        if u['role'] not in ('student','parent'):
            for r in c.execute('SELECT id,category,title,body,created_at,read_at FROM notification_events WHERE recipient_id=? AND unit_id=?',(u['id'],u['unit_id'])):
                rows.append(dict(r)|{'id':'e:'+str(r['id'])})
        rows.extend(projections(c,u,day))
        rows.extend(employee_projections(c,u,day))
        return sorted(rows,key=lambda r:(r['created_at'],r['id']),reverse=True)
    p='/api/v1/notifications'
    @app.get(p)
    def list_notifications(response:Response,offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100),unread_only:bool=False,authorization:Optional[str]=Header(None)):
        u=require(authorization,ROLES);response.headers['Cache-Control']='no-store'
        with conn() as c:
            c.execute('BEGIN');rows=inbox(c,u);unread=sum(r['read_at'] is None for r in rows)
            if unread_only:rows=[r for r in rows if r['read_at'] is None]
            return {'items':rows[offset:offset+limit],'total':len(rows),'unread':unread,'offset':offset,'limit':limit}
    def mark(c,u,r):
        prefix,n=r['id'].split(':',1)
        if prefix in ('d','h'):
            c.execute('INSERT OR IGNORE INTO student_notification_reads VALUES(?,?,?)',(u['id'],r['id'],now()));return
        n=int(n)
        if prefix=='a':c.execute('INSERT OR IGNORE INTO calendar_entry_reads VALUES(?,?,?)',(n,u['id'],now()))
        else:c.execute('UPDATE notification_events SET read_at=COALESCE(read_at,?) WHERE id=? AND recipient_id=?',(now(),n,u['id']))
    @app.post(p+'/read-all')
    def read_all(authorization:Optional[str]=Header(None)):
        u=require(authorization,ROLES)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');rows=[r for r in inbox(c,u) if r['read_at'] is None]
            for r in rows:mark(c,u,r)
            return {'marked':len(rows)}
    @app.post(p+'/{notification_id}/read')
    def read_one(notification_id:str,authorization:Optional[str]=Header(None)):
        u=require(authorization,ROLES)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=next((r for r in inbox(c,u) if r['id']==notification_id),None)
            if not r:raise HTTPException(404,'Notification unavailable')
            mark(c,u,r);return {'read':True}
    @app.get(p+'/preferences')
    def get_preferences(response:Response,authorization:Optional[str]=Header(None)):
        u=require(authorization,ROLES);response.headers['Cache-Control']='no-store'
        with conn() as c:return {'announcements':preference(c,u),'categories':CATEGORIES}
    @app.put(p+'/preferences')
    def update_preferences(data:Preferences,authorization:Optional[str]=Header(None)):
        u=require(authorization,ROLES)
        with conn() as c:
            c.execute('INSERT INTO notification_preferences VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET announcements=excluded.announcements',(u['id'],int(data.announcements)))
            return {'announcements':data.announcements}

    from notification_delivery import register as register_delivery
    register_delivery(app,conn,require,inbox)

    from whatsapp_delivery import register as register_wa
    register_wa(app,conn,require,inbox)
