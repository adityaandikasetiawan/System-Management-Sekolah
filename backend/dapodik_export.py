"""Operator staging export, not an official Dapodik import format."""
import json, math
from io import BytesIO
from typing import Optional
from fastapi import Header, HTTPException, Query
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


def add_row(sheet, values):
    row = getattr(sheet, "_staging_row", 0) + 1
    sheet._staging_row = row
    # Treat user-controlled text as text, including Excel formula prefixes.
    for column, value in enumerate(values, 1):
        cell = sheet.cell(row, column, value)
        if isinstance(cell.value, str):
            cell.data_type = 's'


def register(app, conn, require, audit):
    @app.get('/api/v1/integrations/dapodik/staging.xlsx')
    def dapodik_staging(unit_id: int = Query(gt=0), school_year: str = Query(min_length=3,max_length=30), semester: int = Query(ge=1,le=2), authorization: Optional[str] = Header(None)):
        u = require(authorization, ['admin','admin_unit','tu'])
        if u['role'] != 'admin' and u['unit_id'] != unit_id:
            raise HTTPException(403, 'Unit forbidden')
        wb = Workbook(); info = wb.active; info.title = 'Panduan'
        students = wb.create_sheet('Siswa'); grades = wb.create_sheet('Nilai Rapor'); issues = wb.create_sheet('Validasi')
        add_row(info, ['BAITULJANNAH — STAGING ONLY', 'Bukan format impor resmi Dapodik/e-Rapor'])
        for pair in [('Unit',unit_id),('Tahun ajaran',school_year),('Semester',semester),('Cakupan','Siswa aktif saat ekspor; rapor terpublikasi revisi terbaru dalam unit/periode.'),('Identitas','NIS lokal bukan NISN. NISN/NPSN dan kode referensi resmi belum tersedia.'),('Tindak lanjut','Operator wajib mencocokkan identitas dan template e-Rapor resmi sebelum transfer.')]: add_row(info,list(pair))
        add_row(students,['ID lokal','NIS lokal','Nama','Kelas saat ini','NISN (belum dipetakan)'])
        add_row(grades,['ID lokal','NIS snapshot','Nama snapshot','Kelas snapshot','Mapel snapshot','Nilai','Revisi'])
        add_row(issues,['ID lokal','Temuan'])
        with conn() as c:
            c.execute('BEGIN')
            if not c.execute('SELECT 1 FROM units WHERE id=?',(unit_id,)).fetchone(): raise HTTPException(404,'Unit not found')
            rows=c.execute("SELECT id,nis,name,class_name FROM students WHERE unit_id=? AND status='active' ORDER BY id LIMIT 10001",(unit_id,)).fetchall()
            if len(rows)>10000: raise HTTPException(422,'Export exceeds 10000 students')
            count=0
            for s in rows:
                add_row(students,[s['id'],s['nis'],s['name'],s['class_name'],None]);add_row(issues,[s['id'],'NISN belum dipetakan'])
                r=c.execute("SELECT revision,snapshot FROM semester_reports WHERE student_id=? AND unit_id=? AND school_year=? AND semester=? AND status='published' ORDER BY revision DESC LIMIT 1",(s['id'],unit_id,school_year,semester)).fetchone()
                if not r:
                    add_row(issues,[s['id'],'Rapor terpublikasi tidak ditemukan']);continue
                try:
                    snap=json.loads(r['snapshot']); fields=[snap[k] for k in ('nis','name','class_name')]; subjects=snap['subjects']
                    if not all(isinstance(x,str) and x.strip() for x in fields) or not isinstance(subjects,list) or not subjects: raise ValueError()
                    seen=set(); validated=[]
                    for item in subjects:
                        name=item['subject'];score=item['score']
                        if not isinstance(name,str) or not name.strip() or name.strip().casefold() in seen or isinstance(score,bool) or not isinstance(score,(int,float)) or not math.isfinite(score) or not 0<=score<=100: raise ValueError()
                        seen.add(name.strip().casefold());validated.append((name,score))
                except (ValueError,KeyError,TypeError,OverflowError):
                    add_row(issues,[s['id'],'Snapshot rapor tidak valid; tidak diekspor']);continue
                count+=len(validated)
                if count>100000: raise HTTPException(422,'Export exceeds 100000 grades')
                for name,score in validated: add_row(grades,[s['id'],*fields,name,score,r['revision']])
            for sh in wb:
                sh.freeze_panes='A2'
                for cell in sh[1]: cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='2563EB')
                for col in sh.columns:
                    sh.column_dimensions[col[0].column_letter].width=min(65,max(14,max(len(str(x.value or '')) for x in col)+2))
            b=BytesIO();wb.save(b)
            audit(c,u,'export_dapodik_staging','unit',unit_id)
        return Response(b.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="dapodik-staging.xlsx"','Cache-Control':'no-store'})
