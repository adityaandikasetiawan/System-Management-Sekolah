"""PPDB document checklist and weighted selection. Private images, explicit staff review."""
import hashlib, re
from typing import Optional, Literal
from fastapi import Header, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from finance_payment_review import clean_image, MAX_BYTES
from ppdb_v26 import Track

BASE='/api/v1/ppdb/'
STAFF=['admin','admin_unit','tu']; ADMIN=['admin','admin_unit']
class Requirement(BaseModel):
    name:str=Field(min_length=2,max_length=100)
    required:bool=True
class Criterion(BaseModel):
    name:str=Field(min_length=2,max_length=100)
    weight:int=Field(gt=0,le=100)
class Decision(BaseModel):
    decision:Literal['approved','rejected']
    reason:str=Field(min_length=3,max_length=500)
class Score(BaseModel):
    criterion_id:int=Field(gt=0)
    score:int=Field(ge=0,le=100)

def init(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS ppdb_document_requirements(id INTEGER PRIMARY KEY,period_id INTEGER NOT NULL REFERENCES ppdb_periods(id),name TEXT NOT NULL,required INTEGER NOT NULL CHECK(required IN (0,1)),UNIQUE(period_id,name));
    CREATE TABLE IF NOT EXISTS ppdb_documents(id INTEGER PRIMARY KEY,application_id INTEGER NOT NULL REFERENCES applicants(id),requirement_id INTEGER NOT NULL REFERENCES ppdb_document_requirements(id),image BLOB NOT NULL,status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),created_at TEXT NOT NULL,reviewed_by INTEGER REFERENCES users(id),reviewed_at TEXT,reason TEXT);
    CREATE INDEX IF NOT EXISTS ppdb_document_latest ON ppdb_documents(application_id,requirement_id,id);
    CREATE TABLE IF NOT EXISTS ppdb_criteria(id INTEGER PRIMARY KEY,period_id INTEGER NOT NULL REFERENCES ppdb_periods(id),name TEXT NOT NULL,weight INTEGER NOT NULL CHECK(weight BETWEEN 1 AND 100),UNIQUE(period_id,name));
    CREATE TABLE IF NOT EXISTS ppdb_scores(application_id INTEGER NOT NULL REFERENCES applicants(id),criterion_id INTEGER NOT NULL REFERENCES ppdb_criteria(id),score INTEGER NOT NULL CHECK(score BETWEEN 0 AND 100),actor_id INTEGER NOT NULL REFERENCES users(id),updated_at TEXT NOT NULL,PRIMARY KEY(application_id,criterion_id));''')

def missing_documents(c,aid,period):
    return c.execute("SELECT COUNT(*) FROM ppdb_document_requirements r WHERE r.period_id=? AND r.required=1 AND COALESCE((SELECT d.status FROM ppdb_documents d WHERE d.application_id=? AND d.requirement_id=r.id ORDER BY d.id DESC LIMIT 1),'missing')!='approved'",(period,aid)).fetchone()[0]

def selection_score(c,aid,period):
    r=c.execute('SELECT COUNT(*) n,COALESCE(SUM(k.weight),0) weight,COUNT(s.score) scored,COALESCE(SUM(k.weight*s.score),0) points FROM ppdb_criteria k LEFT JOIN ppdb_scores s ON s.criterion_id=k.id AND s.application_id=? WHERE k.period_id=?',(aid,period)).fetchone()
    return (r['n'],r['points']/100 if r['weight']==100 and r['scored']==r['n'] else None)

def register(app,conn,require,audit,now):
    with conn() as c:init(c)
    def period(c,u,pid):
        p=c.execute('SELECT * FROM ppdb_periods WHERE id=?',(pid,)).fetchone()
        if not p:raise HTTPException(404,'Period not found')
        if u['role']!='admin' and p['unit_id']!=u['unit_id']:raise HTTPException(403,'Wrong unit')
        return p
    def application(c,aid,u=None,code=None):
        a=c.execute('SELECT a.id,a.status,a.unit_id,m.period_id,m.tracking_hash FROM applicants a JOIN ppdb_managed_applications m ON m.application_id=a.id WHERE a.id=?',(aid,)).fetchone()
        if not a:raise HTTPException(404,'Application not found')
        if u is not None:
            if u['role']!='admin' and a['unit_id']!=u['unit_id']:raise HTTPException(403,'Wrong unit')
        elif not code or not __import__('hmac').compare_digest(a['tracking_hash'],hashlib.sha256(code.encode()).hexdigest()):raise HTTPException(404,'Application not found')
        return a
    def checklist(c,a):
        return [dict(r) for r in c.execute('SELECT r.id requirement_id,r.name,r.required,d.id document_id,COALESCE(d.status,\'missing\') status,d.reason FROM ppdb_document_requirements r LEFT JOIN ppdb_documents d ON d.id=(SELECT MAX(x.id) FROM ppdb_documents x WHERE x.application_id=? AND x.requirement_id=r.id) WHERE r.period_id=? ORDER BY r.id',(a['id'],a['period_id']))]
    @app.get(BASE+'periods/{pid}/selection-config')
    def config(pid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF)
        with conn() as c:
            period(c,u,pid);return {'requirements':[dict(r) for r in c.execute('SELECT * FROM ppdb_document_requirements WHERE period_id=?',(pid,))],'criteria':[dict(r) for r in c.execute('SELECT * FROM ppdb_criteria WHERE period_id=?',(pid,))]}
    @app.post(BASE+'periods/{pid}/requirements')
    def add_requirement(pid:int,data:Requirement,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');period(c,u,pid)
            if c.execute("SELECT 1 FROM ppdb_managed_applications m JOIN applicants a ON a.id=m.application_id WHERE m.period_id=? AND a.status!='registered'",(pid,)).fetchone():raise HTTPException(409,'Requirements locked after review begins')
            name=data.name.strip()
            if len(name)<2:raise HTTPException(422,'Name required')
            if c.execute('SELECT 1 FROM ppdb_document_requirements WHERE period_id=? AND lower(name)=lower(?)',(pid,name)).fetchone():raise HTTPException(409,'Duplicate requirement')
            if c.execute('SELECT COUNT(*) FROM ppdb_document_requirements WHERE period_id=?',(pid,)).fetchone()[0]>=20:raise HTTPException(409,'Maximum 20 requirements')
            r=c.execute('INSERT INTO ppdb_document_requirements(period_id,name,required) VALUES(?,?,?)',(pid,name,int(data.required)));audit(c,u,'create','ppdb_requirement',r.lastrowid);return {'id':r.lastrowid}
    @app.post(BASE+'periods/{pid}/criteria')
    def add_criterion(pid:int,data:Criterion,authorization:Optional[str]=Header(None)):
        u=require(authorization,ADMIN)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');period(c,u,pid)
            if c.execute("SELECT 1 FROM ppdb_managed_applications m JOIN applicants a ON a.id=m.application_id WHERE m.period_id=? AND a.status IN ('accepted','enrolled','rejected') UNION SELECT 1 FROM ppdb_scores s JOIN ppdb_criteria k ON k.id=s.criterion_id WHERE k.period_id=?",(pid,pid)).fetchone():raise HTTPException(409,'Criteria locked after scoring or decision')
            name=data.name.strip()
            if len(name)<2:raise HTTPException(422,'Name required')
            if c.execute('SELECT 1 FROM ppdb_criteria WHERE period_id=? AND lower(name)=lower(?)',(pid,name)).fetchone():raise HTTPException(409,'Duplicate criterion')
            if c.execute('SELECT COALESCE(SUM(weight),0) FROM ppdb_criteria WHERE period_id=?',(pid,)).fetchone()[0]+data.weight>100:raise HTTPException(422,'Total weights exceed 100')
            r=c.execute('INSERT INTO ppdb_criteria(period_id,name,weight) VALUES(?,?,?)',(pid,name,data.weight));audit(c,u,'create','ppdb_criterion',r.lastrowid);return {'id':r.lastrowid}
    @app.post(BASE+'public/applications/{aid}/documents')
    def public_checklist(aid:int,data:Track):
        with conn() as c:return checklist(c,application(c,aid,code=data.tracking_code))
    @app.put(BASE+'public/applications/{aid}/documents/{rid}')
    async def upload(aid:int,rid:int,request:Request,x_tracking_code:Optional[str]=Header(None)):
        if not x_tracking_code or not re.fullmatch(r'[A-Za-z0-9_-]{43}',x_tracking_code):raise HTTPException(404,'Application not found')
        with conn() as c:application(c,aid,code=x_tracking_code)
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>MAX_BYTES:raise HTTPException(413,'Document exceeds 2 MiB')
            raw.extend(chunk)
        from starlette.concurrency import run_in_threadpool
        image=await run_in_threadpool(clean_image,bytes(raw))
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=application(c,aid,code=x_tracking_code)
            if a['status']!='registered':raise HTTPException(409,'Application no longer editable')
            if not c.execute('SELECT 1 FROM ppdb_document_requirements WHERE id=? AND period_id=?',(rid,a['period_id'])).fetchone():raise HTTPException(404,'Requirement not found')
            last=c.execute('SELECT status FROM ppdb_documents WHERE application_id=? AND requirement_id=? ORDER BY id DESC LIMIT 1',(aid,rid)).fetchone()
            if last and last['status']!='rejected':raise HTTPException(409,'Only rejected documents can be replaced')
            if c.execute('SELECT COUNT(*) FROM ppdb_documents WHERE application_id=? AND requirement_id=?',(aid,rid)).fetchone()[0]>=5:raise HTTPException(409,'Upload revision limit reached; contact staff')
            r=c.execute('INSERT INTO ppdb_documents(application_id,requirement_id,image,created_at) VALUES(?,?,?,?)',(aid,rid,image,now()));return {'id':r.lastrowid,'status':'pending'}
    @app.get(BASE+'applications/{aid}/documents')
    def staff_checklist(aid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF)
        with conn() as c:return checklist(c,application(c,aid,u=u))
    @app.get(BASE+'documents/{did}/image')
    def preview(did:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF)
        with conn() as c:
            d=c.execute('SELECT application_id,image FROM ppdb_documents WHERE id=?',(did,)).fetchone()
            if not d:raise HTTPException(404,'Document not found')
            application(c,d['application_id'],u=u);return Response(d['image'],media_type='image/jpeg',headers={'Cache-Control':'no-store'})
    @app.post(BASE+'documents/{did}/decision')
    def review_document(did:int,data:Decision,authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');d=c.execute('SELECT id,application_id,requirement_id,status FROM ppdb_documents WHERE id=?',(did,)).fetchone()
            if not d:raise HTTPException(404,'Document not found')
            a=application(c,d['application_id'],u=u)
            if a['status']!='registered' or d['status']!='pending':raise HTTPException(409,'Document is not pending review')
            if len(data.reason.strip())<3:raise HTTPException(422,'Reason required')
            c.execute('UPDATE ppdb_documents SET status=?,reason=?,reviewed_by=?,reviewed_at=? WHERE id=?',(data.decision,data.reason.strip(),u['id'],now(),did));audit(c,u,data.decision,'ppdb_document',did);return {'status':data.decision}
    @app.put(BASE+'applications/{aid}/score')
    def score(aid:int,data:Score,authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');a=application(c,aid,u=u)
            if a['status']!='verified':raise HTTPException(409,'Verified application required')
            if not c.execute('SELECT 1 FROM ppdb_criteria WHERE id=? AND period_id=?',(data.criterion_id,a['period_id'])).fetchone():raise HTTPException(422,'Invalid criterion')
            if c.execute('SELECT SUM(weight) FROM ppdb_criteria WHERE period_id=?',(a['period_id'],)).fetchone()[0]!=100:raise HTTPException(409,'Weights must total 100')
            c.execute('INSERT INTO ppdb_scores VALUES(?,?,?,?,?) ON CONFLICT(application_id,criterion_id) DO UPDATE SET score=excluded.score,actor_id=excluded.actor_id,updated_at=excluded.updated_at',(aid,data.criterion_id,data.score,u['id'],now()));audit(c,u,'score','applicant',aid);return {'score':data.score}
    @app.get(BASE+'periods/{pid}/ranking')
    def ranking(pid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,STAFF)
        with conn() as c:
            period(c,u,pid);rows=[]
            for a in c.execute("SELECT a.id,a.name,a.status FROM applicants a JOIN ppdb_managed_applications m ON m.application_id=a.id WHERE m.period_id=? AND a.status IN ('verified','accepted','enrolled')",(pid,)):
                _,s=selection_score(c,a['id'],pid);rows.append(dict(a)|{'score':s})
            rows.sort(key=lambda a:(a['score'] is None,-(a['score'] or 0),a['id']));return [a|{'rank':i+1 if a['score'] is not None else None} for i,a in enumerate(rows)]
