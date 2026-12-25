"""Codex stream and preflight checks. Only disposable, local fixture processes run."""
import asyncio
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from codex_bridge import MAX_EVENTS, MAX_LINE, Runner, RunnerError, looks_sensitive, parse


def transcript(*answers):
    rows = [{"type": "thread.started"}, {"type": "turn.started"}]
    for answer in answers:
        rows.append({"type": "item.completed", "item": {"type": "agent_message", "text": answer}})
    rows.append({"type": "turn.completed"})
    return "\n".join(map(json.dumps, rows)).encode()


class ParseTests(unittest.TestCase):
    def test_no_ambiguous_reply(self):
        answer = '{"task":1,"role":2,"text":"Example"}'
        self.assertEqual(parse(transcript(answer), 1, 2).text, "Example")
        for bad in [transcript(answer, answer), transcript('{"task":2,' + answer[1:]),
                    transcript('{"text":"Other",' + answer[1:]),
                    transcript(answer).replace(b'"item.completed"', b'"error","type":"item.completed"'),
                    transcript(answer) + b'\n{"type":"error"}']:
            with self.assertRaises(RunnerError):
                parse(bad, 1, 2)

    def test_budget_enforced_on_partial_lines_and_many_events(self):
        rows = [b'{"type":"thread.started"}', b'{"type":"turn.started"}']
        rows += [b'{"type":"item.updated","item":{"type":"reasoning"}}'] * MAX_EVENTS
        for raw in (b"x" * (MAX_LINE + 1), b"\n".join(rows)):
            with self.assertRaisesRegex(RunnerError, "safety limit"):
                parse(raw, 1, 2)

    def test_credential_screening(self):
        examples = ["sk-" + "x" * 24, "ghp_" + "x" * 18, "github_pat_" + "x" * 16,
                    "AKIA" + "Q" * 16, "Authorization: Bearer example-only",
                    "eyJexample.eyJpayload.signature", "API_KEY = simulated",
                    '{"password": "sample"}', "-----BEGIN " + "RSA PRIVATE KEY-----",
                    "https://name:sample@example.invalid", "client_secret: simulated"]
        for text in examples:
            self.assertTrue(looks_sensitive(text))
            with self.assertRaisesRegex(RunnerError, "Result withheld") as exc:
                parse(transcript(json.dumps(dict(task=1, role=2, text=text))), 1, 2)
            self.assertNotIn(text, str(exc.exception))
        self.assertFalse(looks_sensitive("Plan a workshop on password safety and API key rotation."))


# All paths are temporary. The fixture never reads a real CLI installation or auth state.
FIXTURE = r'''
import json, pathlib, sys, time
args = sys.argv[1:]
with (pathlib.Path.cwd().parent / "calls").open("a") as f:
    print(" ".join(args[:2]), file=f)
if args == ["login", "status"]:
    print("Logged in using ChatGPT", file=sys.stderr)
    sys.exit()
if args == ["exec", "--help"]:
    print("--json --ephemeral --ignore-user-config --output-schema --skip-git-repo-check --sandbox --disable")
    sys.exit()
data = json.loads(sys.stdin.read().splitlines()[-1])
print('{"type":"thread.started","thread_id":"private-id"}')
print('{"type":"turn.started"}', flush=True)
if data["request"] == "Blocked":
    print('{"type":"item.started","item":{"type":"command_execution","command":"private"}}', flush=True)
    time.sleep(20)
time.sleep(.35)
print('{"type":"item.completed","item":{"type":"reasoning","text":"private reasoning"}}')
reply = json.dumps(dict(task=1, role=2, text="Try the short outline."))
print(json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=reply))))
print('{"type":"turn.completed","usage":{"output_tokens":7,"unknown":9}}')
'''


@unittest.skipUnless(os.name == "posix", "POSIX process groups required")
class ProcessTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        binary = root / "fixture"
        binary.write_text("#!" + sys.executable + "\n" + FIXTURE)
        binary.chmod(0o700)
        for part in ("work", "auth"):
            (root / part).mkdir(mode=0o700)
        self.runner = Runner(binary, root / "work", root / "auth", timeout=5, fixture=True)
        self.calls = self.runner.root / "calls"
        self.task = dict(id=1, title="Brief", notes="One page")

    async def test_preflight_does_not_infer(self):
        self.assertIsNone(await self.runner.preflight())
        self.assertEqual(self.calls.read_text().splitlines(), ["login status", "exec --help"])
        self.assertEqual(list(self.runner.root.iterdir()), [self.calls])
        with self.assertRaisesRegex(RunnerError, "could not run safely"):
            await replace(self.runner, auth_home=self.runner.root).preflight()
        with self.assertRaisesRegex(RunnerError, "could not run safely"):
            await replace(self.runner, model="sk-" + "x" * 24).preflight()
        self.runner.binary.write_text(self.runner.binary.read_text().replace("--json", "--other"))
        with self.assertRaisesRegex(RunnerError, "Incompatible Codex CLI"):
            await self.runner.preflight()

    async def test_progress_precedes_completion_and_stream_stays_private(self):
        progress = []
        turn = asyncio.Event()

        def signal(label):
            progress.append(label)
            if label == "Turn started":
                turn.set()

        work = asyncio.create_task(self.runner.run(self.task, 2, "Brief", lambda: None, progress=signal))
        await asyncio.wait_for(turn.wait(), 4)
        self.assertFalse(work.done())
        answer = await work
        self.assertEqual(answer.text, "Try the short outline.")
        self.assertEqual(answer.usage, {"output_tokens": 7})
        self.assertEqual(progress, ["Turn started", "Reply received", "Turn completed"])
        self.assertEqual(list(self.runner.root.iterdir()), [self.calls])

    async def test_unexpected_tool_terminates_before_timeout(self):
        progress = []
        with self.assertRaisesRegex(RunnerError, "Unexpected tool"):
            await self.runner.run(self.task | dict(title="Blocked"), 2, "Brief", None, progress.append)
        self.assertEqual(progress, ["Turn started"])
        self.assertEqual(list(self.runner.root.iterdir()), [self.calls])

    async def test_sensitive_input_cannot_start_a_process(self):
        with self.assertRaisesRegex(RunnerError, "Remove potential credentials"):
            await self.runner.run(self.task | dict(notes="API key: example-only"), 2, "Brief", None)
        self.assertFalse(self.calls.exists())
