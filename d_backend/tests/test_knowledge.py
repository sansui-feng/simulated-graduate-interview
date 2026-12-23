import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from d_backend.knowledge import KnowledgeAdapter, KnowledgeDemoProvider
from d_backend.question_bank import load_questions
from d_backend.service import PracticeService


def news(hit_id, review):
    return {"id": hit_id, "text": "合成新闻片段 " + hit_id, "text_kind": "news_snapshot",
            "supports": "仅测试位置映射", "source": {
                "type": "news", "review_status": review, "title": "虚构稿",
                "locator": "3:2", "urls": ["https://example.org/example"]}}


def found(*hits):
    return {"version": "1.0", "status": "found", "hits": list(hits), "gap": None,
            "evidence_gaps": [{"event": "演示", "items": ["缺后续数据"]}]}


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "round.sqlite3"
        self.lookup = Mock()
        self.adapter = KnowledgeAdapter(lookup=self.lookup)

    def practice(self, fail_once=None):
        # Pin the scenario, not the random generator. Other topics may legitimately skip lookup.
        question = next(q for q in load_questions() if q["question_id"] == "Q001")
        svc = PracticeService(self.path, provider=KnowledgeDemoProvider(fail_once),
                              retrieve=self.adapter, questions=[question])
        self.addCleanup(svc.close)
        _, data = svc.create()
        _, state = svc.submit(data["id"], "initial", "这是虚构初答")
        self.assertEqual(state["evidence"]["initial"]["status"], "skipped")
        self.lookup.assert_not_called()
        return svc, state

    def test_real_contract_keyword_arguments(self):
        svc, first = self.practice()
        self.lookup.return_value = {"version": "1.0", "status": "not_found", "hits": [],
                                    "gap": "无此日期数据"}
        _, done = svc.submit(first["id"], "revision", "2025-12-16 全日 DR007。测试答案不应整段送检。")
        self.lookup.assert_called_once_with(query="全日 DR007", source="data", period="2025-12-16")
        self.assertEqual(done["stage"], "complete")
        self.assertEqual(done["evidence"]["revision"],
                         {"status": "not_found", "gap": "无此日期数据", "sources": []})

    def test_custom_plan_and_path_rejection(self):
        request = {"source": "news", "query": "演示", "period": "2026-01",
                   "event": "事件", "news_url": "https://example.org/example", "limit": 2}
        lookup = Mock(return_value=found(news("a", "source_checked")))
        adapter = KnowledgeAdapter(lambda ctx, rules: request, lookup)
        self.assertEqual(adapter({}, {})["status"], "found")
        lookup.assert_called_once_with(**request)
        request["textbook_db"] = "unexpected.sqlite3"
        self.assertEqual(adapter({}, {})["error"]["code"], "invalid_request")
        self.assertEqual(lookup.call_count, 1)

    def test_mixed_news_only_checked_paragraph_saved(self):
        svc, first = self.practice()
        source = news("ok", "source_checked")
        self.lookup.return_value = found(news("unreviewed", "pending_review"), source)
        _, done = svc.submit(first["id"], "revision", "个人消费贷款贴息上限")
        evidence = done["evidence"]["revision"]
        self.assertEqual(evidence["pending_review_count"], 1)
        self.assertEqual(evidence["evidence_gaps"], self.lookup.return_value["evidence_gaps"])
        self.assertEqual(len(evidence["sources"]), 1)
        item = evidence["sources"][0]
        self.assertEqual(item["citation"], source["source"])
        self.assertEqual((item["source_hit_id"], item["text_kind"]), ("ok", "news_snapshot"))
        self.assertNotIn("unreviewed", json.dumps(done))
        self.lookup.reset_mock()
        self.lookup.return_value = {}
        self.assertEqual(svc.get(first["id"]), done)
        self.lookup.assert_not_called()

    def test_pending_and_unknown_news_not_cited(self):
        svc, first = self.practice()
        self.lookup.return_value = found(news("x", "pending_review"), news("y", None))
        _, done = svc.submit(first["id"], "revision", "个人消费贷款贴息")
        ev = done["evidence"]["revision"]
        self.assertEqual((ev["status"], ev["sources"], ev["pending_review_count"]), ("not_found", [], 2))
        self.assertIn("待核", ev["gap"])
        self.assertEqual(done["stage"], "complete")

    def test_index_error_is_not_generation_failure(self):
        svc, first = self.practice()
        self.lookup.return_value = {"version": "1.0", "status": "error", "hits": [],
                                    "error": {"code": "index_missing", "message": "private-path"}}
        _, done = svc.submit(first["id"], "revision", "我再核对传导机制。")
        self.assertEqual(done["evidence"]["revision"]["error"]["code"], "index_missing")
        self.assertNotIn("private-path", json.dumps(done))
        self.assertIsNone(done["generation_error"])
        self.assertEqual(done["stage"], "complete")

    def test_unavailable_retrieval_is_safe(self):
        svc, first = self.practice()
        self.lookup.side_effect = OSError("private-exception")
        _, done = svc.submit(first["id"], "revision", "2026-11 社融公告")
        self.lookup.assert_called_once_with(query="社融原始公告", source="announcement", period="2026-11")
        self.assertNotIn("private-exception", json.dumps(done))
        self.assertEqual(done["evidence"]["revision"]["error"]["code"], "retrieval_unavailable")
        self.assertEqual(done["stage"], "complete")

    def test_bad_results_fail_closed(self):
        adapter = KnowledgeAdapter(lambda ctx, rules: {"query": "演示"}, self.lookup)
        for bad in (None, {}, found(), found({"source": {}}),
                    {"version": "1.0", "status": "not_found", "hits": [news("x", "pending_review")]}):
            with self.subTest(result=bad):
                self.lookup.return_value = bad
                self.assertEqual(adapter({}, {})["error"]["code"], "invalid_response")

    def test_textbook_review_flag_and_explicit_retry(self):
        svc, first = self.practice("revision")
        hit = {"id": "book", "text": "合成教材片段", "text_kind": "textbook_transcript",
               "source": {"type": "textbook", "title": "演示书", "locator": "第 1 章",
                          "book_pages": [1, 2], "pdf_verified": False, "urls": []}}
        self.lookup.return_value = found(hit)
        _, failed = svc.submit(first["id"], "revision", "补充原有回答")
        self.assertTrue(failed["retryable"])
        _, done = svc.submit(first["id"], "revision", retry=True)
        self.assertEqual(done["revised_answer"], failed["revised_answer"])
        self.assertEqual(done["followup"], first["followup"])
        self.assertEqual(done["evidence"]["revision"]["sources"][0]["citation"], hit["source"])
        self.assertIn("尚未核对", done["gap"])
        self.assertEqual(svc.submit(first["id"], "revision", retry=True), (200, done))
        self.assertEqual(self.lookup.call_count, 2)

    def test_no_unrelated_islm_reference_for_bonds(self):
        context = {"stage": "revision", "question": {"topic": "超长期特别国债与财政扩张"},
                   "revised_answer": "应核对发行用途和期限。"}
        self.assertEqual(self.adapter(context, {})["status"], "skipped")
        self.lookup.assert_not_called()

    def test_english_financing_query(self):
        self.lookup.return_value = {"version": "1.0", "status": "not_found", "hits": [], "gap": "无记录"}
        context = {"stage": "revision", "revised_answer": "Social financing announcement 2026-11"}
        self.adapter(context, {})
        self.lookup.assert_called_once_with(query="社融原始公告", source="announcement", period="2026-11")
