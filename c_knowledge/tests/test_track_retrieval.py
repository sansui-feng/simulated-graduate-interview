
import unittest
from pathlib import Path
from unittest.mock import patch

from c_knowledge import kb_paths, news_retrieval
from c_knowledge import retrieve as retrieval
from d_backend import track_evidence as evidence


class TrackRetrievalContract(unittest.TestCase):
    def test_invalid_track_rejected(self):
        self.assertEqual(retrieval.retrieve("投资", interview_track="unknown")["error"]["code"], "invalid_request")
        with self.assertRaises(ValueError):
            evidence.get_track_evidence("Q098", "unknown")

    def test_missing_archive_does_not_poison_textbook_queries(self):
        with patch.object(news_retrieval, "ARCHIVE", Path(__file__) / "absent"):
            self.assertEqual(news_retrieval.named_events("IS-LM"), [])

    def test_no_archive_no_verified_cards(self):
        missing = (Path(__file__) / "absent").resolve()
        with patch.object(evidence, "_root", return_value=missing):
            for q in ("Q001", "Q084", "Q098"):
                for direction in ("professional", "academic"):
                    with self.subTest(q=q, direction=direction):
                        info = evidence.get_track_evidence(q, direction)
                        self.assertEqual(info["sources"], [])
                        self.assertTrue(info["source_gaps"])
                        self.assertTrue(info["improvement_task"])

    def test_policy_hash_mismatch_not_reported_as_checked(self):
        row = {"event":"test", "path":"c_knowledge/demo.md", "title":"示例通知",
               "locator":"1:1", "sha256":"0"*64}
        import json
        def fixture(p):
            if p == evidence.CHECKED:
                return json.dumps([row])
            return "### 1:1\n这是演示文本而不是经过核验的段落。\n"
        with patch.object(evidence, "_text", side_effect=fixture):
            cards, gaps = evidence._records(kb_paths.SOURCE_ROOT, "test")
        self.assertEqual(cards, [])
        self.assertEqual(len(gaps), 1)

    def test_direction_queries_keep_facts_and_theory_separate(self):
        calls=[]
        def fake(query, **kwargs):
            calls.append(kwargs)
            if kwargs['source'] == 'news':
                return dict(hits=[{'source':{'review_status':'pending_review'}}], error=None,gap=None)
            return dict(hits=[{'source':{'type':'textbook'}}],error=None,gap=None)
        with patch.object(retrieval, 'retrieve', side_effect=fake):
            p=retrieval.topic_evidence('中小微企业贷款贴息','professional',3,Path('unused'))
            a=retrieval.topic_evidence('中小微企业贷款贴息','academic',3,Path('unused'))
        self.assertEqual([x['source'] for x in calls],['textbook','news','textbook'])
        self.assertEqual((calls[0]['book'],calls[0]['chapter_number']),('公司理财',6))
        self.assertEqual((calls[2]['book'],calls[2]['chapter_number']),('宏观经济学',17))
        self.assertEqual(p['pending_review_count'],1)
        self.assertTrue(p['news_gap'])
        self.assertEqual(a['hits'],[{'source':{'type':'textbook'}}])

if __name__ == "__main__":
    unittest.main()
