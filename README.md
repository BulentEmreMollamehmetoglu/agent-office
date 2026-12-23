# Ajan Ofisi • Video essay desk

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
