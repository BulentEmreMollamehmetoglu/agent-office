"""Exercise the real planning room through Chromium, using a disposable database."""
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
import uvicorn

from app import create_app


def exercise(page, url, use_gl, evidence):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(20000)
    expect.set_options(timeout=20000)
    find = page.locator

    def capture(name):
        if evidence:
            page.screenshot(path=evidence / name, full_page=True)

    def snapshot():
        response = page.request.get(url + "/api/office")
        assert response.ok
        return response.json()

    page.goto(url)
    initial = snapshot()
    assert not initial["tasks"] and not initial["rooms"]
    assert not initial["local"] and not initial["codex"]["enabled"]
    if use_gl:
        expect(find("#stage.is3d")).to_be_visible()
        assert find("#studio").evaluate("c => !!c.getContext('webgl2')")

    find("#createRoom").click()
    expect(find("#roomDialog")).to_be_visible()
    capture("pilot-setup.png")
    find("#saveRoom").click()
    expect(find("#roomDialog")).to_be_hidden()
    expect(find("#floor h3")).to_have_text(["CEO", "Planner", "Auditor", "Reviewer"])
    room = snapshot()["rooms"][0]
    room_id = str(room["id"])
    assert room["budget"] == 90 and room["revision"] == 1
    expect(find("#roomPicker")).to_have_value(room_id)
    find("#sample").click()
    find("#drill").check()
    find("#start").click()
    expect(find("#floor .busy")).to_have_count(2)
    capture("pilot-desktop.png")

    expect(find("#retry")).to_be_visible()
    failed = snapshot()["tasks"][0]
    assert failed["mode"] == "simulation" and failed["room"] == room
    assert failed["jobs"][1]["state"] == "done" and failed["jobs"][2]["state"] == "failed"
    assert failed["jobs"][1]["skill"] == "schedule" and failed["jobs"][2]["skill"] == "audit"
    download = url + f"/api/office/{failed['id']}/download"
    assert page.request.get(download).status == 409
    plan_url = url + f"/api/office/{failed['id']}/plan.txt"
    assert page.request.get(plan_url).status == 409
    page.reload()
    expect(find("#roomPicker")).to_have_value(room_id)
    find("#retry").click()
    expect(find("#approved")).to_be_visible()
    expect(find("#results")).to_contain_text("85 of 90 min planned")
    expect(find("#results")).to_contain_text("115 min requested")
    assert page.request.get(download).status == 409
    expect(find("#progress")).to_have_attribute("value", "4")
    assert page.request.get(plan_url).status == 409
    capture("pilot-review.png")
    find("#approved").click()
    with page.expect_download() as saved:
        find(".download").click()
    exported = json.loads(saved.value.path().read_text(encoding="utf-8"))
    assert exported["status"] == "approved" and exported["room"] == room
    assert exported["jobs"][1] == failed["jobs"][1]
    assert [job["attempts"] for job in exported["jobs"]] == [1, 1, 2, 1]
    assert exported["requests"] == exported.get("cli_runs", 0) == 0
    if evidence:
        saved.value.save_as(evidence / "pilot-export.json")
    with page.expect_download() as plan:
        find("#savePlan").click()
    text = plan.value.path().read_text(encoding="utf-8")
    assert exported["jobs"][3]["output"] in text and "Local simulation" in text
    if evidence:
        plan.value.save_as(evidence / "pilot-plan.txt")
    print("PASS approved text plan matches the reviewed output")
    print("PASS simulated team, failure, reload, selective retry, preserved schedule and approval gate")

    page.set_viewport_size({"width": 390, "height": 844})
    find("#editRoom").click()
    find("#roomBudget").fill("120")
    find("#partnerName").fill("Finisher")
    find("#partnerSkill").select_option("checklist")
    find("#saveRoom").click()
    expect(find("#roomDialog")).to_be_hidden()
    updated = snapshot()["rooms"][0]
    assert updated["revision"] == 2 and updated["budget"] == 120
    assert page.request.get(download).json() == exported
    expect(find("#results")).to_contain_text("Auditor")
    expect(find("#floor h3")).to_have_text(["CEO", "Planner", "Finisher", "Reviewer"])
    expect(find("#floor .done")).to_have_count(0)
    page.get_by_text("Original task list", exact=True).click()
    find("#reuseList").click()
    expect(find("#notes")).to_have_value(exported["notes"])
    assert len(snapshot()["tasks"]) == 1
    page.emulate_media(reduced_motion="reduce")
    expect(find("#viewport")).to_be_hidden()
    find("#floor .room").nth(2).focus()
    page.keyboard.press("Enter")
    expect(find("#target")).to_have_value("designer")
    find("#title").fill("Pack a personal sketch kit")
    find("#notes").fill("P1 | 20 | Sharpen pencils\nP2 | 10 | Pack brushes")
    find("#drill").uncheck()
    find("#start").click()
    expect(find("#approved")).to_be_visible()
    expect(find("#results")).to_contain_text("Finisher")
    task = snapshot()["tasks"][0]
    assert task["room"] == updated and task["mode"] == "simulation"
    assert task["plan"] == [2] and task["jobs"][1]["state"] == "skipped"
    finisher = task["jobs"][2]
    assert finisher["skill"] == "checklist" and finisher["role"] == "Finisher"
    review = task["jobs"][3]["output"]
    assert finisher["output"] and finisher["output"] in review and "Sharpen pencils" in review
    assert "Planner" not in review and "Auditor" not in review
    assert task["requests"] == task.get("cli_runs", 0) == 0
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    capture("pilot-mobile.png")
    find("#rejected").click()
    expect(find("#results")).to_contain_text("Rejected")
    assert page.request.get(url + f"/api/office/{task['id']}/download").status == 409
    find("#roomPicker").select_option("0")
    expect(find("#cards .card")).to_have_count(0)
    expect(find("#floor h3")).to_have_text(["CEO", "Analyst", "Designer", "Reviewer"])
    find("#roomPicker").select_option(room_id)
    expect(find("#cards .card")).to_have_count(2)
    find("#cards .card").last.click()
    expect(find(".download")).to_be_visible()
    assert page.request.get(download).json() == exported
    assert page.request.get(plan_url).text() == text
    # A second operator tab changes the active profile while a draft is open.
    find("#notes").fill("P1 | 10 | Preserve this draft")
    changed = page.request.post(url + "/api/office/rooms", data=updated | {"budget": 60})
    assert changed.ok
    expect(find("#roomChanged")).to_be_visible()
    expect(find("#start")).to_be_disabled()
    find("#acceptRoom").click()
    expect(find("#roomSummary")).to_contain_text("60 min")
    expect(find("#notes")).to_have_value("P1 | 10 | Preserve this draft")
    expect(find("#start")).to_be_enabled()
    assert len(snapshot()["tasks"]) == 2
    print("PASS competing room update requires acknowledgement and preserves the draft")
    assert not errors, errors
    print("PASS mobile room edit, immutable history, keyboard checklist routing, rejection and room isolation")


def main():
    use_gl = os.getenv("CHECK_WEBGL") == "1"
    evidence = Path(os.environ["PILOT_EVIDENCE"]) if os.getenv("PILOT_EVIDENCE") else None
    if evidence:
        evidence.mkdir(parents=True, exist_ok=True)
    disabled = {"ESSAY_LOCAL_MODEL": "", "AGENT_LAB_LOCAL_MODEL": "", "OFFICE_CODEX_ENABLED": "0"}
    with patch.dict(os.environ, disabled), tempfile.TemporaryDirectory() as temp, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        app = create_app(Path(temp) / "pilot.db")
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                assert thread.is_alive() and time.monotonic() < deadline, "Office failed to start"
                thread.join(.05)
            with sync_playwright() as pw:
                args = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] if use_gl else []
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"), args=args)
                try:
                    page = browser.new_page(viewport={"width": 1440, "height": 1050},
                                            reduced_motion="no-preference" if use_gl else "reduce")
                    exercise(page, url, use_gl, evidence)
                finally:
                    browser.close()
        finally:
            server.should_exit = True
            thread.join(10)


if __name__ == "__main__":
    main()
