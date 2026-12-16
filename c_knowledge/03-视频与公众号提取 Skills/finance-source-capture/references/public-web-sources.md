# 公开网页版来源

按下表发现文章，最终采集地址选匿名浏览器能直接阅读的官网文章页或公开转载页。RSS 只提供发现入口。优先找可确认同标题、作者和稿源的网页版本。同一团队的另一篇文章可以补充观点，归入事件时注明是独立材料。

| 关注来源 | 公开入口与采集方式 |
| --- | --- |
| 中金点睛 | [中金研究洞察](https://www.cicc.com/insights) 用于找标题。优先选择有公开正文的官网页面或明确注明「中金点睛」的转载。官网条目跳微信时按标题查同稿。 [新浪样例](https://finance.sina.com.cn/stock/marketresearch/2026-11-23/doc-inizsqqn8364957.shtml) |
| 36 氪 | [36 氪财经栏目](https://www.36kr.com/information/ccs/) 找公开文章页。核对署名是 36 氪、36 氪研究院还是第三方作者。渠道可用时也可采集授权同稿。 [授权同稿样例](https://www.woshipm.com/it/1588432.html) |
| 郭磊宏观茶座 | 用标题或「广发宏观 + 郭磊」查公开同稿，按转载页明确显示的稿源确认。 [新浪样例](https://finance.sina.com.cn/stock/marketresearch/2026-11-23/doc-iniztfmy5476689.shtml) |
| 华泰睿思 | 选标明「华泰睿思」且有实际文字正文的公开转载。仅有导语或声明的图解页标为内容不全，另找可读文字稿。 [老虎社区样例](https://www.laohu8.com/news/2660417982) |
| 一瑜中的 | 用标题或「华创证券 + 张瑜」查公开同稿，对照转载页稿源和作者。 [新浪样例](https://finance.sina.com.cn/roll/2026-05-30/doc-inhzshar6986300.shtml) |
| 暗涌 | 在 36 氪官网找署名或正文明确标注「暗涌」或「暗涌 Waves」的稿件。普通的 36 氪文章按其自身署名记录。 [36 氪专访样例](https://www.36kr.com/p/2872793466982535) |
| 高金智库 | [高金智库研究报告目录](https://thinktank.saif.sjtu.edu.cn/thinktank/Accomplishments?domain=All) 用于找标题，正文优先用上海高级金融学院官网的公开发布页。若拿到的是报告介绍或摘要，注明范围。 [高金公开样例](https://www.saif.sjtu.edu.cn/show-173-7000.html) |
| 华尔街见闻 | 从 [站方 RSS](https://dedicated.wallstreetcn.com/rss.xml) 或 [全球资讯页](https://wallstreetcn.com/news/global) 发现新稿，用见闻公开文章页采集正文。 [公开文章样例](https://wallstreetcn.com/articles/3786891) |
| 清华金融评论 | 在清华五道口及其研究中心找明确标注刊名、期号的公开刊载页。 [清华五道口研究中心样例](https://cifer.pbcsf.tsinghua.edu.cn/info/1136/3848.htm) |

## 入库和出处复核

1. 从栏目、RSS 或搜索结果找到文章页。收到微信链接时，从已知的标题、作者或账号查找网页版，微信链接留作来源线索。只有微信版本时，记录账号、标题和缺少公开网页版的状态。
2. 用 [新闻导入](news.md) 的 `add` 写入实际公开刊载页，再用 `show` 和 `evidence` 抽查正文。华尔街见闻和 36 氪可一起运行 `refresh --source wallstreetcn --source 36kr`。其余入口先取文章链接，再批量 `add`。
3. 核对页面上显示的作者、稿源、刊载时间。资料卡保存实际刊载方和网址，原稿源、原发链接及原发日期按已核实的信息另记。转载日期记作该网页的刊载日期。脚本优先读取文章标题附近的显示日期及可见稿源，把取值依据保存到 `field_sources`。无法确认的值留空并标记待核。
4. 同一篇稿件的多处刊载保留各自网址，关联同一稿件。报告结论标明来自正文、公开摘要或其他可定位片段。抓取失败或只有图片而缺正文时，查找另一个有文字的公开刊载页，再记录可用范围。
