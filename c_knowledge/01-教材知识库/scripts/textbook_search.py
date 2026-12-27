"""Index local Markdown textbooks and retrieve verifiable passages."""

import argparse
from collections import Counter
from contextlib import closing
from dataclasses import dataclass, replace
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sqlite3
import sys
import unicodedata
from urllib.parse import unquote
import zipfile


DEFAULT_DB = Path(__file__).resolve().parents[1] / ".textbook-index.sqlite3"
PARSER_VERSION = 2
MIGRATION_FILE = "教材片段ID迁移.json"
PAGE = re.compile(r"^\s*<!--\s*PDF页\s*(\d+)(?:\s*[｜|]\s*书页\s*(-?\d+))?\s*-->\s*$", re.M)
HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$")
PDF_HEADING = re.compile(r"^##[ \t]+PDF[ \t]+第[ \t]*(\d+)[ \t]*页[ \t]*$", re.M)
PDF_BOOKMARK = re.compile(r"^- \[((?:第\d+章|词汇表|术语表|附录)[^\]\n]*)\]\(#pdf-(\d+)\)$", re.M)
EPUB_CHAPTER = re.compile(r"^(#{2,6})[ \t]+(第\d+章[^\n]*)$", re.M)
EPUB_ANCHOR = re.compile(r'^<a id="(epub-\d+)"></a>[ \t]*$', re.M)
CONVERSION_LINE = re.compile(r'^\s*(?:\[查看原页\]\(.*\)|!\[.*\]\(.*\)|<!-- 原页未提取到文本 -->)\s*$', re.M)
EMPTY_ANCHOR = re.compile(r'<a\s+id=["\'](?:pdf|epub)-[\w.:-]+["\']\s*>\s*</a>', re.I)
HAN = r"\u3400-\u9fff"
WORD = re.compile(rf"[{HAN}]+|[a-z0-9]+")
QUESTION_FILLER = re.compile(r"为什么|怎么理解|怎么解释|有什么区别|分别是什么|是什么|请问|请解释|还是|了吗|了以后")
EXERCISE_LABEL = re.compile(r"^(?:课后练习|练习题|习题|思考题|概念思考题|应用题|cfa\s*习题|网络练习)", re.I)
EXERCISE_PROMPT = re.compile(r"解释你\s*的|请\s*(?:计算|描述|回答|说明|画出)|正确、错误|你的答案|\d+\s*\\?[.．、]\s*下列")
NUMBERED_ITEM = re.compile(r"(?m)^\s*(?:\d{1,3}|[ivx]{1,4})\s*\\?[.．、)）](?!\d)", re.I)
TRACK_TERMS = {
    "professional": ("案例", "例如", "实例", "实务", "决策", "应用", "实践中", "举例"),
    "academic": ("假设", "假定", "推导", "定理", "证明", "成立条件", "估计量", "因果关系"),
}
CONCEPTS = (
    (("双重差分", "倍差估计量", "差分中的差分", "difference-in-differences"), ("自然实验", "处理组")),
    (("工具变量", "IV"), ("内生性", "排除限制")),
    (("两阶段最小二乘", "2SLS", "TSLS"), ("工具变量", "第一阶段")),
    (("普通最小二乘", "最小二乘法", "OLS"), ("多元回归",)),
    (("IS-LM", "ISLM"), ("总需求", "货币市场")),
    (("降息", "利率下调", "政策利率下降"), ("货币政策传导", "利率", "货币政策")),
    (("借不到钱", "贷不到款", "贷款难", "融资难"),
     ("银行信贷", "银行贷款", "贷款供给", "贷款很难获得", "贷款风险", "信贷配给", "贷款")),
    (("生产率", "生产效率"), ("技术进步", "经济增长")),
    (("通胀", "通货膨胀"), ("物价水平",)),
    (("资本资产定价模型", "CAPM"), ("贝塔", "证券市场线")),
    (("加权平均资本成本", "WACC"), ("债务成本", "权益资本成本")),
    (("期权平价", "看跌看涨期权平价", "看涨看跌期权平价", "看跌-看涨平价",
      "看跌-看涨期权平价", "看跌期权 看涨期权 平价", "put-call parity"),
     ("看涨期权", "看跌期权", "无套利")),
    (("货币政策传导", "货币政策的传导机制"), ("银行贷款途径", "信用途径", "资产负债表途径")),
    (("ETF", "交易型开放式指数基金", "交易所交易基金"),
     ("开放式基金", "资产净值", "基金份额", "申购", "赎回")),
    (("资金流入", "净流入", "净申购", "新增资金流入"),
     ("基金份额", "基金资产净值", "资产净值", "申购", "赎回")),
    (("需求曲线移动", "需求曲线的移动", "沿需求曲线", "需求量变化"),
     ("沿着需求曲线", "需求量", "商品自身价格", "需求曲线", "需求函数")),
    (("涨价", "降价", "商品自身价格"),
     ("商品价格", "价格变动", "价格提供曲线", "价格的函数", "最优选择点")),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS chapters (
    source_id TEXT NOT NULL, path TEXT NOT NULL, digest TEXT NOT NULL,
    PRIMARY KEY (source_id, path)
);
CREATE TABLE IF NOT EXISTS passages (
    rowid INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE,
    source_id TEXT NOT NULL, path TEXT NOT NULL, locator TEXT NOT NULL,
    book_id TEXT NOT NULL, book TEXT NOT NULL, author TEXT NOT NULL,
    edition TEXT NOT NULL, chapter TEXT NOT NULL, section TEXT NOT NULL,
    position INTEGER NOT NULL, book_start INTEGER, book_end INTEGER,
    pdf_start INTEGER, pdf_end INTEGER, text_source TEXT NOT NULL, body TEXT NOT NULL,
    isbn TEXT, original_title TEXT, pdf_locator TEXT
);
CREATE INDEX IF NOT EXISTS passages_chapter ON passages (source_id, path, position);
CREATE INDEX IF NOT EXISTS passages_book ON passages (book_id, edition);
CREATE VIRTUAL TABLE IF NOT EXISTS passage_search USING fts5(heading, body);
CREATE TRIGGER IF NOT EXISTS passage_delete AFTER DELETE ON passages BEGIN
    DELETE FROM passage_search WHERE rowid = old.rowid;
END;
"""


@dataclass(frozen=True)
class Chapter:
    path: str
    book_id: str
    book: str
    author: str
    edition: str
    chapter: str
    expected_pages: tuple[int, int, int] | None = None
    original_title: str | None = None
    isbn: str | None = None
    markdown_locator: str | None = None
    pdf_path: str | None = None
    text_source: str | None = None
    read_path: str | None = None


def prepare_index(connection):
    connection.executescript(SCHEMA)
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        columns = {row[1] for row in connection.execute("PRAGMA table_info(passages)")}
        for name in ("isbn", "original_title", "pdf_locator"):
            if name not in columns:
                connection.execute(f"ALTER TABLE passages ADD COLUMN {name} TEXT")


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def normalize_lines(value):
    return value.replace("\r\n", "\n").replace("\r", "\n")


def decode_text(data):
    return normalize_lines(data.decode("utf-8-sig"))


def normalize(value):
    value = unicodedata.normalize("NFKC", normalize_lines(value)).lower()
    value = re.sub(r"[—–−]", "-", value)
    return re.sub(rf"(?<=[{HAN}])[ \t]*(?:\n[ \t]*)?(?=[{HAN}])", "", value)


def tokens(value):
    result = []
    for word in WORD.findall(normalize(value)):
        if word.isascii():
            result.append(word)
        else:
            result.extend(word[index:index + 2] for index in range(len(word) - 1))
    return result


def library_chapters(paths, read):
    manifests = [path for path in paths if path.endswith("元数据/chapters.json")]
    if manifests:
        for manifest in sorted(manifests):
            prefix = manifest.removesuffix("元数据/chapters.json")
            for book in json.loads(read(manifest)):
                for chapter in book["chapters"]:
                    path = prefix + chapter["file"]
                    if path not in paths:
                        raise ValueError(f"章节索引指向缺失的文件 {path}")
                    pages = None
                    if all(chapter.get(key) is not None for key in ("pdf_page_start", "pdf_page_end")):
                        pages = (chapter["pdf_page_start"], chapter["pdf_page_end"], book["page_offset"])
                    yield Chapter(chapter["file"], book["key"], book["title"], book["author"], book["edition"],
                                  f"{chapter['label']} {chapter['title']}", pages, read_path=path)
        return

    for path in sorted(paths):
        item = PurePosixPath(path)
        if item.suffix.lower() != ".md" or item.stem.lower() in {"readme", "索引"}:
            continue
        if any(part.startswith(".") or part == "__MACOSX" for part in item.parts):
            continue
        book = item.parts[0] if len(item.parts) > 1 else item.stem
        yield Chapter(path, book, book, "", "", item.stem)


def catalog_chapters(source, catalog):
    books = json.loads(decode_text(catalog.read_bytes()))
    chapters, bodies = [], {}
    book_ids = set()
    for book in books:
        if book["key"] in book_ids:
            raise ValueError(f"书目包含重复的书籍 ID {book['key']}")
        book_ids.add(book["key"])
        file = (source / book["file"]).resolve(strict=True)
        if not file.is_relative_to(source) or file.suffix.lower() != ".md":
            raise ValueError(f"书目文件必须是来源目录里的 Markdown {file}")
        markdown = decode_text(file.read_bytes())
        if book["format"] == "pdf-markdown":
            entries = pdf_markdown_chapters(file, markdown, book)
        elif book["format"] == "epub-markdown":
            entries = epub_markdown_chapters(markdown)
        else:
            raise ValueError(f"不支持的教材格式 {book['format']}")

        for anchor, title, body, pdf_path in entries:
            path = f"{book['file']}#{anchor}"
            locator = str(file) if book["format"] == "pdf-markdown" else f"{file}#{anchor}"
            chapters.append(Chapter(
                path, book["key"], book["title"], book["author"], book["edition"], title,
                isbn=book["isbn"], original_title=book["original_title"], markdown_locator=locator,
                pdf_path=pdf_path, text_source=book["text_source"],
            ))
            if path in bodies:
                raise ValueError(f"目录中存在重复定位 {path}")
            bodies[path] = body
    return chapters, bodies


def pdf_markdown_chapters(file, markdown, book):
    pages = list(PDF_HEADING.finditer(markdown))
    numbers = [int(match[1]) for match in pages]
    if numbers != list(range(1, book["pdf_pages"] + 1)):
        raise ValueError(f"PDF 页标记有缺失或顺序异常 {file.name}")

    preface = markdown[:pages[0].start()]
    link = re.search(r"^\[原 PDF\]\(([^\n]+)\)$", preface, re.M)
    target = (file.parent / unquote(link[1])).resolve() if link else None
    pdf_path = str(target) if target and target.is_file() else None
    starts = book.get("chapters") or [[int(page), title] for title, page in PDF_BOOKMARK.findall(preface)]
    last = book["last_content_page"]
    if not starts or not 1 <= starts[0][0] <= last <= len(pages):
        raise ValueError(f"缺少有效的章节范围 {file.name}")

    for (start, title), (stop, _) in zip(starts, [*starts[1:], (last + 1, "")]):
        if not start < stop <= last + 1:
            raise ValueError(f"章节页码冲突 {file.name} {title}")
        blocks = []
        for number in range(start, stop):
            page = pages[number - 1]
            end = pages[number].start() if number < len(pages) else len(markdown)
            body = clean_conversion(markdown[page.end():end])
            if not body:
                continue
            offset = book.get("page_offset")
            label = f" ｜ 书页 {number - offset}" if offset is not None and number > offset else ""
            blocks.append(f"<!-- PDF页 {number}{label} -->\n\n{body}")
        yield f"pdf-{start:04d}", title, "\n\n".join(blocks), pdf_path


def epub_markdown_chapters(markdown):
    matches = list(EPUB_CHAPTER.finditer(markdown))
    anchors = list(EPUB_ANCHOR.finditer(markdown))
    if not matches or not anchors:
        raise ValueError("EPUB 转录缺少章节标题或锚点")
    anchor_positions = iter(anchors)
    current, upcoming = None, next(anchor_positions, None)
    for match, following in zip(matches, [*matches[1:], None]):
        while upcoming and upcoming.start() < match.start():
            current, upcoming = upcoming, next(anchor_positions, None)
        if current is None:
            raise ValueError(f"EPUB 章节缺少可回查锚点 {match[2]}")
        end = following.start() if following else len(markdown)
        body = clean_conversion(markdown[match.end():end])
        yield current[1], match[2], body, None


def chapter_passages(markdown, chapter):
    markdown = EMPTY_ANCHOR.sub("", normalize_lines(markdown))
    markers = list(PAGE.finditer(markdown))
    if chapter.expected_pages:
        start, end, offset = chapter.expected_pages
        observed = [(int(match[1]), int(match[2]) if match[2] else None) for match in markers]
        if observed != [(page, page - offset) for page in range(start, end + 1)]:
            raise ValueError(f"双页码标记与章节索引不一致 {chapter.path}")
    preface = markdown[:markers[0].start()] if markers else markdown[:1200]
    source = re.search(r"^\s*-\s*文本来源\s*[:：]\s*(.+)$", preface, re.M)
    text_source = chapter.text_source or (source[1].strip() if source else "Markdown，来源未标注")
    pages = [(markdown, None, None)]
    if markers:
        pages = [
            (markdown[match.end():following.start() if following else len(markdown)],
             int(match[2]) if match[2] else None, int(match[1]))
            for match, following in zip(markers, markers[1:] + [None])
        ]

    section = ""
    for content, book_page, pdf_page in pages:
        pending = []
        length = 0
        for block in re.split(r"\n\s*\n", content.strip()):
            if HEADING.fullmatch(block.strip()) or (pending and length + len(block) > 850):
                if pending:
                    yield section, book_page, pdf_page, text_source, "\n\n".join(pending)
                    pending, length = [], 0
            heading = HEADING.fullmatch(block.strip())
            if heading:
                section = heading[1]
                continue
            for piece in split_long_block(block.strip()):
                if pending and length + len(piece) > 850:
                    yield section, book_page, pdf_page, text_source, "\n\n".join(pending)
                    pending, length = [], 0
                if piece:
                    pending.append(piece)
                    length += len(piece) + 2
        if pending:
            yield section, book_page, pdf_page, text_source, "\n\n".join(pending)


def split_long_block(block):
    while len(block) > 1200:
        endings = list(re.finditer(r"[。！？!?\n]", block[450:1000]))
        boundary = 450 + endings[-1].end() if endings else 1000
        yield block[:boundary].strip()
        block = block[boundary:].strip()
    yield block


def clean_conversion(markdown):
    return EMPTY_ANCHOR.sub("", CONVERSION_LINE.sub("", markdown)).strip()


def relative_locator(locator, root):
    if not locator:
        return locator
    if root is None:
        return str(locator)
    filename, separator, anchor = str(locator).partition("#")
    path = Path(filename)
    if path.is_relative_to(root):
        return path.relative_to(root).as_posix() + separator + anchor
    return str(locator)


def sync(connection, source, source_id, chapters, read, locator_root):
    chapters = list(chapters)
    if not chapters or len(chapters) != len({chapter.path for chapter in chapters}):
        raise ValueError("资料为空或存在重复的章节路径")

    with connection:
        connection.execute("BEGIN IMMEDIATE")
        old = dict(connection.execute("SELECT path, digest FROM chapters WHERE source_id = ?", (source_id,)))
        changed = 0
        for chapter in chapters:
            input_path = chapter.read_path or chapter.path
            markdown = read(input_path)
            locator = relative_locator(chapter.markdown_locator, locator_root)
            if locator is None:
                locator = (f"{relative_locator(source, locator_root)}!/{input_path}" if source.is_file()
                           else relative_locator(source / input_path, locator_root))
            pdf_path = relative_locator(chapter.pdf_path, locator_root)
            reference = replace(chapter, markdown_locator=locator, pdf_path=pdf_path, read_path=None)
            fingerprint = digest(repr((PARSER_VERSION, reference)) + markdown)
            if old.pop(chapter.path, None) == fingerprint:
                continue
            connection.execute("DELETE FROM passages WHERE source_id = ? AND path = ?", (source_id, chapter.path))
            count = 0
            for count, (section, book_page, pdf_page, text_source, body) in enumerate(
                chapter_passages(markdown, chapter), start=1
            ):
                passage_id = digest(repr((source_id, chapter.path, count, book_page, pdf_page, body)))
                markdown_locator = locator
                if chapter.markdown_locator and pdf_page is not None:
                    markdown_locator = f"{locator}#pdf-{pdf_page:04d}"
                pdf_locator = f"{pdf_path}#page={pdf_page}" if pdf_path and pdf_page else None
                cursor = connection.execute(
                    """INSERT INTO passages (id, source_id, path, locator, book_id, book, author, edition,
                       chapter, section, position, book_start, book_end, pdf_start, pdf_end, text_source, body,
                       isbn, original_title, pdf_locator)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (passage_id, source_id, chapter.path, markdown_locator, chapter.book_id, chapter.book, chapter.author,
                     chapter.edition, chapter.chapter, section, count, book_page, book_page, pdf_page, pdf_page,
                     text_source, body, chapter.isbn, chapter.original_title, pdf_locator),
                )
                heading = " ".join((chapter.book, chapter.author, chapter.chapter, section, chapter.original_title or ""))
                connection.execute("INSERT INTO passage_search (rowid, heading, body) VALUES (?, ?, ?)",
                                   (cursor.lastrowid, " ".join(tokens(heading)), " ".join(tokens(body))))
            if not count:
                raise ValueError(f"章节没有可索引正文 {chapter.path}")
            connection.execute("INSERT OR REPLACE INTO chapters VALUES (?, ?, ?)",
                               (source_id, chapter.path, fingerprint))
            changed += 1

        for path in old:
            connection.execute("DELETE FROM passages WHERE source_id = ? AND path = ?", (source_id, path))
            connection.execute("DELETE FROM chapters WHERE source_id = ? AND path = ?", (source_id, path))
        total = connection.execute("SELECT COUNT(*) FROM passages WHERE source_id = ?", (source_id,)).fetchone()[0]
    return {"source_id": source_id, "index_version": PARSER_VERSION, "chapters": len(chapters), "updated": changed,
            "unchanged": len(chapters) - changed, "removed": len(old), "passages": total}


