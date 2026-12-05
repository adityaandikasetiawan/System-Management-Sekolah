"""Private counselor-owned sessions and independently reviewed achievements."""
from datetime import date, datetime
from typing import Optional, Literal
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field
from library_circulation import today
BASE='/api/v1/student-development/'
class Session(BaseModel):
 student_id:int
 category:str=Field(min_length=1,max_length=80)
 scheduled_at:datetime
 discipline_id:Optional[int]=None
class Followup(BaseModel):
 status:Literal['scheduled','completed','cancelled']
 note:str=Field(min_length=1,max_length=2000)
class Achievement(BaseModel):
 student_id:int
 category:Literal['academic','nonacademic']
 title:str=Field(min_length=1,max_length=180)
 achieved_on:date
 level:str=Field(min_length=1,max_length=80)
class Review(BaseModel):
 action:Literal['approve','reject','void']
 reason:str=Field(min_length=1,max_length=500)
def register(app,conn,require,audit,now,own_student):
 with conn() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS counseling_sessions(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),student_id INTEGER NOT NULL REFERENCES students(id),counselor_id INTEGER NOT NULL REFERENCES users(id),category TEXT NOT NULL,scheduled_at TEXT NOT NULL,discipline_id INTEGER REFERENCES discipline_records(id),status TEXT NOT NULL DEFAULT 'scheduled' CHECK(status IN ('scheduled','completed','cancelled')),created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS counseling_followups(id INTEGER PRIMARY KEY,session_id INTEGER NOT NULL REFERENCES counseling_sessions(id),status TEXT NOT NULL,note TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS student_achievements(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),student_id INTEGER NOT NULL REFERENCES students(id),category TEXT NOT NULL,title TEXT NOT NULL,achieved_on TEXT NOT NULL,level TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected','void')),created_by INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS achievement_reviews(id INTEGER PRIMARY KEY,achievement_id INTEGER NOT NULL REFERENCES student_achievements(id),action TEXT NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);''')
 def clean(v):
  if not v.strip():raise HTTPException(422,'Blank text')
  return v.strip()
 def session(c,i,u):
  r=c.execute('SELECT * FROM counseling_sessions WHERE id=?',(i,)).fetchone()
  if not r:raise HTTPException(404,'Session missing')
  if r['counselor_id']!=u['id'] or r['unit_id']!=u['unit_id']:raise HTTPException(403,'Private session')
  own_student(c,r['student_id'],u)
  return r
 @app.post(BASE+'sessions',status_code=201)
 def create_session(d:Session,authorization:Optional[str]=Header(None)):
  u=require(authorization,['counselor'])
  if d.scheduled_at.utcoffset() is None:raise HTTPException(422,'Timezone required')
  from datetime import timezone
  at=d.scheduled_at.astimezone(timezone.utc).isoformat()
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');s=own_student(c,d.student_id,u)
   if s['status']!='active':raise HTTPException(422,'Inactive student')
   if d.discipline_id is not None and not c.execute("SELECT 1 FROM discipline_records WHERE id=? AND student_id=? AND unit_id=? AND status='approved'",(d.discipline_id,s['id'],s['unit_id'])).fetchone():raise HTTPException(422,'Invalid discipline reference')
   if c.execute("SELECT 1 FROM counseling_sessions WHERE counselor_id=? AND scheduled_at=? AND status='scheduled'",(u['id'],at)).fetchone():raise HTTPException(409,'Time already booked')
   i=c.execute('INSERT INTO counseling_sessions(unit_id,student_id,counselor_id,category,scheduled_at,discipline_id,created_at) VALUES(?,?,?,?,?,?,?)',(s['unit_id'],s['id'],u['id'],clean(d.category),at,d.discipline_id,now())).lastrowid
   audit(c,u,'create','counseling_session',i);return {'id':i}
 @app.get(BASE+'sessions')
 def sessions(authorization:Optional[str]=Header(None),page:int=1):
  u=require(authorization,['counselor'])
  if not 1<=page<=10000:raise HTTPException(422,'Invalid page')
  with conn() as c:return [dict(r) for r in c.execute('SELECT x.* FROM counseling_sessions x JOIN students s ON s.id=x.student_id AND s.unit_id=x.unit_id WHERE x.counselor_id=? AND x.unit_id=? ORDER BY x.scheduled_at DESC,x.id DESC LIMIT 100 OFFSET ?',(u['id'],u['unit_id'],(page-1)*100))]
 @app.get(BASE+'sessions/{sid}/followups')
 def followups(sid:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,['counselor'])
  with conn() as c:
   session(c,sid,u);return [dict(r) for r in c.execute('SELECT * FROM counseling_followups WHERE session_id=? ORDER BY id',(sid,))]
 @app.post(BASE+'sessions/{sid}/followups',status_code=201)
 def add_followup(sid:int,d:Followup,authorization:Optional[str]=Header(None)):
  u=require(authorization,['counselor'])
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');r=session(c,sid,u)
   if r['status']=='cancelled' or (r['status']=='completed' and d.status!='completed'):raise HTTPException(409,'Invalid transition')
   if d.status=='scheduled' and not c.execute("SELECT 1 FROM students WHERE id=? AND unit_id=? AND status='active'",(r['student_id'],r['unit_id'])).fetchone():raise HTTPException(409,'Inactive student cannot be scheduled')
   if c.execute('SELECT COUNT(*) FROM counseling_followups WHERE session_id=?',(sid,)).fetchone()[0]>=100:raise HTTPException(409,'Followup limit')
   i=c.execute('INSERT INTO counseling_followups(session_id,status,note,created_at) VALUES(?,?,?,?)',(sid,d.status,clean(d.note),now())).lastrowid
   c.execute('UPDATE counseling_sessions SET status=? WHERE id=?',(d.status,sid));audit(c,u,'followup','counseling_session',sid);return {'id':i,'status':d.status}
 @app.post(BASE+'achievements',status_code=201)
 def create_achievement(d:Achievement,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','teacher','counselor'])
  if d.achieved_on>today():raise HTTPException(422,'Future achievement')
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');s=own_student(c,d.student_id,u)
   if s['status']!='active':raise HTTPException(422,'Inactive student')
   i=c.execute('INSERT INTO student_achievements(unit_id,student_id,category,title,achieved_on,level,created_by,created_at) VALUES(?,?,?,?,?,?,?,?)',(s['unit_id'],s['id'],d.category,clean(d.title),str(d.achieved_on),clean(d.level),u['id'],now())).lastrowid
   audit(c,u,'create','student_achievement',i);return {'id':i}
 @app.post(BASE+'achievements/{aid}/decision')
 def decide(aid:int,d:Review,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','counselor'])
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM student_achievements WHERE id=?',(aid,)).fetchone()
   if not r:raise HTTPException(404,'Achievement missing')
   if (u['role']!='admin' and r['unit_id']!=u['unit_id']) or r['created_by']==u['id']:raise HTTPException(403,'Independent unit reviewer required')
   if r['status']!=('approved' if d.action=='void' else 'pending'):raise HTTPException(409,'Invalid transition')
   status={'approve':'approved','reject':'rejected','void':'void'}[d.action]
   c.execute('UPDATE student_achievements SET status=? WHERE id=?',(status,aid));c.execute('INSERT INTO achievement_reviews(achievement_id,action,reason,actor_id,created_at) VALUES(?,?,?,?,?)',(aid,d.action,clean(d.reason),u['id'],now()));audit(c,u,d.action,'student_achievement',aid);return {'status':status}
 @app.get(BASE+'students/{sid}/achievements')
 def portfolio(sid:int,authorization:Optional[str]=Header(None),page:int=1):
  u=require(authorization,['admin','admin_unit','teacher','counselor','principal','student','parent'])
  if not 1<=page<=10000:raise HTTPException(422,'Invalid page')
  with conn() as c:
   s=own_student(c,sid,u);public=u['role'] in ('student','parent')
   return [dict(r) for r in c.execute('SELECT id,category,title,achieved_on,level,status FROM student_achievements WHERE student_id=? AND unit_id=?'+(" AND status='approved'" if public else '')+' ORDER BY achieved_on DESC,id DESC LIMIT 100 OFFSET ?',(sid,s['unit_id'],(page-1)*100))]
