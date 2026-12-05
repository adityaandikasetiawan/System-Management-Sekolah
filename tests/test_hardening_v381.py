"""Targeted CMS markup and concurrent session lifecycle regression."""
import subprocess
from pathlib import Path
from test_public_security_v381 import run
ROOT=Path(__file__).resolve().parents[1]

def test_cms_editor_attribute_encoding():
    script=r'''
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const nodes={};const document={querySelector:s=>nodes[s]??=( {innerHTML:'',value:'1'} ),querySelectorAll:()=>[]};
const ctx={document};vm.createContext(ctx);
const source=fs.readFileSync('cms.js','utf8');
vm.runInContext(source.split('function selectPage')[0]+'\n'+source.split('function renderOperational(){')[1].split("$('#unit').addEventListener('change',renderOperational);")[0].replace(/^/,'function renderOperational(){'),ctx);
const payload='1" onfocus="alert(1)';ctx.payload=payload;
vm.runInContext(`api=async path=>path==='/auth/me'?{role:'admin'}:path==='/admin/units/mine'?[{id:payload,name:'<unit>'}]:[{id:payload,title:'<page>',status:'draft'}]`,ctx);
(async()=>{await vm.runInContext('init()',ctx);assert.equal(nodes['#editor'].hidden,false,nodes['#message']?.textContent);for(const k of ['#unit','#pages']){assert(nodes[k].innerHTML.includes('&quot;'));assert(!nodes[k].innerHTML.includes(' onfocus="'));assert(nodes[k].innerHTML.includes('&lt;'));}vm.runInContext(`api=async path=>path==='/auth/me'?{role:'admin'}:path==='/admin/units/mine'?[{id:12,name:'Unit'}]:[{id:34,title:'Page',status:'draft'}]`,ctx);await vm.runInContext('init()',ctx);assert(nodes['#unit'].innerHTML.includes('value="12"'));assert(nodes['#pages'].innerHTML.includes('data-id="34"'));})().catch(e=>{console.error(e);process.exitCode=1});
'''
    subprocess.run(['node','-e',script],cwd=ROOT,check=True,capture_output=True,text=True)

def test_parallel_sessions_and_logout_all(tmp_path):
    run(tmp_path,r'''
from concurrent.futures import ThreadPoolExecutor
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
with conn() as db: db.execute("INSERT INTO users(username,password_hash,role) VALUES('root',?,'admin')",(hash_pw('synthetic-password-123'),))
def login(_):
 with TestClient(app) as c:
  r=c.post('/auth/login',json={'username':'root','password':'synthetic-password-123'});assert r.status_code==200,r.text;return {'Authorization':'Bearer '+r.json()['access_token']}
with ThreadPoolExecutor(max_workers=3) as pool: hs=list(pool.map(login,range(3)))
assert len({h['Authorization'] for h in hs})==3
with TestClient(app) as c:
 for h in hs: assert c.get('/auth/me',headers=h).status_code==200
 assert c.post('/auth/logout',headers=hs[0]).status_code==200
 assert c.get('/auth/me',headers=hs[0]).status_code==401
 assert c.get('/auth/me',headers=hs[1]).status_code==200
 assert c.post('/auth/logout-all',headers=hs[1]).status_code==200
 for h in hs: assert c.get('/auth/me',headers=h).status_code==401
with conn() as db: assert db.execute('SELECT count(*) FROM sessions').fetchone()[0]==0
''')

def test_password_change_revokes_multiple_sessions(tmp_path):
    run(tmp_path,r'''
from main import app,conn,hash_pw
from fastapi.testclient import TestClient
with conn() as db: db.execute("INSERT INTO users(username,password_hash,role) VALUES('root',?,'admin')",(hash_pw('synthetic-password-123'),))
with TestClient(app) as c:
 def login(password): return c.post('/auth/login',json={'username':'root','password':password})
 hs=[{'Authorization':'Bearer '+login('synthetic-password-123').json()['access_token']} for _ in range(2)]
 assert c.post('/auth/change-password',headers=hs[0],json={'current_password':'synthetic-password-123','new_password':'synthetic-new-password-456'}).status_code==200
 for h in hs: assert c.get('/auth/me',headers=h).status_code==401
 assert login('synthetic-password-123').status_code==401
 assert login('synthetic-new-password-456').status_code==200
''')
