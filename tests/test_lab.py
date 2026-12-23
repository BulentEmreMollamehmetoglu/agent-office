import json, tempfile, unittest, time, threading
from pathlib import Path
from lab import Lab, LabError, ROLES, replay_usage

class LabTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"test.db"
        self.lab=Lab(self.path)
    def tearDown(self): self.temp.cleanup()
    def drain(self, lab=None):
        lab=lab or self.lab
        for _ in range(20):
            if not any([lab.step(role) for role in ROLES]): return
        self.fail("queue did not converge")
    def test_full_pipeline_requires_human_review(self):
        r=self.lab.submit("reliable-apis")
        self.drain()
        r=self.lab.get(r["id"])
        self.assertEqual(r["status"],"awaiting_approval")
        self.assertEqual([j["status"] for j in r["jobs"]],["done"]*4)
        self.assertEqual([e["role"] for e in r["events"] if e["kind"]=="completed"],list(ROLES))
        with self.assertRaises(LabError): self.lab.export(r["id"])
        approved=self.lab.review(r["id"],r["etag"],"approve","Demo human")
        self.assertEqual(approved["status"],"approved")
        self.assertIn("script",self.lab.export(r["id"]))
    def test_transient_research_retries_and_checkpoints(self):
        r=self.lab.submit("reliable-apis","research_once")
        self.drain()
        r=self.lab.get(r["id"])
        self.assertEqual(r["status"],"awaiting_approval")
        self.assertEqual([j["attempt"] for j in r["jobs"]],[1,2,1,1])
        self.assertEqual(len([e for e in r["events"] if e["kind"]=="retry_queued"]),1)
    def test_invalid_citation_fails_review_and_operator_retries_writer(self):
        r=self.lab.submit("reliable-apis","bad_citation")
        self.drain()
        fail=self.lab.get(r["id"])
        self.assertEqual(fail["status"],"failed")
        self.assertEqual(fail["jobs"][-1]["attempt"],2)
        with self.assertRaises(LabError): self.lab.export(r["id"])
        self.lab.retry(r["id"])
        self.drain()
        recovered=self.lab.get(r["id"])
        self.assertEqual(recovered["status"],"awaiting_approval")
        self.assertEqual([j["attempt"] for j in recovered["jobs"]],[1,1,1,1])
        self.assertEqual(len([e for e in recovered["events"] if e["kind"]=="completed" and e["role"]=="planner"]),1)
    def test_restart_resumes_persisted_checkpoint(self):
        r=self.lab.submit("reliable-apis")
        self.assertTrue(self.lab.step("planner"))
        reopened=Lab(self.path)
        self.drain(reopened)
        self.assertEqual(reopened.get(r["id"])["status"],"awaiting_approval")
    def test_single_claim_under_contention(self):
        r=self.lab.submit("reliable-apis")
        barrier=threading.Barrier(2); claims=[]
        def claim():
            barrier.wait();claims.append(self.lab.claim("planner"))
        t1=threading.Thread(target=claim);t2=threading.Thread(target=claim);t1.start();t2.start();t1.join();t2.join()
        self.assertEqual(sum(c is not None for c in claims),1)
    def test_expired_lease_fencing(self):
        r=self.lab.submit("reliable-apis")
        first=self.lab.claim("planner",now=100,lease_seconds=1)
        second=self.lab.claim("planner",now=102,lease_seconds=5)
        self.assertIsNotNone(second)
        self.assertNotEqual(first["token"],second["token"])
        self.assertFalse(self.lab.finish(first,{"plan":"stale"},1,now=103))
        self.assertTrue(self.lab.finish(second,{"plan":"fresh"},1,now=103))
        self.assertEqual(self.lab.get(r["id"])["jobs"][0]["output"],{"plan":"fresh"})
    def test_idle_does_not_execute_or_change_usage(self):
        before=self.lab.metrics()
        self.assertFalse(self.lab.step("planner"))
        self.assertFalse(self.lab.step("reviewer"))
        self.assertEqual(before,self.lab.metrics())
        self.assertEqual(before["model_calls"],0)
    def test_rejection_and_stale_review_block_export(self):
        r=self.lab.submit("reliable-apis");self.drain();r=self.lab.get(r["id"])
        with self.assertRaises(LabError):self.lab.review(r["id"],"stale","approve","Demo")
        self.lab.review(r["id"],r["etag"],"reject","Demo")
        with self.assertRaises(LabError):self.lab.export(r["id"])
    def test_isolated_runs(self):
        a=self.lab.submit("reliable-apis");b=self.lab.submit("distributed-queues")
        self.drain()
        self.assertNotEqual(self.lab.get(a["id"])["jobs"][1]["output"],self.lab.get(b["id"])["jobs"][1]["output"])
        self.assertEqual(self.lab.get(b["id"])["status"],"awaiting_approval")
    def test_codex_usage_replay_whitelists_fixture_events(self):
        lines=[json.dumps({"type":"turn.completed","usage":{"input_tokens":10,"cached_input_tokens":2,"output_tokens":4}}),json.dumps({"type":"item.completed","item":{"type":"command_execution","command":"never execute"}})]
        result=replay_usage(lines)
        self.assertEqual(result,{"turns":1,"input_tokens":10,"cached_input_tokens":2,"output_tokens":4,"ignored_events":1})
