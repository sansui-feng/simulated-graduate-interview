"""Archive a Bilibili work or part and validate its MP3 duration."""

import argparse
from contextlib import redirect_stderr
import io
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

try:
    import requests
except ImportError as exc:
    requests = None
    _requests_error = exc

if __package__:
    from .classify_source import classify
    from .capture_runtime import CaptureError, existing_audio, failure_result, missing_dependency, require_media_tools, timestamp_now, video_report
else:
    from classify_source import classify
    from capture_runtime import CaptureError, existing_audio, failure_result, missing_dependency, require_media_tools, timestamp_now, video_report


VIDEO_ID = re.compile(r"(?:BV[0-9A-Za-z]{10}|av[0-9]+)")
FORMAT_FIELDS = ("format_id", "ext", "acodec", "vcodec", "width", "height", "fps", "abr", "tbr")


def resolve_source(text, part=None):
    url = urlsplit(text.strip())
    if url.hostname in {"bilibili.com", "www.bilibili.com"} and url.scheme in {"http", "https"}:
        identifier = url.path.rstrip("/").removeprefix("/video/")
        values = parse_qs(url.query).get("p", [])
        if part is None and values:
            part = int(values[-1])
    else:
        identifier = text.strip()
    if not VIDEO_ID.fullmatch(identifier) or (part is not None and part < 1):
        raise ValueError("请提供有效的 B 站作品页、BV/av 号或正整数分 P。")
    source = f"https://www.bilibili.com/video/{identifier}/"
    return source + (f"?p={part}" if part else ""), part


def duration_check(audio, expected):
    measured = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(audio)],
        text=True,
    ).strip())
    if not math.isfinite(measured) or measured <= 0:
        raise ValueError("音频时长无法测量。")
    error = abs(expected - measured) / expected * 100 if expected and expected > 0 else None
    return {
        "duration": expected,
        "probe_duration": measured,
        "error_percent": error,
        "duration_status": "passed" if error is not None and error <= 5 else "needs_review",
    }


def download(url, workdir, settings, format_selector="bestaudio/best", prefix="audio"):
    from yt_dlp import YoutubeDL

    options = {
        **settings,
        "quiet": True,
        "noprogress": True,
        "socket_timeout": 15,
        "retries": 1,
        "extractor_retries": 1,
        "format": format_selector,
        "outtmpl": str(workdir / (prefix + "-%(id)s.%(ext)s")),
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}],
    }
    with redirect_stderr(io.StringIO()), YoutubeDL(options) as downloader:
        return downloader.extract_info(url, download=True)


def public_details(bvid, source):
    try:
        with requests.get("https://api.bilibili.com/x/web-interface/view",
                          params={"bvid": bvid}, headers={"Referer": source}, timeout=8) as response:
            if response.ok:
                return response.json().get("data") or {}
    except (requests.RequestException, ValueError):
        pass
    return {}


def save_cover(url, output, referer):
    if not url:
        return None
    extensions = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
    try:
        with requests.get(url, headers={"Referer": referer}, timeout=10) as response:
            extension = extensions.get(response.headers.get("Content-Type", "").split(";")[0])
            if response.ok and extension and response.content:
                filename = "cover." + extension
                (output / filename).write_bytes(response.content)
                return filename
    except requests.RequestException:
        pass
    return None


def save_part(entry, part, page_metadata, source, workdir, output, settings):
    from yt_dlp.utils import DownloadError

    url = f"{source}?p={part}"
    audio = workdir / f"audio-{entry['id']}.mp3"
    check = duration_check(audio, entry.get("duration") or page_metadata.get("duration"))
    selected = entry.get("requested_downloads") or [entry]
    format_id = selected[0].get("format_id")
    retry = None
    if check["error_percent"] is not None and check["error_percent"] > 5:
        alternatives = [
            item["format_id"] for item in reversed(entry.get("formats", []))
            if item.get("format_id") and item["format_id"] != format_id
            and item.get("vcodec") == "none" and item.get("acodec") not in ("none", None)
        ]
        if alternatives:
            retry = {"format_id": alternatives[0], "status": "failed",
                     "initial_error_percent": check["error_percent"]}
            try:
                alternate = download(url, workdir, settings, alternatives[0], "retry")
                alternative = workdir / f"retry-{alternate['id']}.mp3"
                measure = duration_check(alternative, check["duration"])
                retry.update(status=measure["duration_status"], error_percent=measure["error_percent"])
                if measure["error_percent"] < check["error_percent"]:
                    audio, check, format_id = alternative, measure, alternatives[0]
            except (DownloadError, OSError, subprocess.CalledProcessError, ValueError):
                pass
        else:
            retry = {"status": "no_alternative"}
    filename = f"part-{part}.mp3"
    audio.replace(output / filename)
    return {
        "index": part, "title": page_metadata.get("part") or entry.get("title"),
        "cid": page_metadata.get("cid") or entry.get("cid"), "source_url": url,
        "mp3": filename, "selected_format_id": format_id, **check,
        "retry": retry, "subtitle_languages": sorted((entry.get("subtitles") or {})),
        "automatic_caption_languages": sorted((entry.get("automatic_captions") or {})),
        "formats": [{key: item[key] for key in FORMAT_FIELDS if item.get(key) is not None}
                    for item in entry.get("formats", [])],
    }


