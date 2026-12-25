import tempfile
from pathlib import Path
import unittest

from fastapi.testclient import TestClient
from app import create_app


class StudioTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.client = TestClient(create_app(Path(root) / "studio.db"))

    def test_exact_local_assets_only(self):
        for name in ("office.css", "studio.js"):
            response = self.client.get("/studio/"+name)
            self.assertEqual(response.status_code, 200)
        for name in ("app.py", "node_modules/three/package.json", "config.toml",
                     "controls/extra.js", "%2e%2e%2fapp.py"):
            self.assertEqual(self.client.get("/studio/"+name).status_code, 404)
        page = self.client.get("/").text
        self.assertIn('lang="en"', page)
        self.assertIn('prefers-reduced-motion', page)
        self.assertNotIn("https://", page)

    def test_no_tasks_from_viewing(self):
        for path in ("/", "/studio/studio.js", "/studio/office.css"):
            self.client.get(path)
        self.assertEqual(self.client.get("/api/office").json()["tasks"], [])
