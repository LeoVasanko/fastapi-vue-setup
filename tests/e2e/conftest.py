"""Fixtures that build, generate, and install real application artifacts."""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from playwright.sync_api import Browser, Error, sync_playwright

from e2e.harness import (
    APP_NAME,
    BUILD_TOKEN,
    UV,
    BuiltApp,
    GeneratedApp,
    LocalPackages,
    app_environment,
    executable_in,
    frontend_hashes,
    local_override,
    python_in,
    run,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

REPOSITORY = Path(__file__).parents[2]


@pytest.fixture(scope="session")
def local_packages(tmp_path_factory: pytest.TempPathFactory) -> LocalPackages:
    """Build both checkout packages and install the setup wheel."""
    work = tmp_path_factory.mktemp("local-packages")
    wheels = work / "wheels"
    run([UV, "build", "--out-dir", wheels, REPOSITORY], cwd=REPOSITORY)
    run([UV, "build", "--out-dir", wheels, REPOSITORY / "fastapi-vue"], cwd=REPOSITORY)
    setup_wheel = next(wheels.glob("fastapi_vue_setup-*.whl"))
    runtime_wheel = next(wheels.glob("fastapi_vue-*.whl"))

    setup_venv = work / "setup-venv"
    run([UV, "venv", setup_venv], cwd=work)
    setup_python = python_in(setup_venv)
    run([UV, "pip", "install", "--python", setup_python, setup_wheel], cwd=work)
    override_file = work / "runtime-override.txt"
    override_file.write_text(local_override(runtime_wheel))
    return LocalPackages(setup_python, runtime_wheel, override_file)


@pytest.fixture(scope="session")
def generated_app(
    tmp_path_factory: pytest.TempPathFactory, local_packages: LocalPackages
) -> GeneratedApp:
    """Create a router-enabled application and verify setup can be rerun."""
    root = tmp_path_factory.mktemp("generated") / APP_NAME
    app = GeneratedApp(root, local_packages)
    env = app_environment(None)
    env["PATH"] = os.pathsep.join([str(local_packages.setup_python.parent), env["PATH"]])
    run(
        [
            local_packages.setup_python,
            "-m",
            "fastapi_vue_setup",
            root,
            "--",
            "--default",
            "--router",
        ],
        cwd=root.parent,
        env=env,
    )
    assert (app.module_dir / "frontend-build").exists() is False
    assert BUILD_TOKEN in (root / "frontend/vite-plugin-fastapi.js").read_bytes()

    run([local_packages.setup_python, "-m", "fastapi_vue_setup", root], cwd=root, env=env)
    pyproject = root / "pyproject.toml"
    content = re.sub(r"fastapi-vue~=[0-9.]+", "fastapi-vue", pyproject.read_text())
    runtime_path = json.dumps(str(local_packages.runtime_wheel))
    content += f"\n[tool.uv.sources]\nfastapi-vue = {{ path = {runtime_path} }}\n"
    pyproject.write_text(content)
    run([UV, "sync"], cwd=root, env=env)
    return app


@pytest.fixture(scope="session")
def built_app(tmp_path_factory: pytest.TempPathFactory, generated_app: GeneratedApp) -> BuiltApp:
    """Build under different public URLs and install the resulting wheel."""
    (generated_app.root / "README.md").write_text("# Generated test application\n")
    for directory in ("docs", "tests"):
        source_dir = generated_app.root / directory
        source_dir.mkdir()
        (source_dir / "excluded.txt").write_text("Not for distribution\n")

    build_hashes = []
    for public_url in ("/build-one/", "https://build.invalid/build-two/"):
        env = app_environment(public_url)
        run([UV, "build"], cwd=generated_app.root, env=env)
        build_hashes.append(frontend_hashes(generated_app))

    wheel = next((generated_app.root / "dist").glob("*.whl"))
    work = tmp_path_factory.mktemp("installed-app")
    production_venv = work / "venv"
    run([UV, "venv", production_venv], cwd=work)
    production_python = python_in(production_venv)
    env = os.environ.copy()
    env["UV_OVERRIDE"] = str(generated_app.packages.override_file)
    run(
        [
            UV,
            "pip",
            "install",
            "--python",
            production_python,
            "--override",
            generated_app.packages.override_file,
            wheel,
        ],
        cwd=work,
        env=env,
    )
    standalone_dir = work / "standalone"
    standalone_dir.mkdir()
    return BuiltApp(
        generated_app,
        wheel,
        executable_in(production_venv, APP_NAME),
        standalone_dir,
        (build_hashes[0], build_hashes[1]),
    )


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    """Launch the Chromium browser used by all generated-app scenarios."""
    with sync_playwright() as playwright:
        executable = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
        if not executable:
            for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
                executable = shutil.which(name)
                if executable:
                    break
        options = {"executable_path": executable} if executable else {}
        try:
            instance = playwright.chromium.launch(headless=True, **options)
        except Error as error:
            pytest.fail(
                "Chromium failed to launch. Install it and its system dependencies, or set "
                "PLAYWRIGHT_CHROMIUM_EXECUTABLE to a working browser.\n"
                f"{error}"
            )
        yield instance
        instance.close()
