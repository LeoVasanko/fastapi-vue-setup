"""Process and artifact helpers for generated-application end-to-end tests."""

from __future__ import annotations

import contextlib
import hashlib
import http.client
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping
    from pathlib import Path

UV = "uv"
APP_NAME = "my-app"
MODULE_NAME = "my_app"
ENV_PREFIX = "MY_APP"
PUBLIC_URL_VARIABLE = f"{ENV_PREFIX}_PUBLIC_URL"
BUILD_TOKEN = b"/__MY_APP_PUBLIC_URL__/"


@dataclass(frozen=True)
class LocalPackages:
    """Locally built setup wheel and runtime dependency override."""

    setup_python: Path
    runtime_wheel: Path
    override_file: Path


@dataclass(frozen=True)
class GeneratedApp:
    """A generated application using the local setup and runtime packages."""

    root: Path
    packages: LocalPackages

    @property
    def module_dir(self) -> Path:
        """Return the generated Python package directory."""
        return self.root / "backend" / MODULE_NAME


@dataclass(frozen=True)
class BuiltApp:
    """A generated production wheel installed into an isolated environment."""

    generated: GeneratedApp
    wheel: Path
    executable: Path
    standalone_dir: Path
    build_hashes: tuple[dict[str, str], dict[str, str]]


@dataclass(frozen=True)
class HttpResponse:
    """An HTTP response used by readiness and application assertions."""

    status: int
    headers: dict[str, str]
    body: bytes

    @property
    def text(self) -> str:
        """Decode the response body as UTF-8."""
        return self.body.decode()


@dataclass(frozen=True)
class RunningServer:
    """Public URLs for a running frontend and optional backend server."""

    origin: str
    backend_origin: str | None = None


def python_in(venv: Path) -> Path:
    """Return the Python executable in a virtual environment."""
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(
    command: list[str | Path],
    *,
    cwd: Path,
    env: Mapping[str, str] | None = None,
    timeout: int = 300,
) -> str:
    """Run a command and include its combined output in any failure."""
    result = subprocess.run(  # noqa: S603
        [str(part) for part in command],
        cwd=cwd,
        env=None if env is None else dict(env),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        msg = f"Command failed ({result.returncode}): {command!r}\n{result.stdout}"
        raise RuntimeError(msg)
    return result.stdout


def fetch(url: str, *, headers: Mapping[str, str] | None = None) -> HttpResponse:
    """Fetch a URL while returning non-2xx responses for assertions."""
    request = urllib.request.Request(url, headers=dict(headers or {}))  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=3) as response:  # noqa: S310
            return HttpResponse(
                response.status,
                {name.lower(): value for name, value in response.headers.items()},
                response.read(),
            )
    except urllib.error.HTTPError as error:
        return HttpResponse(
            error.code,
            {name.lower(): value for name, value in error.headers.items()},
            error.read(),
        )


def frontend_hashes(app: GeneratedApp) -> dict[str, str]:
    """Hash every built frontend file by its relative path."""
    build_dir = app.module_dir / "frontend-build"
    return {
        path.relative_to(build_dir).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(build_dir.rglob("*"))
        if path.is_file()
    }


def app_environment(public_url: str | None) -> dict[str, str]:
    """Create an environment with the selected public URL."""
    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    if public_url is None:
        env.pop(PUBLIC_URL_VARIABLE, None)
    else:
        env[PUBLIC_URL_VARIABLE] = public_url
    return env


