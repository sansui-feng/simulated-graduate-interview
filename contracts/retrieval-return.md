# C 岗检索返回协议 v1.0

D 岗从项目根目录通过 Python 导入 `c_knowledge.retrieve`，也可运行命令并读取标准输出的一行 UTF-8 JSON。入口为本地只读查询。

```python
from c_knowledge.retrieve import retrieve

result = retrieve("全日 DR007", source="data", period="2026-12-16", limit=1)
```

```console
python -X utf8 -B -m c_knowledge.retrieve "全日 DR007" --source data --period 2026-12-16 --limit 1
```

## 请求

| 参数 | 规则 |
|---|---|
| `query` | 非空问题或从学生重答提炼出的知识点。 |
| `source` | `auto`、`textbook`、`announcement`、`data`，默认 `auto`。D 知道资料类型时宜显式指定。 |
| `period` | 可选。月度用 `YYYY-MM`，逐日用 `YYYY-MM-DD`。省略时从问题中提取唯一明确的日期。 |
| `book` | 可选。教材书名、作者或书目编号筛选。 |
| `limit` | 1–10 的整数，默认 3。 |
| `textbook_db` | 可选的本地教材索引路径。默认使用教材目录生成的 SQLite 文件。 |

## 返回

| 字段 | 含义 |
|---|---|
| `version` | 格式版本 `"1.0"`。 |
| `query` | 输入问题，去除首尾空白。 |
| `status` | `found` 有可引用片段，`not_found` 有资料或筛选缺口，`error` 为参数或运行错误。 |
| `hits` | 片段数组。无结果时为 `[]`。 |
| `gap` | `not_found` 时提供中文缺口说明，其余为 `null`。 |
| `error` | `error` 时提供 `{code, message}`，其余为 `null`。错误码包括 `invalid_request`、`invalid_period`、`index_missing`、`retrieval_unavailable`。 |

每条 `hits` 包含 `id`、`text`、`text_kind`、`supports` 和 `source`。教材的 `text_kind` 为 `textbook_transcript`，公告及数据为 `normalized_fields`，后者表示从本地表整理的事实字段。 `supports` 说明引用范围。

- `source` 通用字段为 `type`、`title`、`path`、`locator` 和 `urls`。项目相对路径以克隆目录为基准。CSV 行号从表头开始计数。
- 教材带章节、节名、作者、版次和书页、PDF 页范围。页码缺失时为 `null`。 `pdf_verified` 标记原页核验状态。涉及关键公式、数字时需查原页。
- 公告带发布方、发布日期、统计期和原始链接。数据带统计期、单位和原始链接。一个片段可附多条来源链接。
- 命中只表示获得了对应证据。D 保存当轮返回的片段和来源，回看时使用当轮快照。缺口原样传给反馈流程，技术错误按错误码处理。CLI 对命中和未命中返回 0，对应用错误返回 2。

当前接入教材、社融公告及统计月表、全国 CPI、官方制造业 PMI、全日 DR007、常规和买断式逆回购逐日数据。普通新闻正文、视频及公众号材料保留在各自归档入口。典型请求和实际响应见 [四条实测样例](../c_knowledge/examples/retrieval-smoke.json)。
