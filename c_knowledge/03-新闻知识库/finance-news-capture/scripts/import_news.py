"""Fetch public news and archive versioned, citable source text."""

import argparse
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
from time import monotonic, sleep
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
import xml.etree.ElementTree as ET

_missing = []
try:
    import requests
except ImportError as exc:
    _missing.append(exc)
    requests = None
try:
    from bs4 import BeautifulSoup
except ImportError as exc:
    _missing.append(exc)

if __package__:
    from .classify_source import classify
    from .capture_runtime import BROWSERS, CaptureError, browser_session, failure_result, missing_dependency, public_link
else:
    from classify_source import classify
    from capture_runtime import BROWSERS, CaptureError, browser_session, failure_result, missing_dependency, public_link


SOURCES = {
    "mof": ("https://jrs.mof.gov.cn/zhengcefabu/phjr/", ".listBox .liBox a[href]"),
    "eastmoney": ("https://finance.eastmoney.com/a/cgnjj.html", "#newsListContent .title a[href]"),
    "wallstreetcn": ("https://dedicated.wallstreetcn.com/rss.xml", None),
    "36kr": ("https://www.36kr.com/information/ccs/", "a.article-item-title[href]"),
}
DEFAULT_SOURCES = ("mof", "eastmoney")
MOF_ARTICLE = re.compile(r"/t\d{8}_\d+\.html?$")
EASTMONEY_ARTICLE = re.compile(r"^/a/\d{16,}\.html$")
ARTICLE_PATHS = {"mof": ("mof.gov.cn", MOF_ARTICLE), "eastmoney": ("eastmoney.com", EASTMONEY_ARTICLE),
                 "wallstreetcn": ("wallstreetcn.com", re.compile(r"^/articles/\d+/?$")),
                 "36kr": ("36kr.com", re.compile(r"^/p/\d+/?$"))}
WECHAT_ARTICLE = re.compile(r"^/s(?:/[A-Za-z0-9_-]+)?/?$")
WECHAT_BODY = "#js_content, .rich_media_content"
WECHAT_GATE = re.compile(r"环境异常|访客验证|安全验证|访问过于频繁|验证后继续访问|请完成验证")
WECHAT_DELETED = re.compile(r"内容已删除|内容已被发布者删除|该内容无法查看|该内容已被删除|内容因违规无法查看")
DATE = r"(\d{4})\s*[年/-]\s*(\d{1,2})\s*[月/-]\s*(\d{1,2})(?:\s*日)?"
DATE_TIME = re.compile(DATE + r"(?:[T\s]+(\d{2}:\d{2}(?::\d{2})?)(?:\.\d+)?(Z|[+-]\d{2}:\d{2})?)?")
SECTION = re.compile(r"^[一二三四五六七八九十]+、.{1,30}$")
CLAUSE = re.compile(r"^（[一二三四五六七八九十]+）[^。；：]{1,24}(?=[。；：]|$)")
BLOCK_TAGS = ("p", "li", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6", "head", "table")


class NewsError(CaptureError):
    pass


class WechatUnavailable(NewsError):
    def __init__(self, reason, code="body_unavailable"):
        super().__init__(reason, "parse", code)


class WechatVerification(NewsError):
    def __init__(self, reason):
        super().__init__(reason, "browser_page", "access_verification")


def check_dependencies():
    if _missing:
        raise missing_dependency(_missing[0])


@dataclass
class Article:
    title: str
    publisher: str
    origin: str | None
    published_at: str | None
    blocks: list
    attachments: list
    policy_dates: dict
    route: str
    author: str | None = None
    field_sources: dict | None = None
    origin_url: str | None = None


def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def fingerprint(value):
    return hashlib.sha256(dump(value).encode("utf-8")).hexdigest()


def normalize_url(url):
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
        raise NewsError("请提供公开的 HTTP 或 HTTPS 文章链接。")
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if not key.lower().startswith("utm_")]
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path or "/", urlencode(query), ""))


def belongs_to(url, domain):
    host = urlsplit(url).hostname or ""
    return host == domain or host.endswith("." + domain)


def archive_link(url):
    if not belongs_to(url, "mp.weixin.qq.com"):
        return url
    parts = urlsplit(url)
    query = []
    if parts.path.rstrip("/") == "/s":
        identity_fields = {"__biz", "mid", "idx", "sn"}
        query = [(key, value) for key, value in parse_qsl(parts.query) if key in identity_fields]
    return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/"), urlencode(query), ""))


def node_text(node):
    return re.sub(r"\s+", " ", node.get_text()).strip() if node else ""


def normalize_date(value):
    match = DATE_TIME.search(value or "")
    if not match:
        return None
    year, month, day, time, offset = match.groups()
    try:
        iso_date = date(int(year), int(month), int(day)).isoformat()
        if time:
            datetime.fromisoformat(iso_date + "T" + time + ("+00:00" if offset == "Z" else offset or ""))
    except ValueError:
        return None
    return iso_date + ("T" + time + (offset or "") if time else "")


def meta(document, *names):
    for name in names:
        tag = document.find("meta", attrs={"name": re.compile(r"^" + re.escape(name) + r"$", re.I)})
        tag = tag or document.find("meta", attrs={"property": name})
        if tag and tag.get("content", "").strip():
            return tag["content"].strip()
    return None


def article_blocks(container):
    if container is None:
        return []
    tags = container.find_all(BLOCK_TAGS)
    containers = {id(tag) for tag in tags}
    section = clause = None
    result = []
    for tag in tags:
        if any(id(parent) in containers for parent in tag.parents):
            continue
        if tag.name == "table":
            rows = [
                [node_text(cell) for cell in row.find_all(("th", "td", "cell"), recursive=False)]
                for row in tag.find_all(("tr", "row"))
            ]
            rows = [row for row in rows if any(row)]
            if rows:
                result.append({"kind": "table", "rows": rows, "section": clause or section,
                               "text": "\n".join(" | ".join(row) for row in rows)})
            continue
        text = node_text(tag)
        if not text or re.match(r"^[（(]?(?:文章来源|责任编辑)[：:]", text):
            continue
        if text in ("全新妙想投研助理，立即体验", "点击查看全文", "展开全文"):
            continue
        heading = tag.name.startswith("h") or bool(SECTION.fullmatch(text))
        if heading:
            section, clause = text, None
        subheading = CLAUSE.match(text)
        if subheading:
            clause = " / ".join(part for part in (section, subheading[0]) if part)
        result.append({"kind": "heading" if heading else "paragraph", "text": text,
                       "section": clause or section})
    return result


