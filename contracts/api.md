# 前后端接口与状态（待 D、E 对齐，12/18 起）

> 暂定草案，D、E 对齐后补全请求/返回样例与失败处理。

## 四个基本动作

1. 抽题
2. 提交初答
3. 提交重答
4. 查看记录

## 状态

等待 / 成功 / 失败 / 可重试

## 原则

- 提交的回答先保存；模型失败时保留原记录，允许本轮重试。
- 返回给前端的引用要和实际命中的来源对应。

## v13同源本地扩展提案（待 D/E 与组内确认，不替换既有冻结公共契约）

- GET /x/catalog：300道公开七字段题面及按学科/教材/章的映射；不下发组内参考、评分标准和完整资料。
- POST /x/sessions：支持现有 practice_mode、questionCount、questionId、subjectId、chapterId、language、type、topic、client_request_id 等；新增 interview_track，枚举 professional（专硕）、academic（学硕）。同一请求键不能改方向。创建后方向固定；换向重练新建场次。兼容无该字段旧客户端默认专硕；已有旧记录没有方向时保持 null，不倒填。
- POST /x/sessions 可选 excludeIds（题目编号文本列表，最多 1000 个）：抽题时跳过这些题号，供用户手动把题标为「掌握」后不再被随机/专题抽到；不影响用户显式指定 questionId 的重练请求。不传时行为与旧版一致；剩余题量不足时仍返回 422 empty_or_short_pool。
- GET /x/items/{id}、/x/state：同一 ID 恢复原练习，包含 interview_track；等待/失败保留已提交答案，重试只允许同一阶段。POST /api/practice/{id}/initial 或 /revision 与现有旧协议兼容。
- 初答与等待重答阶段，track_review 为 null，不泄露参考。完成重答后 track_review 包含 interview_track、reference_answer（字符串列表）、shared_reference、scoring_criteria、common_errors、criterion_signals（terms 字符串列表、mentioned布尔值；不是分数）、improvement_task、sources、source_gaps。来源字段仅实际命中，未匹配或缺授权本地文件说明证据缺口；不从题内模拟推断真实结果。
- GET /x/v13-health 返回本机app、实际题数、知识索引数量、生成模式；无索引按实际0记录而非冒充完整版。
- 仅本机同源 GET/POST /x/model-config，POST须匹配当前Origin和X-Config-Token；配置忙时409。默认规则免费，用户显式启用兼容API才可能发送题面、作答与必要证据给自己选择的供应商；Key只在服务内存，不回传、不保存历史或Git。
- 公开题面 question.schema.json 不改；内部 track_guides_v13.json 与现有C检索协议分开。该扩展在本地整合分支运行，正式跨岗冻结仍要 A/B/C/D/E 共同确认。

### 白名单财经视频（本地增量提案，待团队确认）

- GET /x/items/{id}/supplement 独立只读请求，只根据场次持久化题面匹配，不接受任意新题号、不读取作答、不占主答题锁等待查询。
- 返回 status recommended / no_match / search_incomplete，stage finance_whitelist。仅有明确本题匹配时返回 material，否则 null。kind=video、category=finance_case、verification=public_finance_metadata、match_level=topic，含作者身份、source_id、平台、标题、原站URL、locator、note（关联理由）、scope及可选playback。服务端再次核验账号和目录绑定。
- 无命中、错误、离线或弱匹配时完全隐藏视频及对应导航，不回退到课程、文章或泛搜索。切题取消旧请求。用户点击才创建官方B站iframe，autoplay=0；视频与原C文字证据及参考答案分开，公共契约需各岗确认。
