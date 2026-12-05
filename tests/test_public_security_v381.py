"""Public endpoint negative-path smoke coverage in an isolated synthetic database."""
import json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def run(tmp_path, code, **settings):
    env = {k:v for k,v in os.environ.items() if not k.startswith(('SMS_', 'NOTIFY_'))}
    env.update(SMS_DB=str(tmp_path/'public.db'), SMS_PUBLIC_RATE_PER_MINUTE='2000', SMS_SOURCE_RATE_PER_MINUTE='2000')
    env.update(settings)
    result = subprocess.run([sys.executable, '-c', code], cwd=ROOT/'backend', env=env, text=True, capture_output=True)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout

def test_public_route_negative_paths(tmp_path):
    code = r'''
import json, re
from main import app, conn, PUBLIC_ROUTES
from fastapi.testclient import TestClient
c=TestClient(app)
expected={
('POST','/setup'):422, ('POST','/auth/login'):422, ('POST','/admissions'):422,
('GET','/health'):200, ('GET','/public/units'):200, ('GET','/public/units/{slug}'):404,
('GET','/public/units/{slug}/content'):404, ('POST','/auth/browser/login'):422,
('POST','/auth/browser/logout'):200, ('GET','/public/units/{slug}/pages'):404,
('GET','/public/units/{slug}/pages/{page_slug}'):404, ('GET','/public/cms-media/{unit_id}/{mid}'):404,
('GET','/public/units/{slug}/site-settings'):404, ('GET','/public/units/{slug}/articles'):404,
('GET','/public/units/{slug}/articles/{article_slug}'):404, ('POST','/public/units/{slug}/contact'):422,
('GET','/public/sitemap.xml'):503, ('GET','/'):200,
('POST','/api/v1/finance/gateway/sandbox/webhook'):422, ('GET','/api/v1/ppdb/public/periods'):200,
('POST','/api/v1/ppdb/public/applications'):422, ('POST','/api/v1/ppdb/public/status'):422,
('POST','/api/v1/ppdb/public/applications/{aid}/documents'):422,
('PUT','/api/v1/ppdb/public/applications/{aid}/documents/{rid}'):404,
('POST','/api/v1/ppdb/public/applications/{aid}/registration'):422,
('PUT','/api/v1/ppdb/public/applications/{aid}/registration-proof'):422,
('POST','/api/v1/ppdb/public/applications/{aid}/registration-payments/{pid}/receipt.pdf'):422,
('GET','/api/v1/whatsapp-delivery/webhook'):403, ('POST','/api/v1/whatsapp-delivery/webhook'):503,
('POST','/auth/password-reset/request'):422, ('POST','/auth/password-reset/confirm'):422}
actual={(m,r.path) for r in app.routes if getattr(r,'path',None) in PUBLIC_ROUTES for m in getattr(r,'methods',[]) if not (r.path=='/admissions' and m!='POST')}
assert actual==set(expected), (actual-set(expected),set(expected)-actual)
rows=[]
with conn() as db:
 tables=[r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name!='api_rate_buckets'")]
 before={t:db.execute('SELECT count(*) FROM "'+t+'"').fetchone()[0] for t in tables}
for (method,path),status in expected.items():
 url=re.sub(r'\{([^}]+)\}',lambda m:'999999' if m[1] in ('aid','rid','pid','mid','unit_id') else 'missing-test-unit',path)
 response=c.request(method,url,json={} if method!='GET' else None)
 assert response.status_code==status,(method,path,response.status_code,response.text[:180])
 rows.append(dict(method=method,path=path,expected=status,actual=response.status_code))
with conn() as db:
 after={t:db.execute('SELECT count(*) FROM "'+t+'"').fetchone()[0] for t in tables}
assert before==after,[(t,before[t],after[t]) for t in tables if before[t]!=after[t]]
print(json.dumps(rows))
'''
    rows=json.loads(run(tmp_path,code).splitlines()[-1])
    if os.getenv('BJ_PUBLIC_REPORT'):
        Path(os.environ['BJ_PUBLIC_REPORT']).write_text(json.dumps(rows,indent=2)+'\n')

