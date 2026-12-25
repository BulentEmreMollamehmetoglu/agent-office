"""A disposable UI for inspecting the real subprocess flow with a scripted test CLI."""
import os
from pathlib import Path
import sys
import tempfile

import uvicorn

from app import create_app
from codex_bridge import Runner


def demo_runner(root):
    if os.name != "posix":
        raise RuntimeError("The CLI integration requires POSIX process groups.")
    for part in ("work", "auth"):
        (root / part).mkdir(mode=0o700)
    binary = root / "fixture"
    source = Path(__file__).resolve().with_name("tests") / "cli_fixture.py"
    if any(char.isspace() for char in sys.executable):
        raise RuntimeError("Use a Python executable path without spaces for the fixture.")
    binary.write_text("#!" + sys.executable + "\n" + source.read_text(encoding="utf-8"), encoding="utf-8")
    binary.chmod(0o700)
    return Runner(binary, root / "work", root / "auth", model="fixture-only", timeout=12, fixture=True)


def main():
    for setting in ("ESSAY_LOCAL_MODEL", "AGENT_LAB_LOCAL_MODEL", "OFFICE_CODEX_ENABLED"):
        os.environ.pop(setting, None)
    with tempfile.TemporaryDirectory(prefix="test-office-") as temp:
        root = Path(temp).resolve()
        app = create_app(root / "pilot.db", runner=demo_runner(root))
        print("Test CLI only. Scripted responses, no model. The temporary database is removed on exit.")
        print("Open http://127.0.0.1:8768/ and choose Load Codex example.")
        uvicorn.run(app, host="127.0.0.1", port=8768, access_log=False)


if __name__ == "__main__":
    main()