def index_source(connection, source, source_id=None, catalog=None, *, locator_root=None):
    source = source.resolve(strict=True)
    source_id = source_id or str(source)
    prepare_index(connection)
    if catalog is not None:
        if not source.is_dir():
            raise ValueError("--catalog 需要指定 Markdown 所在目录")
        chapters, bodies = catalog_chapters(source, catalog)
        return sync(connection, source, source_id, chapters, bodies.__getitem__, locator_root)
    if source.is_dir():
        paths = {path.relative_to(source).as_posix() for path in source.rglob("*")
                 if path.is_file() and path.suffix.lower() in {".md", ".json"}}
        def read(name):
            return decode_text((source / name).read_bytes())
        return sync(connection, source, source_id, library_chapters(paths, read), read, locator_root)
    with zipfile.ZipFile(source) as archive:
        paths = {entry.filename for entry in archive.infolist() if not entry.is_dir()}
        def read(name):
            return decode_text(archive.read(name))
        return sync(connection, source, source_id, library_chapters(paths, read), read, locator_root)


def contains(text, phrase):
    phrase = normalize(phrase)
    if re.fullmatch(r"[a-z0-9]+", phrase):
        return re.search(r"(?<![a-z0-9])" + phrase + r"(?![a-z0-9])", text) is not None
    return phrase in text


