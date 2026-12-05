"""Exam cards, room proctors and attendance, scoped to published allocations."""
from typing import Optional, Literal
from io import BytesIO
from xml.sax.saxutils import escape
from fastapi import Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field, ConfigDict
BASE='/api/v1/exam-management/'
ADMIN=['admin','admin_unit']
class Proctor(BaseModel):
    model_config=ConfigDict(extra='forbid')
    room_id:int=Field(gt=0)
    teacher_id:int=Field(gt=0)
class Attendance(BaseModel):
    model_config=ConfigDict(extra='forbid')
    status:Literal['present','sick','excused','absent']
    reason:str=Field(default='',max_length=500)

def register(app,conn,require,audit,exam,roster):
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS exam_proctors(exam_id INTEGER NOT NULL REFERENCES exam_schedules(id),room_id INTEGER NOT NULL REFERENCES academic_rooms(id),teacher_id INTEGER NOT NULL REFERENCES users(id),PRIMARY KEY(exam_id,room_id),UNIQUE(exam_id,teacher_id));
        CREATE TABLE IF NOT EXISTS exam_attendance_events(id INTEGER PRIMARY KEY,exam_id INTEGER NOT NULL,student_id INTEGER NOT NULL,status TEXT NOT NULL CHECK(status IN ('present','sick','excused','absent')),reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(exam_id,student_id) REFERENCES exam_participants(exam_id,student_id));''')
    def fail(code,msg):raise HTTPException(code,msg)
    def published(c,u,eid):
        e=exam(c,u,eid)
        if e['status']!='published':fail(409,'Published exam required')
        return e
    def participants(c,e):
        return [dict(r) for r in c.execute('''SELECT p.student_id,s.name,s.nis,p.room_id,r.name AS room FROM exam_participants p JOIN students s ON s.id=p.student_id JOIN academic_rooms r ON r.id=p.room_id WHERE p.exam_id=? ORDER BY p.room_id,p.student_id''',(e['id'],))]
    def number(eid,sid):return f'EX-{eid:06d}-{sid:06d}'
    def teacher_rooms(c,e,u):
        return {r['room_id'] for r in c.execute('SELECT room_id FROM exam_proctors WHERE exam_id=? AND teacher_id=?',(e['id'],u['id']))}
    @app.get(BASE+'proctor-reference')
    def teachers(authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:return [dict(r) for r in c.execute("SELECT id,username,unit_id FROM users WHERE role='teacher' AND active=1 ORDER BY id") if u['role']=='admin' or r['unit_id']==u['unit_id']]
    @app.get(BASE+'schedules/{eid}/proctors')
    def proctors(eid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN+['teacher'])
        with conn() as c:
            e=exam(c,u,eid)
            if u['role']=='teacher' and e['status']!='published':return []
            return [dict(r) for r in c.execute('SELECT p.room_id,p.teacher_id,r.name AS room,u.username FROM exam_proctors p JOIN academic_rooms r ON r.id=p.room_id JOIN users u ON u.id=p.teacher_id WHERE p.exam_id=?',(eid,)) if u['role']!='teacher' or r['teacher_id']==u['id']]
    @app.put(BASE+'schedules/{eid}/proctors')
    def assign(eid:int,d:Proctor,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');e=exam(c,u,eid)
            if e['status']!='published':fail(409,'Published exam required')
            if not c.execute('SELECT 1 FROM exam_participants WHERE exam_id=? AND room_id=?',(eid,d.room_id)).fetchone():fail(422,'Room not allocated')
            if not c.execute("SELECT 1 FROM users WHERE id=? AND unit_id=? AND role='teacher' AND active=1",(d.teacher_id,e['unit_id'])).fetchone():fail(422,'Active teacher in exam unit required')
            if c.execute("SELECT 1 FROM exam_proctors p JOIN exam_schedules x ON x.id=p.exam_id WHERE p.teacher_id=? AND x.status<>'cancelled' AND x.day=? AND x.start_minute<? AND x.end_minute>? AND NOT(p.exam_id=? AND p.room_id=?)",(d.teacher_id,e['day'],e['end_minute'],e['start_minute'],eid,d.room_id)).fetchone():fail(409,'Proctor conflict')
            c.execute('INSERT INTO exam_proctors VALUES(?,?,?) ON CONFLICT(exam_id,room_id) DO UPDATE SET teacher_id=excluded.teacher_id',(eid,d.room_id,d.teacher_id));audit(c,u,'assign','exam_proctor',eid);return {'id':eid}
    @app.delete(BASE+'schedules/{eid}/proctors/{rid}')
    def remove(eid:int,rid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');exam(c,u,eid);c.execute('DELETE FROM exam_proctors WHERE exam_id=? AND room_id=?',(eid,rid));audit(c,u,'remove','exam_proctor',eid);return {'id':eid}
    @app.get(BASE+'schedules/{eid}/room-roster')
    def room_roster(eid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN+['teacher'])
        with conn() as c:
            e=published(c,u,eid);rooms=teacher_rooms(c,e,u)
            if u['role']=='teacher' and not rooms:fail(403,'Proctor assignment required')
            current={r['id'] for r in roster(c,e)} if u['role']=='teacher' else set()
            result=[]
            for r in participants(c,e):
                if u['role']=='teacher' and (r['room_id'] not in rooms or r['student_id'] not in current):continue
                last=c.execute('SELECT status FROM exam_attendance_events WHERE exam_id=? AND student_id=? ORDER BY id DESC LIMIT 1',(eid,r['student_id'])).fetchone()
                result.append({**r,'number':number(eid,r['student_id']),'attendance':last['status'] if last else None})
            return result
    @app.put(BASE+'schedules/{eid}/attendance/{sid}')
    def attendance(eid:int,sid:int,d:Attendance,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN+['teacher'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');e=published(c,u,eid)
            p=c.execute('SELECT room_id FROM exam_participants WHERE exam_id=? AND student_id=?',(eid,sid)).fetchone()
            if not p:fail(404,'Participant missing')
            if u['role']=='teacher' and (p['room_id'] not in teacher_rooms(c,e,u) or sid not in {r['id'] for r in roster(c,e)}):fail(403,'Current roster and room required')
            old=c.execute('SELECT status FROM exam_attendance_events WHERE exam_id=? AND student_id=? ORDER BY id DESC LIMIT 1',(eid,sid)).fetchone()
            if old and old['status']==d.status:return {'status':d.status}
            if old and not d.reason.strip():fail(422,'Correction reason required')
            c.execute('INSERT INTO exam_attendance_events(exam_id,student_id,status,reason,actor_id) VALUES(?,?,?,?,?)',(eid,sid,d.status,d.reason,u['id']));audit(c,u,'attendance','exam_schedule',eid);return {'status':d.status}
    @app.get(BASE+'schedules/{eid}/attendance/{sid}')
    def history(eid:int,sid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN+['teacher'])
        with conn() as c:
            e=published(c,u,eid);p=c.execute('SELECT room_id FROM exam_participants WHERE exam_id=? AND student_id=?',(eid,sid)).fetchone()
            if not p:fail(404,'Participant missing')
            if u['role']=='teacher' and (p['room_id'] not in teacher_rooms(c,e,u) or sid not in {r['id'] for r in roster(c,e)}):fail(403,'Current roster and room required')
            return [dict(r) for r in c.execute('SELECT status,reason,actor_id,created_at FROM exam_attendance_events WHERE exam_id=? AND student_id=? ORDER BY id',(eid,sid))]
    @app.get(BASE+'schedules/{eid}/cards.pdf')
    def cards(eid:int,student_id:Optional[int]=None,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN+['student'])
        with conn() as c:
            e=published(c,u,eid)
            if u['role']=='student':
                if student_id is not None and student_id!=u['student_id']:fail(403,'Student forbidden')
                student_id=u['student_id']
                if student_id not in {r['id'] for r in roster(c,e)}:fail(403,'Current roster required')
            rows=[r for r in participants(c,e) if student_id is None or r['student_id']==student_id]
            if not rows:fail(404,'Participant missing')
            if len(rows)>500:fail(422,'Maximum 500 cards per request')
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.pagesizes import A5
        buf=BytesIO();styles=getSampleStyleSheet();story=[]
        def fmt(n):return f'{n//60:02d}:{n%60:02d}'
        for i,r in enumerate(rows):
            if i:story.append(PageBreak())
            story.append(Paragraph('BAITULJANNAH — Kartu Ujian',styles['Title']))
            for k,v in [('Nomor peserta',number(eid,r['student_id'])),('Nama',r['name']),('NIS',r['nis']),('Kelas',e['class_name']),('Mata pelajaran',e['subject']),('Periode',e['period_name']),('Tanggal',e['day']),('Waktu',fmt(e['start_minute'])+' – '+fmt(e['end_minute'])),('Ruangan',r['room'])]:
                story.append(Paragraph(escape(k)+': '+escape(str(v)),styles['BodyText']));story.append(Spacer(1,7))
        SimpleDocTemplate(buf,pagesize=A5).build(story)
        return Response(buf.getvalue(),media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="exam-{eid}.pdf"','Cache-Control':'no-store'})
