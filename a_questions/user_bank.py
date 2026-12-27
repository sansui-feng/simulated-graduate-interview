"""用户题库：记录每道题做过几次，统计进度，导出“原题库 + 记录”的合并视图。"""
import argparse
import json
import sqlite3
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BANK = Path(__file__).resolve().parent / "题库_v1.0.json"
DEFAULT_PROGRESS = ROOT / "notes" / "user_progress.json"


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load_bank(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise SystemExit(f"题库格式不对：{path}")
    return data


def load_progress(path, user_id):
    p = Path(path)
    if not p.exists():
        return {"user_id": user_id, "records": {}, "recorded_practices": {}}
    data = json.loads(p.read_text(encoding="utf-8"))
    data.setdefault("user_id", user_id)
    data.setdefault("records", {})
    data.setdefault("recorded_practices", {})
    return data


def save_progress(path, data):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def add_done(progress, question_id, practice_id, at):
    """给一道题记一次完成；带 practice_id 时同一轮练习只记一次。"""
    recorded = progress["recorded_practices"]
    if practice_id and practice_id in recorded:
        return False
    rec = progress["records"].get(question_id)
    if rec is None:
        rec = {"attempts": 0, "first_done_at": at}
        progress["records"][question_id] = rec
    rec["attempts"] += 1
    rec["last_done_at"] = at
    rec["last_practice_id"] = practice_id or ""
    if practice_id:
        recorded[practice_id] = {"question_id": question_id, "done_at": at}
    return True


def summary(bank, progress):
    records = progress["records"]
    done_ids = [q["question_id"] for q in bank if q["question_id"] in records]
    by_type = Counter()
    by_type_done = Counter()
    by_subject = Counter()
    by_subject_done = Counter()
    for q in bank:
        t = q.get("type", "未知")
        s = q.get("topic", "").split(" > ")[0] or "未知"
        by_type[t] += 1
        by_subject[s] += 1
        if q["question_id"] in records:
            by_type_done[t] += 1
            by_subject_done[s] += 1
    attempts = Counter(records[qid]["attempts"] for qid in done_ids)
    return {
        "total": len(bank),
        "done": len(done_ids),
        "undone": len(bank) - len(done_ids),
        "by_type": {t: {"done": by_type_done[t], "total": n} for t, n in by_type.items()},
        "by_subject": {s: {"done": by_subject_done[s], "total": n} for s, n in by_subject.items()},
        "attempts_distribution": {str(k): attempts[k] for k in sorted(attempts)},
    }


def cmd_done(args, bank, progress):
    ids = {q["question_id"] for q in bank}
    if args.question_id not in ids:
        raise SystemExit(f"题库里没有题号 {args.question_id}")
    at = args.at or now_iso()
    if not add_done(progress, args.question_id, args.practice, at):
        print(f"{args.practice} 已经记过，跳过")
        return
    save_progress(args.progress, progress)
    rec = progress["records"][args.question_id]
    print(f"{args.question_id} 已记一次，共 {rec['attempts']} 次（最近：{at}）")


def cmd_stats(args, bank, progress):
    s = summary(bank, progress)
    print(f"共 {s['total']} 题：已做 {s['done']}，未做 {s['undone']}")
    print("\n按题型：")
    for t, v in s["by_type"].items():
        print(f"  {t}：已做 {v['done']} / {v['total']}")
    print("\n按科目：")
    for sub, v in s["by_subject"].items():
        print(f"  {sub}：已做 {v['done']} / {v['total']}")
    print("\n做题次数分布：")
    if s["attempts_distribution"]:
        for k, n in s["attempts_distribution"].items():
            print(f"  做过 {k} 次：{n} 题")
    else:
        print("  还没有做题记录")
    recent = sorted(progress["records"].items(), key=lambda kv: kv[1].get("last_done_at", ""), reverse=True)[:5]
    if recent:
        print("\n最近做过：")
        for qid, rec in recent:
            print(f"  {qid}：{rec['attempts']} 次，最近 {rec['last_done_at']}，练习 {rec.get('last_practice_id') or '-'}")


def cmd_list(args, bank, progress):
    records = progress["records"]
    rows = []
    for q in bank:
        rec = records.get(q["question_id"])
        if args.status == "undone" and rec:
            continue
        if args.status == "done" and not rec:
            continue
        mark = f"已做 {rec['attempts']} 次，最近 {rec['last_done_at']}" if rec else "未做"
        rows.append(f"{q['question_id']}  [{q.get('type', '')}] {mark}\t{q.get('topic', '')}")
    print("\n".join(rows))
    print(f"\n共 {len(rows)} 题")


def cmd_export(args, bank, progress):
    s = summary(bank, progress)
    questions = []
    for q in bank:
        rec = progress["records"].get(q["question_id"])
        item = dict(q)
        item["progress"] = rec if rec else None
        questions.append(item)
    out = {
        "user_id": progress["user_id"],
        "generated_at": now_iso(),
        "summary": s,
        "questions": questions,
    }
    p = Path(args.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已导出 {len(questions)} 题到 {p}")


def sync_from_db(db_path, bank, progress, quiet=False):
    """扫描 D 后端 SQLite 里 stage='complete' 的练习，把没记过的自动记进用户记录。"""
    db = Path(db_path)
    if not db.is_file():
        raise FileNotFoundError(f"找不到练习数据库：{db}")
    ids = {q["question_id"] for q in bank}
    conn = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=5)
    try:
        rows = conn.execute(
            "SELECT id, question, updated_at FROM practice WHERE stage = 'complete' ORDER BY updated_at"
        ).fetchall()
    finally:
        conn.close()
    added = 0
    for pid, question_json, updated_at in rows:
        if pid in progress["recorded_practices"]:
            continue
        try:
            q = json.loads(question_json)
        except Exception:
            continue
        qid = q.get("question_id") if isinstance(q, dict) else None
        if qid not in ids:
            continue
        at = datetime.fromtimestamp(updated_at).astimezone().isoformat(timespec="seconds")
        if add_done(progress, qid, pid, at):
            added += 1
            if not quiet:
                print(f"记入 {qid}（练习 {pid}，完成于 {at}）")
    if added:
        save_progress(progress["_path"], progress)
    if not quiet:
        print(f"本次新增 {added} 条；共扫描 {len(rows)} 轮已完成练习")
    return added


def cmd_sync(args, bank, progress):
    progress["_path"] = args.progress
    try:
        sync_from_db(args.db, bank, progress)
    except (FileNotFoundError, sqlite3.Error) as error:
        raise SystemExit(f"同步失败：{error}")


def cmd_watch(args, bank, progress):
    progress["_path"] = args.progress
    print(f"开始监听 {args.db}，每 {args.interval} 秒检查一次；按 Ctrl+C 停止")
    try:
        while True:
            try:
                added = sync_from_db(args.db, bank, progress, quiet=True)
                if added:
                    print(f"[{now_iso()}] 新增记录 {added} 条")
            except (FileNotFoundError, sqlite3.Error) as error:
                print(f"[{now_iso()}] 暂时读不到数据库：{error}")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n已停止监听")


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = argparse.ArgumentParser(description="用户题库记录与进度统计")
    parser.add_argument("--bank", default=str(DEFAULT_BANK), help="原题库 JSON 路径（只读）")
    parser.add_argument("--progress", default=str(DEFAULT_PROGRESS), help="本机做题记录 JSON 路径")
    parser.add_argument("--user", default="local-user", help="用户 ID，仅新建记录文件时写入")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_done = sub.add_parser("done", help="手动记一次完成一轮练习")
    p_done.add_argument("question_id")
    p_done.add_argument("--practice", default="", help="练习 ID；同一练习重复记会自动跳过")
    p_done.add_argument("--at", default="", help="完成时间（ISO），默认当前时间")

    sub.add_parser("stats", help="查看进度统计")

    p_list = sub.add_parser("list", help="列出题目")
    p_list.add_argument("--status", choices=["all", "done", "undone"], default="all")

    p_export = sub.add_parser("export", help="导出用户题库（原题 + progress 字段）")
    p_export.add_argument("--out", required=True)

    p_sync = sub.add_parser("sync", help="从 D 后端 SQLite 自动补齐已完成的练习记录")
    p_sync.add_argument("--db", required=True, help="练习数据库路径，如 .local-studio/practice.sqlite3")

    p_watch = sub.add_parser("watch", help="持续监听练习数据库，每完成一轮自动记入")
    p_watch.add_argument("--db", required=True, help="练习数据库路径，如 .local-studio/practice.sqlite3")
    p_watch.add_argument("--interval", type=float, default=5.0, help="检查间隔（秒），默认 5")

    args = parser.parse_args()
    bank = load_bank(args.bank)
    progress = load_progress(args.progress, args.user)
    handlers = {
        "done": cmd_done, "stats": cmd_stats, "list": cmd_list, "export": cmd_export,
        "sync": cmd_sync, "watch": cmd_watch,
    }
    handlers[args.cmd](args, bank, progress)


if __name__ == "__main__":
    main()
