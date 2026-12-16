"""Import a Douyin video using yt-dlp or the public web player."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

try:
    import requests
except ImportError as exc:
    requests = None
    _requests_error = exc

if __package__:
    from .classify_source import classify
    from .capture_runtime import (BROWSERS, CaptureError, browser_session, china_publication_time, existing_audio,
                                  failure_result, missing_dependency, public_link, require_media_tools,
                                  timestamp_now, video_report)
else:
    from classify_source import classify
    from capture_runtime import (BROWSERS, CaptureError, browser_session, china_publication_time, existing_audio,
                                 failure_result, missing_dependency, public_link, require_media_tools,
                                 timestamp_now, video_report)


MAX_DURATION_ERROR = 5
RANGE_BLOCK_BYTES = 1024 * 1024
RANGE_DOWNLOAD_MIN_BYTES = 16 * 1024 * 1024
JINGXUAN_SITE = "https://jingxuan.douyin.com/m/video/"
JINGXUAN_MOBILE = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36")
WORK_URL = re.compile(
    r"https://(?:(?:www\.)?(?:douyin\.com/video|iesdouyin\.com/share/video)|"
    r"jingxuan\.douyin\.com/m/video)/(\d+)(?=[/?#]|$)"
)
SHARE_URL = re.compile(r"https://v\.douyin\.com/[A-Za-z0-9_-]+/?")
PLAYER = """() => [...document.querySelectorAll('video[data-xgplayerid]')]
    .find(video => video.readyState >= 2 && Number.isFinite(video.duration) && video.duration > 0)"""
JINGXUAN_PLAYER = """() => [...document.querySelectorAll('video')]
    .find(video => video.readyState >= 2 && Number.isFinite(video.duration) && video.duration > 0)"""


class ImportFailure(CaptureError):
    pass


def jingxuan_page(work_id):
    if requests is None:
        raise missing_dependency(_requests_error)
    url = JINGXUAN_SITE + work_id
    try:
        for attempt in range(2):
            with requests.get(url, headers={"User-Agent": JINGXUAN_MOBILE}, timeout=15,
                              allow_redirects=False) as response:
                if response.status_code in {401, 403, 429}:
                    raise ImportFailure("抖音精选公开页面访问受限。", "browser_page", "access_restricted")
                if response.status_code in {404, 502, 503, 504} and not attempt:
                    continue
                if response.status_code != 200:
                    raise ImportFailure(f"抖音精选公开页面返回 HTTP {response.status_code}。",
                                        "browser_page", "public_page_unavailable")
                page = response.content.decode("utf-8", errors="replace")
                break
    except requests.RequestException as exc:
        raise ImportFailure("抖音精选公开页面读取失败。", "browser_page", "network_error") from exc
    match = re.search(r"<script[^>]*>\s*window\._SSR_DATA\s*=\s*", page)
    try:
        data = json.JSONDecoder().raw_decode(page, match.end())[0]["data"]["storeState"]
        detail = data["detail"]
        if detail.get("isForbiden", {}).get("result") or data.get("guide-model", {}).get("isBanCity"):
            raise ImportFailure("抖音精选页面显示该作品受限。", "browser_page", "access_restricted")
        video = detail["videoData"]["result"]
        if str(video["gid"]) == work_id and video["media_user"]["id"]:
            return video, data["user-page"]["videoList"].get("result") or []
    except (AttributeError, KeyError, TypeError, ValueError):
        pass
    raise ImportFailure("公开页面缺少可核实的抖音精选作品和作者信息。",
                        "browser_page", "public_page_unavailable")


def resolve_work(text):
    links = re.findall(r"https://[^\s\"<>，。！、]+", text)
    for link in links:
        work = WORK_URL.match(link)
        short = SHARE_URL.match(link)
        if not work and short:
            link = short.group()
            with requests.get(link, stream=True, timeout=12) as response:
                work = WORK_URL.match(response.url)
        if work:
            return link, work[1]
    raise ImportFailure("请提供抖音作品页链接或可解析的分享短链。", "resolve_source", "invalid_input")


def probe(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(result.stdout)
    return float(info["format"]["duration"]), {s["codec_type"] for s in info["streams"]}


def duration_error(measured, expected):
    return abs(measured - expected) / expected * 100


def ffmpeg(*args):
    subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", *map(str, args)],
        capture_output=True, check=True,
    )


def save_audio(source, destination, expected):
    ffmpeg("-i", source, "-vn", "-c:a", "libmp3lame", "-q:a", 2, destination)
    measured, _ = probe(destination)
    error = duration_error(measured, expected)
    if error > MAX_DURATION_ERROR:
        raise ImportFailure(f"MP3 时长误差为 {error:.2f}%，超过 5%。", "media_validation", "media_duration_mismatch")
    return {"measured_seconds": measured, "difference_percent": error}


def download_with_ytdlp(url, workdir, output):
    from yt_dlp import YoutubeDL

    options = {
        "quiet": True,
        "noprogress": True,
        "socket_timeout": 12,
        "retries": 0,
        "extractor_retries": 0,
        "format": "bv*+ba/b",
        "merge_output_format": "mp4",
        "outtmpl": str(workdir / "ytdlp.%(ext)s"),
    }
    with redirect_stderr(io.StringIO()), YoutubeDL(options) as downloader:
        info = downloader.extract_info(url, download=True)
        download = info.get("requested_downloads") or []
        filename = download[0]["filepath"] if download else downloader.prepare_filename(info)
    source = Path(filename)
    if not source.is_file() or not info.get("duration"):
        raise ImportFailure("yt-dlp 未取得可校验的媒体。")
    check = save_audio(source, output / "audio.mp3", info["duration"])
    _, streams = probe(source)
    video_file = None
    if "video" in streams:
        video_file = f"video{source.suffix}"
        source.replace(output / video_file)
    return {
        "route": "yt-dlp",
        "title": info.get("title"), "description": info.get("description"),
        "uploader": info.get("channel") or info.get("uploader"),
        "uploader_id": info.get("uploader_id"), "tags": info.get("tags"),
        "thumbnail": info.get("thumbnail"), "upload_date": info.get("upload_date"),
        "timestamp": info.get("timestamp"),
        "duration": info["duration"], "video_file": video_file, **check,
    }


def fetch_track(url, path, page, headers):
    # The request uses only cookies set in this command's new, anonymous context.
    cookies = {item["name"]: item["value"] for item in page.context.cookies([url])}
    with requests.get(url, headers=headers, cookies=cookies, stream=True,
                      allow_redirects=False, timeout=18) as response:
        if response.status_code not in (200, 206):
            raise ImportFailure(f"播放源返回 HTTP {response.status_code}。")
        expected_bytes = None
        if response.status_code == 206:
            interval = re.fullmatch(r"bytes 0-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
            if not interval or int(interval[1]) + 1 != int(interval[2]):
                raise ImportFailure("播放源只返回了部分文件。")
            expected_bytes = int(interval[2])
        with path.open("wb") as file:
            for chunk in response.iter_content(256 * 1024):
                file.write(chunk)
        if expected_bytes is not None and path.stat().st_size != expected_bytes:
            raise ImportFailure("播放源下载不完整。")


def fetch_track_ranges(url, path, page, headers, size):
    cookies = {item["name"]: item["value"] for item in page.context.cookies([url])}
    workers = 3

    def read_range(start):
        end = min(start + RANGE_BLOCK_BYTES, size) - 1
        request_headers = {**headers, "Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"}
        with requests.get(url, headers=request_headers, cookies=cookies, stream=True,
                          allow_redirects=False, timeout=12) as response:
            if (response.status_code != 206
                    or response.headers.get("Content-Range") != f"bytes {start}-{end}/{size}"):
                raise ImportFailure("公开播放源返回了不同的媒体区间。")
            content = response.content
            if len(content) != end - start + 1:
                raise ImportFailure("公开播放源返回的媒体区间不完整。")
            return content

    batch_size = RANGE_BLOCK_BYTES * workers
    with ThreadPoolExecutor(max_workers=workers) as executor, path.open("wb") as file:
        for offset in range(0, size, batch_size):
            starts = range(offset, min(offset + batch_size, size), RANGE_BLOCK_BYTES)
            for content in executor.map(read_range, starts):
                file.write(content)


def public_metadata(page):
    return page.evaluate("""player => {
        const titleElement = document.querySelector('h1');
        const title = titleElement?.innerText.trim();
        let account;
        let posted;
        for (let node = titleElement; node && node !== document.body; node = node.parentElement) {
            const accounts = [...node.querySelectorAll('a[href*="/user/"]')]
                .map(link => ({
                    name: link.innerText.split(/\\n|认证徽章/)[0].trim(),
                    id: new URL(link.href).pathname.split('/')[2]
                }))
                .filter(item => item.id && item.name && !['更多作品', '我的'].includes(item.name));
            if (!account && new Set(accounts.map(item => item.id)).size === 1) {
                account = accounts[0];
            }
            posted ??= node.innerText.match(/发布时间[：:]\\s*(\\d{4}-\\d{2}-\\d{2}\\s+\\d{2}:\\d{2})/)?.[1];
            if (account && posted) break;
        }
        return {
            title, description: title, duration: player.duration,
            uploader: account?.name ?? null, uploader_id: account?.id ?? null,
            published_at: posted ?? null,
            tags: [...(title?.matchAll(/#([^\\s#]+)/g) ?? [])].map(match => match[1]),
            thumbnail: document.querySelector('meta[property="og:image"]')?.content || player.poster || null,
        };
    }""", page.wait_for_function(PLAYER, timeout=18000))


def download_with_browser(url, workdir, output, channel, jingxuan=None):
    with browser_session(url, channel) as (browser, _selected):
        from playwright.sync_api import TimeoutError as BrowserTimeout

        try:
            mobile = {"user_agent": JINGXUAN_MOBILE, "is_mobile": True, "has_touch": True,
                      "viewport": {"width": 393, "height": 851}} if jingxuan else {}
            page = browser.new_page(**mobile)
            observed = {}

            def observe(response):
                host = urlsplit(response.url).hostname or ""
                media_type = response.headers.get("content-type", "")
                if (host.endswith(".douyinvod.com") and response.status in (200, 206)
                        and media_type.startswith(("audio/", "video/"))):
                    interval = re.fullmatch(r"bytes \d+-\d+/(\d+)", response.headers.get("content-range", ""))
                    if interval:
                        observed[response.url] = int(interval[1])
                    else:
                        observed.setdefault(response.url, 0)

            page.on("response", observe)
            response = page.goto(url, wait_until="domcontentloaded", timeout=15000)
            if response and response.status >= 400:
                raise ImportFailure(f"抖音作品页返回 HTTP {response.status}。", "browser_page", "http_error",
                                    {"http_status": response.status})
            if jingxuan:
                if urlsplit(page.url).netloc != "jingxuan.douyin.com":
                    raise ImportFailure("抖音精选播放器跳转到其他站点。", "browser_page", "unexpected_destination")
                player = page.wait_for_function(JINGXUAN_PLAYER, timeout=18000)
                expected = jingxuan.get("duration")
                if expected and duration_error(player.evaluate("video => video.duration"), expected) > MAX_DURATION_ERROR:
                    raise ImportFailure("公开播放器与作品页的时长差异超过 5%。", "media_validation",
                                        "media_duration_mismatch")
                metadata = {**jingxuan, "duration": expected or player.evaluate("video => video.duration")}
            else:
                page.locator("h1").first.wait_for(timeout=12000)
                metadata = public_metadata(page)
            headers = {"Referer": url, "Range": "bytes=0-",
                       "User-Agent": page.evaluate("navigator.userAgent")}
            audio_track = video_track = None
            video_has_audio = False
            check = None
            for index, (media_url, size) in enumerate(list(observed.items())):
                candidate = workdir / f"track-{index}.mp4"
                try:
                    if jingxuan and size >= RANGE_DOWNLOAD_MIN_BYTES:
                        fetch_track_ranges(media_url, candidate, page, headers, size)
                    else:
                        fetch_track(media_url, candidate, page, headers)
                    seconds, streams = probe(candidate)
                    if duration_error(seconds, metadata["duration"]) > MAX_DURATION_ERROR:
                        continue
                    if "audio" in streams and audio_track is None:
                        check = save_audio(candidate, output / "audio.mp3", metadata["duration"])
                        audio_track = candidate
                    if "video" in streams and video_track is None:
                        video_track = candidate
                        video_has_audio = "audio" in streams
                except (requests.RequestException, ImportFailure, subprocess.CalledProcessError,
                        ValueError, KeyError):
                    continue
                if audio_track and video_track:
                    break
        except BrowserTimeout as exc:
            raise ImportFailure("公开播放器加载超时。可核对作品是否可播放，或从视频文件导入。",
                                "browser_page", "player_timeout") from exc

    if audio_track is None:
        raise ImportFailure("已打开作品页，未取得通过 5% 时长校验的完整音频。",
                            "media_validation", "media_incomplete")
    video_file = None
    if video_track:
        video_file = "video.mp4"
        if video_has_audio:
            video_track.replace(output / video_file)
        else:
            ffmpeg("-i", video_track, "-i", audio_track, "-map", "0:v:0",
                   "-map", "1:a:0", "-c", "copy", output / video_file)
    route = "public-jingxuan-player" if jingxuan else "public-browser-player"
    return {"route": route, **metadata, **check, "video_file": video_file}


def jingxuan_metadata(work_id, expected_author=None):
    video, _ = jingxuan_page(work_id)
    author = video["media_user"]
    if expected_author and str(author["id"]) != expected_author:
        raise ImportFailure("作品作者 ID 与白名单不符。", "resolve_source", "unexpected_author")
    model = json.loads(video.get("video_model") or "{}")
    posted = video.get("publish_time")
    return {
        "title": video.get("title"), "description": video.get("abstract"),
        "uploader": author.get("screen_name"), "uploader_id": str(author["id"]),
        "timestamp": posted, "published_at": datetime.fromtimestamp(posted, timezone.utc).isoformat() if posted else None,
        "tags": video.get("tag"), "thumbnail": video.get("cover_image_url"),
        "duration": model.get("video_duration"),
    }


def main():
    parser = argparse.ArgumentParser(description="从抖音作品链接导入媒体并校验 MP3 时长。")
    parser.add_argument("share_text", help="作品页链接、分享短链或含链接的分享文本")
    parser.add_argument("--output-dir", type=Path, default=Path("video_imports"), help="结果目录")
    parser.add_argument("--browser", choices=BROWSERS, default="auto", help="备用路径使用的浏览器")
    parser.add_argument("--jingxuan-author-id", help="下载前核对的抖音精选作者 ID")
    parser.add_argument("--json", action="store_true", help="输出可用于联调的 JSON 状态")
    args = parser.parse_args()

    canonical = next((match.group() for pattern in (WORK_URL, SHARE_URL)
                      if (match := pattern.search(args.share_text))), None)
    destination = None
    try:
        if requests is None:
            raise missing_dependency(_requests_error)
        share, work_id = resolve_work(args.share_text)
        canonical = f"https://www.douyin.com/video/{work_id}"
        output_root = args.output_dir.resolve()
        output_root.mkdir(parents=True, exist_ok=True)
        destination = output_root / work_id
        if destination.exists():
            raise FileExistsError(destination)
        require_media_tools()
        from yt_dlp.utils import DownloadError

        with TemporaryDirectory(prefix=".douyin-", dir=output_root) as scratch:
            workdir = Path(scratch)
            results = workdir / "result"
            results.mkdir()
            if share.startswith(JINGXUAN_SITE) or args.jingxuan_author_id:
                metadata = download_with_browser(JINGXUAN_SITE + work_id, workdir, results, args.browser,
                                                 jingxuan=jingxuan_metadata(work_id, args.jingxuan_author_id))
            else:
                try:
                    metadata = download_with_ytdlp(canonical, workdir, results)
                except (DownloadError, ImportFailure, subprocess.CalledProcessError, ValueError, KeyError):
                    metadata = download_with_browser(canonical, workdir, results, args.browser)
            metadata.update(platform="douyin", id=work_id, share_url=public_link(share), source_url=canonical,
                            audio_file="audio.mp3", captured_at=timestamp_now(),
                            published_at=china_publication_time(metadata.get("published_at")))
            metadata["classification"] = classify(metadata)
            (results / "metadata.json").write_text(
                json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
            )
            results.rename(destination)
        video_report({"status": "created", "url": canonical, "stage": "output", "route": metadata["route"],
                      "metadata_path": str(destination / "metadata.json")}, args.json,
                     f"{metadata['route']} | {metadata['measured_seconds']:.3f} 秒 | "
                     f"时长误差 {metadata['difference_percent']:.4f}% | {destination}")
        return 0
    except FileExistsError:
        if existing_audio(destination, "douyin"):
            video_report({"status": "already_exists", "url": canonical, "stage": "output",
                          "metadata_path": str(destination / "metadata.json")}, args.json,
                         f"结果目录已存在，可复用：{destination}")
            return 0
        error = ImportFailure("结果目录已存在且缺少采集文件。请换输出目录。", "output", "output_conflict")
    except CaptureError as exc:
        error = exc
    except ImportError as exc:
        error = missing_dependency(exc)
    except requests.RequestException:
        error = ImportFailure("抖音请求失败，请检查网络后重试。", "resolve_source", "network_error")
    except (subprocess.CalledProcessError, ValueError, KeyError):
        error = ImportFailure("无法读取或转换抖音媒体。", "media_validation", "media_invalid")
    except OSError:
        error = ImportFailure("无法写入或发布采集结果。", "output", "storage_error")
    video_report(failure_result(canonical, error), args.json, f"导入失败：{error}", error=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
