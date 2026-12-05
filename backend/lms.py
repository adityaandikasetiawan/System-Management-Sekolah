"""Assignment-scoped learning courses, private PDF attachments and progress."""
import base64, binascii, sqlite3
from typing import Optional, Literal
from urllib.parse import urlsplit
from fastapi import Header, HTTPException, Response
from pydantic import BaseModel, Field, ConfigDict

BASE='/api/v1/lms/'
READ=['admin','admin_unit','teacher','student']
WRITE=['admin','admin_unit','teacher']
class Course(BaseModel):
    model_config=ConfigDict(extra='forbid')
    assignment_id:int=Field(gt=0)
    title:str=Field(min_length=1,max_length=160)
    category:str=Field(default='General',max_length=80)
    description:str=Field(default='',max_length=4000)
    status:Literal['draft','active','archived']='draft'
class Material(BaseModel):
    model_config=ConfigDict(extra='forbid')
    title:str=Field(min_length=1,max_length=160)
    body:str=Field(default='',max_length=20000)
    url:str=Field(default='',max_length=2000)
    position:int=Field(default=1,ge=1,le=1000)
    published:bool=False
class Upload(BaseModel):
    content:str=Field(max_length=2800000)
class Progress(BaseModel):
    completed:bool=True

def register(app,conn,require,audit,now):
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS lms_courses(id INTEGER PRIMARY KEY,assignment_id INTEGER NOT NULL UNIQUE REFERENCES academic_assignments(id),title TEXT NOT NULL,category TEXT NOT NULL,description TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('draft','active','archived')));
        CREATE TABLE IF NOT EXISTS lms_materials(id INTEGER PRIMARY KEY,course_id INTEGER NOT NULL REFERENCES lms_courses(id),title TEXT NOT NULL,body TEXT NOT NULL,url TEXT NOT NULL,position INTEGER NOT NULL,published INTEGER NOT NULL CHECK(published IN (0,1)),pdf BLOB);
        CREATE TABLE IF NOT EXISTS lms_progress(material_id INTEGER NOT NULL REFERENCES lms_materials(id) ON DELETE CASCADE,student_id INTEGER NOT NULL REFERENCES students(id),completed_at TEXT NOT NULL,PRIMARY KEY(material_id,student_id));''')
    aq='''SELECT x.id AS assignment_id,x.teacher_id,x.archived,a.class_id,a.subject_id,a.semester,k.unit_id,k.school_year,k.name AS class_name,s.name AS subject FROM academic_assignments x JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_classes k ON k.id=a.class_id JOIN academic_curricula cu ON cu.id=a.curriculum_id JOIN academic_subjects s ON s.id=a.subject_id JOIN users t ON t.id=x.teacher_id WHERE cu.unit_id=k.unit_id AND s.unit_id=k.unit_id AND cu.school_year=k.school_year AND cu.active=1 AND s.active=1 AND t.active=1 AND t.role='teacher' AND t.unit_id=k.unit_id AND x.archived=0'''
    def allowed(c,u,a):
        if u['role']=='admin':return True
        if u['unit_id']!=a['unit_id']:return False
        if u['role']=='admin_unit':return True
        if u['role']=='teacher':return u['id']==a['teacher_id']
        return bool(c.execute('''SELECT 1 FROM academic_memberships m JOIN students s ON s.id=m.student_id JOIN academic_years y ON y.unit_id=s.unit_id AND y.name=m.school_year WHERE m.student_id=? AND m.class_id=? AND m.school_year=? AND s.unit_id=? AND s.status='active' AND y.active=1''',(u['student_id'],a['class_id'],a['school_year'],a['unit_id'])).fetchone())
    def assignment(c,u,aid):
        a=c.execute(aq+' AND x.id=?',(aid,)).fetchone()
        if not a:raise HTTPException(404,'Active assignment not found')
        if not allowed(c,u,a):raise HTTPException(403,'Assignment forbidden')
        return dict(a)
    def course(c,u,cid):
        r=c.execute('SELECT * FROM lms_courses WHERE id=?',(cid,)).fetchone()
        if not r:raise HTTPException(404,'Course not found')
        a=assignment(c,u,r['assignment_id'])
        if u['role']=='student' and r['status']!='active':raise HTTPException(404,'Course unavailable')
        return {**a,**dict(r)}
    def material(c,u,cid,mid):
        r=course(c,u,cid)
        m=c.execute('SELECT * FROM lms_materials WHERE id=? AND course_id=?',(mid,cid)).fetchone()
        if not m or (u['role']=='student' and not m['published']):raise HTTPException(404,'Material unavailable')
        return r,m
    def values(d):
        if not d.title.strip():raise HTTPException(422,'Title required')
        if d.url:
            try:p=urlsplit(d.url)
            except ValueError:raise HTTPException(422,'Invalid URL')
            if p.scheme!='https' or not p.hostname or p.username or p.password:raise HTTPException(422,'HTTPS link required')
        return (d.title.strip(),d.body,d.url,d.position,int(d.published))
    @app.get(BASE+'assignments')
    def assignments(authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:return [dict(a) for a in c.execute(aq) if allowed(c,u,a)]
    @app.get(BASE+'courses')
    def courses(authorization:Optional[str]=Header(None),q:str=''):
        u=require(authorization,READ)
        with conn() as c:
            result=[]
            for r in c.execute('SELECT * FROM lms_courses ORDER BY id'):
                try:a=course(c,u,r['id'])
                except HTTPException:continue
                if q.casefold() in a['title'].casefold():result.append(a)
            return result
    @app.post(BASE+'courses',status_code=201)
    def create(d:Course,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');assignment(c,u,d.assignment_id)
            try:cid=c.execute('INSERT INTO lms_courses(assignment_id,title,category,description,status) VALUES(?,?,?,?,?)',(d.assignment_id,d.title,d.category,d.description,d.status)).lastrowid
            except sqlite3.IntegrityError:raise HTTPException(409,'Assignment already has a course')
            audit(c,u,'create','lms_course',cid);return {'id':cid}
    @app.put(BASE+'courses/{cid}')
    def update(cid:int,d:Course,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=course(c,u,cid)
            if d.assignment_id!=r['assignment_id']:raise HTTPException(409,'Assignment immutable')
            c.execute('UPDATE lms_courses SET title=?,category=?,description=?,status=? WHERE id=?',(d.title,d.category,d.description,d.status,cid));audit(c,u,'update','lms_course',cid);return {'id':cid}
    @app.get(BASE+'courses/{cid}/materials')
    def materials(cid:int,authorization:Optional[str]=Header(None),q:str=''):
        u=require(authorization,READ)
        with conn() as c:
            course(c,u,cid);rows=[]
            for r in c.execute('SELECT id,title,body,url,position,published,pdf IS NOT NULL AS has_pdf FROM lms_materials WHERE course_id=? ORDER BY position,id',(cid,)):
                if u['role']=='student' and not r['published']:continue
                if q.casefold() not in r['title'].casefold():continue
                d=dict(r)
                if u['role']=='student':d['completed']=bool(c.execute('SELECT 1 FROM lms_progress WHERE material_id=? AND student_id=?',(r['id'],u['student_id'])).fetchone())
                rows.append(d)
            return rows
    @app.post(BASE+'courses/{cid}/materials',status_code=201)
    def add(cid:int,d:Material,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');course(c,u,cid)
            mid=c.execute('INSERT INTO lms_materials(course_id,title,body,url,position,published) VALUES(?,?,?,?,?,?)',(cid,*values(d))).lastrowid
            audit(c,u,'create','lms_material',mid);return {'id':mid}
    @app.put(BASE+'courses/{cid}/materials/{mid}')
    def edit(cid:int,mid:int,d:Material,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');material(c,u,cid,mid);c.execute('UPDATE lms_materials SET title=?,body=?,url=?,position=?,published=? WHERE id=?',(*values(d),mid));audit(c,u,'update','lms_material',mid);return {'id':mid}
    @app.delete(BASE+'courses/{cid}/materials/{mid}')
    def delete(cid:int,mid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');material(c,u,cid,mid);c.execute('DELETE FROM lms_materials WHERE id=?',(mid,));audit(c,u,'delete','lms_material',mid);return {'id':mid}
    @app.put(BASE+'courses/{cid}/materials/{mid}/pdf')
    def upload(cid:int,mid:int,d:Upload,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        try:data=base64.b64decode(d.content,validate=True)
        except (ValueError,binascii.Error):raise HTTPException(422,'Invalid base64')
        if len(data)>2*1024*1024 or not data.startswith(b'%PDF-') or not data.rstrip().endswith(b'%%EOF'):raise HTTPException(422,'PDF up to 2 MiB required')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');material(c,u,cid,mid);c.execute('UPDATE lms_materials SET pdf=? WHERE id=?',(data,mid));audit(c,u,'upload','lms_material',mid);return {'id':mid}
    @app.get(BASE+'courses/{cid}/materials/{mid}/pdf')
    def download(cid:int,mid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,READ)
        with conn() as c:
            _,m=material(c,u,cid,mid)
            if not m['pdf']:raise HTTPException(404,'No PDF')
            return Response(m['pdf'],media_type='application/octet-stream',headers={'Content-Disposition':f'attachment; filename="material-{mid}.pdf"','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    @app.put(BASE+'courses/{cid}/materials/{mid}/progress')
    def progress(cid:int,mid:int,d:Progress,authorization:Optional[str]=Header(None)):
        u=require(authorization,['student'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');material(c,u,cid,mid)
            if d.completed:c.execute('INSERT OR IGNORE INTO lms_progress VALUES(?,?,?)',(mid,u['student_id'],now()))
            else:c.execute('DELETE FROM lms_progress WHERE material_id=? AND student_id=?',(mid,u['student_id']))
            return {'completed':d.completed}

    from lms_tasks import register as register_tasks
    register_tasks(app,conn,require,audit,now,course,allowed)