def main():
    cli = argparse.ArgumentParser(description="保存 B 站作品元数据、各分 P 音频和时长校验记录。")
    cli.add_argument("source", help="B 站作品页链接、BV 号或 av 号")
    cli.add_argument("--part", type=int, help="只导入指定分 P")
    cli.add_argument("--output-dir", type=Path, default=Path("video_imports"))
    cli.add_argument("--json", action="store_true", help="输出可用于联调的 JSON 状态")
    auth = cli.add_mutually_exclusive_group()
    auth.add_argument("--cookies-file", type=Path, help="已获授权的 Cookie 文件")
    auth.add_argument("--cookies-from-browser", choices=("edge", "chrome", "firefox"),
                      help="已获授权的本机浏览器")
    args = cli.parse_args()
    source_url = None
    destination = None
    try:
        try:
            source_url, selected_part = resolve_source(args.source, args.part)
        except ValueError as exc:
            raise CaptureError("请提供有效的 B 站作品页、BV/av 号或正整数分 P。",
                               "resolve_source", "invalid_input") from exc
        url = source_url
        base = args.output_dir.resolve()
        base.mkdir(parents=True, exist_ok=True)
        requested_id = urlsplit(url).path.rstrip("/").split("/")[-1]
        requested_name = f"{requested_id}-p{selected_part}" if selected_part else requested_id
        destination = base / requested_name
        if requested_id.startswith("BV") and destination.exists():
            raise FileExistsError(destination)
        require_media_tools()
        if requests is None:
            raise missing_dependency(_requests_error)
        from yt_dlp.utils import DownloadError

        with TemporaryDirectory(prefix=".bilibili-", dir=base) as temp:
            workdir = Path(temp)
            output = workdir / "result"
            output.mkdir()
            settings = {}
            if args.cookies_file:
                jar = workdir / "access.cookies"
                shutil.copyfile(args.cookies_file, jar)
                settings["cookiefile"] = str(jar)
            if args.cookies_from_browser:
                settings["cookiesfrombrowser"] = (args.cookies_from_browser,)
            try:
                info = download(url, workdir, settings)
            except DownloadError as exc:
                http = re.search(r"HTTP(?: Error)?\s+(\d{3})", str(exc))
                details = {"http_status": int(http[1])} if http else {}
                raise CaptureError("yt-dlp 未能下载 B 站媒体。请检查公开播放状态和网络。",
                                   "download", "download_failed", details) from exc
            entries = list(info.get("entries") or [info])
            if not entries:
                raise ValueError("未取得任何分 P。")
            bvid = entries[0]["id"].split("_", 1)[0]
            if not VIDEO_ID.fullmatch(bvid) or not bvid.startswith("BV"):
                raise ValueError("未确认作品的 BV 号。")
            canonical = f"https://www.bilibili.com/video/{bvid}/"
            destination = base / (f"{bvid}-p{selected_part}" if selected_part else bvid)
            if destination.exists():
                raise FileExistsError(destination)
            details = public_details(bvid, canonical)
            pages = {page["page"]: page for page in details.get("pages", [])}
            first = entries[0]
            old_id = re.search(r"bilibili (\d+)_part\d+", " ".join(first.get("_old_archive_ids") or []))
            metadata = {
                key: info.get(key) or first.get(key)
                for key in ("uploader", "uploader_id", "timestamp", "upload_date",
                            "description", "tags", "categories")
            }
            metadata.update(
                platform="bilibili", route="yt-dlp", bvid=bvid, source_url=canonical,
                selected_part=selected_part, title=details.get("title") or info.get("title"),
                aid=details.get("aid") or (int(old_id[1]) if old_id else None),
                captured_at=timestamp_now(),
                used_authorized_cookies=bool(settings), total_parts=len(pages) or (len(entries) if not selected_part else None),
                cover_file=save_cover(first.get("thumbnail"), output, canonical),
                parts=[
                    save_part(entry, n, pages.get(n, {}), canonical, workdir, output, settings)
                    for n, entry in enumerate(entries, selected_part or 1)
                ],
            )
            metadata["classification"] = classify(metadata)
            (output / "metadata.json").write_text(
                json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
            )
            output.rename(destination)
        statuses = ", ".join(f"P{item['index']} {item['duration_status']}" for item in metadata["parts"])
        status = "needs_review" if any(part["duration_status"] != "passed" for part in metadata["parts"]) else "created"
        result = {"status": status, "url": source_url, "stage": "output", "metadata_path": str(destination / "metadata.json")}
        if status == "needs_review":
            result.update(stage="media_validation", reason_code="duration_needs_review", reason="部分音频时长需要复核。")
        video_report(result, args.json, f"{destination} | {statuses}")
        return 0
    except FileExistsError:
        if existing_audio(destination, "bilibili"):
            video_report({"status": "already_exists", "url": source_url, "stage": "output",
                          "metadata_path": str(destination / "metadata.json")}, args.json,
                         f"结果目录已存在，可复用：{destination}")
            return 0
        error = CaptureError("结果目录已存在且缺少采集文件。请换输出目录。", "output", "output_conflict")
    except ImportError as exc:
        error = missing_dependency(exc)
    except CaptureError as exc:
        error = exc
    except (ValueError, KeyError, subprocess.CalledProcessError):
        error = CaptureError("无法读取或转换 B 站媒体。", "media_validation", "media_invalid")
    except OSError:
        error = CaptureError("无法写入或发布采集结果。", "output", "storage_error")
    video_report(failure_result(source_url, error), args.json, f"采集失败：{error}", error=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
