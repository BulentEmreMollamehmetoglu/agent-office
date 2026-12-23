"""Desktop and phone smoke tests against a disposable office."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from playwright.sync_api import sync_playwright, expect

url = "http://127.0.0.1:18771"
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    proc = subprocess.Popen([sys.executable, "app.py", "--port", "18771", "--db", tmp+"/office.db"],
                            env=os.environ | {"ESSAY_LOCAL_MODEL":"", "AGENT_LAB_LOCAL_MODEL":""})
    try:
        for _ in range(100):
            assert proc.poll() is None
            try:
                urllib.request.urlopen(url + "/health", timeout=1).close()
                break
            except OSError:
                time.sleep(.1)
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        page = browser.new_page(viewport={"width":1440,"height":1000})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(url)
        page.locator("#sample").click()
        page.locator("#drill").check()
        page.locator("#start").click()
        expect(page.locator(".busy")).to_have_count(2,timeout=10000)
        page.screenshot(path="office-desktop.png",full_page=True)
        page.get_by_text("Yeniden dene",exact=True).click(timeout=10000)
        page.reload()
        expect(page.get_by_text("Onayla",exact=True)).to_be_visible(timeout=12000)
        page.screenshot(path="office-review.png",full_page=True)
        page.get_by_text("Onayla",exact=True).click()
        with page.expect_download() as event:
            page.locator(".download").click()
        t=json.loads(event.value.path().read_text())
        assert t["status"]=="approved" and t["jobs"][2]["attempts"]==2
        print("PASS desktop concurrent desks, recovery, reload, approval and download")
        page.set_viewport_size({"width":390,"height":844})
        page.get_by_role("button",name="Analist",exact=True).click()
        expect(page.locator("#target")).to_have_value("analyst")
        page.locator("#title").fill("Atölye notlarını özetle")
        page.locator("#kind").select_option("brief")
        page.locator("#notes").fill("Konuyu belirle\nMalzemeleri hazırla\nProva yap")
        page.locator("#drill").uncheck()
        page.locator("#start").click()
        expect(page.locator(".busy")).to_have_count(1,timeout=10000)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(path="office-mobile.png",full_page=True)
        page.get_by_text("Reddet",exact=True).click(timeout=12000)
        expect(page.locator("#results")).to_contain_text("Reddedildi")
        page.locator(".card").last.click()
        expect(page.locator(".download")).to_be_visible()
        assert not errors,errors
        print("PASS mobile intake, no horizontal overflow, rejection and task switch")
        browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=10)
