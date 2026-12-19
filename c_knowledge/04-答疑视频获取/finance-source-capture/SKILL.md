---
name: finance-source-capture
description: 采集和整理可用于题后答疑与延伸的 B 站、抖音财经视频及公众号公开文章，保留可回查的时间戳、段落和来源。新闻采集请使用 03-新闻知识库中的 Skill。
---

# 答疑视频与公众号材料获取

把来源处理成研习工作台可读取的材料。证据应能回到原始网页、存档段落或准确的视频时间，采集状态随交付物保存。

## 选择入口

- 已有面试题或明确考点，需要推荐一条可打开的答疑材料时，按 [推荐流程](references/recommendation.md) 运行 `scripts/recommend_material.py`。先匹配已收录的白名单材料，再按关键词搜索 B 站和抖音。站内搜索受限时，可用可用的网页搜索工具在这两个平台范围内找候选，再传给 `--candidate` 核对。
- 首次安装、换电脑或处理结构化报错时，读 [安装与运行](references/setup.md)。
- B 站、抖音或本地音视频，读 [视频采集与图解](references/video.md)。按平台使用 [B 站导入脚本](scripts/import_bilibili.py) 或 [抖音导入脚本](scripts/import_douyin.py)。
- 公众号答疑材料或微信文章线索，读 [公开网页版来源](references/public-web-sources.md)，按账号和标题查找官网文章或标明稿源的公开刊载页；正文采集入口见 [03-新闻知识库的新闻采集 Skill](../../03-新闻知识库/finance-news-capture/SKILL.md)。
- 查看推荐财经博主并检查视频来源更新或给搜索结果排序时，读 [03-新闻知识库的来源白名单与更新采集](../../03-新闻知识库/finance-news-capture/references/watch-sources.md)，用其中的共享更新脚本采集新增条目。
- 视频来源分类和标签，读 [03-新闻知识库中的来源分类与标签](../../03-新闻知识库/finance-news-capture/references/classification.md)。
- 视频答疑材料与新闻事件关联、导出证据字段供后端读取时，读 [工作台交接](references/handoff.md)，使用 [导出脚本](scripts/export_events.py)。

## 工作方式

1. 视频按对应平台说明运行。按用户要求保存到指定目录，缺省时用工作区内的任务目录。
2. 公众号答疑材料限于公开可读的文章页。微信链接留作出处或检索线索，找不到公开网页版时记录缺口。
3. 内容入档后核对作者、刊载方和发布日期，再保存标签、摘要和引用。注明实际取得的内容范围。
4. 验证交付物能打开、证据编号或时间戳指向实际内容，并汇报成功和异常。网页研读材料默认交付 Markdown、结构化数据和相对路径素材。

脚本负责视频采集、分类、时长校验和统一导出。公众号正文采集由 [03-新闻知识库](../../03-新闻知识库/finance-news-capture/SKILL.md) 提供。转写需要调用 Whisper，片尾和引用要复核。Agent 根据转写和原视频分章、挑帧与生成 SVG，再用 ffmpeg 执行抽帧。使用者可按 [视频采集与图解](references/video.md) 单独运行这些步骤。
