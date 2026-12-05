"""Unit-scoped plain-text templates for authenticated inbox projections only."""
from string import Template
from typing import Optional, Literal
from fastapi import Header, HTTPException, Response
from pydantic import BaseModel, Field

KINDS={'due':{'period','due_date'},'payment':set()}
ROLES=['admin','admin_unit','tu']
class TemplateInput(BaseModel):
    title:str=Field(min_length=1,max_length=120)
    body:str=Field(min_length=1,max_length=500)

def validate(value,allowed):
    if not value.strip() or not Template(value).is_valid() or not set(Template(value).get_identifiers())<=allowed:
        raise HTTPException(422,'Invalid template or unsupported variable')

def render(c,unit,kind,title,body,values):
    r=c.execute('SELECT title,body FROM notification_templates WHERE unit_id=? AND kind=?',(unit,kind)).fetchone()
    if r:
        return Template(r['title']).substitute(values),Template(r['body']).substitute(values)
    return title,body

def register(app,conn,require,audit,now):
    with conn() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS notification_templates(unit_id INTEGER NOT NULL REFERENCES units(id),kind TEXT NOT NULL CHECK(kind IN ('due','payment')),title TEXT NOT NULL,body TEXT NOT NULL,updated_by INTEGER NOT NULL REFERENCES users(id),updated_at TEXT NOT NULL,PRIMARY KEY(unit_id,kind))''')
    base='/api/v1/notification-templates/{unit_id}'
    def scope(c,u,unit_id):
        if u['role']!='admin' and u['unit_id']!=unit_id:raise HTTPException(403,'Unit access denied')
        if not c.execute('SELECT 1 FROM units WHERE id=?',(unit_id,)).fetchone():raise HTTPException(404,'Unit not found')
    @app.get(base)
    def list_templates(unit_id:int,response:Response,authorization:Optional[str]=Header(None)):
        u=require(authorization,ROLES);response.headers['Cache-Control']='no-store'
        with conn() as c:
            scope(c,u,unit_id)
            return {'items':[dict(r) for r in c.execute('SELECT kind,title,body,updated_at FROM notification_templates WHERE unit_id=? ORDER BY kind',(unit_id,))], 'variables':{k:sorted(v) for k,v in KINDS.items()}}
    @app.put(base+'/{kind}')
    def save_template(unit_id:int,kind:Literal['due','payment'],data:TemplateInput,authorization:Optional[str]=Header(None)):
        u=require(authorization,ROLES)
        validate(data.title,KINDS[kind]);validate(data.body,KINDS[kind])
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');scope(c,u,unit_id)
            c.execute('INSERT INTO notification_templates VALUES(?,?,?,?,?,?) ON CONFLICT(unit_id,kind) DO UPDATE SET title=excluded.title,body=excluded.body,updated_by=excluded.updated_by,updated_at=excluded.updated_at',(unit_id,kind,data.title.strip(),data.body.strip(),u['id'],now()))
            audit(c,u,'notification_template_save','notification_template',f'{unit_id}:{kind}')
            return {'saved':True}
    @app.delete(base+'/{kind}')
    def delete_template(unit_id:int,kind:Literal['due','payment'],authorization:Optional[str]=Header(None)):
        u=require(authorization,ROLES)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');scope(c,u,unit_id)
            c.execute('DELETE FROM notification_templates WHERE unit_id=? AND kind=?',(unit_id,kind))
            audit(c,u,'notification_template_delete','notification_template',f'{unit_id}:{kind}')
            return {'deleted':True}
