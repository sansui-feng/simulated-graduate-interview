# 经金专业面试陪练

学生从题库随机抽一题，提交初答，AI 根据回答临场追问；学生重答后，AI 说明补上了什么，并按需查知识库补讲剩下的缺口。整轮练习可以回看。

**主流程**：随机抽题 → 独立初答 → AI 追问一次 → 学生重答 → AI 反馈与补差 → 回看或再抽一题。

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

## v13本地整合分支：经纬·问鼎

原100题的勘误在独立提交记录；新增200道原创模拟题，总题库300道，中英文各150。选择专硕或学硕，共用同一题面、方向内的追问与复盘参考不同。规则模式只做线索反馈，不作语义评分。所有新增题均非院校真题，模拟资料不等于实际市场结果。

### 从仓库源码运行（Windows/macOS/Linux）

需要 Python 3.10+、Node.js 20.19+ 或 22.12+。在仓库根目录：

    npm --prefix e_frontend ci
    npm --prefix e_frontend run build
    python -X utf8 -B start.py

打开 http://127.0.0.1:8776/ ，默认规则模式，不需要API Key。终端保持运行，Ctrl+C停止。端口可用 --port 修改。练习记录在独立忽略目录 .local-studio/v13；可用 --profile 指定自己授权的独立本机目录。

本机有合规授权的 C 数据时，使用 --knowledge-root 指定含01-教材知识库的数据根（或设置 JINGWEI_KB_DIR）。无需复制到仓库。无索引也可规则练习，实际引用位置缺失明确提示。C检索从仓库安全脚本执行，外部目录仅当作被动数据，不执行其中代码。

兼容API仅在网页设置本人主动选用后启用，可能产生费用；地址、模型和Key均由本人输入，不提交密钥和真实作答。真实付费服务未实测。

### 仓库验收

    python -X utf8 -B -m unittest discover -s d_backend/tests -v
    python -X utf8 -B -m unittest discover -s c_knowledge/tests -v
    python -X utf8 -B b_coach/test_track_coach.py
    node --test e_frontend/tests/interview-tracks.test.mjs e_frontend/tests/weekly-progress.test.mjs
    python -X utf8 -B -m d_backend.tests.v13_replay

实际授权 C 库齐备时给回归入口增加 --knowledge-root 和 --require-sources，明确验证真实命中。回归使用临时隔离库、合成答语，打印汇总，不提交原始日志、教材全文/索引或个人数据库。

正式接口共同确认前看 contracts/api.md 的 v13 本地扩展提案；A/B/C/D/E按 handoff/ 分岗审阅。自动化验收不是非组员真实试用，真实API、Mac与语音仍需人工复测。当前分支只做本地集成提交；本人核对后再按团队规则推送及发 PR，不直接提交 main。
