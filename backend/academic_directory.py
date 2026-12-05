"""Scoped master directories and atomic CSV import/export (MST-005/006)."""
import csv
import io
import sqlite3
import base64
import zipfile
import time
from typing import Literal, Optional
from fastapi import Header, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field, ValidationError
from academic_master import TeacherCreate, Subject

Kind = Literal['teachers','subjects']
FIELDS = {'teachers':['unit_id','username','password','name','employee_no','qualification'], 'subjects':['unit_id','code','name','active']}
READ = ['admin','admin_unit','principal','tu','teacher']
WRITE = ['admin','admin_unit']

class ImportXLSX(BaseModel):
    content_base64:str=Field(min_length=1,max_length=700000)
    preview:bool=True

class ImportCSV(BaseModel):
    csv_text: str = Field(min_length=1,max_length=100000)
    preview: bool = True


def register(app,conn,require,audit,hash_pw):
    with conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS directory_import_requests(user_id INTEGER NOT NULL,at INTEGER NOT NULL)')
        c.execute('CREATE INDEX IF NOT EXISTS directory_import_rate_idx ON directory_import_requests(user_id,at)')
    def limit_import(u):
        now=int(time.time())
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');c.execute('DELETE FROM directory_import_requests WHERE at<?',(now-60,))
            if c.execute('SELECT COUNT(*) FROM directory_import_requests WHERE user_id=?',(u['id'],)).fetchone()[0]>=20:raise HTTPException(429,'Import limit; retry in one minute')
            c.execute('INSERT INTO directory_import_requests VALUES(?,?)',(u['id'],now))
    def query(c,u,kind,q,unit_id,active,page=None,size=None):
        if unit_id is not None and u['role']!='admin' and unit_id!=u['unit_id']:
            raise HTTPException(403,'Unit forbidden')
        if kind=='teachers':
            sql="SELECT u.id AS user_id,u.username,u.unit_id,u.active,p.name,p.employee_no,p.qualification FROM users u LEFT JOIN academic_teacher_profiles p ON p.user_id=u.id WHERE u.role='teacher'"
            prefix='u.'; cols=['u.username','p.name','p.employee_no','p.qualification']; order='u.id'
        else:
            sql='SELECT s.* FROM academic_subjects s WHERE 1=1';prefix='s.';cols=['s.code','s.name'];order='s.id'
        args=[]
        effective=unit_id if u['role']=='admin' else u['unit_id']
        if effective is not None:sql+=f' AND {prefix}unit_id=?';args.append(effective)
        if active is not None:sql+=f' AND {prefix}active=?';args.append(int(active))
        if q.strip():
            term='%'+q.strip().replace('!','!!').replace('%','!%').replace('_','!_')+'%'
            sql+=' AND ('+' OR '.join(f"{col} LIKE ? ESCAPE '!'" for col in cols)+')';args.extend([term]*len(cols))
        total=c.execute('SELECT COUNT(*) FROM ('+sql+')',args).fetchone()[0]
        sql+=' ORDER BY '+order
        if page is not None:sql+=' LIMIT ? OFFSET ?';args.extend([size,(page-1)*size])
        elif total>10000:raise HTTPException(422,'Export exceeds 10000 rows; narrow the filters')
        return total,[dict(r) for r in c.execute(sql,args)]

    @app.get('/api/v1/academic/directory/{kind}')
    def directory(kind:Kind,q:str=Query('',max_length=150),unit_id:Optional[int]=Query(None,gt=0),active:Optional[bool]=None,page:int=Query(1,ge=1,le=100000),size:int=Query(25,ge=1,le=100),authorization:Optional[str]=Header(None)):
        u=require(authorization,READ)
        with conn() as c:
            total,items=query(c,u,kind,q,unit_id,active,page,size)
        return {'items':items,'total':total,'page':page,'size':size,'pages':(total+size-1)//size}

    def csv_response(fields,rows,name):
        def safe(v):
            if isinstance(v,str) and (v.lstrip().startswith(('=','+','-','@')) or v.startswith(('\t','\r','\n'))):return "'"+v
            return v
        out=io.StringIO();writer=csv.DictWriter(out,fieldnames=fields,extrasaction='ignore');writer.writeheader()
        for row in rows:writer.writerow({k:safe(v) for k,v in row.items()})
        return Response('\ufeff'+out.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':f'attachment; filename="{name}.csv"','Cache-Control':'no-store'})

    @app.get('/api/v1/academic/directory/{kind}/template')
    def template(kind:Kind,authorization:Optional[str]=Header(None)):
        require(authorization,WRITE)
        return csv_response(FIELDS[kind],[],kind+'-template')

    @app.get('/api/v1/academic/directory/{kind}/export')
    def export(kind:Kind,q:str=Query('',max_length=150),unit_id:Optional[int]=Query(None,gt=0),active:Optional[bool]=None,authorization:Optional[str]=Header(None)):
        u=require(authorization,READ)
        with conn() as c:_,items=query(c,u,kind,q,unit_id,active)
        fields=['user_id','unit_id','username','name','employee_no','qualification','active'] if kind=='teachers' else ['id','unit_id','code','name','active']
        return csv_response(fields,items,kind+'-export')

    def xlsx_response(fields,rows,name):
        from openpyxl import Workbook
        wb=Workbook(write_only=True);ws=wb.create_sheet('Master');ws.append(fields)
        for row in rows:
            values=[]
            for field in fields:
                v=row.get(field)
                if isinstance(v,str) and (v.lstrip().startswith(('=','+','-','@')) or v.startswith(('\t','\r','\n'))):v="'"+v
                values.append(v)
            ws.append(values)
        out=io.BytesIO();wb.save(out)
        return Response(out.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':f'attachment; filename="{name}.xlsx"','Cache-Control':'no-store'})
    @app.get('/api/v1/academic/directory/{kind}/template.xlsx')
    def template_xlsx(kind:Kind,authorization:Optional[str]=Header(None)):
        require(authorization,WRITE);return xlsx_response(FIELDS[kind],[],kind+'-template')
    @app.get('/api/v1/academic/directory/{kind}/export.xlsx')
    def export_xlsx(kind:Kind,q:str=Query('',max_length=150),unit_id:Optional[int]=Query(None,gt=0),active:Optional[bool]=None,authorization:Optional[str]=Header(None)):
        u=require(authorization,READ)
        with conn() as c:_,items=query(c,u,kind,q,unit_id,active)
        fields=['user_id','unit_id','username','name','employee_no','qualification','active'] if kind=='teachers' else ['id','unit_id','code','name','active']
        return xlsx_response(fields,items,kind+'-export')
    @app.post('/api/v1/academic/directory/{kind}/import.xlsx')
    def import_xlsx(kind:Kind,data:ImportXLSX,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE);limit_import(u)
        try:
            raw=base64.b64decode(data.content_base64,validate=True)
            if len(raw)>500000:raise ValueError()
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if len(z.infolist())>100 or sum(x.file_size for x in z.infolist())>5000000:raise ValueError()
                if any('vbaProject' in x.filename or 'externalLinks/' in x.filename for x in z.infolist()):raise ValueError()
            from openpyxl import load_workbook
            wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=False,keep_links=False)
            try:
                if len(wb.worksheets)!=1:raise ValueError()
                ws=wb.worksheets[0]
                if ws.max_row is not None and ws.max_row>101:raise ValueError()
                if ws.max_column is not None and ws.max_column>len(FIELDS[kind]):raise ValueError()
                output=io.StringIO();writer=csv.writer(output)
                for n,row in enumerate(ws.iter_rows(),1):
                    if n>101 or len(row)!=len(FIELDS[kind]) or any(c.data_type=='f' for c in row):raise ValueError()
                    writer.writerow([c.value if c.value is not None else '' for c in row])
                csv_data=ImportCSV(csv_text=output.getvalue(),preview=data.preview)
            finally:wb.close()
        except Exception:raise HTTPException(422,'Invalid XLSX format, size, or formula')
        return import_csv_impl(kind,csv_data,authorization,rate_checked=True)
    @app.post('/api/v1/academic/directory/{kind}/import')
    def import_csv(kind:Kind,data:ImportCSV,authorization:Optional[str]=Header(None)):
        return import_csv_impl(kind,data,authorization)
    def import_csv_impl(kind,data,authorization,rate_checked=False):
        u=require(authorization,WRITE)
        if not rate_checked:limit_import(u)
        try:
            reader=csv.DictReader(io.StringIO(data.csv_text.lstrip('\ufeff'),newline=''),strict=True)
            if reader.fieldnames!=FIELDS[kind]:raise HTTPException(422,'CSV headers must match the template exactly')
            rows=list(reader)
        except csv.Error:raise HTTPException(422,'Invalid CSV format')
        if not 1<=len(rows)<=100:raise HTTPException(422,'Import must contain 1–100 records')
        errors=[];saved=0;preview_items=[]
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            for line,row in enumerate(rows,2):
                c.execute('SAVEPOINT import_row')
                try:
                    if None in row or any(v is None for v in row.values()):raise ValueError('Incorrect column count')
                    obj=(TeacherCreate if kind=='teachers' else Subject).model_validate(row)
                    if u['role']!='admin' and u['unit_id']!=obj.unit_id:raise ValueError('Unit forbidden')
                    if not c.execute('SELECT id FROM units WHERE id=?',(obj.unit_id,)).fetchone():raise ValueError('Unit not found')
                    if not obj.name.strip():raise ValueError('Name required')
                    if kind=='teachers':
                        if not obj.employee_no.strip():raise ValueError('Employee number required')
                        uid=c.execute("INSERT INTO users(username,password_hash,role,unit_id,must_rotate_password) VALUES(?,?,'teacher',?,1)",(obj.username,hash_pw(obj.password),obj.unit_id)).lastrowid
                        c.execute('INSERT INTO academic_teacher_profiles VALUES(?,?,?,?)',(uid,obj.name.strip(),obj.employee_no.strip(),obj.qualification.strip()))
                        audit(c,u,'import','teacher_profile',uid)
                    else:
                        if not obj.code.strip():raise ValueError('Code required')
                        sid=c.execute('INSERT INTO academic_subjects(unit_id,code,name,active) VALUES(?,?,?,?)',(obj.unit_id,obj.code.strip().upper(),obj.name.strip(),int(obj.active))).lastrowid
                        audit(c,u,'import','academic_subject',sid)
                    saved+=1
                    if data.preview:preview_items.append({"row":line,**obj.model_dump(exclude={"password"})})
                except ValidationError:
                    c.execute('ROLLBACK TO import_row');errors.append({'row':line,'message':'Invalid field value'})
                except sqlite3.IntegrityError:
                    c.execute('ROLLBACK TO import_row');errors.append({'row':line,'message':'Duplicate or invalid reference'})
                except ValueError as e:
                    c.execute('ROLLBACK TO import_row');errors.append({'row':line,'message':str(e)})
                finally:c.execute('RELEASE import_row')
            if errors or data.preview:c.rollback()
        return {'preview':data.preview,'valid':not errors,'rows':len(rows),'valid_rows':saved,'committed':0 if errors or data.preview else saved,'errors':errors,'preview_items':preview_items}
