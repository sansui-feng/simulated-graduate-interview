# 03 新闻知识库

新闻是面试题目和答案证据的主要来源。当前材料索引覆盖 50 个事件和 560 份材料，具体引用以可定位的正文快照和复核状态为准。

| 内容 | 入口 |
| --- | --- |
| 新闻采集 Skill | [finance-news-capture](finance-news-capture/SKILL.md) |
| 新闻采集和分类脚本 | [import_news.py](finance-news-capture/scripts/import_news.py)；来源分类规则随技能提供。 |
| 原始/加工内容判断 | [来源分类与标签](finance-news-capture/references/classification.md) |
| 来源更新检查 | [来源白名单与更新采集](finance-news-capture/references/watch-sources.md) 和 [更新脚本](finance-news-capture/scripts/watch_sources.py) 可发现新闻及推荐视频更新。 |
| 安装依赖 | [requirements.txt](finance-news-capture/requirements.txt) |
| 近 3 年新闻材料（50 个事件） | [原始新闻](原始新闻/README.md)；年度盘点逐条对照见 [对照表](原始新闻/年度盘点对照表.md) |
| 查原文段落和证据缺口 | [项目根目录运行方式](../README.md#新闻证据检索) |

新闻归档数据库（news.sqlite3）和媒体文件由使用者在本机生成，不随源码提交；材料清单和逐篇正文快照自 2026-12 起随源码提交。