def result_row(row):
    result = dict(row)
    result.pop("rowid", None)
    result.pop("rank", None)
    result["source_type"] = "textbook"
    result["pdf_verified"] = False
    result["content_type"] = passage_type(row["section"], row["body"])
    return result


def passage_type(section, body):
    lead = normalize("\n".join(body.splitlines()[:3])).strip()
    section = normalize(section).strip()
    if re.search(r"^(?:练习题|习题|思考题)?(?:答案|解答)|^答案与解析", section) or re.match(r"^(?:习题)?(?:答案|解答)", lead):
        return "answer"
    if EXERCISE_LABEL.match(section) or EXERCISE_LABEL.match(lead):
        return "exercise"
    normalized = unicodedata.normalize("NFKC", body).lower()
    if len(EXERCISE_PROMPT.findall(normalized)) >= 2 or (len(NUMBERED_ITEM.findall(normalized)) >= 2 and
                                                         EXERCISE_PROMPT.search(normalized)):
        return "exercise"
    rows = body.splitlines()
    if sum(line.count("|") >= 3 for line in rows) >= max(3, len(rows) / 2):
        return "table"
    return "body"


def passage_context(connection, passage_id, migration=None):
    requested_id = passage_id
    passage = connection.execute("SELECT * FROM passages WHERE id = ?", (passage_id,)).fetchone()
    if passage is None and migration and migration.is_file():
        aliases = json.loads(decode_text(migration.read_bytes()))["aliases"]
        if passage_id in aliases:
            passage_id = aliases[passage_id]
            passage = connection.execute("SELECT * FROM passages WHERE id = ?", (passage_id,)).fetchone()
    if passage is None:
        raise ValueError("找不到这个片段 ID，章节更新后请重新搜索")
    neighbors = connection.execute(
        """SELECT * FROM passages WHERE source_id = ? AND path = ?
        AND position BETWEEN ? AND ? ORDER BY position""",
        (passage["source_id"], passage["path"], passage["position"] - 1, passage["position"] + 1),
    )
    result = {"selected_id": passage_id, "context": [result_row(row) for row in neighbors]}
    if requested_id != passage_id:
        result["requested_id"] = requested_id
    return result


