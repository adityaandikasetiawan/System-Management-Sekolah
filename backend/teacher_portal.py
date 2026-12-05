"""Current teacher assignments and own employee records, read only."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from typing import Optional
from fastapi import Header,Response,HTTPException

def register(app,conn,require):
    @app.get('/api/v1/teacher-portal/overview')
    def overview(response:Response,authorization:Optional[str]=Header(None)):
        u=require(authorization,['teacher']); response.headers['Cache-Control']='no-store'
        uid=u['unit_id']; tid=u['id']; today=datetime.now(ZoneInfo('Asia/Jakarta')).date(); day=str(today); start=str(today-timedelta(days=30)); end=str(today+timedelta(days=30))
        if uid is None:raise HTTPException(403,'Unit required')
        with conn() as c:
            c.execute('BEGIN'); truncated=[]
            def rows(label,sql,args):
                result=[dict(r) for r in c.execute(sql+' LIMIT 101',args)]
                if len(result)>100:truncated.append(label)
                return result[:100]
            scope=''' FROM academic_assignments a JOIN academic_allocations al ON al.id=a.allocation_id JOIN academic_classes k ON k.id=al.class_id JOIN academic_curricula cu ON cu.id=al.curriculum_id JOIN academic_subjects b ON b.id=al.subject_id JOIN academic_years y ON y.unit_id=k.unit_id AND y.name=k.school_year JOIN academic_semester_periods sp ON sp.year_id=y.id AND sp.semester=al.semester'''
            where=''' WHERE a.teacher_id=? AND k.unit_id=? AND cu.unit_id=k.unit_id AND b.unit_id=k.unit_id AND cu.school_year=k.school_year AND a.archived=0 AND cu.active=1 AND b.active=1 AND y.active=1 AND sp.starts<=? AND sp.ends>=?'''
            args=(tid,uid,day,day)
            assignments=rows('assignments','SELECT a.id, k.name AS class_name,b.name AS subject,k.school_year,al.semester,al.periods_per_week'+scope+where+' ORDER BY k.name,b.name,a.id',args)
            schedule=rows('schedule','SELECT a.id AS assignment_id,k.name AS class_name,b.name AS subject,sl.day,sl.start_minute,sl.end_minute,sl.room,sl.periods'+scope+' JOIN academic_slots sl ON sl.assignment_id=a.id'+where+' ORDER BY sl.day,sl.start_minute,sl.id',args)
            roster=rows('roster','SELECT DISTINCT k.id AS class_id,k.name AS class_name,s.id AS student_id,s.nis,s.name'+scope+' JOIN academic_memberships m ON m.class_id=k.id AND m.school_year=k.school_year JOIN students s ON s.id=m.student_id AND s.unit_id=k.unit_id'+where+" AND s.status='active' ORDER BY k.name,s.name,s.id",args)
            courses=rows('courses','SELECT l.id,l.title,l.status,k.name AS class_name,b.name AS subject'+scope+' JOIN lms_courses l ON l.assignment_id=a.id'+where+" AND l.status<>'archived' ORDER BY l.id",args)
            tasks=rows('tasks','SELECT t.id,t.title,t.status,t.due_at,l.id AS course_id'+scope+' JOIN lms_courses l ON l.assignment_id=a.id JOIN lms_tasks t ON t.course_id=l.id'+where+" AND l.status<>'archived' AND t.status<>'archived' ORDER BY t.due_at,t.id",args)
            workload=c.execute('SELECT COALESCE(SUM(al.periods_per_week),0)'+scope+where,args).fetchone()[0]
            exams=rows('exams',"""SELECT e.id,e.day,e.start_minute,e.end_minute,r.name AS room FROM exam_proctors p JOIN exam_schedules e ON e.id=p.exam_id JOIN exam_periods ep ON ep.id=e.period_id JOIN academic_years y ON y.id=ep.year_id JOIN academic_rooms r ON r.id=p.room_id WHERE p.teacher_id=? AND y.unit_id=? AND r.unit_id=y.unit_id AND e.status='published' AND e.day BETWEEN ? AND ? ORDER BY e.day,e.start_minute""",(tid,uid,day,end))
            employee=c.execute('SELECT id,employee_no,name,employment,joined_on FROM hr_directory_employees WHERE user_id=? AND unit_id=? AND active=1',(tid,uid)).fetchone()
            hr_attendance=[];leaves=[];operations=[];assets=[]
            if employee:
                eid=employee['id']
                hr_attendance=rows('hr_attendance','SELECT day,check_in,check_out,late_minutes FROM hr_time_records WHERE employee_id=? AND unit_id=? AND day BETWEEN ? AND ? ORDER BY day DESC',(eid,uid,start,day))
                leaves=rows('leaves','SELECT id,kind,starts,ends,days,status FROM hr_leave_requests WHERE employee_id=? AND unit_id=? ORDER BY starts DESC,id DESC',(eid,uid))
                operations=rows('operations','SELECT id,title,status,due_on FROM hr_ops_requests WHERE unit_id=? AND (requester_id=? OR employee_id=?) ORDER BY id DESC',(uid,tid,eid))
                assets=rows('assets','SELECT o.id,a.name,o.kind,o.status,o.due_on FROM asset_operations o JOIN asset_register a ON a.id=o.asset_id AND a.unit_id=o.unit_id WHERE o.unit_id=? AND (o.requester_id=? OR o.employee_id=?) ORDER BY o.id DESC',(uid,tid,eid))
            calendar=rows('calendar',"""SELECT e.id,e.kind,e.title,e.body,e.starts,e.ends,r.read_at FROM calendar_entries e LEFT JOIN calendar_entry_reads r ON r.entry_id=e.id AND r.user_id=? WHERE (e.unit_id IS NULL OR e.unit_id=?) AND e.status='published' AND e.target IN ('all','teacher') AND e.starts<=? AND e.ends>=? AND (e.kind<>'announcement' OR (e.starts<=? AND e.ends>=?)) ORDER BY e.starts,e.id""",(tid,uid,end,day,day,day))
            return dict(profile={'user_id':tid,'username':u['username'],'unit_id':uid},employee=dict(employee) if employee else None,as_of=day,summary={'periods_per_week':workload},truncated=truncated,assignments=assignments,schedule=schedule,roster=roster,courses=courses,tasks=tasks,exams=exams,hr_attendance=hr_attendance,leaves=leaves,operations=operations,assets=assets,calendar=calendar)
