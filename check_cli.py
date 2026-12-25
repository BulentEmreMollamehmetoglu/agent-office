"""Sunroom browser regression using only the disposable demo executable."""
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
from unittest.mock import patch

from playwright.sync_api import sync_playwright, expect
import uvicorn

from app import create_app
from demo_codex import demo_runner


def exercise(page, url, evidence, use_gl):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(20000)
    expect.set_options(timeout=20000)
    find = page.locator

    def tasks():
        return page.request.get(url + "/api/office").json()["tasks"]

    def capture(name):
        if evidence:
            page.screenshot(path=evidence / name, full_page=name != "run-review.png")

    def review(selector="#start"):
        find(selector).click()
        expect(find("#runDialog")).to_be_visible()
        expect(find("#reviewMode")).to_contain_text("Test CLI · no inference")
        expect(find("#codexConsent")).not_to_be_checked()
        expect(find("#confirmRun")).to_be_disabled()

    def confirm():
        find("#codexConsent").check()
        find("#confirmRun").click()
        expect(find("#runDialog")).to_be_hidden()

    page.goto(url)
    expect(find("#mode")).to_have_value("simulation")
    if use_gl:
        expect(find("#stage.is3d")).to_be_visible()
        assert find("#studio").evaluate("c => !!c.getContext('webgl2')")
    find("#checkCli").click()
    expect(find("#cliStatus")).to_contain_text("Ready")
    find("#codexSample").click()
    expect(find("#target")).to_have_value("analyst")
    expect(find("#mode")).to_have_value("codex")
    review()
    expect(find("#reviewCount")).to_contain_text("1 SPECIALIST RUN")
    expect(find("#reviewNotes")).to_have_text(find("#notes").input_value())
    expect(find("#reviewDesks")).to_contain_text("Analyst")
    capture("run-review.png")
    find("#codexConsent").check()
    find("#dismissRun").click()
    assert not tasks()
    review()
    assert not tasks()
    confirm()
    expect(find("#approved")).to_be_visible()
    expect(find("#results")).to_contain_text("Scripted example")
    expect(find("#results")).to_contain_text("Test data")
    expect(find("#events")).to_contain_text("Turn started")
    expect(find("#stats")).to_contain_text("1 test CLI run")
    expect(find("#saveResult")).to_have_count(0)
    assert page.request.get(url + "/api/office/1/result.txt").status == 409
    assert page.request.get(url + "/api/office/1/download").status == 409
    capture("run-output.png")
    find("#approved").click()
    with page.expect_download() as txt:
        find("#saveResult").click()
    with page.expect_download() as event:
        find(".download").click()
    result = json.loads(event.value.path().read_text())
    output = txt.value.path().read_text(encoding="utf-8")
    assert result["codex_fixture"] and result["status"] == "approved"
    assert result["cli_runs"] == 1 and result["plan"] == [1]
    assert result["jobs"][3]["output"] in output and "Test CLI · no inference" in output
    assert all(x not in str(result) for x in ("never-store","private intermediate","ticket","sensitive diagnostic"))
    if evidence:
        txt.value.save_as(evidence / "test-result.txt")
        event.value.save_as(evidence / "test-result.json")
    print("PASS check, explicit one-desk review, dismissed preview, fresh consent, event log, export gates")
    if use_gl:
        print("PASS real WebGL2 office with a scripted executable")
    page.emulate_media(reduced_motion="reduce")
    find("#title").fill("Plan a team workshop")
    find("#target").select_option("ceo")
    review()
    expect(find("#reviewCount")).to_contain_text("2 SPECIALIST RUNS")
    confirm()
    expect(find("#results h2")).to_have_text("Plan a team workshop")
    expect(find("#approved")).to_be_visible()
    expect(find("#results")).to_contain_text("Synthetic result for desk 2")
    find("#rejected").click()
    expect(find("#results")).to_contain_text("Rejected")
    assert page.request.get(url + "/api/office/2/result.txt").status == 409
    print("PASS two separate processes, rejection and blocked result")
    find("#title").fill("Wait")
    review()
    confirm()
    expect(find("#results h2")).to_have_text("Wait")
    expect(find("#results")).to_contain_text("Synthetic result for desk 1")
    expect(find("#events")).to_contain_text("Turn started")
    find("#cancel").click()
    expect(find("#results")).to_contain_text("Cancelled")
    expect(find("#results")).to_contain_text("Synthetic result for desk 1")
    expect(find(".download")).to_have_count(0)
    find("#title").fill("Stale")
    find("#target").select_option("analyst")
    review()
    confirm()
    expect(find("#retry")).to_be_visible()
    page.reload()
    expect(find("#mode")).to_have_value("simulation")
    page.set_viewport_size({"width":390,"height":844})
    review("#retry")
    expect(find("#reviewDesks")).to_contain_text("Attempt 2/2")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert find("#runDialog").evaluate("e => e.scrollWidth <= e.clientWidth")
    capture("run-retry.png")
    confirm()
    expect(find("#results")).to_contain_text("Attempt limit reached")
    assert tasks()[0]["cli_runs"] == 2
    find("#mode").select_option("codex")
    find("#title").fill("Credential screening")
    find("#notes").fill("password=synthetic-example")
    find("#start").click()
    expect(find("#error")).to_contain_text("credentials")
    expect(find("#runDialog")).to_be_hidden()
    assert len(tasks()) == 4
    assert not errors, errors
    print("PASS partial cancellation, reload, mobile retry, attempt bound and sensitive input refusal")


def main():
    evidence = Path(os.environ["CLI_EVIDENCE"]) if os.getenv("CLI_EVIDENCE") else None
    if evidence:
        evidence.mkdir(parents=True, exist_ok=True)
    use_gl = os.getenv("CHECK_WEBGL") == "1"
    off = {"OFFICE_CODEX_ENABLED":"0","AGENT_LAB_LOCAL_MODEL":"","ESSAY_LOCAL_MODEL":""}
    with patch.dict(os.environ, off), tempfile.TemporaryDirectory() as temp, socket.socket() as sock:
        root = Path(temp).resolve()
        runner = demo_runner(root)
        app = create_app(root / "test.db", runner=runner)
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(.05)
            assert server.started
            with sync_playwright() as pw:
                args = ["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"] if use_gl else []
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"), args=args)
                try:
                    page = browser.new_page(reduced_motion="no-preference" if use_gl else "reduce",
                                            viewport={"width":1440, "height":1050})
                    exercise(page, f"http://127.0.0.1:{sock.getsockname()[1]}", evidence, use_gl)
                finally:
                    browser.close()
        finally:
            server.should_exit = True
            thread.join(10)
        assert not list(runner.root.iterdir())


if __name__ == "__main__":
    main()
