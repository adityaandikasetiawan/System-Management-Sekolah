from parent_contacts import student_contact_view
"""Cross-module school workflows with unit-scoped authorization and audit events."""
import sqlite3
from typing import Optional
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field

class Enrollment(BaseModel):
 nis:str=Field(min_length=2,max_length=40)
 class_name:str=Field(min_length=1,max_length=100)

class BulkInvoice(BaseModel):
 unit_id:int=Field(gt=0)
 class_name:str=Field(min_length=1,max_length=100)
 period:str=Field(pattern=r'^\d{4}-(0[1-9]|1[0-2])$')
 amount:int=Field(gt=0)
 due_date:str=Field(pattern=r'^\d{4}-\d{2}-\d{2}$')
 fee_type:str=Field(default='SPP',min_length=1,max_length=40)

class StudentReportFilter(BaseModel):
 pass

def register(app,conn,require,audit,now,own_student):
 @app.post('/api/v1/admissions/{application_id}/enroll',status_code=201,tags=['Integrated Workflows'])
 def enroll(application_id:int,data:Enrollment,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','tu'])
  with conn() as c:
   c.execute('BEGIN IMMEDIATE')
   a=c.execute('SELECT * FROM applicants WHERE id=?',(application_id,)).fetchone()
   if not a:raise HTTPException(404,'Applicant not found')
   if u['role']!='admin' and a['unit_id']!=u['unit_id']:raise HTTPException(403,'Wrong unit')
   if c.execute('SELECT 1 FROM ppdb_managed_applications WHERE application_id=?',(application_id,)).fetchone():raise HTTPException(409,'Use managed PPDB workflow')
   if a['status']!='accepted':raise HTTPException(409,'Applicant must be accepted')
   existing=c.execute('SELECT student_id FROM admission_enrollments WHERE application_id=?',(application_id,)).fetchone()
   if existing:return {'student_id':existing['student_id'],'already_enrolled':True}
   from main import unit_operational
   if not unit_operational(c,a['unit_id']):raise HTTPException(409,'Unit is operationally inactive')
   try:
    r=c.execute('INSERT INTO students(nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?)',(data.nis,a['name'],data.class_name,a['parent_phone'],a['unit_id']))
    c.execute('INSERT INTO admission_enrollments(application_id,student_id,unit_id,created_at) VALUES(?,?,?,?)',(application_id,r.lastrowid,a['unit_id'],now()))
   except sqlite3.IntegrityError:raise HTTPException(409,'NIS already exists or application already enrolled')
   audit(c,u,'enroll','applicant',application_id)
   return {'student_id':r.lastrowid,'already_enrolled':False}

 @app.get('/api/v1/admissions/{application_id}/enrollment',tags=['Integrated Workflows'])
 def enrollment(application_id:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','tu','principal'])
  with conn() as c:
   row=c.execute('SELECT e.*,s.nis,s.name,s.class_name FROM admission_enrollments e JOIN students s ON s.id=e.student_id WHERE e.application_id=?',(application_id,)).fetchone()
   if not row:raise HTTPException(404,'Enrollment not found')
   if u['role']!='admin' and row['unit_id']!=u['unit_id']:raise HTTPException(403,'Wrong unit')
   return dict(row)

 @app.post('/api/v1/finance/invoices/bulk',tags=['Integrated Workflows'])
 def bulk_invoice(data:BulkInvoice,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','tu'])
  if u['role']!='admin' and u['unit_id']!=data.unit_id:raise HTTPException(403,'Wrong unit')
  with conn() as c:
   c.execute('BEGIN IMMEDIATE')
   from main import unit_operational
   if not unit_operational(c,data.unit_id):raise HTTPException(409,'Unit is operationally inactive')
   if c.execute('SELECT 1 FROM finance_fee_types WHERE unit_id=? AND name=?',(data.unit_id,data.fee_type.strip())).fetchone():raise HTTPException(409,'Managed fee: use billing approval queue')
   students=c.execute("SELECT id FROM students WHERE unit_id=? AND class_name=? AND status='active'",(data.unit_id,data.class_name)).fetchall()
   created=0
   for s in students:
    r=c.execute('INSERT OR IGNORE INTO invoices(student_id,period,fee_type,amount,discount,due_date,unit_id) VALUES(?,?,?,?,?,?,?)',(s['id'],data.period,data.fee_type,data.amount,0,data.due_date,data.unit_id))
    if r.rowcount:
     created+=1;audit(c,u,'create','invoice',r.lastrowid)
   return {'eligible_students':len(students),'created':created,'already_exists':len(students)-created}

 @app.get('/api/v1/students/{student_id}/overview',tags=['Integrated Workflows'])
 def student_overview(student_id:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','tu','principal','teacher','parent','student'])
  with conn() as c:
   s=student_contact_view(c,own_student(c,student_id,u),u)
   grades=[dict(r) for r in c.execute('SELECT subject,kind,score FROM grades WHERE student_id=? AND unit_id=? ORDER BY id DESC',(student_id,s['unit_id']))]
   attendance=[dict(r) for r in c.execute('SELECT date,status FROM attendance WHERE student_id=? AND unit_id=? ORDER BY date DESC LIMIT 60',(student_id,s['unit_id']))]
   invoices=[]
   if u['role'] in ('admin','admin_unit','tu','parent','student'):
    invoices=[dict(r) for r in c.execute('SELECT i.id,i.period,i.fee_type,i.amount,i.discount,i.due_date,COALESCE(SUM(p.amount),0) paid,(i.amount-i.discount-COALESCE(SUM(p.amount),0)) balance FROM invoices i LEFT JOIN finance_movements p ON p.invoice_id=i.id WHERE i.student_id=? AND i.unit_id=? GROUP BY i.id ORDER BY i.period DESC',(student_id,s['unit_id']))]
   return {'student':s,'grades':grades,'attendance':attendance,'invoices':invoices}

 @app.get('/api/v1/units/{unit_id}/operations-summary',tags=['Integrated Workflows'])
 def operations_summary(unit_id:int,authorization:Optional[str]=Header(None)):
  u=require(authorization,['admin','admin_unit','tu','principal'])
  if u['role']!='admin' and unit_id!=u['unit_id']:raise HTTPException(403,'Wrong unit')
  with conn() as c:
   counts={}
   for name,table in [('students','students'),('applicants','applicants'),('invoices','invoices'),('payments','payments')]:
    counts[name]=c.execute(f'SELECT COUNT(*) FROM {table} WHERE unit_id=?',(unit_id,)).fetchone()[0]
   row=c.execute('SELECT COALESCE(SUM(i.amount-i.discount),0) billed FROM invoices i WHERE unit_id=?',(unit_id,)).fetchone()
   paid=c.execute('SELECT COALESCE(SUM(amount),0) paid FROM finance_movements WHERE unit_id=?',(unit_id,)).fetchone()
   counts.update({'billed':row['billed'],'paid':paid['paid'],'outstanding':row['billed']-paid['paid']})
   return {'unit_id':unit_id,**counts}
