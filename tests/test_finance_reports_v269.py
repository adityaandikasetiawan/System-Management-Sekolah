import os, subprocess, sys
from pathlib import Path

def test_xlsx_and_pdf_v269(tmp_path):
    script=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from academic_teaching import school_today
c=TestClient(app)
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'u'+str(i)))
  db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(i,'N'+str(i),'Student '+str(i),'A','081234567890',i))
  db.execute('INSERT INTO invoices(id,student_id,period,fee_type,amount,discount,due_date,unit_id) VALUES(?,?,?,?,?,?,?,?)',(i,i,'2026-11','SPP',100000,0,'2026-11-20',i))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',2),(3,'tu',1),(4,'teacher',1),(5,'principal',1)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,role,hash_pw('secure-long-password'),role,unit))
H={}
for role in ['admin','admin_unit','tu','teacher','principal']:
 r=c.post('/auth/login',json={'username':role,'password':'secure-long-password'});assert r.status_code==200,r.text
 H[role]={'Authorization':'Bearer '+r.json()['access_token']}
b='/api/v1/finance/'
def post(path,data,role='admin',code=200):
 r=c.post(b+path,json=data,headers=H[role]);assert r.status_code==code,(path,r.status_code,r.text);return r.json()
def get(path,role='admin',code=200):
 r=c.get(b+path,headers=H[role]);assert r.status_code==code,(path,r.status_code,r.text);return r.json()
