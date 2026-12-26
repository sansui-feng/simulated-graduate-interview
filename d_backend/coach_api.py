"""Local candidate for B v2.1 with legacy response compatibility. Server-side only."""
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from .service import ProviderFailure
from .question_bank import BANK_PATH, load_questions
from .knowledge import KnowledgeAdapter, demo_query, configure_c_root

CFG = {"MODEL_MODE", "MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY","MODEL_WIRE_API","MODEL_REASONING_EFFORT","MODEL_VERBOSITY","MODEL_TIMEOUT_SECONDS","MODEL_JSON_MODE"}
from .coach_contract import SHAPES, instruction, parse, to_evidence
RULES_VERSION = "B-v2.1"
def read_config(path=None, environ=None):
    """No shell, expansions or commands. Process environment takes precedence."""
    file = Path(path) if path is not None else BANK_PATH.parents[1] / ".env"
    cfg = {}
    if file.is_file():
        for line in file.read_text(encoding="utf-8-sig").splitlines():
            line=line.strip()
            if not line or line.startswith("#"): continue
            key,sep,value=line.partition("=")
            if not sep: raise ValueError("配置文件须逐行填写 名称=值。")
            key=key.strip(); value=value.strip()
            if key in CFG:
                if len(value)>=2 and value[0]==value[-1] and value[0] in ("'",'"'): value=value[1:-1]
                cfg[key]=value
    env=os.environ if environ is None else environ
    cfg.update({k:env[k] for k in CFG if k in env})
    mode=cfg.get("MODEL_MODE","").strip() or ("compatible" if any(cfg.get(k) for k in CFG-{"MODEL_MODE"}) else "demo")
    if mode not in ("compatible","demo"): raise ValueError("MODEL_MODE 须为 compatible 或 demo。")
    if mode=="demo" and any(cfg.get(k) for k in CFG-{"MODEL_MODE"}):
        raise ValueError("demo 模式不应配置模型或密钥；要启用请改为 compatible。")
    if mode=="compatible":
        try:
            base=cfg.get("MODEL_BASE_URL",""); u=urlsplit(base)
            loop=u.hostname in ("localhost","127.0.0.1","::1")
            good=(u.scheme=="https" or (loop and u.scheme=="http")) and u.hostname and not (u.username or u.password or u.query or u.fragment) and not any(ch.isspace() or ord(ch)<32 for ch in base)
            _=u.port
        except ValueError: good=False
        if not good: raise ValueError("请填写 HTTPS 模型 Base URL（仅本机允许使用 HTTP），不能带账号、查询参数或片段。")
        if not re.fullmatch(r"[\w./:@+\-]{1,160}",cfg.get("MODEL_NAME","")): raise ValueError("请填写服务商给出的 MODEL_NAME。")
        if not loop and not cfg.get("MODEL_API_KEY","").strip(): raise ValueError("远端服务需在本机配置 MODEL_API_KEY。")
        if any(ord(c)<33 or ord(c)>126 for c in cfg.get("MODEL_API_KEY","")): raise ValueError("请检查密钥中是否误带空白或换行。")
        wire=cfg.get("MODEL_WIRE_API") or "chat"
        if wire not in ("chat","responses"): raise ValueError("MODEL_WIRE_API 须为 chat 或 responses。")
        if wire=="responses":
            if cfg.get("MODEL_REASONING_EFFORT","") not in ("","none","minimal","low","medium","high","xhigh"):raise ValueError("无效的 Responses 推理等级。")
            if cfg.get("MODEL_VERBOSITY","") not in ("","low","medium","high"):raise ValueError("无效的 Responses 文本详细程度。")
            if cfg.get("MODEL_JSON_MODE","") not in ("","prompt","format"):raise ValueError("MODEL_JSON_MODE 须为 prompt 或 format。")
        try: seconds=int(cfg.get("MODEL_TIMEOUT_SECONDS") or (180 if wire=="responses" else 95))
        except ValueError: raise ValueError("MODEL_TIMEOUT_SECONDS 须为 5–240 整数。") from None
        if not 5<=seconds<=240:raise ValueError("MODEL_TIMEOUT_SECONDS 须为 5–240 整数。")
    return {**cfg,"MODEL_MODE":mode}

