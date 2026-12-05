from datetime import date
from typing import Literal, Optional
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field

class Batch(BaseModel):
    unit_id:int=Field(gt=0)
    class_name:str=Field(min_length=1,max_length=80)
    date:date
    records:dict[int,Literal['present','sick','excused','absent','late']]=Field(min_length=1,max_length=200)

class Correction(BaseModel):
    score:float=Field(ge=0,le=100)
    reason:str=Field(min_length=3,max_length=500)

def register(app,conn,require,audit,own_student):
    with conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS grade_corrections(id INTEGER PRIMARY KEY,grade_id INTEGER NOT NULL,old_score REAL NOT NULL,new_score REAL NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL,FOREIGN KEY(grade_id) REFERENCES grades(id))')
    @app.post('/api/v1/academic/attendance/batch')
    def batch(data:Batch,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','teacher'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            for sid,status in data.records.items():
                s=own_student(c,sid,u)
                if s['unit_id']!=data.unit_id or s['class_name']!=data.class_name or s['status']!='active':raise HTTPException(422,'Student outside active roster')
                if c.execute('SELECT 1 FROM attendance WHERE student_id=? AND date=? AND unit_id<>?',(sid,data.date.isoformat(),data.unit_id)).fetchone():raise HTTPException(409,'Historical unit attendance cannot be overwritten')
                c.execute('INSERT INTO attendance(student_id,date,status,unit_id) VALUES(?,?,?,?) ON CONFLICT(student_id,date) DO UPDATE SET status=excluded.status',(sid,data.date.isoformat(),status,data.unit_id))
                audit(c,u,'upsert','attendance',sid)
        return {'saved':len(data.records)}
    @app.get('/api/v1/academic/grades/{student_id}')
    def records(student_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','teacher','tu','principal','parent','student'])
        with conn() as c:
            own_student(c,student_id,u)
            clause='' if u['role'] in ('admin','parent','student') else ' AND unit_id=?'
            return [dict(r) for r in c.execute('SELECT id,subject,kind,score FROM grades WHERE student_id=?'+clause+' ORDER BY id',(student_id,) if not clause else (student_id,u['unit_id']))]
    @app.patch('/api/v1/academic/grades/{grade_id}')
    def correct(grade_id:int,data:Correction,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','teacher'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            g=c.execute('SELECT * FROM grades WHERE id=?',(grade_id,)).fetchone()
            if not g:raise HTTPException(404,'Grade not found')
            student=own_student(c,g['student_id'],u)
            if student['status']!='active':raise HTTPException(422,'Student outside active roster')
            if u['role']!='admin' and g['unit_id']!=u['unit_id']:raise HTTPException(403,'Historical grade belongs to another unit')
            link=c.execute('SELECT x.teacher_id,x.archived,t.active,t.unit_id AS teacher_unit,cu.unit_id,cu.active AS curriculum_active,s.active AS subject_active FROM academic_grade_links l JOIN academic_assignments x ON x.id=l.assignment_id JOIN users t ON t.id=x.teacher_id JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_curricula cu ON cu.id=a.curriculum_id JOIN academic_subjects s ON s.id=a.subject_id WHERE l.grade_id=?',(grade_id,)).fetchone()
            if link and u['role']=='teacher' and (link['archived'] or link['teacher_id']!=u['id'] or not link['active'] or link['teacher_unit']!=link['unit_id'] or not link['curriculum_active'] or not link['subject_active']):raise HTTPException(403,'Grade assignment forbidden')
            if c.execute("SELECT 1 FROM lms_grade_links WHERE grade_id=?",(grade_id,)).fetchone():raise HTTPException(409,'Revise LMS grades from LMS workspace')
            c.execute('UPDATE grades SET score=? WHERE id=?',(data.score,grade_id))
            c.execute('INSERT INTO grade_corrections(grade_id,old_score,new_score,reason,actor_id) VALUES(?,?,?,?,?)',(grade_id,g['score'],data.score,data.reason,u['id']))
            audit(c,u,'correct','grade',grade_id)
        return {'id':grade_id,'score':data.score}
