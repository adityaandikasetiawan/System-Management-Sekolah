import unittest, tempfile, sqlite3
from pathlib import Path
from business_audit import audit
class BusinessTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name)/'fixture.db'
        with sqlite3.connect(self.path) as c:
            c.executescript('CREATE TABLE student(id INTEGER PRIMARY KEY); INSERT INTO student VALUES(1); CREATE TABLE roster(student_id INTEGER, term TEXT, starts TEXT, ends TEXT); INSERT INTO roster VALUES(1,"T1","2026-01-01",NULL); CREATE TABLE ledger(tx TEXT, debit INTEGER, credit INTEGER); INSERT INTO ledger VALUES("A",100,0),("A",0,100);')
        self.rules=[dict(id='orphan',kind='orphan',table='roster',column='student_id',parent_table='student',parent_key='id'),dict(id='duplicate',kind='duplicate',table='roster',columns=['student_id','term']),dict(id='history',kind='date_order',table='roster',start='starts',end='ends'),dict(id='finance',kind='ledger',table='ledger',group='tx',debit='debit',credit='credit')]
    def test_valid(self): self.assertEqual([x['status'] for x in audit(self.path,self.rules)],['PASS']*4)
    def test_orphan(self):
        with sqlite3.connect(self.path) as c:c.execute("INSERT INTO roster VALUES(2,'T1','2026-01-01',NULL)")
        self.assertEqual(audit(self.path,self.rules)[0]['violations'],1)
    def test_duplicate(self):
        with sqlite3.connect(self.path) as c:c.execute('INSERT INTO roster SELECT * FROM roster')
        self.assertEqual(audit(self.path,self.rules)[1]['violations'],1)
    def test_history(self):
        with sqlite3.connect(self.path) as c:c.execute("UPDATE roster SET ends='2025-01-01'")
        self.assertEqual(audit(self.path,self.rules)[2]['violations'],1)
    def test_ledger(self):
        with sqlite3.connect(self.path) as c:c.execute('DELETE FROM ledger WHERE credit=100')
        self.assertEqual(audit(self.path,self.rules)[3]['violations'],1)
    def test_missing_schema(self):
        self.rules[0]['table']='missing'; self.assertEqual(audit(self.path,self.rules)[0]['status'],'ERROR')
    def test_no_rules(self):
        with self.assertRaises(ValueError):audit(self.path,[])
    def test_readonly(self):
        before=self.path.read_bytes(); audit(self.path,self.rules); self.assertEqual(before,self.path.read_bytes())
    def test_rollback_fixture(self):
        with sqlite3.connect(self.path) as c:
            c.execute('BEGIN'); c.execute('INSERT INTO student VALUES(2)'); c.rollback(); self.assertEqual(c.execute('SELECT count(*) FROM student').fetchone()[0],1)
