import importlib,sys
from pathlib import Path
from fastapi.testclient import TestClient

def test_school_services_integrity_and_access(tmp_path,monkeypatch):
 monkeypatch.setenv('SMS_DB',str(tmp_path/'school.db'))
 monkeypatch.setenv('SMS_BOOTSTRAP_KEY','local-test-key')
 backend=str(Path(__file__).resolve().parents[1]/'backend')
 sys.path.insert(0,backend)
 for name in ['main','cms','api_extensions','integrated_workflows','school_services']:
  sys.modules.pop(name,None)
 main=importlib.import_module('main');client=TestClient(main.app)
 assert client.post('/setup',params={'username':'root','password':'securepass12345'},headers={'X-Bootstrap-Key':'local-test-key'}).status_code==200
 token=client.post('/auth/login',json={'username':'root','password':'securepass12345'}).json()['access_token'];h={'Authorization':'Bearer '+token}
 with main.conn() as db:db.execute("INSERT OR IGNORE INTO units(id,name,slug) VALUES(1,'Unit One','unit-one')")
 assert client.post('/api/v1/library/books',json={'title':'Aljabar','stock':1,'unit_id':1},headers=h).status_code==201
 book=client.get('/api/v1/library/books',headers=h).json()[0]['id']
 sid=client.post('/students',json={'nis':'ST-16','name':'Siswa','class_name':'1A','parent_phone':'081234567890','unit_id':1},headers=h).json()['id']
 loan=client.post('/api/v1/library/loans',json={'book_id':book,'student_id':sid,'due_date':'2026-12-01'},headers=h)
 assert loan.status_code==201,loan.text
 assert client.post('/api/v1/library/loans',json={'book_id':book,'student_id':sid,'due_date':'2026-12-01'},headers=h).status_code==409
 loan_id=loan.json()['id']
 assert client.post(f'/api/v1/library/loans/{loan_id}/return',json={'returned_at':'2026-11-30','fine':0},headers=h).status_code==200
 assert client.post(f'/api/v1/library/loans/{loan_id}/return',json={'returned_at':'2026-11-30','fine':0},headers=h).status_code==409
 year=client.post('/api/v1/academic/years?unit_id=1',json={'name':'2026/2027','starts':'2026-07-01','ends':'2027-06-30'},headers=h)
 assert year.status_code==201,year.text
 assert client.post(f"/api/v1/academic/years/{year.json()['id']}/activate",headers=h).status_code==200
 with main.conn() as db:
  db.execute("INSERT INTO academic_classes(unit_id,name,school_year) VALUES(1,'1A','2026/2027')")
  db.execute("INSERT INTO academic_classes(unit_id,name,school_year) VALUES(1,'2A','2027/2028')")
  db.execute("INSERT INTO academic_years(unit_id,name,starts,ends) VALUES(1,'2027/2028','2027-07-01','2028-06-30')")
 assert client.post('/api/v1/academic/student-cycle',json={'student_id':sid,'action':'promote','target_class':'2A','target_year':'2027/2028'},headers=h).status_code==200
 with main.conn() as db:
  assert db.execute('SELECT COUNT(*) FROM academic_memberships WHERE student_id=?',(sid,)).fetchone()[0]==2
  for i,action in [(101,'graduate'),(102,'transfer_out')]:
   db.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(?,?,'Student','1A','081234567890',1)",(i,str(i)))
 for i,action in [(101,'graduate'),(102,'transfer_out')]:
  edit={'name':'Student','class_name':'1A','parent_phone':'081234567890'}
  for status in ('graduated','transferred','alumni'):
   assert client.patch(f'/api/v1/students/{i}',json={**edit,'status':status},headers=h).status_code==409
  assert client.post('/api/v1/academic/student-cycle',json={'student_id':i,'action':action},headers=h).status_code==422
  with main.conn() as db:db.execute('UPDATE units SET operational_active=0 WHERE id=1')
  assert client.post('/api/v1/academic/student-cycle',json={'student_id':i,'action':action,'note':'Approved exit'},headers=h).status_code==409
  with main.conn() as db:db.execute('UPDATE units SET operational_active=1 WHERE id=1')
  assert client.post('/api/v1/academic/student-cycle',json={'student_id':i,'action':action,'note':'Approved exit'},headers=h).status_code==200
  hist=client.get('/api/v1/academic/membership-history/'+str(i),headers=h).json()
  assert hist[-1]['action']==action
  assert hist[-1]['reason']=='Approved exit'
  assert client.get(f'/api/v1/students/{i}',headers=h).json()['status']==('alumni' if action=='graduate' else 'inactive')
  assert client.patch(f'/api/v1/students/{i}',json=edit,headers=h).status_code==200
  assert client.post('/api/v1/academic/student-cycle',json={'student_id':i,'action':action,'note':'Repeat'},headers=h).status_code==409

 assert client.post('/api/v1/academic/student-cycle',json={'student_id':sid,'action':'promote','target_class':'3A'},headers=h).status_code==409
 assert client.post('/api/v1/student-affairs/incidents',json={'student_id':sid,'description':'Terlambat','points':2},headers=h).status_code==201
 assert client.get(f'/api/v1/student-affairs/students/{sid}/incidents',headers=h).json()['total_points']==2
 assert client.post('/api/v1/calendar/events',json={'unit_id':1,'title':'Ujian','event_date':'2026-12-10'},headers=h).status_code==201
 assert client.post('/api/v1/announcements',json={'unit_id':1,'title':'Libur','body':'Info','published':True},headers=h).status_code==201
 assert client.get('/api/v1/announcements',headers=h).status_code==200
 assert client.get('/api/v1/library/books').status_code==401