p={'unit_id':1,'name':'Merit','kind':'scholarship','mode':'percent','value':25,'criteria':'Verified academic achievement'}
post('aid-policies',p|{'value':101},code=422)
post('aid-policies',p,role='admin_unit',code=404)
pid=post('aid-policies',p)['id'];get('aid-policies','teacher',403);assert get('aid-policies','admin_unit')==[]
a={'policy_id':pid,'invoice_id':1,'evidence':'Certificate verified'}
post('aid-requests',a|{'invoice_id':2},code=422)
r=post('aid-requests',a,'tu');rid=r['id'];assert r['amount']==25000
post('aid-requests',a,'tu',409)
post(f'aid-requests/{rid}/decision',{'decision':'approve','reason':'Verified'},'tu',403)
assert c.patch(b+'invoices/1/discount',json={'amount':10,'reason':'bypass'},headers=H['admin']).status_code==409
post(f'aid-requests/{rid}/decision',{'decision':'approve','reason':'Verified'},'admin_unit',404)
post(f'aid-requests/{rid}/decision',{'decision':'approve','reason':'Verified'})
assert get('ledger')['outstanding']==175000
assert get('aid-report')[0]['total']==25000
r=c.post(b+'manual-payments',json={'invoice_id':1,'amount':50000,'method':'cash','reference':'cash-1'},headers=H['admin']|{'Idempotency-Key':'cash-test-123'});assert r.status_code==200,r.text
with conn() as db: mid=db.execute('SELECT id FROM payments WHERE invoice_id=1').fetchone()[0]
d=school_today().isoformat();s={'unit_id':1,'channel':'cash','account':'Cash desk','reference':'T1','posted_on':d,'amount':50000}
sid=post('statement-lines',s,'tu')['id'];post('statement-lines',s,'tu',409)
post(f'statement-lines/{sid}/match',{'movement_id':mid,'reason':'Verified receipt'},'admin_unit',404)
post(f'statement-lines/{sid}/match',{'movement_id':mid,'reason':'Verified receipt'})
post(f'statement-lines/{sid}/match',{'movement_id':mid,'reason':'Verified receipt'},code=409)
q='reconciliation?starts='+d+'&ends='+d
r=get(q);assert r['difference']==0 and not r['unmatched_movements'] and not r['unmatched_statements'],r
post('statement-lines',s|{'reference':'T2','amount':1000},'tu');assert get(q)['difference']==1000
assert get(q,'admin_unit')['statement_total']==0
# Fixed discounts and policy changes on the second unit.
p2=p|{'unit_id':2,'name':'Fixed','kind':'discount','mode':'fixed','value':15000}
pid2=post('aid-policies',p2)['id'];a2={'policy_id':pid2,'invoice_id':2,'evidence':'Verified eligibility'}
r2=post('aid-requests',a2,'admin_unit')['id']
post(f'aid-requests/{r2}/decision',{'decision':'approve','reason':'Self approval'},'admin_unit',403)
r=c.put(b+f'aid-policies/{pid2}',json=p2|{'value':20000},headers=H['admin']);assert r.status_code==200,r.text
post(f'aid-requests/{r2}/decision',{'decision':'approve','reason':'Policy changed'},code=409)
post(f'aid-requests/{r2}/decision',{'decision':'reject','reason':'Policy changed'})
r3=post('aid-requests',a2,'admin_unit');assert r3['amount']==20000
post(f"aid-requests/{r3['id']}/decision",{'decision':'approve','reason':'Verified'})
assert get('ledger','admin_unit')['outstanding']==80000
# Bank movement and mismatch remain separate from cash.
r=c.post(b+'manual-payments',json={'invoice_id':2,'amount':30000,'method':'bank_transfer','reference':'bank-264'},headers=H['admin']|{'Idempotency-Key':'bank-test-264'});assert r.status_code==200,r.text
with conn() as db:mid2=db.execute('SELECT id FROM payments WHERE invoice_id=2').fetchone()[0]
s2=s|{'unit_id':2,'channel':'bank_transfer','account':'Bank A','reference':'BANK264','amount':30000}
sid2=post('statement-lines',s2)['id'];post(f'statement-lines/{sid2}/match',{'movement_id':mid,'reason':'Wrong unit'},code=404)
post(f'statement-lines/{sid2}/match',{'movement_id':mid2,'reason':'Matched bank receipt'})
assert get(q,'admin_unit')['difference']==0
acct=post('accounts',{'unit_id':1,'channel':'cash','name':'Cash desk'})['id']
post('statement-import',{'account_id':acct,'rows':[{'reference':'NEW','posted_on':d,'amount':500},{'reference':'T1','posted_on':d,'amount':500}]},'tu',409)
assert not any(x['reference']=='NEW' for x in get('statement-lines'))
post('statement-import',{'account_id':acct,'rows':[{'reference':'NEW','posted_on':d,'amount':500}]},'admin_unit',404)
post('statement-import',{'account_id':acct,'rows':[{'reference':'NEW','posted_on':d,'amount':500}]},'tu')
post(f'statement-lines/{sid}/unmatch',{'reason':'Correction'},'admin_unit',404)
post(f'statement-lines/{sid}/unmatch',{'reason':'Correction'})
assert get(q)['unmatched_movements']
post(f'statement-lines/{sid}/match',{'movement_id':mid,'reason':'Rechecked'})
with conn() as db:assert db.execute('SELECT COUNT(*) FROM finance_unmatch_history').fetchone()[0]==1
from openpyxl import Workbook
from io import BytesIO
wb=Workbook();ws=wb.active;ws.append(['reference','posted_on','amount']);ws.append(['XLSX-1',d,1234]);buf=BytesIO();wb.save(buf)
url=b+'statement-import.xlsx?account_id='+str(acct)
assert c.post(url,content=buf.getvalue(),headers=H['admin_unit']).status_code==404
assert c.post(url,content=buf.getvalue(),headers=H['tu']).status_code==200
assert c.post(url,content=buf.getvalue(),headers=H['tu']).status_code==409
assert c.post(url,content=b'invalid',headers=H['tu']).status_code==422
for name in ['reconciliation.pdf','cash-report.pdf']:
 url=b+name+'?starts='+d+'&ends='+d
 assert c.get(url,headers=H['admin']).content.startswith(b'%PDF')
 assert c.get(url,headers=H['teacher']).status_code==403
with conn() as db:assert db.execute('PRAGMA foreign_key_check').fetchall()==[]
'''
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'aid.db')),capture_output=True,text=True)
    assert p.returncode==0,p.stdout+p.stderr
