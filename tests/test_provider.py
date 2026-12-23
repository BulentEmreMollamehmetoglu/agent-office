import json, threading, tempfile, unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from lab import Lab,ROLES,LabError
from model_provider import LocalModel
class FakeHandler(BaseHTTPRequestHandler):
    requests=[]
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.__class__.requests.append(body)
        sources=json.loads(body["messages"][1]["content"])["sources"]
        claims=[{"text":s["claim"],"citations":[s["id"]]} for s in sources]
        raw=json.dumps({"choices":[{"message":{"content":json.dumps({"claims":claims})}}]}).encode()
        self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
    def log_message(self,*args):pass
class ProviderTest(unittest.TestCase):
    def test_rejects_remote_endpoint_and_unexpected_path(self):
        for endpoint in ["https://api.example.com/v1/chat/completions","http://127.0.0.1:11434/api/run","http://user@127.0.0.1:11434/v1/chat/completions"]:
            with self.assertRaises(ValueError):LocalModel("demo",endpoint)
    def test_real_loopback_fake_server_and_review(self):
        FakeHandler.requests=[]
        server=ThreadingHTTPServer(("127.0.0.1",0),FakeHandler)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        try:
            with tempfile.TemporaryDirectory() as d:
                provider=LocalModel("fake-fixture-model",f"http://127.0.0.1:{server.server_port}/v1/chat/completions")
                lab=Lab(Path(d)/"test.db",provider=provider)
                run=lab.submit("agent-guardrails")
                for role in ROLES:self.assertTrue(lab.step(role))
                self.assertEqual(lab.get(run["id"])["status"],"awaiting_approval")
                self.assertEqual(lab.metrics()["model_calls"],1)
                self.assertEqual(len(FakeHandler.requests),1)
                sent=FakeHandler.requests[0]
                self.assertEqual(sent["model"],"fake-fixture-model")
                self.assertEqual(len(json.loads(sent["messages"][1]["content"])["sources"]),2)
                self.assertFalse(sent["stream"])
        finally:
            server.shutdown();server.server_close();worker.join(timeout=3)
    def test_provider_bad_claim_is_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            lab=Lab(Path(d)/"bad.db",provider=lambda sources:[{"text":"unsupported","citations":["fake"]}])
            r=lab.submit("reliable-apis")
            for _ in range(4):
                for role in ROLES:lab.step(role)
            self.assertEqual(lab.get(r["id"])["status"],"failed")
            with self.assertRaises(LabError):lab.export(r["id"])
