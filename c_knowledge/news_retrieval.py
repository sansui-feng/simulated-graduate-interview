"""Search numbered paragraphs in the checked-in news snapshots."""

from datetime import date
import hashlib
from functools import lru_cache
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit


if __package__:
    from .kb_paths import knowledge_root, REVIEW_MANIFEST
else:
    from kb_paths import knowledge_root, REVIEW_MANIFEST

ROOT = knowledge_root()
ARCHIVE = ROOT / "03-新闻知识库" / "原始新闻"
PARAGRAPH = re.compile(r"^###\s+(\d+:\d+)\s*$", re.M)
DATE = re.compile(r"(20\d{2})[-年](\d{1,2})(?:[-月](\d{1,2}))?")
REVIEWED = {
    "https://m.bjnews.com.cn/detail/1787302916129877.html": {
        "paragraphs": {"6:12": "80605342113439a4ef6a27585cc5f01cc015cc28459346156a097916c2997ddf", "6:8": "16a370c4738e4eb64cde5f8072f53efc46585266750c58b81ea28679c41b3008"},
        "publisher": "新京报贝壳财经",
        "date": "2026-08-21",
    }
}


@lru_cache(maxsize=1)
def _verified_paragraphs():
    import json
    try:
        rows = json.loads(REVIEW_MANIFEST.read_text("utf-8"))
        return {(r["event"], r["archive_url"], r["locator"]): r for r in rows}
    except (OSError, ValueError, TypeError, KeyError):
        return {}

def normalize(text):
    return re.sub(r"[^\w]+|_", "", unicodedata.normalize("NFKC", text).casefold())


def event_dirs():
    if not ARCHIVE.is_dir():
        return []
    return sorted(path for path in ARCHIVE.iterdir() if path.is_dir() and (path / "00-材料清单.md").is_file())


def named_events(query):
    key = normalize(query)
    return [path for path in event_dirs() if normalize(path.name) in key]


@lru_cache(maxsize=1200)
def read_snapshot(path, _revision):
    header, marker, body = path.read_text(encoding="utf-8-sig").partition("\n## 正文快照")
    if not marker:
        return None
    fields = dict(re.findall(r"^- ([^　\n]+)　([^\n]+)$", header, re.M))
    title = header.splitlines()[0].removeprefix("# ").strip()
    url = fields.get("来源链接", "")
    link = urlsplit(url)
    if link.scheme not in ("https", "http") or not link.hostname or link.username:
        return None
    body = re.split(r"^##\s+", body, maxsplit=1, flags=re.M)[0]
    markers = list(PARAGRAPH.finditer(body))
    blocks = []
    for index, match in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(body)
        text = body[match.end():end].strip()
        key = normalize(text)
        if len(key) >= 8:
            blocks.append((match[1], text, key))
    stamp = DATE.search(fields.get("网页发布时间", ""))
    published = (f"{stamp[1]}-{int(stamp[2]):02d}-{int(stamp[3]):02d}" if stamp and stamp[3] else None)
    return title, fields, url, published, blocks


def archived_gaps(path):
    text = (path / "00-材料清单.md").read_text(encoding="utf-8-sig")
    section = re.search(r"^##\s+还缺什么证据[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    if not section:
        return []
    return [line[2:].strip() for line in section[1].splitlines() if line.startswith("- ")][:3]


def news_hits(query, *, event=None, period=None, news_url=None, limit=3):
    if event:
        paths = [path for path in event_dirs() if normalize(event) == normalize(path.name)]
    else:
        paths = named_events(query)
    if event and not paths:
        return [], f"新闻归档中没有「{event}」这个事件。", []
    if period:
        period = period.strip()
        if not re.fullmatch(r"20\d{2}-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?", period):
            return [], "请用 YYYY-MM 或 YYYY-MM-DD 筛选新闻发布日期。", []
        if len(period) == 10:
            try:
                date.fromisoformat(period)
            except ValueError:
                return [], "新闻发布日期超出日历范围。", []
    terms = query
    for path in paths:
        terms = terms.replace(path.name, " ")
    keywords = tuple(dict.fromkeys(filter(None, map(normalize, re.split(r"[\s，、,；;]+", terms)))))
    if not keywords and not paths:
        return [], "请提供新闻事件名称或正文关键词。", []
    if not keywords:
        keywords = (normalize(paths[0].name),)

    candidates = []
    for folder in paths or event_dirs():
        for path in sorted(folder.glob("*.md")):
            if path.name.startswith("00-"):
                continue
            stamp = path.stat()
            snapshot = read_snapshot(path, (stamp.st_mtime_ns, stamp.st_size))
            if not snapshot:
                continue
            title, fields, url, published, blocks = snapshot
            verified = REVIEWED.get(url, {})
            published = verified.get("date", published)
            if (news_url and news_url != url) or (period and not (published or "").startswith(period)):
                continue
            heading = normalize(title)
            classification = fields.get("来源分类", "待核")
            for locator, text, body in blocks:
                direct = sum(key in body for key in keywords)
                if any(key not in body and key not in heading for key in keywords) or (keywords and not direct):
                    continue
                review = _verified_paragraphs().get((folder.name, url, locator), {})
                digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
                confirmed = review.get("sha256") == digest or verified.get("paragraphs", {}).get(locator) == digest
                rank = (confirmed, direct, "官方原文" in classification,
                        sum(key in heading for key in keywords), published or "", min(len(body), 140))
                candidates.append((rank, folder, path, locator, text, title, fields, url, published, confirmed))

    hits = []
    seen = set()
    hit_events = {}
    for _, folder, path, locator, text, title, fields, url, published, confirmed in sorted(
            candidates, key=lambda row: row[0], reverse=True):
        key = (folder.name, normalize(text))
        if key in seen:
            continue
        seen.add(key)
        hit_events[folder.name] = folder
        classification = fields.get("来源分类", "待核")
        hits.append({
            "id": f"news:{folder.name}:{path.stem}:{locator}",
            "text": text,
            "text_kind": "news_snapshot",
            "supports": "用于核对刊载原文中的表述。未复核段落需回查原页。",
            "source": {
                "type": "news", "title": title, "path": "c_knowledge/" + path.relative_to(ROOT).as_posix(),
                "locator": locator, "urls": [url], "published_date": published,
                "publisher": REVIEWED.get(url, {}).get("publisher", fields.get("刊载平台")),
                "event": folder.name, "classification": classification,
                "review_status": "source_checked" if confirmed else "pending_review",
            },
        })
        if len(hits) == limit:
            break
    gap_events = paths or list(hit_events.values())
    gaps = [{"event": path.name, "items": items} for path in gap_events if (items := archived_gaps(path))]
    return hits, "新闻正文中没有与所给事件、关键词及筛选条件同时匹配的可定位段落。", gaps
