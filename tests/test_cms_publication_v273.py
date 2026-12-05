import os,sys,tempfile,importlib,base64,io
from pathlib import Path
from fastapi.testclient import TestClient
from PIL import Image

def test_publication_restore_contact():
 with tempfile.TemporaryDirectory() as d:
  os.environ['SMS_DB']=str(Path(d)/'test.db');os.environ['SMS_COOKIE_SECURE']='0'
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'));sys.modules.pop('main',None);m=importlib.import_module('main')
  with m.conn() as c:
   for unit in [(1,'Unit Satu','unit-satu'),(2,'Unit Dua','unit-dua')]:c.execute('INSERT INTO units(id,name,slug,published) VALUES(?,?,?,1)',unit)
   for i in (1,2):
    c.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,str(i),m.hash_pw('passwordpassword'),'admin_unit',i));c.execute('INSERT INTO sessions(token_hash,user_id,expires) VALUES(?,?,?)',(m.hashlib.sha256(f'token{i}'.encode()).hexdigest(),i,'2099-01-01'))
  client=TestClient(m.app);a={'Authorization':'Bearer token1'};b={'Authorization':'Bearer token2'};buf=io.BytesIO();Image.new('RGB',(20,20),'blue').save(buf,format='PNG');data={'name':'test.png','content':base64.b64encode(buf.getvalue()).decode()};path='/cms/units/1/media'
  r=client.post(path,json=data,headers=a);assert r.status_code==201,r.text;mid=r.json()['id'];url=r.json()['url'];private=f'{path}/{mid}'
  settings='/cms/units/1/site-settings';article='/cms/units/1/articles';public='/public/units/unit-satu';body={'title':'Beranda Kami','slug':'beranda','blocks':[]}
  p=client.post('/cms/units/1/pages',json=body,headers=a);assert p.status_code==201,p.text;pid=p.json()['id']
  conf={'name':'Sekolah Baru','logo_id':mid,'favicon_id':mid,'menu':[{'label':'Beranda','page_slug':'beranda'}]}
  assert client.put(settings,json=conf,headers=b).status_code==403
  assert client.put('/cms/units/2/site-settings',json=conf,headers=b).status_code==422
  assert client.put(settings,json=conf,headers=a).status_code==200
  assert client.get(public+'/site-settings').json()['menu']==[]
  assert client.patch(f'/cms/units/1/pages/{pid}/status',json={'status':'published'},headers=a).status_code==200
  assert client.get(public+'/site-settings').json()['menu']==conf['menu']
  assert client.get(url).status_code==200
  assert client.delete(private,headers=a).status_code==409
  r=client.post(path,json=data,headers=a);thumb=r.json()['id'];thumburl=r.json()['url']
  news={'title':'Berita <script>alert(1)</script>','slug':'berita-satu','category':'Sekolah','body':'<script>bad()</script>','description':'Kegiatan siswa','thumbnail_id':thumb}
  r=client.post(article,json=news,headers=a);assert r.status_code==201,r.text;aid=r.json()['id']
  assert client.get(thumburl).status_code==404
  assert client.get(public+'/articles').json()==[]
  assert client.get(public+'/articles/berita-satu').status_code==404
  assert client.put(article+'/'+str(aid),json={**news,'status':'published'},headers=b).status_code==403
  assert client.put(article+'/'+str(aid),json={**news,'status':'published'},headers=a).status_code==200
  assert client.get(public+'/articles?q=Kegiatan').json()[0]['slug']=='berita-satu'
  assert client.get(thumburl).status_code==200
  os.environ['SMS_PUBLIC_ORIGIN']='https://school.example'
  try:
   res=client.get(public+'/articles/berita-satu');assert res.status_code==200,res.text;assert '<script>bad()' not in res.text and '&lt;script&gt;' in res.text and 'rel="canonical"' in res.text
   res=client.get('/public/sitemap.xml');assert res.status_code==200 and 'berita-satu' in res.text and '&amp;page=beranda' in res.text
  finally:os.environ.pop('SMS_PUBLIC_ORIGIN',None)
  assert client.put(article+'/'+str(aid),json={**news,'title':'Draft baru','thumbnail_id':None,'status':'draft'},headers=a).status_code==200
  assert client.get(public+'/articles').json()[0]['title']==news['title']
  assert client.get(thumburl).status_code==200
  assert client.delete(path+'/'+str(thumb),headers=a).status_code==409
  assert client.post(article+'/'+str(aid)+'/unpublish',headers=b).status_code==403
  assert client.post(article+'/'+str(aid)+'/unpublish',headers=a).status_code==200
  assert client.get(public+'/articles').json()==[]
  page=f'/cms/units/1/pages/{pid}'
  rev=client.get(page+'/revisions',headers=a).json()[-1]['id']
  assert client.put(page,json={**body,'title':'Draft baru'},headers=a).status_code==200
  assert client.post(page+f'/revisions/{rev}/restore',headers=b).status_code==403
  assert client.post(page+f'/revisions/{rev}/restore',headers=a).status_code==200
  assert client.get('/cms/units/1/pages',headers=a).json()[0]['title']==body['title']
  assert client.post(public+'/contact',json={'name':'Test User','email':'test@example.org','message':'Informasi sekolah'}).status_code==201
  inbox='/cms/units/1/contacts'
  assert client.get(inbox).status_code==401
  assert client.get(inbox,headers=b).status_code==403
  mid=client.get(inbox,headers=a).json()[0]['id']
  assert client.post(inbox+f'/{mid}/read',headers=a).status_code==200
  assert client.get(inbox,headers=a).json()[0]['read_at']
  assert client.delete(article+'/'+str(aid),headers=a).status_code==200
  assert client.get(thumburl).status_code==404
  assert client.delete(path+'/'+str(thumb),headers=a).status_code==200
