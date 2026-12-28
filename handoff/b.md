# 交接：B → A、C、D、E  日期：2026-12-25

## 1. 目标范围

补齐执行计划 §一 B 的交付（陪练规则、一题三答演练稿、常见检索需求、反馈页展示内容），并响应 E 12/23 交接的 P0（分项评价、改进任务、整场薄弱点标签、两个例子、语音模拟面试示例）与 A/E 要 B 做的题库复核。

入口：
- `b_coach/B_02_AI追问与补差_交付包.md`（v2.1，规则、契约、演练、展示规范；§5 分项评价与标签，§6 语音示例）
- `b_coach/coach_prompt.md`（可直接粘贴的 system prompt）
- `contracts/fixtures/B_演练稿_fixtures.json`（机读样例）
- `b_coach/评价与薄弱点_v1.0.md`
- `b_coach/题库复核_Q065-Q076.md`、`b_coach/抽查_Q077-Q100.md`

可改范围：`b_coach/`、`contracts/fixtures/B_演练稿_fixtures.json`、`handoff/b.md`。未改 A 的题库、C 的知识库、D/E 的代码。

**一个可直接使用的例子**（项目根目录）：

```bash
python -c "import json; d=json.load(open('contracts/fixtures/B_演练稿_fixtures.json',encoding='utf-8')); print(len(d['drills']), d['question']['question_id'], d['drills'][0]['followup']['followup'], '|', d['drills'][0]['feedback']['evidence'][0]['hit_id'][:12], d['examples']['insufficient']['weakness_tags'])"
```

应输出 `3 Q001 ... | 31a9d1836d36 ['condition_missing', 'knowledge_gap']`。

## 2. 已确认决定

- 交付包 v2.1 按已定稿契约修改：题号用正式题库 `Q001`（§2.0 改用 `a_questions/题库_v1.0.md` 的 Q001 题面）；题型四选一，删「项目经历」；`{{question.material}}`；按 `contracts/retrieval-return.md` 写出检索返回→`evidence[]` 的映射。
- 依据改用 C 检索入口的实际命中：曼昆《宏观经济学》第9版第12章书页 260（挤出/产出增幅小于简单乘数）与书页 261（货币供给增加→LM 下移、利率下降）；两条都是扫描版 OCR 转录、`pdf_verified=false`。未命中的（「货币适应 / 央行盯住利率 / LM 水平化」）写进 `retrieval_gap`，不编造。
- 分项评价、改进任务、薄弱点标签作为 `coach.feedback.v1` 的**可选扩展字段**；整场聚合为 `session.summary.v1`，标签只用于展示和聚合，不打分、不参与筛选。
- Q065、Q073 是题库参考要点/材料数字的问题，只写复核记录，不改 A 的文件。

## 3. 当前状态

已完成（本地分支 `feat/b-coach-delivery`）：
- 交付包 v2.1 入库 `b_coach/`，补上原来缺的 `contracts/fixtures/B_演练稿_fixtures.json`（三组演练 + 两个 E 指定例子 + 标签表 + 整场聚合示例 + 语音示例 + C 命中）。
- `coach_prompt.md`、`评价与薄弱点_v1.0.md`、两份题库复核记录、`b_coach/README.md` 更新。
- JSON 已用 `json.load` 读通；交付包里的 `Q-ISLM-001`、`项目经历`、`materials` 旧口径已清理（仅修订说明保留）。
- 分支已推到远程，PR 待你在 GitHub 网页创建并请队友 review（本机无 `gh`）。

没跑过：
- 未真实调用模型验证提示词输出能否严格符合 JSON 契约（本机无模型环境，D 接入时验）。
- 未把 E 前端接上这些样例；E/D 需按字段自行接入。

## 4. 失败待核

