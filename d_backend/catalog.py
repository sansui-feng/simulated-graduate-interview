"""Check the generated E chapter catalog against A at startup; never reindex saved questions."""
import re
import unicodedata


def key(s):
    return re.sub(r"[\s·・]", "", unicodedata.normalize("NFKC", s)).replace("–", "-").replace("—", "-").replace("−", "-")


def hierarchy(topic):
    return tuple(part.strip() for part in topic.strip().rstrip(">").split(">") if part.strip())


def topic_matches(topic, query):
    parts, prefix = hierarchy(topic), hierarchy(query)
    return bool(prefix) and parts[:len(prefix)] == prefix


def checked_index(catalog, questions):
    by_id = {q["question_id"]: q for q in questions}
    index = {}
    for s in catalog["subjects"]:
        for c in s["chapters"]:
            for qid in c["questionIds"]:
                if qid in index or qid not in by_id:
                    raise ValueError(f"专题目录题号重复或失效：{qid}。请重新生成目录。")
                actual = tuple(map(key, hierarchy(by_id[qid]["topic"])[:3]))
                expected = tuple(map(key, (s["name"], s["book"], c["title"])))
                if actual != expected:
                    raise ValueError(f"题库与专题目录的科目、教材或章节不一致：{qid}。请核对 A/E 交接。")
                index[qid] = (s["id"], c["id"])
    missing = by_id.keys() - index.keys()
    if missing:
        raise ValueError("专题目录缺题，请运行 E 目录生成脚本：" + ", ".join(sorted(missing)))
    return index
