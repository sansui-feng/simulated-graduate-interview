"""Diagnostics and browser startup shared by the capture commands."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import re
from shutil import which
import sys
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import getproxies


BROWSERS = ("auto", "msedge", "chrome", "chromium")
CHINA_TIME = timezone(timedelta(hours=8))


class CaptureError(Exception):
    def __init__(self, reason, stage="capture", code="capture_failed", diagnostics=None):
        super().__init__(reason)
        self.stage = stage
        self.code = code
        self.diagnostics = diagnostics or {}


def public_link(url):
    try:
        parts = urlsplit(url or "")
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
            return None
    except ValueError:
        return None
    allowed = {"__biz", "mid", "idx", "sn"} if parts.hostname == "mp.weixin.qq.com" and parts.path.rstrip("/") == "/s" else set()
    if parts.hostname in ("bilibili.com", "www.bilibili.com"):
        allowed = {"p"}
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if k in allowed])
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def timestamp_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def china_publication_time(value):
    if value and re.match(r"\d{4}-\d{2}-\d{2}[ T]", value):
        time = datetime.fromisoformat(value.removesuffix("Z") + ("+00:00" if value.endswith("Z") else ""))
        if time.tzinfo is None:
            time = time.replace(tzinfo=CHINA_TIME)
        return time.isoformat(timespec="seconds")
    return value


def failure_result(url, error):
    result = {"status": "failed", "url": public_link(url), "stage": error.stage,
              "reason_code": error.code, "reason": str(error)}
    if error.diagnostics:
        result["diagnostics"] = error.diagnostics
    return result


def missing_dependency(exc):
    name = exc.name or "未知 Python 模块"
    return CaptureError(f"缺少 Python 依赖 {name}。请安装 requirements.txt 中的依赖。",
                        "preflight", "dependency_missing", {"dependency": name})


def require_media_tools():
    missing = [name for name in ("ffmpeg", "ffprobe") if which(name) is None]
    if missing:
        raise CaptureError(f"PATH 找不到 {', '.join(missing)}。请安装 FFmpeg 后重试。",
                           "preflight", "tool_missing", {"tools": missing})


def video_report(result, as_json, message, *, error=False):
    stream = sys.stderr if error and not as_json else sys.stdout
    print(json.dumps(result, ensure_ascii=False) if as_json else message, file=stream)


def existing_audio(destination, platform):
    if destination is None or not destination.is_dir():
        return False
    try:
        data = json.loads((destination / "metadata.json").read_text(encoding="utf-8"))
        if data.get("platform") != platform:
            return False
        names = [part["mp3"] for part in data["parts"]] if platform == "bilibili" else [data["audio_file"]]
        return bool(names) and all(
            (file := (destination / name).resolve()).is_relative_to(destination.resolve())
            and file.is_file() and file.stat().st_size > 0 for name in names
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def browser_proxy(url):
    proxy = getproxies().get(urlsplit(url).scheme)
    if not proxy:
        return {}
    parts = urlsplit(proxy if "://" in proxy else f"http://{proxy}")
    return {"proxy": {"server": f"{parts.scheme}://{parts.netloc.rsplit('@', 1)[-1]}"}}


@contextmanager
def browser_session(url, channel="auto", headed=False):
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError as exc:
        raise missing_dependency(exc) from exc

    candidates = (("msedge", "chrome", "chromium") if sys.platform == "win32"
                  else ("chrome", "chromium", "msedge")) if channel == "auto" else (channel,)
    tried = {}
    try:
        with sync_playwright() as playwright:
            for candidate in candidates:
                options = {"headless": not headed, "timeout": 8000, **browser_proxy(url)}
                if candidate != "chromium":
                    options["channel"] = candidate
                try:
                    browser = playwright.chromium.launch(**options)
                except Error as exc:
                    detail = str(exc).lower()
                    missing = any(marker in detail for marker in ("doesn't exist", "not found", "not installed"))
                    tried[candidate] = "browser_not_installed" if missing else "browser_launch_failed"
                    continue
                try:
                    yield browser, candidate
                finally:
                    browser.close()
                return
    except Error as exc:
        raise CaptureError("浏览器运行中断。请检查浏览器和网络后重试。",
                           "browser_page", "browser_failed") from exc

    unavailable = all(code == "browser_not_installed" for code in tried.values())
    code = "browser_not_installed" if unavailable else "browser_launch_failed"
    reason = ("找不到所选浏览器。可指定已安装的 Chrome 或 Edge，或运行 python -m playwright install chromium。"
              if unavailable else "所选浏览器未能启动。请检查安装、显示环境和运行日志。")
    raise CaptureError(reason, "browser_launch", code, {"attempted_browsers": tried})
