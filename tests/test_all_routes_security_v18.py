"""Enumerate all registered API routes and verify unauthenticated requests fail closed.
This is a baseline, NOT proof of complete authorization for every role/object.
"""
import os,subprocess,sys,tempfile
from pathlib import Path

def test_all_private_routes_reject_anonymous():
 with tempfile.TemporaryDirectory() as d:
  code=r'''
from main import app
from fastapi.testclient import TestClient
import re,json
c=TestClient(app)
PUBLIC={('GET', '/public/cms-media/{unit_id}/{mid}'), ('POST', '/auth/browser/logout'), ('GET', '/public/units/{slug}/articles'), ('GET', '/public/units'), ('GET', '/api/v1/whatsapp-delivery/webhook'), ('POST', '/api/v1/finance/gateway/sandbox/webhook'), ('GET', '/public/units/{slug}'), ('POST', '/auth/browser/login'), ('GET', '/public/units/{slug}/pages'), ('GET', '/public/units/{slug}/pages/{page_slug}'), ('POST', '/api/v1/ppdb/public/applications/{aid}/registration'), ('GET', '/'), ('POST', '/setup'), ('POST', '/api/v1/ppdb/public/applications'), ('POST', '/auth/password-reset/confirm'), ('PUT', '/api/v1/ppdb/public/applications/{aid}/documents/{rid}'), ('GET', '/api/v1/ppdb/public/periods'), ('POST', '/auth/password-reset/request'), ('GET', '/public/sitemap.xml'), ('POST', '/auth/login'), ('PUT', '/api/v1/ppdb/public/applications/{aid}/registration-proof'), ('GET', '/public/units/{slug}/site-settings'), ('POST', '/api/v1/ppdb/public/applications/{aid}/registration-payments/{pid}/receipt.pdf'), ('GET', '/health'), ('GET', '/public/units/{slug}/articles/{article_slug}'), ('POST', '/api/v1/ppdb/public/status'), ('POST', '/public/units/{slug}/contact'), ('POST', '/admissions'), ('POST', '/api/v1/ppdb/public/applications/{aid}/documents'), ('POST', '/api/v1/whatsapp-delivery/webhook'), ('GET', '/public/units/{slug}/content')}
seen=[]
for route in app.routes:
 if not hasattr(route,'methods') or not hasattr(route,'path'):continue
 path=route.path
 if path.startswith('/site') or path.startswith('/openapi') or path.startswith('/api/docs'):continue
 for method in sorted(set(route.methods)&{'GET','POST','PATCH','PUT','DELETE'}):
  if (method,path) in PUBLIC:continue
  url=re.sub(r'\{[^}]+\}','1',path)
  response=c.request(method,url,json={} if method in ('POST','PATCH','PUT') else None)
  assert response.status_code in (401,403),f'{method} {path}: {response.status_code} {response.text[:180]}'
  seen.append((method,path))
assert len(seen)>=380,len(seen)
print('Anonymous denial checks:',len(seen))
'''
  env=dict(os.environ,SMS_DB=str(Path(d)/'routes.db'),SMS_PUBLIC_RATE_PER_MINUTE='2000',SMS_SOURCE_RATE_PER_MINUTE='2000')
  r=subprocess.run([sys.executable,'-c',code],cwd=str(Path(__file__).resolve().parents[1]/'backend'),env=env,text=True,capture_output=True)
  assert r.returncode==0,r.stdout+'\n'+r.stderr
