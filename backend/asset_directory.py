"""Unit-scoped asset register. No automatic accounting postings."""
import sqlite3,json
from datetime import date
from typing import Literal,Optional
from fastapi import Header,HTTPException,Query
from pydantic import BaseModel,Field

class Category(BaseModel):
    unit_id:int=Field(gt=0)
    name:str=Field(min_length=1,max_length=120)
    active:bool=True
class Asset(BaseModel):
    unit_id:int=Field(gt=0)
    category_id:int=Field(gt=0)
    code:str=Field(min_length=1,max_length=60)
    name:str=Field(min_length=1,max_length=150)
    specification:str=Field(default='',max_length=2000)
    serial_no:str=Field(default='',max_length=100)
    acquired_on:date
    acquisition_cost:int=Field(ge=0,le=10**14)
    condition:Literal['good','damaged','lost']='good'
    ownership:Literal['owned','leased','borrowed']='owned'
    room_id:Optional[int]=Field(default=None,gt=0)
    custodian_id:Optional[int]=Field(default=None,gt=0)
    active:bool=True
    reason:str=Field(default='',max_length=500)

def register(app,conn,require,audit,now):
    p='/api/v1/asset-directory'; admins=['admin','admin_unit']; readers=admins+['principal','tu']
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS asset_categories(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),name TEXT NOT NULL COLLATE NOCASE,active INTEGER NOT NULL CHECK(active IN(0,1)),UNIQUE(unit_id,name));
        CREATE TABLE IF NOT EXISTS asset_register(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),category_id INTEGER NOT NULL REFERENCES asset_categories(id),code TEXT NOT NULL UNIQUE COLLATE NOCASE,name TEXT NOT NULL,specification TEXT NOT NULL,serial_no TEXT NOT NULL,acquired_on TEXT NOT NULL,acquisition_cost INTEGER NOT NULL CHECK(acquisition_cost>=0),condition TEXT NOT NULL CHECK(condition IN('good','damaged','lost')),ownership TEXT NOT NULL CHECK(ownership IN('owned','leased','borrowed')),room_id INTEGER REFERENCES academic_rooms(id),custodian_id INTEGER REFERENCES hr_directory_employees(id),active INTEGER NOT NULL CHECK(active IN(0,1)));
        CREATE TABLE IF NOT EXISTS asset_register_history(id INTEGER PRIMARY KEY,asset_id INTEGER NOT NULL REFERENCES asset_register(id),unit_id INTEGER NOT NULL REFERENCES units(id),snapshot TEXT NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS asset_register_unit ON asset_register(unit_id,active,category_id);
        CREATE TRIGGER IF NOT EXISTS asset_room_guard BEFORE UPDATE OF unit_id,active ON academic_rooms WHEN (NEW.unit_id<>OLD.unit_id OR NEW.active=0) AND EXISTS(SELECT 1 FROM asset_register WHERE room_id=OLD.id AND active=1) BEGIN SELECT RAISE(ABORT,'Active assets assigned to room'); END;
        CREATE TRIGGER IF NOT EXISTS asset_custodian_guard BEFORE UPDATE OF unit_id,active ON hr_directory_employees WHEN (NEW.unit_id<>OLD.unit_id OR NEW.active=0) AND EXISTS(SELECT 1 FROM asset_register WHERE custodian_id=OLD.id AND active=1) BEGIN SELECT RAISE(ABORT,'Active assets assigned to employee'); END;''')
    def scope(u,uid):
        if u['role']!='admin' and u['unit_id']!=uid:raise HTTPException(403,'Unit scope')
    def unit(c,uid):
        if not c.execute('SELECT 1 FROM units WHERE id=?',(uid,)).fetchone():raise HTTPException(422,'Unknown unit')
    def clean(v):
        if not v.strip():raise HTTPException(422,'Name or code required')
        return v.strip()
    def asset(c,u,aid):
        r=c.execute('SELECT * FROM asset_register WHERE id=?',(aid,)).fetchone()
        if not r:raise HTTPException(404,'Asset not found')
        scope(u,r['unit_id']);return r
    def validate(c,u,d):
        scope(u,d.unit_id);unit(c,d.unit_id);clean(d.code);clean(d.name)
        if not c.execute('SELECT 1 FROM asset_categories WHERE id=? AND unit_id=? AND active=1',(d.category_id,d.unit_id)).fetchone():raise HTTPException(422,'Invalid category')
        for table,k in [('academic_rooms',d.room_id),('hr_directory_employees',d.custodian_id)]:
            if k is not None and not c.execute('SELECT 1 FROM '+table+' WHERE id=? AND unit_id=? AND active=1',(k,d.unit_id)).fetchone():raise HTTPException(422,'Invalid room or custodian')
    def values(d):return (d.unit_id,d.category_id,clean(d.code),clean(d.name),d.specification.strip(),d.serial_no.strip(),str(d.acquired_on),d.acquisition_cost,d.condition,d.ownership,d.room_id,d.custodian_id,int(d.active))
    def history(c,u,aid,reason):
        r=c.execute('SELECT * FROM asset_register WHERE id=?',(aid,)).fetchone();c.execute('INSERT INTO asset_register_history(asset_id,unit_id,snapshot,reason,actor_id,created_at) VALUES(?,?,?,?,?,?)',(aid,r['unit_id'],json.dumps(dict(r)),reason,u['id'],now()))
    @app.get(p+'/references')
    def references(unit_id:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,readers);scope(u,unit_id)
        with conn() as c:
            unit(c,unit_id);return {'categories':[dict(r) for r in c.execute('SELECT * FROM asset_categories WHERE unit_id=? ORDER BY name',(unit_id,))],'rooms':[dict(r) for r in c.execute('SELECT id,name FROM academic_rooms WHERE unit_id=? AND active=1 ORDER BY name',(unit_id,))],'custodians':[dict(r) for r in c.execute('SELECT id,employee_no,name FROM hr_directory_employees WHERE unit_id=? AND active=1 ORDER BY name',(unit_id,))]}
    @app.post(p+'/categories',status_code=201)
    def create_category(d:Category,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);scope(u,d.unit_id)
        try:
            with conn() as c:
                unit(c,d.unit_id);i=c.execute('INSERT INTO asset_categories(unit_id,name,active) VALUES(?,?,?)',(d.unit_id,clean(d.name),int(d.active))).lastrowid;audit(c,u,'create','asset_category',i);return {'id':i}
        except sqlite3.IntegrityError:raise HTTPException(409,'Duplicate category')
    @app.put(p+'/categories/{cid}')
    def update_category(cid:int,d:Category,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);scope(u,d.unit_id)
        try:
            with conn() as c:
                c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM asset_categories WHERE id=?',(cid,)).fetchone()
                if not r:raise HTTPException(404,'Category not found')
                scope(u,r['unit_id'])
                if r['unit_id']!=d.unit_id:raise HTTPException(422,'Category unit immutable')
                if not d.active and c.execute('SELECT 1 FROM asset_register WHERE category_id=? AND active=1',(cid,)).fetchone():raise HTTPException(409,'Category contains active assets')
                c.execute('UPDATE asset_categories SET name=?,active=? WHERE id=?',(clean(d.name),int(d.active),cid));audit(c,u,'update','asset_category',cid);return {'id':cid}
        except sqlite3.IntegrityError:raise HTTPException(409,'Duplicate category')
    @app.get(p+'/assets')
    def assets(unit_id:int,q:str=Query('',max_length=100),category_id:Optional[int]=None,active:Optional[bool]=True,offset:int=Query(0,ge=0),limit:int=Query(25,ge=1,le=100),authorization:Optional[str]=Header(None)):
        u=require(authorization,readers);scope(u,unit_id)
        sql='SELECT a.*,c.name category,r.name room,e.name custodian FROM asset_register a JOIN asset_categories c ON c.id=a.category_id LEFT JOIN academic_rooms r ON r.id=a.room_id LEFT JOIN hr_directory_employees e ON e.id=a.custodian_id WHERE a.unit_id=? AND (a.name LIKE ? OR a.code LIKE ? OR a.serial_no LIKE ?)';args=[unit_id]+['%'+q+'%']*3
        if category_id is not None:sql+=' AND a.category_id=?';args.append(category_id)
        if active is not None:sql+=' AND a.active=?';args.append(int(active))
        with conn() as c:return [dict(r) for r in c.execute(sql+' ORDER BY a.id LIMIT ? OFFSET ?',args+[limit,offset])]
    @app.post(p+'/assets',status_code=201)
    def create_asset(d:Asset,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        try:
            with conn() as c:
                c.execute('BEGIN IMMEDIATE');validate(c,u,d);i=c.execute('INSERT INTO asset_register(unit_id,category_id,code,name,specification,serial_no,acquired_on,acquisition_cost,condition,ownership,room_id,custodian_id,active) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',values(d)).lastrowid;history(c,u,i,'Created');audit(c,u,'create','asset',i);return {'id':i}
        except sqlite3.IntegrityError:raise HTTPException(409,'Duplicate inventory code or invalid reference')
    @app.put(p+'/assets/{aid}')
    def update_asset(aid:int,d:Asset,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins);reason=clean(d.reason)
        try:
            with conn() as c:
                c.execute('BEGIN IMMEDIATE');r=asset(c,u,aid);validate(c,u,d)
                if r['code'].casefold()!=clean(d.code).casefold():raise HTTPException(422,'Inventory code immutable')
                if r['unit_id']!=d.unit_id:raise HTTPException(409,'Cross-unit transfer requires dedicated workflow')
                c.execute('UPDATE asset_register SET unit_id=?,category_id=?,code=?,name=?,specification=?,serial_no=?,acquired_on=?,acquisition_cost=?,condition=?,ownership=?,room_id=?,custodian_id=?,active=? WHERE id=?',values(d)+(aid,));history(c,u,aid,reason);audit(c,u,'update','asset',aid);return {'id':aid}
        except sqlite3.IntegrityError:raise HTTPException(409,'Asset conflict')
    @app.get(p+'/assets/{aid}/history')
    def asset_history(aid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,admins)
        with conn() as c:
            asset(c,u,aid);return [dict(r) for r in c.execute('SELECT * FROM asset_register_history WHERE asset_id=? ORDER BY id',(aid,))]
