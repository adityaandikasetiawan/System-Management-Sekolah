"""Scoped installment plans, invoice PDF, cash receipts report and in-app reminders."""
from datetime import date,timedelta
from academic_teaching import school_today
from typing import Optional
from io import BytesIO
from fastapi import Header, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel,Field

READ=['admin','admin_unit','tu','principal','parent','student']; STAFF=READ[:4]; WRITE=['admin','admin_unit','tu']
class Due(BaseModel):
    date:date
    amount:int=Field(gt=0,le=10**12,strict=True)
class Plan(BaseModel):
    items:list[Due]=Field(min_length=1,max_length=24)

def channel_summary(rows):
    result={k:dict(gross=0,refunds=0,reversals=0,net=0,count=0) for k in ('cash','bank_transfer','other')}
    for r in rows:
        category=r['method'] if r['method'] in ('cash','bank_transfer') else 'other'
        out=result[category];out['net']+=r['amount'];out['count']+=1
        if r['movement_type']=='payment':out['gross']+=r['amount']
        elif r['movement_type']=='refund':out['refunds']-=r['amount']
        elif r['movement_type']=='reversal':out['reversals']-=r['amount']
    return result

def register(app,conn,require,audit,now):
    with conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS finance_installments(invoice_id INTEGER NOT NULL REFERENCES invoices(id),sequence INTEGER NOT NULL,due_date TEXT NOT NULL,amount INTEGER NOT NULL CHECK(amount>0),PRIMARY KEY(invoice_id,sequence))')
    def scope(u,alias='i'):
        if u['role']=='admin':return '1=1',[]
        if u['role']=='student':return f'{alias}.student_id=?',[u['student_id']]
        if u['role']=='parent':return f'EXISTS(SELECT 1 FROM guardian_students g WHERE g.user_id=? AND g.student_id={alias}.student_id)',[u['id']]
        return f'{alias}.unit_id=?',[u['unit_id']]
    def invoice(c,u,iid):
        w,a=scope(u)
        i=c.execute(f'SELECT i.*,s.name student_name,(SELECT COALESCE(SUM(amount),0) FROM finance_movements WHERE invoice_id=i.id) paid FROM invoices i JOIN students s ON s.id=i.student_id WHERE i.id=? AND {w}',[iid,*a]).fetchone()
        if not i:raise HTTPException(404,'Invoice not found')
        return dict(i)
    @app.put('/api/v1/finance/invoices/{invoice_id}/installments')
    def set_plan(invoice_id:int,data:Plan,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');i=invoice(c,u,invoice_id)
            if i['paid'] or c.execute('SELECT 1 FROM payments WHERE invoice_id=?',(invoice_id,)).fetchone():raise HTTPException(409,'Cannot change plan after payment')
            if sum(x.amount for x in data.items)!=i['amount']-i['discount']:raise HTTPException(422,'Installment sum must equal net invoice')
            ds=[x.date for x in data.items]
            if ds!=sorted(set(ds)):raise HTTPException(422,'Dates must be strictly increasing')
            if ds[-1].isoformat()>i['due_date']:raise HTTPException(422,'Last installment must not exceed invoice due date')
            c.execute('DELETE FROM finance_installments WHERE invoice_id=?',(invoice_id,))
            c.executemany('INSERT INTO finance_installments VALUES(?,?,?,?)',[(invoice_id,n,x.date.isoformat(),x.amount) for n,x in enumerate(data.items,1)]);audit(c,u,'set_installments','invoice',invoice_id)
            return {'invoice_id':invoice_id,'count':len(data.items)}
    @app.get('/api/v1/finance/invoices/{invoice_id}/installments')
    def get_plan(invoice_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,READ)
        with conn() as c:
            i=invoice(c,u,invoice_id);remaining=i['paid'];items=[]
            for r in c.execute('SELECT * FROM finance_installments WHERE invoice_id=? ORDER BY sequence',(invoice_id,)):
                paid=min(remaining,r['amount']);remaining-=paid;items.append(dict(r)|{'paid':paid,'balance':r['amount']-paid})
            return {'invoice_id':invoice_id,'items':items,'unallocated_paid':remaining}
    @app.get('/api/v1/finance/invoices/{invoice_id}/pdf')
    def invoice_pdf(invoice_id:int,authorization:Optional[str]=Header(None)):
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet
        from xml.sax.saxutils import escape
        u=require(authorization,READ)
        with conn() as c:i=invoice(c,u,invoice_id)
        b=BytesIO();styles=getSampleStyleSheet();story=[Paragraph('BAITULJANNAH | TAGIHAN',styles['Title']),Spacer(1,12)]
        for label,v in [('Nomor tagihan',i['id']),('Siswa',i['student_name']),('Jenis biaya',i['fee_type']),('Periode',i['period']),('Jatuh tempo',i['due_date']),('Tagihan (IDR)',i['amount']),('Potongan (IDR)',i['discount']),('Dibayar (IDR)',i['paid']),('Sisa (IDR)',i['amount']-i['discount']-i['paid'])]:story.append(Paragraph(escape(label+': '+str(v)),styles['Normal']))
        SimpleDocTemplate(b).build(story)
        return Response(b.getvalue(),media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="invoice-{invoice_id}.pdf"','Cache-Control':'no-store'})
    def cash_rows(c,u,starts,ends,limit=10001):
        if starts>ends or (ends-starts).days>366:raise HTTPException(422,'Report date range must be at most 366 days')
        w,a=scope(u)
        return [dict(r) for r in c.execute(f'''SELECT p.id,p.receipt_no,p.amount,p.method,p.created_at,p.movement_type,p.payment_id,i.id invoice_id,i.unit_id,i.student_id FROM finance_movements p JOIN invoices i ON i.id=p.invoice_id WHERE p.unit_id=i.unit_id AND {w} AND date(p.created_at,'+7 hours') BETWEEN ? AND ? ORDER BY p.created_at,p.id LIMIT ?''',[*a,starts.isoformat(),ends.isoformat(),limit])]
    @app.get('/api/v1/finance/cash-report')
    def report(starts:date,ends:date,authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF)
        with conn() as c:rows=cash_rows(c,u,starts,ends)
        if len(rows)>10000:raise HTTPException(422,'Too many transactions; choose a shorter date range')
        totals={}
        for r in rows:totals[r['method']]=totals.get(r['method'],0)+r['amount']
        return {'items':rows,'total':sum(totals.values()),'gross_receipts':sum(r['amount'] for r in rows if r['movement_type']=='payment'),'refunds':-sum(r['amount'] for r in rows if r['movement_type']=='refund'),'reversals':-sum(r['amount'] for r in rows if r['movement_type']=='reversal'),'by_method':totals,'by_channel':channel_summary(rows),'count':len(rows)}
    @app.get('/api/v1/finance/cash-report.xlsx')
    def xlsx(starts:date,ends:date,authorization:Optional[str]=Header(None)):
        from openpyxl import Workbook
        from openpyxl.styles import Font,PatternFill
        u=require(authorization,STAFF)
        with conn() as c:rows=cash_rows(c,u,starts,ends)
        if len(rows)>10000:raise HTTPException(422,'Too many transactions; choose a shorter date range')
        wb=Workbook();ws=wb.active;ws.title='Penerimaan';keys=['id','receipt_no','amount','method','created_at','movement_type','payment_id','invoice_id','unit_id','student_id'];ws.append(keys)
        for cell in ws[1]:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='2563EB')
        for r in rows:
            ws.append([r[k] for k in keys]);
            for cell in ws[ws.max_row]:
                if isinstance(cell.value,str):cell.data_type='s'
            ws.cell(ws.max_row,3).number_format='#,##0'
        ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
        for col,width in zip('ABCDEFGHIJ',[12,35,18,20,30,18,14,14,12,14]):ws.column_dimensions[col].width=width
        summary=wb.create_sheet('Ringkasan Metode');summary.append(['Metode','Bruto','Refund','Reversal','Bersih','Jumlah mutasi'])
        for k,v in channel_summary(rows).items():summary.append([k,v['gross'],v['refunds'],v['reversals'],v['net'],v['count']])
        for cell in summary[1]:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='2563EB')
        for col in 'ABCDEF':summary.column_dimensions[col].width=21
        summary.freeze_panes='A2'
        b=BytesIO();wb.save(b);return Response(b.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="cash-report.xlsx"','Cache-Control':'no-store'})
    @app.get('/api/v1/finance/arrears')
    def arrears(authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF);w,a=scope(u)
        with conn() as c:
            rows=c.execute(f'''SELECT i.unit_id,COALESCE(k.name,'legacy_unknown') class_name,COALESCE(y.name,'legacy_unknown') school_year,SUM(i.amount-i.discount-COALESCE(p.paid,0)) outstanding,COUNT(*) invoice_count FROM invoices i LEFT JOIN (SELECT invoice_id,SUM(amount) paid FROM finance_movements GROUP BY invoice_id) p ON p.invoice_id=i.id LEFT JOIN finance_invoice_context f ON f.invoice_id=i.id LEFT JOIN academic_classes k ON k.id=f.class_id LEFT JOIN academic_years y ON y.id=f.year_id WHERE {w} AND i.due_date<? AND i.amount-i.discount-COALESCE(p.paid,0)>0 GROUP BY i.unit_id,k.id,y.id ORDER BY i.unit_id,k.name''',[*a,school_today().isoformat()]).fetchall()
            return [dict(r) for r in rows]
    @app.get('/api/v1/finance/reminders')
    def reminders(authorization:Optional[str]=Header(None)):
        u=require(authorization,READ);w,a=scope(u);today=school_today();cutoff=(today+timedelta(days=7)).isoformat()
        with conn() as c:
            rows=c.execute(f'''SELECT i.id,i.student_id,i.fee_type,i.due_date,i.amount-i.discount-COALESCE(SUM(p.amount),0) balance FROM invoices i LEFT JOIN finance_movements p ON p.invoice_id=i.id WHERE {w} AND i.due_date<=? GROUP BY i.id HAVING balance>0 ORDER BY i.due_date LIMIT 200''',[*a,cutoff]).fetchall()
            return [dict(r)|{'kind':'overdue' if r['due_date']<today.isoformat() else 'due_soon'} for r in rows]

    @app.get('/api/v1/finance/cash-report.pdf')
    def cash_pdf(starts:date,ends:date,authorization:Optional[str]=Header(None)):
        from finance_gateway import make_pdf
        r=report(starts,ends,authorization)
        return make_pdf('Ringkasan Penerimaan', [('Periode',f'{starts} - {ends}'),('Penerimaan bruto (IDR)',r['gross_receipts']),('Refund (IDR)',r['refunds']),('Reversal (IDR)',r['reversals']),('Penerimaan bersih (IDR)',r['total']),('Jumlah mutasi',r['count'])]+[(k,v) for k,v in r['by_method'].items()],'cash-report')
