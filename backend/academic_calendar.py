from datetime import date, datetime
from zoneinfo import ZoneInfo
from typing import Optional, Literal
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field

ROLES=['admin','admin_unit','principal','teacher','tu','student','parent','librarian','counselor','staff']
class Entry(BaseModel):
 unit_id: Optional[int]=None
 kind: Literal['event','announcement','holiday']='event'
 title: str=Field(min_length=1,max_length=150)
 body: str=Field(default='',max_length=4000)
 starts: date
 ends: date
 target: Literal['all','teacher','student','parent','staff','principal','tu','librarian','counselor']='all'
 status: Literal['draft','published','archived']='draft'

def register(app,conn,require,audit,now):
 with conn() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS calendar_entries(id INTEGER PRIMARY KEY,unit_id INTEGER REFERENCES units(id),kind TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,starts TEXT NOT NULL,ends TEXT NOT NULL,target TEXT NOT NULL,status TEXT NOT NULL,updated_at TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS calendar_entry_reads(entry_id INTEGER REFERENCES calendar_entries(id),user_id INTEGER REFERENCES users(id),read_at TEXT NOT NULL,PRIMARY KEY(entry_id,user_id));''')
 def scope(u,uid):
  if u['role']!='admin' and (uid is None or uid!=u['unit_id']):raise HTTPException(403,'Unit scope')
 def visible(c,u,r):
  if u['role']=='admin':return True
  if u['role']=='admin_unit':return r['unit_id'] in (None,u['unit_id']) and (r['unit_id'] is not None or r['status']=='published')
  if r['status']!='published' or r['target'] not in ('all',u['role']):return False
  if u['role']=='parent':
   return bool(c.execute('SELECT 1 FROM guardian_students g JOIN students s ON s.id=g.student_id WHERE g.user_id=? AND s.status=\'active\' AND (? IS NULL OR s.unit_id=?)',(u['id'],r['unit_id'],r['unit_id'])).fetchone())
  return r['unit_id'] is None or r['unit_id']==u['unit_id']
 def validate(c,u,d):
  scope(u,d.unit_id)
  if d.unit_id is not None and not c.execute('SELECT 1 FROM units WHERE id=?',(d.unit_id,)).fetchone():raise HTTPException(422,'Unknown unit')
  if d.ends<d.starts or (d.ends-d.starts).days>366 or not d.title.strip():raise HTTPException(422,'Invalid title or period')
 def get(c,eid):
  r=c.execute('SELECT * FROM calendar_entries WHERE id=?',(eid,)).fetchone()
  if not r:raise HTTPException(404,'Entry not found')
  return r
 p='/api/v1/academic-calendar'
 @app.get(p+'/entries')
 def entries(starts:date,ends:date,authorization:Optional[str]=Header(None)):
  u=require(authorization,ROLES)
  if ends<starts or (ends-starts).days>366:raise HTTPException(422,'Invalid period')
  with conn() as c:
   rows=c.execute('SELECT e.*,r.read_at FROM calendar_entries e LEFT JOIN calendar_entry_reads r ON r.entry_id=e.id AND r.user_id=? WHERE e.starts<=? AND e.ends>=? ORDER BY e.starts,e.id',(u['id'],str(ends),str(starts))).fetchall()
   today=str(datetime.now(ZoneInfo('Asia/Jakarta')).date())
   return [dict(r) for r in rows if visible(c,u,r) and (u['role'] in ('admin','admin_unit') or r['kind']!='announcement' or r['starts']<=today<=r['ends'])]
 @app.post(p+'/entries',status_code=201)
 def create(d:Entry,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit'])
  with conn() as c:
   validate(c,u,d);r=c.execute('INSERT INTO calendar_entries(unit_id,kind,title,body,starts,ends,target,status,updated_at) VALUES(?,?,?,?,?,?,?,?,?)',(d.unit_id,d.kind,d.title.strip(),d.body,str(d.starts),str(d.ends),d.target,d.status,now()));audit(c,u,'create','calendar_entry',r.lastrowid);return {'id':r.lastrowid}
 @app.put(p+'/entries/{eid}')
 def update(eid:int,d:Entry,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit'])
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');r=get(c,eid);scope(u,r['unit_id']);validate(c,u,d)
   if r['unit_id']!=d.unit_id:raise HTTPException(422,'Unit immutable')
   c.execute('UPDATE calendar_entries SET kind=?,title=?,body=?,starts=?,ends=?,target=?,status=?,updated_at=? WHERE id=?',(d.kind,d.title.strip(),d.body,str(d.starts),str(d.ends),d.target,d.status,now(),eid));c.execute('DELETE FROM calendar_entry_reads WHERE entry_id=?',(eid,));audit(c,u,'update','calendar_entry',eid);return {'id':eid}
 @app.post(p+'/entries/{eid}/read')
 def read(eid:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,ROLES)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');r=get(c,eid);today=str(datetime.now(ZoneInfo('Asia/Jakarta')).date())
   if not visible(c,u,r) or r['status']!='published' or r['kind']!='announcement' or not r['starts']<=today<=r['ends']:raise HTTPException(403,'Announcement unavailable')
   c.execute('INSERT OR IGNORE INTO calendar_entry_reads VALUES(?,?,?)',(eid,u['id'],now()));return {'read':True}
