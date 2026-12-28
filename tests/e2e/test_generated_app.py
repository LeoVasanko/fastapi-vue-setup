"""Exercise complete generated applications in development and production."""

from __future__ import annotations

import re
import tarfile
import zipfile
from typing import TYPE_CHECKING

import pytest
from playwright.sync_api import Browser, expect

from e2e.harness import (
    BUILD_TOKEN,
    MODULE_NAME,
    BuiltApp,
    GeneratedApp,
    executable_in,
    fetch,
    json_body,
    python_in,
    run,
    start_dev,
    start_prod,
)

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.e2e


def test_generated_project_layout(generated_app: GeneratedApp) -> None:
    """Setup creates the backend, frontend integration, and local environment."""
    expected_files = [
        generated_app.root / "pyproject.toml",
        generated_app.root / "frontend/package.json",
        generated_app.root / "frontend/vite-plugin-fastapi.js",
        generated_app.root / "scripts/devserver.py",
        generated_app.module_dir / "app.py",
        generated_app.module_dir / "__main__.py",
        python_in(generated_app.root / ".venv"),
    ]
    for path in expected_files:
        assert path.exists(), path

    assert list((generated_app.root / "frontend").glob("vite.config.*"))
    backend = (generated_app.module_dir / "app.py").read_text()
    entrypoint = (generated_app.module_dir / "__main__.py").read_text()
    router_file = next((generated_app.root / "frontend/src/router").glob("index.*"))
    router = router_file.read_text()
    component = (generated_app.root / "frontend/src/components/HelloWorld.vue").read_text()
    assert 'os.environ["FASTAPI_VUE"] = "MY_APP"' in entrypoint
    assert "spa=True" in backend
    assert "createWebHistory(import.meta.env.BASE_URL)" in router
    assert component.count("api/health?source=frontend") == 1
    assert "/backend/my_app/frontend-build" in (generated_app.root / ".gitignore").read_text()

    ruff = executable_in(generated_app.packages.setup_python.parent.parent, "ruff")
    run([ruff, "check", "."], cwd=generated_app.root)
    run([ruff, "format", "--check", "."], cwd=generated_app.root)


def test_production_build_is_portable(built_app: BuiltApp) -> None:
    """Builds contain relocatable runtime files and exclude development sources."""
    first, second = built_app.build_hashes
    assert first
    assert first == second
    assert built_app.executable.is_file()

    build_dir = built_app.generated.module_dir / "frontend-build"
    for path in build_dir.rglob("*"):
        if path.is_file():
            data = path.read_bytes()
            assert b"/build-one/" not in data
            assert b"/build-two/" not in data
    assert BUILD_TOKEN in (build_dir / "index.html").read_bytes()
    assert any(BUILD_TOKEN in path.read_bytes() for path in (build_dir / "assets").glob("*.js"))

    with zipfile.ZipFile(built_app.wheel) as wheel:
        packaged_index = wheel.read(f"{MODULE_NAME}/frontend-build/index.html")
    assert BUILD_TOKEN in packaged_index

    sdist = next(built_app.wheel.parent.glob("*.tar.gz"))
    with tarfile.open(sdist) as archive:
        names = archive.getnames()
    assert any(name.endswith(f"/backend/{MODULE_NAME}/app.py") for name in names)
    assert any(name.endswith("/README.md") for name in names)
    assert not any(
        f"/{directory}/" in name
        for name in names
        for directory in ("docs", "frontend", "scripts", "tests")
    )


def exercise_application(
    browser: Browser, origin: str, public_path: str, *, production: bool
) -> None:
    """Verify HTTP assets and real browser rendering, health, and routing."""
    index = fetch(f"{origin}{public_path}")
    assert index.status == 200
    assert BUILD_TOKEN not in index.body
    assert "no-cache" in index.headers.get("cache-control", "")

    api = fetch(f"{origin}{public_path}api/health?source=e2e")
    assert api.status == 200
    assert json_body(api) == {"status": "ok"}

    if production:
        script_match = re.search(r'<script[^>]+src="([^"]+\.js)"', index.text)
        assert script_match
        script = fetch(f"{origin}{script_match.group(1)}")
        assert script.status == 200
        assert "immutable" in script.headers.get("cache-control", "")
        assert BUILD_TOKEN not in script.body

    with browser.new_context() as context:
        page = context.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(f"page: {error}"))
        page.on(
            "console",
            lambda message: (
                errors.append(f"console: {message.text}") if message.type == "error" else None
            ),
        )
        page.on(
            "response",
            lambda response: (
                errors.append(f"HTTP {response.status}: {response.url}")
                if response.status >= 400
                else None
            ),
        )

        page.goto(f"{origin}{public_path}")
        expect(page.get_by_role("heading", name="You did it!")).to_be_visible(timeout=15_000)
        expect(page.locator("#app")).to_contain_text("FastAPI: ✅", timeout=15_000)

        page.get_by_role("link", name="About", exact=True).click()
        expect(page).to_have_url(f"{origin}{public_path}about")
        expect(page.get_by_role("heading", name="This is an about page")).to_be_visible()

        page.goto(f"{origin}{public_path}about")
        expect(page.get_by_role("heading", name="This is an about page")).to_be_visible()
        page.get_by_role("link", name="Home", exact=True).click()
        expect(page).to_have_url(f"{origin}{public_path}")
        expect(page.locator("#app")).to_contain_text("FastAPI: ✅", timeout=15_000)
        assert errors == []


@pytest.mark.parametrize(
    ("public_url", "public_path"),
    [
        (None, "/"),
        ("/dev-mount/", "/dev-mount/"),
        ("https://public.invalid/dev-full/", "/dev-full/"),
    ],
    ids=["root", "mounted", "absolute"],
)
def test_development_server(
    generated_app: GeneratedApp,
    browser: Browser,
    tmp_path: Path,
    public_url: str | None,
    public_path: str,
) -> None:
    """The generated dev workflow serves Vue and proxies API requests."""
    with start_dev(generated_app, public_url, tmp_path / "dev.log") as server:
        assert server.backend_origin is not None
        backend_health = fetch(f"{server.backend_origin}/api/health")
        assert backend_health.status == 200
        exercise_application(browser, server.origin, public_path, production=False)


@pytest.mark.parametrize(
    ("public_url", "public_path"),
    [
        (None, "/"),
        ("/prod-mount/", "/prod-mount/"),
        ("https://public.invalid/prod-full/", "/prod-full/"),
    ],
    ids=["root", "mounted", "absolute"],
)
def test_production_server(
    built_app: BuiltApp,
    browser: Browser,
    tmp_path: Path,
    public_url: str | None,
    public_path: str,
) -> None:
    """One installed wheel serves browsers and APIs at different mount paths."""
    with start_prod(built_app, public_url, tmp_path / "prod.log") as server:
        exercise_application(browser, server.origin, public_path, production=True)
