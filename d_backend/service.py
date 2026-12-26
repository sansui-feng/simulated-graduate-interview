"""Practice state, persistence, and replaceable model/retrieval boundaries."""
import json
import random
import sqlite3
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager
from pathlib import Path

from .question_bank import PUBLIC_FIELDS, load_questions

MAX_ANSWER = 8000


class ProviderFailure(Exception):
    def __init__(self, code):
        self.code = code


class Problem(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


class DemoProvider:
    """Synthetic values only. Not an assessment of the student's ability."""

    def __init__(self, fail_stage_once=None):
        self.fail_stage_once = fail_stage_once
        self.lock = threading.Lock()

    def generate(self, context):
        stage = context["stage"]
        with self.lock:
            fail = self.fail_stage_once == stage
            if fail:
                self.fail_stage_once = None
        if fail:
            raise TimeoutError("Configured simulated timeout")
        # Explicit demonstration branch; not a real model, scoring, or analysis.
        english = context["question"].get("language") == "en"
        if stage == "initial":
            text = ("[Demo] What assumption or evidence supports your main point?" if english
                    else "【演示追问】你的主要判断依赖什么条件或证据？")
            return {"followup": text, "citation_ids": []}
        if english:
            return {
                "feedback": "[Demo] Compare your original answer and revision. This is not a grade.",
                "gap": "[Demo] Check your reasoning, assumptions and evidence.",
                "citation_ids": [],
            }
        return {
            "feedback": "【演示反馈】此处用于展示初答、追问与重答的复盘，不评定正确性或成绩。",
            "gap": "【演示补差】请核对每一步传导及结论成立的条件。未查到依据时，不生成出处。",
            "citation_ids": [],
        }


def demo_retrieval(context, rules):
    """No materials claimed as evidence in demo mode."""
    return {"status": "not_found", "hits": [], "gap": "本地演示未接真实检索，暂无可引用来源。", "error": None}


class PracticeService:
    def __init__(self, db, provider=None, retrieve=None, rules=None, questions=None, timeout=8):
        self.db = Path(db)
        self.db.parent.mkdir(parents=True, exist_ok=True)
        self.provider = provider if provider is not None else DemoProvider()
        self.provider_mode = getattr(self.provider, "mode", "demo" if isinstance(self.provider, DemoProvider) else "custom")
        self.coach_info = {"mode": self.provider_mode, "model": getattr(self.provider, "model", None), "rules": getattr(self.provider, "rules_id", None)}
        if self.provider_mode=="compatible":
            self.coach_info.update(wire=getattr(self.provider,"wire","chat"),reasoning_effort=getattr(self.provider,"effort",""))
        self.retrieve = retrieve if retrieve is not None else demo_retrieval
        self.rules = rules if rules is not None else {"id": "demo-rules-v1", "stage_limit": 1}
        self.questions = load_questions() if questions is None else questions
        if not self.questions or any(
            not isinstance(q, dict)
            or not all(isinstance(q.get(k), str) and q[k].strip() for k in ("question_id", "type", "topic", "stem", "source"))
            or not isinstance(q.get("material", ""), str)
            or q.get("language", "zh") not in ("zh", "en")
            for q in self.questions
        ):
            raise ValueError("题库须包含 A 契约中的七个题面字段")
        self.timeout = timeout
        self.max_jobs = 4
        self.pool = ThreadPoolExecutor(max_workers=self.max_jobs, thread_name_prefix="practice-provider")
        # One local server per DB. A live worker owns its attempt even after the HTTP wait expires.
        self.active = set()
        self.active_lock = threading.Lock()
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""CREATE TABLE IF NOT EXISTS practice (
                id TEXT PRIMARY KEY, request_id TEXT UNIQUE, question TEXT NOT NULL,
                stage TEXT NOT NULL, initial_answer TEXT, revised_answer TEXT,
                followup TEXT, feedback TEXT, gap TEXT,
                initial_evidence TEXT, revision_evidence TEXT,
                attempt TEXT, lease_until REAL, error TEXT,
                created_at REAL NOT NULL, updated_at REAL NOT NULL
            )""")

            cols = {r[1] for r in conn.execute("PRAGMA table_info(practice)")}
            for col in ("creation_provider", "initial_provider", "revision_provider","interview_track"):
                if col not in cols:
                    conn.execute("ALTER TABLE practice ADD COLUMN "+col+" TEXT")
            conn.execute("""CREATE TABLE IF NOT EXISTS coach_attempt (
                token TEXT PRIMARY KEY, practice_id TEXT NOT NULL, stage TEXT NOT NULL,
                provider TEXT NOT NULL, outcome TEXT NOT NULL, started REAL NOT NULL, ended REAL)""")

    def close(self):
        self.pool.shutdown(wait=True)

    @contextmanager
    def connect(self, immediate=False):
        conn = sqlite3.connect(self.db, timeout=5)
        conn.row_factory = sqlite3.Row
        try:
            if immediate:
                conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def read(conn, pid):
        row = conn.execute("SELECT * FROM practice WHERE id = ?", (pid,)).fetchone()
        if row is None:
            raise Problem(404, "practice_not_found", "没有这轮练习。")
        return row

    def get(self, pid):
        with self.connect(immediate=True) as conn:
            return self.view(self.expire(conn, self.read(conn, pid)))

    def create(self, request_id=None):
        with self.connect(immediate=True) as conn:
            if request_id is not None:
                row = conn.execute("SELECT * FROM practice WHERE request_id = ?", (request_id,)).fetchone()
                if row is not None:
                    return 200, self.view(self.expire(conn, row))
            pid = uuid.uuid4().hex
            # Always save the presented snapshot; do not serialize private rubric/answer keys.
            picked = random.choice(self.questions)
            question = json.dumps({k: picked.get(k, {"language": "zh", "material": ""}.get(k)) for k in PUBLIC_FIELDS}, ensure_ascii=False)
            now = time.time()
            conn.execute("INSERT INTO practice (id,request_id,question,stage,created_at,updated_at) VALUES (?,?,?,'awaiting_initial',?,?)",
                         (pid, request_id, question, now, now))
            conn.execute("UPDATE practice SET creation_provider=? WHERE id=?", (json.dumps(self.coach_info), pid))
            return 201, self.view(self.read(conn, pid))

    def expire(self, conn, row):
        if row["stage"].endswith("_running") and row["lease_until"] <= time.time():
            with self.active_lock:
                if row["attempt"] in self.active:
                    return row
            conn.execute("UPDATE practice SET stage=?, attempt=NULL,lease_until=NULL,error=?,updated_at=? WHERE id=?",
                         (row["stage"].replace("_running", "_failed"), "generation_interrupted", time.time(), row["id"]))
            conn.execute("UPDATE coach_attempt SET outcome='interrupted',ended=? WHERE token=?", (time.time(),row["attempt"]))
            return self.read(conn, row["id"])
        return row

    def submit(self, pid, stage, answer=None, retry=False):
        col = "initial_answer" if stage == "initial" else "revised_answer"
        awaiting = "awaiting_initial" if stage == "initial" else "awaiting_revision"
        with self.connect(immediate=True) as conn:
            row = self.expire(conn, self.read(conn, pid))
            previous = row[col]
            if previous is not None and answer is not None and previous != answer:
                raise Problem(409, "answer_locked", "已保存的作答不可改写；如需另答请重新抽题。")
            if previous is not None:
                if row["stage"] == stage + "_failed" and retry:
                    answer = previous
                else:
                    return (202 if row["stage"].endswith("_running") else 200), self.view(row)
            elif retry or row["stage"] != awaiting:
                raise Problem(409, "stage_conflict", "这一步未就绪；请查看练习后按下一步操作。")
            if answer is None:
                raise Problem(400, "answer_required", "请先提交本次作答。")
            token = uuid.uuid4().hex
            now = time.time()
            # This write commits before any dependency or model call.
            conn.execute(f"UPDATE practice SET {col}=?, stage=?,attempt=?,lease_until=?,error=NULL,updated_at=? WHERE id=?",
                         (answer, stage + "_running", token, now + max(30, self.timeout * 3), now, pid))
            conn.execute(f"UPDATE practice SET {stage}_provider=? WHERE id=?",(json.dumps(self.coach_info),pid))
            conn.execute("INSERT INTO coach_attempt VALUES(?,?,?,?,?,?,NULL)",(token,pid,stage,json.dumps(self.coach_info),"running",now))
            row = self.read(conn, pid)
        ctx = {
            "stage": stage, "practice_id": pid, "interview_track":row["interview_track"], "question": json.loads(row["question"]),
            "initial_answer": row["initial_answer"], "followup": row["followup"], "revised_answer": row["revised_answer"],
            "prior_evidence": json.loads(row["initial_evidence"]) if row["initial_evidence"] else None,
            "rules": self.rules,
            # The submitted text is immutable. Reuse this key across explicit retries and restarts.
            "idempotency_key": f"practice-{pid}-{stage}",
        }
        with self.active_lock:
            busy = len(self.active) >= self.max_jobs
            if not busy:
                self.active.add(token)
        if busy:
            return self._finish(pid, stage, token, {"error": "provider_busy"})
        try:
            future = self.pool.submit(self._run_attempt, ctx, token)
        except RuntimeError:  # Shutdown raced with the accepted submission.
            self._release(token)
            return self._finish(pid, stage, token, {"error": "provider_busy"})
        # The HTTP deadline controls only this response. Only the worker commits its outcome.
        done, _ = wait([future], timeout=self.timeout)
        if done:
            return future.result()
        state = self.get(pid)
        return (202 if state["status"] == "waiting" else 200), state

    def _release(self, token):
        with self.active_lock:
            self.active.discard(token)

    def _run_attempt(self, ctx, token):
        try:
            try:
                result = self._generate(ctx)
            except ProviderFailure as exc:
                result = {"error": exc.code}
            except TimeoutError:
                result = {"error": "provider_timeout"}
            except Exception:
                # Never persist provider exception text, which may include private inputs.
                result = {"error": "provider_error"}
            return self._finish(ctx["practice_id"], ctx["stage"], token, result)
        finally:
            self._release(token)

    def _finish(self, pid, stage, token, result):
        with self.connect(immediate=True) as conn:
            row = self.read(conn, pid)
            if row["attempt"] != token or row["stage"] != stage + "_running":
                return (202 if row["stage"].endswith("_running") else 200), self.view(row)
            conn.execute("UPDATE coach_attempt SET outcome=?,ended=? WHERE token=?",(result.get("error","success"),time.time(),token))
            if "error" in result:
                conn.execute("UPDATE practice SET stage=?,attempt=NULL,lease_until=NULL,error=?,updated_at=? WHERE id=?",
                             (stage + "_failed", result["error"], time.time(), pid))
            elif stage == "initial":
                conn.execute("""UPDATE practice SET stage='awaiting_revision',followup=?,initial_evidence=?,
                             attempt=NULL,lease_until=NULL,updated_at=? WHERE id=?""",
                             (result["followup"], json.dumps(result["evidence"], ensure_ascii=False), time.time(), pid))
            else:
                conn.execute("""UPDATE practice SET stage='complete',feedback=?,gap=?,revision_evidence=?,
                             attempt=NULL,lease_until=NULL,updated_at=? WHERE id=?""",
                             (result["feedback"], result["gap"], json.dumps(result["evidence"], ensure_ascii=False), time.time(), pid))
            return 200, self.view(self.read(conn, pid))

    def _generate(self, ctx):
        track=ctx.get("interview_track")
        track_packet=None
        if track in ("professional","academic") and ctx["stage"]=="revision":
            from .track_bridge import packet, blend
            track_packet=packet(ctx)
            ctx={**ctx,"track_packet":track_packet}
            # Use curated evidence first. Subject-specific live lookup remains available on other questions.
            retrieval=blend(ctx,self.retrieve,self.rules)
        else:
            retrieval = self.retrieve(ctx, self.rules)
        status = retrieval["status"]
        if status not in {"found", "not_found", "error", "skipped"}:
            raise ValueError("invalid retrieval status")
        allowed = {}
        if status == "found":
            for i, hit in enumerate(retrieval["hits"], 1):
                if (not isinstance(hit, dict) or not isinstance(hit.get("id"), str) or not hit["id"].strip()
                        or not isinstance(hit.get("text"), str) or not hit["text"].strip()
                        or not isinstance(hit.get("source"), dict)
                        or not isinstance(hit["source"].get("title"), str) or not hit["source"]["title"].strip()):
                    continue
                citation_id = f"{ctx['stage']}-{i}"
                allowed[citation_id] = {
                    "id": citation_id, "source_hit_id": hit.get("id"), "snippet": hit["text"],
                    "supports": hit.get("supports"), "citation": hit["source"],
                }
                if "text_kind" in hit:
                    allowed[citation_id]["text_kind"] = hit["text_kind"]
            if not allowed:
                status = "error"
        gap = retrieval.get("gap")
        if status == "error" and not gap:
            gap = "检索未能提供可核验的资料。"
        evidence = {"status": status, "gap": gap}
        for field in ("evidence_gaps", "pending_review_count", "queries", "strategy", "used"):
            if field in retrieval:
                evidence[field] = retrieval[field]
        if status == "error" and isinstance(retrieval.get("error"), dict):
            evidence["error"] = {"code": retrieval["error"].get("code", "retrieval_unavailable")}
        provider_result = self.provider.generate({
            **ctx, "retrieval": {**evidence, "hits": list(allowed.values())}
        })
        required = ("followup",) if ctx["stage"] == "initial" else ("feedback", "gap")
        result = {}
        for k in required:
            value = provider_result[k]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"invalid {k}")
            result[k] = value
        used = provider_result.get("citation_ids", [])
        prior = {v["id"]: v for v in (ctx["prior_evidence"] or {}).get("sources", [])}
        verifiable = {**prior, **allowed}
        if not isinstance(used, list) or any(not isinstance(v, str) or v not in verifiable for v in used):
            raise ValueError("provider references unsupported sources")
        from .coach_contract import excerpt, to_evidence
        quotes = provider_result.get("citation_quotes", {})
        sources = []
        for key in dict.fromkeys(used):
            source = dict(verifiable[key])
            if key in quotes and excerpt(quotes[key], source["snippet"]):
                source["grounded_quote"] = quotes[key]
            sources.append(source)
        result["evidence"] = {**evidence, "sources": sources}
        if track_packet and ctx["stage"]=="revision":
            summary={**track_packet}
            if not summary.get("sources") and ctx["stage"]=="revision":
                cards=[]
                for h in sources:
                    cit=h.get("citation") or {}
                    typ=cit.get("type")
                    if typ not in ("textbook","data","news","announcement"):continue
                    loc=cit.get("locator") or ""
                    pg=cit.get("pdf_pages") or []
                    if isinstance(pg,list) and pg:loc+=" / PDF "+"–".join(map(str,dict.fromkeys(pg)))
                    cards.append({"kind":typ,"title":cit.get("title"),"locator":loc,"path":cit.get("path"),
                                  "url":(cit.get("urls") or [""])[0],"excerpt":h.get("snippet"),
                                  "claim":h.get("supports") or "本轮实际命中的本地资料片段。",
                                  "limitation":"题目教学参考与资料本身不同；不据资料断定模拟事件实际发生。",
                                  "verification":"original_pdf_checked" if cit.get("pdf_verified") else ("local_transcript_checked" if typ=="textbook" else "source_checked")})
                summary["sources"]=cards
                if not cards and gap:
                    summary["source_gaps"]=list(dict.fromkeys((summary.get("source_gaps") or [])+[gap]))
            override=provider_result.get("track_improvement_task")
            if not override and isinstance(provider_result.get("coach"),dict):
                job=provider_result["coach"].get("improvement_task") or {}
                if isinstance(job,dict):
                    override="；".join(str(job.get(k)) for k in ("task","done_when") if job.get(k))
            if override: summary["improvement_task"]=override
            summary["stage"]=ctx["stage"]
            result["evidence"]["track_review"]=summary
        if "coach" in provider_result:
            detail = dict(provider_result["coach"])
            detail["evidence"] = [to_evidence(hit, hit["grounded_quote"]) for hit in sources if "grounded_quote" in hit]
            detail["retrieval_gap"] = detail.get("retrieval_gap") or evidence["gap"] or ""
            result["evidence"]["coach"] = detail
            if not result["evidence"].get("gap") and detail.get("retrieval_gap"):
                result["evidence"]["gap"] = detail["retrieval_gap"]
        if self.provider_mode == "compatible" and not used and result["evidence"]["status"] != "skipped" and not result["evidence"].get("gap"):
            result["evidence"]["gap"] = "本步没有采用可核验的片段；教练提示不是已核实的外部证据。"
        return result

    def view(self, row):
        stage = row["stage"]
        next_actions = {
            "awaiting_initial": "submit_initial",
            "awaiting_revision": "submit_revision",
            "initial_running": "review",
            "revision_running": "review",
            "initial_failed": "retry_initial",
            "revision_failed": "retry_revision",
            "complete": "review",
        }
        provenance={k:(json.loads(row[k+"_provider"]) if row[k+"_provider"] else None) for k in ("initial","revision")}
        # An old stored answer without a recorded provider must remain unknown.
        for k,a in (("initial","initial_answer"),("revision","revised_answer")):
            if row[a] and not provenance[k]: provenance[k]={"mode":"unknown","model":None}
        modes={v["mode"] for v in provenance.values() if v}
        mode=(next(iter(modes)) if len(modes)==1 else "mixed") if modes else (json.loads(row["creation_provider"])["mode"] if row["creation_provider"] else "unknown")
        return {
            "id": row["id"], "stage": stage,
            "interview_track":row["interview_track"],
            "track_review": (json.loads(row["revision_evidence"]).get("track_review") if row["revision_evidence"] else None),
            "status": ("failed" if stage.endswith("_failed") else "waiting" if stage.endswith("_running") else "success"),
            "retryable": stage.endswith("_failed"),
            "next_action": next_actions[stage],
            "mode": mode, "provider_provenance":provenance,
            "question": json.loads(row["question"]),
            "initial_answer": row["initial_answer"], "followup": row["followup"],
            "revised_answer": row["revised_answer"], "feedback": row["feedback"], "gap": row["gap"],
            "evidence": {
                "initial": json.loads(row["initial_evidence"]) if row["initial_evidence"] else None,
                "revision": json.loads(row["revision_evidence"]) if row["revision_evidence"] else None,
            },
            "generation_error": ({"code": row["error"], "message": {
                "provider_auth":"模型服务拒绝认证。请在终端重新启动并核对自己的 Key，作答已保存。",
                "provider_limit":"模型额度不足或请求过于频繁。请检查额度后再重试，作答已保存。",
                "provider_timeout":"模型服务响应超时，作答已保存。请确认服务状态后再重试。",
                "provider_format":"模型返回的内容不符合陪练格式，已保存作答，可重试。",
            }.get(row["error"],"生成没有完成，已保存作答，可以原地重试。")} if row["error"] else None),
        }
