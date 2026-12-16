"""Export article and video evidence for the workbench from a local event catalog."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys

NEWS_SCRIPTS = Path(__file__).resolve().parents[2].parent / "02-新闻知识库" / "finance-news-capture" / "scripts"
if str(NEWS_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(NEWS_SCRIPTS))
from import_news import belongs_to, read_event, read_version

if __package__:
    from .capture_runtime import china_publication_time
    from .classify_source import classify
else:
    from capture_runtime import china_publication_time
    from classify_source import classify


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def asset_path(base, path):
    path = path.resolve()
    if not path.is_file():
        raise ValueError(f"事件目录引用的文件不存在：{path}")
    return os.path.relpath(path, base).replace(os.sep, "/")


def export_article(article, event_id, archive, supplemental):
    url = article["url"]
    wechat = belongs_to(url, "mp.weixin.qq.com")
    route = article["route"]
    published = supplemental.get("published_at") or article["published_at"]
    if wechat or any(belongs_to(url, domain) for domain in ("mof.gov.cn", "ndrc.gov.cn", "eastmoney.com", "cri.cn",
                                                            "finance.sina.com.cn", "36kr.com", "pbcsf.tsinghua.edu.cn")):
        published = china_publication_time(published)
    result = dict(event_id=event_id, material_id=f"{event_id}/text/{article['article_id']}",
                  material_type="wechat_article" if wechat else "article", title=article["title"],
                  publisher=article.get("publisher"), author=article.get("author"), origin=article.get("origin"),
                  source_url=url, origin_url=article.get("origin_url"), published_at=published, captured_at=article["captured_at"],
                  effective_on=article.get("policy_dates", {}).get("effective_on"),
                  acquisition={"method": route, "status": "provided_html" if route.startswith("provided-html") else
                               "provided_text" if route == "provided-text" else "captured"},
                  classification=article["classification"],
                  location={"archive": archive, "article_id": article["article_id"], "version": article["version"],
                            "version_id": article["version_id"], "paragraph_count": len(article["blocks"]),
                            "evidence_prefix": f"{article['version_id']}:"},
                  field_sources={"event_id": "catalog", "acquisition": "archive", "classification": "archive",
                                 **(article.get("field_sources") or {})})
    if supplemental:
        result["note"] = {key: supplemental[key] for key in ("role", "evidence_id", "source_crosscheck_url") if key in supplemental}
        result["field_sources"]["note"] = "event_review"
        if supplemental.get("published_at"):
            result["field_sources"]["published_at"] = "event_review"
    return result


def export_clip(clip, event_id, base, directory):
    return dict(event_id=event_id, material_id=f"{event_id}/video/{clip['material_id']}",
                material_type="video_excerpt", title=clip["title"], publisher=clip.get("publisher"),
                author=clip.get("author"), origin=clip.get("origin"), source_url=clip["source_url"],
                published_at=china_publication_time(clip.get("published_at")), captured_at=clip.get("captured_at"),
                acquisition={"method": "archived_video_excerpt", "status": "captured"}, classification=clip["classification"],
                location={"platform": clip["platform"], "work_id": clip["material_id"].split("-", 1)[1], "part": None,
                          "start_seconds": clip["clip_start_seconds"], "end_seconds": clip["clip_end_seconds"],
                          "audio_path": None, "media_path": asset_path(base, directory / clip["clip_file"]),
                          "subtitle_path": asset_path(base, directory / clip["subtitle_file"]),
                          "subtitle_clock": "clip_relative"},
                duration_validation={"media_seconds": clip.get("clip_probe_duration_seconds"),
                                     "source_seconds": clip.get("platform_duration_seconds"),
                                     "source_audio_seconds": clip.get("source_audio_seconds"),
                                     "source_error_percent": clip.get("source_duration_error_percent")},
                note={"role": clip.get("role"), "policy_evidence": clip.get("policy_evidence", []),
                      "basis": clip.get("verification")},
                field_sources={"event_id": "catalog", "classification": "event_review", "note": "event_review",
                               "duration_validation": "verified_media"})


def export_video(path, event_id, base):
    metadata = read_json(path)
    platform = metadata["platform"]
    work_id = metadata.get("bvid") or metadata["id"]
    published = metadata.get("published_at")
    if not published and metadata.get("timestamp"):
        published = datetime.fromtimestamp(metadata["timestamp"], timezone.utc).isoformat(timespec="seconds")
    if not published and (day := metadata.get("upload_date")) and len(day) == 8 and day.isdigit():
        published = f"{day[:4]}-{day[4:6]}-{day[6:]}"
    parts = metadata["parts"] if platform == "bilibili" else [metadata]
    results = []
    for part in parts:
        number = part.get("index")
        audio = part.get("mp3") or part["audio_file"]
        source_seconds = part.get("duration")
        measured = part.get("probe_duration", part.get("measured_seconds"))
        error = part.get("error_percent", part.get("difference_percent"))
        subtitle = path.parent / Path(audio).with_suffix(".srt")
        media = part.get("video_file")
        material_id = f"{event_id}/video/{platform}-{work_id}" + (f"-p{number}" if number else "")
        results.append(dict(event_id=event_id, material_id=material_id, material_type="video",
                            title=part.get("title") or metadata.get("title"), publisher=metadata.get("uploader"),
                            source_url=part.get("source_url", metadata["source_url"]), author=None, origin=None,
                            published_at=china_publication_time(published), captured_at=metadata.get("captured_at"),
                            acquisition={"method": metadata.get("route"),
                                         "status": "captured" if error is not None and error <= 5 else "needs_review"},
                            classification=metadata.get("classification") or classify(metadata),
                            location={"platform": platform, "work_id": work_id, "part": number,
                                      "start_seconds": 0, "end_seconds": source_seconds,
                                      "audio_path": asset_path(base, path.parent / audio),
                                      "media_path": asset_path(base, path.parent / media) if media else None,
                                      "subtitle_path": asset_path(base, subtitle) if subtitle.is_file() else None,
                                      "subtitle_clock": "source_relative" if subtitle.is_file() else None},
                            duration_validation={"source_seconds": source_seconds, "source_audio_seconds": measured,
                                                 "source_error_percent": error},
                            field_sources={"event_id": "catalog", "classification": "metadata_or_classifier"}))
    return results


def export_catalog(catalog, output):
    base = catalog.parent.resolve()
    events = []
    for entry in read_json(catalog)["events"]:
        event_id, title = entry["event_id"], entry["title"]
        archive = asset_path(base, base / entry["archive"])
        replay = base / entry["replay"] if entry.get("replay") else None
        notes = read_json(replay).get("supplemental_sources", []) if replay else []
        text_notes = {item["version_id"]: item for item in notes if item["material_type"] == "wechat_article"}
        with closing(sqlite3.connect((base / archive).resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            sources = read_event(db, title)["sources"]
            materials = [export_article(read_version(db, version_id=item["version_id"]), event_id, archive,
                                        text_notes.get(item["version_id"], {}))
                         for group in sources for item in group]
        materials.extend(export_clip(item, event_id, base, replay.parent)
                         for item in notes if item["material_type"] == "video_excerpt")
        for path in entry.get("videos", []):
            materials.extend(export_video(base / path, event_id, base))
        if not materials:
            raise ValueError(f"事件没有可导出的材料：{title}")
        for material in materials:
            material["missing_fields"] = [key for key, value in material.items() if value is None]
            material["missing_fields"].extend(f"location.{key}" for key, value in material["location"].items()
                                              if value is None and key != "part")
        events.append({"event_id": event_id, "title": title, "materials": materials})
    return {"schema_version": 1, "asset_base": os.path.relpath(base, output.parent.resolve()).replace(os.sep, "/"),
            "events": events}


def main():
    parser = argparse.ArgumentParser(description="导出可供工作台接入的事件、资料与证据定位。")
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = export_catalog(args.catalog, args.output)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        parser.exit(1, f"导出失败：{exc}\n")


if __name__ == "__main__":
    main()
