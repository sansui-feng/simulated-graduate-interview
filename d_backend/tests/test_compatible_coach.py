"""Local transport/contract tests. The simulator is not a model or student."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from d_backend.coach_api import CompatibleCoach, CoachKnowledge, load_rubrics, read_config
from d_backend.service import DemoProvider
from d_backend.studio import Studio
from c_knowledge.kb_paths import knowledge_root

def has_index():
    return (knowledge_root()/"01-教材知识库"/".textbook-index.sqlite3").is_file()

class Wire(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        s=self.server; req=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        p=json.loads(req["messages"][-1]["content"]); s.seen.append((self.path,self.headers["Authorization"],self.headers["Idempotency-Key"],p))
        if s.kind=="redirect":
            self.send_response(307);self.send_header("Location","/wrong");self.end_headers();return
        if s.kind=="fail":self.send_error(401);return
        if s.kind=="malformed": out={}
        else:
            first=p["task"]=="followup"; out={"followup":"哪一步没有解释？"} if first else {"gap":"再做一个边界检验。","feedback":"已补充货币需求到利率的联系。"}
            refs={h["hit_id"]:h["snippet"] for h in p["evidence_candidates"]}; firstid=next(iter(refs),"")
            out["evidence"]=[{"hit_id":"unknown","snippet":"不存在的资料"},{"hit_id":firstid,"snippet":"不是该段原文的文字"}] if s.kind=="bad-ref" else [{"hit_id":firstid,"snippet":refs[firstid][:10]}] if firstid else []
        if s.kind=="nonquestion":out["followup"]="不应作为追问的代答。"
        if s.kind=="multiquestion":out["followup"]="第一个？再一个？"
        blob=json.dumps({"choices":[{"message":{"content":json.dumps(out,ensure_ascii=False)}}]}).encode()
        self.send_response(200);self.send_header("Content-Length",str(len(blob)));self.end_headers();self.wfile.write(blob)

class Compatible(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.w=ThreadingHTTPServer(("127.0.0.1",0), Wire);self.w.kind="ok";self.w.seen=[]
        threading.Thread(target=self.w.serve_forever,kwargs={"poll_interval":.02},daemon=True).start()
        self.addCleanup(self.w.server_close);self.addCleanup(self.w.shutdown)
        self.cfg={"MODEL_MODE":"compatible","MODEL_BASE_URL":f"http://127.0.0.1:{self.w.server_port}/v1","MODEL_NAME":"fixture","MODEL_API_KEY":"SYNTHETIC-TEST-ONLY"}
        self.file=Path(self.tmp.name)/"config";self.file.write_text("\n".join(f"{k}={v}" for k,v in self.cfg.items()))
        self.db=Path(self.tmp.name)/"state.sqlite3"
    def service(self):
        self.s=Studio(self.db,provider=CompatibleCoach(read_config(self.file,{})),retrieve=CoachKnowledge())
        self.addCleanup(self.s.close)
        return self.s
    def start(self,s):return s.start_session({"practice_mode":"topic","questionId":"Q001","questionCount":1})[1]

    def test_config_nonexecuting_validation_and_precedence(self):
        self.assertEqual(read_config(self.file,{"MODEL_NAME":"override"})["MODEL_NAME"],"override")
        for changes in ({"MODEL_BASE_URL":"http://example.invalid/v1"},{"MODEL_BASE_URL":"https://user:pass@example.invalid"},
                        {"MODEL_BASE_URL":"https://example.invalid/v1?secret=1"},{"MODEL_NAME":"bad\nvalue"},
                        {"MODEL_BASE_URL":"https://example.invalid/v1","MODEL_API_KEY":""},{"MODEL_MODE":"demo"}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):read_config(self.file,changes)
        self.assertEqual(read_config(Path(self.tmp.name)/"absent",{})["MODEL_MODE"],"demo")
        self.file.write_text("MODEL_MODE=compatible");self.assertRaises(ValueError,read_config,self.file,{})
    def test_configured_transport_and_persisted_evidence(self):
        s=self.service();pid=self.start(s); self.assertEqual(len(s.index),300);self.assertEqual(len(load_rubrics()),300)
        ans="只知道投资变化方向。";_,x=s.submit(pid,"initial",ans)
        self.assertEqual(x["stage"],"awaiting_revision"); self.assertEqual(x["mode"],"compatible")
        path,auth,key,p=self.w.seen[0];self.assertEqual(path,"/v1/chat/completions");self.assertEqual(auth,"Bearer SYNTHETIC-TEST-ONLY");self.assertEqual(ans,p["first_answer"])
        self.assertEqual(p["retrieval_status"],"skipped");self.assertEqual(p["evidence_candidates"],[]);self.assertNotIn("reference_snippets",p);self.assertIn("交易性货币需求",p["internal_check"]);self.assertNotIn("internal_check",json.dumps(x,ensure_ascii=False))
        _,y=s.submit(pid,"revision","补充交易货币需求及利率环节。")
        self.assertEqual(y["stage"],"complete");self.assertEqual(y["provider_provenance"]["revision"]["model"],"fixture")
        from d_backend.track_evidence import get_track_evidence
        # Q001 can cite its separately checked local transcript even without a search index.
        if has_index() or get_track_evidence("Q001", "professional")["sources"]:
            src=y["evidence"]["revision"]["sources"][0];self.assertIn(src["grounded_quote"],src["snippet"])
        else:
            self.assertEqual(y["evidence"]["revision"]["sources"],[])
            self.assertTrue(y["evidence"]["revision"]["gap"])
        self.assertNotIn("SYNTHETIC-TEST-ONLY",json.dumps(y))
        self.assertEqual(self.w.seen[-1][-1]["asked"],x["followup"])
        with s.connect() as c:self.assertEqual([r[0] for r in c.execute("SELECT outcome FROM coach_attempt")],["success","success"])
    def test_actual_lookup_stage_policy_and_queries(self):
        from d_backend.question_bank import load_questions
        k=CoachKnowledge();q=load_questions()[0]
        ctx={"question":q,"stage":"initial","initial_answer":"只解释财政乘数。","revised_answer":""}
        first=k(ctx,{})
        self.assertEqual(first["status"],"skipped")
        self.assertEqual(first["queries"],[])
        verify=k({**ctx,"initial_answer":"想核对教材原文出处。"}, {})
        self.assertTrue(verify["queries"])
        second=k({**ctx,"stage":"revision","revised_answer":"补充货币供给和利率。"}, {})
        self.assertTrue(second["queries"])
        self.assertEqual(second["strategy"],"deterministic_topic_and_verification")
        if has_index():
            self.assertEqual(verify["status"],"found")
            self.assertEqual(second["status"],"found")
            self.assertTrue(all(h["source"].get("pdf_verified") is False for h in second["hits"]))
        else:
            for response in (verify,second):
                self.assertIn(response["status"],("error","not_found"))
                self.assertTrue(response["gap"])
                self.assertEqual(response["hits"],[])

    def test_anchored_source_resolves_real_file_and_requested_chapter(self):
        from c_knowledge.retrieve import retrieve, ROOT
        r=retrieve("久期",source="textbook",book="投资学精要",chapter_number=11,limit=2)
        if not has_index():
            self.assertEqual(r["status"],"error")
            self.assertEqual(r["error"]["code"],"index_missing")
            self.assertEqual(r["hits"],[])
            return
        self.assertEqual(r["status"],"found")
        for h in r["hits"]:
            src=h["source"]; doc=knowledge_root()/Path(src["path"]).relative_to("c_knowledge");self.assertTrue(doc.is_file())
            self.assertIn('id="'+src["fragment"]+'"',doc.read_text())
            self.assertTrue(src["chapter"].startswith("第11章"))
        self.assertEqual(retrieve("久期",source="textbook",chapter_number=-1)["status"],"error")
        r=retrieve("durationalxyzfiction",source="textbook",book="投资学精要",chapter_number=11)
        self.assertEqual(r["status"],"not_found")

    def test_bad_reference_dropped_not_fabricated(self):
        self.w.kind="bad-ref";s=self.service();pid=self.start(s);_,x=s.submit(pid,"initial","无来源练习")
        self.assertEqual(x["evidence"]["initial"]["sources"],[]);self.assertTrue(x["evidence"]["initial"]["gap"])
    def test_fail_retry_same_record_redaction_malformed_redirect(self):
        s=self.service()
        for k in ("redirect","malformed","fail","nonquestion","multiquestion"):
            with self.subTest(k=k):
                self.w.kind=k;pid=self.start(s);_,x=s.submit(pid,"initial","合成初答。")
                self.assertEqual(x["next_action"],"retry_initial");self.assertFalse(x["followup"])
                self.assertNotIn("SYNTHETIC-TEST-ONLY",json.dumps(x)); n=len(self.w.seen)
                self.w.kind="ok";_,x=s.submit(pid,"initial",retry=True)
                self.assertEqual(x["id"],pid);self.assertEqual(x["initial_answer"],"合成初答。")
                self.assertEqual(x["next_action"],"submit_revision")
                self.assertEqual(self.w.seen[n-1][2],self.w.seen[n][2])
                self.assertTrue(all(x[0]=="/v1/chat/completions" for x in self.w.seen))
    def test_restart_does_not_relabel_or_fabricate_old_mode(self):
        s=self.service();pid=self.start(s);s.submit(pid,"initial","第一次练习。")
        other=Studio(self.db,provider=DemoProvider());self.addCleanup(other.close)
        self.assertEqual(other.data(pid)["mode"],"compatible")
        _,record=other.submit(pid,"revision","示范重答。")
        self.assertEqual(record["mode"],"mixed");self.assertEqual(record["provider_provenance"]["revision"]["mode"],"demo")
        with other.connect() as c:c.execute("UPDATE practice SET initial_provider=NULL,revision_provider=NULL,creation_provider=NULL WHERE id=?",(pid,))
        self.assertEqual(other.data(pid)["mode"],"unknown")
