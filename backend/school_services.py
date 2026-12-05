"""Baituljannah school services. SQLite development adapter; PostgreSQL remains a production blocker."""
import re
from datetime import date, datetime, timezone
from typing import Optional
from academic_teaching import school_today
from fastapi import HTTPException, Header
from pydantic import BaseModel, Field

class YearIn(BaseModel):
 name:str=Field(min_length=4,max_length=40)
 starts:str
 ends:str
class StudentCycle(BaseModel):
 student_id:int
 action:str
 target_class:Optional[str]=None
 target_year:Optional[str]=None
 note:str=Field(default='',max_length=500)
class BookIn(BaseModel):
 title:str=Field(min_length=1,max_length=200)
 isbn:str=Field(default='',max_length=32)
 stock:int=Field(ge=0,le=100000)
 unit_id:int=Field(gt=0)
class LoanIn(BaseModel):
 book_id:int
 student_id:int
 due_date:str
class ReturnIn(BaseModel):
 returned_at:str
 fine:int=Field(default=0,ge=0)
class IncidentIn(BaseModel):
 student_id:int
 description:str=Field(min_length=1,max_length=2000)
 points:int=Field(ge=0,le=100)
class EventIn(BaseModel):
 unit_id:int
 title:str=Field(min_length=1,max_length=200)
 event_date:str
 audience:str='unit'
 description:str=''
class AnnouncementIn(BaseModel):
 unit_id:int
 title:str=Field(min_length=1,max_length=200)
 body:str=Field(min_length=1,max_length=10000)
 class_name:Optional[str]=None
 published:bool=False