- **Q073（需 A 改后在题库存档）**：材料毛收益 1.8%/月、单边成本 0.2%，净收益应为约 +1.4%/月，不是 −0.3%/月；建议按复核记录里的三种改法之一修材料，同步参考要点。
- **Q065（需 A 改）**：参考思路「新增失业人数超过新增就业人数」不能作为失业率上升判据；应改为相对变化比较 `ΔU/U > ΔE/E`（反例与改法见 `b_coach/题库复核_Q065-Q076.md`）；「來自」改「来自」。
- **Q077（需 A 改）**：「互斥项目只有在规模相同时 IRR 排序才与 NPV 排序一致」不准确，规模相同、时点不同仍会冲突；应以 NPV 为准或用增量 IRR。
- **Q068**：题型归概念辨析更贴合题型框架，但改动会影响四类各 25 道分布，请 A 定是否只加说明。
- **Q083（小建议）**：材料表未列 2024 年归母净利润，参考思路用了 385.4 亿（来源应为 C 的 CSV 镜像），建议补表或在参考思路标出处。
- **Q084（待 C 核）**：表内 2025 年 P/E(TTM)=19.16 反推 EPS≈71.9 元（净利约 900 亿），与参考思路引用的 2023 年净利 823.2 亿（对应 P/E≈21.0）不自洽；需 C 按 AKShare 源文件核实 TTM 计算期并注明。
- **C 的教材依据**：曼昆第 12 章两段命中为 OCR 转录、`pdf_verified=false`，书页 260/261 与原页文字（含 r1、Y1 等公式符号）需 C 回查原页确认；「货币适应 / 央行盯住利率 / LM 水平化」当前教材索引检索 `not_found`，若 D 的追问/反馈要用到这个术语，待 C 补出处或改为正式出处的表述。
- **D 的接入**：检索返回字段与 B 输出字段的映射见交付包 §1.7 表，需 D 确认能否在服务端按该表转换；模型输出多出的 `assessment / improvement_task / weakness_tags` 字段是否会被 D 的校验丢弃，需 D 确认（旧记录没有这些字段时应可正常显示）。

## 5. 建议下步

1. **A**：按 `b_coach/题库复核_Q065-Q076.md`、`b_coach/抽查_Q077-Q100.md` 处理 Q065、Q073、Q077（必改），Q068、Q083（可选）。
2. **C**：核 Q084 的 PE(TTM) 口径；核曼昆第 12 章两段命中与原页；看是否能在教材里检索到「货币适应/盯住利率」的表述。
3. **D**：按交付包 §1.7 映射表把 C 的 `id/text/source` 转成 `evidence[]`；在初答/重答后分别注入 `coach_prompt.md` 与对应 JSON 契约；确认可选字段不报错；接入 fixtures 里的三组演练做回归用例。
4. **E**：用 `contracts/fixtures/B_演练稿_fixtures.json` 的 `drills`（三组）、`examples.well_answered` / `examples.insufficient`（表现好 / 信息不足）、`session_summary_example`（整场聚合）搭复盘页和整场薄弱点展示；空状态按交付包 §4.3。
5. **全体**：PR 合并前请在群里说明 `contracts/fixtures/` 新增文件（公共目录）。

## 四行核验单（PR 用）

- **依据**：`inputs/经金专业面试陪练-02至04小组执行计划.md` §一 B；`handoff/a.md` §5.3；`handoff/e.md`「内容复核 · ⑦⑩」与 P0；`contracts/question.schema.json`、`contracts/retrieval-return.md`。
- **改了什么**：新增 `b_coach/` 交付包 v2.1、`coach_prompt.md`、`评价与薄弱点_v1.0.md`、两份题库复核记录；新增 `contracts/fixtures/B_演练稿_fixtures.json`；更新 `b_coach/README.md`；新增 `handoff/b.md`。
- **没核清的地方**：模型未实测；两段教材命中为 OCR（`pdf_verified=false`）且书页待 C 回查；「货币适应」无检索命中；Q065/Q073/Q077 待 A 改，Q084 待 C 核；Q068 归类待 A 定。
- **需要谁确认**：A（题库修订与题型归类）、C（Q084 口径、教材命中页码）、D（检索字段映射与可选字段解析）、E（样例接入与展示）。

## v13双方向整合（待B复核）
- 新增200题各有两轨独立追问、参考、评分关注和同义词组，合计400套；原100沿用共同基础答案并加方向提示。
- 规则演示不判断开放语言的正确性；明确概念错误事先限定匹配规则，不误判否定或转述。真实API保留一次追问、一项补差和真实出处检查，不作伪造引用。
- 本地运行B岗测试覆盖全部300题与Q001/Q098纠错、改进方向。正式远端模型、非组员真人试用尚未开展；B需逐题复核专硕/学硕答案与评分关注。

## 自适应追问修复（独立分支）
- 依据：Q011 同方向三种初答此前得到相同问题；Q098 已有逐项匹配机制。
- 改动：Q011 双轨增加机制、约束/条件、效果识别三档题内追问与明确概念纠错；其余题沿用现有题内指南，按可观察结构/关键词线索选择基础追问、预备追问、证据核对或迁移，不把关键词当语义判分。在线模型须依据实际初答选择缺口，预备追问不可机械照抄。
- 边界：不增加模型调用、依赖，不改变题库、公开 API、前端、知识库、练习状态或评分契约。规则只能识别有限线索，不能保证语义判断；模型提示词回归不等于真实 API 质量验证。
- 复核：`python -B -m unittest d_backend.tests.test_adaptive_followup` 验证合成 Q011 的两方向三档追问、纠错、英文与中文通用路径、在线提示词，以及真实练习服务状态；B/D 需复核，真实 API 和真人试用仍需单独验证。
