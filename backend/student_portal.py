"""Read-only, explicitly scoped student/guardian portal projection."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Optional
from fastapi import Header, HTTPException, Response
import json

BASE='/api/v1/student-portal/'
ROLES=['student','parent']

def register(app,conn,require):
    def children(c,u):
        sql='SELECT s.id,s.nis,s.name,s.class_name,s.unit_id,n.name AS unit_name FROM students s JOIN units n ON n.id=s.unit_id WHERE s.status=\'active\''
        if u['role']=='student':
            return [dict(r) for r in c.execute(sql+' AND s.id=? AND s.unit_id=?',(u['student_id'],u['unit_id']))]
        return [dict(r) for r in c.execute(sql+' AND EXISTS(SELECT 1 FROM guardian_students g WHERE g.student_id=s.id AND g.unit_id=s.unit_id AND g.user_id=?) ORDER BY s.name,s.id',(u['id'],))]

    @app.get(BASE+'students')
    def students(response:Response,authorization:Optional[str]=Header(None)):
        u=require(authorization,ROLES);response.headers['Cache-Control']='no-store'
        with conn() as c:return children(c,u)

    @app.get(BASE+'students/{sid}/overview')
    def overview(sid:int,response:Response,authorization:Optional[str]=Header(None)):
        u=require(authorization,ROLES);response.headers['Cache-Control']='no-store'
        today=datetime.now(ZoneInfo('Asia/Jakarta')).date(); start=str(today-timedelta(days=30)); end=str(today+timedelta(days=30)); day=str(today)
        with conn() as c:
            c.execute('BEGIN')
            s=next((r for r in children(c,u) if r['id']==sid),None)
            if not s:raise HTTPException(404,'Student unavailable')
            uid=s['unit_id']; args=(sid,uid)
            truncated=[]
            def rows(label,sql,params):
                result=[dict(r) for r in c.execute(sql+' LIMIT 101',params)]
                if len(result)>100:truncated.append(label)
                return result[:100]
            attendance=rows('attendance','SELECT date,status FROM attendance WHERE student_id=? AND unit_id=? AND date BETWEEN ? AND ? ORDER BY date DESC',(*args,start,day))
            session_attendance=rows('session_attendance','''SELECT h.date,h.status,b.name AS subject FROM academic_session_attendance h JOIN academic_slots sl ON sl.id=h.slot_id JOIN academic_assignments a ON a.id=sl.assignment_id JOIN academic_allocations al ON al.id=a.allocation_id JOIN academic_classes k ON k.id=al.class_id JOIN academic_subjects b ON b.id=al.subject_id WHERE h.student_id=? AND k.unit_id=? AND h.date BETWEEN ? AND ? ORDER BY h.date DESC,h.id DESC''',(*args,start,day))
            # Current active year/semester roster; no other students or teacher private data.
            roster=''' FROM academic_memberships m JOIN academic_classes k ON k.id=m.class_id JOIN academic_years y ON y.unit_id=k.unit_id AND y.name=m.school_year JOIN academic_allocations al ON al.class_id=k.id JOIN academic_curricula cu ON cu.id=al.curriculum_id JOIN academic_subjects b ON b.id=al.subject_id JOIN academic_assignments a ON a.allocation_id=al.id JOIN users t ON t.id=a.teacher_id JOIN academic_semester_periods sp ON sp.year_id=y.id AND sp.semester=al.semester'''
            scope=" WHERE m.student_id=? AND k.unit_id=? AND y.active=1 AND cu.active=1 AND cu.unit_id=k.unit_id AND cu.school_year=m.school_year AND b.unit_id=k.unit_id AND b.active=1 AND a.archived=0 AND t.active=1 AND t.role='teacher' AND t.unit_id=k.unit_id AND sp.starts<=? AND sp.ends>=?"
            schedule=rows('schedule','SELECT sl.day,sl.start_minute,sl.end_minute,sl.room,b.name AS subject'+roster+' JOIN academic_slots sl ON sl.assignment_id=a.id'+scope+' ORDER BY sl.day,sl.start_minute',(*args,day,day))
            courses=rows('courses','SELECT l.id,l.title,l.category,b.name AS subject'+roster+' JOIN lms_courses l ON l.assignment_id=a.id'+scope+" AND l.status='active' ORDER BY l.title,l.id",(*args,day,day))
            tasks=[]
            if courses:
                ids=[r['id'] for r in courses]; marks=','.join('?' for _ in ids)
                tasks=rows('tasks',f'''SELECT t.id,t.course_id,t.title,t.due_at,(SELECT COUNT(*) FROM lms_submissions z WHERE z.task_id=t.id AND z.student_id=?) AS attempts FROM lms_tasks t WHERE t.course_id IN ({marks}) AND t.status='published' AND t.opens_at<=? ORDER BY t.due_at,t.id''',(sid,*ids,datetime.now(timezone.utc).isoformat()))
            exams=rows('exams', '''SELECT e.id,e.day,e.start_minute,e.end_minute,b.name AS subject,r.name AS room FROM exam_participants p JOIN exam_schedules e ON e.id=p.exam_id JOIN exam_periods ep ON ep.id=e.period_id JOIN academic_years y ON y.id=ep.year_id JOIN academic_allocations al ON al.id=e.allocation_id JOIN academic_classes k ON k.id=al.class_id JOIN academic_subjects b ON b.id=al.subject_id JOIN academic_rooms r ON r.id=p.room_id JOIN academic_memberships m ON m.class_id=k.id AND m.school_year=y.name AND m.student_id=p.student_id WHERE p.student_id=? AND y.unit_id=? AND k.unit_id=y.unit_id AND r.unit_id=y.unit_id AND e.status='published' AND e.day BETWEEN ? AND ? ORDER BY e.day,e.start_minute''',(*args,day,end))
            reports=rows('reports',"SELECT id,school_year,semester,revision,snapshot FROM semester_reports WHERE student_id=? AND unit_id=? AND status='published' ORDER BY school_year DESC,semester DESC,revision DESC",args)
            for r in reports:
                snap=json.loads(r.pop('snapshot'));r['subjects']=snap.get('subjects',[])
            invoices=rows('invoices','''SELECT i.id,i.period,i.fee_type,i.amount,i.discount,i.due_date,COALESCE(SUM(p.amount),0) AS paid,MAX(0,i.amount-i.discount-COALESCE(SUM(p.amount),0)) AS outstanding FROM invoices i LEFT JOIN finance_movements p ON p.invoice_id=i.id WHERE i.student_id=? AND i.unit_id=? GROUP BY i.id ORDER BY i.due_date DESC,i.id DESC''',args)
            payments=rows('payments','''SELECT p.receipt_no,p.amount,p.movement_type,p.created_at,i.period,i.fee_type FROM finance_movements p JOIN invoices i ON i.id=p.invoice_id WHERE i.student_id=? AND i.unit_id=? AND p.unit_id=i.unit_id ORDER BY p.created_at DESC,p.id DESC''',args)
            loans=rows('loans','''SELECT l.id,b.title,l.borrowed_on,l.due_on,l.returned_on,l.fine,l.return_condition FROM library_circulation_loans l JOIN library_catalog_copies cp ON cp.id=l.copy_id JOIN library_catalog_books b ON b.id=cp.book_id WHERE l.student_id=? AND l.unit_id=? AND cp.unit_id=l.unit_id AND b.unit_id=l.unit_id ORDER BY l.borrowed_on DESC,l.id DESC''',args)
            discipline=rows('discipline',"SELECT id,kind_name,category,severity,points,occurred_on FROM discipline_records WHERE student_id=? AND unit_id=? AND status='approved' ORDER BY occurred_on DESC,id DESC",args)
            achievements=rows('achievements',"SELECT id,category,title,achieved_on,level FROM student_achievements WHERE student_id=? AND unit_id=? AND status='approved' ORDER BY achieved_on DESC,id DESC",args)
            calendar=rows('calendar',"""SELECT e.id,e.kind,e.title,e.body,e.starts,e.ends,r.read_at FROM calendar_entries e LEFT JOIN calendar_entry_reads r ON r.entry_id=e.id AND r.user_id=? WHERE (e.unit_id IS NULL OR e.unit_id=?) AND e.status='published' AND e.target IN ('all',?) AND e.starts<=? AND e.ends>=? AND (e.kind<>'announcement' OR (e.starts<=? AND e.ends>=?)) ORDER BY e.starts,e.id""",(u['id'],uid,u['role'],end,day,day,day))
            total_points=c.execute("SELECT COALESCE(SUM(points),0) FROM discipline_records WHERE student_id=? AND unit_id=? AND status='approved'",args).fetchone()[0]
            outstanding=c.execute('''SELECT COALESCE(SUM(MAX(0,i.amount-i.discount-COALESCE((SELECT SUM(p.amount) FROM finance_movements p WHERE p.invoice_id=i.id),0))),0) FROM invoices i WHERE i.student_id=? AND i.unit_id=?''',args).fetchone()[0]
            return {'student':s,'as_of':day,'attendance_from':start,'agenda_until':end,'truncated':truncated,'summary':{'approved_points':total_points,'outstanding_rp':outstanding},'attendance':attendance,'session_attendance':session_attendance,'schedule':schedule,'courses':courses,'tasks':tasks,'exams':exams,'reports':reports,'invoices':invoices,'payments':payments,'loans':loans,'discipline':discipline,'achievements':achievements,'calendar':calendar}
