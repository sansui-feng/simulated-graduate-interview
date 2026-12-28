"""Regression for audit #4: assertions must belong to the student, not to a quotation."""
import tempfile
import unittest
from pathlib import Path

from d_backend.knowledge import KnowledgeDemoProvider
from d_backend.studio import Studio
from d_backend.track_coach import TRACKS, make_track_coaching

WRONG = "政府购买增加使LM右移"
REFUTED = WRONG + "，这个说法是错误的。应当是IS右移，LM不变。"
DENIAL = "我不认为是IS右移。"
RIGHT = "我的判断是政府购买增加使 IS 曲线向右移动，货币供给不变，LM 不动。"


def coaching(track, first=WRONG, revision=None):
    return make_track_coaching("Q001", track, first, revision)


class RuleCoachStance(unittest.TestCase):
    def test_refutation_quotation_and_question_are_not_endorsements(self):
        examples = [
            REFUTED, WRONG + "。这个说法是错误的。",
            WRONG + "是不正确的。", WRONG + "，对吗？", WRONG + "吗？",
            "有人说：" + WRONG + "。", "有人说，" + WRONG + "。",
            "如果" + WRONG + "，那么利率会怎样？",
            "我并不认为" + WRONG + "。", "政府购买增加不会使LM右移。",
            "“" + WRONG + "”并不是我的结论。",
        ]
        for track in TRACKS:
            for text in examples:
                with self.subTest(track=track, text=text):
                    self.assertFalse(coaching(track, text)["concept_error"])

    def test_mention_is_not_a_correction(self):
        for track in TRACKS:
            for text in (DENIAL, "IS右移吗？", "不可能是IS右移。",
                         "另一位同学说：IS右移。", "他说“IS右移”。",
                         "IS右移，这个结论是错的。", "IS右移是错误的。",
                         "IS右移，LM也右移。", "我还没有结论。"):
                with self.subTest(track=track, text=text):
                    result = coaching(track, revision=text)
                    self.assertTrue(result["concept_error"])
                    self.assertNotIn("已经重新限定", result["feedback"])
                    self.assertIn("不能确认", result["feedback"])

    def test_real_wrong_assertion_and_clear_correction_still_work(self):
        for track in TRACKS:
            for text in (WRONG, "有人说：“结论还需验证”。但我的看法是" + WRONG + "。",
                         "有人说，" + WRONG + "，这是错误的。我的观点是财政扩张使IS左移。"):
                with self.subTest(track=track, text=text):
                    self.assertTrue(coaching(track, text)["concept_error"])
            for text in (RIGHT, "我不是说LM右移，而是IS右移。", "“LM右移”不对，应当是IS右移。"):
                with self.subTest(track=track, text=text):
                    result = coaching(track, revision=text)
                    self.assertFalse(result["concept_error"])
                    self.assertIn("重新限定", result["feedback"])

    def test_actual_studio_round_with_unresolved_and_resolved_revision(self):
        # Same backend/provider chain as launcher rule-mode. No real personal answers/key.
        def missing(_ctx, _rules):
            return {"status": "not_found", "hits": [], "gap": "合成测试。", "error": None}

        with tempfile.TemporaryDirectory() as tmp:
            studio = Studio(Path(tmp) / "rule.sqlite3", provider=KnowledgeDemoProvider(),
                            retrieve=missing, timeout=8)
            try:
                for track in TRACKS:
                    for revision, expected in ((DENIAL, "不能确认"), (RIGHT, "与参考方向一致的线索")):
                        _, pid = studio.start_session({"questionId": "Q001", "interview_track": track})
                        _, first = studio.submit(pid, "initial", WRONG)
                        self.assertIn("首先改变哪个市场", first["followup"])
                        _, final = studio.submit(pid, "revision", revision)
                        self.assertEqual("complete", final["stage"])
                        self.assertIn(expected, final["feedback"])
                        self.assertEqual(final["feedback"], studio.get(pid)["feedback"])
                    _, pid = studio.start_session({"questionId": "Q001", "interview_track": track})
                    _, first = studio.submit(pid, "initial", REFUTED)
                    self.assertNotIn("首先改变哪个市场", first["followup"])
            finally:
                studio.close()


if __name__ == "__main__":
    unittest.main()
