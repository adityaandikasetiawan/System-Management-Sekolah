#!/usr/bin/env python3
import argparse,hashlib,json,pathlib,sys
p=argparse.ArgumentParser();p.add_argument('directory');a=p.parse_args();root=pathlib.Path(a.directory)
m=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
assert m['format']=='edusphere-sqlite-jsonl-v1'
for name,info in m['tables'].items():
 f=root/(name+'.jsonl');raw=f.read_bytes()
 assert hashlib.sha256(raw).hexdigest()==info['sha256'],name+' hash mismatch'
 assert len(raw.splitlines())==info['rows'],name+' row count mismatch'
 print(name,info['rows'],'OK')
print('Export verified; import into PostgreSQL is NOT yet implemented.')
