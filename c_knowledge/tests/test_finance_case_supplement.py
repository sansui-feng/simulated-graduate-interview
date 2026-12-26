"""Strict whitelist and exact-question matching. No network or media is used."""
from collections import Counter
from unittest import TestCase
from unittest.mock import patch
from c_knowledge import finance_case_supplement as finance
from d_backend.question_bank import load_questions


class FinanceCaseSupplementTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.questions = {q["question_id"]: q for q in load_questions()}

    def test_verified_original_uploads_only(self):
        raw = finance._load(finance.CATALOG, "entries")
        catalog = finance._catalog()
        self.assertEqual(len(raw), 45)
        self.assertEqual(len(catalog), len(raw))
        self.assertEqual(len({r["source_id"] for r in raw}), 5)
        self.assertTrue(all(
            finance.is_whitelist_identity(r["source_id"], r["author_id"], r["author"], r["platform"])
            and r["copyright"] == 1 and r["verification"] == "public_finance_metadata"
            for r in raw
        ))

    def test_all_300_exact_coverage(self):
        count = Counter()
        for q in self.questions.values():
            result = finance.recommend_finance_case(q)
            count[result["status"]] += 1
            if result["status"] == "recommended":
                self.assertEqual(result["match_level"], "topic")
                item = result["material"]
                self.assertEqual(item["category"], "finance_case")
                self.assertEqual(item["kind"], "video")
                self.assertIn("不是标准答案", item["scope"])
                self.assertTrue(finance.is_whitelisted_material(item))
            else:
                self.assertIsNone(result["material"])
        self.assertEqual(count, {"recommended": 49, "no_match": 251})

    def test_preserves_original_four_reviewed_locators(self):
        for qid in ("Q011", "Q040", "Q058", "Q139"):
            card = finance.recommend_finance_case(self.questions[qid])["material"]
            self.assertEqual(card["author_id"], "520819684")
            self.assertEqual(card["playback"], {
                "bvid": "BV1S3411g7Gh", "part": 1, "start_seconds": 665})
            self.assertEqual(card["locator"], "P1 · 11:05")
            self.assertTrue(finance.is_whitelisted_material(card))

    def test_examples_and_whole_video_locations(self):
        examples = {
            "Q013": "BV1uC4y1q79G",
            "Q046": "BV19r421u7af",
            "Q081": "BV1dQ4y1e7Ki",
            "Q088": "BV1zC411a7xi",
            "Q155": "BV1kT411k7uD",
            "Q287": "BV1Zs4y1H7rj",
        }
        for qid, bv in examples.items():
            card = finance.recommend_finance_case(self.questions[qid])["material"]
            self.assertEqual(card["playback"], {"bvid": bv, "part": 1, "start_seconds": 0})
            self.assertEqual(card["locator"], "整段视频 · 从头播放")

    def test_no_match_untargeted_across_seven_subjects(self):
        # Legitimate bank questions without a reviewed topic link stay silent,
        # even if another question in that course has a video.
        for qid in ("Q017", "Q004", "Q007", "Q044", "Q020", "Q003", "Q291", "Q005"):
            result = finance.recommend_finance_case(self.questions[qid])
            self.assertEqual(result["status"], "no_match", qid)
            self.assertIsNone(result["material"], qid)

    def test_wrong_stem_reused_id_and_non_bank_question_rejected(self):
        q = self.questions["Q011"]
        self.assertIsNone(finance.recommend_finance_case({**q, "stem": "不同题干"})["material"])
        self.assertIsNone(finance.recommend_finance_case({**q, "topic": "宏观经济学 > 改题"})["material"])
        self.assertIsNone(finance.recommend_finance_case({**q, "question_id": "new"})["material"])

    def test_guard_blocks_impersonation_other_domains_fabricated_position(self):
        item = finance.recommend_finance_case(self.questions["Q011"])["material"]
        for changes in (
            {"author_id": "123456"}, {"author": "冒充小Lin说"}, {"source_id": "bili-iclab"},
            {"url": "https://www.bilibili.com.evil.test/video/BV1S3411g7Gh/"},
            {"url": "https://www.bilibili.com/video/BV1KP4y1678m/"},
            {"playback": {**item["playback"], "start_seconds": 120}},
            {"category": "subject"}, {"kind": "article"},
            {"metadata_checked_on": "2020-01-01"}
        ):
            self.assertFalse(finance.is_whitelisted_material({**item, **changes}), changes)
        self.assertFalse(finance.is_whitelist_identity("bili-xiaolin", "1234", "小Lin说", "bilibili"))

    def test_missing_optional_catalog_does_not_gate_answering(self):
        with patch.object(finance, "_catalog", side_effect=FileNotFoundError):
            r = finance.recommend_finance_case(self.questions["Q011"])
        self.assertEqual(r["status"], "search_incomplete")
        self.assertIsNone(r["material"])
