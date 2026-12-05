import csv,re,os,sys,tempfile,subprocess,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def test_traceability_integrity():
 rows=list(csv.DictReader((ROOT/'audit/FR-104-TRACEABILITY-V377.csv').open(encoding='utf-8-sig')))
 srs={m[0]:(m[1].strip(),m[2].strip()) for m in re.findall(r'^\| (FR-\d+) \| ([^|]+) \| ([^|]+) \|$',(ROOT/'docs/03-srs.md').read_text(),re.M)}
 assert len(rows)==len(srs)==104
 assert {r['FR'] for r in rows}=={f'FR-{n:02}' for n in range(1,105)}
 for r in rows:
  assert (r['Modul'],r['Kebutuhan SRS'])==srs[r['FR']]
  for path in r['Evidence'].split(';'):
   if path.strip():assert (ROOT/path.strip()).is_file(),(r['FR'],path)
 assert {r['FR'] for r in rows if not r['Evidence']}=={'FR-49','FR-63','FR-64','FR-76'}

def test_live_inventory():
 with tempfile.TemporaryDirectory() as d:
  code="from main import app; from fastapi.routing import APIRoute; import json; print(json.dumps(sorted((m,r.path,r.endpoint.__name__) for r in app.routes if isinstance(r,APIRoute) for m in r.methods)))"
  r=subprocess.run([sys.executable,'-c',code],cwd=ROOT/'backend',env={**os.environ,'SMS_DB':str(Path(d)/'test.sqlite')},capture_output=True,text=True,check=True)
  actual={tuple(x) for x in json.loads(r.stdout.strip().splitlines()[-1])}
  expected={(x['method'],x['path'],x['endpoint']) for x in csv.DictReader((ROOT/'audit/API-INVENTORY-V377.csv').open())}
  assert expected<=actual,expected-actual
