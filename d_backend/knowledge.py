"""Opt-in local bridge between practice stages and the C retrieval contract."""
import re
import os
import sys
import importlib
from pathlib import Path

def configure_c_root():
    """Explicit opt-in to a local, authorized C checkout. Never send assets or paths externally."""
    value=os.getenv("DE_C_KNOWLEDGE_ROOT","").strip()
    if not value:return
    root=Path(value).expanduser()
    if not root.is_absolute() or not (root/"retrieve.py").is_file():
        raise ValueError("DE_C_KNOWLEDGE_ROOT 须为已授权 C 岗 c_knowledge 的绝对目录，且包含 retrieve.py。")
    root=root.resolve()
    existing=sys.modules.get("c_knowledge.retrieve")
    if existing is not None:
        if Path(existing.__file__).resolve().parent!=root:
            raise ValueError("知识库目录已在进程中加载；请重启服务后切换。")
        return
    # retrieve.py imports sibling resource scripts under C's existing package name.
    package=importlib.import_module("c_knowledge")
    package.__path__=[str(root)]
    importlib.invalidate_caches()

from .service import DemoProvider

# Do not accept file paths or raw HTTP parameters from students.
PARAMETERS = {"query", "source", "period", "event", "news_url", "limit", "book", "chapter_number"}
ERROR_MESSAGES = {
    "invalid_request": "检索条件无效。",
    "invalid_period": "检索日期无效。",
    "index_missing": "教材索引尚未建立。",
    "retrieval_unavailable": "本地资料暂时不可用。",
    "invalid_response": "检索结果格式不完整。",
}


def _failure(code):
    if code not in ERROR_MESSAGES:
        code = "retrieval_unavailable"
    return {"status": "error", "hits": [], "gap": ERROR_MESSAGES[code], "error": {"code": code}}


def demo_query(ctx, rules):
    """Small, replaceable demo policy. Never send the entire answer as a query."""
    if ctx["stage"] != "revision":
        return None
    text = ctx["revised_answer"]
    # A concrete evidence request in the revision takes priority over the general topic.
    dates = re.findall(r"(?<!\d)20\d{2}-\d{2}(?:-\d{2})?(?!\d)", text)
    period = dates[0] if len(set(dates)) == 1 else None
    if "个人消费贷款贴息" in text:
        query = "累计贴息上限" if "上限" in text else "个人消费贷款贴息"
        return {"source": "news", "event": "个人消费贷款贴息", "query": query}
    if re.search(r"(?<![a-zA-Z0-9])DR007(?![a-zA-Z0-9])", text, re.I):
        return {"source": "data", "query": "全日 DR007", "period": period}
    if re.search(r"社融|社会融资规模|social financing", text, re.I):
        original = bool(re.search(r"公告|announcement", text, re.I))
        return {"source": "announcement" if original else "data",
                "query": "社融原始公告" if original else "社融", "period": period}
    # Q012 also mentions fiscal expansion but is about bond issuance, not IS-LM.
    topic = ctx["question"]["topic"]
    if re.search(r"IS[-–— ]?LM", text + " " + topic, re.I):
        query = "IS-LM 财政扩张"
    elif "信贷传导" in topic:
        query = "货币政策 准备金率"
    else:
        return None
    return {"source": "textbook", "query": query, "book": "宏观经济学", "limit": 1}


class KnowledgeAdapter:
    """Expose C's retrieve(query, *, ...) as D's retrieve(context, rules)."""

    def __init__(self, plan=demo_query, lookup=None):
        self.plan = plan
        self.lookup = lookup

    def __call__(self, ctx, rules):
        request = self.plan(ctx, rules)
        if request is None:
            return {"status": "skipped", "hits": [], "gap": None}
        if not isinstance(request, dict) or not request.get("query") or set(request) - PARAMETERS:
            return _failure("invalid_request")
        try:
            lookup = self.lookup
            if lookup is None:
                from c_knowledge.retrieve import retrieve
                lookup = retrieve
            response = lookup(**request)
        except (ImportError, OSError, RuntimeError, ValueError, TypeError, KeyError):
            # Never expose an exception message (may include local paths or student text).
            return _failure("retrieval_unavailable")
        if not isinstance(response, dict) or response.get("version") != "1.0":
            return _failure("invalid_response")
        status = response.get("status")
        if status == "error":
            error = response.get("error")
            code = error.get("code") if isinstance(error, dict) else None
            return _failure(code if isinstance(code, str) else "invalid_response")
        hits = response.get("hits")
        if status not in ("found", "not_found") or not isinstance(hits, list) or bool(hits) != (status == "found"):
            return _failure("invalid_response")
        result = {"status": status, "hits": [], "gap": response.get("gap")}
        if "evidence_gaps" in response:
            result["evidence_gaps"] = response["evidence_gaps"]
        pending = 0
        for hit in hits:
            if not isinstance(hit, dict) or not isinstance(hit.get("source"), dict):
                return _failure("invalid_response")
            source = hit["source"]
            if (source.get("type") == "news" or hit.get("text_kind") == "news_snapshot"
                    or request.get("source") == "news"):
                if source.get("review_status") != "source_checked":
                    pending += 1
                    continue
            if not all(isinstance(v, str) and v.strip() for v in
                       (hit.get("id"), hit.get("text"), hit.get("text_kind"),
                        source.get("title"), source.get("locator"))):
                return _failure("invalid_response")
            result["hits"].append(hit)
        if pending:
            result["pending_review_count"] = pending
            if not result["hits"]:
                result.update(status="not_found", gap="本次只命中待核新闻，暂无已核对的段落。")
        return result


class KnowledgeDemoProvider(DemoProvider):
    """Use a single local excerpt as a reading aid. Never assert it proves the answer."""

    def generate(self, context):
        result = super().generate(context)
        if context["stage"] != "revision":
            return result
        evidence = context["retrieval"]
        english = context["question"].get("language") == "en"
        if evidence["hits"]:
            hit = evidence["hits"][0]
            result["citation_ids"] = [hit["id"]]
            note = ("Separate the source's facts from your own interpretation." if english
                    else "请对照本轮资料，区分材料事实与个人推断。")
            if hit["citation"].get("type") == "textbook" and not hit["citation"].get("pdf_verified"):
                note = ("Check figures and formulas against the original textbook page." if english
                        else "教材转录尚未核对原页，公式和数字请查原书。")
            result["gap"] = ("[Demo] " if english else "【演示核对】") + note
        elif evidence["gap"]:
            result["gap"] = ("[Demo] No verified excerpt available. Check the evidence details."
                             if english else "【演示核对】" + evidence["gap"])
        return result