def search(connection, query, *, book=None, edition=None, pdf_page=None, book_page=None,
           source_id=None, intent="concept", limit=5, chapter_number=None, interview_track=None):
    query = query.strip()
    if query.casefold() == "did":
        query = "倍差估计量"
    normalized_query = normalize(query)
    groups = [(aliases, related) for aliases, related in CONCEPTS
              if any(contains(normalized_query, alias) for alias in aliases)]
    term_lookup = any(normalized_query == normalize(alias) for aliases, _ in groups for alias in aliases)
    own_price_query = ("需求曲线" in normalized_query and
                       any(term in normalized_query for term in ("涨价", "降价", "商品自身价格")) and
                       not any(term in normalized_query for term in ("总需求", "债券", "利率")))
    query_tokens = set(tokens(QUESTION_FILLER.sub(" ", query)))
    concept_tokens = [tokens(term) for aliases, related in groups for term in (*aliases, *related)]
    search_tokens = sorted(query_tokens | {word for term in concept_tokens for word in term})
    filters, values = [], []
    if book:
        filters.append("(p.book_id = ? OR instr(p.book, ?) > 0 OR instr(p.author, ?) > 0)")
        values.extend((book, book, book))
    if chapter_number is not None:
        filters.append("p.chapter LIKE ?")
        values.append(f"第{chapter_number}章%")
    for column, value in (("edition", edition), ("source_id", source_id),
                          ("pdf_start", pdf_page), ("book_start", book_page)):
        if value is not None:
            filters.append(f"p.{column} = ?")
            values.append(value)
    where = (" AND ".join(filters) or "1")

    hits = []
    focus_terms = TRACK_TERMS.get(interview_track, ())
    if search_tokens:
        phrases = {" ".join(words) for words in concept_tokens if len(words) >= 2}
        expression = " OR ".join(f'"{term}"' for term in [*search_tokens, *sorted(phrases)])
        candidates = connection.execute(
            f"""SELECT p.*, bm25(passage_search, 2.5, 1) AS rank
            FROM passage_search JOIN passages p ON p.rowid = passage_search.rowid
            WHERE passage_search MATCH ? AND {where} ORDER BY rank LIMIT 180""",
            [expression, *values],
        )
        for row in candidates:
            heading = normalize(" ".join((row["chapter"], row["section"])))
            body = normalize(row["body"])
            first_line = normalize(row["body"].partition("\n")[0])
            lexical = len(query_tokens & set(tokens(body)))
            direct = sum(any(contains(body, alias) for alias in aliases)
                         for aliases, _ in groups)
            related_terms = [{term for term in terms if contains(body, term)} for _, terms in groups]
            related = sum(bool(terms) for terms in related_terms)
            if not (direct or related >= 2 or any(len(terms) >= 2 for terms in related_terms) or
                    (query_tokens and lexical / len(query_tokens) >= 0.6)):
                continue
            heading_match = sum(any(contains(heading, alias) for alias in aliases) for aliases, _ in groups)
            lead_match = sum(any(contains(first_line, alias) for alias in aliases) for aliases, _ in groups)
            specific = sum(sum(len(term) >= 4 for term in terms) for terms in related_terms)
            score = 3 * direct + 2 * related + 2 * heading_match + lexical / max(len(query_tokens), 1)
            score += 0.65 * specific + 2 * lead_match
            if heading_match and direct and row["position"] <= 6:
                score += 4 if term_lookup else 1.5
            if contains(body, normalized_query):
                score += 1.5
            if own_price_query and any(term in body for term in ("价格提供曲线", "商品自身价格", "最优选择点", "需求函数")):
                score += 5
            content = passage_type(row["section"], row["body"])
            if content in {"exercise", "answer"}:
                score -= 6
            elif content == "table" or first_line.startswith("网络版教材附录"):
                score -= 3
            elif focus_terms:
                # 只给相关正文小幅加分，方向词不参与全文召回。
                if "学习目标" in body[:40] or "问题与应用" in body[:40]:
                    score -= 3
                else:
                    score += 0.5 * min(2, sum(term in body for term in focus_terms))
            hits.append((score, -row["rank"], row))
        hits.sort(key=lambda hit: hit[:2], reverse=True)
    elif filters and not query:
        hits = [(0, 0, row) for row in connection.execute(
            f"SELECT p.* FROM passages p WHERE {where} ORDER BY p.path, p.position LIMIT ?", [*values, limit]
        )]

    results = []
    chapter_counts = Counter()
    seen = set()
    for _, _, row in hits:
        key = (row["source_id"], row["path"])
        if search_tokens and chapter_counts[key] >= max(2, (limit + 1) // 2):
            continue
        text_key = (row["book_id"], row["edition"], row["pdf_start"], normalize(row["body"]))
        if text_key in seen:
            continue
        seen.add(text_key)
        results.append(result_row(row))
        chapter_counts[key] += 1
        if len(results) >= limit:
            break

    if intent == "event":
        status = "event_evidence_required"
        note = "教材命中只支持理论解释。核验本次事件需要另查原始公告、报道或对应数据。"
    elif results:
        status = "passages_found"
        note = "来源为教材文本。引用公式、表格或关键表述前，请核对对应 PDF 原页。"
    else:
        status = "insufficient_textbook_evidence"
        note = "在当前教材与筛选范围内，没有找到足够相关的片段。"
    return {"status": status, "note": note, "query": query, "results": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("index", help="导入一份 ZIP 或 Markdown 目录")
    importer.add_argument("source", type=Path)
    importer.add_argument("--source-id", help="同一套来源的后续快照请沿用同一 ID")
    importer.add_argument("--catalog", type=Path, help="提供整本 PDF 或 EPUB 转录的 JSON 书目")
    finder = commands.add_parser("search", help="搜索并返回可引用的教材片段 JSON")
    finder.add_argument("query", nargs="?", default="")
    for option in ("book", "edition", "source-id"):
        finder.add_argument(f"--{option}")
    finder.add_argument("--pdf-page", type=int)
    finder.add_argument("--book-page", type=int)
    finder.add_argument("--intent", choices=("concept", "event"), default="concept")
    finder.add_argument("--limit", type=int, default=5)
    context = commands.add_parser("show", help="按片段 ID 打开命中段落和前后文")
    context.add_argument("passage_id")
    options = parser.parse_args(argv)

    try:
        if options.command != "index" and not options.db.is_file():
            raise ValueError("教材索引尚未建立，请先运行 index")
        with closing(sqlite3.connect(options.db)) as connection:
            connection.row_factory = sqlite3.Row
            if options.command == "index":
                result = index_source(connection, options.source, options.source_id, options.catalog,
                                      locator_root=options.db.resolve().parent)
            elif options.command == "show":
                result = passage_context(connection, options.passage_id, options.db.resolve().parent / MIGRATION_FILE)
            else:
                if not 1 <= options.limit <= 50:
                    raise ValueError("--limit 必须在 1–50 之间")
                result = search(connection, options.query, book=options.book, edition=options.edition,
                                pdf_page=options.pdf_page, book_page=options.book_page,
                                source_id=options.source_id, intent=options.intent, limit=options.limit)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (KeyError, TypeError, ValueError, OSError, sqlite3.Error, zipfile.BadZipFile) as error:
        print(f"教材库操作失败：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