def register(app,conn,require,audit,now,own_student):
 with conn() as c:
  c.executescript('''
  CREATE TABLE IF NOT EXISTS academic_years(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL,name TEXT NOT NULL,starts TEXT NOT NULL,ends TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 0,UNIQUE(unit_id,name));
  CREATE TABLE IF NOT EXISTS student_cycles(id INTEGER PRIMARY KEY,student_id INTEGER NOT NULL,unit_id INTEGER NOT NULL,year_id INTEGER NOT NULL,action TEXT NOT NULL,old_class TEXT NOT NULL,target_class TEXT,note TEXT,at TEXT NOT NULL,actor_id INTEGER NOT NULL,UNIQUE(student_id,year_id),FOREIGN KEY(student_id) REFERENCES students(id));
  CREATE TABLE IF NOT EXISTS library_books(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL,title TEXT NOT NULL,isbn TEXT NOT NULL DEFAULT '',stock INTEGER NOT NULL CHECK(stock>=0));
  CREATE TABLE IF NOT EXISTS library_loans(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL,book_id INTEGER NOT NULL,student_id INTEGER NOT NULL,borrowed_at TEXT NOT NULL,due_date TEXT NOT NULL,returned_at TEXT,fine INTEGER NOT NULL DEFAULT 0,FOREIGN KEY(book_id) REFERENCES library_books(id),FOREIGN KEY(student_id) REFERENCES students(id));
  CREATE TABLE IF NOT EXISTS student_incidents(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL,student_id INTEGER NOT NULL,description TEXT NOT NULL,points INTEGER NOT NULL CHECK(points>=0),at TEXT NOT NULL,actor_id INTEGER NOT NULL,FOREIGN KEY(student_id) REFERENCES students(id));
  CREATE TABLE IF NOT EXISTS school_events(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL,title TEXT NOT NULL,event_date TEXT NOT NULL,audience TEXT NOT NULL,description TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS school_announcements(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,class_name TEXT,published INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL);
  ''')
 def check_unit(u,unit_id):
  if u['role']!='admin' and u['unit_id']!=unit_id:raise HTTPException(403,'Unit forbidden')
 def get_student(c,student_id):
  s=c.execute('SELECT * FROM students WHERE id=?',(student_id,)).fetchone()
  if not s:raise HTTPException(404,'Student not found')
  return s
 def valid_date(s):
  try:return date.fromisoformat(s)
  except ValueError:raise HTTPException(422,'Invalid ISO date')

 @app.post('/api/v1/academic/years',status_code=201,tags=['School Services'])
 def add_year(data:YearIn,unit_id:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit']);check_unit(u,unit_id)
  if valid_date(data.starts)>=valid_date(data.ends):raise HTTPException(422,'Invalid academic year range')
  with conn() as c:
   if c.execute('SELECT 1 FROM academic_years WHERE unit_id=? AND name=?',(unit_id,data.name)).fetchone():raise HTTPException(409,'Year exists')
   r=c.execute('INSERT INTO academic_years(unit_id,name,starts,ends) VALUES(?,?,?,?)',(unit_id,data.name,data.starts,data.ends));audit(c,u,'create','academic_year',r.lastrowid)
   return {'id':r.lastrowid}
 @app.post('/api/v1/academic/years/{year_id}/activate',tags=['School Services'])
 def activate_year(year_id:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit'])
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');y=c.execute('SELECT * FROM academic_years WHERE id=?',(year_id,)).fetchone()
   if not y:raise HTTPException(404,'Year not found')
   check_unit(u,y['unit_id']);c.execute('UPDATE academic_years SET active=0 WHERE unit_id=?',(y['unit_id'],));c.execute('UPDATE academic_years SET active=1 WHERE id=?',(year_id,));audit(c,u,'activate','academic_year',year_id)
  return {'active_year_id':year_id}
 @app.get('/api/v1/academic/years',tags=['School Services'])
 def list_years(authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','principal','tu','teacher'])
  with conn() as c:
   rows=c.execute('SELECT * FROM academic_years'+('' if u['role']=='admin' else ' WHERE unit_id=?'),() if u['role']=='admin' else (u['unit_id'],)).fetchall()
  return [dict(r) for r in rows]
 @app.post('/api/v1/academic/student-cycle',tags=['School Services'])
 def student_cycle(data:StudentCycle,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit']);
  if data.action not in ('promote','retain','graduate','transfer_out'):raise HTTPException(422,'Invalid action')
  if data.action=='promote' and not data.target_class:raise HTTPException(422,'Target class required')
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');s=get_student(c,data.student_id);check_unit(u,s['unit_id'])
   unit=c.execute('SELECT operational_active FROM units WHERE id=?',(s['unit_id'],)).fetchone()
   if not unit or not unit['operational_active']:raise HTTPException(409,'Operational unit required')
   today=school_today().isoformat()
   year=c.execute('SELECT * FROM academic_years WHERE unit_id=? AND active=1',(s['unit_id'],)).fetchone()
   if not year:raise HTTPException(409,'No active academic year')
   if data.action in ('graduate','transfer_out') and (not data.note.strip() or not year['starts']<=today<=year['ends']):raise HTTPException(422,'Exit requires reason and current academic year')
   if c.execute('SELECT 1 FROM student_cycles WHERE student_id=? AND year_id=?',(s['id'],year['id'])).fetchone():raise HTTPException(409,'Student cycle already processed')
   if s['status']!='active':raise HTTPException(409,'Student not active')
   new_class=data.target_class if data.action=='promote' else s['class_name']
   status={'promote':'active','retain':'active','graduate':'alumni','transfer_out':'inactive'}[data.action]
   old=c.execute('SELECT m.*,k.unit_id FROM academic_memberships m JOIN academic_classes k ON k.id=m.class_id WHERE m.student_id=? AND m.school_year=?',(s['id'],year['name'])).fetchone()
   if not old:
    k=c.execute('SELECT id FROM academic_classes WHERE unit_id=? AND name=? AND school_year=?',(s['unit_id'],s['class_name'],year['name'])).fetchone()
    if k:
     c.execute('INSERT INTO academic_memberships(student_id,class_id,school_year) VALUES(?,?,?)',(s['id'],k['id'],year['name']))
     old=c.execute('SELECT * FROM academic_memberships WHERE student_id=? AND school_year=?',(s['id'],year['name'])).fetchone()
   if data.action in ('promote','retain'):
    target_year=data.target_year or year['name']
    if target_year!=year['name']:
     dest=c.execute('SELECT starts FROM academic_years WHERE unit_id=? AND name=?',(s['unit_id'],target_year)).fetchone()
     if not dest or dest['starts']<=year['ends']:raise HTTPException(422,'Invalid destination year')
    target=c.execute('SELECT id FROM academic_classes WHERE unit_id=? AND name=? AND school_year=?',(s['unit_id'],new_class,target_year)).fetchone()
    if not target and (old or data.target_year):raise HTTPException(422,'Destination class missing')
    if target:
     c.execute('INSERT INTO academic_memberships(student_id,class_id,school_year) VALUES(?,?,?) ON CONFLICT(student_id,school_year) DO UPDATE SET class_id=excluded.class_id',(s['id'],target['id'],target_year))
   if data.action in ('graduate','transfer_out'):
    if not old or not c.execute('SELECT 1 FROM academic_classes WHERE id=? AND unit_id=? AND name=? AND school_year=?',(old['class_id'],s['unit_id'],s['class_name'],year['name'])).fetchone():raise HTTPException(409,'Current membership required for exit')
    c.execute('INSERT INTO academic_membership_history(student_id,class_id,school_year,action,reason,effective_date) VALUES(?,?,?,?,?,?)',(s['id'],old['class_id'],year['name'],data.action,data.note.strip(),today))
   c.execute('UPDATE students SET class_name=?,status=? WHERE id=?',(new_class,status,s['id']))
   r=c.execute('INSERT INTO student_cycles(student_id,unit_id,year_id,action,old_class,target_class,note,at,actor_id) VALUES(?,?,?,?,?,?,?,?,?)',(s['id'],s['unit_id'],year['id'],data.action,s['class_name'],new_class,data.note,now(),u['id']))
   audit(c,u,data.action,'student',s['id']);return {'id':r.lastrowid,'status':status,'class_name':new_class}
 @app.post('/api/v1/library/books',status_code=201,tags=['School Services'])
 def add_book(data:BookIn,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','librarian']);check_unit(u,data.unit_id)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE')
   if c.execute('SELECT 1 FROM library_circulation_loans WHERE unit_id=? LIMIT 1',(data.unit_id,)).fetchone():raise HTTPException(409,'Unit uses new circulation')
   r=c.execute('INSERT INTO library_books(unit_id,title,isbn,stock) VALUES(?,?,?,?)',(data.unit_id,data.title,data.isbn,data.stock));audit(c,u,'create','book',r.lastrowid)
   return {'id':r.lastrowid}
 @app.get('/api/v1/library/books',tags=['School Services'])
 def list_books(authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','librarian','teacher','student','parent','principal'])
  with conn() as c:rows=c.execute('SELECT * FROM library_books'+('' if u['role']=='admin' else ' WHERE unit_id=?'),() if u['role']=='admin' else (u['unit_id'],)).fetchall()
  return [dict(r) for r in rows]
 @app.post('/api/v1/library/loans',status_code=201,tags=['School Services'])
 def borrow(data:LoanIn,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','librarian']);valid_date(data.due_date)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');b=c.execute('SELECT * FROM library_books WHERE id=?',(data.book_id,)).fetchone();s=get_student(c,data.student_id)
   if not b:raise HTTPException(404,'Book not found')
   check_unit(u,b['unit_id'])
   if s['unit_id']!=b['unit_id']:raise HTTPException(403,'Cross-unit loan forbidden')
   if s['status']!='active':raise HTTPException(409,'Student not active')
   if b['stock']<1:raise HTTPException(409,'Out of stock')
   c.execute('UPDATE library_books SET stock=stock-1 WHERE id=?',(b['id'],))
   r=c.execute('INSERT INTO library_loans(unit_id,book_id,student_id,borrowed_at,due_date) VALUES(?,?,?,?,?)',(b['unit_id'],b['id'],s['id'],now(),data.due_date));audit(c,u,'borrow','library_loan',r.lastrowid)
   return {'id':r.lastrowid}
 @app.post('/api/v1/library/loans/{loan_id}/return',tags=['School Services'])
 def return_book(loan_id:int,data:ReturnIn,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','librarian']);valid_date(data.returned_at)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');loan=c.execute('SELECT * FROM library_loans WHERE id=?',(loan_id,)).fetchone()
   if not loan:raise HTTPException(404,'Loan not found')
   check_unit(u,loan['unit_id'])
   if loan['returned_at']:raise HTTPException(409,'Already returned')
   c.execute('UPDATE library_loans SET returned_at=?,fine=? WHERE id=?',(data.returned_at,data.fine,loan_id));c.execute('UPDATE library_books SET stock=stock+1 WHERE id=?',(loan['book_id'],));audit(c,u,'return','library_loan',loan_id)
   return {'id':loan_id,'returned':True,'fine':data.fine}
 @app.get('/api/v1/library/loans',tags=['School Services'])
 def loans(authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','librarian','principal'])
  with conn() as c:rows=c.execute('SELECT * FROM library_loans'+('' if u['role']=='admin' else ' WHERE unit_id=?'),() if u['role']=='admin' else (u['unit_id'],)).fetchall()
  return [dict(r) for r in rows]
 @app.post('/api/v1/student-affairs/incidents',status_code=201,tags=['School Services'])
 def add_incident(data:IncidentIn,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','counselor','teacher'])
  with conn() as c:
   s=get_student(c,data.student_id);check_unit(u,s['unit_id'])
   if u['role']=='teacher':own_student(c,s['id'],u)
   r=c.execute('INSERT INTO student_incidents(unit_id,student_id,description,points,at,actor_id) VALUES(?,?,?,?,?,?)',(s['unit_id'],s['id'],data.description,data.points,now(),u['id']));audit(c,u,'create','student_incident',r.lastrowid)
   return {'id':r.lastrowid}
 @app.get('/api/v1/student-affairs/students/{student_id}/incidents',tags=['School Services'])
 def student_incidents(student_id:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','counselor','teacher','student','parent','principal'])
  with conn() as c:
   own_student(c,student_id,u)
   clause='' if u['role'] in ('admin','parent','student') else ' AND unit_id=?'
   rows=c.execute('SELECT id,student_id,description,points,at FROM student_incidents WHERE student_id=?'+clause+' ORDER BY at DESC',(student_id,) if not clause else (student_id,u['unit_id'])).fetchall()
   return {'student_id':student_id,'total_points':sum(r['points'] for r in rows),'incidents':[dict(r) for r in rows]}
 @app.post('/api/v1/calendar/events',status_code=201,tags=['School Services'])
 def add_event(data:EventIn,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit']);check_unit(u,data.unit_id);valid_date(data.event_date)
  with conn() as c:
   r=c.execute('INSERT INTO school_events(unit_id,title,event_date,audience,description) VALUES(?,?,?,?,?)',(data.unit_id,data.title,data.event_date,data.audience,data.description));audit(c,u,'create','calendar_event',r.lastrowid);return {'id':r.lastrowid}
 @app.get('/api/v1/calendar/events',tags=['School Services'])
 def list_events(authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','principal','teacher','tu','student','parent','librarian','counselor'])
  with conn() as c:rows=c.execute('SELECT * FROM school_events'+('' if u['role']=='admin' else ' WHERE unit_id=?'),() if u['role']=='admin' else (u['unit_id'],)).fetchall()
  return [dict(r) for r in rows]
 @app.post('/api/v1/announcements',status_code=201,tags=['School Services'])
 def add_announcement(data:AnnouncementIn,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit']);check_unit(u,data.unit_id)
  with conn() as c:
   r=c.execute('INSERT INTO school_announcements(unit_id,title,body,class_name,published,created_at) VALUES(?,?,?,?,?,?)',(data.unit_id,data.title,data.body,data.class_name,int(data.published),now()));audit(c,u,'create','school_announcement',r.lastrowid);return {'id':r.lastrowid}
 @app.get('/api/v1/announcements',tags=['School Services'])
 def list_announcements(authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','principal','teacher','tu','student','parent','librarian','counselor'])
  with conn() as c:
   q='SELECT * FROM school_announcements WHERE published=1';args=[]
   if u['role'] in ('admin','admin_unit'):q='SELECT * FROM school_announcements WHERE 1=1'
   if u['role']!='admin':q+=' AND unit_id=?';args.append(u['unit_id'])
   if u['role']=='student':
    q+=' AND (class_name IS NULL OR class_name=(SELECT class_name FROM students WHERE id=? AND unit_id=?))';args.extend([u['student_id'],u['unit_id']])
   if u['role']=='parent':
    # Guardians can see only announcements for a linked child's unit and class.
    # Their account's home unit must not widen access to unrelated classes.
    q='''SELECT a.* FROM school_announcements a WHERE a.published=1
      AND EXISTS (SELECT 1 FROM guardian_students g JOIN students s ON s.id=g.student_id
       WHERE g.user_id=? AND s.unit_id=a.unit_id
       AND (a.class_name IS NULL OR a.class_name=s.class_name))'''
    args=[u['id']]
   rows=c.execute(q,args).fetchall();return [dict(r) for r in rows]
