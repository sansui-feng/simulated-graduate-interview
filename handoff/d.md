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
