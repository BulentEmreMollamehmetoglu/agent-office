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
                            env=os.environ | {"ESSAY_LOCAL_MODEL":"", "AGENT_LAB_LOCAL_MODEL":"", "OFFICE_CODEX_ENABLED":"0"})
    try:
        for _ in range(100):
            assert proc.poll() is None
            try:
                urllib.request.urlopen(url + "/health", timeout=1).close()
                break
            except OSError:
                time.sleep(.1)
        check_gl = os.getenv("CHECK_WEBGL")=="1"
        args = ["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"] if check_gl else []
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"), args=args)
        page = browser.new_page(viewport={"width":1440,"height":1000})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(url)
        expect(page.locator("html")).to_have_attribute("lang","en")
        expect(page.locator("#mode")).to_have_value("simulation")
        expect(page.locator("#codexConsent")).not_to_be_checked()
        expect(page.locator("#floor h3")).to_have_text(["CEO","Analyst","Designer","Reviewer"])
        if check_gl:
            expect(page.locator("#stage.is3d")).to_be_visible(timeout=20000)
            canvas=page.locator("#studio")
            assert canvas.evaluate("c=>!!c.getContext('webgl2')")
            rect=canvas.bounding_box()
            # Click each desk from the same wide perspective.
            span=min(rect["width"]/19.4,rect["height"]/13.05)
            def position(dx,dy):
                return (rect["x"]+rect["width"]/2+dx*span,rect["y"]+rect["height"]/2+dy*span)
            for dx,dy,choice in [(4.58,-2.14,"analyst"),(-3.52,-1.17,"designer"),(-1.62,-2.93,"ceo")]:
                expect(canvas).to_have_attribute("data-camera","ready", timeout=15000)
                print("Checking desk",choice)
                page.mouse.click(*position(dx,dy))
                expect(page.locator("#target")).to_have_value(choice)
                expect(page.locator("#inspector")).to_be_visible()
                expect(canvas).to_have_attribute("data-camera","ready",timeout=15000)
                page.locator("#reset").click()
                expect(canvas).to_have_attribute("data-camera","ready",timeout=15000)
            page.mouse.move(*position(0,0))
            page.mouse.down()
            page.mouse.move(*position(1.8,1.4),steps=4)
            page.mouse.up()
            page.mouse.wheel(0,-120)
            page.locator("#reset").click()
            page.locator("#expand").click()
            expect(page.locator("#stage.expanded")).to_be_visible()
            page.keyboard.press("Escape")
            expect(page.locator("#stage.expanded")).to_have_count(0)
            print("PASS WebGL2, 3D desk selection, orbit, zoom, reset and expand")
        page.locator("#sample").click()
        page.locator("#drill").check()
        page.locator("#start").click()
        expect(page.locator(".busy")).to_have_count(2,timeout=10000)
        page.screenshot(path="office-desktop.png",full_page=True)
        expect(page.locator("#retry")).to_be_visible(timeout=15000)
        def task():
            return page.request.get(url+"/api/office").json()["tasks"][0]
        before=task()
        assert before["mode"]=="simulation" and before["kind"]=="compare"
        assert before["jobs"][2]["state"]=="failed" and before["jobs"][1]["state"]=="done"
        assert page.request.get(url+"/api/office/1/download").status==409
        page.reload()
        page.locator("#retry").click(timeout=15000)
        expect(page.locator("#retry")).to_have_count(0)
        expect(page.get_by_text("Approve",exact=True)).to_be_visible(timeout=12000)
        page.screenshot(path="office-review.png",full_page=True)
        page.get_by_text("Approve",exact=True).click()
        with page.expect_download() as event:
            page.locator(".download").click()
        t=json.loads(event.value.path().read_text())
        assert t["status"]=="approved" and t["jobs"][2]["attempts"]==2
        assert before["jobs"][1] == t["jobs"][1]
        assert [j["attempts"] for j in t["jobs"]] == [1,1,2,1]
        assert "durable retry queue" in t["jobs"][3]["output"]
        assert t["requests"] == 0
        print("PASS supplier timeout, pre-approval block, reload, selective retry [1,1,2,1], unchanged analyst output")
        print("PASS desktop concurrent desks, recovery, reload, approval and download")
        page.set_viewport_size({"width":390,"height":844})
        page.get_by_role("button",name="Analyst",exact=True).click()
        expect(page.locator("#target")).to_have_value("analyst")
        page.locator("#title").fill("Summarize the workshop notes")
        page.locator("#kind").select_option("brief")
        page.locator("#notes").fill("Choose a topic\nPrepare materials\nRehearse the session")
        page.locator("#drill").uncheck()
        page.locator("#start").click()
        expect(page.locator(".busy")).to_have_count(1,timeout=10000)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(path="office-mobile.png",full_page=True)
        page.get_by_text("Reject",exact=True).click(timeout=12000)
        expect(page.locator("#results")).to_contain_text("Rejected")
        page.locator(".card").last.click()
        expect(page.locator(".download")).to_be_visible()
        assert not errors,errors
        print("PASS mobile intake, no horizontal overflow, rejection and task switch")
        page.emulate_media(reduced_motion="reduce")
        expect(page.locator("#viewport")).to_be_hidden()
        expect(page.locator("#floor h3")).to_have_count(4)
        page.locator(".room").nth(2).focus()
        page.keyboard.press("Enter")
        expect(page.locator("#target")).to_have_value("designer")
        print("PASS reduced-motion fallback and keyboard routing")
        browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=10)
