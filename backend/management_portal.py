"""Role-specific aggregate portal; no private student or employee records."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from typing import Optional
from fastapi import Header,HTTPException,Response,Query

ROLES=['admin','admin_unit','principal','tu','librarian','counselor','staff']
MANAGERS={'admin','admin_unit','principal'}

def register(app,conn,require):
    @app.get('/api/v1/management-portal/overview')
    def overview(response:Response,unit_id:Optional[int]=None,attendance_days:int=Query(30,ge=1,le=90),authorization:Optional[str]=Header(None)):
        u=require(authorization,ROLES); role=u['role']
        response.headers['Cache-Control']='no-store'
        today=datetime.now(ZoneInfo('Asia/Jakarta')).date(); day=str(today); start=str(today-timedelta(days=attendance_days-1))
        if role!='admin' and unit_id is not None and unit_id!=u['unit_id']:raise HTTPException(403,'Unit forbidden')
        uid=unit_id if role=='admin' else u['unit_id']
        with conn() as c:
            c.execute('BEGIN')
            units=[dict(r) for r in c.execute('SELECT id,name FROM units WHERE (? IS NULL OR id=?) ORDER BY id',(uid,uid))]
            if uid is not None and not units:raise HTTPException(404,'Unit unavailable')
            result=[]
            for unit in units:
                i=unit['id']; groups={}
                def scalar(sql,*args):return c.execute(sql,(i,*args)).fetchone()[0]
                def count(table,where='1=1',*args):return scalar(f'SELECT COUNT(*) FROM {table} WHERE unit_id=? AND ({where})',*args)
                if role in MANAGERS or role=='tu':
                    groups['Akademik']={'Siswa aktif':count('students',"status='active'"),'Guru aktif':count('users',"role='teacher' AND active=1"),f'Catatan absensi {attendance_days} hari':count('attendance','date BETWEEN ? AND ?',start,day),'Rapor terpublikasi':count('semester_reports',"status='published'")}
                    groups['PPDB']={r['status']:r['n'] for r in c.execute('SELECT status,COUNT(*) n FROM applicants WHERE unit_id=? GROUP BY status ORDER BY status',(i,))}
                    groups['Keuangan']={'Jumlah tagihan':count('invoices'),'Saldo tagihan (Rp)':scalar('SELECT COALESCE(SUM(MAX(0,amount-discount-COALESCE((SELECT SUM(m.amount) FROM finance_movements m WHERE m.invoice_id=invoices.id AND m.unit_id=invoices.unit_id),0))),0) FROM invoices WHERE unit_id=?')}
                if role in MANAGERS:
                    groups['Kepegawaian']={'Pegawai aktif':count('hr_directory_employees','active=1'),'Cuti menunggu review':count('hr_leave_requests',"status='pending'")}
                    groups['Operasional']={'Pengajuan menunggu review':count('hr_ops_requests',"status='pending'"),'Pekerjaan ditugaskan':count('hr_ops_requests',"status='assigned'")}
                if role in MANAGERS or role=='tu':
                    groups['Aset']={'Aset aktif':count('asset_register','active=1'),'Aset rusak aktif':count('asset_register',"active=1 AND condition='damaged'"),'Transaksi aset aktif':count('asset_operations',"status IN ('approved','active')")}
                if role in MANAGERS or role=='librarian':
                    groups['Perpustakaan']={'Pinjaman terbuka':count('library_circulation_loans','returned_on IS NULL'),'Pinjaman terlambat':count('library_circulation_loans','returned_on IS NULL AND due_on<?',day)}
                if role in MANAGERS or role=='counselor':
                    groups['Kesiswaan']={'Pelanggaran disetujui':count('discipline_records',"status='approved'"),'Pelanggaran menunggu review':count('discipline_records',"status='pending'"),'Prestasi disetujui':count('student_achievements',"status='approved'"),'Prestasi menunggu review':count('student_achievements',"status='pending'")}
                if role=='staff':
                    employee=c.execute('SELECT id FROM hr_directory_employees WHERE user_id=? AND unit_id=? AND active=1',(u['id'],i)).fetchone()
                    if not employee:raise HTTPException(403,'Active linked employee required')
                    groups['Pekerjaan saya']={'Pengajuan sendiri':count('hr_ops_requests','requester_id=?',u['id']),'Penugasan aktif saya':count('hr_ops_requests',"employee_id=? AND status='assigned'",employee['id'])}
                result.append({'unit':unit,'groups':groups})
            return {'role':role,'as_of':day,'attendance_from':start,'units':result}
