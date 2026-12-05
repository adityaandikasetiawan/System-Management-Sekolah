"""Course-scoped assignments and immutable submission attempts."""
import base64,binascii
from datetime import datetime,timezone
from typing import Optional,Literal
from fastapi import Header,HTTPException,Response
from pydantic import BaseModel,Field,ConfigDict,AwareDatetime

class Task(BaseModel):
    model_config=ConfigDict(extra='forbid')
    title:str=Field(min_length=1,max_length=160)
    instructions:str=Field(default='',max_length=20000)
    opens_at:AwareDatetime
    due_at:AwareDatetime
    status:Literal['draft','published','archived']='draft'
class Answer(BaseModel):
    model_config=ConfigDict(extra='forbid')
    body:str=Field(default='',max_length=20000)
    content:str=Field(default='',max_length=2800000)
class Attachment(BaseModel):
    content:str=Field(max_length=2800000)

def pdf(content):
    try:data=base64.b64decode(content,validate=True)
    except (ValueError,binascii.Error):raise HTTPException(422,'Invalid base64')
    if len(data)>2097152 or not data.startswith(b'%PDF-') or not data.rstrip().endswith(b'%%EOF'):raise HTTPException(422,'PDF up to 2 MiB required')
    return data

def register(app,conn,require,audit,now,course,allowed):
    base='/api/v1/lms/courses/{cid}/tasks'
    read=['admin','admin_unit','teacher','student'];write=read[:3]
    with conn() as c:c.executescript('''CREATE TABLE IF NOT EXISTS lms_tasks(id INTEGER PRIMARY KEY,course_id INTEGER NOT NULL REFERENCES lms_courses(id),title TEXT NOT NULL,instructions TEXT NOT NULL,opens_at TEXT NOT NULL,due_at TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('draft','published','archived')),pdf BLOB);
    CREATE TABLE IF NOT EXISTS lms_submissions(id INTEGER PRIMARY KEY,task_id INTEGER NOT NULL REFERENCES lms_tasks(id),student_id INTEGER NOT NULL REFERENCES students(id),attempt INTEGER NOT NULL,body TEXT NOT NULL,pdf BLOB,submitted_at TEXT NOT NULL,late INTEGER NOT NULL CHECK(late IN (0,1)),UNIQUE(task_id,student_id,attempt));''')
    def task(c,u,cid,tid):
        co=course(c,u,cid);r=c.execute('SELECT * FROM lms_tasks WHERE id=? AND course_id=?',(tid,cid)).fetchone()
        if not r or (u['role']=='student' and (r['status']!='published' or datetime.fromisoformat(r['opens_at'])>datetime.now(timezone.utc))):raise HTTPException(404,'Task unavailable')
        return co,r
    def vals(d):
        if not d.title.strip() or d.opens_at>=d.due_at:raise HTTPException(422,'Invalid title or time range')
        return d.title.strip(),d.instructions,d.opens_at.astimezone(timezone.utc).isoformat(),d.due_at.astimezone(timezone.utc).isoformat(),d.status
    def download(data,name):
        if not data:raise HTTPException(404,'No attachment')
        return Response(data,media_type='application/octet-stream',headers={'Content-Disposition':f'attachment; filename="{name}.pdf"','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    @app.get(base)
    def tasks(cid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        with conn() as c:
            course(c,u,cid);out=[]
            for r in c.execute('SELECT id,title,instructions,opens_at,due_at,status,pdf IS NOT NULL AS has_pdf FROM lms_tasks WHERE course_id=? ORDER BY due_at,id',(cid,)):
                if u['role']=='student' and (r['status']!='published' or datetime.fromisoformat(r['opens_at'])>datetime.now(timezone.utc)):continue
                out.append(dict(r))
            return out
    @app.post(base,status_code=201)
    def create(cid:int,d:Task,authorization:Optional[str]=Header(None)):
        u=require(authorization,write)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');course(c,u,cid);tid=c.execute('INSERT INTO lms_tasks(course_id,title,instructions,opens_at,due_at,status) VALUES(?,?,?,?,?,?)',(cid,*vals(d))).lastrowid;audit(c,u,'create','lms_task',tid);return {'id':tid}
    @app.put(base+'/{tid}')
    def edit(cid:int,tid:int,d:Task,authorization:Optional[str]=Header(None)):
        u=require(authorization,write)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');_,r=task(c,u,cid,tid);v=vals(d)
            if c.execute('SELECT 1 FROM lms_submissions WHERE task_id=?',(tid,)).fetchone() and tuple(r[k] for k in ('title','instructions','opens_at','due_at'))!=v[:4]:raise HTTPException(409,'Task content and deadlines locked after submission')
            c.execute('UPDATE lms_tasks SET title=?,instructions=?,opens_at=?,due_at=?,status=? WHERE id=?',(*v,tid));audit(c,u,'update','lms_task',tid);return {'id':tid}
    @app.put(base+'/{tid}/pdf')
    def upload(cid:int,tid:int,d:Attachment,authorization:Optional[str]=Header(None)):
        u=require(authorization,write);data=pdf(d.content)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');task(c,u,cid,tid)
            if c.execute('SELECT 1 FROM lms_submissions WHERE task_id=?',(tid,)).fetchone():raise HTTPException(409,'Attachment locked after submission')
            c.execute('UPDATE lms_tasks SET pdf=? WHERE id=?',(data,tid));audit(c,u,'upload','lms_task',tid);return {'id':tid}
    @app.get(base+'/{tid}/pdf')
    def attachment(cid:int,tid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        with conn() as c:
            _,r=task(c,u,cid,tid);return download(r['pdf'],f'task-{tid}')
    @app.post(base+'/{tid}/submissions',status_code=201)
    def submit(cid:int,tid:int,d:Answer,authorization:Optional[str]=Header(None)):
        u=require(authorization,['student']);data=pdf(d.content) if d.content else None
        if not d.body.strip() and not data:raise HTTPException(422,'Answer required')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');_,r=task(c,u,cid,tid);sid=u['student_id'];stamp=now();late=int(datetime.fromisoformat(stamp)>datetime.fromisoformat(r['due_at']))
            attempt=c.execute('SELECT COALESCE(MAX(attempt),0)+1 FROM lms_submissions WHERE task_id=? AND student_id=?',(tid,sid)).fetchone()[0]
            if attempt>10:raise HTTPException(409,'Submission attempt limit reached')
            rid=c.execute('INSERT INTO lms_submissions(task_id,student_id,attempt,body,pdf,submitted_at,late) VALUES(?,?,?,?,?,?,?)',(tid,sid,attempt,d.body,data,stamp,late)).lastrowid;audit(c,u,'submit','lms_submission',rid);return {'id':rid,'attempt':attempt,'late':bool(late)}
    @app.get(base+'/{tid}/submissions')
    def submissions(cid:int,tid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        with conn() as c:
            task(c,u,cid,tid);sql='SELECT id,student_id,attempt,body,submitted_at,late,pdf IS NOT NULL AS has_pdf FROM lms_submissions WHERE task_id=?';args=[tid]
            if u['role']=='student':sql+=' AND student_id=?';args.append(u['student_id'])
            return [dict(r) for r in c.execute(sql+' ORDER BY student_id,attempt',args)]
    @app.get(base+'/{tid}/submissions/{sid}/pdf')
    def answer_pdf(cid:int,tid:int,sid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,read)
        with conn() as c:
            task(c,u,cid,tid);r=c.execute('SELECT * FROM lms_submissions WHERE id=? AND task_id=?',(sid,tid)).fetchone()
            if not r or (u['role']=='student' and r['student_id']!=u['student_id']):raise HTTPException(404,'Submission unavailable')
            return download(r['pdf'],f'submission-{sid}')
    @app.get(base+'/{tid}/roster')
    def roster(cid:int,tid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,write)
        with conn() as c:
            co,_=task(c,u,cid,tid);out=[]
            for s in c.execute('SELECT DISTINCT s.id,s.name,s.nis FROM students s JOIN academic_memberships m ON m.student_id=s.id WHERE m.class_id=? AND m.school_year=? AND s.unit_id=? AND s.status=\'active\' ORDER BY s.name,s.id',(co['class_id'],co['school_year'],co['unit_id'])):
                if not allowed(c,{'role':'student','unit_id':co['unit_id'],'student_id':s['id']},co):continue
                r=c.execute('SELECT attempt,submitted_at,late FROM lms_submissions WHERE task_id=? AND student_id=? ORDER BY attempt DESC LIMIT 1',(tid,s['id'])).fetchone();out.append({**dict(s),'status':'late' if r and r['late'] else 'submitted' if r else 'missing','attempt':r['attempt'] if r else 0,'submitted_at':r['submitted_at'] if r else None})
            return out
    from lms_grading import register as register_grading
    register_grading(app,conn,require,audit,now,task,allowed)
