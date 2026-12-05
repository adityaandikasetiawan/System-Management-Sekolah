"""Offline planning only; generate review rows from local OpenAPI and explicit role IDs."""
import argparse,csv,json
from pathlib import Path
from endpoint_inventory import inventory
FIELDS=['case_id','backlog_id','method','path','subject','scenario','expected','status','evidence']
def build(spec,roles):
    if len(roles)!=10 or len(set(roles))!=10 or any(not isinstance(r,str) or not r.strip() for r in roles):
        raise ValueError('Provide exactly ten distinct nonempty role IDs from the actual application')
    rows=[]
    def add(b,m,p,s,scenario,expected):
        rows.append(dict(zip(FIELDS,[f'MX-{len(rows)+1:06}',b,m,p,s,scenario,expected,'Not executed',''])))
    for op in inventory(spec):
        m,p=op['method'],op['path']
        add('SEC-004',m,p,'anonymous','Unauthenticated request','Confirm public/private policy; private endpoint rejects without side effects')
        for role in roles:
            add('RBAC-001',m,p,role,'Role access with valid session','Resolve expected allow/deny from approved policy before execution')
        for b,s in [('RBAC-002','Different unit'),('RBAC-003','Different class'),('RBAC-004','Unrelated guardian/student'),('RBAC-005','Unassigned teacher'),('RBAC-006','Private document outside scope'),('RBAC-007','Non-admin accessing administrative operation')]:
            add(b,m,p,'authenticated restricted actor',s,'Review applicability; if prohibited, deny without disclosure or state change')
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('openapi',type=Path);p.add_argument('roles',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    rows=build(json.loads(a.openapi.read_text()),json.loads(a.roles.read_text()))
    with a.output.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
    print(f'{len(rows)} candidate cases; all unexecuted, applicability and policy require review')
