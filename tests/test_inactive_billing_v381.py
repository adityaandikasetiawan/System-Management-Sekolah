import os,subprocess,sys
from pathlib import Path

def test_inactive_unit_billing_queue(tmp_path):
    script=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from datetime import date
import finance_schedule
finance_schedule.school_today=lambda:date(2026,4,10)
c=TestClient(app)
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'unit-'+str(i)))
  db.execute('INSERT INTO academic_years(id,unit_id,name,starts,ends,active) VALUES(?,?,?,?,?,1)',(i,i,'2026','2026-01-01','2026-12-31'))
  db.execute('INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(?,?,?,?)',(i,i,'A','2026'))
  db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(i,'N'+str(i),'Student '+str(i),'A','081234567890',i))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',2),(3,'tu',1),(4,'teacher',1)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,role,hash_pw('secure-long-password'),role,unit))
H={}
for role in ('admin','admin_unit','tu','teacher'):
 r=c.post('/auth/login',json={'username':role,'password':'secure-long-password'});assert r.status_code==200,r.text
 H[role]={'Authorization':'Bearer '+r.json()['access_token']}
b='/api/v1/finance/';a=H['admin'];tu=H['tu'];other=H['admin_unit'];teacher=H['teacher']
def post(path,data,h=a):
 r=c.post(b+path,json=data,headers=h);assert r.status_code==200,r.text;return r.json()
for name,freq in [('SPP','monthly'),('Uang Gedung','once')]:
 fee={'unit_id':1,'name':name,'frequency':freq}
 assert c.post(b+'fee-types',json=fee,headers=other).status_code==403
 assert c.post(b+'fee-types',json=fee,headers=teacher).status_code==403
 f=post('fee-types',fee,tu)['id']
 assert c.post(b+'fee-types',json=fee|{'name':name.lower()},headers=tu).status_code==409
 t=post('tariffs',{'unit_id':1,'year_id':1,'class_id':1,'fee_type':name,'amount':100000})['id']
 post(f'tariffs/{t}/versions',{'fee_id':f,'starts':'2026-04-10','amount':120000},tu)
 post(f'tariffs/{t}/versions',{'fee_id':f,'starts':'2026-05-01','amount':150000},tu)
 assert c.put(b+f'schedules/{t}',json={'issue_day':5,'due_day':20},headers=other).status_code==403
 assert c.put(b+f'schedules/{t}',json={'issue_day':5,'due_day':20},headers=a).status_code==200
 assert c.post(b+'billing-run',json={'tariff_id':t,'period':'2026-04','due_date':'2026-04-20','confirm':True},headers=a).status_code==409
 assert c.post('/invoices',json={'student_id':1,'fee_type':name,'period':'2026-04','amount':100000,'discount':0,'due_date':'2026-04-20'},headers=a).status_code==409
 assert c.post(b+'invoices/bulk',json={'unit_id':1,'class_name':'A','fee_type':name,'period':'2026-04','amount':100000,'due_date':'2026-04-20'},headers=a).status_code==409
assert post('billing-preview',{'tariff_id':1,'due_date':'2026-04-20'},tu)['total']==120000
res=app.state.run_due_billing();assert len(res)==2,res
assert app.state.run_due_billing()==[]
assert c.patch('/admin/units/1/operational-status',headers=a,json={'active':False}).status_code==200
assert c.post(b+'billing-queue',json={'tariff_id':1,'due_date':'2026-04-20'},headers=a).status_code==409
assert c.post(b+f"billing-queue/{res[0]['id']}/decision",json={'decision':'approve','reason':'Blocked unit'},headers=a).status_code==409
with conn() as db:assert db.execute('SELECT COUNT(*) FROM invoices').fetchone()[0]==0
# Next month has no queue and the scheduler must block inactive units.
finance_schedule.school_today=lambda:date(2026,5,10)
blocked=app.state.run_due_billing();assert len(blocked)==2 and all(x['status']=='blocked' for x in blocked),blocked
finance_schedule.school_today=lambda:date(2026,4,10)
assert c.patch('/admin/units/1/operational-status',headers=a,json={'active':True}).status_code==200
# TU session was revoked; obtain a new one.
r=c.post('/auth/login',json={'username':'tu','password':'secure-long-password'});assert r.status_code==200;tu={'Authorization':'Bearer '+r.json()['access_token']}
assert c.get(b+'billing-queue',headers=teacher).status_code==401
r=c.post('/auth/login',json={'username':'teacher','password':'secure-long-password'});assert r.status_code==200;teacher={'Authorization':'Bearer '+r.json()['access_token']}
assert c.get(b+'billing-queue',headers=other).json()==[]
assert c.get(b+'billing-queue',headers=teacher).status_code==403
with conn() as db:assert db.execute('SELECT COUNT(*) FROM invoices').fetchone()[0]==0
for item in res:
 q=item['id'];d={'decision':'approve','reason':'Approved test'}
 assert c.post(b+f'billing-queue/{q}/decision',json=d,headers=tu).status_code==403
 assert c.post(b+f'billing-queue/{q}/decision',json=d,headers=other).status_code==403
 assert post(f'billing-queue/{q}/decision',d)['status']=='approved'
 assert c.post(b+f'billing-queue/{q}/decision',json=d,headers=a).status_code==409
with conn() as db:
 assert [r[0] for r in db.execute('SELECT amount FROM invoices ORDER BY id')]==[120000,120000]
finance_schedule.school_today=lambda:date(2026,5,10)
res=app.state.run_due_billing();assert len(res)==2,res
assert sorted(r['status'] for r in res)==['empty','pending']
q=next(r['id'] for r in res if r['status']=='pending')
# stale snapshot must not issue invoices after new tariff becomes effective
post('tariffs/1/versions',{'fee_id':1,'starts':'2026-05-10','amount':160000})
assert c.post(b+f'billing-queue/{q}/decision',json={'decision':'approve','reason':'Stale tariff'},headers=a).status_code==409
assert post(f'billing-queue/{q}/decision',{'decision':'reject','reason':'Tariff changed'})['status']=='rejected'
assert app.state.run_due_billing()==[] or all(r['status']=='empty' for r in app.state.run_due_billing())
new=post('billing-queue',{'tariff_id':1,'due_date':'2026-05-20'},tu);assert new['total']==160000
assert post('billing-queue',{'tariff_id':1,'due_date':'2026-05-20'},tu)['id']==new['id']
assert post(f"billing-queue/{new['id']}/decision",{'decision':'approve','reason':'New tariff confirmed'})['status']=='approved'
with conn() as db:
 assert [r[0] for r in db.execute('SELECT amount FROM invoices ORDER BY id')]==[120000,120000,160000]
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
'''
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'schedule.db')),capture_output=True,text=True)
    assert p.returncode==0,p.stdout+p.stderr
