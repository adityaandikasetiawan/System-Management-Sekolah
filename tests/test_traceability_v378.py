import csv,os,sys,tempfile,subprocess,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def test_release_traceability_and_inventory():
 rows=list(csv.DictReader((ROOT/'audit/FR-104-TRACEABILITY-V378.csv').open(encoding='utf-8-sig')))
 assert len(rows)==104 and len({x['FR'] for x in rows})==104
 assert {r['FR'] for r in rows if not r['Evidence']}=={'FR-49','FR-76'}
 for r in rows:
  for path in r['Evidence'].split(';'):
   if path.strip():assert (ROOT/path.strip()).is_file(),(r['FR'],path)
 with tempfile.TemporaryDirectory() as d:
  code="from main import app; from fastapi.routing import APIRoute; import json; print(json.dumps(sorted((m,r.path,r.endpoint.__name__) for r in app.routes if isinstance(r,APIRoute) for m in r.methods)))"
  r=subprocess.run([sys.executable,'-c',code],cwd=ROOT/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True,check=True)
  actual={tuple(x) for x in json.loads(r.stdout.strip().splitlines()[-1])}
  expected={(x['method'],x['path'],x['endpoint']) for x in csv.DictReader((ROOT/'audit/API-INVENTORY-V378.csv').open())}
  assert expected <= actual
  assert len(expected)==409

def test_recovery_ui_source_wiring():
 js=(ROOT/'workspace-v09.js').read_text();html=(ROOT/'workspace-v09.html').read_text()
 for name in ('recoveryPanel','recoveryRequest','recoveryConfirm','recoveryUsername','recoveryToken','recoveryPassword'):
  assert f'id="{name}"' in html and name in js
 for marker in ('bindRecovery();',"credentials:'omit'","recoveryCall('request'","recoveryCall('confirm'","'/password-reset'","request('audit'+", "['admin','principal'].forEach(r=>access[r].push('audit-log'))"):
  assert marker in js,marker
 subprocess.run(['node','--check','workspace-v09.js'],cwd=ROOT,check=True)
