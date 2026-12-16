# 工作台交接

以交付项目的 `互联网素材/事件清单.json` 为输入。先在 SQLite 中将文章关联到清单中的事件标题，视频可在对应事件条目填写 `videos`，其值是相对清单目录的 `metadata.json` 路径。原有精选视频片段通过 `replay` 读取已核对的剪辑定位。

在本 Skill 目录执行。以下事件清单由调用方在本机提供。

```sh
python -X utf8 -B scripts/export_events.py '互联网素材/事件清单.json' --output '互联网素材/工作台交接.json'
```

| 字段 | 读取方式 |
| --- | --- |
| `schema_version`、`asset_base` | 按 `schema_version` 解析。将导出文件所在目录与 `asset_base` 拼接，作为定位素材的基准目录。 |
| `event_id`、`material_id`、`material_type` | 事件 ID 来自清单。资料编号含事件 ID。类型包括文章、公众号、整段视频及视频摘录。 |
| `source_url`、`publisher`、`author`、`origin`、`origin_url` | `source_url` 指向实际采集的刊载页。观察到稿源时填写 `origin`，有明确的原文链接时填写 `origin_url`。 |
| `published_at`、`captured_at`、`effective_on` | 已知中国来源的精确时刻带 `+08:00` 或平台原有偏移。只取得日期时保留日期。采集时间来自实际记录，旧媒体缺失时为 `null`。政策有明确施行日起点时另存 `effective_on`。 |
| `acquisition`、`classification`、`field_sources` | 保存获取方式与状态、分类及依据。`field_sources` 可标出网页署名、稿源和发布日期的取值依据。历史材料可能带 `provided_text` 或 `provided_html`。 |
| 文字 `location` | `archive` 指向 SQLite，`evidence_prefix` 加段落号得到完整编号。段落从 1 开始，可查看 `paragraph_count`。工作台引用至少保存对应档案或事件 ID。 |
| 视频 `location` | 自带 `platform`、`work_id`、分 P、原片起止秒数和音视频、字幕的相对路径。`clip_relative` 字幕以剪辑起点为零，换算原片位置时加 `start_seconds`。 |
| `duration_validation`、`missing_fields` | 保存标称时长、实测时长及百分比差值。`missing_fields` 标出空字段。抖音无分 P 时该字段为 `null`。 |

从同一 `event_id` 即可同时读取贴息公告、公众号段落和央视银行执行片段。片段的来源归类和研习角色来自事件复核，原抖音采集器可能输出 `unknown`。D 按接口层需求保存档案定位与材料编号。

更正文字归并时，在测试库先运行 `event` 查看文章 ID，再执行 `move-event <文章ID> <原事件名> <正确事件名>`。随后重跑导出。命令只修改归并关系，原版本 ID 与段落号仍可读取。视频关联通过变更事件清单中的 `videos` 或经过复核的 `replay` 更新，保留原素材目录与来源链接。
