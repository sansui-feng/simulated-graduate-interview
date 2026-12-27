"""D 岗可直接调用的本地知识库检索入口。"""

import argparse
from contextlib import closing
import csv
from datetime import date
from functools import lru_cache
from importlib import import_module
import json
from pathlib import Path
import re
import sqlite3
import sys
from typing import NamedTuple

if __package__:
    from .news_retrieval import named_events, news_hits
    from .kb_paths import knowledge_root
else:
    from news_retrieval import named_events, news_hits
    from kb_paths import knowledge_root


ROOT = knowledge_root()
TEXTBOOKS = ROOT / "01-教材知识库"
DEFAULT_DB = TEXTBOOKS / ".textbook-index.sqlite3"
HISTORY = ROOT / "02-指标与数据" / "历史数据"
VERSION = "1.0"

class Topic(NamedTuple):
    news_terms: str
    practice: tuple[str, int, str]
    theory: tuple[str, int, str]


# 两种教材线索均按书名、章号和关键词取回原文，不把政策事件当成因果证据。
TRACK_TOPICS = {
    "个人消费贷款贴息": Topic(
        "累计贴息上限", ("宏观经济学", 16, "储蓄 消费"), ("宏观经济学", 16, "消费 收入效应 替代效应")),
    "中小微企业贷款贴息": Topic(
        "固定资产贷款", ("公司理财", 6, "投资项目 现金流量"), ("宏观经济学", 17, "资本的边际产量大于资本成本")),
    "服务业经营主体贷款贴息": Topic(
        "服务业经营主体 贷款规模", ("公司理财", 26, "短期融资"), ("宏观经济学", 17, "投资 资本成本")),
    "居民购房贷款贴息政策": Topic(
        "购房贷款 贴息标准", ("宏观经济学", 17, "抵押贷款"), ("宏观经济学", 17, "住房投资的决定因素")),
    "超长期特别国债": Topic(
        "发行", ("货币金融学", 9, "久期分析"), ("宏观经济学", 19, "政府债务")),
    "地方政府隐性债务置换一揽子方案": Topic(
        "置换", ("货币金融学", 4, "债券价格 利率"), ("宏观经济学", 19, "政府债务")),
    "商业银行存款利率下调": Topic(
        "存款利率", ("货币金融学", 9, "利率风险 久期"), ("宏观经济学", 16, "消费 收入效应 替代效应")),
    "金价上涨": Topic(
        "黄金", ("投资学精要", 6, "风险分散"), ("货币金融学", 5, "资产需求的决定因素")),
    "GDP数据的初步核算与最终核实": Topic(
        "最终核实", ("宏观经济学", 2, "实际GDP"), ("宏观经济学", 2, "国内生产总值")),
    "设备更新和消费品以旧换新": Topic(
        "补贴", ("微观经济学", 2, "补贴"), ("微观经济学", 15, "需求价格弹性")),
}

# 指标字段和单位沿用本地数据表。对公告只返回已归档的事实字段。
TABLES = {
    "afre_release": ("announcement", "中国社融_央行原始公告", "统计月", (
        ("当月增量_亿元", "当月增量", "亿元", "来源"),
        ("累计增量_亿元", "年初至今累计增量", "亿元", "来源"),
        ("期末存量_万亿元", "期末存量", "万亿元", "来源"),
        ("存量同比_%", "存量同比", "%", "来源"),
    )),
    "afre": ("data", "中国社融_央行现有月表", "统计月", (
        ("增量_亿元", "社融当月增量", "亿元", "增量来源"),
        ("期末存量_万亿元", "社融期末存量", "万亿元", "存量来源"),
        ("存量同比_%", "社融存量同比", "%", "存量来源"),
    )),
    "dr007": ("data", "中国银行间质押式回购_全日DR007", "日期", (
        ("DR007", "全日 DR007", "%（年化）", "全日行情来源"),
    )),
    "cpi": ("data", "中国CPI_PMI_社融发布事件", "统计月", (
        ("初值", "全国 CPI 同比初值", "%", "初值来源"),
        ("后续可比值", "全国 CPI 同比后续可比值", "%", "后续可比值来源"),
    )),
    "pmi": ("data", "中国CPI_PMI_社融发布事件", "统计月", (
        ("初值", "官方制造业 PMI 初值", "指数点", "初值来源"),
        ("后续可比值", "官方制造业 PMI 后续可比值", "指数点", "后续可比值来源"),
    )),
    "regular_reverse_repo": ("data", "央行常规逆回购_逐日投放到期净投放", "日期", (
        ("操作量_亿元", "常规逆回购操作量", "亿元", "操作公告"),
        ("到期量_亿元", "常规逆回购到期量", "亿元", "到期量核对来源"),
        ("净投放_亿元", "常规逆回购净投放", "亿元", "操作公告"),
    )),
    "buyout_reverse_repo": ("data", "央行买断式逆回购_投放到期净投放", "日期", (
        ("招标投放_亿元", "买断式逆回购招标投放", "亿元", "投放来源"),
        ("推算到期_亿元", "买断式逆回购推算到期", "亿元", "到期来源"),
        ("净投放_亿元", "买断式逆回购净投放", "亿元", ""),
    )),
}
AFRE = re.compile(r"社融|社会融资规模")
PERIOD = re.compile(r"(?<!\d)(20\d{2})[-年](\d{1,2})(?:[-月](\d{1,2}))?(?!\d)")


