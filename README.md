# Agent Office • Local task workspace

Plan a work session, review the output and keep a local record. The animated office reflects SQLite task state. **Simulation starts by default.** Planning uses deterministic rules. Live Codex is optional; a single real, review-gated editorial task was verified locally on 27 December 2026. See [live acceptance evidence](docs/live-codex-acceptance-2026-12-27.md).

## Everyday uses

- **Plan a 90-minute work block.** Create a planning room and paste the example below. See which tasks fit, which need more time and why. Save the approved schedule as text.
- **Prepare a meeting.** Choose Checklist for one specialist, route a prioritized list directly to that desk and print the result. Reuse the list tomorrow with a different budget.
- **Organize research notes.** Use Sunroom to summarize supplied lines or open the video editor for a script and storyboard. Review the sources yourself.

The office cannot independently verify facts, book your calendar, publish content or edit a repository. For persistent access from another device see the [owner-only hosting guide](HOSTING.md).

## Run

Use a Python 3.12 virtual environment, one app process per database, and a loopback address only.

    python -m pip install -r requirements.txt
    npm ci --ignore-scripts --no-audit --no-fund
    python app.py

If the bundle already contains node_modules/three, skip npm. For a Git checkout, the npm step installs the pinned Three.js dependency locally. No runtime CDN or remote scene assets are used. Without those modules or WebGL2, the desk list still supports the entire task flow.

## Try a personal planning room

1. Click **+ New room**. Save the suggested Focus room with 90 minutes, Planner on Schedule and Auditor on Capacity audit. Give each desk a different skill. The CEO and Reviewer remain fixed.
2. Select **Load example**. Check **Simulate a failure to test recovery** and click **Assign task**. The example uses synthetic notes. You can replace them with your own text.

       P1 | 35 | Draft outline
       P2 | 30 | Record narration
       P1 | 40 | Check references
       P3 | 10 | Back up notes

3. The CEO assigns both desks. The Planner saves a schedule. The Auditor fails once. Reload, click **Retry**, then inspect the saved Planner output and the Auditor's second attempt. The meter counts completed stages among the assigned desks, CEO and Reviewer.
4. The request totals 115 minutes. The 90-minute session fits the outline, references and backup in 85 minutes. Narration needs a 30-minute block and is deferred. Check those priorities. **Approve** enables **Save plan (.txt)** and **Download JSON**. **Reject** permanently closes the task without either download.
5. Click **Edit room**. Set the budget to 120, rename Auditor to Finisher and select Checklist. Save. The original task still shows the 90-minute revision in its results. Expand **Original task list** and choose **Reuse list in a new task**. Click the Finisher desk and assign the list. Only the checklist specialist works on that brief. The CEO and Reviewer still run.

**Rules and limits.** Use 1–12 nonblank lines in the form `priority | minutes | task`. Use P1, P2 or P3, whole minutes from 1 to 480, and 1–140 characters without a pipe for each task. Each entry retains its source line number. Whole tasks are considered in priority order, keeping input order within each priority. A task that will not fit is deferred and the next one is considered. Times start at 00:00 elapsed. The plan assumes independent tasks and does not optimize a calendar or enforce dependencies. The audit uses the same rule and reports demand by priority. The checklist is a printable text list.

**Storage and safety.** Up to six named planning rooms share four local workers and one 100-task database. They organize work and history within a single-user workspace. They do not isolate data between users. The same 3D room shows the selected team's names and recorded tasks. Changing rooms resets execution to Simulation. Draft text stays in memory per room while the page is open. Reload restores the selected room and submitted work. Unsaved drafts are lost on reload. Planning rooms accept only simulation, even when a provider is configured in Sunroom. The UI may run a failure drill. The scheduling calculations and checkpoints are real. Nothing is sent to a calendar, a model or another person.

### Interview walkthrough

Start a two-desk plan with the failure drill. Explain why an edit made between failure and retry must leave the plan reproducible. Room saves check the expected revision. Dispatch validates the same revision and copies the complete room into the task in one SQLite write transaction. Each job stores its role, skill, attempts and output. Worker completion checks the attempt number. Interruptions require explicit retry, so completed outputs survive. The reviewer recomputes the selected skills from that saved configuration and checks the text before offering approval. This detects mismatched packets but cannot validate the user's time estimates. Both export endpoints enforce the decision on the server and return only saved work.

