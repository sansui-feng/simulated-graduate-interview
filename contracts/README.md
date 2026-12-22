# contracts｜公共契约

这里的文件定下来后是全组和 AI 共同依据的口径，改动前先在群里说一声。

| 文件 | 谁负责定 | 状态 |
|---|---|---|
| `question.schema.json` | A | 已定稿（12/16），题型框架见 `a_questions/题型框架_v1.0.md` |
| `retrieval-return.md` | C | 待填（12/17–19 定） |
| `api.md` | D、E | 待填（12/18 起对齐） |
| `fixtures/` | B、C 提供样例；A 已放 `questions_sample.json`（Q001–Q004 样题） | 部分已放 |

模板说明：

- 题目字段（已定稿，见 `question.schema.json`）：`question_id`、`type`、`topic`、`language`、`stem`、`material`、`source`
- `topic` 层级写法（2026-12-22 起，A 岗维护）：`科目 > 教材（版次） > 第N章 章名 > 具体知识点`，以 ` > ` 分隔；科目/教材/章节与 E 岗分类表一致，如 `宏观经济学 > 曼昆《宏观经济学》第9版 > 第12章 总需求Ⅱ：应用IS—LM模型 > IS–LM 财政政策与挤出效应`
- 检索返回暂定包含：查询问题、命中片段、出处、该片段能支持的判断；未命中时写明缺口
- 接口动作：抽题、提交初答、提交重答、查看记录；状态：等待、成功、失败、可重试
