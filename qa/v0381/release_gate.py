"""Offline QA evidence completeness gate; not an attestation of authenticity."""
import argparse,csv,json,re
from pathlib import Path

BACKLOG_IDS={f'{p}-{i:03}' for p,n in [('SEC',8),('RBAC',7),('DB',7),('REL',6)] for i in range(1,n+1)}
FR_IDS={f'FR-{i:02}' for i in range(1,105)}

def evaluate(backlog, defects, requirements, regression, expected_tests):
    issues=[]
    def check(rows, expected, label, key):
        ids=[r.get(key) for r in rows]
        if len(ids)!=len(set(ids)) or set(ids)!=set(expected):
            issues.append(label+': missing, duplicate or unexpected IDs')
        for r in rows:
            if r.get('Status')!='Passed' or not str(r.get('Evidence') or '').strip():
                issues.append(f'{label}: {r.get(key)} not passed with evidence')
    check(backlog,BACKLOG_IDS,'Backlog','ID')
    check(requirements,FR_IDS,'Requirements','ID')
    if len(expected_tests)!=99 or len(set(expected_tests))!=99 or any(not str(x).strip() for x in expected_tests):
        issues.append('Regression: approved 99 unique baseline test IDs required')
    check(regression,expected_tests,'Regression','ID')
    ids=set()
    for d in defects:
        did=d.get('ID'); sev=str(d.get('Severity','')).strip().lower()
        if not did or did in ids or sev not in {'critical','high','medium','low'}:
            issues.append('Defect: invalid ID or severity')
        ids.add(did)
        if sev in {'critical','high'} and (d.get('Status')!='Closed' or not str(d.get('Evidence') or '').strip()):
            issues.append(f'Defect: {did} unresolved or missing retest evidence')
    return {'status':'BLOCKED' if issues else 'EVIDENCE_COMPLETE', 'issues':issues,'counts':{'backlog':len(backlog),'requirements':len(requirements),'regression':len(regression),'defects':len(defects)},'limitation':'Completeness only; independent evidence review and actual application execution required.'}

def read_csv(path):
    with Path(path).open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for x in ['backlog','defects','requirements','regression','expected_tests','output']:p.add_argument(x,type=Path)
    a=p.parse_args(); result=evaluate(*(read_csv(getattr(a,x)) for x in ['backlog','defects','requirements','regression']),json.loads(a.expected_tests.read_text()))
    a.output.write_text(json.dumps(result,indent=2)+'\n'); print(result['status']);raise SystemExit(1 if result['issues'] else 0)
