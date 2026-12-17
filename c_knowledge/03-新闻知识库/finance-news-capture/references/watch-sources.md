# 来源白名单与更新采集

## 推荐来源

| 平台 | 推荐来源 | 适合跟踪的内容 | 来源 ID |
| --- | --- | --- | --- |
| 抖音 | [梦霞亲见](https://jingxuan.douyin.com/m/video/7684090866134947818) | 财经人物访谈与政策解读，适合追踪嘉宾的原话和观点 | `douyin-mengxia` |
| 抖音 | [央视网财经](https://jingxuan.douyin.com/m/video/7711249122350681363) | 政策与消费金融的短视频报道，适合跟踪热点和出处 | `douyin-cctv` |
| B 站 | [小Lin说](https://space.bilibili.com/520819684/video) | 篇幅较长的经济与商业解释，适合拆解因果、整理案例 | `bili-xiaolin` |
| B 站 | [硬核的半佛仙人](https://space.bilibili.com/37663924/video) | 互联网平台、消费和营销案例，适合分析商业模式与激励 | `bili-banfo` |
| B 站 | [中国宏观经济学会](https://space.bilibili.com/3546923791289133/video) | 宏观政策讨论和专家观点，适合搜集研究线索 | `bili-ces` |
| B 站 | [饭统戴老板](https://space.bilibili.com/253553776/video) | 产业与公司案例 | `bili-dailaoban` |
| B 站 | [巫师财经](https://space.bilibili.com/472747194/video) | 财经与商业案例 | `bili-wushi` |
| B 站 | [IC实验室](https://space.bilibili.com/486287787/video) | 行业与商业案例 | `bili-iclab` |
| 抖音 | [温义飞的急救财经](https://jingxuan.douyin.com/m/video/7505086508362222860) | 财经知识与经济现象 | `douyin-wenyifei` |
| 抖音 | [老胡的财商书房](https://jingxuan.douyin.com/m/video/7617102152120503579) | 财商与财报知识 | `douyin-laohu` |
| 抖音 | [刘润](https://jingxuan.douyin.com/m/video/7716373418236529954) | 商业观察与案例 | `douyin-liurun` |
| 抖音 | [香帅](https://jingxuan.douyin.com/m/video/7655607290845760818) | 经济与财富观察 | `douyin-xiangshuai` |
| 抖音 | [马红漫](https://jingxuan.douyin.com/m/video/7615017238252260643) | 宏观经济与产业观察 | `douyin-mahongman` |
| 新闻 | [第一财经](https://www.yicai.com/news/) | 国内政策、公司和产业的连续报道 | `news-yicai` |
| 新闻 | [华尔街见闻](https://wallstreetcn.com/) | 全球宏观、市场事件和交易时段的高频更新 | `news-wallstreetcn` |
| 新闻 | [新华网财经](https://www.news.cn/finance/) | 政策报道与上市公司动态，更新采集使用公开栏目 | `news-xinhua` |

修改 [白名单配置](source-whitelist.json) 可维护来源。白名单决定处理优先级。入档时仍按正文、署名和稿源分别判断材料属于原始新闻、加工内容或待核。专题检索遇到公告或政策原文时，保留发布机构的原文链接。

## 检查并采集

从本 Skill 目录运行。连续检查用同一个 `--output-dir`，这样脚本能沿用采集状态。首次运行会采集每个来源最近的条目。后续按视频作品 ID 或规范化文章网址识别已采集条目，并在下一次检查时重试近期失败的条目。默认每个来源处理两条，可用 `--limit` 调整，或重复写 `--source` 只查指定来源。近期作品或文章打开失败时，会在所读列表内继续检查后续候选。

```powershell
python -X utf8 scripts/watch_sources.py check --output-dir source_updates

python -X utf8 scripts/watch_sources.py check --source douyin-mengxia --source bili-xiaolin --source news-yicai --limit 1 --output-dir source_updates
```

- B 站从官方账号的作品列表发现更新。抖音从抖音精选公开作品页核对作者 ID，并读取该作者在精选页显示的近期作品，覆盖范围以该页公开列表为准。新闻从公开栏目或发布方提供的 RSS 发现文章，再从公开网页抓取正文。
- `watch.sqlite3` 记录采集状态，`news.sqlite3` 保存新闻正文及证据段落。视频目录保存元数据和通过 5% 时长校验的音频。公开播放器或列表访问受限时记录失败原因。
- 脚本每个来源输出一行 JSON。有新增入档时为 `updates_captured`，已见条目且检查成功时为 `no_updates`。列表读取失败时看 `discovery_failed`，列表可读但采集失败时看 `capture_failed`，有其他运行正在采时看 `capture_in_progress`。若搜索补充成功，仍可在 `discovery` 中查看该来源的列表失败原因。逐条结果在 `results`。
- 同一个新闻 URL 上的修订，使用 [新闻与政策采集说明](news.md) 中的版本刷新流程。

## 保留主题搜索

按事件、关键词或人名继续搜索。检查搜索结果的正文和署名后整理为 JSON 数组。新闻通过真实发布域名匹配。B 站使用作品页核对过的作者空间 URL 作为 `account_url`。抖音使用作品在抖音精选公开页提供的作者 ID 作为 `jingxuan_author_id`。缺少作者凭据时仍可保留该候选。标题里出现白名单作者姓名只当作线索。

```json
[
  {"url": "https://www.example.org/article", "title": "搜索发现的正文页"},
  {"url": "https://jingxuan.douyin.com/m/video/7684090866134947818", "jingxuan_author_id": "3597243297047415"}
]
```

```powershell
python -X utf8 scripts/watch_sources.py rank-search search-results.json

python -X utf8 scripts/watch_sources.py check --search-results search-results.json --output-dir source_updates
```

`rank-search` 将命中白名单的候选排在前面，去重后保留其他候选。用 `--search-results` 把已筛选的候选交给采集脚本。它先处理指定或默认的白名单来源，再处理其他搜索候选，每次共最多采集 `--limit` 条名单外内容。使用 `--source` 缩小范围时，仅处理这些白名单来源及名单外候选。传作品页或文章页，短链先展开。
