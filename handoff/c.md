# C 岗交接：v13 双方向证据

- **范围**：保留原通用检索入口，新增专硕/学硕专题检索和题后证据卡；只在本机读取已授权资料，不新增教材正文、PDF、数据库或新闻全文。
- **接口**：`c_knowledge.retrieve.retrieve(query, interview_track="professional" | "academic")`；D 的 `get_track_evidence(question_id, interview_track)` 返回 `sources`、`source_gaps` 和 `improvement_task`。
- **已核对**：10 个专题 × 2 个方向在本机带索引数据下完成真实检索。Q098 两方向各 8 张证据卡；Q001 转录锚点、Q084 表内估值口径可回查。缺资料、缺索引或原段变更不出具对应证据。
- **边界**：政策与统计材料支持安排和口径，不证明因果效果。曼昆原页只对照了逐页转录，没有替代原版扫描目验；其他未核媒体不能当作已核原文。真实试用留给组外同学。
- **复测**：按 C README 先用本机真实授权库，再在无数据环境检查缺口；D 对接服务入口时确认回看/重答后的卡片与当场方向相符。

## 91 道题的复盘出处修订

- 将终审中未命中的 90 道题关联到现有教材的具体片段。中英考点定位到同一份本地资料，专硕和学硕共用出处，两条方向继续使用各自的追问和复盘参考。
- Q041 回查[工信部刊载的《育儿补贴制度实施方案》](https://www.miit.gov.cn/xwfb/szyw/art/2025/art_7f1beba0856a4e48b10ee53e7147de49.html)，在原有新闻档案登记资格、标准及资金分担三处段落。政策效果需要另行验证。
- 索引中的教材片段按 ID 定位，并校验转录对应页。缺索引、缺片段或转录换版时提示资料缺口。关联表只保存片段 ID 与用途，重建索引使用现有教材版本。
- 验收入口为 `python -X utf8 -B -m d_backend.tests.v13_replay --review-retrieval --knowledge-root c_knowledge`。先按 C 岗 README 建索引并按项目 README 构建正式网页。回放检查 91 题 × 两方向及复盘回看，采用规则模式。
