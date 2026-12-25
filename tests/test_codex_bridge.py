"""End-to-end subprocess contracts using only synthetic data."""
import asyncio
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import create_app
from codex_bridge import Runner, RunnerError
from office import Office, Preview, Task, status


def fixture(root):
    root = Path(root)
    for part in ("work", "auth"):
        (root/part).mkdir(mode=0o700)
    binary = root / "fixture"
    binary.write_text("#!" + sys.executable + "\n" + Path(__file__).with_name("cli_fixture.py").read_text())
    binary.chmod(0o700)
    return Runner(binary, root/"work", root/"auth", model="fixture-only", timeout=5, fixture=True)


def request(title="Draft an agenda"):
    return dict(title=title, kind="general", notes="Workshop $HOME ; literal only", mode="codex",
                codex_consent=True)


@unittest.skipUnless(os.name == "posix", "POSIX process groups required")
class BridgeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.runner = fixture(self.root)
        self.path = self.root/"office.db"
        self.office = Office(self.path, delay=0, runner=self.runner)

    def snapshot(self):
        with self.office.connect() as db:
            return self.office.tasks(db)[0]

    def reviewed(self, title="Draft an agenda"):
        task = Task(**request(title))
        draft = task.model_copy(update={"codex_consent":False})
        ticket = self.office.preview(Preview(task=draft), "fixture")["ticket"]
        return self.office.add(task, "fixture", ticket)

    async def call(self, name, runner=None):
        return await (runner or self.runner).run(dict(id=7, title=name, notes="a b ; $()"), 2,
                                                  "Prepare a plan", lambda:None)

    async def test_fresh_process_per_role_minimal_retention(self):
        self.reviewed()
        await self.office.step(0)
        with patch.dict(os.environ, TEST_INHERIT="do not inherit"):
            await asyncio.gather(self.office.step(1),self.office.step(2))
        await self.office.step(3)
        t=self.snapshot()
        self.assertEqual(status(t),"review")
        self.assertEqual(t["cli_runs"],2)
        self.assertEqual(t["requests"],0)
        self.assertEqual(t["jobs"][1]["usage"]["cached_input_tokens"],8)
        for token in ["never-store", "private intermediate", "sensitive diagnostic", str(self.root)]:
            self.assertNotIn(token,json.dumps(t))
        self.assertEqual(list(self.runner.root.iterdir()),[])
        self.assertIsNone((await self.call("Unknown")).usage)

    async def test_rejected_results(self):
        for name in ("Tool","Crossed","Stale","Malformed","Fail","Exit","Truncated","Large"):
            with self.subTest(name=name):
                with self.assertRaises(RunnerError):
                    await self.call(name)
                self.assertEqual(list(self.runner.root.iterdir()),[])

    async def test_timeout_and_auth(self):
        with self.assertRaisesRegex(RunnerError,"timed out"):
            await self.call("Wait",replace(self.runner,timeout=.5))
        self.assertEqual(list(self.runner.root.iterdir()),[])
        binary=self.runner.binary
        binary.write_text(binary.read_text().replace("Logged in using ChatGPT","Different auth"))
        with self.assertRaisesRegex(RunnerError,"ChatGPT"):
            await self.call("Wait")

    async def test_cancel_preserves_completed_work_and_releases_loop(self):
        self.reviewed("Wait")
        await self.office.step(0)
        await self.office.step(1)
        work=asyncio.create_task(self.office.step(2))
        async with asyncio.timeout(4):
            while self.snapshot()["cli_runs"]<2:
                await asyncio.sleep(.02)
            self.office.action(1,"cancel")
            await work
        t=self.snapshot()
        self.assertEqual(status(t),"cancelled")
        self.assertEqual(t["jobs"][1]["state"],"done")
        self.assertEqual(t["jobs"][2]["state"],"cancelled")
        self.assertEqual(list(self.runner.root.iterdir()),[])
        self.assertFalse(await self.office.step(3))
        self.reviewed()
        await self.office.step(0)
        self.assertTrue(await self.office.step(2))

    async def test_restart_requires_renewed_consent(self):
        self.reviewed()
        await self.office.step(0)
        await self.office.step(1)
        office=Office(self.path,runner=self.runner)
        office.recover()
        self.assertFalse(await office.step(2))
        client=TestClient(create_app(self.path,runner=self.runner))
        for headers in ({},{"X-Office-Consent":"codex"}):
            self.assertEqual(client.post("/api/office/1/retry",headers=headers).status_code,409)
        headers = {"X-Office-Consent":"fixture", "X-Office-Client":"desk"}
        self.assertEqual(client.post("/api/office/1/retry", headers=headers).status_code,409)
        preview = client.post("/api/office/codex/preview", headers=headers, json={"retry_id":1}).json()
        self.assertEqual([d["name"] for d in preview["desks"]], ["Designer"])
        headers["X-Office-Review"] = preview["ticket"]
        self.assertEqual(client.post("/api/office/1/retry", headers=headers).status_code,200)
        self.assertFalse(await office.step(1))
        self.assertTrue(await office.step(2))
        self.assertEqual(self.snapshot()["cli_runs"],2)

    def test_consent_and_no_idle_invocation(self):
        with TestClient(create_app(self.path,runner=self.runner)) as c:
            meta=c.get("/api/office").json()
            self.assertTrue(meta["codex"]["fixture"])
            self.assertEqual(meta["tasks"],[])
            for headers,body in [({},request()),({"X-Office-Consent":"codex"},request()),
                                 ({"X-Office-Consent":"fixture"},request()|{"codex_consent":False})]:
                self.assertEqual(c.post("/api/office",json=body,headers=headers).status_code,409)
            self.assertEqual(c.post("/api/office",json=request()|{"cwd":"/"},headers={"X-Office-Consent":"fixture"}).status_code,422)
            self.assertEqual(c.post("/api/office",json=request(),headers={
                "Origin":"https://invalid.example","X-Office-Consent":"fixture"}).status_code,403)
            self.assertEqual(c.get("/api/office").json()["tasks"],[])

    def test_paths_and_configuration(self):
        r=self.runner
        cfg=dict(OFFICE_CODEX_ENABLED="1",OFFICE_CODEX_BIN=str(r.binary),
                 OFFICE_CODEX_HOME=str(r.auth_home),OFFICE_CODEX_WORKDIR=str(r.root))
        with patch.dict(os.environ,cfg,clear=True):
            self.assertFalse(Runner.configured().fixture)
            with patch.dict(os.environ,OFFICE_CODEX_MODEL="--unsafe"):
                self.assertIsNone(Runner.configured())
            link=self.root/"link"
            link.symlink_to(r.root)
            with patch.dict(os.environ,OFFICE_CODEX_WORKDIR=str(link)):
                self.assertIsNone(Runner.configured())
            r.root.chmod(0o755)
            self.assertIsNone(Runner.configured())
            r.root.chmod(0o700)
            (r.auth_home/"config.toml").touch()
            self.assertIsNone(Runner.configured())
