# D｜后端

负责：随机抽题、保存练习记录、接模型与知识检索；四个基本动作（抽题、提交初答、提交重答、查看记录）及等待/成功/失败/可重试状态。

接口说明写入 `../contracts/api.md`，与 E 对齐后再开发。

## 本机联调

服务启动时读取 [A 岗正式题库](../a_questions/题库_v1.0.json)，当前共 300 道，中英文各 150 道。随机抽取完整题面，追问与反馈仍为同语言的本地模拟文本。无需密钥或第三方依赖，不访问外部模型。演示结果不能用于打分。以下是当前实现的联调示例，公共契约待 D、E 对齐。

在仓库根目录用 Python 3.10 或更高版本启动。

```sh
db_dir=$(mktemp -d)
python3 -B -m d_backend.server --db "$db_dir/practice.sqlite3"
```

仅监听本机 127.0.0.1，默认端口 8765，不提供网页。每个数据库只启动一个后端进程。要复现重启恢复，请使用原数据库路径。省略 `--db` 时会写入 `~/.lingnan-interview-demo/practice.sqlite3`。只用合成作答，库内为明文。前端跨端口访问需显式指定实际来源，例如 `--allow-origin http://localhost:5173`。

在另一个终端可以直接试跑正常流程。

```sh
base=http://127.0.0.1:8765/api/practice
practice_post() { curl -fsS -H 'Content-Type: application/json' --data "$2" "$1"; }
id=$(practice_post "$base" '{}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
practice_post "$base/$id/initial" '{"answer":"这是演示初答。"}'
practice_post "$base/$id/revision" '{"answer":"这是补充回答。"}'
curl -fsS "$base/$id"
```

## 题库和回看

默认按模块位置读取 JSON，无需复制题目。缺文件、空库、题号冲突、非法语言或题型、非公开字段都会使加载失败，不自动退回演示题。保留 `questions_demo.json` 仅作独立测试素材。A 更新题库后重启服务，新练习才使用更新后的内容。

`question` 保存七个公开字段，含原始 `question_id`、`language`、整道 `stem`、`material` 和 `source`。公开题面严格七字段；服务端可读组内双方向指南与 Markdown（仅供生成/重答后复盘），不在抽题阶段下发参考。已有记录及重复抽题请求沿用当时的题面快照，旧演示记录也可以继续回看。需要检查正式题库时，请使用新数据库或新的抽题请求键。

## 等待、失败与恢复

- 抽题返回 201。可传 `client_request_id`，格式为 `[A-Za-z0-9_-]{8,128}`。同一请求键重发返回原练习。用新键或空对象另抽一题。
- 初答和重答分别向 `/initial`、`/revision` 提交非空 `answer`，上限 8000 字符。同文重发只读现状，改写已存答案返回 409。
- 作答先入库。默认同步等待 8 秒，任务还在执行时返回 202。等待时禁用提交并用 GET 查询同一 ID。页面刷新也走 GET。只有 `stage=complete` 才完成复盘。
- 生成失败返回 HTTP 200 和 `status=failed`。读取 `generation_error`，仅在 `retryable=true` 时向对应阶段 POST `{"retry":true}`。4xx 响应则读取 `error`。
- 故障复现可在启动命令末尾加 `--demo-fail-once initial` 或 `--demo-fail-once revision`。重新抽题，提交到对应步骤，先 GET 看原答案，再按上一条重试。
- 同一服务内，活跃任务不会因等待超时被重复启动。服务异常退出后，遗留任务在默认 30 秒期限届满后由下一次读取转为可重试。真实供应商的网络超时和请求去重需另行验证。

## 测试

在仓库根目录执行 `python3 -B -m unittest discover -s d_backend/tests -v`。测试使用临时库和本机随机端口，覆盖两阶段超时、断线、并发、重启、回看和合成引用核验。

## 可选的 C 岗资料核对

默认启动保持原来的模拟响应。需要真实的本地检索时，从仓库根目录执行以下命令。首次使用教材先按 [C 岗说明](../c_knowledge/README.md) 建立本地索引。索引不提交，公告、数据和新闻可直接读取。

```sh
python3 -B c_knowledge/01-教材知识库/scripts/build_textbook_index.py
python3 -B -m d_backend.server --with-knowledge --db "$(mktemp -d)/practice.sqlite3"
```

生成仍使用演示规则，`mode` 保持 `demo`。只在重答时按需检索，初答的 `evidence.initial.status` 为 `skipped`。本地演示从重答提取明确的资料请求，也可按 IS–LM 或信贷传导相关题目查询宏观教材。此策略只演示部分意图，不能保证所有题目都有可核验引用。没有匹配意图时跳过。B 岗接入时可替换 `KnowledgeAdapter(plan=...)` 的查询策略，返回 C 的参数字典，或用 `None` 表示跳过。调用方不能指定本地路径。

| 合成重答示例 | 核对位置 |
|---|---|
| 核对 IS–LM 财政扩张的传导机制。 | 教材章节、页码和核验状态 |
| 核对 2026-12-16 全日 DR007。 | 数据来源、日期、单位与定位 |
| 核对 2026-11 社融公告。 | 原始公告及其链接 |
| 核对个人消费贷款贴息上限。 | 已核新闻段落及事件证据缺口 |
| 核对 2025-12-16 全日 DR007。 | 未命中，不生成引用 |

- 读取 `evidence.revision`。只保留生成器选中的片段，演示时最多一条。每条保留 `source_hit_id`、`text_kind`、`snippet`、`supports` 和完整的 `citation`，包括 `urls[]` 与 `locator`。回看读取持久化快照。
- 新闻只有 `source_checked` 才能进入候选引用。其余段落从生成上下文中滤除，用 `pending_review_count` 标记数量。全部待核时为 `not_found`。另保留 `evidence_gaps`，它描述事件材料的缺口，与本次查询的 `gap` 含义不同。
- 教材保留原页核验标记，未核对时提示回查。检索 `error.code` 如 `index_missing` 或 `invalid_period` 与生成失败分开处理；即便缺少资料，演示流程仍能复盘。命中不能证明学生的判断正确。
- `python3 -B -m unittest discover -s d_backend/tests -v` 只用合成夹具。建好教材索引后，另运行 `python3 -B -m d_backend.tests.knowledge_smoke`，复核 C 的四条基准样例及七轮本机 HTTP。比对以当前资料版本为准，资料更新后应核实样例是否同步。

E 网页、单机语音、场次与周计划联调，见 [D → E 本机联调说明](STUDIO.md)。原单题服务仍可独立运行。

## v13整合入口
- 在仓库根目录构建 E 后运行 python -X utf8 -B start.py；默认规则模式、同源 127.0.0.1:8776，可选其他端口与独立 profile。
- C 数据根可通过 --knowledge-root（或 JINGWEI_KB_DIR）指定；只读外部被动数据，不 import 外部代码。无可用教材索引仍可练习，健康检查如实显示实际数目，来源缺失不猜补。
- /x/sessions 接受 interview_track=professional/academic，方向和公开题面写入同一场次快照。复盘返回当前方向 reference_answer、scoring_criteria、共同基础、关键词线索及实际出处；关键词不是分数。
- /x/model-config 同源网页设置仅本人主动切换时可启用兼容 API，可能收费。默认启动不读取旧 Key，缓存、密钥和个人记录不提交。
