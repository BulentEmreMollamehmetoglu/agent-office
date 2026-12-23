from tempfile import TemporaryDirectory
from unittest import TestCase
from fastapi.testclient import TestClient
from app import create_app


class DeskTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = folder.name + "/desk.db"
        self.client = TestClient(create_app(self.path))
        self.data = dict(topic="Why pause?", kind="manual", revision=0,
                         notes="journal:day 1 | The clock stopped. | I waited. | Clock close-up")

    def save(self, **changes):
        return self.client.post("/api/essay", json=self.data | changes)

    def test_restart_repair(self):
        self.assertEqual(self.save(notes="missing").json()["status"], "blocked")
        self.client = TestClient(create_app(self.path))
        self.assertEqual(self.client.get("/api/essay").json()["notes"], "missing")
        self.assertEqual(self.client.post("/api/essay/1/approve").status_code, 409)
        self.assertEqual(self.save(revision=1).json()["status"], "pending")

    def test_version_gate(self):
        self.save()
        url = "/api/essay/1/export"
        self.assertEqual(self.client.get(url).status_code, 409)
        self.assertEqual(self.client.post("/api/essay/1/approve").status_code, 200)
        self.assertEqual(self.client.get(url).json()["script"][0]["source"], "S1")
        self.assertEqual(self.save().status_code, 409)
        self.assertEqual(self.save(revision=1).json()["status"], "pending")
        self.assertEqual(self.client.get(url).status_code, 409)
        self.assertEqual(self.client.post("/api/essay/1/approve").status_code, 409)

    def test_bounds_and_provenance(self):
        for i, notes in enumerate(["\n".join([self.data["notes"]]*25),
                                   "web:http://invalid | a | b | c", "fixture:a | a | b | c"]):
            self.assertEqual(self.save(revision=i, notes=notes).json()["status"], "blocked")
        self.assertEqual(self.save(notes="x"*24001).status_code, 422)
