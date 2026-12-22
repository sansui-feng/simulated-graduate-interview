# 按考点获取答疑材料

在 `finance-source-capture` 目录中运行。第一个 `--topic` 是核心考点，其余用于排序。给事件题加上 `--event`，纯概念题可省略。

```powershell
python -X utf8 -B scripts/recommend_material.py --topic 融资成本 --topic 新增消费 --event 个人消费贷款贴息 --local-only
python -X utf8 -B scripts/recommend_material.py --topic 银行执行 --event 个人消费贷款贴息 --local-only
python -X utf8 -B scripts/recommend_material.py --topic 数据资产入表 --local-only
python -X utf8 -B scripts/recommend_material.py --topic 边际消费倾向
```

## 白名单与材料入库

- 视频账号沿用 [B 站和抖音白名单](../../../03-新闻知识库/finance-news-capture/references/source-whitelist.json)。公众号名单见 [wechat-whitelist.json](wechat-whitelist.json)，找文章和核对稿源时使用 [公开网页版来源](public-web-sources.md)。
- [material-catalog.json](material-catalog.json) 保存已收录的链接和考点。每条填写白名单的 `source_id`、平台、标题、考点、推荐理由、定位和具体链接。公众号文章补上实际刊载方和稿源依据。账号在白名单内之后，还要把核对过的作品或文章加入材料目录，才可以参加本地匹配。
- 材料绑定某一事件时，填写 `events`，列出常用事件名称。匹配时要求事件也命中。能独立解释概念的材料可以省略这个字段。
- 核心考点必须命中材料标签。同样相关时，优先选择与本题事件直接相关的材料，再按命中的其他考点排序。

## 关键词搜索

本地匹配为空时，脚本并行查找 B 站和抖音作品。默认使用 yt-dlp 的 B 站搜索与匿名浏览器里的抖音搜索，依赖见 [安装与运行](setup.md)。站内搜索可能限流或要求验证，此时可设置 `BRAVE_SEARCH_API_KEY`，用 [Brave Web Search](https://api-dashboard.search.brave.com/documentation/services/web-search) 按平台域名发现候选。自动搜索只发送考点和事件关键词。

发现的链接必须指向实际作品页。脚本每个平台最多核对三个候选，用可读的作品标题和简介确认核心考点，以及传入的事件关键词。返回实际作品的标题和作者；搜索阶段没有核实时间点时，`locator` 为 `null`。公开视频作者能通过账号 ID 确认为白名单来源时，在合格的搜索结果中优先。

站内搜索暂不可用时，可用其他网页搜索工具按考点找作品链接。用 `--candidate` 传入真实链接，脚本按同样的规则复核，多个链接可以重复传参。

```powershell
python -X utf8 -B scripts/recommend_material.py --topic 边际消费倾向 --candidate https://www.bilibili.com/video/BV18841187nf/
```

## 结果

| 状态 | 含义 |
| --- | --- |
| `recommended` | `material` 为一条推荐，`stage` 标记来自白名单还是视频搜索。 |
| `no_match` | 已检查的范围内没有合适材料。 |
| `search_incomplete` | 暂无合适材料，至少一个平台搜索或作品核对受限。按 `platforms` 排查。 |

脚本只返回链接和说明。需要抽帧或转写时，再使用 [视频采集流程](video.md)。
