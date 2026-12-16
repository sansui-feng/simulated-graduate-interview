# 来源分类与标签

分类描述材料在证据链里的角色。采集结果的 `classification` 保存 `category`、`tags` 与 `basis`，分别用于筛选、展示和解释判断。

| 类型 | 标签 | 判断依据 |
| --- | --- | --- |
| 原始新闻 | 官方原文、第一手报道 | 发布方与正式文件署名相符，实地报道有本报记者采访或调查的线索。 |
| 加工内容 | 转载或转述、解读或整理 | 刊载方与原始来源不同，开头明确标注其他媒体的稿源，或标题、简介明确说明内容为解读、汇编、科普。 |
| 待核 | 待核 | 无法确认来源关系，或只拿到人工提供的片段，且现有信息不足以分类。 |

先看明确的转载和分析线索，再判断原始发布。账号、网址或发布时间只能提供线索，还要核对源关系、文号、署名或正文。视频标题与简介缺少线索时，结合转写和原始出处复核。官方账号也可发布解读或转载，平台名称与标签独立保存。`basis` 中的 `paragraph` 是当前文章版本中的段落序号，与 `version_id` 拼成证据编号。

公开文章、B 站与抖音导入会自动给出初步标签。网页标明转载稿源时，按可见署名复核分类。`$skillDir` 是 `02-新闻知识库/finance-news-capture` 的绝对路径，`$videoSkillDir` 是 `03-答疑视频获取/finance-source-capture` 的绝对路径。

~~~powershell
python "$skillDir/scripts/import_news.py" --db "news_archive.sqlite3" label-sources
python "$videoSkillDir/scripts/classify_source.py" "video_imports/作品编号/metadata.json" --write
~~~

同一篇原文的分类变化只更新标签记录，既有正文版本和引用编号仍可正常使用。事件研读优先引用原始材料核对事实，再用报道或视频补充执行信息与解释。