def load_rubrics():
    text=BANK_PATH.with_suffix(".md").read_text(encoding="utf-8")
    blocks=re.split(r'^## (Q\d{3})[^\n]*\n',text,flags=re.M)
    guides={}
    for qid,block in zip(blocks[1::2],blocks[2::2]):
        marker="**组内参考思路**"
        if marker not in block or qid in guides: raise ValueError("A 题库讲解与题号不匹配。")
        guides[qid]=block.split(marker,1)[1].split("\n## ",1)[0].strip()
    if set(guides)!={q["question_id"] for q in load_questions()}: raise ValueError("A 题库讲解与题号不匹配。")
    cautions={
        "Q065":"失业率变化需比较相对变化；新登记就业数不等于就业存量变化。",
        "Q073":"成本每次单边0.2%，未给换手率，无法独立推出净回报；勿按单次往返假设擅自改题面。",
        "Q077":"现金流时点不同时，即使规模相等也不能保证NPV/IRR排序一致。",
        "Q083":"题面未给2024年归母净利润数值，不要求学生复述内部参考的确切数值。",
        "Q084":"年末TTM与自然年净利润口径可能不同，不能用数值差异直接判错，待C确认。",
    }
    for qid, note in cautions.items():
        guides[qid]="【组内待复核：不要据此扣评学生】"+note+"\n"+guides[qid]
    return guides

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args): return None

def live_plan(ctx,rules):
    q=ctx["question"]; topic=q["topic"]
    # Reuse the existing data/announcement/news routes, but only for matching question topics.
    text=(ctx.get("initial_answer") if ctx["stage"]=="initial" else ctx.get("revised_answer")) or ""
    searchable = q["stem"]+" "+q["material"]+" "+topic
    factual = ("个人消费贷款贴息","DR007","社融","社会融资规模","social financing")
    relevant=any(k.lower() in searchable.lower() for k in factual)
    explicit = bool(re.search(r"核对|查证|原文|出处|页码|公告|数据口径|verify|check (?:the|a) (?:source|definition)|citation|source document|announcement",text,re.I))
    # B R1.4: do not prefill material for ordinary initial reasoning gaps.
    # Only a known factual lookup or explicit verification need calls C before follow-up.
    if ctx["stage"]=="initial" and not (relevant or explicit):
        return None
    if relevant:
        req=demo_query({**ctx,"stage":"revision","revised_answer":text},rules)
        if req and req["source"]!="textbook": return req
    parts=topic.split(" > ")
    if len(parts)!=4: return None
    book=re.search("《(.+?)》",parts[1])
    if not book: return None
    query="政府购买 收入 货币需求 利率" if q["question_id"]=="Q001" else parts[-1]
    chapter=re.search(r"第\s*(\d+)\s*章",parts[2])
    if not chapter: return None
    return {"source":"textbook","book":book[1],"chapter_number":int(chapter[1]),"query":query,"limit":3}

