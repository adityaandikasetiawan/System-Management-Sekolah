"""Additional scoped API operations; use existing authentication and audit services."""
from typing import Optional
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field, ConfigDict

class ModuleEdit(BaseModel):
 model_config=ConfigDict(extra='forbid')
 title:str=Field(min_length=1,max_length=200)
 detail:str=Field(default='',max_length=10000)
 class_name:Optional[str]=None
 student_id:Optional[int]=None

from academic_teaching import school_today
from parent_contacts import save_parent_email, student_contact_view

class StudentEdit(BaseModel):
 model_config=ConfigDict(extra='forbid')
 name:str=Field(min_length=1,max_length=200)
 class_name:str=Field(min_length=1,max_length=100)
 parent_phone:str
 parent_email:Optional[str]=None
 status:Optional[str]=None

class StudentArchive(BaseModel):
 model_config=ConfigDict(extra='forbid')
 reason:str=Field(min_length=1,max_length=500)

def authorize_record(c, u, row, module, action, own_student):
 """Fail closed: enforce unit, ownership, class and visibility on object operations."""
 role=u['role']
 if role!='admin' and row['unit_id']!=u['unit_id']:
  raise HTTPException(403,'Wrong unit')
 if row['status']=='archived' and role not in ('admin','admin_unit'):
  raise HTTPException(403,'Archived record')
 if role in ('student','parent'):
  if module=='submissions':
   if row['student_id'] is None:raise HTTPException(403,'Student required')
   own_student(c,row['student_id'],u)
  else:
   if row['status']!='published':raise HTTPException(403,'Not published')
   if row['student_id'] is not None:own_student(c,row['student_id'],u)
   if row['class_name']:
    if role=='student':
     st=own_student(c,u['student_id'],u)
     if st['class_name']!=row['class_name']:raise HTTPException(403,'Wrong class')
    else:
     permitted=c.execute('SELECT 1 FROM guardian_students g JOIN students s ON s.id=g.student_id WHERE g.user_id=? AND s.unit_id=? AND s.class_name=?',(u['id'],row['unit_id'],row['class_name'])).fetchone()
     if not permitted:raise HTTPException(403,'Wrong class')
 if role=='teacher':
  if row['class_name']:
   if not c.execute('SELECT 1 FROM teacher_classes WHERE user_id=? AND unit_id=? AND class_name=?',(u['id'],row['unit_id'],row['class_name'])).fetchone():raise HTTPException(403,'Class not assigned')
  elif row['status']!='published' and action=='read':
   raise HTTPException(403,'Not published')
  if row['student_id'] is not None:own_student(c,row['student_id'],u)
 if role in ('principal','tu','librarian','counselor') and action=='read' and role=='principal' and row['status']!='published':
  raise HTTPException(403,'Not published')
 if action in ('update','archive') and role in ('teacher','student') and row['created_by']!=u['id']:
  raise HTTPException(403,'Not owner')

