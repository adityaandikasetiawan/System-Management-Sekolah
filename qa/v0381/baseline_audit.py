"""Verify baseline archive without extracting or executing its contents."""
import argparse, hashlib, json, stat, zipfile
from pathlib import Path, PurePosixPath
EXPECTED='ece3ced9b73d4918dcaae5fc538ccacd3fc131e10a7bf89b2220e63f66de3ce4'
def audit(path, expected=EXPECTED, expected_count=675):
    with open(path,'rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    with zipfile.ZipFile(path) as z:
        entries=z.infolist(); names=set(); problems=[]; count=0
        for e in entries:
            n=e.filename; p=PurePosixPath(n)
            if p.is_absolute() or '..' in p.parts or '\\' in n or ':' in n or not p.parts: problems.append('unsafe path: '+n)
            if n.casefold().rstrip('/') in names: problems.append('duplicate path: '+n)
            names.add(n.casefold().rstrip('/'))
            if stat.S_ISLNK(e.external_attr >> 16): problems.append('symlink: '+n)
            if not e.is_dir(): count+=1
        total=sum(e.file_size for e in entries)
        if total>256*1024*1024: problems.append('uncompressed size exceeds inspection limit')
        if not problems:
            bad=z.testzip()
            if bad: problems.append('CRC failure: '+bad)
    return {'sha256':digest,'hash_match':digest==expected,'file_count':count,'expected_count':expected_count,'problems':problems,'passed':digest==expected and count==expected_count and not problems}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);a=p.parse_args()
    try:r=audit(a.archive)
    except (OSError,zipfile.BadZipFile,RuntimeError,NotImplementedError) as e:r={'passed':False,'error':str(e)}
    print(json.dumps(r,indent=2));raise SystemExit(0 if r['passed'] else 1)
