"""Structured application data and persistent storage."""

from secrets import token_urlsafe
from uuid import UUID

import msgspec
from kanta import Kanta


class Poll(msgspec.Struct):
    question: str
    options: list[str]
    votes: dict[bytes, int] = {}


class Master(msgspec.Struct):
    secret: str = token_urlsafe(9)
    polls: dict[UUID, Poll] = {}


master = Master()
kanta = Kanta("master.kantadb", master, migrations="poll_box.migrations")


@kanta.logfmt(path="secret")
def hide_secret(value: str) -> str:
    return "<hidden>"
