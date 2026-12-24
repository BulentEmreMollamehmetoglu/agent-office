"""Test durable room routing independently of browser timing or any live provider."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import create_app
from office import Office


ROOM = dict(name="Focus", budget=90, specialists=[
    dict(name="Planner", skill="schedule"), dict(name="Auditor", skill="audit")])
TASK = dict(title="Prepare a recording session", kind="focus", room_id=1, room_revision=1,
            notes="P1 | 35 | Draft outline\nP2 | 30 | Record narration\nP1 | 40 | Check references\nP3 | 10 | Back up notes")


class RoomTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "test.db"
        self.office = Office(self.path, delay=0)
        # Keep worker loops stopped. Claim each role explicitly to exercise crash boundaries.
        self.api = TestClient(create_app(self.path))

    def profile(self, change=None, code=200):
        r = self.api.post("/api/office/rooms", json=ROOM | (change or {}))
        self.assertEqual(r.status_code, code, r.text[:200])
        return r.json()

    def submit(self, change=None, code=200):
        r = self.api.post("/api/office", json=TASK | (change or {}))
        self.assertEqual(r.status_code, code, r.text[:200])
        return r.json()

    def read(self):
        return self.api.get("/api/office").json()

    def run_desks(self, *roles):
        async def work():
            return await asyncio.gather(*(self.office.step(i) for i in roles))
        return asyncio.run(work())

    def test_duplicate_and_malformed_profiles(self):
        for bad in (dict(name=""), dict(name="a" * 25), dict(name="<script>"),
                    dict(id=1), dict(revision=1), dict(id=True, revision=1),
                    dict(budget=True), dict(budget=0), dict(budget=481), dict(budget="90"),
                    dict(provider="remote"), dict(specialists=[]), dict(specialists=ROOM["specialists"] * 2)):
            self.profile(bad, 422)
        for bad in (dict(name="CEO"), dict(name="reviewer"), dict(name="YOU"),
                    dict(name="Planner"), dict(name="A" * 15), dict(skill="schedule"),
                    dict(skill="cli"), dict(model="user-defined"), dict(name="a/b")):
            self.profile(dict(specialists=[ROOM["specialists"][0], ROOM["specialists"][1] | bad]), 422)
        self.profile(dict(name="SUNroom"), 409)
        self.assertEqual(self.read()["rooms"], [])
        self.profile()
        self.profile(dict(name=" focus "), 409)
        for i in range(5):
            self.profile(dict(name=f"Work {i}"))
        self.profile(dict(name="Another"), 409)
        updated = self.profile(dict(id=1, revision=1, name="Session"))
        self.assertEqual(updated["revision"], 2)
        self.assertEqual(len(self.read()["rooms"]), 6)
        self.assertEqual(self.read()["tasks"], [])

    def test_concurrent_edits_do_not_overwrite_a_newer_version(self):
        room = self.profile()

        def change(budget):
            return TestClient(create_app(self.path)).post("/api/office/rooms", json=room | dict(budget=budget))

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(change, (100, 110)))
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        accepted = next(r.json() for r in results if r.status_code == 200)
        self.assertEqual(self.read()["rooms"], [accepted])
        self.submit(code=409)
        self.assertEqual(self.read()["tasks"], [])
        self.assertEqual(self.submit(dict(room_revision=2))["room"], accepted)

    def test_routing_boundary(self):
        self.submit(code=409)
        self.profile()
        for bad in (dict(room_id=0), dict(room_id=None), dict(room_revision=None),
                    dict(room_revision="1"), dict(room_id=True), dict(kind="general"),
                    dict(room=ROOM), dict(plan=[3]), dict(target="reviewer"),
                    dict(mode="codex", codex_consent=True), dict(mode="local"), dict(codex_consent=True)):
            self.submit(bad, 422)
        detail = self.submit(dict(notes="P1|15|Swim\nP1|0|Dry off"), 422)["detail"]
        self.assertIn("Line 2", detail)
        self.assertEqual(self.read()["tasks"], [])
        self.assertEqual(self.api.post("/api/office/rooms", json=ROOM, headers={
            "Origin": "https://example.invalid"}).status_code, 403)

    def test_interrupted_retry_uses_saved_budget_skills_and_role_names(self):
        original = self.profile()
        self.submit()
        self.run_desks(0)
        self.run_desks(1)
        first_result = self.read()["tasks"][0]["jobs"][1]
        interrupted = self.office.claim(2)
        changed = self.profile(original | dict(name="Updated", budget=120, specialists=[
            dict(name="Editor", skill="checklist"), dict(name="Clock", skill="schedule")]))
        self.office = Office(self.path, delay=0)
        self.office.recover()
        self.assertEqual(self.read()["tasks"][0]["status"], "failed")
        self.assertEqual(self.api.get("/api/office/1/download").status_code, 409)
        self.office.action(1, "retry")
        self.office.finish(interrupted, 2, "stale result")
        self.assertEqual(self.run_desks(1, 2), [False, True])
        self.run_desks(3)
        t = self.read()["tasks"][0]
        self.assertEqual(t["room"], original)
        self.assertEqual(t["jobs"][1], first_result)
        self.assertEqual([j["attempts"] for j in t["jobs"]], [1, 1, 2, 1])
        self.assertIn("Auditor", t["jobs"][3]["output"])
        self.assertIn("25 min over budget", t["jobs"][3]["output"])
        self.assertEqual(self.api.get("/api/office/1/download").status_code, 409)
        approved = self.office.action(1, "approved")
        self.assertEqual(self.api.get("/api/office/1/download").json(), approved)
        self.assertEqual(self.api.post("/api/office/1/rejected").status_code, 409)
        self.assertEqual(self.submit(dict(room_revision=2))["room"], changed)
        self.run_desks(0)
        self.run_desks(1, 2)
        self.run_desks(3)
        updated = self.read()["tasks"][0]
        self.assertIn("115 of 120 min planned", updated["jobs"][3]["output"])
        self.assertIn("Execution checklist", updated["jobs"][1]["output"])
        self.assertEqual(self.api.get("/api/office/1/download").json(), approved)

    def test_independent_rooms_direct_routing_and_no_inference(self):
        self.profile()
        self.profile(dict(name="Short", budget=10))
        with patch("office.specialist", side_effect=AssertionError("No calls expected")), \
                patch("office.Runner.run", side_effect=AssertionError("No calls expected")):
            self.submit(dict(target="analyst"))
            self.submit(dict(target="designer", room_id=2))
            self.run_desks(0)
            self.run_desks(0)
            self.run_desks(1, 2)
            self.run_desks(3)
            self.run_desks(3)
        second, first = self.read()["tasks"]
        for t in (first, second):
            self.assertEqual(t["status"], "review")
            self.assertEqual(t["requests"], 0)
            self.assertNotIn("cli_runs", t)
        self.assertIn("85 of 90", first["jobs"][3]["output"])
        self.assertIn("10 of 10", second["jobs"][3]["output"])
        self.assertEqual(first["jobs"][2]["state"], "skipped")
        self.assertEqual(second["jobs"][1]["state"], "skipped")
        self.office.action(2, "rejected")
        self.assertEqual(self.api.get("/api/office/2/download").status_code, 409)

    def test_text_export_uses_only_the_approved_snapshot(self):
        room = self.profile()
        self.submit()
        plan = "/api/office/1/plan.txt"
        self.assertEqual(self.api.get(plan).status_code, 409)
        self.run_desks(0)
        self.run_desks(1, 2)
        self.run_desks(3)
        self.assertEqual(self.api.get(plan).status_code, 409)
        approved = self.office.action(1, "approved")
        self.profile(room | dict(name="Revised", budget=15))
        response = self.api.get(plan)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-disposition"], 'attachment; filename="plan-1.txt"')
        self.assertTrue(response.headers["content-type"].startswith("text/plain"))
        self.assertIn("Local simulation", response.text)
        self.assertIn(approved["jobs"][3]["output"], response.text)
        self.assertNotIn("Revised", response.text)
        self.submit(dict(room_revision=2))
        self.run_desks(0)
        self.run_desks(1, 2)
        self.run_desks(3)
        self.office.action(2, "rejected")
        self.assertEqual(self.api.get("/api/office/2/plan.txt").status_code, 409)

    def test_reviewer_blocks_a_mismatched_specialist_result(self):
        self.profile()
        self.submit(dict(target="designer"))
        self.run_desks(0)
        claim = self.office.claim(2)
        self.office.finish(claim, 2, "Output from a different plan")
        self.run_desks(3)
        self.assertEqual(self.read()["tasks"][0]["jobs"][3]["state"], "failed")
        self.assertEqual(self.api.post("/api/office/1/approved").status_code, 409)
        self.assertEqual(self.api.get("/api/office/1/download").status_code, 409)

    def test_additive_upgrade_preserves_existing_records(self):
        old = self.submit(dict(room_revision=None, room_id=None, kind="brief"))
        self.assertNotIn("room", old)
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TABLE office_rooms")
            before = db.execute("SELECT body FROM office").fetchone()[0]
        self.office = Office(self.path, 0)
        self.profile()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT body FROM office").fetchone()[0], before)
        self.assertNotIn("room_id", json.loads(before))
        self.run_desks(0)
        self.run_desks(1, 2)
        self.run_desks(3)
        self.assertIn("Analyst", self.read()["tasks"][0]["jobs"][3]["output"])
