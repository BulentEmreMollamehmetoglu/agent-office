"""Synthetic replacement process. No inference, network or authentication."""
import json
import os
from pathlib import Path
import sys
import time

if __name__ != "__main__":
    raise RuntimeError("Run as a fixture subprocess only.")

args = sys.argv[1:]
if args == ["login", "status"]:
    print("Logged in using ChatGPT", file=sys.stderr)
    sys.exit()
if args == ["exec", "--help"]:
    print("--json --ephemeral --ignore-user-config --output-schema --skip-git-repo-check --sandbox --disable")
    sys.exit()
# Fail closed if the integration relaxes a tested boundary.
assert args[:3] == ["--ask-for-approval", "never", "exec"]
assert args[-1] == "-" and args[args.index("--sandbox")+1] == "read-only"
assert "--json" in args and "--ephemeral" in args and "--ignore-user-config" in args
assert "--trust" not in args and "--add-dir" not in args and "--search" not in args
assert "shell_tool" in args and "apps" in args and "hooks" in args
assert "plugins" in args and "multi_agent" in args
assert 'web_search="disabled"' in args and 'mcp_servers={}' in args
assert json.loads(Path("response.json").read_text())["additionalProperties"] is False
assert not ({"OPENAI_API_KEY", "CODEX_API_KEY", "GITHUB_TOKEN", "TEST_INHERIT"} & set(os.environ))
assert Path.home() == Path.cwd()
data = json.loads(sys.stdin.read().splitlines()[-1])
assert data["notes"] not in args
assert Path.cwd().name.startswith("desk-%d-" % data["role"])
case = data["request"]


def emit(event, **extra):
    print(json.dumps(dict(type=event, **extra)), flush=True)


print("sensitive diagnostic must not persist", file=sys.stderr)
emit("thread.started", thread_id="never-store-this-thread")
emit("turn.started")
emit("item.completed", item={"type":"reasoning", "text":"never-store-this-reasoning"})
emit("item.completed", item={"type":"agent_message","phase":"commentary","text":"private intermediate"})
if case == "Wait" and data["role"] == 2:
    time.sleep(30)
if case == "Tool":
    emit("item.started", item={"type":"command_execution"})
if case == "Large":
    print("x"*150000)
if case == "Malformed":
    print("{")
if case == "Fail":
    emit("turn.failed", error={"message":"sensitive diagnostic"})
if case == "Pause":
    time.sleep(.75)
reply = dict(task=data["task"], role=data["role"], text="Synthetic result for desk %s" % data["role"])
if case == "Compare supplier timeout retries" and data["role"] == 1 and data["notes"] == (
        "Fictional supplier write timed out. Outcome unknown.\nNo duplicate protection. Order status lookup is available.\n"
        "A durable retry queue is available.\nCompare immediate retry with a retry queue and recommend a safe next step."):
    time.sleep(1.8)
    reply["text"] = (
        "Scripted example · Immediate retry can duplicate a successful write. "
        "A queue allows backoff but cannot eliminate duplicates. Look up order status first. "
        "Queue a bounded retry only after confirming the original write failed. "
        "If status remains unclear, pause for human reconciliation."
    )
if case == "Unsafe response":
    reply["text"] = "password=" + "synthetic-private-value"
if case == "Crossed":
    reply["role"] += 1
if case == "Stale":
    reply["task"] += 1
emit("item.completed", item={"type":"agent_message", "phase":"final_answer", "text":json.dumps(reply)})
if case != "Truncated":
    emit("turn.completed", usage=None if case=="Unknown" else
         dict(input_tokens=22,cached_input_tokens=8,output_tokens=9,reasoning_output_tokens=2))
sys.exit(1 if case == "Exit" else 0)
