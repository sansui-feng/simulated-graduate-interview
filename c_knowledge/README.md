# 经金面试陪练｜C 岗资料与检索

| 目录 | 内容 |
| --- | --- |
| [01-教材知识库](01-教材知识库/README.md) | 16 本教材的 Markdown 转录、书目、建库和检索脚本。 |
| [02-指标与数据](<02-指标与数据/README.md>) | 财经指标、数据来源、口径说明及数据和图表样本。 |
| [03-新闻知识库](<03-新闻知识库/README.md>) | 新闻材料归档入口，以及新闻采集、分类和更新检查 Skill。 |
| [04-答疑视频获取](<04-答疑视频获取/README.md>) | B 站和抖音视频提取、题后答疑视频与公众号材料样例。 |

陪练以新闻出题、建答案库。教材用于查清概念和模型，视频与公众号材料按本题涉及的知识点匹配到「答疑与延伸」。SQLite 索引在本机生成。采集原文和音视频保存在本机。

## 检索入口

在项目根目录运行：

```sh
python -X utf8 -B -m c_knowledge.retrieve "全日 DR007" --source data --period 2026-12-16 --limit 1
```

也可直接导入 `from c_knowledge.retrieve import retrieve`。首次使用教材检索时，先运行 `python -X utf8 -B c_knowledge/01-教材知识库/scripts/build_textbook_index.py`。公告和数据查询直接读随项目交付的 CSV。

- [返回协议 v1.0](../contracts/retrieval-return.md)
- [三条命中与一条未命中的真实响应](examples/retrieval-smoke.json)
