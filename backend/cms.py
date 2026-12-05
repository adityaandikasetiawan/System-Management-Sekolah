"""Baituljannah per-unit page builder. Drafts never served publicly."""
import json, sqlite3, re, base64, io
from PIL import Image, ImageOps
from fastapi.responses import Response
from typing import Optional, Literal
from fastapi import HTTPException, Header
from pydantic import BaseModel, Field

class Block(BaseModel):
 type:Literal['hero','text','features','gallery','cta','faq','profile','programs','facilities','news','contact']
 layout:Literal['default','compact','wide']='default'
 heading:str=Field(default='',max_length=160)
 body:str=Field(default='',max_length=6000)
 image_url:str=Field(default='',max_length=500)
 items:list[str]=Field(default_factory=list,max_length=20)
 button_label:str=Field(default='',max_length=80)
 button_url:str=Field(default='',max_length=500)
class Page(BaseModel):
 title:str=Field(min_length=2,max_length=160)
 slug:str=Field(pattern=r'^[a-z0-9-]{2,70}$')
 description:str=Field(default='',max_length=500)
 theme_color:str=Field(default='#2563eb',pattern=r'^#[0-9a-fA-F]{6}$')
 blocks:list[Block]=Field(default_factory=list,max_length=30)
class MediaUpload(BaseModel):
 name:str=Field(min_length=1,max_length=120)
 content:str=Field(max_length=2800000)
class Status(BaseModel):status:Literal['draft','published']

