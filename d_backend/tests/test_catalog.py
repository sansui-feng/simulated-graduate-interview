import copy, json, pathlib, subprocess, unittest
from d_backend.catalog import checked_index, topic_matches
from d_backend.question_bank import BANK_PATH, load_questions
ROOT=BANK_PATH.parents[1]
class TestCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q=load_questions(); cls.cat=json.loads((ROOT/'d_backend/e_catalog.json').read_bytes())
    def test_regenerate_with_e_is_identical(self):
        freshly_generated=subprocess.check_output(['node',str(ROOT/'e_frontend/01_D岗联调/生成专题目录.mjs')])
        self.assertEqual(self.cat,json.loads(freshly_generated))
    def test_new_and_relocated_questions(self):
        idx=checked_index(self.cat,self.q)
        self.assertEqual(len(idx),300)
        self.assertEqual(sorted(q for q,v in idx.items() if v[1]=='mankiw-9-ch7'),['Q022', 'Q065', 'Q066', 'Q067', 'Q125'])
        self.assertEqual([q for q in ('Q022','Q065','Q066','Q067') if idx[q][1]=='mankiw-9-ch7'],['Q022','Q065','Q066','Q067'])
        self.assertEqual(sum(v[1]=='wooldridge-6-ch19' for v in idx.values()),6)
        for q,ch in [('Q100','wooldridge-6-ch19'),('Q005','bodie-9-ch11'),('Q008','mishkin-11-ch8')]:
            self.assertEqual(idx[q][1],ch)
    def test_stale_missing_duplicate_misassigned(self):
        cat=copy.deepcopy(self.cat); chapter=next(c for s in cat['subjects'] for c in s['chapters'] if c['questionIds'])
        with self.assertRaises(ValueError):checked_index(cat,self.q+[dict(self.q[0],question_id='Q301')])
        chapter['questionIds']+=chapter['questionIds'][:1]
        with self.assertRaises(ValueError):checked_index(cat,self.q)
        chapter['questionIds'].pop()
        chapter['title']='其他章节'
        with self.assertRaises(ValueError):checked_index(cat,self.q)
    def test_topic_prefix_only_on_segment_boundary(self):
        t=self.q[64]['topic']
        self.assertTrue(topic_matches(t,t));self.assertTrue(topic_matches(t,'宏观经济学 > '))
        self.assertFalse(topic_matches(t,'宏观'));self.assertFalse(topic_matches(t,'>'))
