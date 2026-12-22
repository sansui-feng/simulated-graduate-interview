"""Load A's public question bank, independently of the working directory."""
import json
from pathlib import Path


BANK_PATH = Path(__file__).resolve().parents[1] / "a_questions" / "题库_v1.0.json"
PUBLIC_FIELDS = ("question_id", "type", "topic", "language", "stem", "material", "source")
TYPES = ("概念辨析", "经典模型", "财经材料", "数据判断")


def load_questions(path=BANK_PATH):
    """Fail at startup on missing or invalid data instead of switching to demo questions."""
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"无法读取正式题库 {path.name}，请检查 a_questions 目录和 JSON 格式") from exc
    if not isinstance(items, list) or not items:
        raise ValueError("正式题库须为非空数组")

    ids = set()
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict) or set(item).difference(PUBLIC_FIELDS):
            raise ValueError(f"正式题库第 {index} 条不是合法的公开题面")
        item.setdefault("material", "")
        if any(not isinstance(item.get(key), str) or (key != "material" and not item[key].strip())
               for key in PUBLIC_FIELDS):
            raise ValueError(f"正式题库第 {index} 条字段缺失或格式不符")
        if item["language"] not in ("zh", "en") or item["type"] not in TYPES:
            raise ValueError(f"正式题库第 {index} 条的语言或题型不符合约定")
        if item["question_id"] in ids:
            raise ValueError(f"正式题库第 {index} 条题号重复")
        ids.add(item["question_id"])
    return items
