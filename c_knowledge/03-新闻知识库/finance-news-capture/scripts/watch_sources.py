"""Rank search hits and capture newly discovered public articles and videos."""

import argparse
from contextlib import closing, redirect_stderr
from dataclasses import dataclass
import io
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from time import time
from urllib.parse import urljoin, urlsplit

DIRECTORY = Path(__file__).resolve().parent
VIDEO_SCRIPTS = DIRECTORY.parents[1].parent / "04-答疑视频获取" / "finance-source-capture" / "scripts"
if str(VIDEO_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(VIDEO_SCRIPTS))
import import_news as news
import import_douyin as douyin

if __package__:
    from .capture_runtime import BROWSERS, CaptureError
else:
    from capture_runtime import BROWSERS, CaptureError


DEFAULT_LIST = DIRECTORY.parent / "references" / "source-whitelist.json"
BV = re.compile(r"BV[A-Za-z0-9]{10}")
DOUYIN_ID = re.compile(r"[0-9]{10,25}")
VIDEO_PATTERNS = {"bilibili": ("bilibili.com", BV), "douyin": ("douyin.com", DOUYIN_ID)}
LEAVE_LEASE_AFTER_SECONDS = 20 * 60
CAPTURE_TIMEOUT = 15 * 60
SEARCH_SOURCE = "search"


@dataclass(frozen=True)
class Item:
    key: str
    platform: str
    url: str
    title: str = ""


def read_config(path):
    config = json.loads(path.read_text(encoding="utf-8-sig"))["sources"]
    sources = {source["id"]: source for source in config}
    if len(sources) != len(config):
        raise ValueError("白名单含有重复来源 ID。")
    return sources


def as_item(url, title=""):
    normalized = news.normalize_url(url)
    title = str(title or "")
    parts = urlsplit(normalized)
    path = parts.path.strip("/").split("/")
    if (parts.hostname == "jingxuan.douyin.com" and len(path) == 3
            and path[:2] == ["m", "video"] and DOUYIN_ID.fullmatch(path[-1])):
        return Item(f"douyin:{path[-1]}", "douyin", douyin.JINGXUAN_SITE + path[-1], title)
    for platform, (domain, pattern) in VIDEO_PATTERNS.items():
        if not news.belongs_to(normalized, domain):
            continue
        if len(path) == 2 and path[0] == "video" and pattern.fullmatch(path[1]):
            work = path[1]
            return Item(f"{platform}:{work}", platform, f"https://www.{domain}/video/{work}", title)
        raise ValueError("视频结果请传作品页链接。")
    news.check_public_target(normalized)
    if any(news.belongs_to(normalized, host) for host in ("b23.tv", "iesdouyin.com")):
        raise ValueError("请将视频分享短链展开为作品页链接。")
    return Item(f"news:{normalized}", "news", normalized, title)


def account_key(url, platform):
    parts = urlsplit(url or "")
    path = parts.path.strip("/").split("/")
    if platform == "bilibili" and parts.hostname == "space.bilibili.com" and path[0].isdigit():
        return path[0]
    return None


def recommend_source(item, row, sources):
    if item.platform == "news":
        return next((sid for sid, source in sources.items() if source["platform"] == "news"
                     and any(news.belongs_to(item.url, host) for host in source["hosts"])), None)
    if item.platform == "douyin":
        author = str(row.get("jingxuan_author_id", ""))
        return next((sid for sid, source in sources.items() if source["platform"] == "douyin"
                     and author and author == source.get("jingxuan_author_id")), None)
    account = account_key(row.get("account_url"), item.platform)
    return next((sid for sid, source in sources.items() if source["platform"] == item.platform
                 and account and account == account_key(source["url"], item.platform)), None)


def rank_search(rows, sources):
    deduped = {}
    for row in rows:
        try:
            item = as_item(row["url"], row.get("title", ""))
            source = recommend_source(item, row, sources)
        except (CaptureError, KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"搜索结果格式有误：{exc}") from exc
        if item.key not in deduped or (source and not deduped[item.key][1]):
            deduped[item.key] = ({**row, "url": item.url, "platform": item.platform}, source)
    return [{**row, "priority": "whitelist" if sid else "search", "source_id": sid}
            for row, sid in sorted(deduped.values(), key=lambda value: value[1] is None)]


def extract_links(html, base_url, source):
    soup = news.BeautifulSoup(html, "html.parser")
    platform = source["platform"]
    result = {}
    for anchor in soup.select(source["selector"]):
        url = urljoin(base_url, anchor["href"])
        if platform == "news" and not (
            any(news.belongs_to(url, host) for host in source["hosts"])
            and re.fullmatch(source["article_path"], urlsplit(url).path)
        ):
            continue
        title = news.node_text(anchor.select_one("h2, h3")) or anchor.get("title") or news.node_text(anchor)
        try:
            item = as_item(url, title)
        except (CaptureError, ValueError):
            continue
        if item.platform == platform:
            result.setdefault(item.key, item)
    if source.get("sort_article_id"):
        return sorted(result.values(), key=lambda item: int(urlsplit(item.url).path.rsplit("/", 1)[1].split(".")[0]),
                      reverse=True)
    return list(result.values())


