"""Personal time planning with no calendar or provider access."""
from dataclasses import dataclass
import re


PRIORITIES = ("P1", "P2", "P3")


@dataclass(frozen=True)
class Item:
    line: int
    priority: str
    minutes: int
    title: str

    def label(self) -> str:
        return f"#{self.line} · {self.priority} · {self.title} ({self.minutes} min)"


def parse_items(notes: str) -> list[Item]:
    """Keep physical line numbers so the operator can trace every decision."""
    items = []
    for line, raw in enumerate(notes.splitlines(), 1):
        if not raw.strip():
            continue
        if len(items) >= 12:
            raise ValueError(f"Line {line} exceeds the limit of 12 tasks.")
        fields = [part.strip() for part in raw.split("|")]
        if len(fields) != 3:
            raise ValueError(f"Line {line} needs priority | minutes | task.")
        priority, minutes, title = fields
        if priority not in PRIORITIES:
            raise ValueError(f"Line {line} needs priority P1, P2 or P3.")
        if not re.fullmatch(r"[0-9]{1,3}", minutes) or not 1 <= int(minutes) <= 480:
            raise ValueError(f"Line {line} needs 1–480 whole minutes.")
        if not 1 <= len(title) <= 140:
            raise ValueError(f"Line {line} needs a task of 1–140 characters.")
        items.append(Item(line, priority, int(minutes), title))
    if not items:
        raise ValueError("Enter 1–12 tasks, one per line, using priority | minutes | task.")
    return items


def _offset(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def run_skill(skill: str, notes: str, budget: int) -> str:
    """Fit whole tasks by priority, breaking ties in source order and skipping oversize items."""
    if skill not in ("schedule", "audit", "checklist"):
        raise ValueError("Choose schedule, audit or checklist.")
    if type(budget) is not int or not 1 <= budget <= 480:
        raise ValueError("Choose a budget of 1–480 whole minutes.")
    items = parse_items(notes)
    planned, deferred = [], []
    used = 0
    for item in sorted(items, key=lambda x: x.priority):
        if used + item.minutes <= budget:
            planned.append(item)
            used += item.minutes
        else:
            deferred.append(item)

    summary = f"{used} of {budget} min planned · {budget - used} min free"
    if skill == "schedule":
        lines = ["Schedule · elapsed time", summary, ""]
        start = 0
        for item in planned:
            end = start + item.minutes
            lines.append(f"{_offset(start)}–{_offset(end)}  {item.label()}")
            start = end
    elif skill == "checklist":
        lines = ["Execution checklist", summary, ""]
        lines.extend(f"[ ] {item.label()}" for item in planned)
    else:
        total = sum(item.minutes for item in items)
        limit = f"{total - budget} min over budget" if total > budget else "All tasks fit"
        lines = ["Capacity audit", summary, f"{total} min requested · {limit}", ""]
        for priority in PRIORITIES:
            group = [x for x in items if x.priority == priority]
            if group:
                demand = sum(x.minutes for x in group)
                fitted = sum(x.minutes for x in group if x in planned)
                refs = ", ".join(f"#{x.line}" for x in group)
                lines.append(f"{priority} · {fitted} of {demand} min fit · {refs}")
        if deferred:
            extra = deferred[0].minutes - (budget - used)
            if budget + extra > 480 or len(deferred) > 1:
                lines.append(f"Reserve {deferred[0].minutes} min for #{deferred[0].line} in a later session.")
            else:
                lines.append(f"Allow {extra} more min to add #{deferred[0].line} and keep all planned work.")

    if not planned:
        lines.append("No whole task fits this budget.")
    if deferred:
        lines.extend(["", "Deferred"])
        lines.extend(item.label() for item in deferred)
    return "\n".join(lines)
