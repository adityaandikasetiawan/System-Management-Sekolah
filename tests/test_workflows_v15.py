import importlib,sys
from pathlib import Path
from fastapi.testclient import TestClient

def test_cross_module_workflows(tmp_path,monkeypatch):
 monkeypatch.setenv('SMS_DB',str(tmp_path/'school.db'))
 monkeypatch.setenv('SMS_BOOTSTRAP_KEY','local-test-key')
 backend=str(Path(__file__).resolve().parents[1]/'backend')
 sys.path.insert(0,backend)
 for name in ['main','cms','api_extensions','integrated_workflows']:
  sys.modules.pop(name,None)
 main=importlib.import_module('main')
 client=TestClient(main.app)
 r=client.post('/setup',params={'username':'root','password':'securepass12345'},headers={'X-Bootstrap-Key':'local-test-key'})
 assert r.status_code==200,r.text
 token=client.post('/auth/login',json={'username':'root','password':'securepass12345'}).json()['access_token']
 h={'Authorization':'Bearer '+token}
 # Public registration now requires a published unit (v0.37.3).
 with main.conn() as db:
  db.execute("INSERT INTO units(id,name,slug,published) VALUES(1,'Test School','test-school',1) ON CONFLICT(id) DO UPDATE SET published=1")
 response=client.post('/admissions',json={'name':'Siswa Baru','parent_phone':'081234567890','unit_id':1})
 assert response.status_code==200,response.text
 app=response.json()['application_id']
 assert client.post(f'/api/v1/admissions/{app}/enroll',json={'nis':'NIS001','class_name':'1A'},headers=h).status_code==409
 assert client.patch(f'/admissions/{app}',json={'status':'accepted'},headers=h).status_code==200
 enrolled=client.post(f'/api/v1/admissions/{app}/enroll',json={'nis':'NIS001','class_name':'1A'},headers=h)
 assert enrolled.status_code==201,enrolled.text
 sid=enrolled.json()['student_id']
 assert client.post(f'/api/v1/admissions/{app}/enroll',json={'nis':'NIS001','class_name':'1A'},headers=h).json()['already_enrolled']
 payload={'unit_id':1,'class_name':'1A','period':'2026-11','amount':150000,'due_date':'2026-11-30'}
 assert client.post('/api/v1/finance/invoices/bulk',json=payload,headers=h).json()['created']==1
 assert client.post('/api/v1/finance/invoices/bulk',json=payload,headers=h).json()['created']==0
 overview=client.get(f'/api/v1/students/{sid}/overview',headers=h)
 assert overview.status_code==200 and overview.json()['invoices'][0]['balance']==150000
 summary=client.get('/api/v1/units/1/operations-summary',headers=h)
 assert summary.status_code==200 and summary.json()['outstanding']==150000
 assert client.get('/api/v1/units/1/operations-summary').status_code==401
