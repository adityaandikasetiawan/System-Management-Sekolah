"""Inventory operations from a local OpenAPI JSON export; no network requests."""
import argparse,csv,json
from pathlib import Path
METHODS={'get','put','post','delete','options','head','patch','trace'}
def inventory(spec):
    for path, item in sorted(spec['paths'].items()):
        for method, op in sorted(item.items()):
            if method not in METHODS: continue
            security=op.get('security',spec.get('security',[]))
            yield {'method':method.upper(),'path':path,'operation_id':op.get('operationId',''),'declared_auth':'optional_or_none' if not security or {} in security else 'required','security_review':'Not executed','role_scope_review':'Not executed'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('spec',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    rows=list(inventory(json.loads(a.spec.read_text())))
    with a.output.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['method','path','operation_id','declared_auth','security_review','role_scope_review']);w.writeheader();w.writerows(rows)
    print(f'{len(rows)} operations inventoried; no authorization tests executed')