def repo_path(path):
    return "c_knowledge/" + path.resolve().relative_to(ROOT).as_posix()


def select_dataset(query, source):
    if source == "textbook":
        return None
    if source == "announcement":
        return "afre_release" if AFRE.search(query) else None
    if re.search(r"(?<![a-z0-9])dr\s*007(?![a-z0-9])", query, re.I):
        return "dr007"
    if AFRE.search(query):
        if source == "auto" and re.search(r"公告|原始发布|金融统计数据报告", query):
            return "afre_release"
        return "afre"
    if re.search(r"\bCPI\b|居民消费价格", query, re.I):
        return "cpi"
    if re.search(r"\bPMI\b|采购经理指数", query, re.I) and not re.search(r"非制造业|服务业|财新|RatingDog", query, re.I):
        return "pmi"
    if "买断式逆回购" in query:
        return "buyout_reverse_repo"
    if "逆回购" in query:
        return "regular_reverse_repo"
    return None


def lookup_period(value, monthly):
    matches = {match.groups() for match in PERIOD.finditer(value)}
    if len(matches) != 1:
        return None
    year, month, day = matches.pop()
    if not monthly and day is None:
        return None
    parsed = date(int(year), int(month), int(day or 1))
    return parsed.isoformat()[:7] if monthly else parsed.isoformat()


def table_hits(dataset, query, period):
    source_type, name, date_field, fields = TABLES[dataset]
    path = HISTORY / f"{name}.csv"
    key = lookup_period(period or query, date_field == "统计月")
    if key is None:
        wanted = "统计月（YYYY-MM）" if date_field == "统计月" else "交易日期（YYYY-MM-DD）"
        return [], f"请提供一个明确的{wanted}。"
    # 原始公告可能同月有多篇，文件顺序用于消除同日排序歧义。
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = [(line, row) for line, row in enumerate(csv.DictReader(handle), 2)
                if row[date_field] == key and ("指标代码" not in row or row["指标代码"] == dataset)]
    hits = []
    for line, row in rows:
        if source_type == "announcement" and re.search(r"当月增量|本月增量|单月增量", query) and not row["当月增量_亿元"]:
            continue
        present = [(label, row[field], unit, row.get(url_field, ""))
                   for field, label, unit, url_field in fields if row[field].strip()]
        if not present:
            continue
        urls = list(dict.fromkeys(url.strip() for _, _, _, links in present
                                  for url in links.split("|") if url.strip()))
        text = "，".join(f"{label} {value} {unit}" for label, value, unit, _ in present) + "。"
        note = row.get("到期量依据") or row.get("到期覆盖")
        if note:
            text += f"到期口径为{note}。"
        if source_type == "announcement" and not row["当月增量_亿元"]:
            text += "本条未提供可直接引用的当月增量。"
        hits.append({
            "id": f"{dataset}:{key}:{line}" if source_type == "announcement" else f"{dataset}:{key}",
            "text": text, "text_kind": "normalized_fields",
            "supports": f"可核对 {key} 的" + "、".join(item[0] for item in present) + "。",
            "source": {
                "type": source_type, "title": row.get("公告标题") or name, "path": repo_path(path),
                "locator": f"{date_field}={key}，CSV 第 {line} 行", "urls": urls,
                "publisher": "中国人民银行" if source_type == "announcement" else None,
                "published_date": row.get("公告日期"), "period": key,
                "units": list(dict.fromkeys(item[2] for item in present)),
            },
        })
    return hits, f"本地{name}没有 {key} 的可引用记录或所请求字段。"


