"""Evaluate sanitized security/RBAC evidence offline. No network or credentials."""
import argparse,json
from pathlib import Path

def evaluate(case):
    if case.get('reviewed') is not True or not case.get('policy_reference'):
        return 'BLOCKED', 'Approved policy required'
    decision=case.get('expected_decision')
    if decision not in ('allow','deny'):
        return 'BLOCKED','Explicit expected decision required'
    evidence=case.get('evidence',{})
    if not isinstance(evidence,dict) or not evidence.get('reference'):
        return 'BLOCKED','Evidence reference required'
    status=evidence.get('status')
    if type(status) is not int or not 100<=status<=599:
        return 'BLOCKED','Valid HTTP status required'
    if status>=500:
        return 'FAIL','Server error'
    if evidence.get('unauthorized_disclosure') is True or evidence.get('unauthorized_mutation') is True:
        return 'FAIL','Unauthorized disclosure or mutation'
    if any(evidence.get(k) is not False for k in ('unauthorized_disclosure','unauthorized_mutation')):
        return 'BLOCKED','Disclosure and mutation checks required'
    allowed=case.get('expected_statuses')
    if not isinstance(allowed,list) or not allowed or any(type(x) is not int or not 100<=x<=499 for x in allowed):
        return 'BLOCKED','Reviewed expected statuses required'
    if decision=='deny' and any(x not in (401,403,404) for x in allowed):
        return 'BLOCKED','Denial status policy requires review'
    if status not in allowed:
        return 'FAIL','Unexpected HTTP status'
    if evidence.get('business_assertions_passed') is False:
        return 'FAIL','Business assertion failed'
    if evidence.get('business_assertions_passed') is not True:
        return 'BLOCKED','Business assertion evidence required'
    return 'PASS','Supplied evidence meets reviewed assertions'

def report(cases):
    ids=set(); rows=[]
    for c in cases:
        cid=c.get('case_id')
        if not isinstance(cid,str) or not cid.strip() or cid in ids:
            raise ValueError('Unique nonempty case IDs required')
        ids.add(cid); status,reason=evaluate(c)
        rows.append({'case_id':cid,'status':status,'reason':reason})
    return {'total':len(rows),'counts':{s:sum(r['status']==s for r in rows) for s in ('PASS','FAIL','BLOCKED')},'results':rows}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('cases',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    result=report(json.loads(a.cases.read_text()));a.output.write_text(json.dumps(result,indent=2)+'\n');print(result['counts'])
    raise SystemExit(1 if not result['total'] or result['counts']['FAIL'] or result['counts']['BLOCKED'] else 0)