def attachments(container, url):
    links = {}
    for link in container.select("a[href]"):
        target = urljoin(url, link["href"])
        suffix = Path(urlsplit(target).path).suffix.lstrip(".").lower()
        if (urlsplit(target).scheme in ("https", "http")
                and suffix in {"pdf", "doc", "docx", "xls", "xlsx", "zip", "wps"}):
            links[target] = {"title": node_text(link), "url": target, "format": suffix}
    return list(links.values())


def policy_dates(blocks):
    texts = [block["text"] for block in blocks if block["kind"] != "table"]
    date_only = re.compile(rf"^{DATE}$")
    signed = next((normalize_date(text) for text in texts if date_only.fullmatch(text)), None)
    effective = re.compile(rf"(?:本通知|本方案|本办法|本规定)?\s*自\s*{DATE}\s*起[，,]?\s*(?:施行|实施|执行|生效)")
    period = re.compile(rf"{DATE}\s*(?:至|到)\s*{DATE}\s*(?:期间|止)")
    result = {"signed_on": signed, "effective_on": None, "period_start": None, "period_end": None}
    for text in texts:
        match = effective.search(text)
        if match and result["effective_on"] is None:
            result["effective_on"] = normalize_date(match[0])
        match = period.search(text)
        if match and result["period_start"] is None:
            result["period_start"], result["period_end"] = (
                normalize_date(match[1] + "-" + match[2] + "-" + match[3]),
                normalize_date(match[4] + "-" + match[5] + "-" + match[6]),
            )
    return result


def parse_wechat_article(document, url, route):
    title = node_text(document.select_one("#activity-name")) or meta(document, "og:title")
    body = document.select_one(WECHAT_BODY)
    if not title or body is None:
        message = node_text(document.body) or node_text(document)
        if WECHAT_GATE.search(message):
            raise WechatVerification("微信公众号要求访问验证。可导入已取得的正文或摘录。")
        if WECHAT_DELETED.search(message):
            raise WechatUnavailable("微信公众号正文已不可用。可导入已取得的正文或摘录。")
        raise NewsError("微信公众号页面未提供可读取的标题和正文。", "parse", "body_missing")

    # WeChat's editor also uses leaf sections and divs as paragraphs.
    for node in reversed(body.find_all(("section", "div"))):
        if node.find(BLOCK_TAGS + ("section", "div")) is None and node_text(node):
            node.name = "p"
    blocks = article_blocks(body)
    if not blocks and node_text(body):
        blocks = [{"kind": "paragraph", "text": node_text(body), "section": None}]
    if not blocks:
        if body.find("img"):
            raise WechatUnavailable("微信公众号正文只有图片。可导入已取得的文字稿或摘录。", "image_only")
        raise NewsError("微信公众号页面正文为空。", "parse", "body_missing")

    publisher = node_text(document.select_one("#js_name")) or meta(document, "og:site_name") or "微信公众号"
    author = node_text(document.select_one("#js_author_name")) or meta(document, "author")
    published = normalize_date(meta(document, "article:published_time", "publish_time"))
    if not published:
        for script in document.find_all("script", string=True):
            timestamp = re.search(r"\bvar\s+ct\s*=\s*['\"]?([0-9]{10})\b", script.string)
            if timestamp:
                published = datetime.fromtimestamp(
                    int(timestamp[1]), tz=timezone(timedelta(hours=8)),
                ).isoformat(timespec="seconds")
                break
    published = published or normalize_date(node_text(document.select_one("#publish_time")))
    return Article(title, publisher, meta(document, "source"), published,
                   blocks, attachments(body, url), {}, route + "+wechat", author)


def parse_article(html, url, route):
    document = BeautifulSoup(html, "html.parser")
    if belongs_to(url, "mp.weixin.qq.com"):
        return parse_wechat_article(document, url, route)
    if any(belongs_to(url, domain) for domain in ("finance.sina.com.cn", "36kr.com", "cifer.pbcsf.tsinghua.edu.cn",
                                                "wallstreetcn.com", "laohu8.com")):
        return parse_named_web(document, url, route)
    if belongs_to(url, "ndrc.gov.cn") and urlsplit(url).path.endswith("_ext.html"):
        body = document.select_one(".detail-title .TRS_Editor") or document.select_one(".detail-title")
        if body:
            for tag in body.find_all("span", recursive=False):
                tag.name = "p"
        blocks = article_blocks(body)
        title = meta(document, "ArticleTitle")
        if not title or not blocks:
            raise NewsError("国家发展改革委全文页未提取到正文。", "parse", "body_missing")
        publisher = "国家发展改革委"
        return Article(title, publisher, publisher, normalize_date(meta(document, "PubDate")),
                       blocks, attachments(body, url), policy_dates(blocks), route + "+ndrc")
    if belongs_to(url, "mof.gov.cn"):
        body = document.select_one(".TRS_Editor, .TRS_UEDITOR")
        blocks = article_blocks(body)
        if blocks:
            title = meta(document, "ArticleTitle") or node_text(document.select_one("h2.title_con, h1"))
            published = meta(document, "PubDate") or node_text(document.select_one(".docreltime"))
            if title:
                return Article(title, "财政部", meta(document, "ContentSource") or "财政部",
                               normalize_date(published), blocks, attachments(document, url),
                               policy_dates(blocks), route)
    elif belongs_to(url, "eastmoney.com"):
        body = document.select_one("#ContentBody, #newsContent, #newscontent, .article-body")
        blocks = article_blocks(body)
        if blocks:
            raw_title = node_text(document.title).split(" _ 东方财富网", 1)[0].split("_天天基金网", 1)[0]
            title = node_text(document.select_one("h1, #newsTitle, .newsTitle")) or raw_title.strip()
            info = document.select_one(".infos, .articleInfo, .article-info")
            origin = meta(document, "source", "article:publisher")
            if not origin:
                for selector in (".source", ".em_media"):
                    source_node = (info if selector == ".source" and info else document).select_one(selector)
                    label = node_text(source_node)
                    if label:
                        origin = re.sub(r"^[（(]?(?:文章来源|来源)[：:]\s*|\s*[）)]$", "", label)
                        break
            if not origin and info:
                match = re.search(r"来源[：:]\s*(.+?)(?=\d+\s*人评论|$)", node_text(info))
                origin = match[1].strip() if match else None
            published = meta(document, "article:published_time") or node_text(info)
            if title:
                return Article(title, "东方财富网", origin, normalize_date(published), blocks,
                               attachments(body, url), {}, route)
        raise NewsError("东方财富页面未返回文章正文。", "parse", "body_missing")
    return parse_generic(html, document, url, route)


