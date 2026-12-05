"""Published LMS scores map one-to-one to academic task grades."""
from typing import Optional
from fastapi import Header,HTTPException
from pydantic import BaseModel,Field,ConfigDict

class Mark(BaseModel):
    model_config=ConfigDict(extra='forbid')
    submission_id:int=Field(gt=0)
    score:float=Field(ge=0,le=100,allow_inf_nan=False)
    feedback:str=Field(default='',max_length=4000)
    publish:bool=False
    reason:str=Field(default='',max_length=1000)

def register(app,conn,require,audit,now,task,allowed):
    base='/api/v1/lms/courses/{cid}/tasks/{tid}/grades'
    staff=['admin','admin_unit','teacher']
    with conn() as c:c.executescript('''CREATE TABLE IF NOT EXISTS lms_grade_revisions(id INTEGER PRIMARY KEY,task_id INTEGER NOT NULL REFERENCES lms_tasks(id),student_id INTEGER NOT NULL REFERENCES students(id),submission_id INTEGER NOT NULL REFERENCES lms_submissions(id),score REAL NOT NULL CHECK(score BETWEEN 0 AND 100),feedback TEXT NOT NULL,published INTEGER NOT NULL CHECK(published IN (0,1)),reason TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS lms_grade_links(task_id INTEGER NOT NULL REFERENCES lms_tasks(id),student_id INTEGER NOT NULL REFERENCES students(id),grade_id INTEGER NOT NULL UNIQUE REFERENCES grades(id),PRIMARY KEY(task_id,student_id));''')
    @app.get(base)
    def list_grades(cid:int,tid:int,authorization:Optional[str]=Header(None)):
        u=require(authorization,staff+['student'])
        with conn() as c:
            task(c,u,cid,tid)
            sql='SELECT id,student_id,submission_id,score,feedback,published,created_at,reason FROM lms_grade_revisions WHERE task_id=?'; args=[tid]
            if u['role']=='student':sql+=' AND student_id=? AND published=1';args.append(u['student_id'])
            return [dict(r) for r in c.execute(sql+' ORDER BY id DESC',args)]
    @app.post(base,status_code=201)
    def mark(cid:int,tid:int,d:Mark,authorization:Optional[str]=Header(None)):
        u=require(authorization,staff)
        with conn() as c:
            c.execute('BEGIN IMMEDIATE');co,t=task(c,u,cid,tid)
            if t['status']!='published':raise HTTPException(409,'Task must be published')
            s=c.execute('SELECT student_id FROM lms_submissions WHERE id=? AND task_id=?',(d.submission_id,tid)).fetchone()
            if not s:raise HTTPException(404,'Submission not found')
            sid=s['student_id']
            if not allowed(c,{'role':'student','student_id':sid,'unit_id':co['unit_id']},co):raise HTTPException(409,'Student is not in current roster')
            old=c.execute('SELECT * FROM lms_grade_revisions WHERE task_id=? AND student_id=? ORDER BY id DESC LIMIT 1',(tid,sid)).fetchone()
            if old and all(old[k]==v for k,v in [('submission_id',d.submission_id),('score',d.score),('feedback',d.feedback),('published',int(d.publish))]):return {'id':old['id'],'published':bool(old['published'])}
            if old and not d.reason.strip():raise HTTPException(422,'Revision reason required')
            rid=c.execute('INSERT INTO lms_grade_revisions(task_id,student_id,submission_id,score,feedback,published,reason,actor_id,created_at) VALUES(?,?,?,?,?,?,?,?,?)',(tid,sid,d.submission_id,d.score,d.feedback,int(d.publish),d.reason,u['id'],now())).lastrowid
            if d.publish:
                link=c.execute('SELECT grade_id FROM lms_grade_links WHERE task_id=? AND student_id=?',(tid,sid)).fetchone()
                if link:
                    gid=link['grade_id'];g=c.execute('SELECT * FROM grades WHERE id=?',(gid,)).fetchone()
                    if not g or g['unit_id']!=co['unit_id'] or g['student_id']!=sid or not c.execute('SELECT 1 FROM academic_grade_links WHERE grade_id=? AND assignment_id=?',(gid,co['assignment_id'])).fetchone():raise HTTPException(409,'Grade link inconsistent')
                    c.execute('UPDATE grades SET score=? WHERE id=?',(d.score,gid))
                    c.execute('INSERT INTO grade_corrections(grade_id,old_score,new_score,reason,actor_id) VALUES(?,?,?,?,?)',(gid,g['score'],d.score,d.reason or 'LMS publication',u['id']))
                else:
                    gid=c.execute('INSERT INTO grades(student_id,subject,kind,score,unit_id) VALUES(?,?,?,?,?)',(sid,co['subject'],'task',d.score,co['unit_id'])).lastrowid
                    c.execute('INSERT INTO academic_grade_links VALUES(?,?)',(gid,co['assignment_id']))
                    c.execute('INSERT INTO report_grade_mapping VALUES(?,?,?,?)',(gid,co['assignment_id'],'task','LMS task publication'))
                    c.execute('INSERT INTO lms_grade_links VALUES(?,?,?)',(tid,sid,gid))
                audit(c,u,'publish','grade',gid)
            audit(c,u,'grade','lms_task',tid)
            return {'id':rid,'published':d.publish}
