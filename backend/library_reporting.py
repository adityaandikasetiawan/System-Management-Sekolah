"""Scoped circulation reports; assessed fines are not cash receipts."""
from datetime import date
from io import BytesIO
from typing import Optional, Literal
from fastapi import Header, HTTPException, Query
from fastapi.responses import Response
from library_catalog import WRITE
from library_circulation import today
from openpyxl import Workbook

BASE='/api/v1/library-circulation/'

def register(app,conn,require):
    def report(uid, starts, ends, status, authorization):
        u=require(authorization,WRITE+['principal'])
        if u['role']!='admin' and u['unit_id']!=uid:raise HTTPException(403,'Unit forbidden')
        if ends<starts or (ends-starts).days>366:raise HTTPException(422,'Invalid report period (maximum 366 days)')
        day=today().isoformat()
        filters={'all':'1=1','open':'l.returned_on IS NULL','overdue':'l.returned_on IS NULL AND l.due_on<?','returned':'l.returned_on IS NOT NULL','damaged':"l.return_condition='damaged'",'lost':"l.return_condition='lost'",'fine':'l.fine>0'}
        args=[uid,starts.isoformat(),ends.isoformat()]+([day] if status=='overdue' else [])
        with conn() as c:
            if not c.execute('SELECT 1 FROM units WHERE id=?',(uid,)).fetchone():raise HTTPException(404,'Unit missing')
            rows=[dict(r) for r in c.execute('''SELECT l.id,l.student_id,s.name AS student_name,b.title,x.code AS copy_code,l.borrowed_on,l.due_on,l.returned_on,l.return_condition,l.fine FROM library_circulation_loans l JOIN students s ON s.id=l.student_id JOIN library_catalog_copies x ON x.id=l.copy_id JOIN library_catalog_books b ON b.id=x.book_id WHERE l.unit_id=? AND l.borrowed_on BETWEEN ? AND ? AND '''+filters[status]+' ORDER BY l.id DESC LIMIT 10001',args)]
        if len(rows)>10000:raise HTTPException(422,'Too many rows; narrow period')
        for r in rows:
            r['late_days']=max(0,(date.fromisoformat(r['returned_on'] or day)-date.fromisoformat(r['due_on'])).days)
        return {'unit_id':uid,'starts':str(starts),'ends':str(ends),'as_of':day,'status':status,'summary':{'loans':len(rows),'open':sum(r['returned_on'] is None for r in rows),'overdue':sum(r['returned_on'] is None and r['late_days']>0 for r in rows),'returned':sum(r['returned_on'] is not None for r in rows),'damaged':sum(r['return_condition']=='damaged' for r in rows),'lost':sum(r['return_condition']=='lost' for r in rows),'assessed_fines':sum(r['fine'] for r in rows)},'items':rows}
    Status=Literal['all','open','overdue','returned','damaged','lost','fine']
    @app.get(BASE+'units/{uid}/report')
    def get_report(uid:int,starts:date,ends:date,status:Status='all',authorization:Optional[str]=Header(None)):
        return report(uid,starts,ends,status,authorization)
    @app.get(BASE+'units/{uid}/report.xlsx')
    def export_report(uid:int,starts:date,ends:date,status:Status='all',authorization:Optional[str]=Header(None)):
        data=report(uid,starts,ends,status,authorization); wb=Workbook(); ws=wb.active;ws.title='Circulation'; columns=['id','student_id','student_name','title','copy_code','borrowed_on','due_on','returned_on','return_condition','late_days','fine'];ws.append(columns)
        for r in data['items']:
            ws.append([r[k] for k in columns])
            for cell in ws[ws.max_row]:
                if isinstance(cell.value,str):cell.data_type='s'
        ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
        summary=wb.create_sheet('Summary');summary.append(['Metric','Value']);summary.append(['Unit',uid]);summary.append(['Borrowed from',str(starts)]);summary.append(['Borrowed until',str(ends)]);summary.append(['As of',data['as_of']]);summary.append(['Filter',status])
        for k,v in data['summary'].items():summary.append([k,v])
        summary.append(['Note','Assessed fines are not cash receipts.']);buf=BytesIO();wb.save(buf)
        return Response(buf.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="library-report.xlsx"','Cache-Control':'no-store'})
