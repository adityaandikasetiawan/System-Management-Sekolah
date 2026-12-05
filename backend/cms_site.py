"""Unit branding, navigation and news; public routes expose only published content."""
import json, re, os, html
from typing import Optional, Literal
from urllib.parse import urlsplit, urlencode
from fastapi import Header, HTTPException
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

class Menu(BaseModel):
 label:str=Field(min_length=1,max_length=80)
 page_slug:str=Field(pattern=r'^[a-z0-9-]{2,70}$')
class Theme(BaseModel):
 name:str=Field(default='',max_length=160)
 primary:str=Field(default='#2563eb',pattern=r'^#[0-9a-fA-F]{6}$')
 secondary:str=Field(default='#ffffff',pattern=r'^#[0-9a-fA-F]{6}$')
 logo_id:int|None=None
 favicon_id:int|None=None
 contact:str=Field(default='',max_length=500)
 menu:list[Menu]=Field(default_factory=list,max_length=30)
class Contact(BaseModel):
 name:str=Field(min_length=2,max_length=100)
 email:str=Field(min_length=3,max_length=160,pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
 message:str=Field(min_length=5,max_length=2000)

class Article(BaseModel):
 slug:str=Field(pattern=r'^[a-z0-9-]{2,70}$')
 title:str=Field(min_length=2,max_length=160)
 category:str=Field(min_length=1,max_length=80)
 body:str=Field(min_length=1,max_length=20000)
 description:str=Field(default='',max_length=500)
 thumbnail_id:int|None=None
 status:Literal['draft','published']='draft'

def register(app,conn,require,audit,now):
 with conn() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS cms_site_settings(unit_id INTEGER PRIMARY KEY REFERENCES units(id),payload TEXT NOT NULL); CREATE TABLE IF NOT EXISTS cms_articles(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),slug TEXT NOT NULL,payload TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('draft','published')),updated_at TEXT NOT NULL,UNIQUE(unit_id,slug));''')
  c.executescript("""CREATE TABLE IF NOT EXISTS cms_article_publications(id INTEGER PRIMARY KEY REFERENCES cms_articles(id) ON DELETE CASCADE,unit_id INTEGER NOT NULL,slug TEXT NOT NULL,payload TEXT NOT NULL,UNIQUE(unit_id,slug)); CREATE TABLE IF NOT EXISTS cms_contact_messages(id INTEGER PRIMARY KEY,unit_id INTEGER NOT NULL REFERENCES units(id),name TEXT NOT NULL,email TEXT NOT NULL,message TEXT NOT NULL,created_at TEXT NOT NULL,read_at TEXT);""")
  c.execute("INSERT OR IGNORE INTO cms_article_publications SELECT id,unit_id,slug,payload FROM cms_articles WHERE status='published'")
 def publish(c,uid,aid,data):
  if data.status=='published':
   if c.execute('SELECT 1 FROM cms_article_publications WHERE unit_id=? AND slug=? AND id<>?',(uid,data.slug,aid)).fetchone():raise HTTPException(409,'Published slug already in use')
   c.execute('INSERT INTO cms_article_publications VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET slug=excluded.slug,payload=excluded.payload',(aid,uid,data.slug,data.model_dump_json()))
 def guard(auth,uid):
  u=require(auth,['admin','admin_unit'])
  if u['role']!='admin' and u['unit_id']!=uid:raise HTTPException(403,'Unit access denied')
  return u
 def unit(c,uid):
  r=c.execute('SELECT id,name,slug FROM units WHERE id=?',(uid,)).fetchone()
  if not r:raise HTTPException(404,'Unit not found')
  return r
 def public_unit(c,slug):
  r=c.execute('SELECT id,name,slug FROM units WHERE slug=? AND published=1',(slug,)).fetchone()
  if not r:raise HTTPException(404,'Unit not found')
  return r
 def media(c,uid,mid):
  if mid is not None and not c.execute('SELECT 1 FROM cms_media WHERE id=? AND unit_id=?',(mid,uid)).fetchone():raise HTTPException(422,'Invalid unit media')
 def settings(c,uid):
  r=c.execute('SELECT payload FROM cms_site_settings WHERE unit_id=?',(uid,)).fetchone()
  return json.loads(r[0]) if r else Theme().model_dump()
 def pub_settings(c,uid):
  d=settings(c,uid); live={r[0] for r in c.execute('SELECT slug FROM cms_publications WHERE unit_id=?',(uid,))};d['menu']=[m for m in d['menu'] if m['page_slug'] in live];return d
 @app.get('/cms/units/{uid}/site-settings')
 def get_settings(uid:int,authorization:Optional[str]=Header(None)):
  guard(authorization,uid)
  with conn() as c:unit(c,uid);return settings(c,uid)
 @app.put('/cms/units/{uid}/site-settings')
 def put_settings(uid:int,data:Theme,authorization:Optional[str]=Header(None)):
  u=guard(authorization,uid)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');unit(c,uid);media(c,uid,data.logo_id);media(c,uid,data.favicon_id)
   for m in data.menu:
    if not c.execute('SELECT 1 FROM cms_pages WHERE unit_id=? AND slug=?',(uid,m.page_slug)).fetchone():raise HTTPException(422,'Menu page not found')
   c.execute('INSERT INTO cms_site_settings VALUES(?,?) ON CONFLICT(unit_id) DO UPDATE SET payload=excluded.payload',(uid,data.model_dump_json()));audit(c,u,'update','cms_site_settings',uid)
  return data
 @app.get('/public/units/{slug}/site-settings')
 def site_public(slug:str):
  with conn() as c:return pub_settings(c,public_unit(c,slug)['id'])
 @app.get('/cms/units/{uid}/articles')
 def articles(uid:int,authorization:Optional[str]=Header(None)):
  guard(authorization,uid)
  with conn() as c:return [dict(json.loads(r['payload']),id=r['id']) for r in c.execute('SELECT * FROM cms_articles WHERE unit_id=? ORDER BY id DESC',(uid,))]
 @app.post('/cms/units/{uid}/articles',status_code=201)
 def create(uid:int,data:Article,authorization:Optional[str]=Header(None)):
  u=guard(authorization,uid)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');unit(c,uid);media(c,uid,data.thumbnail_id)
   if c.execute('SELECT 1 FROM cms_articles WHERE unit_id=? AND slug=?',(uid,data.slug)).fetchone():raise HTTPException(409,'Article slug exists')
   aid=c.execute('INSERT INTO cms_articles(unit_id,slug,payload,status,updated_at) VALUES(?,?,?,?,?)',(uid,data.slug,data.model_dump_json(),data.status,now())).lastrowid;publish(c,uid,aid,data);audit(c,u,'create','cms_article',aid)
  return {'id':aid}
 @app.put('/cms/units/{uid}/articles/{aid}')
 def update(uid:int,aid:int,data:Article,authorization:Optional[str]=Header(None)):
  u=guard(authorization,uid)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');media(c,uid,data.thumbnail_id)
   if c.execute('SELECT 1 FROM cms_articles WHERE unit_id=? AND slug=? AND id<>?',(uid,data.slug,aid)).fetchone():raise HTTPException(409,'Article slug exists')
   if not c.execute('UPDATE cms_articles SET slug=?,payload=?,status=?,updated_at=? WHERE unit_id=? AND id=?',(data.slug,data.model_dump_json(),data.status,now(),uid,aid)).rowcount:raise HTTPException(404,'Article not found')
   publish(c,uid,aid,data);audit(c,u,'update','cms_article',aid)
  return {'id':aid}
 @app.delete('/cms/units/{uid}/articles/{aid}')
 def delete(uid:int,aid:int,authorization:Optional[str]=Header(None)):
  u=guard(authorization,uid)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');c.execute('DELETE FROM cms_article_publications WHERE id=? AND unit_id=?',(aid,uid))
   if not c.execute('DELETE FROM cms_articles WHERE id=? AND unit_id=?',(aid,uid)).rowcount:raise HTTPException(404,'Article not found')
   audit(c,u,'delete','cms_article',aid)
  return {'deleted':True}
 @app.get('/public/units/{slug}/articles')
 def article_list(slug:str,q:str='',category:str=''):
  if len(q)>100 or len(category)>80:raise HTTPException(422,'Invalid filter')
  with conn() as c:
   uid=public_unit(c,slug)['id'];items=[]
   for r in c.execute("SELECT payload FROM cms_article_publications WHERE unit_id=? ORDER BY id DESC",(uid,)):
    d=json.loads(r[0]);
    if q.casefold() not in (d['title']+' '+d['description']).casefold() or (category and d['category']!=category):continue
    items.append({k:d[k] for k in ('slug','title','category','description','thumbnail_id')})
   return items[:100]
 @app.get('/public/units/{slug}/articles/{article_slug}',response_class=HTMLResponse)
 def article_page(slug:str,article_slug:str):
  with conn() as c:
   u=public_unit(c,slug);r=c.execute("SELECT payload FROM cms_article_publications WHERE unit_id=? AND slug=?",(u['id'],article_slug)).fetchone()
   if not r:raise HTTPException(404,'Article not found')
   d=json.loads(r[0]);e=html.escape;t=e(d['title']);desc=e(d['description']);img=f'/public/cms-media/{u["id"]}/{d["thumbnail_id"]}' if d['thumbnail_id'] else '';base=public_origin();canonical=e(base+f'/public/units/{slug}/articles/{article_slug}') if base else ''
   return HTMLResponse(f'<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{t}</title><meta name="description" content="{desc}"><meta property="og:title" content="{t}"><meta property="og:description" content="{desc}">'+(f'<meta property="og:image" content="{e(base+img)}">' if img and base else '')+(f'<link rel="canonical" href="{canonical}">' if canonical else '')+f'<link rel="stylesheet" href="/site/page-view.css"></head><body><header><a href="/site/unit-live.html?unit={e(slug)}">Kembali ke unit</a></header><main><section><h1>{t}</h1><p>{e(d["category"])}</p>'+(f'<img src="{img}" alt="{t}">' if img else '')+f'<p>{e(d["body"]).replace(chr(10),"<br>")}</p></section></main></body></html>')
 @app.post('/cms/units/{uid}/articles/{aid}/unpublish')
 def unpublish(uid:int,aid:int,authorization:Optional[str]=Header(None)):
  u=guard(authorization,uid)
  with conn() as c:
   c.execute('BEGIN IMMEDIATE')
   r=c.execute('SELECT payload FROM cms_articles WHERE id=? AND unit_id=?',(aid,uid)).fetchone()
   if not r:raise HTTPException(404,'Article not found')
   d=json.loads(r[0]);d['status']='draft';c.execute("UPDATE cms_articles SET status='draft',payload=?,updated_at=? WHERE id=?",(json.dumps(d),now(),aid));c.execute('DELETE FROM cms_article_publications WHERE id=?',(aid,));audit(c,u,'unpublish','cms_article',aid)
  return {'status':'draft'}
 @app.post('/public/units/{slug}/contact',status_code=201)
 def submit_contact(slug:str,data:Contact):
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');uid=public_unit(c,slug)['id']
   if c.execute('SELECT count(*) FROM cms_contact_messages WHERE unit_id=? AND read_at IS NULL',(uid,)).fetchone()[0]>=1000:raise HTTPException(429,'Inbox full')
   c.execute('INSERT INTO cms_contact_messages(unit_id,name,email,message,created_at) VALUES(?,?,?,?,?)',(uid,data.name,data.email,data.message,now()))
  return {'received':True}
 @app.get('/cms/units/{uid}/contacts')
 def contacts(uid:int,authorization:Optional[str]=Header(None)):
  guard(authorization,uid)
  with conn() as c:return [dict(r) for r in c.execute('SELECT * FROM cms_contact_messages WHERE unit_id=? ORDER BY read_at IS NOT NULL,id DESC LIMIT 100',(uid,))]
 @app.post('/cms/units/{uid}/contacts/{mid}/read')
 def read_contact(uid:int,mid:int,authorization:Optional[str]=Header(None)):
  u=guard(authorization,uid)
  with conn() as c:
   if not c.execute('UPDATE cms_contact_messages SET read_at=COALESCE(read_at,?) WHERE unit_id=? AND id=?',(now(),uid,mid)).rowcount:raise HTTPException(404,'Message not found')
   audit(c,u,'read','cms_contact_message',mid)
  return {'read':True}
 def public_origin():
  s=os.getenv('SMS_PUBLIC_ORIGIN','').rstrip('/');p=urlsplit(s)
  return s if p.scheme=='https' and p.netloc and not p.username and not p.path and not p.query and not p.fragment else ''
 @app.get('/public/sitemap.xml')
 def sitemap():
  base=public_origin()
  if not base:raise HTTPException(503,'Configure SMS_PUBLIC_ORIGIN')
  with conn() as c:
   urls=[]
   for u in c.execute('SELECT id,slug FROM units WHERE published=1'):
    urls.append(base+'/site/unit-live.html?'+urlencode({'unit':u['slug']}))
    urls.extend(base+'/site/unit-page.html?'+urlencode({'unit':u['slug'],'page':r[0]}) for r in c.execute('SELECT slug FROM cms_publications WHERE unit_id=?',(u['id'],)))
    urls.extend(base+f'/public/units/{u["slug"]}/articles/{r[0]}' for r in c.execute("SELECT slug FROM cms_article_publications WHERE unit_id=?",(u['id'],)))
   return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+html.escape(x)+'</loc></url>' for x in urls)+'</urlset>',media_type='application/xml')
