"""Explicitly reconcile independent class grants without guessing legacy intent."""
from typing import Optional, Literal
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field

class GrantDecision(BaseModel):
    teacher_id:int=Field(gt=0)
    unit_id:int=Field(gt=0)
    class_name:str=Field(min_length=1,max_length=100)
    action:Literal['confirm_independent','revoke_independent','confirm_derived']
    reason:str=Field(min_length=3,max_length=500)

DERIVED='''SELECT 1 FROM academic_assignments x JOIN academic_allocations a ON a.id=x.allocation_id JOIN academic_classes k ON k.id=a.class_id WHERE x.teacher_id=? AND k.unit_id=? AND k.name=? AND x.archived=0'''

def register(app,conn,require,audit):
    with conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS academic_grant_reviews(id INTEGER PRIMARY KEY,teacher_id INTEGER NOT NULL REFERENCES users(id),unit_id INTEGER NOT NULL,class_name TEXT NOT NULL,action TEXT NOT NULL,reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)')
    path='/api/v1/academic/class-grant-review'
    @app.get(path)
    def candidates(authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        with conn() as c:
            query='''SELECT tc.user_id teacher_id,tc.unit_id,tc.class_name,t.username,t.active,t.role,t.unit_id teacher_unit,CASE WHEN g.user_id IS NULL THEN 0 ELSE 1 END independent FROM teacher_classes tc JOIN users t ON t.id=tc.user_id LEFT JOIN academic_independent_class_grants g ON g.user_id=tc.user_id AND g.unit_id=tc.unit_id AND g.class_name=tc.class_name'''
            rows=c.execute(query+(' WHERE tc.unit_id=?' if u['role']!='admin' else ''),(u['unit_id'],) if u['role']!='admin' else ()).fetchall()
            result=[]
            for r in rows:
                key=(r['teacher_id'],r['unit_id'],r['class_name']);derived=bool(c.execute(DERIVED,key).fetchone())
                last=c.execute('SELECT action FROM academic_grant_reviews WHERE teacher_id=? AND unit_id=? AND class_name=? ORDER BY id DESC LIMIT 1',key).fetchone()
                result.append({**dict(r),'derived':derived,'reviewed_action':last[0] if last else None,'needs_review':bool(not r['independent'] and (not derived or not last))})
            return result
    @app.post(path)
    def reconcile(data:GrantDecision,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin','admin_unit'])
        if u['role']!='admin' and u['unit_id']!=data.unit_id:raise HTTPException(403,'Unit forbidden')
        key=(data.teacher_id,data.unit_id,data.class_name)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            t=c.execute('SELECT * FROM users WHERE id=?',(data.teacher_id,)).fetchone()
            if not t or not t['active'] or t['role']!='teacher' or t['unit_id']!=data.unit_id:raise HTTPException(422,'Active teacher in unit required')
            if not c.execute('SELECT 1 FROM academic_classes WHERE unit_id=? AND name=?',(data.unit_id,data.class_name)).fetchone():raise HTTPException(422,'Class missing')
            if not c.execute('SELECT 1 FROM teacher_classes WHERE user_id=? AND unit_id=? AND class_name=?',key).fetchone():raise HTTPException(404,'Existing grant required')
            derived=bool(c.execute(DERIVED,key).fetchone())
            if data.action=='confirm_independent':c.execute('INSERT OR IGNORE INTO academic_independent_class_grants VALUES(?,?,?)',key)
            else:
                if data.action=='confirm_derived' and not derived:raise HTTPException(409,'No active teaching assignment')
                c.execute('DELETE FROM academic_independent_class_grants WHERE user_id=? AND unit_id=? AND class_name=?',key)
                if not derived:c.execute('DELETE FROM teacher_classes WHERE user_id=? AND unit_id=? AND class_name=?',key)
            c.execute('INSERT INTO academic_grant_reviews(teacher_id,unit_id,class_name,action,reason,actor_id) VALUES(?,?,?,?,?,?)',(*key,data.action,data.reason,u['id']))
            audit(c,u,'reconcile_class_grant','teacher_class',data.teacher_id)
        return {'ok':True,'derived':derived,'action':data.action}