class CoachKnowledge(KnowledgeAdapter):
    def __init__(self):
        configure_c_root()
        super().__init__(plan=live_plan)
        snapshot=Path(__file__).with_name("topic_excerpts.json")
        self.snapshot=json.loads(snapshot.read_text(encoding="utf8")) if snapshot.is_file() else {}
    def __call__(self,ctx,rules):
        base=live_plan(ctx,rules)
        queries=[]
        def lookup(req):
            if req is None:
                return {"status":"skipped","hits":[],"gap":None}
            queries.append(req["query"])
            return KnowledgeAdapter(plan=lambda *_:req)(ctx,rules)
        def report(out):
            return {**out,"queries":list(dict.fromkeys(queries)),
                    "strategy":"deterministic_topic_and_verification" if queries else "not_needed"}
        out=lookup(base)
        if (base and ctx["stage"]=="revision" and base.get("source")=="textbook"
                and out.get("status")=="error" and out.get("error",{}).get("code")=="index_missing"
                and not os.getenv("DE_C_KNOWLEDGE_ROOT")):
            hits=self.snapshot.get(ctx["question"]["question_id"],[])
            if hits:
                return {"status":"found","hits":hits,
                        "gap":"完整C索引未附；本轮候选来自12/26组内已提取的短节选，未实时全文检索。",
                        "queries":queries,"strategy":"portable_c_snapshot"}
        if base is None or out.get("status")=="error":return report(out)
        # Topic labels often join two concepts; C requires real individual concepts to match.
        # Do not fall back to a generic chapter heading: a book/section alone is not supporting evidence.
        if ctx["question"]["question_id"]=="Q001" and ctx["stage"]=="revision":
            extra=lookup({"source":"textbook","query":"IS-LM 财政扩张","book":"宏观经济学","chapter_number":12,"limit":2})
            if extra["status"]=="found":
                out={**extra,"hits":list({h["id"]:h for h in extra["hits"]+out["hits"]}.values())[:3]}
        if out.get("status")=="not_found":
            if base and base.get("source")=="textbook":
                terms=list(dict.fromkeys(x.strip() for x in re.split(r"与|以及|、|，|,|\s+(?:and|versus|vs\.?)\s+",base["query"],flags=re.I) if 2<=len(x.strip())<=70 and x.strip()!=base["query"]))
                for term in terms[:2]:
                    alt=lookup({**base,"query":term})
                    if alt.get("status")=="found":out=alt;break
        if ctx["question"]["question_id"]=="Q001" and ctx["stage"]=="initial" and out.get("status")=="found":
            # Adjacent OCR paragraphs split the money-market mechanism from the investment effect.
            # Select only paragraphs explicitly covering one of those mechanisms, not nearby exercises.
            second=lookup({"source":"textbook","query":"IS-LM 财政扩张","book":"宏观经济学","chapter_number":12,"limit":2})
            hits=out["hits"]+second.get("hits",[])
            out={**out,"hits":list({h["id"]:h for h in hits if any(t in h["text"] for t in ("更高的货币需求","部分抵消了政府购买"))}.values())}
        if out.get("status")!="found": return report(out)
        chapter=lambda x: re.search(r"第\s*([0-9]+)\s*章",x or "")
        ch=chapter(ctx["question"]["topic"])
        hits=[h for h in out["hits"] if h["source"]["type"]!="textbook" or (ch and (m:=chapter(h["source"].get("chapter"))) and m[1]==ch[1])]
        return report({**out,"hits":hits[:3]} if hits else {"status":"not_found","hits":[],"gap":"未找到与本题指定章节一致的可核对片段。"})

