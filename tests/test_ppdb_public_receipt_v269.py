import os,subprocess,sys
from pathlib import Path

def test_public_receipt_v269(tmp_path):
    script=r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
from ppdb_v26 import today
from academic_roster import historical_class
c=TestClient(app); d=today();year=d[:4]
with conn() as db:
 for i in (1,2):
  db.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',(i,'Unit '+str(i),'unit-'+str(i)))
  db.execute('INSERT INTO academic_years(id,unit_id,name,starts,ends,active) VALUES(?,?,?,?,?,1)',(i,i,year,year+'-01-01',year+'-12-31'))
  db.execute('INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(?,?,?,?)',(i,i,'A',year))
 for i,role,unit in [(1,'admin',1),(2,'admin_unit',2),(3,'tu',1)]:
  db.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,role,hash_pw('secure-long-password'),role,unit))
H={}
for role in ('admin','admin_unit','tu'):
 r=c.post('/auth/login',json={'username':role,'password':'secure-long-password'});assert r.status_code==200,r.text
 H[role]={'Authorization':'Bearer '+r.json()['access_token']}
b='/api/v1/ppdb/'; period={'unit_id':1,'year_id':1,'name':'Gelombang 1','starts':d,'ends':d}
assert c.post(b+'periods',json=period,headers=H['admin_unit']).status_code==403
assert c.post(b+'periods',json=period|{'year_id':2},headers=H['admin']).status_code==422
r=c.post(b+'periods',json=period,headers=H['admin']);assert r.status_code==200,r.text
pid=r.json()['id'];assert c.get(b+'public/periods').json()[0]['id']==pid
assert c.put(b+'periods/'+str(pid)+'/quota',json={'capacity':1},headers=H['admin_unit']).status_code==403
assert c.put(b+'periods/'+str(pid)+'/quota',json={'capacity':1},headers=H['admin']).status_code==200
assert c.put(b+'periods/'+str(pid)+'/registration-fee',headers=H['admin_unit'],json={'amount':750000,'due':d}).status_code==403
assert c.put(b+'periods/'+str(pid)+'/registration-fee',headers=H['admin'],json={'amount':750000,'due':d}).status_code==200
p={'period_id':pid,'name':'Synthetic applicant','parent_phone':'081234567890','consent':True}
req=b+'periods/'+str(pid)+'/requirements';crit=b+'periods/'+str(pid)+'/criteria'
r=c.post(req,headers=H['admin'],json={'name':'Test document','required':True});assert r.status_code==200,r.text
rid=r.json()['id'];assert c.post(req,headers=H['admin_unit'],json={'name':'Other'}).status_code==403
r=c.post(crit,headers=H['admin'],json={'name':'Interview','weight':60});assert r.status_code==200,r.text
k1=r.json()['id'];r=c.post(crit,headers=H['admin'],json={'name':'Exam','weight':40});k2=r.json()['id']
assert c.post(crit,headers=H['admin'],json={'name':'Extra','weight':1}).status_code==422
r=c.post(b+'public/applications',json=p);assert r.status_code==201,r.text
aid=r.json()['application_id'];code=r.json()['tracking_code'];path=b+'applications/'+str(aid);pub=b+'public/applications/'+str(aid)+'/documents';upload=pub+'/'+str(rid)
assert c.post(b+'public/applications',json=p|{'name':'  SYNTHETIC  applicant ','parent_phone':'6281234567890'}).status_code==409
assert c.post(pub,json={'tracking_code':'A'*43}).status_code==404
assert c.post(pub,json={'tracking_code':code}).json()[0]['status']=='missing'
verify={'action':'verify','reason':'review complete','documents_verified':True}
assert c.post(path+'/review',json=verify,headers=H['tu']).status_code==409
from PIL import Image
from io import BytesIO
buf=BytesIO();Image.new('RGB',(50,50),'white').save(buf,format='PNG');raw=buf.getvalue();head={'X-Tracking-Code':code}
assert c.put(upload,content=raw,headers={'X-Tracking-Code':'A'*43}).status_code==404
assert c.put(upload,content=b'not image',headers=head).status_code==422
assert c.put(upload,content=b'x'*(2*1024*1024+1),headers=head).status_code==413
r=c.put(upload,content=raw,headers=head);assert r.status_code==200,r.text
did=r.json()['id'];doc=b+'documents/'+str(did)
assert c.get(doc+'/image').status_code==401
assert c.get(doc+'/image',headers=H['admin_unit']).status_code==403
assert c.get(doc+'/image',headers=H['tu']).headers['content-type']=='image/jpeg'
assert c.put(upload,content=raw,headers=head).status_code==409
assert c.post(doc+'/decision',headers=H['tu'],json={'decision':'rejected','reason':'Unreadable image'}).status_code==200
r=c.put(upload,content=raw,headers=head);assert r.status_code==200,r.text
assert c.post(b+'documents/'+str(r.json()['id'])+'/decision',headers=H['tu'],json={'decision':'approved','reason':'Checked document'}).status_code==200
assert c.post(path+'/review',headers=H['tu'],json=verify).status_code==200
accept={'action':'accept','reason':'Selection completed'}
assert c.post(path+'/review',headers=H['admin'],json=accept).status_code==409
assert c.put(path+'/score',headers=H['tu'],json={'criterion_id':k1,'score':80}).status_code==200
assert c.put(path+'/score',headers=H['tu'],json={'criterion_id':k2,'score':95}).status_code==200
rank=b+'periods/'+str(pid)+'/ranking'
assert c.get(rank,headers=H['admin_unit']).status_code==403
assert c.get(rank,headers=H['tu']).json()[0]['score']==86
assert c.post(path+'/review',headers=H['admin'],json=accept).status_code==200
assert c.put(path+'/score',headers=H['tu'],json={'criterion_id':k2,'score':0}).status_code==409
assert c.post(path+'/enroll',headers=H['admin'],json={'class_id':1,'nis':'N001'}).status_code==409
reg=b+'public/applications/'+str(aid)+'/registration'
assert c.post(reg,json={'tracking_code':'A'*43}).status_code==404
assert c.post(reg,json={'tracking_code':code}).json()['bill']['amount']==750000
assert c.get(path+'/registration',headers=H['admin_unit']).status_code==403
proof=reg+'-proof';r=c.put(proof,content=raw,headers=head|{'X-Payment-Reference':'BANK-TEST-001'});assert r.status_code==200,r.text
pid2=r.json()['id'];dec=b+'registration-payments/'+str(pid2)+'/decision'
assert c.post(dec,headers=H['admin_unit'],json={'decision':'approved','reason':'Bank checked','confirmed_amount':750000}).status_code==403
assert c.post(dec,headers=H['admin'],json={'decision':'approved','reason':'Wrong amount','confirmed_amount':1}).status_code==422
assert c.post(dec,headers=H['admin'],json={'decision':'approved','reason':'Bank checked','confirmed_amount':750000}).status_code==200
pdf=b+'registration-payments/'+str(pid2)+'/receipt.pdf'
assert c.get(pdf,headers=H['admin']).content.startswith(b'%PDF')
assert c.get(pdf,headers=H['admin_unit']).status_code==403
pubpdf=b+'public/applications/'+str(aid)+'/registration-payments/'+str(pid2)+'/receipt.pdf'
assert c.post(pubpdf,json={'tracking_code':'A'*43}).status_code==404
r=c.post(pubpdf,json={'tracking_code':code});assert r.status_code==200 and r.content.startswith(b'%PDF'),r.text
assert c.post(pubpdf.replace('/'+str(pid2)+'/receipt.pdf','/99999/receipt.pdf'),json={'tracking_code':code}).status_code==404

assert c.get(b+'registration-receipts',headers=H['admin']).json()[0]['payment_id'] is None
assert c.post(path+'/enroll',headers=H['admin'],json={'class_id':1,'nis':'N001'}).status_code==200
assert c.post(path+'/enroll',headers=H['admin'],json={'class_id':1,'nis':'N001'}).json()['already_enrolled']
with conn() as db:
 assert db.execute('SELECT COUNT(*) FROM payments').fetchone()[0]==1
 assert db.execute('SELECT SUM(amount) FROM finance_movements').fetchone()[0]==750000
 assert db.execute('SELECT amount FROM invoices').fetchone()[0]==750000
 assert db.execute('SELECT payment_id FROM ppdb_registration_payments').fetchone()[0] is not None
with conn() as db:
 assert db.execute('SELECT COUNT(*) FROM ppdb_documents').fetchone()[0]==2
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
'''
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1]/'backend',env=dict(os.environ,SMS_DB=str(tmp_path/'ppdb.db')),capture_output=True,text=True)
    assert p.returncode==0,p.stdout+p.stderr
