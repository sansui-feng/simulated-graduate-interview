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

也可直接导入 `from c_knowledge.retrieve import retrieve`。首次使用随仓教材检索时，双击启动器后可选择「现在在本机建索引」，或在仓库根目录运行 `python -X utf8 -B start.py --build-index`（无需 Node.js、API Key 或网络）；完成后再打开陪练，已打开的服务需重启。索引仅供本机使用，不提交 Git。配置外部知识库时，启动器只读取已建好的索引，不在该目录执行脚本或写文件。公告和数据查询直接读随项目交付的 CSV。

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

## 专硕与学硕的题后证据

服务端在启动时选择**只读数据根目录**，默认为当前仓库的 `c_knowledge/`。已有授权的桌面知识库可以复用：在当前 PowerShell 会话设置 `$env:JINGWEI_KB_DIR = 'D:\资料\c_knowledge'`，再启动程序。请替换为本机真实目录（内含“01-教材知识库”等数据子目录，而非 runtime 下的代码目录）。兼容旧变量 `JJ_V11_KB`。变更后重启。不要把本机专有资料、索引或绝对路径提交到 Git。

在仓库根目录复跑：

```powershell
python -X utf8 -B -m d_backend.track_evidence Q098 professional
python -X utf8 -B -m d_backend.track_evidence Q098 academic
python -X utf8 -B -m c_knowledge.retrieve 中小微企业贷款贴息 --interview-track academic --limit 2
python -X utf8 -B -m unittest discover -s c_knowledge/tests -p test_track_retrieval.py
```

Q098 的两个方向均核对政策资格口径；专硕讨论增量现金流和净现值，学硕讨论资本边际收益与使用成本。两者不能把政策发文当成投资效果。只有本机存在与已核验段落指纹相符的资料才返回对应证据卡；如果文件缺失或内容改变，保留“来源缺口”。一般检索仍可能返回仅供回查的待复核结果，不等同于已核证明。17 条核验元数据只保存出处、短锚词、摘要与适用边界，不代发原文。

## 原白名单财经视频精确题目绑定

finance_case_video_catalog.json 记录45条已核公开作品元数据，finance_case_question_bindings.json 仅绑定明确相关的题号、科目、叶节点和题干指纹。finance_case_supplement.recommend_finance_case(question) 是本功能唯一候选入口；is_whitelisted_material 校验原白名单作者身份、来源ID、标题、原站URL和目录允许的定位。finance_case_catalog.md 是可审阅目录。无命中、错误或缺库返回空材料，不将视频作为证据或评分依据。
