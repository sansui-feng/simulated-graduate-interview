"""V13 integration regressions: only temporary history and synthetic inputs."""
import io, json, os, tempfile, unittest, re
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from d_backend.question_bank import load_questions, PUBLIC_FIELDS, BANK_PATH
from d_backend.track_guides import guides, review_payload
from d_backend.track_coach import make_track_coaching
from d_backend.coach_api import load_rubrics, CompatibleCoach, CoachKnowledge
from d_backend.knowledge import KnowledgeDemoProvider
from d_backend.studio import Studio
from d_backend.catalog import checked_index
ROOT=Path(__file__).resolve().parents[2]
TRACKS=("professional","academic")

class V13Bank(unittest.TestCase):
    def test_public_bank_and_two_track_guides(self):
        bank=load_questions(); self.assertEqual(len(bank),300)
        self.assertEqual([q["question_id"] for q in bank],[f"Q{i:03}" for i in range(1,301)])
        self.assertEqual(Counter(q["language"] for q in bank),{"zh":150,"en":150})
        self.assertEqual(Counter(q["topic"].split(" > ")[0] for q in bank),{"宏观经济学":50,"微观经济学":50,"投资学":45,"货币银行学":40,"公司金融":45,"计量经济学":40,"跨学科案例":30})
        self.assertEqual(len({q["stem"] for q in bank}),300)
        self.assertEqual(set(load_rubrics()),set(guides()))
        raw=bank[100:]
        self.assertTrue(all("原创模拟" in q["source"] and "非院校真题" in q["source"] for q in raw))
        self.assertTrue(all(set(q)==set(PUBLIC_FIELDS) for q in bank))
        blocks=re.findall(r"\x60\x60\x60json\s*\n(.*?)\n\x60\x60\x60",BANK_PATH.with_suffix(".md").read_text("utf8"),re.S)
        self.assertEqual([json.loads(x) for x in blocks],bank)
        self.assertEqual(len(checked_index(json.loads((ROOT/"d_backend/e_catalog.json").read_text("utf8")),bank)),300)
    def test_all_1200_rule_stages(self):
        for q in load_questions():
            notes=[]
            for track in TRACKS:
                first=make_track_coaching(q["question_id"],track,"初步判断。",None,q)
                review=make_track_coaching(q["question_id"],track,"初步判断。","核对题设。",q)
                g=review_payload(q["question_id"],track,"初步判断。","核对题设。")
                self.assertTrue(first["followup"] and review["feedback"] and review["improvement_task"])
                self.assertTrue(g["reference_answer"] and g["scoring_criteria"])
                notes.append((first["followup"],g["reference_answer"],g["scoring_criteria"]))
            self.assertTrue(all(a!=b for a,b in zip(*notes)),q["question_id"])

