import unittest
from release_gate import evaluate,BACKLOG_IDS,FR_IDS
class GateTests(unittest.TestCase):
    def setUp(self):
        self.ids=[f'test_{i}' for i in range(99)]
        def rows(ids):return [{'ID':x,'Status':'Passed','Evidence':'fixture'} for x in sorted(ids)]
        self.b=rows(BACKLOG_IDS);self.f=rows(FR_IDS);self.r=rows(self.ids);self.d=[]
    def gate(self):return evaluate(self.b,self.d,self.f,self.r,self.ids)['status']
    def test_complete(self):self.assertEqual(self.gate(),'EVIDENCE_COMPLETE')
    def test_missing_fr(self):self.f.pop();self.assertEqual(self.gate(),'BLOCKED')
    def test_duplicate_fr(self):self.f[-1]=self.f[0];self.assertEqual(self.gate(),'BLOCKED')
    def test_missing_evidence(self):self.b[0]['Evidence']=' ';self.assertEqual(self.gate(),'BLOCKED')
    def test_failed_regression(self):self.r[0]['Status']='Failed';self.assertEqual(self.gate(),'BLOCKED')
    def test_wrong_test_identity(self):self.r[0]['ID']='other';self.assertEqual(self.gate(),'BLOCKED')
    def test_empty_expected(self):self.ids=[];self.r=[];self.assertEqual(self.gate(),'BLOCKED')
    def test_high_open(self):self.d=[{'ID':'D1','Severity':'High','Status':'Open'}];self.assertEqual(self.gate(),'BLOCKED')
    def test_closed_without_evidence(self):self.d=[{'ID':'D1','Severity':'Critical','Status':'Closed'}];self.assertEqual(self.gate(),'BLOCKED')
    def test_closed_with_evidence(self):self.d=[{'ID':'D1','Severity':'High','Status':'Closed','Evidence':'fixture retest'}];self.assertEqual(self.gate(),'EVIDENCE_COMPLETE')
    def test_unknown_severity(self):self.d=[{'ID':'D1','Severity':'unknown'}];self.assertEqual(self.gate(),'BLOCKED')
