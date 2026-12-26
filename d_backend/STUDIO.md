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

用一次性数据库启动，加 `--demo-delay .3 --wait-seconds .05 --demo-fail-once revision` 可复现 202 和可重试的重答生成失败。不要在个人使用库运行人工故障注入。以上测试只用合成输入，不代表真实学生使用或中文课堂噪声评测。E 原提议的 12 道 AI 模拟题已由 A 审核，作为 Q065–Q076 正式入库，保留题源标注；B/C 教学与资料复核不等于已完成。候选检查器只读核对历史提案、正式题号和章节，不生成或发布新题。也未实现跨设备同步、远程推送、多人身份隔离或 B 的正式生成与评分。

## 题库更新时同步目录

A 的七字段正式题库是题面来源，E 的章节规则是目录生成来源；D 不另维护题号对照。更换题库或 E 目录后，在根目录运行下列命令。正常使用已生成目录不需要 Node；生成、构建或运行前后端一致性测试时才需要 Node。

```sh
node 'e_frontend/01_D岗联调/生成专题目录.mjs' > d_backend/e_catalog.json.new &&
  mv d_backend/e_catalog.json.new d_backend/e_catalog.json
python3 -B -m unittest discover -s d_backend/tests -p test_catalog.py -v
```

重启 Studio。若题号缺失、串章或与 A 教材版次不符，启动直接报错，不能继续提供看似正常但不完整的题池。章节索引只用于新的练习；旧练习的题面、已交答案与反馈保留 SQLite 快照。不要替换数据库来更新题库。当前验收锚点：宏观第 7 章 5 题（包含原 Q022、Q065–067），计量第 19 章 6 题（含 Q100）；Q005 对齐博迪第 11 章，Q008 对齐米什金第 8 章。

`topic` 可传完整层级或按完整层级段传前缀（如 `宏观经济学`）；不进行任意字串匹配，避免误选。网页用科目/章节 ID 和完整知识点筛选。此处题量只说明技术覆盖，不代表 300 题全部由 B/C 审核。

## v13双方向整合

- 正式库300题、中英文各150；专硕/学硕共享题面，选择 interview_track；旧档未记录方向保持空值。各场方向固定，换向新建练习。
- B v2.1结构化追问、反馈、阶段来源/provenance与主干专题目录严格校验保持；无确切引用说明证据缺口。初答无复盘参考，重答完成后展示 track_review。
- 根目录先构建前端，再 python -X utf8 -B start.py --port 8776（默认免费规则模式，显式 --configured 或网页本人设置才启用模型）。指定已授权 C 目录作为只读数据根，不执行其中Python。
- GET /x/v13-health 返回实际题数、索引计数、生成模式。周目标按网页时区，语音需要配置本地ASR。在临时数据库故障注入、跑回归；不承诺真实接口和真人试用已验证。

干净克隆若无已授权教材索引，真实来源测试转而断言明确缺口与空引用；需要验证原段锚点及已核ID时请指定已授权本机 C 数据根再跑同一测试。不会随仓库分发教材、索引或虚构快照。
