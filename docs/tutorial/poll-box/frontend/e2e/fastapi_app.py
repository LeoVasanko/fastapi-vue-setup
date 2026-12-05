"""In-memory Poll Box application matching the end of the FastAPI tutorial."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi_vue import Frontend

frontend = Frontend(Path(__file__).parents[2] / "backend/poll_box/frontend-build", spa=True)
polls = {}
clients: set[WebSocket] = set()


async def broadcast(msg) -> None:
    for ws in list(clients):
        try:
            await ws.send_json(msg)
        except (RuntimeError, WebSocketDisconnect):
            clients.discard(ws)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator:
    await frontend.load()
    yield


app = FastAPI(title="Poll Box", lifespan=lifespan)


@app.get("/api/health")
async def health_check() -> dict:
    return {"status": "ok"}


@app.post("/api/polls/{poll_id}", status_code=201)
async def create_poll(poll_id: UUID, poll: dict, request: Request) -> dict[str, str]:
    polls[str(poll_id)] = poll
    await broadcast(polls)
    request.state.log_extra = f"broadcast to {len(clients)} WebSocket clients"
    return {"id": str(poll_id)}


@app.websocket("/api/ws")
async def poll_updates(ws: WebSocket) -> None:
    await ws.accept()
    clients.add(ws)
    try:
        await ws.send_json(polls)
        while True:
            print("Received:", await ws.receive_json())
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)


frontend.route(app, "/")
