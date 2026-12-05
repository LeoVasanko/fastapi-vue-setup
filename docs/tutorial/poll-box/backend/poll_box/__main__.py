# auto-upgrade@fastapi-vue-setup - remove this if you modify this file
"""Command-line entry point for running the backend server."""

import argparse
import os
from pathlib import Path

from fastapi_vue import env, server

DEFAULT_PORT = 3100
os.environ["FASTAPI_VUE"] = "POLL_BOX"


def main() -> None:
    """Run the backend server with optional arguments."""
    parser = argparse.ArgumentParser(description="Run the poll_box server.")
    parser.add_argument(
        "-l",
        "--listen",
        action="append",
        help=(f"Endpoint (default: localhost:{DEFAULT_PORT})."),
    )
    args = parser.parse_args()
    server.run(
        "poll_box.app:app",
        listen=args.listen,
        default_port=DEFAULT_PORT,
        server_header=False,
        reload=Path(__file__).parent if env.dev else False,
    )


if __name__ == "__main__":
    main()
