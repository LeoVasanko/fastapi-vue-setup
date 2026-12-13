"""Tests for PUBLIC_URL integration in the server runner."""

import asyncio
from typing import Any

import pytest
from fastapi_vue import server
from fastapi_vue.environ import PREFIX_VARIABLE


@pytest.fixture(autouse=True)
def _public_url_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(PREFIX_VARIABLE, "TEST")
    monkeypatch.delenv("TEST_PUBLIC_URL", raising=False)
    monkeypatch.delenv("TEST_VITE_URL", raising=False)


def _run_config(monkeypatch: pytest.MonkeyPatch, root_path: str | None = None) -> dict[str, Any]:
    captured: dict[str, Any] = {}

    async def fake_serve(_endpoints: list[dict], **config: Any) -> None:  # noqa: ANN401
        captured.update(config)
        await asyncio.sleep(0)

    monkeypatch.setattr(server, "serve", fake_serve)
    monkeypatch.setattr(server, "patch_lifespan_logging", lambda: None)
    monkeypatch.setattr(server, "patch_server_error_middleware", lambda: None)
    options = {} if root_path is None else {"root_path": root_path}
    server.run(
        "myapp.app:app",
        listen="localhost:8000",
        startup_box=None,
        access_log=False,
        **options,
    )
    return captured


@pytest.mark.parametrize(
    ("public_url", "expected"),
    [
        ("/", ""),
        ("/mount", "/mount"),
        ("/mount/", "/mount"),
        ("https://example.com", ""),
        ("https://example.com/mount/", "/mount"),
    ],
)
def test_public_url_sets_root_path(
    monkeypatch: pytest.MonkeyPatch, public_url: str, expected: str
) -> None:
    """PUBLIC_URL supplies a normalized root_path when none is passed."""
    monkeypatch.setenv("TEST_PUBLIC_URL", public_url)
    assert _run_config(monkeypatch)["root_path"] == expected


@pytest.mark.parametrize("root_path", ["", "/", "/override/"])
def test_explicit_root_path_overrides_public_url(
    monkeypatch: pytest.MonkeyPatch, root_path: str
) -> None:
    """An explicit root_path wins over PUBLIC_URL and is passed through unchanged."""
    monkeypatch.setenv("TEST_PUBLIC_URL", "/mount/")
    assert _run_config(monkeypatch, root_path=root_path)["root_path"] == root_path


@pytest.mark.parametrize(
    ("public_url", "vite_url", "expected"),
    [
        ("/", None, "http://localhost:8000"),
        ("/mount/", None, "http://localhost:8000/mount/"),
        ("https://example.com/mount/", None, "https://example.com/mount/"),
        (
            "https://example.com/mount/",
            "http://localhost:5173/mount/",
            "http://localhost:5173/mount/",
        ),
    ],
)
def test_startup_box_uses_public_url(
    monkeypatch: pytest.MonkeyPatch, public_url: str, vite_url: str | None, expected: str
) -> None:
    """The startup box displays public URLs and prefers Vite in development."""
    monkeypatch.setenv("TEST_PUBLIC_URL", public_url)
    if vite_url:
        monkeypatch.setenv("TEST_VITE_URL", vite_url)
    printed: list[str] = []
    monkeypatch.setattr(server, "print_box", printed.append)
    server.print_startup_box("{url}", "myapp.app:app", [{"host": "localhost", "port": 8000}])
    assert printed == [expected]
