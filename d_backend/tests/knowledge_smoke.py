"""Run explicitly from project root. Read C's local files; write only a temporary DB."""
import json
from http.client import HTTPConnection
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from c_knowledge.retrieve import retrieve


def verify():
    fixtures = Path(__file__).resolve().parents[2] / "c_knowledge/examples/retrieval-smoke.json"
    for case in json.loads(fixtures.read_text(encoding="utf-8")):
        response = retrieve(**case["request"])
        if response != case["response"]:
            code = (response.get("error") or {}).get("code", "fixture changed")
            raise AssertionError((case["case"], code))
        print("C fixture OK", case["case"])

    with tempfile.TemporaryDirectory() as folder:
        proc = subprocess.Popen(
            [sys.executable, "-B", "-m", "d_backend.server", "--port", "0",
             "--db", str(Path(folder) / "test.sqlite3"), "--with-knowledge"],
            stdout=subprocess.PIPE, text=True,
        )
        try:
            port = int(re.search(r"127\.0\.0\.1:(\d+)", proc.stdout.readline())[1])

            def request(path, data=None):
                connection = HTTPConnection("127.0.0.1", port, timeout=12)
                try:
                    connection.request("POST" if data is not None else "GET", "/api/practice" + path,
                                       None if data is None else json.dumps(data).encode(),
                                       {"Content-Type": "application/json"})
                    res = connection.getresponse()
                    assert res.status in (200, 201, 202), res.status
                    return json.load(res)
                finally:
                    connection.close()

            for answer, status, ref_type in [
                ("核对 IS–LM 财政扩张的传导机制。", "found", "textbook"),
                ("核对 2026-11 社融公告。", "found", "announcement"),
                ("核对 2026-12-16 全日 DR007。", "found", "data"),
                ("核对 2025-12-16 全日 DR007。", "not_found", None),
                ("核对个人消费贷款贴息上限。", "found", "news"),
                ("核对个人消费贷款贴息。", "not_found", None),
                ("核对 2026-02-30 全日 DR007。", "error", None),
            ]:
                path = "/" + request("", {})["id"]
                first = request(path + "/initial", {"answer": "虚构初答"})
                assert first["evidence"]["initial"]["status"] == "skipped"
                final = request(path + "/revision", {"answer": answer})
                deadline = time.monotonic() + 20
                while final["status"] == "waiting" and time.monotonic() < deadline:
                    time.sleep(0.1)
                    final = request(path)
                assert final["stage"] == "complete" and final == request(path)
                assert final["revised_answer"] == answer and final["followup"] == first["followup"]
                ev = final["evidence"]["revision"]
                assert ev["status"] == status
                if ref_type:
                    item, = ev["sources"]
                    assert item["source_hit_id"] and item["text_kind"] and item["snippet"]
                    assert item["citation"]["type"] == ref_type and item["citation"]["locator"]
                    if ref_type == "news":
                        assert item["citation"]["review_status"] == "source_checked"
                        assert ev["evidence_gaps"] and ev["pending_review_count"] > 0
                else:
                    assert not ev["sources"] and ev["gap"]
                    if "贴息" in answer:
                        assert ev["pending_review_count"] > 0
                    if status == "error":
                        assert ev["error"]["code"] == "invalid_period"
                print("HTTP replay OK", ref_type or "no citation", status)
        finally:
            proc.terminate()
            proc.wait(timeout=10)
            proc.stdout.close()


if __name__ == "__main__":
    verify()