def register(app,conn,actor,require,audit,now,check_permission,own_student,phone_valid):
 @app.get('/api/v1/catalog')
 def api_catalog(authorization:Optional[str]=Header(None)):
  u=actor(authorization)
  return {'version':'0.14','role':u['role'],'resources':['students','attendance','grades','invoices','payments','admissions','academic/classes','modules','cms','units','users'],'note':'Catalog lists resources, not a claim of complete FR coverage'}

 @app.get('/api/v1/students/{student_id}')
 def student_detail(student_id:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','tu','principal','teacher','parent','student'])
  with conn() as c:
   row=own_student(c,student_id,u)
   return student_contact_view(c,row,u)

 @app.patch('/api/v1/students/{student_id}')
 def student_update(student_id:int,data:StudentEdit,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','tu'])
  if not phone_valid(data.parent_phone) or data.status not in (None,'active','inactive','alumni','graduated','transferred'):raise HTTPException(422,'Invalid student data')
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');old=own_student(c,student_id,u)
   if data.status is None:data=data.model_copy(update={'status':old['status']})
   if old['status']!='active' and data.status=='active':raise HTTPException(409,'Use reviewed student restore or academic lifecycle')
   if data.status!=old['status'] and u['role'] not in ('admin','admin_unit'):raise HTTPException(403,'Student status change requires administrator')
   if data.status!=old['status']:raise HTTPException(409,'Use student archive, restore or academic lifecycle with reason')
   if data.class_name!=old['class_name'] or data.status!=old['status']:
    unit=c.execute('SELECT operational_active FROM units WHERE id=?',(old['unit_id'],)).fetchone()
    if not unit or not unit['operational_active']:raise HTTPException(409,'Operational unit required')
    year=c.execute('SELECT name FROM academic_years WHERE unit_id=? AND active=1',(old['unit_id'],)).fetchone()
    if year:
     dest=c.execute('SELECT id FROM academic_classes WHERE unit_id=? AND name=? AND school_year=?',(old['unit_id'],data.class_name,year['name'])).fetchone()
     if not dest:raise HTTPException(422,'Class missing in active academic year')
     if data.status!='active' and data.class_name!=old['class_name']:raise HTTPException(422,'Separate class move and exit')
     membership=c.execute('SELECT * FROM academic_memberships WHERE student_id=? AND school_year=?',(student_id,year['name'])).fetchone()
     if membership and old['status']!='active' and data.status=='active':raise HTTPException(409,'Reactivation requires academic review')
     if membership and membership['class_id']!=dest['id']:
      c.execute('UPDATE academic_memberships SET class_id=? WHERE id=?',(dest['id'],membership['id']))
     elif not membership:
      c.execute('INSERT INTO academic_memberships(student_id,class_id,school_year) VALUES(?,?,?)',(student_id,dest['id'],year['name']))
     if data.status!=old['status']:
      c.execute('INSERT INTO academic_membership_history(student_id,class_id,school_year,action,reason) VALUES(?,?,?,?,?)',(student_id,dest['id'],year['name'],data.status,'Legacy student API status change'))
   c.execute('UPDATE students SET name=?,class_name=?,parent_phone=?,status=? WHERE id=?',(data.name,data.class_name,data.parent_phone,data.status,student_id))
   if 'parent_email' in data.model_fields_set:save_parent_email(c,student_id,data.parent_email)
   audit(c,u,'update','student',student_id)
  return {'id':student_id,'updated':True}

 @app.post('/api/v1/students/{student_id}/archive')
 def archive_student(student_id:int,data:StudentArchive,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit'])
  reason=data.reason.strip()
  if not reason:raise HTTPException(422,'Archive reason required')
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');st=own_student(c,student_id,u)
   if st['status']!='active':raise HTTPException(409,'Only active students can be archived')
   unit=c.execute('SELECT operational_active FROM units WHERE id=?',(st['unit_id'],)).fetchone()
   if not unit or not unit['operational_active']:raise HTTPException(409,'Operational unit required')
   today=school_today().isoformat()
   years=c.execute('SELECT name FROM academic_years WHERE unit_id=? AND active=1 AND starts<=? AND ends>=?',(st['unit_id'],today,today)).fetchall()
   if len(years)!=1:raise HTTPException(409,'Current academic year required')
   year=years[0]
   m=c.execute('SELECT m.class_id FROM academic_memberships m JOIN academic_classes k ON k.id=m.class_id WHERE m.student_id=? AND m.school_year=? AND k.school_year=? AND k.unit_id=? AND k.name=?',(student_id,year['name'],year['name'],st['unit_id'],st['class_name'])).fetchone()
   if not m:raise HTTPException(409,'Current membership required for archive')
   c.execute("UPDATE students SET status='inactive' WHERE id=?",(student_id,))
   c.execute("INSERT INTO academic_membership_history(student_id,class_id,school_year,action,reason,effective_date) VALUES(?,?,?,'inactive',?,?)",(student_id,m['class_id'],year['name'],reason,today))
   audit(c,u,'archive','student',student_id)
  return {'id':student_id,'status':'inactive'}

 @app.post('/api/v1/students/{student_id}/restore')
 def restore_student(student_id:int,data:StudentArchive,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit'])
  reason=data.reason.strip()
  if not reason:raise HTTPException(422,'Restore reason required')
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');st=own_student(c,student_id,u)
   if st['status']!='inactive':raise HTTPException(409,'Only inactive students can be restored')
   unit=c.execute('SELECT operational_active FROM units WHERE id=?',(st['unit_id'],)).fetchone()
   if not unit or not unit['operational_active']:raise HTTPException(409,'Operational unit required')
   today=school_today().isoformat()
   years=c.execute('SELECT name FROM academic_years WHERE unit_id=? AND active=1 AND starts<=? AND ends>=?',(st['unit_id'],today,today)).fetchall()
   if len(years)!=1:raise HTTPException(409,'Current academic year required')
   year=years[0]['name']
   m=c.execute('SELECT m.class_id FROM academic_memberships m JOIN academic_classes k ON k.id=m.class_id WHERE m.student_id=? AND m.school_year=? AND k.school_year=? AND k.unit_id=? AND k.name=?',(student_id,year,year,st['unit_id'],st['class_name'])).fetchone()
   if not m:raise HTTPException(409,'Current membership required for restore')
   last=c.execute('SELECT action,class_id,COALESCE(effective_date,date(at,\'+7 hours\')) AS day FROM academic_membership_history WHERE student_id=? AND school_year=? ORDER BY day DESC,id DESC LIMIT 1',(student_id,year)).fetchone()
   if not last or last['action']!='inactive' or last['class_id']!=m['class_id'] or not last['day'] or last['day']>today:raise HTTPException(409,'Academic review required')
   c.execute("UPDATE students SET status='active' WHERE id=?",(student_id,))
   c.execute("INSERT INTO academic_membership_history(student_id,class_id,school_year,action,reason,effective_date) VALUES(?,?,?,'enroll',?,?)",(student_id,m['class_id'],year,reason,today))
   audit(c,u,'restore','student',student_id)
  return {'id':student_id,'status':'active'}

 @app.get('/api/v1/modules/{module}/{record_id}')
 def module_detail(module:str,record_id:int,authorization:Optional[str]=Header(None)):
  u=actor(authorization);check_permission(u['role'],module,'read')
  with conn() as c:
   row=c.execute('SELECT * FROM module_records WHERE module=? AND id=?',(module,record_id)).fetchone()
   if not row:raise HTTPException(404,'Record not found')
   authorize_record(c,u,row,module,'read',own_student)
   return dict(row)

 @app.put('/api/v1/modules/{module}/{record_id}')
 def module_update(module:str,record_id:int,data:ModuleEdit,authorization:Optional[str]=Header(None)):
  u=actor(authorization);check_permission(u['role'],module,'create')
  with conn() as c:
   row=c.execute('SELECT * FROM module_records WHERE module=? AND id=?',(module,record_id)).fetchone()
   if not row:raise HTTPException(404,'Record not found')
   authorize_record(c,u,row,module,'update',own_student)
   if u['role']=='student' and (module!='submissions' or data.student_id!=u['student_id']):raise HTTPException(403,'Wrong student')
   if u['role']=='teacher':
    if not data.class_name or not c.execute('SELECT 1 FROM teacher_classes WHERE user_id=? AND unit_id=? AND class_name=?',(u['id'],row['unit_id'],data.class_name)).fetchone():raise HTTPException(403,'Class not assigned')
   if data.student_id:
    student=own_student(c,data.student_id,u)
    if student['unit_id']!=row['unit_id']:raise HTTPException(403,'Wrong unit')
    if data.class_name and student['class_name']!=data.class_name:raise HTTPException(422,'Class mismatch')
   c.execute('UPDATE module_records SET title=?,detail=?,class_name=?,student_id=?,status=? WHERE id=?',(data.title,data.detail,data.class_name,data.student_id,'draft',record_id))
   audit(c,u,'update_to_draft',module,record_id)
  return {'id':record_id,'status':'draft'}

 @app.delete('/api/v1/modules/{module}/{record_id}')
 def module_archive(module:str,record_id:int,authorization:Optional[str]=Header(None)):
  u=actor(authorization);check_permission(u['role'],module,'create')
  with conn() as c:
   row=c.execute('SELECT * FROM module_records WHERE module=? AND id=?',(module,record_id)).fetchone()
   if not row:raise HTTPException(404,'Record not found')
   authorize_record(c,u,row,module,'archive',own_student)
   c.execute("UPDATE module_records SET status='archived' WHERE id=?",(record_id,))
   audit(c,u,'archive',module,record_id)
  return {'id':record_id,'status':'archived'}