def discover_bilibili(source, limit):
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    options = {"extract_flat": True, "playlistend": limit, "quiet": True, "no_warnings": True,
               "socket_timeout": 10, "retries": 0, "extractor_retries": 0, "cachedir": False}
    try:
        with redirect_stderr(io.StringIO()), YoutubeDL(options) as downloader:
            playlist = downloader.extract_info(source["url"], download=False)
            entries = list(playlist.get("entries") or [])
    except DownloadError as exc:
        gated = bool(re.search(r"\b(?:403|412|429)\b|验证|login", str(exc), re.I))
        reason = "access_restricted" if gated else "listing_unavailable"
        raise CaptureError("平台主页作品列表未能读取。可以用搜索结果补充已核实账号的作品链接。",
                           "discovery", reason) from exc
    works = {}
    for entry in filter(None, entries):
        work = entry.get("id")
        if isinstance(work, str) and BV.fullmatch(work):
            works.setdefault(work, as_item(f"https://www.bilibili.com/video/{work}", entry.get("title") or ""))
    return list(works.values())


def discover_douyin(source, limit):
    work_id = urlsplit(source["url"]).path.rsplit("/", 1)[-1]
    video, works = douyin.jingxuan_page(work_id)
    if str(video["media_user"]["id"]) != source["jingxuan_author_id"]:
        raise CaptureError("抖音精选作品页的作者 ID 与白名单不符。", "discovery", "unexpected_author")
    candidates = {}
    for work in sorted(works, key=lambda row: row.get("publishTime") or 0, reverse=True):
        work_id = str(work.get("gid", ""))
        if DOUYIN_ID.fullmatch(work_id):
            candidates.setdefault(work_id, as_item(douyin.JINGXUAN_SITE + work_id, work.get("title") or ""))
            if len(candidates) == limit:
                break
    return list(candidates.values())


def discover(source, limit, browser):
    platform = source["platform"]
    url = source["url"]
    if platform == "bilibili":
        items = discover_bilibili(source, limit)
    elif platform == "douyin":
        items = discover_douyin(source, limit)
    elif source.get("refresh_source"):
        items = [as_item(link) for link in news.discover(source["refresh_source"], limit, browser)]
    else:
        news.check_dependencies()
        html, final = news.download_html(url, public_web=True)
        items = extract_links(html, final, source)
        if not items:
            html, final = news.render_html(url, source["selector"], browser, public_web=True)
            items = extract_links(html, final, source)
    if not items:
        raise CaptureError("公开入口未找到可确认归属的文章或视频。", "discovery", "no_verified_items")
    return items[:limit]


