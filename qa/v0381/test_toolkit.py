import unittest,tempfile,zipfile,hashlib,sqlite3,subprocess,sys,json
from pathlib import Path
from baseline_audit import audit
from endpoint_inventory import inventory
class ToolkitTests(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('app/a.py','hello')
            h=hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertTrue(audit(p,h,1)['passed']);self.assertFalse(audit(p,'bad',1)['passed']);self.assertFalse(audit(p,h,2)['passed'])
    def test_unsafe_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('../a','hello')
            self.assertFalse(audit(p,hashlib.sha256(p.read_bytes()).hexdigest(),1)['passed'])
    def test_inventory(self):
        rows=list(inventory({'security':[{'bearer':[]}],'paths':{'/a':{'get':{},'post':{'security':[]},'parameters':[]},'/b':{'get':{'security':[{}, {'bearer':[]}]}}}}))
        self.assertEqual([x['declared_auth'] for x in rows],['required','optional_or_none','optional_or_none'])
    def test_sqlite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.db'
            with sqlite3.connect(p) as c:c.executescript('CREATE TABLE p(id PRIMARY KEY); CREATE TABLE c(pid REFERENCES p(id)); INSERT INTO c VALUES(1);')
            r=subprocess.run([sys.executable,str(Path(__file__).resolve().with_name('sqlite_audit.py')),str(p)],capture_output=True,text=True)
            self.assertEqual(r.returncode,1);self.assertEqual(json.loads(r.stdout)['foreign_key_violation_count'],1)
            with sqlite3.connect(p) as c:c.execute('INSERT INTO p VALUES(1)')
            r=subprocess.run([sys.executable,str(Path(__file__).resolve().with_name('sqlite_audit.py')),str(p)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0)
if __name__=='__main__':unittest.main()
