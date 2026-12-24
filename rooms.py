"""Local planning profiles. Every accepted task owns a copy of its dispatch settings."""
import json
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from planning import parse_items, run_skill

RoomIndex = Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z][A-Za-z0-9 -]*$")]
BRIEF = {
    "schedule": "Build an elapsed-time schedule and list deferred work",
    "audit": "Check demand against capacity by priority",
    "checklist": "Prepare an ordered checklist with a deferred section",
}


class Specialist(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Label = Field(min_length=1, max_length=14)
    skill: Literal["schedule", "audit", "checklist"]


class Room(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: RoomIndex | None = None
    revision: RoomIndex | None = None
    name: Label = Field(min_length=1, max_length=24)
    budget: int = Field(strict=True, ge=1, le=480)
    specialists: list[Specialist] = Field(min_length=2, max_length=2)


def init_rooms(db):
    db.execute("""CREATE TABLE IF NOT EXISTS office_rooms (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
        revision INTEGER NOT NULL, profile TEXT NOT NULL)""")


def rooms(db):
    return [dict(json.loads(profile), id=key, revision=rev) for key, rev, profile in
            db.execute("SELECT id, revision, profile FROM office_rooms ORDER BY id")]


def save_room(db, request):
    names = {s.name.lower() for s in request.specialists}
    if len(names) != 2 or names & {"ceo", "reviewer", "you"}:
        raise HTTPException(422, "Use distinct specialist names other than CEO, Reviewer and You.")
    if request.specialists[0].skill == request.specialists[1].skill:
        raise HTTPException(422, "Assign different skills to the two desks.")
    if (request.id is None) != (request.revision is None):
        raise HTTPException(422, "An edit needs both a room ID and revision.")
    profile = request.model_dump(exclude={"id", "revision"})
    db.execute("BEGIN IMMEDIATE")
    current = rooms(db)
    others = {r["name"].lower() for r in current if r["id"] != request.id}
    if request.name.lower() in others | {"sunroom"}:
        raise HTTPException(409, "That room name is already in use.")
    if request.id is None:
        if len(current) >= 6:
            raise HTTPException(409, "Six planning rooms already exist. Edit a room to reuse it.")
        key = db.execute("INSERT INTO office_rooms (name, revision, profile) VALUES (?, 1, ?)",
                         (request.name, json.dumps(profile))).lastrowid
        revision = 1
    else:
        changed = db.execute("""UPDATE office_rooms SET name=?, profile=?, revision=revision+1
                                WHERE id=? AND revision=?""",
                             (request.name, json.dumps(profile), request.id, request.revision))
        if changed.rowcount != 1:
            raise HTTPException(409, "Room changed. Reopen the editor to check its latest settings.")
        key, revision = request.id, request.revision + 1
    return dict(profile, id=key, revision=revision)


def validate_routing(t):
    # Validate before any CLI consent checks or provider configuration lookup.
    if t["kind"] != "focus":
        if t["room_id"] is not None or t["room_revision"] is not None:
            raise HTTPException(422, "Choose the planning task type for a custom room.")
        return
    if not t["room_id"] or not t["room_revision"]:
        raise HTTPException(422, "Choose a planning room and its current revision.")
    if t["mode"] != "simulation" or t["codex_consent"]:
        raise HTTPException(422, "Planning rooms support local simulation only.")
    try:
        parse_items(t["notes"])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def pin_room(db, t):
    """Called under the same write lock as task creation. Never resolve a room again on retry."""
    key, rev = t.pop("room_id"), t.pop("room_revision")
    if key is None:
        return
    match = next((r for r in rooms(db) if r["id"] == key and r["revision"] == rev), None)
    if not match:
        raise HTTPException(409, "Room changed. Check the current specialists and budget before assigning.")
    t["room"] = match


def planning_result(t, role):
    room = t["room"]
    specialist = room["specialists"][role-1]
    return run_skill(specialist["skill"], t["notes"], room["budget"])


def check_outputs(t):
    """Reject stale or mismatched results before presenting the local plan."""
    room = t["room"]
    for i in t["plan"]:
        desk = room["specialists"][i-1]
        job = t["jobs"][i]
        if (job["role"] != desk["name"] or job["skill"] != desk["skill"]
                or job["output"] != planning_result(t, i)):
            raise ValueError("Planning result does not match its room revision.")
    return (f"{room['name']} · revision {room['revision']} · {room['budget']} min\n"
            "Recomputed the assigned outputs from the saved inputs. Check priorities before approval.")
