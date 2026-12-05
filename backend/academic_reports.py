"""Semester report snapshots. No automatic guessing of historical assessment categories."""
import json
from typing import Optional, Literal
from decimal import Decimal, ROUND_HALF_UP
from fastapi import Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from io import BytesIO

CATEGORIES=('task','daily','midterm','final')
class Weights(BaseModel):
    task:int=Field(ge=0,le=100)
    daily:int=Field(ge=0,le=100)
    midterm:int=Field(ge=0,le=100)
    final:int=Field(ge=0,le=100)
class Mapping(BaseModel):
    assignment_id:int
    category:Literal['task','daily','midterm','final']
    reason:str=Field(min_length=3,max_length=500)
class Period(BaseModel):
    school_year:str=Field(min_length=3,max_length=30)
    semester:int=Field(ge=1,le=2)
class Transition(BaseModel):
    action:Literal['submit','approve','publish']

def weighted(scores,weights):
    if sum(weights.values())!=100:raise ValueError('Weights must total 100')
    if any(w and not scores.get(k) for k,w in weights.items()):raise ValueError('Missing required assessment')
    return float(sum((sum(map(lambda x:Decimal(str(x)),scores[k]))/len(scores[k])*w/100 for k,w in weights.items() if w),Decimal(0)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))

def register(app,conn,require,audit,own_student):
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS report_weights(assignment_id INTEGER PRIMARY KEY REFERENCES academic_assignments(id),weights TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS report_grade_mapping(grade_id INTEGER PRIMARY KEY REFERENCES grades(id),assignment_id INTEGER NOT NULL REFERENCES academic_assignments(id),category TEXT NOT NULL,reason TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS semester_reports(id INTEGER PRIMARY KEY,student_id INTEGER NOT NULL REFERENCES students(id),unit_id INTEGER NOT NULL,school_year TEXT NOT NULL,semester INTEGER NOT NULL,revision INTEGER NOT NULL,status TEXT NOT NULL,snapshot TEXT NOT NULL,UNIQUE(student_id,school_year,semester,revision));''')
    p='/api/v1/academic/reports'
    staff=['admin','admin_unit','principal','tu','teacher']; readers=staff+['student','parent']
    def assignment(c,id,u):
        a=c.execute('''SELECT x.*,a.class_id,a.subject_id,a.semester,cu.school_year,cu.unit_id,k.name class_name,s.name subject FROM academic_assignments x JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_curricula cu ON cu.id=a.curriculum_id JOIN academic_classes k ON k.id=a.class_id JOIN academic_subjects s ON s.id=a.subject_id WHERE x.id=?''',(id,)).fetchone()
        if not a:raise HTTPException(404,'Assignment missing')
        if u['role']!='admin' and u['unit_id']!=a['unit_id']:raise HTTPException(403,'Unit forbidden')
        if u['role']=='teacher' and (u['id']!=a['teacher_id'] or a['archived']):raise HTTPException(403,'Assignment forbidden')
        return a
    def report(c,id,u):
        r=c.execute('SELECT * FROM semester_reports WHERE id=?',(id,)).fetchone()
        if not r:raise HTTPException(404,'Report missing')
        own_student(c,r['student_id'],u)
        if u['role'] not in ('admin','student','parent') and u['unit_id']!=r['unit_id']:raise HTTPException(403,'Unit forbidden')
        if u['role'] in ('student','parent') and r['status']!='published':raise HTTPException(403,'Not published')
        return r
    def payload(r):return {**dict(r),'snapshot':json.loads(r['snapshot'])}
    @app.put(p+'/weights/{assignment_id}')
    def set_weights(assignment_id:int,data:Weights,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit']); w=data.model_dump()
        if sum(w.values())!=100:raise HTTPException(422,'Weights must total 100')
        with conn() as c:
            assignment(c,assignment_id,u);c.execute('INSERT INTO report_weights VALUES(?,?) ON CONFLICT(assignment_id) DO UPDATE SET weights=excluded.weights',(assignment_id,json.dumps(w)));audit(c,u,'update','report_weights',assignment_id)
        return w
    @app.post(p+'/normalize/{grade_id}')
    def normalize(grade_id:int,data:Mapping,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','teacher'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=assignment(c,data.assignment_id,u);g=c.execute('SELECT * FROM grades WHERE id=?',(grade_id,)).fetchone()
            if not g:raise HTTPException(404,'Grade missing')
            if g['unit_id']!=a['unit_id']:raise HTTPException(403,'Unit forbidden')
            own_student(c,g['student_id'],u)
            if not c.execute('SELECT 1 FROM academic_memberships WHERE student_id=? AND class_id=? AND school_year=?',(g['student_id'],a['class_id'],a['school_year'])).fetchone():raise HTTPException(422,'Membership missing')
            link=c.execute('SELECT assignment_id FROM academic_grade_links WHERE grade_id=?',(grade_id,)).fetchone()
            if link and link[0]!=a['id']:raise HTTPException(409,'Grade linked elsewhere')
            if u['role']=='teacher' and not link:raise HTTPException(403,'Legacy mapping requires administrator')
            if c.execute('SELECT 1 FROM report_grade_mapping WHERE grade_id=?',(grade_id,)).fetchone():raise HTTPException(409,'Grade already normalized')
            c.execute('INSERT INTO report_grade_mapping VALUES(?,?,?,?)',(grade_id,a['id'],data.category,data.reason));audit(c,u,'normalize','grade',grade_id)
        return {'grade_id':grade_id,'category':data.category}
    @app.post(p+'/generate/{student_id}',status_code=201)
    def generate(student_id:int,data:Period,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');s=own_student(c,student_id,u)
            m=c.execute('SELECT * FROM academic_memberships WHERE student_id=? AND school_year=?',(student_id,data.school_year)).fetchone()
            if not m:raise HTTPException(422,'Membership missing')
            allocations=c.execute('''SELECT a.id,x.id assignment_id FROM academic_allocations a JOIN academic_curricula cu ON cu.id=a.curriculum_id LEFT JOIN academic_assignments x ON x.allocation_id=a.id WHERE a.class_id=? AND cu.school_year=? AND cu.unit_id=? AND a.semester=? AND cu.active=1''',(m['class_id'],data.school_year,s['unit_id'],data.semester)).fetchall()
            if not allocations:raise HTTPException(422,'No allocations')
            items=[];seen_subjects=set()
            for row in allocations:
                if row['assignment_id'] is None:raise HTTPException(422,'Missing assignment')
                a=assignment(c,row['assignment_id'],u);w=c.execute('SELECT weights FROM report_weights WHERE assignment_id=?',(a['id'],)).fetchone()
                if a['subject_id'] in seen_subjects:raise HTTPException(409,'Duplicate subject allocations; review curriculum')
                seen_subjects.add(a['subject_id'])
                if not w:raise HTTPException(422,'Missing weights')
                if c.execute('SELECT 1 FROM academic_grade_links l JOIN grades g ON g.id=l.grade_id LEFT JOIN report_grade_mapping m ON m.grade_id=g.id WHERE l.assignment_id=? AND g.student_id=? AND m.grade_id IS NULL',(a['id'],student_id)).fetchone():raise HTTPException(422,'Unclassified linked assessment; normalize first')
                scores={k:[] for k in CATEGORIES}
                for g in c.execute('SELECT g.score,m.category FROM report_grade_mapping m JOIN grades g ON g.id=m.grade_id WHERE m.assignment_id=? AND g.student_id=? AND g.unit_id=?',(a['id'],student_id,s['unit_id'])):scores[g['category']].append(g['score'])
                weights=json.loads(w[0])
                try:score=weighted(scores,weights)
                except ValueError as e:raise HTTPException(422,f'{a["subject"]}: {e}')
                items.append({'subject':a['subject'],'score':score,'weights':weights,'scores':scores})
            rev=c.execute('SELECT COALESCE(MAX(revision),0)+1 FROM semester_reports WHERE student_id=? AND school_year=? AND semester=?',(student_id,data.school_year,data.semester)).fetchone()[0]
            snap={'name':s['name'],'nis':s['nis'],'class_name':a['class_name'],'subjects':items}
            id=c.execute('INSERT INTO semester_reports(student_id,unit_id,school_year,semester,revision,status,snapshot) VALUES(?,?,?,?,?,\'draft\',?)',(student_id,s['unit_id'],data.school_year,data.semester,rev,json.dumps(snap))).lastrowid;audit(c,u,'generate','semester_report',id)
        return {'id':id,'revision':rev,'snapshot':snap,'status':'draft'}
    @app.get(p+'/student/{student_id}')
    def list_reports(student_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        with conn() as c:
            own_student(c,student_id,u);out=[]
            for r in c.execute('SELECT * FROM semester_reports WHERE student_id=? ORDER BY id DESC',(student_id,)):
                if u['role'] in ('parent','student') and r['status']!='published':continue
                if u['role'] not in ('admin','parent','student') and r['unit_id']!=u['unit_id']:continue
                out.append(payload(r))
            return out
    @app.post(p+'/{id}/transition')
    def transition(id:int,data:Transition,authorization:Optional[str]=Header(None)):
        roles=['principal'] if data.action=='approve' else ['admin','admin_unit']
        u=require(authorization,roles);before,after={'submit':('draft','submitted'),'approve':('submitted','approved'),'publish':('approved','published')}[data.action]
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');r=report(c,id,u)
            if r['status']!=before:raise HTTPException(409,'Invalid transition')
            c.execute('UPDATE semester_reports SET status=? WHERE id=?',(after,id));audit(c,u,data.action,'semester_report',id)
        return {'id':id,'status':after}
    @app.get(p+'/{id}/pdf')
    def pdf(id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,readers)
        with conn() as c:r=payload(report(c,id,u))
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib import colors
        from xml.sax.saxutils import escape
        b=BytesIO();styles=getSampleStyleSheet();s=r['snapshot'];story=[Paragraph('BAITULJANNAH | RAPOR SEMESTER',styles['Title']),Paragraph(escape(f"{s['name']} / {s['nis']} / {s['class_name']}"),styles['Normal']),Paragraph(escape(f"{r['school_year']} | Semester {r['semester']} | Revisi {r['revision']} | {r['status']}"),styles['Normal']),Spacer(1,18)]
        t=Table([['Mata pelajaran','Nilai']]+[[Paragraph(escape(x['subject']),styles['Normal']),f"{x['score']:.2f}"] for x in s['subjects']],colWidths=[350,80],repeatRows=1);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dbeafe')),('GRID',(0,0),(-1,-1),.4,colors.grey),('VALIGN',(0,0),(-1,-1),'TOP')]));story.append(t);SimpleDocTemplate(b).build(story)
        return Response(b.getvalue(),media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="rapor-{id}.pdf"','Cache-Control':'no-store'})
