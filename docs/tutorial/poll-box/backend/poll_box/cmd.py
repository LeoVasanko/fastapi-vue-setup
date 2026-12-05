"""WebSocket commands for modifying application data."""

from datetime import datetime
from hashlib import sha256
from uuid import UUID

import msgspec

from .db import master


class Vote(msgspec.Struct, tag="vote"):
    poll_id: UUID
    option: int

    def apply(self, voter: str) -> None:
        minute = datetime.now().strftime("%Y-%m-%dT%H:%M")
        key = sha256(f"{master.secret}:{voter}:{minute}".encode()).digest()[:3]
        master.polls[self.poll_id].votes[key] = self.option
