"""Tests for runtime relocation of built frontend assets."""

import asyncio
from pathlib import Path

import pytest
from fastapi_vue import Frontend
from fastapi_vue.environ import PREFIX_VARIABLE
from fastapi_vue.staticfiles import PUBLIC_RELOCATABLE_SUFFIXES
from zstandard import ZstdDecompressor


@pytest.fixture(autouse=True)
def _app_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(PREFIX_VARIABLE, "MYAPP")
    monkeypatch.delenv("MYAPP_PUBLIC_URL", raising=False)


def _load(frontend: Frontend) -> dict[str, tuple[bytes, bytes | None, dict]]:
    asyncio.run(frontend.load(log=False))
    return frontend.www


@pytest.mark.parametrize(
    ("public_url", "public_path"),
    [
        (None, "/"),
        ("/mount", "/mount/"),
        ("https://example.com/mount/", "/mount/"),
    ],
)
def test_relocates_public_url_in_text_assets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    public_url: str | None,
    public_path: str,
) -> None:
    """Every supported text suffix uses the current runtime public path."""
    if public_url is not None:
        monkeypatch.setenv("MYAPP_PUBLIC_URL", public_url)
    for suffix in PUBLIC_RELOCATABLE_SUFFIXES:
        (tmp_path / f"asset{suffix}").write_bytes(b'url="/__MYAPP_PUBLIC_URL__/main.js";')

    www = _load(Frontend(tmp_path))

    expected = f'url="{public_path}main.js";'.encode()
    for suffix in PUBLIC_RELOCATABLE_SUFFIXES:
        assert www[f"/asset{suffix}"][0] == expected


def test_replacement_is_application_and_file_type_specific(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Other applications and unlisted file types retain their original bytes."""
    monkeypatch.setenv("MYAPP_PUBLIC_URL", "/mount/")
    (tmp_path / "asset.js").write_bytes(
        b'own="/__MYAPP_PUBLIC_URL__/"; other="/__OTHERAPP_PUBLIC_URL__/";'
    )
    (tmp_path / "asset.txt").write_bytes(b'url="/__MYAPP_PUBLIC_URL__/";')
    (tmp_path / "asset.png").write_bytes(b'url="/__MYAPP_PUBLIC_URL__/";')

    www = _load(Frontend(tmp_path))

    assert www["/asset.js"][0] == b'own="/mount/"; other="/__OTHERAPP_PUBLIC_URL__/";'
    assert www["/asset.txt"][0] == b'url="/__MYAPP_PUBLIC_URL__/";'
    assert www["/asset.png"][0] == b'url="/__MYAPP_PUBLIC_URL__/";'


def test_reload_rewrites_etags_and_compressed_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reloading applies new configuration without modifying the build on disk."""
    source = b'url="/__MYAPP_PUBLIC_URL__/";' + b"padding" * 2000
    (tmp_path / "index.html").write_bytes(source)
    frontend = Frontend(tmp_path)

    root_data, _, root_headers = _load(frontend)["/"]
    monkeypatch.setenv("MYAPP_PUBLIC_URL", "/mount/")
    mount_data, mount_zstd, mount_headers = _load(frontend)["/"]

    assert root_data.startswith(b'url="/";')
    assert mount_data.startswith(b'url="/mount/";')
    assert root_headers["etag"] != mount_headers["etag"]
    assert mount_zstd is not None
    assert ZstdDecompressor().decompress(mount_zstd) == mount_data
    assert (tmp_path / "index.html").read_bytes() == source
