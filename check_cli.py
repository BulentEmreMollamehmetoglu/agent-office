"""Browser test for the opt-in execution path, with a temporary executable only."""
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time

from playwright.sync_api import sync_playwright, expect
import uvicorn

from app import create_app
sys.path.insert(0, str(Path(__file__).resolve().parent / "tests"))
from test_codex_bridge import fixture


with tempfile.TemporaryDirectory() as temp, socket.socket() as listener, sync_playwright() as pw:
    root = Path(temp).resolve()
    runner = fixture(root)
    app = create_app(root/"test.db", runner=runner)
    listener.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    thread = threading.Thread(target=server.run,kwargs={"sockets":[listener]},daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        page = browser.new_page(reduced_motion="reduce",viewport={"width":1440,"height":1050})
        page.set_default_timeout(20000)
        errors=[]
        page.on("pageerror", lambda e:errors.append(str(e)))
        page.goto(f"http://127.0.0.1:{listener.getsockname()[1]}/")
        page.locator("#sample").click()
        page.locator("#mode").select_option("codex")
        expect(page.locator("#info")).to_contain_text("Test CLI · no inference")
        expect(page.locator("#start")).to_be_disabled()
        page.locator("#codexConsent").check()
        page.locator("#title").fill("Plan a team workshop")
        expect(page.locator("#start")).to_be_disabled()
        page.locator("#codexConsent").check()
        page.locator("#start").click()
        expect(page.locator("#approved")).to_be_visible(timeout=10000)
        expect(page.locator("#stats")).to_contain_text("2 test CLI runs")
        expect(page.locator("#results")).to_contain_text("Test data")
        expect(page.locator("#results")).to_contain_text("Synthetic result for desk 2")
        expect(page.locator(".download")).to_have_count(0)
        page.screenshot(path="office-subprocess.png",full_page=True)
        page.locator("#approved").click()
        with page.expect_download() as event:
            page.locator(".download").click()
        result = json.loads(event.value.path().read_text())
        assert result["codex_fixture"] and result["status"]=="approved"
        assert "never-store" not in str(result)
        print("PASS opt-in, two test processes, usage labels, review and export")
        page.locator("#title").fill("Wait")
        page.locator("#codexConsent").check()
        page.locator("#start").click()
        expect(page.locator("#results h2")).to_have_text("Wait")
        expect(page.locator("#results")).to_contain_text("Synthetic result for desk 1")
        page.locator("#cancel").click()
        expect(page.locator("#results")).to_contain_text("Cancelled")
        expect(page.locator("#results")).to_contain_text("Synthetic result for desk 1")
        expect(page.locator(".download")).to_have_count(0)
        page.locator("#title").fill("Stale")
        page.locator("#target").select_option("analyst")
        page.locator("#codexConsent").check()
        page.locator("#start").click()
        expect(page.locator("#retry")).to_be_visible(timeout=10000)
        page.once("dialog",lambda d:d.accept())
        page.locator("#retry").click()
        expect(page.locator("#results")).to_contain_text("Attempt limit reached", timeout=10000)
        assert not errors, errors
        print("PASS cancellation retained completed work, invalid result blocked, confirmed retry bounded")
        browser.close()
    finally:
        server.should_exit=True
        thread.join(10)
