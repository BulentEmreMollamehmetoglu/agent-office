import asyncio
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import create_app
from office import Office, Task, status


class OfficeTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(tempfile.TemporaryDirectory()) + "/office.db"
        self.office = Office(self.db, 0)
        self.data = dict(title="Workshop", notes="Design\nRehearse", kind="plan")

    def snapshot(self):
        with self.office.connect() as db:
            return self.office.tasks(db)[0]

    def run_roles(self, *roles):
        async def steps():
            return await asyncio.gather(*(self.office.step(i) for i in roles))
        return asyncio.run(steps())

    def test_join_and_retry(self):
        self.office.add(Task(**self.data, drill=True))
        self.assertEqual(self.run_roles(3), [False])
        self.run_roles(0)
        self.run_roles(1,2)
        self.assertEqual(status(self.snapshot()), "failed")
        self.assertEqual(self.run_roles(3), [False])
        self.office.action(1, "retry")
        self.assertEqual(self.run_roles(1,2), [False,True])
        self.run_roles(3)
        t = self.snapshot()
        self.assertEqual(status(t), "review")
        self.assertEqual([j["attempts"] for j in t["jobs"]], [1,1,2,1])
        for i in (1,2):
            self.assertIn(t["jobs"][i]["output"], t["jobs"][3]["output"])

    def test_crash_and_stale_completion(self):
        self.office.add(Task(**self.data))
        old = self.office.claim(0)
        self.office = Office(self.db, 0)
        self.office.recover()
        self.office.action(1, "retry")
        self.office.claim(0)
        self.office.finish(old, 0, "stale")
        self.assertEqual(status(self.snapshot()), "busy")
        self.office.recover()
        self.assertEqual(TestClient(create_app(self.db)).post("/api/office/1/retry").status_code,409)

    def test_intake_and_decision(self):
        c = TestClient(create_app(self.db))
        url = "/api/office"
        for bad in [dict(kind="shell"),dict(notes=" "),dict(notes="a",kind="compare"),dict(notes="x\n"*13)]:
            self.assertEqual(c.post(url,json=self.data|bad).status_code,422)
        with patch.dict(os.environ, ESSAY_LOCAL_MODEL=""):
            self.assertEqual(c.post(url,json=self.data|dict(mode="local")).status_code,409)
        for i,kind in enumerate(["plan","compare","brief"],1):
            self.assertEqual(c.post(url,json=self.data|dict(kind=kind)).json()["id"],i)
            root=f"{url}/{i}/"
            self.assertEqual(c.post(root+"approved").status_code,409)
            self.assertEqual(c.get(root+"download").status_code,409)
            self.run_roles(0)
            self.run_roles(1,2)
            self.run_roles(3)
            self.assertEqual(c.post(root+("approved" if i==1 else "rejected")).status_code,200)
            self.assertEqual(c.post(root+"approved").status_code,409)
            self.assertEqual(c.get(root+"download").status_code,200 if i==1 else 409)

    def test_fake_local_parallel_and_invalid_identity(self):
        calls = []
        barrier = threading.Barrier(2, timeout=3)

        class Fake(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass

            def do_POST(self):
                req=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                data=json.loads(req["messages"][1]["content"])
                calls.append(data)
                if len(calls)<=2:
                    barrier.wait()
                reply=dict(task=data["task"], role=data["role"], text="Synthetic specialist")
                if data["role"]==2:
                    reply["task"]=99
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"choices":[{"message":{"content":json.dumps(reply)}}]}).encode())

        server=self.enterContext(ThreadingHTTPServer(("127.0.0.1",0),Fake))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.shutdown)
        with patch.dict(os.environ,ESSAY_LOCAL_MODEL="fake",ESSAY_LOCAL_PORT=str(server.server_port)):
            self.office.add(Task(**self.data,mode="local"))
            self.run_roles(0)
            self.run_roles(1,2)
            self.assertEqual(len(calls),2)
            self.assertEqual(self.snapshot()["jobs"][1]["output"],"Synthetic specialist")
            self.assertEqual(status(self.snapshot()),"failed")
            self.assertEqual(self.run_roles(3),[False])
            self.assertEqual(self.snapshot()["requests"],2)
            self.office.add(Task(**self.data,mode="local",target="analyst"))
            self.run_roles(0)
            self.assertEqual(self.run_roles(1,2),[True,False])
            self.run_roles(3)
            accepted=self.office.action(2,"approved")
            self.assertEqual(accepted["requests"],1)
            self.assertIn("Synthetic specialist",accepted["jobs"][3]["output"])

    def test_direct_designer_and_idle(self):
        self.assertEqual(self.run_roles(0,1,2,3),[False]*4)
        self.office.add(Task(**self.data,target="designer"))
        self.run_roles(0)
        self.assertEqual(self.run_roles(1,2),[False,True])
        self.run_roles(3)
        t=self.snapshot()
        self.assertEqual(t["plan"],[2])
        self.assertEqual(t["jobs"][1]["attempts"],0)
        self.assertEqual(t["requests"],0)
        self.assertIn("Tasarımcı",t["jobs"][3]["output"])
        self.assertNotIn("Analist",t["jobs"][3]["output"])