def visible_credit(container):
    if container is None:
        return None, None
    for node in container.find_all(("p", "div"), limit=12):
        text = node_text(node)
        match = re.fullmatch(r"[（(]?(?:原文来源|文章来源|稿源|来源)[：:]\s*([^）)]{1,60})[）)]?", text)
        if match:
            link = node.select_one("a[href]")
            return match[1].strip(), link["href"] if link else None
    return None, None


def publication_field(document):
    value = normalize_date(meta(document, "article:published_time", "datePublished", "PubDate", "publish_time"))
    if value:
        return value, "page_publication_metadata"
    node = document.select_one('[itemprop="datePublished"], article header time[datetime]')
    if node:
        value = normalize_date(node.get("datetime") or node.get("content") or node_text(node))
        if value:
            return value, "page_publication_element"
    return None, None


def parse_named_web(document, url, route):
    title = node_text(document.select_one("h1")) or meta(document, "og:title")
    author = origin = link = None
    if belongs_to(url, "finance.sina.com.cn"):
        publisher, body = "新浪财经", document.select_one("#artibody, #article")
        date_node = document.select_one(".date-source .date, #pub_date")
        origin, link = visible_credit(body)
        for node in body.find_all("p", limit=8) if body else []:
            byline = re.fullmatch(r"(?:(?:文|作者)[：:]\s*|.*(?:分析师|经济学家|记者|研究员)\s+)([\w·、 ]{2,20})", node_text(node))
            if byline:
                author = byline[1].strip()
                break
        if body:
            for node in body.select("p"):
                if node_text(node).startswith("炒股就看"):
                    node.decompose()
    elif belongs_to(url, "36kr.com"):
        publisher, body = "36氪", document.select_one(".articleDetailContent")
        date_node = document.select_one(".article-title-icon .item-time")
        author = node_text(document.select_one(".article-title-icon .item-a")) or None
    elif belongs_to(url, "cifer.pbcsf.tsinghua.edu.cn"):
        publisher, body = "清华五道口国际金融与经济研究中心", document.select_one(".v_news_content")
        date_node = document.select_one(".detail > .info")
        text = node_text(body)
        attribution = re.search(r"本文发表于《([^》]{2,40})》", text)
        origin = attribution[1] if attribution else None
        byline = re.match(r"^([\u4e00-\u9fff]{2,5})[：:]", title or "")
        author = byline[1] if byline and re.search(rf"{byline[1]}为", text) else None
    elif belongs_to(url, "wallstreetcn.com"):
        publisher, body = "华尔街见闻", document.select_one("article section.article")
        date_node = document.select_one("article header time[datetime]")
        author = node_text(document.select_one('article header a[href^="/authors/"]')) or None
    else:
        publisher, body = "老虎社区", document.select_one("article.news-article")
        title = node_text(document.select_one(".news-content .news-title")) or meta(document, "og:title")
        date_node = document.select_one(".news-content time[datetime]")
        credit = document.select_one(".news-content > p:has(.news-time)")
        if credit:
            origin = "".join(str(fragment) for fragment in credit.find_all(string=True, recursive=False)).strip() or None
            origin = origin or (node_text(credit.select_one("a")) or None)

    blocks = article_blocks(body)
    check_article_content(document, body, blocks, title)
    published = normalize_date(date_node.get("datetime") or node_text(date_node)) if date_node else None
    date_source = "visible_publication_time" if published else None
    if not published and not belongs_to(url, "36kr.com"):
        published, date_source = publication_field(document)
    sources = {key: value for key, value in {"published_at": date_source,
               "origin": "visible_source_credit" if origin else None,
               "author": "visible_byline" if author else None}.items() if value}
    origin_url = public_link(urljoin(url, link)) if link else None
    return Article(title, publisher, origin, published, blocks, attachments(body, url), {}, route + "+web",
                   author, sources, origin_url)


LOGIN_TITLE = re.compile(r"(?:请(?:先)?登录|用户登录|登录|Sign in|Log in)[.…\s]*", re.I)
GATE_TITLE = re.compile(r"(?:访问受限|访问异常|安全验证|Access Denied|Just a moment)[.…\s]*", re.I)
BOILERPLATE = re.compile(
    r"^(?:免责声明|风险提示|法律声明|特别声明|本公众号|未经.{0,24}(?:授权|许可)|版权所有|责任编辑|"
    r"访问权限|添加权限|炒股就看|▲向上滑动|.*?研究所(?:国内站|海外站)|"
    r"(?:摘要|正文|图解|阅读原文|相关阅读)$|https?://\S+$|[（(]?(?:文章来源|原文来源|稿源|来源)[：:])"
)


