"""Live, recipient-scoped notification projections; no transaction duplication."""
from datetime import date, timedelta, datetime, timezone
from notification_templates import render


def projections(c,u,day):
    if u['role']=='student':
        children=c.execute("SELECT id,unit_id,name FROM students WHERE id=? AND unit_id=? AND status='active'",(u['student_id'],u['unit_id']))
    elif u['role']=='parent':
        children=c.execute("SELECT DISTINCT s.id,s.unit_id,s.name FROM students s JOIN guardian_students g ON g.student_id=s.id AND g.unit_id=s.unit_id WHERE g.user_id=? AND s.status='active'",(u['id'],))
    else:return []
    reads=dict(c.execute('SELECT event_key,read_at FROM student_notification_reads WHERE user_id=?',(u['id'],)))
    rows=[]
    today=date.fromisoformat(day); start=str(today-timedelta(days=30)); end=str(today+timedelta(days=7))
    for s in children:
        args=(s['id'],s['unit_id'])
        def add(kind,oid,category,title,body,source_date):
            key=f"d:{s['unit_id']}:{s['id']}:{kind}:{oid}"
            rows.append(dict(id=key,category=category,title=title,body=f"{s['name']}: {body}",created_at=source_date,read_at=reads.get(key),date_kind='source'))
        for r in c.execute('''SELECT i.id,i.period,i.due_date,MAX(0,i.amount-i.discount-COALESCE((SELECT SUM(p.amount) FROM finance_movements p WHERE p.invoice_id=i.id AND p.unit_id=i.unit_id),0)) AS balance FROM invoices i WHERE i.student_id=? AND i.unit_id=?''',args):
            if r['balance']>0 and r['due_date']<=str(today+timedelta(days=3)):
                title,body=render(c,s['unit_id'],'due','Tagihan belum lunas',f"Periode {r['period']}; jatuh tempo {r['due_date']}. Periksa saldo pada portal.",{'period':r['period'],'due_date':r['due_date']})
                add('due',r['id'],'finance',title,body,r['due_date'])
        for r in c.execute('''SELECT p.id,p.movement_type,p.created_at,p.amount,p.receipt_no,i.amount-i.discount-COALESCE((SELECT SUM(m.amount) FROM finance_movements m WHERE m.invoice_id=i.id AND m.unit_id=i.unit_id),0) AS balance FROM finance_movements p JOIN invoices i ON i.id=p.invoice_id AND i.unit_id=p.unit_id WHERE i.student_id=? AND i.unit_id=? AND substr(p.created_at,1,10) BETWEEN ? AND ?''',(*args,start,day)):
            title,body='Penyesuaian pembayaran tercatat','Periksa riwayat pembayaran pada portal.'
            if r['movement_type']=='payment':
                title,body=render(c,s['unit_id'],'payment','Pembayaran tercatat',body,{})
                body+=f" Jumlah pembayaran: Rp {r['amount']}; sisa tagihan saat ini: Rp {max(0,r['balance'])}; kuitansi: {r['receipt_no']}. Status saat ini: {'Lunas' if r['balance']<=0 else 'Belum lunas'}."
            add('movement',r['id'],'finance',title,body,r['created_at'])
        for r in c.execute("SELECT id,school_year,semester,revision FROM semester_reports WHERE student_id=? AND unit_id=? AND status='published'",args):
            add('report',r['id'],'academic','Rapor tersedia',f"Tahun ajaran {r['school_year']}, semester {r['semester']}, revisi {r['revision']}.",str(r['school_year']))
        for r in c.execute('SELECT id,date,status FROM attendance WHERE student_id=? AND unit_id=? AND date BETWEEN ? AND ?',(*args,start,day)):
            add('attendance',f"{r['id']}:{r['status']}",'academic','Catatan absensi',f"Tanggal {r['date']}. Periksa status kehadiran pada portal.",r['date'])
        for r in c.execute('''SELECT DISTINCT e.id,e.day,e.start_minute FROM exam_participants p JOIN exam_schedules e ON e.id=p.exam_id JOIN exam_periods ep ON ep.id=e.period_id JOIN academic_years y ON y.id=ep.year_id JOIN academic_allocations al ON al.id=e.allocation_id JOIN academic_classes k ON k.id=al.class_id JOIN academic_rooms room ON room.id=p.room_id JOIN academic_memberships m ON m.class_id=k.id AND m.school_year=y.name AND m.student_id=p.student_id WHERE p.student_id=? AND y.unit_id=? AND k.unit_id=y.unit_id AND room.unit_id=y.unit_id AND e.status='published' AND e.day BETWEEN ? AND ?''',(*args,day,end)):
            add('exam',f"{r['id']}:{r['day']}:{r['start_minute']}",'academic','Jadwal ujian mendatang',f"Ujian tanggal {r['day']}. Periksa jadwal pada portal.",r['day'])
        for r in c.execute("SELECT id,due_on FROM library_circulation_loans WHERE student_id=? AND unit_id=? AND returned_on IS NULL AND due_on<=?",(*args,end)):
            add('library_due',f"{r['id']}:{r['due_on']}",'library','Pengembalian buku terlambat' if r['due_on']<day else 'Pengingat pengembalian buku',f"Jatuh tempo {r['due_on']}. Periksa riwayat peminjaman.",r['due_on'])
        clock=datetime.now(timezone.utc)
        for r in c.execute("""SELECT DISTINCT t.id,t.opens_at,t.due_at,t.title FROM lms_tasks t JOIN lms_courses co ON co.id=t.course_id JOIN academic_assignments x ON x.id=co.assignment_id JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_classes k ON k.id=a.class_id JOIN academic_curricula cu ON cu.id=a.curriculum_id JOIN academic_subjects sub ON sub.id=a.subject_id JOIN users teacher ON teacher.id=x.teacher_id JOIN academic_memberships m ON m.class_id=k.id AND m.school_year=k.school_year JOIN academic_years y ON y.unit_id=k.unit_id AND y.name=k.school_year WHERE m.student_id=? AND k.unit_id=? AND y.active=1 AND cu.unit_id=k.unit_id AND cu.school_year=k.school_year AND cu.active=1 AND sub.unit_id=k.unit_id AND sub.active=1 AND teacher.unit_id=k.unit_id AND teacher.active=1 AND teacher.role='teacher' AND x.archived=0 AND co.status='active' AND t.status='published'""",args):
            opened=datetime.fromisoformat(r['opens_at']); due=datetime.fromisoformat(r['due_at'])
            if opened>clock:continue
            if opened>=clock-timedelta(days=30):
                add('task',r['id'],'academic','Tugas tersedia',r['title'],r['opens_at'])
            if clock<=due<=clock+timedelta(days=7) and not c.execute('SELECT 1 FROM lms_submissions WHERE task_id=? AND student_id=?',(r['id'],s['id'])).fetchone():
                add('task_due',f"{r['id']}:{r['due_at']}",'academic','Pengingat tugas',r['title'],r['due_at'])
            grade=c.execute('SELECT id,created_at FROM lms_grade_revisions WHERE task_id=? AND student_id=? AND published=1 ORDER BY id DESC LIMIT 1',(r['id'],s['id'])).fetchone()
            if grade:
                add('task_grade',grade['id'],'academic','Nilai tugas tersedia',r['title'],grade['created_at'])
        for r in c.execute("""SELECT q.id,q.reviewed_at FROM finance_payment_proofs q JOIN invoices i ON i.id=q.invoice_id WHERE i.student_id=? AND i.unit_id=? AND q.submitted_by=? AND q.status='rejected' AND substr(q.reviewed_at,1,10) BETWEEN ? AND ?""",(*args,u['id'],start,day)):
            add('proof_rejected',r['id'],'finance','Bukti pembayaran ditolak','Periksa status verifikasi pembayaran pada portal.',r['reviewed_at'])
    return rows
