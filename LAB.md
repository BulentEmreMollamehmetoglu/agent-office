# Agent Lab

**A local-first operations dashboard for a four-role editorial-agent pipeline.**

Plan, research, draft and review a synthetic YouTube educational topic. Each role consumes a durable checkpoint, works only when a stage is queued and hands its result to the next role. If a worker fails, the scheduler retries within a fixed budget; a reviewer rejects unsupported citations. A person decides whether to export the final draft locally. This is an original agent-assisted portfolio prototype, not a real YouTube automation service.

## 60-second interview demo

Run `python demo.py` in fixture mode: it exits nonzero if any claimed outcome changes. Then open the dashboard and replay the same scenarios visually. Start with the bad citation: a generated draft is not an approved artifact. Show the rejected reviewer checkpoint, then recover from the writer stage without rerunning planning or research. The tradeoff is explicit: SQLite and fenced leases give durable, understandable single-machine coordination, not a distributed production queue.

## Architecture

```mermaid
flowchart LR
    Human[Operator] --> Intake[Queue topic]
    Intake --> P[Planner worker]
    P --> R[Researcher worker]
    R --> W[Writer worker]
    W --> V[Reviewer worker]
    V -->|Validated| H[Human approval]
    H -->|Approve| E[Local JSON export]
    H -->|Reject| S[Stop]
    V -->|Invalid| F[Bounded retry / fail]
    F -->|Human recovery| W
    P --- D[(SQLite jobs / checkpoints / events)]
    R --- D
    W --- D
    V --- D
    D --> UI[Dashboard + measured activity]
```

**Stack:** Python 3.12, FastAPI, SQLite, vanilla HTML/CSS/JavaScript; four condition-waiting worker threads, one per role.

## Run it

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python demo.py
python app.py
```

On macOS/Linux use `python3 -m venv .venv`, then `source .venv/bin/activate`. Open [http://127.0.0.1:8767/lab](http://127.0.0.1:8767/lab). The API interface is at [http://127.0.0.1:8767/docs](http://127.0.0.1:8767/docs). This is a loopback-only service, and the database is initialized automatically.

### Walkthrough

1. Queue an educational topic with **Research fails once**. The first research attempt fails; a single retry succeeds. Inspect the four role metrics and timeline. The final state is awaiting approval.
2. Review the writer checkpoint and the reviewer verdict. Approve local export, then download the JSON draft. Nothing is posted.
3. Queue **Writer uses invalid citation**. The reviewer refuses the unsupported citation, retries once, then marks the run failed. Export remains blocked.
4. Click **Recover from checkpoint**. The scheduler restarts at the writer stage with the injected fault cleared; planner and researcher checkpoints are retained. The run returns to awaiting approval.
5. Refresh the browser or stop/restart the app using the same database: case history and checkpoint state persist. Select another topic to see separate runs.
6. Click **Replay usage fixture** to inspect the counts from the included synthetic Codex-shaped JSONL fixture.

The dashboard displays database-backed role activity rather than animation or prerecorded visual states. Its refresh interval is 800 ms; short stages can complete between refreshes, but all events remain recorded.

## Reliability and guardrails

- **Claims, evidence and human gate:** fixture sources are fixed; the writer emits structured claims and evidence IDs. The reviewer compares the citations and text to known source content before human approval. These narrow fixtures test structural grounding, not open-ended fact-checking.
- **Durable orchestration:** SQLite stores one job per stage, checkpoint output and event history. A transaction finalizes each stage and queues the next.
- **Worker ownership:** claims take an exclusive transaction, with ten-second leases and unique tokens. Expired leases are reclaimed and stale workers cannot commit. Each stage has at most two attempts. One explicit operator recovery is available after failure; review failure rewinds to the writer.
- **Idle behavior:** role threads wait on a condition, with a low-cost timed sweep for stale leases. No model invocation occurs while idle; there is still local process/CPU overhead.
- **Bounded local actions:** no platform integrations, publishing, browser, arbitrary shell commands or external research. A human approval tied to the current artifact digest only unlocks a local JSON download.
- **Measured runtime:** each finished or failed attempt records measured local compute duration, serialized input/output bytes, and optional provider attempts. These are not billed tokens or estimated cost. Crash-before-recording may omit an attempt; this is not a billing ledger.

## Optional local-model writer adapter

By default all four roles are deterministic synthetic implementations: zero model calls and no paid API usage. A separate opt-in writer adapter supports an **OpenAI-compatible loopback endpoint** (e.g., a local model server configured by you). It sends only the retrieved synthetic source facts, requests structured claims, and remains behind the same deterministic reviewer.

```powershell
$env:AGENT_LAB_LOCAL_MODEL="model-you-installed-locally"
$env:AGENT_LAB_MODEL_ENDPOINT="http://127.0.0.1:11434/v1/chat/completions"
python app.py
```

Linux/macOS: export the same environment variables before starting. Strict literal IPv4 loopback endpoint validation disallows external URLs, credentials, arbitrary paths and redirects. There is no auto-discovery, API key, proxy or fallback to remote services. Only normal-mode writer jobs use the adapter. Configure a genuinely local model, not a forwarding service. The test suite uses a fake local HTTP server only; no real model was launched and no live model quality or pricing was measured.

## Codex JSONL replay

`fixtures/codex-usage-demo.jsonl` is an invented event stream in the documented-style `turn.completed` format, totaling 200 input tokens, 60 cached input tokens and 54 output tokens over two events. The bounded replay parser counts recognized usage objects and ignores other events. These numbers are illustrative fixture data, not the lab's token usage and not read from a real Codex account. It never interprets or executes a command.

## Verification

17 automated tests cover queue isolation and contention, fenced lease expiry, checkpoint restart, transient recovery, bad-citation blocking and explicit recovery, review/export boundaries, API lifecycle, fixture usage parsing, and fake localhost provider integration. See [verification output](docs/verification.md) and run `python demo.py` for a dependency-light, self-checking walkthrough. Both commands are wired into the GitHub Actions workflow; the demo requires no model credentials.

## Inspiration and provenance

The general idea of on-demand agents, role visibility, bounded loops and human-controlled publication was inspired by Selma’s essays [The company](https://www.selma.codes/blog/a-sirketi) and [Sleeping agents](https://www.selma.codes/blog/uyuyan-ajanlar). This independent agent-assisted implementation uses original source, interface and synthetic data; it does not incorporate the reference project's source or assets. The focus is durable state, lease fencing, controlled recovery and a local educational workflow.

## Limitations

Single-machine demonstration with SQLite; no authenticated multi-user access, production queue, live web research, real editor, video generation, publishing permissions, arbitrary filesystem access or commercial usage claims. A real deployment needs authorization, tenant boundaries, protected storage, queue backups, distributed coordination, richer provenance, provider-specific token accounting and independent model output evaluations. Keep this server on loopback and use only fictional data.