def check_gate_page(document, title=None):
    page_titles = (title or "", node_text(document.title), node_text(document.select_one("h1")))
    if any(LOGIN_TITLE.fullmatch(value) for value in page_titles):
        raise NewsError("页面要求登录。", "parse", "login_required")
    if any(GATE_TITLE.fullmatch(value) for value in page_titles):
        raise NewsError("页面要求访问验证。", "parse", "access_verification")


def check_article_content(document, body, blocks, title):
    check_gate_page(document, title)
    if not title or body is None:
        raise NewsError("页面未提取到可引用的文章。", "parse", "body_missing")
    substantive_length = 0
    for block in blocks:
        text = block["text"]
        if re.match(r"^(?:免责声明|法律声明)\b|^(?:免责声明|法律声明)[：:]", text):
            break
        if text != title and not BOILERPLATE.match(text):
            substantive_length += len(re.sub(r"[\W_]", "", text))
    if substantive_length == 0:
        code = "body_incomplete" if blocks or body.select_one("img") else "body_missing"
        raise NewsError("页面仅有图片或附带文字，缺少可引用正文。", "parse", code)


def parse_generic(html, document, url, route):
    from trafilatura import extract

    check_gate_page(document)
    result = extract(html, url=url, output_format="xml", with_metadata=True,
                     include_comments=False, include_tables=True)
    if not result:
        raise NewsError("页面未提取到文章正文。", "parse", "body_missing")
    parsed = BeautifulSoup(result, "xml")
    info = parsed.find("doc")
    extracted = parsed.find("main")
    blocks = article_blocks(extracted)
    title = (info.get("title") if info else None) or node_text(document.select_one("h1"))
    body = document.select_one("article, #artibody, .article-content, .v_news_content") or extracted
    check_article_content(document, body, blocks, title)
    origin, link = visible_credit(body)
    published, date_source = publication_field(document)
    publisher = info.get("sitename") or urlsplit(url).hostname
    if belongs_to(url, "saif.sjtu.edu.cn"):
        publisher = "上海交通大学上海高级金融学院"
        visible = normalize_date(node_text(document.select_one(".article_time .publish_time")))
        if visible:
            published, date_source = visible, "visible_publication_time"
    fields = {key: value for key, value in {"published_at": date_source,
              "origin": "visible_source_credit" if origin else None}.items() if value}
    return Article(title, publisher,
                   origin or meta(document, "source", "ContentSource"),
                   published, blocks, attachments(document, url), {}, route + "+trafilatura", info.get("author"),
                   fields or None, public_link(urljoin(url, link)) if link else None)


def check_public_target(url):
    safe = normalize_url(url)
    target = urlsplit(safe)
    if belongs_to(safe, "weixin.qq.com"):
        raise NewsError("微信公众号链接仅用于标注出处。请提供公开文章页。",
                        "resolve_source", "wechat_url", {"destination": public_link(safe)})
    if (target.hostname.split(".")[0] in {"login", "passport", "sso"}
            or re.search(r"(?:^|/)(?:login|signin|sign-in|sign_in|sso)(?:\.[a-z]+)?(?:/|$)", target.path, re.I)):
        raise NewsError("链接进入登录页面。请提供匿名可读的公开文章页。",
                        "resolve_source", "login_required", {"destination": public_link(safe)})


def download_html(url, *, public_web=False, rss=False):
    for attempt in range(2):
        try:
            target = url
            request_options = {"allow_redirects": False} if public_web else {}
            for _ in range(6):
                if public_web:
                    check_public_target(target)
                with requests.get(target, timeout=15, headers={"User-Agent": "Mozilla/5.0"},
                                  **request_options) as response:
                    if response.is_redirect and public_web:
                        target = urljoin(target, response.headers["Location"])
                        continue
                    if response.status_code in (502, 503, 504) and attempt == 0:
                        break
                    if response.status_code >= 400:
                        raise NewsError(f"服务器返回 HTTP {response.status_code}。", "http", "http_error",
                                        {"http_status": response.status_code})
                    mime = response.headers.get("Content-Type", "").lower()
                    if mime and "html" not in mime and not rss:
                        raise NewsError("链接返回其他文件类型。请使用公开文章页。", "http", "non_html")
                    return response.content, normalize_url(response.url)
            else:
                raise NewsError("页面跳转次数超过上限。", "resolve_source", "too_many_redirects")
        except (requests.Timeout, requests.ConnectionError) as exc:
            if attempt:
                code = "network_timeout" if isinstance(exc, requests.Timeout) else "network_error"
                raise NewsError("连接文章网站失败或超时。", "http", code) from exc
        except requests.RequestException as exc:
            raise NewsError("无法完成文章请求。", "http", "network_error") from exc


WECHAT_SNAPSHOT = """() => {
    const title = document.querySelector('#activity-name');
    const body = document.querySelector('#js_content, .rich_media_content');
    const metaTitle = document.querySelector('meta[property="og:title"]')?.content;
    const bodyText = body?.textContent.trim() || '';
    return {url: location.href, title: document.title, title_node: Boolean(title),
        body_node: Boolean(body), body_length: bodyText.length,
        ready: Boolean((title?.textContent.trim() || metaTitle) && bodyText),
        page_message: document.body?.innerText.slice(0, 600) || ''};
}"""


