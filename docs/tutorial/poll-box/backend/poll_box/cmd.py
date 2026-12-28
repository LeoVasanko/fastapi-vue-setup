"""WebSocket commands for modifying application data."""

from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

import msgspec

from .db import master


# Kanta §5: a tagged command decodes from the WebSocket JSON.
class Vote(msgspec.Struct, tag="vote"):
    poll_id: UUID
    option: int

    # Kanta §9: anonymous, rotating keys still allow voters to change recent votes.
    def apply(self, voter: str) -> None:
        minute = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M")
        key = sha256(f"{master.secret}:{voter}:{minute}".encode()).digest()[:3]
        master.polls[self.poll_id].votes[key] = self.option
