"""Single local editing desk. Each explicit save runs one bounded editorial pass."""
import json
import sqlite3
import httpx
import editorial
from pathlib import Path
from typing import Literal

from fastapi import HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field


class Draft(BaseModel):
    revision: int = Field(ge=0)
    topic: str = Field(max_length=220)
    notes: str = Field(max_length=24000)
    kind: Literal["manual", "synthetic"]


def assemble(draft: Draft):
    errors, sources, script, board, plan = [], [], [], [], []
    lines = [s for s in draft.notes.splitlines() if s.strip()]
    if not draft.topic.strip():
        errors.append("Enter a topic.")
    if not 1 <= len(lines) <= 24:
        errors.append("Use 1–24 nonempty lines.")
    elapsed = 0
    for i, line in enumerate(lines[:24], 1):
        fields = [part.strip() for part in line.split("|")]
        if len(fields) != 4 or not all(fields):
            errors.append(f"Beat {i} needs source, note, commentary and shot.")
            continue
        ref, note, voice, shot = fields
        if not ref.startswith(("journal:", "book:", "web:", "fixture:")) or not ref.partition(":")[2].strip():
            errors.append(f"Beat {i} needs a source type and locator.")
        if ref.startswith("fixture:") != (draft.kind == "synthetic"):
            errors.append(f"Beat {i} conflicts with the selected provenance.")
        if ref.startswith("web:"):
            from urllib.parse import urlsplit
            try:
                url = urlsplit(ref[4:])
                if url.scheme != "https" or not url.hostname or url.username or " " in ref:
                    raise ValueError
            except ValueError:
                errors.append(f"Beat {i} needs a valid HTTPS reference.")
        key = f"S{i}"
        role = "Opening" if i == 1 else "Closing" if i == len(lines) else "Development"
        sources.append(dict(id=key, locator=ref, note=note))
        plan.append(dict(beat=i, purpose=role, cue=note[:80]))
        narration = note + " " + voice
        script.append(dict(source=key, narration=narration))
        seconds = max(3, (len(narration.split()) * 60 + 139) // 140)
        board.append(dict(source=key, start=elapsed, duration=seconds, shot=shot))
        elapsed += seconds
    return dict(plan=plan, sources=sources, script=script, storyboard=board,
                errors=errors, seconds=elapsed)


def mount(app, path):
    def connect():
        return sqlite3.connect(path, timeout=5)

    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS essays (rev INTEGER PRIMARY KEY, body TEXT, approved INTEGER DEFAULT 0)")

        db.execute("CREATE TABLE IF NOT EXISTS suggestions (rev INTEGER PRIMARY KEY, attempts INTEGER, beat INTEGER, voice TEXT)")

    def latest(db):
        row = db.execute("SELECT rev,body,approved FROM essays ORDER BY rev DESC LIMIT 1").fetchone()
        if not row:
            return dict(revision=0, topic="", notes="", kind="manual", status="empty")
        rev, body, approved = row
        item = json.loads(body)
        status = "blocked" if item["errors"] else "approved" if approved else "pending"
        return dict(item, revision=rev, status=status)

    @app.get("/essay")
    def desk():
        return FileResponse(Path(__file__).with_name("essay.html"))

    @app.get("/essay.js")
    def javascript():
        return FileResponse(Path(__file__).with_name("essay.js"), media_type="text/javascript")

    @app.get("/api/essay")
    def current():
        with connect() as db:
            return latest(db)

    def state(db, revision):
        attempts, beat, voice = db.execute(
            "SELECT attempts,beat,voice FROM suggestions WHERE rev=?", (revision,)
        ).fetchone() or (0, None, None)
        return dict(enabled=bool(editorial.configuration()), attempt=attempts, remaining=editorial.ATTEMPTS-attempts,
                    beat=beat, preview=voice)

    def pending(db, revision):
        item = latest(db)
        if item["revision"] != revision or item["status"] != "pending":
            raise HTTPException(409, "Reload and select a current, passing, unapproved cut.")
        return item

    @app.get("/api/essay/{revision}/assist")
    def info(revision: int):
        with connect() as db:
            return state(db, revision)

    @app.post("/api/essay/{revision}/assist/{beat}")
    async def assist(revision: int, beat: int):
        config = editorial.configuration()
        if not config:
            raise HTTPException(503, "Local assistance is off.")
        with connect() as db:
            db.execute("BEGIN IMMEDIATE")
            item = pending(db, revision)
            if not 1 <= beat <= len(item["sources"]):
                raise HTTPException(422, "Unknown beat.")
            remaining = state(db, revision)["remaining"]
            if remaining <= 0:
                raise HTTPException(429, "Attempt limit reached.")
            attempt = editorial.ATTEMPTS - remaining + 1
            db.execute("INSERT OR REPLACE INTO suggestions VALUES (?,?,?,NULL)", (revision, attempt, beat))
        source = item["sources"][beat-1]
        line = [s for s in item["notes"].splitlines() if s.strip()][beat-1]
        data = dict(revision=revision, topic=item["topic"], source=source["id"],
                    note=source["note"], commentary=line.split("|")[2].strip())
        try:
            voice = await editorial.suggest(config, data)
        except (httpx.HTTPError, TimeoutError):
            raise HTTPException(503, "Local provider unavailable or timed out.")
        except (ValueError, TypeError, KeyError, IndexError, RecursionError):
            raise HTTPException(422, "Rejected invalid, stale or unsupported model output.")
        with connect() as db:
            db.execute("BEGIN IMMEDIATE")
            pending(db, revision)
            if not db.execute("UPDATE suggestions SET voice=? WHERE rev=? AND attempts=?",
                              (voice, revision, attempt)).rowcount:
                raise HTTPException(409, "A newer request superseded this suggestion.")
            return state(db, revision)

    @app.post("/api/essay/{revision}/apply/{attempt}")
    def apply_preview(revision: int, attempt: int):
        with connect() as db:
            db.execute("BEGIN IMMEDIATE")
            item = pending(db, revision)
            row = db.execute("SELECT beat,voice FROM suggestions WHERE rev=? AND attempts=?",
                             (revision, attempt)).fetchone()
            if not row or not row[1]:
                raise HTTPException(409, "Preview unavailable. Reload first.")
            beat, voice = row
            lines = [s for s in item["notes"].splitlines() if s.strip()]
            parts = lines[beat-1].split("|")
            parts[2] = " " + voice + " "
            lines[beat-1] = "|".join(parts)
            notes = "\n".join(lines)
            if len(notes) > 24000:
                raise HTTPException(422, "Suggestion exceeds the cut size limit.")
            draft = Draft(revision=revision, topic=item["topic"], kind=item["kind"], notes=notes)
            body = dict(draft.model_dump(exclude={"revision"}), **assemble(draft),
                        assistance=dict(parent=revision, source=f"S{beat}", mode="local-suggestion"))
            if body["errors"]:
                raise HTTPException(422, "Review failed.")
            db.execute("INSERT INTO essays(body) VALUES (?)", (json.dumps(body),))
            return latest(db)

    @app.post("/api/essay")
    def save(draft: Draft):
        body = dict(draft.model_dump(exclude={"revision"}), **assemble(draft))
        with connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if latest(db)["revision"] != draft.revision:
                raise HTTPException(409, "Another revision exists. Reload first.")
            db.execute("INSERT INTO essays(body) VALUES (?)", (json.dumps(body),))
            return latest(db)

    @app.post("/api/essay/{revision}/approve")
    def approve(revision: int):
        with connect() as db:
            db.execute("BEGIN IMMEDIATE")
            item = latest(db)
            if item["revision"] != revision or item["status"] != "pending":
                raise HTTPException(409, "Only the current passing revision can be approved.")
            db.execute("UPDATE essays SET approved=1 WHERE rev=?", (revision,))
            return latest(db)

    @app.get("/api/essay/{revision}/export")
    def export(revision: int):
        item = current()
        if item["revision"] != revision or item["status"] != "approved":
            raise HTTPException(409, "Approve this revision first.")
        return JSONResponse(item, headers={"Content-Disposition": f'attachment; filename="essay-{revision}.json"'})
