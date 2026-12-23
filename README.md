# Agent Office • Video essay desk

Turn personal source notes into a timed recording sheet. This private candidate extends Agent Lab at 06fa05ebc12bc9280a71856534d433b9ab0101bc. The original four-worker simulator remains at / and is documented in [LAB.md](LAB.md). The new desk uses the same local application and SQLite database with a separate synchronous editing flow. No model, remote research, rendering or publishing is involved.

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
