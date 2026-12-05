"""Aggregate extensions, using the report's authorized unit and read transaction."""
import json
from datetime import date
from collections import Counter

def append_metrics(c, i, today, a, b, add):
    # Current outstanding principal, not a historical or installment-level aging report.
    buckets=dict.fromkeys(('Belum jatuh tempo','0–30 hari','31–60 hari','61–90 hari','>90 hari','Tanggal tidak valid'),0)
    for r in c.execute('''SELECT due_date,MAX(0,amount-discount-COALESCE((SELECT SUM(m.amount) FROM finance_movements m WHERE m.invoice_id=invoices.id AND m.unit_id=invoices.unit_id),0)) balance FROM invoices WHERE unit_id=?''',(i,)):
        try: age=(today-date.fromisoformat(r['due_date'])).days
        except (ValueError,TypeError): label='Tanggal tidak valid'
        else: label='Belum jatuh tempo' if age<0 else '0–30 hari' if age<=30 else '31–60 hari' if age<=60 else '61–90 hari' if age<=90 else '>90 hari'
        buckets[label]+=r['balance']
    for label,value in buckets.items():add('Umur tagihan',label,value,measure='IDR')
    for r in c.execute("""SELECT COALESCE(substr(date(m.created_at,'+7 hours'),1,7),'?') month,SUM(m.amount) total FROM finance_movements m WHERE m.unit_id=? AND date(m.created_at,'+7 hours') BETWEEN ? AND ? GROUP BY month ORDER BY month""",(i,a,b)):
        add('Penerimaan bulanan',r['month'],r['total'],'period','IDR')
    for r in c.execute("""SELECT inv.fee_type,SUM(m.amount) total FROM finance_movements m JOIN invoices inv ON inv.id=m.invoice_id AND inv.unit_id=m.unit_id WHERE m.unit_id=? AND date(m.created_at,'+7 hours') BETWEEN ? AND ? GROUP BY inv.fee_type ORDER BY inv.fee_type""",(i,a,b)):
        add('Penerimaan per jenis biaya',r['fee_type'],r['total'],'period','IDR')
    total=c.execute('SELECT COUNT(*) FROM applicants WHERE unit_id=?',(i,)).fetchone()[0]
    enrolled=c.execute('SELECT COUNT(*) FROM admission_enrollments e JOIN applicants p ON p.id=e.application_id AND p.unit_id=e.unit_id WHERE e.unit_id=?',(i,)).fetchone()[0]
    add('Konversi PPDB','Pendaftar terhubung enrollment',enrolled)
    if total: add('Konversi PPDB','Rasio enrollment seluruh pendaftar',round(100*enrolled/total,2),measure='percent')
    workload=c.execute('''SELECT COALESCE(SUM(al.periods_per_week),0),COUNT(DISTINCT t.id) FROM academic_assignments x JOIN academic_allocations al ON al.id=x.allocation_id JOIN academic_classes k ON k.id=al.class_id JOIN academic_curricula cu ON cu.id=al.curriculum_id JOIN academic_subjects s ON s.id=al.subject_id JOIN users t ON t.id=x.teacher_id JOIN academic_years y ON y.unit_id=k.unit_id AND y.name=k.school_year JOIN academic_semester_periods sp ON sp.year_id=y.id AND sp.semester=al.semester WHERE k.unit_id=? AND cu.unit_id=k.unit_id AND cu.school_year=k.school_year AND s.unit_id=k.unit_id AND t.unit_id=k.unit_id AND t.role='teacher' AND t.active=1 AND x.archived=0 AND cu.active=1 AND s.active=1 AND y.active=1 AND sp.starts<=? AND sp.ends>=?''',(i,str(today),str(today))).fetchone()
    add('Beban mengajar','Alokasi JP aktif per minggu',workload[0],measure='JP')
    add('Beban mengajar','Guru dengan alokasi aktif',workload[1])
    # Latest published revision per student and term; count subject scores, not students.
    for term in c.execute("SELECT DISTINCT school_year,semester FROM semester_reports WHERE unit_id=? AND status='published' ORDER BY school_year,semester",(i,)):
        counts=Counter({'0–59':0,'60–69':0,'70–79':0,'80–89':0,'90–100':0}); invalid=0
        for r in c.execute("""SELECT snapshot FROM semester_reports r WHERE unit_id=? AND school_year=? AND semester=? AND status='published' AND revision=(SELECT MAX(revision) FROM semester_reports q WHERE q.student_id=r.student_id AND q.unit_id=r.unit_id AND q.school_year=r.school_year AND q.semester=r.semester AND q.status='published')""",(i,term['school_year'],term['semester'])):
            try:
                subjects=json.loads(r['snapshot'])['subjects']; assert isinstance(subjects,list)
                for subject in subjects:
                    v=subject.get('score') if isinstance(subject,dict) else None
                    if isinstance(v,bool) or not isinstance(v,(int,float)) or not 0<=v<=100: invalid+=1;continue
                    counts['0–59' if v<60 else '60–69' if v<70 else '70–79' if v<80 else '80–89' if v<90 else '90–100']+=1
            except (ValueError,TypeError,KeyError,AssertionError):invalid+=1
        group=f"Distribusi nilai {term['school_year']} S{term['semester']}"
        for label,value in counts.items():add(group,label,value,measure='subject_scores')
        add(group,'Data tidak valid',invalid,measure='records')