For an automated demonstration, install the browser dependencies under **Verify** and run `python check_rooms.py`. Set `CHECK_WEBGL=1` to exercise the 3D view in software Chromium, and `PILOT_EVIDENCE=../pilot-evidence` to save synthetic screenshots and approved files. It starts a disposable loopback app, simulates a failure, reloads, retries, downloads both formats, changes the profile on a phone-sized viewport, tests single-desk routing, rejects that task and checks a concurrent edit. The normal Python suite also exercises restart recovery, stale revisions, concurrent writers, profile limits, preserved old records and blocked exports.

### Explore the studio

- Drag to orbit the room. Use the wheel or pinch gesture to zoom. Use the camera reset button to restore the original framing. Expand the scene for a closer view, then press Escape to return.
- Select a person, desk or nameplate to route a task. The Reviewer opens the current output. All four desks have keyboard controls below the scene. Switch to **Desk list** to pause 3D. A reduced-motion preference starts in that view.
- Sleeping, typing, error, inspection and approval poses follow the selected task and active jobs. An active job at another task takes priority at its desk. The displayed task number identifies it. A transfer appears when the browser observes an actual handoff. Very short jobs can finish between refreshes. Activity records are the source of truth.
- The office uses local simulation by default. Motion illustrates task transitions and does not imply an AI model ran. Workflow cards, results and download approval are below the floor.

The default is **Simulation**. Offline templates organize supplied lines as a plan, comparison checklist, extractive brief or custom outline. They cannot research a topic or perform external work. Type a request of up to 120 characters and optionally supply up to 12 lines (3,000 characters total). The UI uses the title when lines are omitted. Comparisons require at least two options. No automatic posting, shell execution, tools or private workspace access.

## Sunroom walkthrough

1. Click **Load example** to compare immediate retry with a retry queue after a supplier API timeout. This exact sample uses curated simulation text. It never contacts a supplier. Click **Assign task**. The CEO validates the routing choice and category against a fixed set of assignments. Watch both specialists work independently. Each desk displays the active task ID, or the selected task's checkpoint when idle. Select a task card for its events and outputs.
2. Try **Simulate a failure to test recovery** with a new simulation. The last assigned specialist fails once. Reload the page before pressing **Retry**. For the team example, only the Designer runs twice. Check that the Analyst’s first result survives. Restarting the app keeps queued jobs and marks interrupted work for explicit recovery.
3. The reviewer checks that every assigned output is present and assembles the packet. It does not check truth or quality. **Approve** unlocks a local JSON download. **Reject** closes the task without export. Decisions are final for the immutable task ID.
4. Select **Analyst** or **Designer** for a direct assignment. Only the selected specialist receives work. The CEO still validates routing and the reviewer still gates approval.

Four event-driven worker loops wake on dispatch, handoff, recovery or startup. There is no scheduled inference. A short display delay makes transitions visible. The browser reads task state every 650 ms. Each role has at most two attempts. SQLite stores up to 100 tasks in plaintext. Use --db another.db for another local workspace. This single-user prototype has no authentication, remote access, agent-specific folders, or long-term memory.

## Reviewed Codex runs

For a disposable walkthrough on POSIX, install the dependencies above, run `python demo_codex.py` and open http://127.0.0.1:8768/. Use a Python path without spaces. The test executable produces scripted responses and synthetic usage. No account or inference is involved. The temporary database disappears on exit. Native Windows supports the simulation path only. For CLI execution use a trusted POSIX environment with its own approved installation.

### Interview walkthrough

In Sunroom select **Check CLI**, **Load Codex example**, then **Review run**. Inspect the one Analyst assignment and the fictional supplier timeout. Dismiss and see that no task ran. Open it again, confirm and select **Start test**. Follow the fixed process events in Activity. Approve to download the result and JSON. In the test launcher use a two-desk task titled `Wait` to cancel after one desk finishes, or `Stale` to exercise rejected output and explicit retry.

