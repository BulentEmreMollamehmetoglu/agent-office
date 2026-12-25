"""Short-lived, one-use dispatch reviews. No submitted text or tickets on disk."""
from hashlib import sha256
import json
import secrets
import time

from fastapi import HTTPException

TTL = 120
MAX_PENDING = 32


def fingerprint(review):
    return sha256(json.dumps(review, sort_keys=True, separators=(",", ":")).encode()).digest()


class Reviews:
    """Called synchronously on the single office event loop. Restart invalidates every review."""

    def __init__(self):
        self.pending = {}

    def issue(self, review):
        now = time.monotonic()
        self.pending = {k:v for k,v in self.pending.items() if v[0] > now}
        if len(self.pending) >= MAX_PENDING:
            self.pending.pop(next(iter(self.pending)))
        ticket = secrets.token_urlsafe(32)
        self.pending[ticket] = (now + TTL, fingerprint(review))
        return dict(review, ticket=ticket, expires_in=TTL)

    def consume(self, ticket, review):
        proof = self.pending.pop(ticket, None)
        if not proof or proof[0] <= time.monotonic() or proof[1] != fingerprint(review):
            raise HTTPException(409, "Run review missing, changed or expired. Review this task again.")