@lru_cache(maxsize=40)
def _transcript_anchors(path, mtime_ns, size):
    # Combined Markdown is a real file plus a page anchor, not a path
    # literally named "book.md#pdf-0384". Accept explicit PDF/EPUB anchor IDs.
    text = path.read_text(encoding="utf-8")
    anchors = set(re.findall(r"""\bid=["']((?:pdf|epub)-[0-9]{1,5})["']""", text))
    # Personal Markdown uses the existing indexer's PDF-page comment format.
    for page in re.findall(r"^<!-- PDF page ([0-9]{1,5}) -->[ \t]*$", text, re.M):
        anchors.add(f"pdf-{int(page):04d}")
    return frozenset(anchors)


def textbook_hits(query, book, limit, database, chapter_number=None, interview_track=None):
    search = import_module("c_knowledge.01-教材知识库.scripts.textbook_search")
    with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        results = search.search(
            connection, query, book=book, limit=limit,
            chapter_number=chapter_number, interview_track=interview_track,
        )["results"]
    hits = []
    for item in results:
        chapter = item["chapter"]
        section = item["section"]
        locator = " / ".join(filter(None, (chapter, section)))
        rel, mark, anchor = item["locator"].partition("#")
        path = (database.parent / rel).resolve()
        if not path.is_file() or not path.is_relative_to(TEXTBOOKS):
            raise ValueError("教材索引中的转录路径无效，请在当前项目重新建索引")
        if mark and (not re.fullmatch(r"(?:pdf|epub)-[0-9]{1,5}",anchor) or anchor not in _transcript_anchors(path,path.stat().st_mtime_ns,path.stat().st_size)):
            raise ValueError("转录页锚点无法核实")
        hits.append({
            "id": item["id"], "text": item["body"], "text_kind": "textbook_transcript",
            "supports": f"用于核对教材对「{section or chapter}」的表述。",
            "source": {
                "type": "textbook", "title": item["book"], "author": item["author"], "edition": item["edition"],
                "path": repo_path(path), "locator": locator, "urls": [],
                "chapter": chapter, "section": section, **({"fragment": anchor} if mark else {}),
                "book_pages": [item["book_start"], item["book_end"]] if item["book_start"] is not None else None,
                "pdf_pages": [item["pdf_start"], item["pdf_end"]] if item["pdf_start"] is not None else None,
                "pdf_verified": item["pdf_verified"], "transcription": item["text_source"],
            },
        })
    return hits


def topic_evidence(event, track, limit, database):
    """按面试方向选取教材，专硕同时查询对应事件。待核新闻仅作回查线索。"""
    topic = TRACK_TOPICS[event]
    book, chapter, terms = topic.practice if track == "professional" else topic.theory
    result = retrieve(terms, source="textbook", book=book, chapter_number=chapter,
                      limit=limit, textbook_db=database, interview_track=track)
    result.update(query=event, search_query=terms)
    if track == "academic":
        return result

    news = retrieve(topic.news_terms, source="news", event=event, limit=10)
    verified = [hit for hit in news["hits"] if hit["source"]["review_status"] == "source_checked"]
    result["news_query"] = topic.news_terms
    result["evidence_gaps"] = news.get("evidence_gaps", [])
    result["pending_review_count"] = len(news["hits"]) - len(verified)
    if not verified:
        result["news_gap"] = (news["error"] or {}).get("message") or news["gap"] or "命中新闻均待复核，教材仅供分析。"
    else:
        if result["error"] or result["gap"]:
            result["textbook_gap"] = (result["error"] or {}).get("message") or result["gap"]
        result.update(status="found", error=None, gap=None, hits=(verified[:max(1, limit-1)] + result["hits"])[:limit])
    return result


