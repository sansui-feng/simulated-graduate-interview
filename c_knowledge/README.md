# 经金面试陪练｜C 岗资料与检索

| 目录 | 内容 |
| --- | --- |
| [01-教材知识库](01-教材知识库/README.md) | 16 本教材的 Markdown 转录、书目、建库和检索脚本。 |
| [02-指标与数据](<02-指标与数据/README.md>) | 财经指标、数据来源、口径说明及数据和图表样本。 |
| [03-新闻知识库](<03-新闻知识库/README.md>) | 新闻材料归档入口，以及新闻采集、分类和更新检查 Skill。 |
| [04-答疑视频获取](<04-答疑视频获取/README.md>) | B 站和抖音视频提取、题后答疑视频与公众号材料样例。 |

陪练以新闻出题、建答案库。教材用于查清概念和模型，视频与公众号材料按本题涉及的知识点匹配到「答疑与延伸」。SQLite 索引在本机生成，新闻正文快照随新闻库交付。

## 检索入口

在项目根目录运行：

```sh
python -X utf8 -B -m c_knowledge.retrieve "全日 DR007" --source data --period 2026-12-16 --limit 1
```

也可直接导入 `from c_knowledge.retrieve import retrieve`。首次使用教材检索时，先运行 `python -X utf8 -B c_knowledge/01-教材知识库/scripts/build_textbook_index.py`。公告和数据查询直接读随项目交付的 CSV。

- [返回协议 v1.0](../contracts/retrieval-return.md)
- [三条命中与一条未命中的真实响应](examples/retrieval-smoke.json)

## 新闻证据检索

在用法相同的检索入口中指定 `--source news`。可以只传事件名，也可以传正文关键词，用空格分隔多个词，并用 `--event` 限定归档事件。

```sh
python -X utf8 -B -m c_knowledge.retrieve "累计贴息上限" --source news --event "个人消费贷款贴息" --limit 2
```

新闻命中带正文段落、原文链接、日期、快照路径和复核状态。`pending_review` 的段落需要回查原页。`source_checked` 标记已与原网页比对的演示段落。`evidence_gaps` 提供事件材料清单记录的证据缺口，查询本身未命中时另看 `gap`。新闻可按发布日期 `--period` 或原文链接 `--news-url` 缩小范围。Python 调用使用同名参数 `source="news"`、`event` 和 `news_url`。

## 题后答疑接入

题目显示后，将核心考点作为第一个 `--topic` 交给 [答疑推荐入口](04-答疑视频获取/finance-source-capture/references/recommendation.md)。事件题同时传 `--event`。每次返回至多一条材料，可在题目下展示标题、平台、作者、定位和链接。`no_match` 或 `search_incomplete` 时隐藏推荐卡，题目和作答仍可使用。

独立工作台的页面、接口和测试接入见 [工作台补丁与应用说明](integrations/workbench/README.md)。
