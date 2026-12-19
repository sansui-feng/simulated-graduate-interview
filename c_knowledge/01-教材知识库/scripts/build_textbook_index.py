"""Build the local FTS5 index for the C role's three textbook collections."""

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import TemporaryDirectory

import textbook_search as search


ROOT = Path(__file__).resolve().parents[1]
TRANSCRIPTS = ROOT / "教材转录"
ORIGINAL_SOURCE = "b-textbooks"
FINANCE_SOURCE = "finance-core-20261209"
PERSONAL_SOURCE = "personal-textbooks-md-20261213"
PERSONAL_PAGE = re.compile(r"^<!-- PDF page ([0-9]+) -->[ \t]*$", re.M)
CHINESE = re.compile(r"[\u3400-\u9fff]")
CONVERSION_NOISE = re.compile(
    r"^\s*(?:lOMoARcPSD\|\d+|P[12]\s*[:：]\s*[A-Z/]+|JWBT539[^\n]*|!\[.*?\]\([^\n]*\))\s*$",
    re.M,
)
SOURCE_LABELS = {
    "ocr_translation": "用户提供的中译本 OCR 转录；文字、数字和公式可能识别有误",
    "machine_translation": "用户提供的中文机器翻译；非官方译文，术语和公式需核对",
}


def index_personal(connection, locator_root):
    catalog = json.loads((ROOT / "个人教材书目.json").read_text(encoding="utf-8"))
    source = (TRANSCRIPTS / "个人教材").resolve(strict=True)
    chapters, bodies, book_ids = [], {}, set()
    for book in catalog:
        book_id = book["id"]
        if not re.fullmatch(r"[a-z0-9-]+", book_id) or book_id in book_ids:
            raise ValueError(f"个人教材编号有误或重复：{book_id}")
        book_ids.add(book_id)
        file = (source / book["file"]).resolve(strict=True)
        if file.parent != source or file.suffix.lower() != ".md":
            raise ValueError(f"个人教材必须是本目录下的 Markdown：{file.name}")
        data = file.read_bytes()
        if hashlib.sha256(data).hexdigest() != book["sha256"]:
            raise ValueError(f"个人教材文件不完整或已修改：{file.name}")
        markdown = search.decode_text(data)
        pages = list(PERSONAL_PAGE.finditer(markdown))
        if [int(page[1]) for page in pages] != list(range(1, book["pages"] + 1)):
            raise ValueError(f"个人教材原 PDF 页标记缺失或顺序异常：{file.name}")

        for start in range(0, len(pages), 20):
            blocks = []
            for index in range(start, min(start + 20, len(pages))):
                end = pages[index + 1].start() if index + 1 < len(pages) else len(markdown)
                body = CONVERSION_NOISE.sub("", markdown[pages[index].end():end].strip())
                if len(CHINESE.findall(body)) >= 20:
                    blocks.append(f"<!-- PDF页 {index + 1} -->\n\n{body}")
            if not blocks:
                continue
            key = f"{book_id}/pdf-{start + 1:04d}"
            chapters.append(search.Chapter(
                path=key,
                book_id=book_id,
                book=book["title"],
                author=book["author"],
                edition=book["edition"],
                chapter="用户提供的中文教材",
                original_title=book["original_title"],
                isbn=book["isbn"],
                markdown_locator=str(file),
                text_source=SOURCE_LABELS[book["method"]],
            ))
            bodies[key] = "\n\n".join(blocks)
    search.sync(connection, source, PERSONAL_SOURCE, chapters, bodies.__getitem__, locator_root)


def build_index(database):
    database = database.resolve()
    with TemporaryDirectory(prefix=".textbook-index-", dir=database.parent) as temp:
        pending = Path(temp) / database.name
        with closing(sqlite3.connect(pending)) as connection:
            if database.is_file():
                with closing(sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)) as existing:
                    existing.backup(connection)
            search.index_source(
                connection, TRANSCRIPTS / "原有三本教材", ORIGINAL_SOURCE,
                locator_root=database.parent,
            )
            search.index_source(
                connection, TRANSCRIPTS / "五本金融核心教材", FINANCE_SOURCE,
                ROOT / "金融核心教材书目.json", locator_root=database.parent,
            )
            index_personal(connection, database.parent)
            collections = dict.fromkeys((ORIGINAL_SOURCE, FINANCE_SOURCE, PERSONAL_SOURCE))
            for group, count, passages in connection.execute(
                "SELECT source_id, COUNT(DISTINCT book_id), COUNT(*) FROM passages GROUP BY source_id"
            ):
                if group in collections:
                    collections[group] = (count, passages)
            for group, expected in zip(collections, (3, 5, 8)):
                if not collections[group] or collections[group][0] != expected:
                    raise ValueError(f"{group} 未成功索引预期的 {expected} 本教材")
        pending.replace(database)
    return collections


def main():
    parser = argparse.ArgumentParser(description="为 C 岗的 16 本教材建立本地检索索引。")
    parser.add_argument("--db", type=Path, default=search.DEFAULT_DB)
    options = parser.parse_args()
    try:
        collections = build_index(options.db)
    except (KeyError, TypeError, ValueError, OSError, sqlite3.Error) as error:
        print(f"建库失败：{error}", file=sys.stderr)
        return 1
    for group, (books, passages) in collections.items():
        print(f"{group}  {books} 本  {passages:,} 个片段")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
