# D → E 本机联调：启动、接口与验收

这个入口把 E 的正式网页接到 D 的 Python 服务。题目、作答、重试和复盘使用本机 SQLite；反馈用演示规则，不代表 B 已完成评分或接入真实大模型。仅供单人本机运行，不是多用户部署方案。

## 从干净检出启动

需要 Python 3.10+、与 E 项目兼容的 Node（20.19+ 或 22.12+）。在仓库根目录执行：

```sh
npm --prefix e_frontend ci --ignore-scripts --no-audit --no-fund
npm --prefix e_frontend run build
python3 -B c_knowledge/01-教材知识库/scripts/build_textbook_index.py
python3 -B -m d_backend.studio_server --db .local-studio/practice.sqlite3 --port 8776
```

打开 `http://127.0.0.1:8776`。在“专题练习 → 投资学 → 第 7 章”选择 2 题，完成第一题后进入第二题，刷新应保留练习和场次编号。终端按 Ctrl-C 停止。仅监听环回地址；不需要 API Key。端口占用可更换，不需停止别人的服务。

- **可选语音**：安装 `ffmpeg` 和 `whisper-cli`，准备合规的本机多语言 whisper.cpp GGML 模型；在启动命令末尾加 `--asr-model "/path/to/local-model.bin"`。不会自动下载或外传。缺少依赖时随机/专题文字仍可用；模拟口答会提示不可用，绝不以预设句子代替识别。
- **纯页面演示**：原先的 Vite 和直接双击 `e_frontend/index.html` 仍使用 E 的本地演示，不会误连后端。联调入口加 `?demo` 也可切换演示。构建后执行 `python3 e_frontend/03_离线资源/pack_single.py 面试陪练离线演示.html` 可生成一个自包含、无需发其他文件的静态演示。不要把该演示当作真实转写或评分。
- **本地资料**：勿上传 `.local-studio/`、任何真实练习、录音、数据库、日志、索引或模型。计划/草稿/主题留在浏览器；提交的单题和整场进度留在本机数据库。换浏览器不等于计划同步。单份音频上限 6 MiB；成功转写后逻辑移除原音，失败可用同一录音重试、暂存约一小时（服务运行或下次启动清理）。摄像头仅预览，不上传图像。
- 保留 E 的 19 个主题、镜像开关、浏览器内提示与 ICS 导出；系统日历需用户自行导入。设置每周 3 场，完成一场 3 题计划再临时单练 1 题，显示 **完成 2/3 场、已练 4 题**。提前结束不增加场数，已完成题数与复盘保留，刷新不重复计。

## 接口要点

旧接口 `/api/practice` 兼容；`/x/` 是 D/E 本地实验扩展，不代替组内冻结的公共协议。请求使用同源 JSON。

| 动作 | 方法/路径 | 结果 |
|---|---|---|
| 建场 | POST `/x/sessions`，例 `{"practice_mode":"topic","chapterId":"bodie-9-ch7","questionCount":2,"client_request_id":"sample-topic-1"}` | 201；同键同配置返回原编号，不重新抽题。服务器分配场次和每题编号。 |
| 查询、续题、结束 | GET `/x/items/{id}`，POST `/x/sessions/{sid}/next` 或 `/end` | 原快照和真实阶段；查询不改变作答。 |
| 初答/重答 | POST `/api/practice/{id}/initial` 或 `/revision`，例 `{"answer":"合成测试作答"}` | 正常 200，异步等待 202；按同一 id 查询。失败保留原答案，若 `retryable:true` 在原路径发 `{"retry":true}`。提前重答返回 409，不可改写已锁定作答。 |
| 模拟语音 | POST `/x/items/{id}/{initial或revision}/answer` 开始计时，向同前缀的 `/recording` 上传音频，携带 `X-Recording-ID`（32 位小写十六进制）。 | 处理后通过该题 GET 查转写状态；服务端自动提交锁定转写。上传失败、识别失败与生成失败分别处理。 |
| 筛选/出处 | GET `/x/catalog`、`/x/count`；筛选学校、年份尚无数据，不支持。 | 300 道 A 正式题。章节暂按 E 映射，待 A/C 签核。C 只显示可追溯的快照，不命中不编造。 |

**两种 mode 的含义不同**：`practice_mode=random/topic/mock` 是练习方式；`provider_mode=demo` 是追问和反馈的生成方式，不表示这次作答没有落库。模拟面试单题两阶段；随机和专题每场可选 1–5 题。原有 D 示例中，重答含 `DR007 2026-12-16` 可命中 C 数据 CSV 第 118 行；改为 `DR007 2001-01-01` 为未命中。已验证索引为 16 本、20,746 片段；不代表每一道题均配有足够证据。

## 复测和边界

```sh
python3 -B -m unittest discover -s d_backend/tests -v
python3 -B -m d_backend.tests.knowledge_smoke
node --test e_frontend/tests/weekly-progress.test.mjs
python3 -B -m d_backend.candidate_check
```

用一次性数据库启动，加 `--demo-delay .3 --wait-seconds .05 --demo-fail-once revision` 可复现 202 和可重试的重答生成失败。不要在个人使用库运行人工故障注入。以上测试只用合成输入，不代表真实学生使用或中文课堂噪声评测。E 提供的 12 道 AI 候选在 4 个章节，候选检查器只做组内只读核验；未进入学生题库，未经 A/B/C 审核不发布。也未实现跨设备同步、远程推送、多人身份隔离或 B 的正式生成与评分。

## v13团队仓库整合
- 正式源码启动：先 npm --prefix e_frontend ci、npm --prefix e_frontend run build，再 python -X utf8 -B start.py --port 8776；不需要 Key，启动后本机打开。
- 已授权 C 库可用 --knowledge-root 参数指定；不传也可启动规则演示。测试选新临时 profile；不得迁移或读取用户自己的历史。
- 新场次使用 interview_track；旧档无方向仍为空，新题可通过 questionId=Q300 指定。初答无参考；完成重答后仅发送此场方向的 track_review。取消/换向创独立新场次，刷新用同一 ID。
- 健康接口 GET /x/v13-health 返回当前题数、实际C索引计数、生成模式；只允许本机。真实付费接口、Mac和真人试用仍需人工验收。
