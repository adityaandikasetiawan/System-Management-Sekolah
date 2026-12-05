"""Read-only business integrity checks; schema mapping must be reviewed first."""
import argparse, json, sqlite3
from pathlib import Path

def ident(value):
    if not isinstance(value,str) or not value or '\x00' in value: raise ValueError('invalid identifier')
    return '"'+value.replace('"','""')+'"'

def audit(path, rules):
    if not isinstance(rules,list) or not rules: raise ValueError('nonempty rule list required')
    ids=[r['id'] for r in rules]
    if len(set(ids))!=len(ids): raise ValueError('duplicate rule IDs')
    results=[]
    with sqlite3.connect(Path(path).resolve(strict=True).as_uri()+'?mode=ro',uri=True) as db:
        db.execute('PRAGMA query_only=ON'); db.execute('BEGIN')
        for r in rules:
            try:
                t=ident(r['table']); kind=r['kind']
                if kind=='orphan':
                    c=ident(r['column']); p=ident(r['parent_table']); k=ident(r['parent_key'])
                    sql=f'SELECT count(*) FROM {t} a WHERE a.{c} IS NOT NULL AND NOT EXISTS (SELECT 1 FROM {p} b WHERE b.{k}=a.{c})'
                elif kind=='duplicate':
                    if not r['columns']: raise ValueError('empty key')
                    cols=', '.join(ident(c) for c in r['columns']); sql=f'SELECT count(*) FROM (SELECT {cols} FROM {t} GROUP BY {cols} HAVING count(*)>1)'
                elif kind=='date_order':
                    a,b=map(ident,[r['start'],r['end']]); sql=f'SELECT count(*) FROM {t} WHERE {a} IS NULL OR julianday({a}) IS NULL OR ({b} IS NOT NULL AND (julianday({b}) IS NULL OR julianday({b})<julianday({a})))'
                elif kind=='ledger':
                    key,debit,credit=map(ident,[r['group'],r['debit'],r['credit']]); sql=f'SELECT count(*) FROM (SELECT {key} FROM {t} GROUP BY {key} HAVING {key} IS NULL OR sum(CASE WHEN typeof({debit})!=\'integer\' OR typeof({credit})!=\'integer\' OR {debit}<0 OR {credit}<0 THEN 1 ELSE 0 END)>0 OR sum({debit})!=sum({credit}))'
                else: raise ValueError('unknown rule kind')
                count=db.execute(sql).fetchone()[0]; results.append({'id':r['id'],'status':'PASS' if count==0 else 'FAIL','violations':count})
            except (sqlite3.Error,ValueError,KeyError,TypeError) as e:
                results.append({'id':r['id'],'status':'ERROR','error_type':type(e).__name__})
        db.rollback()
    return results

def main():
    p=argparse.ArgumentParser(); p.add_argument('database'); p.add_argument('rules'); a=p.parse_args()
    rows=audit(a.database,json.loads(Path(a.rules).read_text())); print(json.dumps(rows,indent=2)); return int(any(r['status']!='PASS' for r in rows))
if __name__=='__main__': raise SystemExit(main())
