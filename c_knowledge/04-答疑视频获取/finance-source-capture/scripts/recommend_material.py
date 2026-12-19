"""Return at most one public resource for an interview topic."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from html import unescape
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from capture_runtime import BROWSERS, CaptureError, browser_session


SKILL = Path(__file__).resolve().parents[1]
REFERENCES = SKILL / "references"
VIDEO_WHITELIST = (SKILL.parent.parent / "03-新闻知识库" / "finance-news-capture"
                   / "references" / "source-whitelist.json")
VIDEO_PLATFORMS = ("bilibili", "douyin")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def term(value):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value).casefold())


def contains(text, keyword):
    key = term(keyword)
    if key.isascii():
        text = unicodedata.normalize("NFKC", text).casefold()
        return bool(re.search(r"(?<![a-z0-9])" + r"[^\w]*".join(map(re.escape, key))
                              + r"(?![a-z0-9])", text))
    return key in term(text)


def https_page(url):
    try:
        parts = urlsplit(url)
        if (parts.scheme == "https" and parts.hostname and not parts.username
                and parts.password is None and parts.port in (443, None)):
            return parts
    except ValueError:
        pass
    return None


@dataclass(frozen=True)
class Video:
    platform: str
    id: str
    url: str


def video_link(url):
    page = https_page(url)
    if not page:
        return None
    if page.hostname in {"www.bilibili.com", "bilibili.com", "m.bilibili.com"}:
        match = re.fullmatch(r"/(?:s/)?video/(BV[A-Za-z0-9]{10}|av[0-9]+)/?", page.path)
        if match:
            work = match[1]
            part = parse_qs(page.query).get("p", [""])[0]
            suffix = "?" + urlencode({"p": part}) if re.fullmatch(r"[1-9][0-9]*", part) else ""
            return Video("bilibili", work, f"https://www.bilibili.com/video/{work}/{suffix}")
    if page.hostname in {"www.douyin.com", "douyin.com", "jingxuan.douyin.com"}:
        prefix = "/m/video/" if page.hostname == "jingxuan.douyin.com" else "/video/"
        match = re.fullmatch(prefix + r"([0-9]{10,25})/?", page.path)
        if match:
            host = "jingxuan.douyin.com" if prefix == "/m/video/" else "www.douyin.com"
            return Video("douyin", match[1], f"https://{host}{prefix}{match[1]}")
    return None


def whitelist():
    videos = [source for source in load_json(VIDEO_WHITELIST)["sources"]
              if source["platform"] in VIDEO_PLATFORMS]
    accounts = [{**account, "platform": "wechat"}
                for account in load_json(REFERENCES / "wechat-whitelist.json")]
    return {source["id"]: source for source in videos + accounts}


def choose_catalog(topics, event, catalog, sources):
    ranked = []
    for item in catalog:
        source = sources.get(item["source_id"])
        if not source or source["platform"] != item["type"]:
            continue
        if item["type"] == "wechat":
            page = https_page(item["url"])
            if (not page or not page.path.strip("/") or not item.get("attribution")
                    or not any(page.hostname == host or page.hostname.endswith("." + host)
                               for host in source["public_hosts"])):
                continue
        else:
            video = video_link(item["url"])
            if not video or video.platform != item["type"]:
                continue
        keys = {term(label) for label in item["topics"]}
        if term(topics[0]) not in keys:
            continue
        events = {term(label) for label in item.get("events", [])}
        if events and term(event) not in events:
            continue
        rank = (bool(events), sum(term(topic) in keys for topic in topics))
        ranked.append((rank, {**item, "author": source["name"], "verification": "catalog_review"}))
    return max(ranked, key=lambda row: row[0])[1] if ranked else None


def ytdlp_json(target, *flags):
    cmd = [sys.executable, "-B", "-m", "yt_dlp", "--ignore-config", "--skip-download",
           "--dump-single-json", "--socket-timeout", "6", "--retries", "0",
           "--extractor-retries", "0", *flags, target]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=15, check=True, encoding="utf-8",
                                errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise CaptureError("yt-dlp 公共搜索或作品读取失败。", "video_metadata", "public_lookup_failed") from exc


def brave_urls(platform, keywords, key):
    import requests

    site = {"bilibili": "bilibili.com", "douyin": "douyin.com"}[platform]
    try:
        response = requests.get(
            "https://api.search.brave.com/res/v1/web/search",
            params={"q": f"{keywords} site:{site}", "count": 12},
            headers={"X-Subscription-Token": key}, allow_redirects=False, timeout=8,
        )
        if response.status_code != 200:
            raise CaptureError(f"Brave 返回 HTTP {response.status_code}。", "search", "brave_http_error")
        return [row["url"] for row in response.json().get("web", {}).get("results", [])]
    except (requests.RequestException, ValueError, KeyError) as exc:
        raise CaptureError("未能读取 Brave 搜索结果。", "search", "brave_unavailable") from exc


def douyin_search(keywords, channel):
    from playwright.sync_api import TimeoutError

    url = f"https://www.douyin.com/search/{quote(keywords, safe='')}?type=video"
    with browser_session(url, channel) as (browser, _):
        page = browser.new_page()
        response = page.goto(url, wait_until="domcontentloaded", timeout=12000)
        if not response or response.status >= 400:
            raise CaptureError("抖音搜索页请求失败。", "search", "search_http_error")
        results = page.locator("a[href*='/video/']")
        try:
            results.first.wait_for(state="attached", timeout=5000)
        except TimeoutError as exc:
            body = page.locator("body").inner_text(timeout=2000)
            if any(message in body for message in ("暂无相关结果", "未找到相关内容", "没有找到相关内容")):
                return []
            raise CaptureError("抖音未提供可读取的公开搜索列表。", "search", "public_search_unavailable") from exc
        return results.evaluate_all("(links) => links.map(link => link.href)")


def search_urls(platform, keywords, browser, key):
    if key:
        return brave_urls(platform, keywords, key)
    if platform == "bilibili":
        result = ytdlp_json(f"bilisearch8:{keywords}", "--flat-playlist")
        return [entry.get("url") or entry.get("webpage_url") or ""
                for entry in result.get("entries", []) if entry]
    return douyin_search(keywords, browser)


def video_metadata(video):
    if video.platform == "bilibili" and video.id.startswith("BV"):
        from import_bilibili import public_details

        detail = public_details(video.id, video.url)
        if detail.get("bvid") == video.id and detail.get("title") and detail.get("owner", {}).get("name"):
            return (detail["title"], detail.get("desc"), detail["owner"]["name"],
                    str(detail["owner"].get("mid", "")), video.url)

    if video.platform == "douyin":
        from import_douyin import JINGXUAN_SITE, jingxuan_metadata

        try:
            detail = jingxuan_metadata(video.id)
            if detail.get("title") and detail.get("uploader"):
                return (detail["title"], detail.get("description"), detail["uploader"], detail["uploader_id"],
                        JINGXUAN_SITE + video.id)
        except (CaptureError, ValueError):
            pass

    detail = ytdlp_json(video.url, "--no-playlist")
    resolved = video_link(detail.get("webpage_url") or "")
    same_work = (resolved and resolved.platform == video.platform and
                 (resolved.id == video.id or video.id.startswith("av") and resolved.id.startswith("BV")))
    if (not same_work or not detail.get("title") or not detail.get("uploader")
            or detail.get("availability") in {"private", "premium_only", "subscriber_only", "needs_auth"}):
        raise CaptureError("公开作品缺少可核实的标题或作者。", "video_metadata", "unverified_video")
    owner_id = str(detail.get("uploader_id", "")) if video.platform == "bilibili" else ""
    return detail["title"], detail.get("description"), detail["uploader"], owner_id, resolved.url


def listed_video(video, author_id, sources):
    if not author_id:
        return False
    return any(
        source["platform"] == video.platform and
        (source.get("jingxuan_author_id") == author_id if video.platform == "douyin"
         else urlsplit(source["url"]).path.split("/")[1] == author_id)
        for source in sources.values()
    )


def search_platform(platform, topics, event, sources, browser, key, candidates):
    keywords = " ".join(dict.fromkeys(filter(None, [event, *topics])))
    try:
        urls = candidates if candidates is not None else search_urls(platform, keywords, browser, key)
    except (CaptureError, ImportError) as exc:
        return [], {"platform": platform, "status": "search_unavailable",
                    "reason_code": getattr(exc, "code", "dependency_missing")}

    videos = {}
    for url in urls:
        video = video_link(url)
        if video and video.platform == platform:
            videos.setdefault((video.id, video.url.split("?")[-1] if "?" in video.url else ""), video)
    ranked = []
    unread = 0
    shortlist = list(videos.values())[:3]
    with ThreadPoolExecutor(max_workers=3) as pool:
        checks = [(video, pool.submit(video_metadata, video)) for video in shortlist]
        for video, check in checks:
            try:
                title, description, author, author_id, url = check.result()
            except (CaptureError, ImportError):
                unread += 1
                continue
            title = unescape(title)
            body = title + "\n" + unescape(description or "")
            if not contains(body, topics[0]) or (event and not contains(body, event)):
                continue
            rank = (listed_video(video, author_id, sources), contains(title, topics[0]),
                    sum(contains(body, topic) for topic in topics))
            ranked.append((rank, {"type": platform, "title": title, "author": author, "url": url,
                                  "locator": None, "topics": [topic for topic in topics if contains(body, topic)],
                                  "note": f"作品标题或简介涉及「{topics[0]}」，可作延伸了解。",
                                  "verification": "public_video_metadata"}))

    status = "matched" if ranked else "verification_unavailable" if unread else "no_match"
    return ranked, {"platform": platform, "status": status,
                    "checked": len(shortlist), "unavailable": unread}


def recommend(topics, event="", *, browser="auto", local_only=False, candidates=None):
    sources = whitelist()
    match = choose_catalog(topics, event, load_json(REFERENCES / "material-catalog.json"), sources)
    if match:
        return {"status": "recommended", "stage": "whitelist", "material": match}
    if local_only:
        return {"status": "no_match", "stage": "whitelist", "material": None}

    key = os.environ.get("BRAVE_SEARCH_API_KEY")
    with ThreadPoolExecutor(max_workers=2) as pool:
        searches = [pool.submit(search_platform, platform, topics, event, sources, browser, key, candidates)
                    for platform in VIDEO_PLATFORMS]
        results = [search.result() for search in searches]
    ranked = [row for matches, _ in results for row in matches]
    diagnostics = [detail for _, detail in results]
    if ranked:
        return {"status": "recommended", "stage": "video_search",
                "material": max(ranked, key=lambda row: row[0])[1], "platforms": diagnostics}
    status = "search_incomplete" if any(row["status"].endswith("unavailable") for row in diagnostics) else "no_match"
    return {"status": status, "stage": "video_search", "material": None, "platforms": diagnostics}


def main():
    parser = argparse.ArgumentParser(description="按考点最多推荐一条公开答疑材料。")
    parser.add_argument("--topic", action="append", required=True, help="首项为核心考点，可重复传入辅助考点")
    parser.add_argument("--event", default="", help="事件名；纯概念题可省略")
    parser.add_argument("--browser", choices=BROWSERS, default="auto", help="抖音网页搜索使用的浏览器")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--local-only", action="store_true", help="只查已入库的白名单材料")
    mode.add_argument("--candidate", action="append", help="用已发现的作品链接补位，可重复传入")
    args = parser.parse_args()
    topics = list(dict.fromkeys(topic.strip() for topic in args.topic))
    if len(topics) > 4 or any(not term(topic) or len(topic) > 60 for topic in topics):
        parser.error("请提供 1–4 个不超过 60 字的有效考点。")
    if args.event.strip() and (not term(args.event) or len(args.event) > 80):
        parser.error("事件名应是 80 字以内的有效关键词。")
    try:
        result = recommend(topics, args.event.strip(), browser=args.browser,
                           local_only=args.local_only, candidates=args.candidate)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"无法读取答疑白名单或材料目录：{exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
