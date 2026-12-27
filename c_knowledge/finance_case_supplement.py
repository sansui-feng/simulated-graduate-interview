"""Exact-question, original-white-list finance video cases.

The public metadata snapshot includes only explicitly verified works and owner
UIDs. It is not an answer source. No web requests, media access, keyword search,
subject fallback, outside code import, or transmission of student content.
"""
from datetime import date
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "finance_case_video_catalog.json"
BINDINGS = ROOT / "finance_case_question_bindings.json"
WHITELIST = ROOT / "03-新闻知识库" / "finance-news-capture" / "references" / "source-whitelist.json"
VERIFICATION = "public_finance_metadata"
CATEGORY = "finance_case"


def _load(path, field):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get(field), list):
        raise ValueError("Invalid approved video catalog")
    return data[field]


def _empty(status="no_match"):
    return {"status": status, "stage": "finance_whitelist", "material": None}


def _author_registry():
    """Read the unchanged original account list, not an outside data/code root."""
    registry = {}
    for entry in _load(WHITELIST, "sources"):
        if entry.get("platform") == "bilibili":
            url = urlsplit(entry["url"])
            match = re.fullmatch(r"/([0-9]+)/video/?", url.path)
            if url.scheme == "https" and url.hostname == "space.bilibili.com" and match:
                registry[entry["id"]] = ("bilibili", match[1], entry["name"])
        elif entry.get("platform") == "douyin":
            uid = entry.get("jingxuan_author_id")
            if isinstance(uid, str) and re.fullmatch(r"[0-9]+", uid):
                registry[entry["id"]] = ("douyin", uid, entry["name"])
    return registry


def is_whitelist_identity(source_id, author_id, author, platform):
    """Require the original immutable platform-account identity, not a name match."""
    try:
        return (
            isinstance(author_id, str)
            and _author_registry().get(source_id) == (platform, author_id, author)
        )
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        return False


def _valid_date(s):
    if not isinstance(s, str):
        return False
    return date.fromisoformat(s).isoformat() == s


def _verify_row(row, registry):
    if not isinstance(row, dict):
        return False
    # Only original Bilibili posts with audited official owner metadata were
    # admitted in this release. Other platforms cannot bypass this gate.
    if row.get("platform") != "bilibili" or row.get("copyright") != 1:
        return False
    if not isinstance(row.get("author_id"), str) or registry.get(row.get("source_id")) != (
        "bilibili", row["author_id"], row.get("author")
    ):
        return False
    bv = row.get("video_id")
    if not isinstance(bv, str) or not re.fullmatch(r"BV[0-9A-Za-z]{10}", bv):
        return False
    if row.get("url") != f"https://www.bilibili.com/video/{bv}/":
        return False
    if row.get("metadata_url") != f"https://api.bilibili.com/x/web-interface/view?bvid={bv}":
        return False
    if row.get("verification") != VERIFICATION:
        return False
    if type(row.get("part")) is not int or row["part"] != 1:
        return False
    if type(row.get("duration_seconds")) is not int or row["duration_seconds"] <= 0:
        return False
    if not _valid_date(row.get("checked_on")) or not _valid_date(row.get("published_on")):
        return False
    if row["published_on"] > row["checked_on"]:
        return False
    return all(
        isinstance(row.get(key), str) and row[key].strip()
        for key in ("title", "author", "subject", "core_topics", "note")
    )


def _catalog():
    registry = _author_registry()
    return {r["video_id"]: r for r in _load(CATALOG, "entries") if _verify_row(r, registry)}


def _bindings():
    bindings = _load(BINDINGS, "bindings")
    out = {}
    for b in bindings:
        if not isinstance(b, dict) or not isinstance(b.get("question_id"), str):
            continue
        qid = b["question_id"]
        if qid in out:
            raise ValueError("Duplicate finance question binding")
        if not all(isinstance(b.get(k), str) and b[k].strip()
                   for k in ("subject", "topic", "video_id", "reason", "stem_sha256")):
            continue
        if not re.fullmatch(r"[0-9a-f]{64}", b["stem_sha256"]):
            continue
        start = b.get("start_seconds")
        if type(start) is not int or start < 0:
            continue
        # 11:05 is a specific previously documented C-catalog locator, not
        # inferred from today's title or runtime video length.
        if start and not (
            b["video_id"] == "BV1S3411g7Gh" and start == 665
            and qid in {"Q011", "Q040", "Q058", "Q139"}
        ):
            continue
        out[qid] = b
    return out


def _watch_url(row, start):
    if start:
        return f'{row["url"]}?p={row["part"]}&t={start}'
    return row["url"]


def is_whitelisted_material(item):
    """Backend boundary guard: exact recorded video + account + title + URL."""
    if not isinstance(item, dict):
        return False
    try:
        if (
            item.get("verification") != VERIFICATION or item.get("category") != CATEGORY
            or item.get("match_level") != "topic" or item.get("platform") != "bilibili"
            or item.get("type") != "bilibili" or item.get("kind") != "video"
        ):
            return False
        playback = item.get("playback")
        if not isinstance(playback, dict):
            return False
        bv = playback.get("bvid")
        row = _catalog().get(bv)
        if not row:
            return False
        if any(item.get(k) != row.get(k) for k in ("source_id", "author_id", "author", "title")):
            return False
        start, part = playback.get("start_seconds"), playback.get("part")
        if type(part) is not int or part != row["part"] or type(start) is not int:
            return False
        allowed = {b["start_seconds"] for b in _bindings().values() if b["video_id"] == bv}
        return (
            start in allowed and 0 <= start < row["duration_seconds"]
            and item.get("url") == _watch_url(row, start)
            and item.get("metadata_checked_on") == row["checked_on"]
        )
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        return False


def recommend_finance_case(question):
    """One only if the canonical question was manually reviewed and bound."""
    if not isinstance(question, dict):
        return _empty()
    qid, topic, stem = (question.get(k) for k in ("question_id", "topic", "stem"))
    if not all(isinstance(v, str) for v in (qid, topic, stem)):
        return _empty()
    try:
        binding = _bindings().get(qid)
        if not binding:
            return _empty()
        segments = topic.split(">")
        if (
            segments[0].strip() != binding["subject"] or segments[-1].strip() != binding["topic"]
            or hashlib.sha256(stem.encode("utf-8")).hexdigest() != binding["stem_sha256"]
        ):
            return _empty()
        row = _catalog().get(binding["video_id"])
        if not row:
            return _empty("search_incomplete")
        start = binding["start_seconds"]
        if start >= row["duration_seconds"]:
            return _empty("search_incomplete")
        material = {
            "type": "bilibili", "platform": "bilibili", "kind": "video",
            "category": CATEGORY, "verification": VERIFICATION, "match_level": "topic",
            "title": row["title"], "author": row["author"], "author_id": row["author_id"],
            "source_id": row["source_id"], "url": _watch_url(row, start),
            "locator": "P1 · 11:05" if start == 665 else "整段视频 · 从头播放",
            "note": binding["reason"],
            "scope": f'财经案例拓展（发布于{row["published_on"]}）：{row["note"]}'
                     "仅用于本题相关知识讨论，不是标准答案或已核事实，不构成投资建议。"
                     "已核官方作品元数据与原白名单作者UID；未逐段审阅视频内容。当前播放以原站为准。",
            "metadata_checked_on": row["checked_on"],
            "playback": {"bvid": row["video_id"], "part": row["part"], "start_seconds": start}
        }
        return {"status": "recommended", "stage": "finance_whitelist",
                "match_level": "topic", "material": material}
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        return _empty("search_incomplete")