def retrieve(query, *, source="auto", limit=3, period=None, book=None, textbook_db=DEFAULT_DB,
             event=None, news_url=None, chapter_number=None, interview_track=None):
    """返回 JSON 可序列化的字典。资料缺口与运行错误使用不同状态。"""
    response = {"version": VERSION, "query": query.strip() if isinstance(query, str) else "",
                "status": "error", "hits": [], "gap": None, "error": None}
    if interview_track not in (None, "professional", "academic"):
        response["error"] = {"code": "invalid_request", "message": "面试方向请用 professional（专硕）或 academic（学硕）。"}
        return response
    if (not response["query"] or source not in ("auto", "textbook", "announcement", "data", "news")
            or type(limit) is not int or not 1 <= limit <= 10
            or (chapter_number is not None and (source!="textbook" or not book or type(chapter_number) is not int or not 1<=chapter_number<=200))
            or (period is not None and not isinstance(period, str))
            or (book is not None and not isinstance(book, str))
            or any(value is not None and (not isinstance(value, str) or not value.strip())
                   for value in (event, news_url))
            or (source not in ("auto", "news") and (event is not None or news_url is not None))):
        response["error"] = {"code": "invalid_request", "message": "请提供非空问题、有效的来源范围及 1–10 的整数 limit。"}
        return response
    query = response["query"]
    if interview_track:
        response["interview_track"] = interview_track
        if (source == "auto" and query in TRACK_TOPICS
                and period is None and book is None and event is None and news_url is None):
            return topic_evidence(query, interview_track, limit, textbook_db)
    dataset = None if source == "news" else select_dataset(query, source)
    try:
        if source == "news" or (source == "auto" and (event or news_url or (not dataset and named_events(query)))):
            hits, gap, response["evidence_gaps"] = news_hits(
                query, event=event, period=period, news_url=news_url, limit=limit,
            )
        elif dataset in ("regular_reverse_repo", "buyout_reverse_repo") and re.search(r"全口径|全部工具|各项工具|合计", query):
            hits, gap = [], "此入口只核对单项逆回购。各工具汇总需要指定统计范围。"
        elif dataset:
            try:
                hits, gap = table_hits(dataset, query, period)
            except ValueError:
                response["error"] = {"code": "invalid_period", "message": "日期超出日历范围。"}
                return response
        elif source in ("auto", "textbook"):
            if re.search(r"公告|发布日|[12]\d{3}[-年]\d{1,2}", query) and source == "auto":
                hits, gap = [], "当前结构化证据没有覆盖这个事件或指标。"
            else:
                db = Path(textbook_db)
                if not db.is_file():
                    response["error"] = {"code": "index_missing", "message": "请先运行 build_textbook_index.py 生成教材索引。"}
                    return response
                hits = textbook_hits(
                    query, book, limit, db, chapter_number=chapter_number,
                    interview_track=interview_track,
                )
                gap = "当前教材与筛选范围内没有足够相关的片段。"
        else:
            hits, gap = [], "当前结构化证据没有覆盖这个事件或指标。"
    except (OSError, ValueError, KeyError, sqlite3.Error, csv.Error):
        response["error"] = {"code": "retrieval_unavailable", "message": "知识库文件或索引不可读，请检查部署并重新建库。"}
        return response
    response.update(status="found" if hits else "not_found", hits=hits[:limit], gap=None if hits else gap)
    return response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--interview-track", choices=("professional", "academic"),
                        help="professional 专硕，academic 学硕；省略使用通用检索")
    parser.add_argument("--source", choices=("auto", "textbook", "announcement", "data", "news"), default="auto")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--period")
    parser.add_argument("--book")
    parser.add_argument("--textbook-db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--event", help="新闻归档的事件名称")
    parser.add_argument("--news-url", help="只查指定原文链接的新闻快照")
    args = parser.parse_args()
    result = retrieve(**vars(args))
    print(json.dumps(result, ensure_ascii=False))
    return 2 if result["status"] == "error" else 0


if __name__ == "__main__":
    sys.exit(main())
