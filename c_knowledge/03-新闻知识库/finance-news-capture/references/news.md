# 新闻与政策采集

## 采集和复核

脚本需要 Python 和 requests、beautifulsoup4、trafilatura。公开页面需要浏览器渲染时再用 playwright 和已安装的 Edge、Chrome 或 Playwright Chromium。以下命令中的 `$skillDir` 是当前技能目录的绝对路径。工作目录使用实际交付项目目录。

~~~powershell
python "$skillDir/scripts/import_news.py" --db "news_archive.sqlite3" add "https://example.com/article" --event "事件名"
python "$skillDir/scripts/import_news.py" --db "news_archive.sqlite3" refresh --source mof --source eastmoney --limit 2
python "$skillDir/scripts/import_news.py" --db "news_archive.sqlite3" refresh --source wallstreetcn --source 36kr --limit 2
python "$skillDir/scripts/import_news.py" --db "news_archive.sqlite3" show 1
python "$skillDir/scripts/import_news.py" --db "news_archive.sqlite3" evidence "1:12"
python "$skillDir/scripts/import_news.py" --db "news_archive.sqlite3" event "事件名"
python "$skillDir/scripts/import_news.py" --db "news_archive.sqlite3" failures
~~~

- `refresh` 默认读取财政部普惠金融栏目和东方财富国内经济栏目。用 `--source wallstreetcn` 读取华尔街见闻 RSS，用 `--source 36kr` 读取 36 氪财经栏目。两个新增来源遇到不可读的文章时保存失败并继续检查后续链接，`--limit` 控制每个来源纳入的文章数。每条输出带 `source`。
- 按公众号或研究团队找文章时，走 [答疑视频目录中的公开网页版来源说明](../../../04-答疑视频获取/finance-source-capture/references/public-web-sources.md)。确认网页有正文后，把实际刊载页链接传给 `add`。
- 多篇链接可以一次传给 `add`。固定来源可运行一次刷新。需要与脚本同寿命的轮询时使用 `refresh --every-minutes N`。请求出错后查 `failures`，验证公开状态并针对未成功的资料再试。
- 线上入口 `add` 和 `refresh` 校验输入及跳转目的地。微信地址返回 `wechat_url`，登录页面返回 `login_required`，仅含图片或附带文字的页面返回 `body_incomplete`。这些结果进失败记录。已有档案可继续通过 `show` 和 `evidence` 读取。

## 存档和事件交接

- 保存最终原文链接、标题、刊载方、原始来源、网页发布时间、采集时间、附件、正文及其段落编号。法定施行日期、文件落款、政策覆盖期单独记录，用原文复核自动提取的值。链接日期与网页发布时间各有各的含义。
- 新浪财经、36 氪、清华五道口研究中心及华尔街见闻优先使用正文页的刊载时间。`field_sources` 记录日期、稿源等字段的取值依据。公开页未提供明确发布日期时留空。
- 原始正文存入 SQLite。需要交接时，可导出逐篇 Markdown 快照。引用使用 `版本 ID:段落序号`，保留来源和历史版本。同一链接重复抓取会识别是否发生正文或元数据变化。不同来源的同一正文共享存储，每个刊载来源仍可追溯。
- `--event` 用来明确归并。判断某来源属于哪个事件、是否包含政策变化，要核对条款和报道，即使有相似标题也要区分。执行报道可关联它所依据的政策证据。事件回放按公开发布时间推进，施行时间作为独立字段。
- 国家发展改革委通知优先使用原站的全文页面（`_ext.html`），以便保存正文段落和正式文号。
- 交付新闻卡时写清这条材料提供了什么、影响何种范围、能引用哪个段落。需要机器接入时，再提供事件 ID、资料 ID、版本 ID、证据编号、发布及施行时间、获取状态和来源链接。正文解析、同文去重由脚本处理，事件级判断需要证据。
