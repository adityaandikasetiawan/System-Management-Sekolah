import os,sys,tempfile,importlib,base64,io
from pathlib import Path
from fastapi.testclient import TestClient
from PIL import Image

def test_media_lifecycle():
 with tempfile.TemporaryDirectory() as d:
  os.environ['SMS_DB']=str(Path(d)/'test.db');os.environ['SMS_COOKIE_SECURE']='0'
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'));sys.modules.pop('main',None);m=importlib.import_module('main')
  with m.conn() as c:
   for unit in [(1,'Unit Satu','unit-satu'),(2,'Unit Dua','unit-dua')]:c.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',unit)
   for i in (1,2):
    c.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,str(i),m.hash_pw('passwordpassword'),'admin_unit',i));c.execute('INSERT INTO sessions(token_hash,user_id,expires) VALUES(?,?,?)',(m.hashlib.sha256(f'token{i}'.encode()).hexdigest(),i,'2099-01-01'))
  client=TestClient(m.app);a={'Authorization':'Bearer token1'};b={'Authorization':'Bearer token2'};buf=io.BytesIO();Image.new('RGB',(20,20),'blue').save(buf,format='PNG');data={'name':'test.png','content':base64.b64encode(buf.getvalue()).decode()};path='/cms/units/1/media'
  assert client.post(path,json=data,headers=b).status_code==403
  assert client.post(path,json={**data,'content':'invalid'},headers=a).status_code==422
  r=client.post(path,json=data,headers=a);assert r.status_code==201,r.text;mid=r.json()['id'];url=r.json()['url'];private=f'{path}/{mid}'
  assert client.get(private,headers=a).headers['content-type']=='image/jpeg'
  assert client.get(private,headers=b).status_code==403
  assert client.get(private).status_code==401
  assert client.get(url).status_code==404
  body={'title':'Beranda Kami','slug':'beranda','blocks':[{'type':'hero','heading':'Halo','image_url':url,'layout':'wide'}]}
  assert client.post('/cms/units/2/pages',json=body,headers=b).status_code==422
  r=client.post('/cms/units/1/pages',json=body,headers=a);assert r.status_code==201,r.text;pid=r.json()['id'];page=f'/cms/units/1/pages/{pid}'
  assert client.delete(private,headers=a).status_code==409
  assert client.get(url).status_code==404
  assert client.patch(page+'/status',json={'status':'published'},headers=a).status_code==200
  assert client.get(url).status_code==200
  assert client.get('/public/units/unit-satu/pages/beranda').json()['blocks'][0]['layout']=='wide'
  assert client.put(page,json={**body,'blocks':[]},headers=a).status_code==200
  assert client.get(url).status_code==200
  assert client.patch(page+'/status',json={'status':'draft'},headers=a).status_code==200
  assert client.get(url).status_code==404
  assert client.delete(private,headers=a).status_code==409
  r=client.post(path,json=data,headers=a);assert r.status_code==201
  assert client.delete(path+'/'+str(r.json()['id']),headers=a).status_code==200
