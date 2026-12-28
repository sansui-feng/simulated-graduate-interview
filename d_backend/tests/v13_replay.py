"""Opt-in real repository HTTP replay. Uses a temporary profile; never sends paid API requests."""
import argparse, json, subprocess, tempfile, urllib.request, urllib.error, time, re, uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--knowledge-root",type=Path)
    p.add_argument("--require-sources",action="store_true",help="require actual hits for the seven new benchmark questions; use only with complete authorized corpus")
    p.add_argument("--review-retrieval", action="store_true",
                   help="replay the 91 repaired questions with confirmed sources in both directions")
    args=p.parse_args()
    if not (ROOT/"e_frontend/dist/index.html").is_file():p.error("请先 npm --prefix e_frontend run build")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with tempfile.TemporaryDirectory(prefix="v13-http-") as td:
        cmd=["python","-B","-X","utf8",str(ROOT/"start.py"),"--port","0","--profile",td,"--no-open"]
        if args.knowledge_root:cmd+=["--knowledge-root",str(args.knowledge_root)]
        proc=subprocess.Popen(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding="utf8")
        try:
            line=proc.stdout.readline();url=re.search(r"http://127\.0\.0\.1:\d+",line)
            if not url:raise RuntimeError("入口启动失败："+line.strip())
            base=url[0]
            revision=None
            def req(path,body=None):
                r=urllib.request.Request(base+path,data=json.dumps(body,ensure_ascii=False).encode() if body is not None else None,headers={"Content-Type":"application/json",**({"X-Model-Revision":revision} if revision else {})})
                with opener.open(r,timeout=35) as f:return json.loads(f.read()) if f.headers.get_content_type()=="application/json" else f.read().decode("utf8")
            def wait(pid,stage):
                for _ in range(180):
                    r=req("/x/items/"+pid)
                    if r["stage"]==stage:return r
                    if r.get("retryable"):raise AssertionError((stage,r.get("generation_error")))
                    time.sleep(.2)
                raise TimeoutError(stage)
            health=req("/x/v13-health")
            assert health["questions"]==300 and health["provider"]=="demo"
            cat=req("/x/catalog");assert len(cat["questions"])==300
            revision=cat["model_revision"]
            expected={"question_id","type","topic","language","stem","material","source"}
            assert all(set(q)==expected for q in cat["questions"])
            assert "data-de-studio" in req("/")
            rows=[]
            qids = ("Q101","Q130","Q168","Q197","Q209","Q243","Q300","Q001","Q098")
            if args.review_retrieval:
                from c_knowledge.review_textbooks import review_catalog
                assert len(review_catalog()) == 90
                qids = sorted([*review_catalog(), "Q041"])
            for qid in qids:
                asks=[]
                for track in ("professional","academic"):
                    r=req("/x/sessions",{"questionId":qid,"interview_track":track,"client_request_id":"replay-"+uuid.uuid4().hex})
                    pid=r["id"];assert r["question"]["question_id"]==qid and not r.get("track_review")
                    req("/api/practice/"+pid+"/initial",{"answer":"我会先说明必要条件及实际判断。"})
                    r=wait(pid,"awaiting_revision");assert r["interview_track"]==track and not r.get("track_review")
                    req("/api/practice/"+pid+"/revision",{"answer":"需要核对题设、模型条件和现实约束。"})
                    r=wait(pid,"complete");review=r["track_review"]
                    assert review["interview_track"]==track and review["reference_answer"] and review["scoring_criteria"]
                    assert req("/x/items/"+pid)["track_review"]==review
                    if args.require_sources or args.review_retrieval:
                        assert review["sources"], (qid, track, review["source_gaps"])
                    if args.review_retrieval:
                        if qid == "Q041":
                            assert {s["locator"] for s in review["sources"]} == {"1:10", "1:11", "1:19"}
                            assert all(s["kind"] == "policy" and s["verification"] == "source_checked"
                                       and s["url"].startswith("https://") for s in review["sources"])
                            assert any("对照" in gap for gap in review["source_gaps"])
                        else:
                            assert [s["id"] for s in review["sources"]] == review_catalog()[qid]["passages"]
                            assert all(s["kind"] == "textbook" and s["verification"] == "local_transcript_checked"
                                       and "PDF 第" in s["locator"] for s in review["sources"])
                        assert r["evidence"]["revision"]["status"] == "found", (qid, track)
                    asks.append(r["followup"]);rows.append({"qid":qid,"track":track,"actual_sources":len(review["sources"])})
                assert asks[0]!=asks[1],qid
            # Print aggregate only; never write student answer text or raw retrieved passages into Git.
            print(json.dumps({"status":"PASS","health":health,"complete_sessions":len(rows),"sessions_with_sources":sum(v["actual_sources"]>0 for v in rows),**({} if args.review_retrieval else {"rows":rows})},ensure_ascii=False,indent=2))
        finally:
            proc.terminate();proc.wait(timeout=20);proc.stdout.close()
if __name__=="__main__":main()
