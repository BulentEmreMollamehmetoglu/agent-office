import tempfile,time,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from app import create_app
class APITest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.client=TestClient(create_app(Path(self.temp.name)/"api.db"))
        self.client.__enter__()
    def tearDown(self):
        self.client.__exit__(None,None,None)
        self.temp.cleanup()
    def wait(self,id,expected):
        for _ in range(100):
            data=self.client.get("/api/runs/"+id).json()
            if data["status"]==expected:return data
            time.sleep(.015)
        self.fail("worker queue did not reach "+expected)
    def test_dashboard_and_worker_lifecycle(self):
        self.assertIn("Agent Lab",self.client.get("/").text)
        self.assertEqual(self.client.get("/api/state").json()["metrics"]["model_calls"],0)
        r=self.client.post("/api/runs",json={"topic":"reliable-apis","mode":"research_once"})
        self.assertEqual(r.status_code,201)
        id=r.json()["id"]
        run=self.wait(id,"awaiting_approval")
        self.assertEqual(self.client.get("/api/runs/"+id+"/export").status_code,409)
        approved=self.client.post("/api/runs/"+id+"/review",json={"etag":run["etag"],"decision":"approve","reviewer":"Demo operator"})
        self.assertEqual(approved.status_code,200)
        exported=self.client.get("/api/runs/"+id+"/export")
        self.assertEqual(exported.status_code,200)
        self.assertIn("attachment",exported.headers["content-disposition"])
        self.assertEqual(exported.json()["mode"],"synthetic-local-export")
    def test_failure_recovery(self):
        id=self.client.post("/api/runs",json={"topic":"agent-guardrails","mode":"bad_citation"}).json()["id"]
        self.wait(id,"failed")
        self.assertEqual(self.client.post("/api/runs/"+id+"/retry").status_code,200)
        self.wait(id,"awaiting_approval")
    def test_invalid_topic_cross_origin_rejected(self):
        self.assertEqual(self.client.post("/api/runs",json={"topic":"unknown"}).status_code,422)
        self.assertEqual(self.client.post("/api/runs",headers={"origin":"https://example.com"},json={"topic":"reliable-apis"}).status_code,403)
    def test_fixture_replay(self):
        replay=self.client.get("/api/replay-fixture").json()
        self.assertEqual(replay["usage"]["turns"],2)
        self.assertEqual(replay["usage"]["ignored_events"],1)
        self.assertEqual(replay["usage"]["input_tokens"],200)
