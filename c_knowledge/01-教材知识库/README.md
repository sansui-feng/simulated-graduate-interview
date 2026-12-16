# 01 教材知识库

| 资料 | 使用入口 |
| --- | --- |
| 教材书目 | 曼昆《宏观经济学》、范里安《微观经济学：现代观点》、伍德里奇《计量经济学导论：现代观点》，以及[五本金融核心教材书目](金融核心教材书目.json)。 |
| 检索脚本 | [textbook_search.py](scripts/textbook_search.py)，使用 Python 3.10+ 和带 FTS5 的 SQLite。 |
| 来源对照 | [首批面试知识点与教材出处](首批面试知识点与教材出处.md)，含四条命中定位和一个需要事件证据的用例。 |

## 使用本地索引

进入本目录运行。默认索引是当前教材目录下的 `.textbook-index.sqlite3`。有现成索引时也可以用 `--db` 指向本机文件。教材资料和索引由 Git 忽略。

```sh
python -X utf8 scripts/textbook_search.py search "IS-LM 财政扩张" --book "宏观经济学" --limit 2
python -X utf8 scripts/textbook_search.py show 31a9d1836d36834f04b596a7cb6fc50c5e886e10dff856e87aaab7d53f15d242
```

如果需要从自己的资料建库，把有权使用的 Markdown 转录放在 `教材转录/`，再运行以下命令。重建后用当次检索返回的片段 ID 回查。

```sh
python -X utf8 scripts/textbook_search.py index 教材转录
```

检索返回书籍、章页和片段定位。扫描版转录可能存在识别错误，引用公式、表格或数字前请对照对应原页。