def register(app,conn,actor,require,audit,now):
 with conn() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS cms_pages(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL,slug TEXT NOT NULL,title TEXT NOT NULL,description TEXT NOT NULL DEFAULT '',theme_color TEXT NOT NULL DEFAULT '#315f73',blocks_json TEXT NOT NULL DEFAULT '[]',status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','published')),created_by INTEGER NOT NULL,updated_at TEXT NOT NULL,UNIQUE(unit_id,slug));CREATE INDEX IF NOT EXISTS idx_cms_pages_public ON cms_pages(unit_id,status);''')
  c.executescript("""CREATE TABLE IF NOT EXISTS cms_publications(page_id INTEGER PRIMARY KEY REFERENCES cms_pages(id),unit_id INTEGER NOT NULL,slug TEXT NOT NULL,payload TEXT NOT NULL,UNIQUE(unit_id,slug)); CREATE TABLE IF NOT EXISTS cms_revisions(id INTEGER PRIMARY KEY,page_id INTEGER NOT NULL REFERENCES cms_pages(id),unit_id INTEGER NOT NULL,payload TEXT NOT NULL,action TEXT NOT NULL,actor_id INTEGER NOT NULL,created_at TEXT NOT NULL);""")
  for r in c.execute("SELECT * FROM cms_pages WHERE status='published'").fetchall():
   d=dict(r);d['blocks']=json.loads(d.pop('blocks_json'));c.execute('INSERT OR IGNORE INTO cms_publications VALUES(?,?,?,?)',(r['id'],r['unit_id'],r['slug'],json.dumps(d)))
  c.execute("CREATE TABLE IF NOT EXISTS cms_media(id INTEGER PRIMARY KEY AUTOINCREMENT,unit_id INTEGER NOT NULL REFERENCES units(id),name TEXT NOT NULL,mime TEXT NOT NULL,data BLOB NOT NULL,created_at TEXT NOT NULL,created_by INTEGER NOT NULL)")
 def guard(auth,unit_id):
  u=require(auth,['admin','admin_unit'])
  if u['role']!='admin' and u['unit_id']!=unit_id:raise HTTPException(403,'Unit access denied')
  return u
 def media_url(unit_id,mid):return f'/public/cms-media/{unit_id}/{mid}'
 def references(blocks,url):
  return any(b.get('image_url')==url or b.get('button_url')==url for b in blocks)
 def check_media(c,unit_id,blocks):
  for b in blocks:
   for url in (b.image_url,b.button_url):
    if '/public/cms-media/' not in url:continue
    m=re.fullmatch(r'/public/cms-media/(\d+)/(\d+)',url)
    if not m or int(m[1])!=unit_id or not c.execute('SELECT 1 FROM cms_media WHERE unit_id=? AND id=?',(unit_id,int(m[2]))).fetchone():raise HTTPException(422,'Invalid media reference')
 def site_media_ref(c,unit_id,mid,public=False):
  r=c.execute("SELECT payload FROM cms_site_settings WHERE unit_id=?",(unit_id,)).fetchone()
  if r and mid in (json.loads(r[0]).get("logo_id"),json.loads(r[0]).get("favicon_id")):return True
  tables=["cms_article_publications"] if public else ["cms_article_publications","cms_articles"]
  return any(json.loads(r[0]).get("thumbnail_id")==mid for t in tables for r in c.execute(f"SELECT payload FROM {t} WHERE unit_id=?",(unit_id,)))
 def page_dict(row):
  d=dict(row);d['blocks']=json.loads(d.pop('blocks_json'));return d
 def snapshot(c,page_id,u,action):
  r=c.execute('SELECT * FROM cms_pages WHERE id=?',(page_id,)).fetchone();d=page_dict(r)
  c.execute('INSERT INTO cms_revisions(page_id,unit_id,payload,action,actor_id,created_at) VALUES(?,?,?,?,?,?)',(page_id,r['unit_id'],json.dumps(d),action,u['id'],now()));return d
 def check_unit(c,unit_id):
  if not c.execute('SELECT 1 FROM units WHERE id=?',(unit_id,)).fetchone():raise HTTPException(404,'Unit not found')
 @app.get('/cms/units/{unit_id}/pages')
 def cms_list(unit_id:int,authorization:Optional[str]=Header(None)):
  guard(authorization,unit_id)
  with conn() as c:
   check_unit(c,unit_id)
   return [dict(page_dict(r),live=bool(r['live'])) for r in c.execute('SELECT p.*, EXISTS(SELECT 1 FROM cms_publications pub WHERE pub.page_id=p.id) AS live FROM cms_pages p WHERE unit_id=? ORDER BY updated_at DESC',(unit_id,))]
 @app.post('/cms/units/{unit_id}/pages',status_code=201)
 def cms_create(unit_id:int,data:Page,authorization:Optional[str]=Header(None)):
  u=guard(authorization,unit_id)
  with conn() as c:
   check_unit(c,unit_id)
   c.execute("BEGIN IMMEDIATE");check_media(c,unit_id,data.blocks)
   try:r=c.execute('INSERT INTO cms_pages(unit_id,slug,title,description,theme_color,blocks_json,created_by,updated_at) VALUES(?,?,?,?,?,?,?,?)',(unit_id,data.slug,data.title,data.description,data.theme_color,json.dumps([b.model_dump() for b in data.blocks]),u['id'],now()))
   except sqlite3.IntegrityError:raise HTTPException(409,'Page slug already exists')
   snapshot(c,r.lastrowid,u,'create');audit(c,u,'create','cms_page',r.lastrowid)
   return {'id':r.lastrowid,'status':'draft'}
 @app.put('/cms/units/{unit_id}/pages/{page_id}')
 def cms_update(unit_id:int,page_id:int,data:Page,authorization:Optional[str]=Header(None)):
  u=guard(authorization,unit_id)
  with conn() as c:
   c.execute("BEGIN IMMEDIATE");check_media(c,unit_id,data.blocks)
   try:r=c.execute('UPDATE cms_pages SET slug=?,title=?,description=?,theme_color=?,blocks_json=?,status=?,updated_at=? WHERE id=? AND unit_id=?',(data.slug,data.title,data.description,data.theme_color,json.dumps([b.model_dump() for b in data.blocks]),'draft',now(),page_id,unit_id))
   except sqlite3.IntegrityError:raise HTTPException(409,'Page slug already exists')
   if not r.rowcount:raise HTTPException(404,'Page not found')
   snapshot(c,page_id,u,'edit');audit(c,u,'edit_to_draft','cms_page',page_id)
  return {'id':page_id,'status':'draft'}
 @app.patch('/cms/units/{unit_id}/pages/{page_id}/status')
 def cms_status(unit_id:int,page_id:int,data:Status,authorization:Optional[str]=Header(None)):
  u=guard(authorization,unit_id)
  with conn() as c:
   r=c.execute('UPDATE cms_pages SET status=?,updated_at=? WHERE id=? AND unit_id=?',(data.status,now(),page_id,unit_id))
   if not r.rowcount:raise HTTPException(404,'Page not found')
   d=snapshot(c,page_id,u,data.status)
   if data.status=='published':
    try:c.execute('INSERT INTO cms_publications VALUES(?,?,?,?) ON CONFLICT(page_id) DO UPDATE SET slug=excluded.slug,payload=excluded.payload',(page_id,unit_id,d['slug'],json.dumps(d)))
    except sqlite3.IntegrityError:raise HTTPException(409,'Published slug already in use')
   else:c.execute('DELETE FROM cms_publications WHERE page_id=?',(page_id,))
   audit(c,u,data.status,'cms_page',page_id)
  return {'id':page_id,'status':data.status}
 @app.get('/public/units/{slug}/pages')
 def cms_public_list(slug:str):
  with conn() as c:
   u=c.execute('SELECT id FROM units WHERE slug=? AND published=1',(slug,)).fetchone()
   if not u:raise HTTPException(404,'Unit not found')
   return [{k:d[k] for k in ('slug','title','description')} for d in (json.loads(r['payload']) for r in c.execute('SELECT payload FROM cms_publications WHERE unit_id=? ORDER BY page_id',(u['id'],)))]
 @app.get('/public/units/{slug}/pages/{page_slug}')
 def cms_public_page(slug:str,page_slug:str):
  with conn() as c:
   r=c.execute("SELECT p.payload FROM cms_publications p JOIN units u ON u.id=p.unit_id WHERE u.slug=? AND u.published=1 AND p.slug=?",(slug,page_slug)).fetchone()
   if not r:raise HTTPException(404,'Page not found')
   d=json.loads(r['payload']);return {k:d[k] for k in ('slug','title','description','theme_color','blocks','status')}

 @app.get('/cms/units/{unit_id}/pages/{page_id}/revisions')
 def revisions(unit_id:int,page_id:int,authorization:Optional[str]=Header(None)):
  guard(authorization,unit_id)
  with conn() as c:
   if not c.execute('SELECT 1 FROM cms_pages WHERE id=? AND unit_id=?',(page_id,unit_id)).fetchone():raise HTTPException(404,'Page not found')
   return [dict(r) for r in c.execute('SELECT id,action,actor_id,created_at FROM cms_revisions WHERE page_id=? AND unit_id=? ORDER BY id DESC LIMIT 100',(page_id,unit_id))]

 @app.post('/cms/units/{unit_id}/pages/{page_id}/revisions/{rid}/restore')
 def restore(unit_id:int,page_id:int,rid:int,authorization:Optional[str]=Header(None)):
  u=guard(authorization,unit_id)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT payload FROM cms_revisions WHERE id=? AND page_id=? AND unit_id=?',(rid,page_id,unit_id)).fetchone()
   if not r:raise HTTPException(404,'Revision not found')
   data=Page.model_validate(json.loads(r[0]));check_media(c,unit_id,data.blocks)
   try:c.execute("UPDATE cms_pages SET slug=?,title=?,description=?,theme_color=?,blocks_json=?,status='draft',updated_at=? WHERE id=? AND unit_id=?",(data.slug,data.title,data.description,data.theme_color,json.dumps([b.model_dump() for b in data.blocks]),now(),page_id,unit_id))
   except sqlite3.IntegrityError:raise HTTPException(409,'Page slug already exists')
   snapshot(c,page_id,u,'restore');audit(c,u,'restore','cms_page',page_id)
  return {'id':page_id,'status':'draft'}
 @app.get('/cms/units/{unit_id}/media')
 def media_list(unit_id:int,authorization:Optional[str]=Header(None)):
  guard(authorization,unit_id)
  with conn() as c:
   return [dict(r,url=media_url(unit_id,r['id'])) for r in c.execute('SELECT id,name,mime,length(data) AS size,created_at FROM cms_media WHERE unit_id=? ORDER BY id DESC',(unit_id,))]
 @app.post('/cms/units/{unit_id}/media',status_code=201)
 def media_upload(unit_id:int,data:MediaUpload,authorization:Optional[str]=Header(None)):
  u=guard(authorization,unit_id)
  try:
   raw=base64.b64decode(data.content,validate=True)
   if len(raw)>2*1024*1024:raise ValueError()
   with Image.open(io.BytesIO(raw)) as im:
    if im.format not in ('JPEG','PNG') or im.width*im.height>12000000:raise ValueError()
    im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((2000,2000));out=io.BytesIO();im.save(out,format='JPEG',quality=85)
   blob=out.getvalue()
   if len(blob)>2*1024*1024:raise ValueError()
  except Exception:raise HTTPException(422,'Invalid JPEG/PNG image or size')
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');check_unit(c,unit_id)
   if c.execute('SELECT count(*) FROM cms_media WHERE unit_id=?',(unit_id,)).fetchone()[0]>=100:raise HTTPException(409,'Media limit reached')
   mid=c.execute('INSERT INTO cms_media(unit_id,name,mime,data,created_at,created_by) VALUES(?,?,?,?,?,?)',(unit_id,data.name,'image/jpeg',blob,now(),u['id'])).lastrowid
   audit(c,u,'upload','cms_media',mid)
  return {'id':mid,'url':media_url(unit_id,mid)}
 @app.get('/cms/units/{unit_id}/media/{mid}')
 def media_private(unit_id:int,mid:int,authorization:Optional[str]=Header(None)):
  guard(authorization,unit_id)
  with conn() as c:
   r=c.execute('SELECT data,mime FROM cms_media WHERE id=? AND unit_id=?',(mid,unit_id)).fetchone()
   if not r:raise HTTPException(404,'Media not found')
   return Response(r['data'],media_type=r['mime'])
 @app.get('/public/cms-media/{unit_id}/{mid}')
 def media_public(unit_id:int,mid:int):
  with conn() as c:
   r=c.execute('SELECT m.data,m.mime FROM cms_media m JOIN units u ON u.id=m.unit_id WHERE m.id=? AND m.unit_id=? AND u.published=1',(mid,unit_id)).fetchone()
   if not r or not (site_media_ref(c,unit_id,mid,True) or any(references(json.loads(p['payload'])['blocks'],media_url(unit_id,mid)) for p in c.execute('SELECT payload FROM cms_publications WHERE unit_id=?',(unit_id,)))):raise HTTPException(404,'Media not found')
   return Response(r['data'],media_type=r['mime'])
 @app.delete('/cms/units/{unit_id}/media/{mid}')
 def media_delete(unit_id:int,mid:int,authorization:Optional[str]=Header(None)):
  u=guard(authorization,unit_id);url=media_url(unit_id,mid)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE')
   if site_media_ref(c,unit_id,mid):raise HTTPException(409,'Media used by branding or article')
   for sql,key in [('SELECT blocks_json FROM cms_pages WHERE unit_id=?','blocks_json'),('SELECT payload FROM cms_publications WHERE unit_id=?','payload'),('SELECT payload FROM cms_revisions WHERE unit_id=?','payload')]:
    for r in c.execute(sql,(unit_id,)):
     d=json.loads(r[key]);bs=d if key=='blocks_json' else d['blocks']
     if references(bs,url):raise HTTPException(409,'Media used by page or revision')
   if not c.execute('DELETE FROM cms_media WHERE unit_id=? AND id=?',(unit_id,mid)).rowcount:raise HTTPException(404,'Media not found')
   audit(c,u,'delete','cms_media',mid)
  return {'deleted':True}
