import unittest
from matrix_builder import build
class MatrixTests(unittest.TestCase):
    def setUp(self):
        self.roles=[f'fixture-{i}' for i in range(10)]
        self.spec={'paths':{'/fixture':{'get':{},'post':{},'parameters':[]}}}
    def test_coverage(self):
        rows=build(self.spec,self.roles);self.assertEqual(len(rows),34);self.assertEqual(len({r['case_id'] for r in rows}),34)
        self.assertEqual(sum(r['backlog_id']=='RBAC-001' for r in rows),20)
        self.assertTrue(all(r['status']=='Not executed' and not r['evidence'] for r in rows))
    def test_bad_roles(self):
        for roles in [[],['same']*10,['']*10]:
            with self.assertRaises(ValueError):build(self.spec,roles)
    def test_empty_spec(self):
        self.assertEqual(build({'paths':{}},self.roles),[])
    def test_scope_coverage(self):
        self.assertEqual({r['backlog_id'] for r in build(self.spec,self.roles)},{'SEC-004',*(f'RBAC-{i:03}' for i in range(1,8))})