class CompatibleCoach:
    mode="compatible"
    rules_id=RULES_VERSION
    def __init__(self,cfg,timeout=95):
        self.model=cfg["MODEL_NAME"];self.wire=cfg.get("MODEL_WIRE_API") or "chat"
        self.url=cfg["MODEL_BASE_URL"].rstrip("/") + ("/responses" if self.wire=="responses" else "/chat/completions")
        self.effort=cfg.get("MODEL_REASONING_EFFORT","");self.verbosity=cfg.get("MODEL_VERBOSITY","");self.json_mode=cfg.get("MODEL_JSON_MODE") or "format"
        self.key=cfg.get("MODEL_API_KEY","");self.timeout=int(cfg.get("MODEL_TIMEOUT_SECONDS") or (180 if self.wire=="responses" else timeout))
        self.rubrics=load_rubrics()
        self.client=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())

    def generate(self,ctx):
        initial=ctx["stage"]=="initial"; q=ctx["question"]
        # The provider does not receive database/session IDs in the text, source paths, or other students' records.
        refs={}
        for h in ctx["retrieval"]["hits"]:
            snippet=h["snippet"]
            pos=next((snippet.index(term) for term in ("更高的货币需求","部分抵消了政府购买") if term in snippet),0) if q["question_id"]=="Q001" else 0
            start=max(0,pos-270); refs[h["id"]]=snippet[start:start+700]
        task="followup" if initial else "review"
        system=instruction(task)
        candidates=[]
        for h in ctx["retrieval"]["hits"]:
            item=to_evidence(h,refs[h["id"]])
            item["source"].pop("path",None)
            candidates.append(item)
        payload={"task":task,"question":{k:q[k] for k in ("question_id","stem","material","language","type")},
                 "internal_check":self.rubrics[q["question_id"]],"first_answer":ctx["initial_answer"],
                 "evidence_candidates":candidates,
                 "retrieval_status":ctx["retrieval"]["status"],"retrieval_gap":ctx["retrieval"].get("gap"),
                 "retrieval_queries":ctx["retrieval"].get("queries",[]),
                 "output_shape":{**SHAPES[task],"status":"ok|degraded","degrade_note":"","rules_hit":[]}}
        if not initial:payload.update(asked=ctx["followup"],revised_answer=ctx["revised_answer"])
        body={"model":self.model,"temperature":0,"max_tokens":2600,"response_format":{"type":"json_object"},
              "messages":[{"role":"system","content":system},{"role":"user","content":json.dumps(payload,ensure_ascii=False)}]}
        if self.wire=="responses":
            # References are excerpt-bounded. User-answer validation occurs after final text, never from reasoning summaries.
            body={"model":self.model,"instructions":system,"input":json.dumps(payload,ensure_ascii=False),
                  "store":False,"max_output_tokens":6000,"text":{"format":{"type":"json_object"}}}
            if self.json_mode=="prompt":body["text"].pop("format")
            if self.effort:body["reasoning"]={"effort":self.effort}
            if self.verbosity:body["text"]["verbosity"]=self.verbosity
        hdr={"Content-Type":"application/json","Idempotency-Key":ctx["idempotency_key"]}
        if self.key: hdr["Authorization"]="Bearer "+self.key
        req=urllib.request.Request(self.url,json.dumps(body,ensure_ascii=False).encode(),headers=hdr)
        try:
            with self.client.open(req,timeout=self.timeout) as res:
                raw=res.read(512001)
            if len(raw)>512000:raise ValueError("invalid response")
            envelope=json.loads(raw)
            if self.wire=="responses":
                if envelope.get("status")!="completed" or envelope.get("error") or envelope.get("incomplete_details"):
                    raise ValueError("incomplete provider response")
                parts=[part for item in envelope.get("output",[]) if item.get("type")=="message" and item.get("role")=="assistant" for part in item.get("content",[])]
                if not parts or any(p.get("type")=="refusal" for p in parts):raise ValueError("missing or refused output")
                answer="".join(p["text"] for p in parts if p.get("type")=="output_text")
            else:answer=envelope["choices"][0]["message"]["content"]
            data=json.loads(answer)
        except urllib.error.HTTPError as e:
            code=e.code;e.close()
            if code in (408,504): raise TimeoutError from None
            if code in (401,403): raise ProviderFailure("provider_auth") from None
            if code in (402,429): raise ProviderFailure("provider_limit") from None
            raise ValueError("provider rejected request") from None
        except urllib.error.URLError as e:
            if isinstance(e.reason,TimeoutError):raise TimeoutError from None
            raise ValueError("provider unavailable") from None
        try:
            return parse(data,ctx,refs)
        except (ValueError, TypeError, KeyError):
            raise ProviderFailure("provider_format") from None
