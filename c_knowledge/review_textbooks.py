"""Resolve question-specific references against the installed textbook index."""

from contextlib import closing
from functools import lru_cache
import json
from pathlib import Path
import re
import sqlite3

from .kb_paths import SOURCE_ROOT

CATALOG = SOURCE_ROOT / "review_textbook_passages.json"
PAGE = re.compile(
    r"^(?:<!--\s*PDF(?:页| page)\s*(\d+)[^\n]*?-->|## PDF 第 (\d+) 页)[ \t]*$",
    re.M,
)


@lru_cache(maxsize=1)
def review_catalog():
    return json.loads(CATALOG.read_text(encoding="utf-8"))


@lru_cache(maxsize=24)
def _transcript_pages(path, modified_ns, size):
    text = path.read_text(encoding="utf-8-sig")
    markers = list(PAGE.finditer(text))
    return {
        int(marker[1] or marker[2]): "".join(text[marker.end():end].split())
        for marker, end in zip(markers, [m.start() for m in markers[1:]] + [len(text)])
    }


def review_textbook_cards(root, qid):
    """Return only mapped passages whose text still matches the local page."""
    root = Path(root).resolve()
    entry = review_catalog()[qid]
    books = (root / "01-教材知识库").resolve()
    database = books / ".textbook-index.sqlite3"
    if not database.is_file():
        return [], ["教材索引尚未建立，请运行 build_textbook_index.py 后重试。"]

    cards = []
    gaps = []
    try:
        with closing(sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)) as connection:
            connection.row_factory = sqlite3.Row
            for passage_id in entry["passages"]:
                row = connection.execute(
                    """SELECT locator, book, edition, chapter, section, body,
                              pdf_start, book_start
                       FROM passages WHERE id = ?""",
                    (passage_id,),
                ).fetchone()
                if row is None:
                    gaps.append("指定教材片段未在本机索引中找到，请核对教材版本并重建索引。")
                    continue
                path = (books / row["locator"].split("#", 1)[0]).resolve()
                pdf_page = row["pdf_start"]
                page = ""
                if path.is_relative_to(books / "教材转录") and path.is_file() and pdf_page is not None:
                    stat = path.stat()
                    page = _transcript_pages(path, stat.st_mtime_ns, stat.st_size).get(pdf_page, "")
                excerpt = row["body"].strip()
                if not excerpt or "".join(excerpt.split()) not in page:
                    gaps.append("本机教材片段与索引定位不一致，请核对转录文件并重建索引。")
                    continue

                location = [row["edition"], row["chapter"], row["section"]]
                if row["book_start"] is not None:
                    location.append(f"书页 {row['book_start']}")
                location.append(f"PDF 第 {pdf_page} 页")
                cards.append({
                    "kind": "textbook",
                    "id": passage_id,
                    "title": row["book"],
                    "locator": " / ".join(dict.fromkeys(filter(None, location))),
                    "chapter": row["chapter"],
                    "path": "c_knowledge/" + path.relative_to(root).as_posix(),
                    "claim": "用于核对" + entry["focus"] + "。",
                    "excerpt": excerpt,
                    "limitation": "教材转录用于理解概念和方法。题内数据、政策细节及实际效果需另核对应一手资料。公式与页码以教材原页为准。",
                    "verification": "local_transcript_checked",
                })
    except (OSError, sqlite3.Error, ValueError):
        gaps.append("本机教材文件或索引不可读，请检查知识库目录。")
    return cards, list(dict.fromkeys(gaps))