Review tickets expire after 120 seconds and bind one submission to the reviewed inputs, assignments, configured mode, model, deadline and retry state. Restart discards tickets. The server checks for common credential patterns in requests and results. This cannot detect all secrets. Use non-sensitive text only. Only fixed progress labels are logged from the event stream. A result needs matching IDs, a single final reply, a completed turn and a successful exit. An approved download contains saved output. No publishing operation exists.

### Live mode

The default simulation runs without a model. **Codex CLI** is a separate, opt-in remote mode. It sends the task title, supplied notes, numeric IDs and fixed assignment to OpenAI for each selected specialist. A team assignment can start two independent CLI runs. A retry can consume more account usage. [Account authentication](https://developers.openai.com/codex/auth/) does not establish that a run is free. Check [plan limits and possible overages](https://developers.openai.com/codex/pricing/) first. Approval at the end controls export. Consent before dispatch controls sending the task.

### Operator setup

1. Use a trusted, single-user POSIX host with Python 3.12 and an approved, current [Codex CLI](https://developers.openai.com/codex/cli/reference/) installation. Prefer a dedicated OS account or container with no unrelated files, secrets or connected tools. Use the complete official CLI package, including its version-matched code-mode host when the selected model requires it. A standalone CLI executable may lack that component. Use an absolute, resolved executable path owned by you or root, without group or world write access. The child PATH is /usr/bin:/bin.
2. Choose two separate private directories owned by that account, with mode 0700 and no symlinks. Use an empty scratch root outside a project. Choose an existing, dedicated Codex home already authenticated with ChatGPT. Exclude custom configuration, skills, hooks, rules, project instructions and integrations. The app never opens credential or session files, signs in, or accepts keys via its API. The CLI itself needs its normal auth store. Do not copy credentials into the project.
3. Replace the example paths below. If the status check does not confirm ChatGPT, stop. Do not paste its output into logs or chat. Check CLI flags with the help command. Keep the integration off if safety switches, account limits or billing are uncertain.

        export OFFICE_CODEX_BIN=/opt/codex/bin/codex
        export OFFICE_CODEX_HOME=/absolute/private/office-auth
        export OFFICE_CODEX_WORKDIR=/absolute/private/office-scratch
        CODEX_HOME="$OFFICE_CODEX_HOME" "$OFFICE_CODEX_BIN" login status
        "$OFFICE_CODEX_BIN" exec --help
        export OFFICE_CODEX_ENABLED=1
        python app.py

4. Open Sunroom at http://127.0.0.1:8767/ and select **Check CLI**. This checks sign-in type and switches without sending a model prompt. Confirm account usage separately. Select **Load Codex example**, verify **Codex · live** and **Analyst only**, then **Review run**. If the inputs and account usage are approved, confirm and choose **Run with Codex** once. Inspect Activity and the result before approving a download. Each retry requires fresh review. Unset OFFICE_CODEX_ENABLED and restart to disable live runs. OFFICE_CODEX_MODEL must be a supported CLI model ID. No model identity is inferred from a development session.

### Execution contract

- Each dispatched specialist receives a fresh private folder under the approved root. Only a response schema is staged. No user-selected repository is mounted. Task data travels over stdin. The server sets arguments and the environment, with no shell, user-supplied command, tool selection or file paths. Startup checks and idle polling never initiate inference.
- [Noninteractive execution](https://developers.openai.com/codex/noninteractive/) uses read-only sandboxing, approval policy never, ephemeral sessions, ignored user configuration, disabled web search, and disabled shell, plugin, hook, app and subagent features. Parent project discovery is disabled. User safety rules are not bypassed. [Read-only mode](https://developers.openai.com/codex/agent-approvals-security/) alone does not confine filesystem reads. A trusted host and CLI are essential. This text-only adapter does not implement code editing or autonomous external actions.
- Per specialist, the timeout is 90 seconds including login status and compatibility checks. At most two attempts are allowed. A run accepts up to 128 KiB of JSON Lines, 128 events and a 4,000-character final deliverable. These are local bounds, not billing caps. Cancellation and timeout terminate the local process group. They cannot recall already transmitted data or reverse account usage.
- Only a successful exit, a complete single turn, matching task and role IDs, and a valid final JSON object unlock review. Tool events, unexpected items, stale results and malformed output fail closed. This integration deliberately rejects unrecognized event shapes. Check CLI compatibility if a new release changes the stream.
- Only validated outputs, workflow status, process counts and recognized usage fields are saved alongside your task. No raw event streams, private reasoning, thread IDs, stderr, auth status text or session files are stored by the app. The CLI can maintain its own account state. CLI run counts represent initiated processes, not tokens or API calls. Missing token fields stay unknown. Cached and reasoning token counts are components, not additional totals.
- Completed specialist results survive cancellation and restart. Interrupted or queued Codex work requires explicit retry after restart. Simulation remains available if the runner is unavailable. The operator must review the combined output.

### No-cost verification

Run **python check_cli.py** after installing the browser dependencies below. It injects a synthetic executable into a disposable app. The browser says **Test CLI · no inference**. This runs real child processes, checks fresh consent, two-role execution, export, cancellation and bounded retries, and never contacts a model. The fixture cannot be selected via a browser-supplied executable or path. The original fixture test environment reported codex-cli 0.172.0-alpha.2. Version, help and sign-in type were checked. That fixture exercise made no live model request. A separate local acceptance run on Codex CLI 0.174.0 and GPT-6.3 Astra later verified one real editorial specialist result, restart persistence and the approval gate; see [live acceptance evidence](docs/live-codex-acceptance-2026-12-27.md). The fixture results and live acceptance are distinct, and neither establishes production readiness or per-run cost.

## Optional local specialist adapter

Only use a trusted offline, non-billable chat completions server. A loopback listener can itself forward traffic. If unsure, leave the settings unset. The office shares the essay desk's ESSAY_LOCAL_MODEL and ESSAY_LOCAL_PORT configuration described below. Choose **Local model** explicitly for each task. Each assigned specialist receives the title, input lines, task ID and role via the local endpoint. The CEO and review rules stay deterministic. Responses must match the task and role IDs and contain at most 1,200 characters of text. The request deadline is 15 seconds, with a 16 KiB response limit and 400 requested tokens. Provider errors stop the affected branch. No automatic fallback hides failures.

The request counter records initiated HTTP attempts, including failures. No token totals, billing figures or verified model identities are inferred. The local HTTP tests used a synthetic loopback provider only.

## Verify

    python -m unittest discover -s tests -v
    python demo.py
    python -m pip install playwright
    python -m playwright install chromium --only-shell
    python check_office.py
    python check_rooms.py
    python check_cli.py
    python check_desk.py --assist

Run CHECK_WEBGL=1 python check_office.py for the optional Chromium software-WebGL checks on a trusted local build. The browser check uses a temporary database on port 18771 and writes three synthetic screenshots. It covers parallel desks, a failed role and recovery, page reload, approval and download, then direct mobile assignment, rejection and card selection. Set CHROMIUM to override the test browser. The legacy simulator is at /lab and the video workflow is at /essay.

## Design provenance

Reference links include [video one](https://www.youtube.com/watch?v=QWFHDcvX7y8) and [video two](https://www.youtube.com/watch?v=7XhX8P0ebEU&t=1352s) as references. Design direction came from the task description and summaries of [The company](https://www.selma.codes/blog/a-sirketi), [Sleeping agents](https://www.selma.codes/blog/uyuyan-ajanlar) and the [reference README](https://github.com/selmakcby/ajan-ofisi). The videos were not independently viewed. This implementation uses original procedural geometry, animation, prompts and workflow code. No source or assets were imported from the reference project.

## Video essay desk

Turn personal source notes into a timed recording sheet. This workflow extends the original Agent Lab. The original four-worker simulator remains at /lab and is documented in [LAB.md](LAB.md). The new desk uses the same local application and SQLite database with a separate synchronous editing flow. No model, remote research, rendering or publishing is involved.

## Start locally

Use Python 3.12 in a fresh virtual environment. Run from this directory.

    python -m pip install -r requirements.txt
    python app.py

Open http://127.0.0.1:8767/essay and load the example. Select Save & review, inspect the four panels and approve only after checking the wording and sources. Download JSON to keep the cut. [Example browser download](docs/example-cut.json)

For personal work, select My own notes, replace the question and enter one beat per line in story order. Use exactly three pipe separators per line. Both the note and commentary are spoken verbatim. Keep private details out of the notes and locators.

    journal:entry 3 | The room fell quiet. | I wanted to keep that silence. | Wide shot of the room.

Use journal:entry, book:title and page or web:https://example.org/path as locators. Only synthetic examples accept fixture: labels. Source checks cover structure and provenance labels. Verify facts, links, rights and attribution yourself. A cut has 1–24 beats and up to 24,000 input characters plus a 220-character title. Shot estimates use 140 words per minute with a three-second floor.

## Recovery and interview walkthrough

Remove a locator from the example, save and restart with the same database. The blocked input returns. Repair the line and save again. Trace S2 from the ledger to the narration and shot. Approve and download. Edit a beat and save to see approval reset. SQLite serializes updates and rejects stale revisions. The current cut alone can be downloaded. Earlier downloads remain on disk.

This is a single-user desk. Only saved edits survive restart. Previous saves stay in the unencrypted database without a history UI. Use --db another.db for a different project. Keep the service on loopback. Approval records an explicit operator action without identity authentication.

## Verify

    python -m unittest discover -s tests -v
    python -m pip install playwright
    python -m playwright install chromium --only-shell
    python check_desk.py

The optional browser check uses port 18767 and a temporary database. Set CHROMIUM to a local executable if needed. Add --example to regenerate the synthetic download. The compiled browser file is included. To rebuild with TypeScript 5.9.3 run:

    npx --package typescript@5.9.3 tsc --strict --target es2020 essay.ts

## MVP 2 • Optional local commentary editor

Python 3.12 is recommended (minimum 3.11). The essay desk starts in manual mode. No model is required. To opt in, first verify that your existing OpenAI-compatible server runs entirely on this machine, without forwarding, billing or telemetry. Do not use a cloud proxy. A loopback address cannot prove what the receiving process does. Keep these settings unset if uncertain.

    ESSAY_LOCAL_MODEL=your-installed-model ESSAY_LOCAL_PORT=11434 python app.py

Only the model name and port (1024–65535) are configurable. The client posts to http://127.0.0.1:PORT/v1/chat/completions without credentials, environment proxies, redirects or tools. The older simulator's settings are independent.

1. Save a valid, unapproved cut. Select a beat under Optional local editor and explicitly send it. Only the question, revision, source ID, spoken note and commentary go to the server. The locator, shot and other beats stay out of the request.
2. Read the preview against the original. Keep working manually to ignore it, or select Use preview as new revision. Only commentary changes. Applying runs structural review again, preserves the input provenance label and records the assisted beat and parent revision in the new package. Later manual saves are separate revisions without a cumulative edit history.
3. Review the new narration and timing. Approve explicitly before download. An approved cut is locked for assistance. Save a new revision to edit again.

The model receives untrusted JSON as user data. Its response must be a chat completion with message content containing exactly one JSON object, for example:

    {"revision":1,"source":"S1","commentary":"Perhaps the pause was enough."}

The server checks revision and selected source, rejects extra fields, multiline text, pipe delimiters, bracketed references and S-number citations, and renders text without HTML. It cannot establish factual accuracy or prevent every misleading phrase. Verify wording yourself.

Each request consumes one of two persistent attempts per revision, with no automatic retries. The deadline is 15 seconds, with 256 requested output tokens, a 16 KiB raw response cap and 480 commentary characters. Retrying replaces the previous preview. A restart keeps the last completed preview and spent attempts. Interrupted calls never auto-resume. A failed request leaves manual approval and editing available. Local SQLite stores drafts and previews unencrypted.

### Reproduce the synthetic evaluation

Run the verification commands above, then run `python check_desk.py --assist`. The additional browser scenario starts a disposable loopback HTTP fake. No real model is needed. The fake simulates an outage followed by successful rewriting of beat two. Reload, apply, reapprove and inspect the downloaded JSON.

Local candidate results: 26 tests passed, including malformed, fabricated and stale output, edit during inference, blocked input, redirect, timeout, durable retry cap and recovery. The browser reported:

    PASS 2 synthetic 15
    PASS fake localhost failure, retry, preview reload, apply, approval and export

The first line means revision two, synthetic input, 15 estimated seconds. This measures workflow behavior only. Model quality, real inference latency and hardware compatibility remain untested.
