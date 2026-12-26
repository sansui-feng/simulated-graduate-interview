# C 岗交接：v13 双方向证据

- **范围**：保留原通用检索入口，新增专硕/学硕专题检索和题后证据卡；只在本机读取已授权资料，不新增教材正文、PDF、数据库或新闻全文。
- **接口**：`c_knowledge.retrieve.retrieve(query, interview_track="professional" | "academic")`；D 的 `get_track_evidence(question_id, interview_track)` 返回 `sources`、`source_gaps` 和 `improvement_task`。
- **已核对**：10 个专题 × 2 个方向在本机带索引数据下完成真实检索。Q098 两方向各 8 张证据卡；Q001 转录锚点、Q084 表内估值口径可回查。缺资料、缺索引或原段变更不出具对应证据。
- **边界**：政策与统计材料支持安排和口径，不证明因果效果。曼昆原页只对照了逐页转录，没有替代原版扫描目验；其他未核媒体不能当作已核原文。真实试用留给组外同学。
- **复测**：按 C README 先用本机真实授权库，再在无数据环境检查缺口；D 对接服务入口时确认回看/重答后的卡片与当场方向相符。
