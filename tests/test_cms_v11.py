import os,sys,tempfile,importlib
from pathlib import Path
from fastapi.testclient import TestClient

def test_cms_unit_isolation_and_publication():
 with tempfile.TemporaryDirectory() as d:
  os.environ['SMS_DB']=str(Path(d)/'test.db')
  os.environ['SMS_COOKIE_SECURE']='0'
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
  sys.modules.pop('main',None)
  m=importlib.import_module('main')
  with m.conn() as c:
   for unit in [(1,'Unit Satu','unit-satu'),(2,'Unit Dua','unit-dua')]:
    c.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',unit)
   c.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(1,'a',m.hash_pw('passwordpassword'),'admin_unit',1))
   c.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(2,'b',m.hash_pw('passwordpassword'),'admin_unit',2))
   c.execute('INSERT INTO sessions(token_hash,user_id,expires) VALUES(?,?,?)',(m.hashlib.sha256(b'token1').hexdigest(),1,'2099-01-01'))
  client=TestClient(m.app)
  body={'title':'Beranda Kami','slug':'beranda','blocks':[{'type':'hero','heading':'Halo Sekolah'}]}
  a={'Authorization':'Bearer token1'}
  assert client.post('/cms/units/2/pages',json=body,headers=a).status_code==403
  r=client.post('/cms/units/1/pages',json=body,headers=a);assert r.status_code==201,r.text
  pid=r.json()['id']
  assert client.get('/public/units/unit-satu/pages').json()==[]
  assert client.get('/public/units/unit-satu/pages/beranda').status_code==404
  assert client.patch(f'/cms/units/1/pages/{pid}/status',json={'status':'published'},headers=a).status_code==200
  assert len(client.get('/public/units/unit-satu/pages').json())==1
  assert client.get('/public/units/unit-satu/pages/beranda').json()['blocks'][0]['heading']=='Halo Sekolah'
  assert client.put(f'/cms/units/1/pages/{pid}',json={**body,'title':'Revisi'},headers=a).status_code==200
  assert client.get('/public/units/unit-satu/pages/beranda').json()['title']=='Beranda Kami'
  rev=f'/cms/units/1/pages/{pid}/revisions'
  assert len(client.get(rev,headers=a).json())==3
  assert client.get(f'/cms/units/2/pages/{pid}/revisions',headers=a).status_code==403
  assert client.patch(f'/cms/units/1/pages/{pid}/status',json={'status':'published'},headers=a).status_code==200
  assert client.get('/public/units/unit-satu/pages/beranda').json()['title']=='Revisi'
  assert client.patch(f'/cms/units/1/pages/{pid}/status',json={'status':'draft'},headers=a).status_code==200
  assert client.get('/public/units/unit-satu/pages/beranda').status_code==404
