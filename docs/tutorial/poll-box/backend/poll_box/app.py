"""FastAPI application module with Vue frontend integration."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

import msgspec
from fastapi import FastAPI, Request, WebSocket
from fastapi_vue import Frontend, env

from . import cmd, db

frontend = Frontend(Path(__file__).with_name("frontend-build"), spa=True)
clients: set[WebSocket] = set()


async def broadcast(msg) -> None:
    text = msgspec.json.encode(msg).decode()
    for ws in list(clients):
        try:
            await ws.send_text(text)
        except RuntimeError:
            clients.discard(ws)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator:
    """Manage app startup and shutdown resources."""
    async with db.kanta:
        await frontend.load()
        yield


app = FastAPI(title="Poll Box", debug=env.dev, lifespan=lifespan)


@app.get("/api/health")
async def health_check() -> dict:
    """Return backend status for health monitoring."""
    return {"status": "ok"}


@app.post("/api/polls/{poll_id}", status_code=201)
async def create_poll(poll_id: UUID, poll: dict, request: Request) -> dict[str, str]:
    new_poll = msgspec.convert(poll, type=db.Poll)
    with db.kanta.transaction(
        user=request.client.host,
        action="create_poll",
    ):
        db.master.polls[poll_id] = new_poll
    await broadcast(db.master.polls)
    request.state.log_extra = f"broadcast to {len(clients)} WebSocket clients"
    return {"id": str(poll_id)}


@app.websocket("/api/ws")
async def poll_updates(ws: WebSocket) -> None:
    await ws.accept()
    clients.add(ws)
    try:
        await ws.send_text(msgspec.json.encode(db.master.polls).decode())
        async for text in ws.iter_text():
            command = msgspec.json.decode(text, type=cmd.Vote)
            with db.kanta.transaction(
                user=ws.client.host,
                action=type(command).__name__,
            ):
                command.apply(ws.client.host)
            await broadcast(db.master.polls)
    finally:
        clients.discard(ws)


frontend.route(app, "/")
