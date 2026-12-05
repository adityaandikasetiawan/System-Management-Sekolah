import os,subprocess,sys
from pathlib import Path

def test_inactive_unit_gateway(tmp_path):
    script=r'''
from main import app,conn,hash_pw
import finance_gateway as gw,os,hashlib
from fastapi.testclient import TestClient
c=TestClient(app)
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'unit-'+str(i)))
  db.execute('INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,?,?,?,?)',(i,'N'+str(i),'Student '+str(i),'A','081234567890',i))
  db.execute('INSERT INTO invoices(id,student_id,period,fee_type,amount,discount,due_date,unit_id) VALUES(?,?,?,?,?,?,?,?)',(i,i,'2026-11','SPP',100000,0,'2026-11-30',i))
 for i,role,unit,sid in [(1,'admin',1,None),(2,'parent',1,1),(3,'admin_unit',2,None)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id,student_id) VALUES(?,?,?,?,?,?)',(i,role,hash_pw('secure-long-password'),role,unit,sid))
 db.execute('INSERT INTO guardian_students(user_id,student_id,unit_id) VALUES(2,1,1)')
H={}
for role in ['admin','parent','admin_unit']:
 r=c.post('/auth/login',json={'username':role,'password':'secure-long-password'});assert r.status_code==200,r.text
 H[role]={'Authorization':'Bearer '+r.json()['access_token'],'Idempotency-Key':'sandbox-test-key'}
b='/api/v1/finance/gateway/sandbox/';body={'invoice_id':1,'amount':50000};calls=[];state={'status':'settlement','amount':'50000.00'}
def fake(method,path,key,payload=None):
 calls.append((method,path,payload));assert key=='test-server'
 if method=='POST':return {'redirect_url':'https://app.sandbox.midtrans.com/snap/v2/vtweb/test'}
 return {'order_id':path,'gross_amount':state['amount'],'transaction_status':state['status'],'transaction_id':'fake-id','currency':'IDR'}
gw.provider=fake
assert c.post(b+'checkout',json=body,headers=H['parent']).status_code==503
os.environ.update(SMS_FINANCE_SANDBOX_ENABLED='1',SMS_MIDTRANS_SANDBOX_SERVER_KEY='test-server',SMS_MIDTRANS_SANDBOX_SIGNATURE_KEY='test-signature')
assert c.post(b+'checkout',json=body,headers=H['admin_unit']).status_code==404
r=c.post(b+'checkout',json=body,headers=H['parent']);assert r.status_code==200,r.text
order=r.json()['order_id'];assert r.json()['posts_to_ledger'] is False
assert c.post(b+'checkout',json=body,headers=H['parent']).json()['order_id']==order
assert len(calls)==1 and set(calls[0][2])=={'transaction_details'}
assert c.post(b+'checkout',json=body|{'amount':1},headers=H['parent']).status_code==409
assert c.post(b+'orders/'+order+'/reconcile',headers=H['admin_unit']).status_code==404
n={'order_id':order,'status_code':'200','gross_amount':'50000.00','signature_key':'0'*128}
assert c.post(b+'webhook',json=n).status_code==403
n['signature_key']=hashlib.sha512((order+'200'+'50000.00'+'test-signature').encode()).hexdigest()
state['amount']='49999.00';assert c.post(b+'webhook',json=n).status_code==409
assert c.patch('/admin/units/1/operational-status',headers=H['admin'],json={'active':False}).status_code==200
before=len(calls)
assert c.post(b+'checkout',json=body,headers=H['admin']|{'Idempotency-Key':'blocked-order'}).status_code==409
assert len(calls)==before
state['amount']='50000.00';assert c.post(b+'webhook',json=n).json()['status']=='settled_test'
assert c.patch('/admin/units/1/operational-status',headers=H['admin'],json={'active':True}).status_code==200
r=c.post('/auth/login',json={'username':'parent','password':'secure-long-password'});assert r.status_code==200;H['parent']['Authorization']='Bearer '+r.json()['access_token']

assert c.post(b+'webhook',json=n).json()['status']=='settled_test'
state['status']='pending';assert c.post(b+'orders/'+order+'/reconcile',headers=H['parent']).json()['status']=='settled_test'
assert c.get(b+'orders',headers=H['admin_unit']).json()==[]
assert c.get(b+'orders/'+order+'/receipt.pdf',headers=H['parent']).content.startswith(b'%PDF')
assert c.get(b+'orders/'+order+'/receipt.pdf',headers=H['admin_unit']).status_code==404
for channel,expected in [('va','bank_transfer'),('qris','other_qris')]:
 h=H['parent']|{'Idempotency-Key':'channel-'+channel}
 r=c.post(b+'checkout',json=body|{'channel':channel},headers=h);assert r.status_code==200,r.text
 assert calls[-1][2]['enabled_payments']==[expected]
 oid=r.json()['order_id'];assert c.get(b+'orders/'+oid+'/receipt.pdf',headers=h).status_code==409
 assert c.post(b+'checkout',json=body,headers=h).status_code==409
 state['status']='expire';assert c.post(b+'orders/'+oid+'/reconcile',headers=h).json()['status']=='expired_test'
with conn() as db:
 assert db.execute('SELECT COUNT(*) FROM payments').fetchone()[0]==0
 assert db.execute('SELECT COUNT(*) FROM finance_sandbox_events WHERE order_id=?',(order,)).fetchone()[0]==1
'''
    env=dict(os.environ,SMS_DB=str(tmp_path/'gateway.db'));env.pop('SMS_FINANCE_SANDBOX_ENABLED',None)
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=env,capture_output=True,text=True)
    assert p.returncode==0,p.stdout+p.stderr
