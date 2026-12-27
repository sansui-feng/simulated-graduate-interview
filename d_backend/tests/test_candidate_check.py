import json,unittest
from d_backend.candidate_check import ROOT,BANK_PATH,audit
class TestCandidates(unittest.TestCase):
    def setUp(self):
        self.md=next((ROOT/'e_frontend/01_D岗联调').glob('05_AI补题候选*')).read_text(encoding='utf8');self.bank=json.loads(BANK_PATH.read_text(encoding='utf8'));self.cat=json.loads((ROOT/'d_backend/e_catalog.json').read_text(encoding='utf8'))
    def test_archived_12_have_approved_formal_counterparts(self):
        rows=audit(self.md,self.bank,self.cat);self.assertEqual(len(self.bank),300);self.assertEqual(len(rows),12);self.assertEqual(len({r['chapter_id'] for r in rows}),4);self.assertEqual({r['status'] for r in rows},{'approved_by_a_bc_unverified'})
    def test_duplicate_or_exposed_stem_detected(self):
        with self.assertRaises(ValueError):audit(self.md.replace('### AI-C02','### AI-C01'),self.bank,self.cat)
        import re
        leaked=re.search(r'^- \*\*题干\*\*：(.*)$',self.md,re.M)[1]
        with self.assertRaises(ValueError):audit(self.md,self.bank+[{'question_id':'TEST','stem':leaked}],self.cat)
