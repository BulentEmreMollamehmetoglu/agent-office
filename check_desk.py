"""Optional end-to-end smoke test with local Chromium and a disposable database."""
import json
import importlib.util
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from contextlib import contextmanager
from playwright.sync_api import sync_playwright, expect

URL = "http://127.0.0.1:18767"


@contextmanager
def server(db):
    proc = subprocess.Popen([sys.executable, "app.py", "--db", db, "--port", "18767"])
    try:
        for _ in range(100):
            assert proc.poll() is None
            try:
                urllib.request.urlopen(URL + "/health", timeout=1).close()
                break
            except OSError:
                time.sleep(.1)
        else:
            raise TimeoutError
        yield
    finally:
        proc.terminate()
        proc.wait(timeout=10)


with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    db = folder + "/test.db"
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    page = browser.new_page()
    status = page.locator("#status")
    with server(db):
        page.goto(URL + "/lab")
        page.locator('a[href="/essay"]').click()
        page.locator("#sample").click()
        notes = page.locator("#notes")
        valid = notes.input_value()
        notes.fill(valid.replace("fixture:scene 1", "missing"))
        page.locator("#save").click()
        expect(status).to_contain_text("blocked")
        expect(page.locator("#approve")).to_be_disabled()
    with server(db):
        page.reload()
        expect(status).to_contain_text("blocked")
        notes.fill(valid)
        page.locator("#save").click()
        expect(status).to_contain_text("pending")
        expect(page.locator("main section")).to_have_count(4)
        page.locator("#approve").click()
        with page.expect_download() as event:
            page.locator("#download").click()
        cut = json.loads(event.value.path().read_text())
        assert cut["status"] == "approved" and len(cut["storyboard"]) == 3
        assert cut["script"][2]["source"] == cut["sources"][2]["id"]
        if "--example" in sys.argv:
            event.value.save_as("docs/example-cut.json")
        print("PASS", cut["revision"], cut["kind"], cut["seconds"])
    if "--assist" in sys.argv:
        spec = importlib.util.spec_from_file_location("fixtures_http", Path(__file__).parent / "tests/test_editorial.py")
        fixtures = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixtures)
        with fixtures.fake() as (modes, calls), server(db):
            modes.append("down")
            page.reload()
            expect(status).to_contain_text("approved")
            page.locator("#save").click()
            expect(status).to_contain_text("pending")
            page.locator("#beat").select_option("2")
            page.locator("#suggest").click()
            expect(page.locator("#mode")).to_contain_text("Manual editing remains available")
            page.locator("#suggest").click()
            expect(page.locator("#preview")).to_contain_text("S2")
            page.reload()
            expect(page.locator("#apply")).to_be_visible()
            page.locator("#apply").click()
            expect(status).to_contain_text("Revision 4 · pending")
            expect(page.locator("#download")).to_be_hidden()
            page.locator("#approve").click()
            with page.expect_download() as event:
                page.locator("#download").click()
            updated = json.loads(event.value.path().read_text())
            assert updated["assistance"]["source"] == "S2" and len(calls) == 2
            assert updated["script"][1]["narration"].endswith("Perhaps the pause was enough.")
            print("PASS fake localhost failure, retry, preview reload, apply, approval and export")
    browser.close()