def open_state(root):
    db = sqlite3.connect(root / "watch.sqlite3", timeout=15)
    db.row_factory = sqlite3.Row
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS watch_items (
            item_key TEXT PRIMARY KEY, source_id TEXT NOT NULL, url TEXT NOT NULL, title TEXT NOT NULL,
            status TEXT NOT NULL, started_at INTEGER, result TEXT)""")
    return db


def claim(db, item, source_id):
    now = int(time())
    with db:
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute("SELECT status, started_at FROM watch_items WHERE item_key=?", (item.key,)).fetchone()
        if previous and (previous["status"] == "done" or (previous["status"] == "running"
                          and now - previous["started_at"] < LEAVE_LEASE_AFTER_SECONDS)):
            return previous["status"], None
        db.execute("""INSERT INTO watch_items VALUES (?, ?, ?, ?, 'running', ?, NULL)
                     ON CONFLICT (item_key) DO UPDATE SET source_id=excluded.source_id,
                     started_at=excluded.started_at, status='running'""", (item.key, source_id, item.url, item.title, now))
    return "claimed", now


def capture(item, root, browser, author_id=None):
    if item.platform == "news":
        with closing(news.open_archive(root / "news.sqlite3")) as archive:
            return news.import_url(archive, item.url, browser, public_web=True)
    command = [sys.executable, "-X", "utf8", "-B", str(VIDEO_SCRIPTS / f"import_{item.platform}.py"), item.url,
               "--json", "--output-dir", str(root / item.platform)]
    if item.platform == "douyin":
        command.extend(("--browser", browser))
        if author_id:
            command.extend(("--jingxuan-author-id", author_id))
    try:
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=CAPTURE_TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        raise CaptureError("媒体采集超时。下次检查可重试。", "capture", "capture_timeout") from exc
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise CaptureError("采集脚本未返回可识别的 JSON 状态。", "capture", "capture_output_invalid") from exc


def track_item(db, item, source_id, root, browser, author_id):
    state, lease = claim(db, item, source_id)
    result = {"status": "already_seen" if state == "done" else "already_running", "url": item.url}
    if lease is None:
        return result
    try:
        result = capture(item, root, browser, author_id)
    except CaptureError as exc:
        result = {"status": "failed", "stage": exc.stage, "reason_code": exc.code, "reason": str(exc)}
    except (OSError, sqlite3.Error) as exc:
        result = {"status": "failed", "stage": "capture", "reason_code": "local_io", "reason": str(exc)}
    result.setdefault("url", item.url)
    status = "failed" if result["status"] == "failed" else "done"
    with db:
        db.execute("UPDATE watch_items SET status=?, result=? WHERE item_key=? AND started_at=?",
                   (status, json.dumps(result, ensure_ascii=False), item.key, lease))
    return result


def capture_window(db, candidates, sid, root, browser, limit, author_id):
    outcomes = {}
    accepted = 0
    for item in candidates:
        result = track_item(db, item, sid, root, browser, author_id)
        outcomes[item.key] = result
        if result["status"] != "failed":
            accepted += 1
            if accepted == limit:
                break
    return outcomes


def check_sources(sources, args, search_rows):
    selected = args.source or list(sources)
    by_source = {sid: [] for sid in selected}
    for row in rank_search(search_rows, sources):
        sid = row["source_id"] or SEARCH_SOURCE
        if sid == SEARCH_SOURCE:
            by_source.setdefault(sid, [])
        if sid in by_source and len(by_source[sid]) < args.limit:
            by_source[sid].append(as_item(row["url"], row.get("title", "")))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    failed = False
    with closing(open_state(args.output_dir)) as db:
        for sid in by_source:
            source = sources.get(sid)
            author_id = source.get("jingxuan_author_id") if source else None
            try:
                items = [] if source is None else discover(source, args.limit + 3, args.browser)
                discovery = {"status": "provided_search" if sid == SEARCH_SOURCE else "ok"}
            except (CaptureError, ImportError) as exc:
                items = []
                discovery = {"status": "failed", "reason_code": getattr(exc, "code", "dependency_missing"),
                             "reason": str(exc)}
            outcomes = capture_window(db, items, sid, args.output_dir, args.browser, args.limit, author_id)
            queue = {item.key: item for item in by_source[sid]}
            # Keep retrying recent failed work even after it leaves the current list.
            for row in db.execute("""SELECT url, title FROM watch_items WHERE source_id=? AND status='failed'
                                      ORDER BY started_at DESC LIMIT ?""", (sid, args.limit)):
                item = as_item(row["url"], row["title"])
                queue.setdefault(item.key, item)
            pending = (item for key, item in queue.items() if key not in outcomes)
            fallback = capture_window(db, pending, sid, args.output_dir, args.browser, args.limit, author_id)
            outcomes.update(fallback)
            statuses = {result["status"] for result in outcomes.values()}
            if statuses & {"created", "updated", "unchanged", "already_exists", "needs_review"}:
                status = "updates_captured"
            elif "failed" in statuses:
                status = "capture_failed"
            elif discovery["status"] == "failed":
                status = "discovery_failed"
            elif "already_running" in statuses:
                status = "capture_in_progress"
            else:
                status = "no_updates"
            failed |= status in {"capture_failed", "discovery_failed"}
            name = source["name"] if source else "搜索补充"
            print(news.dump({"source_id": sid, "name": name, "status": status,
                             "discovery": discovery, "discovered": len(items), "results": list(outcomes.values())}), flush=True)
    return int(failed)


def main():
    cli = argparse.ArgumentParser(description="按白名单检查公开内容更新，并对搜索结果优先排序。")
    cli.add_argument("--config", type=Path, default=DEFAULT_LIST)
    commands = cli.add_subparsers(dest="command", required=True)
    rank = commands.add_parser("rank-search", help="对 JSON 搜索结果排序并保留其他候选")
    rank.add_argument("input", type=Path)
    check = commands.add_parser("check", help="发现更新并采集新条目")
    check.add_argument("--source", action="append", help="来源 ID，可重复，默认白名单全部")
    check.add_argument("--limit", type=int, default=2, help="每个来源读取的近期条数，默认 2")
    check.add_argument("--browser", choices=BROWSERS, default="auto")
    check.add_argument("--output-dir", type=Path, default=Path("source_updates"))
    check.add_argument("--search-results", type=Path, help="补充已核对账号归属的搜索结果 JSON")
    args = cli.parse_args()
    try:
        sources = read_config(args.config)
        if args.command == "rank-search":
            print(news.dump(rank_search(json.loads(args.input.read_text(encoding="utf-8-sig")), sources)))
            return 0
        missing = [sid for sid in args.source or [] if sid not in sources]
        if missing or args.limit < 1:
            raise ValueError(f"请提供有效来源 ID 和正数上限。可用来源为 {', '.join(sources)}。")
        rows = json.loads(args.search_results.read_text(encoding="utf-8-sig")) if args.search_results else []
        return check_sources(sources, args, rows)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        cli.exit(2, f"运行失败：{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
