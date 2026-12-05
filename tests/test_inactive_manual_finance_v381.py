import os,subprocess,sys
from pathlib import Path

def test_inactive_unit_manual_billing(tmp_path):
    script=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from academic_teaching import school_today
c=TestClient(app); today=school_today(); year=str(today.year); period=today.strftime('%Y-%m')
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'unit-'+str(i)))
  db.execute('INSERT INTO academic_years(id,unit_id,name,starts,ends,active) VALUES(?,?,?,?,?,1)',(i,i,year,year+'-01-01',year+'-12-31'))
  db.execute('INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(?,?,?,?)',(i,i,'A',year))
  db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(i,'N'+str(i),'Student '+str(i),'A','081234567890',i))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',2),(3,'tu',1),(4,'teacher',1)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,role,hash_pw('secure-long-password'),role,unit))
H={}
for role in ('admin','admin_unit','tu','teacher'):
 r=c.post('/auth/login',json={'username':role,'password':'secure-long-password'});assert r.status_code==200,r.text
 H[role]={'Authorization':'Bearer '+r.json()['access_token']}
b='/api/v1/finance/'; tariff={'unit_id':1,'year_id':1,'class_id':1,'fee_type':'SPP','amount':100000}
assert c.post(b+'tariffs',json=tariff,headers=H['admin_unit']).status_code==403
assert c.post(b+'tariffs',json=tariff,headers=H['teacher']).status_code==403
assert c.post(b+'tariffs',json=tariff|{'class_id':2},headers=H['admin']).status_code==422
r=c.post(b+'tariffs',json=tariff,headers=H['admin']);assert r.status_code==200,r.text
assert c.post(b+'tariffs',json=tariff,headers=H['admin']).status_code==409
run={'tariff_id':r.json()['id'],'period':period,'due_date':today.isoformat()}
assert c.post(b+'billing-run',json=run|{'period':'1900-01'},headers=H['admin']).status_code==422
r=c.post(b+'billing-run',json=run,headers=H['tu']);assert r.status_code==200,r.text
assert r.json()['eligible']==[1]
with conn() as db:assert db.execute('SELECT COUNT(*) FROM invoices').fetchone()[0]==0
assert c.post(b+'billing-run',json=run|{'confirm':True},headers=H['tu']).status_code==403
assert c.post(b+'billing-run',json=run,headers=H['admin_unit']).status_code==403
assert c.patch('/admin/units/1/operational-status',headers=H['admin'],json={'active':False}).status_code==200
assert c.post(b+'billing-run',json=run|{'confirm':True},headers=H['admin']).status_code==409
assert c.patch('/admin/units/1/operational-status',headers=H['admin'],json={'active':True}).status_code==200
assert c.get(b+'billing-runs',headers=H['teacher']).status_code==401
r=c.post('/auth/login',json={'username':'teacher','password':'secure-long-password'});assert r.status_code==200;H['teacher']={'Authorization':'Bearer '+r.json()['access_token']}
r=c.post(b+'billing-run',json=run|{'confirm':True},headers=H['admin']);assert r.status_code==200,r.text
assert r.json()['run_id'] is not None
assert c.post(b+'billing-run',json=run|{'confirm':True},headers=H['admin']).json()['skipped']==[1]
logs=c.get(b+'billing-runs',headers=H['admin']).json();assert len(logs)==1 and logs[0]['invoice_ids']==[1] and logs[0]['amount']==100000
assert c.get(b+'billing-runs',headers=H['admin_unit']).json()==[]
assert c.get(b+'billing-runs',headers=H['teacher']).status_code==403
assert c.patch(b+'invoices/1/discount',json={'amount':20000,'reason':'Scholarship'},headers=H['admin']).status_code==200
assert c.get(b+'aging',headers=H['admin']).json()['current']==80000
assert c.get(b+'aging',headers=H['admin_unit']).json()['current']==0
assert c.patch(b+'tariffs/1',json={'amount':120000,'active':False},headers=H['admin_unit']).status_code==403
assert c.patch(b+'tariffs/1',json={'amount':120000,'active':False},headers=H['admin']).status_code==200
assert c.post(b+'billing-run',json=run,headers=H['admin']).status_code==422
assert c.get(b+'aging',headers=H['admin']).json()['current']==80000
plan={'items':[{'date':today.isoformat(),'amount':80000}]}
assert c.put(b+'invoices/1/installments',json=plan|{'items':[{'date':today.isoformat(),'amount':79000}]},headers=H['admin']).status_code==422
assert c.put(b+'invoices/1/installments',json=plan,headers=H['admin_unit']).status_code==404
assert c.put(b+'invoices/1/installments',json=plan,headers=H['admin']).status_code==200
assert c.patch(b+'invoices/1/discount',json={'amount':10000,'reason':'Scholarship'},headers=H['admin']).status_code==409
assert c.get(b+'invoices/1/pdf',headers=H['admin']).content.startswith(b'%PDF')
assert c.get(b+'invoices/1/pdf',headers=H['admin_unit']).status_code==404
assert c.get(b+'reminders',headers=H['admin']).json()[0]['id']==1
assert c.get(b+'reminders',headers=H['admin_unit']).json()==[]
r=c.post(b+'manual-payments',json={'invoice_id':1,'amount':10000,'method':'cash','reference':'cash proof'},headers=H['admin']|{'Idempotency-Key':'billing-test-key'});assert r.status_code==200,r.text
assert c.patch('/admin/units/1/operational-status',headers=H['admin'],json={'active':False}).status_code==200
assert c.post(b+'manual-payments',json={'invoice_id':1,'amount':10000,'method':'cash','reference':'new proof'},headers=H['admin']|{'Idempotency-Key':'blocked-payment'}).status_code==409
assert c.post(b+'manual-payments',json={'invoice_id':1,'amount':10000,'method':'cash','reference':'cash proof'},headers=H['admin']|{'Idempotency-Key':'billing-test-key'}).json()['replayed'] is True
assert c.patch('/admin/units/1/operational-status',headers=H['admin'],json={'active':True}).status_code==200
assert c.patch(b+'invoices/1/discount',json={'amount':30000,'reason':'Scholarship'},headers=H['admin']).status_code==409
assert c.get(b+'invoices/1/installments',headers=H['admin']).json()['items'][0]['balance']==70000
assert c.put(b+'invoices/1/installments',json=plan,headers=H['admin']).status_code==409
q={'starts':year+'-01-01','ends':year+'-12-31'}
assert c.get(b+'cash-report',params=q,headers=H['admin']).json()['total']==10000
assert c.get(b+'cash-report',params=q,headers=H['admin_unit']).json()['total']==0
from openpyxl import load_workbook
from io import BytesIO
x=c.get(b+'cash-report.xlsx',params=q,headers=H['admin']);assert x.status_code==200,x.text
assert load_workbook(BytesIO(x.content),read_only=True).active['C2'].value==10000
'''
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'billing.db')),capture_output=True,text=True)
    assert p.returncode==0,p.stdout+p.stderr