def test_public_configuration_guards(tmp_path):
    code=r'''
import os, json, hmac, hashlib
from unittest.mock import patch
from main import app, conn
from fastapi.testclient import TestClient
c=TestClient(app)
assert c.post('/setup',params={'username':'tester','password':'synthetic-password-123'}).status_code==403
os.environ['SMS_BOOTSTRAP_KEY']='synthetic-key'
assert c.post('/setup',params={'username':'tester','password':'synthetic-password-123'},headers={'X-Bootstrap-Key':'incorrect'}).status_code==403
assert c.post('/setup',params={'username':'tester','password':'synthetic-password-123'},headers={'X-Bootstrap-Key':'synthetic-key'}).status_code==200
assert c.post('/setup',params={'username':'other','password':'synthetic-password-123'},headers={'X-Bootstrap-Key':'synthetic-key'}).status_code==403
assert c.post('/auth/login',json={'username':'tester','password':'wrong'}).status_code==401
assert c.post('/auth/browser/login',json={'username':'tester','password':'wrong'}).status_code==401
os.environ['SMS_PUBLIC_ORIGIN']='https://school.example'
assert c.get('/public/sitemap.xml').status_code==200
os.environ.update(NOTIFY_WA_APP_SECRET='synthetic-secret',NOTIFY_WA_PHONE_ID='123',NOTIFY_WA_VERIFY_TOKEN='synthetic-verify',SMS_FINANCE_SANDBOX_ENABLED='1',SMS_MIDTRANS_SANDBOX_SERVER_KEY='synthetic-server')
p='/api/v1/whatsapp-delivery/webhook'
assert c.get(p,params={'hub.mode':'subscribe','hub.verify_token':'wrong','hub.challenge':'123'}).status_code==403
assert c.get(p,params={'hub.mode':'subscribe','hub.verify_token':'synthetic-verify','hub.challenge':'123'}).text=='123'
raw=b'{"object":"whatsapp_business_account","entry":[]}'
assert c.post(p,content=raw).status_code==403
sig='sha256='+hmac.new(b'synthetic-secret',raw,hashlib.sha256).hexdigest()
assert c.post(p,content=raw,headers={'X-Hub-Signature-256':sig}).json()=={'accepted':0}
with patch('finance_gateway.provider',side_effect=AssertionError('External call forbidden')):
 assert c.post('/api/v1/finance/gateway/sandbox/webhook',json={'order_id':'BJTEST-'+'a'*32,'status_code':'200','gross_amount':'1000','signature_key':'0'*128}).status_code==403
with conn() as db:
 assert db.execute('SELECT count(*) FROM users').fetchone()[0]==1
 assert db.execute('SELECT count(*) FROM wa_receipts').fetchone()[0]==0
 assert db.execute('SELECT count(*) FROM finance_sandbox_orders').fetchone()[0]==0
'''
    run(tmp_path,code)

def test_public_rate_limit_across_routes(tmp_path):
    code=r'''
from unittest.mock import patch
from main import app
from fastapi.testclient import TestClient
c=TestClient(app)
with patch('api_rate_limit.time.time',return_value=1800000000):
 assert c.get('/public/units').status_code==200
 assert c.get('/public/units',headers={'X-Forwarded-For':'192.0.2.1'}).status_code==200
 r=c.get('/public/units',headers={'X-Forwarded-For':'192.0.2.2','Authorization':'Bearer fake'})
 assert r.status_code==429 and int(r.headers['Retry-After'])>0
 assert c.post('/auth/login',json={}).status_code==429
 assert c.get('/health').status_code==200
with patch('api_rate_limit.time.time',return_value=1800000060):
 assert c.get('/public/units').status_code==200
'''
    run(tmp_path,code,SMS_PUBLIC_RATE_PER_MINUTE='2')

def test_bootstrap_is_atomic(tmp_path):
    code=r'''
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
import time
import main
from fastapi.testclient import TestClient
original=main.hash_pw
start=Barrier(2)
def delayed_hash(*a,**kw):
 time.sleep(.25)
 return original(*a,**kw)
def attempt(i):
 c=TestClient(main.app)
 start.wait(timeout=10)
 return c.post('/setup',params={'username':f'bootstrap-{i}','password':'synthetic-password-123'},headers={'X-Bootstrap-Key':'synthetic-key'}).status_code
with patch('main.hash_pw',side_effect=delayed_hash):
 with ThreadPoolExecutor(max_workers=2) as pool:
  statuses=sorted(pool.map(attempt,range(2)))
assert statuses==[200,403],statuses
with main.conn() as db:
 assert db.execute("SELECT count(*) FROM users WHERE role='admin'").fetchone()[0]==1
'''
    run(tmp_path,code,SMS_BOOTSTRAP_KEY='synthetic-key')
