#!/usr/bin/env python3
"""Offline SQLite snapshot export to JSONL with manifest and SHA256. No secrets printed."""
import argparse, hashlib, json, sqlite3, pathlib, datetime

def export(source, dest):
 out=pathlib.Path(dest);out.mkdir(parents=True,exist_ok=True)
 db=sqlite3.connect(f'file:{pathlib.Path(source).resolve()}?mode=ro',uri=True)
 db.row_factory=sqlite3.Row
 names=[r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
 manifest={'format':'edusphere-sqlite-jsonl-v1','created_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'tables':{}}
 for name in names:
  safe='"'+name.replace('"','""')+'"'
  f=out/(name+'.jsonl');count=0
  with f.open('w',encoding='utf-8') as fp:
   for row in db.execute(f'SELECT * FROM {safe}'):
    fp.write(json.dumps(dict(row),ensure_ascii=False)+'\n');count+=1
  manifest['tables'][name]={'rows':count,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
 (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
 db.close();return manifest
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--sqlite',required=True);a.add_argument('--out',required=True);args=a.parse_args()
 m=export(args.sqlite,args.out);print('Exported',len(m['tables']),'tables to',args.out)
