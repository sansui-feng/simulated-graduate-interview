import json, threading, tempfile, unittest
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from d_backend.coach_api import CompatibleCoach, CoachKnowledge, read_config
from d_backend.studio import Studio

class Wire(BaseHTTPRequestHandler):
    def log_message(self,*x):pass
    def do_POST(self):
        s=self.server;b=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        s.calls.append((self.path,self.headers["Idempotency-Key"],b))
        text={"followup":"为什么利率会上升？","evidence":[]}
        envelope={"status":"completed","output":[{"type":"reasoning","summary":[{"text":"do not parse"}]},
            {"type":"message","role":"assistant","content":[{"type":"output_text","text":json.dumps(text,ensure_ascii=False)}]}]}
        if s.kind=="incomplete":envelope["status"]="incomplete"
        elif s.kind=="refusal":envelope["output"][-1]["content"]=[{"type":"refusal","refusal":"refused"}]
        blob=json.dumps(envelope).encode()
        self.send_response(200);self.send_header("Content-Length",str(len(blob)));self.end_headers();self.wfile.write(blob)

class TestResponses(unittest.TestCase):
    def test_request_shape_final_output_and_same_record_retry(self):
        with tempfile.TemporaryDirectory() as td:
            wire=ThreadingHTTPServer(("127.0.0.1",0),Wire);wire.calls=[];wire.kind="incomplete"
            threading.Thread(target=wire.serve_forever,daemon=True).start()
            try:
                config=read_config(Path(td)/'noenv',{"MODEL_MODE":"compatible","MODEL_BASE_URL":f"http://127.0.0.1:{wire.server_port}/v1","MODEL_NAME":"test","MODEL_API_KEY":"fake","MODEL_WIRE_API":"responses","MODEL_REASONING_EFFORT":"xhigh","MODEL_VERBOSITY":"high"})
                s=Studio(Path(td)/"db",provider=CompatibleCoach(config),retrieve=CoachKnowledge())
                try:
                    _,pid=s.start_session({"practice_mode":"topic","questionId":"Q001","questionCount":1})
                    for mode in ("incomplete","refusal"):
                        wire.kind=mode;_,r=s.submit(pid,"initial","假设合成答案",retry=mode!="incomplete")
                        self.assertEqual(r["stage"],"initial_failed");self.assertIsNone(r["followup"])
                    wire.kind="ok";_,r=s.submit(pid,"initial",retry=True)
                    self.assertEqual(r["stage"],"awaiting_revision");self.assertIn("利率",r["followup"])
                    call=wire.calls[0];self.assertEqual(call[0],"/v1/responses");self.assertEqual(len(set(x[1] for x in wire.calls)),1)
                    body=call[2];self.assertFalse(body["store"]);self.assertEqual(body["reasoning"],{"effort":"xhigh"});self.assertEqual(body["text"],{"format":{"type":"json_object"},"verbosity":"high"});self.assertNotIn("messages",body)
                    self.assertEqual(r["provider_provenance"]["initial"]["wire"],"responses")
                finally:s.close()
            finally:wire.shutdown();wire.server_close()
