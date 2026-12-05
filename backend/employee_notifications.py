"""Live employee notifications, restricted to active employee in current unit."""
from datetime import date,timedelta


def projections(c,u,day):
    if u['role'] not in ('admin_unit','principal','teacher','tu','staff','librarian','counselor'):return []
    e=c.execute('SELECT id FROM hr_directory_employees WHERE user_id=? AND unit_id=? AND active=1',(u['id'],u['unit_id'])).fetchone()
    if not e:return []
    uid=u['unit_id']; eid=e['id']; actor=u['id']; today=date.fromisoformat(day)
    start=str(today-timedelta(days=30)); end=str(today+timedelta(days=7)); contract_end=str(today+timedelta(days=30))
    reads=dict(c.execute('SELECT event_key,read_at FROM student_notification_reads WHERE user_id=?',(actor,)))
    rows=[]
    def add(kind,oid,category,title,body,source):
        key=f'h:{uid}:{eid}:{kind}:{oid}'
        rows.append(dict(id=key,category=category,title=title,body=body,created_at=source,read_at=reads.get(key),date_kind='source'))
    for r in c.execute("SELECT l.id,l.status,l.starts,COALESCE((SELECT MAX(v.created_at) FROM hr_leave_events v WHERE v.leave_id=l.id AND v.status=l.status),l.created_at) AS event_at FROM hr_leave_requests l WHERE l.employee_id=? AND l.unit_id=? AND l.status IN ('approved','rejected','cancelled')",(eid,uid)):
        if start<=r['event_at'][:10]<=day:add('leave',f"{r['id']}:{r['status']}:{r['event_at']}",'hr','Status pengajuan cuti berubah','Periksa status pengajuan pada layanan mandiri: '+r['status'],r['event_at'])
    for r in c.execute('SELECT id,ends FROM hr_contracts WHERE employee_id=? AND unit_id=? AND ends BETWEEN ? AND ?',(eid,uid,day,contract_end)):
        add('contract',f"{r['id']}:{r['ends']}",'hr','Kontrak mendekati akhir masa berlaku','Periksa informasi kontrak pada layanan mandiri.',r['ends'])
    for r in c.execute('SELECT id,day,late_minutes FROM hr_time_records WHERE employee_id=? AND unit_id=? AND day BETWEEN ? AND ? AND late_minutes>0',(eid,uid,start,day)):
        add('late',f"{r['id']}:{r['late_minutes']}",'hr','Catatan keterlambatan','Periksa absensi tanggal '+r['day'],r['day'])
    for r in c.execute('''SELECT r.id,r.status,r.due_on,COALESCE((SELECT MAX(v.created_at) FROM hr_ops_events v WHERE v.request_id=r.id),r.created_at) AS event_at FROM hr_ops_requests r WHERE r.unit_id=? AND (r.requester_id=? OR r.employee_id=?)''',(uid,actor,eid)):
        if start<=r['event_at'][:10]<=day:add('ops',f"{r['id']}:{r['status']}:{r['event_at']}",'operations','Status pekerjaan','Periksa pekerjaan pada modul operasional: '+r['status'],r['event_at'])
        if r['status'] in ('approved','assigned','in_progress') and r['due_on'] and r['due_on']<=end:add('ops_due',f"{r['id']}:{r['due_on']}",'operations','Target penyelesaian pekerjaan','Target: '+r['due_on'],r['due_on'])
    for r in c.execute('''SELECT o.id,o.kind,o.status,o.due_on,COALESCE((SELECT MAX(v.created_at) FROM asset_operation_events v WHERE v.operation_id=o.id),o.created_at) AS event_at FROM asset_operations o JOIN asset_register a ON a.id=o.asset_id AND a.unit_id=o.unit_id WHERE o.unit_id=? AND (o.requester_id=? OR o.employee_id=?)''',(uid,actor,eid)):
        if start<=r['event_at'][:10]<=day:add('asset',f"{r['id']}:{r['status']}:{r['event_at']}",'asset','Status penggunaan aset' if r['kind']=='loan' else 'Status pemeliharaan aset','Periksa transaksi aset: '+r['status'],r['event_at'])
        if r['status'] in ('approved','active') and r['due_on']<=end:add('asset_due',f"{r['id']}:{r['due_on']}",'asset','Pengingat pengembalian aset' if r['kind']=='loan' else 'Target pemeliharaan aset','Target: '+r['due_on'],r['due_on'])
    return rows
