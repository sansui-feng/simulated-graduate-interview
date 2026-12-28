"""Question-authored, track-specific teaching guides. No answer exposed during initial stage."""
from functools import lru_cache
import json,re
from pathlib import Path

PATH=Path(__file__).resolve().parents[1]/"a_questions"/"track_guides_v13.json"

@lru_cache(maxsize=1)
def guides():
    return json.loads(PATH.read_text(encoding="utf8"))

def get_guide(qid,track):
    return guides().get(qid,{}).get(track) or {}

def _norm(s):return re.sub(r"[\s，,。；;、“”\"‘’]","",str(s or "")).lower()
def keyword_present(word, answer):
    raw=str(answer or "").lower()
    term=str(word or "").strip().lower()
    if re.fullmatch(r"[a-z0-9]+(?:[\s_-]+[a-z0-9]+)*",term):
        parts=re.split(r"[\s_-]+",term)
        return re.search(r"(?<![a-z0-9])"+r"[\s_-]+".join(map(re.escape,parts))+r"(?![a-z0-9])",raw) is not None
    return bool(term) and _norm(term) in _norm(raw)

def criteria_signals(guide,answer):
    """Keyword signals only, not proof that a student understands or got marks."""
    groups=guide.get("keywords") or []
    return [{"terms":group,"mentioned":any(keyword_present(word,answer) for word in group)} for group in groups]

def review_payload(qid,track,answer,revision):
    row=guides().get(qid,{})
    g=row.get(track) or {}
    if not g:return {}
    return {"reference_answer":g["reference"],"shared_reference":row.get("reference",[]),
            "scoring_criteria":g["scoring"],"common_errors":row.get("common_errors",[]),
            "criterion_signals":criteria_signals(g,str(answer or "")+" "+str(revision or "")),
            "reference_note":"题目编写者的复盘参考与自检标准；规则模式的关键词仅提示，不是分数或语义判定。"}

def model_guide(qid,track,base):
    row=guides().get(qid,{})
    g=row.get(track) or {}
    if not g:return base
    return "\n".join([base,"【当前题目双方向补充——只使用选定方向】",*row.get("reference",[]),"常见错误：",*row.get("common_errors",[]),
                       "当前方向：", "备选追问（仅在初答未覆盖其焦点时采用，不得机械照抄）："+g["followup"],"参考：",*g["reference"],"评分关注：",*g["scoring"]])
