# 经纬·问鼎｜经金专业面试陪练

学生从题库抽题或选择指定题，提交初答，教练根据回答追问一次；学生重答后得到反馈、方向化补差参考和按需检索的知识证据，整轮练习可以回看。

**主流程**：抽题 → 独立初答 → AI 追问一次 → 学生重答 → AI 反馈与补差 → 回看或再抽一题。

## 目录

| 目录 | 负责人 | 内容 |
|---|---|---|
| `a_questions/` | A | 题型框架、题库 |
| `b_coach/` | B | 陪练规则、演练稿 |
| `c_knowledge/` | C | 知识库检索入口、来源对照 |
| `d_backend/` | D | 后端 |
| `e_frontend/` | E | 前端 |
| `contracts/` | 公共 | 数据格式、接口、示例数据 |
| `handoff/` | 公共 | 交接记录 |

协作规则见 `CLAUDE.md`。

## v13 本地整合版

保留原有100题并对部分题面/参考作独立勘误；新增200道原创模拟题，总计300题，中英文各150道。专硕与学硕共用题面，方向内追问和复盘参考不同。新增题不是院校真题，模拟资料不等于实际市场结果；规则演示仅用于流程与知识反馈，不作语义评分或实际能力评价。

## 怎么运行（E 岗正式网页）

需要 Python 3.10+、Node.js 20.19+ 或 22.12+。在仓库根目录首次运行：

    npm --prefix e_frontend ci
    npm --prefix e_frontend run build
    python -X utf8 -B start.py

默认免费规则模式，不读取 API Key。浏览器打开 http://127.0.0.1:8776/ ，终端保持运行，Ctrl+C 停止。端口可用 `--port` 修改。

Mac 双击 `启动陪练_Mac.command`，Windows 双击 `启动陪练_Windows.cmd`，启动器选择 **0** 规则演示或 **1** 自有 API，也可在终端执行 `python -X utf8 -B start.py --interactive`。若未自动打开浏览器，访问终端显示的本机地址。

- **规则模式**：`python -X utf8 -B start.py --demo`；固定规则，不计费，适用于体验完整流程。
- **在线模式**：在网页设置里主动选择兼容 API，或用终端启动器输入本人服务商 Base URL、chat/responses 协议、模型名及隐藏输入的 Key。Base URL 不含接口尾缀。
- **已配置模式**：可按 `.env.example` 复制并填写本人本机 `.env`，再明确使用 `python -X utf8 -B start.py --configured`，没有有效兼容模式配置则拒绝启动。`.env` 和 API Key 不得提交。
- 练习记录存放于已忽略目录 `.local-studio/v13`，规则与在线历史数据库隔离；`--profile` 可指定独立本机目录。兼容旧入口 `--db` 可指定单一数据库，此时不切换网页模型设置。

在线模式通常每轮两次模型请求，按需携带必要的本地证据；可能计费，数据留存由用户所选服务商决定。请勿输入私密资料，不保证真实模型延迟或重试只计费一次。超时保留原答、支持重试。Key 仅在服务内存中用于请求，不写入历史或 Git。

## 接入 C 岗资料

本 PR 不新增教材全文、OCR 大文件、私有索引或新闻全文。有合规授权的完整 C 资料时，使用 `--knowledge-root "路径/c_knowledge"` 指定含 `01-教材知识库` 的数据目录（或设置 `JINGWEI_KB_DIR`，兼容旧环境变量 `DE_C_KNOWLEDGE_ROOT`）。教材需按 C README 生成本机索引。仓库检索脚本只读取外部被动数据，不导入其中的 Python 代码。无完整资料也可练习，区分未触发、未命中、资料不可用；实际缺少来源时提示，不杜撰出处。OCR 页码仍须回查 PDF。

## 语音与试用边界

文字可直接使用；本地语音需 ffmpeg、whisper-cli 和自备本地多语言权重，用 `--asr-model` 或 `DE_ASR_MODEL` 指定。缺任一工具或模型时请使用文字，不以模拟语音代替真实转写。

旧题 Q065/Q073/Q077/Q083/Q084 等口径仍需 A/C/B 复核：Q065 不能直接比较流量与失业率；Q073 修订后明确周转倍数及单边成本；Q077 规模相同不保证 IRR/NPV 排序一致；Q083 核对利润披露与加权权益；Q084 仍须核实估值日期及 TTM 口径。不将存疑内容当绝对评分标准，具体修订与待核见 `handoff/a.md` 和 B 的复核记录。

## 仓库验收

    python -X utf8 -B -m unittest discover -s d_backend/tests -v
    python -X utf8 -B -m unittest discover -s c_knowledge/tests -v
    python -X utf8 -B b_coach/test_track_coach.py
    cd e_frontend && node --test tests/*.mjs && cd ..
    python -X utf8 -B -m d_backend.tests.v13_replay

实际授权 C 库齐备时给回归入口增加 `--knowledge-root` 和 `--require-sources`，检验真实来源命中。回归使用临时隔离数据库、合成答语，仅输出汇总，不提交原始日志、教材全文、索引或个人数据库。查看生成模式、来源与反馈字段应以实际记录为准，而非只看页面标签。

正式公共接口尚待 A/B/C/D/E 分岗审阅，详见 `contracts/api.md` 的本地扩展提案及 `handoff/`。真实付费 API、Mac、真实语音和非组员试用仍需人工验证。

## 严格白名单财经视频（独立增量）

原 C 岗财经账号白名单中有与本题确切绑定、已核验身份及公开元数据的视频时，才展示一条财经视频拓展。45条核验候选中49道题关联到23个不同视频，251道无匹配的题目完全不展示视频或导航；无科目兜底、泛搜索、非白名单教学视频或公众号阅读。查询异步，不影响作答和已有复盘。点击才调用官方播放器，不自动播放、不下载、代理或缓存媒体；原站链接始终保留，播放受平台和网络约束。视频不是标准答案、核证事实或投资建议。

增量基于已合并最新主干的v13（bba8357），保留300题、双轨、B结构化反馈、provider provenance、周目标和语音。验收见 handoff/finance-video-whitelist.md。
