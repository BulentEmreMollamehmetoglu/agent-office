"""Review, dispatch and export contracts with synthetic local processes only."""
import asyncio
import json
import os
from pathlib import Path
import tempfile
from unittest import TestCase, skipUnless
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import create_app
from demo_codex import demo_runner
from office import Office, Preview, Task
from reviewed_run import MAX_PENDING, Reviews, TTL

HEADERS = {"X-Office-Consent":"fixture", "X-Office-Client":"desk"}
TASK = {"mode":"codex","kind":"general","target":"analyst","title":"Outline a report","notes":"Synthetic data only"}
ROOT = "/api/office"
PREVIEW = ROOT + "/codex/preview"


@skipUnless(os.name == "posix", "Needs POSIX process groups")
class DispatchTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.db = self.root / "office.db"
        self.runner = demo_runner(self.root)
        self.client = TestClient(create_app(self.db, runner=self.runner))
        self.office = Office(self.db, delay=0, runner=self.runner)

    def review(self, data=TASK):
        r = self.client.post(PREVIEW, headers=HEADERS, json={"task":data})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["notes"], data["notes"])
        self.assertEqual(r.json()["title"], data["title"])
        self.assertTrue(r.json()["fixture"])
        return HEADERS | {"X-Office-Review":r.json()["ticket"]}

    def dispatch(self, headers, data=TASK):
        return self.client.post(ROOT, headers=headers, json=data | {"codex_consent":True})

    def tasks(self):
        return self.client.get(ROOT).json()["tasks"]

    def run_roles(self, *roles):
        for role in roles:
            self.assertTrue(asyncio.run(self.office.step(role)))

    def test_check_and_preview_are_explicit_and_cannot_create_work(self):
        check = ROOT + "/codex/check"
        self.assertEqual(self.client.post(check).status_code, 403)
        self.assertEqual(self.client.post(check, headers=HEADERS).json(),
                         {"enabled":True, "ready":True, "fixture":True, "model":"fixture-only"})
        self.assertFalse(list(self.runner.root.iterdir()))
        with patch("codex_bridge.Runner.invoke", side_effect=AssertionError("No CLI calls during review")):
            headers = self.review()
            self.assertEqual(self.tasks(), [])
            self.assertNotIn(headers["X-Office-Review"], self.client.get(ROOT).text)
        for bad in ({}, {"task":TASK, "retry_id":1}, {"task":TASK | {"cwd":"."}}):
            self.assertEqual(self.client.post(PREVIEW, json=bad, headers=HEADERS).status_code, 422)
        blocked = self.client.post(PREVIEW, json={"task":TASK},
                                   headers=HEADERS | {"Origin":"https://example.invalid"})
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(self.tasks(), [])

    def test_tickets_are_required_bound_and_not_reusable(self):
        self.assertEqual(self.dispatch(HEADERS).status_code, 409)
        for change in (dict(title="Different"),dict(notes="Changed"),dict(target="ceo"),dict(kind="plan")):
            headers = self.review()
            self.assertEqual(self.dispatch(headers,TASK | change).status_code, 409)
            self.assertEqual(self.dispatch(headers).status_code, 409)
        headers = self.review()
        self.assertEqual(self.dispatch(headers).status_code, 200)
        self.assertEqual(self.dispatch(headers).status_code, 409)
        self.assertEqual(len(self.tasks()), 1)
        self.assertNotIn(headers["X-Office-Review"], self.db.read_bytes().decode("latin-1"))

    def test_expired_and_restarted_reviews(self):
        with patch("reviewed_run.time.monotonic", return_value=1000):
            reviews = Reviews()
            ticket = reviews.issue(TASK)["ticket"]
            for _ in range(MAX_PENDING):
                reviews.issue(TASK)
            self.assertEqual(len(reviews.pending), MAX_PENDING)
            self.assertNotIn(ticket, reviews.pending)
        with patch("reviewed_run.TTL", 0):
            self.assertEqual(self.dispatch(self.review()).status_code, 409)
        self.assertEqual(TTL,120)
        headers = self.review()
        self.client = TestClient(create_app(self.db, runner=self.runner))
        self.assertEqual(self.dispatch(headers).status_code, 409)
        self.assertEqual(self.tasks(), [])

    def test_secrets_blocked_before_storage_and_after_execution(self):
        for change in (dict(notes="api_key=synthetic-private-value"),dict(title="password=synthetic-private-value"),
                       dict(notes="Hidden\u202e order"),dict(notes="Bad\x00control")):
            r = self.client.post(PREVIEW, headers=HEADERS, json={"task":TASK | change})
            self.assertEqual(r.status_code, 422)
            self.assertNotIn("synthetic-private-value", r.text)
        self.assertEqual(self.tasks(), [])
        r = self.client.post(PREVIEW, headers=HEADERS, json={"task":TASK | {"token":"synthetic-private-value"}})
        self.assertEqual(r.status_code,422)
        self.assertNotIn("synthetic-private-value", r.text)
        bad = TASK | {"title":"Unsafe response"}
        self.assertEqual(self.dispatch(self.review(bad), bad).status_code, 200)
        self.run_roles(0,1)
        self.assertEqual(self.tasks()[0]["status"], "failed")
        self.assertIn("withheld", self.tasks()[0]["jobs"][1]["error"])
        self.assertNotIn("synthetic-private-value", json.dumps(self.tasks()))
        self.assertNotIn(b"synthetic-private-value", self.db.read_bytes())
        self.assertEqual(self.client.get(ROOT + "/1/result.txt").status_code, 409)

    def test_reviewed_fixture_and_text_export(self):
        self.dispatch(self.review())
        self.run_roles(0,1,3)
        t = self.tasks()[0]
        self.assertEqual(t["status"],"review")
        self.assertEqual(t["cli_runs"],1)
        self.assertEqual(t["plan"],[1])
        self.assertEqual([e["action"] for e in t["events"] if e["action"] in
                          ("Test CLI started","Turn started","Reply received","Turn completed")],
                         ["Test CLI started","Turn started","Reply received","Turn completed"])
        for hidden in ("never-store","private intermediate","sensitive diagnostic",str(self.root)):
            self.assertNotIn(hidden,json.dumps(t))
        url = ROOT + "/1/result.txt"
        self.assertEqual(self.client.get(url).status_code,409)
        self.assertEqual(self.client.post(ROOT+"/1/approved").status_code,200)
        result = self.client.get(url)
        self.assertEqual(result.status_code,200)
        self.assertIn("Test CLI · no inference",result.text)
        self.assertIn(t["jobs"][3]["output"],result.text)
        self.assertTrue(result.headers["content-disposition"].startswith("attachment"))

    def test_failed_ceo_reviews_all_and_failed_reviewer_reviews_none(self):
        task = TASK | dict(target="ceo")
        self.dispatch(self.review(task), task)
        self.office.recover()
        def resume(names):
            r = self.client.post(PREVIEW, headers=HEADERS, json={"retry_id":1}).json()
            self.assertEqual([d["name"] for d in r["desks"]], names)
            headers = HEADERS | {"X-Office-Review":r["ticket"]}
            self.assertEqual(self.client.post(ROOT+"/1/retry",headers=headers).status_code,200)
            self.assertEqual(self.client.post(ROOT+"/1/retry",headers=headers).status_code,409)
        resume(["Analyst","Designer"])
        self.run_roles(0,1,2)
        self.office.claim(3)
        self.office.recover()
        resume([])
        self.run_roles(3)
        self.assertEqual(self.tasks()[0]["status"],"review")
        self.assertEqual(self.tasks()[0]["cli_runs"],2)
