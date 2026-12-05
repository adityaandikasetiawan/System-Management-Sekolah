import unittest,copy
from security_runner import evaluate,report
class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.c={'case_id':'fixture-1','reviewed':True,'policy_reference':'synthetic policy','expected_decision':'deny','expected_statuses':[403],'evidence':{'reference':'synthetic observation','status':403,'unauthorized_disclosure':False,'unauthorized_mutation':False,'business_assertions_passed':True}}
    def test_denied(self): self.assertEqual(evaluate(self.c)[0],'PASS')
    def test_allowed(self):
        self.c.update(expected_decision='allow',expected_statuses=[200]);self.c['evidence']['status']=200;self.assertEqual(evaluate(self.c)[0],'PASS')
    def test_wrong_status(self): self.c['evidence']['status']=200;self.assertEqual(evaluate(self.c)[0],'FAIL')
    def test_disclosure(self): self.c['evidence']['unauthorized_disclosure']=True;self.assertEqual(evaluate(self.c)[0],'FAIL')
    def test_mutation(self): self.c['evidence']['unauthorized_mutation']=True;self.assertEqual(evaluate(self.c)[0],'FAIL')
    def test_unreviewed(self): self.c['reviewed']=False;self.assertEqual(evaluate(self.c)[0],'BLOCKED')
    def test_missing_assertion(self): del self.c['evidence']['business_assertions_passed'];self.assertEqual(evaluate(self.c)[0],'BLOCKED')
    def test_server_error(self): self.c['evidence']['status']=500;self.assertEqual(evaluate(self.c)[0],'FAIL')
    def test_duplicate(self):
        with self.assertRaises(ValueError): report([self.c,copy.deepcopy(self.c)])
    def test_missing_evidence(self): self.c['evidence']={};self.assertEqual(evaluate(self.c)[0],'BLOCKED')
    def test_empty(self): self.assertEqual(report([])['total'],0)
