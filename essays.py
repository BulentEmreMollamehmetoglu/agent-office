"""Single local editing desk. Each explicit save runs one bounded editorial pass."""
import json
import sqlite3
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