def wait_for_wechat(page, diagnostics_dir, browser_channel, headed, timeout=20):
    from playwright.sync_api import Error as BrowserError

    deadline = monotonic() + timeout
    last = {}
    while True:
        try:
            last = page.evaluate(WECHAT_SNAPSHOT)
            final = last["url"]
            if belongs_to(final, "mp.weixin.qq.com") and WECHAT_ARTICLE.fullmatch(urlsplit(final).path):
                if last["ready"]:
                    return page.content(), normalize_url(final)
                if WECHAT_DELETED.search(last["page_message"]):
                    break
        except BrowserError as exc:
            if not any(term in str(exc).lower() for term in ("navigation", "execution context was destroyed")):
                raise
        if monotonic() >= deadline:
            break
        page.wait_for_timeout(250)

    final = last.get("url", page.url)
    diagnostics = {"final_url": public_link(final), "page_title": re.sub(r"https?://\S+", "[链接]", last.get("title", ""))[:160],
                   "title_node": last.get("title_node"), "body_node": last.get("body_node"),
                   "body_length": last.get("body_length"), "browser": browser_channel, "headed": headed}
    if diagnostics_dir:
        from uuid import uuid4

        try:
            diagnostics_dir.mkdir(parents=True, exist_ok=True)
            screenshot = diagnostics_dir / f"wechat-{uuid4().hex[:12]}.png"
            page.screenshot(path=str(screenshot), timeout=3000)
            diagnostics["screenshot"] = str(screenshot)
        except (BrowserError, OSError):
            diagnostics["screenshot"] = None
    try:
        if WECHAT_GATE.search(last.get("page_message", "")):
            raise WechatVerification("微信公众号要求访问验证。可导入已取得的正文或摘录。")
        check_destination("https://mp.weixin.qq.com/s", final)
        return final_wechat_snapshot(page, final)
    except CaptureError as exc:
        exc.diagnostics.update(diagnostics)
        raise


def final_wechat_snapshot(page, final):
    html = page.content()
    try:
        parse_article(html, final, "browser")
    except NewsError as exc:
        if exc.code == "body_missing":
            raise NewsError("等待公众号正文超时。可用有头诊断或导入已有摘录。",
                            "browser_page", "body_timeout") from exc
        raise
    return html, normalize_url(final)


def render_html(url, selectors, channel, *, headed=False, diagnostics_dir=None, public_web=False):
    with browser_session(url, channel, headed) as (browser, selected):
        from playwright.sync_api import Error as BrowserError, TimeoutError as BrowserTimeout

        page = browser.new_page()
        wechat = belongs_to(url, "mp.weixin.qq.com")
        blocked = None
        if public_web:
            def guard(route):
                nonlocal blocked
                request = route.request
                if request.is_navigation_request():
                    try:
                        check_public_target(request.url)
                    except NewsError as exc:
                        try:
                            main_navigation = request.frame == page.main_frame
                        except BrowserError:
                            main_navigation = True
                        if main_navigation:
                            blocked = exc
                        route.abort()
                        return
                route.continue_()

            page.route("**/*", guard)
        try:
            response = page.goto(url, wait_until="commit" if wechat else "domcontentloaded", timeout=18000)
        except BrowserTimeout as exc:
            if blocked:
                raise blocked from exc
            if not wechat or page.url == "about:blank":
                raise NewsError("浏览器打开网页超时。", "browser_page", "navigation_timeout",
                                {"final_url": public_link(page.url), "browser": selected}) from exc
            response = None
        except BrowserError as exc:
            if blocked:
                raise blocked from exc
            raise
        if response and response.status >= 400:
            raise NewsError(f"浏览器收到 HTTP {response.status}。", "browser_page", "http_error",
                            {"http_status": response.status, "final_url": public_link(page.url)})
        if wechat:
            return wait_for_wechat(page, diagnostics_dir, selected, headed)
        try:
            page.locator(selectors).first.wait_for(state="attached", timeout=8500)
        except BrowserTimeout:
            pass
        if blocked:
            raise blocked
        if public_web:
            check_public_target(page.url)
        return page.content(), normalize_url(page.url)


def check_destination(requested, resolved):
    if belongs_to(requested, "mp.weixin.qq.com"):
        path = urlsplit(resolved).path
        if belongs_to(resolved, "mp.weixin.qq.com") and path.startswith(("/mp/wappoc_appmsgcaptcha", "/mp/verify")):
            raise WechatVerification("微信公众号要求访问验证。可导入已取得的正文或摘录。")
        if not belongs_to(resolved, "mp.weixin.qq.com") or not WECHAT_ARTICLE.fullmatch(path):
            raise NewsError("微信公众号链接未到达文章页。请检查分享链接。", "browser_page", "unexpected_destination")
    if urlsplit(requested).path.rstrip("/") and urlsplit(resolved).path in ("", "/"):
        raise NewsError("文章链接已重定向到站点首页。")
    for domain, article_pattern in (("mof.gov.cn", MOF_ARTICLE), ("eastmoney.com", EASTMONEY_ARTICLE)):
        if belongs_to(requested, domain) and article_pattern.search(urlsplit(requested).path):
            if not belongs_to(resolved, domain) or not article_pattern.search(urlsplit(resolved).path):
                raise NewsError("文章链接已重定向到非文章页面。")
            break


def fetch_article(url, channel, *, public_web=False, **browser_options):
    if public_web:
        check_public_target(url)
    check_dependencies()
    wechat = belongs_to(url, "mp.weixin.qq.com")
    try:
        html, resolved = download_html(url, public_web=True) if public_web else download_html(url)
    except NewsError as exc:
        if not wechat or exc.diagnostics.get("http_status") not in {403, 429}:
            raise
    else:
        if public_web:
            check_public_target(resolved)
        try:
            check_destination(url, resolved)
        except WechatVerification:
            pass
        else:
            try:
                return resolved, parse_article(html, resolved, "http")
            except WechatUnavailable:
                raise
            except NewsError as exc:
                if public_web and exc.code in {"body_incomplete", "access_verification", "login_required"}:
                    raise
    selectors = "article p,main p,.TRS_Editor p,h1"
    if belongs_to(url, "mp.weixin.qq.com"):
        selectors = WECHAT_BODY
    elif belongs_to(url, "eastmoney.com"):
        selectors = "#ContentBody p,#newsContent p,.article-body p"
    if public_web:
        browser_options["public_web"] = True
    html, resolved = render_html(url, selectors, channel, **browser_options)
    if public_web:
        check_public_target(resolved)
    check_destination(url, resolved)
    return resolved, parse_article(html, resolved, "browser")


