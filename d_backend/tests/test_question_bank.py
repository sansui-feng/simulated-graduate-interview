"""D's default question source and record compatibility."""
import json
from collections import Counter
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from d_backend.question_bank import BANK_PATH, PUBLIC_FIELDS, TYPES, load_questions
from d_backend.service import PracticeService


class QuestionBankTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "test.sqlite3"
        self.bank = json.loads(BANK_PATH.read_text(encoding="utf-8"))

    def test_v1_bank_and_all_snapshots(self):
        self.assertEqual(len(self.bank), 300)
        self.assertEqual({q["question_id"] for q in self.bank}, {f"Q{i:03d}" for i in range(1, 301)})
        self.assertEqual(Counter((q["type"], q["language"]) for q in self.bank),
                         {("经典模型","zh"):48,("经典模型","en"):38,("财经材料","zh"):36,("财经材料","en"):33,
                          ("数据判断","zh"):35,("数据判断","en"):56,("概念辨析","zh"):31,("概念辨析","en"):23})
        self.assertEqual(Counter(q["type"] for q in self.bank[:100]), {kind:25 for kind in TYPES})
        self.assertEqual(Counter(q["language"] for q in self.bank[:100]), {"zh":50,"en":50})
        service = PracticeService(self.db)
        self.addCleanup(service.close)
        self.assertEqual(service.questions, self.bank)
        # Control the draw order in this test only; cover each question exactly once.
        with patch("d_backend.service.random.choice", side_effect=lambda pool: pool[self.index]):
            for self.index, question in enumerate(self.bank):
                with self.subTest(question=question["question_id"]):
                    _, data = service.create()
                    self.assertEqual(set(data["question"]), set(PUBLIC_FIELDS))
                    self.assertEqual(data["question"], question)
                    self.assertEqual(service.get(data["id"]), data)
                    _, first = service.submit(data["id"], "initial", "Initial answer")
                    self.assertTrue(first["followup"].startswith(
                        "[Demo]" if question["language"] == "en" else "【演示追问】"))

    def test_original_snapshot_survives_bank_change(self):
        service = PracticeService(self.db)
        try:
            _, first = service.create("same-draw")
        finally:
            service.close()
        changed = dict(first["question"], stem="更换后的题干")
        reopened = PracticeService(self.db, questions=[changed])
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.get(first["id"]), first)
        self.assertEqual(reopened.create("same-draw"), (200, first))
        self.assertEqual(reopened.create()[1]["question"], changed)

    def test_file_validation_and_optional_material(self):
        path = self.root / "questions.json"
        with self.assertRaisesRegex(ValueError, "正式题库"):
            load_questions(path)
        valid = self.bank[0].copy()
        valid.pop("material")
        path.write_text(json.dumps([valid]), encoding="utf-8")
        self.assertEqual(load_questions(path)[0]["material"], "")
        for items in ([], [valid, valid], [dict(valid, language="invalid")],
                      [dict(valid, type="unknown")], [dict(valid, rubric="internal")],
                      [dict(valid, stem=" ")], [dict(valid, material=10)]):
            path.write_text(json.dumps(items), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_questions(path)
