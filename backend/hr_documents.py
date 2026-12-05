"""Private HR documents and contract metadata, development only."""
from datetime import date,datetime
from zoneinfo import ZoneInfo
from typing import Optional,Literal
from fastapi import Header,HTTPException,Response
from pydantic import BaseModel,Field
import base64,binascii
class Contract(BaseModel):
    reference:str=Field(min_length=1,max_length=100)
    starts:date
    ends:date
class Document(BaseModel):
    kind:Literal['contract','identity','certificate','other']
    title:str=Field(min_length=1,max_length=150)
    pdf_base64:str=Field(min_length=1,max_length=2796204)

def register(app,conn,require,audit,now):
    p='/api/v1/hr-documents'; admins=['admin','admin_unit']
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS hr_contracts(id INTEGER PRIMARY KEY,employee_id INTEGER NOT NULL REFERENCES hr_directory_employees(id),unit_id INTEGER NOT NULL REFERENCES units(id),reference TEXT NOT NULL,starts TEXT NOT NULL,ends TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL,UNIQUE(employee_id,reference));
        CREATE TABLE IF NOT EXISTS hr_private_documents(id INTEGER PRIMARY KEY,employee_id INTEGER NOT NULL REFERENCES hr_directory_employees(id),unit_id INTEGER NOT NULL REFERENCES units(id),kind TEXT NOT NULL,title TEXT NOT NULL,pdf BLOB NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);''')
    def employee(c,u,eid):
        e=c.execute('SELECT * FROM hr_directory_employees WHERE id=?',(eid,)).fetchone()
        if not e:raise HTTPException(404,'Employee not found')
        if u['role']!='admin' and e['unit_id']!=u['unit_id']:raise HTTPException(403,'Unit scope')
        return e
    def scoped(u,e):return (e['id'],) if u['role']=='admin' else (e['id'],u['unit_id'])
    def clause(u):return 'employee_id=?'+('' if u['role']=='admin' else ' AND unit_id=?')
    @app.get(p+'/employees/{eid}/contracts')
    def contracts(eid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);today=datetime.now(ZoneInfo('Asia/Jakarta')).date()
        with conn() as c:
            e=employee(c,u,eid);return [{**dict(r),'days_until_end':(date.fromisoformat(r['ends'])-today).days} for r in c.execute('SELECT * FROM hr_contracts WHERE '+clause(u)+' ORDER BY starts DESC,id DESC LIMIT 200',scoped(u,e))]
    @app.post(p+'/employees/{eid}/contracts',status_code=201)
    def add_contract(eid:int,d:Contract,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        if d.ends<d.starts or not d.reference.strip():raise HTTPException(422,'Invalid contract')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');e=employee(c,u,eid)
            if not e['active'] or str(d.starts)<e['joined_on']:raise HTTPException(422,'Invalid employment period')
            if c.execute('SELECT 1 FROM hr_contracts WHERE employee_id=? AND (reference=? OR (starts<=? AND ends>=?))',(eid,d.reference.strip(),str(d.ends),str(d.starts))).fetchone():raise HTTPException(409,'Duplicate or overlapping contract')
            rid=c.execute('INSERT INTO hr_contracts(employee_id,unit_id,reference,starts,ends,actor_id,created_at) VALUES(?,?,?,?,?,?,?)',(eid,e['unit_id'],d.reference.strip(),str(d.starts),str(d.ends),u['id'],now())).lastrowid;audit(c,u,'create','hr_contract',rid);return {'id':rid}
    @app.get(p+'/employees/{eid}/documents')
    def documents(eid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        with conn() as c:
            e=employee(c,u,eid);return [dict(r) for r in c.execute('SELECT id,employee_id,unit_id,kind,title,created_at,length(pdf) size FROM hr_private_documents WHERE '+clause(u)+' ORDER BY id DESC LIMIT 100',scoped(u,e))]
    @app.post(p+'/employees/{eid}/documents',status_code=201)
    def upload(eid:int,d:Document,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        try:raw=base64.b64decode(d.pdf_base64,validate=True)
        except (ValueError,binascii.Error):raise HTTPException(422,'Invalid PDF encoding')
        if not raw.startswith(b'%PDF-') or not raw.rstrip().endswith(b'%%EOF') or len(raw)>2097152 or not d.title.strip():raise HTTPException(422,'Invalid PDF or title')
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');e=employee(c,u,eid)
            if c.execute('SELECT COUNT(*) FROM hr_private_documents WHERE employee_id=?',(eid,)).fetchone()[0]>=100:raise HTTPException(409,'Document quota reached')
            rid=c.execute('INSERT INTO hr_private_documents(employee_id,unit_id,kind,title,pdf,actor_id,created_at) VALUES(?,?,?,?,?,?,?)',(eid,e['unit_id'],d.kind,d.title.strip(),raw,u['id'],now())).lastrowid;audit(c,u,'create','hr_document',rid);return {'id':rid}
    @app.get(p+'/employees/{eid}/documents/{did}/pdf')
    def download(eid:int,did:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        with conn() as c:
            e=employee(c,u,eid);r=c.execute('SELECT * FROM hr_private_documents WHERE '+clause(u)+' AND id=?',(*scoped(u,e),did)).fetchone()
            if not r:raise HTTPException(404,'Document not found')
            audit(c,u,'download','hr_document',did);return Response(r['pdf'],media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="hr-document-{did}.pdf"','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