def listing_urls(html, base_url, selector, source):
    if selector is None:
        try:
            candidates = [item.findtext("link") for item in ET.fromstring(html).findall("./channel/item")]
        except ET.ParseError as exc:
            raise NewsError("RSS 格式错误，未能读取文章列表。", "discovery", "invalid_feed") from exc
    else:
        candidates = [link["href"] for link in BeautifulSoup(html, "html.parser").select(selector)]
    domain, path_pattern = ARTICLE_PATHS[source]
    links = {}
    for candidate in filter(None, candidates):
        url = urljoin(base_url, candidate)
        if belongs_to(url, domain) and path_pattern.search(urlsplit(url).path):
            links[normalize_url(url)] = None
    return list(links)


def discover(source, limit, channel):
    check_dependencies()
    url, selector = SOURCES[source]
    html, resolved = download_html(url, public_web=True, rss=selector is None)
    links = listing_urls(html, resolved, selector, source)
    if not links and selector:
        html, resolved = render_html(url, selector, channel, public_web=True)
        links = listing_urls(html, resolved, selector, source)
    if not links:
        raise NewsError("栏目未提取到文章链接。", "discovery", "no_article_links")
    return links[:limit]


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY, url TEXT NOT NULL UNIQUE,
    first_seen TEXT NOT NULL, last_seen TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bodies (hash TEXT PRIMARY KEY, blocks TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS versions (
    id INTEGER PRIMARY KEY, article_id INTEGER NOT NULL REFERENCES articles,
    version INTEGER NOT NULL, body_hash TEXT NOT NULL REFERENCES bodies,
    content_hash TEXT NOT NULL, metadata TEXT NOT NULL, captured_at TEXT NOT NULL,
    UNIQUE (article_id, version)
);
CREATE TABLE IF NOT EXISTS event_articles (
    event TEXT NOT NULL, article_id INTEGER NOT NULL REFERENCES articles,
    PRIMARY KEY (event, article_id)
);
CREATE TABLE IF NOT EXISTS failures (
    url TEXT PRIMARY KEY, reason TEXT NOT NULL, attempted_at TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '{}'
);
"""


def open_archive(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    if "details" not in {row["name"] for row in db.execute("PRAGMA table_info(failures)")}:
        with db:
            db.execute("BEGIN IMMEDIATE")
            if "details" not in {row["name"] for row in db.execute("PRAGMA table_info(failures)")}:
                db.execute("ALTER TABLE failures ADD COLUMN details TEXT NOT NULL DEFAULT '{}' ")
    return db


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def classify_version(url, metadata, blocks):
    return classify({**metadata, "url": url, "blocks": blocks})


def save_article(db, url, article, event=None, requested_url=None):
    metadata = asdict(article)
    blocks = metadata.pop("blocks")
    body_hash = fingerprint([{key: value for key, value in block.items() if key != "section"}
                             for block in blocks])
    for optional in ("field_sources", "origin_url"):
        if not metadata[optional]:
            del metadata[optional]
    version_hash = fingerprint([body_hash, {key: value for key, value in metadata.items()
                                            if key not in {"route", "field_sources"}}])
    now = utc_now()
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""INSERT INTO articles (url, first_seen, last_seen) VALUES (?, ?, ?)
                     ON CONFLICT (url) DO UPDATE SET last_seen = excluded.last_seen""", (url, now, now))
        article_id = db.execute("SELECT id FROM articles WHERE url = ?", (url,)).fetchone()["id"]
        latest = db.execute("""SELECT id, version, content_hash, metadata FROM versions WHERE article_id = ?
                              ORDER BY version DESC LIMIT 1""", (article_id,)).fetchone()
        if latest and latest["content_hash"] == version_hash:
            status, version, version_id = "unchanged", latest["version"], latest["id"]
            archived = json.loads(latest["metadata"])
            classification = classify_version(url, archived, blocks)
            if (archived.get("classification") != classification
                    or (metadata.get("field_sources") and archived.get("field_sources") != metadata["field_sources"])):
                archived["classification"] = classification
                if metadata.get("field_sources"):
                    archived["field_sources"] = metadata["field_sources"]
                db.execute("UPDATE versions SET metadata = ? WHERE id = ?", (dump(archived), version_id))
        else:
            version = latest["version"] + 1 if latest else 1
            status = "updated" if latest else "created"
            classification = classify_version(url, metadata, blocks)
            metadata["classification"] = classification
            db.execute("INSERT OR IGNORE INTO bodies (hash, blocks) VALUES (?, ?)", (body_hash, dump(blocks)))
            version_id = db.execute(
                """INSERT INTO versions (article_id, version, body_hash, content_hash, metadata, captured_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (article_id, version, body_hash, version_hash, dump(metadata), now),
            ).lastrowid
        if event:
            db.execute("INSERT OR IGNORE INTO event_articles VALUES (?, ?)", (event, article_id))
        db.execute("DELETE FROM failures WHERE url IN (?, ?)", (url, requested_url or url))
    return {"status": status, "article_id": article_id, "version": version, "version_id": version_id,
            "url": url, "title": article.title, "route": article.route, "blocks": len(blocks),
            "published_at": article.published_at, "origin": article.origin, "classification": classification}


def read_version(db, *, article_id=None, version=None, version_id=None):
    if version_id is not None:
        field, params = "v.id = ?", [version_id]
    else:
        field, params = "v.article_id = ?", [article_id]
        if version is not None:
            field += " AND v.version = ?"
            params.append(version)
    row = db.execute(f"""SELECT v.*, a.url, b.blocks FROM versions v
        JOIN articles a ON a.id = v.article_id JOIN bodies b ON b.hash = v.body_hash
        WHERE {field} ORDER BY v.version DESC LIMIT 1""", params).fetchone()
    if not row:
        raise NewsError("没有找到对应的文章版本。")
    blocks = [{"evidence_id": f"{row['id']}:{i}", **block}
              for i, block in enumerate(json.loads(row["blocks"]), 1)]
    metadata = json.loads(row["metadata"])
    if "classification" not in metadata:
        metadata["classification"] = classify_version(row["url"], metadata, blocks)
    return {"article_id": row["article_id"], "version": row["version"], "version_id": row["id"],
            "captured_at": row["captured_at"], "url": row["url"], "blocks": blocks,
            **metadata}


def read_evidence(db, evidence_id):
    match = re.fullmatch(r"([1-9]\d*):([1-9]\d*)", evidence_id)
    if not match:
        raise NewsError("证据编号格式为 版本 ID:段落序号。")
    article = read_version(db, version_id=int(match[1]))
    index = int(match[2]) - 1
    if index >= len(article["blocks"]):
        raise NewsError("文章版本中没有这个段落。")
    keys = ("article_id", "version", "version_id", "title", "publisher", "author", "origin", "origin_url",
            "published_at", "captured_at", "url", "classification", "field_sources")
    return {**{key: article[key] for key in keys if key in article}, **article["blocks"][index]}


def read_event(db, event):
    rows = db.execute("""SELECT v.*, a.url, b.blocks FROM event_articles e
        JOIN articles a ON a.id = e.article_id
        JOIN versions v ON v.id = (SELECT id FROM versions WHERE article_id = a.id ORDER BY version DESC LIMIT 1)
        JOIN bodies b ON b.hash = v.body_hash
        WHERE e.event = ? ORDER BY v.id DESC""", (event,))
    grouped = {}
    for row in rows:
        metadata = json.loads(row["metadata"])
        classification = metadata.get("classification") or classify_version(
            row["url"], metadata, json.loads(row["blocks"]),
        )
        item = {"article_id": row["article_id"], "version_id": row["id"], "url": row["url"],
                "classification": classification,
                **{key: metadata[key] for key in ("title", "publisher", "origin", "published_at")}}
        grouped.setdefault(row["body_hash"], []).append(item)
    return {"event": event, "unique_texts": len(grouped), "sources": list(grouped.values())}


def label_archive(db):
    counts = {"original": 0, "processed": 0, "unknown": 0}
    updated = 0
    with db:
        db.execute("BEGIN IMMEDIATE")
        rows = db.execute("""SELECT v.id, v.metadata, a.url, b.blocks FROM versions v
            JOIN articles a ON a.id = v.article_id JOIN bodies b ON b.hash = v.body_hash""")
        for row in rows:
            metadata = json.loads(row["metadata"])
            classification = classify_version(row["url"], metadata, json.loads(row["blocks"]))
            counts[classification["category"]] += 1
            if metadata.get("classification") != classification:
                metadata["classification"] = classification
                db.execute("UPDATE versions SET metadata = ? WHERE id = ?", (dump(metadata), row["id"]))
                updated += 1
    return {"updated": updated, "versions_by_category": counts}


def save_failure(db, result):
    url = result["url"]
    if not url:
        return
    reason = result["reason"]
    details = {key: value for key, value in result.items() if key not in {"status", "url", "reason"}}
    with db:
        db.execute("""INSERT INTO failures (url, reason, attempted_at, details) VALUES (?, ?, ?, ?)
                     ON CONFLICT (url) DO UPDATE SET reason = excluded.reason,
                     attempted_at = excluded.attempted_at, details = excluded.details""",
                   (url, reason, utc_now(), dump(details)))


def import_url(db, ref, channel, event=None, **browser_options):
    url = ref
    try:
        url = normalize_url(ref)
        resolved, article = fetch_article(url, channel, **browser_options)
        return save_article(db, archive_link(resolved), article, event, requested_url=public_link(url))
    except CaptureError as exc:
        result = failure_result(url, exc)
    except ImportError as exc:
        result = failure_result(url, missing_dependency(exc))
    except ValueError:
        result = failure_result(url, NewsError("文章地址或返回数据格式不正确。", "parse", "invalid_input"))
    save_failure(db, result)
    return result


def import_text(db, args):
    if len(args.urls) != 1 or not args.title:
        raise NewsError("导入文本文件时，请提供一个原文链接和 --title。")
    url = archive_link(normalize_url(args.urls[0]))
    body = args.text_file.read_text(encoding="utf-8-sig")
    blocks = [{"kind": "paragraph", "text": line.strip(), "section": None}
              for line in body.splitlines() if line.strip()]
    if not blocks:
        raise NewsError("提供的文本文件没有正文。")
    article = Article(args.title, args.publisher or urlsplit(url).hostname, args.origin,
                      normalize_date(args.published_at), blocks, [], {}, "provided-text", args.author)
    return save_article(db, url, article, args.event)


def import_wechat_html(db, args):
    if len(args.urls) != 1:
        raise NewsError("导入公众号网页时请提供单个原文链接。", "parse", "invalid_input")
    url = archive_link(normalize_url(args.urls[0]))
    if not belongs_to(url, "mp.weixin.qq.com") or not WECHAT_ARTICLE.fullmatch(urlsplit(url).path):
        raise NewsError("请提供实际公众号文章链接。", "parse", "invalid_input")
    if "BeautifulSoup" not in globals():
        check_dependencies()
    document = BeautifulSoup(args.html_file.read_bytes(), "html.parser")
    canonical = meta(document, "og:url")
    if canonical and belongs_to(canonical, "mp.weixin.qq.com") and WECHAT_ARTICLE.fullmatch(urlsplit(canonical).path):
        original = archive_link(normalize_url(canonical))
        # The platform can publish the long and short article URLs for the same saved page.
        if urlsplit(original).path != "/s" and urlsplit(url).path != "/s" and original != url:
            raise NewsError("保存的网页对应另一个公众号文章链接。", "input_file", "source_mismatch")
    article = parse_wechat_article(document, url, "provided-html")
    return save_article(db, url, article, args.event)


def refresh(db, args):
    failed = False
    for source in dict.fromkeys(args.source or DEFAULT_SOURCES):
        fallback = source in {"wallstreetcn", "36kr"}
        scan_limit = args.limit + 5 if fallback else args.limit
        try:
            links = discover(source, scan_limit, args.browser)
        except CaptureError as exc:
            url = SOURCES[source][0]
            result = {"source": source, **failure_result(url, exc)}
            save_failure(db, result)
            print(dump(result), flush=True)
            failed = True
            continue
        with db:
            db.execute("DELETE FROM failures WHERE url = ?", (SOURCES[source][0],))
        usable = 0
        for url in links:
            result = import_url(db, url, args.browser, public_web=True)
            print(dump({"source": source, **result}), flush=True)
            if result["status"] == "failed":
                failed |= not fallback
                continue
            usable += 1
            if usable >= args.limit:
                break
        failed |= usable == 0
    return int(failed)


def move_event(db, article_id, source, destination):
    source, destination = source.strip(), destination.strip()
    if not source or not destination or source == destination:
        raise NewsError("请提供两个不同的非空事件名称。", "event_link", "invalid_input")
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM event_articles WHERE event = ? AND article_id = ?",
                          (source, article_id)).fetchone():
            raise NewsError("未找到这条文章与原事件的关联。", "event_link", "association_missing")
        db.execute("INSERT OR IGNORE INTO event_articles VALUES (?, ?)", (destination, article_id))
        db.execute("DELETE FROM event_articles WHERE event = ? AND article_id = ?", (source, article_id))
    return {"status": "moved", "article_id": article_id, "from": source, "to": destination}


def main():
    parser = argparse.ArgumentParser(description="采集财经新闻和政策原文，保存可回查的版本、段落和来源。")
    parser.add_argument("--db", type=Path, default=Path("news_archive.sqlite3"), help="SQLite 档案路径")
    parser.add_argument("--browser", choices=BROWSERS, default="auto")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="导入一个或多个公开链接")
    add.add_argument("urls", nargs="+")
    add.add_argument("--event", help="关联到指定事件")
    local_input = add.add_mutually_exclusive_group()
    local_input.add_argument("--text-file", type=Path, help="从 UTF-8 原文或摘录导入")
    local_input.add_argument("--html-file", type=Path, help="从已保存的公开公众号文章 HTML 导入")
    add.add_argument("--title")
    add.add_argument("--publisher")
    add.add_argument("--origin")
    add.add_argument("--author")
    add.add_argument("--published-at")
    add.add_argument("--headed", action="store_true", help="以有头浏览器观察公开页面加载")
    add.add_argument("--diagnostics-dir", type=Path, help="保存公众号失败截图的本地目录")
    update = commands.add_parser("refresh", help="刷新固定来源")
    update.add_argument("--source", choices=tuple(SOURCES), action="append", help="可重复，默认全部")
    update.add_argument("--limit", type=int, default=5, help="每个来源每轮检查的文章数")
    update.add_argument("--every-minutes", type=float, help="持续运行并按间隔刷新")
    show = commands.add_parser("show", help="读取文章及其可引用段落")
    show.add_argument("article_id", type=int)
    show.add_argument("--version", type=int)
    evidence = commands.add_parser("evidence", help="按证据编号读取一个段落")
    evidence.add_argument("evidence_id")
    event = commands.add_parser("event", help="查看指定事件的证据来源")
    event.add_argument("name")
    move = commands.add_parser("move-event", help="纠正文章的事件关联，保留资料和版本")
    move.add_argument("article_id", type=int)
    move.add_argument("source")
    move.add_argument("destination")
    commands.add_parser("failures", help="查看尚未恢复的抓取失败记录")
    commands.add_parser("label-sources", help="为档案中现有版本补写来源类型与标签")
    args = parser.parse_args()

    try:
        db = open_archive(args.db)
    except (OSError, sqlite3.Error):
        print(dump(failure_result(None, NewsError("无法打开或初始化档案。请检查数据库路径和权限。",
                                                "archive", "storage_error"))))
        return 1
    try:
        if args.command == "add":
            if args.text_file or args.html_file:
                try:
                    result = (import_text if args.text_file else import_wechat_html)(db, args)
                except (CaptureError, OSError, UnicodeError) as exc:
                    error = exc if isinstance(exc, CaptureError) else NewsError(
                        "无法读取提供的本地文件。请检查路径和编码。", "input_file", "file_unreadable")
                    result = failure_result(args.urls[0], error)
                    save_failure(db, result)
                print(dump(result))
                return int(result["status"] == "failed")
            results = [import_url(db, url, args.browser, args.event, public_web=True, headed=args.headed,
                                  diagnostics_dir=args.diagnostics_dir) for url in args.urls]
            for result in results:
                print(dump(result))
            return int(any(result["status"] == "failed" for result in results))
        if args.command == "refresh":
            if args.limit < 1 or (args.every_minutes is not None and args.every_minutes <= 0):
                raise NewsError("刷新上限和时间间隔必须大于 0。")
            if args.every_minutes is None:
                return refresh(db, args)
            while True:
                refresh(db, args)
                sleep(args.every_minutes * 60)
        if args.command == "show":
            result = read_version(db, article_id=args.article_id, version=args.version)
        elif args.command == "evidence":
            result = read_evidence(db, args.evidence_id)
        elif args.command == "event":
            result = read_event(db, args.name)
        elif args.command == "move-event":
            result = move_event(db, args.article_id, args.source, args.destination)
        elif args.command == "label-sources":
            result = label_archive(db)
        else:
            result = [{"status": "failed", "url": row["url"], "reason": row["reason"],
                       "attempted_at": row["attempted_at"], **json.loads(row["details"])}
                      for row in db.execute("SELECT * FROM failures ORDER BY attempted_at DESC")]
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (NewsError, OSError, sqlite3.Error, ImportError) as exc:
        print(f"采集失败：{exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
