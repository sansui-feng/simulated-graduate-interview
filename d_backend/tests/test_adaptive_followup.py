"""Adaptive follow-up regressions: constructed answers, no provider key or remote calls."""
import tempfile
import unittest
from pathlib import Path

from d_backend.coach_contract import instruction
from d_backend.coach_api import load_rubrics
from d_backend.knowledge import KnowledgeDemoProvider
from d_backend.question_bank import load_questions
from d_backend.studio import Studio
from d_backend.track_coach import make_track_coaching, TRACKS
from d_backend.track_guides import model_guide, get_guide

BANK = {q["question_id"]: q for q in load_questions()}
Q011 = (
    "贴息可以促进消费。",
    "财政补贴降低居民实付利率，居民借贷成本下降，可能增加消费。",
    "财政补贴降低居民实付利率，居民借贷成本下降，可能增加消费；如果收入预期下降则未必增加。",
)


def coach(qid, track, answer, revision=None):
    return make_track_coaching(qid, track, answer, revision, BANK[qid])


class AdaptiveFollowup(unittest.TestCase):
    def test_q011_three_answers_through_real_practice_service(self):
        expected = {"professional": ("中间环节", "收入预期", "新增消费"),
                    "academic": ("传导", "条件", "比较")}
        with tempfile.TemporaryDirectory() as tmp:
            def missing(ctx, rules):
                return {"status": "not_found", "hits": [], "gap": "本地合成测试无来源。", "error": None}
            s = Studio(Path(tmp)/"test.sqlite3", provider=KnowledgeDemoProvider(), retrieve=missing, timeout=8)
            try:
                tracks = []
                for track in TRACKS:
                    questions = []
                    for answer, term in zip(Q011, expected[track]):
                        _, pid = s.start_session({"questionId": "Q011", "interview_track": track})
                        _, state = s.submit(pid, "initial", answer)
                        self.assertEqual(state["stage"], "awaiting_revision")
                        question = state["followup"]
                        self.assertIn(term, question)
                        self.assertEqual(question.count("？"), 1)
                        self.assertIsNone(state["track_review"])
                        questions.append(question)
                        _, review = s.submit(pid, "revision", "我需要比较实际消费与原本会发生的消费。")
                        self.assertEqual(review["stage"], "complete")
                        self.assertEqual(review["followup"], question)
                    self.assertEqual(len(set(questions)), 3)
                    tracks.append(questions)
                self.assertTrue(all(a != b for a, b in zip(*tracks)))
            finally:
                s.close()

    def test_q011_error_precedes_direction_and_negation_is_not_error(self):
        wrong = "财政贴息就是央行降息。"
        corrected = "贴息由财政预算承担，不改变央行政策利率。"
        for tr in TRACKS:
            self.assertTrue(coach("Q011", tr, wrong)["concept_error"])
            self.assertIn("谁承担", coach("Q011", tr, wrong)["followup"])
            self.assertFalse(coach("Q011", tr, "不能说财政贴息就是央行降息。")["concept_error"])
            self.assertFalse(coach("Q011", tr, wrong, corrected)["concept_error"])
            self.assertTrue(coach("Q011", tr, wrong, "我不知道。")["concept_error"])
            self.assertTrue(coach("Q011", tr, "住户短期贷款就是消费贷。")["concept_error"])
        self.assertEqual(coach("Q011", TRACKS[0], wrong)["followup"], coach("Q011", TRACKS[1], wrong)["followup"])

    def test_generic_chinese_english_progression(self):
        cases = {
            "Q016": ("不知道。", "资本流动会导致汇率变化。", "因为资本流动导致汇率变化，如果资本不完全流动，结果可能变化。", "因为资本流动导致汇率变化，如果资本不完全流动，结果可能变化，需要比较数据。"),
            "Q052": ("I do not know.", "Risk factors matter because they explain returns.", "Risk factors matter because they explain returns, if the assumptions hold.", "Risk factors matter because they explain returns, if the assumptions hold; compare the data.")}
        for qid, answers in cases.items():
            for track in TRACKS:
                with self.subTest(qid=qid, track=track):
                    result = [coach(qid, track, a)["followup"] for a in answers]
                    self.assertEqual(len(set(result)), 4)
                    self.assertTrue(all(("?" in x) if BANK[qid]["language"] == "en" else ("？" in x) for x in result))

    def test_authored_numeric_question_not_discarded(self):
        answer = "K=6, L=24, cost=48."
        for track in TRACKS:
            self.assertEqual(coach("Q150",track,answer)["followup"],get_guide("Q150",track)["followup"])

    def test_online_instruction_requires_answer_specific_reason_not_fixed_probe(self):
        system = instruction("followup")
        self.assertIn("若初答已覆盖，必须改问", system)
        self.assertIn("diagnosis.reason", system)
        self.assertIn("不能因出现术语就认定理解", system)
        internal = model_guide("Q011", "academic", load_rubrics()["Q011"])
        self.assertIn("不得机械照抄", internal)
        self.assertIn(get_guide("Q011", "academic")["followup"], internal)


if __name__ == "__main__":
    unittest.main()
