"""Inventory actual route checks and policy decisions; not comprehensive object authorization."""
import ast, json, os, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def test_release_coverage(tmp_path):
    source=(ROOT/'tests/test_all_routes_security_v18.py').read_text()
    public=ast.literal_eval(next(x.split('=',1)[1] for x in source.splitlines() if x.startswith('PUBLIC=')))
    code=r'''
import json, re, sys
from main import app, ALLOWED_ROLES, MODULE_PERMISSIONS, check_permission
from fastapi import HTTPException
from fastapi.testclient import TestClient
public={tuple(x) for x in json.loads(sys.argv[1])}
c=TestClient(app); rows=[]; matrix=[]
for route in app.routes:
 if not hasattr(route,'methods'):continue
 for method in sorted(route.methods):
  path=route.path; status=None
  if path.startswith(('/site','/openapi','/api/docs')) or method not in {'GET','POST','PATCH','PUT','DELETE'}: result='excluded'
  elif (method,path) in public:result='public-not-tested'
  else:
   response=c.request(method,re.sub(r'\{[^}]+\}','1',path),json={} if method in ('POST','PATCH','PUT') else None)
   status=response.status_code;result='denied' if status in (401,403) else 'unexpected'
  rows.append(dict(method=method,path=path,result=result,status=status))
for resource,actions in sorted(MODULE_PERMISSIONS.items()):
 for action in ('read','create','publish'):
  for role in sorted(ALLOWED_ROLES):
   try:check_permission(role,resource,action);actual=True
   except HTTPException as e:
    assert e.status_code==403;actual=False
   matrix.append(dict(resource=resource,action=action,role=role,expected=role in actions[action],actual=actual))
report=dict(routes=rows,permissions=matrix,roles=sorted(ALLOWED_ROLES))
print(json.dumps(report))
assert len({(r['method'],r['path']) for r in rows if r['result']=='denied'})>=380
assert all(r['result']!='unexpected' for r in rows)
assert len(ALLOWED_ROLES)==10 and all(r['expected']==r['actual'] for r in matrix)
'''
    env=dict(os.environ,SMS_DB=str(tmp_path/'coverage.db'),SMS_PUBLIC_RATE_PER_MINUTE='2000',SMS_SOURCE_RATE_PER_MINUTE='2000')
    r=subprocess.run([sys.executable,'-c',code,json.dumps(sorted(public))],cwd=ROOT/'backend',env=env,capture_output=True,text=True)
    assert r.returncode==0,r.stdout+r.stderr
    report=json.loads(r.stdout.splitlines()[-1]); inventory=json.loads((ROOT/'api-route-inventory.json').read_text())
    a={(x['method'],x['path']) for x in report['routes']}; b={(x['method'],x['path']) for x in inventory}
    report['inventory_only']=sorted(b-a);report['runtime_only']=sorted(a-b)
    if os.environ.get('BJ_COVERAGE_REPORT'):
        Path(os.environ['BJ_COVERAGE_REPORT']).write_text(json.dumps(report,indent=2)+'\n')
