"""Unit-scoped discipline records; points count only after independent approval."""
from datetime import date
from typing import Optional, Literal
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field
from library_circulation import today
BASE='/api/v1/discipline/'
MANAGE=['admin','admin_unit','counselor']
class Kind(BaseModel):
 unit_id:int
 category:str=Field(min_length=1,max_length=80)
 name:str=Field(min_length=1,max_length=120)
 points:int=Field(ge=1,le=1000)
 severity:Literal['minor','moderate','major']='minor'
 active:bool=True
class Incident(BaseModel):
 student_id:int
 kind_id:int
 occurred_on:date
 description:str=Field(min_length=1,max_length=2000)
class Decision(BaseModel):
 action:Literal['approve','reject','void']
 reason:str=Field(min_length=1,max_length=500)
def register(app,conn,require,audit,now,own_student):
 with conn() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS discipline_kinds(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),category TEXT NOT NULL,name TEXT NOT NULL COLLATE NOCASE,points INTEGER NOT NULL CHECK(points BETWEEN 1 AND 1000),severity TEXT NOT NULL,active INTEGER NOT NULL,UNIQUE(unit_id,name));
CREATE TABLE IF NOT EXISTS discipline_records(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),student_id INTEGER NOT NULL REFERENCES students(id),kind_id INTEGER NOT NULL REFERENCES discipline_kinds(id),kind_name TEXT NOT NULL,category TEXT NOT NULL,severity TEXT NOT NULL,points INTEGER NOT NULL,occurred_on TEXT NOT NULL,description TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected','void')),created_by INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS discipline_events(id INTEGER PRIMARY KEY,record_id INTEGER NOT NULL REFERENCES discipline_records(id),action TEXT NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);''')
 def scope(u,uid):
  if u['role']!='admin' and u['unit_id']!=uid:raise HTTPException(403,'Unit forbidden')
 def text(v):
  if not v.strip():raise HTTPException(422,'Blank text')
  return v.strip()
 @app.get(BASE+'kinds')
 def kinds(unit_id:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,MANAGE+['teacher']);scope(u,unit_id)
  with conn() as c:return [dict(r) for r in c.execute('SELECT * FROM discipline_kinds WHERE unit_id=? ORDER BY name',(unit_id,))]
 @app.post(BASE+'kinds',status_code=201)
 def create_kind(d:Kind,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit']);scope(u,d.unit_id)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE')
   if not c.execute('SELECT 1 FROM units WHERE id=?',(d.unit_id,)).fetchone():raise HTTPException(404,'Unit missing')
   if c.execute('SELECT 1 FROM discipline_kinds WHERE unit_id=? AND name=?',(d.unit_id,text(d.name))).fetchone():raise HTTPException(409,'Duplicate kind')
   i=c.execute('INSERT INTO discipline_kinds(unit_id,category,name,points,severity,active) VALUES(?,?,?,?,?,?)',(d.unit_id,text(d.category),text(d.name),d.points,d.severity,d.active)).lastrowid;audit(c,u,'create','discipline_kind',i);return {'id':i}
 @app.put(BASE+'kinds/{kid}')
 def update_kind(kid:int,d:Kind,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit']);scope(u,d.unit_id)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');k=c.execute('SELECT * FROM discipline_kinds WHERE id=?',(kid,)).fetchone()
   if not k:raise HTTPException(404,'Kind missing')
   scope(u,k['unit_id'])
   if k['unit_id']!=d.unit_id:raise HTTPException(422,'Unit immutable')
   if c.execute('SELECT 1 FROM discipline_kinds WHERE unit_id=? AND name=? AND id<>?',(d.unit_id,text(d.name),kid)).fetchone():raise HTTPException(409,'Duplicate kind')
   c.execute('UPDATE discipline_kinds SET category=?,name=?,points=?,severity=?,active=? WHERE id=?',(text(d.category),text(d.name),d.points,d.severity,d.active,kid));audit(c,u,'update','discipline_kind',kid);return {'id':kid}
 @app.post(BASE+'records',status_code=201)
 def create_record(d:Incident,authorization:Optional[str]=Header(None)):
  u=require(authorization,MANAGE+['teacher'])
  if d.occurred_on>today():raise HTTPException(422,'Future incident')
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');s=own_student(c,d.student_id,u);k=c.execute('SELECT * FROM discipline_kinds WHERE id=? AND active=1',(d.kind_id,)).fetchone()
   if s['status']!='active' or not k or k['unit_id']!=s['unit_id']:raise HTTPException(422,'Invalid student or kind')
   i=c.execute('INSERT INTO discipline_records(unit_id,student_id,kind_id,kind_name,category,severity,points,occurred_on,description,created_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(s['unit_id'],s['id'],k['id'],k['name'],k['category'],k['severity'],k['points'],str(d.occurred_on),text(d.description),u['id'],now())).lastrowid;audit(c,u,'create','discipline_record',i);return {'id':i,'status':'pending'}
 @app.post(BASE+'records/{rid}/decision')
 def decide(rid:int,d:Decision,authorization:Optional[str]=Header(None)):
  u=require(authorization,MANAGE)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM discipline_records WHERE id=?',(rid,)).fetchone()
   if not r:raise HTTPException(404,'Record missing')
   scope(u,r['unit_id'])
   if r['created_by']==u['id']:raise HTTPException(403,'Independent reviewer required')
   if (d.action in ('approve','reject') and r['status']!='pending') or (d.action=='void' and r['status']!='approved'):raise HTTPException(409,'Invalid transition')
   status={'approve':'approved','reject':'rejected','void':'void'}[d.action]
   c.execute('UPDATE discipline_records SET status=? WHERE id=?',(status,rid));c.execute('INSERT INTO discipline_events(record_id,action,reason,actor_id,created_at) VALUES(?,?,?,?,?)',(rid,d.action,text(d.reason),u['id'],now()));audit(c,u,d.action,'discipline_record',rid);return {'id':rid,'status':status}
 @app.get(BASE+'students/{sid}')
 def student_report(sid:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,MANAGE+['teacher','principal','student','parent'])
  with conn() as c:
   s=own_student(c,sid,u);uid=s['unit_id']; public=u['role'] in ('student','parent');rows=[dict(r) for r in c.execute('SELECT id,kind_name,category,severity,points,occurred_on,description,status FROM discipline_records WHERE student_id=? AND unit_id=?'+(" AND status='approved'" if public else '')+' ORDER BY occurred_on DESC,id DESC',(sid,uid))];legacy=c.execute('SELECT COUNT(*) FROM student_incidents WHERE student_id=? AND unit_id=?',(sid,uid)).fetchone()[0]
   if public:
    for r in rows:r.pop('description',None)
   return {'student_id':sid,'approved_points':sum(r['points'] for r in rows if r['status']=='approved'),'legacy_count':legacy,'items':rows}
 @app.get(BASE+'records/{rid}/history')
 def history(rid:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,MANAGE)
  with conn() as c:
   r=c.execute('SELECT unit_id FROM discipline_records WHERE id=?',(rid,)).fetchone()
   if not r:raise HTTPException(404,'Record missing')
   scope(u,r['unit_id']);return [dict(x) for x in c.execute('SELECT * FROM discipline_events WHERE record_id=? ORDER BY id',(rid,))]
