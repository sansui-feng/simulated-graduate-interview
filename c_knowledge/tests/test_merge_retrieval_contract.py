"""Cross-branch C protocol: real synthetic FTS index, no private textbooks."""
from contextlib import closing
from importlib import import_module
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from c_knowledge import retrieve as retrieval

search = import_module("c_knowledge.01-教材知识库.scripts.textbook_search")


class ChapterAndTrackCompatibility(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        # Deliberately use a non-default data directory name to exercise the
        # canonical path contract without exposing an absolute user path.
        self.root = Path(temp.name).resolve() / "authorized-test-root"
        self.textbooks = self.root / "01-教材知识库"
        self.textbooks.mkdir(parents=True)
        self.index = self.textbooks / "test.sqlite3"
        self.body = SQL = [
            ("academic", "a.md", "pdf-0011", "第11章 示例", 11,
             '<a id="pdf-0011"></a>\n',
             "久期。假设、推导。这个例子是为了核验检索参数。"),
            ("professional", "b.md", "pdf-0012", "第11章 示例", 12,
             "<!-- PDF page 12 -->\n",
             "久期。案例、实务。这个例子是为了核验检索参数。"),
            ("other_chapter", "c.md", "epub-0020", "第12章 示例", 20,
             "<a id='epub-0020'></a>\n",
             "久期。案例、实务。这个例子是为了核验检索参数。"),
        ]
        with closing(sqlite3.connect(self.index)) as con:
            search.prepare_index(con)
            for ident, filename, anchor, chapter, page, marker, text in SQL:
                (self.textbooks / filename).write_text(marker + text, encoding="utf-8")
                cursor = con.execute(
                    """INSERT INTO passages
                        (id,source_id,path,locator,book_id,book,author,edition,chapter,
                         section,position,book_start,book_end,pdf_start,pdf_end,text_source,body)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (ident, "fixture", filename, filename+"#"+anchor, "fixture-book",
                     "合成教材", "合成作者", "演示版", chapter, "久期", 1,
                     page, page, page, page, "合成文本", text),
                )
                con.execute("INSERT INTO passage_search(rowid,heading,body) VALUES (?,?,?)",
                            (cursor.lastrowid, " ".join(search.tokens("久期")),
                             " ".join(search.tokens(text))))
            con.commit()
        for key, value in (("ROOT", self.root), ("TEXTBOOKS", self.textbooks)):
            p = patch.object(retrieval, key, value)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(retrieval._transcript_anchors.cache_clear)

    def request(self, **kwargs):
        return retrieval.retrieve("久期", source="textbook", book="合成教材",
                                  textbook_db=self.index, limit=kwargs.pop("limit", 3), **kwargs)

    def test_main_legacy_chapter_and_fragment_contract(self):
        result = self.request(chapter_number=11)
        self.assertEqual(result["version"], "1.0")
        self.assertEqual(result["status"], "found")
        self.assertNotIn("interview_track", result)
        self.assertEqual({h["id"] for h in result["hits"]}, {"academic", "professional"})
        expected = {"academic": "pdf-0011", "professional": "pdf-0012"}
        for hit in result["hits"]:
            source = hit["source"]
            self.assertEqual(source["fragment"], expected[hit["id"]])
            self.assertTrue(source["chapter"].startswith("第11章"))
            self.assertFalse(source["pdf_verified"])
            self.assertTrue((self.root / Path(source["path"]).relative_to("c_knowledge")).is_file())
            self.assertNotIn(str(self.root), source["path"])
        other = self.request(chapter_number=12)
        self.assertEqual([h["source"]["fragment"] for h in other["hits"]], ["epub-0020"])
        # The earlier positional textbook_hits API remains callable.
        self.assertEqual(len(retrieval.textbook_hits("久期", "合成教材", 3, self.index, 11)), 2)

    def test_track_ranking_with_same_main_chapter(self):
        for track in ("academic", "professional"):
            with self.subTest(track=track):
                response = self.request(chapter_number=11, interview_track=track, limit=1)
                self.assertEqual(response["interview_track"], track)
                self.assertEqual(response["status"], "found")
                self.assertEqual(response["hits"][0]["id"], track)
        with closing(sqlite3.connect(self.index)) as con:
            con.row_factory = sqlite3.Row
            old = search.search(con, "久期", book="合成教材", chapter_number=11)
            self.assertEqual({hit["id"] for hit in old["results"]}, {"academic", "professional"})

    def test_invalid_chapter_stays_invalid_with_or_without_track(self):
        for value in (-1, 0, 201, True, "11"):
            for track in (None, "academic", "professional"):
                r = self.request(chapter_number=value, interview_track=track)
                self.assertEqual(r["error"]["code"], "invalid_request")
        for kwargs in ({"source": "auto", "book": "合成教材"}, {"source": "textbook"}):
            r = retrieval.retrieve("久期", chapter_number=11, textbook_db=self.index, **kwargs)
            self.assertEqual(r["error"]["code"], "invalid_request")

    def test_nonexistent_anchor_is_rejected(self):
        with closing(sqlite3.connect(self.index)) as con:
            con.execute("UPDATE passages SET locator='a.md#pdf-9999' WHERE id='academic'")
            con.commit()
        r = self.request(chapter_number=11)
        self.assertEqual(r["status"], "error")
        self.assertEqual(r["error"]["code"], "retrieval_unavailable")
        self.assertEqual(r["hits"], [])

    def test_index_path_escape_is_rejected(self):
        (self.root / "not-in-textbooks.md").write_text("合成内容", encoding="utf-8")
        with closing(sqlite3.connect(self.index)) as con:
            con.execute("UPDATE passages SET locator='../not-in-textbooks.md' WHERE id='academic'")
            con.commit()
        r = self.request(chapter_number=11)
        self.assertEqual(r["error"]["code"], "retrieval_unavailable")
        self.assertFalse(r["hits"])

    def test_direction_checked_news_and_missing_textbook_are_kept_separate(self):
        verified = {"id": "verified", "source": {"review_status": "source_checked"}}
        pending = {"id": "pending", "source": {"review_status": "pending_review"}}
        def fixture(query, **kwargs):
            if kwargs["source"] == "news":
                return dict(hits=[verified, pending], error=None, gap=None,
                            evidence_gaps=[{"event": "演示", "items": ["缺后续数据"]}])
            return dict(hits=[], error={"message": "没有索引"}, gap=None)
        with patch.object(retrieval, "retrieve", side_effect=fixture):
            r = retrieval.topic_evidence("中小微企业贷款贴息", "professional", 3, self.index)
        self.assertEqual(r["status"], "found")
        self.assertEqual(r["hits"], [verified])
        self.assertEqual(r["pending_review_count"], 1)
        self.assertEqual(r["textbook_gap"], "没有索引")
        self.assertEqual(r["evidence_gaps"][0]["items"], ["缺后续数据"])
