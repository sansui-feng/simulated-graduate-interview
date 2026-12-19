# 01 教材知识库

本目录收录最终版工作台中的 16 本教材 Markdown 转录。

| 教材 | 目录与书目 |
| --- | --- |
| 原有 3 本 | [宏观经济学、微观经济学、计量经济学](教材转录/原有三本教材/) |
| 金融核心 5 本 | [教材转录](教材转录/五本金融核心教材/) · [书目](金融核心教材书目.json) |
| 个人教材 8 本 | [教材转录](教材转录/个人教材/) · [版次、转录方式和页数](个人教材书目.json) |

## 建立索引

在本目录运行以下命令。需要 Python 3.10+ 和带 FTS5 的 SQLite。SQLite 索引由脚本在本机生成。

```sh
python -X utf8 -B scripts/build_textbook_index.py
```

## 检索与回查

```sh
python -X utf8 -B scripts/textbook_search.py search "IS-LM 财政扩张" --book "宏观经济学" --limit 2
python -X utf8 -B scripts/textbook_search.py search "久期" --book "固定收益证券" --limit 2
python -X utf8 -B scripts/textbook_search.py show "检索返回的片段 ID"
```

检索返回书名、版次、原文件位置和可用页码。个人教材的 PDF 页对应 Markdown 中的 `<!-- PDF page N -->` 标记。个人教材包含中译本 OCR 转录与非官方机器翻译，引用公式、表格或数字前请对照原书。
