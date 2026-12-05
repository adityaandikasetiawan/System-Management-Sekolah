"""Unit-scoped historical reads and guarded central-admin student transfer.

The transfer endpoint is opt-in for development until cross-module UAT is approved.
"""
import os
from typing import Optional
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field
from academic_roster import historical_class
from academic_teaching import school_today

class UnitTransfer(BaseModel):
    class_id:int=Field(gt=0)
    reason:str=Field(min_length=3,max_length=500)


def register(app,conn,require,audit):
    prefix='/api/v1/academic/'
    @app.post(prefix+'memberships/{student_id}/transfer-unit')
    def transfer_unit(student_id:int,data:UnitTransfer,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin'])
        if os.getenv('SMS_ENABLE_UNIT_TRANSFER_DEV')!='1':
            raise HTTPException(503,'Unit transfer pending cross-module UAT')
        today=school_today().isoformat()
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            st=c.execute('SELECT * FROM students WHERE id=?',(student_id,)).fetchone()
            dest=c.execute('SELECT * FROM academic_classes WHERE id=?',(data.class_id,)).fetchone()
            if not st or not dest:raise HTTPException(404,'Student or class missing')
            if st['status']!='active' or st['unit_id']==dest['unit_id']:raise HTTPException(422,'Active student and distinct destination unit required')
            src_year=c.execute('SELECT * FROM academic_years WHERE unit_id=? AND active=1 AND starts<=? AND ends>=?',(st['unit_id'],today,today)).fetchone()
            dst_year=c.execute('SELECT * FROM academic_years WHERE unit_id=? AND name=? AND active=1 AND starts<=? AND ends>=?',(dest['unit_id'],dest['school_year'],today,today)).fetchone()
            if not src_year or not dst_year or src_year['name']!=dst_year['name']:raise HTTPException(409,'Matching active academic years required')
            old=c.execute('SELECT m.*,k.unit_id,k.name FROM academic_memberships m JOIN academic_classes k ON k.id=m.class_id WHERE m.student_id=? AND m.school_year=?',(student_id,src_year['name'])).fetchone()
            if not old or old['unit_id']!=st['unit_id'] or old['name']!=st['class_name']:raise HTTPException(409,'Current membership must be reconciled before transfer')
            if historical_class(c,student_id,src_year['name'],today)!=old['class_id']:raise HTTPException(409,'Historical membership must be reconciled before transfer')
            if c.execute('SELECT 1 FROM attendance WHERE student_id=? AND date>=? UNION ALL SELECT 1 FROM academic_session_attendance WHERE student_id=? AND date>=?',(student_id,today,student_id,today)).fetchone():raise HTTPException(409,'Attendance already exists on or after transfer date')
            if c.execute('SELECT 1 FROM library_loans WHERE student_id=? AND returned_at IS NULL',(student_id,)).fetchone():raise HTTPException(409,'Resolve outstanding library loans before transfer')
            if c.execute('SELECT 1 FROM library_circulation_loans WHERE student_id=? AND returned_on IS NULL',(student_id,)).fetchone():raise HTTPException(409,'Resolve outstanding catalogue loans before transfer')
            # Leave and move events are written by the existing membership trigger.
            c.execute('UPDATE academic_memberships SET class_id=? WHERE id=?',(dest['id'],old['id']))
            c.execute('UPDATE academic_membership_history SET reason=?,effective_date=? WHERE id IN (SELECT id FROM academic_membership_history WHERE student_id=? AND school_year=? ORDER BY id DESC LIMIT 2)',(data.reason,today,student_id,src_year['name']))
            c.execute('UPDATE students SET unit_id=?,class_name=? WHERE id=?',(dest['unit_id'],dest['name'],student_id))
            c.execute("DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE role='student' AND student_id=? UNION SELECT user_id FROM guardian_students WHERE student_id=?)",(student_id,student_id))
            c.execute("UPDATE users SET unit_id=? WHERE role='student' AND student_id=?",(dest['unit_id'],student_id))
            c.execute('UPDATE guardian_students SET unit_id=? WHERE student_id=?',(dest['unit_id'],student_id))
            audit(c,u,'transfer_unit','student',student_id)
        return {'student_id':student_id,'from_unit':st['unit_id'],'to_unit':dest['unit_id'],'class_id':dest['id'],'effective_date':today}

    @app.get(prefix+'historical-records/{student_id}')
    def historical_records(student_id:int,unit_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit','principal','tu','parent','student'])
        with conn() as c:
            st=c.execute('SELECT * FROM students WHERE id=?',(student_id,)).fetchone()
            if not st:raise HTTPException(404,'Student missing')
            role=u['role']
            if role=='student' and (u['student_id']!=student_id or u['unit_id']!=st['unit_id']):raise HTTPException(403,'Student forbidden')
            if role=='parent' and not c.execute('SELECT 1 FROM guardian_students WHERE user_id=? AND student_id=? AND unit_id=?',(u['id'],student_id,st['unit_id'])).fetchone():raise HTTPException(403,'Student forbidden')
            if role not in ('admin','parent','student') and u['unit_id']!=unit_id:raise HTTPException(403,'Unit forbidden')
            events=[dict(r) for r in c.execute('SELECT h.school_year,h.class_id,k.name AS class_name,h.action,h.at,h.effective_date,h.reason FROM academic_membership_history h JOIN academic_classes k ON k.id=h.class_id WHERE h.student_id=? AND k.unit_id=? ORDER BY h.id',(student_id,unit_id))]
            if not events and st['unit_id']!=unit_id:raise HTTPException(403,'No membership in requested unit')
            attendance=[dict(r) for r in c.execute('SELECT date,status FROM attendance WHERE student_id=? AND unit_id=? ORDER BY date DESC',(student_id,unit_id))]
            grades=[dict(r) for r in c.execute('SELECT subject,kind,score FROM grades WHERE student_id=? AND unit_id=? ORDER BY id',(student_id,unit_id))]
            sessions=[dict(r) for r in c.execute('''SELECT sa.date,sa.status,sa.slot_id,sub.name AS subject FROM academic_session_attendance sa JOIN academic_slots sl ON sl.id=sa.slot_id JOIN academic_assignments x ON x.id=sl.assignment_id JOIN academic_allocations al ON al.id=x.allocation_id JOIN academic_curricula cu ON cu.id=al.curriculum_id JOIN academic_subjects sub ON sub.id=al.subject_id WHERE sa.student_id=? AND cu.unit_id=? ORDER BY sa.date DESC''',(student_id,unit_id))]
            reports=[dict(r) for r in c.execute("SELECT id,school_year,semester,revision,status FROM semester_reports WHERE student_id=? AND unit_id=? AND status='published' ORDER BY id DESC",(student_id,unit_id))]
            # No current class, address or parent contact is revealed to historical-unit staff.
            return {'student_id':student_id,'unit_id':unit_id,'membership_history':events,'attendance':attendance,'session_attendance':sessions,'grades':grades,'published_reports':reports}
