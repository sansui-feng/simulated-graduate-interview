# D｜后端

负责：随机抽题、保存练习记录、接模型与知识检索；四个基本动作（抽题、提交初答、提交重答、查看记录）及等待/成功/失败/可重试状态。

接口说明写入 `../contracts/api.md`，与 E 对齐后再开发。

## 本机联调

服务启动时读取 [A 岗正式题库](../a_questions/题库_v1.0.json)，当前共 64 道，中英文各 32 道。随机抽取完整题面，追问与反馈仍为同语言的本地模拟文本。无需密钥或第三方依赖，不访问外部模型。演示结果不能用于打分。以下是当前实现的联调示例，公共契约待 D、E 对齐。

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

`question` 保存七个公开字段，含原始 `question_id`、`language`、整道 `stem`、`material` 和 `source`。不读取带有解题思路的 Markdown。已有记录及重复抽题请求沿用当时的题面快照，旧演示记录也可以继续回看。需要检查正式题库时，请使用新数据库或新的抽题请求键。

## 等待、失败与恢复

- 抽题返回 201。可传 `client_request_id`，格式为 `[A-Za-z0-9_-]{8,128}`。同一请求键重发返回原练习。用新键或空对象另抽一题。
- 初答和重答分别向 `/initial`、`/revision` 提交非空 `answer`，上限 8000 字符。同文重发只读现状，改写已存答案返回 409。
- 作答先入库。默认同步等待 8 秒，任务还在执行时返回 202。等待时禁用提交并用 GET 查询同一 ID。页面刷新也走 GET。只有 `stage=complete` 才完成复盘。
- 生成失败返回 HTTP 200 和 `status=failed`。读取 `generation_error`，仅在 `retryable=true` 时向对应阶段 POST `{"retry":true}`。4xx 响应则读取 `error`。
- 故障复现可在启动命令末尾加 `--demo-fail-once initial` 或 `--demo-fail-once revision`。重新抽题，提交到对应步骤，先 GET 看原答案，再按上一条重试。
- 同一服务内，活跃任务不会因等待超时被重复启动。服务异常退出后，遗留任务在默认 30 秒期限届满后由下一次读取转为可重试。真实供应商的网络超时和请求去重需另行验证。

## 测试

在仓库根目录执行 `python3 -B -m unittest discover -s d_backend/tests -v`。测试使用临时库和本机随机端口，覆盖两阶段超时、断线、并发、重启、回看和合成引用核验。
