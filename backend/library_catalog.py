"""Unit-scoped library catalogue and physical inventory."""
import sqlite3
from typing import Optional, Literal
from fastapi import Header, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict
BASE='/api/v1/library-catalog/'
WRITE=['admin','admin_unit','librarian']; READ=WRITE+['student','teacher','parent']
class Category(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    unit_id:int=Field(gt=0)
    name:str=Field(min_length=1,max_length=100)
class Book(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    unit_id:int=Field(gt=0)
    category_id:int=Field(gt=0)
    code:str=Field(min_length=1,max_length=50)
    title:str=Field(min_length=1,max_length=200)
    author:str=Field(min_length=1,max_length=200)
    publisher:str=Field(default='',max_length=200)
    isbn:str=Field(default='',max_length=25)
    published_year:int=Field(ge=1,le=2100)
    description:str=Field(default='',max_length=5000)
    active:bool=True
class Copy(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    code:str=Field(min_length=1,max_length=80)
    shelf:str=Field(min_length=1,max_length=100)
    condition:Literal['good','damaged','lost']='good'
    active:bool=True

def register(app,conn,require,audit):
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS library_catalog_categories(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),name TEXT NOT NULL COLLATE NOCASE,UNIQUE(unit_id,name));
        CREATE TABLE IF NOT EXISTS library_catalog_books(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),category_id INTEGER NOT NULL REFERENCES library_catalog_categories(id),code TEXT NOT NULL COLLATE NOCASE,title TEXT NOT NULL,author TEXT NOT NULL,publisher TEXT NOT NULL,isbn TEXT NOT NULL,published_year INTEGER NOT NULL,description TEXT NOT NULL,active INTEGER NOT NULL CHECK(active IN (0,1)),UNIQUE(unit_id,code));
        CREATE TABLE IF NOT EXISTS library_catalog_copies(id INTEGER PRIMARY KEY,book_id INTEGER NOT NULL REFERENCES library_catalog_books(id),unit_id INTEGER NOT NULL REFERENCES units(id),code TEXT NOT NULL COLLATE NOCASE,shelf TEXT NOT NULL,condition TEXT NOT NULL CHECK(condition IN ('good','damaged','lost')),active INTEGER NOT NULL CHECK(active IN (0,1)),UNIQUE(unit_id,code));''')
    def fail(n,s):raise HTTPException(n,s)
    def scope(c,u,uid):
        if u['role']!='admin' and u['unit_id']!=uid:fail(403,'Unit forbidden')
        if not c.execute('SELECT 1 FROM units WHERE id=?',(uid,)).fetchone():fail(404,'Unit missing')
    def row(c,u,table,id):
        r=c.execute(f'SELECT * FROM {table} WHERE id=?',(id,)).fetchone()
        if not r:fail(404,'Record missing')
        scope(c,u,r['unit_id']);return r
    def save(c,sql,args):
        try:return c.execute(sql,args)
        except sqlite3.IntegrityError:fail(409,'Duplicate or invalid record')
    @app.get(BASE+'categories')
    def categories(authorization:Optional[str]=Header(None)):
        u=require(authorization,READ)
        with conn() as c:return [dict(r) for r in c.execute('SELECT * FROM library_catalog_categories ORDER BY name') if u['role']=='admin' or r['unit_id']==u['unit_id']]
    @app.post(BASE+'categories',status_code=201)
    def create_category(d:Category,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            scope(c,u,d.unit_id);i=save(c,'INSERT INTO library_catalog_categories(unit_id,name) VALUES(?,?)',(d.unit_id,d.name)).lastrowid;audit(c,u,'create','library_category',i);return {'id':i}
    @app.put(BASE+'categories/{cid}')
    def edit_category(cid:int,d:Category,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            r=row(c,u,'library_catalog_categories',cid)
            if r['unit_id']!=d.unit_id:fail(422,'Unit immutable')
            save(c,'UPDATE library_catalog_categories SET name=? WHERE id=?',(d.name,cid));audit(c,u,'update','library_category',cid);return {'id':cid}
    @app.get(BASE+'books')
    def books(q:str=Query('',max_length=200),category_id:Optional[int]=None,page:int=Query(1,ge=1,le=100000),size:int=Query(25,ge=1,le=100),authorization:Optional[str]=Header(None)):
        u=require(authorization,READ);w=['1=1'];a=[]
        if u['role']!='admin':w.append('b.unit_id=?');a.append(u['unit_id'])
        if u['role'] not in WRITE:w.append('b.active=1')
        if category_id is not None:w.append('b.category_id=?');a.append(category_id)
        if q:w.append('(instr(lower(b.title),lower(?))>0 OR instr(lower(b.author),lower(?))>0 OR instr(lower(b.isbn),lower(?))>0)');a.extend([q]*3)
        f=' FROM library_catalog_books b JOIN library_catalog_categories k ON k.id=b.category_id WHERE '+' AND '.join(w)
        with conn() as c:
            total=c.execute('SELECT count(*)'+f,a).fetchone()[0]
            rows=c.execute("SELECT b.*,k.name AS category,(SELECT count(*) FROM library_catalog_copies x WHERE x.book_id=b.id AND x.active=1 AND x.condition='good' AND b.active=1 AND NOT EXISTS(SELECT 1 FROM library_circulation_loans l WHERE l.copy_id=x.id AND l.returned_on IS NULL)) AS available"+f+' ORDER BY b.title,b.id LIMIT ? OFFSET ?',a+[size,(page-1)*size])
            return {'items':[dict(r) for r in rows],'total':total,'page':page,'size':size}
    def validate_book(c,u,d):
        scope(c,u,d.unit_id);k=row(c,u,'library_catalog_categories',d.category_id)
        if k['unit_id']!=d.unit_id:fail(422,'Category outside unit')
    @app.post(BASE+'books',status_code=201)
    def create_book(d:Book,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            validate_book(c,u,d);i=save(c,'INSERT INTO library_catalog_books(unit_id,category_id,code,title,author,publisher,isbn,published_year,description,active) VALUES(?,?,?,?,?,?,?,?,?,?)',tuple(d.model_dump().values())).lastrowid;audit(c,u,'create','library_book',i);return {'id':i}
    @app.put(BASE+'books/{bid}')
    def edit_book(bid:int,d:Book,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            r=row(c,u,'library_catalog_books',bid);validate_book(c,u,d)
            if r['unit_id']!=d.unit_id:fail(422,'Unit immutable')
            save(c,'UPDATE library_catalog_books SET category_id=?,code=?,title=?,author=?,publisher=?,isbn=?,published_year=?,description=?,active=? WHERE id=?',tuple(d.model_dump().values())[1:]+(bid,));audit(c,u,'update','library_book',bid);return {'id':bid}
    @app.get(BASE+'books/{bid}/copies')
    def copies(bid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            row(c,u,'library_catalog_books',bid);return [dict(r) for r in c.execute('SELECT * FROM library_catalog_copies WHERE book_id=? ORDER BY id',(bid,))]
    @app.post(BASE+'books/{bid}/copies',status_code=201)
    def create_copy(bid:int,d:Copy,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            b=row(c,u,'library_catalog_books',bid)
            if not b['active']:fail(409,'Book archived')
            i=save(c,'INSERT INTO library_catalog_copies(book_id,unit_id,code,shelf,condition,active) VALUES(?,?,?,?,?,?)',(bid,b['unit_id'],*d.model_dump().values())).lastrowid;audit(c,u,'create','library_copy',i);return {'id':i}
    @app.put(BASE+'books/{bid}/copies/{cid}')
    def edit_copy(bid:int,cid:int,d:Copy,authorization:Optional[str]=Header(None)):
        u=require(authorization,WRITE)
        with conn() as c:
            row(c,u,'library_catalog_books',bid);r=row(c,u,'library_catalog_copies',cid)
            if r['book_id']!=bid:fail(404,'Copy missing')
            save(c,'UPDATE library_catalog_copies SET code=?,shelf=?,condition=?,active=? WHERE id=?',(*d.model_dump().values(),cid));audit(c,u,'update','library_copy',cid);return {'id':cid}
