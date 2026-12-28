"""Join C's auditable track evidence and the existing B contract. No network access."""
from c_knowledge.review_textbooks import review_catalog
from .track_evidence import get_track_evidence

def packet(ctx):
    qid=ctx["question"]["question_id"]; track=ctx["interview_track"]
    data=dict(get_track_evidence(qid,track))
    data["interview_track"]=track
    data.setdefault("sources",[]);data.setdefault("source_gaps",[])
    data.setdefault("improvement_task","")
    if ctx["stage"]=="revision":
        from .track_guides import review_payload
        data.update(review_payload(qid,track,ctx.get("initial_answer"),ctx.get("revised_answer")))
    if qid.startswith("Q") and qid[1:].isdigit() and int(qid[1:])>=101:
        data["source_gaps"]=[g for g in data["source_gaps"] if not g.startswith("该题未额外绑定")]
        if ctx["question"]["type"] in ("数据判断","财经材料"):
            data["source_gaps"].append("题内数值或情景是原创教学模拟，不是已发生事件或经核验的市场结果；不能据此推断现实效果。")
    return data

def blend(ctx,fallback,rules):
    p=ctx["track_packet"]
    hits=[]
    for i,s in enumerate(p.get("sources",[])):
        if not isinstance(s,dict): continue
        excerpt=s.get("excerpt") or s.get("snippet") or s.get("quote")
        # A paraphrase is not an original quotation. Only verifiable excerpts enter B's citation channel.
        if not isinstance(excerpt,str) or not excerpt.strip():continue
        kind=s.get("kind","document"); typ=kind if kind in ("textbook","data") else "news"
        loc=s.get("locator","")
        source={"type":typ,"title":s.get("title") or "本地核对资料","locator":loc,"path":s.get("path"),
                "chapter":s.get("chapter") or loc,"book_pages":s.get("book_pages"),
                "pdf_verified":(s.get("pdf_verified",s.get("verification")=="original_pdf_checked") if typ=="textbook" else None),"publisher":s.get("publisher"),"published_date":s.get("published_date") or s.get("date"),
                "urls":[s["url"]] if s.get("url") else [],"transcription":s.get("verification")}
        hits.append({"id":s.get("id") or f"track:{ctx['question']['question_id']}:{ctx['interview_track']}:{i+1}",
                     "text":excerpt,"source":source,"supports":s.get("claim") or s.get("supports"),"text_kind":"excerpt"})
    gaps=[str(g) for g in p.get("source_gaps",[]) if g]
    out=None
    if ctx["stage"]=="initial" or ctx["question"]["question_id"]=="Q001":
        out=fallback(ctx,rules)
        if out.get("status") in ("skipped","found"):
            return out
    if hits:
        return {"status":"found","hits":hits,"gap":"；".join(gaps) or None,"evidence_gaps":gaps,
                "queries":[ctx["question"]["question_id"],ctx["interview_track"]],"strategy":"curated_track_evidence"}
    if ctx["stage"] == "revision" and ctx["question"]["question_id"] in review_catalog():
        return {"status": "not_found", "hits": [], "gap": "；".join(gaps),
                "evidence_gaps": gaps, "queries": [ctx["question"]["question_id"]],
                "strategy": "curated_track_evidence"}
    if out is None:out=fallback(ctx,rules)
    if gaps:
        out={**out,"evidence_gaps":gaps,"gap":"；".join(dict.fromkeys(([out["gap"]] if out.get("gap") else [])+gaps))}
    return out