class V13State(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(prefix="v13-test-")
        self.addCleanup(self.t.cleanup)
        self.home=Path(self.t.name)
        self.kb=self.home/"no-source";self.kb.mkdir()
        env=patch.dict(os.environ,{"JINGWEI_KB_DIR":str(self.kb)})
        env.start();self.addCleanup(env.stop)
    def studio(self,fail=None):
        return Studio(self.home/"isolated.sqlite3",provider=KnowledgeDemoProvider(fail),retrieve=CoachKnowledge(),timeout=8)
    def test_missing_sources_and_persisted_direction_retry(self):
        notes=[]
        for track in TRACKS:
            s=self.studio("initial")
            try:
                _,pid=s.start_session({"interview_track":track,"questionId":"Q098"})
                _,d=s.submit(pid,"initial","贴息降低成本。")
                self.assertTrue(d["retryable"]);self.assertEqual(d["stage"],"initial_failed")
            finally:s.close()
            s=self.studio("revision")
            try:
                _,d=s.submit(pid,"initial",retry=True)
                self.assertEqual(d["interview_track"],track);self.assertIsNone(d["track_review"])
                self.assertNotIn("track_review",d["evidence"]["initial"])
                _,d=s.submit(pid,"revision","须考虑需求。")
                self.assertTrue(d["retryable"])
                _,d=s.submit(pid,"revision",retry=True)
                self.assertEqual(d["stage"],"complete")
                self.assertEqual(d["track_review"]["sources"],[])
                self.assertTrue(d["track_review"]["source_gaps"])
                self.assertEqual(d["track_review"]["interview_track"],track)
                notes.append((d["followup"],d["track_review"]["reference_answer"]))
            finally:s.close()
        self.assertNotEqual(notes[0],notes[1])
    def test_legacy_null_not_overwritten(self):
        s=self.studio()
        try:
            _,pid=s.start_session({"questionId":"Q001"})
            with s.connect(immediate=True) as c:
                row=c.execute("SELECT options FROM de_session").fetchone()
                opts=json.loads(row[0]);opts.pop("interview_track")
                c.execute("UPDATE de_session SET options=?",(json.dumps(opts),))
                c.execute("UPDATE practice SET interview_track=NULL")
        finally:s.close()
        s=self.studio()
        try:self.assertIsNone(s.data(pid)["interview_track"])
        finally:s.close()

class LocalWire:
    """Intercept calls locally. No internet, no API key, no actual model."""
    def __init__(self,style):self.style=style;self.calls=[]
    def open(self,req,timeout=None):
        body=json.loads(req.data)
        if self.style=="responses":sys=body["instructions"];inp=json.loads(body["input"])
        else:sys=body["messages"][0]["content"];inp=json.loads(body["messages"][1]["content"])
        label={"academic":"学硕","professional":"专硕"}[inp["interview_track"]]
        assert label in sys
        ref=inp["evidence_candidates"][0]
        self.calls.append((inp["interview_track"],inp["task"]))
        out={"followup":"该条件如何改变你的结论？"} if inp["task"]=="followup" else {"feedback":"本地契约回归。","gap":"仍要核对条件。","evidence":[{"hit_id":ref["hit_id"],"snippet":ref["snippet"]}]}
        data=json.dumps(out,ensure_ascii=False)
        result=({"choices":[{"message":{"content":data}}]} if self.style=="chat" else {"status":"completed","output":[{"type":"message","role":"assistant","content":[{"type":"output_text","text":data}]}]})
        return io.BytesIO(json.dumps(result,ensure_ascii=False).encode())

class ModelContract(unittest.TestCase):
    def test_eight_wire_requests_without_remote(self):
        def fixture(ctx,rules):
            return {"status":"found","gap":None,"hits":[{"id":"synthetic-local","text":"本段是完全虚构的契约测试文字，不是真实教材。","text_kind":"synthetic","source":{"type":"textbook","title":"合成教材","locator":"测试段","pdf_verified":False,"urls":[]}}]}
        calls=[]
        with tempfile.TemporaryDirectory(prefix="v13-wire-") as td, patch.dict(os.environ,{"JINGWEI_KB_DIR":td}):
            for style in ("chat","responses"):
                provider=CompatibleCoach({"MODEL_MODE":"compatible","MODEL_NAME":"local-fixture","MODEL_WIRE_API":style,"MODEL_BASE_URL":"http://127.0.0.1:9999/v1","MODEL_REASONING_EFFORT":"medium"})
                provider.client=LocalWire(style)
                s=Studio(Path(td)/(style+".sqlite3"),provider=provider,retrieve=fixture,timeout=8)
                try:
                    for track in TRACKS:
                        _,pid=s.start_session({"interview_track":track,"questionId":"Q300"})
                        _,d=s.submit(pid,"initial","核对条件。");self.assertEqual(d["stage"],"awaiting_revision")
                        _,d=s.submit(pid,"revision","区分风险和激励。");self.assertEqual(d["stage"],"complete")
                        self.assertEqual(d["track_review"]["reference_answer"],guides()["Q300"][track]["reference"])
                finally:s.close()
                calls+=provider.client.calls
        self.assertEqual(len(calls),8)
