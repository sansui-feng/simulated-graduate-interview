# D → A、E · 正式题库联调 · 2026-12-22

## 目标范围
接入 A 的 [64 道题面](../a_questions/题库_v1.0.json)，保留已有四个接口。按 [后端说明](../d_backend/README.md) 启动。

## 已确认决定
按 A 的交接约定，整道题一次展示，一次初答。只读公开 JSON，不向页面提供内部参考思路。抽到的题号、材料和出处随本轮练习保存。

## 当前状态
使用新库启动后，可在另一个终端随机抽取一题。返回的 `question.question_id` 对应 Q001 至 Q064，`language` 为 zh 或 en。旧库里的演示记录保持原貌。

```sh
curl -fsS -H 'Content-Type: application/json' --data '{}' http://127.0.0.1:8765/api/practice
```

## 失败待核
题库不完整或格式异常时请先检查启动错误。追问和反馈仍为演示文本，尚未与 B 最终规则、真实模型和 E 页面联合验收。

## 建议下步
请 A 核对题面、材料和出处。请 E 核对英文及长材料排版，并用 `--demo-fail-once revision` 复测刷新和原地重试。对已保存的重答，确认 `retryable=true` 后向原路径提交 `{"retry":true}`。

## 12/22 补充 · D → C、E

- **范围与入口**　在仓库根目录按 [C 岗说明](../c_knowledge/README.md) 建好教材索引，用 `python3 -B -m d_backend.server --with-knowledge` 启动。沿用原有四个动作，默认不开启检索，开启后仍为模拟生成。
- **已核对**　用 `python3 -B -m d_backend.tests.knowledge_smoke` 复跑 C 的四条样例和七轮临时库 HTTP 联调。合成重答可用「核对 2026-12-16 全日 DR007。」检查数据快照。
- **失败与待核**　未建索引时教材检索返回 `index_missing`。待核新闻不作为引用。未做 64 道题逐题教学质量验收，未接入视频推荐。
- **建议下步**　请 C 核对 `text_kind`、新闻复核状态和缺口，请 E 核对可选模式下 `skipped`、无来源、来源多链接和检索异常的展示。待 B 确认检索意图后再替换演示策略。
