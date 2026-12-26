import json
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from d_backend.server import ApiServer, BASE
from d_backend.service import DemoProvider, PracticeService

INITIAL = "政府支出增大，产出和利率上升，但我还没说明投资渠道。"
REVISED = "货币供给不变时利率上升，利率敏感的私人投资可能被部分挤出。"


def request(url, path, data=None, headers=None):
    req = Request(url + path, data=json.dumps(data, ensure_ascii=False).encode() if data is not None else None,
                  headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urlopen(req, timeout=4) as resp:
            return resp.status, json.load(resp)
    except HTTPError as e:
        with e:
            return e.code, json.load(e)


class Provider(DemoProvider):
    def __init__(self, fail_stage_once=None):
        super().__init__(fail_stage_once)
        self.calls = 0

    def generate(self, context):
        self.calls += 1
        return super().generate(context)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "test.sqlite3"

    def start(self, provider=None, retrieve=None, timeout=0.18, questions=None):
        service = PracticeService(self.db, provider=provider, retrieve=retrieve, timeout=timeout, questions=questions)
        server = ApiServer(0, service)
        thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.02), daemon=True)
        thread.start()
        self.url = f"http://127.0.0.1:{server.server_port}"
        self.addCleanup(service.close)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return service

    def post(self, path, payload):
        return request(self.url, BASE + path, payload)

    def get(self, path):
        return request(self.url, BASE + path)

    def practice(self):
        status, result = self.post("", {})
        self.assertEqual(status, 201)
        return "/" + result["id"]

    def test_complete_round_and_no_early_answer(self):
        question = {"question_id": "Q001-DEMO", "type": "经典模型", "topic": "利率", "stem": "自拟模拟题",
                    "source": "原创", "answer_key": "PRIVATE-RUBRIC", "rubric": "PRIVATE-RUBRIC"}
        self.start(questions=[question])
        path = self.practice()
        _, draw = self.get(path)
        self.assertNotIn("PRIVATE-RUBRIC", json.dumps(draw))
        self.assertIsNone(draw["followup"])
        status, first = self.post(path + "/initial", {"answer": INITIAL})
        self.assertEqual(status, 200)
        self.assertEqual(first["stage"], "awaiting_revision")
        self.assertEqual(first["initial_answer"], INITIAL)
        self.assertTrue(first["followup"])
        _, final = self.post(path + "/revision", {"answer": REVISED})
        self.assertEqual(final["stage"], "complete")
        self.assertEqual(final["revised_answer"], REVISED)
        self.assertEqual(final, self.get(path)[1])

    def test_initial_timeout_refresh_explicit_same_record_retry(self):
        provider = Provider("initial")
        self.start(provider=provider)
        path = self.practice()
        _, failed = self.post(path + "/initial", {"answer": INITIAL})
        self.assertEqual(failed["generation_error"]["code"], "provider_timeout")
        self.assertTrue(failed["retryable"])
        self.assertEqual(failed, self.get(path)[1])
        self.assertEqual(failed["initial_answer"], INITIAL)
        self.assertIsNone(failed["followup"])
        self.assertEqual(self.post(path + "/initial", {"answer": INITIAL})[1], failed)
        self.assertEqual(provider.calls, 1)
        _, recovered = self.post(path + "/initial", {"retry": True})
        self.assertEqual(recovered["id"], failed["id"])
        self.assertEqual(recovered["initial_answer"], INITIAL)
        self.assertEqual(recovered["stage"], "awaiting_revision")
        self.assertEqual(provider.calls, 2)

    def test_revision_timeout_and_retry_has_single_followup(self):
        provider = Provider("revision")
        self.start(provider=provider)
        path = self.practice()
        _, first = self.post(path + "/initial", {"answer": INITIAL})
        _, failed = self.post(path + "/revision", {"answer": REVISED})
        self.assertEqual(failed["stage"], "revision_failed")
        self.assertEqual(self.get(path)[1]["revised_answer"], REVISED)
        _, recovered = self.post(path + "/revision", {"retry": True})
        self.assertEqual(recovered["stage"], "complete")
        self.assertEqual(recovered["followup"], first["followup"])
        self.assertEqual(self.post(path + "/revision", {"retry": True})[1], recovered)
        self.assertEqual(provider.calls, 3)

    def test_repeated_submission_cannot_overwrite(self):
        provider = Provider()
        self.start(provider=provider)
        path = self.practice()
        _, first = self.post(path + "/initial", {"answer": INITIAL})
        self.assertEqual(self.post(path + "/initial", {"answer": INITIAL})[1], first)
        status, rejected = self.post(path + "/initial", {"answer": "不能替换"})
        self.assertEqual(status, 409)
        self.assertEqual(rejected["error"]["code"], "answer_locked")
        self.assertEqual(self.get(path)[1]["initial_answer"], INITIAL)
        self.assertEqual(provider.calls, 1)

    def test_duplicate_draw_request(self):
        self.start()
        payload = {"client_request_id": "repeat-draw-a"}
        status, first = self.post("", payload)
        self.assertEqual(status, 201)
        status, same = self.post("", payload)
        self.assertEqual(status, 200)
        self.assertEqual(same["id"], first["id"])

    def test_retrieval_miss_no_citation(self):
        self.start()
        path = self.practice()
        self.post(path + "/initial", {"answer": INITIAL})
        _, result = self.post(path + "/revision", {"answer": REVISED})
        evidence = result["evidence"]["revision"]
        self.assertEqual(evidence["status"], "not_found")
        self.assertEqual(evidence["sources"], [])
        self.assertTrue(evidence["gap"])

    def test_c_contract_and_source_snapshot(self):
        class SourceProvider(DemoProvider):
            def generate(self, ctx):
                value = super().generate(ctx)
                value["citation_ids"] = [ctx["retrieval"]["hits"][0]["id"]]
                return value

        def retrieve(ctx, rules):
            return {"status": "found", "gap": None, "hits": [
                {"id": "example", "text": "自拟片段", "supports": "仅模拟命中", "source": {"title": "合成夹具", "locator": "第1段"}}
            ]}
        self.start(provider=SourceProvider(), retrieve=retrieve)
        path = self.practice()
        _, first = self.post(path + "/initial", {"answer": INITIAL})
        cite = first["evidence"]["initial"]["sources"][0]
        self.assertEqual(cite["citation"]["title"], "合成夹具")
        self.assertEqual(cite["source_hit_id"], "example")
        self.assertEqual(first, self.get(path)[1])

    def test_fabricated_citation_rejected(self):
        class BadProvider(DemoProvider):
            def generate(self, ctx):
                return {"followup": "演示", "citation_ids": ["nonexistent"]}

        self.start(provider=BadProvider())
        path = self.practice()
        _, state = self.post(path + "/initial", {"answer": INITIAL})
        self.assertEqual(state["stage"], "initial_failed")
        self.assertEqual(state["generation_error"]["code"], "provider_error")
        self.assertIsNone(state["followup"])

    def test_concurrent_submission_keeps_one_generation(self):
        entered, release = threading.Event(), threading.Event()

        class WaitProvider(Provider):
            def generate(self, ctx):
                entered.set()
                release.wait(3)
                return super().generate(ctx)

        p = WaitProvider()
        self.start(provider=p, timeout=2)
        path = self.practice()
        outputs = []
        t = threading.Thread(target=lambda: outputs.append(self.post(path + "/initial", {"answer": INITIAL})))
        t.start()
        try:
            self.assertTrue(entered.wait(1))
            status, waiting = self.post(path + "/initial", {"answer": INITIAL})
            self.assertEqual(status, 202)
            self.assertEqual(waiting["initial_answer"], INITIAL)
            self.assertEqual(waiting["status"], "waiting")
            self.assertEqual(self.get(path)[1]["stage"], "initial_running")
        finally:
            release.set()
            t.join(timeout=3)
        self.assertEqual(len(outputs), 1)
        self.assertEqual(p.calls, 1)
        self.assertEqual(outputs[0][1]["stage"], "awaiting_revision")

    def wait_for_stage(self, path, stage):
        deadline = time.monotonic() + 3
        while True:
            code, state = self.get(path)
            self.assertEqual(code, 200)
            if state["stage"] == stage:
                return state
            self.assertLess(time.monotonic(), deadline, state)
            time.sleep(0.01)

    def test_slow_initial_stays_single_even_after_lease_and_http_deadline(self):
        entered, release = threading.Event(), threading.Event()

        class Slow(Provider):
            def generate(self, ctx):
                result = super().generate(ctx)
                entered.set()
                release.wait(4)
                return result

        provider = Slow()
        service = self.start(provider=provider, timeout=0.1)
        path = self.practice()
        try:
            status, state = self.post(path + "/initial", {"answer": INITIAL})
            self.assertTrue(entered.wait(1))
            self.assertEqual((status, state["stage"], state["status"]), (202, "initial_running", "waiting"))
            self.assertFalse(state["retryable"])
            self.assertIsNone(state["generation_error"])
            with service.connect(immediate=True) as conn:
                conn.execute("UPDATE practice SET lease_until=0 WHERE id=?", (path[1:],))
            self.assertEqual(self.get(path), (200, state))
            for body in ({"retry": True}, {"answer": INITIAL}, {"retry": True}):
                self.assertEqual(self.post(path + "/initial", body), (202, state))
            self.assertEqual(provider.calls, 1)
        finally:
            release.set()
        done = self.wait_for_stage(path, "awaiting_revision")
        self.assertEqual(done["initial_answer"], INITIAL)
        self.assertTrue(done["followup"])
        self.assertEqual(self.post(path + "/initial", {"retry": True}), (200, done))
        self.assertEqual(provider.calls, 1)

    def test_background_revision_timeout_requires_explicit_retry(self):
        release = threading.Event()
        keys = []

        class SlowFailure(DemoProvider):
            def generate(self, ctx):
                keys.append(ctx["idempotency_key"])
                if ctx["stage"] == "revision" and len(keys) == 2:
                    release.wait(4)
                    raise TimeoutError("demo")
                return super().generate(ctx)

        self.start(provider=SlowFailure(), timeout=0.15)
        path = self.practice()
        first = self.post(path + "/initial", {"answer": INITIAL})[1]
        try:
            code, state = self.post(path + "/revision", {"answer": REVISED})
            self.assertEqual((code, state["stage"]), (202, "revision_running"))
            self.assertEqual(state["revised_answer"], REVISED)
            self.assertEqual(self.post(path + "/revision", {"retry": True}), (202, state))
        finally:
            release.set()
        failed = self.wait_for_stage(path, "revision_failed")
        self.assertTrue(failed["retryable"])
        self.assertEqual(failed["generation_error"]["code"], "provider_timeout")
        self.assertEqual(self.post(path + "/revision", {"answer": REVISED}), (200, failed))
        self.assertEqual(len(keys), 2)
        code, done = self.post(path + "/revision", {"retry": True})
        self.assertEqual((code, done["stage"]), (200, "complete"))
        self.assertEqual((done["initial_answer"], done["revised_answer"]), (INITIAL, REVISED))
        self.assertEqual(done["followup"], first["followup"])
        self.assertEqual(self.get(path), (200, done))
        self.assertEqual(len(keys), 3)
        self.assertEqual(keys[1], keys[2])
        self.assertNotEqual(keys[0], keys[1])

    def test_disconnect_then_concurrent_retries(self):
        entered, release = threading.Event(), threading.Event()

        class Slow(Provider):
            def generate(self, ctx):
                result = super().generate(ctx)
                entered.set()
                release.wait(5)
                return result

        provider = Slow()
        self.start(provider=provider, timeout=0.2)
        path = self.practice()
        conn = HTTPConnection(self.url.split("//")[1], timeout=3)
        try:
            conn.request("POST", BASE + path + "/initial", json.dumps({"answer": INITIAL}),
                         {"Content-Type": "application/json"})
            self.assertTrue(entered.wait(1))
            conn.close()  # Client disappears before reading any response.
            state = self.get(path)[1]
            self.assertEqual(state["initial_answer"], INITIAL)
            self.assertEqual(state["status"], "waiting")
            with ThreadPoolExecutor(max_workers=4) as clients:
                bodies = [{"retry": True}, {"answer": INITIAL}] * 8
                replies = list(clients.map(lambda body: self.post(path + "/initial", body), bodies))
            self.assertEqual(replies, [(202, state)] * len(bodies))
            self.assertEqual(provider.calls, 1)
        finally:
            conn.close()
            release.set()
        done = self.wait_for_stage(path, "awaiting_revision")
        self.assertTrue(done["followup"])
        self.assertEqual(provider.calls, 1)
        self.assertEqual(done["initial_answer"], INITIAL)

    def test_full_capacity_preserves_answer_for_retry(self):
        release = threading.Event()

        class Busy(Provider):
            def generate(self, ctx):
                release.wait(5)
                return super().generate(ctx)

        provider = Busy()
        service = self.start(provider=provider, timeout=0.08)
        paths = []
        try:
            for _ in range(service.max_jobs):
                paths.append(self.practice())
                self.assertEqual(self.post(paths[-1] + "/initial", {"answer": INITIAL})[0], 202)
            extra = self.practice()
            code, failed = self.post(extra + "/initial", {"answer": INITIAL})
            self.assertEqual((code, failed["generation_error"]["code"]), (200, "provider_busy"))
            self.assertEqual(self.get(extra)[1]["initial_answer"], INITIAL)
        finally:
            release.set()
        for path in paths:
            self.wait_for_stage(path, "awaiting_revision")
        recovered = self.post(extra + "/initial", {"retry": True})[1]
        self.assertEqual(recovered["stage"], "awaiting_revision")
        self.assertEqual(provider.calls, len(paths) + 1)

    def test_stale_worker_cannot_overwrite_result(self):
        service = self.start()
        path = self.practice()
        expected = self.post(path + "/initial", {"answer": INITIAL})
        service._finish(path[1:], "initial", "old", {"followup": "过期", "evidence": {}})
        self.assertEqual(self.get(path), expected)

    def test_request_id_and_answer_limits(self):
        self.start()
        for value in (None, "short", "a" * 129, "not valid"):
            status, err = self.post("", {"client_request_id": value})
            self.assertEqual((status, err["error"]["code"]), (400, "invalid_request_id"))
        for n in (8, 128):
            self.assertEqual(self.post("", {"client_request_id": "a" * n})[0], 201)
        path = self.practice() + "/initial"
        self.assertEqual(self.post(path, {"answer": "题" * 8001})[0], 400)
        self.assertEqual(self.post(path, {"answer": "题" * 8000})[0], 200)

    def test_retrieval_hit_requires_traceable_source_id(self):
        def retrieve(ctx, rules):
            return {"status": "found", "hits": [{"text": "合成", "source": {"title": "示例"}}]}
        self.start(retrieve=retrieve)
        result = self.post(self.practice() + "/initial", {"answer": INITIAL})[1]
        evidence = result["evidence"]["initial"]
        self.assertEqual((evidence["status"], evidence["sources"]), ("error", []))

    def test_process_restart_keeps_answers_and_retry(self):
        def run(extra):
            proc = subprocess.Popen(
                [sys.executable, "-B", "-X", "utf8", "-m", "d_backend.server", "--port", "0", "--db", str(self.db), *extra],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf8",
            )
            try:
                first = proc.stdout.readline()
                self.url = re.search(r"http://127\.0\.0\.1:\d+", first).group(0)
                return proc
            except BaseException:
                self.stop_process(proc)
                raise

        one = run(["--demo-fail-once", "initial"])
        try:
            path = self.practice()
            result = self.post(path + "/initial", {"answer": INITIAL})[1]
            self.assertTrue(result["retryable"])
        finally:
            self.stop_process(one)
        two = run([])
        try:
            self.assertEqual(self.get(path)[1], result)
            status, recovered = self.post(path + "/initial", {"retry": True})
            self.assertEqual(status, 200)
            self.assertEqual(recovered["id"], result["id"])
            self.assertEqual(recovered["initial_answer"], INITIAL)
        finally:
            self.stop_process(two)

    @staticmethod
    def stop_process(proc):
        proc.terminate()
        proc.wait(timeout=5)
        proc.stdout.close()

    def test_expired_generation_lock_can_retry(self):
        service = self.start()
        path = self.practice()
        with service.connect(immediate=True) as conn:
            conn.execute("UPDATE practice SET initial_answer=?,stage='initial_running',attempt='dead',lease_until=0 WHERE id=?",
                         (INITIAL, path[1:]))
        _, failed = self.get(path)
        self.assertEqual(failed["generation_error"]["code"], "generation_interrupted")
        _, recovered = self.post(path + "/initial", {"retry": True})
        self.assertEqual(recovered["id"], failed["id"])
        self.assertEqual(recovered["stage"], "awaiting_revision")

    def test_wrong_stage_and_untrusted_origin(self):
        self.start()
        path = self.practice()
        self.assertEqual(self.post(path + "/revision", {"answer": REVISED})[0], 409)
        self.assertEqual(self.post(path + "/initial", {"answer": ""})[0], 400)
        self.assertEqual(request(self.url, BASE, {}, {"Origin": "https://example.org"})[0], 403)
        self.assertEqual(request(self.url, BASE, {}, {"Host": "example.org"})[0], 400)


if __name__ == "__main__":
    unittest.main()