def free_port() -> int:
    """Reserve and release an ephemeral localhost port."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def read_log(log_path: Path) -> str:
    """Read a server log, retaining a useful message if it is unavailable."""
    try:
        return log_path.read_text(errors="replace")
    except OSError as error:
        return f"Could not read server log: {error}"


def wait_ready(process: subprocess.Popen[bytes], url: str, log_path: Path) -> None:
    """Wait for a ready endpoint or fail with process output."""
    deadline = time.monotonic() + 120
    last_error: BaseException | None = None
    while time.monotonic() < deadline:
        if process.poll() is not None:
            msg = f"Server exited with {process.returncode}:\n{read_log(log_path)}"
            raise RuntimeError(msg)
        try:
            response = fetch(url)
            if response.status == 200:
                return
            last_error = RuntimeError(f"HTTP {response.status}: {response.text[:500]}")
        except (OSError, urllib.error.URLError) as error:
            last_error = error
        time.sleep(0.1)
    msg = f"Server did not become ready at {url}: {last_error}\n{read_log(log_path)}"
    raise RuntimeError(msg)


def stop_process(process: subprocess.Popen[bytes]) -> None:
    """Stop a server and every child in its process group."""
    if os.name == "nt":
        subprocess.run(  # noqa: S603
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],  # noqa: S607
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            process.kill()
        else:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)


@contextlib.contextmanager
def serve(  # noqa: PLR0913
    command: list[str | Path],
    *,
    cwd: Path,
    env: Mapping[str, str],
    ready_url: str,
    origin: str,
    log_path: Path,
    backend_origin: str | None = None,
) -> Generator[RunningServer]:
    """Run a server with captured logs and guaranteed process-tree cleanup."""
    with log_path.open("wb") as log:
        process = subprocess.Popen(  # noqa: S603
            [str(part) for part in command],
            cwd=cwd,
            env=dict(env),
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=os.name != "nt",
        )
        failed = True
        try:
            wait_ready(process, ready_url, log_path)
            yield RunningServer(origin, backend_origin)
            failed = False
        finally:
            stop_process(process)
            if failed:
                sys.stderr.write(f"\nServer log ({log_path}):\n{read_log(log_path)}\n")


@contextlib.contextmanager
def start_dev(
    app: GeneratedApp, public_path: str | None, log_path: Path
) -> Generator[RunningServer]:
    """Start the generated development frontend and backend."""
    frontend_port = free_port()
    backend_port = free_port()
    origin = f"http://127.0.0.1:{frontend_port}"
    backend_origin = f"http://127.0.0.1:{backend_port}"
    public_url = None if public_path is None else public_path
    mount = urllib.parse.urlsplit(public_path).path if public_path else "/"
    command = [
        UV,
        "run",
        "--frozen",
        "--no-sync",
        "scripts/devserver.py",
        f"--listen=127.0.0.1:{frontend_port}",
        f"--backend=127.0.0.1:{backend_port}",
    ]
    with serve(
        command,
        cwd=app.root,
        env=app_environment(public_url),
        ready_url=f"{origin}{mount}api/health?source=e2e",
        origin=origin,
        backend_origin=backend_origin,
        log_path=log_path,
    ) as server:
        yield server


@contextlib.contextmanager
def strip_prefix_proxy(backend_port: int, public_path: str) -> Generator[str]:
    """Proxy a public mount path to a backend with the prefix stripped."""
    mount = public_path.rstrip("/")

    class Handler(BaseHTTPRequestHandler):
        """Forward GET and HEAD requests to the generated production app."""

        def _forward(self) -> None:
            if self.path == mount:
                upstream_path = "/"
            elif self.path.startswith(public_path):
                upstream_path = "/" + self.path[len(public_path) :]
            else:
                self.send_error(404)
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length else None
            headers = {
                name: value
                for name, value in self.headers.items()
                if name.lower() not in {"connection", "content-length", "host"}
            }
            connection = http.client.HTTPConnection("127.0.0.1", backend_port, timeout=10)
            try:
                connection.request(self.command, upstream_path, body=body, headers=headers)
                response = connection.getresponse()
                data = response.read()
                self.send_response(response.status)
                for name, value in response.getheaders():
                    if name.lower() not in {"connection", "transfer-encoding"}:
                        self.send_header(name, value)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
            except OSError:
                self.send_error(502)
            finally:
                connection.close()

        do_GET = _forward  # noqa: N815
        do_HEAD = _forward  # noqa: N815

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            """Suppress per-request proxy logging."""

    proxy = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    proxy.daemon_threads = True
    thread = threading.Thread(target=proxy.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{proxy.server_port}"
    finally:
        proxy.shutdown()
        proxy.server_close()
        thread.join(timeout=5)


@contextlib.contextmanager
def start_prod(app: BuiltApp, public_path: str | None, log_path: Path) -> Generator[RunningServer]:
    """Start the installed production wheel from outside its source tree."""
    backend_port = free_port()
    backend_origin = f"http://127.0.0.1:{backend_port}"
    mount = urllib.parse.urlsplit(public_path).path if public_path else "/"
    command = [app.executable, f"--listen=127.0.0.1:{backend_port}"]
    with serve(
        command,
        cwd=app.standalone_dir,
        env=app_environment(public_path),
        ready_url=f"{backend_origin}/api/health?source=e2e",
        origin=backend_origin,
        log_path=log_path,
    ) as backend:
        if public_path is None:
            yield backend
        else:
            with strip_prefix_proxy(backend_port, mount) as origin:
                yield RunningServer(origin, backend_origin)


def local_override(runtime_wheel: Path) -> str:
    """Serialize the local runtime wheel as a uv dependency override."""
    return f"fastapi-vue @ {runtime_wheel.as_uri()}\n"


def executable_in(venv: Path, name: str) -> Path:
    """Return a console-script executable in a virtual environment."""
    scripts_dir = "Scripts" if os.name == "nt" else "bin"
    suffix = ".exe" if os.name == "nt" else ""
    return venv / scripts_dir / f"{name}{suffix}"


def json_body(response: HttpResponse) -> dict[str, str]:
    """Decode a string-valued JSON response object."""
    return json.loads(response.body)
