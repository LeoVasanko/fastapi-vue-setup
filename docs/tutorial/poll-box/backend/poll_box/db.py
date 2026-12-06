"""Structured application data and persistent storage."""

from secrets import token_urlsafe
from uuid import UUID

import msgspec
from kanta import Kanta


# Kanta §§1 and 9: application schema and its migrated voter keys.
class Poll(msgspec.Struct):
    question: str
    options: list[str]
    votes: dict[bytes, int] = {}


class Master(msgspec.Struct):
    # Kanta §8: new databases receive a random secret.
    secret: str = token_urlsafe(9)
    polls: dict[UUID, Poll] = {}


# Kanta §§3, 4 and 9: persistent master state and schema migrations.
master = Master()
kanta = Kanta("master.kantadb", master, migrations="poll_box.migrations")


# Kanta §10: keep the secret out of human-readable transaction logs.
@kanta.logfmt(path="secret")
def hide_secret(value: str) -> str:
    return "<hidden>"
