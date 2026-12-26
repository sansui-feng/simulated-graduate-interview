"""Run on loopback only: python3 -m d_backend.server."""
import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .service import MAX_ANSWER, DemoProvider, PracticeService, Problem

BASE = "/api/practice"
ROUTE = re.compile(BASE + r"/([0-9a-f]{32})(?:/(initial|revision))?$")
MAX_BODY = 64 * 1024


class ApiServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, service, origins=()):
        self.service = service
        self.origins = frozenset(origins)
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Log neither practice identifiers nor user input.
        pass

    def reject_untrusted(self):
        host = self.headers.get("Host", "").casefold()
        port = self.server.server_port
        if host not in {f"localhost:{port}", f"127.0.0.1:{port}"}:
            raise Problem(400, "invalid_host", "仅支持通过本机地址访问。")
        origin = self.headers.get("Origin")
        permitted = self.server.origins | {f"http://localhost:{port}", f"http://127.0.0.1:{port}"}
        if origin and origin not in permitted:
            raise Problem(403, "origin_not_allowed", "此页面来源未允许访问本地练习接口。")

    def send_json(self, status, value=None):
        raw = json.dumps(value, ensure_ascii=False).encode("utf-8") if value is not None else b""
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(raw)))
        origin = self.headers.get("Origin")
        if origin in self.server.origins:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # A browser timeout or refresh does not undo the already persisted result.
            pass

    def body(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise Problem(400, "invalid_length", "请求长度无效。")
        if size < 0 or size > MAX_BODY:
            raise Problem(413, "body_too_large", "请求大小超限。")
        if not size:
            return {}
        if self.headers.get_content_type() != "application/json":
            raise Problem(415, "invalid_content_type", "请传 application/json。")
        self.connection.settimeout(5)
        try:
            value = json.loads(self.rfile.read(size))
        except TimeoutError:
            raise Problem(408, "request_timeout", "读取请求超时。")
        except (ValueError, UnicodeError):
            raise Problem(400, "invalid_json", "请求不是有效 JSON。")
        if not isinstance(value, dict):
            raise Problem(400, "invalid_json", "JSON 请求顶层必须是对象。")
        return value

    def do_GET(self):
        self.dispatch("GET")

    def do_POST(self):
        self.dispatch("POST")

    def do_OPTIONS(self):
        self.dispatch("OPTIONS")

    def dispatch(self, method):
        try:
            self.reject_untrusted()
            path = urlsplit(self.path).path
            service = self.server.service
            match = ROUTE.fullmatch(path)
            if method == "OPTIONS" and (path == BASE or match):
                return self.send_json(204)
            if method == "POST" and path == BASE:
                value = self.body()
                if set(value) - {"client_request_id"}:
                    raise Problem(400, "unknown_field", "抽题仅接受 client_request_id。")
                req_id = value.get("client_request_id")
                if "client_request_id" in value and (not isinstance(req_id, str) or not re.fullmatch("[A-Za-z0-9_-]{8,128}", req_id)):
                    raise Problem(400, "invalid_request_id", "client_request_id 须为 8–128 位字母、数字、下划线或连字符。")
                return self.send_json(*service.create(req_id))
            if match:
                pid, endpoint = match.groups()
                if endpoint is None and method == "GET":
                    return self.send_json(200, service.get(pid))
                if endpoint is not None and method == "POST":
                    value = self.body()
                    if set(value) - {"answer", "retry"}:
                        raise Problem(400, "unknown_field", "提交只接受 answer 与 retry。")
                    answer, retry = value.get("answer"), value.get("retry", False)
                    if not isinstance(retry, bool):
                        raise Problem(400, "invalid_retry", "retry 须为布尔值。")
                    if (answer is not None or not retry) and (
                        not isinstance(answer, str) or not answer.strip() or len(answer) > MAX_ANSWER
                        or re.search(r"[\ud800-\udfff]", answer)
                    ):
                        raise Problem(400, "invalid_answer", f"作答必须是非空文本且不超过 {MAX_ANSWER} 个字符。")
                    return self.send_json(*service.submit(pid, endpoint, answer, retry))
            if path == BASE or match:
                raise Problem(405, "method_not_allowed", "此动作不支持该 HTTP 方法。")
            raise Problem(404, "not_found", "没有此接口。")
        except Problem as e:
            self.send_json(e.status, {"error": {"code": e.code, "message": e.message}})
        except Exception:
            self.send_json(500, {"error": {"code": "internal_error", "message": "服务器无法处理请求。"}})


def local_origin(value):
    parsed = urlsplit(value)
    if (parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1"} or not parsed.port
            or parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password):
        raise argparse.ArgumentTypeError("只接受 http://localhost:端口 或 http://127.0.0.1:端口")
    return value


def main():
    parser = argparse.ArgumentParser(description="经金专业面试陪练 D 岗（正式题库、本地模拟生成）")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", default=str(Path.home() / ".lingnan-interview-demo" / "practice.sqlite3"))
    parser.add_argument("--allow-origin", type=local_origin, action="append", default=[])
    parser.add_argument("--demo-fail-once", choices=("initial", "revision"))
    parser.add_argument("--with-knowledge", action="store_true", help="重答时查询 C 岗本地资料，生成仍为模拟")
    args = parser.parse_args()
    if args.with_knowledge:
        from .knowledge import KnowledgeAdapter, KnowledgeDemoProvider
        service = PracticeService(args.db, provider=KnowledgeDemoProvider(args.demo_fail_once),
                                  retrieve=KnowledgeAdapter())
    else:
        service = PracticeService(args.db, provider=DemoProvider(args.demo_fail_once))
    try:
        with ApiServer(args.port, service, args.allow_origin) as httpd:
            print(f"正式题库 {len(service.questions)} 题，本地模拟生成: http://127.0.0.1:{httpd.server_port}", flush=True)
            httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        service.close()


if __name__ == "__main__":
    main()
