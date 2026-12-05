"""Scoped aggregate reports; current snapshots are explicitly separate from period flows."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from typing import Optional
from io import BytesIO
from fastapi import Header, HTTPException, Response
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from advanced_analytics import append_metrics

ROLES=['admin','admin_unit','principal','tu','librarian','counselor']
MANAGERS={'admin','admin_unit','principal'}

def register(app,conn,require):
    def report(authorization,unit_id,starts,ends):
        u=require(authorization,ROLES); role=u['role']
        today=datetime.now(ZoneInfo('Asia/Jakarta')).date()
        ends=ends or today; starts=starts or ends-timedelta(days=29)
        if starts>ends or ends>today or (ends-starts).days>365:
            raise HTTPException(422,'Invalid period: maximum 366 days, no future dates')
        if role!='admin' and unit_id is not None and unit_id!=u['unit_id']:
            raise HTTPException(403,'Unit forbidden')
        uid=unit_id if role=='admin' else u['unit_id']
        rows=[]; trend=[]; a,b=str(starts),str(ends)
        with conn() as c:
            c.execute('BEGIN')
            units=[dict(r) for r in c.execute('SELECT id,name FROM units WHERE (? IS NULL OR id=?) ORDER BY id',(uid,uid))]
            if uid is not None and not units:raise HTTPException(404,'Unit unavailable')
            for unit in units:
                i=unit['id']
                def scalar(sql,*args):return c.execute(sql,(i,*args)).fetchone()[0]
                def add(group,metric,value,basis='current',measure='count'):
                    rows.append(dict(unit_id=i,unit=unit['name'],group=group,metric=metric,value=value,basis=basis,measure=measure))
                def count(group,metric,table,where='1=1',args=(),basis='current'):
                    add(group,metric,scalar(f'SELECT COUNT(*) FROM {table} WHERE unit_id=? AND ({where})',*args),basis)
                if role in MANAGERS or role=='tu':
                    count('Akademik','Siswa aktif','students',"status='active'")
                    count('Akademik','Akun guru aktif','users',"role='teacher' AND active=1")
                    count('Akademik','Catatan absensi','attendance','date BETWEEN ? AND ?',(a,b),'period')
                    add('Akademik','Siswa dengan rapor published',scalar("SELECT COUNT(DISTINCT student_id) FROM semester_reports WHERE unit_id=? AND status='published'"))
                    for r in c.execute('SELECT status,COUNT(*) n FROM applicants WHERE unit_id=? GROUP BY status ORDER BY status',(i,)):
                        add('PPDB','Status '+r['status'],r['n'])
                    count('PPDB','Total pendaftar','applicants')
                    add('Keuangan','Saldo tagihan',scalar('SELECT COALESCE(SUM(MAX(0,amount-discount-COALESCE((SELECT SUM(m.amount) FROM finance_movements m WHERE m.invoice_id=invoices.id AND m.unit_id=invoices.unit_id),0))),0) FROM invoices WHERE unit_id=?'),measure='IDR')
                    for metric,condition in [('Pembayaran bruto',"movement_type='payment'"),('Refund dan reversal',"amount<0"),('Penerimaan neto','1=1')]:
                        add('Keuangan',metric,scalar(f"SELECT COALESCE(SUM(amount),0) FROM finance_movements WHERE unit_id=? AND date(created_at,'+7 hours') BETWEEN ? AND ? AND ({condition})",a,b),'period','IDR')
                    for r in c.execute("SELECT date(created_at,'+7 hours') day,SUM(amount) value FROM finance_movements WHERE unit_id=? AND date(created_at,'+7 hours') BETWEEN ? AND ? GROUP BY day ORDER BY day",(i,a,b)):
                        trend.append(dict(unit_id=i,unit=unit['name'],day=r['day'],metric='Penerimaan neto',value=r['value'],measure='IDR'))
                    append_metrics(c,i,today,a,b,add)
                    count('Aset','Aset aktif','asset_register','active=1')
                    count('Aset','Aset rusak','asset_register',"active=1 AND condition='damaged'")
                    add('Aset','Biaya pemeliharaan selesai',scalar("SELECT COALESCE(SUM(cost),0) FROM asset_operations WHERE unit_id=? AND status='completed' AND kind IN ('preventive','corrective') AND date(completed_at,'+7 hours') BETWEEN ? AND ?",a,b),'period','IDR')
                if role in MANAGERS:
                    count('HR','Pegawai aktif','hr_directory_employees','active=1')
                    count('HR','Catatan absensi pegawai','hr_time_records','day BETWEEN ? AND ?',(a,b),'period')
                    add('HR','Menit keterlambatan',scalar('SELECT COALESCE(SUM(late_minutes),0) FROM hr_time_records WHERE unit_id=? AND day BETWEEN ? AND ?',a,b),'period','minutes')
                    count('HR','Cuti disetujui tumpang tindih periode','hr_leave_requests',"status='approved' AND starts<=? AND ends>=?",(b,a),'period')
                    count('Operasional','Pengajuan dibuat','hr_ops_requests',"date(created_at,'+7 hours') BETWEEN ? AND ?",(a,b),'period')
                    count('Operasional','Pekerjaan aktif','hr_ops_requests',"status='assigned'")
                if role in MANAGERS or role=='librarian':
                    count('Perpustakaan','Peminjaman periode','library_circulation_loans','borrowed_on BETWEEN ? AND ?',(a,b),'period')
                    count('Perpustakaan','Peminjaman terbuka','library_circulation_loans','returned_on IS NULL')
                    count('Perpustakaan','Peminjaman terlambat','library_circulation_loans','returned_on IS NULL AND due_on<?',(str(today),))
                if role in MANAGERS or role=='counselor':
                    count('Kesiswaan','Pelanggaran disetujui','discipline_records',"status='approved'")
                    count('Kesiswaan','Prestasi disetujui','student_achievements',"status='approved'")
        return dict(role=role,as_of=str(today),starts=a,ends=b,units=units,rows=rows,trend=trend)
    base='/api/v1/integrated-reporting'
    @app.get(base+'/overview')
    def overview(response:Response,unit_id:Optional[int]=None,starts:Optional[date]=None,ends:Optional[date]=None,authorization:Optional[str]=Header(None)):
        response.headers['Cache-Control']='no-store'
        return report(authorization,unit_id,starts,ends)
    @app.get(base+'/report.xlsx')
    def xlsx(unit_id:Optional[int]=None,starts:Optional[date]=None,ends:Optional[date]=None,authorization:Optional[str]=Header(None)):
        d=report(authorization,unit_id,starts,ends); w=Workbook(); meta=w.active;meta.title='Metadata'
        meta.append(['Basis','Value'])
        for k in ('as_of','starts','ends','role'):meta.append([k,d[k]])
        meta.append(['current','Current snapshot; not historical']);meta.append(['period','Inclusive date range; IDR nominal'])
        for name,keys,data in [('Metrics',['unit_id','unit','group','metric','value','basis','measure'],d['rows']),('Daily finance',['unit_id','unit','day','metric','value','measure'],d['trend'])]:
            s=w.create_sheet(name);s.append(keys)
            for r in data:
                s.append([r[k] for k in keys])
                for cell in s[s.max_row]:
                    if isinstance(cell.value,str):cell.data_type='s'
            s.freeze_panes='A2';s.auto_filter.ref=s.dimensions
            for col in s.columns:s.column_dimensions[col[0].column_letter].width=min(56,max(14,max(len(str(x.value or '')) for x in col)+2))
        for s in w:
            for cell in s[1]:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='2563EB')
        buf=BytesIO();w.save(buf)
        return Response(buf.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="integrated-report.xlsx"','Cache-Control':'no-store'})
    @app.get(base+'/report.pdf')
    def pdf(unit_id:Optional[int]=None,starts:Optional[date]=None,ends:Optional[date]=None,authorization:Optional[str]=Header(None)):
        d=report(authorization,unit_id,starts,ends);buf=BytesIO();p=canvas.Canvas(buf,pagesize=A4);width,height=A4
        def header():
            p.setFillColorRGB(.12,.25,.55);p.setFont('Helvetica-Bold',16);p.drawString(36,height-40,'Baituljannah | Integrated Report')
            p.setFont('Helvetica',9);p.drawString(36,height-58,f"Period: {d['starts']} - {d['ends']} | Current snapshot: {d['as_of']}")
            p.drawString(36,height-72,'Current metrics are not historical. Monetary values in nominal IDR.');p.setFillColorRGB(0,0,0)
            return height-96
        y=header()
        for r in d['rows']:
            if y<65:p.showPage();y=header()
            p.setFont('Helvetica',9);p.drawString(36,y,f"Unit {r['unit_id']} | {r['group']} | {r['metric']}"[:87]);p.drawRightString(width-36,y,f"{r['value']:,} {r['measure']}")
            p.setFont('Helvetica-Oblique',8);p.drawString(36,y-12,r['basis']);y-=30
        p.save();return Response(buf.getvalue(),media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="integrated-report.pdf"','Cache-Control':'no-store'})
